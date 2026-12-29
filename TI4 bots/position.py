"""What one player has on the board and in the own area, as far as conditions count it.

A Position is made from a Seat (see actions.py). Its methods and the functions below only count.
How much is needed, and for what, is in conditions.py. The counts come from the mod's report,
which leaves out some newer tokens and connections over hyperlanes.
"""
import itertools
from collections import Counter

import cards
import table

MECATOL = "Mecatol Rex"
NEXUS = "82"
# What the pieces are called in the game, after the color.
PIECES = {"CV": "Carrier", "DN": "Dreadnought", "WS": "War Sun", "CR": "Cruiser",
          "DD": "Destroyer", "FS": "Flagship", "inf": "Infantry", "ftr": "Fighter", "mech": "Mech",
          "SD": "Space Dock", "PDS": "PDS"}
KINDS = {name: kind for kind, name in PIECES.items()}
BIG_SHIPS = ("CV", "CR", "DD", "DN", "FS", "WS")
NOT_ATTACHED = {"Mirage", "Stellar Converter"}


class Position:
    """What one player has on the board, as far as objectives count it."""

    def __init__(self, seat):
        self.seat, self.bot = seat, seat.bot
        homes = seat.report.get("homes") or {}
        self.home = str(homes.get(seat.bot))
        self.homes = {str(tile): color for color, tile in homes.items()
                      if color != seat.bot and color in seat.others}
        self.systems = [s for s in seat.map if not s["hyperlane"]]
        self.facts = {p["name"]: p for system in table.systems_of(seat.report).values()
                      for p in table.as_list(system.get("planets"))}
        self.regions = {planet["name"]: region for s in self.systems
                        for planet, region in seat.planets_in(s)}

    # ---- systems
    def units(self, region, color=None):
        return region["units"].get(color or self.bot, {})

    def ships(self, system):
        here = self.units(system["regions"][0])
        return sum(here.get(kind, 0) for kind in (*BIG_SHIPS, "ftr"))

    def with_ships(self):
        return [s for s in self.systems if self.ships(s)]

    def with_units(self):
        return [s for s in self.systems if any(self.units(r) for r in s["regions"])]

    def total(self, *kinds):
        return sum(self.units(r).get(kind, 0) for s in self.systems for r in s["regions"]
                   for kind in kinds)

    def largest_fleet(self):
        return max((sum(self.units(s["regions"][0]).get(k, 0) for k in BIG_SHIPS)
                    for s in self.systems), default=0)

    def info(self, system):
        return table.systems_of(self.seat.report).get(system["tile"], {})

    def wormholes(self, system):
        return {*table.as_list(self.info(system).get("wormholes")),
                *(t.split()[0] for t in system["regions"][0]["tokens"] if "wormhole" in t)}

    def anomaly(self, system):
        return bool(table.as_list(self.info(system).get("anomalies"))
                    or {"ion storm", "dimensional tear"} & set(system["regions"][0]["tokens"]))

    def planetless(self, system):
        return system["tile"] in table.systems_of(self.seat.report) \
            and not table.as_list(self.info(system).get("planets"))

    def near(self, system):
        """The tiles next to a system. Moves don't change this, so it is worked out once."""
        if not hasattr(self.seat, "near_tiles"):
            holes = {s["tile"]: self.seat.links(s, self.wormholes(s)) for s in self.systems}
            self.seat.near_tiles = {a["tile"]: {
                b["tile"] for b in self.systems if a is not b and (
                    table.touching(a, b) or holes[a["tile"]] & holes[b["tile"]]
                    or table.gates(self.seat.report, a, b))} for a in self.systems}
        return self.seat.near_tiles[system["tile"]]

    def edge(self, system):
        if system["tile"] in table.FRACTURE:   # its systems are all on the edge
            return True
        places = {(s["x"], s["y"]) for s in self.seat.map if s["tile"] not in table.FRACTURE}
        x, y = system["x"], system["y"]
        return not {(x, y + 2), (x, y - 2), (x + 1, y + 1), (x + 1, y - 1), (x - 1, y + 1),
                    (x - 1, y - 1)} <= places

    def mecatol(self):
        return next((s["tile"] for s in self.systems
                     if any(p["name"] == MECATOL for p, _ in self.seat.planets_in(s))), None)

    def special(self, system):
        """Has a legendary planet, Mecatol Rex or an anomaly."""
        return self.anomaly(system) or any(p.get("legendary") or p["name"] == MECATOL
                                           for p, _ in self.seat.planets_in(system))

    # ---- planets
    def planets(self, away=False):
        return [n for n, p in self.seat.planets.items() if not away or p["tile"] != self.home]

    def trait(self, *wanted):
        """The most planets with the same trait, of these traits only."""
        count = Counter()
        for name in self.planets():
            kinds = self.facts.get(name, {}).get("trait")
            kinds = table.as_list(kinds) if isinstance(kinds, (list, dict)) else [kinds]
            count.update({str(k).lower() for k in kinds if k})
        return max(count[w] for w in wanted)

    def trait_names(self, trait):
        """The planets of this player with this trait."""
        return [n for n in self.planets()
                if trait in str(self.facts.get(n, {}).get("trait")).lower()]

    def tokens(self, name):
        return self.regions.get(name, {}).get("tokens", [])

    def specialties(self):
        return sum(bool(self.facts.get(n, {}).get("tech")
                        or {"Biotic Facility", "Cybernetic Facility", "Propulsion Facility",
                            "Warfare Facility"} & set(self.tokens(n))) for n in self.planets())

    def attached(self):
        return sum(bool(set(self.tokens(n)) & set(table.PLANET_TOKENS.values()) - NOT_ATTACHED)
                   for n in self.planets())

    def built_on(self):
        return sum(bool(self.units(self.regions[n]).get("SD") or self.units(self.regions[n])
                        .get("PDS")) for n in self.planets(away=True) if n in self.regions)

    def neighbors(self):
        """The other players with units or planets in or next to this player's systems."""
        def present(system):
            return {c for r in system["regions"] for c in (*r["units"], r["owner"]) if c} | {
                color for color, tiles in owned.items() if system["tile"] in tiles}
        where = {p["name"]: tile for tile, s in table.systems_of(self.seat.report).items()
                 for p in table.as_list(s.get("planets"))}
        owned = {color: {where.get(p["name"]) for p in table.as_list(planets)}
                 for color, planets in (self.seat.report.get("planets") or {}).items()}
        owned[self.bot] = {p["tile"] for p in self.seat.planets.values()}
        here = {s["tile"]: present(s) for s in self.systems}
        found = set()
        for system in self.systems:
            if self.bot in here[system["tile"]]:
                found |= here[system["tile"]].union(*(here[t] for t in self.near(system)))
        return found & set(self.seat.others)

    def smaller_neighbors(self):
        planets = self.seat.report.get("planets") or {}
        return sum(len(self.planets()) > len(table.as_list(planets.get(p)))
                   for p in self.neighbors())

    def near_homes(self):
        """How many rivals have an own planet of this player in or next to their home, with a
        different planet for each of them."""
        by_tile = {s["tile"]: s for s in self.systems}
        found = [{by_tile[tile]["tile"], *self.near(by_tile[tile])}
                 for tile in self.homes if tile in by_tile]
        tiles = [p["tile"] for p in self.seat.planets.values()]
        for a, b in itertools.combinations(found, 2):
            if any(i != j and tiles[i] in a and tiles[j] in b
                   for i in range(len(tiles)) for j in range(len(tiles))):
                return 2
        return int(any(t in area for t in tiles for area in found))

    # ---- technologies and payments
    def owned(self):
        """Its technologies. The Nekro Virus starts with two Valefar Assimilators, which only
        count while their token lies on a technology, and we can't see that."""
        return {name for name in self.seat.techs if not name.startswith("valefarassimilator")}

    def technologies(self):
        """How many it has of each color, and how many faction technologies."""
        count, own = Counter(), 0
        for name in self.owned():
            for where, line in cards.ENTRIES.get(name, []):
                fields = line.split("|")
                if where == "technologies":
                    count[fields[1]] += 1
                elif where.endswith(", tech") and len(fields) > 2:
                    count[fields[2].split(",")[0]] += 1
                    own += 1
                else:
                    continue
                break
        return count, own

    def payable(self, resources, influence, goods=0):
        """How much of this cost it can pay now. Each planet pays in one way only, and spare
        trade goods can pay for both."""
        spare, best = self.seat.goods - goods, None
        ways = {(0, 0)}
        for planet in self.seat.ready.values():
            r, i = planet["resources"], planet["influence"]
            ways = {new for a, b in ways for new in ((min(resources, a + r), b),
                                                     (a, min(influence, b + i)))}
        best = max(a + b for a, b in ways)
        return min(self.seat.goods, goods) + min(resources + influence, best + max(0, spare))


