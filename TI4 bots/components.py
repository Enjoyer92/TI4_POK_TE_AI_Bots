"""Component actions: action cards that say ACTION, leaders, relics, relic fragments,
technologies, faction abilities, legendary planets and promissory notes.

Each function in EFFECTS knows one card. It returns the ways to use it now, the best first:
(what it does, steps, todo). The steps are done by the script in the game, and todo by a
person. A card without a function can be used too: then the LLM names the target aloud, and
a person carries it out."""
import re
from collections import Counter

import actions
import cards
import combat
import deals
import fracture
import goals
import table

MECATOL = "Mecatol Rex"
SHIP_NAMES = {"CV": "Carrier", "CR": "Cruiser", "DD": "Destroyer", "DN": "Dreadnought",
              "ftr": "Fighter"}


class Board:
    """What the effects need to know about the map."""

    def __init__(self, seat):
        self.seat, self.bot = seat, seat.bot
        self.position = goals.Position(seat)
        self.homes = {str(t): c for c, t in (seat.report.get("homes") or {}).items()}
        self.owner = {p["name"]: color for color, planets
                      in (seat.report.get("planets") or {}).items()
                      for p in table.as_list(planets)}
        self.places = [(s, p, r) for s in seat.map for p, r in seat.planets_in(s)]

    def held_by(self, planet, region):
        return self.owner.get(planet["name"]) or region["owner"]

    def mine(self):
        """The bot's own planets: (system, planet, region), the most valuable first."""
        found = [x for x in self.places if x[1]["name"] in self.seat.planets]
        return sorted(found, key=lambda x: -(x[1]["resources"] + x[1]["influence"]))

    def theirs(self):
        """The planets of others: (system, planet, region, color). Those of the player with
        the most points come first."""
        found = [(s, p, r, self.held_by(p, r)) for s, p, r in self.places]
        return sorted((x for x in found if x[3] in self.seat.others),
                      key=lambda x: (-self.score(x[3]), -(x[1]["resources"] + x[1]["influence"])))

    def score(self, color):
        return next((p.get("score") or 0 for p in table.as_list(self.seat.report.get("players"))
                     if p["color"] == color), 0)

    def rivals(self):
        return sorted(self.seat.others, key=lambda c: -self.score(c))

    def ships(self, system, color=None):
        units = system["regions"][0]["units"].get(color or self.bot, {})
        return {k: n for k, n in units.items() if n and k in (*goals.BIG_SHIPS, "ftr")}

    def strangers(self, system):
        """The others who have ships in a system."""
        return [c for c in system["regions"][0]["units"] if c != self.bot
                and self.ships(system, c)]

    def docks(self):
        return [s for s in self.seat.map
                if any(r["units"].get(self.bot, {}).get("SD") for r in s["regions"])]

    def near(self, system):
        """The systems next to one, as they are on the map."""
        tiles = set(self.position.near(system))
        return [s for s in self.seat.map if s["tile"] in tiles]

    def room(self, system):
        """How many more ships fit under the fleet limit."""
        return self.seat.fleet_limit() - sum(n for k, n in self.ships(system).items()
                                             if k != "ftr")

    def tile(self, system):
        return actions.names_of(self.seat, system)


# ---- steps

def strike(color, system, units, planet=None):
    """Destroys units of any player."""
    text = combat.words(units)
    return {"do": "strike", "color": color, "tile": system["tile"], "planet": planet,
            "units": units, "text": f"Remove {text} of {color} from "
            + (planet or f"tile {system['tile']}") + "."}


def turn_theirs(color, names):
    return {**actions.turn_planets(names, True), "of": color,
            "text": f"Exhaust {' and '.join(names)} of {color}."}


def token_back(bot, system):
    return {"do": "uncommand", "tile": system["tile"],
            "text": f"Return the command token of {bot} from tile {system['tile']} to its "
                    "reinforcements."}


def token_to(color, system):
    return {"do": "command", "of": color, "tile": system["tile"],
            "text": f"Put a command token of {color} from its reinforcements in tile "
                    f"{system['tile']}."}


def frontier(board, system):
    return {"do": "explore", "tile": system["tile"], "now": True,
            "text": f"Explore the frontier token in tile {system['tile']}."}


