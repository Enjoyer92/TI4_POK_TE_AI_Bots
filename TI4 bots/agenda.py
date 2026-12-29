"""The agenda phase: who votes when, what the bots vote, and what an agenda does.

The script in the game sends the agenda that lies on the mod's Agenda Phase Mat. Each answer
is one step further: a bot's vote, or a question to a person. "data" is what we remember in
between. People exhaust their own planets, and tell us their votes with !vote."""
import json
import random
import re
from collections import Counter

import actions
import cards
import combat
import components
import conditions
import deals
import goals
import lobby
import promises
import table

STRATEGY = ("Leadership", "Diplomacy", "Politics", "Construction", "Trade", "Warfare",
            "Technology", "Imperial")
WORDS = {"P": "player", "opp": "opponent", "CT": "command token", "TG": "trade good",
         "VP": "victory point", "SC": "strategy card", "AC": "action card",
         "PN": "promissory note", "GF": "ground force", "ftr": "fighter", "DD": "destroyer",
         "CR": "cruiser", "CV": "carrier", "DN": "dreadnought", "WS": "war sun",
         "FS": "flagship", "SD": "space dock", "sys": "system", "comm": "commodities",
         "inf": "infantry", "adj": "adjacent", "reinf": "reinforcements", "MR": "Mecatol Rex",
         "exh": "exhaust"}
# Nobody wants to be elected for these.
BAD = {cards.key("Public Execution")}


def entry(name):
    """(name, type, elect, effect) of an agenda, or None."""
    for section, line in cards.ENTRIES.get(cards.key(name), []):
        if section == "agendas":
            return line.split("|")
    return None


def plain(text):
    """A card's text for the public chat, without the abbreviations of ti4_cards.txt."""
    text = re.sub(r"^F: ", "For: ", re.sub(r"\bA: ", "Against: ", text))
    text = re.sub(r"\bcomms\b", "commodities", text)
    for short, long in WORDS.items():
        many = long if short in ("adj", "inf", "reinf", "MR", "exh") else long + "s"
        text = re.sub(rf"(\b(?:[2-9]|all|no|play|lose|their|fewest|most|the)"
                      rf"(?: fleet)? ){short}\b", rf"\g<1>{many}", text)
        text = re.sub(rf"\b{short}s\b", many, text)
        text = re.sub(rf"\b{short}\b", long, text)
    text = re.sub(r"\ban (space|strategy)", r"a \1", text)
    return text[:1].upper() + text[1:].rstrip(".") + "."


def part(effect, outcome):
    """What the agenda does if "For" or "Against" wins, or all of it for an election."""
    found = re.match(r"F: (.*?)\.? A: (.*)$", effect)
    if not found or outcome not in ("For", "Against"):
        return effect
    return found[1 if outcome == "For" else 2].rstrip(".")


def spoken(text, color):
    """An option as the others hear it: "you" is the player who has chosen it."""
    text = re.sub(r"\byou are\b", f"{color} is", text)
    text = re.sub(r"\ball your planets\b", f"all planets of {color}", text)
    text = re.sub(r"\byou control\b", f"{color} controls", text)
    text = re.sub(r"\byours\b", color, text)
    text = re.sub(r"\byour\b", f"{color}'s", text)
    return re.sub(r"\b[Yy]ou\b", color, text)


def riders_text(data):
    return "".join(f"{r['by']} has predicted {r['outcome']} with {r['card']}, and gains from it if "
                   "that wins. " for r in data.get("riders") or [])


def describe(state, fields, number, data):
    """What everyone at the table knows about the vote, for the LLM."""
    text = f"It is the agenda phase, agenda {number} of 2: {'|'.join(fields)}. "
    if not data.get("order"):
        return text
    voted = {v[0]: v for v in data["votes"]}
    ready = (state.get("report") or {}).get("ready") or {}
    left = [f"{c} ({sum(p['influence'] for p in table.as_list(ready.get(c)))})"
            for c in data["order"] if c not in voted and c not in data.get("cant", ())
            and c not in data.get("barred", ())
            and "nekro" not in state["factions"].get(c, "").lower()]
    cast = [f"{c} {n} for {o}" if o else f"{c} none" for c, o, n in voted.values()]
    return (text + f"{state.get('speaker')} is the speaker and decides a tie. Votes so far: "
            f"{', '.join(cast) or 'none'}. Still to vote, in this order, with the influence of "
            f"their ready planets: {', '.join(left) or 'nobody'}. " + riders_text(data))


