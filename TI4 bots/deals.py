"""Trades and promissory notes: who may trade, what the bots offer, and what moves.

A trade has two sides: what the player who offers it gives, and what that player gets. Each
side is {"tg": 2, "comm": 1, "fragments": ["cultural"], "notes": ["Ceasefire (Red)"],
"promises": [...]}, with the promises of promises.py. Lua only stores it for us, as JSON text.
Nothing moves before both players have agreed. Only neighbors can trade goods and cards, but
anyone can promise something to anyone."""
import json
import re

import actions
import cards
import goals
import promises
import table
import talks

GENERIC = ("Support for the Throne", "Trade Agreement", "Ceasefire", "Political Secret",
           "Alliance")
SUPPORT, AGREEMENT = "Support for the Throne", "Trade Agreement"
KINDS = ("cultural", "hazardous", "industrial", "unknown")
OFFERS_PER_TURN = 2


def plain(name):
    """How the script in the game compares the names of cards."""
    return re.sub(r"[^a-z0-9]", "", name.lower())


def note_text(name):
    """What a promissory note does, or None if the card isn't one."""
    return next((line.split("|")[-1] for where, line in cards.ENTRIES.get(cards.key(name), [])
                 if where == "generic_promissory_notes" or where.endswith(", note")), None)


def owner_of(state, name):
    """The color of the player whose note this is."""
    color = re.search(r"\((\w+)\)\s*$", name)
    if color and color[1] in state["players"]:
        return color[1]
    for where, _ in cards.ENTRIES.get(cards.key(name), []):
        faction, _, kind = where.rpartition(", ")
        for player, theirs in state["factions"].items():
            if kind == "note" and theirs and cards.key(theirs) == cards.key(faction):
                return player
    return None


def open_cards(state, color):
    return [c for c in table.as_list((state.get("report") or {}).get("open"))
            if c["color"] == color and not c.get("down")]


def fragments(state, color):
    """The relic fragments in a player's area by kind."""
    found = {}
    for card in table.as_list((state.get("report") or {}).get("open")):
        kind = re.match(r"(\w+) relic fragment", card["name"].lower())
        if kind and card["color"] == color:
            found.setdefault(kind[1], []).append(card)
    return found


def side(tg=0, comm=0, fragments=(), notes=(), pledges=()):
    return {"tg": tg, "comm": comm, "fragments": list(fragments), "notes": list(notes),
            "promises": list(pledges)}


def pledges(what):
    return what.get("promises") or []


def pair_of(a, b):
    return "+".join(sorted((a, b)))


def has_goods(data):
    """Whether something changes hands, and not only promises."""
    return any(data[part].get(kind) for part in ("give", "get")
               for kind in ("tg", "comm", "fragments", "notes"))


def words(state, what):
    """A side of a trade in plain words."""
    parts = []
    if what["tg"]:
        parts.append(f"{what['tg']} trade good{'s'[:what['tg'] - 1]}")
    if what["comm"]:
        parts.append(f"{what['comm']} commodit{'ies' if what['comm'] > 1 else 'y'}")
    parts += [f"1 {kind} relic fragment" for kind in what["fragments"]] + what["notes"]
    parts += [promises.said(state, p) for p in pledges(what)]
    return " and ".join(parts) or "nothing"


def in_words(state, giver, give, taker, get):
    return f"{giver} gives {words(state, give)}, and {taker} gives {words(state, get)}"


def partners(seat):
    """The players that this one may trade with now."""
    if not seat.state.get("turns"):
        return set(seat.others)
    found = set(goals.Position(seat).neighbors())
    for color in seat.others:
        for one in (seat.bot, color):
            if "hacan" in seat.state["factions"].get(one, "").lower() or any(
                    cards.key(c["name"]) == cards.key("Trade Convoys")
                    for c in open_cards(seat.state, one)):
                found.add(color)
    return found


# ---- what the bots offer

