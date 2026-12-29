# AI bots for Twilight Imperium 4 in Tabletop Simulator

Fill the empty seats of your Twilight Imperium 4 table with bots. They pick strategy cards, move and fight, trade, vote, score objectives, and talk with you in the game chat. Claude, the AI model by Anthropic, makes their decisions. The code works out which moves are legal and moves the pieces.

**This is a hobby project in testing.** Most features were tested on a simulated table, and only some in real games. Save your game often, and expect to help the bots with a piece now and then.

- [What you need](#what-you-need)
- [Install](#install)
- [Start a game](#start-a-game)
- [Play a round](#play-a-round)
- [Commands](#commands)
- [What it costs](#what-it-costs)
- [Change how the bots play](#change-how-the-bots-play)
- [What the bots can't do yet](#what-the-bots-cant-do-yet)
- [If something goes wrong](#if-something-goes-wrong)
- [Update](#update)
- [Privacy](#privacy)
- [Credits](#credits)

## What you need

- **A Windows PC with Tabletop Simulator.** For Mac and Linux, see [the note below](#mac-and-linux).
- **The mod "Twilight Imperium IV"**, [Workshop item 1288687076](https://steamcommunity.com/sharedfiles/filedetails/?id=1288687076). The bots only work with this mod, and it isn't part of this download. In December 2026, its Workshop page said that Steam had removed it, so you may only be able to use it if it's already in your game list.
- **Python 3.11 or newer.** It's free.
- **An API key from Anthropic, with some credit.** You pay for what your bots use. See [What it costs](#what-it-costs).

Only the host needs all this. Friends who join your table don't install anything, and the bots run on the host's PC with the host's key.

## Install

You do this once.

### 1. Download the bots

On this GitHub page, click **Code**, then **Download ZIP**. If someone sent you the zip, use that one. Unpack the whole zip into a folder of its own, for example `C:\TI4 bots`. Don't start the files from inside the zip.

### 2. Install Python

Download it from [python.org/downloads](https://www.python.org/downloads/) and install it. If the installer offers to add Python to PATH, say yes.

### 3. Install the package that talks to Claude

Double-click `install.bat` in the bots folder and wait until it says **Done**.

Windows may warn you about a file from the internet. You can open the `.bat` files in Notepad first and see what they do. To run one anyway, choose **More info**, then **Run anyway**.

### 4. Save your API key

1. Create a key on the [API keys page](https://platform.claude.com/keys/api-keys). Copy it right away, because it's shown only once.
2. Add some credit on the [billing page](https://platform.claude.com/spending/billing). Leave auto-reload off, so that the bots can't spend more than you bought.
3. Double-click `set_key.bat`, paste the key and press **Enter**.

The key is saved in your Windows user settings, not in the bots folder. **Never share it**, and don't show it in a screenshot. If it gets out, delete it on the API keys page and create a new one.

### 5. Start the bots

Double-click `start_bots.bat`. It worked if the window after few moments says:

```
The bots are running with: claude-haiku-5-5, and claude-haiku-5-5 for round plans.
```

Leave this window open while you play. To stop the bots, close it. Keep only one of these windows open at a time.

### 6. Put the script on a block in the game

1. Start Tabletop Simulator, choose **Create**, then **Singleplayer**, and open an empty table.
2. Open **Objects** and place any block on the table, for example a red one from **Components**, **Blocks**.
3. Right-click the block and open **Scripting**, then **Scripting Editor**.
4. Open `strategy_bot.lua` from the bots folder in Notepad. Press **Ctrl+A** and **Ctrl+C** to copy everything.
5. In the Scripting Editor, delete what is there, paste the script and choose **Save & Play**. Buttons appear on the block.
6. If the game asks whether the script may use the network, allow it. It only contacts the bots program on your own PC, at `127.0.0.1:5000`.
7. Right-click the block, choose **Save Object** and name it `TI4 bots`. From now on you can place it in any game from **Objects**, **Saved Objects**.

Menus may look a little different in your version of the game.

## Start a game

Set up the table first, and add the bots last.

1. Double-click `start_bots.bat`.
2. In Tabletop Simulator, load the mod "Twilight Imperium IV". To play with friends, choose **Multiplayer** when you create the game.
3. On the **Game Setup Options** tile, choose the number of players and the expansions, and click **Setup**. Do this before anything else, because it resets the table.
4. Build the map, for example by pasting a map string into the map tool and clicking **Build**. Then click **Place Cards** on it.
5. Give **every seat a faction, also the bots' seats**: choose it on the seat's **Faction Selector** and click **Unpack**.
6. Put the **Speaker Token** in the speaker's area. All eight strategy cards must lie on their mat.
7. Sit down in your own seat. Every seat with a faction and no person becomes a bot.
8. Place your saved `TI4 bots` block on a free spot.
9. Click **New game** on the block twice, or type `!newgame` in the chat. Use `!newgame 3` for at most 3 bots.
10. Check the list of seats and factions in the chat. If a faction is wrong, type for example `!faction red muaat`.

To watch a game with only bots, change your color to **Black** instead of sitting down in a seat.

The bots now shuffle the decks, give 2 secret objectives to everyone who has none, and reveal 2 public objectives. **Keep one of your secret objectives and drop the other on the secret objective deck.** The bots wait for that.

## Play a round

A small panel on your screen shows what the bots wait for, with buttons for your answer. You can also type every answer as a command.

### The buttons on the block

| Color | What they are for | Buttons |
|---|---|---|
| Red | Stop or take back | Pause the bots, Bots on/off, Skip turn, Undo turn |
| Green | Start a step | Find seats, Check objectives, Bot picks now, Start turns, Bots score, Deal actions, Agenda |
| Blue | Information | Whose turn?, Table, Conditions, Help requests, Promises, Cost |
| Yellow | Everything else | Trade, Tidy up, My panel, Talks on/off, Phases on/off, Notices on/off |
| White | Start over | New game |

**Bots: hide** folds the buttons away. **Find seats**, **Start turns**, **Deal actions**, **Skip turn**, **Undo turn** and **New game** need a second click, so that you don't press them by mistake.

### Strategy phase

- If a bot is the speaker, click **Bot picks now** or type `!pick`. Otherwise the speaker picks first.
- On your turn, move your card from the mat into your own area. The bots then pick by themselves.
- When everyone has a card, the bots place the trade goods and start the action phase after a few seconds.

### Action phase

- **Your turn:** play as usual, then click **Done** or type `!done`. To pass, type `!pass`.
- **You play a strategy card:** turn it face down, so that the bots can use its secondary ability.
- **You attack a bot:** activate the system, move your ships in and type `!fight`.
- **Your ships move next to a bot's PDS II:** type `!fight` once they're in place and before you land, so that the space cannons fire at the right moment. If you forget it, they fire when you end your turn.
- **A bot plays an action card in a fight against you:** you have 12 seconds to cancel it with `!sabotage`.
- **A bot attacks you:** click the dice button that the chat names, or type `!roll`. If you rolled by hand, type `!hits 2` with your number of hits. Take your losses, then type `!ok` if the bots don't notice. `!retreat` leaves after that round.
- **A bot announces a move against you:** accept it, refuse it, or make an offer. After about a minute without an answer, it goes ahead.
- **You use infantry or fighter tokens:** keep one of your plastic units next to them. Tokens have no color, so the mod gives them to the owner of the nearest plastic unit.
- **You destroy a planet with the Stellar Converter:** put its token on the planet, right-click the token and choose **Destroy**. Until then, the bots still count the planet.
- **A bot asks for help:** it says what to move, where and why. Do that, then type `!help done`.

### Trading and talking

- Write in the chat as you would to a person. Name a color or a faction to be sure that this bot answers.
- To trade, click **Trade** on the block, or type what you give first: `!trade red 2 tg for 2 comm`.
- Promises work too: `!trade red 2 tg for stay out of bereg`. `!promises` shows who kept theirs.
- Bots may bluff, and they can break promises.

### Status phase

It runs by itself when everyone has passed:

1. The bots score. Then the chat asks you to score your objectives. Click **Done** or type `!done` after that.
2. The bots reveal the next public objective, deal action cards to everyone and end the status phase. That returns and hands out command tokens, readies cards, repairs units and returns the strategy cards.
3. Divide your own command tokens over your pools. The bots do the same with theirs.

If only bots play, step 2 starts after 10 seconds. `!hold` stops the countdown and `!done` goes on.

### Agenda phase

It starts once the Custodians Token is gone from Mecatol Rex.

1. The bots reveal the first agenda after 30 seconds, and the second one 20 seconds after the first vote. `!hold` stops the countdown and `!agenda` goes on.
2. You have another 15 seconds for action cards and deals. `!hold` gives you more time here too.
3. When it's your turn, exhaust your planets and vote on the panel, or type for example `!vote for 5` or `!abstain`.

**To do these phases yourself,** click **Phases on/off** or type `!phases`. Then you reveal agendas with `!agenda`, and `!deal actions` gives the bots their action cards.

### End of the game

Type for example `!gameover White won`. The bots then write down lessons for their next game.

**To continue another day,** save the game as usual. Next time, run `start_bots.bat` and load your save. Your block and the bots' notes come back with it.

## Commands

You need only a few of them, and most have a button on the block or the panel. The full list is at the top of `strategy_bot.lua`.

| Command | What it does |
|---|---|
| `!newgame`, `!newgame 3` | New game with a bot in every free seat, or at most 3 |
| `!bots`, `!bots red yellow` | Look for free seats again, or put bots in exactly these seats |
| `!human purple` | No bot here, a person moves this seat's pieces |
| `!pick` | A bot takes its strategy card, if it's its turn |
| `!turns`, `!turn` | Start the action phase, or show whose turn it is and let a waiting bot go on |
| `!done`, `!pass` | Your turn is over, or you pass for this round |
| `!fight`, `!endfight` | Fight a bot in this system, or finish the fight without the bots |
| `!help`, `!help done` | Repeat what the bots need from you, or tell them it's done |
| `!pause`, `!resume` | Stop all bots at once, and let them go on |
| `!sabotage` | Cancel the action card that a bot has just played, with your Sabotage |
| `!hold`, `!phases` | Stop a countdown, or turn the automatic status phase and agendas off or on |
| `!undo`, `!skip` | Go back one turn, or skip this turn |
| `!table`, `!conditions` | What the bots know, and what counts in this game |
| `!unlock red`, `!unlock red hero` | Unlock a bot's commander or hero, if the bots missed it |
| `!tidy` | The bots line up their cards |
| `!talks` | Turn the bots' talks about moves off or on. Off is faster and cheaper |
| `!auto`, `!notify` | Turn automatic reactions, or the notices, off or on |
| `!cost` | About how much the bots have cost |

## What it costs

You pay Anthropic for each decision a bot makes. All decisions use Haiku 5.5, the cheapest model, by default.

- **A round costs about $0.20 with Haiku**, measured in a real game. With the larger model Sonnet for the round plans, it was about $1.23. More bots and more talks cost more.
- **Check it yourself:** type `!cost` after your first round. The exact amount is on the [cost page](https://platform.claude.com/cost).
- **Limits:** the bots ask Claude at most 300 times an hour for their moves. After that they play by simple fixed rules until the hour is over. With Haiku, that should stay under about $1.50 an hour, which is an estimate. You can lower the numbers that start with `MAX_` near the top of `bot.py`.
- **To save money,** use fewer bots, or turn off the talks with `!talks`.
- Terminal feed in the background also reflects expenditure between LLM calls.

Without a key or credit, the bots still play, but only with simple fixed choices and without chat. If Claude doesn't answer, they try twice more before they do the same.

## Change how the bots play

Open these files in Notepad, save, and start `start_bots.bat` again:

- **`ti4_tactics.md`**: general advice on how to win.
- **`faction_guides`**: one file for each faction.
- **`bot.py`**, near the top: the character of each color under `PERSONALITIES`, and the models. For better but more expensive round plans, set `PLAN_MODEL` to `"claude-sonnet-5-6"`.

## What the bots can't do yet

**They know** the base game, Prophecy of Kings, Codex 1 to 4 and Thunder's Edge, for 3 to 8 players and games to 10 or 14 points.

**They don't support** Twilight's Fall, 2-player games, alliances (teams), galactic events and homebrew factions.

**You have to help with or watch:**
- Most leaders, and many special abilities of factions, mechs and flagships. The bot names its choice, and you move the pieces. The bots use the agents of Letnev, Sol, Hacan, Sardakk N'orr and Naaz-Rokha at the right moment, and most other agents and heroes that aren't an action not at all.
- Some action cards for fights, such as Parley, Rout or Courageous to the End. The bots play the common ones themselves.
- Nine laws that the bots don't follow yet, such as Articles of War and Checks and Balances.
- The commanders of Keleres and Yin. Type `!unlock` with the bot's color when their condition is met.
- Trades you make by moving tokens yourself. Only trades through **Trade** or `!trade` are checked against the rules.

## If something goes wrong

| Problem | What to do |
|---|---|
| "Python was not found" | Install Python (step 2), then run `install.bat` again. |
| "The anthropic package is missing" | Run `install.bat`. |
| The bots window says "no API key is set" | Run `set_key.bat`, close the bots window and start it again. If that doesn't help, sign out of Windows and back in. |
| "the API key was refused" | The key is wrong or was deleted. Create a new one and run `set_key.bat` again. |
| The game says "I can't reach bot.py" | Start `start_bots.bat`. If it's running, check that the game allows the script to use the network. In Tabletop Simulator 2.0 that's under **Settings**, **Mod Permissions**, **Script Permissions**. |
| The bots window closes or shows an error about port 5000 or an address in use | Another bots window or another program uses that port. Close it and start again. |
| No bots appear | Every bot seat needs an unpacked faction and no person in it. Then type `!bots`. |
| A bot is stuck | Type `!help` to see what it needs, then `!turn` to let it try again, or `!skip`. |
| The bots made a mess of a turn | `!undo` takes back the turn. |
| "Tile … lies on tile …" | After the hero of Muaat, for example, two map tiles lie on top of each other. Delete the old one or put it in a bag. |
| Leader sheets or other parts of the mod look broken | Tabletop Simulator 2.0 from December 2026 broke some older mods. The mod's author recommends the **legacy** version: in Steam, right-click the game, then **Properties**, **Game Versions & Betas**. Everyone at the table needs the same version. |

The folder `decision_logs` holds a file for each game with every decision of the bots, which helps to find mistakes. It also shows their hands, secret objectives and plans, and the game chat, so read or share it only after the game. It never holds your API key.

If you report a problem, add a screenshot of the game chat and of the bots window. Make sure that your API key isn't visible.

### Mac and Linux

The `.bat` files are for Windows only, and the bots haven't been tried on Mac or Linux. In a terminal, in the bots folder, this should do the same:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
export ANTHROPIC_API_KEY="your key"
.venv/bin/python bot.py
```

On a Mac, another program may already use port 5000, such as the AirPlay Receiver.

## Update

1. Close the bots window. If you changed any files yourself, keep a copy of them.
2. Unpack the new version over your bots folder and replace all files. The bots' memories stay.
3. Run `install.bat` again, then `start_bots.bat`.
4. Paste the new `strategy_bot.lua` into the block, as in [step 6](#6-put-the-script-on-a-block-in-the-game), and save the block again. The script and the Python files must be from the same version.

## Privacy

To decide, the bots send the state of the table, their own cards and the recent game chat to Anthropic, so tell your friends before you play. The script doesn't read the names of the cards in people's hands.

The bots also write files into their folder: `memory`, `decision_logs`, `PLAN_LOG.txt`, `cost.json`, `last_state.json`, `seat_names.json` and `table.txt`. They hold notes from your games, so leave them out when you share the folder. `.gitignore` leaves them out if you use Git, but not if you drag files into the GitHub website.

## Credits

- **Twilight Imperium** is a game by Fantasy Flight Games. This is an unofficial fan project. It isn't affiliated with or endorsed by the publisher, the makers of Tabletop Simulator or of the mod, or Anthropic. You need your own copy of the game's rules to play.
- **`ti4_cards.txt`** is condensed and reworded from the [Twilight Imperium Wiki](https://twilight-imperium.fandom.com), whose text is shared under the Creative Commons license CC BY-SA. This adapted file is shared under the same license.
- **`ti4_rules_compact.md`** is a reworded summary of the official rules, with additions from the same wiki, which it marks with `[W]`.
- **The faction guides** list their sources in [SOURCES.md](faction_guides/SOURCES.md), including [ti4stats.com](https://ti4stats.com/factions) for win rates.
- The code and guides were written with the help of Claude.
