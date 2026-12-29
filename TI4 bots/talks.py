"""Talking about a move before and after it: who it hurts, and what they can do about it.

Before a bot attacks someone, moves next to their home system, takes a planet that they could
take too, or breaks a promise to them, that player gets one chance to object or to offer
something (reply). Then the bot goes ahead, takes the deal, or changes its move (resolve). When a
person activates a system, a bot may try to talk them out of it (approach). And when a move has
hurt a bot, it may complain or ask for something (react).

There is at most one such exchange in each turn, and the same two players don't talk twice about
the same system in a round."""
import json
import re

import actions
import deals
import goals
import promises
import table

ORDER = ("promise", "attack", "home", "planet")


# ---- who a move hurts

def landings(seat):
    """The systems with free planets that this player's ships could take now, and what those
    planets are worth. Only from what lies openly on the table."""
    if not hasattr(seat, "landing_tiles"):
        held = {p["name"] for planets in (seat.report.get("planets") or {}).values()
                for p in table.as_list(planets)}
        guarded = actions.custodians(seat) is None
        found = {}
        for start, units in actions.starts(seat):
            if not units["inf"] + units["mech"]:
                continue
            for kind in actions.TRANSPORTS:
                for tile, goal in actions.reach(seat, start, kind).items() if units[kind] else ():
                    if tile not in found and actions.room_for_ships(seat, goal, False) > 0:
                        found[tile] = sum(p["resources"] + p["influence"] for p in
                                          free_planets(seat, goal, held, guarded))
        seat.landing_tiles = {tile: value for tile, value in found.items() if value}
    return seat.landing_tiles


def free_planets(seat, system, held, guarded):
    return [p for p, region in seat.planets_in(system)
            if p["name"] not in held and not region["units"] and not region["owner"]
            and not (p["name"] == goals.MECATOL and guarded)]


def presence(state, tile):
    """The players who have units or planets in a system."""
    report = state.get("report") or {}
    names = {p["name"] for p in table.as_list(table.systems_of(report).get(str(tile), {})
                                              .get("planets"))}
    found = {color for color, planets in (report.get("planets") or {}).items()
             if names & {p["name"] for p in table.as_list(planets)}}
    for system in table.read_map(report.get("hexSummary")):
        if system["tile"] == str(tile):
            for region in system["regions"]:
                found |= {*region["units"], region["owner"]}
    return found & set(state["players"])


def target(steps):
    """The system that ships move to in these steps, or None."""
    return next((str(s["to"]) for s in steps if s and s["do"] == "move"), None)


def stakes(state, by, tile, names=None):
    """Who has a reason to mind that a player moves ships into this system, the strongest reason
    first. "names" are the free planets that it takes, or None if we don't know them."""
    mover = actions.Seat(state, by)
    system = next((s for s in mover.map if s["tile"] == str(tile)), None)
    if not system or by in presence(state, tile):
        return []   # it is there already, so this is nothing new
    position, there = goals.Position(mover), presence(state, tile)
    near = position.near(system)
    if names is None:
        held = {p["name"] for planets in (mover.report.get("planets") or {}).values()
                for p in table.as_list(planets)}
        names = [p["name"] for p in free_planets(mover, system, held,
                                                 actions.custodians(mover) is None)]
    where, found = promises.place(mover.report, tile), []
    owed = {p["to"]: p for p in promises.broken_by(state, by, tile, there)}
    allowed = {p["by"] for p in promises.active(state)
               if p["to"] == by and p["kind"] == "stay" and str(p["tile"]) == str(tile)}
    homes = {color: home for home, color in position.homes.items()}
    for color in mover.others:
        if color in owed:
            found.append({"color": color, "kind": "promise", "does": f"break the promise to {color} "
                          f"{promises.describe(state, owed[color])}, by moving into {where}"})
        elif color in there:
            found.append({"color": color, "kind": "attack", "does": f"attack {color} in {where}"})
        elif color in allowed:
            continue
        elif homes.get(color) in near and position.home not in near:
            found.append({"color": color, "kind": "home",
                          "does": f"move ships into {where}, next to {color}'s home system"})
        elif names and position.home not in near \
                and str(tile) in landings(actions.Seat(state, color)):
            found.append({"color": color, "kind": "planet", "does": f"take {' and '.join(names)} "
                          f"in tile {tile}, which {color} could take too"})
    return sorted(found, key=lambda s: (ORDER.index(s["kind"]), s["color"] in state["bots"]))


