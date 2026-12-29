"""What a bot can do in the action phase.

options(state, bot) lists what it can do on its turn: play its strategy card, take a
tactical action, or pass. follow_options(state, bot, name) lists the ways to use the
secondary ability of someone else's strategy card. bot.py lets the LLM pick one by its
number, so it can't choose anything that isn't here. settle_options(state, item) lists
what it can do with a card it has just got, such as an exploration card. tidy(state) finds
cards of the bots that lie in the wrong place. Each option has:
    action  what happens, for the LLM and for the chat
    steps   what the script in the game does itself. "text" says the same for a person,
            who has to do it if the script can't.
    todo    what a person has to do on the table for the bot
    scoring what it does for the bot's objectives. Only the LLM sees this, because it can
            tell the others about a secret objective.
The best guess comes first. It is used when the LLM can't answer.

The attacks are in combat.py, and the component actions in components.py.
"""
import copy
import itertools
import re
import sys
from collections import Counter

import cards
import combat
import components
import conditions
import deals
import expedition
import fleets
import fracture
import goals
import table
from position import MECATOL, NEXUS, PIECES

POOLS = ("tactics", "fleet", "strategy")
SPECIALTIES = {"blue": "B", "green": "G", "red": "R", "yellow": "Y"}

# The ships that can carry ground forces: name, move, capacity, and the technology that
# improves them with the new values. Better ones of some factions count as normal ones.
TRANSPORTS = {"CV": ("carrier", 1, 4, "Carrier II", 2, 6),
              "DN": ("dreadnought", 1, 1, "Dreadnought II", 2, 1),
              "WS": ("war sun", 1, 6, "War Sun", 2, 6)}
ALL_SHIPS = {**TRANSPORTS, "CR": ("cruiser", 2, 0, "Cruiser II", 3, 1),
             "DD": ("destroyer", 2, 0, "Destroyer II", 2, 0),
             "FS": ("flagship", 1, 3, "", 1, 3), "WS": ("war sun", 2, 6, "War Sun", 2, 6)}
SHIPS = ("CV", "CR", "DD", "DN", "FS", "WS")
# How many plastic pieces of each kind a player has. Infantry and fighters also have tokens.
SUPPLY = {"CV": 4, "DN": 5, "CR": 8, "DD": 8, "WS": 2, "FS": 1, "mech": 4, "SD": 3, "PDS": 6}
WAR_SUNS = {cards.key("War Sun"), cards.key("Prototype War Sun II")}


class Seat:
    """What a card needs to know about the bot that plays it. All of it is public."""

    def __init__(self, state, bot):
        report = state.get("report") or {}
        self.state, self.bot, self.report = state, bot, report
        self.hand = ((state.get("bots") or {}).get(bot) or {}).get("hand") or []
        self.faction = state["factions"].get(bot, "")
        self.player = next((p for p in table.as_list(report.get("players"))
                            if p["color"] == bot), {})
        self.others = [p for p in state["players"] if p != bot]
        known = {p["name"]: (tile, p) for tile, system in table.systems_of(report).items()
                 for p in table.as_list(system.get("planets"))}

        def mine(part):
            return {p["name"]: p for p in table.as_list((report.get(part) or {}).get(bot))}
        ready = mine("ready")
        self.planets = {name: {**p, "tile": known[name][0], "tech": known[name][1].get("tech")}
                        for name, p in mine("planets").items() if name in known}
        self.ready = {n: p for n, p in self.planets.items() if n in ready}
        self.exhausted = {} if report.get("ready") is None else \
            {n: p for n, p in self.planets.items() if n not in ready}
        self.pools = self.player.get("commandTokens") or {}
        self.goods = self.player.get("tradeGoods") or 0
        self.techs = {cards.key(n) for n in table.as_list(self.player.get("technologies"))}
        owner = conditions.Owner(report, bot, self.faction)
        self.laws, self.held, self.abilities = owner.laws, owner.held, owner.abilities
        self.breakthrough = table.own_breakthrough(report, bot, self.faction)
        # Its AI Development Algorithm, if that lies there ready.
        self.algorithm = next((c for c in deals.open_cards(state, bot) if cards.key(c["name"])
                               == cards.key("AI Development Algorithm")), None)
        self.map = table.read_map(report.get("hexSummary"))
        self.hint = None
        # Without its planet cards, a bot still has the planets of the systems it is alone in.
        alone = {system["tile"] for system in self.map
                 if {color for r in system["regions"] for color in r["units"]} == {bot}}
        if not self.planets:
            self.planets = {n: {**p, "tile": tile, "tech": p.get("tech")}
                            for n, (tile, p) in known.items() if tile in alone}
            self.ready = dict(self.planets)
            if self.planets:
                self.hint = (f"I see no planet cards in {bot}'s area, so I count these as ready, "
                             f"because its units are there: {', '.join(self.planets)}. Please "
                             "put their cards in its area.")

    def left(self, kind):
        """How many pieces of this kind the bot still has in its reinforcements."""
        return SUPPLY.get(kind, 99) - sum(r["units"].get(self.bot, {}).get(kind, 0)
                                          for system in self.map for r in system["regions"])

    def commodities(self):
        """How many commodities the bot has, and how many more it can hold."""
        now = self.player.get("commodities") or 0
        limit = (self.report.get("commodity_limits") or {}).get(self.bot) or 0
        return now, max(0, limit - now)

    def rule(self, name):
        """What a rule in conditions.py says for this player, with its laws and cards."""
        return conditions.value(name, self)

    def links(self, system, holes, moving=False):
        """The kinds of wormholes that connect a system for this player, or that its ships can
        use with "moving"."""
        links, common = set(holes), {"alpha", "beta"}
        if moving:
            if not self.rule("can use alpha and beta wormholes") or system["tile"] == NEXUS \
                    and not self.rule("can use alpha and beta wormholes in the nexus"):
                links -= common
            if not self.rule("can use gamma wormholes"):
                links.discard("gamma")
        if links & common and self.rule("alpha and beta wormholes connect"):
            links |= common
        return links

    def fleet_limit(self):
        """How many ships that aren't fighters the bot may have in one system."""
        return min(self.pools.get("fleet") or 0,
                   self.rule("command tokens that count in the fleet pool")) \
            + self.rule("ships above the fleet pool")

    def fleet_room(self):
        """How many more command tokens it may put in the fleet pool."""
        return max(0, self.rule("command tokens that count in the fleet pool")
                   - (self.pools.get("fleet") or 0))

    def largest_fleet(self):
        """The most ships in one system that count against the fleet limit. Fighters that
        move alone count too, if the other ships and a space dock can't carry them."""
        alone, largest = self.has("Fighter II") or self.has("Hybrid Crystal Fighter II"), 0
        for system in self.map:
            here = system["regions"][0]["units"].get(self.bot, {})
            count = sum(here.get(kind, 0) for kind in SHIPS)
            if alone:
                room = self.dock_room() * any(r["units"].get(self.bot, {}).get("SD")
                                             for r in system["regions"])
                room += sum(here.get(k, 0) * ship_values(self, k)[1] for k in ALL_SHIPS)
                room -= here.get("inf", 0) + here.get("mech", 0)
                count += max(0, here.get("ftr", 0) - max(0, room))
            largest = max(largest, count)
        return largest

    def has(self, technology):
        return cards.key(technology) in self.techs

    def dock_room(self):
        """How many fighters one of its space docks can hold."""
        if "raith" in self.faction.lower():
            return 12 if self.has("Dimensional Tear II") else 6
        if "saar" in self.faction.lower():
            return 5 if self.has("Floating Factory II") else 4
        return 3

    def planets_in(self, system):
        """The planets of a system on the map, each with its units and tokens."""
        planets = table.as_list(table.systems_of(self.report).get(system["tile"], {})
                                .get("planets"))
        return list(zip(planets, system["regions"][1:]))


class Choice(str):
    """An entry of "todo" that leaves the bot a choice, such as a target. It names that before
    people read the text: see with_choices in bot.py."""


def option(action, steps=(), todo=()):
    return {"action": action, "steps": [s for s in steps if s], "todo": list(todo)}


def add_tokens(bot, counts):
    text = ", ".join(f"{n} in {pool}" for pool, n in zip(POOLS, counts) if n)
    return {"do": "tokens", **dict(zip(POOLS, counts)),
            "text": f"Put command tokens on {bot}'s command sheet: {text}."}


def turn_planets(names, down):
    word = "Exhaust" if down else "Ready"
    return {"do": "planets", "names": list(names), "down": down,
            "text": f"{word} {' and '.join(names)}."} if names else None


def add_goods(color, count, commodities=False):
    kind = "commodities" if commodities else "trade goods"
    return {"do": "goods", "to": color, "count": count, "commodities": commodities,
            "text": f"Put {count} {kind} from the supply on {color}'s "
                    f"{'faction' if commodities else 'command'} sheet."} if count > 0 else None


