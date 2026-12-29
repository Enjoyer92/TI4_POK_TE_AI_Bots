# TI4 RULES (AI-COMPACT) — base + Prophecy of Kings (PoK) + Thunder's Edge (TE)
Sources: Living Rules Reference (LRR) PoK v2.0, TE rulebook, Learn to Play, TI wiki (https://twilight-imperium.fandom.com, CC BY-SA). Newer source already applied where they differ. `§n` = LRR entry. `[W]` = from wiki, not the PDFs. Card/faction texts are NOT here except appendix A.
PRECEDENCE: card text > this file. If both can be followed, follow both. "Cannot" is absolute. If a needed card text is unknown, look it up; never invent it.
VERSION: LRR used is v2.0 (Sept 2020) plus the TE rulebook; a later online LRR, if any, overrides.

ABBREV: P=player; AP=active player; CT=command token; TG=trade good; comm=commodity; VP=victory point; SC=strategy card; AC=action card; PN=promissory note; GF=ground force; SD=space dock; DN=dreadnought; MR=Mecatol Rex; reinf=reinforcements; res/inf=resources/influence; init=initiative; sys=system; adj=adjacent; CW=clockwise; AFB=anti-fighter barrage; "N(xY)"=roll Y dice, each ≥N hits (no xY = 1 die). d10; face "0"=10.

INDEX: 1 Goal/round | 2 Strategy phase | 3 Action phase | 4 Tactical action | 5 Status | 6 Agenda | 7 Strategy cards | 8 Units | 9 Unit abilities | 10 Movement/adjacency/anomalies | 11 Space combat | 12 Invasion | 13 Production | 14 Planets/control/exploration/relics | 15 Tokens/economy/deals | 16 Tech | 17 Objectives/VP | 18 Abilities/timing | 19 Cards/leaders/PN | 20 TE systems | 21 Elimination | 22 Setup | 23 Alliance variant | 24 Rulings | 25 Legality checklist | A Card data

## 1 GOAL / ROUND §40 §98
- First P to 10 VP wins immediately (14 if 14-side track used). Simultaneous: earliest in init order wins; if no SCs held, closest to speaker CW (speaker included).
- If speaker must reveal a public objective and none are unrevealed: game ends; most VP wins, tie → first in init order.
- Round = Strategy → Action → Status → Agenda. Agenda phase is skipped until the custodians token leaves MR; it is included from that same round on.
- "Until end of turn" effects end before the next P's turn.

## 2 STRATEGY PHASE §84
1. From speaker CW, each P takes 1 available SC faceup, gaining any TG on it. 3–4P games: then each P takes a 2nd SC, again from speaker CW.
2. Speaker puts 1 TG on each unchosen SC (none remain at 4P/8P).
- Init order = lowest SC number first (3–4P: your lowest card). Naalu "0" token = init 0. Used in action and status phases. Exhausted SCs still count.

## 3 ACTION PHASE §3
- In init order, repeating, each non-passed P takes one turn = exactly 1 action: STRATEGIC, TACTICAL or COMPONENT; or passes. Cannot act → must pass.
- Cannot pass until your SC (3–4P: both) has been used. After passing: no more turns/actions this phase, but you may still resolve others' SC secondaries. On the turn you pass you may still do transactions and "start of your turn" abilities. If all others passed you may take consecutive turns.
- STRATEGIC §82: resolve your SC's primary (effects top to bottom); then each other P, CW from AP's left, may resolve the secondary; then exhaust the SC. Never use your own SC's secondary.
- COMPONENT §22: use an ability headed "ACTION" (AC, tech, leader, relic, exploration card, PN, faction sheet). Illegal if it cannot be completely resolved. If canceled, it does not use up your action.
- End of your turn: may claim a Thunder's Edge expedition slice (section 20).

## 4 TACTICAL ACTION §89
1. ACTIVATE: place 1 CT from tactic pool in a sys without your own CT (others' CTs don't matter). It is the active sys until the action ends.
2. MOVE: (a) move any number of eligible ships into active sys (0 allowed); (b) Space Cannon Offense.
3. SPACE COMBAT if 2 Ps have ships there; else skip.
4. INVASION: bombard → commit GF → Space Cannon Defense → ground combat → establish control.
5. PRODUCTION: use Production of your units in active sys, even if nothing moved or landed.

## 5 STATUS PHASE §81
1. Score, in init order: each P up to 1 public + 1 secret objective.
2. Speaker reveals next public objective (all stage I before any stage II).
3. Each P draws 1 AC (init order).
4. Each P removes all own CTs from board to reinf.
5. Each P gains 2 CTs, then may freely redistribute all CTs among tactic/fleet/strategy. Re-check fleet limits afterwards.
6. Ready all exhausted cards (incl. planets, tech, agents, SCs).
7. Repair all damaged units.
8. Return SCs. Then Agenda phase if custodians token is gone, else new round.
- Start of status phase: entropic-scar option (section 10).

## 6 AGENDA PHASE §8
- Do twice: speaker reveals top agenda and reads it → vote → resolve. Then ready all planets; new round.
- VOTE: starting left of speaker CW, speaker last. Each P may exhaust any number of planets: votes = sum of their inf (full value each). One outcome only per P per agenda; state it aloud. May abstain; 0 votes = abstaining. TG cannot buy votes. Extra votes from effects must go to the same outcome. A P who "cannot vote" can't cast votes by any means (but can play riders).
- Outcomes: For/Against; Elect Player (self allowed); Elect Planet (must be controlled by a P unless stated; space stations not electable [W]).
- Most votes wins. Tie, or no votes at all: speaker chooses among tied (that choice is not a vote).
- LAW: For/elected → stays in play permanently (common area, or owned by P if card says). Against → resolve, discard. DIRECTIVE: resolve, discard. Discarded law's effect ends, but VP gained from a law is kept unless the card's own text removes it.
- PREDICT: declare a legal outcome after reveal, before any votes; prediction effects resolve after the outcome.
- Transactions: during each agenda, 1 with each other P, neighbor or not.

## 7 STRATEGY CARDS (primary | secondary = other Ps)
Secondary costs 1 CT from strategy pool unless noted.
1 LEADERSHIP: gain 3 CT; then spend any inf, +1 CT per 3 inf | NO CT cost: spend any inf, +1 CT per 3.
2 DIPLOMACY: choose a non-MR sys containing a planet you control; each other P places 1 CT from reinf there (none in reinf → from own sheet, their choice; already has CT there → skip). Then ready up to 2 of your exhausted planets | ready up to 2 of your exhausted planets.
3 POLITICS: in order: give speaker token to any P who isn't speaker (may be you); draw 2 AC; look at top 2 agendas, put each on top or bottom in any order | draw 2 AC.
4 CONSTRUCTION (TE version): place 1 structure on a planet you control OR use Production of 1 of your SDs; then place 1 structure on a planet you control | place 1 structure on a planet you control (CT is spent, not placed on board) [W].
  · Pre-TE version: place 1 PDS or SD; then 1 PDS | place the strategy CT in any sys (if yours is already there it returns to reinf), then 1 PDS or SD on a planet you control in that sys.
5 TRADE: gain 3 TG; replenish comm; choose any number of other Ps, who use the secondary free of CT (they do so in the secondary step) | replenish comm.
6 WARFARE (TE version): perform a tactical action in any sys without placing a CT, even if your CT is there; the sys counts as activated. May redistribute your CTs before and after it. If that tactical action is canceled or your turn is ended, still resolve the rest of the card | use Production of your units in your home sys.
  · Pre-TE version: remove 1 own CT from board and gain it in any pool; then redistribute CTs | Production of 1 SD in home sys.
7 TECHNOLOGY: research 1 tech; may spend 6 res to research 1 more | also spend 4 res: research 1 tech.
8 IMPERIAL: may score 1 public objective whose requirement you meet now; then if you control MR gain 1 VP, else draw 1 secret objective | draw 1 secret objective.

## 8 UNITS §96
Stats cost/combat/move/capacity. Standard units; faction sheets may override. II = after its upgrade tech; prereqs G=green B=blue Y=yellow R=red. (Upgrade rows [W].)
|Unit|I|Special|II|Prereq|Max|
|-|-|-|-|-|-|
|War Sun|not buildable without tech|—|12/3(x3)/2/6; Sustain, Bombard 3(x3), cancels others' Planetary Shield in its sys|YRRR|2|
|Flagship|8/faction-specific|Sustain + faction text|—|—|1|
|Dreadnought|4/5/1/1|Sustain, Bombard 5|4/5/2/1; immune to Direct Hit|BBY|5|
|Carrier|3/9/1/4|—|3/9/2/6|BB|4|
|Cruiser|2/7/2/–|—|2/6/3/1|GYR|8|
|Destroyer|1/9/2/–|AFB 9(x2)|1/8/2/–; AFB 6(x3)|RR|8|
|Fighter|1 (buys 2)/9/–/–|needs transport|1 (buys 2)/8/2/–; moves alone; fighters beyond capacity count against fleet pool|GB|10*|
|Infantry|1 (buys 2)/8|—|1 (buys 2)/7; when destroyed roll 1 die, on 6+ it returns to a home-sys planet you control at start of your next turn|GG|12*|
|Mech|2/6 typical|Sustain; faction text, some Deploy; its card is not a tech|—|—|4|
|PDS|no cost|Planetary Shield, Space Cannon 6|Space Cannon 5, also hits ships in adj sys|RY|6|
|Space Dock|no cost|Production = planet res +2; 3 fighters in sys ignore capacity|Production = planet res +4|YY|3|
- *Fighters/infantry are unlimited via tokens, but every group with tokens needs ≥1 plastic of that type in that space area/on that planet, else replace a token with plastic from reinf or the token unit is destroyed.
- Types: SHIPS (all in space), GROUND FORCES (infantry, mech), STRUCTURES (PDS, SD). Structures sit on planets, max 1 SD + 2 PDS per planet, can't move/be transported (Saar floating SD sits in space). They are placed, not produced.
- If a structure's planet has no GF of its owner and has another P's unit, it is destroyed (exception: coexistence).
- Multiple burst icons on combat = that many dice.
- FLEET LIMIT §37: non-fighter ships you may have in a sys ≤ CTs in your fleet pool; at any excess, choose and remove ships to reinf. Units on planets and units counted by capacity don't count.
- CAPACITY §16: fighters+GF in a sys's space area ≤ total capacity of your ships there; at any excess, you choose and remove. Not enforced during combat; enforced when combat ends. GF on planets are free.
- No plastic left §23: when producing/placing you may take your own unit from any sys without your CT, and must use it at once. Effects can't force this. Dice and TG/comm/control/fighter/infantry tokens are unlimited.
- DESTROYED ≠ REMOVED: removal (fleet/capacity excess, gravity rift, etc.) doesn't trigger "destroyed" effects.
- CAPTURE §17: captured non-fighter ship/mech goes on captor's sheet, unusable by its owner until returned (by transaction, by an ability cost, or when its owner blockades captor's SD). Captured fighter/infantry: unit goes to owner's reinf, captor takes a generic token; those are returned only via ability cost, never by transaction or blockade. While your SD is blockaded you can't capture the blockader's units.