def offers(seat):
    """The trades that a bot can offer on its turn, before its action."""
    state, turns = seat.state, seat.state.get("turns") or {}
    done = table.as_list(turns.get("offered"))
    if len(done) >= OFFERS_PER_TURN:
        return []
    done = {*done, *table.as_list(turns.get("traded"))}
    have, goods = seat.player.get("commodities") or 0, seat.goods
    mine = {n: next(iter(re.findall(r"^(.*?) \(", n)), n) for n in seat.hand
            if note_text(n) and owner_of(state, n) == seat.bot}
    shown = {plain(c["name"]) for p in state["players"] for c in open_cards(state, p)}
    frags = fragments(state, seat.bot)
    refused, result = table.as_list(turns.get("refused")), []
    for color in sorted(partners(seat) - done):
        them = next((p for p in table.as_list(seat.report.get("players"))
                     if p["color"] == color), {})
        comm, tg = them.get("commodities") or 0, them.get("tradeGoods") or 0
        found = []
        if have and comm:   # both turn commodities into trade goods
            n = min(have, comm)
            found.append((side(comm=n), side(comm=n)))
        elif have > 1 and tg:
            n = min(have, tg + 1)
            found.append((side(comm=n), side(tg=n - 1)))
        elif comm > 1 and goods:
            n = min(comm, goods + 1)
            found.append((side(tg=n - 1), side(comm=n)))

        def price(most):
            return side(comm=min(most, comm)) if comm else side(tg=min(most, tg))
        support = f"{SUPPORT} ({seat.bot})"
        for name, title in mine.items():
            if plain(name) == plain(support):
                if plain(f"{SUPPORT} ({color})") not in shown:
                    found.append((side(notes=[name]), side(notes=[f"{SUPPORT} ({color})"])))
            elif comm + tg:
                found.append((side(notes=[name]), price(3 if title == AGREEMENT else 2)))
        if goods + have and plain(f"{AGREEMENT} ({color})") not in shown:
            n = min(3, have or goods)
            found.append((side(comm=n) if have else side(tg=n),
                          side(notes=[f"{AGREEMENT} ({color})"])))
        theirs = fragments(state, color)
        for kind in KINDS:
            if len(frags.get(kind, ())) == 2 and theirs.get(kind) and goods:
                found.append((side(tg=min(2, goods)), side(fragments=[kind])))
            elif len(frags.get(kind, ())) == 1 and comm + tg:
                found.append((side(fragments=[kind]), price(2)))
        pair = "+".join(sorted((seat.bot, color)))
        for give, get in found[:6]:
            if f"{pair}: {in_words(state, seat.bot, give, color, get)}" in refused:
                continue
            result.append({**actions.option(
                f"first offer {color} a trade: you give {words(state, give)} and get {words(state, get)}. "
                "Your turn goes on after the answer"),
                "offer": {"to": color, "data": json.dumps({"give": give, "get": get}),
                          "words": f"{words(state, give)} for {words(state, get)}"}})
    return pacts_to_offer(seat, done, refused) + result[:16]