def cheapest(planets, influence):
    """The planets to exhaust for this much influence, wasting as little as possible."""
    best = None
    names = sorted(planets, key=lambda n: -planets[n]["influence"])[:10]
    for size in range(1, len(names) + 1):
        for chosen in itertools.combinations(names, size):
            total = sum(planets[n]["influence"] for n in chosen)
            cost = (total, sum(planets[n]["resources"] for n in chosen), size)
            if total >= influence and (best is None or cost < best[0]):
                best = cost, chosen
    return best and best[1]


def draw(bot, deck, count, keep):
    """Cards from a deck into the bot's hand. If it then holds more than "keep", it has to
    choose which ones go back."""
    what = {"Actions": "action card", "Secret Objectives": "secret objective"}[deck]
    return {"do": "draw", "deck": deck, "count": count, "keep": keep,
            "text": f"Put {count} {what}{'s'[:count - 1]} from the deck into {bot}'s hand without "
                    "looking."}


def draw_actions(seat, count):
    return draw(seat.bot, "Actions", count, seat.rule("action cards in hand"))


def draw_secret(seat, more=0):
    scored = sum(any(where == "secret_objectives" for where, _ in cards.ENTRIES.get(k, []))
                 for k in {cards.key(n) for n in table.as_list(seat.player.get("objectives"))}
                 - {cards.key(n) for n in seat.hand})
    return draw(seat.bot, "Secret Objectives", 1, 3 + more - scored)


def place(seat, system, units, planet=None):
    """Units from the reinforcements. Ground forces and structures go on the planet."""
    text = ", ".join(f"{n} {PIECES[kind]}" for kind, n in units.items() if n)
    where = f"{names_of(seat, system)}" + (f", ground forces on {planet}" if planet else "")
    return {"do": "build", "tile": system["tile"], "planet": planet,
            "units": {PIECES[kind]: n for kind, n in units.items() if n},
            "text": f"Put {text} from {seat.bot}'s reinforcements in {where}."}


def pay(seat, resources, but=(), either=False):
    """The steps that spend this many resources, wasting as little as possible, or None.
    "but" are planets that are already needed for something else. With "either", influence
    can pay too."""
    def worth(name):
        planet = seat.ready[name]
        return max(planet["resources"], planet["influence"]) if either else planet["resources"]
    planets = sorted((n for n in seat.ready if n not in but and worth(n)),
                     key=lambda n: -worth(n))[:10]
    best = None
    for size in range(len(planets) + 1):
        for chosen in itertools.combinations(planets, size):
            total = sum(worth(n) for n in chosen)
            goods = max(0, resources - total)
            cost = (max(0, total - resources) + goods, goods, size)
            if goods <= seat.goods and (best is None or cost < best[0]):
                best = cost, chosen, goods
    if not best:
        return None
    _, chosen, goods = best
    coins = f"trade good{'s'[:goods - 1]}"
    spend = {"do": "pay", "count": goods,
             "text": f"Take {goods} {coins} from {seat.bot}, back to the supply."} if goods else None
    return [turn_planets(chosen, True), spend]


def payment_text(steps):
    """What the steps of pay() cost, for the LLM and the chat."""
    parts = []
    for step in filter(None, steps):
        if step["do"] == "pay":
            parts.append(f"{step['count']} trade good{'s'[:step['count'] - 1]}")
        elif step["do"] == "planets":
            parts.append(f"exhausting {' and '.join(step['names'])}")
    return ", ".join(parts)


def spend_token(seat):
    return {"do": "spend", "text": f"Take 1 command token from {seat.bot}'s strategy pool and put it back in its bag."}


def points_step(seat, count, why=""):
    return {"do": "points", "count": count, "text": f"Move {seat.bot}'s token on the score track "
            f"{count} step{'s'[:count - 1]} up{why}."}


def score_steps(seat, name):
    """The steps that pay for an objective and mark it as scored, without the points. None if
    the bot can't pay."""
    price = goals.price(seat, name)
    if price is None:
        return None
    public = goals.entry(name, "public_objectives")
    title = (public or goals.entry(name, "secret_objectives"))[0]
    planets, coins, tokens = price
    steps = [turn_planets(planets, True), {
        "do": "pay", "count": coins, "text": f"Take {coins} trade good{'s'[:coins - 1]} from "
        f"{seat.bot}, back to the supply."} if coins else None]
    for pool, count in tokens.items():
        steps += [{"do": "spend", "pool": pool, "text": f"Take 1 command token from {seat.bot}'s "
                   f"{pool} pool."}] * count
    if title == "Form a Spy Network":
        hand = [n for n in seat.hand if text_of(n, "action_cards")]
        # Sabotage is worth keeping most.
        hand.sort(key=lambda n: cards.key(n) == cards.key("Sabotage"))
        steps += [{"do": "giveback", "name": n, "deck": "Actions", "text":
                   f"Discard {n} from {seat.bot}'s hand."} for n in hand[:5]]
    if title == "Destroy Heretical Works":
        steps += [put(seat.bot, card, "purge")
                  for card in goals.fragments(goals.Position(seat))[:2]]
    steps.append({"do": "score", "name": name, "text": f"Put an owner token of {seat.bot} on the "
                  f"objective {title}."} if public else
                 {"do": "secret", "name": name, "text": f"Put {title} from {seat.bot}'s hand face "
                  f"up in {seat.bot}'s column of the Secrets Mat."})
    return [s for s in steps if s]


def status_scoring(seat):
    """The status phase: up to 1 public and 1 secret objective. The LLM only chooses if there
    is more than one good way. Returns the options, best first."""
    home = goals.holds_home(seat)
    publics = [n for n in goals.public_goals(seat) if home is not False and goals.met(seat, n)]
    secrets = [n for n in goals.secret_goals(seat) if goals.met(seat, n)
               and goals.entry(n, "secret_objectives")[1] == "status"]
    found = {n: score_steps(seat, n) for n in publics + secrets}
    publics = [n for n in publics if found[n]]
    secrets = [n for n in secrets if found[n]]
    if home is None and publics:
        check = [f"I can't see if {seat.bot} controls all planets of its home system. If it "
                 "doesn't, take back its public objective."]
    else:
        check = []
    result = []
    for public in publics or [None]:
        for secret in secrets or [None]:
            result.append((public, secret))
    # Trade goods and command tokens are gone for good, so the bot may prefer to keep them.
    if any(goals.price(seat, n)[1] or sum(goals.price(seat, n)[2].values()) for n in publics):
        result += [(None, secret) for secret in secrets or [None]]
    options = []
    for public, secret in result:
        names, points = [], 0
        if public:
            fields = goals.entry(public, "public_objectives")
            points += int(fields[2])
            names.append(f"{fields[0]} for {fields[2]} VP")
        if secret:
            points += 1
            names.append(f"the secret objective {goals.entry(secret, 'secret_objectives')[0]} "
                         "for 1 VP")
        steps = [*(found[public] if public else ()), *(found[secret] if secret else ())]
        paid = payment_text(steps)
        tokens = sum(step["do"] == "spend" for step in steps)
        cost = [paid] * bool(paid) + [f"{tokens} command tokens"] * bool(tokens)
        if points:
            steps.append(points_step(seat, points))
        o = option(f"score {' and '.join(names)}" + (f", paying with {' and '.join(cost)}"
                                                     if cost else "")
                   if names else "score nothing", steps, check if public else ())
        broken = table.attempt("the effect of scoring", goals.changes, seat, steps,
                               (public, secret))
        options.append((points, {**o, "scoring": broken[1] if broken else "", "points": points,
                                 "chat": o["action"].replace("score ", "scores ", 1)}))
    options.sort(key=lambda pair: -pair[0])
    return [o for _, o in options] if publics or secrets else []


def leadership(seat):
    result = []
    for extra in range(3):
        paid = cheapest(seat.ready, 3 * extra) if extra else ()
        if paid is None:
            break
        total = 3 + extra
        spreads = [(t, f, total - t - f) for t in range(total, -1, -1)
                   for f in range(min(2, total - t, seat.fleet_room()) + 1)
                   if total - t - f <= 2] or [(total, 0, 0)]
        spreads.sort(key=lambda s: (s[1] == 0, abs(s[0] - total + 1)))
        for spread in spreads:
            where = ", ".join(f"{n} to {pool}" for pool, n in zip(POOLS, spread) if n)
            action = f"gain {total} command tokens: {where}"
            if paid:
                action += f", exhausting {', '.join(paid)} for {3 * extra} influence"
            result.append(option(action, [turn_planets(paid, True), add_tokens(seat.bot, spread)]))
    return result


def diplomacy(seat):
    best = sorted(seat.exhausted, key=lambda n: -(seat.planets[n]["resources"]
                                                  + seat.planets[n]["influence"]))[:2]
    systems = {}
    for name, planet in seat.planets.items():
        if name != MECATOL:
            systems.setdefault(planet["tile"], []).append(name)
    after = f", then ready {' and '.join(best)}" if best else ""
    return [option(f"protect the system with {' and '.join(names)}{after}",
                   [{"do": "protect", "tile": tile, "text": "Put a command token of every player "
                     f"except {seat.bot} from their reinforcements in the system with "
                     f"{' and '.join(names)}. Skip those who already have one there."},
                    turn_planets(best, False)])
            for tile, names in sorted(systems.items(), key=lambda s: -len(s[1]))]