def ground(board, system, planet, units):
    return actions.place(board.seat, system, units, planet["name"])


def research(board, but=(), limit=8):
    """Technologies that the bot can research now: (what, steps)."""
    found = actions.technology(board.seat)
    found = [o for o in found if not any(s["do"] == "planets" and set(s["names"]) & set(but)
                                         for s in o["steps"])]
    return [(o["action"], o["steps"]) for o in found[:limit]]


def spend_influence(seat, amount):
    """The steps that pay this much influence with planets and trade goods, or None."""
    chosen = actions.cheapest(seat.ready, amount)
    if chosen:
        return [actions.turn_planets(chosen, True)]
    rest = amount - sum(p["influence"] for p in seat.ready.values())
    if rest > seat.goods:
        return None
    used = [n for n, p in seat.ready.items() if p["influence"]]
    return [actions.turn_planets(used, True), {
        "do": "pay", "count": rest, "text": f"Take {rest} trade goods from {seat.bot}, back to the supply."}]


# ---- action cards

def cripple_defenses(b):
    for s, p, r, color in b.theirs():
        if r["units"].get(color, {}).get("PDS"):
            n = r["units"][color]["PDS"]
            yield f"destroy {n} PDS of {color} on {p['name']}", [
                strike(color, s, {"PDS": n}, p["name"])], []


def economic_initiative(b):
    names = [n for n in b.position.trait_names("cultural") if n in b.seat.exhausted]
    if names:
        yield f"ready {' and '.join(names)}", [actions.turn_planets(names, False)], []


def focused_research(b):
    if b.seat.goods >= 4:
        paid = {"do": "pay", "count": 4, "text": f"Take 4 trade goods from {b.bot}, back to the supply."}
        for what, steps in research(b):
            yield f"spend 4 trade goods and {what}", [paid, *steps], []


def frontline_deployment(b):
    for s, p, _ in b.mine()[:5]:
        yield f"place 3 infantry on {p['name']}", [ground(b, s, p, {"inf": 3})], []


def ghost_ship(b):
    if b.seat.left("DD"):
        for s in b.seat.map:
            if b.position.wormholes(s) and s["tile"] not in b.homes and not b.strangers(s) \
                    and b.room(s) > 0:
                yield f"place 1 destroyer in {b.tile(s)}", [
                    actions.place(b.seat, s, {"DD": 1})], []


def industrial_initiative(b):
    count = len(b.position.trait_names("industrial"))
    if count:
        yield f"gain {count} trade goods", [actions.add_goods(b.bot, count)], []


def insubordination(b):
    for color in b.rivals():
        player = next((p for p in table.as_list(b.seat.report.get("players"))
                       if p["color"] == color), {})
        if (player.get("commandTokens") or {}).get("tactics"):
            yield f"remove 1 command token from {color}'s tactic pool", [{
                "do": "spend", "pool": "tactics", "of": color,
                "text": f"Return 1 command token from {color}'s tactic pool to the "
                        "reinforcements."}], []


def lucky_shot(b):
    tiles = {p["tile"] for p in b.seat.planets.values()}
    found = [(kind, color, s) for s in b.seat.map if s["tile"] in tiles for color in b.strangers(s)
             for kind in ("DN", "CR", "DD") if b.ships(s, color).get(kind)]
    for kind, color, s in sorted(found, key=lambda f: ("DN", "CR", "DD").index(f[0])):
        yield f"destroy a {SHIP_NAMES[kind].lower()} of {color} in {b.tile(s)}", [
            strike(color, s, {SHIP_NAMES[kind]: 1})], []


def mining_initiative(b):
    best = max(b.mine(), key=lambda x: x[1]["resources"], default=None)
    if best and best[1]["resources"]:
        n = best[1]["resources"]
        yield f"gain {n} trade goods for {best[1]['name']}", [actions.add_goods(b.bot, n)], []


