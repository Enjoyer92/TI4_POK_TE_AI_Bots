"""What could happen after a move: who could strike back, whether the home system is left open,
which rival it slows down, and who could win this round.

Everything here comes from what lies openly on the table, and no LLM is needed for it. The chances
come from simulated fights (see combat.py) in which a rival sends the strongest fleet that can get
there. They say what a rival could do, not what it will do. Ships that a rival builds first, action
cards and the other rivals' plans aren't in them.
"""
import copy
from collections import Counter

import actions
import combat
import goals
import table

SHOWN = .25        # smaller chances aren't worth a line
CHANGED = .15      # how much the danger at home has to change to be mentioned
TIMES = 100        # simulated fights for each chance


class Danger:
    """The rivals of one bot, and what each of them could attack now."""

    def __init__(self, state, seat):
        self.state, self.seat, self.known = state, seat, {}
        passed = (state.get("turns") or {}).get("passed") or {}
        self.rivals = {}
        for color in seat.others:
            rival = actions.Seat(state, color)
            # Whoever has passed or has no command token left can't attack any more.
            if rival.player and rival.pools.get("tactics") and not passed.get(color):
                self.rivals[color] = rival
        self.movers = {color: self.reached(rival) for color, rival in self.rivals.items()}
        self.home = str((seat.report.get("homes") or {}).get(seat.bot))
        self.home_now = self.at(seat, self.home)

    @staticmethod
    def reached(rival):
        """tile -> the ships that can get there, as combat.attack_groups wants them."""
        found = {}
        for start, units in actions.starts(rival):
            for kind in goals.BIG_SHIPS:
                for tile in actions.reach(rival, start, kind) if units[kind] else ():
                    found.setdefault(tile, []).append((start, units, kind))
        return found

    def at(self, seat, tile):
        """The worst attack on this system: (chance, color, planet or None), or None if nobody
        can attack it. "seat" is the bot, now or after a move."""
        system = next((s for s in seat.map if s["tile"] == str(tile)), None)
        if not system:
            return None
        key = (str(tile), repr([sorted(r["units"].get(seat.bot, {}).items())
                                for r in system["regions"]]),
               tuple(sorted(p["name"] for p, _ in seat.planets_in(system)
                            if p["name"] in seat.planets)))
        if key not in self.known:
            found = [f for color in self.rivals if (f := self.attack(seat, system, color))]
            self.known[key] = max(found, key=lambda f: f[0], default=None)
        return self.known[key]

    def attack(self, seat, system, color):
        rival, movers = self.rivals[color], self.movers[color].get(system["tile"])
        if not movers or color in system["regions"][0]["commanders"]:
            return None
        guards = []
        for planet, region in seat.planets_in(system):
            if planet["name"] in seat.planets:
                guards.append((planet["name"], self.named(region["units"].get(seat.bot, {}))))
        space = self.named(system["regions"][0]["units"].get(seat.bot, {}))
        landed = {k: n for k, n in space.items() if k not in combat.SHIPS}
        if landed and guards:   # the mod's setup drops ground forces in space
            weakest = min(guards, key=lambda g: sum(g[1].values()))
            if not weakest[1]:
                weakest[1].update(landed)
        fleet = {k: n for k, n in space.items() if k in combat.SHIPS}
        if not fleet and not guards:
            return None
        stats = combat.stats_of(seat.report, color)
        groups = combat.attack_groups(rival, system, movers, stats, bool(guards), actions)
        if not groups:
            return None
        total = Counter()
        for _, units in groups[-1]:
            total.update({combat.NAME_OF[k]: n for k, n in units.items() if n})
        # The planet with the fewest guards is the easiest one to lose.
        planet = min(guards, key=lambda g: sum(g[1].values())) if guards else None
        if planet and not combat.may_bombard(rival, next(
                p for p, _ in seat.planets_in(system) if p["name"] == planet[0])):
            stats = combat.without_bombardment(stats)
        cannons = [(units, combat.stats_of(seat.report, owner)) for owner, units
                   in self.cannons(rival, system).items()]
        won, taken, _, _ = combat.simulate(
            total, stats, fleet, combat.stats_of(seat.report, seat.bot), cannons,
            [planet[1]] if planet else (), int("nebula" in combat.anomalies(seat, system)), TIMES)
        if not planet:
            return won, color, None
        return taken, color, planet[0]

    def cannons(self, rival, system):
        key = "cannons", rival.bot, system["tile"]
        if key not in self.known:
            self.known[key] = {c: u for c, u in combat.cannons_at(rival, system, rival.bot).items()
                               if c == self.seat.bot}
        return self.known[key]

    @staticmethod
    def named(units):
        return Counter({combat.NAME_OF[k]: n for k, n in units.items() if k in combat.NAME_OF})

    # ---- one move
    def risk(self, play):
        """What the others could do after this move, in one line, or an empty text."""
        steps = [s for s in play["steps"] if s]
        if not any(s["do"] in ("move", "build", "remove") for s in steps):
            return ""
        after, texts = goals.after(self.seat, steps), []
        target = next((str(s["to"]) for s in steps if s["do"] == "move"), None)
        if target and any(s["do"] == "fight" for s in steps):
            back = sorted(c for c, found in self.movers.items() if target in found
                          and c not in self.owners(target))
            if back:   # nobody knows yet what is left after the fight
                texts.append(f"{' and '.join(back)} could attack what is left of you there")
        elif target and target != self.home:
            texts += self.text(self.at(after, target), "there")
        home = self.at(after, self.home)
        now, then = (found[0] if found else 0 for found in (self.home_now, home))
        if abs(then - now) >= CHANGED and max(now, then) >= SHOWN:
            whom = (home or self.home_now)[1]
            texts.append(f"your home system gets {'weaker' if then > now else 'safer'}: {whom}'s "
                         f"chance to take a planet there goes from {shown(now)} to {shown(then)}")
        return "; ".join(texts)

    @staticmethod
    def text(found, where):
        if not found or found[0] < SHOWN:
            return []
        chance, color, planet = found
        return [f"{color} could then attack you {where}, with {shown(chance)} to "
                + (f"take {planet}" if planet else "win")]

    def owners(self, tile):
        system = next((s for s in self.seat.map if s["tile"] == tile), None)
        return {c for r in system["regions"] for c in r["units"]} if system else set()

    def slows(self, play):
        """Which rivals lose something that they need by this move."""
        steps = [s for s in play["steps"] if s]
        target = next((str(s["to"]) for s in steps if s["do"] == "move"), None)
        system = next((s for s in self.seat.map if s["tile"] == target), None)
        if not system or not any(s["do"] == "fight" for s in steps):
            return ""
        names, texts = {p["name"] for p, _ in self.seat.planets_in(system)}, []
        for color in self.seat.others:
            rival = actions.Seat(self.state, color)
            lost = names & set(rival.planets)
            if not lost or not rival.player:
                continue
            less = copy.copy(rival)
            less.planets = {n: p for n, p in rival.planets.items() if n not in lost}
            less.ready = {n: p for n, p in rival.ready.items() if n not in lost}
            found = []
            if goals.holds_home(rival) and goals.holds_home(less) is False:
                found.append("can't score public objectives without its home planets")
            before, then = goals.Position(rival), goals.Position(less)
            for name in goals.public_goals(rival):
                old, new = goals.progress(rival, name, before), goals.progress(less, name, then)
                # Far from the goal, one planet less hardly matters.
                if old and new and 2 * old[0] >= old[1] and new[0] < min(old[0], old[1]):
                    found.append(f"{goals.entry(name, 'public_objectives')[0]} {old[0]} to {new[0]} "
                                 f"of {old[1]}" + ", no longer met" * (old[0] >= old[1]))
            if found:
                texts.append(f"{color}: {', '.join(found)}")
        return "If you take all planets there: " + "; ".join(texts) if texts else ""


