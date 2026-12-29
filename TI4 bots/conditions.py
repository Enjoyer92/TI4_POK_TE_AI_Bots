"""All conditions and limits of the game in one place.

    OBJECTIVES   what each objective needs, one line each
    COMMANDERS   what unlocks each commander, and HERO for all heroes
    RULES        the numbers and permissions of the rules, each with everything that changes it
    ELSEWHERE    conditions that are part of building a move: where to find them
    LAWS         what the bots do about each law

A line with count(...) says how much it needs, of what, and how that is counted. The counting
itself is in position.py: "p" is a Position, and p.seat a Seat from actions.py.

Only the conditions of this game matter, so active() picks them from the table each time: the
objectives that are open, the leaders that are still locked and the laws in play. Nothing is
remembered, so !undo or an older save can't make it wrong. !conditions shows the list.
"""
import importlib
import re
from collections import namedtuple

import cards
import position
import table
from position import Position, places

ALL_RIVALS = "all rivals"   # as many as there are other players
Count = namedtuple("Count", "need what have")
Event = namedtuple("Event", "what")


def count(need, what, have):
    """Met as soon as "have" gives at least "need". It gives None if we can't see it."""
    return Count(need, what, have)


def event(what):
    """Nothing on the table shows this later, so it is noted at the moment when it happens."""
    return Event(what)


# ---- objectives

