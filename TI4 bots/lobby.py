"""What bots do around a vote: they play action cards of the agenda phase, and they offer deals
for votes.

agenda.py leads the vote and asks here at each of its stages. A card costs an LLM call only if
a bot holds one that fits. Every card is an option with "then": what it changes in the data of
the agenda, once nobody has cancelled it."""
import json
from concurrent.futures import ThreadPoolExecutor

import actions
import cards
import components
import deals
import goals
import promises
import table

MAX_OFFERS = 4    # deals that bots offer before one vote
MAX_TO_ONE = 2    # and to the same player
MAX_OPTIONS = 30
NOTHING = "play no card now"

REWARDS = {cards.key(name): text for name, text in (
    ("Construction Rider", "place 1 space dock on a planet you control"),
    ("Diplomacy Rider", "lock a system of yours with a command token of every other player"),
    ("Imperial Rider", "gain 1 VP"),
    ("Leadership Rider", "gain 3 command tokens"),
    ("Politics Rider", "draw 3 action cards and take the speaker token"),
    ("Technology Rider", "research 1 technology"),
    ("Trade Rider", "gain 5 trade goods"),
    ("Warfare Rider", "place 1 dreadnought in a system with your ships"),
    ("Sanction", "everyone who voted for it loses 1 command token from the fleet pool"))}


def is_one(name, title):
    return cards.key(name) == cards.key(title)


# ---- who can vote, and what a bot could want

def influence(a, color):
    """The votes that a player's ready planets are worth, which everyone can count."""
    return sum(p["influence"] for p in a.seat(color).ready.values())


def voters(a):
    """Those who can still vote on this agenda, in their order."""
    voted = {v[0] for v in a.data["votes"]}
    return [c for c in a.data["order"] if c not in voted and a.may_vote(c)
            and (influence(a, c) or not a.planets_vote())]


def favorites(a, me, other):
    """The outcomes that a bot could want someone to vote for, at most a few."""
    found, elect = a.data["outcomes"], a.fields[2]
    if elect == "player":
        if a.is_bad():
            score = {c: a.seat(c).player.get("score") or 0 for c in found}
            return sorted((c for c in found if c not in (me, other)), key=lambda c: -score[c])[:2]
        return [me]
    if "planet" in elect:
        worth = {p["name"]: p["resources"] + p["influence"]
                 for ps in (a.report.get("planets") or {}).values() for p in table.as_list(ps)}
        ranked = sorted(found, key=lambda n: -worth.get(n, 0))
        return [n for n in ranked if a.owner(n) == me][:2] \
            + [n for n in ranked if a.owner(n) not in (me, other)][:2]
    return found[:8]


# ---- the cards

def before_all(a, me, name):
    if is_one(name, "Ancient Burial Sites"):
        ready = {c: {p["name"] for p in table.as_list((a.report.get("ready") or {}).get(c))}
                 for c in a.players}
        found = {}
        for _, planet, _, color in components.Board(a.seat(me)).theirs():
            if "cultural" in str(planet.get("trait")) and planet["name"] in ready[color]:
                found.setdefault(color, []).append(planet["name"])
        for color, names in found.items():
            yield f"exhaust all cultural planets of {color}: {', '.join(names)}", \
                [components.turn_theirs(color, names)], {}


def when_revealed(a, me, name):
    if is_one(name, "Veto"):
        yield "discard this agenda, and the next one is revealed instead", [a.discard_step()], \
            {"veto": True}
    elif is_one(name, "Diplomatic Pressure"):
        for color in a.seat(me).others:
            if not a.bot(color):
                yield f"{color} must give you 1 promissory note of their choice", [
                    {"do": "person", "text": f"{color} gives {me} 1 promissory note from the hand. "
                                             f"{color} chooses which one."}], {}
                continue
            # A bot gives the one that costs it least: Support for the Throne is a point.
            mine = [n for n in a.seat(color).hand if deals.note_text(n)]
            mine.sort(key=lambda n: (n.startswith(deals.SUPPORT),
                                     deals.owner_of(a.state, n) != color, n))
            if mine:
                take, give = deals.moves(a.state, color, me, deals.side(notes=mine[:1]))
                yield f"{color} must give you 1 promissory note of their choice", take + give, {}