def politics(seat):
    new = [p for p in [seat.bot, *seat.others] if p != seat.state["speaker"]]
    return [option(f"make {p} the speaker, draw 2 action cards, and look at the top 2 agendas and "
                   "put them back in any order",
                   [{"do": "speaker", "to": p, "text": f"Give the Speaker Token to {p}."},
                    draw_actions(seat, 2),
                    {"do": "agendas", "text": "Look at the top 2 cards of the agenda deck and put each on its "
                     f"top or bottom. Only the player of {seat.bot} may see them."}])
            for p in new]


def agenda_orders(item):
    """The ways to put the agendas back that a bot has looked at with Politics. Nobody else learns
    more than how many went on top."""
    held = table.as_list(item["cards"])
    result = []
    for count in range(len(held), -1, -1):
        for order in itertools.permutations(held):
            top, bottom = order[:count], order[count:]
            words = [f"{' and then '.join(c['name'] for c in top)} on top"] * bool(top) \
                + [f"{' and then '.join(c['name'] for c in bottom)} on the bottom"] * bool(bottom)
            result.append({**option(f"put {', and '.join(words)} of the agenda deck", [{
                "do": "stack", "top": [c["guid"] for c in top], "bottom": [c["guid"] for c in bottom],
                "place": item["place"],
                "text": "Put the 2 face-down cards next to the agenda deck back on it: "
                        f"{len(top)} on top and {len(bottom)} on the bottom, without looking."}]),
                "hidden": f"puts {len(top)} agenda{'s'[:len(top) != 1]} on top of the deck and {len(bottom)} on "
                          "the bottom"})
    return result


def construction(seat, structures=2):
    built, systems = {}, {}
    for system in seat.map:
        for planet, region in seat.planets_in(system):
            built[planet["name"]] = region["units"].get(seat.bot, {})
            systems[planet["name"]] = system
    count = Counter()
    for units in built.values():
        count.update(units)
    names = sorted(seat.planets, key=lambda n: -seat.planets[n]["resources"])
    pds = SUPPLY["PDS"]   # no planet takes more than the bot has
    in_space = "saar" in seat.faction.lower()  # their space docks aren't on planets
    docks = [n for n in names if not built.get(n, {}).get("SD") and not in_space
             ] if count["SD"] < 3 else []
    room = [n for n in names for _ in range(
        min(pds - count["PDS"], seat.rule("PDS on one planet") - built.get(n, {}).get("PDS", 0)))]
    if structures == 1:
        result = [[("space dock", d)] for d in docks]
        if count["PDS"] < pds:
            result += [[("PDS", p)] for p in dict.fromkeys(room)]
    else:
        result = [[("space dock", d), ("PDS", p)] for d in docks for p in dict.fromkeys(room)] \
            if count["PDS"] < pds else [[("space dock", d)] for d in docks]
    if structures == 2 and count["PDS"] < pds - 1:
        result += [[("PDS", a), ("PDS", b)]
                   for a, b in dict.fromkeys(itertools.combinations(room, 2))]
    if not result:   # there is only room for one
        result = [[("PDS", p)] for p in dict.fromkeys(room)]
    places = [" and ".join(f"a {unit} on {planet}" for unit, planet in pair) for pair in result]
    kinds = {"space dock": "SD", "PDS": "PDS"}
    found = [option(f"place {text}", [place(seat, systems[planet], {kinds[unit]: 1}, planet)
                                      for unit, planet in pair])
             for text, pair in list(zip(places, result))[:60]]
    if structures == 2:
        found += table.attempt("production with Construction", dock_and_structure, seat) or []
    return found


def dock_and_structure(seat):
    """The other way to use Construction: one space dock produces, and then 1 structure."""
    result = []
    for system in seat.map:
        docks = [f for f in fleets.producers(seat, system) if f[2] == "SD"][:1]
        for cost, words, steps in fleets.builds(seat, system, 4, docks) if docks else ():
            where = docks[0][0]["name"] if docks[0][0] else f"tile {system['tile']}"
            after = goals.after(seat, [s for s in steps if s])
            places = construction(after, 1)
            docked = [o for o in places if "space dock" in o["action"]][:2]
            for o in docked + [o for o in places if "PDS" in o["action"]][:1]:
                result.append(option(
                    f"produce {words} with the space dock at {where} {fleets.cost_text(cost, steps)}, then "
                    + o["action"], [*steps, *o["steps"]]))
    return result


def commerce(seat):
    """The step for the trade goods that some cards give after refilling commodities, or None."""
    each = seat.rule("trade goods per neighbor for refilling commodities")
    return add_goods(seat.bot, each * len(goals.Position(seat).neighbors())) if each else None


def trade(seat):
    limits = seat.report.get("commodity_limits") or {}
    now = {p["color"]: p.get("commodities") or 0
           for p in table.as_list(seat.report.get("players"))}

    def refill(color):
        have = now.get(color, 0)
        if color in limits:
            own = seat if color == seat.bot else Seat(seat.state, color)
            return [*(deals.refilled(seat.state, color, max(have, limits[color]), have)
                      or [add_goods(color, limits[color] - have, True)]), commerce(own)]
        return [{"do": "ask", "text": f"Refill {color}'s commodities."}]
    result = []
    for friends in [(), *((p,) for p in seat.others), tuple(seat.others)]:
        who = "everyone else" if len(friends) > 1 else friends[0] if friends else "nobody else"
        result.append(option(
            f"gain 3 trade goods and refill commodities; {who} may refill for free",
            [add_goods(seat.bot, 3), *(s for p in (seat.bot, *friends) for s in refill(p))]))
    return result


def warfare(seat):
    """After the tactical action, the bot decides separately about its command tokens."""
    after = {"do": "redistribute", "text": f"Redistribute the command tokens on {seat.bot}'s "
                                           "command sheet if that helps it."}
    def whole(o, first=(), before=""):
        return {**o, "steps": [*first, *o["steps"], after],
                **({"real": [*first, *o["real"], after]} if o.get("real") else {}),
                "action": f"{before}{o['action']}, without spending a command token for it, and then "
                          "redistribute the command tokens"}
    plain = tactical(seat, free=True)
    result = [whole(o) for o in plain]
    # Tokens can also move before the action. That matters when the fleet pool is too small for it.
    spare = [pool for pool in ("tactics", "strategy") if (seat.pools.get(pool) or 0) > 0]
    count = min(2, sum(seat.pools[pool] for pool in spare), seat.fleet_room())
    if count:
        new = {pool: seat.pools.get(pool) or 0 for pool in POOLS}
        for _ in range(count):
            new[max(spare, key=new.get)] -= 1
        new["fleet"] += count
        text = ", ".join(f"{new[pool]} in {pool}" for pool in POOLS)
        first = {"do": "spread", **new, "text": f"Divide {seat.bot}'s command tokens like this: {text}."}
        known = {o["action"] for o in plain}
        more = [o for o in tactical(goals.after(seat, [first]), free=True) if o["action"] not in known]
        result += [whole(o, [first], f"first have {text}, then ") for o in more[:8]]
    return [*result, option("redistribute the command tokens, without a tactical action", [after])]


def redistribute(seat, item):
    """Every way to divide a bot's command tokens over its pools that doesn't cost it ships.
    "loose" are the new tokens, which aren't in a pool yet."""
    old, loose = [item["pools"][pool] for pool in POOLS], item["loose"]
    total = sum(old) + loose
    # Tokens of others in the fleet pool can raise the limit, but they can't be moved.
    others = max(0, seat.fleet_limit() - old[1])
    need = min(total, max(0, seat.largest_fleet() - others))
    most = min(total, seat.rule("command tokens that count in the fleet pool"))
    need = min(need, most)
    ways = [(total - fleet - strategy, fleet, strategy) for fleet in range(need, most + 1)
            for strategy in range(total - fleet + 1)]
    # The usual way: 3 in the fleet pool, or as many as before, 2 for secondary abilities.
    fleet = min(most, max(need, old[1], 3))
    strategy = min(2, total - fleet)
    usual = (total - fleet - strategy, fleet, strategy)
    ways.sort(key=lambda way: sum(abs(a - b) for a, b in zip(way, usual)))
    result = []
    for way in ways[:100]:
        text = ", ".join(f"{n} in {pool}" for pool, n in zip(POOLS, way))
        same = list(way) == old
        result.append({**option(
            f"{'keep' if same else 'have'} {text}",
            [] if same else [{"do": "spread", **dict(zip(POOLS, way)), "text":
                              f"Divide {seat.bot}'s command tokens like this: {text}."}]),
            "chat": f"{'keeps' if same else 'now has'} its command tokens like this: {text}"})
    return result if total else []