OBJECTIVES = {
    "Corner the Market": count(4, "planets of one trait",
                          lambda p: p.trait("cultural", "hazardous", "industrial")),
    "Develop Weaponry": count(2, "unit upgrades", lambda p: p.technologies()[0]["unit"]),
    "Diversify Research": count(2, "colors with 2 techs", position.color_pairs),
    "Erect a Monument": count(8, "resources to spend", lambda p: p.payable(8, 0)),
    "Expand Borders": count(6, "planets outside home", lambda p: len(p.planets(away=True))),
    "Found Research Outposts": count(3, "tech specialty planets", Position.specialties),
    "Intimidate Council": count(2, "systems next to MR with your ships", lambda p: places(
        p.with_ships(), lambda s: p.mecatol() in p.near(s))),
    "Lead from the Front": count(3, "CT in tactics and strategy", position.tokens_to_spend),
    "Negotiate Trade Routes": count(5, "TG", lambda p: p.seat.goods),
    "Sway the Council": count(8, "influence to spend", lambda p: p.payable(0, 8)),
    "Amass Wealth": count(9, "of 3 influence + 3 resources + 3 TG", lambda p: p.payable(3, 3, 3)),
    "Build Defenses": count(4, "structures", lambda p: p.total("SD", "PDS")),
    "Discover Lost Outposts": count(2, "planets with attachments", Position.attached),
    "Engineer a Marvel": count(1, "flagship or war sun", position.big_ship),
    "Explore Deep Space": count(3, "planetless systems with your units",
                           lambda p: places(p.with_units(), p.planetless)),
    "Improve Infrastructure": count(3, "planets outside home with structures", Position.built_on),
    "Make History": count(2, "systems with a legendary planet, MR or an anomaly and your units",
                     lambda p: places(p.with_units(), p.special)),
    "Populate the Outer Rim": count(3, "board-edge systems with your units", lambda p: places(
        p.with_units(), lambda s: s["tile"] != p.home and p.edge(s))),
    "Push Boundaries": count(2, "neighbors with fewer planets than you",
                             Position.smaller_neighbors),
    "Raise a Fleet": count(5, "non-fighter ships in one system", Position.largest_fleet),
    "Centralize Galactic Trade": count(10, "TG", lambda p: p.seat.goods),
    "Conquer the Weak": count(1, "planet in a rival's home", lambda p: sum(
        planet["tile"] in p.homes for planet in p.seat.planets.values())),
    "Form Galactic Brain Trust": count(5, "tech specialty planets", Position.specialties),
    "Found a Golden Age": count(16, "resources to spend", lambda p: p.payable(16, 0)),
    "Galvanize the People": count(6, "CT in tactics and strategy", position.tokens_to_spend),
    "Manipulate Galactic Law": count(16, "influence to spend", lambda p: p.payable(0, 16)),
    "Master the Sciences": count(4, "colors with 2 techs", position.color_pairs),
    "Revolutionize Warfare": count(3, "unit upgrades", lambda p: p.technologies()[0]["unit"]),
    "Subdue the Galaxy": count(11, "planets outside home", lambda p: len(p.planets(away=True))),
    "Unify the Colonies": count(6, "planets of one trait",
                           lambda p: p.trait("cultural", "hazardous", "industrial")),
    "Achieve Supremacy": count(1, "flagship or war sun in a rival's home or at MR",
                               position.big_ship_away),
    "Become a Legend": count(4, "systems with a legendary planet, MR or an anomaly and your units",
                        lambda p: places(p.with_units(), p.special)),
    "Command an Armada": count(8, "non-fighter ships in one system", Position.largest_fleet),
    "Construct Massive Cities": count(7, "structures", lambda p: p.total("SD", "PDS")),
    "Control the Borderlands": count(5, "board-edge systems with your units", lambda p: places(
        p.with_units(), lambda s: s["tile"] != p.home and p.edge(s))),
    "Hold Vast Reserves": count(18, "of 6 influence + 6 resources + 6 TG",
                           lambda p: p.payable(6, 6, 6)),
    "Patrol Vast Territories": count(5, "planetless systems with your units",
                                lambda p: places(p.with_units(), p.planetless)),
    "Protect the Border": count(5, "planets outside home with structures", Position.built_on),
    "Reclaim Ancient Monuments": count(3, "planets with attachments", Position.attached),
    "Rule Distant Lands": count(2, "rivals with your planet in or next to their home",
                           Position.near_homes),
    # Secret objectives of the status phase
    "Adapt New Strategies": count(2, "faction techs", lambda p: p.technologies()[1]),
    "Become the Gatekeeper": count(2, "wormhole kinds (alpha, beta) with your ships",
                                  position.gate),
    "Control the Region": count(6, "systems with your ships", lambda p: len(p.with_ships())),
    "Cut Supply Lines": count(1, "system with your ship and a rival's space dock",
                              position.supply_lines),
    "Establish a Perimeter": count(4, "PDS", lambda p: p.total("PDS")),
    "Forge an Alliance": count(4, "cultural planets", lambda p: p.trait("cultural")),
    "Form a Spy Network": count(5, "action cards to discard", position.action_cards),
    "Fuel the War Machine": count(3, "space docks", lambda p: p.total("SD")),
    "Gather a Mighty Fleet": count(5, "dreadnoughts", lambda p: p.total("DN")),
    "Learn the Secrets of the Cosmos": count(
        3, "systems next to an anomaly with your ships", lambda p: places(
            p.with_ships(), lambda s: any(p.anomaly(o) for o in p.systems
                                          if o["tile"] in p.near(s)))),
    "Master the Laws of Physics": count(4, "techs of one color",
                                   lambda p: max(p.technologies()[0][c] for c in "RGBY")),
    "Mine Rare Metals": count(4, "hazardous planets", lambda p: p.trait("hazardous")),
    "Monopolize Production": count(4, "industrial planets", lambda p: p.trait("industrial")),
    "Occupy the Seat of the Empire": count(4, "of MR and 3 ships there", position.seat_of_empire),
    "Threaten Enemies": count(1, "system next to a rival's home with your ship", lambda p: places(
        p.with_ships(), lambda s: p.near(s) & set(p.homes))),
    "Defy Space and Time": count(1, "unit in the wormhole nexus", lambda p: places(
        p.with_units(), lambda s: s["tile"] == position.NEXUS)),
    "Destroy Heretical Works": count(2, "relic fragments to purge",
                                    lambda p: position.counted(position.fragments(p))),
    "Produce en Masse": count(8, "production in one system", position.production),
    "Strengthen Bonds": count(1, "promissory note of a rival in your area",
                         lambda p: position.counted(position.foreign_notes(p))),
    "Establish Hegemony": count(12, "influence on your planets",
                                 lambda p: position.sum_of(p, "influence")),
    "Foster Cohesion": count(ALL_RIVALS, "neighbors", lambda p: len(p.neighbors())),
    "Hoard Raw Materials": count(12, "resources on your planets",
                                 lambda p: position.sum_of(p, "resources")),
    "Mechanize the Military": count(4, "planets with your mech", lambda p: sum(
        bool(p.units(r).get("mech")) for r in p.regions.values())),
    "Occupy the Fringe": count(9, "ground forces on one planet without your space dock",
                               position.ground),
    "Seize an Icon": count(1, "legendary planet", lambda p: sum(
        bool(p.facts.get(n, {}).get("legendary")) for n in p.planets())),
    "Stake Your Claim": count(1, "system shared with a rival's planet", position.shared_system)}
