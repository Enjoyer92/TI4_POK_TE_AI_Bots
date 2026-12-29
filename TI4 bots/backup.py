"""What a bot does when the LLM doesn't answer: the most useful legal move by simple rules.

It isn't as good as a real decision, but better than passing. It reads what the other modules
have added to each option, and changes nothing. Change the numbers freely.
"""
import cards
import goals
import plans
import table

# About as many points as the resources and influence of a planet, so that moves can be compared.
CARD_VALUE = {"Technology": 7, "Leadership": 6, "Trade": 6, "Imperial": 4, "Warfare": 4,
              "Politics": 4, "Construction": 5, "Diplomacy": 2}
OBJECTIVE = 4       # for each victory point that a move brings closer
TOKEN = 1.5         # what a command token is worth
GOOD_ENOUGH = 1     # a move has to be worth more than passing
FOLLOW = ("Technology", "Trade", "Politics", "Imperial")   # secondary abilities that rarely hurt


def value(seat, play):
    """How much a legal move seems to be worth."""
    steps = [s for s in play["steps"] if s]
    does = {s["do"] for s in steps}
    if play.get("offer"):
        return -99     # nobody should trade without thinking
    if play.get("pass"):
        return GOOD_ENOUGH
    if play["action"].startswith("component action"):
        return -5      # these need judgement, or are gone for good
    found = table.attempt("the effect of a move on objectives", goals.changes, seat, steps)
    result = OBJECTIVE * found[0] if found else 0
    if play.get("name"):
        result += CARD_VALUE.get(play["name"], 0)
        if play["name"] == "Diplomacy" and len(seat.exhausted) > 1:
            result += 3
    if "activate" in does:
        result -= TOKEN
    for step in steps:
        if step["do"] == "claim":
            for name in step["names"]:
                planet = next((p for system in table.systems_of(seat.report).values()
                               for p in table.as_list(system.get("planets"))
                               if p["name"] == name), {})
                result += 2 + (planet.get("resources") or 0) + (planet.get("influence") or 0)
        elif step["do"] == "points":
            result += 10 * step["count"]
        elif step["do"] == "pay":
            result -= .5 * step["count"]
        elif step["do"] == "build":
            result += sum(PIECE.get(kind, 0) * n for kind, n in step["units"].items())
    if "fight" in does or play.get("real"):
        result += min(8, max(-8, play.get("value", 0)))
    risk = play.get("risk") or ""
    result -= 6 * ("gets weaker" in risk) + 1.5 * ("could then attack you" in risk)
    result += 2 * ("gets safer" in risk)
    result -= 2 * bool(play.get("leaves")) + 3 * bool(play.get("spends")) + 8 * bool(play.get("breaks"))
    return result


# What a new unit is worth here. Less than its price, because the resources could do other things.
PIECE = {"Infantry": .6, "Fighter": .4, "Mech": 1.6, "Destroyer": .8, "Cruiser": 1.6, "Carrier": 2.4,
         "Dreadnought": 3, "Flagship": 4, "War Sun": 7, "Space Dock": 4, "PDS": 2}


def best(seat, plays):
    """The backup choice on the bot's turn. A step of its plan comes first."""
    good = [p for p in plays if p.get("plan") and not p.get("breaks") and not p.get("spends")]
    if good:
        return plans.best(plays)
    rated = [(value(seat, p), -i) for i, p in enumerate(plays)]
    return plays[-max(rated)[1]]


def answer(seat, plays):
    """The backup choice for everything else. The first option is the usual one, which for a
    secondary ability means not to use it."""
    if len(plays) > 1 and plays[0]["action"] == "don't use it" and seat.state.get("follow") \
            and seat.state["follow"]["name"] in FOLLOW:
        paid = any(s and s["do"] == "spend" for s in plays[1]["steps"])
        if not paid or (seat.pools.get("strategy") or 0) > 1:
            return next((p for p in plays[1:] if not p.get("spends") and not p.get("breaks")),
                        plays[0])
    return plays[0]