def open_vote(state):
    """What goes on in the agenda phase, for everything else that the bots do meanwhile: the
    number of the agenda, its data, and a text for the LLM. None if there is no vote."""
    given = state.get("vote")
    fields = entry(given["name"]) if given else None
    if not fields:
        return None
    data = json.loads(given.get("data") or "null") or {}
    if data.get("guid") != given["guid"]:
        data = {}   # it is still that of the agenda before
    return {"number": given["number"], "data": data, "traded": given.get("traded") or {},
            "text": describe(state, fields, given["number"], data)}


class Agenda:
    def __init__(self, state, seat_of, choose, clockwise, may_talk=False):
        self.state, self.seat_of, self.choose, given = state, seat_of, choose, state["agenda"]
        self.report, self.card = state.get("report") or {}, given
        self.players, self.speaker = state["players"], state.get("speaker")
        self.fields = entry(given["name"])
        self.data = json.loads(given.get("data") or "null") or {}
        self.reply = given.get("reply") or {}
        self.lines, self.steps, self.minds, self.ask, self.over = [], [], [], None, False
        self.pacts = []   # the promises about votes that are kept or broken now
        self.clockwise, self.may_talk = clockwise, may_talk
        self.propose, self.pause = None, False   # a deal to offer, and time for a Sabotage
        for name in ("votes", "asked", "used", "cant", "mute", "riders", "barred"):
            self.data.setdefault(name, [])
        self.link()

    def say(self, text, color=None, event=False):
        self.lines.append({"text": text, "color": color, "event": event})

    def bot(self, color):
        return color in self.state["bots"]

    def seat(self, color):
        return self.seat_of(self.state, color)

    def planets_vote(self):
        """Whether the influence of planets counts as votes."""
        return self.seat(self.players[0]).rule("can exhaust planets for votes")

    def link(self):
        """Lets deals.py see the vote as it is now."""
        self.state = {**self.state, "vote": {
            "number": self.card["number"], "data": self.data, "text": "",
            "traded": (self.state.get("vote") or {}).get("traded") or {}}}

    def is_bad(self):
        return cards.key(self.fields[0]) in BAD

    def may_vote(self, color):
        return color not in self.data["barred"] and color not in self.data["cant"] \
            and "nekro" not in self.state["factions"].get(color, "").lower()

    def cast(self, color):
        """The vote of a player, [color, outcome, votes], or None."""
        return next((v for v in self.data["votes"] if v[0] == color), None)

    def data_traded(self):
        """The pairs that have traded goods or cards during this agenda."""
        return set(self.state["vote"]["traded"])

    def brief(self):
        return describe(self.state, self.fields, self.card["number"], self.data)

    # ---- the action cards that bots play (see lobby.py)
    def discard_step(self):
        return {"guid": self.card["guid"], "bot": self.speaker, "do": "put", "to": "discard",
                "text": f"Put {self.fields[0]} on the agenda discard pile."}

    def play(self, color, play, remark):
        """Announces a card. If people are at the table, it waits for a Sabotage first."""
        name = play["card"]
        what = play["action"].split(": ", 1)[1]
        self.say(f"plays {name}: {spoken(what, color)}.", color, True)
        if remark:
            self.say(remark, color, True)
        self.data["used"].append([color, name])
        self.data["pending"] = {"by": color, "card": name, "steps": play["steps"],
                                "then": play["then"]}
        if play.get("is_note"):
            self.settle_card()
            return
        self.steps.append({"do": "giveback", "bot": color, "name": name, "deck": "Actions",
                           "text": f"Discard {name} from {color}'s hand."})
        if table.as_list(self.state.get("people")):
            self.pause = {"by": color, "name": name}
        else:
            self.settle_card()

    def settle_card(self):
        """The last card takes effect now, if nobody has cancelled it."""
        card, cancelled = self.data.pop("pending", None), self.reply.get("text") == "sabotage"
        if cancelled:
            self.reply = {}
        if not card:
            return
        if cancelled:
            self.say(f"{card['card']} of {card['by']} is cancelled by Sabotage.", event=True)
            return
        then, by = card["then"], card["by"]
        self.steps += [{**s, "bot": s.get("bot") or by} for s in card["steps"]]
        for color in then.get("cant", ()):
            for promise in self.owes_vote(color):
                self.pacts.append({"id": promise["id"],
                                   "status": "broken" if color == by else "void"})
        self.data["cant"] += then.get("cant", [])
        self.data["mute"] += then.get("mute", [])
        if then.get("rider"):
            self.data["riders"].append(then["rider"])
        if then.get("last"):
            self.data["order"].remove(by)
            self.data["order"].append(by)
        if then.get("votes"):
            self.cast(by)[2] += then["votes"][1]
            self.say(f"The votes now: {self.so_far()}.")
        if then.get("winner"):
            self.data["winner"] = then["winner"]
        if then.get("veto"):
            self.over = "veto"
        if then.get("plot"):
            self.data["riders"] = []
            self.say(f"{self.fields[0]} is discarded without any effect.", event=True)
            self.steps.append(self.discard_step())
            self.data["stage"] = "close"

    def owes_vote(self, color):
        """The promises of a player about the vote on this agenda."""
        return [p for p in promises.active(self.state)
                if p["by"] == color and promises.about_now(self.state, p)]

    # ---- what people can vote for
    def outcomes(self):
        elect = self.fields[2]
        if elect == "-":
            return ["For", "Against"]
        if elect == "player":
            return list(self.players)
        if elect == "strategy card":
            return list(STRATEGY)
        if elect == "law":
            return [n for n in table.as_list(self.report.get("laws"))
                    if cards.key(n) != cards.key(self.fields[0])]
        if elect == "scored secret":
            hidden = {cards.key(n) for b in self.state["bots"].values() for n in b["hand"] or []}
            found = [n for p in table.as_list(self.report.get("players"))
                     for n in table.as_list(p.get("objectives"))
                     if goals.entry(n, "secret_objectives") and cards.key(n) not in hidden]
            return list(dict.fromkeys(found))
        if "planet" in elect:
            homes = {str(t) for t in (self.report.get("homes") or {}).values()}
            where = {p["name"]: t for t, s in table.systems_of(self.report).items()
                     for p in table.as_list(s.get("planets"))}
            return [p["name"] for ps in (self.report.get("planets") or {}).values()
                    for p in table.as_list(ps) if elect == "planet"
                    or p["name"] != actions.MECATOL and str(where.get(p["name"])) not in homes]
        return []

    def owner(self, planet):
        return next((c for c, ps in (self.report.get("planets") or {}).items()
                     for p in table.as_list(ps) if p["name"] == planet), None)

    # ---- the order and the votes
    def start(self):
        order = self.clockwise(self.speaker, self.players, self.state["seats"])
        order = order[1:] + order[:1]
        first = [c for c in order if "argent" in self.state["factions"].get(c, "").lower()]
        self.data.update(order=first + [c for c in order if c not in first],
                         outcomes=self.outcomes())
        kind = {"-": "For or Against"}.get(self.fields[2], f"elect a {self.fields[2]}")
        self.say(f"Agenda {self.card['number']} of 2: {self.fields[0]} ({self.fields[1]}, {kind}). "
                 f"{plain(self.fields[3])}", event=True)

    def tally(self):
        count = Counter()
        for _, outcome, votes in self.data["votes"]:
            if outcome:
                count[outcome] += votes
        return count

    def so_far(self):
        count = self.tally()
        return ", ".join(f"{o} {n}" for o, n in count.most_common()) or "none"

    def ballots(self, color):
        """What a bot can vote. The first one is the backup."""
        seat, name, tally = self.seat(color), cards.key(self.fields[0]), self.tally()
        extra, why = 0, []
        if "argent" in seat.faction.lower():
            extra += len(self.players)
            why.append(f"{len(self.players)} from Zeal")
        if seat.has("Predictive Intelligence"):
            extra += 3
            why.append("3 from Predictive Intelligence")
        each = int("xxcha" in seat.faction.lower()
                   and (seat.player.get("leaders") or {}).get("commander") == "unlocked")
        ready = {n: {**p, "influence": p["influence"] + each} for n, p in seat.ready.items()}
        if not self.planets_vote():
            ready, extra, why = {}, 1, ["everyone has 1 vote"]
        planets = {n: p for n, p in ready.items() if p["influence"]}
        total = sum(p["influence"] for p in planets.values())
        wanted = self.data["outcomes"]
        if self.fields[2] == "player":
            wanted = [color, *(c for c in wanted if c != color)]
            if self.is_bad():
                wanted = wanted[1:] + wanted[:1]
        elif len(wanted) > 12:   # planets: the ones that matter most
            size = {p["name"]: p["resources"] + p["influence"] for ps in
                    self.report["planets"].values() for p in table.as_list(ps)}
            wanted = sorted(wanted, key=lambda n: -size.get(n, 0) - 5 * tally[n])[:12]
        result = []
        for outcome in wanted:
            lead = max((n for o, n in tally.items() if o != outcome), default=0)
            pact = 4 * self.pact(seat, outcome)
            need = lead + 1 - tally[outcome] - extra - pact
            sizes = {total} | ({need} if 0 < need < total else set()) \
                | ({(total + 1) // 2} if total > 3 else set()) | ({0} if extra else set())
            seen = set()
            for size in sorted(sizes, reverse=True):
                chosen = () if not size else tuple(sorted(planets)) if size >= total \
                    else actions.cheapest(planets, size) or ()
                votes = sum(planets[n]["influence"] for n in chosen) + extra
                votes += pact if votes else 0
                if not votes or votes in seen:
                    continue
                seen.add(votes)
                notes = [f"exhausting {', '.join(chosen)}"] * bool(chosen) + why \
                    + ["4 from Blood Pact"] * bool(pact)
                whose = f" ({self.owner(outcome)}'s planet)" if self.owner(outcome) else ""
                result.append({**actions.option(
                    f"vote {outcome}{whose} with {votes} vote{'s'[:votes - 1]}"
                    + (f" ({', '.join(notes)})" if notes else ""),
                    [actions.turn_planets(chosen, True)]), "outcome": outcome, "votes": votes})
        abstain = {**actions.option("abstain"), "outcome": None, "votes": 0}
        good = self.fields[2] == "player" and not self.is_bad()
        result = [*result, abstain] if good else [abstain, *result]
        for promise, wanted in self.promised(color):
            for play in result if len(result) > 1 else ():
                if play["outcome"] != wanted:
                    play["breaks"] = (f"your promise to {promise['to']}, who wants {wanted}. "
                                      "Everyone sees that, and it costs you their trust")
        return sorted(result, key=lambda play: "breaks" in play)   # the backup keeps promises

    def promised(self, color):
        """The promises about this vote, each with the outcome that they ask for."""
        found = [(p, promises.vote_wanted(self.state, p, self.data["votes"], self.data["outcomes"]))
                 for p in self.owes_vote(color)]
        return [(p, wanted) for p, wanted in found if wanted]

    def pact(self, seat, outcome):
        """Blood Pact: 4 votes more for what the Empyrean have voted for."""
        return self.planets_vote() and any(
            cards.key(c["name"]) == cards.key("Blood Pact")
            and [o for v, o, _ in self.data["votes"]
                 if v == deals.owner_of(self.state, c["name"])] == [outcome]
            for c in deals.open_cards(self.state, seat.bot))

    def vote(self, color, outcome, votes):
        able = outcome or any(p["influence"] for p in self.seat(color).ready.values())
        for promise, wanted in self.promised(color):
            status = "kept" if outcome == wanted else "broken" if able else "void"
            self.pacts.append({"id": promise["id"], "status": status})
        self.data["votes"].append([color, outcome, votes])
        self.say(f"votes {outcome} with {votes} vote{'s'[:votes - 1]}." if outcome
                 else "abstains.", color, True)

    def bot_choice(self, color, plays, now):
        seen = self.state["bots"][color].get("peek")
        if seen:   # from Insider Information
            now += f" Only you know that the next agenda is {'|'.join(entry(seen) or [seen])}. "
        chosen, remark, changes, _ = self.choose(self.state, [], color, plays, now)
        if changes is not None:
            self.minds.append({"bot": color, "memory": changes})
        return chosen, remark

    def read(self, text):
        """The outcome that a person typed, or None."""
        said = cards.key(text)
        known = {cards.key(o): o for o in self.data["outcomes"]}
        if self.fields[2] == "player":
            known.update({cards.key(w): c for c, f in self.state["factions"].items()
                          for w in f.split() if len(w) > 3 and c in self.players})
        if said in known:
            return known[said]
        close = {o for k, o in known.items() if said and k.startswith(said)}
        return close.pop() if len(close) == 1 else None

    def ask_vote(self, color):
        names = self.data["outcomes"]
        example = (names[0] if len(names) < 9 else "Lodor").lower()
        choices = f" You can vote for {', '.join(names)}." if 2 < len(names) <= 10 else ""
        self.ask = {"to": color, "outcomes": names,
                    "text": f"It's your vote on {self.fields[0]}. Exhaust your "
                    f"planets and type for example !vote {example} 5, or !abstain.{choices}"}

    def voting(self):
        """The next vote. Returns True when everyone has voted."""
        voted = {v[0] for v in self.data["votes"]}
        for color in self.data["order"]:
            if color in voted:
                continue
            if not self.may_vote(color):
                self.data["votes"].append([color, None, 0])
                self.pacts += [{"id": p["id"], "status": "void"} for p in self.owes_vote(color)]
                self.say("can't vote.", color)
                continue
            if not self.bot(color):
                return self.persons_vote(color)
            later = [c for c in self.data["order"] if c not in voted and c != color]
            now = (f"It is the agenda phase, agenda {self.card['number']} of 2. {self.speaker} is "
                   f"the speaker. The agenda is {'|'.join(self.fields)}. Votes so far: "
                   f"{self.so_far()}. After you vote: {', '.join(later) or 'nobody'}. The speaker "
                   "decides a tie. Your planets get ready again after the second agenda"
                   + (", but planets that you exhaust now can't vote on that one."
                      if self.card["number"] == 1 else ", so unused votes are wasted.")
                   + " Vote for what helps your own points most, or hurts the leader. "
                   + riders_text(self.data))
            if any(p.get("outcome") for p in self.owes_vote(color)):
                now += (" Whoever made a deal for your vote expects real votes, not just one, and "
                        "will remember what you gave.")
            for promise in self.owes_vote(color):
                if promise["to"] in later and not promise.get("outcome"):
                    now += (f" You promised to vote like {promise['to']}, who votes after you. If "
                            "\"what_happened\" shows what they want, vote for that.")
            chosen, remark = self.bot_choice(color, self.ballots(color), now)
            self.vote(color, chosen["outcome"], chosen["votes"])
            if remark:
                self.say(remark, color, True)
            self.steps += [{**s, "bot": color} for s in chosen["steps"]]
            self.data["just"] = color   # a Distinguished Councilor comes right after the vote
            return False
        return True

    def persons_vote(self, color):
        text, self.reply = self.reply.get("text"), {}
        if text is None:
            self.ask_vote(color)
            return False
        found = re.match(r"(.*?)\s*(\d+)?$", text.strip())
        outcome, votes = self.read(found[1]), int(found[2] or 0)
        if text == "abstain" or outcome and not votes and found[2]:
            self.vote(color, None, 0)
        elif outcome and votes:
            self.vote(color, outcome, votes)
        else:
            self.say("I didn't understand that vote.")
            self.ask_vote(color)
        return False

    def winner(self):
        """The outcome with the most votes. The speaker decides a tie."""
        tally = self.tally()
        most = max(tally.values(), default=0)
        tied = [o for o in self.data["outcomes"] if tally[o] == most]
        if len(tied) == 1:
            return tied[0]
        if self.bot(self.speaker):
            plays = [actions.option(f"decide for {o}") for o in tied[:20]]
            now = (f"The vote on the agenda {'|'.join(self.fields)} is tied, and you are the "
                   "speaker, so you decide.")
            chosen, _ = self.bot_choice(self.speaker, plays, now)
            outcome = tied[plays.index(chosen)]
        else:
            outcome = self.read(re.sub(r"\s*\d+$", "", self.reply.get("text") or ""))
            if outcome not in tied:
                some = ", ".join(tied[:10])
                self.ask = {"to": self.speaker, "tie": True, "outcomes": tied,
                            "text": f"It's a tie between {some}. You are the "
                            f"speaker, so type for example !vote {tied[0].lower()}."}
                return None
        self.say(f"decides the tie for {outcome}.", self.speaker, True)
        return outcome

    # ---- the result
    def resolve(self, outcome):
        name, kind, elect, effect = self.fields
        self.say(f"{name}: {outcome} wins. {plain(part(effect, outcome))}", event=True)
        stays = kind == "law" and outcome != "Against" and elect != "scored secret"
        place = {"guid": self.card["guid"], "bot": outcome if elect == "player" else self.speaker}
        if stays and elect == "player":
            self.steps.append({**place, "do": "put", "to": "area",
                               "text": f"Put {name} in {outcome}'s area."})
        elif stays or elect == "scored secret":
            self.steps.append({**place, "do": "law", "text": f"Put {name} on the laws mat."})
        else:
            self.steps.append({**place, "do": "put", "to": "discard",
                               "text": f"Put {name} on the agenda discard pile."})
        done, rest = Effects(self).of(outcome)
        for color, steps in done.items():
            if self.bot(color):
                self.steps += [{**s, "bot": color} for s in steps if s]
        people = [c for c in done if not self.bot(c) and done[c]]
        if rest or people:
            who = ", ".join(people) if people and not rest else "everyone"
            self.steps.append({"do": "person", "bot": who, "text": "Carry out what the agenda "
                               f"{name} says: {plain(part(effect, outcome))}", "why":
                               "this part is about pieces or choices of people" if not rest else
                               "I don't know how to do this one"})
        if cards.key(name) == cards.key("Public Execution"):
            self.data["barred"] = [outcome]
        if cards.key(name) == cards.key("Checks and Balances") and outcome == "Against":
            self.data["few"] = True
        lost = {v[0] for v in self.data["votes"] if v[1] and v[1] != outcome}
        for color in lost & set(self.state["bots"]):
            for card in table.as_list((self.state.get("loose") or {}).get("area")):
                if card["color"] == color and cards.key(card["name"]) == cards.key(
                        "Predictive Intelligence"):
                    self.steps.append({**components.exhaust(card), "bot": color})

    def close(self):
        """The agenda is over. After the second one, planets get ready again."""
        if self.card["number"] >= 2 and self.data.get("few"):
            self.say("Each player readies only 3 planets. People do this themselves.")
            for color in self.state["bots"]:
                planets = self.seat(color).planets
                best = sorted((n for n in planets if n not in self.seat(color).ready), key=lambda n:
                              -planets[n]["resources"] - planets[n]["influence"])[:3]
                if best:
                    self.steps.append({**actions.turn_planets(best, False), "bot": color})
        elif self.card["number"] >= 2:
            self.steps.append({"do": "readyall", "bot": self.speaker, "text":
                               "Click Ready Planets on the Agenda Phase Mat."})

    def run(self):
        """One step further."""
        first = False
        if not self.fields or self.fields[2] == "hidden":
            self.say(f"I can't lead the vote on {self.card['name']}. Please do this one "
                     "yourselves"
                     + (", and type !agenda for the next one." if self.card["number"] == 1 else
                        ". Then click Ready Planets on the Agenda Phase Mat."))
            self.over = True
        else:
            if self.data.get("guid") != self.card["guid"]:
                # Public Execution and Checks and Balances also matter for the second agenda.
                self.data = {"guid": self.card["guid"], "stage": "start", "votes": [], "asked": [],
                             "used": [], "cant": [], "mute": [], "riders": [], "outcomes": [],
                             "barred": self.data["barred"], "few": self.data.get("few") or False,
                             "began": self.data.get("began") or False}
                self.link()
            self.settle_card()
            while not self.over and not self.pause:
                before = self.data.get("stage") or "vote"
                if self.stage(before) or self.data.get("stage", "vote") == before:
                    break
            first = self.data["stage"] == "when" and not self.data.get("shown") \
                if self.data.get("stage") else False
            if first:
                self.data["shown"] = True
        return {"agenda": {"data": json.dumps(self.data), "lines": self.lines, "steps": self.steps,
                           "minds": self.minds, "pacts": self.pacts, "ask": self.ask, "first": first,
                           "over": self.over, "pause": self.pause, "propose": self.propose,
                           "outcomes": self.data.get("outcomes") or []}}

    def stage(self, name):
        """One stage of an agenda. True if something happened, so that the rest comes in the next
        step. Otherwise self.data["stage"] is the next one."""
        data, following = self.data, {
            "when": "after", "after": "bargain", "bargain": "vote", "bribe": "count",
            "outcome": "resolve"}
        if name == "start":
            if self.card["number"] == 1 and not data["began"] and lobby.play_cards(self, "start"):
                return True
            data["began"], data["stage"] = True, "when"
            self.start()
            if not data["outcomes"]:
                self.say("There is nothing to elect, so it is discarded. Type !agenda to reveal "
                         "another one.")
                self.steps.append(self.discard_step())
                self.over = "again"
            return True
        if name in ("when", "after", "bribe", "outcome"):
            if name == "bribe" and not self.planets_vote():
                data["stage"] = "count"   # nobody has extra votes
                return False
            if lobby.play_cards(self, name):
                return True
        elif name == "bargain":
            if lobby.bargain(self):
                return True
        elif name == "vote":
            if data.get("just") and self.planets_vote() \
                    and lobby.play_cards(self, "vote"):
                return True
            data["just"] = None
            data["stage"] = "bribe" if self.voting() else "vote"
            return data["stage"] == "vote"
        elif name == "count":
            data["winner"] = self.winner()
            data["stage"] = "outcome" if data["winner"] else "count"
            return not data["winner"]
        elif name == "resolve":
            self.resolve(data["winner"])
            data["stage"] = "rewards"
            return bool(data["riders"])   # they need to see the table as it is afterwards
        elif name == "rewards":
            if lobby.pay_rider(self) and data["riders"]:
                return True
            data["stage"] = "close"
            return False
        elif name == "close":
            self.close()
            self.over = True
            return True
        data["stage"] = following[name]
        return False


class Effects:
    """What an agenda does to each player: {color: steps}, and True if something is left that
    people have to do. Lasting laws need nothing at once."""

    def __init__(self, agenda):
        self.a = agenda
        self.seats = {c: agenda.seat(c) for c in agenda.players}

    def of(self, outcome):
        name = re.sub(r"[^a-z]+", "_", self.a.fields[0].lower()).strip("_")
        effect = getattr(self, name, None)
        if effect:
            found = table.attempt(f"the agenda {name}", effect, outcome)
            return found if found else ({}, True)
        law = self.a.fields[1] == "law" and outcome != "Against"
        nothing = part(self.a.fields[3], outcome).startswith("nothing")
        return {}, not (law or nothing)

    def each(self, work, but=False):
        return {c: work(seat) for c, seat in self.seats.items()}, but

    def voted(self, outcome):
        return [c for c, o, _ in self.a.data["votes"] if o == outcome]

    def discard_all(self, colors, count=None):
        result = {}
        for c in colors:
            hand = [n for n in self.seats[c].hand if actions.text_of(n, "action_cards")]
            hand = random.sample(hand, min(count, len(hand))) if count else hand
            mine = [{"do": "giveback", "name": n, "deck": "Actions",
                     "text": f"Discard an action card from {c}'s hand."} for n in hand]
            # Nobody knows the hands of people, so they are only reminded.
            result[c] = mine if self.a.bot(c) else [{"do": "remind"}]
        return result, False

    def lose_tokens(self, seat, count, pools=("tactics", "strategy", "fleet")):
        left, steps = dict(seat.pools), []
        for _ in range(count):
            pool = next((p for p in pools if left.get(p)), None)
            if pool:
                left[pool] -= 1
                steps.append({"do": "spend", "pool": pool, "text": f"Take 1 command token from "
                              f"{seat.bot}'s {pool} pool."})
        return steps

    def goods(self, seat, count):
        """Pays or gains until the player has this many trade goods."""
        change = count - seat.goods
        if change < 0:
            return [{"do": "pay", "count": -change,
                     "text": f"Take {-change} trade goods from {seat.bot}."}]
        return [actions.add_goods(seat.bot, change)]

    def points(self, colors, count):
        words = "up" if count > 0 else "down"
        return {c: [{**actions.points_step(self.seats[c], count), "text":
                     f"Move {c}'s token on the score track {abs(count)} {words}."}]
                for c in colors}, False

    def units(self, seat, kind, where="planet"):
        """Every place where this player has units of a kind: (system, planet, how many)."""
        for system in seat.map:
            regions = [(None, system["regions"][0])] if where == "space" \
                else seat.planets_in(system)
            for planet, region in regions:
                n = region["units"].get(seat.bot, {}).get(kind) or 0
                if n:
                    yield system, planet, n

    # ---- one function for each agenda that the script can carry out
    def mutiny(self, outcome):
        return self.points(self.voted("For"), 1 if outcome == "For" else -1)

    def seed_of_an_empire(self, outcome):
        score = {c: s.player.get("score") or 0 for c, s in self.seats.items()}
        best = (max if outcome == "For" else min)(score.values())
        return self.points([c for c in score if score[c] == best], 1)

    def political_censure(self, outcome):
        return self.points([outcome], 1)

    def archived_secret(self, outcome):
        return {outcome: [actions.draw_secret(self.seats[outcome])]}, False

    def minister_of_antiques(self, outcome):
        return {outcome: [{"do": "relic", "text": f"Draw 1 relic for {outcome}."}]}, False

    def public_execution(self, outcome):
        result, _ = self.discard_all([outcome])
        if self.a.speaker == outcome:
            order = self.a.clockwise(outcome, self.a.players, self.a.state["seats"])
            result.setdefault(order[1], []).append({
                "do": "speaker", "to": order[1], "text": f"Give the speaker token to {order[1]}."})
        return result, False

    def economic_equality(self, outcome):
        return self.each(lambda s: self.goods(s, 5 if outcome == "For" else 0))

    def unconventional_measures(self, outcome):
        voters = self.voted("For")
        if outcome == "For":
            return {c: [actions.draw_actions(self.seats[c], 2)] for c in voters}, False
        return self.discard_all(voters)

    def conventions_of_war(self, outcome):
        return self.discard_all(self.voted("Against")) if outcome == "Against" else ({}, False)

    def executive_sanctions(self, outcome):
        if outcome == "Against":
            return self.discard_all(self.seats, 1)
        # A bot discards down to 3 at once. Those with Crafty keep all their cards.
        most = conditions.RULES["action cards in hand"].changes[0].value
        return {c: [{"do": "limit", "deck": "Actions", "keep": most, "text":
                     f"Discard action cards of {c} until it has {most}."}]
                for c, s in self.seats.items() if self.a.bot(c)
                and s.rule("action cards in hand") < conditions.NO_LIMIT
                and len([n for n in s.hand if actions.text_of(n, "action_cards")]) > most}, False

    def fleet_regulations(self, outcome):
        if outcome == "Against":
            return self.each(lambda s: [actions.add_tokens(s.bot, (0, 1, 0))])
        return self.each(lambda s: self.lose_tokens(s, max(0, (s.pools.get("fleet") or 0) - 4),
                                                    ("fleet",)))

    def clandestine_operations(self, outcome):
        return self.each(lambda s: self.lose_tokens(s, 2) if outcome == "For"
                         else self.lose_tokens(s, 1, ("fleet",)))

    def wormhole_research(self, outcome):
        if outcome == "For":
            return {}, True
        return {c: self.lose_tokens(self.seats[c], 1) for c in self.voted("Against")}, False

    def articles_of_war(self, outcome):
        return {c: [actions.add_goods(c, 3)] for c in self.voted("For")
                if outcome == "Against"}, False

    def armed_forces_standardization(self, outcome):
        pools, steps = self.seats[outcome].pools, []
        want = dict(zip(actions.POOLS, (3, 3, 2)))
        for pool, n in want.items():
            steps += [{"do": "spend", "pool": pool, "text": f"Take 1 command token from "
                       f"{outcome}'s {pool} pool."}] * max(0, (pools.get(pool) or 0) - n)
        more = tuple(max(0, n - (pools.get(pool) or 0)) for pool, n in want.items())
        return {outcome: steps + [actions.add_tokens(outcome, more)] * any(more)}, False

    def swords_to_plowshares(self, outcome):
        def work(seat):
            if outcome == "Against":
                return [actions.place(seat, s, {"inf": 1}, p["name"]) for s in seat.map
                        for p, _ in seat.planets_in(s) if p["name"] in seat.planets]
            lost = [(s, p, (n + 1) // 2) for s, p, n in self.units(seat, "inf")]
            return [*(components.strike(seat.bot, s, {"Infantry": n}, p["name"])
                      for s, p, n in lost), actions.add_goods(seat.bot, sum(x[2] for x in lost))]
        return self.each(work)

    def homeland_defense_act(self, outcome):
        def work(seat):
            found = next(self.units(seat, "PDS"), None)
            return [components.strike(seat.bot, found[0], {"PDS": 1}, found[1]["name"])] \
                if found else []
        return self.each(work) if outcome == "Against" else ({}, False)

    def shared_research(self, outcome):
        homes = self.a.report.get("homes") or {}
        return self.each(lambda s: [components.token_to(s.bot, system) for system in s.map
                                    if system["tile"] == str(homes.get(s.bot))
                                    and s.bot not in system["regions"][0]["commanders"]]) \
            if outcome == "Against" else ({}, False)

    def wormhole_reconstruction(self, outcome):
        def work(seat):
            position = goals.Position(seat)
            return [components.token_to(seat.bot, s) for s in seat.map
                    if position.ships(s) and position.wormholes(s)
                    and seat.bot not in s["regions"][0]["commanders"]]
        return self.each(work) if outcome == "Against" else ({}, False)

    def arms_reduction(self, outcome):
        if outcome == "Against":
            return {}, True

        def work(seat):
            steps = []
            for kind, keep in (("DN", 2), ("CR", 4)):
                found = list(self.units(seat, kind, "space"))
                over = sum(n for _, _, n in found) - keep
                for system, _, n in found:
                    if over > 0:
                        steps.append(components.strike(
                            seat.bot, system, {combat.NAME_OF[kind]: min(n, over)}))
                        over -= n
            return steps
        return self.each(work)

    def compensated_disarmament(self, outcome):
        owner = self.a.owner(outcome)
        seat = self.seats.get(owner)
        if not seat:
            return {}, True
        for system in seat.map:
            for planet, region in seat.planets_in(system):
                if planet["name"] == outcome:
                    units = region["units"].get(owner, {})
                    gone = {"Infantry": units.get("inf") or 0, "Mech": units.get("mech") or 0}
                    gone = {k: n for k, n in gone.items() if n}
                    return {owner: [components.strike(owner, system, gone, outcome),
                                    actions.add_goods(owner, sum(gone.values()))]
                            if gone else []}, False
        return {}, True

    def rearmament_agreement(self, outcome):
        homes = self.a.report.get("homes") or {}

        def work(seat):
            if outcome == "Against":
                return [x for s, p, n in self.units(seat, "mech") for x in (
                    actions.place(seat, s, {"inf": n}, p["name"]),
                    components.strike(seat.bot, s, {"Mech": n}, p["name"]))]
            for s in seat.map if seat.left("mech") else ():
                for p, _ in seat.planets_in(s):
                    if s["tile"] == str(homes.get(seat.bot)) and p["name"] in seat.planets:
                        return [actions.place(seat, s, {"mech": 1}, p["name"])]
            return []
        return self.each(work)


def run(state, seat_of, choose, clockwise, may_talk=False):
    return Agenda(state, seat_of, choose, clockwise, may_talk).run()
