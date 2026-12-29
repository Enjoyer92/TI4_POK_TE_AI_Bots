"""What a bot can build, and moves of ships and troops to its own systems: to defend them, to gather
a fleet, or to load new units. They can be followed by production in the same action.

builds(seat, system) lists what can be produced now. There can be thousands of ways, so it picks a
few that differ: for fighting in space, for the ground, and with each kind of large unit, once with
the planets alone and once with all trade goods too.
gatherings(seat, free) lists the moves.
"""
import functools
from collections import Counter

import actions
import cards
import combat
import goals
import table
import threats

# The kinds of units: name, cost, units for that, and the short name on the map.
KINDS = (("carrier", 3, 1, "CV"), ("dreadnought", 4, 1, "DN"), ("cruiser", 2, 1, "CR"),
         ("destroyer", 1, 1, "DD"), ("flagship", 8, 1, "FS"), ("war sun", 12, 1, "WS"),
         ("mech", 2, 1, "mech"), ("infantry", 1, 2, "inf"), ("fighters", 1, 2, "ftr"))
ORDER = [k[3] for k in KINDS]
MOST = {"CV": 2, "DN": 3, "CR": 3, "DD": 3, "FS": 1, "WS": 2, "mech": 3, "inf": 4, "ftr": 4}
GROUND = ("inf", "mech")
# What the units are worth for a purpose. The number is for one unit, or for a pair of the last two.
PURPOSES = {
    "all": {"CV": 3.1, "DN": 4.2, "CR": 2.05, "DD": 1.05, "FS": 8, "WS": 12.5, "mech": 2.1,
            "inf": 1.1, "ftr": 1.1},
    "space": {"CV": 1.5, "DN": 4.4, "CR": 2.1, "DD": 1.1, "FS": 8.6, "WS": 14, "mech": .5,
              "inf": .2, "ftr": 1.2},
    "ground": {"CV": 1, "DN": 1, "CR": .5, "DD": .3, "FS": 2, "WS": 4, "mech": 2.6, "inf": 1.3,
               "ftr": .2}}
MOST_BUILDS = 14
SAFER = .15        # how much a move has to lower a danger to count as defense


# ---- production

def producers(seat, system):
    """The bot's units with Production here: (planet or None in space, how much, kind)."""
    if "scar" in combat.anomalies(seat, system):
        return []
    known = (seat.report.get("unit_stats") or {}).get(seat.bot) or {}
    faction = seat.faction.lower()

    def rate(kind, planet):
        value = (known.get(combat.NAME_OF.get(kind)) or {}).get("production")
        if kind == "SD" and not isinstance(value, (int, float)):
            value = -4 if seat.has("Space Dock II") else -2
        if kind == "SD" and any(word in faction for word in ("saar", "raith")):
            value = 7 if seat.has("Floating Factory II") or seat.has("Dimensional Tear II") else 5
        if not isinstance(value, (int, float)):
            return 0
        # The mod writes "the planet's resources + 2" as -2.
        return value if value > 0 else (planet["resources"] if planet else 0) - value
    found, own = [], [(p, r) for p, r in seat.planets_in(system) if p["name"] in seat.planets]
    best = max((p for p, _ in own), key=lambda p: p["resources"], default=None)
    for planet, region in own:
        for kind, n in region["units"].get(seat.bot, {}).items():
            found += [(planet, rate(kind, planet), kind)] * n
    for kind, n in system["regions"][0]["units"].get(seat.bot, {}).items():
        # Structures that the mod put next to the planets at the start count as being on them.
        planet = best if kind in ("SD", "PDS") and "saar" not in faction else None
        if kind in ("SD", "PDS") and not planet and "saar" not in faction:
            continue
        found += [(planet, rate(kind, planet), kind)] * n
    return [f for f in found if f[1] > 0]


@functools.lru_cache(200)
def combinations(budget, limit, troops, ships, fighters, left, prices):
    """All (cost, numbers of units) that keep to the limits. "troops" is how many ground forces can
    be made, "ships" how many the fleet limit allows, "fighters" the room for them, and "left" and
    "prices" (cost, units for that, capacity) belong to ORDER."""
    result = []

    def more(i, cost, made, soldiers, fleet, room, counts):
        if i == len(ORDER):
            if made and counts[-1] * prices[-1][1] <= room:
                result.append((cost, tuple(counts)))
            return
        kind, (price, size, capacity) = ORDER[i], prices[i]
        ground, ship = kind in GROUND, kind in actions.SHIPS
        for n in range(MOST[kind] + 1):
            if n and (cost + n * price > budget or made + n * size > limit or n * size > left[i]
                      or ground and soldiers + n * size > troops or ship and fleet + n > ships):
                break
            more(i + 1, cost + n * price, made + n * size, soldiers + n * size * ground,
                 fleet + n * ship, room + n * capacity, [*counts, n])
    more(0, 0, 0, 0, 0, fighters, [])
    return result


