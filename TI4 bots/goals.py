"""How close a player is to each objective, and what a move does for that.

overview(state, bot) is the "scoring" part of what the LLM sees: the race to the last victory
point, the bot's progress on every objective it can still score, and what rivals could score.
hint(seat, steps) says which objectives a move brings closer. Progress on a bot's own secret
objectives must never get into the chat, so hints stay apart from the text of the move.

"seat" is a Seat from actions.py. What each objective needs is in conditions.py, and how it is
counted in position.py. Objectives in conditions.UNSURE may be further along.
"""
import copy
from collections import Counter

import cards
import conditions
import table
from conditions import COSTS, UNSURE
from position import BIG_SHIPS, KINDS, MECATOL, PIECES, Position, foreign_notes, fragments  # noqa


def entry(name, section):
    """The fields of an objective: its real name, its kind or phase, and so on."""
    return next((line.split("|") for where, line in cards.ENTRIES.get(cards.key(name), [])
                 if where == section), None)


def progress(seat, name, position=None):
    """(what it has, what it needs, what is counted), or None if we can't count it."""
    fields = entry(name, "public_objectives") or entry(name, "secret_objectives")
    rule = conditions.OBJECTIVES.get(cards.key(fields[0])) if fields else None
    if not rule or not seat.map:
        return None
    need, what, count = rule
    have = count(position or Position(seat))
    if have is None:
        return None
    return have, len(seat.others) if need is conditions.ALL_RIVALS else need, what


def scored(seat):
    """What this player has scored. The mod also lists secrets that are still in a hand."""
    return {cards.key(n) for n in table.as_list(seat.player.get("objectives"))} \
        - {cards.key(n) for n in seat.hand}


def public_goals(seat):
    """The face-up public objectives that this player can still score."""
    done = scored(seat)
    names = [n for deck, found in (seat.report.get("objectives") or {}).items()
             if deck in ("Public Objectives I", "Public Objectives II")
             for n in table.as_list(found)]
    return [n for n in dict.fromkeys(names)
            if cards.key(n) not in done and entry(n, "public_objectives")]


def secret_goals(seat):
    return [n for n in dict.fromkeys(seat.hand) if entry(n, "secret_objectives")]


def holds_home(seat):
    """Without all planets of its home system, a player scores no public objective. None if
    we can't tell."""
    if any(word in seat.faction.lower() for word in ("saar", "crimson")):
        return True   # their rules are different
    home = str((seat.report.get("homes") or {}).get(seat.bot))
    planets = table.as_list(table.systems_of(seat.report).get(home, {}).get("planets"))
    if not planets or seat.hint:
        return None
    return all(p["name"] in seat.planets for p in planets)


def meets(seat, name):
    """True, False, or None if a person has to check it."""
    found = progress(seat, name)
    if found is None or seat.hint:
        return None
    if found[0] >= found[1]:
        return True
    return None if cards.key(entry(name, "public_objectives")[0]
                             if entry(name, "public_objectives") else name) in UNSURE else False


def goal_text(seat, name, position):
    public = entry(name, "public_objectives")
    fields = public or entry(name, "secret_objectives")
    kind = f"public, {fields[2]} VP" if public else f"your secret, 1 VP, {fields[1]} phase"
    found = progress(seat, name, position)
    if not found:
        return 0, f"{fields[0]} ({kind}): {fields[-1]} Check this one yourself."
    have, need, what = found
    share = min(1, have / need) if need else 1
    unsure = " or more" if cards.key(fields[0]) in UNSURE and have < need else ""
    state = "MET NOW" if have >= need else "not met"
    return share, f"{fields[0]} ({kind}): {state}, {have}{unsure} of {need} {what}"