OBJECTIVES = {cards.key(name): rule for name, rule in OBJECTIVES.items()}

# Objectives that can be further along than the report shows, on some maps or with some tokens.
UNSURE = {cards.key(n) for n in (
    "Intimidate Council", "Discover Lost Outposts", "Make History", "Become a Legend",
    "Push Boundaries", "Reclaim Ancient Monuments", "Rule Distant Lands", "Foster Cohesion",
    "Learn the Secrets of the Cosmos", "Threaten Enemies", "Found Research Outposts",
    "Form Galactic Brain Trust", "Produce en Masse")}

# What scoring costs: resources, influence, trade goods, command tokens.
COSTS = {cards.key(name): cost for name, cost in {
    "Erect a Monument": (8, 0, 0, 0), "Sway the Council": (0, 8, 0, 0),
    "Lead from the Front": (0, 0, 0, 3), "Negotiate Trade Routes": (0, 0, 5, 0),
    "Amass Wealth": (3, 3, 3, 0), "Centralize Galactic Trade": (0, 0, 10, 0),
    "Found a Golden Age": (16, 0, 0, 0), "Galvanize the People": (0, 0, 0, 6),
    "Manipulate Galactic Law": (0, 16, 0, 0), "Hold Vast Reserves": (6, 6, 6, 0)}.items()}


# ---- leaders