def pacts_to_offer(seat, done, refused):
    """Deals about actions that a bot can offer on its turn: at most 3 for each player."""
    state, result = seat.state, []
    agreed = {(p["by"], p["to"], p["kind"], p.get("tile")) for p in promises.active(state)}
    near, trading = goals.Position(seat).neighbors(), partners(seat)
    mine = talks.landings(seat)
    points = {p["color"]: p.get("score") or 0 for p in table.as_list(seat.report.get("players"))}
    race = max((c for c in seat.others), key=lambda c: points.get(c, 0), default=None)
    leads = race and (points.get(race, 0) >= points.get(seat.bot, 0) + 2 or
                      (seat.report.get("scoreboard") or 10) - points.get(race, 0) <= 3)
    for color in seat.others:
        if color in done or promises.trust(state, seat.bot, color) < .5:
            continue
        found, peace = [], {"kind": "peace", "left": 1}
        if color in near:
            theirs = talks.landings(actions.Seat(state, color))
            both = sorted((t for t in mine if t in theirs), key=lambda t: -mine[t])
            for tile in both[:1]:   # the best free planets that both can take now
                if (color, seat.bot, "stay", tile) in agreed:
                    continue
                stay = {"kind": "stay", "tile": tile, "left": 1}
                if len(both) > 1:
                    found.append((side(pledges=[{**stay, "tile": both[1]}]), side(pledges=[stay])))
                elif seat.goods and color in trading:
                    found.append((side(tg=min(2, seat.goods)), side(pledges=[stay])))
            if (color, seat.bot, "peace", None) not in agreed:
                found.append((side(pledges=[peace]), side(pledges=[peace])))
        if leads and race != color and (color, seat.bot, "against", None) not in agreed:
            both = side(pledges=[{"kind": "against", "color": race, "left": 1}])
            found.append((both, both))
        for give, get in found[:3]:
            pair = "+".join(sorted((seat.bot, color)))
            if f"{pair}: {in_words(state, seat.bot, give, color, get)}" not in refused:
                result.append({**actions.option(
                    f"first offer {color} a deal: you give {words(state, give)} and get "
                    f"{words(state, get)}. Your turn goes on after the answer"),
                    "offer": {"to": color, "data": json.dumps({"give": give, "get": get}),
                              "words": f"{words(state, give)} for {words(state, get)}"}})
    return result[:9]


# ---- what people type

def read_side(text, state, giver, here=None):
    """One side of a !trade, or a text that says what is unclear."""
    result = side()
    for item in re.split(r"\s*(?:,|\+|&|\band\b)\s*", text.strip().lower()):
        if item in ("", "nothing", "0"):
            continue
        promise = promises.read(item, state, here)
        if isinstance(promise, str):
            return promise
        if promise:
            result["promises"].append(promise)
            continue
        found = re.fullmatch(r"(\d*)\s*(tgs?|goods?|trade ?goods?|c|comms?|commodit(?:y|ies))",
                             item)
        if found:
            kind = "comm" if found[2].startswith("c") else "tg"
            result[kind] += int(found[1] or 1)
            continue
        found = re.fullmatch(rf"(\d*)\s*({'|'.join(KINDS)})(?: relic)?(?: fragments?)?", item)
        if found:
            result["fragments"] += [found[2]] * int(found[1] or 1)
            continue
        colors = [c for c in state["players"] if re.search(rf"\b{c.lower()}\b", item)]
        name = plain(re.sub(rf"\b({'|'.join(c.lower() for c in state['players'])})\b", "", item))
        match = next((n for n in GENERIC if name and plain(n).startswith(name)), None)
        if match:
            result["notes"].append(f"{match} ({(colors or [giver])[0]})")
            continue
        known = {line.split("|")[1] for found in cards.ENTRIES.values() for where, line in found
                 if where.endswith(", note")}
        match = [n for n in known if len(name) > 3 and plain(n).startswith(plain(item))]
        if len(match) != 1:
            return f"I don't know what \"{item}\" is."
        result["notes"].append(match[0])
    return result


def read(state, deal, here=None):
    """The trade that a person typed as "<gives> for <gets>". "here" is the system that they
    talk about."""
    # These have the word for in them.
    text = deal["text"].lower().replace("support for the throne", "support")
    text = re.sub(r"\bvote for\b", "vote:for", text)
    give, _, get = text.partition(" for ")
    result = {}
    for name, text, giver in (("give", give, deal["from"]), ("get", get, deal["to"])):
        result[name] = read_side(text, state, giver, here)
        if isinstance(result[name], str):
            return result[name]
    return result


# ---- the answer