def faction_technologies(faction):
    """(name, color, prerequisites) of a faction's own technologies."""
    result = []
    for line in cards.FACTIONS.get(cards.key(faction), []):
        found = re.match(r"tech\|([^|]+)\|(unit|[RGBY]), ([RGBY]+)", line)
        if found:
            result.append(found.groups())
    return result


def prerequisites(needs, owned, helpers, linked="", skip=False):
    """How to meet a technology's prerequisites: (planets to exhaust, whether one of them was
    ignored), or None. "linked" are colors that count as each other (synergy). A technology or
    planet stands for one color only, so linked colors simply add up."""
    def group(color):
        return linked if color in linked else color
    missing, planets = Counter(map(group, needs)), {}
    for color, count in owned.items():
        missing[group(color)] -= count
    for color, names in helpers.items():
        planets.setdefault(group(color), []).extend(names)
    missing = +missing
    ignored = skip and bool(missing)
    if ignored:   # best where the planets are the scarcest
        missing[max(missing, key=lambda c: missing[c] - len(planets.get(c, [])))] -= 1
    if any(len(planets.get(c, [])) < n for c, n in missing.items()):
        return None
    return [name for c, n in missing.items() for name in planets.get(c, [])[:n]], ignored


def technology(seat):
    if "nekro" in seat.faction.lower():  # it can't research, and gains command tokens instead
        return [option("gain 3 command tokens instead of a technology (Propagation)",
                       [add_tokens(seat.bot, spread)])
                for spread in ((1, 1, 1), (2, 1, 0), (2, 0, 1), (3, 0, 0), (1, 2, 0), (1, 0, 2))
                if spread[1] <= seat.fleet_room()]
    own = faction_technologies(seat.faction)
    # A faction's unit upgrade replaces the usual one, which has the same prerequisites.
    replaced = {"".join(sorted(needs)) for _, color, needs in own if color == "unit"}
    known = [tuple(line.split("|")[:3]) for line
             in cards.SECTIONS["technologies"].splitlines() if not line.startswith("#")]
    known = [(name, color, "" if needs == "-" else needs) for name, color, needs in known
             if color != "unit" or "".join(sorted(needs)) not in replaced]
    has = {cards.key(name) for name in table.as_list(seat.player.get("technologies"))}
    colors = {cards.key(name): color for name, color, _ in own + known}
    owned = Counter(colors.get(name, "") for name in has)
    helpers = {}
    for name, planet in seat.ready.items():
        if isinstance(planet["tech"], str) and planet["tech"] in SPECIALTIES:
            helpers.setdefault(SPECIALTIES[planet["tech"]], []).append(name)
    result = []
    free_war_suns = not seat.rule("war sun technology needs prerequisites") and any(
        cards.key(n) in WAR_SUNS for p in table.as_list(seat.report.get("players"))
        for n in table.as_list(p.get("technologies")))
    source, linked = seat.breakthrough or ("", "")
    analytical = any(line.startswith("ability|Analytical|")
                     for line in cards.FACTIONS.get(cards.key(seat.faction), []))
    for name, color, needs in own + known:
        if cards.key(name) in has:
            continue
        if free_war_suns and cards.key(name) in WAR_SUNS:
            needs = ""
        skip = seat.algorithm if color == "unit" else analytical
        way = prerequisites(needs, owned, helpers, linked, bool(skip))
        if way is None:
            continue
        used, ignored = way
        card = seat.algorithm if ignored and color == "unit" else None
        spent = [*used, *([card["name"]] if card else [])]
        notes = [f"exhausting {' and '.join(spent)}"] if spent else []
        if ignored:
            notes.append("ignoring 1 prerequisite" + ("" if card else " (Analytical)"))
        plain = prerequisites(needs, owned, helpers, "", bool(skip))
        if linked and (plain is None or len(plain[0]) > len(used) or plain[1] > ignored):
            notes.append(f"with the synergy of {source}")
        result.append((len(used), bool(card), option(
            ", ".join([f"research {name}", *notes]),
            [turn_planets(used, True), card and components.exhaust(card),
             {"do": "technology", "name": name, "text":   # always the last step
              f"Take the technology card {name} from the deck and put it in {seat.bot}'s area."}])))
    return [o for *_, o in sorted(result, key=lambda found: found[:2])]


BY_CARD = "pays resources to research with Technology"


def technology_primary(seat):
    """Technology can also pay for a second technology, with 6 resources."""
    first = technology(seat)
    if "nekro" in seat.faction.lower():
        return first
    result, before = [], {o["steps"][-1]["name"] for o in first}
    for one in first:
        used = [n for s in one["steps"] if s["do"] == "planets" for n in s["names"]]
        paid = pay(seat, 6, used) if seat.rule(BY_CARD) else []
        if paid is None:
            continue
        spent = {*used, *(n for s in paid if s and s["do"] == "planets" for n in s["names"])}
        later = copy.copy(seat)   # the same seat after the first technology
        later.player = {**seat.player, "technologies": [
            *table.as_list(seat.player.get("technologies")), one["steps"][-1]["name"]]}
        later.ready = {n: p for n, p in seat.ready.items() if n not in spent}
        if any(s["do"] == "turn" for s in one["steps"]):
            later.algorithm = None
        seconds = technology(later)
        # Those that the first one makes possible are the reason to buy both now.
        seconds.sort(key=lambda o: o["steps"][-1]["name"] in before)
        price = f"spend 6 resources ({payment_text(paid)}) and " if seat.rule(BY_CARD) else \
            "for free (Minister of Sciences) "
        result += [option(f"{one['action']}, then {price}{two['action']}", [*one["steps"], *paid, *two["steps"]])
                   for two in seconds[:2]]
    return first + result[:16]


def after_research(seat, found):
    """Anti-Intellectual Revolution: whoever researches destroys a ship. A bot takes its cheapest
    one, and may prefer not to research at all."""
    count = seat.rule("ships lost after researching")
    ships = [(combat.COST[combat.NAME_OF[kind]], system["tile"], kind, system)
             for system in seat.map for kind in SHIPS
             for _ in range(system["regions"][0]["units"].get(seat.bot, {}).get(kind, 0))]
    ships.sort(key=lambda s: s[:3])
    if not count or not ships:
        return found
    result = []
    for o in found:
        gone = ships[:count * sum(s["do"] == "technology" for s in o["steps"])]
        if gone:
            o = {**o, "steps": [*o["steps"], *(components.strike(
                seat.bot, system, {combat.NAME_OF[kind]: 1}) for _, _, kind, system in gone)],
                 "action": f"{o['action']}, then destroy "
                 + " and ".join(f"a {ALL_SHIPS[kind][0]} in tile {tile}" for _, tile, kind, _ in gone)
                 + " (Anti-Intellectual Revolution)"}
        result.append(o)
    return result


def distances(seat, start, moves):
    """The systems that ships can reach from here, by their place on the map. They don't
    pass anomalies or other players' units, and don't end in dangerous anomalies, unless one of
    the bot's cards or a law allows it: see RULES in conditions.py."""
    places = {(s["x"], s["y"]): s for s in seat.map if not s["hyperlane"]}
    through = {word: seat.rule(f"can move through {name}") for word, name in (
        ("nebula", "nebulae"), ("roid", "asteroid fields"), ("supernova", "supernovas"))}
    into = {**through, "nebula": True, "supernova": seat.rule("can move into supernovas")}
    past_ships = seat.rule("can move through ships")

    def wormholes(system):
        known = table.as_list(table.systems_of(seat.report).get(system["tile"], {})
                              .get("wormholes"))
        tokens = [t.split()[0] for t in system["regions"][0]["tokens"] if "wormhole" in t]
        return seat.links(system, {*known, *tokens}, moving=True)

    def anomalies(system):
        known = table.systems_of(seat.report).get(system["tile"], {}).get("anomalies")
        return [str(a).lower() for a in table.as_list(known)]

    def allowed(kinds, words):
        """Whether each of these anomalies is one that the ships can handle. Those with other
        names, such as gravity rifts, never are."""
        return all(any(ok and word in kind for word, ok in words.items()) for kind in kinds)
    if any("nebula" in kind for kind in anomalies(start)) \
            and not seat.rule("leaves nebulae at full speed"):
        moves = 1
    holes_of = {place: wormholes(s) for place, s in places.items()}
    reached, seen, edge = {}, {(start["x"], start["y"])}, [start]
    for distance in range(1, moves + 1):
        following = []
        for system in edge:
            x, y = system["x"], system["y"]
            holes = holes_of.get((x, y)) or set()
            near = [places.get((x + dx, y + dy))
                    for dx, dy in ((0, 2), (0, -2), (1, 1), (1, -1), (-1, 1), (-1, -1))]
            near = [s for s in near if s and table.touching(system, s)]
            near += [s for place, s in places.items() if holes & holes_of[place]
                     or table.gates(seat.report, system, s)]
            for other in near:
                if (other["x"], other["y"]) in seen:
                    continue
                seen.add((other["x"], other["y"]))
                kinds = anomalies(other)
                free = past_ships or not set(other["regions"][0]["units"]) - {seat.bot}
                if allowed(kinds, through) and free:
                    following.append(other)
                if allowed(kinds, into):
                    reached[other["x"], other["y"]] = other
        edge = following
    return list(reached.values())


