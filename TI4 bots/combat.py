"""Combat: how likely a fight is won, and what the bots do in one.

simulate() plays a fight many times with random dice. actions.py uses it to rate attacks, and
the bots use it here to decide how many ground forces they land and when they retreat.

run(state) leads a real fight, step by step. The Lua script sends the units in the system and
the results of the dice, which are rolled with the mod's own MultiRollers. run() answers with
the next dice to roll, the losses of the bots and what people have to do. Everything that has
to be remembered between two steps is in "data", which the Lua script sends back unchanged.
"""
import json
import random
import threading
from collections import Counter

import conditions
import goals
import table
import tricks

MECATOL = "Mecatol Rex"
SHIPS = ("Fighter", "Destroyer", "Cruiser", "Carrier", "Dreadnought", "Flagship", "War Sun")
GROUND = ("Infantry", "PDS", "Mech")   # a PDS only fights if it is a Titan's Hel-Titan
COST = {"Fighter": .5, "Infantry": .5, "Destroyer": 1, "Cruiser": 2, "Mech": 2, "Carrier": 3,
        "Dreadnought": 4, "Flagship": 8, "War Sun": 12, "PDS": 2.5, "Space Dock": 4}
NAMES = {"spaceCannon": "space cannon", "antiFighterBarrage": "anti-fighter barrage",
         "spaceCombat": "space combat", "bombardment": "bombardment",
         "groundCombat": "ground combat"}
BUTTONS = {"spaceCannon": "Space Cannon", "antiFighterBarrage": "Anti-Fighter",
           "spaceCombat": "Space Combat", "bombardment": "Bombardment",
           "groundCombat": "Ground Combat"}


def _fight(hit, dice=1):
    return {"dice": dice, "hit": hit}


# Used if the mod doesn't tell us the values of a player's units.
BASE = {
    "Carrier": {"spaceCombat": _fight(9), "capacity": 4, "move": 1},
    "Cruiser": {"spaceCombat": _fight(7), "move": 2},
    "Destroyer": {"spaceCombat": _fight(9), "antiFighterBarrage": _fight(9, 2), "move": 2},
    "Dreadnought": {"spaceCombat": _fight(5), "bombardment": _fight(5), "sustainDamage": True,
                    "capacity": 1, "move": 1},
    "Fighter": {"spaceCombat": _fight(9)},
    "Flagship": {"spaceCombat": _fight(7, 2), "sustainDamage": True, "capacity": 3, "move": 1},
    "War Sun": {"spaceCombat": _fight(3, 3), "bombardment": _fight(3, 3), "sustainDamage": True,
                "disablePlanetaryShield": True, "capacity": 6, "move": 2},
    "Infantry": {"groundCombat": _fight(8)},
    "Mech": {"groundCombat": _fight(6), "sustainDamage": True},
    "PDS": {"spaceCannon": {**_fight(6), "range": 0}, "planetaryShield": True}}


# The values on the neutral unit reference card. They are better than those of normal units.
NEUTRAL = table.NEUTRAL
NEUTRAL_STATS = {
    **BASE,
    "Carrier": {"spaceCombat": _fight(9), "capacity": 6, "move": 2},
    "Cruiser": {"spaceCombat": _fight(6), "capacity": 1, "move": 3},
    "Destroyer": {"spaceCombat": _fight(8), "antiFighterBarrage": _fight(6, 3), "move": 2},
    "Dreadnought": {**BASE["Dreadnought"], "move": 2},
    "Fighter": {"spaceCombat": _fight(8), "move": 2}}


class Dice(threading.local):
    """The dice for estimates. bot.py starts them the same way for the same table, so that the
    odds and with them the saved answers stay the same. Each thread has its own."""

    def __init__(self):
        self.random = random.Random()


dice = Dice()
REAL_DICE = random.SystemRandom()   # for dice that count


class Piece:
    """One unit. A token for 3 infantry is three of these with the same guid."""
    __slots__ = ("kind", "hurt", "guid", "token")

    def __init__(self, kind, hurt=False, guid=None, token=False):
        self.kind, self.hurt, self.guid, self.token = kind, hurt, guid, token


def stats_of(report, color):
    """The values of a player's units with its faction and upgrades, from the mod."""
    if color == NEUTRAL:
        return NEUTRAL_STATS
    found = (report.get("unit_stats") or {}).get(color) or {}
    stats = {kind: found.get(kind) or BASE.get(kind, {}) for kind in {*BASE, *found}
             if isinstance(found.get(kind) or BASE.get(kind), dict)}
    # The mod's values don't know the laws.
    owner = conditions.Owner(report, color, "")
    bonus = conditions.value("bonus of fighters in combat", owner)
    fight = stats["Fighter"].get("spaceCombat")
    if bonus and fight:
        stats["Fighter"] = {**stats["Fighter"], "spaceCombat": {**fight, "hit": fight["hit"] - bonus}}
    if not conditions.value("war suns sustain damage", owner):
        stats["War Sun"] = {k: v for k, v in stats["War Sun"].items() if k != "sustainDamage"}
    return stats


def may_bombard(seat, planet):
    """Whether this player may bombard this planet."""
    return seat.rule("can bombard cultural planets") \
        or "cultural" not in str(planet.get("trait")).lower()


def without_bombardment(stats):
    return {kind: {k: v for k, v in values.items() if k != "bombardment"}
            for kind, values in stats.items()}


def ability(stats, kind, name):
    found = (stats.get(kind) or {}).get(name)
    return found if isinstance(found, dict) and (found.get("dice") or 0) > 0 else None


def pieces(units):
    return [Piece(kind) for kind, n in units.items() for _ in range(n)]


def count(units):
    return dict(Counter(u.kind for u in units))


def words(units):
    parts = [f"{n} {kind if kind in ('PDS', 'War Sun') else kind.lower()}"
             + ("s" if n > 1 and kind not in ("Infantry", "PDS") else "")
             for kind, n in units.items() if n]
    return ", ".join(parts) or "nothing"


# ---- dice and losses

def throw(units, stats, name, extra=0, dice_of=None):
    """The hits of these units with random dice. "extra" is added to each result. Without "dice_of"
    it is only an estimate, see Dice."""
    dice_of = dice_of or dice.random
    hits = 0
    for kind, n in units.items():
        values = ability(stats, kind, name)
        if values and n:
            crit = values.get("extraHitsOn") or {}
            for _ in range(int(values["dice"] * n + (values.get("extraDice") or 0))):
                die = dice_of.randint(1, 10) + extra
                hits += die >= values["hit"]
                if crit.get("count") and die >= crit["value"]:
                    hits += crit["count"]
    return hits