def shown(chance):
    """Rounded, because it is only an estimate."""
    return f"{round(chance * 10) * 10}%"


def annotate(state, bot, plays):
    """Add "risk" and "slows" to the legal moves. Only the LLM sees them."""
    danger = Danger(state, actions.Seat(state, bot))
    result = []
    for play in plays:
        extra = {name: text for name in ("risk", "slows") if (text := table.attempt(
            "the consequences of a move", getattr(danger, name), play))}
        result.append({**play, **extra})
    return result


def overview(state, bot):
    """The danger as it is now, for the LLM that plans the round."""
    seat = actions.Seat(state, bot)
    danger, lines = Danger(state, seat), []
    for system in seat.map:
        found = danger.at(seat, system["tile"])
        if found and found[0] >= SHOWN:
            where = "your home system" if system["tile"] == danger.home else f"tile {system['tile']}"
            lines.append(f"{found[1]} could attack {where}, with {shown(found[0])} to "
                         + (f"take {found[2]}" if found[2] else "win"))
    return lines


def home_risk(state, bot):
    """(chance, color, planet) of the worst attack on the bot's home system now, or None."""
    return Danger(state, actions.Seat(state, bot)).home_now


def could_win(state):
    """Who could reach the last victory point this round: {color: how}. It counts the public
    objectives that they meet now, one secret objective if they hold one, and Imperial."""
    result = {}
    for color in state["players"]:
        seat = actions.Seat(state, color)
        if not seat.player:
            continue
        need = (seat.report.get("scoreboard") or 10) - (seat.player.get("score") or 0)
        points = sorted((int(goals.entry(n, "public_objectives")[2])
                         for n in goals.public_goals(seat) if goals.meets(seat, n)), reverse=True) \
            if goals.holds_home(seat) is not False else []
        parts = [(points[0], f"{points[0]} VP for a public objective that is met")] if points else []
        held = table.count_hand(seat.hand)["Secret Objectives"] if color in state["bots"] \
            else (seat.player.get("handSummary") or {}).get("Secret Objectives") or 0
        if held:
            parts.append((1, "1 VP for a secret objective, if it is met"))
        if any(c["name"] == "Imperial" and c["where"] == color and not c.get("used")
               for c in state["cards"]):
            if points[1:]:
                parts.append((points[1], f"{points[1]} VP for a second public objective with "
                              "Imperial"))
            if goals.MECATOL in seat.planets:
                parts.append((1, "1 VP for Mecatol Rex with Imperial"))
        if 0 < need <= sum(n for n, _ in parts):
            result[color] = f"needs {need} VP and could get " + ", ".join(t for _, t in parts)
    return result