def names_of(seat, system):
    names = [p["name"] for p, _ in seat.planets_in(system)]
    return f"tile {system['tile']}" + (f" ({', '.join(names)})" if names else "")


def ship_values(seat, kind):
    """Move and capacity of this bot's ships of one kind."""
    _, move, capacity, better, new_move, new_capacity = ALL_SHIPS[kind]
    known = ((seat.report.get("unit_stats") or {}).get(seat.bot) or {}).get(combat.NAME_OF[kind])
    if known and known.get("move"):   # the mod knows the faction's own units too
        return known["move"], known.get("capacity") or 0
    return (new_move, new_capacity) if seat.has(better) else (move, capacity)


def reach(seat, start, kind, extra=0):
    """The systems that this kind of ship can move to, by their tile."""
    return {goal["tile"]: goal
            for goal in distances(seat, start, ship_values(seat, kind)[0] + extra)}


def room_for_ships(seat, goal, free):
    """How many more ships the bot may have in a system. None may enter one with other
    players' units, or activate one with its own command token."""
    space = goal["regions"][0]
    if any(set(r["units"]) - {seat.bot} for r in goal["regions"]) \
            or (seat.bot in space["commanders"] and not free):
        return 0
    present = sum(space["units"].get(seat.bot, {}).get(k, 0) for k in SHIPS)
    return seat.fleet_limit() - present


def starts(seat):
    """The systems that the bot's ships can leave, with all its units there."""
    for start in seat.map:
        if seat.bot in start["regions"][0]["commanders"]:
            continue   # an own command token locks them
        units = Counter()
        for region in start["regions"]:
            units.update(region["units"].get(seat.bot, {}))
        if units:
            yield start, units


def spare_infantry(seat, start, units):
    """How many infantry can leave a system so that each own planet that has some keeps one,
    or at least one planet does if there are few."""
    own = [r for p, r in seat.planets_in(start) if p["name"] in seat.planets]
    if start["tile"] != str((seat.report.get("homes") or {}).get(seat.bot)):
        # Units on their way, in space, needn't guard planets that are empty anyway. At home the
        # mod's setup puts the first units in space, so there every planet counts.
        own = [r for r in own if set(r["units"].get(seat.bot, {})) & {"inf", "mech"}]
    left = units["inf"] - len(own)
    return max(0, left if left > 0 else units["inf"] - bool(own))


def in_danger(seat, start):
    """If another player has ships at most two systems away."""
    return any(set(goal["regions"][0]["units"].get(color, {})) & set(SHIPS)
               for goal in distances(seat, start, 2)
               for color in goal["regions"][0]["units"] if color != seat.bot)


def expansions(seat, free):
    """Moves of one ship with ground forces to planets that nobody holds, alone or together
    with all the other ships that can come along."""
    held = {p["name"] for planets in (seat.report.get("planets") or {}).values()
            for p in table.as_list(planets)} | set(seat.planets)
    result, toll, sources = [], custodians(seat), {}
    for start, units in starts(seat):
        spare = spare_infantry(seat, start, units)
        # A planet stays the bot's without units. So while no rival is near, the guards may
        # leave too, but only if a new planet would stay free otherwise.
        # Mechs come along only for planets that the infantry can't take.
        danger = in_danger(seat, start)
        most = spare if danger else units["inf"]
        mechs = start["regions"][0]["units"].get(seat.bot, {}).get("mech", 0) if danger \
            else units["mech"]
        carriers = [kind for kind in TRANSPORTS for _ in range(units[kind])]
        if most + mechs < 1:
            continue
        escorts = {kind: reach(seat, start, kind) for kind in ("CR", "DD", "DN") if units[kind]}
        for kind in dict.fromkeys(carriers):
            capacity = ship_values(seat, kind)[1]
            for goal in reach(seat, start, kind, seat.has("Gravity Drive")).values():
                fleet = room_for_ships(seat, goal, free)
                new = [p for p, region in seat.planets_in(goal)
                       if p["name"] not in held and (p["name"] != MECATOL or toll is not None)
                       and region["owner"] in (None, seat.bot) and "DMZ" not in region["tokens"]]
                new.sort(key=lambda p: -(p["resources"] + p["influence"]))
                if not new or fleet < 1:
                    continue
                sources.setdefault(goal["tile"], (goal, new, []))[2].append(
                    (start, kind, units[kind], capacity, most, mechs))
                # Mecatol Rex is a target, so it gets all the infantry that fits.
                few = len(carriers) > 1 and new[0]["name"] != MECATOL

                def load(room):
                    cargo = {"inf": max(min(room, most, len(new)), 0 if few else min(room, spare))}
                    cargo["mech"] = max(0, min(room, most + mechs, len(new)) - cargo["inf"])
                    if len(carriers) == 1:
                        # The last ship with capacity takes the fighters that the dock can't hold.
                        cargo["ftr"] = min(room - cargo["inf"] - cargo["mech"],
                                           max(0, units["ftr"] - seat.dock_room() * bool(units["SD"])))
                    return cargo
                result.append(expansion(seat, goal, [(start, {kind: 1}, load(capacity))], new,
                                        free, toll))
                group, fleet = {kind: 1}, fleet - 1
                for other, goals in escorts.items():
                    count = min(fleet, units[other] - (other == kind))
                    if count > 0 and goal["tile"] in goals:
                        group[other] = group.get(other, 0) + count
                        fleet -= count
                if sum(group.values()) > 1:
                    room = sum(ship_values(seat, k)[1] * n for k, n in group.items())
                    result.append(expansion(seat, goal, [(start, group, load(room))], new, free,
                                            toll))
    for goal, new, found in sources.values():
        moves = together(new, found, room_for_ships(seat, goal, free))
        if moves:
            result.append(expansion(seat, goal, moves, new, free, toll))
    result = [(value + 4 * o.pop("worth", 0), o) for value, o in result]
    result.sort(key=lambda pair: -pair[0])
    return leftovers([o for _, o in result[:24]])


def together(new, found, fleet):
    """Ships from more than one system, or more than one ship from the same, that take all the free
    planets of a system when no ship can do that alone. "found" are the ships that can get there:
    (start, kind, how many, capacity, infantry and mechs that can leave). Returns the moves for
    expansion(), or None."""
    need = len(new)
    if need < 2 or any(min(room, most + mechs) >= need for _, _, _, room, most, mechs in found):
        return None
    moves, left = {}, {start["tile"]: [most, mechs] for start, _, _, _, most, mechs in found}
    one_by_one = sorted((f for f in found for _ in range(f[2])),
                        key=lambda f: -min(f[3], f[4] + f[5]))
    taken = 0
    for start, kind, _, room, _, _ in one_by_one:
        men, mechs = left[start["tile"]]
        men = min(room, men, need - taken)
        mechs = min(room - men, mechs, need - taken - men)
        if fleet < 1 or taken == need or not men + mechs:
            continue
        left[start["tile"]][0] -= men
        left[start["tile"]][1] -= mechs
        fleet, taken = fleet - 1, taken + men + mechs
        _, ships, cargo = moves.setdefault(start["tile"], (start, Counter(), Counter()))
        ships[kind] += 1
        cargo.update(inf=men, mech=mechs)
    return list(moves.values()) if taken == need else None


def leftovers(found):
    """Add to each option which free planets of the system it doesn't take, and whether
    another option takes more of them."""
    taken = [next(s for s in o["steps"] if s["do"] == "claim") for o in found]
    most = Counter()
    for claim in taken:
        most[claim["tile"]] = max(most[claim["tile"]], len(claim["names"]))
    for o, claim in zip(found, taken):
        left = o.pop("left")
        if left:
            o["leaves"] = f"{' and '.join(left)} in the same system stay{'s' * (len(left) == 1)} " \
                "free for others" + ("; another legal move to this system takes more planets"
                                     if most[claim["tile"]] > len(claim["names"]) else "")
    return found


def scoring(seat, found):
    """Add to each option what it does for the bot's objectives."""
    for o in found:
        if "scoring" not in o:
            o["scoring"] = goals.hint(seat, o["steps"])
    return found


def rate(seat, o):
    """The same for one option, with a number to rank it by."""
    worth, text = table.attempt("the effect of a move on objectives", goals.changes, seat,
                                o["steps"]) or (0, "")
    return {**o, "scoring": text, "worth": worth}


def custodians(seat):
    """The steps that pay 6 influence for the custodians token on Mecatol Rex: an empty list
    if it is gone, or None if the bot can't pay. For the Winnu it is free, which is [None]."""
    if any(p.get("custodiansPoints") for p in table.as_list(seat.report.get("players"))):
        return []
    if not seat.rule("pays for the custodians"):
        return [None]
    for count in range(min(6, seat.goods) + 1):
        paid = cheapest(seat.ready, 6 - count) if count < 6 else ()
        if paid is not None:
            coins = f"trade good{'s'[:count - 1]}"
            return [turn_planets(paid, True), {
                "do": "pay", "count": count,
                "text": f"Take {count} {coins} from {seat.bot}, back to the supply."} if count else None]
    return None