COMMANDERS = {
    "Dirzuga Rophal": count(12, "ground forces on your planets", position.ground_forces),
    "Trrakan Aun Zulok": count(6, "units with Anti-Fighter Barrage, Space Cannon or Bombardment",
                               position.with_abilities),
    "Rear Admiral Farran": count(5, "non-fighter ships in one system", Position.largest_fleet),
    "Rowl Sarrig": count(3, "space docks", lambda p: p.total("SD")),
    "Suffi An": event("spend 1 trade good after playing an action card with a component action"),
    "Ahk Siever": count(1, "breach token in a system with another player's unit",
                        position.breaches),
    "Aello": count(1, "ocean card in play",
                   lambda p: position.own_cards(p, lambda line: line.startswith("Ocean card|"))),
    "Magmus": event("produce a war sun"),
    "Gila the Silvertongue": count(10, "trade goods", lambda p: p.seat.goods),
    "Xuange": count(ALL_RIVALS, "neighbors", lambda p: len(p.neighbors())),
    "Claire Gibson": count(12, "resources on your planets",
                           lambda p: position.sum_of(p, "resources")),
    "Captain Aroz": count(1, "plot card in play",
                          lambda p: position.own_cards(p, lambda line: line.split("|")[1].startswith("plot"))),
    "Aroz Hollow": count(1, "system in the Fracture with your units", lambda p: places(
        p.with_units(), lambda s: s["tile"] in table.FRACTURE)),
    "Sai Seravus": count(3, "systems with an alpha or beta wormhole and your units",
                         lambda p: places(
                             p.with_units(), lambda s: {"alpha", "beta"} & p.wormholes(s))),
    "2RAM": count(4, "dreadnoughts", lambda p: p.total("DN")),
    "Nip and Tuck": count(3, "galvanized units", lambda p: position.seen(p, "galvanized")),
    "Il Na Viroset": count(2, "other factions' command tokens in your fleet pool",
                           lambda p: position.seen(p, "captured")),
    "S'Ula Mentarion": count(4, "cruisers", lambda p: p.total("CR")),
    "M'aban": count(1, "ground force in or next to the Mecatol Rex system", position.at_mecatol),
    "Dart and Tai": count(3, "systems with your mechs", lambda p: places(
        p.systems, lambda s: any(p.units(r).get("mech") for r in s["regions"]))),
    "Nekro Acidos": count(3, "technologies", lambda p: len(p.owned())),
    "Navarch Feng": count(1, "scored secret objective", lambda p: position.scored_objectives(
        p, ("secret_objectives",))),
    "Watchful Ojz": event("be the last player to pass"),
    "G'hom Sek'kus": count(5, "planets outside your home system",
                           lambda p: len(p.planets(away=True))),
    "Tungstantus": count(5, "structures", lambda p: p.total("SD", "PDS")),
    "Ta-Zern": count(8, "technologies", lambda p: len(p.owned())),
    "That Which Molds Flesh": count(3, "gravity rifts with your units", position.in_rifts),
    # Fighting there counts too, and that is noted when it happens.
    "Rickar Rickani": count(1, "Mecatol Rex under your control",
                            lambda p: int(position.MECATOL in p.planets())),
    "Elder Qanoj": count(12, "influence on your planets",
                         lambda p: position.sum_of(p, "influence")),
    "Brother Omar": event("use one of your faction abilities"),
    "So Ata": count(7, "action cards in hand", position.held_actions)}
# Those whose moment has passed when the table shows it, so a person has to confirm it.
UNSURE_LEADERS = {"Ahk Siever"}
COMMANDERS = {cards.key(name): rule for name, rule in COMMANDERS.items()}
SEEN_LATER = {"Watchful Ojz"}
HERO = count(3, "scored objectives", position.scored_objectives)


def leader(name, of=None):
    """(commander or hero, its faction, its name, what unlocks it), or None for other cards. "of"
    is a faction, because a commander of one can have the name of another one's hero."""
    for where, line in cards.ENTRIES.get(cards.key(name), []):
        faction, _, kind = where.rpartition(", ")
        if kind in ("commander", "hero") and (of is None or cards.key(faction) == cards.key(of)):
            return kind, faction, line.split("|")[1], \
                HERO if kind == "hero" else COMMANDERS.get(cards.key(line.split("|")[1]))
    return None


# ---- rules that cards change

Source = namedtuple("Source", "kind name")
Change = namedtuple("Change", "how source value")
Rule = namedtuple("Rule", "base changes")


def law(name):
    return Source("law", name)


def held(name):
    """A law that only works for the player who has it."""
    return Source("held", name)


def ability(name):
    return Source("ability", name)


def tech(name):
    return Source("tech", name)


# What wins if several cards change the same rule, from weak to strong. A card's text beats the
# rulebook, "can't" beats what another card allows, and nothing beats "can't be prevented".
PRIORITY = ("becomes", "plus", "at_most", "never", "always")


def becomes(source, value=True):
    return Change("becomes", source, value)


def plus(source, value):
    return Change("plus", source, value)


def at_most(source, value):
    return Change("at_most", source, value)


def never(source):
    return Change("never", source, False)


def always(source, value=True):
    return Change("always", source, value)


def rule(base, *changes):
    return Rule(base, changes)