def places(systems, test):
    return sum(bool(test(s)) for s in systems)


def color_pairs(p):
    return sum(p.technologies()[0][c] >= 2 for c in "RGBY")


def tokens_to_spend(p):
    return (p.seat.pools.get("tactics") or 0) + (p.seat.pools.get("strategy") or 0)


def gate(p):
    return sum(any(hole in p.wormholes(s) for s in p.with_ships()) for hole in ("alpha", "beta"))


def ground(p):
    return max((sum(r["units"].get(p.bot, {}).get(k, 0) for k in ("inf", "mech"))
                for r in p.regions.values() if not p.units(r).get("SD")), default=0)


def big_ship(p):
    return p.total("FS", "WS")


def big_ship_away(p):
    goals = {*p.homes, p.mecatol()}
    return int(any(s["tile"] in goals and (p.units(s["regions"][0]).get("FS")
                                           or p.units(s["regions"][0]).get("WS"))
                   for s in p.systems))


def shared_system(p):
    held = {q["name"] for color, planets in (p.seat.report.get("planets") or {}).items()
            if color != p.bot for q in table.as_list(planets)}
    tiles = {p.seat.planets[n]["tile"] for n in p.planets()}
    return int(any(s["tile"] in tiles and any(q["name"] in held for q, _ in p.seat.planets_in(s))
                   for s in p.systems))