def vote_problem(state, color, promise):
    """Why a player can't promise this about a vote now, or None."""
    vote = state.get("vote")
    if not vote:
        return f"there is no agenda to vote {promise['outcome']} on now" if promise.get("outcome") \
            else None
    if promise.get("next"):
        return "this is the last agenda of the round" if vote["number"] > 1 else None
    data = vote["data"]
    if color in [v[0] for v in data.get("votes") or []]:
        return f"{color} has voted already"
    if color in [*data.get("cant", ()), *data.get("barred", ())] \
            or "nekro" in state["factions"].get(color, "").lower():
        return f"{color} can't vote on this agenda"
    known = data.get("outcomes")
    if promise.get("outcome") and known:
        if cards.key(promise["outcome"]) not in {cards.key(o) for o in known}:
            return f"nobody can vote for {promise['outcome']} on this agenda"
        other = next((p for p in promises.active(state) if p["by"] == color
                      and promises.about_now(state, p) and p.get("outcome")
                      and cards.key(p["outcome"]) != cards.key(promise["outcome"])), None)
        if other:
            return f"{color} has promised {other['to']} to vote for {other['outcome']}"
    return None


def lacks(state, seat, what):
    """Why a player can't give this, or None. About a person's hand we only know that it is
    checked when the cards move."""
    if len(what["notes"]) > 1:
        return "each side can give only 1 promissory note"
    if what["tg"] > seat.goods or what["comm"] > (seat.player.get("commodities") or 0):
        return f"{seat.bot} doesn't have that many goods"
    have = fragments(state, seat.bot)
    if any(what["fragments"].count(kind) > len(have.get(kind, ())) for kind in what["fragments"]):
        return f"{seat.bot} doesn't have those fragments"
    for promise in pledges(what):
        if promise["kind"] == "stay" and any(
                seat.bot in r["units"] for s in seat.map if s["tile"] == str(promise["tile"])
                for r in s["regions"]):
            return f"{seat.bot} has units in tile {promise['tile']} already"
        problem = promise["kind"] == "vote" and vote_problem(state, seat.bot, promise)
        if problem:
            return problem
    if seat.bot in state["bots"]:
        hand = {plain(n) for n in seat.hand}
        if any(not any(h.startswith(plain(n)) for h in hand) for n in what["notes"]):
            return f"{seat.bot} can't give {what['notes'][0]}"
    return None


def moves(state, giver, taker, what):
    """The steps for one side: first those that take, then those that give."""
    take, give = [], []
    for count, commodities in ((what["tg"], False), (what["comm"], True)):
        if count:
            kind = "commodities" if commodities else "trade goods"
            take.append({"do": "pay", "bot": giver, "count": count, "commodities": commodities,
                         "text": f"Take {count} {kind} from {giver}."})
    if what["tg"] + what["comm"]:   # commodities become trade goods for someone else
        give.append({**actions.add_goods(taker, what["tg"] + what["comm"]), "bot": taker})
    have = {kind: list(found) for kind, found in fragments(state, giver).items()}
    for kind in what["fragments"]:
        card = have[kind].pop()
        give.append({"do": "put", "bot": taker, "guid": card["guid"], "to": "area",
                     "text": f"Give {taker} a {kind} relic fragment of {giver}."})
    for name in what["notes"]:
        shown = "faceup" in note_text(name)
        take.append({"do": "handover", "bot": taker, "from": giver, "name": name,
                     "key": plain(name), "to": "area" if shown else "hand",
                     "text": f"Give {name} from {giver} to {taker}." + (
                         f" It goes face up in {taker}'s column of the Secrets Mat, with an owner "
                         f"token of {taker} on it." if name.startswith(SUPPORT) else "")})
        if name.startswith(SUPPORT) and owner_of(state, name) != taker:
            give.append({"do": "points", "bot": taker, "count": 1, "text":
                         f"Move {taker}'s token on the score track 1 step up."})
    return take, give