NO_LIMIT = 99
RULES = {
    # Numbers
    "command tokens that count in the fleet pool": rule(
        NO_LIMIT, at_most(law("Fleet Regulations"), 4)),
    "ships above the fleet pool": rule(0, plus(ability("Armada"), 2)),
    "action cards in hand": rule(
        7, at_most(law("Executive Sanctions"), 3), always(ability("Crafty"), NO_LIMIT)),
    "PDS on one planet": rule(2, becomes(law("Homeland Defense Act"), NO_LIMIT)),
    "infantry or fighters for 1 resource": rule(2, becomes(law("Regulated Conscription"), 1)),
    "trade goods for a new planet": rule(
        0, plus(held("Minister of Exploration"), 1), plus(ability("Scavenge"), 1)),
    "trade goods per neighbor for refilling commodities": rule(
        0, plus(held("Minister of Commerce"), 1)),
    "bonus of fighters in combat": rule(0, plus(held("Prophecy of Ixth"), 1)),
    "ships lost after researching": rule(0, plus(law("Anti-Intellectual Revolution"), 1)),
    "action cards after scoring": rule(
        1, plus(held("Minister of Policy"), 1), plus(tech("Neural Motivator"), 1),
        plus(ability("Scheming"), 1)),
    # What is allowed
    "can use alpha and beta wormholes": rule(
        True, never(law("Enforced Travel Ban")), never(ability("Sundered")),
        always(ability("Quantum Entanglement"))),
    "can use alpha and beta wormholes in the nexus": rule(
        True, never(law("Nexus Sovereignty")), always(ability("Quantum Entanglement"))),
    "can use gamma wormholes": rule(True, never(ability("Sundered"))),
    "alpha and beta wormholes connect": rule(
        False, becomes(law("Wormhole Reconstruction")), always(ability("Quantum Entanglement"))),
    "can move through nebulae": rule(
        False, becomes(law("Shared Research")), becomes(ability("Voidborn"))),
    "leaves nebulae at full speed": rule(False, becomes(ability("Voidborn"))),
    "can move through asteroid fields": rule(False, becomes(tech("Antimass Deflectors"))),
    "can move through supernovas": rule(False, becomes(ability("Gashlai Physiology"))),
    "can move into supernovas": rule(False, becomes(tech("Magmus Reactor"))),
    "can move through ships": rule(False, becomes(tech("Light/Wave Deflector"))),
    "can bombard cultural planets": rule(True, never(law("Conventions of War"))),
    "war suns sustain damage": rule(True, never(law("Publicize Weapon Schematics"))),
    "war sun technology needs prerequisites": rule(
        True, never(law("Publicize Weapon Schematics"))),
    "pays resources to research with Technology": rule(
        True, never(held("Minister of Sciences"))),
    "pays a command token for Trade": rule(True, never(ability("Masters of Trade"))),
    "pays for the custodians": rule(True, never(ability("Blood Ties"))),
    "can play action cards": rule(True, never(held("Political Censure"))),
    "can exhaust planets for votes": rule(True, never(law("Representative Government")))}


class Owner:
    """What decides which cards change the rules for one player. A Seat has the same parts."""

    def __init__(self, report, color, faction, techs=()):
        players = table.as_list(report.get("players"))
        mine = next((p for p in players if p["color"] == color), {})
        self.laws = {cards.key(n) for n in table.as_list(report.get("laws"))} | {
            cards.key(n) for p in players for n in table.as_list(p.get("laws"))}
        self.held = {cards.key(n) for n in table.as_list(mine.get("laws"))}
        self.abilities = {cards.key(line.split("|")[1]) for line
                          in cards.FACTIONS.get(cards.key(faction), [])
                          if line.startswith("ability|")}
        self.techs = set(techs) or {cards.key(n) for n in table.as_list(mine.get("technologies"))}


def applies(source, owner):
    where = {"law": owner.laws, "held": owner.held, "ability": owner.abilities,
             "tech": owner.techs}[source.kind]
    return cards.key(source.name) in where


def combine(base, changes):
    """The value of a rule after these changes, by their priority."""
    value = base
    for change in sorted(changes, key=lambda c: PRIORITY.index(c.how)):
        if change.how == "plus":
            value += change.value
        elif change.how == "at_most":
            value = min(value, change.value)
        else:
            value = change.value
    return value


