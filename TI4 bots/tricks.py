"""The action cards, agents and abilities that bots use in a fight. combat.Fight is built on Tricks.

There is no LLM call for this: simple rules look at the odds and at what is at stake. Change the
numbers freely. If a person takes part in the game, a card waits a few seconds for a Sabotage, so
what it does is written down in "data" as an effect, and apply() makes it happen later.
"""
import cards
import combat   # which imports this module, so nothing here may use it while loading
import goals
import table

KEEP = {"Morale Boost": (.15, .9), "Fighter Prototype": (.1, .9), "Fire Team": (.1, .9),
        "agent": (0, .97), "Munitions Reserves": (.15, .9)}   # between which chances to win
STAKES = 5         # resources that both sides have in the fight, from which cards are worth it
SAVED = 1.5        # what canceling hits has to save, in resources
LOST = .15         # below this chance to win, a bot leaves with Skilled Retreat
BATTLESTATION = "Experimental Battlestation"
AGENTS = {"spaceCombat": "Viscount Unlenn", "groundCombat": "Evelyn Delouis"}


def boosted(stats, modifiers, units):
    """The values of units with these modifiers. They have the names that the mod's MultiRoller
    knows, so this is only for estimates, and for when its dice don't show up."""
    stats = dict(stats)

    def add(kind, name, **changes):
        values = (stats.get(kind) or {}).get(name)
        if isinstance(values, dict) and values.get("hit"):
            stats[kind] = {**stats[kind], name: {
                **values, **{k: (values.get(k) or 0) + n for k, n in changes.items()}}}
    for modifier in modifiers:
        for kind in list(stats):
            if modifier == "Morale Boost":
                add(kind, "spaceCombat", hit=-1)
                add(kind, "groundCombat", hit=-1)
            elif modifier == "Fighter Prototype" and kind == "Fighter":
                add(kind, "spaceCombat", hit=-2)
            elif modifier == "Bunker":
                add(kind, "bombardment", hit=4)
        for name, agent in AGENTS.items():
            able = [k for k, n in units.items() if n and ((stats.get(k) or {}).get(name) or {}
                                                          ).get("hit")]
            if modifier == agent and able:
                add(min(able, key=lambda k: stats[k][name]["hit"]), name, extraDice=1)
    return stats