def lose(units, hits, stats, only=None):
    """Which units a bot loses: (destroyed, damaged). Damage comes first, because it is
    repaired for free. Then the cheapest units go, but carriers last while they carry
    ground forces. Tokens go before plastic units, because tokens have no color: the mod
    gives them to the player whose plastic unit is closest."""
    cargo = any(u.kind in ("Infantry", "Mech") for u in units)
    if only:
        targets, order = [u for u in units if u.kind in only], list(only)
    else:
        targets, order = units, list(SHIPS)
    if cargo and order == list(SHIPS):
        order = ["Fighter", "Destroyer", "Cruiser", "Dreadnought", "Carrier", "Flagship", "War Sun"]
    targets = [u for u in targets if u.kind in order]
    damaged, destroyed = [], []
    if only != ("Fighter",):
        for unit in sorted(targets, key=lambda u: -order.index(u.kind)):
            if hits > 0 and not unit.hurt and (stats.get(unit.kind) or {}).get("sustainDamage"):
                unit.hurt = True
                damaged.append(unit)
                hits -= 1
    for unit in sorted(targets, key=lambda u: (order.index(u.kind), not u.hurt, not u.token)):
        if hits > 0:
            destroyed.append(unit)
            hits -= 1
    for unit in destroyed:
        units.remove(unit)
    return destroyed, [u for u in damaged if u not in destroyed]


def ships(units):
    return [u for u in units if u.kind in SHIPS]


def over_capacity(units, stats, extra=0):
    """The fighters and ground forces that the ships can't carry any more."""
    room = extra + sum((stats.get(u.kind) or {}).get("capacity") or 0 for u in ships(units))
    alone = (stats.get("Fighter") or {}).get("move")
    cargo = [u for kind in ("Mech", "Infantry", "Fighter") for u in units
             if u.kind == kind and not (kind == "Fighter" and alone)]
    cargo.sort(key=lambda u: (u.kind != "Mech", u.kind == "Fighter", u.token))
    return cargo[room:]


# ---- chances

def space_battle(ours, our_stats, theirs, their_stats, nebula=0, barrage=True):
    """Plays one space combat to its end. Changes both lists of units."""
    if barrage and ships(ours) and ships(theirs):
        ours_hit = throw(count(ours), our_stats, "antiFighterBarrage")
        theirs_hit = throw(count(theirs), their_stats, "antiFighterBarrage")
        lose(theirs, ours_hit, their_stats, ("Fighter",))
        lose(ours, theirs_hit, our_stats, ("Fighter",))
    for _ in range(12):
        if not (ships(ours) and ships(theirs)):
            break
        ours_hit = throw(count(ours), our_stats, "spaceCombat")
        theirs_hit = throw(count(theirs), their_stats, "spaceCombat", nebula)
        lose(theirs, ours_hit, their_stats)
        lose(ours, theirs_hit, our_stats)


def ground_battle(ours, our_stats, theirs, their_stats):
    def fighters(units, stats):
        return [u for u in units if ability(stats, u.kind, "groundCombat")]
    ours, theirs = fighters(ours, our_stats), fighters(theirs, their_stats)
    for _ in range(20):
        if not (ours and theirs):
            break
        ours_hit = throw(count(ours), our_stats, "groundCombat")
        theirs_hit = throw(count(theirs), their_stats, "groundCombat")
        lose(theirs, ours_hit, their_stats, GROUND)
        lose(ours, theirs_hit, our_stats, GROUND)
    return bool(ours)


def ground_chance(ours, our_stats, theirs, their_stats, cannons=0, times=80):
    """How often these ground forces take a planet, given as numbers of each unit."""
    if not sum(ours.values()):
        return 0
    if not any(ability(their_stats, k, "groundCombat") for k, n in theirs.items() if n) \
            and not cannons:
        return 1
    won = 0
    for _ in range(times):
        landed = pieces(ours)
        if cannons:
            lose(landed, throw({"PDS": cannons}, their_stats, "spaceCannon"), our_stats, GROUND)
        won += ground_battle(landed, our_stats, pieces(theirs), their_stats)
    return won / times


def simulate(ours, our_stats, theirs, their_stats, cannons=(), planets=(), nebula=0, times=80):
    """Plays an attack many times. "cannons" are the (units, values) that can fire at our
    ships, and "planets" the ground units on each planet that we want, the best one first.
    Returns the chance to win in space, the chance for the first planet, and what both sides
    lose on average, in resources."""
    won, taken, our_loss, their_loss = 0, 0, 0, 0
    before = sum(COST.get(k, 0) * n for k, n in ours.items())
    target = planets[0] if planets else None
    their_before = sum(COST.get(k, 0) * n for k, n in theirs.items())
    for _ in range(times):
        mine, enemy = pieces(ours), pieces(theirs)
        for units, stats in cannons:
            lose(mine, throw(units, stats, "spaceCannon"), our_stats)
        space_battle(mine, our_stats, enemy, their_stats, nebula)
        for unit in over_capacity(mine, our_stats):
            mine.remove(unit)
        if ships(mine) and not ships(enemy):
            won += 1
            troops = [u for u in mine if u.kind in ("Infantry", "Mech")]
            if target is not None and troops:
                guard = pieces(target)
                shield = any((their_stats.get(k) or {}).get("planetaryShield")
                             for k, n in target.items() if n)
                if not shield or any((our_stats.get(u.kind) or {}).get("disablePlanetaryShield")
                                     for u in mine):
                    lose(guard, throw(count(ships(mine)), our_stats, "bombardment"),
                         their_stats, GROUND)
                if target.get("PDS"):
                    lose(troops, throw({"PDS": target["PDS"]}, their_stats, "spaceCannon"),
                         our_stats, GROUND)
                taken += ground_battle(troops, our_stats, guard, their_stats)
        our_loss += before - sum(COST.get(u.kind, 0) for u in mine)
        their_loss += their_before - sum(COST.get(u.kind, 0) for u in enemy)
    return won / times, taken / times, our_loss / times, their_loss / times


def cannons_at(seat, system, against):
    """Who can fire space cannons at ships in this system: {color: numbers of units}. Those
    with range also reach the systems next to it. "against" is not one of them."""
    if in_scar(seat, system):
        return {}
    found, near = {}, goals.Position(seat).near(system)
    for other in seat.map:
        if other["tile"] != system["tile"] and other["tile"] not in near or other["hyperlane"]:
            continue
        for region in other["regions"]:
            for color, units in region["units"].items():
                if color in (against, None):
                    continue
                stats = stats_of(seat.report, color)
                for kind, n in units.items():
                    name = NAME_OF.get(kind)
                    values = ability(stats, name, "spaceCannon")
                    if values and (other is system or (values.get("range") or 0) > 0):
                        mine = found.setdefault(color, {})
                        mine[name] = mine.get(name, 0) + n
    return found