def value(name, owner):
    """What a rule says for this player now."""
    base, changes = RULES[name]
    return combine(base, [c for c in changes if applies(c.source, owner)])


def conflicts():
    """Rules where two cards of the same strength say different things, so that the order in
    this file would decide. The tests make sure that there are none."""
    found = []
    for name, (_, changes) in RULES.items():
        for how in ("becomes", "always"):
            if len({c.value for c in changes if c.how == how}) > 1:
                found.append(f"{name}: {', '.join(c.source.name for c in changes if c.how == how)}")
        if len({c.source for c in changes}) < len(changes):
            found.append(f"{name}: the same card twice")
    return found


# ---- conditions that are part of building a move

def see(place):
    """Where a condition is worked out: module.function."""
    return place


def look(place):
    module, _, name = place.partition(".")
    found = importlib.import_module(module)
    for part in name.split("."):
        found = getattr(found, part)
    return found


ELSEWHERE = {
    "can reach a system": see("actions.distances"),
    "can leave a system": see("actions.starts"),
    "may have this many ships in a system": see("actions.room_for_ships"),
    "may produce these units": see("actions.builds"),
    "may take a planet": see("actions.expansions"),
    "may take Mecatol Rex": see("actions.custodians"),
    "may build a structure": see("actions.construction"),
    "may research a technology": see("actions.prerequisites"),
    "may use a secondary ability": see("actions.follow_options"),
    "may score public objectives": see("goals.holds_home"),
    "can pay for an objective": see("goals.price"),
    "is a neighbor": see("position.Position.neighbors"),
    "is adjacent": see("position.Position.near"),
    "can fire space cannons": see("combat.cannons_at"),
    "may play an action card in its turn": see("components.from_hand"),
    "may play an action card about an agenda": see("lobby.playable"),
    "may make a deal": see("deals.lacks"),
    "may go on the expedition": see("expedition.options"),
    "has gained its breakthrough": see("table.own_breakthrough"),
    "the Fracture is in play": see("table.with_fracture")}


# ---- laws

BY_HAND = "a person has to carry this out"
LAWS = {
    "Anti-Intellectual Revolution": "a bot that researches destroys its cheapest ship",
    "Classified Document Leaks": "the bots don't score that secret yet",
    "Committee Formation": "the bots don't use it yet",
    "Conventions of War": "no bombardment of cultural planets",
    "Enforced Travel Ban": "no moves through alpha and beta wormholes",
    "Executive Sanctions": "at most 3 action cards in hand",
    "Fleet Regulations": "at most 4 command tokens in the fleet pool",
    "Homeland Defense Act": "any number of PDS on a planet",
    "Imperial Arbiter": "the bots don't use it yet",
    "Minister of Commerce": "1 trade good per neighbor after refilling commodities",
    "Minister of Exploration": "1 trade good for each new planet",
    "Minister of Industry": "the bots don't use it yet",
    "Minister of Peace": "the bots don't use it yet",
    "Minister of Policy": "1 more action card at the end of the status phase",
    "Minister of Sciences": "no resources for researching with Technology",
    "Minister of War": "the bots don't use it yet",
    "Prophecy of Ixth": "+1 for its fighters in combat, and the bot keeps the law only if it "
                        "produces 2 fighters each time",
    "Publicize Weapon Schematics": "war suns need no prerequisites and don't sustain damage",
    "Regulated Conscription": "1 infantry or fighter per resource",
    "Shared Research": "moves through nebulae",
    "Wormhole Reconstruction": "alpha and beta wormholes are connected",
    "Articles of War": BY_HAND,
    "Checks and Balances": "the bots don't use it yet, so " + BY_HAND,
    "Nexus Sovereignty": "no moves through the alpha and beta wormholes of the nexus",
    "Political Censure": "its owner plays no action cards",
    "Representative Government": "1 vote per player, and no planets for votes",
    "Search Warrant": BY_HAND}
