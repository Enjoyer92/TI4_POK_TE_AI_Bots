"""Agents and commanders of the bots that help at a moment of their own, without an LLM call.

The LLM chooses agents that say ACTION as component actions (see components.py), and the agents and
commanders that work in fights are in tricks.py. The mod's MultiRoller itself counts commanders that
change dice. after(seat, steps) adds what the rest bring when a bot has chosen what to do.
"""
import actions
import cards
import table

T_RO, GARV = "T'ro", "Garv and Gunn"


def ready(seat, name):
    """The leader's card, if it lies face up in the bot's area."""
    return next((c for c in table.as_list(seat.report.get("open")) if c["color"] == seat.bot
                 and not c.get("down") and cards.key(c["name"]) == cards.key(name)), None)


def tell(seat, text):
    return {"do": "announce", "text": f"{seat.bot} {text}"}


def use(seat, card, text):
    return [tell(seat, f"uses its agent {card['name']}: {text}."),
            {"do": "turn", "guid": card["guid"], "down": True, "text": f"Exhaust {card['name']}."}]


def after(seat, steps, turn=False):
    """What to do in addition to these steps. "turn" is true for the bot's own action. The real
    steps of an action that waits for space cannons don't show landings, so nothing is added."""
    result, does = [], [s["do"] for s in steps]
    spent = sum(s["do"] == "spend" and s.get("pool", "strategy") == "strategy" for s in steps)
    if spent and ready(seat, "Magmus"):
        result += [tell(seat, f"gains {spent} trade good{'s'[:spent - 1]} from its commander Magmus."),
                   actions.add_goods(seat.bot, spent)]
    if not turn:
        return result
    if "activate" in does and "build" in does and ready(seat, "Tungstantus"):
        result += [tell(seat, "gains 1 trade good from its commander Tungstantus."),
                   actions.add_goods(seat.bot, 1)]
    agent, (have, room) = ready(seat, "Carth of Golden Sands"), seat.commodities()
    if agent and room >= 2 and not any(s["do"] == "goods" for s in steps):
        result += [*use(seat, agent, "it gains 2 commodities"), actions.add_goods(seat.bot, 2, True)]
    taken = [name for s in steps if s["do"] == "claim" for name in s["names"]]
    planet = max(taken, key=lambda n: sum(facts(seat, n)[1].get(k) or 0 for k in (
        "resources", "influence")), default=None)
    if not planet or "fight" in does:
        return result
    tile, known = facts(seat, planet)
    system = next(s for s in seat.map if s["tile"] == tile)
    agent = ready(seat, T_RO)
    if agent and seat.left("inf") >= 2:
        result += [*use(seat, agent, f"it places 2 infantry on {planet}"),
                   actions.place(seat, system, {"inf": 2}, planet)]
    agent, kinds = ready(seat, GARV), table.as_list(known.get("trait")) if isinstance(
        known.get("trait"), (list, dict)) else [known.get("trait")]
    if agent and kinds[0]:
        result += [*use(seat, agent, f"it explores {planet} once more"), {
            "do": "explore", "planet": planet, "trait": kinds[0], "tile": tile, "text":
            f"Explore {planet}: draw a card of the {kinds[0]} exploration deck, and do what it says."}]
    return result


def facts(seat, name):
    """(tile, what the mod says about the planet)."""
    return next((tile, p) for tile, s in table.systems_of(seat.report).items()
                for p in table.as_list(s.get("planets")) if p["name"] == name)