def plague(b):
    found = [(r["units"].get(c, {}).get("inf") or 0, s, p, c) for s, p, r, c in b.theirs()]
    for n, s, p, color in sorted(found, key=lambda f: -f[0])[:5]:
        if n:
            yield f"roll for each of the {n} infantry of {color} on {p['name']}, and destroy one " \
                "for every 6 or more", [{"do": "plague", "color": color, "tile": s["tile"],
                                         "planet": p["name"], "count": n, "text":
                                         f"Roll {n} dice for {color}'s infantry on {p['name']}. "
                                         "Each 6 or more destroys 1."}], []


def reactor_meltdown(b):
    for s, p, r, color in b.theirs():
        if r["units"].get(color, {}).get("SD") and s["tile"] not in b.homes:
            yield f"destroy the space dock of {color} on {p['name']}", [
                strike(color, s, {"Space Dock": 1}, p["name"])], []


def repeal_law(b):
    for law in table.as_list(b.seat.report.get("laws")):
        yield f"discard the law {law}", [], [f"Put the law {law} on the agenda discard pile."]


def rise_of_a_messiah(b):
    steps = [ground(b, s, p, {"inf": 1}) for s, p, _ in b.mine()]
    if steps:
        yield f"place 1 infantry on each of your {len(steps)} planets", steps, []


def signal_jamming(b):
    fleets = [s for s in b.seat.map if b.ships(s)]
    around = {x["tile"]: x for s in fleets for x in (s, *b.near(s))}
    for color in b.rivals():
        spots = [s for t, s in around.items() if t not in b.homes
                 and color not in s["regions"][0]["commanders"]
                 and (b.ships(s, color) or any(b.held_by(p, r) == color
                                               for p, r in b.seat.planets_in(s)))]
        for s in spots[:2]:
            yield f"place a command token of {color} in {b.tile(s)}", [token_to(color, s)], []


def spy(b):
    for color in b.rivals()[:3]:
        yield f"take 1 random action card from {color}", [], [
            f"Move 1 random action card from {color}'s hand to {b.bot}'s hand, face down."]


def tactical_bombardment(b):
    stats = combat.stats_of(b.seat.report, b.bot)
    for s in b.seat.map:
        if any(combat.ability(stats, combat.NAME_OF.get(k, k), "bombardment")
               for k in b.ships(s)):
            names = {}
            for p, r in b.seat.planets_in(s):
                if b.held_by(p, r) in b.seat.others:
                    names.setdefault(b.held_by(p, r), []).append(p["name"])
            if names:
                what = " and ".join(f"{', '.join(n)} of {c}" for c, n in names.items())
                yield f"exhaust {what}", [turn_theirs(c, n) for c, n in names.items()], []


def unexpected_action(b):
    found = [s for s in b.seat.map if b.bot in s["regions"][0]["commanders"]]
    for s in sorted(found, key=lambda s: -sum(b.ships(s).values()))[:4]:
        yield f"take your command token out of {b.tile(s)}", [token_back(b.bot, s)], []


def unstable_planet(b):
    for s, p, r, color in b.theirs():
        if "hazardous" in str(p.get("trait")):
            n = min(3, r["units"].get(color, {}).get("inf") or 0)
            yield f"exhaust {p['name']} of {color}" + (f" and destroy {n} infantry there" if n
                                                       else ""), [
                turn_theirs(color, [p["name"]]),
                strike(color, s, {"Infantry": n}, p["name"]) if n else None], []


def uprising(b):
    ready = b.seat.report.get("ready") or {}
    for s, p, r, color in sorted(b.theirs(), key=lambda x: -x[1]["resources"]):
        if s["tile"] not in b.homes and p["resources"] \
                and any(x["name"] == p["name"] for x in table.as_list(ready.get(color))):
            yield f"exhaust {p['name']} of {color} and gain {p['resources']} trade goods", [
                turn_theirs(color, [p["name"]]), actions.add_goods(b.bot, p["resources"])], []


def war_effort(b):
    if b.seat.left("CR"):
        for s in b.seat.map:
            if b.ships(s) and b.room(s) > 0:
                yield f"place 1 cruiser in {b.tile(s)}", [
                    actions.place(b.seat, s, {"CR": 1})], []


