"""The Thunder's Edge expedition: at the end of its turn, a bot may pay for one of the six parts
that nobody has claimed yet. Its first part gives it its breakthrough.

options(state, bot) lists the ways to do that, in the same form as in actions.py. The script asks
for it once everything else in the turn is done, also the fights and secondary abilities.
"""
import itertools
import re

import actions
import cards
import components
import fracture
import table


def payments(seat):
    """The ways to pay: (part, words, words that keep a secret, steps)."""
    paid = actions.pay(seat, 5)
    if paid:
        yield "resources", f"5 resources ({actions.payment_text(paid)})", None, paid
    paid = components.spend_influence(seat, 5)
    if paid:
        yield "influence", f"5 influence ({actions.payment_text(paid)})", None, paid
    if seat.goods >= 3:
        yield "goods", "3 trade goods", None, [
            {"do": "pay", "count": 3, "text": f"Take 3 trade goods from {seat.bot}."}]
    for name in sorted((n for n, p in seat.ready.items() if p["tech"]), key=lambda n: (
            seat.ready[n]["resources"] + seat.ready[n]["influence"]))[:2]:
        yield "specialty", f"the technology specialty of {name}", None, [actions.turn_planets([name], True)]
    names = [n for n in seat.hand if actions.text_of(n, "action_cards")]
    for pair in dict.fromkeys(itertools.combinations(names, 2)):
        yield "actions", f"the action cards {' and '.join(pair)}", None, [
            {"do": "giveback", "name": n, "deck": "Actions",
             "text": f"Discard {n} from {seat.bot}'s hand."} for n in pair]
    for name in dict.fromkeys(n for n in seat.hand if actions.text_of(n, "secret_objectives")):
        yield "secret", f"the secret objective {name}", "1 unscored secret objective", [
            {"do": "giveback", "name": name, "deck": "Secret Objectives",
             "text": f"Return 1 secret objective from {seat.bot}'s hand to the deck, without "
                     "showing it."}]


def places(seat):
    """The best systems for the planet: near the bot's own units and far from others."""
    board, found = components.Board(seat), []
    for system in seat.map:
        known = table.systems_of(seat.report).get(system["tile"], {})
        if system["hyperlane"] or system["tile"] in table.FRACTURE or not known \
                or table.as_list(known.get("planets")) or table.as_list(known.get("wormholes")) \
                or "supernova" in str(known.get("anomalies")).lower():
            continue

        def mine(s):
            return any(r["units"].get(seat.bot) for r in s["regions"])

        def strange(s):
            return any(set(r["units"]) - {seat.bot} for r in s["regions"])
        near = board.near(system)
        worth = 3 * mine(system) - 3 * strange(system) + sum(map(mine, near)) \
            - sum(map(strange, near))
        found.append((-worth, len(found), system["tile"]))
    return [tile for *_, tile in sorted(found)[:3]]


def completion(seat, parts):
    """What the last part brings: [(words, what people have to do)], one for each place."""
    counts = {}
    for color in parts.values():
        counts[color] = counts.get(color, 0) + 1
    # The bot breaks a tie, for itself if it can.
    winner = max(counts, key=lambda c: (counts[c], c == seat.bot))
    result = []
    for tile in places(seat):
        result.append((
            f"; this completes the expedition: Thunder's Edge goes in tile {tile}, with "
            f"{counts[winner]} infantry of {winner}",
            [f"The expedition is complete. Take the owner tokens off the Thunder's Edge token, "
             f"turn it to its planet side and put it in tile {tile}. Put {counts[winner]} infantry of "
             f"{winner} on it, and give {winner} its planet card and legendary card."]))
    return result or [("; this completes the expedition", [
        f"The expedition is complete. {seat.bot} places Thunder's Edge in a system without a "
        f"planet, supernova or wormhole, with {counts[winner]} infantry of {winner} on it."])]


def gain(seat):
    """What the first part brings: (steps, what people have to do)."""
    todo = []
    line = next((x for x in cards.FACTIONS.get(cards.key(seat.faction), [])
                 if x.startswith("breakthrough|")), "||")
    _, name, text = line.split("|", 2)
    linked = re.match(r"synergy ([RGBY]{2})", text)
    text = re.sub(r"^(no )?synergy( [RGBY]{2})?\. ", "", text)
    if re.match(r"On gain\b(?!ing)|Gain |Place ", text) \
            or text.startswith("Brings ") and seat.report.get("fracture"):
        todo.append(actions.Choice(f"Do what the breakthrough {name} says, which {seat.bot} has just "
                                   f"gained: {text}"))
    return fracture.gained(seat, name, linked[1] if linked else "", text), todo


def options(state, bot):
    """Empty if the bot can't or needn't join. Without its breakthrough it always may. With it,
    it is only asked when the planet is close, which saves LLM calls."""
    seat = actions.Seat(state, bot)
    parts = table.expedition(seat.report)
    if parts is None or len(parts) >= len(table.PARTS):
        return []
    has = bool(seat.breakthrough)
    if has and len(table.PARTS) - len(parts) > 2:
        return []
    first, todo = ([], []) if has else gain(seat)
    result = []
    for part, words, public, paid in payments(seat):
        if part in parts:
            continue
        last = len(parts) == len(table.PARTS) - 1
        for more, finish in completion(seat, {**parts, part: bot}) if last else [("", [])]:
            token = {"do": "expedition", "part": part, "text": f"Put an owner token of {bot} on "
                     f"the part \"{table.PARTS[part]}\" of the Thunder's Edge expedition."}
            chosen = actions.option(f"join the expedition with {words}{more}",
                                    [*paid, token, *first], [*todo, *finish])
            chosen["secret"] = part == "secret"
            chosen["chat"] = f"joins the expedition with {public or words}{more}"
            if public:
                chosen["hidden"] = chosen["chat"]
            result.append(chosen)
    secrets = sum(bool(actions.text_of(n, "secret_objectives")) for n in seat.hand)
    if all(o.pop("secret") for o in result) and secrets < 2:
        return []   # no bot gives up its only secret objective, so don't ask on every turn
    return actions.scoring(seat, [actions.option("don't join the expedition now"), *result]) \
        if result else []