NAME_OF = goals.PIECES


def anomalies(seat, system):
    return " ".join(str(a).lower() for a in table.as_list(
        table.systems_of(seat.report).get(system["tile"], {}).get("anomalies")))


def in_scar(seat, system):
    return "scar" in anomalies(seat, system)


# ---- a real fight

class Fight(tricks.Tricks):
    """One step of a fight in the action phase of "attacker"."""

    def __init__(self, state, seat_of):
        self.state, self.seat_of, given = state, seat_of, state["fight"]
        self.tile, self.attacker = str(given["tile"]), given["attacker"]
        # What we remember between the steps. It's text, because Lua drops empty values.
        self.data = json.loads(given.get("data") or "null") or {"stage": "cannon", "round": 1}
        self.results = table.as_list(given.get("results"))
        self.lines, self.steps, self.losses, self.ask, self.rolls = [], [], [], None, []
        self.pause = None   # a card of a bot that a person can still cancel
        self.over, self.report = False, state.get("report") or {}
        self.seat = seat_of(state, self.attacker)
        self.system = next(s for s in self.seat.map if s["tile"] == self.tile)
        self.facts = {p["name"]: p for p, _ in self.seat.planets_in(self.system)}
        self.space, self.planets = {}, {name: {} for name in self.facts}
        for unit in table.as_list(given.get("units")):
            ground = unit.get("type") not in SHIPS   # ships are in space, also above a planet
            where = self.planets.get(unit.get("planet")) if ground else None
            where = self.space if where is None else where
            where.setdefault(unit.get("color"), []).extend(
                Piece(unit["type"], bool(unit.get("damaged")), unit["guid"], unit.get("token"))
                for _ in range(int(unit.get("count") or 1)))
        self.scar = in_scar(self.seat, self.system)
        # The mod's setup drops ground forces and structures next to the home planets.
        for color, home in (self.report.get("homes") or {}).items():
            held = [n for n in self.planets if self.holder(n) == color]
            if str(home) == self.tile and color != self.attacker and held:
                best = max(held, key=self.worth)
                for unit in [u for u in self.space.get(color, []) if u.kind not in SHIPS]:
                    self.space[color].remove(unit)
                    self.planets[best].setdefault(color, []).append(unit)

    def stats(self, color):
        return stats_of(self.report, color)

    def bot(self, color):
        return color in self.state["bots"]

    def automatic(self, color):
        """Whether we take the losses of these units. Nobody plays the neutral ones."""
        return color == NEUTRAL or self.bot(color)

    def fleet(self, color):
        return ships(self.space.get(color, []))

    def defender(self):
        """The other player with ships here, or None."""
        return next((c for c in self.space if c and c != self.attacker and self.fleet(c)), None)

    def troops(self, planet, color):
        stats = self.stats(color)
        return [u for u in self.planets[planet].get(color, [])
                if ability(stats, u.kind, "groundCombat")]

    def guards(self, planet):
        """The player whose ground forces defend a planet against the attacker."""
        return next((c for c in self.planets[planet] if c and c != self.attacker
                     and self.troops(planet, c)), None)

    def holder(self, planet):
        """Who controls a planet, as far as the cards, tokens and units show it."""
        for color, held in (self.report.get("planets") or {}).items():
            if any(p["name"] == planet for p in table.as_list(held)):
                return color
        region = dict((p["name"], r) for p, r in self.seat.planets_in(self.system))[planet]
        return region["owner"] or next((c for c in region["units"]
                                        if c not in (self.attacker, NEUTRAL)), None)

    def say(self, text, color=None, event=False):
        """A line for the chat. The bots remember events."""
        self.lines.append({"text": text, "color": color, "event": event})

    def roll(self, color, name, units, versus, planet=None):
        stats = self.stats(color)
        units = {k: n for k, n in units.items() if n and ability(stats, k, name)}
        if not units or name == "spaceCannon" and self.data.get("flare") and versus == self.attacker:
            return
        nebula = name == "spaceCombat" and color != self.attacker \
            and "nebula" in anomalies(self.seat, self.system)
        plasma = name in ("spaceCannon", "bombardment") and color != NEUTRAL \
            and self.seat_of(self.state, color).has("Plasma Scoring")
        self.rolls.append({
            "color": color, "kind": name, "units": units, "vs": versus, "planet": planet,
            "nebula": nebula, "plasma": plasma, "button": BUTTONS[name],
            "modifiers": self.modifiers(color, name),
            "text": f"{NAMES[name]} with {words(units)}" + (f" on {planet}" if planet else "")})

    # ---- the results of the dice
    def hits(self, roll, result):
        """How many hits a roll made, and what each miss needed. If the dice didn't show up, we
        roll here."""
        stats = self.stats(roll["color"])
        if roll.get("own"):
            return throw(roll["units"], {tricks.BATTLESTATION: {"spaceCannon": _fight(5, 3)}},
                         roll["kind"], 0, REAL_DICE), []
        if result.get("hits") is not None:
            return int(result["hits"]), []
        dice = table.as_list(result.get("dice"))
        if not dice:
            stats = tricks.boosted(stats, roll.get("modifiers") or (), roll["units"])
            made = throw(roll["units"], stats, roll["kind"], 1 if roll["nebula"] else 0, REAL_DICE)
            if roll["color"] != NEUTRAL:   # nobody rolls for those, so we always do
                self.say(f"I don't see dice on the table, so I rolled for {roll['color']}: "
                         f"{made} hit{'s'[:made != 1]}.")
            return made, []
        crits = {}
        for kind, values in stats.items():
            extra = (ability(stats, kind, roll["kind"]) or {}).get("extraHitsOn") or {}
            if extra.get("count"):
                crits[values.get("name") or kind] = extra
        made = 0
        for die in dice:
            made += die["value"] >= die["hit"]
            extra = crits.get(die["name"])
            if extra and die["value"] >= extra["value"]:
                made += extra["count"]
        return made, [die["hit"] for die in dice if die["value"] < die["hit"]]

    def count_hits(self):
        """Reads the last dice."""
        pending, self.data["pending"] = self.data["pending"], None
        self.data["hits"] = []
        for i, roll in enumerate(pending):
            result = self.results[i] if i < len(self.results) and self.results[i] else {}
            made, misses = self.hits(roll, result)
            where = f" on {roll['planet']}" if roll["planet"] else ""
            self.say(f"{roll['color']}'s {NAMES[roll['kind']]}{where}: "
                     f"{made} hit{'s'[:made != 1]} on {roll['vs']}.")
            self.data["hits"].append({**roll, "made": made, "misses": misses})
        self.data["boost"] = {}   # these last one round

    def struck(self, hit):
        """The units that this roll can hit, and which kinds of them."""
        target = hit["vs"]
        if hit["kind"] in ("groundCombat", "bombardment") or hit.get("defense"):
            units = self.planets[hit["planet"]].get(target, [])
            return [u for u in units if ability(self.stats(target), u.kind, "groundCombat")], GROUND
        return self.space.get(target, []), \
            ("Fighter",) if hit["kind"] == "antiFighterBarrage" else None

    def resolve(self):
        """Assigns the hits of the last dice. Bots lose units here, and people are asked to."""
        for hit in self.data.pop("hits"):
            units, only = self.struck(hit)
            self.strike(hit["vs"], hit["made"], units, only, hit["planet"], hit["color"])
        self.data["again"], self.data["stays"] = [], None
        self.data["round"] += self.data["stage"] in ("space", "ground")

    def strike(self, target, made, units=None, only=None, planet=None, by=None):
        """These hits on the units of a player, without "units" on its ships."""
        units = self.space.get(target, []) if units is None else units
        where = f" on {planet}" if planet else ""
        able = [u for u in units if u.kind in (only or SHIPS)]
        most = len(able) + (0 if only == ("Fighter",) else sum(
            not u.hurt and bool((self.stats(target).get(u.kind) or {}).get("sustainDamage"))
            for u in able))
        made = min(made, most)
        if not made:
            return
        if self.automatic(target):
            gone, hurt = lose(list(units), made, self.stats(target), only)
            place = self.planets[planet] if only == GROUND else self.space
            place[target] = [u for u in place[target] if u not in gone]
            self.remove(target, gone, hurt)
            if only is None:
                self.after_sustain(target, hurt, by)
        else:
            kinds = {("Fighter",): "fighters", GROUND: "ground forces"}.get(only, "ships")
            if only is None and by:   # a Direct Hit can follow when we see what is damaged
                self.data["watch"] = {"target": target, "by": by,
                                      "hurt": [u.guid for u in units if u.hurt]}
            self.losses.append({
                "color": target, "hits": made, "planet": planet,
                "tough": [u.guid for u in units if not u.hurt and (
                    self.stats(target).get(u.kind) or {}).get("sustainDamage")],
                "text": f"{target}, you take {made} hit{'s'[:made != 1]}{where}: remove "
                        f"{kinds}, or flip a unit over to sustain damage."})

    def watch(self):
        """What a person has damaged since we asked for losses."""
        seen = self.data.pop("watch", None)
        if seen:
            self.after_sustain(seen["target"], [
                u for u in self.space.get(seen["target"], []) if u.hurt
                and u.guid not in seen["hurt"]], seen["by"])

    def remove(self, color, gone, hurt=(), why=""):
        if gone or hurt:
            parts = [f"loses {words(count(gone))}"] * bool(gone) \
                + [f"{words(count(hurt))} sustain{'s'[:len(hurt) == 1]} damage"] * bool(hurt)
            self.say(" and ".join(parts) + why + ".", color)
            self.steps.append({
                "do": "losses", "bot": color, "tile": self.tile,
                "gone": dict(Counter(u.guid for u in gone)), "hurt": [u.guid for u in hurt],
                "text": f"Remove {words(count(gone))} of {color} from tile {self.tile}"
                        + (f", and flip {words(count(hurt))} over (damaged)" if hurt else "")
                        + "."})
        if hurt and self.ready(color, "Rear Admiral Farran"):
            n = len(hurt)
            self.steps.append({"do": "goods", "bot": color, "to": color, "count": n,
                               "commodities": False, "text": f"Put {n} trade good{'s'[:n - 1]} on "
                               f"{color}'s command sheet, for its commander Rear Admiral Farran."})

    # ---- the stages
    def run(self):
        leaving = self.state["fight"].get("leaving")
        self.settle_card()
        self.watch()
        if self.data.get("pending"):
            self.count_hits()
        if leaving and not self.data.get("retreat") and self.defender():
            self.data["retreat"] = {"color": leaving, "round": self.data["round"]}
            self.intercept(leaving, self.defender() if leaving == self.attacker else self.attacker)
        if self.data.get("hits") is not None and not self.pause and not self.answer_hits():
            self.resolve()
        # A stage returns True when it is over and nothing has to happen before the next one.
        while not (self.steps or self.losses or self.rolls or self.ask or self.over or self.pause):
            if getattr(self, "stage_" + self.data["stage"])():
                order = ("cannon", "leftover") if self.data.get("only") else (
                    "cannon", "barrage", "space", "bombard", "land", "defense", "ground",
                    "claim", "end")
                self.data["stage"] = order[order.index(self.data["stage"]) + 1]
                self.data["round"] = 1
        if self.rolls:
            self.data["pending"] = self.rolls
        return {"fight": {"data": json.dumps(self.data), "lines": self.lines,
                          "steps": self.steps,
                          "losses": self.losses, "rolls": self.rolls, "ask": self.ask,
                          "over": self.over, "pause": self.pause,
                          # The ones who can still announce a retreat.
                          "fleets": [c for c in (self.attacker, self.defender()) if c]
                          if self.data["stage"] == "space" and self.rolls else []}}

    def once(self, name):
        """True the first time only."""
        done = self.data.setdefault("done", [])
        if name in done:
            return False
        done.append(name)
        return True

    def stage_cannon(self):
        enemy, mine = self.defender(), self.fleet(self.attacker)
        found = cannons_at(self.seat, self.system, self.attacker) if mine else {}
        found = {c: units for c, units in found.items() if c in (*self.state["players"], NEUTRAL)}
        if found and self.once("flare") and self.cost(mine) >= 4 and self.play(
                self.attacker, "Solar Flare", "nobody can fire space cannons at its ships",
                does="flare", worth=4):
            return False
        if mine and self.once("cannon"):
            if found and not enemy and not self.data.get("flare"):
                self.say(f"Space cannons fire at the ships of {self.attacker} in tile {self.tile}.",
                         event=True)
            for color, units in found.items():
                self.roll(color, "spaceCannon", units, self.attacker)
            color = self.battlestation()
            if color:
                self.rolls.append({
                    "color": color, "kind": "spaceCannon", "units": {tricks.BATTLESTATION: 1},
                    "vs": self.attacker, "planet": None, "nebula": False, "plasma": False,
                    "button": BUTTONS["spaceCannon"], "modifiers": [], "own": True,
                    "text": "space cannon with its space dock"})
            if enemy:
                mine = cannons_at(self.seat, self.system, enemy).get(self.attacker, {})
                self.roll(self.attacker, "spaceCannon", mine, enemy)
        return not self.rolls

    def stage_leftover(self):
        """After space cannons at ships that only moved in: what they can't carry any more goes,
        and the rest of the action follows."""
        for color in filter(self.bot, [self.attacker]):
            if self.once("room"):
                self.crowded(color)
        if self.steps:
            return False
        if self.once("then"):
            self.steps += [{**step, "bot": step.get("bot") or self.attacker}
                           for step in self.data.get("then") or ()]
        self.over = True
        return False

    def crowded(self, color):
        docks = sum(u.kind == "Space Dock" for p in [self.space, *self.planets.values()]
                    for u in p.get(color, []))
        extra = over_capacity(self.space.get(color, []), self.stats(color), docks
                              and docks * self.seat_of(self.state, color).dock_room())
        self.remove(color, extra, why=", because no ship can carry them")
        gone = Counter(u.kind for u in extra)
        for step in self.data.get("then") or ():   # there is no room for new fighters either
            if step["do"] == "build" and gone["Fighter"] and step["units"].get("Fighter"):
                step["units"]["Fighter"] = max(0, step["units"]["Fighter"] - gone["Fighter"])

    def stage_barrage(self):
        enemy = self.defender()
        if enemy and self.fleet(self.attacker) and self.once("barrage") and not self.scar:
            for color, other in ((self.attacker, enemy), (enemy, self.attacker)):
                if any(u.kind == "Fighter" for u in self.space[other]):
                    self.roll(color, "antiFighterBarrage", count(self.fleet(color)), other)
        return not self.rolls

    def stage_space(self):
        enemy, mine = self.defender(), self.fleet(self.attacker)
        going = self.data.get("retreat")
        if enemy and mine and going and going["round"] < self.data["round"]:
            self.data["retreat"] = None
            if self.bot(going["color"]):
                self.leave(going)
            else:
                self.ask = {"to": going["color"], "text": "Retreat now: move all your ships from "
                            f"tile {self.tile} to a system next to it, and put a command token "
                            "from your reinforcements there. Then type !ok."}
            return False
        if not (enemy and mine):
            if self.data["round"] > 1 and self.once("winner"):
                winner = self.attacker if mine else enemy
                self.say(f"{winner} wins the space combat in tile {self.tile}." if winner else
                         f"Nobody has ships left in tile {self.tile}.", event=True)
            for color in filter(self.bot, list(self.space)):
                if self.once(f"room {color}"):
                    self.crowded(color)
            if self.steps:
                return False
            if not mine and not any(self.troops(p, self.attacker) for p in self.planets):
                self.over = True
                return False
            return True
        if self.data["round"] > 15:
            self.say("This space combat doesn't end. Please settle it at the table.")
            self.over = True
            return False
        if self.once("space"):
            self.say(f"Space combat in tile {self.tile}: {self.attacker} with "
                     f"{words(count(mine))} against {enemy} with {words(count(self.fleet(enemy)))}.")
        if self.before_round("spaceCombat") or self.steps:
            return False
        for color, other in ((enemy, self.attacker), (self.attacker, enemy)):
            if self.bot(color) and not self.data.get("retreat") \
                    and self.data.get("stays") != color:
                goal = self.retreat(color, other)
                if goal:
                    self.data["retreat"] = {"color": color, "to": goal["tile"],
                                            "round": self.data["round"]}
                    self.say(f"announces a retreat to tile {goal['tile']} after this round.", color)
                    if self.intercept(color, other):
                        return False
        self.roll(self.attacker, "spaceCombat", count(mine), enemy)
        self.roll(enemy, "spaceCombat", count(self.fleet(enemy)), self.attacker)
        return False

    def retreat(self, color, other, skilled=False):
        """The system that a bot retreats to, if it is likely to lose ships that are worth
        saving. Nobody retreats in the first round, before the dice have spoken. With "skilled"
        it has decided that already, and needs nothing of its own in the system."""
        mine = self.space[color]
        if not skilled and (self.data["round"] < 2 or self.cost(mine) < 3
                            or self.chance(color, other) >= .2):
            return None
        seat = self.seat_of(self.state, color)
        near, best = goals.Position(seat).near(self.system), None
        need = sum(u.kind != "Fighter" for u in ships(mine))
        for system in seat.map:
            space = system["regions"][0]["units"]
            own = any(color in r["units"] for r in system["regions"]) \
                or any(p["name"] in seat.planets for p, _ in seat.planets_in(system))
            there = sum(space.get(color, {}).get(k, 0) for k in goals.BIG_SHIPS)
            if system["tile"] in near and (own or skilled) and not set(space) - {color} \
                    and there + need <= seat.fleet_limit() \
                    and not any(w in anomalies(seat, system) for w in ("roid", "supernova")):
                if not best or own and not best[1]:
                    best = (system, own)
        return best and best[0]

    def leave(self, going):
        color = going["color"]
        left = list(self.space[color])
        extra = over_capacity(left, self.stats(color))
        staying = {u.guid for u in extra}
        self.say(f"retreats to tile {going['to']}.", color, True)
        self.remove(color, extra, why=", because no ship can carry them")
        self.steps.append({
            "do": "withdraw", "bot": color, "from": self.tile, "to": going["to"],
            "guids": sorted({u.guid for u in left} - staying),
            "text": f"Move the ships of {color} from tile {self.tile} to tile {going['to']}, and "
                    "put one of its command tokens from the reinforcements there."})

    # ---- invasion
    def shielded(self, planet):
        if any((self.stats(self.attacker).get(u.kind) or {}).get("disablePlanetaryShield")
               for u in self.fleet(self.attacker)):
            return False
        return any(not (u.kind == "PDS" and self.data.get("disable")) and (self.stats(c).get(u.kind) or {}).get("planetaryShield")
                   for c, units in self.planets[planet].items() if c and c != self.attacker
                   for u in units)

    def open_planets(self):
        """The planets here that the attacker can take, the most valuable first. The
        custodians still guard Mecatol Rex if nobody has taken them."""
        guarded = not any(p.get("custodiansPoints")
                          for p in table.as_list(self.report.get("players")))
        names = [n for n in self.planets if self.holder(n) != self.attacker
                 and not (n == MECATOL and guarded and not self.data.get("toll"))]
        return sorted(names, key=lambda n: -self.worth(n))

    def worth(self, name):
        planet = self.facts[name]
        return (planet.get("resources") or 0) + (planet.get("influence") or 0) \
            + 3 * bool(planet.get("legendary")) + 4 * (name == MECATOL)

    def plan(self):
        """How many ground forces a bot lands on each planet: {planet: pieces}. A defended
        planet can need so many that none are left for an undefended one, so this also tries
        the undefended ones first, and takes what is worth more on average."""
        names = self.open_planets()
        plans = [self.assign(names)]
        if len(plans[0][1]) < len(names):
            plans.append(self.assign(sorted(names, key=self.defended)))
        _, result = max(plans, key=lambda plan: plan[0])   # the first one if they are equal
        return self.share({name: len(units) for name, units in result.items()})

    def defended(self, name):
        return any(u.kind in ("Infantry", "Mech") or u.kind == "PDS" and self.cannons_work()
                   for c, units in self.planets[name].items() if c and c != self.attacker
                   for u in units)

    def assign(self, names):
        """Ground forces for these planets, in this order: (what that is worth on average,
        {planet: units})."""
        color = self.attacker
        left = [u for u in self.space.get(color, []) if u.kind in ("Mech", "Infantry")]
        left.sort(key=lambda u: u.kind != "Mech")
        result, hard, value = {}, [], 0
        # Undefended planets take 1 each, and defended ones as many as they need.
        for name in names:
            guard = self.guards(name)
            pds = 0 if not self.cannons_work() else sum(u.kind == "PDS" for c, units in self.planets[name].items()
                                          if c != color for u in units)
            if not guard and not pds:
                if left:
                    result[name] = [left.pop()]
                    value += self.worth(name)
                continue
            enemy = guard or next(c for c, units in self.planets[name].items()
                                  if c != color and any(u.kind == "PDS" for u in units))
            theirs = count(self.planets[name].get(enemy, []))
            for n in range(1, len(left) + 1):
                chance = ground_chance(count(left[:n]), self.stats(color), theirs,
                                       self.stats(enemy), pds)
                if chance >= .75:
                    value += chance * self.worth(name)
                    result[name], left = left[:n], left[n:]
                    hard.append(name)
                    break
            else:
                if left and chance >= .4:
                    value += chance * self.worth(name)
                    result[name], left = left, []
        # Spare forces make the hardest landing safer, or guard the best planet.
        if left and result:
            first = (hard or list(result))[0]
            result[first] = result[first] + left
        return value, result

    def share(self, sizes):
        """Which pieces land on each planet: {planet: pieces}. Every planet needs a plastic
        unit, because tokens have no color, and a token for 3 can't be split."""
        pieces, result = {}, {}
        for unit in self.space[self.attacker]:
            if unit.kind in ("Mech", "Infantry"):
                pieces.setdefault(unit.guid, []).append(unit)
        plastic = [p for p in pieces.values() if not p[0].token]
        plastic.sort(key=lambda p: p[0].kind == "Mech")
        tokens = sorted((p for p in pieces.values() if p[0].token), key=len)
        for name in sorted(sizes, key=lambda n: -sizes[n]):
            if plastic:
                result[name] = list(plastic.pop())
        for name, units in result.items():
            for pool in (tokens, plastic):
                for piece in reversed(list(pool)):
                    if len(units) + len(piece) <= sizes[name]:
                        units.extend(piece)
                        pool.remove(piece)
        for piece in tokens + plastic if result else ():
            next(iter(result.values())).extend(piece)
        return result

    def cannons_work(self):
        """Whether PDS can fire at troops that land."""
        return not self.scar and not self.data.get("disable")

    def stage_bombard(self):
        color = self.attacker
        troops = any(u.kind in ("Infantry", "Mech") for u in self.space.get(color, []))
        pds = [p for p in self.open_planets() if any(u.kind == "PDS" for c, units
               in self.planets[p].items() if c != color for u in units)]
        if troops and pds and not self.scar and self.once("disable") and self.play(
                color, "Disable", "the PDS here lose Planetary Shield and Space Cannon in this "
                "invasion", does="disable", worth=4):
            return False
        targets = [p for p in self.open_planets() if self.guards(p) and not self.shielded(p)
                   and may_bombard(self.seat, self.facts[p])]
        targets.sort(key=lambda p: -len(self.troops(p, self.guards(p))) if not self.bot(color)
                     else 0)
        guns = sum((ability(self.stats(color), u.kind, "bombardment") or {}).get("dice", 0)
                   for u in self.fleet(color))
        if targets and troops and not self.scar and guns > 1 and self.once("bunker") and self.play(
                self.guards(targets[0]), "Bunker", "-4 to each bombardment die in this invasion",
                does="bunker"):
            return False
        if targets and not self.scar and self.once("bombard") and self.fleet(color) and troops:
            self.roll(color, "bombardment", count(self.fleet(color)), self.guards(targets[0]),
                      targets[0])
        return not self.rolls

    def stage_land(self):
        color = self.attacker
        if not self.once("land"):
            return True
        waiting = [u for u in self.space.get(color, []) if u.kind in ("Infantry", "Mech")]
        if not waiting or not self.open_planets():
            return True
        if not self.bot(color):
            self.ask = {"to": color, "text": "Land your ground forces on the planets that you want "
                                             "to take, if any. Then type !ok."}
            return False
        for planet, units in self.plan().items():
            self.say(f"lands {words(count(units))} on {planet}.", color)
            self.steps.append({
                "do": "land", "bot": color, "tile": self.tile, "planet": planet,
                "guids": sorted({u.guid for u in units}),
                "text": f"Move {words(count(units))} of {color} from space to {planet}."})
        return not self.steps

    def landed(self):
        return [p for p in self.open_planets() if self.troops(p, self.attacker)]

    def stage_defense(self):
        if not self.cannons_work() or not self.once("defense"):
            return True
        for planet in self.landed():
            for color, units in self.planets[planet].items():
                if color and color != self.attacker:
                    self.roll(color, "spaceCannon", count(units), self.attacker, planet)
        for roll in self.rolls:
            roll["defense"] = True
        return not self.rolls

    def stage_ground(self):
        for planet in self.landed():
            enemy = self.guards(planet)
            if not enemy:
                continue
            mine = self.troops(planet, self.attacker)
            if self.once(f"start {planet}"):
                self.data["round"] = 1
                if self.lands_troops(planet):
                    return False
            if self.once(f"ground {planet}"):
                self.say(f"Ground combat on {planet}: {self.attacker} with {words(count(mine))} "
                         f"against {enemy} with {words(count(self.troops(planet, enemy)))}.")
            if self.data["round"] > 25:
                self.say("This ground combat doesn't end. Please settle it at the table.")
                self.over = True
                return False
            if self.before_round("groundCombat", planet) or self.steps:
                return False
            self.roll(self.attacker, "groundCombat", count(mine), enemy, planet)
            self.roll(enemy, "groundCombat", count(self.troops(planet, enemy)), self.attacker,
                      planet)
            return False
        return True

    def stage_claim(self):
        if not self.once("claim"):
            return True
        color = self.attacker
        for planet in self.landed():
            loser = self.holder(planet)
            loser = loser if loser != color else None
            structures = {c: units for c, units in self.planets[planet].items() if c and c != color}
            self.say(f"takes {planet}" + (f" from {loser}" if loser else "") + ".", color, True)
            for owner, units in structures.items():
                if units:
                    self.steps.append({
                        "do": "losses", "bot": owner, "tile": self.tile, "hurt": [],
                        "gone": dict(Counter(u.guid for u in units)), "captured": True,
                        "text": f"Remove {words(count(units))} of {owner} from {planet}."})
            self.steps.append({
                "do": "claim", "bot": color, "names": [planet], "tile": self.tile, "from": loser,
                "text": f"Put the planet card of {planet} in {color}'s area, exhausted."})
            if planet == MECATOL and self.data.get("toll"):
                self.steps += [{**step, "bot": color} for step in self.data.pop("toll")]
            gains = self.bot(color) and self.seat.rule("trade goods for a new planet")
            if gains:
                self.steps.append({
                    "do": "goods", "bot": color, "to": color, "count": gains, "commodities": False,
                    "text": f"Put {gains} trade good{'s'[:gains - 1]} from the supply on {color}'s "
                            "command sheet."})
            if loser:
                self.steps.append({
                    "do": "unflag", "bot": color, "tile": self.tile, "planet": planet,
                    "text": f"Take the owner token of {loser} off {planet}, if there is one."})
            kinds = self.facts[planet].get("trait")
            kinds = table.as_list(kinds) if isinstance(kinds, (list, dict)) else [kinds]
            if not loser and kinds[0] and self.bot(color):
                self.steps.append({
                    "do": "explore", "bot": color, "planet": planet, "trait": kinds[0],
                    "tile": self.tile, "text": f"Explore {planet}: draw a card of the {kinds[0]} "
                    "exploration deck, and do what it says."})
        return not self.steps

    def stage_end(self):
        self.say(f"The fight in tile {self.tile} is over.")
        self.over = True
        return False