def supply_lines(p):
    return int(any(p.ships(s) and any(units.get("SD") for r in s["regions"]
                                      for color, units in r["units"].items() if color != p.bot)
                   for s in p.systems))


def seat_of_empire(p):
    """Mecatol Rex counts for 1 and each ship there for 1, up to 3."""
    fleet = next((p.ships(s) for s in p.systems if s["tile"] == p.mecatol()), 0)
    return (MECATOL in p.seat.planets) + min(3, fleet)


def sum_of(p, kind):
    return sum(planet[kind] for planet in p.seat.planets.values())


def in_area(p, test):
    """Cards that lie openly in this player's area, or None if nobody looked."""
    if p.seat.state.get("loose") is None:
        return None
    return [c for c in table.as_list(p.seat.state["loose"].get("area"))
            if c["color"] == p.bot and not c["down"] and test(c["name"])]


def fragments(p):
    return in_area(p, lambda name: "relicfragment" in cards.key(name))


def foreign_notes(p):
    """Promissory notes of others. Those of a color say so in their name."""
    def foreign(name):
        for where, _ in cards.ENTRIES.get(cards.key(name), []):
            if where == "generic_promissory_notes":
                return f"({p.bot})" not in name
            if where.endswith(", note"):
                return cards.key(where.split(",")[0]) != cards.key(p.seat.faction)
        return False
    return in_area(p, foreign)


def counted(found):
    return None if found is None else len(found)


def production(p):
    """The most that the space docks in one system can produce, from the planets alone."""
    more = 4 if p.seat.has("Space Dock II") else 2
    return max((sum(planet["resources"] + more for planet, region in p.seat.planets_in(s)
                    if p.units(region).get("SD")) for s in p.systems), default=0)


def action_cards(p):
    return table.count_hand(p.seat.hand)["Actions"]


# ---- what only the leaders count

ABILITIES = {"antiFighterBarrage": ("DD",), "spaceCannon": ("PDS",), "bombardment": ("DN", "WS")}


def with_abilities(p):
    """Units with Anti-Fighter Barrage, Space Cannon or Bombardment. The mod knows them with the
    faction and its upgrades, and otherwise the usual ones count."""
    known = (p.seat.report.get("unit_stats") or {}).get(p.bot)
    if known:
        kinds = [kind for kind, name in PIECES.items() if any(
            isinstance((known.get(name) or {}).get(a), dict) for a in ABILITIES)]
    else:
        kinds = [kind for some in ABILITIES.values() for kind in some]
    return p.total(*kinds)


def ground_forces(p):
    """Ground forces on planets. Those in space in the home system count too, because the mod's
    setup drops them there and people often leave them."""
    return sum(p.units(r).get(k, 0) for s in p.systems for i, r in enumerate(s["regions"])
               for k in ("inf", "mech") if i or s["tile"] == p.home)


def at_mecatol(p):
    """Ground forces in the Mecatol Rex system or next to it."""
    middle = next((s for s in p.systems if s["tile"] == p.mecatol()), None)
    tiles = {middle["tile"], *p.near(middle)} if middle else set()
    return sum(p.units(r).get(k, 0) for s in p.systems if s["tile"] in tiles
               for r in s["regions"] for k in ("inf", "mech"))


def in_rifts(p):
    return places(p.with_units(), lambda s: "dimensional tear" in s["regions"][0]["tokens"]
                  or any("rift" in str(a).lower() for a in table.as_list(
                      p.info(s).get("anomalies"))))


def own_cards(p, test):
    """Cards in this player's area, face up or down, whose entry in ti4_cards.txt fits. None if
    nobody looked."""
    if p.seat.report.get("open") is None:
        return None
    return sum(c["color"] == p.bot and any(
        test(line) for _, line in cards.ENTRIES.get(cards.key(c["name"]), []))
        for c in table.as_list(p.seat.report["open"]))


def scored_objectives(p, kinds=("public_objectives", "secret_objectives")):
    """The objectives that this player has scored. The mod also lists secrets in a hand."""
    names = {cards.key(n) for n in table.as_list(p.seat.player.get("objectives"))} \
        - {cards.key(n) for n in p.seat.hand}
    return sum(any(where in kinds for where, _ in cards.ENTRIES.get(n, [])) for n in names)


def held_actions(p):
    """Action cards in hand. Bots know their own, and of others the mod tells the number."""
    if p.bot in (p.seat.state.get("bots") or {}):
        return action_cards(p)
    return (p.seat.player.get("handSummary") or {}).get("Actions")


def seen(p, what):
    """Something that only the script in the game can see: see leaderFacts there."""
    return ((p.seat.report.get("leader_facts") or {}).get(p.bot) or {}).get(what)


def breaches(p):
    """Breach tokens in systems with units of others."""
    tiles = seen(p, "breaches")
    if tiles is None:
        return None
    others = {s["tile"] for s in p.systems if any(set(r["units"]) - {p.bot} for r in s["regions"])}
    return sum(str(tile) in others for tile in table.as_list(tiles))