## 9 UNIT ABILITIES
Reroll/modifier effects for "combat rolls" don't affect AFB, Bombardment or Space Cannon rolls. Hits are assigned by the owner of the hit units.
- SUSTAIN DAMAGE §87: just before assigning hits, an undamaged unit eligible for that hit may become damaged to cancel 1 hit (combat or unit-ability hits). Damaged units work normally but can't sustain until repaired. Doesn't stop direct "destroy" effects. Ships can't sustain AFB hits.
- AFB §10: round 1 of space combat only, both sides simultaneously. Hits destroy fighters only; excess lost. May be rolled with no enemy fighters present.
- BOMBARDMENT §15: invasion step 1. AP assigns each bombarding unit to one planet before rolling; hits destroy GF there; excess lost. Illegal vs a planet with Planetary Shield unless a war sun of the bombarder is in the sys. Own GF there are unaffected by L1Z1X Harrow.
- PLANETARY SHIELD §65: blocks Bombardment (and Harrow) on its planet; does not block X-89 Bacterial Weapon. If negated by a war sun, that unit also can't use Magen Defense Grid.
- SPACE CANNON §77. OFFENSE (after Move Ships, even if none moved): AP first then CW, each P may fire units in active sys (PDS II also from adj sys, incl. via wormholes). Non-AP target AP's ships; AP chooses one P with ships there. Target destroys own ships. DEFENSE (after GF committed): non-AP units on an invaded planet fire at GF committed to that planet; adj-sys fire doesn't apply.
- PRODUCTION §68: section 13.
- DEPLOY §30: when its condition is met, place that unit from reinf at no cost; once per timing window.
- BLOCKADE §14: a Production unit in a sys with other Ps' ships and none of yours can't produce ships, can produce GF.