def mark(state, bot, plays):
    """Tell a bot which of its moves break a promise, and leave out the system that it has just
    given up. The backup choice never breaks one."""
    given_up, result, known = str((state.get("turns") or {}).get("avoid")), [], {}
    for play in plays:
        tile = target(play["steps"])
        if tile and tile == given_up:
            continue
        if tile and tile not in known:
            known[tile] = presence(state, tile)
        there = known.get(tile, set())
        broken = promises.broken_by(state, bot, tile, there) if tile else []
        helps = [p for p in promises.active(state) if p["by"] == bot and p["kind"] == "against"
                 and p["color"] in there]
        if broken:
            play = {**play, "breaks": "; ".join(
                f"your promise to {p['to']} {promises.describe(state, p)}" for p in broken)
                + ". Everyone sees that, and it costs you their trust"}
        elif helps:
            play = {**play, "keeps": f"your deal with {helps[0]['to']} against {helps[0]['color']}"}
        result.append(play)
    return sorted(result, key=lambda p: "breaks" in p)


# ---- a bot is about to move

def about_move(state, bot, chosen, may_talk):
    """What the script has to know about a bot's move: the clash that comes first, if there is
    one, and which bot may complain afterwards."""
    tile = target(chosen["steps"])
    if not tile:
        return {}
    names = [n for s in chosen["steps"] if s["do"] == "claim" for n in s["names"]]
    found, turns = stakes(state, bot, tile, names), state.get("turns") or {}
    result, partner = {}, None
    if may_talk and found and not turns.get("clashed"):
        first = found[0]
        if f"{bot}+{first['color']}:{tile}" not in table.as_list(turns.get("heard")):
            partner = first["color"]
            result["clash"] = {"with": partner, "tile": tile, "kind": first["kind"],
                               "does": first["does"], "action": chosen["action"]}
    upset = next((s for s in found if s["color"] in state["bots"]
                  and s["color"] not in (partner, turns.get("clashed"))), None)
    result["entered"] = {"tile": tile, "attacked": sorted(presence(state, tile) - {bot}),
                         "upset": {"bot": upset["color"], "by": bot, "does": upset["does"],
                                   "tile": tile} if upset and may_talk else None}
    return result


def proposals(state, me, other, tile, after=False):
    """What a player can offer someone who moves into a system, or has done so. Before the move
    the other one gives it up, and after it pays or promises something for later."""
    seat, them = actions.Seat(state, me), actions.Seat(state, other)
    turns = state.get("turns") or {}
    trading = (other in deals.partners(seat) or me in deals.partners(them)) \
        and me not in table.as_list(turns.get("traded"))
    peace, longer = ({"kind": "peace", "left": n} for n in (1, 2))
    side, found = deals.side, []
    if after:
        if trading:
            found += [(side(), side(tg=n)) for n in (1, 2) if n <= them.goods]
            if them.goods:
                found.append((side(pledges=[longer]), side(tg=1)))
        found.append((side(pledges=[longer]), side(pledges=[longer])))
        best = max((t for t in landings(seat) if t != str(tile)), key=landings(seat).get,
                   default=None)
        if best:
            found.append((side(pledges=[peace]), side(pledges=[
                {"kind": "stay", "tile": best, "left": 2}])))
    else:
        drop = [{"kind": "stay", "tile": str(tile), "left": 1}]
        found += [(side(pledges=[peace]), side(pledges=drop)),
                  (side(pledges=[longer]), side(pledges=[{**drop[0], "left": 2}]))]
        theirs = landings(them)
        best = max((t for t in theirs if t in landings(seat) and t != str(tile)),
                   key=theirs.get, default=None)
        if best:
            found.append((side(pledges=[{"kind": "stay", "tile": best, "left": 1}]),
                          side(pledges=drop)))
        if trading:
            have = seat.player.get("commodities") or 0
            found += [(side(tg=n), side(pledges=drop)) for n in range(1, min(3, seat.goods) + 1)]
            found += [(side(comm=n), side(pledges=drop)) for n in {min(2, have), have} if n]
    def known(by, to, what):
        """Whether these promises are in force already, so that they are worth nothing new."""
        given = [(p["kind"], p.get("tile"), p["left"]) for p in promises.active(state)
                 if p["by"] == by and p["to"] == to and p["kind"] != "vote"]
        return deals.pledges(what) and all(any(
            kind == p["kind"] and here == p.get("tile") and left >= p["left"]
            for kind, here, left in given) for p in deals.pledges(what))
    result = []
    for give, get in found:
        data = {"give": give, "get": get}
        if not known(me, other, give) and not known(other, me, get) and not deals.problem_with(state, actions.Seat, me, other, data):
            result.append({**actions.option(
                f"offer {other} a deal: you give {deals.words(state, give)} and get "
                f"{deals.words(state, get)}"), "data": json.dumps(data),
                "words": f"{deals.words(state, give)} for {deals.words(state, get)}"})
    return result