def run(state, seat_of):
    return Fight(state, seat_of).run()


def under_fire(seat, o, known):
    """A move without a fight to a place where space cannons can fire at the ships. "steps" stays what
    happens if they get through, and "real" is what the script does: the cannons fire first, and only
    then come landings, production and everything else. Returns False if it isn't worth trying.
    "known" remembers the cannons at each system."""
    steps = [s for s in o["steps"] if s]
    parts = o.pop("landing", None)
    moves = [s for s in steps if s["do"] == "move"]
    tile = next((str(s["to"] if s["do"] == "move" else s["tile"]) for s in steps
                 if s["do"] in ("move", "build")), None)
    goal = next((s for s in seat.map if s["tile"] == tile), None)
    if not goal or any(s["do"] == "fight" for s in steps):
        return o
    if tile not in known:
        known[tile] = list(cannons_at(seat, goal, seat.bot).items())
    if not known[tile]:
        return o
    total = Counter({NAME_OF[k]: n for k, n in goal["regions"][0]["units"].get(seat.bot, {}).items()
                     if k in NAME_OF})
    for move in moves:
        total.update(move["units"])
    if not any(total[k] for k in SHIPS):
        return o
    cannons = [(units, stats_of(seat.report, c)) for c, units in known[tile]]
    stats = stats_of(seat.report, seat.bot)
    alive, landed, lost, _ = simulate(total, stats, {}, {}, cannons, [Counter()] if parts else ())
    whose = " and ".join(sorted(c for c, _ in known[tile]))
    odds = f"{whose} can fire space cannons at your ships there: on average you lose units worth " \
           f"{lost:.1f} resources"
    fight = {"do": "fight", "tile": tile, "text": f"Space cannons can fire at the ships of {seat.bot} "
             f"in tile {tile}: roll for them, and take the losses."}
    data = {"stage": "cannon", "round": 1}
    if parts:
        if landed < .4:
            return False
        odds = f"{landed:.0%} to get troops through; {odds}"
        first = [s for s in steps if s["do"] == "activate"]
        real = [*first, *({**m, "land": []} for m in moves),
                {**fight, "data": json.dumps({**data, "toll": [s for s in parts["toll"] if s]})}]
    else:
        last = max((i for i, s in enumerate(steps) if s["do"] in ("move", "activate")), default=-1) + 1
        real = [*steps[:last], {**fight, "data": json.dumps(
            {**data, "only": True, "then": steps[last:]})}]
    # For backup.py, which counts everything else about the move from "steps".
    return {**o, "real": real, "odds": odds, "value": o.get("value", 0) - lost}