## 10 MOVEMENT / ADJACENCY / ANOMALIES
MOVE SHIPS §58: each ship must end in active sys; path of adj sys; systems entered ≤ move value; can't pass through a sys with another P's ships (fighters block too); can't start in a non-active sys containing your own CT; may pass through sys with your CTs; may leave and re-enter the active sys if move allows. Declare all movers first; arrive simultaneously.
- Movement by other abilities follows only that ability's text (ignores move value and these rules), but ships may still transport within capacity.
TRANSPORT §95: a moving ship may carry fighters+GF ≤ its capacity, picked up from its start sys, sys passed through, or active sys, but never from a non-active sys holding your CT. Cargo stays with the ship, in space; GF land only in the active sys invasion.
ADJACENCY §6: tiles sharing an edge; same-type wormholes (alpha, beta, gamma, delta) anywhere; hyperlane-connected sys; ingress↔egress (TE). A sys isn't adj to itself. A unit/planet is adj to what its sys is adj to; a planet is also adj to its own sys. Hyperlane tiles are not systems: no units, no targeting.
WORMHOLE NEXUS §100: on board edge; inactive side = gamma only; flips to alpha+beta+gamma after a unit is moved/placed there or Mallice is controlled (by ship move: at end of Movement step). Delta = Creuss Gate + Creuss home.
ANOMALIES §9 (may contain planets; a sys can have several, all apply; faction/tech text may override):
- Asteroid field: ships can't move into/through.
- Supernova: ships can't move into/through.
- Nebula: may be entered only as active sys, never moved through; ships starting there have move 1 (then modifiers); defender's ships get +1 to combat rolls.
- Gravity rift: a ship moving out of or through gets +1 move, max once per rift per ship (TE ruling). Roll 1 die as each ship exits: 1–3 → ship and its cargo removed (no die for cargo). Multiple rifts in one sys = one rift.
- Entropic scar (TE): no unit abilities (Sustain, Production, Planetary Shield, Space Cannon, Bombardment, Deploy, AFB) by or against units inside; text abilities still work. Wormholes that would be placed there are discarded. At start of status phase, a P with ships there may spend 1 strategy CT to gain 1 of their own faction techs.
MODIFIERS "apply +/-X" change the attribute or the die result.