def after_revealed(a, me, name):
    key = cards.key(name)
    if is_one(name, "Assassinate Representative"):
        for color in voters(a):
            if color != me:
                yield f"{color} can't vote on this agenda", [], {"cant": [color]}
    elif is_one(name, "Hack Election"):
        if me in voters(a) and a.data["order"][-1] != me:
            yield "vote last on this agenda", [], {"last": me}
    elif is_one(name, "Insider Information"):
        yield "look at the top card of the agenda deck", [{
            "do": "peek", "text": "Look at the top card of the agenda deck. Only the player of "
                                  "this seat may know it."}], {}
    elif key in REWARDS:
        for outcome in predictable(a, me):
            yield (f"predict {outcome}. If that wins: {REWARDS[key]}. You can't vote on this "
                   "agenda"), [], {"cant": [me], "rider": {"by": me, "card": name,
                                                           "outcome": outcome}}


def predictable(a, me):
    found = a.data["outcomes"]
    if len(found) <= 8:
        return found
    return list(dict.fromkeys(favorites(a, me, None)
                              + [n for c in voters(a) for n in favorites(a, c, None)]))[:10]


def after_vote(a, me, name):
    mine = a.cast(me)
    if is_one(name, "Distinguished Councilor") and mine and mine[2] and me == a.data.get("just"):
        yield f"5 more votes for {mine[1]}", [], {"votes": [me, 5]}


def after_all_votes(a, me, name):
    mine, goods = a.cast(me), a.seat(me).goods
    if is_one(name, "Bribery") and mine and mine[2]:
        tally = a.tally()
        need = max((n for o, n in tally.items() if o != mine[1]), default=0) + 1 - tally[mine[1]]
        if 0 < need <= goods:   # more would only be wasted, because nobody votes any more
            yield f"spend {need} trade goods for {need} more votes, so that {mine[1]} wins", [{
                "do": "pay", "count": need, "text": f"Take {need} trade goods from {me}."}], \
                {"votes": [me, need]}


def at_outcome(a, me, name):
    outcome, mine = a.data["winner"], a.cast(me)
    against = mine and mine[1] and mine[1] != outcome or any(
        r["by"] == me and r["outcome"] != outcome for r in a.data["riders"])
    if is_one(name, "Deadly Plot") and against:
        yield (f"discard the agenda before {outcome} takes effect. Then all your planets are "
               "exhausted"), [actions.turn_planets(sorted(a.seat(me).ready), True)], {"plot": True}
    elif a.fields[2] == "player" and is_one(name, "Confusing Legal Text") and outcome == me:
        for color in a.seat(me).others:
            yield f"{color} is elected instead of you", [], {"winner": color}
    elif a.fields[2] == "player" and is_one(name, "Confounding Legal Text") and outcome != me:
        yield f"you are elected instead of {outcome}", [], {"winner": me}


STAGES = {"start": (before_all, "The agenda phase begins, and nobody knows its two agendas yet. "),
          "when": (when_revealed, "An agenda has just been revealed. "),
          "after": (after_revealed, "It is the time for riders and other action cards, before "
                                    "anyone votes. "),
          "vote": (after_vote, "You have just voted. "),
          "bribe": (after_all_votes, "Everyone has voted. "),
          "outcome": (at_outcome, "The votes are counted. ")}


def playable(a, me, stage):
    """The cards that a bot can play at a stage: options for the LLM."""
    result = []
    if me in a.data.get("mute", ()):
        return result
    seat = a.seat(me)
    hand = [n for n in dict.fromkeys(seat.hand) if [me, n] not in a.data["used"]]
    for name in hand:
        if stage == "when" and is_one(name.split(" (")[0], "Political Secret"):
            owner = deals.owner_of(a.state, name)
            if owner and owner != me and a.may_vote(owner):
                result.append({**actions.option(
                    f"play the promissory note {name}: {owner} can't vote, play action cards or "
                    "use faction abilities until this agenda is over", [{
                        "do": "handover", "of": owner, "from": me, "name": name,
                        "key": deals.plain(name), "to": "hand",
                        "text": f"Give {name} back to {owner}."}]),
                    "card": name, "then": {"cant": [owner], "mute": [owner]}, "is_note": True})
        if not actions.text_of(name, "action_cards") or not seat.rule("can play action cards"):
            continue
        for what, steps, then in STAGES[stage][0](a, me, name):
            play = {**actions.option(f"play {name}: {what}", steps), "card": name, "then": then}
            if me in then.get("cant", ()) and a.owes_vote(me):
                play["breaks"] = (f"your promise to {a.owes_vote(me)[0]['to']} about this vote, "
                                  "because you can't vote then. Everyone sees that, and it costs "
                                  "you their trust")
            result.append(play)
    return result