def fighter_conscription(b):
    spots = [s for s in b.seat.map if not b.strangers(s) and (
        s in b.docks() or any(actions.ship_values(b.seat, k)[1] for k in b.ships(s)
                              if k != "ftr"))]
    if spots:
        yield f"place 1 fighter in each of {len(spots)} systems", [
            actions.place(b.seat, s, {"ftr": 1}) for s in spots], []


def impersonation(b):
    paid = spend_influence(b.seat, 3)
    if paid:
        yield f"spend 3 influence ({actions.payment_text(paid)}) and draw 1 secret objective", [
            *paid, actions.draw_secret(b.seat)], []


def plagiarize(b):
    paid = spend_influence(b.seat, 5)
    known = {cards.key(line.split("|")[0]): line.split("|")[0] for line
             in cards.SECTIONS["technologies"].splitlines() if not line.startswith("#")}
    owned = {cards.key(t) for p in table.as_list(b.seat.report.get("players"))
             if p["color"] in b.position.neighbors() for t in table.as_list(p.get("technologies"))}
    for name in sorted(owned & set(known) - b.seat.techs) if paid else ():
        yield f"spend 5 influence ({actions.payment_text(paid)}) and gain {known[name]}", [*paid, {
            "do": "technology", "name": known[name], "text":
            f"Take the technology card {known[name]} and put it in {b.bot}'s area."}], []


def frontier_near_ships(b):
    around = {x["tile"]: x for s in b.seat.map if b.ships(s) for x in (s, *b.near(s))}
    for s in around.values():
        if "frontier token" in s["regions"][0]["tokens"]:
            yield f"explore the frontier token in {b.tile(s)}", [frontier(b, s)], []


def refit_troops(b):
    found = [(s, p, r["units"].get(b.bot, {}).get("inf") or 0) for s, p, r in b.mine()]
    if b.seat.left("mech"):
        for s, p, n in found[:8]:
            if n:
                yield f"replace 1 infantry on {p['name']} with a mech", [
                    ground(b, s, p, {"mech": 1}),
                    strike(b.bot, s, {"Infantry": 1}, p["name"])], []


def scuttle(b):
    found = [(combat.COST[combat.NAME_OF[k]], k, s) for s in b.seat.map for k in b.ships(s)
             if k != "ftr" and k in SHIP_NAMES]
    for cost, kind, s in sorted(found, key=lambda f: -f[0])[:3]:
        yield f"return 1 {SHIP_NAMES[kind].lower()} from {b.tile(s)} and gain {cost} trade " \
            "goods", [strike(b.bot, s, {SHIP_NAMES[kind]: 1}), actions.add_goods(b.bot, cost)], []


def seize_artifact(b):
    for color in sorted(b.position.neighbors()):
        yield f"take 1 relic fragment from {color}, if it has one", [], [
            f"{color} gives 1 relic fragment to {b.bot}. {b.bot} chooses the kind."]


def brilliance(b):
    for name, planet in b.seat.exhausted.items():
        if planet["tech"]:
            yield f"ready {name}", [actions.turn_planets([name], False)], []


# ---- fragments, relics and technologies. "card" is the card on the table.

def purge(b, card):
    return actions.put(b.bot, card, "purge")


def exhaust(card):
    return {"do": "turn", "guid": card["guid"], "down": True, "text": f"Exhaust {card['name']}."}


def relic(b):
    return {"do": "relic", "text": f"Draw 1 relic, put it in {b.bot}'s area and do what it says "
                                   "when you gain it."}


def fragments(b):
    """3 fragments of one kind are worth a relic. Unknown ones count as any kind."""
    kinds = {}
    for card in goals.fragments(b.position) or []:
        kinds.setdefault(cards.key(card["name"]).split("relic")[0], []).append(card)
    wild, need = kinds.pop("unknown", []), 2 if "naazrokha" in cards.key(b.seat.faction) else 3
    for kind, found in kinds.items():
        if len(found) + len(wild) >= need:
            used = (found + wild)[:need]
            yield f"purge {need} {kind} relic fragments and gain 1 relic", [
                *(purge(b, c) for c in used), relic(b)], []