# ---- attacks that a bot can choose

def attacks(seat, free, tools):
    """Attacks on systems where others have units or planets, the best ones first. The ships
    can come from several systems. "tools" is actions.py."""
    stats, result = stats_of(seat.report, seat.bot), []
    held = {p["name"]: color for color, planets in (seat.report.get("planets") or {}).items()
            for p in table.as_list(planets) if color != seat.bot}
    guarded = not any(p.get("custodiansPoints") for p in table.as_list(seat.report.get("players")))
    movers = {}
    for start, units in tools.starts(seat):
        goals_of = {kind: tools.reach(seat, start, kind) for kind in goals.BIG_SHIPS
                    if units[kind]}
        for kind, found in goals_of.items():
            for tile in found:
                movers.setdefault(tile, []).append((start, units, kind))
    for goal in seat.map:
        space = goal["regions"][0]
        if goal["tile"] not in movers or (seat.bot in space["commanders"] and not free):
            continue
        enemies = {c for r in goal["regions"] for c in r["units"] if c and c != seat.bot}
        wanted = [(p, region) for p, region in seat.planets_in(goal)
                  if p["name"] not in seat.planets and (p["name"] != MECATOL or not guarded)
                  and "DMZ" not in region["tokens"]]
        if not enemies and not any(p["name"] in held or r["owner"] not in (None, seat.bot)
                                   for p, r in wanted):
            continue
        fleets = [c for c in space["units"] if c != seat.bot
                  and any(space["units"][c].get(k) for k in (*goals.BIG_SHIPS, "ftr"))]
        if len(fleets) > 1:
            continue
        found = attack_groups(seat, goal, movers[goal["tile"]], stats, bool(wanted), tools)
        for moves in found:
            entry = rate_attack(seat, goal, moves, stats, fleets, wanted, held, free, tools)
            if entry:
                result.append(entry)
    result.sort(key=lambda pair: -pair[0])
    return [o for _, o in result[:10]]