LAWS = {cards.key(name): text for name, text in LAWS.items()}


# ---- what matters in this game now

def leaders(state, color):
    """The locked commanders and heroes in a player's area: (card, kind, name, what it needs)."""
    found = []
    faction = state["factions"].get(color, "")
    for card in table.as_list((state.get("report") or {}).get("open")):
        known = card["color"] == color and card["down"] and leader(card["name"], faction)
        if known:
            found.append((card, known[0], known[2], known[3]))
    return found


def standing(needed, position_of, rivals):
    """(how much it has, how much it needs), or None if nothing on the table shows it."""
    if not isinstance(needed, Count):
        return None
    have = needed.have(position_of)
    return None if have is None else (have, rivals if needed.need is ALL_RIVALS else needed.need)


def spoken(what, whose):
    """What is counted, in words for the chat: with "my", "your" or "its", and nothing short."""
    for short, long in (("MR", "Mecatol Rex"), ("TG", "trade goods"), ("CT", "command tokens")):
        what = re.sub(rf"\b{short}\b", long, what)
    return re.sub(r"\byour\b", whose, what)


def happened(seat, name):
    """An event that the table still shows at this moment."""
    turns = seat.state.get("turns") or {}
    if name == "Watchful Ojz":
        found = turns.get("passed")
        passed = {c for c, out in found.items() if out} if isinstance(found, dict) else set()
        return bool(seat.others) and set(seat.others) <= passed and seat.bot not in passed
    return False


def unlocks(state, seat_of):
    """The leaders whose condition is met now. The script in the game turns those of the bots
    face up, and only tells people about theirs. It never asks twice about a card."""
    found, done = [], state.get("leaders_done") or {}
    for color in state["players"]:
        locked = [l for l in leaders(state, color) if l[0]["guid"] not in done]
        if not locked:
            continue
        seat = seat_of(state, color)
        if not seat.player or seat.hint:
            continue   # we don't see its planets, so we'd only guess
        here = Position(seat)
        for card, kind, name, needed in locked:
            have = table.attempt(f"what unlocks {name}", standing, needed, here, len(seat.others))
            if have and have[0] >= have[1]:
                why = needed.what if have[1] == 1 else f"{have[0]} {needed.what}"
            elif happened(seat, name):
                why = "the last player to pass" if name == "Watchful Ojz" else needed.what
            else:
                continue
            why = spoken(why, "my" if color in (state.get("bots") or {}) else "your")
            found.append({"guid": card["guid"], "color": color, "name": name, "kind": kind,
                          "why": why, "unsure": name in UNSURE_LEADERS})
    return found


def noted(state, color, name, why):
    """The same for an event that happens right now, if this player has that leader locked."""
    done = state.get("leaders_done") or {}
    return [{"guid": card["guid"], "color": color, "name": found, "kind": kind, "why": why}
            for card, kind, found, _ in leaders(state, color)
            if found == name and card["guid"] not in done]


def moments(state, answer):
    """Leaders that an answer of the bots unlocks, because of what is about to happen."""
    found, does = [], [(answer.get("bot") or state.get("target"), answer.get("steps"))]
    does += [(one.get("bot"), one.get("steps")) for one in
             [*table.as_list(answer.get("follow")), answer.get("settle") or {}]]
    for bot, steps in does:
        if any(s["do"] == "build" and s["units"].get("War Sun") for s in steps or ()):
            found += noted(state, bot, "Magmus", "a war sun")
    fight = answer.get("fight") or {}
    where = {p["name"] for p in table.as_list(table.systems_of(state.get("report") or {}).get(
        str((state.get("fight") or {}).get("tile")), {}).get("planets"))}
    if position.MECATOL in where:
        for color in {r.get("color") for r in table.as_list(fight.get("rolls"))
                      if r.get("kind") in ("spaceCombat", "groundCombat")}:
            found += noted(state, color, "Rickar Rickani", "a combat in the Mecatol Rex system")
    return found


