"""What players promise each other: to stay out of a system, not to attack, to vote alike, or
to work together against someone.

A promise is part of a deal (see deals.py): {"kind": "stay", "tile": "35", "left": 1},
{"kind": "peace", "left": 2}, {"kind": "vote", "outcome": "For"} or {"kind": "against",
"color": "Green", "left": 1}. "left" is the number of rounds that it lasts, this one
included. The script in the game keeps the list, in state["pacts"], with who promised it
("by"), to whom ("to") and its "status": active, kept, broken or void. The rules let everyone
break such a promise, so nothing here forbids a move. It only has consequences."""
import re

import cards
import table


def everything(state):
    return table.as_list(state.get("pacts"))


def active(state):
    return [p for p in everything(state) if p["status"] == "active"]


def place(report, tile):
    names = [p["name"] for p in table.as_list(table.systems_of(report).get(str(tile), {})
                                              .get("planets"))]
    return f"tile {tile}" + (f" ({', '.join(names)})" if names else "")


def describe(state, promise, until=True):
    """For example "to stay out of tile 35 (Bereg) until the end of this round"."""
    kind = promise["kind"]
    if kind == "vote":
        which = "second" if promise.get("next") else "this" if state.get("vote") else "next"
        which = which if which == "this" else f"the {which}"
        if promise.get("outcome"):
            simple = promise["outcome"] in ("For", "Against")
            return f"to vote {'' if simple else 'for '}{promise['outcome']} on {which} agenda"
        return f"to vote the same way on {which} agenda"
    text = {"stay": f"to stay out of {place(state.get('report') or {}, promise.get('tile'))}",
            "peace": "of peace",
            "against": f"to work together against {promise.get('color')}"}[kind]
    if not until:
        return text
    # In the agenda phase, promises already count for the round after it.
    later = promise.get("left", 1) > 1 or state.get("next_round")
    return f"{text} until the end of {'next' if later else 'this'} round"


def said(state, promise):
    """The same as something that a player gives in a deal."""
    return f"a promise {describe(state, promise)}"


# ---- what people type

def read(text, state, here=None):
    """The promise in one part of a !trade, a text that says what is unclear, or None if it is
    no promise. "here" is the system that they talk about now."""
    text = text.strip().lower()
    left = 2 if "next round" in text and not state.get("next_round") else 1
    text = re.sub(r"\s*\b(until|till|for|during)?\s*(the end of\s*)?(this|next|the) round\b", "",
                  text).strip()
    text = re.sub(r"^(a |the |my |your |i |you )*(promise )?(to |of |will |'ll )?", "", text)
    if re.match(r"(peace|truce|(no|don't|dont|not|never) attack)", text):
        return {"kind": "peace", "left": left}
    found = re.match(r"vote\b:?\s*(.*)$", text)
    if found:
        outcome = re.sub(r"\s*\b(on |at )?(the |this )?((next|second) )?(agenda|vote)$", "",
                         found[1]).strip()
        later = {"next": True} if re.search(r"\b(next|second) (agenda|vote)$", found[1]) else {}
        if outcome in ("", "with me", "with you", "alike", "the same", "the same way"):
            # Outside the agenda phase, the next agenda is simply the first one.
            return {"kind": "vote", "outcome": None, **(later if state.get("vote") else {})}
        if later:
            return "Nobody knows the next agenda yet, so promise \"vote with me next agenda\"."
        return {"kind": "vote", "outcome": outcome.removeprefix("for ").strip().title()}
    found = re.match(r"(?:(?:work )?together )?(?:against|stop|slow(?: down)?)\s+(\w+)", text)
    if found:
        color = next((c for c in state["players"] if c.lower() == found[1]), None)
        return {"kind": "against", "color": color, "left": left} if color else \
            f"I don't know the player \"{found[1]}\"."
    found = re.match(r"(?:stay(?:ing)?|keep) (?:out|away)(?: (?:of|from))?|leav(?:e|ing)(?: me| you)?"
                     r"(?: alone)?|avoid|don'?t go to|drop|cancel", text)
    if not found:
        return None
    where = text[found.end():].strip()
    if where in ("", "it", "here", "there", "this", "that", "this system", "that system", "alone",
                 "this move", "the move"):
        if here:
            return {"kind": "stay", "tile": str(here), "left": left}
        return "Which system? Name one of its planets, or its tile number."
    systems = table.systems_of(state.get("report") or {})
    number = re.fullmatch(r"(?:tile |system )?(\d+)", where)
    if number and number[1] in systems:
        return {"kind": "stay", "tile": number[1], "left": left}
    known = {cards.key(p["name"]): tile for tile, system in systems.items()
             for p in table.as_list(system.get("planets"))}
    key = cards.key(where)
    tiles = {known[key]} if key in known else {t for k, t in known.items()
                                               if len(key) > 2 and k.startswith(key)}
    if len(tiles) != 1:
        return f"I don't know the system \"{where}\". Name one of its planets."
    return {"kind": "stay", "tile": tiles.pop(), "left": left}


# ---- keeping and breaking them

def broken_by(state, color, tile, attacked):
    """The promises that this player breaks by moving ships into a system. "attacked" are the
    players who have units or planets there."""
    return [p for p in active(state) if p["by"] == color and (
        p["kind"] == "stay" and str(p["tile"]) == str(tile)
        or p["kind"] in ("peace", "against") and p["to"] in attacked)]


def about_now(state, promise):
    """Whether this is a promise about the vote that goes on now."""
    number = (state.get("vote") or state.get("agenda") or {}).get("number") or 1
    return promise["kind"] == "vote" and (not promise.get("next") or number > 1)


def vote_wanted(state, promise, votes, outcomes):
    """The outcome that a player promised to vote for, or None if nobody can tell. "votes" are
    [color, outcome, count]."""
    if promise.get("outcome"):
        key = cards.key(promise["outcome"])
        return next((o for o in outcomes if cards.key(o) == key), None)
    return next((outcome for color, outcome, _ in votes if color == promise["to"]), None)


def trust(state, holder, other):
    """From 0 to 1: how much a promise of this player is worth to someone."""
    broken = [p["to"] for p in everything(state) if p["by"] == other and p["status"] == "broken"]
    return 0 if holder in broken else .5 ** len(broken)


def overview(state, bot):
    """What everyone at the table knows about the promises, for the LLM."""
    def line(p):
        by, to = ("you" if c == bot else c for c in (p["by"], p["to"]))
        return f"{by} promised {to} {describe(state, p).replace('of peace', 'peace')}"
    kept = {}
    for p in everything(state):
        if p["status"] == "kept":
            kept[p["by"]] = kept.get(p["by"], 0) + 1
    result = {"in_force": [line(p) for p in active(state)],
              "broken": [f"{p['by']} broke a promise to {p['to']} {describe(state, p, False)}"
                         for p in everything(state) if p["status"] == "broken"],
              "how_many_each_player_kept": kept}
    return {k: v for k, v in result.items() if v} or "none so far"