def standing(state, me, other):
    """A sentence for the LLM about how far it can trust someone."""
    return "" if promises.trust(state, me, other) == 1 else \
        f"{other} has broken promises before, so don't build on one. "


def object_option():
    return {**actions.option("object in your own words, for example with a warning, a threat, a "
                             "reason or a joke. Put them in \"say\""), "words_only": True}


def respond(state, choose, me, other, tile, now, silent, after=False):
    """A bot's answer to a move: nothing, words, or words and an offer."""
    plays = [actions.option(silent), object_option(), *proposals(state, me, other, tile, after)]
    chosen, remark, changes, _ = choose(state, [], me, plays, now)
    result = {"bot": me, "message": remark, "memory": changes}
    if chosen.get("data"):
        result["offer"] = {"data": chosen["data"], "words": chosen["words"]}
    elif chosen.get("words_only"):
        result["objects"] = bool(remark)
    return result


def reply(state, choose, turn_text):
    """A bot hears that another player is about to make a move that hurts it."""
    clash = state["clash"]
    me, other = clash["with"], clash["from"]
    now = (f"{other} is about to {clash['does']}. This is your one chance to change {other}'s mind. "
           f"{standing(state, me, other)}If you say nothing, it happens. Object or offer "
           "something only if it is worth it to you, and never show how much it would hurt you. "
           "A threat that you can't carry out is a bluff, and others notice those. ")
    return {"reply": respond(state, choose, me, other, clash["tile"], now + turn_text(state),
                             "let it happen")}


def resolve(state, choose, turn_text):
    """The bot that wants to move has heard the other player, and decides."""
    clash = state["clash"]
    me, other, heard = clash["from"], clash["with"], clash["reply"]
    data = json.loads(heard["data"]) if heard.get("data") else None
    if heard.get("offer") and not data:
        data = deals.read(state, {"from": other, "to": me, "text": heard["offer"]}, clash["tile"])
        if isinstance(data, str):
            return {"resolve": {"problem": f"{data} Type it for example like this: !trade "
                                           f"{me.lower()} 2 tg for stay away"}}
        if not any(p["kind"] == "stay" and p["tile"] == clash["tile"]
                   for p in deals.pledges(data["get"])):
            # Whoever takes this deal gives up the move.
            data["get"]["promises"].append({"kind": "stay", "tile": clash["tile"], "left": 1})
    if data:
        problem = deals.problem_with(state, actions.Seat, other, me, data)
        if problem:
            return {"resolve": {"problem": problem}}
    # The odds and what the move does for the objectives never leave this program.
    plays, _, _ = actions.options(state, me)
    same = next((p for p in mark(state, me, plays) if p["action"] == clash["action"]), {})
    go = {**{k: same[k] for k in ("scoring", "odds", "breaks", "leaves") if same.get(k)},
          **actions.option(f"go ahead: {clash['action']}")}
    options = [go]
    if data:
        options.append(actions.option(
            f"take the deal: you get {deals.words(state, data['give'])} and give "
            f"{deals.words(state, data['get'])}. Then you choose another move"))
    options.append(actions.option("give up this move without a deal, and choose another one"))
    said = f"{other} says: \"{heard['text']}\" " if heard.get("text") else ""
    now = (f"You want to {clash['does']}. {other} has heard that. {said}"
           + (f"{other} offers you {deals.words(state, data['give'])}, if you give "
              f"{deals.words(state, data['get'])}. " + deals.about(state, me, other, data)
              if data else f"{other} offers nothing for it. ")
           + "Decide what wins you the game: go ahead if the move is worth more to you than what "
             "you get and than peace with this player. A threat counts only if they can carry it "
             "out. In \"say\", answer them. ")
    chosen, remark, changes, _ = choose(state, [], me, options, now + turn_text(state))
    result = {"message": remark, "memory": changes, "go": chosen is go}
    if data and chosen is options[1]:
        result["deal"] = {
            "data": json.dumps(data), "goods": deals.has_goods(data), "message": remark,
            "words": deals.in_words(state, other, data["give"], me, data["get"]),
            "steps": deals.steps_of(state, other, me, data)}
    return {"resolve": result}


