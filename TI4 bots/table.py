"""Turns the mod's report about the table into short texts for the bots.

Everything here is public: what lies openly on the table, and how many cards someone
holds. The mod's report is described in its TI4_GAME_DATA_HELPER block.
"""
import re

import cards

COLORS = {"W": "White", "B": "Blue", "P": "Purple", "Y": "Yellow", "R": "Red",
          "G": "Green", "E": "Orange", "K": "Pink", "N": "Brown", "X": "Neutral"}
UNITS = {"c": "CV", "r": "CR", "y": "DD", "d": "DN", "f": "ftr", "h": "FS", "i": "inf",
         "m": "mech", "p": "PDS", "s": "SD", "w": "WS"}
SPACE_TOKENS = {"a": "alpha wormhole", "b": "beta wormhole", "e": "frontier token",
                "g": "gamma wormhole", "n": "ion storm", "h": "dimensional tear"}
PLANET_TOKENS = {"z": "DMZ", "d": "Dyson Sphere", "x": "Lazax Survivors", "m": "Mining World",
                 "k": "Mirage", "f": "Nano-Forge", "p": "Paradise World", "r": "Rich World",
                 "l": "Stellar Converter", "t": "Titans Terraform", "u": "Titans hero token",
                 "j": "Tomb of Emphidia", "i": "Biotic Facility", "c": "Cybernetic Facility",
                 "o": "Propulsion Facility", "w": "Warfare Facility"}

# Units that belong to nobody, such as pirates and the guards of the Fracture. The mod's report
# leaves them out, so the script in the game sends them separately.
NEUTRAL = "Neutral"
NEUTRAL_NOTE = ("Units of Neutral (pirates and guards) belong to nobody and never take a turn, but "
                "they are enemies of everyone: ships can't move through their ships, and whoever "
                "moves into their space or lands on their planet has to fight them. Nobody can "
                "trade or talk with them.")

HOW_TO_READ = """## the map of this game
One line per system: tile number @column,row, then its planets as resources/influence.
Rows go up towards the far side of the table. Two systems are adjacent if they differ
by 0,2 or by 1,1 (for example @0,0 touches @0,2, @0,-2, @1,1, @1,-1, @-1,1 and @-1,-1),
or if both have the same wormhole. Hyperlane tiles only connect the systems around them."""


FRACTURE_MAP = """
Systems in the Fracture are only adjacent to each other, not to the systems that they touch.
Every system with an ingress is also adjacent to every system with an egress."""


def as_list(value):
    """Lua can't tell an empty list from an empty dictionary."""
    return list(value.values()) if isinstance(value, dict) else list(value or [])


# The parts as strategy_bot.lua names them, clockwise from the top of the token.
PARTS = {"resources": "5 resources", "actions": "2 action cards", "influence": "5 influence",
         "secret": "1 unscored secret objective", "specialty": "exhaust a technology specialty "
         "planet", "goods": "3 trade goods"}


def attempt(what, read, *values):
    """One part of the table. If it can't be read, only this part is left out."""
    try:
        return read(*values)
    except Exception as error:
        print(f"I couldn't read this part of the table: {what}. {type(error).__name__}: {error}")
        return None


def systems_of(report):
    return report.get("systems") or {}


# The Fracture. The mod can lay its tiles next to the map during setup, long before it comes
# into play, so the tiles alone say nothing. It is in play once an Ingress Token is on the map.
FRACTURE = {"901", "902", "903", "904", "905", "906", "907"}
NO_FRACTURE = ("NOT in play. Its tiles and planets don't count, even if they already lie next to the "
               "map: nothing is adjacent to them, and nobody can go there. Notes that say "
               "otherwise are wrong.")


def with_fracture(report):
    """The report without the Fracture while it isn't in play. Otherwise its systems with an
    egress and those with an Ingress Token get a "gate", which is not a wormhole."""
    ingress = {str(tile) for tile in as_list(report.get("ingress"))} - FRACTURE
    systems = {}
    for tile, system in systems_of(report).items():
        if tile in FRACTURE:
            if not ingress:
                continue
            holes = as_list(system.get("wormholes"))
            system = {**system, "wormholes": [w for w in holes if w != "egress"]}
            if "egress" in holes:
                system["gate"] = "egress"
        elif tile in ingress:
            system = {**system, "gate": "ingress"}
        systems[tile] = system
    summary = report.get("hexSummary") or ""
    if not ingress:
        summary = ",".join(text for text in summary.split(",")
                           if re.match(r"-?\d*", text)[0] not in FRACTURE)
    return {**report, "systems": systems, "hexSummary": summary, "fracture": bool(ingress)}