def enigmatic_device(b, card):
    paid = actions.pay(b.seat, 6)
    used = [n for s in paid or [] if s and s["do"] == "planets" for n in s["names"]]
    for what, steps in research(b, used) if paid else ():
        yield f"spend 6 resources ({actions.payment_text(paid)}), purge it and {what}", [
            *paid, purge(b, card), *steps], []


def silver_flame(b, card):
    text = actions.text_of(card["name"], "relics")
    opened = [] if b.seat.report.get("fracture") else [fracture.step(b.seat, card["name"])]
    yield "roll 1 die and purge it: 10 = +1 VP; else purge your home system and its units, and " \
        "you can't score public objectives. Also brings the Fracture into play", \
        [purge(b, card), *opened], [f"Roll 1 die for The Silver Flame, and do what it says: {text}"]


def dynamis_core(b, card):
    limit = (b.seat.report.get("commodity_limits") or {}).get(b.bot) or 0
    if limit:
        yield f"gain {limit} trade goods and purge it", [
            actions.add_goods(b.bot, limit), purge(b, card)], []


def circlet(b, card):
    for s in b.seat.map:
        if "frontier token" in s["regions"][0]["tokens"] and not b.strangers(s):
            yield f"explore the frontier token in {b.tile(s)}", [exhaust(card), frontier(b, s)], []


def book_of_latvinia(b, card):
    if set(actions.SPECIALTIES) <= {p["tech"] for p in b.seat.planets.values()
                                    if isinstance(p["tech"], str)}:
        yield "gain 1 victory point and purge it", [
            actions.points_step(b.seat, 1, " for the Book of Latvinia"), purge(b, card)], []
    else:
        yield "take the speaker token and purge it", [{
            "do": "speaker", "to": b.bot, "text": f"Give {b.bot} the speaker token."},
            purge(b, card)], []


def nano_forge(b, card):
    for s, p, _ in b.mine():
        if s["tile"] not in b.homes and not p.get("legendary"):
            yield f"attach it to {p['name']}, which gives +2 resources and +2 influence", [
                actions.put(b.bot, {**card, "planet": p["name"]}, "planet")], [
                f"Put the Nano-Forge token on {p['name']}."]


def sling_relay(b, card):
    for s in b.docks():
        if b.strangers(s) or b.room(s) <= 0:
            continue
        for kind in ("DN", "CV", "CR", "DD"):
            paid = actions.pay(b.seat, combat.COST[combat.NAME_OF[kind]])
            if paid is not None and b.seat.left(kind):
                yield f"produce 1 {SHIP_NAMES[kind].lower()} in {b.tile(s)} " \
                    f"({actions.payment_text(paid)})", [
                        exhaust(card), *paid, actions.place(b.seat, s, {kind: 1})], []


def production_biomes(b, card):
    if b.seat.pools.get("strategy"):
        for color in b.rivals()[::-1][:3]:
            yield f"spend 1 strategy token to gain 4 trade goods, and {color} gains 2", [
                exhaust(card), actions.spend_token(b.seat), actions.add_goods(b.bot, 4),
                actions.add_goods(color, 2)], []


def lazax_gate_folding(b, card):
    for s, p, _ in b.mine():
        if p["name"] == MECATOL:
            yield "place 1 infantry on Mecatol Rex", [
                exhaust(card), ground(b, s, p, {"inf": 1})], []


def nanomachines(b, card):
    if b.seat.left("PDS"):
        for s, p, r in b.mine()[:4]:
            if (r["units"].get(b.bot, {}).get("PDS") or 0) < 2:
                yield f"place 1 PDS on {p['name']}", [
                    exhaust(card), ground(b, s, p, {"PDS": 1})], []


# ---- faction abilities and leaders

def star_forge(b, card=None):
    for s in b.seat.map if b.seat.pools.get("strategy") else ():
        if b.ships(s).get("WS"):
            spend = actions.spend_token(b.seat)
            yield f"spend 1 strategy token to place 2 fighters in {b.tile(s)}", [
                spend, actions.place(b.seat, s, {"ftr": 2})], []
            if b.room(s) > 0 and b.seat.left("DD"):
                yield f"spend 1 strategy token to place 1 destroyer in {b.tile(s)}", [
                    spend, actions.place(b.seat, s, {"DD": 1})], []