def overview(state, bot, seat_of):
    """The race and the bot's own chances. "seat_of" makes the Seat of a color. About rivals it
    says only what everyone can see."""
    seat = seat_of(state, bot)
    if not seat.player:
        return None
    position, target = Position(seat), seat.report.get("scoreboard") or 10
    points = {p["color"]: p.get("score") or 0 for p in table.as_list(seat.report.get("players"))
              if p["color"] in state["players"]}
    own = points.get(bot, 0)
    mine = sorted((goal_text(seat, n, position) for n in public_goals(seat) + secret_goals(seat)),
                  key=lambda pair: -pair[0])
    result = {
        "race": f"First to {target} VP wins. You have {own} and need {max(0, target - own)} more. "
                + "Standing: " + ", ".join(f"{c} {n}" for c, n in sorted(
                    points.items(), key=lambda pair: -pair[1])) + ".",
        "your_objectives": [text for _, text in mine]}
    home = holds_home(seat)
    if home is False:
        result["warning"] = ("You don't control all planets of your home system, so you can't "
                             "score any public objective until you do.")
    if MECATOL in seat.planets:
        result["mecatol_rex"] = "You control it: Imperial gives you 1 VP."
    locked = table.attempt("the leaders", conditions.progress_of_leaders, state, seat)
    if locked:
        result["locked_leaders"] = locked
    rivals = {}
    for color in seat.others:
        other = seat_of(state, color)
        ready = [entry(n, "public_objectives") for n in public_goals(other) if meets(other, n)] \
            if other.player and holds_home(other) is not False else []
        notes = ["holds Mecatol Rex"] if MECATOL in other.planets else []
        notes += ["meets " + ", ".join(f"{f[0]} ({f[2]} VP)" for f in ready)] if ready else []
        if target - points.get(color, 0) <= 3:
            notes.append(f"DANGER, needs only {target - points.get(color, 0)} VP to win")
        if notes:
            rivals[color] = "; ".join(notes)
    if rivals:
        result["rivals"] = rivals
    return result


def ready_to_score(seat):
    """Public objectives that this player meets now, for !table. Nothing secret."""
    if not seat.player or holds_home(seat) is False:
        return []
    return [entry(n, "public_objectives")[0] for n in public_goals(seat) if meets(seat, n)]


# ---- scoring

def price(seat, name):
    """What it takes to pay for an objective: (planets to exhaust, trade goods, command tokens
    by pool), or None if the player can't. Planets go first, because they are ready again after
    the status phase."""
    resources, influence, goods, tokens = COSTS.get(cards.key(name), (0, 0, 0, 0))
    ways = {(0, 0): ()}
    for planet, values in seat.ready.items():
        for (r, i), used in list(ways.items()):
            for new in ((min(resources, r + values["resources"]), i),
                        (r, min(influence, i + values["influence"]))):
                if new != (r, i) and (new not in ways or len(used) + 1 < len(ways[new])):
                    ways[new] = (*used, planet)
    (r, i), used = min(ways.items(), key=lambda way: (-sum(way[0]), len(way[1])))
    goods += resources + influence - r - i
    pools = {pool: seat.pools.get(pool) or 0 for pool in ("tactics", "strategy")}
    first = min(tokens, pools["tactics"])
    if goods > seat.goods or tokens - first > pools["strategy"]:
        return None
    return used, goods, {"tactics": first, "strategy": tokens - first}


def met(seat, name):
    found = progress(seat, name)
    return bool(found) and found[0] >= found[1]


# ---- what a move changes