def play_cards(a, stage):
    """Ask the next bot that holds a card for this moment. True if one was asked."""
    for me in a.clockwise(a.speaker, a.players, a.state["seats"]):
        mark = f"{stage} {me}"
        if not a.bot(me) or mark in a.data["asked"]:
            continue
        plays = table.attempt("the cards for an agenda", playable, a, me, stage)
        if not plays:
            if stage != "vote":   # that one comes back after each vote
                a.data["asked"].append(mark)
            continue
        now = STAGES[stage][1] + (a.brief() if stage != "start" else "")
        if stage == "outcome":
            now += f"{a.data['winner']} wins. "
        elif stage in ("when", "after"):
            now += ("A card is worth playing if it wins you points, or if the outcome matters to "
                    "you. A rider pays only if its prediction comes true, so predict what the "
                    "others will vote for anyway, and count their votes first. ")
        nothing = actions.option(NOTHING)
        chosen, remark = a.bot_choice(me, [nothing, *plays], now + "You can keep your cards for later.")
        if chosen["action"] == NOTHING:
            a.data["asked"].append(mark)
        else:
            a.play(me, chosen, remark)
        return True
    return False


# ---- what a rider gives

def rewards(a, rider):
    """The ways to take the reward of a rider that was right."""
    me, key = rider["by"], cards.key(rider["card"])
    seat = a.seat(me)
    board = components.Board(seat)
    title = key.removesuffix("rider")
    if title == "imperial":
        return [actions.option("gains 1 VP", [actions.points_step(seat, 1)])]
    if title == "leadership":
        return [actions.option(f"gains 3 command tokens: {text}", [actions.add_tokens(me, counts)])
                for text, counts in actions.spreads(3, seat.fleet_room())]
    if title == "politics":
        return [actions.option("draws 3 action cards and takes the speaker token", [
            actions.draw_actions(seat, 3),
            {"do": "speaker", "to": me, "text": f"Give the Speaker Token to {me}."}])]
    if title == "technology":
        return actions.after_research(seat, actions.technology(seat))
    if title == "trade":
        return [actions.option("gains 5 trade goods", [actions.add_goods(me, 5)])]
    if title == "construction":
        return [o for o in actions.construction(seat, 1) if "space dock" in o["action"]]
    if title == "warfare":
        return [actions.option(f"place 1 dreadnought in {board.tile(s)}",
                               [actions.place(seat, s, {"DN": 1})])
                for s in seat.map if seat.left("DN") and board.ships(s) and board.room(s) > 0]
    if title == "diplomacy":
        found = []
        for system in {s["tile"]: s for s, _, _ in board.mine()}.values():
            steps = [components.token_to(c, system) for c in seat.others
                     if c not in system["regions"][0]["commanders"]]
            found.append(actions.option(f"every other player places a command token in "
                                        f"{board.tile(system)}", steps))
        return found
    voted = [c for c, outcome, _ in a.data["votes"] if outcome == rider["outcome"]]
    return [actions.option(f"{', '.join(voted) or 'nobody'} loses 1 command token from the fleet "
                           "pool", [{"do": "spend", "pool": "fleet", "of": c, "text":
                                     f"Take 1 command token from {c}'s fleet pool."}
                                    for c in voted])]


def pay_rider(a):
    """The next rider that was right gets its reward. True if there was one."""
    while a.data["riders"]:
        rider = a.data["riders"].pop(0)
        me, name = rider["by"], rider["card"]
        if rider["outcome"] != a.data["winner"]:
            a.say(f"gets nothing for {name}, which predicted {rider['outcome']}.", me, True)
            continue
        plays = table.attempt(f"the reward of {name}", rewards, a, rider)
        if not plays:
            a.say(f"was right with {name}.", me, True)
            a.steps.append({"do": "person", "bot": me, "text":
                            f"{name}: {REWARDS[cards.key(name)]}, if that is possible.",
                            "why": "I found no way to do it"})
            return True
        chosen, _ = a.bot_choice(me, plays, f"Your {name} was right, because {rider['outcome']} "
                                            "has won. Choose how you use its reward. ")
        a.say(f"was right with {name}: {chosen['action']}.", me, True)
        a.steps += [{**s, "bot": me} for s in chosen["steps"]]
        return True
    return False


# ---- deals for votes