def picks(found, levels):
    """A few of these ways that differ from each other, the most useful first."""
    def worth(counts, purpose):
        return sum(n * PURPOSES[purpose][kind] for kind, n in zip(ORDER, counts))
    chosen = []

    def take(ways, purpose="all"):
        best = max(ways, key=lambda w: (worth(w[1], purpose), -w[0]), default=None)
        if best and best not in chosen:
            chosen.append(best)
    for level in levels:
        ways = [w for w in found if w[0] <= level]
        for purpose in PURPOSES:
            take(ways, purpose)
        for kind in ("CV", "DN", "FS", "WS", "mech"):
            take([w for w in ways if w[1][ORDER.index(kind)]])
    # And a few small ones, for a bot that wants to keep its planets for something else.
    for kind in ("inf", "DD", "mech", "ftr", "CR", "DN", "FS", "CV"):
        take([w for w in found if sum(w[1]) == 1 and w[1][ORDER.index(kind)]])
    return chosen[:MOST_BUILDS]


def said(number):
    """For example "1 carrier, 4 infantry"."""
    names = {k[3]: k[0] for k in KINDS}
    return ", ".join(f"{n} {names[kind]}" if kind in ("inf", "ftr")
                     else f"{n} {names[kind]}{'s'[:n - 1]}" for kind, n in number.items() if n)


def builds(seat, system, most=MOST_BUILDS, only=None):
    """What the bot can produce in this system now: (cost, words, steps). "only" are the
    producers that may be used, if not all."""
    made_by = only or producers(seat, system)
    if not made_by:
        return []
    space = system["regions"][0]["units"]
    mine, faction = space.get(seat.bot, {}), seat.faction.lower()
    limit = sum(n for _, n, _ in made_by)
    # The Arborec's space docks can't make infantry.
    makes = [f for f in made_by if not (f[2] == "SD" and "arborec" in faction)]
    here = [p for p, _ in seat.planets_in(system) if p["name"] in seat.planets]
    planet = max((p for p, _, _ in makes if p), key=lambda p: p["resources"], default=None) \
        or max(here, key=lambda p: p["resources"], default=None)
    troops = sum(n for _, n, _ in makes) if planet else 0
    ships = max(0, seat.fleet_limit() - sum(mine.get(kind, 0) for kind in actions.SHIPS))
    room = {kind: actions.ship_values(seat, kind)[1] for kind in actions.ALL_SHIPS}
    docks = sum(kind == "SD" for _, _, kind in made_by)
    fighters = docks * seat.dock_room() + sum(mine.get(k, 0) * n for k, n in room.items()) \
        - mine.get("ftr", 0)
    if set(space) - {seat.bot}:
        others = [c for c in space if c != seat.bot
                  and any(space[c].get(k) for k in (*actions.SHIPS, "ftr"))]
        if others and not any(mine.get(k) for k in (*actions.SHIPS, "ftr")):
            ships, fighters = 0, 0   # a blockade
    each = seat.rule("infantry or fighters for 1 resource")
    war_suns = seat.techs & actions.WAR_SUNS or "muaat" in faction
    prices, left = [], []
    for _, cost, size, kind in KINDS:
        size = each if size > 1 else size
        cost = 10 if kind == "WS" and seat.has("Prototype War Sun II") else cost
        prices.append((cost, size, room.get(kind, 0)))
        left.append(max(0, seat.left(kind)) if kind != "WS" or war_suns else 0)
    cheaper = 1 if seat.has("Sarween Tools") else 0
    planets = min(24, sum(p["resources"] for p in seat.ready.values()) + cheaper)
    budget = min(24, planets + seat.goods)
    found = combinations(budget, limit, troops, ships, max(0, fighters), tuple(left), tuple(prices))
    keeps_law = [c for c in table.as_list(seat.report.get("open"))
                 if c["color"] == seat.bot and cards.key(c["name"]) in seat.held
                 and cards.key(c["name"]) == cards.key("Prophecy of Ixth")]
    result = []
    for cost, counts in picks(found, dict.fromkeys((budget, planets))):
        number = {kind: n * prices[i][1] for i, (kind, n) in enumerate(zip(ORDER, counts)) if n}
        steps = actions.pay(seat, max(0, cost - cheaper))
        if steps is not None:
            lost = [actions.put(seat.bot, c, "discard") for c in keeps_law
                    if number.get("ftr", 0) < 2]
            words = said(number) + " and discard the law Prophecy of Ixth" * bool(lost)
            result.append((cost, words, [*steps, actions.place(
                seat, system, number, planet["name"] if planet else None), *lost]))
    return result[:most]