def attack_groups(seat, goal, movers, stats, wanted, tools):
    """A small and a large group of ships that can go to a system: lists of (start, units)."""
    limit = seat.fleet_limit() - sum(goal["regions"][0]["units"].get(seat.bot, {}).get(k, 0)
                                     for k in goals.BIG_SHIPS)

    def strength(kind):
        values = stats.get(NAME_OF[kind], {})
        fight = values.get("spaceCombat") or {}
        return (fight.get("dice") or 0) * (11 - (fight.get("hit") or 10)) \
            * (2 if values.get("sustainDamage") else 1) + .1 * COST[NAME_OF[kind]]
    pool = [(start, units, kind) for start, units, kind in movers for _ in range(units[kind])]
    pool.sort(key=lambda m: -strength(m[2]))
    troops = any(units["inf"] + units["mech"] > 1 for _, units, _ in movers)
    # The best transport comes along if there is something to land and someone to carry.
    if wanted and troops:
        carrier = max((m for m in pool if m[1]["inf"] + m[1]["mech"] > 1),
                      key=lambda m: stats.get(NAME_OF[m[2]], {}).get("capacity") or 0, default=None)
        if carrier:
            pool.remove(carrier)
            pool.insert(0, carrier)
    result = []
    for size in sorted({min(limit, len(pool)), min(limit, (len(pool) + 1) // 2), min(limit, 1)}):
        if size < 1:
            continue
        groups = {}
        for start, units, kind in pool[:size]:
            groups.setdefault(start["tile"], (start, units, Counter()))[2][kind] += 1
        moves = []
        for start, units, chosen in groups.values():
            room = sum((stats.get(NAME_OF[k], {}).get("capacity") or 0) * n
                       for k, n in chosen.items())
            mechs = min(room, units["mech"]) if wanted else 0
            men = min(room - mechs, tools.spare_infantry(seat, start, units)) if wanted else 0
            wings = min(room - mechs - men, max(0, units["ftr"]))
            moves.append((start, {**chosen, "mech": mechs, "inf": men, "ftr": wings}))
        result.append(moves)
    return result


def rate_attack(seat, goal, moves, stats, fleets, wanted, held, free, tools):
    total = Counter()
    for _, units in moves:
        total.update({NAME_OF[k]: n for k, n in units.items() if n})
    space = goal["regions"][0]["units"]
    total.update({NAME_OF[k]: n for k, n in space.get(seat.bot, {}).items() if k in NAME_OF})
    enemy = fleets[0] if fleets else None
    theirs = {NAME_OF[k]: n for k, n in space.get(enemy, {}).items() if k in NAME_OF}
    landing, rows = total["Infantry"] + total["Mech"], []
    for planet, region in wanted if landing else ():
        owner = NEUTRAL if region["units"].get(NEUTRAL) else held.get(planet["name"]) \
            or region["owner"] or next((c for c in region["units"] if c != seat.bot), None)
        guard = Counter({NAME_OF[k]: n for k, n in region["units"].get(owner, {}).items()
                         if k in NAME_OF})
        if owner and not guard and goal["tile"] == str((seat.report.get("homes") or {}).get(owner)):
            guard.update({k: n for k, n in theirs.items() if k not in SHIPS})
        rows.append((planet, owner, guard))
    rows.sort(key=lambda r: (r[1] is None, -(r[0]["resources"] + r[0]["influence"])
                             + 2 * r[2].get("Infantry", 0)))
    main = rows[0] if rows else None
    if not fleets and not main:
        return None   # nothing to fight or take
    other = enemy or main[1]
    if enemy and main and main[1] not in (None, enemy):
        other = enemy   # the values of the fleet matter most
    cannons = [(units, stats_of(seat.report, color)) for color, units
               in cannons_at(seat, goal, seat.bot).items()]
    nebula = 1 if "nebula" in anomalies(seat, goal) else 0
    if main and not may_bombard(seat, main[0]):
        stats = without_bombardment(stats)
    won, taken, lost, killed = simulate(total, stats, theirs, stats_of(seat.report, other), cannons,
                                        [main[2]] if main else (), nebula)
    if won < .4 or (not fleets and taken < .4):
        return None
    names = [p["name"] for p, _, _ in rows][:landing]
    value = killed - lost + taken * (sum(rows[0][0][k] for k in ("resources", "influence")) + 3
                                     if main else 0)
    whom = sorted({c for c in [enemy, *(r[1] for r in rows)] if c}
                  | {c for r in goal["regions"] for c in r["units"] if c and c != seat.bot})
    origin = " and ".join(f"{tools.count_text(units)} from {tools.names_of(seat, start)}"
                          for start, units in moves)
    steps = [tools.move_step(seat, start, goal, units) for start, units in moves]
    activation = None if free else tools.activate(seat, goal)
    hint, worth = "", 0
    if won > 0:
        # What it would do for the objectives if all goes well.
        rated = tools.rate(seat, {"steps": [s for s in (activation, *steps, {
            "do": "claim", "names": names[:1]} if names else None) if s]})
        hint, worth = rated["scoring"], rated["worth"]
    odds = [f"{won:.0%} to win in space"] if fleets else ["no ships defend it"]
    if main:
        odds.append(f"{taken:.0%} to take {main[0]['name']} {main[0]['resources']}/"
                    f"{main[0]['influence']}")
    odds.append(f"on average you lose units worth {lost:.1f} and destroy ships worth {killed:.1f} "
                "resources")
    if cannons:
        odds.append("space cannons will fire at your ships")
    return value + 4 * worth, {
        "value": value,   # for backup.py
        "action": f"tactical action: move {origin} to {tools.names_of(seat, goal)} and attack "
                  f"{' and '.join('the neutral units' if c == NEUTRAL else c for c in whom)}",
        "odds": "; ".join(odds), "scoring": f"If you win: {hint}" if hint else "", "todo": [],
        "steps": [s for s in (activation, *steps, {
            "do": "fight", "tile": goal["tile"], "text": f"Fight the battle in tile "
            f"{goal['tile']} for {seat.bot}."}) if s]}