def worth(what, receiving, trust=1):
    promised = sum({"stay": 2, "peace": 1.5, "vote": 1, "against": .5}[p["kind"]]
                   * (1.3 if p.get("left", 1) > 1 else 1) for p in pledges(what))
    return (trust * promised + what["tg"] + what["comm"] * (1 if receiving else 0.5) + 2 * len(what["fragments"])
            + sum(4 if n.startswith(SUPPORT) else 2 for n in what["notes"]))


def problem_with(state, seat_of, giver, taker, data):
    """Why this deal can't be made now, or None."""
    seats = {c: seat_of(state, c) for c in (giver, taker)}
    if not has_goods(data):
        if not (pledges(data["give"]) or pledges(data["get"])):
            return "That trade is empty."
    else:
        turns = state.get("turns")
        current = turns["current"] if turns else None
        other = giver if current == taker else taker
        if state.get("trading") is False:
            return ("Goods and cards change hands in the action phase, and while there is an agenda. "
                    "Promises are possible at any time.")
        if (state.get("deal") or {}).get("done") or current in (giver, taker) \
                and other in table.as_list(turns.get("traded")) \
                or not turns and pair_of(giver, taker) in ((state.get("vote") or {}).get("traded")
                                                           or ()):
            return f"{giver} and {taker} have traded already. Now they can only swap promises."
        if turns and current not in (giver, taker):
            return (f"{giver} and {taker} can trade goods and cards on their own turns only. "
                    "Promises are possible at any time.")
        if taker not in partners(seats[giver]) and giver not in partners(seats[taker]):
            return f"{giver} and {taker} aren't neighbors, so they can only swap promises now."
    problem = lacks(state, seats[giver], data["give"]) or lacks(state, seats[taker], data["get"])
    return f"No deal, because {problem}." if problem else None


def steps_of(state, giver, taker, data):
    """Everything that happens when both have agreed."""
    first, second = (moves(state, giver, taker, data["give"]),
                     moves(state, taker, giver, data["get"]))
    pacts = [{"do": "promise", "bot": by, "to": to, "promise": promise,
              "words": promises.describe(state, promise, False).replace("of peace", "peace"),
              "text": f"Remember that {by} gave {to} {promises.said(state, promise)}."}
             for by, to, what in ((giver, taker, data["give"]), (taker, giver, data["get"]))
             for promise in pledges(what)]
    return first[0] + second[0] + first[1] + second[1] + pacts


def about(state, bot, other, data):
    """What a bot has to know about the parts of an offer from someone."""
    now = "Commodities that change hands become trade goods, so your own commodities are worth " \
        "nothing to you until you trade them. " if data["give"]["comm"] + data["get"]["comm"] else ""
    for name in (*data["give"]["notes"], *data["get"]["notes"]):
        now += f"{name}: {note_text(name)} "
    if pledges(data["give"]) or pledges(data["get"]):
        now += ("A promise can be broken, but everyone sees that. So don't give one that costs you "
                "a planet or points you need, and don't pay much for one that they would keep "
                "anyway. ")
        if promises.trust(state, bot, other) < 1:
            now += f"{other} has broken promises before, so a promise of {other} is worth little. "
    return now