def cost_text(cost, steps):
    paid = actions.payment_text(steps)
    return f"for {cost} resource{'s'[:cost - 1]}" + (f" ({paid})" if paid else "")


def defended(seat, danger, o, goal):
    """The same option with "defends" and its value, if it makes it harder to take a planet of the
    bot in this system."""
    o = {k: v for k, v in o.items() if k not in ("defends", "value")}
    now = danger.at(seat, goal["tile"])
    if not now or now[0] < threats.SHOWN:
        return o
    then = danger.at(goals.after(seat, [s for s in o["steps"] if s]), goal["tile"])
    less = now[0] - (then[0] if then else 0)
    if less < SAFER:
        return o
    own = [p for p, _ in seat.planets_in(goal) if p["name"] in seat.planets]
    what = now[2] or " and ".join(p["name"] for p in own) or "the system"
    worth = sum(p["resources"] + p["influence"] for p in own) + 8 * (goal["tile"] == danger.home)
    return {**o, "value": less * worth, "defends":
            f"{now[1]}'s chance to take {what} goes from {threats.shown(now[0])} to "
            f"{threats.shown(now[0] - less)}"}


def options(seat, free):
    danger = threats.Danger(seat.state, seat)
    return productions(seat, free, danger) + gatherings(seat, free, danger)


def productions(seat, free, danger):
    """Tactical actions that only produce."""
    result = []
    for system in seat.map:
        if seat.bot in system["regions"][0]["commanders"] and not free \
                or sum(n for _, n, _ in producers(seat, system)) < 3:
            continue   # a command token for 1 or 2 units is a waste
        at = "at the space dock in" if any(k == "SD" for _, _, k in producers(seat, system)) \
            else "in"
        for cost, words, steps in builds(seat, system):
            result.append(defended(seat, danger, actions.option(
                f"tactical action: produce {words} {at} {actions.names_of(seat, system)} "
                f"{cost_text(cost, steps)}. Ships there can't move for the rest of the round",
                [None if free else actions.activate(seat, system), *steps]), system))
    return result


def and_produce(seat, o, tile, most=3):
    """The same move to a system, with production there at the end of the same action."""
    later = goals.after(seat, [s for s in o["steps"] if s])
    later.before = None
    del later.before
    system = next((s for s in later.map if s["tile"] == tile), None)
    result = []
    for cost, words, steps in builds(later, system)[:most] if system else ():
        paid, steps = cost_text(cost, steps), [s for s in (*o["steps"], *steps) if s]
        result.append({**o, "action": f"{o['action']}, and then produce {words} there "
                       f"{paid}", "steps": steps, "scoring": goals.hint(seat, steps)})
    return result


# ---- moves to own systems

def open_to(seat, system, free):
    """Whether the bot can activate a system in which nobody else has units."""
    return not system["hyperlane"] and (free or seat.bot not in system["regions"][0]["commanders"]) \
        and not any(set(r["units"]) - {seat.bot} for r in system["regions"])


def movers_of(seat):
    """tile -> the ships that can get there: (start, units there, kind)."""
    found = {}
    for start, units in actions.starts(seat):
        for kind in goals.BIG_SHIPS:
            for tile in actions.reach(seat, start, kind) if units[kind] else ():
                found.setdefault(tile, []).append((start, units, kind))
    return found


def moved(seat, goal, moves, land_on, reason, free):
    """One tactical action that brings these ships to a system of the bot."""
    steps = []
    for start, units in moves:
        units = {k: n for k, n in units.items() if n}
        land = [(land_on, units[kind], kind) for kind in GROUND if units.get(kind)] \
            if land_on else ()
        steps.append(actions.move_step(seat, start, goal, units, land))
    origin = " and ".join(f"{actions.count_text(units)} from {actions.names_of(seat, start)}"
                          for start, units in moves)
    return actions.option(
        f"tactical action: move {origin} to {actions.names_of(seat, goal)}{reason}",
        [None if free else actions.activate(seat, goal), *steps])