def with_neutral(report):
    """The report with the neutral units in the mod's text about the map. X is their color."""
    letters = {unit: letter for letter, unit in UNITS.items()}
    letters.update({"Carrier": "c", "Cruiser": "r", "Destroyer": "y", "Dreadnought": "d",
                    "Fighter": "f", "Flagship": "h", "Infantry": "i", "Mech": "m",
                    "Space Dock": "s", "War Sun": "w"})
    found = {}
    for unit in as_list(report.get("neutral")):
        tile = str(unit["tile"])
        names = [p["name"] for p in as_list(systems_of(report).get(tile, {}).get("planets"))]
        place = names.index(unit["planet"]) + 1 if unit.get("planet") in names else 0
        here = found.setdefault(tile, {}).setdefault(place, {})
        letter = letters[unit["type"]]
        here[letter] = here.get(letter, 0) + 1
    systems, seen = [], False
    for text in (report.get("hexSummary") or "").split(","):
        start = re.match(r"(-?\d+)([AB]\d)?[+-]\d+[+-]\d+", text)
        if start and start[1] in found:
            regions = text[start.end():].split(";")
            for place, units in found[start[1]].items():
                regions += [""] * (place + 1 - len(regions))
                here, star, attached = regions[place].partition("*")
                regions[place] = here + "X" + "".join(
                    f"{n}{letter}" for letter, n in units.items()) + star + attached
                seen = True
            text = start[0] + ";".join(regions)
        systems.append(text)
    return {**report, "hexSummary": ",".join(systems), "neutral_seen": seen}


DESTROYED = "Shattered remains of "   # how the mod renames a planet that is gone


def with_map_changes(report):
    """The report without what has left the map for good. The mod keeps a planet that the Stellar
    Converter destroyed in its data, so it and its region go here, for everything that reads the
    map. And if a supernova lies on top of the tile that it replaces, only the supernova counts."""
    systems = dict(systems_of(report))
    summary, gone = (report.get("hexSummary") or "").split(","), set()
    for stack in as_list(report.get("stacked")):
        top, under = str(stack["top"]), {str(t) for t in as_list(stack["under"])}
        if top not in systems or as_list(systems[top].get("planets")):
            continue
        for tile in under:
            gone |= {p["name"] for p in as_list(systems.pop(tile, {}).get("planets"))}
        for i, text in enumerate(summary):
            start = re.match(r"(-?\d+)([AB]\d)?([+-]\d+[+-]\d+)", text)
            if start and start[1] in under:
                summary[i] = top + start[3] + into_space(text[start.end():].split(";"), ())
    for i, text in enumerate(summary):
        start = re.match(r"(-?\d+)([AB]\d)?[+-]\d+[+-]\d+", text)
        system = systems.get(start[1]) if start else None
        planets, regions = as_list((system or {}).get("planets")), text[start.end():].split(";") \
            if start else []
        lost = [n for n, p in enumerate(planets, 1)
                if is_destroyed(p, regions[n] if n < len(regions) else "")]
        if lost:
            names = [planets[n - 1]["name"].replace(DESTROYED, "") for n in lost]
            gone.update(names)
            systems[start[1]] = {**system, "destroyed": names, "planets": [
                p for n, p in enumerate(planets, 1) if n not in lost]}
            kept = [r for n, r in enumerate(regions) if n not in lost]
            summary[i] = start[0] + into_space([kept[0], *(regions[n] for n in lost if n < len(
                regions))], kept[1:])
    if not gone:
        return {**report, "systems": systems, "hexSummary": ",".join(summary)}

    def left(part):
        return {color: [p for p in as_list(cards_) if p["name"].replace(DESTROYED, "") not in gone]
                for color, cards_ in part.items()}
    return {**report, "systems": systems, "hexSummary": ",".join(summary), **{
        part: left(report[part]) for part in ("planets", "ready") if report.get(part)}}


def is_destroyed(planet, region):
    """Whether a planet is gone. After a saved game is loaded, the mod gives it its old name back,
    but no values, and the Stellar Converter token still lies on it."""
    return bool(planet.get("destroyed")) or planet["name"].startswith(DESTROYED) or (
        "l" in region.partition("*")[2].lower()
        and not planet.get("resources") and not planet.get("influence"))