## 11 SPACE COMBAT §78
AP = attacker; other = defender. "Before combat" = just before AFB. Only the two combatants are opponents; others can't use/receive "opponent" abilities.
1. AFB (round 1 only). If a side has no ships left, combat ends.
2. ANNOUNCE RETREAT: defender first; if defender announces, attacker can't. Needs an eligible destination.
3. ROLL: 1 die per ship (or per burst icon); result ≥ combat value = 1 hit. Attacker rolls fully first, then defender. Rerolls right after rolling; new result stands; the same ability can't reroll a die twice.
4. ASSIGN HITS: each side may Sustain, then destroys 1 own ship per remaining hit.
5. RETREAT: if announced and enemy ships remain, must retreat: all ships with a move value go to ONE adj sys that has no other P's ships and has ≥1 of your units or a planet you control. Fighters/GF that can't be carried are removed. Place a CT from reinf there (none → from sheet; already there → none). If the enemy has no ships left, combat ends and no retreat happens.
Repeat from 2 while both have ships. Sole side with ships wins; none left = draw. Winner then removes excess over capacity.
- "Start of combat" and "start of round" share a window in round 1; "end of combat"/"end of round" share it in the last round.
- If neither side can possibly win, the attacker must retreat, else attacker's units are destroyed.

## 12 INVASION §49
1. BOMBARD (section 9).
2. COMMIT any GF from the active sys's space area to any planets there. MR with custodians token: first spend 6 inf to take the token (+1 VP), and you must commit ≥1 GF; otherwise can't land. None committed → go to Production.
3. SPACE CANNON DEFENSE; AP orders planets.
4. GROUND COMBAT on each contested planet (AP orders): both roll all GF simultaneously, assign hits (Sustain allowed), repeat until ≤1 side has GF. No retreat. None left = draw.
5. ESTABLISH CONTROL of each planet where your committed GF survive: gain planet card exhausted; others' structures there are destroyed; if previously uncontrolled, explore it. If all units of both sides died, defender keeps control (control token).

## 13 PRODUCTION §67–68
- Pay res ≥ total combined cost; excess is lost. Fighter/infantry: 2 units per cost 1; each counts toward the Production limit; may take 1 but pay full cost.
- Limit = sum of Production values of your units in active sys. Ships go in active sys space. GF go on a planet with a unit that used Production; if the producer is in space: on a planet you control in that sys or in space. Never on a planet you don't control.
- No ships if the sys has other Ps' ships; GF still allowed.
- Production by other effects states its own amount/location; you still pay.
- Produced fleet must respect fleet pool and capacity.

## 14 PLANETS, CONTROL, EXPLORATION, RELICS
- Planet: res (yellow, left), inf (blue, right); maybe trait (cultural/hazardous/industrial), tech specialty, legendary icon, relic icon. Spend by exhausting the card: res OR inf OR specialty, full value once.
- GAIN CONTROL §25: take card (exhausted) from deck/other P; explore only if nobody controlled it. Can't gain what you already control. No units there → keep control with a control token. You lose control when you have no units there and another P does.
- ATTACHMENTS §12 stay with the planet across owners; purged with it.
- LEGENDARY §53: control also gives its ability card (readied if from the deck, else in its current state).
- EXPLORE §35: draw from the deck matching trait (dual trait: choose one); no trait (MR, home planets) → can't. Resolve several one at a time in your order. Attach cards attach; relic fragments stay in play area; others are discarded. Empty deck → reshuffle discard.
- FRONTIER TOKENS §38: on each planetless non-hyperlane sys at setup. Explored only via Dark Energy Tap or an effect; draw frontier card, discard token.
- RELICS §73: purge fragments as their text states (or planet/effect with relic icon) → take top relic faceup. Relics can't be traded; fragments can. Empty relic deck → nothing.
- Relic icon on planet: draw 1 relic when you gain its card from the planet deck.
- DUAL SPECIALTY planet: one exhaust covers either or both colors at once.

## 15 TOKENS, ECONOMY, DEALS
- CT §20: 16 per P. Start 3 tactic/3 fleet/2 strategy. Gained CTs go to any pool. None in reinf → can't gain. An effect placing your CT when reinf is empty takes one from your sheet, unless you already have one there. Placing where you already have one → goes to reinf; effect still resolves. Fleet CTs aren't spent unless an effect says so.
- TG §93: 1 TG = 1 res or 1 inf (never votes). Usable any time.
- COMMODITIES §21: max = faction value (+1 per space station). Not spendable. Become TG when received by another P. Replenish = refill to max. Self-converted comm don't count as "gaining" TG.
- NEIGHBORS §60: both have a unit or controlled planet in the same or adj sys (wormholes count).
- TRANSACTION §94: on AP's turn at any time, even mid-combat, AP may do 1 with each neighbor. Each side gives any number of TG, comm, relic fragments and ≤1 PN. No other items (exceptions by card/faction, e.g. Hacan may trade ACs). May be uneven or one-sided. Final once done.
- Agenda-phase transactions: section 6. Two space-station controllers can trade as if neighbors.
- DEALS §28: any time, with anyone (component exchange still needs transaction rules). Binding only if fully resolvable immediately; promises about later, or outcomes of ACs, are non-binding.