def run(state, seat_of, choose, turn_text):
    """The next step of a trade."""
    deal = state["deal"]
    giver, taker = deal["from"], deal["to"]
    data = json.loads(deal["data"]) if deal.get("data") else read(state, deal)
    if isinstance(data, str):
        return {"deal": {"problem": f"{data} Type it like this: !trade {taker.lower()} 2 tg for "
                                    "trade agreement. Goods are tg and comm. Promises are for "
                                    "example: peace, stay out of bereg, vote with me, against "
                                    "green. Add \"next round\" for a longer one."}}
    problem = problem_with(state, seat_of, giver, taker, data)
    if problem:
        return {"deal": {"problem": problem}}
    result = {"data": json.dumps(data), "goods": has_goods(data),
              "words": in_words(state, giver, data["give"], taker, data["get"])}
    get, give = words(state, data["give"]), words(state, data["get"])
    if taker not in state["bots"]:
        if not deal.get("agreed"):
            return {"deal": {**result, "ask": f"{giver} offers you a deal. You get {get} and give "
                             f"{give}. Type !yes or !no."}}
    else:
        accept = actions.option("accept the deal")
        refuse = actions.option("refuse the deal")
        gain = worth(data["give"], True, promises.trust(state, taker, giver)) \
            - worth(data["get"], False)
        other = worth(data["get"], True) - worth(data["give"], False)
        plays = [accept, refuse] if gain > 0 and other - gain <= 1 else [refuse, accept]
        now = ((state.get("vote") or {}).get("text", "")
               + f"{giver} offers you a deal: you get {get} and give {give}. "
               + about(state, taker, giver, data)
               + "Accept only what helps you at least as much as it helps the race of others. ")
        chosen, remark, changes, _ = choose(state, [], taker, plays, now + turn_text(state))
        result.update(message=remark, memory=changes)
        if chosen["action"] != accept["action"]:
            return {"deal": {**result, "refused": True}}
    return {"deal": {**result, "steps": steps_of(state, giver, taker, data)}}


# ---- notes that act by themselves

def announce(text):
    return {"do": "announce", "text": text}


def refilled(state, color, total, now):
    """The steps when a player refills commodities. A bot that holds that player's Trade
    Agreement plays it at once, because it costs nothing."""
    for bot, mind in (state.get("bots") or {}).items():
        name = next((n for n in mind.get("hand") or []
                     if plain(n) == plain(f"{AGREEMENT} ({color})")), None)
        if bot != color and name and total > 0:
            steps = [{"do": "pay", "of": color, "count": now, "commodities": True,
                      "text": f"Take {now} commodities from {color}."}] if now else []
            return [announce(f"{bot} plays the Trade Agreement of {color} and gets the {total} "
                             "commodities as trade goods."), *steps,
                    actions.add_goods(bot, total),
                    {"do": "handover", "of": color, "from": bot, "name": name, "key": plain(name),
                     "to": "hand", "text": f"Give {name} back to {color}."}]
    return None


def agreements(state, by):
    """A person played Trade. The bots that hold the person's Trade Agreement use it."""
    if by in state["bots"]:
        return []
    now = next((p.get("commodities") or 0 for p in table.as_list(state["report"].get("players"))
                if p["color"] == by), 0)
    limit = (state["report"].get("commodity_limits") or {}).get(by) or now
    return refilled(state, by, max(now, limit), now) or []


def returned(seat, plays):
    """Some notes go back to their owner if you activate a system with the owner's units."""
    kept = [(c, owner_of(seat.state, c["name"])) for c in open_cards(seat.state, seat.bot)
            if "if you activate a sys with" in (note_text(c["name"]) or "").lower()]
    if not kept:
        return plays
    units = {s["tile"]: {c for r in s["regions"] for c in r["units"]} for s in seat.map}
    result = []
    for play in plays:
        tiles = [s["tile"] for s in play["steps"] if s and s["do"] == "activate"]
        lost = [(c, o) for c, o in kept
                if o != seat.bot and any(o in units.get(t, ()) for t in tiles)]
        for card, owner in lost:
            support = card["name"].startswith(SUPPORT)
            play = {**play, "action": f"{play['action']} (you give back {card['name']}"
                    + (" and lose 1 VP)" if support else ")"),
                    "steps": [*play["steps"], {
                        "do": "handover", "of": owner, "guid": card["guid"], "name": card["name"],
                        "to": "hand", "text": f"Give {card['name']} back to {owner}."}]
                    + ([{**actions.points_step(seat, -1), "text": f"Move {seat.bot}'s token on "
                         "the score track 1 step down."}] if support else [])}
        result.append(play)
    return result