def into_space(regions, others):
    """The mod's text for a space area with what lies in the regions of lost planets, then the
    "others". Ground forces there are aboard ships. Structures, owner tokens and tokens on the
    planets went with the planets."""
    here, star, attached = regions[0].partition("*")
    for region in regions[1:]:
        for color, units in re.findall(r"([A-Z])([^A-Z]*)", region.partition("*")[0]):
            units = re.sub(r"\d*[ops]", "", units)
            here += color + units if units else ""
    return ";".join([here + star + attached, *others])


def touching(a, b):
    """Whether two systems lie next to each other. The Fracture isn't adjacent to the systems
    that it touches."""
    return (abs(a["x"] - b["x"]), abs(a["y"] - b["y"])) in ((0, 2), (1, 1)) \
        and (a["tile"] in FRACTURE) == (b["tile"] in FRACTURE)


def gates(report, a, b):
    """Whether an ingress and an egress connect two systems."""
    return {systems_of(report).get(s["tile"], {}).get("gate") for s in (a, b)} \
        == {"ingress", "egress"}


def read_region(text, is_space):
    """Units and tokens in the space area or on one planet, in the mod's short code."""
    units, owner, commanders, tokens = {}, None, [], []
    here, _, attached = text.partition("*")
    color, count = None, 1
    for part in re.findall(r"[A-Z]|\d+|[a-z]", here):
        if part.isdigit():
            count = int(part)
        elif part.isupper():
            color, count = COLORS.get(part, part), 1
        elif part == "o":
            owner = color
        elif part == "t":
            commanders.append(color)
        else:
            mine = units.setdefault(color, {})
            mine[UNITS.get(part, part)] = mine.get(UNITS.get(part, part), 0) + count
    first, second = (SPACE_TOKENS, PLANET_TOKENS) if is_space else (PLANET_TOKENS, SPACE_TOKENS)
    for code in attached:
        if code.isalpha():
            code = code.lower()  # upper case means that the token is flipped
            tokens.append(first.get(code) or second.get(code) or code)
    return {"units": units, "owner": owner, "commanders": commanders, "tokens": tokens}


def read_map(summary):
    """The mod's text looks like "18+0+0W2cf;W3io,26+1-3;;t": see HexSummary there."""
    result = []
    for text in (summary or "").split(","):
        found = re.match(r"(-?\d+)([AB]\d)?([+-]\d+)([+-]\d+)(.*)$", text)
        if found:
            tile, hyperlane, x, y, rest = found.groups()
            regions = [read_region(r, i == 0) for i, r in enumerate(rest.split(";"))]
            result.append({"tile": tile, "hyperlane": bool(hyperlane), "x": int(x), "y": int(y),
                           "regions": regions})
    return result


def planet_text(planet):
    extra = as_list(planet["trait"]) if isinstance(planet.get("trait"), (list, dict)) \
        else [planet.get("trait")]
    if planet.get("tech"):
        extra.append(planet["tech"] + " specialty")
    if planet.get("legendary"):
        extra.append("legendary")
    return " ".join([planet["name"], f"{planet['resources']}/{planet['influence']}",
                     *(e for e in extra if e)])


def map_text(report):
    """The part of the map that stays the same, so that the LLM's cache can keep it."""
    lines = []
    for system in read_map(report.get("hexSummary")):
        known = systems_of(report).get(system["tile"], {})
        parts = [planet_text(p) for p in as_list(known.get("planets"))]
        parts += [f"{w} wormhole" for w in as_list(known.get("wormholes"))]
        parts += as_list(known.get("anomalies"))
        parts += [known["gate"]] if known.get("gate") else []
        parts += [f"{name} was destroyed for good" for name in known.get("destroyed") or []]
        parts += ["in the Fracture"] if system["tile"] in FRACTURE else []
        if system["hyperlane"]:
            parts = ["hyperlane"]
        lines.append(f"{system['tile']} @{system['x']},{system['y']} "
                     + (", ".join(parts) or "empty"))
    how = HOW_TO_READ + (FRACTURE_MAP if report.get("fracture") else "")
    return how + "\n" + "\n".join(lines) if lines else ""


def region_text(region):
    parts = [f"{color or 'unknown'} " + " ".join(f"{n} {unit}" for unit, n in units.items())
             for color, units in region["units"].items()]
    if region["owner"]:
        parts.append(f"{region['owner']} control token")
    if region["commanders"]:
        parts.append("CT of " + "+".join(c or "unknown" for c in region["commanders"]))
    return ", ".join(parts + region["tokens"])