## 16 TECHNOLOGY §90
- Colors: green=biotic, blue=propulsion, red=warfare, yellow=cybernetic.
- RESEARCH: for each prerequisite symbol own 1 tech of that color, or exhaust a readied controlled planet with that specialty (ignores 1 symbol; not usable for res at the same time), or use an ignore effect. Owned techs aren't used up. Can't research another faction's tech.
- "GAIN" a tech ≠ research: ignores prerequisites.
- UNIT UPGRADES have no color, satisfy no prerequisites, replace the unit's stats everywhere at once.
- SYNERGY (TE breakthrough): two linked colors; a tech/specialty of one may count as the other for research and tech objectives, one color at a time, not both.
- Exhausted cards: exhaust-abilities unusable; passive abilities still work.
- NEKRO Valefar Assimilator: copies researched faction techs incl. upgrades, not printed basic units; same-type upgrade replaces the previous copy using the same token; copied tech counts for color/type; survives owner's elimination. Losing copied Floating Factory: put SDs on eligible planets you control there, else reinf. Losing copied war sun tech without standard war sun: war suns to reinf.

## 17 OBJECTIVES / VP §61
- Public: 5 stage I + 5 stage II; 2 stage I revealed at setup. To score any PUBLIC objective you must control every planet in your home sys. Each P scores each objective once.
- Secrets: max 3 per P, scored + unscored; over → return an unscored one and shuffle. Only your own; hidden until scored.
- Timing on card. Status phase: requirement must be true at scoring (max 1 public + 1 secret). Action phase: any number, but max 1 during/after each combat (space and ground combat are separate). Agenda phase: any number.
- "Spend" objectives: pay at scoring. "Destroy" objectives count any destroy method, not removals.
- Other VP: custodians token 1; Imperial with MR 1; Support for the Throne; Styx; laws/relics.
- "Most/fewest VP" applies to all tied Ps.

## 18 ABILITIES & TIMING §1
- Resolve abilities fully; "may" = optional; abilities on in-play components are mandatory unless "may".
- "A and B": do as much as possible. "A then B": B only if A was resolved. "X to Y" or "X; Y": X is a cost, must be payable.
- "When" = at the moment, may modify/replace the event, precedes "after". "Before"/"after" = immediately around it. "After X is destroyed" must be used right away.
- An ability triggers once per occurrence of its event. An unresolved ability can't be re-triggered inside a window it created itself (TE).
- Simultaneous: action phase → init order starting with AP, one ability each, looping; strategy/agenda phase → from speaker CW; status phase → init order.
- Durations persist even if the source leaves. Conflicting "cannot": persistent beats one-time; enabling beats cancel.
- "This system/planet" = where the unit is.
- PURGE: out of the game for good, even if the ability only partly resolved.