def strength(units):
    return sum(combat.COST.get(combat.NAME_OF.get(k), 0) * n for k, n in units.items())


def gatherings(seat, free, danger):
    """Moves of ships and troops to systems where nobody else is: to defend a planet, to gather a
    fleet near a target, or to come back to a space dock and produce there."""
    stats, movers = combat.stats_of(seat.report, seat.bot), movers_of(seat)
    guards, fleets, loads = [], [], []
    for goal in seat.map:
        tile = goal["tile"]
        if tile not in movers or not open_to(seat, goal, free):
            continue
        own = [(p, r) for p, r in seat.planets_in(goal) if p["name"] in seat.planets]
        now = danger.at(seat, tile) if own else None
        if now and now[0] >= threats.SHOWN:
            weakest = now[2] or min(own, key=lambda x: sum(x[1]["units"].get(seat.bot, {})
                                                           .values()))[0]["name"]
            plain, produce = [], []
            for moves in combat.attack_groups(seat, goal, movers[tile], stats, True, actions):
                o = moved(seat, goal, moves, weakest, " to guard your planets there", free)
                plain.append(o)
                produce += and_produce(seat, o, tile, 6)
            for found in (plain, produce):
                found = [o for o in (defended(seat, danger, o, goal) for o in found)
                         if "defends" in o]
                # The first ones have fewer ships. More ships have to do clearly better.
                found.sort(key=lambda o: -round(o["value"], 0))
                guards += [(o["value"], tile, o) for o in found[:2]]
        groups = combat.attack_groups(seat, goal, movers[tile], stats, False, actions)
        if not groups:
            continue
        target = near_target(seat, goal)
        before = strength({k: n for k, n in goal["regions"][0]["units"].get(seat.bot, {}).items()
                           if k in (*goals.BIG_SHIPS, "ftr")})
        new = sum(strength(units) for _, units in groups[-1])
        ships = sum(n for _, units in groups[-1] for k, n in units.items() if k in goals.BIG_SHIPS)
        if target and before + new >= 6 and ships > 1:
            # Troops come along here, because the next step is an attack or a landing.
            full = combat.attack_groups(seat, goal, movers[tile], stats, True, actions)[-1]
            o = moved(seat, goal, full, None, f" to gather a fleet {target}", free)
            fleets.append((before + new, tile, {**o, "value": 1 + (before + new) / 8}))
        if sum(n for _, n, _ in producers(seat, goal)) >= 3:
            back = [m for m in movers[tile] if m[2] == "CV" and not m[1]["inf"] + m[1]["mech"] > 1]
            for some in (back, movers[tile]):
                for moves in combat.attack_groups(seat, goal, some, stats, False, actions)[-1:] \
                        if some else ():
                    o = moved(seat, goal, moves, None, "", free)
                    if o["action"] not in [x["action"] for _, _, x in loads]:
                        loads.append((sum(strength(u) for _, u in moves), tile, o))
    result = []
    guards.sort(key=lambda f: -f[0])
    result += [o for _, _, o in guards[:8]]
    for _, tile, o in sorted(fleets, key=lambda f: -f[0])[:3]:
        result += [o, *and_produce(seat, o, tile, 2)]
    for _, tile, o in sorted(loads, key=lambda f: -f[0])[:4]:
        result += and_produce(seat, o, tile)
    names = set()
    return [o for o in result if not (o["action"] in names or names.add(o["action"]))]


def near_target(seat, goal):
    """What a fleet here would be next to, in words that everyone may hear, or an empty text."""
    near = goals.Position(seat).near(goal)
    for system in seat.map:
        if system["tile"] in near:
            names = [p["name"] for p, _ in seat.planets_in(system)]
            if goals.MECATOL in names and goals.MECATOL not in seat.planets:
                return "next to Mecatol Rex"
    for system in seat.map:
        if system["tile"] in near:
            for planet, region in seat.planets_in(system):
                owner = region["owner"] or next(
                    (c for c in region["units"] if c != seat.bot), None)
                if owner in seat.others:
                    return f"next to {owner}"
    return ""