def pieces(report):
    """One line for each system that has units or tokens in it."""
    lines = []
    for system in read_map(report.get("hexSummary")):
        planets = as_list(systems_of(report).get(system["tile"], {}).get("planets"))
        parts = []
        for number, region in enumerate(system["regions"]):
            text = region_text(region)
            if text:
                name = "space" if number == 0 else planets[number - 1]["name"] \
                    if number <= len(planets) else f"planet {number}"
                parts.append(f"{name}: {text}")
        if parts:
            lines.append(f"{system['tile']} @{system['x']},{system['y']} " + "; ".join(parts))
    return lines


def count_hand(hand):
    """How many action cards and unscored secret objectives are in a hand. The numbers
    are open information in the rules, the names are not."""
    kinds = [{where for where, _ in cards.ENTRIES.get(cards.key(name), [])} for name in hand]
    return {"Actions": sum("action_cards" in k for k in kinds),
            "Secret Objectives": sum("secret_objectives" in k for k in kinds)}


def expedition(report):
    """Who has claimed which part, or None if there is no expedition (any more)."""
    found = report.get("expedition")
    if not isinstance(found, dict):
        return None
    parts = found.get("claimed")   # an empty table arrives as a list
    return parts if isinstance(parts, dict) else {}


def expedition_text(report):
    """Which parts are left, for the open table."""
    parts = expedition(report)
    if parts is None:
        return None
    return "; ".join(f"{cost}: {parts.get(part) or 'unclaimed'}" for part, cost in PARTS.items())


def own_breakthrough(report, color, faction):
    """The name of a player's breakthrough and its two linked colors, such as "BR", or None
    while the player hasn't gained it. The mod lays the card in everyone's area at the start,
    so that alone says nothing. The Quantumcore links all colors."""
    lines = cards.FACTIONS.get(cards.key(faction), [])
    mine = {cards.key(c["name"]) for c in as_list(report.get("open")) if c["color"] == color}
    core = cards.key("The Quantumcore") in mine
    if not (core or color in as_list(report.get("breakthroughs"))
            or any("starts with its breakthrough" in line for line in lines)):
        return None
    for line in lines:
        if line.startswith("breakthrough|"):
            _, name, text = line.split("|", 2)
            linked = re.match(r"synergy ([RGBY]{2})", text)
            if core:
                return "The Quantumcore", "RGBY"
            return name, linked[1] if linked else ""
    return None


def open_cards(player, lying, gained=True):
    """The other public cards in a player's area. A face-down card is only named if its kind is
    public either way and lies face down when it is exhausted. Others stay hidden."""
    faction = cards.key((player.get("factionName") or "?").split("~")[0])
    found = {}
    for card in lying:
        if card["color"] != player["color"]:
            continue
        name, down = cards.key(card["name"]), card.get("down")
        fragment = re.match(r"(\w+) relic fragment", card["name"].lower())
        if fragment:
            found.setdefault("relic fragments", []).append(fragment[1])
            continue
        for section, line in cards.ENTRIES.get(name, []):
            owner, _, kind = section.rpartition(", ")
            if kind == "legendary_abilities" and cards.key(line.split("|")[1]) != name:
                continue   # the planet card
            title = {"relics": "relics", "breakthrough": "breakthrough",
                     "legendary_abilities": "legendary abilities"}.get(kind) \
                or ("agent" if kind == "agent" and faction in cards.key(owner) else None) \
                or ("promissory notes in play" if not down and (
                    kind in ("note", "generic_promissory_notes")) else None)
            if title:
                state = " (not gained yet)" if title == "breakthrough" and not gained else \
                    " (exhausted)" if down else " (ready)" if title == "agent" else ""
                found.setdefault(title, []).append(re.sub(
                    r" \((\d+|PoK)\)$", "", card["name"].strip()) + state)
                break
    return [f"{title}: {', '.join(sorted(names))}" for title, names in sorted(found.items())]