## 19 ACTION CARDS, PN, LEADERS
- AC §2: hand max 7 (choose discards). Hidden. Play when its bold timing says; discard after. Canceled = no effect, discarded, not treated as played. Same-named ACs can't hit the same units/effect in one window. Empty deck → reshuffle discard.
- PN §69: each P has 4 generic color PNs plus Alliance (PoK) + 1 faction PN. Can't play your own. Hidden in hand; optional unless stated. Some go faceup on receipt; PNs in play area can't be traded. After use returned to owner as text says and can be re-traded. You may trade others' PNs. Support for the Throne: receiver puts it faceup, +1 VP; if they activate a sys with the giver's units, or giver is eliminated, lose that VP and return it.
- LEADERS §51: AGENT: usable at once, exhaust to use, readies in status. COMMANDER: flips when unlock met (checked only between effects), never relocks or exhausts; shareable via Alliance PN while owner keeps it. HERO: unlock = 3 scored objectives; one use, then purged (Titans' hero attaches to Elysium). Nomad has 3 agents.
- CUSTODIANS: removal starts the agenda phase from this round on.

## 20 THUNDER'S EDGE SYSTEMS
EXPEDITION: starts off-board with 6 slices. At end of your turn you may pay 1 unclaimed slice and mark it: 5 res | 5 inf | 3 TG | 2 ACs | 1 unscored secret | exhaust 1 tech-specialty planet. First slice you claim → gain your BREAKTHROUGH (unique ability + usually synergy). More slices on later turns allowed.
- When all 6 are claimed: claimer of the last slice places planet Thunder's Edge in a sys with no planet, supernova or printed wormhole, not in the Fracture (frontier token stays). P with most slices places that many infantry on it (tie: last claimer picks among tied).
FRACTURE: whenever anyone gains a breakthrough by any means and the Fracture isn't in play, they roll 1 die: 1 or 10 → it enters. 7 sys on 3 tiles along a board edge; not adj to touching sys; all on board edge.
- Ingress placement: by breakthrough roll → for each of its 2 synergy colors choose 3 sys with matching specialties, 1 ingress each (max 6, max 1 per sys). By other effects or a no-synergy breakthrough (Nekro) → 4 planets of different specialties in different sys. Then +1 ingress at Thunder's Edge sys, or MR sys if TE isn't placed.
- Every ingress sys is adj to every egress sys; ingress not adj to ingress, nor egress to egress.
- Contents, res/inf, neutral guards [W]: tile 125: Cocytus 3/0 (2 cruisers, 2 infantry), Egress. Tile 127: empty, Styx 4/0 legendary (1 destroyer, 2 DN, 3 infantry), empty. Tile 126: Egress, Lethe 0/2 + Phlegethon 1/2 (1 carrier, 4 fighters, 1 infantry on each). All four planets give a relic.
NEUTRAL UNITS: fight any P moving into their space/planet. Dice rolled by any non-AP. Always use unit abilities when possible; no other abilities, no turns. They count as "other player's units". Needed decisions: speaker. Hits go to the lowest on this list first: flagship, war sun, DN, carrier, cruiser, destroyer, fighter; mech, infantry; PDS, SD.
- Stats combat/move/capacity: flagship 7(x2)/1/3 Sustain; war sun 3(x3)/2/6 Sustain, Bombard 3(x3); DN 5/2/1 Sustain, Bombard 5; carrier 9/2/6; cruiser 6/3/1; destroyer 8/2 AFB 6(x3); fighter 8/2; mech 6 Sustain; infantry 8; PDS Shield, Space Cannon 6.
SPACE STATIONS: gain control when you are the only P with ships in its sys; keep it after leaving. Card is gained exhausted, spent/readied like a planet. No GF/structures. Not a planet for voting, objectives or home control. +1 comm value each. Exhaust any time: convert your comm to TG. Station controllers may trade with each other without being neighbors. A planetless station sys has a frontier token.
COEXIST: some effects let units share a planet with no combat.
- The P who triggers coexistence doesn't gain/keep control (if they controlled it, the other P gains it, exhausted). Their later units there also coexist. Their structures there are always blockaded. If theirs become the only units, they gain control. Several Ps may coexist.
- For scoring objectives the coexister counts as controlling the planet; for nothing else.
- Bombardment: AP assigns each unit's roll to a specific P's units; roll separately per P.
- An invader fights the owner and may, but need not, then fight coexisters, as separate combats. To end coexistence: activate the sys and commit the coexisting units against the owner; winning gives control.
GALACTIC EVENTS: optional setup cards that change rules; read each in play.
Twilight's Fall is a separate mode, not covered.

## 21 ELIMINATION §33
Eliminated when all three: no GF on board, no unit with Production, no controlled planet. Remove all their units, tokens, cards and PNs (even held by others); return others' PNs; discard their agendas and ACs; return SCs; shuffle secrets back; captured units go home. Speaker passes left. Started 5+P and now ≤4: still 1 SC each. Remain in play: Creuss wormhole tokens, Nekro-copied techs, Titans' attached hero/PN, Mahact-held CT + that P's unlocked commander. Naalu "0" token leaves at end of status phase.

## 22 SETUP
1 Random speaker (+ optional galactic events). 2 Choose factions. 3 Take faction components (incl. breakthrough, leaders, mech). 4 Choose color. 5 Take home planet cards. 6 Build board: MR center, homes at fixed spots.
- Tiles per P (blue/red): 3P 6/2; 4P 5/3 (TE+PoK hyperlane map 3/2); 5P 4/2, or hyperlanes 3/2; 6P 3/2 (large 6/3); 7P 4/2 (alt 3/2); 8P 4/2 (alt 3/2). Speaker adds next to MR: 5P no-hyperlane 1 red; 7P 2 red+3 blue; 8P 2 red+2 blue.
- Hyperlanes: TE 4P/5P use 119A–124A; PoK 5P & 7P 83A–88A; 7P alt 83B 84B 85B 86B 88B 90B; 8P alt 83B 85B 87A 88A 89B 90B.
- Place from speaker CW, then reverse, snaking (end players place 2 in a row), finishing each ring first. No adjacent anomalies or adjacent same wormholes unless unavoidable.
- 5P without hyperlanes: middle P of the three crowded seats +4 TG, its two flankers +2 TG each.
7 Custodians on MR; frontier tokens on planetless sys; TE token expedition-side up; nexus gamma side up. 8 Shuffle decks. 9 Supply. 10 Lay out SCs. 11 Starting tech, units, CTs 3/3/2. 12 Draw 2 secrets, keep 1; choose 10/14 VP; lay 5 stage I + 5 stage II facedown; speaker reveals 2 stage I.

## 23 ALLIANCE VARIANT (TE; teams of 2; 4/6/8P)
Win: one ally 14 VP and the other ≥10. Hold ally's Alliance card; with PoK purge Alliance PNs and start with all commanders unlocked. Ally's units are neither yours nor "other players'"; ally's CT/units/planets don't trigger activation effects; your unit abilities don't affect ally; agents may target ally. Move through/into ally sys and land on ally planets without combat or control change; may transport ally's units with consent. Combine combat and unit-ability rolls; allies assign hits jointly (AP decides disputes). Ally's planets count as yours for abilities, but not for exhausting, scoring or Imperial VP. Comm traded to ally stay comm; ally's PNs can be held, not resolved. When redistributing CTs may swap planet cards if receiver has a GF/structure there. When ally activates a sys you may also spend a tactic CT and act there together. No elimination while ally controls a planet. Mahact's ally puts a CT in Mahact's fleet pool.

## 24 RULINGS (FAQ/errata)
- Plasma Scoring: +1 die per Bombardment/Space Cannon roll in total (per planet for Defense), unit named before rolling.
- Sarween Tools only applies to the Production ability. War sun without its tech can't be produced by any effect.
- Direct Hit: after another P's ship sustains vs a hit from your units or abilities, destroy it. Two Direct Hits on different ships in a round is legal.
- Sabotage: after targets are declared, before any effect/vote/roll. Shields Holding also cancels hits from abilities (Ambush, Dimensional Splicer, Devotion).
- "Destroy" ACs such as Lucky Shot only target others' units. Skilled Retreat isn't a retreat. Experimental Battlestation needs AP ships that actually moved in.
- Riders: several may be played by one P, even on different outcomes, also by non-voters. "After speaker votes" cards work even if speaker abstains.
- Veto/Political Favor/Quash: replace the agenda with the next; it is a new agenda. Political Secret stops only optional faction abilities, not faction tech or passives.
- A card received in a transaction may be played at once if its window is still open.
- Neural Motivator: +1 AC only on the status draw; Yssaril Scheming applies to every AC draw.
- Hyper Metabolism: gain 3 CTs instead of 2 in status. Unstable Planet: exhaust a hazardous planet, destroy up to 3 infantry. Bribery: 1 vote per TG after speaker votes.
- Trade Agreement can be played even if 0 comm were gained. Enforced Travel Ban doesn't stop Space Cannon via wormholes. Infantry II with no home planet: unit goes to reinf.
- Research Team agenda: exhaust the agenda, not the planet.
- Hidden info may be voluntarily shown.
- Naalu flagship fighters can't take control of planets. Nekro flagship infantry in space combat count as ships until it ends, not vs fleet limit. Arborec SD Production can't make infantry; Warfare secondary (pre-TE) didn't trigger Letani. Arborec flagship must be in the sys when activated. Creuss: only Creuss treats alpha/beta as linked, but neighbor status is mutual; Mentak can Pillage through it. Saar Floating Factories can't be hit by Space Cannon; Chaos Mapping works each turn incl. the pass turn. Mentak Salvage can rebuild a flagship as own flagship.
- Nekro may hold a standard and a copied upgrade of one type: the copy is active; only one counts for upgrade objectives. Salai Sai Corian (Winnu) and Assault Cannon count Nekro infantry fighting as ships; they keep fighting if the Alastor dies.
- Several Letani Warriors' Production values add up (2 infantry for 1 res possible).
- Creuss PN works without Wormhole Generator. Hil Colish's delta wormhole vanishes if the ship is removed; Light/Wave Deflector ships can pass through it.
- Mentak Salvage can't build a war sun without its tech, nor infantry from Nekro flagship fights. Pillage may trigger on each separate Saar Scavenge gain.
- Hacan: either side may propose a trade with a non-neighbor if AP is one of the two.
- Turn Their Fleets to Dust needs Space Cannon itself to destroy the last ship (not Direct Hit or lost capacity).
- Courageous to the End makes no hits, so no Sustain. Upgrade AC: the cruiser must already be in active sys. Extra-vote effects don't open the Distinguished Councilor window.
- Agendas: Classified Document Leaks discarded → that secret stays in play, not public, unscorable by others, not counted to its owner's limit. Miscount Disclosed: the law stays active during revote. Ixthian Artifact destroys simultaneously; Creuss-only adjacency doesn't extend it. Colonial Redistribution on a Demilitarized Zone planet: no infantry placed, owner keeps it. Minister of War triggers after any action.
- Hegemonic Trade Policy (Winnu): exhaust when using Production: swap res/inf of 1 of your planets for that use.
- Any ability that moves ships lets them carry units, also off planets, within capacity.
- Devotion (Yin): after each space battle round may destroy own cruiser/destroyer to deal 1 hit to an enemy ship.
- TE: Keleres Executive Order agendas saying "this agenda phase" wait for the next agenda phase. Firmament plot cards hidden once game starts; home flip moves units Cronos→Cronos Hollow, Tallin→Tallin Hollow; Obsidian faction techs can be gained but not researched. Breaches: at limit move inactive ones only. Aello usable by anyone once unlocked. Creuss hero can't swap Ahk Creuxx or Fracture. Wild Wild Galaxy: a home without planets still permits public scoring. Minor Factions: Creuss Gate/the Sorrow take the minor slot. Age of Exploration: no tiles off Creuss/Crimson homes, Nexus, Fracture.

## 25 LEGALITY CHECKLIST (common LLM errors)
1. Tactical action: tactic CT available? own CT already in target sys (illegal, except via TE Warfare)?
2. Movers not in a non-active sys with own CT; path not blocked by enemy ships/anomalies; move value enough?
3. Result ≤ fleet pool and ≤ capacity?
4. Spending: only readied planets + TG; planet used once; no change given.
5. Passing: all own SCs used?
6. Secondary: strategy CT available (Leadership free)?
7. MR landing: custodians paid (6 inf)?
8. Scoring public: all home planets controlled? max 1 public + 1 secret in status?
9. Trade: neighbor (or agenda phase/both hold stations)? ≤1 PN per side? already traded with that P this turn?
10. TG never as votes; upgrades never as prerequisites; Production only in active sys.
11. Tech: every symbol covered?
12. End of turn: consider an expedition slice; fight neutral guards before landing in the Fracture.

## A CARD DATA (Thunder's Edge) [W], paraphrased; drop this section if the bot has a card database
PLANETS res/inf (C/H/I trait; spec color; L legendary):
101 Olergodt CH 2/1 Y+R | 102 Andeara I 1/1 B, alpha wormhole | 103 Vira-Pics III CH 2/3 | 104 Lesab IH 2/1 | 105 New Terra I 1/1 G, Tinnes IH 2/1 G | 106 Cresius H 0/1, Lazul Rex CI 2/2 | 107 Hercalor I 1/0, Tiamat C 1/2 Y+Y | 108 Capha H 3/0, Kostboth C 0/1 | 109 Bellatrix C 1/2, Tsion Station 1/1 | 110 Horizon C 1/2, El'Nath H 2/0, Luthien VI H 3/1 | 111 Tarana CI 1/2, Oluz Station 1/1 | 116 Lemox I 0/3, entropic scar | 117 The Watchtower station 1/1, asteroid field + gravity rift
LEGENDARY (ability; "exhaust" = exhaust the ability card):
- Mecatol Rex 1/6: end of your turn, exhaust + discard 1 secret → draw 1 secret.
- Thunder's Edge 5/1: on gaining it, get your breakthrough if you lack it. Exhaust at end of your turn: perform 1 action.
- Styx 4/0: +1 VP on gain, −1 VP on loss.
- Ordinian 0/0 (Last Bastion home): exhaust when you pass: draw 1 AC, gain 1 CT.
- Avernus H 2/0 (Muaat): ACTION, exhaust: use Star Forge without spending a CT.
- 99 Emelpar C 0/2: exhaust at end of your turn: ready another component, not an SC.
- 97 Faunus I 1/3 G: exhaust when you pass: gain control of a non-home, non-legendary planet with no units and no attachments.
- 98 Garbozia H 2/1: exhaust when you pass: put 1 discarded AC on it; purge ACs there to play them as from hand.
- 100 Tempesta H 1/1 B: exhaust after you activate a sys: +1 move to 1 of your ships this action.
- 115 Industrex I 2/0 R, asteroid field: exhaust when you pass: place from reinf 1 ship whose upgrade you own into a sys with your ships.
RELICS: Metali Void Armaments: AFB 6(x3) in the AFB step. | Quantumcore: gain breakthrough; synergy for all colors. | Silver Flame: tradable; ACTION roll 1 die and purge it: 10 → +1 VP; else purge your home sys and its units and never score publics; also puts Fracture in play. | Lightrail Ordnance: your SDs have Space Cannon 5(x2), reach adj sys. | Metali Void Shielding: each time your non-fighter ships are hit, 1 of them may Sustain. | The Triad: spend like a planet, res and inf each 3 + number of fragment types you own. | Heart of Ixth: exhaust after any die roll: ±1 to it.
ACTION CARDS (×count if >1): Black Market Dealings: in a transaction, both may include relics, ACs, unscored secrets; can't be canceled. | Brilliance: ACTION ready a tech-specialty planet, or choose a P to gain their breakthrough. | Crash Landing: when your last ship in active sys dies, land 1 GF from its space area on a planet there except MR (coexists if occupied). | Crisis: at end of a turn with ≥2 unpassed Ps, skip next P's turn. | Exchange Program: ACTION agree with a P to each put 1 infantry in coexistence on the other's garrisoned planet; else both discard 1 fleet CT. | Extreme Duress: start of another P's turn with a readied SC: if they don't take a strategic action they discard all ACs, give you all TG, show you their secrets. | Lie in Wait: after 2 neighbors trade, look at both AC hands, take 1 from each. | Mercenary Contract: ACTION pay 2 TG, put 2 neutral infantry on an empty non-home planet; its owner loses the card to the deck. | Pirate Contract ×4: ACTION 1 neutral destroyer in a non-home sys without players' ships. | Pirate Fleet: ACTION pay 3 res, neutral carrier+cruiser+destroyer+2 fighters in a shipless non-home sys. | Puppets on a String: at end of any turn if you passed, perform 1 action. | Rescue: after another P moves into a sys with your ships, move in 1 of your ships from a sys without your CT. | Strategize ×4: ACTION use the secondary of any readied/unchosen SC. | Overrule: ACTION use the primary of any readied/unchosen SC.
REVISED ACs: Master Plan: after you act, perform another action (mandatory once played). | Fighter Conscription: ACTION 1 fighter in each sys with your SD or ship with capacity, not where others have ships. | Blitz: your non-fighter ships without Bombardment get Bombard 6 this invasion. | Hack Election: you vote last on this agenda. | Solar Flare: others can't Space Cannon your ships in this Movement step. | Counterstroke: after another P activates a sys with your CT, it returns to your tactic pool. | Ghost Squad: after another P commits to your planet, move GF between your planets in that sys. | War Machine: +4 Production to those units, −1 total cost.