def after(seat, steps):
    """The seat as it will be after these steps. The real one stays as it is."""
    new = copy.copy(seat)
    new.planets, new.ready, new.pools = dict(seat.planets), dict(seat.ready), dict(seat.pools)
    new.techs, new.map = set(seat.techs), list(seat.map)
    where = {p["name"]: (tile, p) for tile, s in table.systems_of(seat.report).items()
             for p in table.as_list(s.get("planets"))}

    def change(tile, units, sign, planet=None):
        for i, system in enumerate(new.map):
            if system["tile"] != str(tile):
                continue
            system = new.map[i] = copy.deepcopy(system)
            names = [p["name"] for p, _ in seat.planets_in(system)]
            first = names.index(planet) + 1 if planet in names else 0
            regions = [system["regions"][first], *system["regions"]] \
                if first < len(system["regions"]) else system["regions"]
            for name, count in units.items():
                kind = KINDS[name]
                if sign > 0:
                    # Ships always go in space, and ground forces and structures on the planet.
                    spot = system["regions"][0] if kind in BIG_SHIPS or kind == "ftr" else regions[0]
                    mine = spot["units"].setdefault(seat.bot, {})
                    mine[kind] = mine.get(kind, 0) + count
                    continue
                for region in system["regions"]:
                    mine = region["units"].get(seat.bot, {})
                    gone = min(count, mine.get(kind, 0))
                    if gone:
                        count -= gone
                        mine[kind] -= gone
                        if not mine[kind]:
                            del mine[kind]
                        if not mine:
                            del region["units"][seat.bot]
            return

    for step in steps:
        do = step["do"]
        if do == "claim":
            for name in step["names"]:
                if name in where:
                    tile, facts = where[name]
                    new.planets[name] = {**facts, "tile": tile, "tech": facts.get("tech")}
        elif do == "move":
            change(step["from"], step["units"], -1)
            landed = Counter()
            for l in step["land"]:
                landed[l["unit"]] += l["count"]
            space = {n: c - landed[n] for n, c in step["units"].items()}
            change(step["to"], {n: c for n, c in space.items() if c}, 1)
            for l in step["land"]:
                change(step["to"], {l["unit"]: l["count"]}, 1, l["planet"])
        elif do == "build":
            change(step["tile"], step["units"], 1, step["planet"])
        elif do == "remove":
            change(step["tile"], {step["unit"]: 1}, -1, step["planet"])
        elif do == "strike" and step["color"] == seat.bot:
            change(step["tile"], step["units"], -1, step["planet"])
        elif do == "technology":
            new.techs.add(cards.key(step["name"]))
        elif do in ("tokens", "spread"):
            for pool in ("tactics", "fleet", "strategy"):
                old = 0 if do == "spread" else new.pools.get(pool) or 0
                new.pools[pool] = old + step[pool]
        elif do in ("spend", "activate"):
            pool = step.get("pool", "strategy") if do == "spend" else "tactics"
            new.pools[pool] = (new.pools.get(pool) or 0) - 1
        elif do == "planets":
            for name in step["names"]:
                if step["down"]:
                    new.ready.pop(name, None)
                elif name in new.planets:
                    new.ready[name] = new.planets[name]
        elif do == "pay" and not step.get("commodities"):
            new.goods -= step["count"]
        elif do == "goods" and step["to"] == seat.bot and not step["commodities"]:
            new.goods += step["count"]
        elif do == "convert":
            new.goods += step["count"]
    return new


def changes(seat, steps, but=()):
    """(how much these steps help, what they change), for this player's own objectives. Leave
    out those in "but", such as the ones that are just being scored."""
    names = public_goals(seat) + secret_goals(seat)
    if not hasattr(seat, "before"):
        position = Position(seat)
        position.near(position.systems[0]) if position.systems else None
        seat.before = {n: progress(seat, n, position) for n in names}
    new = after(seat, steps)
    position, value, texts = Position(new), 0, []
    for name in names:
        if name in but:
            continue
        old, now = seat.before[name], progress(new, name, position)
        if not old or not now:
            continue
        have, need, _ = old
        fields = entry(name, "public_objectives") or entry(name, "secret_objectives")
        points = int(fields[2]) if entry(name, "public_objectives") else 1
        was, will = min(have, need), min(now[0], need)
        if will > was:
            value += points * (will - was) / need + points * (will == need)
            texts.append(f"{fields[0]} {was} to {will} of {need}" + (" = MET" * (will == need)))
        elif was == need > will:   # smaller steps back would only distract
            value -= 2 * points
            texts.append(f"BREAKS {fields[0]}, {will} of {need} left")
    return value, "; ".join(texts)


def hint(seat, steps):
    found = table.attempt("the effect of a move on objectives", changes, seat, steps)
    return found[1] if found else ""