def player_text(player, report, hands):
    color = player["color"]
    parts = [f"{player.get('score') or 0} VP"]
    tokens = player.get("commandTokens")
    if tokens:
        parts.append(f"CT tactic {tokens['tactics']}, fleet {tokens['fleet']}, "
                     f"strategy {tokens['strategy']}")
    parts.append(f"{player.get('tradeGoods') or 0} TG, {player.get('commodities') or 0} comm")
    planets = as_list((report.get("planets") or {}).get(color))
    if report.get("ready") is None:  # then nobody knows which ones are exhausted
        groups = [("all", planets)]
    else:
        ready = {p["name"] for p in as_list(report["ready"].get(color))}
        groups = [("ready", [p for p in planets if p["name"] in ready]),
                  ("exhausted", [p for p in planets if p["name"] not in ready])]
    for title, chosen in groups:
        if chosen:
            total = [sum(p.get(k) or 0 for p in chosen) for k in ("resources", "influence")]
            names = ", ".join(sorted(f"{p['name']} {p.get('resources') or 0}/"
                                     f"{p.get('influence') or 0}" for p in chosen))
            parts.append(f"{title} planets {total[0]}/{total[1]} ({names})")
    if as_list(player.get("technologies")):
        parts.append("tech: " + ", ".join(as_list(player["technologies"])))
    leaders = player.get("leaders") or {}
    if leaders:
        parts.append(", ".join(f"{who} {leaders[who]}" for who in ("commander", "hero")
                               if who in leaders))
    if as_list(player.get("alliances")):
        parts.append("alliance with " + ", ".join(as_list(player["alliances"])))
    # The mod only counts the hands of people who sit at the table.
    counts = count_hand(hands[color]) if color in hands else player.get("handSummary")
    if counts:
        parts.append(f"holds {counts.get('Actions') or 0} AC and "
                     f"{counts.get('Secret Objectives') or 0} secrets")
    parts += open_cards(player, as_list(report.get("open")), bool(own_breakthrough(
        report, color, (player.get("factionName") or "?").split("~")[0])))
    played = as_list(player.get("strategyCardsFaceDown"))
    if played:
        parts.append("already played " + ", ".join(played))
    if player.get("active") is False:
        parts.append("passed")
    return "; ".join(parts)


def describe(report, hands):
    """The table as every player can see it. "hands" are the hands of the bots by color:
    they are only counted, and nothing that is in them can get into the text."""
    players = as_list(report.get("players"))
    result = {
        "round": report.get("round"),
        "points_to_win": report.get("scoreboard"),
        "active_player": report.get("turn") if report.get("turns_on") else None,
        "players": {p["color"]: text for p in players if (text := attempt(
            f"player {p['color']}", player_text, p, report, hands))},
        "objectives": attempt("objectives", objectives, report, players, hands),
        "laws": attempt("laws", laws, report, players),
        "expedition": attempt("the expedition", expedition_text, report),
        "the_fracture": "in play" if report.get("fracture") else NO_FRACTURE,
        "units_and_tokens": attempt("units and tokens", pieces, report),
        "neutral_units": NEUTRAL_NOTE if report.get("neutral_seen") else None,
    }
    return {name: value for name, value in result.items() if value}


def objectives(report, players, hands):
    hidden = {cards.key(name) for hand in hands.values() for name in hand}
    scored = {}
    for player in players:
        for name in as_list(player.get("objectives")):
            if cards.key(name) not in hidden:
                scored.setdefault(name, []).append(player["color"])
    public = [name for deck, names in (report.get("objectives") or {}).items()
              if deck in ("Public Objectives I", "Public Objectives II")
              for name in as_list(names)]
    return [cards.lookup([name]).split("] ", 1)[-1]
            + f" (scored by {', '.join(scored.get(name, [])) or 'nobody'})"
            for name in dict.fromkeys([*public, *scored])]


def laws(report, players):
    law_owners = {}
    for player in players:
        for name in as_list(player.get("laws")):
            law_owners.setdefault(name, []).append(player["color"])
    return [cards.lookup([name]).split("] ", 1)[-1]
            + (f" (has it: {', '.join(law_owners[name])})" if name in law_owners else "")
            for name in as_list(report.get("laws"))]


def technologies(report, color):
    """The technologies one player has."""
    for player in as_list(report.get("players")):
        if player["color"] == color:
            return as_list(player.get("technologies"))
    return []


def as_text(report, hands):
    """For !table: the same information, readable for people."""
    lines = [attempt("map", map_text, report) or "The map is unknown."]
    for name, value in describe(report, hands).items():
        lines.append(f"\n## {name}")
        if isinstance(value, dict):
            lines += [f"{key}: {text}" for key, text in value.items()]
        else:
            lines += value if isinstance(value, list) else [str(value)]
    return "\n".join(lines) + "\n"
