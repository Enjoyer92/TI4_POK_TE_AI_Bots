"""Where a bot puts the Ingress Tokens when it brings the Fracture into play.

The rules: after a breakthrough roll, 3 systems for each of the breakthrough's 2 synergy colors,
with a technology specialty of that color. After anything else, or without a synergy, 4 systems
whose planets have different specialties. Then 1 more at Thunder's Edge, or at Mecatol Rex while
that isn't on the map. There is never more than 1 in a system.
"""
import cards
import goals
import table

LETTERS = {"blue": "B", "green": "G", "red": "R", "yellow": "Y"}
FACILITIES = {"Biotic Facility": "G", "Cybernetic Facility": "Y", "Propulsion Facility": "B",
              "Warfare Facility": "R"}
MOST = 6   # tokens that the colors can give, without the last one


def specialties(seat, system):
    """The colors of the technology specialties in a system."""
    found = set()
    for planet, region in seat.planets_in(system):
        tech = planet.get("tech")
        if tech:
            names = table.as_list(tech) if isinstance(tech, (list, dict)) else [tech]
            found |= {LETTERS[t] for t in names if t in LETTERS}
        else:   # on a planet that already has one, a facility gives something else
            found |= {FACILITIES[t] for t in region["tokens"] if t in FACILITIES}
    return found


def worth(seat, position, owners, system):
    """How much an ingress here helps the bot: it wants to be close itself, and others far."""
    def present(s):
        colors = {c for r in s["regions"] for c in (*r["units"], r["owner"]) if c}
        colors |= {owners.get(p["name"]) for p, _ in seat.planets_in(s)} - {None}
        return seat.bot in colors, bool(colors - {seat.bot, table.NEUTRAL})
    near = position.near(system)
    around = [present(s) for s in position.systems if s["tile"] in near]
    mine, others = present(system)
    home = next((s for s in position.systems if s["tile"] == position.home), None)
    away = 0
    if home:
        x, y = abs(home["x"] - system["x"]), abs(home["y"] - system["y"])
        away = max(x, (x + y) / 2)
    return 5 * mine - 4 * others + sum(m for m, _ in around) - sum(o for _, o in around) - away / 10


def fits(chosen, colors, each):
    """Whether every chosen system can stand for one of its colors, with at most "each"
    systems for a color. "chosen" are sets of colors."""
    places = {color: [] for color in colors}

    def give(i, tried):
        for color in chosen[i] & set(colors):
            if color in tried:
                continue
            tried.add(color)
            if len(places[color]) < each:
                places[color].append(i)
                return True
            for spot, other in enumerate(places[color]):
                if give(other, tried):
                    places[color][spot] = i
                    return True
        return False
    return all(give(i, set()) for i in range(len(chosen)))


def choose(seat, linked, moves=0):
    """The tiles for the tokens: (tiles, those of them that got there with a move). "linked"
    are the synergy colors if a breakthrough roll did it, or "" for any other way."""
    position = goals.Position(seat)
    owners = {p["name"]: color for color, planets in (seat.report.get("planets") or {}).items()
              for p in table.as_list(planets)}
    systems = [s for s in position.systems if s["tile"] not in table.FRACTURE]
    value = {s["tile"]: worth(seat, position, owners, s) for s in systems}
    systems.sort(key=lambda s: -value[s["tile"]])
    colors, each, most = (linked, 3, MOST) if linked else ("BGRY", 1, 4)
    tiles, sets = [], []
    # Taking the best one that still fits, again and again, gives the best choice overall, and
    # as many tokens as the map allows.
    for system in systems:
        found = specialties(seat, system)
        if len(tiles) < most and found & set(colors) and fits([*sets, found], colors, each):
            tiles.append(system["tile"])
            sets.append(found)
    last = str(seat.report.get("thunders_edge") or position.mecatol() or "")
    if last in value and last not in tiles:
        tiles.append(last)
    rifts = [s["tile"] for s in systems if s["tile"] not in tiles and (
        "gravity rift" in table.as_list(position.info(s).get("anomalies"))
        or "dimensional tear" in s["regions"][0]["tokens"])]
    moved = []
    for rift in rifts[:moves]:
        old = min((t for t in tiles if t not in moved), key=value.get, default=None)
        if old is not None and value[rift] > value[old]:
            tiles[tiles.index(old)] = rift
            moved.append(rift)
    return tiles, moved


def step(seat, why, linked="", roll=False, moves=0):
    """The step that brings the Fracture into play, or that rolls the die for it."""
    names = {s["tile"]: ", ".join(p["name"] for p, _ in seat.planets_in(s)) for s in seat.map}
    tiles, moved = choose(seat, linked, moves)
    places = [f"tile {t}" + (f" ({names[t]})" if names[t] else "") for t in tiles]
    where = ", ".join(places) or "no system, because none fits"
    text = f"The Fracture comes into play because of {why}. Put 1 Ingress Token in each of: {where}."
    if roll:
        text = f"Roll 1 die for {why}. Only on a 1 or 10: {text}"
    return {"do": "fracture", "roll": roll, "tiles": tiles, "places": places,
            "moved": len(moved), "text": text}


def gained(seat, name, linked, text=""):
    """The steps when the bot gains a breakthrough, by any means."""
    if seat.report.get("fracture"):
        return []
    if text.startswith("Brings the Fracture"):   # the Vuil'raith one: no roll, but 2 moves
        return [step(seat, name, linked, moves=2)]
    return [step(seat, f"{seat.bot}'s breakthrough", linked, roll=True)]


def after(seat, steps):
    """What follows when the steps of a choice gain the technology that opens the Fracture."""
    if seat.report.get("fracture") or not any(
            s["do"] == "technology" and cards.key(s["name"]) == cards.key("Plane Splitter")
            for s in steps):
        return []
    return [step(goals.after(seat, steps), "Plane Splitter")]