def vote_deals(a, me):
    """What a bot can offer the others for their votes, and for its own."""
    state, seat, number = a.state, a.seat(me), a.card["number"]
    able, order = voters(a), a.data["order"]
    promised = {p["by"] for p in promises.active(state) if promises.about_now(state, p)}
    near = goals.Position(seat).neighbors()
    have, found = seat.player.get("commodities") or 0, []
    others = sorted(seat.others, key=lambda c: -influence(a, c))
    for color in others:
        them, mine = a.seat(color).player, []
        may_pay = deals.pair_of(me, color) not in a.data_traded()
        wanted = favorites(a, me, color)
        many = len(wanted) > 3
        if color in able and color not in promised and promises.trust(state, me, color) >= .5 \
                and not (many and color in others[2:]):
            for outcome in wanted:
                get = deals.side(pledges=[{"kind": "vote", "outcome": outcome}])
                if may_pay:
                    prices = {1} if many else {1, min(3, seat.goods)}
                    mine += [(deals.side(tg=n), get) for n in sorted(prices) if 0 < n <= seat.goods]
                    if have and not many:
                        mine.append((deals.side(comm=min(2, have)), get))
                if color in near and not many:
                    mine.append((deals.side(pledges=[{"kind": "peace", "left": 1}]), get))
                # Only who votes later can follow someone.
                if number == 1 and not many and order.index(me) > order.index(color):
                    mine.append((deals.side(pledges=[{"kind": "vote", "outcome": None,
                                                      "next": True}]), get))
        if me in able and me not in promised and may_pay:
            goods, comm = them.get("tradeGoods") or 0, them.get("commodities") or 0
            for outcome in [color] if a.fields[2] == "player" and not a.is_bad() else wanted[:3]:
                give = deals.side(pledges=[{"kind": "vote", "outcome": outcome}])
                mine += [(give, deals.side(tg=n)) for n in (1, 2) if n <= goods]
                if comm:
                    mine.append((give, deals.side(comm=min(2, comm))))
        for give, get in mine:
            data = {"give": give, "get": get}
            if not deals.problem_with(state, a.seat_of, me, color, data):
                words = f"{deals.words(state, give)} for {deals.words(state, get)}"
                found.append({**actions.option(
                    f"offer {color} a deal: you give {deals.words(state, give)} and get "
                    f"{deals.words(state, get)}"),
                    "offer": {"from": me, "to": color, "data": json.dumps(data), "words": words}})
    # A fair share for everyone, instead of all deals with the first ones.
    by = {c: [o for o in found if o["offer"]["to"] == c] for c in others}
    share = max(4, MAX_OPTIONS // max(1, sum(bool(x) for x in by.values())))
    return [o for c in others for o in by[c][:share]][:MAX_OPTIONS + 10]


def collect(a):
    """Every bot thinks at the same time about one deal that it wants to offer."""
    bots = [c for c in a.data["order"] if a.bot(c)]
    now = (a.brief() + "Before the vote, you can offer one deal about it. Everyone hears the offer, "
           "so it shows a little of what you want. Offer something if this vote matters to you and "
           "that player can change it: count the votes first. Buy only as many votes as you need, "
           "and sell your own vote if you don't care who wins. A promise about a vote can be "
           "broken. In \"say\", give them a reason that is good for them. Goods change hands at "
           "once.")

    def one(me):
        plays = table.attempt("deals for votes", vote_deals, a, me)
        if not plays:
            return None
        chosen, remark = a.bot_choice(me, [actions.option("offer nothing"), *plays], now)
        return {**chosen["offer"], "say": remark} if chosen.get("offer") else None
    # The first call puts the rules in the LLM's cache, and the others then read them cheaply.
    first = [one(me) for me in bots[:1]]
    with ThreadPoolExecutor(8) as pool:
        return [offer for offer in first + list(pool.map(one, bots[1:])) if offer]


def bargain(a):
    """The next offer that a bot makes. True while there is something to do."""
    if a.data.get("offers") is None:
        a.data["offers"], a.data["offered"] = collect(a) if a.may_talk else [], []
    while a.data["offers"]:
        offer, made = a.data["offers"].pop(0), a.data["offered"]
        data, both = json.loads(offer["data"]), (offer["from"], offer["to"])
        # Another deal may have changed things since the bot thought about this one.
        promised = {p["by"] for p in promises.active(a.state) if promises.about_now(a.state, p)}
        sellers = {c for c, part in zip(both, ("give", "get"))
                   if any(p["kind"] == "vote" and not p.get("next")
                          for p in deals.pledges(data[part]))}
        if len(made) >= MAX_OFFERS or sum(to == offer["to"] for _, to in made) >= MAX_TO_ONE \
                or list(reversed(both)) in made \
                or sellers & promised or deals.problem_with(a.state, a.seat_of, *both, data):
            continue
        made.append(list(both))
        a.propose = {k: offer[k] for k in ("from", "to", "data", "words")}
        if offer["say"]:
            a.say(offer["say"], offer["from"], True)
        return True
    return False