# ---- a person moves

def approach(state, choose, turn_text, may_talk):
    """A person has activated a system. Tell them if that breaks a promise, and let the bot that
    it hurts most try to talk them out of it. "late" means that the ships have moved already."""
    given, by = state["approach"], state["turns"]["current"]
    tile = str(given["tile"])
    there, found = presence(state, tile) - {by}, []
    if not given.get("had"):   # late, the person's own ships are there and don't count
        report = state["report"]
        found = stakes({**state, "report": without(report, by, tile)}, by, tile)
    result = {"tile": tile, "attacked": sorted(there)}
    broken = promises.broken_by(state, by, tile, there) if found else []
    if broken and not given.get("late"):
        result["warning"] = f"{by}: if you move ships into {promises.place(state['report'], tile)}" \
            ", you break your promise to " + " and to ".join(
                f"{p['to']} {promises.describe(state, p)}" for p in broken) + "."
    first = next((s for s in found if s["color"] in state["bots"]), None)
    if first and may_talk and not state["turns"].get("clashed"):
        me = first["color"]
        heard = f"{by}+{me}:{tile}" in table.as_list(state["turns"].get("heard"))
        if first["kind"] != "planet" and not given.get("late") and not heard:
            now = (f"{by} has activated a system and seems about to {first['does']}. This is your one "
                   f"chance to talk {by} out of it. {standing(state, me, by)}If you say nothing, it "
                   "probably happens. Never show how much it would hurt you. ")
            result.update(respond(state, choose, me, by, tile, now + turn_text(state),
                                  "say nothing"), talked=True)
        elif not heard:
            result["upset"] = {"bot": me, "by": by, "does": first["does"], "tile": tile}
    return {"approach": result}


def without(report, color, tile):
    """The report without this player's units in one system."""
    letter = next((k for k, v in table.COLORS.items() if v == color), None)
    parts = []
    for text in (report.get("hexSummary") or "").split(","):
        if letter and re.match(rf"{tile}[+-]", text):
            head = re.match(r"\d+[+-]\d+[+-]\d+", text)[0]
            text = head + re.sub(rf"{letter}(?:\d*[a-z])+", "", text[len(head):])
        parts.append(text)
    names = {p["name"] for p in table.as_list(table.systems_of(report).get(tile, {})
                                              .get("planets"))}
    planets = {c: [p for p in table.as_list(ps) if c != color or p["name"] not in names]
               for c, ps in (report.get("planets") or {}).items()}
    return {**report, "hexSummary": ",".join(parts), "planets": planets}


# ---- afterwards

def react(state, choose, turn_text):
    """A move has hurt a bot. It can complain, or ask for something."""
    upset = state["upset"]
    me, by = upset["bot"], upset["by"]
    now = (f"{by} went ahead with this move: {upset['does']}. "
           + (f"So {by} broke a promise to you. " if upset.get("broken") else "")
           + "You can say something about it, or ask for something in return. If you want to pay "
             "it back later, or trust them less, write that in \"memory\" and don't announce it, "
             "unless the threat itself helps you. Say nothing if it doesn't matter to you. ")
    return {"react": respond(state, choose, me, by, upset["tile"], now + turn_text(state),
                             "say nothing", after=True)}