class Tricks:
    """What combat.Fight can do with cards. It has the units, the stages and the dice."""

    # ---- cards
    def holds(self, color, title):
        """The name of this card in the bot's hand, or None."""
        if not self.bot(color):
            return None
        used = [n for c, n in self.data.get("used", ()) if c == color]
        hand = list((self.state["bots"][color] or {}).get("hand") or ())
        for name in used:   # it can take a moment until a card has left the hand
            if name in hand:
                hand.remove(name)
        if self.seat_of(self.state, color).rule("can play action cards") is False:
            return None
        return next((n for n in hand if cards.key(n) == cards.key(title)), None)

    def ready(self, color, name):
        """A leader of the bot that lies face up in its area, or None."""
        return next((c for c in table.as_list(self.report.get("open")) if self.bot(color)
                     and c["color"] == color and not c.get("down")
                     and c["guid"] not in self.data.get("spent", ())
                     and cards.key(c["name"]) == cards.key(name)), None)

    def throw_away(self, color, name):
        self.data.setdefault("used", []).append([color, name])
        self.steps.append({"do": "giveback", "bot": color, "name": name, "deck": "Actions",
                           "text": f"Discard {name} from {color}'s hand."})

    def play(self, color, title, what, **effect):
        """Plays a card if the bot has it. Returns whether it did."""
        name = self.holds(color, title)
        if not name or self.pause:
            return False
        self.say(f"plays {title}: {what}.", color, True)
        self.throw_away(color, name)
        effect = {**effect, "by": color, "card": title}
        if any(p in self.state["players"] and not self.bot(p)
               for p in table.as_list(self.state.get("people"))):
            self.data["card"] = effect
            self.pause = {"by": color, "name": title}
            return True
        for other in self.sides():
            if other != color and effect.get("worth", 0) >= 4 and self.holds(other, "Sabotage"):
                self.say(f"plays Sabotage, so {title} has no effect.", other, True)
                self.throw_away(other, self.holds(other, "Sabotage"))
                return True
        self.apply(effect)
        return True

    def sides(self):
        """Everyone with units in this system."""
        return list(dict.fromkeys(c for place in (self.space, *self.planets.values())
                                  for c, units in place.items() if c and units))

    def settle_card(self):
        """The last card takes effect, unless a person has canceled it."""
        card = self.data.pop("card", None)
        if card and self.state["fight"].get("reply") == "sabotage":
            self.say(f"{card['card']} of {card['by']} is canceled by Sabotage.", event=True)
        elif card:
            self.apply(card)

    def apply(self, effect):
        does, color = effect["does"], effect["by"]
        if does == "boost":
            self.data.setdefault("boost", {}).setdefault(color, []).append(effect["card"])
        elif does == "cancel":
            hit = self.data["hits"][effect["roll"]]
            hit["made"] = max(0, hit["made"] - effect["count"])
        elif does == "reroll":
            self.reroll(self.data["hits"][effect["roll"]])
        elif does == "destroy":
            gone = [u for u in self.space.get(effect["target"], []) if u.guid == effect["guid"]][:1]
            if gone:
                self.space[effect["target"]].remove(gone[0])
                self.remove(effect["target"], gone)
        elif does == "hits":
            self.strike(effect["target"], effect["count"])
        elif does == "away":
            self.leave({"color": color, "to": effect["to"]})
        elif does == "repair":
            hurt = [u for u in self.space.get(color, []) if u.hurt]
            for unit in hurt:
                unit.hurt = False
            self.steps.append({"do": "repair", "bot": color, "guids": [u.guid for u in hurt],
                               "text": f"Turn the damaged ships of {color} in tile {self.tile} "
                                       "over: they are repaired."})
        elif does == "stay":
            self.data["retreat"], self.data["stays"] = None, effect["target"]
        elif does in ("disable", "bunker", "flare"):
            self.data[does] = True

    # ---- when they are worth it
    def chance(self, color, other, planet=None):
        """The chance to win this fight from here, in space or on a planet."""
        if planet:
            return combat.ground_chance(combat.count(self.troops(planet, color)), self.stats(color),
                                        combat.count(self.troops(planet, other)), self.stats(other))
        won = 0
        for _ in range(60):
            mine, theirs = ([combat.Piece(u.kind, u.hurt) for u in self.space[c]]
                            for c in (color, other))
            combat.space_battle(mine, self.stats(color), theirs, self.stats(other), barrage=False)
            won += bool(combat.ships(mine))
        return won / 60

    def cost(self, units):
        return sum(combat.COST.get(u.kind, 0) for u in units)

    def before_round(self, name, planet=None):
        """What bots do at the start of a round of combat. Returns True if the fight goes on
        only later."""
        sides = [self.attacker, self.guards(planet) if planet else self.defender()]
        for color, other in (sides, sides[::-1]):
            if not self.bot(color) or not self.once(f"{name} {planet} {self.data['round']} {color}"):
                continue
            mine, theirs = (self.troops(planet, c) if planet else self.space[c]
                            for c in (color, other))
            chance = self.chance(color, other, planet)
            stakes = self.cost(mine) + self.cost(theirs) + (self.worth(planet) if planet else 0)

            def good(what):
                low, high = KEEP[what]
                return low <= chance <= high
            if name == "spaceCombat" and chance < LOST and self.cost(mine) >= 4 \
                    and self.holds(color, "Skilled Retreat"):
                to = self.retreat(color, other, skilled=True)
                if to and self.play(color, "Skilled Retreat", f"its ships go to tile {to['tile']}",
                                    does="away", to=to["tile"], worth=self.cost(mine)):
                    return True
            hurt = [u for u in mine if u.hurt] if not planet else []
            if (len(hurt) > 1 or hurt and chance < .7) and self.play(
                    color, "Emergency Repairs", "all its damaged ships are repaired", does="repair",
                    worth=4 * len(hurt)):
                return True
            agent = self.ready(color, AGENTS[name])
            if agent and good("agent"):
                self.say(f"uses its agent {AGENTS[name]}: one unit rolls 1 more die.", color, True)
                self.steps.append({"do": "turn", "bot": color, "guid": agent["guid"], "down": True,
                                   "text": f"Exhaust {AGENTS[name]}."})
                self.data.setdefault("spent", []).append(agent["guid"])
                self.data.setdefault("boost", {}).setdefault(color, []).append(AGENTS[name])
            seat = self.seat_of(self.state, color)
            if not planet and cards.key("Munitions Reserves") in seat.abilities and seat.goods >= 2 \
                    and good("Munitions Reserves") and stakes >= 2 * STAKES:
                self.say("spends 2 trade goods for its Munitions Reserves: it rolls every miss of "
                         "this round again.", color, True)
                self.steps.append({"do": "pay", "bot": color, "count": 2,
                                   "text": f"Take 2 trade goods from {color}."})
                self.data.setdefault("again", []).append(color)
            if stakes < STAKES:
                continue
            fighters = sum(u.kind == "Fighter" for u in mine)
            if not planet and self.data["round"] == 1 and fighters > 2 \
                    and good("Fighter Prototype") and self.play(
                        color, "Fighter Prototype", "+2 for its fighters in this round",
                        does="boost"):
                return self.pause is not None
            if len(mine) > 2 and good("Morale Boost") and self.play(
                    color, "Morale Boost", "+1 for all its units in this round", does="boost"):
                return self.pause is not None
        return False

    def modifiers(self, color, name):
        found = list((self.data.get("boost") or {}).get(color, ()))
        if name == "bombardment" and self.data.get("bunker"):
            found.append("Bunker")
        return found

    def reroll(self, hit):
        """Rolls the misses again."""
        made = sum(combat.REAL_DICE.randint(1, 10) >= need for need in hit.pop("misses", []))
        hit["made"] += made
        self.say(f"rolls its misses again: {made} more hit{'s'[:made != 1]}.", hit["color"])

    def answer_hits(self):
        """Bots roll again or cancel hits, before the losses. Returns True if a card waits."""
        for i, hit in enumerate(self.data["hits"]):
            if hit.get("seen"):
                continue
            hit["seen"], color, target = True, hit["color"], hit["vs"]
            if hit["kind"] == "spaceCombat" and color in (self.data.get("again") or ()) \
                    and hit.get("misses"):
                self.reroll(hit)
            likely = sum((11 - need) / 10 for need in hit.get("misses", ()))
            if hit["kind"] == "groundCombat" and likely >= .8 and self.play(
                    color, "Fire Team", "it rolls its misses again", does="reroll", roll=i):
                if self.pause:
                    hit["seen"] = False   # the other side can still cancel hits after this
                    return True
            if not self.bot(target) or not hit["made"]:
                continue
            title, most = {"spaceCannon": ("Maneuvering Jets", 1), "spaceCombat": (
                "Shields Holding", 2)}.get(hit["kind"], (None, 0))
            if title and self.holds(target, title):
                units, only = self.struck(hit)

                def lost(n):
                    copies = [combat.Piece(u.kind, u.hurt, u.guid, u.token) for u in units]
                    gone, hurt = combat.lose(copies, n, self.stats(target), only)
                    return self.cost(gone) + .8 * len(hurt)
                count = min(most, hit["made"])
                saved = lost(hit["made"]) - lost(hit["made"] - count)
                if saved >= SAVED and self.play(
                        target, title, f"{count} hit{'s'[:count - 1]} canceled", does="cancel",
                        roll=i, count=count, worth=saved) and self.pause:
                    return True
        return False

    def after_sustain(self, target, hurt, by):
        """Ships have just sustained damage from hits of "by", so cards can answer that."""
        hurt = [u for u in hurt if u.kind in combat.SHIPS]
        if not hurt or by not in self.sides():
            return
        if self.data["stage"] == "space" and self.fleet(by):
            self.play(target, "Reflective Shielding", f"2 hits on the ships of {by}", does="hits",
                      target=by, count=2, worth=4)
        immune = any(cards.key(n) in self.seat_of(self.state, target).techs for n in (
            "Dreadnought II", "Super-Dreadnought II", "Exotrireme II")) \
            if target in self.state["players"] else False
        able = [u for u in hurt if not (u.kind == "Dreadnought" and immune)]
        best = max(able, key=lambda u: combat.COST.get(u.kind, 0), default=None)
        if best and combat.COST.get(best.kind, 0) >= 4:
            self.play(by, "Direct Hit", f"it destroys the damaged {best.kind.lower()} of {target}",
                      does="destroy", target=target, guid=best.guid, worth=combat.COST[best.kind])

    def intercept(self, color, other):
        """Whether the other side's bot stops an announced retreat."""
        return self.chance(other, color) > .6 and self.cost(self.space[color]) >= 6 and self.play(
            other, "Intercept", f"{color} can't retreat in this round", does="stay", target=color,
            worth=4)

    def battlestation(self):
        """Bots with a space dock near ships that have just moved in."""
        near = goals.Position(self.seat).near(self.system)
        for color in self.state["bots"]:
            if color == self.attacker or self.cost(self.fleet(self.attacker)) < STAKES \
                    or not self.holds(color, BATTLESTATION):
                continue
            if any(r["units"].get(color, {}).get("SD") for s in self.seat.map
                   if s["tile"] == self.tile or s["tile"] in near for r in s["regions"]):
                self.say(f"plays {BATTLESTATION}: a space dock fires at the ships of "
                         f"{self.attacker}.", color, True)
                self.throw_away(color, self.holds(color, BATTLESTATION))
                return color
        return None

    def lands_troops(self, planet):
        """A bot's commander Claire Gibson adds 1 infantry when its planet is attacked."""
        color = self.guards(planet)
        if color and self.ready(color, "Claire Gibson") and self.holder(planet) == color:
            self.say(f"places 1 infantry on {planet} with its commander Claire Gibson.", color, True)
            self.steps.append({"do": "build", "bot": color, "tile": self.tile, "planet": planet,
                               "units": {"Infantry": 1},
                               "text": f"Place 1 infantry of {color} on {planet}."})
            return True
        return False