def inferno(b, card=None):
    for s in b.seat.map if b.seat.pools.get("strategy") and b.seat.left("CR") else ():
        if b.ships(s).get("FS") and b.room(s) > 0:
            yield f"spend 1 strategy token to place 1 cruiser in {b.tile(s)}", [
                actions.spend_token(b.seat), actions.place(b.seat, s, {"CR": 1})], []


def orbital_drop(b, card=None):
    for s, p, _ in b.mine()[:5] if b.seat.pools.get("strategy") else ():
        yield f"spend 1 strategy token to place 2 infantry on {p['name']}", [
            actions.spend_token(b.seat), ground(b, s, p, {"inf": 2})], []


def stall_tactics(b, card=None):
    for name in b.seat.hand:
        if actions.text_of(name, "action_cards"):
            yield f"discard {name}", [discard(b, name)], []


def fabrication(b, card=None):
    kinds = {}
    for found in goals.fragments(b.position) or []:
        kinds.setdefault(cards.key(found["name"]).split("relic")[0], []).append(found)
    for kind, found in kinds.items():
        if len(found) > 1:
            yield f"purge 2 {kind} relic fragments and gain 1 relic", [
                *(purge(b, c) for c in found[:2]), relic(b)], []
        yield f"purge 1 {kind} relic fragment and gain 1 command token in tactics", [
            purge(b, found[0]), actions.add_tokens(b.bot, (1, 0, 0))], []


def umbat(b, card):
    for s in b.seat.map:
        if b.ships(s).get("WS") or b.ships(s).get("FS"):
            for kinds in (("DN",), ("CV", "CR"), ("CR", "CR"), ("CV",), ("CR", "DD"), ("CR",)):
                paid = actions.pay(b.seat, sum(combat.COST[combat.NAME_OF[k]] for k in kinds))
                need = Counter(kinds)
                if paid is not None and b.room(s) >= len(kinds) \
                        and all(b.seat.left(k) >= n for k, n in need.items()):
                    names = combat.words({SHIP_NAMES[k]: n for k, n in need.items()})
                    yield f"produce {names} in {b.tile(s)} ({actions.payment_text(paid)})", [
                        exhaust(card), *paid, actions.place(b.seat, s, dict(need))], []


def letani_ospha(b, card):
    """The Arborec's agent makes a ship of the bot larger."""
    for old, new in (("CR", "DN"), ("DD", "CV"), ("DD", "CR"), ("CV", "DN")):
        spots = [s for s in b.seat.map if b.ships(s).get(old)]
        spots.sort(key=lambda s: -sum(b.ships(s).values()))   # where the bot is strongest
        if b.seat.left(new) > 0:
            for s in spots[:2 if old == "CR" else 1]:
                yield f"replace 1 {SHIP_NAMES[old].lower()} with 1 {SHIP_NAMES[new].lower()} in " \
                    f"{b.tile(s)}", [exhaust(card), strike(b.bot, s, {SHIP_NAMES[old]: 1}),
                                     actions.place(b.seat, s, {new: 1})], []


def jace_x(b, card):
    spots = [s for s in b.seat.map if b.bot in s["regions"][0]["commanders"]]
    if len(spots) > 1:
        yield f"take your {len(spots)} command tokens off the board and purge it", [
            *(token_back(b.bot, s) for s in spots), purge(b, card)], []


CARDS = {cards.key(name): effect for name, effect in {
    "Cripple Defenses": cripple_defenses, "Economic Initiative": economic_initiative,
    "Focused Research": focused_research, "Frontline Deployment": frontline_deployment,
    "Ghost Ship": ghost_ship, "Industrial Initiative": industrial_initiative,
    "Insubordination": insubordination, "Lucky Shot": lucky_shot,
    "Mining Initiative": mining_initiative, "Plague": plague,
    "Reactor Meltdown": reactor_meltdown, "Repeal Law": repeal_law,
    "Rise of a Messiah": rise_of_a_messiah, "Signal Jamming": signal_jamming, "Spy": spy,
    "Tactical Bombardment": tactical_bombardment, "Unexpected Action": unexpected_action,
    "Unstable Planet": unstable_planet, "Uprising": uprising, "War Effort": war_effort,
    "Fighter Conscription": fighter_conscription, "Impersonation": impersonation,
    "Plagiarize": plagiarize, "Exploration Probe": frontier_near_ships,
    "Refit Troops": refit_troops, "Scuttle": scuttle, "Seize Artifact": seize_artifact,
    "Brilliance": brilliance}.items()}