def told_to(state, color, kind):
    """Someone typed !unlock: the locked leader of this kind, whatever its condition."""
    return [{"guid": card["guid"], "color": color, "name": name, "kind": found, "why": "",
             "told": True} for card, found, name, _ in leaders(state, color) if found == kind]


def draws(state, seat_of):
    """How many action cards each bot draws in the status phase, and how many it may keep, for
    those with something that changes it."""
    found = {}
    for bot in state.get("bots") or {}:
        seat = seat_of(state, bot)
        count, keep = (seat.rule(f"action cards {when}") for when in ("after scoring", "in hand"))
        returns = int(cards.key("Scheming") in seat.abilities)
        if (count, keep) != (1, 7):
            found[bot] = {"count": count, "keep": keep, "returns": returns}
    return found


def progress_of_leaders(state, seat):
    """For the bot itself: how far its locked leaders are."""
    here, result = Position(seat), []
    for _, kind, name, needed in leaders(state, seat.bot):
        have = table.attempt(f"what unlocks {name}", standing, needed, here, len(seat.others))
        result.append(f"{kind} {name}: " + (f"{have[0]} of {have[1]} {needed.what}" if have
                                            else needed.what if needed else "see its card"))
    return result


def active(state, seat_of):
    """The lines for !conditions: everything that counts in this game now. The secret
    objectives of the bots stay out of it."""
    report = state.get("report") or {}
    lines = ["Conditions in this game now:"]
    seats = {color: seat_of(state, color) for color in state["players"]}
    places_of = {c: Position(s) for c, s in seats.items() if s.player}
    scored = {c: {cards.key(n) for n in table.as_list(s.player.get("objectives"))}
              for c, s in seats.items()}
    decks = report.get("objectives") or {}
    for name in [n for deck in ("Public Objectives I", "Public Objectives II")
                 for n in table.as_list(decks.get(deck))]:
        fields = next((line.split("|") for where, line in cards.ENTRIES.get(cards.key(name), [])
                       if where == "public_objectives"), None)
        needed = OBJECTIVES.get(cards.key(name))
        if not fields:
            continue
        parts = []
        for color, here in places_of.items():
            have = needed and table.attempt(name, standing, needed, here, len(seats) - 1)
            if cards.key(name) in scored[color]:
                parts.append(f"{color} scored")
            elif have:
                parts.append(f"{color} {have[0]}/{have[1]}")
        lines.append(f"Objective {fields[0]} ({fields[2]} VP): "
                     + (spoken(needed.what, "their") + ". " if needed else "check it yourself. ") + ", ".join(parts))
    for color, here in places_of.items():
        for _, kind, name, needed in leaders(state, color):
            have = table.attempt(f"what unlocks {name}", standing, needed, here, len(seats) - 1)
            lines.append(f"{color}'s {kind} {name}: " + (
                f"{have[0]}/{have[1]} {spoken(needed.what, 'its')}" if have
                else f"{spoken(needed.what, 'its')}. " + (
                    "I see that when it happens" if name in SEEN_LATER
                    or name == "Magmus" and color in (state.get("bots") or {})
                    else f"I can't see that, so type !unlock {color.lower()} when it is met")
                if needed else "read its card"))
    holders = {cards.key(n): p["color"] for p in table.as_list(report.get("players"))
               for n in table.as_list(p.get("laws"))}
    names = dict.fromkeys([*table.as_list(report.get("laws")), *(
        n for p in table.as_list(report.get("players")) for n in table.as_list(p.get("laws")))])
    for name in names:
        owner = holders.get(cards.key(name))
        lines.append(f"Law {name}" + (f" ({owner})" if owner else "") + ": "
                     + LAWS.get(cards.key(name), "I don't know this law, so " + BY_HAND))
    if len(names) == 0:
        lines.append("No laws are in play.")
    return lines