def count_text(units):
    """For example "1 carrier, 3 infantry and 1 fighter"."""
    parts = []
    for kind, count in units.items():
        if count:
            name = {"inf": "infantry", "ftr": "fighter", "mech": "mech"}.get(kind) or ALL_SHIPS[kind][0]
            parts.append(f"{count} {name}" + ("s" if count > 1 and kind != "inf" else ""))
    return " and ".join([", ".join(parts[:-1])] * (len(parts) > 1) + parts[-1:])


def move_step(seat, start, goal, units, land=()):
    where = "".join(f" Land {count} {'mech' if kind == 'mech' else 'infantry'} on {name}."
                    for name, count, kind in land)
    return {"do": "move", "from": start["tile"], "to": goal["tile"],
            "units": {combat.NAME_OF[kind]: n for kind, n in units.items() if n},
            "land": [{"planet": name, "count": count, "unit": combat.NAME_OF[kind]}
                     for name, count, kind in land],
            "text": f"Move {count_text(units)} from {names_of(seat, start)} to "
                    f"{names_of(seat, goal)}.{where}"}


def new_planets(seat, count):
    """The step for the trade goods that some cards give for gaining planets, or None."""
    return add_goods(seat.bot, count * seat.rule("trade goods for a new planet"))


def expansion(seat, goal, moves, new, free, toll):
    """Ships with ground forces to free planets. "moves" are (start, ships, cargo) for each system
    that they come from."""
    forces = sum(cargo["inf"] + cargo["mech"] for _, _, cargo in moves)
    left, new = [p["name"] for p in new[forces:]], new[:forces]
    steps, waiting = [], list(new)
    for start, ships, cargo in moves:
        here = cargo["inf"] + cargo["mech"]
        mine, waiting = waiting[:here], waiting[here:]
        mine = mine or new[:1] * bool(here)   # more guards for the best planet
        first = min(cargo["inf"], len(mine))   # these planets get infantry, and the others a mech
        land = [(p["name"], (cargo["inf"] - i + first - 1) // first, "inf") if i < first
                else (p["name"], 1, "mech") for i, p in enumerate(mine)]
        steps.append(move_step(seat, start, goal, {**ships, **cargo}, land))
    names, explore = [p["name"] for p in new], []
    for planet in new:
        kinds = planet.get("trait")
        if kinds:
            kinds = table.as_list(kinds) if isinstance(kinds, (list, dict)) else [kinds]
            explore.append({"do": "explore", "planet": planet["name"], "trait": kinds[0],
                            "text": f"Explore {planet['name']}: draw a card of the {kinds[0]} "
                                    "exploration deck, and do what it says."})
    value = sum(p["resources"] + p["influence"] + 2 * bool(p.get("legendary")) for p in new)
    worth = ", ".join(f"{p['name']} {p['resources']}/{p['influence']}" for p in new)
    last, price = [], ""
    origin = " and ".join(f"{count_text({**ships, **cargo})} from {names_of(seat, start)}"
                          for start, ships, cargo in moves)
    toll = toll if MECATOL in names else []
    if toll:   # the first landing on Mecatol Rex
        price = f", paying 6 influence for the custodians token ({payment_text(toll)})" \
            if any(toll) else ", taking the custodians token for free"
        last = [{"do": "custodians", "text": "Take the Custodians Token off Mecatol Rex, and put "
                 f"it in {seat.bot}'s area with one of its owner tokens on it."},
                points_step(seat, 1, " for the custodians token")]
    found = rate(seat, option(
        f"tactical action: move {origin} to tile {goal['tile']} and take {worth}{price}",
        # Nobody can stop these moves, so the planet cards go first, out of the way of the units.
        [None if free else activate(seat, goal),
         {"do": "claim", "names": names, "tile": goal["tile"], "text": "Put the planet cards of "
          f"{' and '.join(names)} in {seat.bot}'s area, exhausted."},
         *toll, *steps, *last,
         new_planets(seat, len(names)), *explore]))
    found["left"] = left
    found["landing"] = {"toll": [*toll, *last]}   # for combat.under_fire
    if MECATOL in names:
        extra = "1 VP at once for the custodians token; " if toll else ""
        found["scoring"] = (extra + "1 VP whenever you play Imperial while you hold Mecatol Rex; "
                            + found["scoring"]).rstrip("; ")
        found["worth"] += 2 if toll else 1
    return value, found


def positions(seat, free):
    """Moves of ships without infantry to empty or own systems, best places first. A place that
    only helps an objective gets no reason in the text, because everyone reads that. Moves to
    guard a planet come from fleets.gatherings()."""
    result, middle = [], next((s for s in seat.map if any(
        p["name"] == MECATOL for p, _ in seat.planets_in(s))), None)
    for start, units in starts(seat):
        for kind in ("CR", "DD", "DN", "FS", "WS"):
            for goal in reach(seat, start, kind).values() if units[kind] else ():
                count = min(units[kind], room_for_ships(seat, goal, free))
                if count < 1:
                    continue
                reasons = []
                if "frontier token" in goal["regions"][0]["tokens"] and seat.has("Dark Energy Tap"):
                    reasons.append("where you can explore the frontier token")
                apart = middle and (abs(goal["x"] - middle["x"]), abs(goal["y"] - middle["y"]))
                if apart in ((0, 2), (1, 1)):
                    reasons.append("next to Mecatol Rex")
                more = [{"do": "explore", "tile": goal["tile"], "text": "Explore the frontier "
                         f"token in {names_of(seat, goal)}: right-click it, and do what the card "
                         "says."}] if "frontier" in "".join(reasons[:1]) else []
                gains = {}
                for number in {count, 1}:   # one ship is often enough for an objective
                    group = {kind: number}
                    found = rate(seat, option(
                        f"tactical action: move {count_text(group)} from {names_of(seat, start)} "
                        f"to {names_of(seat, goal)}{', ' * bool(reasons)}{' and '.join(reasons)}",
                        [None if free else activate(seat, goal),
                         move_step(seat, start, goal, group), *more]))
                    gains[number] = found.pop("worth"), found
                for number, (gain, found) in gains.items():
                    if number == count and (reasons or gain > 0) or gain > gains[count][0] \
                            or gain == gains[count][0] > 0:
                        result.append((gain, len(more), len(reasons), found))
    result.sort(key=lambda entry: (-entry[0], -entry[1], -entry[2]))
    return [o for *_, o in result[:12]]


def activate(seat, system):
    return {"do": "activate", "tile": system["tile"],
            "text": f"Move a command token from {seat.bot}'s tactic pool to "
                    f"{names_of(seat, system)}."}


def builds(seat, system):
    """What can be produced in this system now: (cost, words, steps)."""
    return fleets.builds(seat, system)


def tactical(seat, free=False):
    """All tactical actions. "free" ones don't need a command token."""
    if not free and not seat.pools.get("tactics"):
        return []
    fights = table.attempt("attacks", combat.attacks, seat, free, sys.modules[__name__]) or []
    own = table.attempt("production and moves to own systems", fleets.options, seat, free) or []
    known, cannons = {o["action"] for o in own}, {}
    moves = expansions(seat, free) + own + [
        o for o in positions(seat, free) if o["action"] not in known]
    found = []
    for o in moves:
        rated = table.attempt("space cannons at a move", combat.under_fire, seat, o, cannons)
        if rated is not False:
            found.append(rated or o)
    return found + fights


def imperial(seat):
    bot = seat.bot
    if MECATOL in seat.planets:
        rest, steps, extra = "gain 1 victory point for Mecatol Rex", [], 1
    else:
        rest, steps, extra = "draw 1 secret objective", [draw_secret(seat)], 0
    last = [points_step(seat, 1, " for Mecatol Rex")] * extra
    result, unsure = [], []
    for name in goals.public_goals(seat) if goals.holds_home(seat) is not False else ():
        met = goals.meets(seat, name)
        if met is False:
            continue
        fields = goals.entry(name, "public_objectives")
        text, points = fields[-1], f"{fields[2]} VP"
        done = goals.meets(seat, name) and score_steps(seat, name)
        if done:
            o = option(f"score {fields[0]} for {points}, then {rest}",
                       [*done, points_step(seat, int(fields[2]) + extra), *steps])
            broken = table.attempt("the effect of scoring", goals.changes, seat, done, (name,))
            result.append((int(fields[2]), {**o, "scoring": broken[1] if broken else ""}))
            continue
        unsure.append((int(fields[2]), option(
            f"score {fields[0]} for {points} (only if you meet it right now), then {rest}",
            [*steps, *last],
            [f"Check if {bot} meets this objective: {text} If so, put {bot}'s token on the card, "
             f"move its score {points} up, and exhaust or remove what it spends."])))
    result.sort(key=lambda pair: -pair[0])
    return [*(o for _, o in result), option(f"score nothing now and {rest}", [*steps, *last]),
            *(o for _, o in unsure)]


CARDS = {"Leadership": leadership, "Diplomacy": diplomacy, "Politics": politics,
         "Construction": construction, "Trade": trade, "Warfare": warfare,
         "Technology": technology_primary, "Imperial": imperial}


def follow_leadership(seat):
    result = []
    for count in (1, 2, 3):
        paid = cheapest(seat.ready, 3 * count)
        if paid is None:
            break
        for spread in [(t, f, count - t - f) for t in range(count, -1, -1)
                       for f in range(min(count - t, seat.fleet_room()), -1, -1)]:
            where = ", ".join(f"{n} to {pool}" for pool, n in zip(POOLS, spread) if n)
            result.append(option(f"gain {count} command token{'s'[:count - 1]}: {where}, exhausting "
                                 f"{' and '.join(paid)}",
                                 [turn_planets(paid, True), add_tokens(seat.bot, spread)]))
    return result


def follow_diplomacy(seat):
    def worth(names):
        return -sum(seat.planets[n]["resources"] + seat.planets[n]["influence"] for n in names)
    size = min(2, len(seat.exhausted))
    pairs = sorted(itertools.combinations(seat.exhausted, size), key=worth) if size else []
    return [option(f"ready {' and '.join(names)}", [turn_planets(names, False)])
            for names in pairs[:6]]


def follow_politics(seat):
    return [option("draw 2 action cards", [draw_actions(seat, 2)])]


def follow_trade(seat):
    now, missing = seat.commodities()
    return [option(f"refill commodities, which gives {missing}",
                   [*(deals.refilled(seat.state, seat.bot, now + missing, now)
                      or [add_goods(seat.bot, missing, True)]), commerce(seat)])] \
        if missing > 0 else []


def follow_warfare(seat):
    home = str((seat.report.get("homes") or {}).get(seat.bot))
    return [option(f"produce {words} at home for {cost} resources ({payment_text(steps)})", steps)
            for system in seat.map if system["tile"] == home
            for cost, words, steps in builds(seat, system)]


def follow_technology(seat):
    result = []
    for choice in technology(seat):
        used = [n for step in choice["steps"] if step["do"] == "planets" for n in step["names"]]
        steps = pay(seat, 4, used) if seat.rule(BY_CARD) else []
        if steps is not None:
            price = f"for 4 resources ({payment_text(steps)})" if seat.rule(BY_CARD) else \
                "for free (Minister of Sciences)"
            result.append(option(f"{choice['action']}, {price}",
                                 [*choice["steps"], *steps], choice["todo"]))
    return result


def follow_imperial(seat):
    return [option("draw 1 secret objective, up to 3 in total", [draw_secret(seat)])]


FOLLOW = {"Leadership": follow_leadership, "Diplomacy": follow_diplomacy,
          "Politics": follow_politics, "Construction": lambda seat: construction(seat, 1),
          "Trade": follow_trade, "Warfare": follow_warfare,
          "Technology": follow_technology, "Imperial": follow_imperial}


def follow_options(state, bot, name):
    """The ways to use the secondary ability of a card. Empty if this bot can't use it."""
    seat = Seat(state, bot)
    # Leadership costs no command token, and for some factions Trade doesn't either.
    token = name != "Leadership" and not (
        name == "Trade" and not seat.rule("pays a command token for Trade"))
    if name not in FOLLOW or (token and not seat.pools.get("strategy")):
        return []
    found = table.attempt(f"the secondary ability of {name}", FOLLOW[name], seat) or []
    found = after_research(seat, found)
    if token:
        found = [{**o, "action": f"spend 1 strategy command token: {o['action']}",
                  "steps": [spend_token(seat), *o["steps"]]} for o in found]
    return scoring(seat, [option("don't use it"), *found]) if found else []


def options(state, bot):
    """What the bot can do on its turn, and the names of its strategy cards for which we
    can't work out the choices. Such a card is never played blindly."""
    seat = Seat(state, bot)
    plays, unclear, unused = [], [], False
    for card in state["cards"]:
        if card["where"] != bot or card.get("used") or card["name"] not in CARDS:
            continue
        name, unused = card["name"], True
        found = table.attempt(name, CARDS[name], seat)
        plays += [{**o, "card": card["guid"], "name": name} for o in found or []]
        if not found:
            unclear.append(name)
    moves = table.attempt("tactical actions", tactical, seat) or []
    extra = table.attempt("component actions", components.options, seat) or []
    # The first option is the backup when the LLM can't answer. Diplomacy is best played late.
    result = moves + plays if any(p["name"] == "Diplomacy" for p in plays) else plays + moves
    result = table.attempt("promissory notes", deals.returned, seat, result) or result
    result = after_research(seat, result + extra)
    if not unused:   # the rules don't allow it any earlier
        result = [{**option("pass for the rest of the round"), "pass": True}, *result]
    return scoring(seat, result), unclear, seat.hint


ATTACHED = {cards.key(n) for n in (
    "Dyson Sphere", "Paradise World", "Tomb of Emphidia", "Biotic Research Facility",
    "Cybernetic Research Facility", "Propulsion Research Facility", "Lazax Survivors",
    "Mining World", "Rich World", "Warfare Research Facility", "Demilitarized Zone")}
PURGED = {cards.key("Gamma Wormhole"), cards.key("Gamma Relay")}


def text_of(name, section):
    """What a card says, or None if there is no such card in this section."""
    for where, line in cards.ENTRIES.get(cards.key(name), []):
        if where == section:
            return line.split("|")[-1]
    return None


def goes_to(name):
    """Where an exploration card goes after its effect."""
    if cards.key(name) in ATTACHED:
        return "planet"
    if "relicfragment" in cards.key(name) or cards.key(name) == cards.key("Enigmatic Device"):
        return "area"
    return "purge" if cards.key(name) in PURGED else "discard"


def put(bot, card, to):
    where = {"planet": f"next to the card of {card.get('planet')} in {bot}'s area",
             "area": f"in {bot}'s area", "discard": "on its discard pile",
             "purge": "in the Purge Bag", "hand": f"into {bot}'s hand"}[to]
    what = "a card from its area" if to == "hand" else card["name"]
    return {"do": "put", "guid": card["guid"], "to": to, "planet": card.get("planet"),
            "text": f"Put {what} {where}."}


def spreads(count, room):
    """The ways to put new command tokens in the pools, the usual one first. "room" is how many
    the fleet pool can still take."""
    result = [(t, f, count - t - f) for t in range(count, -1, -1)
              for f in range(min(count - t, room), -1, -1)]
    return [(", ".join(f"{n} to {pool}" for pool, n in zip(POOLS, s) if n), s) for s in result]


def explored(seat, card):
    """What the bot can do with the exploration card that it has drawn."""
    bot, name = seat.bot, cards.key(card["name"])
    is_card = {cards.key(n): n for n in (
        "Freelancers", "Mercenary Outfit", "Abandoned Warehouses", "Functioning Base",
        "Local Fabricators", "Core Mine", "Expedition", "Volatile Fuel Source", "Derelict Vessel",
        "Lost Crew", "Merchant Station", "Mirage", "Dead World", "Entropic Field",
        "Major Entropic Field", "Minor Entropic Field", "Keleres Ship", "Ion Storm")}.get(name)
    system = next((s for s in seat.map if s["tile"] == str(card["tile"])), None)
    planet = card.get("planet")
    here = next((r["units"].get(bot, {}) for p, r in (seat.planets_in(system) if system else ())
                 if p["name"] == planet), {})
    have, room = seat.commodities()

    def gain(count):
        return [add_goods(bot, count, True)]

    def spend_one():
        """The ways to pay 1 trade good or 1 commodity."""
        if have:
            yield "spend 1 commodity", {"do": "pay", "count": 1, "commodities": True,
                                        "text": f"Take 1 commodity from {bot}."}
        if seat.goods:
            yield "spend 1 trade good", {"do": "pay", "count": 1,
                                         "text": f"Take 1 trade good from {bot}."}

    def convert(count):
        return option(f"turn {count} commodit{'ies' if count > 1 else 'y'} into trade goods",
                      [{"do": "convert", "count": count, "text": f"Turn {count} of {bot}'s "
                        "commodities over, so that they are trade goods."}])

    def with_unit(choices):
        """Effects that need a mech on the planet, or 1 infantry removed from it."""
        if here.get("mech"):
            return choices
        if not here.get("inf"):
            return []
        away = {"do": "remove", "unit": "Infantry", "tile": card["tile"], "planet": planet,
                "text": f"Take 1 of {bot}'s infantry off {planet}."}
        found = [option(f"remove 1 infantry from {planet} to {o['action']}", [away, *o["steps"]])
                 for o in choices]
        keep = option("keep the infantry and gain nothing")
        return found + [keep] if here["inf"] > 1 else [keep] + found

    def new_tokens(count, goods=0):
        extra = f", and gain {goods} trade good{'s'[:goods - 1]}" if goods else ""
        return [option(f"gain {count} command token{'s'[:count - 1]}: {where}{extra}",
                       [add_tokens(bot, spread), add_goods(bot, goods)])
                for where, spread in spreads(count, seat.fleet_room())]
    if name in ATTACHED:
        if name == cards.key("Demilitarized Zone") and (here.get("inf") or here.get("mech")):
            return [option(f"attach it to {planet} and move the ground forces to space", [
                {"do": "lift", "tile": card["tile"], "planet": planet,
                 "text": f"Move {bot}'s ground forces from {planet} to the space there."}])]
        return [option(f"attach it to {planet}")]
    if goes_to(card["name"]) == "area":
        return [option("keep it")]
    if name in PURGED or is_card == "Ion Storm":
        return [option("its token goes in the system")]
    if is_card == "Freelancers":
        result = [option("produce nothing")]
        fleet = room_for_ships(seat, system, True) if system else 0
        for words, cost, kind in (("dreadnought", 4, "DN"), ("carrier", 3, "CV"),
                                  ("cruiser", 2, "CR"), ("mech", 2, "mech"),
                                  ("destroyer", 1, "DD"), ("infantry", 1, "inf")):
            steps = pay(seat, cost, either=True)
            if steps is not None and seat.left(kind) and (kind not in SHIPS or fleet > 0):
                result.append(option(f"produce 1 {words} for {cost} ({payment_text(steps)})",
                                     [*steps, place(seat, system, {kind: 1}, planet)]))
        return result
    if is_card == "Mercenary Outfit":
        return [option(f"place 1 infantry on {planet}", [place(seat, system, {"inf": 1}, planet)])]
    if is_card == "Abandoned Warehouses":
        words = "1 commodity" if room == 1 else "2 commodities"
        return [option(f"gain {words}", gain(min(2, room)))] * bool(room) \
            + [convert(min(2, have))] * bool(have)
    if is_card == "Merchant Station":
        return [option(f"refill commodities, which gives {room}", [*gain(room), commerce(seat)])] * bool(room) \
            + [convert(have)] * bool(have)
    if is_card in ("Functioning Base", "Local Fabricators"):
        if is_card == "Functioning Base":
            what, step = "draw 1 action card", draw_actions(seat, 1)
        else:
            what, step = f"place 1 mech on {planet}", place(seat, system, {"mech": 1}, planet)
        result = [option("gain 1 commodity", gain(1))] * bool(room)
        if is_card == "Functioning Base" or seat.left("mech"):
            result += [option(f"{words} to {what}", [paid, step]) for words, paid in spend_one()]
        return result
    if is_card == "Core Mine":
        return with_unit([option("gain 1 trade good", [add_goods(bot, 1)])])
    if is_card == "Expedition":
        return with_unit([option(f"ready {planet}", [turn_planets([planet], False)])])
    if is_card == "Volatile Fuel Source":
        return with_unit(new_tokens(1))
    if is_card == "Derelict Vessel":
        return [option("draw 1 secret objective", [draw_secret(seat)])]
    if is_card == "Lost Crew":
        return [option("draw 2 action cards", [draw_actions(seat, 2)])]
    if is_card == "Dead World":
        return [option("gain 1 relic", [{"do": "relic", "text": f"Draw 1 relic, put it in {bot}'s "
                                         "area and do what it says when you gain it."}])]
    if is_card == "Mirage":
        return [option("gain the planet Mirage", [{
            "do": "claim", "names": ["Mirage"], "ready": True,
            "text": f"Put the planet card Mirage in {bot}'s area, ready."},
            new_planets(seat, 1)])]
    if is_card == "Keleres Ship":
        return new_tokens(2)
    if is_card:
        return new_tokens(1, {"Minor Entropic Field": 1, "Entropic Field": 2,
                              "Major Entropic Field": 3}[is_card])
    return None


def new_relic(seat, card):
    """Relics stay in the bot's area. Some do something at once."""
    name, text = card["name"], text_of(card["name"], "relics") or "Read the card."
    if cards.key(name) == cards.key("The Obsidian"):
        return option("keep it and draw 1 secret objective", [draw_secret(seat, 1)])
    if cards.key(name) == cards.key("Shard of the Throne"):
        return option("gain 1 victory point", [points_step(seat, 1, f" for {name}")])
    todo = [Choice(f"Do what the relic {name} says when {seat.bot} gains it: {text}")] \
        if text.startswith("On gain") else [f"Read the relic {name} in {seat.bot}'s area and do what "
                                            "it says. I couldn't, because I don't know this card."] \
        if text.startswith("Read") else []
    steps = []
    if cards.key(name) == cards.key("The Quantumcore") and \
            seat.bot not in table.as_list(seat.report.get("breakthroughs")):
        steps = fracture.gained(seat, name, "BGRY")
    return option("keep it", steps, todo)


def settle_help(item):
    """What a person has to do with a new card if the program can't, or None for other things."""
    if not item.get("name"):
        return None
    text = text_of(item["name"], "relics" if item["kind"] == "Relics" else "exploration")
    said = f"Do what {item['name']}" + (f" on {item['planet']}" if item.get("planet") else "") \
        + (f" says for {item['bot']}: {text}" if text else f" says for {item['bot']}.")
    if item["kind"] == "Relics":
        return said
    return f"{said} Then: " + put(item["bot"], item, goes_to(item["name"]))["text"]


def settle_options(state, item):
    """What a bot can do with a card that it has just got, or with too many cards in its
    hand. Empty if there is nothing to do."""
    bot, kind = item["bot"], item["kind"]
    seat = Seat(state, bot)
    if kind in ("Actions", "Secret Objectives"):
        section = "action_cards" if kind == "Actions" else "secret_objectives"
        mine = [n for n in seat.hand if text_of(n, section)]
        over = len(mine) - item["keep"]
        if over <= 0:
            return []
        verb, where = ("discard", "discard pile") if kind == "Actions" else ("return", "deck")
        what = "action card" if kind == "Actions" else "secret objective"
        return [{**option(f"{verb} {name}", [{
            "do": "giveback", "name": name, "deck": kind,
            "text": f"Put 1 {what} from {bot}'s hand on the {where}, without showing it."}]),
            "hidden": f"{verb}s 1 {what}", "again": over > 1} for name in mine]
    if kind == "Scoring":
        return status_scoring(seat)
    if kind == "Agendas":
        return agenda_orders(item)
    if kind == "Tokens":
        return scoring(seat, redistribute(seat, item))
    if kind == "Relics":
        return [new_relic(seat, item)]
    if kind == "Bonus":   # the end of the bot's turn, and then the expedition
        gains, texts = components.end_of_turn(seat)
        return [option(f"ends its turn with {', '.join(texts)}", gains)] if gains else []
    if kind == "Expedition":
        return expedition.options(state, bot)
    found = table.attempt(f"the exploration card {item['name']}", explored, seat, item)
    if found is None:
        known = text_of(item["name"], "exploration")
        return [option("a person has to carry out this card", todo=[
            Choice(settle_help(item)) if known else settle_help(item)
            + " I couldn't, because I don't know this card."])]
    to = goes_to(item["name"])
    return [{**o, "steps": [*o["steps"], put(bot, item, to)]} for o in found or [
        option("it has no effect now")]]


def tidy(state):
    """Cards of the bots that lie in the wrong place: action cards, secret objectives and
    promissory notes in their area, and exploration cards that are still on their planets."""
    loose, result = state.get("loose") or {}, []
    for card in table.as_list(loose.get("area")):
        if card["name"].startswith(deals.SUPPORT) \
                and deals.owner_of(state, card["name"]) != card["color"]:
            continue   # the script lays it on the Secrets Mat
        note = next((line for where, line in cards.ENTRIES.get(cards.key(card["name"]), [])
                     if where == "generic_promissory_notes" or where.endswith(", note")), "")
        # Some notes stay on the table once they are played, and scored secrets lie face up.
        stays = note and re.search(r"faceup|keep|attach", note) \
            and deals.owner_of(state, card["name"]) != card["color"]
        if text_of(card["name"], "action_cards") or card["down"] and text_of(
                card["name"], "secret_objectives") or note and (card["down"] or not stays):
            result.append({"bot": card["color"], **put(card["color"], card, "hand")})
    regions = {(system["tile"], planet["name"]): region
               for system in table.read_map((state.get("report") or {}).get("hexSummary"))
               for planet, region in zip(table.as_list(table.systems_of(state["report"]).get(
                   system["tile"], {}).get("planets")), system["regions"][1:])}
    for card in table.as_list(loose.get("map")):
        region = regions.get((str(card["tile"]), card.get("planet")))
        colors = {*region["units"], region["owner"]} - {None} if region else set()
        if len(colors) == 1 and colors <= set(state["bots"]) \
                and text_of(card["name"], "exploration"):
            bot = colors.pop()
            result.append({"bot": bot, **put(bot, card, goes_to(card["name"]))})
    return result