EFFECTS = {cards.key(name): effect for name, effect in {
    "Enigmatic Device": enigmatic_device, "Dynamis Core": dynamis_core,
    "The Silver Flame": silver_flame,
    "Circlet of the Void": circlet, "Book of Latvinia": book_of_latvinia,
    "Nano-Forge": nano_forge, "Sling Relay": sling_relay, "Production Biomes": production_biomes,
    "Lazax Gate Folding": lazax_gate_folding, "Nanomachines": nanomachines, "Umbat": umbat, "Letani Ospha": letani_ospha,
    "Jace X. 4th Air Legion": jace_x}.items()}
ABILITIES = {cards.key(name): effect for name, effect in {
    "Star Forge": star_forge, "The Inferno": inferno, "Orbital Drop": orbital_drop,
    "Stall Tactics": stall_tactics, "Fabrication": fabrication}.items()}
# These need something that we don't see on the table.
UNSEEN = {cards.key("Puppets of the Blade")}


# ---- what the bot can use now

def discard(b, name):
    return {"do": "giveback", "name": name, "deck": "Actions",
            "text": f"Discard {name} from {b.bot}'s hand."}


def affordable(seat, text):
    """False if the text asks for tokens or trade goods that the bot doesn't have."""
    goods = re.search(r"[Ss]pend (\d+) TG", text)
    return not (goods and int(goods[1]) > seat.goods) \
        and not ("strategy CT" in text and not seat.pools.get("strategy"))


def by_hand(b, name, text, steps):
    """A card that a person carries out. The LLM names the target for that."""
    return (text.rstrip("."), steps,
            [actions.Choice(f"Do what {name} says for {b.bot}: {text}")])


def from_hand(b):
    if not b.seat.rule("can play action cards"):
        return
    for name in dict.fromkeys(cards.playable(b.seat.hand, "ACTION")):
        text, effect = actions.text_of(name, "action_cards"), CARDS.get(cards.key(name))
        found = list(effect(b)) if effect else \
            [by_hand(b, name, text, [])] if affordable(b.seat, text) else []
        for what, steps, todo in found[:4]:
            yield name, what, [discard(b, name), *steps], todo


def on_the_table(b):
    """Cards in the bot's area that say ACTION. Exhausted ones and locked heroes lie face
    down, and action cards or notes in the area are there by mistake."""
    for card in table.as_list((b.seat.state.get("loose") or {}).get("area")):
        if card["color"] != b.bot or card["down"]:
            continue
        for where, line in cards.ENTRIES.get(cards.key(card["name"]), []):
            text, kind = line.split("|")[-1], where.split(", ")[-1]
            if kind == "breakthrough" and not b.seat.breakthrough:
                continue   # it lies there from the start, before the bot has gained it
            # A legendary planet has the same entry as its ability, but another card.
            if "ACTION" not in text or kind in ("action_cards", "note") \
                    or "relicfragment" in cards.key(card["name"]) \
                    or kind == "legendary_abilities" and card["name"] in b.seat.planets:
                continue
            effect, text = EFFECTS.get(cards.key(card["name"])), text.split("ACTION", 1)[1]
            if effect:
                found = list(effect(b, card))
            elif affordable(b.seat, text):
                steps = [purge(b, card)] if kind == "hero" or "purge" in text and kind == "relics" \
                    else [exhaust(card)] if kind == "agent" or text.startswith(" exh") else []
                found = [by_hand(b, card["name"], text.strip(" :"), steps)]
            else:
                found = []
            for what, steps, todo in found[:6]:
                yield card["name"], what, steps, todo
            break


def of_the_faction(b):
    for line in cards.FACTIONS.get(cards.key(b.seat.faction), []):
        fields = line.split("|")
        if len(fields) < 3 or fields[0] not in ("ability", "flagship") \
                or "ACTION" not in fields[-1] or cards.key(fields[1]) in UNSEEN:
            continue
        effect = ABILITIES.get(cards.key(fields[1]))
        text = fields[-1].split("ACTION", 1)[1].strip(" :")
        found = list(effect(b)) if effect else \
            [by_hand(b, fields[1], text, [])] if affordable(b.seat, text) else []
        for what, steps, todo in found[:4]:
            yield fields[1], what, steps, todo


def notes(b):
    """Promissory notes of others in the bot's hand that are played as an action."""
    for name in dict.fromkeys(b.seat.hand):
        for where, line in cards.ENTRIES.get(cards.key(name), []):
            faction, _, kind = where.partition(", ")
            text = line.split("|")[-1]
            if kind == "note" and "ACTION" in text \
                    and cards.key(faction) != cards.key(b.seat.faction):
                what = text.split("ACTION", 1)[1].strip(" :")
                if "keep" in text and name not in ("Sever", "Share Knowledge"):
                    yield name, what, [{   # it only has to lie in the bot's area
                        "do": "handover", "from": b.bot, "name": name, "key": deals.plain(name),
                        "to": "area", "text": f"Put {name} from {b.bot}'s hand in its area."}], []
                    continue
                yield name, what, [], [
                    actions.Choice(f"Move {name} from {b.bot}'s hand to its area, and do what it "
                                   f"says: {text}")]


def options(seat):
    """All component actions of a bot. They end its turn, as any other action."""
    b, result = Board(seat), []
    sources = [("", lambda b: (("relic fragments", *f) for f in fragments(b))),
               ("action card ", from_hand), ("", on_the_table), ("", of_the_faction),
               ("promissory note ", notes)]
    for kind, source in sources:
        for name, what, steps, todo in table.attempt("component actions", lambda f: list(f(b)),
                                                     source) or []:
            o = actions.option(f"component action, {kind}{name}: {what}", steps, todo)
            if any(isinstance(text, actions.Choice) for text in todo):
                o["note"] = "A person carries it out. If it needs a target or a choice, you are " \
                            "asked for it next, so have one that is possible."
            result.append(o)
    return result


# ---- the end of a turn

def end_of_turn(seat):
    """Legendary planets that give something at the end of each turn of their owner. It is
    free, so the bots always take it: (steps, what for the chat). The script asks for it when
    everything else in the turn is done, if one of these cards (BONUS there) lies ready."""
    b, steps, texts = Board(seat), [], []
    area = [c for c in table.as_list((seat.state.get("loose") or {}).get("area"))
            if c["color"] == b.bot and not c["down"]]
    here = {p["name"]: (s, p) for s, p, _ in b.mine()}
    home = next((x for x in b.mine() if x[0]["tile"] in b.homes), None)
    best = home or next(iter(b.mine()), None)
    for card in area:
        name = cards.key(card["name"])
        if name == cards.key("Exterrix Headquarters") and "Mallice" in here:
            gain, text = [actions.add_goods(b.bot, 2)], "2 trade goods"
        elif name == cards.key("The Atrament") and "Primor" in here:
            gain, text = [ground(b, *here["Primor"], {"inf": 2})], "2 infantry on Primor"
        elif name == cards.key("Imperial Arms Vault") and "Hope's End" in here:
            if seat.left("mech") and best:
                gain, text = [ground(b, best[0], best[1], {"mech": 1})], \
                    f"1 mech on {best[1]['name']}"
            else:
                gain, text = [actions.draw_actions(seat, 1)], "1 action card"
        elif name == cards.key("Mirage Flight Academy") and "Mirage" in here:
            spot = max((s for s in seat.map if b.ships(s)), default=None,
                       key=lambda s: sum(actions.ship_values(seat, k)[1] * n
                                         for k, n in b.ships(s).items() if k != "ftr")
                       - b.ships(s).get("ftr", 0))
            if not spot:
                continue
            gain, text = [actions.place(seat, spot, {"ftr": 2})], f"2 fighters in {b.tile(spot)}"
        else:
            continue
        steps += [exhaust(card), *gain]
        texts.append(f"{card['name']}: {text}")
    return steps, texts

