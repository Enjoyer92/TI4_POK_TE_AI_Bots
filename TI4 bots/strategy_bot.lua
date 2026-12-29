-- Twilight Imperium bots. One block runs all of them. It contacts bot.py only when
--   * it is a bot's turn in the action phase, or
--   * someone played a strategy card, and the bots may use its secondary ability, or
--   * a strategy card, a trade good on one or the Speaker Token has moved, or
--   * someone talks to a bot by its color or faction, or answers its question, or
--   * there is other new chat. A small, cheap check then decides who it's for.
-- The bots remember other chat and moves, and think about them the next time.
-- Most commands also have a button, on this block or on the screen when they are needed.
-- Chat commands:
--   !newgame              start a new game: empty notebooks, and a bot in every free seat
--   !newgame 3            the same, but at most 3 bots
--   !bots                 look for free seats again, without emptying the notebooks
--   !bots 3               at most 3 bots, clockwise from the speaker
--   !bots red yellow      bots in exactly these seats
--   !human purple         no bot here: a person moves this seat's pieces
--   !faction red muaat    tell the bots a faction that they did not recognise
--   !table                shows what the bots know about the whole table
--   !conditions           shows what counts in this game now: open objectives, locked leaders, laws
--   !unlock red           unlocks Red's commander, if the bots can't see that it's time, or
--                         !unlock red hero. The other leaders are unlocked by themselves
--   !look                 shows what the bots see and moves nothing
--   !pick                 lets a bot take a strategy card if it is its turn
--   !turns                starts the action phase, or !turns off to stop leading it
--   !done                 my turn is over, or: I moved the pieces for this bot
--   !pass                 I pass for this round
--   !fight                my ships are in place, so fight against the bot in this system
--   !roll                 rolls my dice in a fight, or !hits 2 if I made 2 hits
--   !ok                   I took my losses, or landed my ground forces
--   !retreat              I retreat after this round of the fight
--   !endfight             we finish this fight without the bots
--   !agenda               reveals the next agenda and leads the vote, or !agenda off
--   !vote for 5           I vote For with 5 votes, or !abstain
--   !trade red 2 tg for 2 comm    offers Red a trade: first what you give, then what you get.
--                         Also notes and fragments: !trade red 1 cultural for trade agreement
--                         and promises: !trade red 2 tg for stay out of bereg, or
--                         !trade red peace for peace next round, vote with me, against green
--   !yes                  accepts a trade that a bot offers me, or !no
--   !accept               a bot may make the move that it has announced, or !refuse. Any other
--                         words, or a !trade, are an answer to it too
--   !promises             shows who has promised what to whom, and who broke a promise
--   !talks                turns the bots' talks before and after their moves off or on
--   !hold                 waits with the vote until someone types !agenda, or with the status phase
--                         until someone types !done
--   !phases               turns off or on that the bots run the status phase, reveal the agendas and
--                         place the trade goods before the action phase
--   !sabotage             I play Sabotage on the agenda card that a bot has just played
--   !skip                 skips this turn, also a bot's
--   !undo                 goes back to the turn before, and moves the bot's pieces back
--   !setup                checks the objectives again: before the first strategy cards are picked,
--                         everyone needs 1 secret objective out of 2, and 2 public ones lie open
--   !setup off            starts the strategy phase without that
--   !deal secrets         gives each bot 2 secret objectives, and it returns 1 of them
--   !deal actions         gives each bot its action cards for the status phase
--   !score                bots score their objectives, after the action phase
--   !tokens               bots divide their command tokens again, after the status phase
--   !help                 repeats what the bots need from people, with the reasons, and lights up
--                         the pieces and places again. !help 2 does that for number 2 only
--   !help done            all of that is done, or !help done 2 for number 2 only
--   !tidy                 bots line up the cards in their areas by kind, pick up cards of theirs
--                         that lie in the wrong place, and lay each Support for the Throne they
--                         got on the Secrets Mat
--   !turn                 shows whose turn it is, and lets a waiting bot go on
--   !turn red             makes it Red's turn
--   !pause                stops the bots at once, until someone types !resume. They keep their
--                         place: turns, votes, fights and offers go on from there
--   !auto                 turns reacting by themselves off or on
--   !notify               turns the notices for people off or on
--   !cost                 shows about how much the LLM has cost
--   !gameover White won   ends the game, so that the bots write down their lessons

-- How often bots may react to each other before a person speaks or a card moves.
MAX_BOT_CHAT = 4

-- How many seconds a notice waits before its one reminder.
REMIND_AFTER = 120

-- We look at the table every 2 seconds for this long after something has moved. Then only this
-- often, for what the mod's scripts move without telling us.
LOOK_AFTER = 6

-- How often the list of the objects on the table is made anew, in case it missed one.
LIST_AFTER = 30

-- Starts each of our lines in the on-screen notes, so that we find them again.
MARK = ">> "

-- The strategy cards with their initiative.
CARDS = { Leadership=1, Diplomacy=2, Politics=3, Construction=4,
          Trade=5, Warfare=6, Technology=7, Imperial=8 }

-- Where the parts of the Thunder's Edge expedition are on its token, as an angle around its
-- middle, clockwise from the top of the picture.
EXPEDITION = { resources = 270, actions = 330, influence = 30, secret = 90, specialty = 150, goods = 210 }

-- The cards of legendary planets that give something at the end of each turn of their owner.
BONUS = { "Exterrix Headquarters", "The Atrament", "Imperial Arms Vault", "Mirage Flight Academy" }

-- Where each pool is on a command sheet, as an angle around its middle.
POOLS = { tactics = 270, fleet = 210, strategy = 150 }

TINTS = { White={1,1,1}, Red={1,0.4,0.4}, Yellow={1,0.9,0.3}, Green={0.4,0.9,0.4},
          Orange={1,0.6,0.2}, Purple={0.8,0.5,1}, Blue={0.4,0.7,1}, Pink={1,0.6,0.9} }

auto = true
offline = false
paused = nil       -- when someone paused the bots, or nil
asking = nil       -- what we asked bot.py last: { request, trigger, bot, chat }
busySince = nil    -- when we asked bot.py, or nil
onReport = nil     -- what to do when the mod's report about the table arrives
request = 0
touched = 0        -- when something on the table moved, or someone told the bots something
looked = 0         -- when watch() last looked at the table
known = nil        -- which objects are on the table, see "finding things"
map = nil          -- the mod's data about the map tiles, for a moment only, see mapSystems()
reading = nil      -- the request that we read the table for now, over several frames
handled = nil      -- the last table state the bots have dealt with
pending = nil      -- a new state that has to stay the same for one more look
lastCards = nil    -- where each card was, to describe what changed
lastNotice = nil   -- so the bots do not repeat the same remark by themselves
history = {}       -- recent chat and moves, oldest first
chatSince = nil    -- when the last chat line came that names no bot
newChat = {}       -- the chat lines that nobody has dealt with yet
jobs = {}          -- bots that have to speak: { bot = color, trigger = ... }
botChat = 0        -- how often bots have reacted to each other in a row
lastSpeaker = nil  -- the bot that spoke last
question = nil     -- { from, to, deadline, onTurn = is it from's turn to pick }
breakthroughs = {} -- the colors that have gained their breakthrough
game = nil         -- tells this game's notebooks from other games'
-- These are filled in by !newgame and !bots:
botSeats = {}      -- the seats that belong to bots
players = {}       -- every seat in the game
factions = {}      -- color -> faction
words = {}         -- color -> words that mean this faction in the chat
manual = {}        -- color -> faction words typed with !faction
humanSeats = {}    -- color -> true for seats set with !human
wanted = {}        -- what was asked for: { limit = number } or { colors = {...} }
seated = {}        -- color -> true while a person sits there
-- For each bot: memory = the version of its notebook that belongs to this moment,
-- asked = has it used its question this turn, sawStart = were all cards on the mat
-- since its last full hand.
minds = {}
-- What the bots need from people: name -> { to = color or "host", text, note, remindAt }
waits = {}
notify = true
-- The check before the first strategy phase, while it runs: why = "seats", "change" or "pick",
-- tries = how often we tried to fix something, waitUntil = when cards have landed.
setup = nil
setupDone = false  -- is it over for this game?
shuffled = false   -- have the decks been shuffled for this game?
tokensDue = false  -- has the action phase ended, but not the status phase?
-- { number = how many are done, guid, name, data, ask, reply, startAt = when the bots go on,
-- played = the action card { by, name } that a person can still cancel, outcomes, replaced, ... }
agenda = { number = 0 }
pacts = {}         -- all promises of this game: { id, by, to, kind, words, left, status, ... }
talksOn = true     -- do bots negotiate about moves before they make them?
deal = nil         -- the trade offer that waits for an answer: { from, to, text or data, ... }
agendaDue = false  -- does the agenda phase come before the next strategy cards?
phaseOpen = false  -- have all cards been on the mat, and not everyone picked since?
flashing = false
lastPing = 0
thinkingAbout = nil  -- the request for which people know that the bots think longer
-- The action phase, or nil: order = colors, passed = { color = true }, current = color,
-- number = goes up with every turn, forBot = is it a bot's turn, tries = how often we asked
-- that bot, played = the strategy card it played, confirm = waits for !done,
-- helped = the notice of this turn has shown the open requests, helpCard and helpEnding = what else
-- that notice says, paused = waits for !turn, warned = the person knows that their card isn't used,
-- follow = the strategy card { guid, name, by, tries } whose secondary ability the bots
-- decide about, followed = the cards for which they have, todo = what people have to move,
-- flipped = a card that lay face down at the last look, ending = the person's turn is over
-- when the bots have decided: "done" or "pass", moves = what was where, for !undo,
-- fight = the fight { tile, attacker, data, rolls, losses, ask, tries } that goes on now,
-- clash = a bot's announced move { from, with, tile, does, action, held, reply, deadline, tries }
-- that waits for the other player's answer, clashed = whom it was with, heard = the clashes of
-- this round, avoid = a system that the bot gave up, approach = the system that a person has
-- activated { tile, had, attacked, upset, tries }, upset = the bot that a move has hurt,
-- leaving = "done" or "pass", while that bot speaks before the next turn,
-- fought = the systems where one was, closing = the strategy card that all bots have decided about, asked = waits for people
turns = nil
-- How often the strategy cards have gone back to the mat after an action phase, and whether there
-- has been one since. This tells rounds apart.
cardsBack = { count = 0, played = false }
-- What bots are still busy with: checkAt = when to look if everything has arrived,
-- expected = guid -> where it belongs, explore = what to explore then, explored = where to
-- look for the cards of that, limits = how many cards of a kind a hand may hold,
-- settle = the cards that a bot has to decide about, tries = how often we asked about one
work = {}
-- After the action phase, until the status phase ends: moves = what was where, for !undo,
-- failed = the bots that could score nothing, before = the people who score before a bot.
scoring = nil
scoredNow = {}     -- color -> true for bots that have scored this round
-- What the bots do for everyone between two action phases, or nil: step = "score", "reveal",
-- "people", "bots", "end", "ending" or "turns", at = when it happens, held = someone typed !hold,
-- waiting = the people who still have to score, open = how many public objectives were open,
-- kept = strategy cards stay at a seat, over = the game has ended. See driveUpkeep().
upkeep = nil
phases = true      -- do they do that?
reserved = {}      -- spots in the areas where something is about to land
aimed = {}         -- where we have just moved cards in the areas: guid -> { x, z, time }
attached = {}      -- guid of an attachment card -> the name of its planet
facts = nil        -- what the mod knows about planets, see planetFacts()
undoList = {}      -- the turns before this one
leadersDone = {}   -- guid of a leader -> the turn in which we have unlocked or announced it
drawRules = {}     -- color -> { count, keep, returns } for bots whose cards or laws change that
-- What people still have to do for the bots: { number, bot, text, show = the guids of what lights
-- up, turn = the turn it is from }. A new game, !help done, !undo and the !done after a notice
-- about them take them off the list.
requests = {}
reason = nil       -- why the last step didn't work, see cannot()
told = {}          -- hints about the table that we have given already
unseatedTurns = nil  -- does the game accept a turn for a seat without a person?
turnSetAt = 0

function remember(text)
  if history[#history] == text then return end
  table.insert(history, string.sub(text, 1, 300))
  if #history <= 40 then return end
  -- Forget old moves of pieces before anything that was said.
  for i, line in ipairs(history) do
    if string.find(line, "^%a+ moved: ") then table.remove(history, i) return end
  end
  table.remove(history, 1)
end

function getMind(bot)
  minds[bot] = minds[bot] or { asked = false, sawStart = false }
  return minds[bot]
end

function has(list, item)
  for _, x in ipairs(list) do
    if x == item then return true end
  end
  return false
end

-- The bots that play now. A bot steps aside while a person sits in its seat.
function activeBots()
  local list, now = {}, {}
  for _, color in ipairs(getSeatedPlayers()) do now[color] = true end
  for _, bot in ipairs(botSeats) do
    if now[bot] and not seated[bot] then
      say("A person sat down here, so I step aside until they leave.", bot)
    elseif seated[bot] and not now[bot] then
      say("The seat is free again, so I play on.", bot)
    end
    if not now[bot] then table.insert(list, bot) end
  end
  seated = now
  return list
end

function newGame()
  game = "game" .. os.time()
  minds = {}
  waits = { offline = waits.offline }
  turns = nil
  cardsBack = { count = 0, played = false }
  work = {}
  tokensDue = false
  setup, setupDone, shuffled = nil, false, false
  breakthroughs = {}
  agenda, agendaDue, deal = { number = 0 }, false, nil
  pacts = {}
  aimed, attached, facts = {}, {}, nil
  scoring, scoredNow, upkeep = nil, {}, nil
  undoList = {}
  leadersDone, drawRules = {}, {}
  requests = {}
  told = {}
  for _, bot in ipairs(botSeats) do getMind(bot) end
  history = {}
  lastCards = nil
  lastNotice = nil
  question = nil
  chatSince = nil
  newChat = {}
  jobs = {}
  botChat = 0
  handled = nil
  paused = nil
  request = request + 1   -- ignore an answer that is still on its way
  busySince = nil
end

function say(text, bot)
  printToAll("[" .. (bot or "Bots") .. "] " .. text, TINTS[bot] or {1, 0.8, 0.3})
end

-- Tells a person that the bots need them: a message on their screen, a flash at its edges,
-- and a line in the on-screen notes that stays until clearWait(name). "to" is a color,
-- or "host". "note" is a longer text for the notes. "quiet" leaves out the message.
function setWait(name, to, text, note, remindAfter, quiet)
  local old = waits[name]
  if old and old.to == to and old.text == text and old.note == note then return end
  waits[name] = { to = to, text = text, note = note,
                  remindAt = os.time() + (remindAfter or REMIND_AFTER) }
  if not quiet then alert(waits[name], "") end
  showWaits()
end

function clearWait(name)
  if waits[name] then
    waits[name] = nil
    showWaits()
  end
end

-- The color of the person who gets a notice, and whether it was meant for someone else.
-- The host gets those for empty seats.
function receiver(to)
  if has(getSeatedPlayers(), to) then return to, false end
  local ok, host = pcall(function()
    for _, player in ipairs(Player.getPlayers()) do
      if player.host then return player.color end
    end
  end)
  return ok and host or nil, to ~= "host"
end

function alert(wait, start)
  if not notify then return end
  local color, forOther = receiver(wait.to)
  local text = start .. (forOther and "For " .. wait.to .. ": " or "") .. wait.text
  local ok = color and pcall(function() broadcastToColor(text, color, { 1, 0.8, 0.2 }) end)
  if ok then flash(color) else say(text) end
end

-- Flashes the edges of one person's screen twice. The mod has these borders for whispers.
function flash(color)
  if flashing then return end
  flashing = true
  local function light(on)
    pcall(function()
      if on then
        UI.setAttribute("flashBorderLeft", "color", "Yellow")
        UI.setAttribute("flashBorderRight", "color", "Yellow")
        UI.setAttribute("flashBorder", "active", true)
        UI.show("flashBorder")
        UI.setAttribute("flashBorder", "visibility", color)  -- only works after show
      else
        UI.hide("flashBorder")
      end
    end)
  end
  light(true)
  Wait.time(function() light(false) end, 0.5)
  Wait.time(function() light(true) end, 1)
  Wait.time(function() light(false) end, 1.5)
  Wait.time(function()
    pcall(function() UI.setAttribute("flashBorder", "active", false) end)
    flashing = false
  end, 2)
end

-- Puts our lines at the end of the on-screen notes and leaves the other lines alone.
function showWaits()
  pcall(function()
    local before, lines = Notes.getNotes() or "", {}
    if next(waits) == nil and #activePacts() == 0 and not string.find(before, MARK, 1, true) then return end
    for line in string.gmatch(before .. "\n", "(.-)\n") do
      if not string.find(line, MARK, 1, true) then table.insert(lines, line) end
    end
    while lines[#lines] == "" do table.remove(lines) end
    if notify then
      for _, name in ipairs({ "paused", "offline", "setup", "tiles", "stuck", "agenda", "clash", "deal",
                               "turn", "help", "question" }) do
        local wait = waits[name]
        if wait then
          local who = wait.to == "host" and "" or wait.to .. ": "
          table.insert(lines, MARK .. who .. string.gsub(wait.note or wait.text, "%s+", " "))
        end
      end
      for i, pact in ipairs(activePacts()) do
        if i <= 8 then table.insert(lines, MARK .. "Promise: " .. pactLine(pact)) end
      end
    end
    local after = table.concat(lines, "\n")
    if after ~= before then Notes.setNotes(after) end
  end)
end

-- Reminds people once, and drops a question when nobody waits for its answer any more.
function checkWaits()
  local asked = waits.question
  if asked and (os.time() > asked.dropAt
      or (asked.onTurn and not (question and question.onTurn))) then
    clearWait("question")
  end
  for _, wait in pairs(waits) do
    if wait.remindAt and os.time() >= wait.remindAt then
      wait.remindAt = nil
      alert(wait, "Reminder. ")
    end
  end
  -- The notice about tiles goes away soon after someone has removed the tile.
  if waits.tiles and os.time() - (stackedAt or 0) >= 5 then noticeStacked() end
  showWaits()   -- the mod's own statistics may have replaced the notes
end

function noticeQuestion(bot, to, text, onTurn)
  if has(activeBots(), to) then return end
  clearWait("question")
  setWait("question", to, bot .. (onTurn and " waits up to a minute for your answer."
      or " asks you something.") .. " Type your answer in the chat.",
      bot .. " asks: " .. text, onTurn and 30 or 60)
  waits.question.onTurn = onTurn
  waits.question.dropAt = os.time() + (onTurn and 60 or 180)
end

-- What bot.py says the strategy phase waits for, after it looked at a changed table.
function noticeTurn(answer, trigger)
  if turns or (trigger ~= "change" and trigger ~= "chat") then return end
  local wait = answer.wait
  -- Outside the strategy phase, cards that go back to the mat look like someone's turn.
  if wait and (phaseOpen or trigger == "chat") then
    local name = wait.to == "host" and "stuck" or "turn"
    clearWait(name == "stuck" and "turn" or "stuck")
    -- After !pick, the chat has just said it.
    setWait(name, wait.to, wait.text, wait.note, nil, name == "stuck" and trigger == "chat")
  else
    clearWait("turn")
    clearWait("stuck")
  end
end

function cantReach(reason, silent)
  if not silent then say("I can't reach bot.py: " .. reason) end
  offline = true
  setWait("offline", "host", "The bots can't reach bot.py. Start it on your PC with: py bot.py")
end

function backOnline()
  touched = os.time()
  offline = false
  clearWait("offline")
end

-- While bot.py is away, looks every 10 seconds whether it is back. This costs nothing.
function ping()
  if not offline or os.time() - lastPing < 10 then return end
  lastPing = os.time()
  post({ trigger = "ping" }, function(r)
    if offline and not r.is_error then
      backOnline()
      say("bot.py is back.")
    end
  end)
end

---------------------------------------------------------------- the pause

-- These would make the bots do something at once, so they wait until the pause is over.
NOT_PAUSED = { "accept", "agenda", "deal", "tokens", "score", "setup", "pick", "tidy", "unlock" }

function sayPaused()
  say("The bots are paused. Type !resume first.")
end

function showPaused()
  setWait("paused", "host", "The bots are paused. Type !resume to let them go on.", nil, nil, true)
end

-- Stops the bots at once. While they are paused, watch() doesn't let them do anything. A bot
-- that is thinking is asked again later: bot.py knows its answer if nothing has changed.
function pauseBots()
  if paused then sayPaused() return end
  paused = os.time()
  if busySince and asking and asking.request == request then
    local trigger = asking.trigger
    cancelRequest()
    askAgain(trigger)
    local item = ({ fight = turns and turns.fight, agenda = agenda, deal = deal })[trigger]
    if item and item.tries then item.tries = math.max(0, item.tries - 1) end
    if trigger == "chat" then handled = "" end
    if trigger == "overheard" then
      for i, line in ipairs(asking.chat) do table.insert(newChat, i, line) end
      chatSince = os.time()
    elseif has({ "talk", "answered", "timeout", "gameover" }, trigger) then
      addJob(asking.bot, trigger)
    end
  end
  showPaused()
  say("The bots are paused. Pieces that are already moving still arrive. Type !resume to go on.")
end

function resumeBots()
  if not paused then say("The bots aren't paused.") return end
  touched = os.time()
  local now = os.time()
  local gone = now - paused
  paused = nil
  -- Whoever had some time left to answer still has it.
  local function move(item, name, most)
    if item and item[name] then item[name] = math.min(item[name] + gone, now + most) end
  end
  move(question, "deadline", 180)
  move(deal, "deadline", 180)
  move(agenda, "startAt", 180)
  move(agenda, "nextAt", 60)
  move(upkeep, "at", 60)
  move(turns and turns.clash, "deadline", 180)
  for _, roll in ipairs(turns and turns.fight and turns.fight.rolls or {}) do move(roll, "since", 0) end
  for _, wait in pairs(waits) do
    move(wait, "remindAt", 180)
    move(wait, "dropAt", 180)
  end
  if chatSince then chatSince = now end
  pending = nil
  clearWait("paused")
  say("The bots go on.")
end

function togglePause()
  if paused then resumeBots() else pauseBots() end
end

function post(data, callback)
  WebRequest.custom("http://127.0.0.1:5000", "POST", true, JSON.encode(data),
    { ["Content-Type"] = "application/json" }, callback)
end

function showCost()
  post({ trigger = "cost" }, function(r)
    if r.is_error then cantReach(r.error) return end
    local answer = JSON.decode(r.text)
    for _, line in ipairs(answer.lines or { answer.message }) do say(line) end
  end)
end

function addJob(bot, trigger)
  for _, job in ipairs(jobs) do
    if job.bot == bot then
      if trigger == "answered" then job.trigger = trigger end
      return
    end
  end
  table.insert(jobs, { bot = bot, trigger = trigger })
end

-- A table from another block's script still belongs to that script, and the game doesn't
-- let us store it in our own tables. So we copy it, without any functions in it.
function ownCopy(value)
  if type(value) ~= "table" then return value end
  local copy = {}
  for key, item in pairs(value) do
    local kind = type(item)
    if kind == "table" then
      copy[key] = ownCopy(item)
    elseif kind == "string" or kind == "number" or kind == "boolean" then
      copy[key] = item
    end
  end
  return copy
end

---------------------------------------------------------------- finding things

-- Going through all objects takes the game a while, so we keep a list of them by name and by
-- kind. It only says which objects there are. Where they lie, which side is up and who holds
-- them is always read from the objects themselves.
-- known = { at = when it was made, names = { name = { objects } }, kinds = { kind = { objects } },
-- new = the objects that appeared lately: { o, at, name }, fresh = are there any since the last
-- look, sorted = when they were looked at }.

function alive(o)
  return o ~= nil and not o.isDestroyed()
end

function kindsOf(o, name)
  local kinds = {}
  if o.type == "Card" then table.insert(kinds, "cards") end
  if o.type == "Hand" then table.insert(kinds, "hands") end
  if CARDS[name] then table.insert(kinds, "strategy") end
  if string.find(string.lower(name), "tradegood", 1, true) then table.insert(kinds, "goods") end
  if string.find(name, "^Directionaliser %(") then table.insert(kinds, "seats") end
  if string.find(name, "^TI4 MultiRoller") then table.insert(kinds, "rollers") end
  if string.find(name, " hits on %d+$") then table.insert(kinds, "dice") end
  if string.find(name, " Command Token$") then table.insert(kinds, "commands") end
  if string.find(name, "^Neutral ") then table.insert(kinds, "neutral") end
  return kinds
end

-- "check" is for objects that may be in the list already.
function enlist(o, name, check)
  local function add(lists, key)
    local list = lists[key] or {}
    lists[key] = list
    for _, other in ipairs(check and list or {}) do
      if other == o then return end
    end
    table.insert(list, o)
  end
  add(known.names, name)
  for _, kind in ipairs(kindsOf(o, name)) do add(known.kinds, kind) end
end

function listObjects()
  local new = known and known.new or {}
  known = { at = os.time(), names = {}, kinds = {}, new = new, fresh = #new > 0 }
  for _, o in ipairs(getObjects()) do enlist(o, o.getName()) end
end

-- Scripts often name an object just after it has appeared, so we read the names of new ones
-- again for a few seconds.
function listNewObjects()
  if #known.new == 0 or not known.fresh and known.sorted == os.time() then return end
  local rest = {}
  for _, item in ipairs(known.new) do
    if alive(item.o) then
      local name = item.o.getName()
      if name ~= item.name then
        item.name = name
        enlist(item.o, name, true)
      end
      if os.time() - item.at <= 5 then table.insert(rest, item) end
    end
  end
  known.new, known.fresh, known.sorted = rest, false, os.time()
end

function updateList()
  if not known or os.time() - known.at >= LIST_AFTER then listObjects() end
  listNewObjects()
end

-- The objects of a kind, see kindsOf.
function ofKind(kind)
  updateList()
  local found = {}
  for _, o in ipairs(known.kinds[kind] or {}) do
    if alive(o) then table.insert(found, o) end
  end
  return found
end

-- The objects with exactly this name.
function named(name)
  updateList()
  local function find()
    local found = {}
    for _, o in ipairs(known.names[name] or {}) do
      if alive(o) and o.getName() == name then table.insert(found, o) end
    end
    return found
  end
  local found = find()
  if #found == 0 and os.time() - known.at >= 10 then
    listObjects()
    listNewObjects()
    found = find()
  end
  return found
end

-- The game calls these when something happens on the table.
function onObjectSpawn(object)
  touched = os.time()
  if known then
    table.insert(known.new, { o = object, at = os.time() })
    known.fresh = true
  end
end
function onObjectDestroy() touched = os.time() end
function onObjectPickUp() touched = os.time() end
function onObjectRotate() touched = os.time() end
function onObjectEnterContainer() touched = os.time() end
function onObjectLeaveContainer() touched = os.time() end
function onPlayerChangeColor() touched = os.time() end

function planetRadius(planet)
  return tonumber(planet.radius) or PLANET_RADIUS
end

-- Gives a size to planets that have none in the mod's own data, such as Avernus and Mirage. Without
-- it the mod's report about the map and its MultiRollers fail once ground forces are near them.
function givePlanetSizes()
  local block = named("TI4_SYSTEM_HELPER")[1]
  if not block then return end
  -- The mod's tables can't be put into tables of ours, so each system is handled on the way.
  local function fill(handBack)
    local count = 0
    for _, system in pairs(block.call("systems") or {}) do
      local changed = false
      for _, planet in ipairs(system.planets or {}) do
        if not planet.radius then planet.radius, changed = PLANET_RADIUS, true end
      end
      if changed then
        count = count + 1
        if handBack then block.call("modifySystem", system) end
      end
    end
    return count
  end
  -- Usually this changes the mod's own table. If we only got a copy, the size is missing again.
  local ok, problem = pcall(function() return fill(false) > 0 and fill(true) end)
  if not ok then print("The bots can't give a planet its size: " .. tostring(problem)) end
end

-- The mod keeps a planet that the Stellar Converter destroyed in its data: as "Shattered remains of
-- ...", or after loading a saved game under its old name without values. In our copy of the data,
-- "planets" has only those that are left, and "all" also those that are gone.
function setDestroyedApart(system)
  local before, left, lost = system._stellarConverterPlanet, {}, false
  for _, planet in ipairs(system.planets or {}) do
    planet.destroyed = string.find(planet.name or "", "^Shattered remains of ") ~= nil
        or before ~= nil and planet.name == before.name
        and (planet.resources or 0) == 0 and (planet.influence or 0) == 0 or nil
    if planet.destroyed then lost = true else table.insert(left, planet) end
  end
  if lost then system.all, system.planets = system.planets, left end
end

-- Map tiles that lie on top of each other: { hex, top, under = { tiles } }, each a tile of
-- mapTiles(). The mod takes one of them for the system there, and not always the upper one. A pile
-- beside the map doesn't count, so at least two of the places around it must have a tile.
function stackedTiles()
  local positions, tiles, byHex, found = {}, {}, {}, {}
  for _, one in ipairs(mapTiles()) do
    if one.system.tile and not one.o.held_by_color then
      positions[one.guid], tiles[one.guid] = one.o.getPosition(), one
    end
  end
  for guid, hex in pairs(hexesOf(positions)) do
    local q, r, s = string.match(hex, "<(%-?%d+),(%-?%d+),(%-?%d+)>")
    if q then
      hex = string.format("<%d,%d,%d>", tonumber(q), tonumber(r), tonumber(s))   -- never "-0"
      byHex[hex] = byHex[hex] or {}
      table.insert(byHex[hex], tiles[guid])
    end
  end
  for hex, here in pairs(byHex) do
    local q, r, s = string.match(hex, "<(%-?%d+),(%-?%d+),(%-?%d+)>")
    if #here > 1 then
      local around = 0
      for _, d in ipairs({ { 1, -1, 0 }, { 1, 0, -1 }, { 0, 1, -1 }, { -1, 1, 0 }, { -1, 0, 1 }, { 0, -1, 1 } }) do
        if byHex[string.format("<%d,%d,%d>", q + d[1], r + d[2], s + d[3])] then around = around + 1 end
      end
      if around >= 2 then
        -- The supernova of Muaat's hero always replaces what was there.
        local function height(one)
          return tostring(one.system.tile) == "81" and 1000 or positions[one.guid].y
        end
        table.sort(here, function(a, b)
          if height(a) ~= height(b) then return height(a) > height(b) end
          return a.guid < b.guid
        end)
        table.insert(found, { hex = hex, top = table.remove(here, 1), under = here })
      end
    end
  end
  table.sort(found, function(a, b) return a.hex < b.hex end)
  return found
end

-- Tells people which tile to take away. Returns the stacks as bot.py gets them.
function noticeStacked()
  stackedAt = os.time()
  local texts, list = {}, {}
  local function nameOf(one)
    local names = {}
    for _, planet in ipairs(one.system.planets or {}) do table.insert(names, planet.name) end
    local more = #names > 0 and names or one.system.anomalies or {}
    return one.system.tile .. (#more > 0 and " (" .. table.concat(more, ", ") .. ")" or "")
  end
  for _, stack in ipairs(stackedTiles()) do
    local names, numbers = {}, {}
    for _, one in ipairs(stack.under) do
      table.insert(names, nameOf(one))
      table.insert(numbers, tostring(one.system.tile))
    end
    names = table.concat(names, " and ")
    table.insert(texts, "Tile " .. nameOf(stack.top) .. " lies on tile " .. names .. ". Please remove tile "
        .. names .. ": delete it or put it in a bag, because the mod can take it for the system there.")
    table.insert(list, { top = tostring(stack.top.system.tile), under = numbers })
  end
  if #texts > 0 then setWait("tiles", "host", table.concat(texts, " ")) else clearWait("tiles") end
  return list
end

-- The mod's data about all map tiles: guid -> system. It is big, so we use it again within the
-- same second, and while we read the table for one question to bot.py.
function mapSystems()
  if not map or map.at ~= os.time() and not (reading and reading == request) then
    givePlanetSizes()
    local systems = askMod("TI4_SYSTEM_HELPER", "systems")
    if not systems then return {} end
    for _, system in pairs(systems) do setDestroyedApart(system) end
    map = { at = os.time(), systems = systems }
  end
  return map.systems
end

-- The map tiles on the table: { o, guid, system }.
function mapTiles()
  local systems = mapSystems()
  if not map or map.systems ~= systems then return {} end
  if not map.tiles then
    map.tiles = {}
    for guid, system in pairs(systems) do
      local o = getObjectFromGUID(guid)
      if o then table.insert(map.tiles, { o = o, guid = guid, system = system }) end
    end
  end
  local tiles = {}
  for _, tile in ipairs(map.tiles) do
    if alive(tile.o) then table.insert(tiles, tile) end
  end
  return tiles
end

-- Runs one step in each frame and then "finish", so that the game doesn't freeze meanwhile.
-- Stops if this request is over, for example because someone paused the bots.
function inFrames(steps, finish)
  local mine, at = request, 0
  local function go()
    if mine ~= request then return end
    at = at + 1
    if at > #steps then finish() return end
    local ok, problem = pcall(steps[at])
    if not ok then print("The bots can't read a part of the table: " .. tostring(problem)) end
    Wait.frames(go, 1)
  end
  go()
end

-- Calls a function of one of the mod's own "TI4_..._HELPER" blocks. Returns nil if
-- that block is missing or fails, and then we find out the same thing ourselves.
function askMod(block, functionName, parameters)
  local o = named(block)[1]
  if not o then return nil end
  local ok, result = pcall(function() return ownCopy(o.call(functionName, parameters)) end)
  return ok and result or nil
end

-- Finds the seat that each position belongs to: { key = position } becomes
-- { key = color }. The mod knows the exact borders for every number of players.
function areasOf(positions, seats)
  local plain = {}
  for key, p in pairs(positions) do plain[key] = { x = p.x, y = p.y, z = p.z } end
  local areas = askMod("TI4_ZONE_HELPER", "zonesFromPositions", plain)
  if areas then return areas end
  areas = {}
  for key, p in pairs(plain) do areas[key] = areaOf(p, seats) end
  return areas
end

-- Used only if the mod can't tell. A seat's area is then the part of the table closest
-- to its "Directionaliser" board. Returns nil in the middle of the table and too close to a border.
function areaOf(pos, seats)
  if math.abs(pos.z) < 13 then return nil end
  local best, nearest, second = nil, 1000, 1000
  for color, s in pairs(seats) do
    local distance = math.abs(s.x - pos.x)
    if s.z * pos.z > 0 then
      if distance < nearest then
        best, nearest, second = color, distance, nearest
      elseif distance < second then
        second = distance
      end
    end
  end
  -- Wide seats have uneven borders, so leave more room there.
  local margin = nearest + second > 40 and 8 or 2
  if nearest > 24 or second - nearest < margin then return nil end
  return best
end

function readTable()
  local seats, mats, tokens = {}, named("Strategy Card Mat"), named("Speaker Token")
  local mat = #mats > 0 and mats[#mats].getPosition() or nil
  local speaker = #tokens > 0 and tokens[#tokens].getPosition() or nil
  for _, o in ipairs(ofKind("seats")) do
    local color = string.match(o.getName(), "^Directionaliser %((%a+)%)$")
    if color then
      local p = o.getPosition()
      seats[color] = { x = p.x, z = p.z }
    end
  end
  if not mat then return nil, "I can't find the Strategy Card Mat." end

  local objects = ofKind("strategy")
  for _, more in ipairs({ ofKind("goods"), tokens }) do
    for _, o in ipairs(more) do table.insert(objects, o) end
  end
  local positions = { speaker = speaker }
  for _, o in ipairs(objects) do
    if CARDS[o.getName()] then positions[o.getGUID()] = o.getPosition() end
  end
  local areas = areasOf(positions, seats)

  local cards, goods, inHand = {}, {}, false
  for _, o in ipairs(objects) do
    local name, p = o.getName(), o.getPosition()
    if (CARDS[name] or name == "Speaker Token"
        or string.find(string.lower(name), "tradegood", 1, true)) and o.held_by_color then
      inHand = true
    end
    if CARDS[name] and o.type ~= "Bag" and o.type ~= "Infinite" then
      local where = areas[o.getGUID()] or "unknown"
      if math.abs(p.x - mat.x) <= 9 and math.abs(p.z - mat.z) <= 12 then where = "mat" end
      table.insert(cards, { guid = o.getGUID(), name = name, where = where,
                            used = o.is_face_down == true,
                            trade_goods = 0, x = p.x, z = p.z })
    elseif string.find(string.lower(name), "tradegood", 1, true)
        and o.type ~= "Bag" and o.type ~= "Infinite" then
      local each = string.find(name, "x3", 1, true) and 3 or 1
      table.insert(goods, { object = o, x = p.x, z = p.z,
                            value = each * math.max(1, o.getQuantity()) })
    end
  end

  -- Each trade good belongs to the closest card on the mat, if one is close.
  for _, g in ipairs(goods) do
    local best, bestDistance = nil, 2
    for _, c in ipairs(cards) do
      local d = math.sqrt((c.x - g.x) ^ 2 + (c.z - g.z) ^ 2)
      if c.where == "mat" and d < bestDistance then best, bestDistance = c, d end
    end
    if best then
      best.trade_goods = best.trade_goods + g.value
      g.card = best.guid
    end
  end

  local inGame = players
  if #inGame == 0 then inGame = getSeatedPlayers() end

  return { players = inGame, seats = seats, cards = cards,
           speaker = areas.speaker or "unknown" }, nil, goods, inHand
end

function look()
  local state, problem = readTable()
  if not state then say(problem) return end
  local bots = activeBots()
  say("Bots: " .. (#bots > 0 and table.concat(bots, ", ") or "none, type !bots") .. ". Players: "
      .. table.concat(state.players, ", ") .. ". Speaker: " .. state.speaker .. ".")
  for _, bot in ipairs(bots) do
    local hand = readHand(bot)
    say(hand and "Cards in my hand: " .. #hand .. "." or "I can't read my hand.", bot)
  end
  for _, c in ipairs(state.cards) do
    say(c.name .. ": " .. c.where .. ", trade goods: " .. c.trade_goods)
  end
end

-- The names of the cards in one bot's own hand. bot.py shows them to that bot only,
-- and the hands of people are never read.
function readHand(bot)
  local ok, cards = pcall(function() return Player[bot].getHandObjects() end)
  if not ok or not cards then return nil end
  local names = {}
  for _, card in ipairs(cards) do
    local name = card.getName()
    table.insert(names, name ~= "" and name or "card without a name")
  end
  return names
end

-- How much room each object takes. Used again within the same second, when a bot puts several
-- things in its area.
bounds = nil
function allBounds()
  if bounds and bounds.at == os.time() then return bounds end
  bounds = { at = os.time() }
  for _, o in ipairs(getObjects()) do
    if o.type ~= "Hand" and o.type ~= "Scripting" then
      local b = o.getBounds()
      if b.size.x < 60 then table.insert(bounds, b) end
    end
  end
  return bounds
end

-- Finds an empty spot in a bot's area, as close as possible to a position there, or to the
-- middle of the area. It isn't given to anything else for a while.
function freeSpot(seats, bot, near)
  local seat = seats[bot]
  local side = seat.z > 0 and 1 or -1
  local boxes = {}
  -- Only what reaches into the part of the table where we look.
  local function inReach(b)
    return math.abs(b.center.x - seat.x) < 20 + b.size.x / 2 + 2
        and math.abs(b.center.z - seat.z - side * 10.5) < 8.5 + b.size.z / 2 + 2
  end
  for _, b in ipairs(allBounds()) do
    if inReach(b) then table.insert(boxes, b) end
  end
  for i = #reserved, 1, -1 do
    if os.time() - reserved[i].time > 8 then
      table.remove(reserved, i)
    else
      table.insert(boxes, { center = reserved[i], size = { x = 2, z = 2 } })
    end
  end
  -- Measured from the seat's Directionaliser, since big maps push the seats outwards.
  local spots = {}
  for dx = -20, 20 do
    for dz = 2, 19 do
      table.insert(spots, { x = seat.x + dx, y = 3, z = seat.z + side * dz })
    end
  end
  local areas = areasOf(spots, seats)
  local best, bestDistance = nil, 1000
  for i, spot in ipairs(spots) do
    local distance = math.abs(spot.x - seat.x) + math.abs(math.abs(spot.z - seat.z) - 8)
    if near then distance = math.abs(spot.x - near.x) + math.abs(spot.z - near.z) end
    if distance < bestDistance and areas[i] == bot then
      local clear = true
      for _, b in ipairs(boxes) do
        if math.abs(b.center.x - spot.x) < b.size.x / 2 + 2
            and math.abs(b.center.z - spot.z) < b.size.z / 2 + 2 then
          clear = false
          break
        end
      end
      if clear then best, bestDistance = spot, distance end
    end
  end
  best = best or { x = seat.x, y = 5, z = seat.z + side * 8 }
  table.insert(reserved, { x = best.x, z = best.z, time = os.time() })
  return best
end

-- ---- The cards in a bot's area lie in groups: planets in two rows that continue from the home
-- planets, each with its attachments right after it, then a row of relics, fragments and the
-- cards of legendary abilities, then a row with the notes of others on one side and other cards in play
-- on the other. The mod uses the same places in front of every seat, so we measure from there,
-- and it tells us where the area ends, which depends on the number of players and the seat.
-- u goes along the area (the mod lays the first home planet at 6), v away from the map.
GRID = { first = 6, pitch = 2.5, rows = { -6, -9.5, -13, -16.5 }, half = { u = 1.15, v = 1.6 },
         ability = 3.3 }   -- those cards are printed sideways, so they are wider
ATTACHMENTS = { dysonsphere = true, paradiseworld = true, tombofemphidia = true, lazaxsurvivors = true,
                bioticresearchfacility = true, cyberneticresearchfacility = true,
                propulsionresearchfacility = true, warfareresearchfacility = true,
                miningworld = true, richworld = true, demilitarizedzone = true }
FRAGMENTS = { "Cultural", "Hazardous", "Industrial", "Unknown" }
-- Planets that are tokens, with their legendary ability cards. The mod adds them to the data of a
-- system only when the token lies there, and gives some of them no size.
TOKEN_PLANETS = { Avernus = "The Nucleus", Mirage = "Mirage Flight Academy", ["Thunder's Edge"] = "Jupiter Brain" }
PLANET_RADIUS = 0.8   -- the mod's own size for a planet without one

-- What the mod knows about planets: planets = name -> true, ability = planet -> its legendary
-- ability card, planetOf = the other way round, homes = tile -> names of its planets.
function planetFacts()
  if facts then return facts end
  local found = { planets = {}, ability = {}, planetOf = {}, homes = {} }
  for _, system in pairs(askMod("TI4_SYSTEM_HELPER", "systems") or {}) do
    local names = {}
    for _, planet in ipairs(system.planets or {}) do
      if planet.name then
        found.planets[planet.name] = true
        table.insert(names, planet.name)
        if planet.legendaryCard then
          found.ability[planet.name], found.planetOf[planet.legendaryCard] = planet.legendaryCard, planet.name
        end
      end
    end
    if system.tile then found.homes[tostring(system.tile)] = names end
  end
  if next(found.planets) then facts = found end
  for name, ability in pairs(TOKEN_PLANETS) do   -- they can come into play later
    found.planets[name], found.ability[name], found.planetOf[ability] = true, ability, name
  end
  return found
end

-- The names of the faction promissory notes: name -> color of their owner.
function factionNotes()
  local found = {}
  for color, faction in pairs(askMod("TI4_FACTION_HELPER", "allFactions") or {}) do
    for _, note in ipairs(faction.promissoryNotes or {}) do found[plainName(note)] = color end
  end
  return found
end

-- Which group a card belongs to in the area of this player: "planet", "ability", "attachment",
-- "relic", "fragment", "note" or "other". Nil for cards that stay where they are, such as
-- technologies, leaders, the player's own notes, and cards that belong in the hand.
function groupOf(name, color, notes)
  local known = planetFacts()
  if known.planets[name] then return "planet" end
  -- The mod marks the ability of Custodia Vigilia with (L), and leaves The Nucleus out of its lists.
  if known.planetOf[name] or name == "The Nucleus" or string.find(name, " %(L%)$") then return "ability" end
  if ATTACHMENTS[plainName(name)] then return "attachment" end
  if string.find(name, "Relic Fragment", 1, true) then return "fragment" end
  local owner = string.match(name, "^Alliance %((%a+)%)$") or string.match(name, "^Ceasefire %((%a+)%)$")
      or string.match(name, "^Trade Agreement %((%a+)%)$") or string.match(name, "^Political Secret %((%a+)%)$")
      or notes[plainName(name)]
  if owner then return owner ~= color and "note" or nil end
  local deck = askMod("TI4_DECK_HELPER", "getDeckName", name)
  if deck == "Relics" then return "relic" end
  if deck == "Legendary Abilities" then return "ability" end
  if deck == "Agenda" or type(deck) == "string" and string.find(deck, " Exploration$") then return "other" end
  return nil
end

-- The middle of a seat's area as the mod sees it, and its side of the table.
function areaFrame(seat)
  local side = seat.z > 0 and 1 or -1
  return { x = seat.x, z = seat.z + 2 * side, side = side }
end

-- Where a card is or will be, along the area and away from the map.
function cardAt(o, frame)
  local p, aim = o.getPosition(), aimed[o.getGUID()]
  if aim and os.time() - aim.time <= 5 then p = aim end   -- it is still on its way
  return (p.x - frame.x) * frame.side, (p.z - frame.z) * frame.side
end

-- The free places in each row, from the left of the player to the right. "movers" are the cards
-- that we arrange: guid -> card. The second result is what lies on these cards and moves along.
function cardPlaces(bot, seats, movers)
  local frame, half = areaFrame(seats[bot]), GRID.half
  local corners = {}
  for row, v in ipairs(GRID.rows) do
    for k = -7, 12 do
      -- The first two rows begin at the home planets. The technologies lie on the left of them.
      if row > 2 or k >= 0 then
        for i, c in ipairs({ { -1, -1 }, { -1, 1 }, { 1, -1 }, { 1, 1 } }) do
          local u = GRID.first - GRID.pitch * k + c[1] * half.u
          corners[row .. " " .. k .. " " .. i] = { x = frame.x + frame.side * u, y = 1,
                                                  z = frame.z + frame.side * (v + c[2] * half.v) }
        end
      end
    end
  end
  local areas, boxes, riders = areasOf(corners, seats), {}, {}
  for _, o in ipairs(getObjects()) do
    local p, guid = o.getPosition(), o.getGUID()
    if not movers[guid] and p.y > 0.5 and not o.held_by_color and o.type ~= "Hand" and o.type ~= "Scripting"
        and math.abs(p.x - frame.x) < 38 and math.abs(p.z - frame.z + frame.side * 11) < 20 then
      local b, on = o.getBounds(), nil
      if o.type ~= "Card" and o.type ~= "Deck" and o.locked ~= true and b.size.x < 2.5 and b.size.z < 2.5 then
        for _, card in pairs(movers) do
          local c = card.getPosition()
          if math.abs(c.x - p.x) < 1.1 and math.abs(c.z - p.z) < 1.55 then on = card end
        end
      end
      if on then
        table.insert(riders, { o = o, card = on.getGUID() })
      elseif b.size.x < 20 and b.size.z < 20 then
        table.insert(boxes, { u = (b.center.x - frame.x) * frame.side, v = (b.center.z - frame.z) * frame.side,
                              du = b.size.x / 2 + half.u - 0.2, dv = b.size.z / 2 + half.v - 0.2 })
      end
    end
  end
  local places = {}
  for row, v in ipairs(GRID.rows) do
    places[row] = {}
    for k = -7, 12 do
      local u, free = GRID.first - GRID.pitch * k, true
      for i = 1, 4 do free = free and areas[row .. " " .. k .. " " .. i] == bot end
      for _, b in ipairs(free and boxes or {}) do
        if math.abs(b.u - u) < b.du and math.abs(b.v - v) < b.dv then free = false end
      end
      if free then table.insert(places[row], { u = u, v = v }) end
    end
  end
  return places, riders
end

-- The runs of places without a gap in between.
function runsOf(places)
  local runs = {}
  for i, place in ipairs(places) do
    local last = places[i - 1]
    if not (last and last.v == place.v and math.abs(math.abs(last.u - place.u) - GRID.pitch) < 0.01) then
      table.insert(runs, {})
    end
    table.insert(runs[#runs], place)
  end
  return runs
end

-- The run closest to the home planets that has room for this many cards, or else all places.
function oneRun(places, count)
  local best, distance = nil, nil
  for _, run in ipairs(runsOf(places)) do
    local away = 1000
    for _, place in ipairs(run) do away = math.min(away, math.abs(place.u - GRID.first)) end
    if #run >= count and (not best or away < distance) then best, distance = run, away end
  end
  if not best then return places end
  local from = 1   -- not further to the left than the home planets, if there is room
  while from < #best and best[from].u > GRID.first and #best - from >= count do from = from + 1 end
  local rest = {}
  for i = from, #best do table.insert(rest, best[i]) end
  return rest
end

-- Places for this many cards. If there are too few, the cards overlap, as little as possible.
function spreadOut(places, count)
  if count <= #places then return places end
  local parts = {}
  for _, run in ipairs(runsOf(places)) do table.insert(parts, { first = run[1], last = run[#run] }) end
  local result = {}
  for _, step in ipairs({ 2, 1.6, 1.25, 1, 0.8, 0.6 }) do
    result = {}
    for _, part in ipairs(parts) do
      local way = part.last.u < part.first.u and -1 or 1
      for i = 0, math.floor(math.abs(part.last.u - part.first.u) / step + 0.01) do
        table.insert(result, { u = part.first.u + way * i * step, v = part.first.v, level = i })
      end
    end
    if #result >= count then break end
  end
  return result
end

-- Places for the wide cards of legendary abilities, on a run of the places in a row. They begin
-- after the first "skip" places.
function widePlaces(run, count, skip)
  local list, first = {}, run[skip + 1]
  if not first then return list end
  local room = GRID.pitch * (#run - skip)
  local step = GRID.ability
  if count > 1 then step = math.min(step, (room - GRID.ability) / (count - 1)) end
  for i = 1, count do
    list[i] = { u = first.u + GRID.pitch / 2 - GRID.ability / 2 - math.max(step, 0.6) * (i - 1), v = first.v,
                level = step < GRID.ability and i or 0 }
  end
  return list
end

-- The places for relics and for legendary abilities in their row: next to each other if one run
-- has room for all, or else the abilities get a run or the end of one for themselves.
function relicRow(places, relics, abilities)
  if abilities == 0 then return spreadOut(oneRun(places, relics), relics), {} end
  local need = math.ceil(abilities * GRID.ability / GRID.pitch - 0.01)
  local all = oneRun(places, relics + need)
  if #runsOf(all) == 1 and #all >= relics + need then return all, widePlaces(all, abilities, relics) end
  local best, score, usual = nil, nil, oneRun(places, relics)
  for _, run in ipairs(runsOf(places)) do
    -- Rather a run that has room for them, and that leaves another one for the relics.
    local points = math.min(#run, need) * 100
    for _, other in ipairs(runsOf(places)) do
      if #other >= relics and (other[1] ~= run[1] or relics == 0) then points = points + 50 end
    end
    if run[#run] ~= usual[#usual] then points = points + 20 end   -- the relics can stay
    points = points - math.abs(run[1].u - GRID.first) / 100
    if not best or points > score then best, score = run, points end
  end
  local skip, taken, rest = math.max(#best - need, 0), {}, {}
  for i = skip + 1, #best do taken[best[i]] = true end
  for _, place in ipairs(places) do
    if not taken[place] then table.insert(rest, place) end
  end
  return spreadOut(oneRun(rest, relics), relics), widePlaces(best, abilities, skip)
end

-- The planet that an attachment belongs to. We remember it, and otherwise it is the closest of
-- these planet cards.
function attachedTo(card, planets, frame, reach)
  if attached[card.getGUID()] then return attached[card.getGUID()] end
  local u, v = cardAt(card, frame)
  local best, distance = nil, reach
  for _, planet in ipairs(planets) do
    local pu, pv = cardAt(planet, frame)
    local d = math.sqrt((pu - u) ^ 2 + (pv - v) ^ 2)
    if d < distance then best, distance = planet.getName(), d end
  end
  return best
end

-- Lines up the cards in a bot's area, and moves only those that are out of place. "coming" are
-- cards that get there next: { group, name, guid, planet }. Each gets its "spot", which is nil if
-- there is no place at all. Returns how many cards moved.
function arrangeCards(bot, seats, coming)
  coming = coming or {}
  if not isBot(bot) or not seats[bot] then return 0 end
  local frame, known, notes = areaFrame(seats[bot]), planetFacts(), factionNotes()
  local arriving, movers, items, planets = {}, {}, {}, {}
  for _, item in ipairs(coming) do
    if item.guid then arriving[item.guid] = true end
  end
  -- Cards on a tile stay there. Some tiles lie next to the map, and so in a player's area.
  local tiles = {}
  for _, tile in ipairs(mapTiles()) do table.insert(tiles, tile.o.getPosition()) end
  local function onTile(p)
    for _, t in ipairs(tiles) do
      if (t.x - p.x) ^ 2 + (t.z - p.z) ^ 2 < 9 then return true end
    end
    return false
  end
  for _, open in ipairs(openCards(seats)) do
    local o = open.color == bot and not arriving[open.guid] and getObjectFromGUID(open.guid)
    if o and not onTile(o.getPosition()) and o.type == "Card" and o.locked ~= true and not supportOf(o) then
      local group = groupOf(open.name, bot, notes)
      if group and not (group == "note" and open.down) then
        movers[open.guid] = o
        table.insert(items, { group = group, name = open.name, guid = open.guid, o = o })
        if group == "planet" then table.insert(planets, o) end
      end
    end
  end
  if #items + #coming == 0 then return 0 end

  -- The order in each group: as the cards lie now, and what lies elsewhere or is new comes last.
  local home, isHere = {}, {}
  local faction = askMod("TI4_FACTION_HELPER", "fromColor", bot)
  for i, name in ipairs(known.homes[tostring(faction and faction.home)] or {}) do home[name] = i end
  for _, item in ipairs(items) do
    local u, v = cardAt(item.o, frame)
    item.rank = 9000
    for row, middle in ipairs(GRID.rows) do
      if math.abs(v - middle) < 1 then item.rank = row * 1000 + (item.group == "other" and u or -u) end
    end
    if item.group == "attachment" then item.planet = attachedTo(item.o, planets, frame, 5) end
  end
  for i, item in ipairs(coming) do
    item.rank = 10000 + i
    table.insert(items, item)
  end
  for _, item in ipairs(items) do
    if item.group == "planet" then
      isHere[item.name] = item
      if home[item.name] then item.rank = home[item.name] end
    end
  end
  local lists = { planet = {}, relic = {}, ability = {}, note = {}, other = {} }
  for _, item in ipairs(items) do
    local group, part = item.group, 0
    if group == "attachment" then
      local planet = isHere[item.planet or ""]
      group = planet and "planet" or "other"
      if planet then item.with, part = planet, 1 end   -- right after its planet
    elseif group == "fragment" then
      group, part = "relic", 9
      for i, kind in ipairs(FRAGMENTS) do
        if string.find(item.name or "", "^" .. kind) then part = i end
      end
    end
    item.part = part
    table.insert(lists[group], item)
  end
  local function key(item, group)
    local lead = item.with or item
    if group == "relic" then return { item.part, item.rank, item.name or "", item.guid or "" } end
    return { lead.rank, lead.name or "", lead.guid or "", item.part, item.rank, item.name or "", item.guid or "" }
  end
  for group, list in pairs(lists) do
    for _, item in ipairs(list) do item.key = key(item, group) end
    table.sort(list, function(a, b)
      for i = 1, #a.key do
        if a.key[i] ~= b.key[i] then return a.key[i] < b.key[i] end
      end
      return false
    end)
  end

  -- The places. Notes begin on the left of the last row and other cards on the right.
  local places, riders = cardPlaces(bot, seats, movers)
  local top, relics, last = {}, places[3], places[4]
  for row = 1, 2 do
    for _, place in ipairs(places[row]) do table.insert(top, place) end
  end
  local function lay(list, spots)
    for i, item in ipairs(list) do item.place = spots[i] end
  end
  lay(lists.planet, spreadOut(top, #lists.planet))
  local rest = {}
  for _, item in ipairs(lists.note) do table.insert(rest, item) end
  for i = #lists.other, 1, -1 do table.insert(rest, lists.other[i]) end
  if #relics == 0 or #last == 0 then   -- only one row, so all of them share it
    local all = {}
    for _, item in ipairs(lists.relic) do table.insert(all, item) end
    for _, item in ipairs(lists.ability) do table.insert(all, item) end
    for _, item in ipairs(rest) do table.insert(all, item) end
    lay(all, spreadOut(#relics > 0 and relics or last, #all))
  else
    local narrow, wide = relicRow(relics, #lists.relic, #lists.ability)
    lay(lists.relic, narrow)
    lay(lists.ability, wide)
    local spots = spreadOut(last, #rest)
    for i, item in ipairs(rest) do
      item.place = spots[i <= #lists.note and i or #spots - #rest + i]
    end
  end

  local moved, front = 0, frame.side > 0 and 0 or 180
  for _, item in ipairs(items) do
    if item.place then
      local spot = { x = frame.x + frame.side * item.place.u, z = frame.z + frame.side * item.place.v,
                     y = 2 + 0.15 * (item.place.level or 0), turn = front }
      if not item.o then
        item.spot = spot
      else
        local u, v = cardAt(item.o, frame)
        local r = item.o.getRotation()
        local crooked = math.abs((r.y - spot.turn + 180) % 360 - 180) > 10
        if math.abs(u - item.place.u) > 0.4 or math.abs(v - item.place.v) > 0.4 or crooked then
          local p = item.o.getPosition()
          noteMove(item.o)
          for _, rider in ipairs(riders) do
            if rider.card == item.guid then
              local q = rider.o.getPosition()
              noteMove(rider.o)
              rider.o.setPositionSmooth({ spot.x + q.x - p.x, spot.y + 1, spot.z + q.z - p.z }, false, false)
            end
          end
          aimed[item.guid] = { x = spot.x, z = spot.z, time = os.time() }
          item.o.setPositionSmooth({ spot.x, spot.y, spot.z }, false, false)
          -- An exhausted planet stays face down.
          if crooked then
            item.o.setRotationSmooth({ 0, spot.turn, item.o.is_face_down and 180 or 0 }, false, false)
          end
          moved = moved + 1
        end
      end
    end
  end
  return moved
end

-- Where a new card goes in a player's area: to its group, or else to any free spot, as for
-- people and for cards without a group.
function spotForCard(bot, seats, item)
  if isBot(bot) then
    item.group = item.group or groupOf(item.name, bot, factionNotes())
    if item.group then arrangeCards(bot, seats, { item }) end
  end
  return item.spot or freeSpot(seats, bot, item.near)
end

-- ---- Where trade goods and commodities lie: trade goods in the "Trade Goods" field of the
-- command sheet, commodities in the "Commodities" field of the faction sheet. The numbers are
-- in the sheets' own coordinates, measured from the mod's pictures. "spots" are the places for
-- tokens, about one token apart; when all are taken, the next ones go on top.
GOODS_FIELDS = {
  goods = { x1 = -1.25, x2 = 1.95, z1 = 1.2, z2 = 2.97, spots = {
    { 1.45, 2.45 }, { 0.77, 2.45 }, { 0.09, 2.45 }, { -0.59, 2.45 },
    { 1.45, 1.72 }, { 0.77, 1.72 }, { 0.09, 1.72 } } },
  commodities = { x1 = -1.41, x2 = -0.83, z1 = 0.14, z2 = 0.5, spots = {
    { -0.93, 0.225 }, { -1.12, 0.225 }, { -1.31, 0.225 },
    { -0.93, 0.415 }, { -1.12, 0.415 }, { -1.31, 0.415 } } },
}
-- On the sheets of Twilight's Fall the commodities field is higher up.
FALL_HIGHER = 0.51
FALL_SHEETS = { "A Sickening Lurch", "Avarice Rex", "El Nen Janovet", "Il Na Viroset",
                "Il Sai Lakoe", "Radiant Aur", "The Ruby Monarch", "The Saint of Swords" }
laid = {}   -- where we have just put tokens: guid -> { x, z, time }

-- The sheet that holds a player's trade goods or commodities, and the field on it. Nil if
-- the player has no such sheet yet, or it lies upside down.
function goodsField(color, commodities)
  local field = commodities and GOODS_FIELDS.commodities or GOODS_FIELDS.goods
  local sheet = nil
  if commodities then
    local faction = askMod("TI4_FACTION_HELPER", "fromColor", color)
    sheet = faction and faction.factionSheetGuid and getObjectFromGUID(faction.factionSheetGuid)
  else
    sheet = named("Command Sheet (" .. color .. ")")[1]
  end
  if not sheet or sheet.is_face_down then return nil end
  local up = 0
  if commodities then
    for _, name in ipairs(FALL_SHEETS) do
      if string.find(sheet.getName(), name, 1, true) then up = FALL_HIGHER end
    end
  end
  return sheet, field, up
end

function isGoodsToken(o)
  return string.find(string.lower(o.getName()), "tradegood", 1, true) ~= nil
      and o.type ~= "Bag" and o.type ~= "Infinite"
end

-- The next free place in that field, or nil if there is no sheet.
function goodsSpot(color, commodities)
  local sheet, field, up = goodsField(color, commodities)
  if not sheet then return nil end
  local taken, now = {}, os.time()
  for guid, p in pairs(laid) do
    if now - p.time > 8 then laid[guid] = nil else table.insert(taken, p) end
  end
  for _, o in ipairs(ofKind("goods")) do
    if isGoodsToken(o) and not laid[o.getGUID()] then table.insert(taken, o.getPosition()) end
  end
  local best, least = nil, nil
  for _, spot in ipairs(field.spots) do
    local p, count = sheet.positionToWorld({ x = spot[1], y = 0, z = spot[2] - up }), 0
    for _, t in ipairs(taken) do
      if (t.x - p.x) ^ 2 + (t.z - p.z) ^ 2 < 0.5 then count = count + 1 end
    end
    if not best or count < least then best, least = p, count end
  end
  return { x = best.x, y = sheet.getPosition().y + 1 + least * 0.4, z = best.z }
end

-- Moves a token into the right field. "commodities" says which side will be up.
function layGoods(o, color, commodities)
  local spot = goodsSpot(color, commodities)
  if not spot then return false end
  laid[o.getGUID()] = { x = spot.x, z = spot.z, time = os.time() }
  o.setLock(false)
  o.setPositionSmooth({ spot.x, spot.y, spot.z }, false, false)
  return true
end

-- Brings the tokens of a bot that lie elsewhere in its area to their fields. Those of people
-- stay where they are, and so do tokens on a card, which can belong there.
function tidyGoods(bot, seats)
  if not isBot(bot) then return end
  local positions, tokens = {}, {}
  for _, o in ipairs(ofKind("goods")) do
    local guid = o.getGUID()
    if isGoodsToken(o) and not o.held_by_color and not laid[guid] then
      positions[guid], tokens[guid] = o.getPosition(), o
    end
  end
  if not next(positions) then return end
  local cards, order = nil, {}
  for guid, color in pairs(areasOf(positions, seats)) do
    if color == bot and tokens[guid] then table.insert(order, guid) end
  end
  table.sort(order)
  for _, guid in ipairs(order) do
    local o, p = tokens[guid], positions[guid]
    local commodities = o.is_face_down ~= true
    local sheet, field, up = goodsField(bot, commodities)
    if sheet then
      local q = sheet.positionToLocal(p)
      local z = q.z + up
      if q.x < field.x1 or q.x > field.x2 or z < field.z1 or z > field.z2 then
        cards = cards or ofKind("cards")
        local onCard = false
        for _, card in ipairs(cards) do
          local c = card.getPosition()
          if math.abs(c.x - p.x) < 1.6 and math.abs(c.z - p.z) < 1.6 then onCard = true end
        end
        if not onCard then
          layGoods(o, bot, commodities)
        end
      end
    end
  end
end

function takeCard(answer, asked)
  -- Read the table again: someone may have moved a card in the meantime.
  local state, problem, goods = readTable()
  if not state then say(problem) return end
  if startSetup(state, "pick") then return end
  if signature(state) ~= asked then
    say("The table changed while I was thinking, so I'll look again.", answer.bot)
    handled = ""   -- makes watch() look at the new table
    return
  end
  local card = nil
  for _, c in ipairs(state.cards) do
    if c.guid == answer.pick and c.where == "mat" then card = c end
  end
  if not card then
    say("That card is no longer on the mat. Type !pick again.", answer.bot)
    setWait("stuck", "host", answer.bot .. " couldn't take its card. Type !pick to let it try again.")
    return
  end

  local object, spot = getObjectFromGUID(card.guid), freeSpot(state.seats, answer.bot)
  object.setLock(false)
  object.setPositionSmooth(spot, false, false)
  object.setRotationSmooth({ 0, spot.z > 0 and 0 or 180, 0 }, false, false)
  for i, g in ipairs(goods) do
    if g.card == card.guid and not layGoods(g.object, answer.bot, false) then
      g.object.setPositionSmooth({ spot.x, spot.y + 1 + i * 0.3, spot.z }, false, false)
    end
  end
  local mind = minds[answer.bot]
  mind.asked = false
  mind.memory = answer.memory or mind.memory
  say("takes " .. card.name .. "."
      .. (answer.message ~= "" and " " .. answer.message or ""), answer.bot)
  remember(answer.bot .. " took " .. card.name .. ".")
  if answer.message ~= "" then remember(answer.bot .. " said: " .. answer.message) end
end

-- Everything on the table that the bots react to, as one text. Exact positions
-- are left out, so nudging a card or moving ships changes nothing here.
function signature(state)
  local parts = {}
  for _, c in ipairs(state.cards) do
    table.insert(parts, c.guid .. "=" .. c.where .. "+" .. c.trade_goods)
  end
  table.sort(parts)
  return state.speaker .. "|" .. table.concat(state.players, ",")
      .. "|" .. table.concat(parts, ",")
end

-- Asks the mod for its report about the whole table, and calls continue(report). It is
-- nil if the mod doesn't answer within 25 seconds.
function gatherReport(continue)
  local block = named("TI4_GAME_DATA_HELPER")[1]
  local mine = request
  local function finish(report)
    if onReport and mine == request then
      onReport = nil
      continue(report)
    end
  end
  onReport = finish
  givePlanetSizes()
  local asked = block and pcall(function()
    block.call("asyncGatherData", { guid = self.getGUID(),
                                    callbackFunctionName = "onModReport", request = mine })
  end)
  if asked then
    Wait.time(function() finish(nil) end, 25)
  else
    finish(nil)
  end
end

-- The mod calls this. We add what its report lacks, and take out what players must not
-- see: it lists the secret objectives in the hands of seats without a person. Its own parts are
-- copied at once, and the rest is read one part per frame.
function onModReport(answer)
  if not onReport or answer.params.request ~= request then return end
  local report, data, done, steps = {}, answer.data, onReport, {}
  -- If one part fails, the bots still get the others.
  local function add(part, read)
    local ok, result = pcall(function() return ownCopy(read()) end)
    if ok then
      report[part] = result
    else
      print("The bots can't read this part of the table: " .. part .. ". " .. tostring(result))
    end
  end
  for _, part in ipairs({ "round", "scoreboard", "laws", "turn", "hexSummary", "players" }) do
    add(part, function() return data[part] end)
  end
  add("turns_on", function() return Turns.enable end)
  if turns then report.turn, report.turns_on = turns.current, true end
  add("objectives", function()
    local decks = {}
    for _, deck in ipairs({ "Public Objectives I", "Public Objectives II" }) do
      decks[deck] = ownCopy((data.objectives or {})[deck])
    end
    return decks
  end)
  map, reading = nil, request
  local seats = askMod("TI4_FACTION_HELPER", "allFactions") or {}
  for part, field in pairs({ commodity_limits = "commodities", homes = "home" }) do
    add(part, function()
      local values = {}
      for color, faction in pairs(seats) do values[color] = faction[field] end
      return values
    end)
  end
  local function inTurn(part, read) table.insert(steps, function() add(part, read) end) end
  inTurn("planets", function() return askMod("TI4_SYSTEM_HELPER", "getColorToResInfCards", true) end)
  inTurn("ready", function() return askMod("TI4_SYSTEM_HELPER", "getColorToResInfCards", false) end)
  inTurn("systems", systemsOnTable)
  inTurn("stacked", noticeStacked)
  inTurn("ingress", ingressTiles)
  inTurn("thunders_edge", thundersEdgeTile)
  inTurn("neutral", neutralUnits)
  inTurn("unit_stats", function()   -- the values of everyone's units, with upgrades
    local values = {}
    for color, overrides in pairs(askMod("TI4_UNIT_HELPER", "getColorToUnitOverrides") or {}) do
      values[color] = askMod("TI4_UNIT_HELPER", "getUnitAttributes", overrides)
    end
    return values
  end)
  inFrames(steps, function()
    if onReport == done then done(report) end
  end)
end

-- Only the systems that are on the table, and only what the bots need.
function systemsOnTable()
  local found = {}
  for _, one in ipairs(mapTiles()) do
    local system = one.system
    if system.tile then
      local planets = {}
      -- Those that were destroyed too, because the mod still counts them in its text about the map.
      for _, p in ipairs(system.all or system.planets or {}) do
        table.insert(planets, { destroyed = p.destroyed, name = p.name, resources = p.resources or 0,
          influence = p.influence or 0, trait = p.trait, tech = p.tech, legendary = p.legendary })
      end
      found[tostring(system.tile)] = { planets = planets,
        wormholes = system.wormholes, anomalies = system.anomalies }
    end
  end
  return found
end

-- The numbers of the map tiles with an Ingress Token on them. The mod can lay the tiles of the
-- Fracture on the table during setup, so only these tokens show that it has come into play.
function ingressTiles()
  local found = {}
  for _, tile in ipairs(tilesWith("Ingress Token")) do
    if not tile.fracture then table.insert(found, tile.number) end
  end
  return found
end

-- The map tile below each object with this name: { number, fracture }.
function tilesWith(name)
  local positions, tiles, tokens, found = {}, {}, {}, {}
  for _, o in ipairs(named(name)) do
    positions[o.getGUID()] = o.getPosition()
    table.insert(tokens, o.getGUID())
  end
  if #tokens == 0 then return found end
  for _, one in ipairs(mapTiles()) do
    if one.system.tile then
      positions[one.guid] = one.o.getPosition()
      tiles[one.guid] = { number = tostring(one.system.tile), fracture = one.system.fracture ~= nil and one.system.fracture ~= false }
    end
  end
  local hexes, tileAt = hexesOf(positions), {}
  for guid, tile in pairs(tiles) do
    if hexes[guid] then tileAt[hexes[guid]] = tile end
  end
  for _, guid in ipairs(tokens) do
    local tile = hexes[guid] and tileAt[hexes[guid]]
    if tile then table.insert(found, tile) end
  end
  return found
end

-- Units that belong to nobody, such as pirates. The mod names them "Neutral Cruiser" and so on,
-- but leaves them out when it is asked for units. Returns those on the map, or only those in the
-- system "number": { guid, type, color, count, damaged, token, tile, planet }.
NEUTRAL = "Neutral"
NEUTRAL_UNITS = { "Carrier", "Cruiser", "Destroyer", "Dreadnought", "Fighter", "Flagship",
                  "Infantry", "Mech", "PDS", "Space Dock", "War Sun" }
function neutralUnits(number)
  local pieces, positions, tiles, found = {}, {}, {}, {}
  for _, o in ipairs(ofKind("neutral")) do
    local kind = string.match(o.getName(), "^Neutral (.+)$")
    if kind and has(NEUTRAL_UNITS, kind) and not has({ "Bag", "Infinite" }, o.type)
        and not o.held_by_color then
      table.insert(pieces, { o = o, type = kind })
      positions[o.getGUID()] = o.getPosition()
    end
  end
  if #pieces == 0 then return found end
  local systems = mapSystems()
  for _, one in ipairs(mapTiles()) do
    if one.system.tile and (not number or tostring(one.system.tile) == tostring(number)) then
      tiles[one.guid], positions[one.guid] = one.o, one.o.getPosition()
    end
  end
  local hexes, tileAt = hexesOf(positions), {}
  for guid in pairs(tiles) do
    if hexes[guid] then tileAt[hexes[guid]] = guid end
  end
  for _, piece in ipairs(pieces) do
    local guid, p = piece.o.getGUID(), piece.o.getPosition()
    local tile = hexes[guid] and tileAt[hexes[guid]]
    if tile then
      local system, planet = systems[tile], nil
      -- Ground forces are always on a planet, even if they stand a little beside it.
      if has({ "Infantry", "Mech", "PDS", "Space Dock" }, piece.type) then
        planet = planetAt(tiles[tile], system, p) or nearestPlanet(tiles[tile], system, p)
      end
      local z = piece.o.getRotation().z % 360
      table.insert(found, { guid = guid, type = piece.type, color = NEUTRAL, count = 1,
        damaged = z > 90 and z < 270, token = false, tile = tostring(system.tile), planet = planet })
    end
  end
  return found
end

-- The number of the map tile that the planet Thunder's Edge lies on, or nil.
function thundersEdgeTile()
  local positions, tiles = {}, {}
  for _, o in ipairs(named("Thunder's Edge Token")) do
    if not o.is_face_down then positions.planet = o.getPosition() end
  end
  if not positions.planet then return nil end
  for _, one in ipairs(mapTiles()) do
    if one.system.tile then
      positions[one.guid], tiles[one.guid] = one.o.getPosition(), tostring(one.system.tile)
    end
  end
  local hexes = hexesOf(positions)
  for guid, tile in pairs(tiles) do
    if hexes.planet and hexes[guid] == hexes.planet then return tile end
  end
  return nil
end

function rememberChanges(state)
  local now = { speaker = state.speaker }
  for _, c in ipairs(state.cards) do now[c.name] = c.where end
  if lastCards then
    for name, where in pairs(now) do
      if lastCards[name] ~= where then
        if name == "speaker" then
          remember("The speaker is now " .. where .. ".")
        elseif where == "mat" then
          remember(name .. " went back to the mat.")
        elseif where ~= "unknown" then
          remember(where .. " took " .. name .. ".")
        end
      end
    end
  end
  lastCards = now
end

-- Sends the table to bot.py. "bot" is the one that has to speak, or nil if bot.py
-- should find out whose turn it is.
function tradedWith(color)
  local list = {}
  for _, other in ipairs(turns.order) do
    if (turns.traded or {})[pairOf(color, other)] then table.insert(list, other) end
  end
  return list
end

function ask(state, trigger, bot)
  busySince = os.time()
  request = request + 1
  -- Answers to these only show something or tidy up, so a pause lets them come.
  asking = not has({ "table", "tidy", "conditions", "unlock" }, trigger)
      and { request = request, trigger = trigger, bot = bot, chat = newChat } or nil
  local asked = signature(state)
  local talking = has({ "talk", "overheard", "gameover", "table", "settle", "tidy", "clash", "resolve",
                        "approach", "react", "conditions", "unlock" }, trigger)
  if not talking and trigger ~= "agenda" and trigger ~= "deal" then handled = asked end
  -- A new decision ends the wait for an answer.
  if question and (not talking or (bot == question.from and not question.onTurn)) then
    question = nil
  end
  state.trigger = trigger
  state.target = bot
  state.game = game
  state.history = history
  state.people = getSeatedPlayers()
  state.bots = {}
  state.factions = factions
  state.turns = turns and { order = turns.order, passed = turns.passed, current = turns.current,
                            number = turns.number,
                            offered = turns.offered, refused = turns.refused, traded = tradedWith(turns.current),
                            clashed = turns.clashed, heard = turns.heard, avoid = turns.avoid }
  state.cards_back = cardsBack.count
  state.cards_kept = cardsBack.kept
  state.pacts, state.talks = pacts, talksOn
  state.requests = requestList()
  state.leaders_done = leadersDone
  state.trading = turns ~= nil or agenda.guid ~= nil
  state.vote = agenda.guid and { guid = agenda.guid, name = agenda.name, number = agenda.number + 1,
                                 data = agenda.data, traded = agenda.traded } or nil
  state.next_round = betweenRounds()
  if trigger == "clash" or trigger == "resolve" then
    local c = turns.clash
    state.clash = { from = c.from, with = c.with, tile = c.tile, kind = c.kind, does = c.does,
                    action = c.action, reply = c.reply }
  end
  if trigger == "approach" then state.approach = turns.approach end
  if trigger == "react" then state.upset = turns.upset end
  state.deal = trigger == "deal" and deal or nil
  state.agendas_done = agenda.number >= 2
  if trigger == "turn" then state.tries = turns.tries end
  if trigger == "follow" then
    state.follow, state.tries = turns.follow, turns.follow.tries
  end
  if trigger == "settle" then
    local item = work.settle[1]
    if item.kind == "Tokens" then
      local tokens = tokensOf(item.bot) or { tactics = {}, fleet = {}, strategy = {}, loose = {} }
      item.pools = { tactics = #tokens.tactics, fleet = #tokens.fleet, strategy = #tokens.strategy }
      item.loose = #tokens.loose
    end
    state.settle, state.tries = item, work.tries
  end
  for _, color in ipairs(activeBots()) do
    local mind = getMind(color)
    state.bots[color] = { hand = readHand(color) or {}, memory = mind.memory, peek = mind.peek, below = mind.below,
                          asked_this_turn = mind.asked, saw_all_cards_on_mat = mind.sawStart }
  end
  if trigger == "overheard" then
    state.new_chat = newChat
    newChat = {}
    chatSince = nil
  end
  if trigger == "overheard" then   -- this check doesn't need the whole table
    send(state, trigger, talking, asked)
  else
    gatherReport(function(report)
      state.report = report
      local steps = {}
      if report then
        steps = { function() report.open = openCards(state.seats) end, function()
          report.leader_facts = leaderFacts(report.open or {})
        end, function()
          report.expedition = readExpedition()
          report.breakthroughs = {}
          for color in pairs(breakthroughs) do table.insert(report.breakthroughs, color) end
        end }
      end
      if has({ "turn", "tidy", "agenda" }, trigger)
          or state.settle and has({ "Scoring", "Bonus" }, state.settle.kind) then
        table.insert(steps, function() state.loose = looseCards(state.seats) end)
      end
      inFrames(steps, function()
        reading = nil
        send(state, trigger, talking, asked)
      end)
    end)
  end
end

-- A question to bot.py that got no answer doesn't count as a try, and is asked again.
function askAgain(trigger)
  if trigger == "turn" and turns then turns.tries = turns.tries - 1 end
  if trigger == "follow" and turns and turns.follow then
    turns.follow.tries = turns.follow.tries - 1
  end
  local item = turns and ({ clash = turns.clash, resolve = turns.clash,
                            approach = turns.approach, react = turns.upset })[trigger]
  if item then item.tries = item.tries - 1 end
  if trigger == "settle" and work.tries then work.tries = work.tries - 1 end
  if trigger == "change" then handled = "" end   -- look at the table again
end

function send(state, trigger, talking, asked)
  local mine = request
  post(state, function(r)
    if mine ~= request then return end
    busySince = nil
    if r.is_error then
      jobs = {}
      askAgain(trigger)
      cantReach(r.error, offline and (trigger == "change" or trigger == "overheard"))
      return
    end
    backOnline()
    handle(JSON.decode(r.text), trigger, talking, asked)
  end)
end

function handle(answer, trigger, talking, asked)
  touched = os.time()
  local bot = answer.bot
  noticeTurn(answer, trigger)
  if answer.tidy then putAway(answer.tidy) end
  if answer.draws then drawRules = answer.draws end
  if answer.unlocks then unlockLeaders(answer.unlocks) end
  if answer.pick then
    takeCard(answer, asked)
  elseif answer.offer then
    offerTrade(answer)
  elseif answer.clash then
    startClash(answer)
  elseif answer.reply then
    playReply(answer.reply)
  elseif answer.resolve then
    playResolve(answer.resolve)
  elseif answer.approach then
    playApproach(answer.approach)
  elseif answer.react then
    playReact(answer.react)
  elseif answer.play or answer["pass"] or answer.stuck then
    playTurn(answer)
  elseif answer.follow then
    playFollow(answer)
  elseif answer.fight then
    playFight(answer.fight)
  elseif answer.deal then
    playDeal(answer.deal)
  elseif answer.agenda then
    playAgenda(answer.agenda)
  elseif trigger == "settle" and not answer.quiet then
    playSettle(answer.settle, answer.why or answer.message and "bot.py had an error, which its window shows",
               answer.help)
  elseif answer.lines then
    for _, line in ipairs(answer.lines) do say(line) end
  elseif answer.respond then
    for _, color in ipairs(answer.respond) do
      -- A bot that waits for one player's answer isn't disturbed by other chat.
      if not (question and question.onTurn and question.from == color) then
        addJob(color, "talk")
      end
    end
  elseif answer.ask or answer.say then
    local mind = minds[bot]
    mind.memory = answer.memory or mind.memory
    local answered = question and question.to == bot and question or nil
    if answered and not answered.onTurn then question = nil end
    if answer.ask then
      if not talking then mind.asked = true end
      if not talking or not question then
        question = { from = bot, to = answer.ask, deadline = os.time() + 60,
                     onTurn = not talking }
      end
      say(answer.ask .. ": " .. answer.say, bot)
      remember(bot .. " asked " .. answer.ask .. ": " .. answer.say)
      noticeQuestion(bot, answer.ask, answer.say, question.onTurn and question.from == bot)
    else
      say(answer.say, bot)
      remember(bot .. " said: " .. answer.say)
    end
    if answer.proposal and not deal and not (turns and turns.clash) then
      proposeDeal(bot, answer.proposal.to, answer.proposal)
    end
    lastSpeaker = bot
    if trigger ~= "gameover" then botSpoke(answered, answer.ask) end
  elseif answer.message and (trigger ~= "change" or answer.message ~= lastNotice) then
    lastNotice = answer.message
    say(answer.message, bot)
  end
end

-- Bots can talk to each other: one that is asked answers, and the one that asked
-- hears it. MAX_BOT_CHAT stops them from going on forever.
function botSpoke(answered, to)
  if answered and answered.onTurn then
    addJob(answered.from, "answered")
    return
  end
  local listener = to or (answered and answered.from)
  if listener and has(activeBots(), listener) and botChat < MAX_BOT_CHAT then
    botChat = botChat + 1
    addJob(listener, "talk")
  end
end

-- Planning a round can take a few minutes, so people should know that nothing is stuck.
function noticeThinking()
  if busySince and os.time() - busySince >= 40 and thinkingAbout ~= request then
    thinkingAbout = request
    say("The bots are still thinking. Planning a round can take a few minutes.")
  end
end

function isBusy()
  return busySince ~= nil and os.time() - busySince < 420
end

---------------------------------------------------------------- the action phase

function isBot(color)
  return has(activeBots(), color)
end

-- The seats with strategy cards, lowest initiative first. The mod also knows about
-- Naalu's zero token.
function turnOrder(state)
  local found = askMod("TI4_STRATEGY_CARD_HELPER", "getInitiativeOrder", {})
  local order = found and found.order or {}
  if #order == 0 then
    local first = {}
    for _, c in ipairs(state.cards) do
      if c.where ~= "mat" and c.where ~= "unknown" then
        first[c.where] = math.min(first[c.where] or 99, CARDS[c.name])
      end
    end
    for color in pairs(first) do table.insert(order, color) end
    table.sort(order, function(a, b) return first[a] < first[b] end)
  end
  local list = {}
  for _, color in ipairs(order) do
    if #players == 0 or has(players, color) then table.insert(list, color) end
  end
  return list
end

-- The "Active/Passed" tile of a seat.
function passedTile(color)
  return named("Active/Passed (" .. color .. ")")[1]
end

function showPassed(color, passed)
  local tile = passedTile(color)
  if tile and (tile.is_face_down == true) ~= passed then tile.flip() end
end

-- fresh = the action phase has just begun, so nobody has passed yet.
function startTurns(fresh)
  if #botSeats == 0 then say("Type !bots first, so that I know which seats are bots.") return end
  local state, problem = readTable()
  if not state then say(problem) return end
  local order, passed, first = turnOrder(state), {}, nil
  for _, color in ipairs(order) do
    local tile = passedTile(color)
    if fresh then
      showPassed(color, false)
    elseif tile and tile.is_face_down then
      passed[color] = true
    end
    if not first and not passed[color] then first = color end
  end
  if not first then say("I see nobody who can take a turn. Has everyone taken a strategy card?") return end
  phaseOpen = false
  tokensDue = false
  agenda, agendaDue = { number = 0 }, false
  endVotePacts(true)
  clearWait("agenda")
  dropScoring()
  upkeep = nil
  if fresh then scoredNow = {} end
  undoList = {}
  handled = signature(state)
  cancelRequest()
  turns = { order = order, passed = passed, number = 0, followed = {} }
  cardsBack.played = true
  for _, c in ipairs(state.cards) do
    if c.used and not fresh then turns.followed[c.guid] = true end
  end
  say("The action phase begins. Order: " .. table.concat(order, ", ") .. ".")
  giveTurn(first)
end

-- The mod calls this after "Place Trade Goods and Set Turns" on the strategy card mat.
function onPlaceTradeGoodsAndSetTurns()
  if #botSeats > 0 then startTurns(true) end
end

-- Ignores an answer that is still on its way.
function cancelRequest()
  request = request + 1
  busySince = nil
  onReport = nil
end

-- "back" is true after !undo, while cards are still on their way back.
function giveTurn(color, back)
  touched = os.time()
  local again = turns.current == color
  turns.current = color
  turns.number = turns.number + 1
  turns.tries = 0
  turns.played, turns.confirm, turns.paused, turns.warned = nil, nil, nil, nil
  turns.follow, turns.todo, turns.flipped, turns.ending = nil, nil, nil, nil
  turns.moves, turns.closing, turns.asked, turns.closed = nil, nil, nil, nil
  turns.fight, turns.fought, turns.owners, turns.activated = nil, nil, nil, nil
  turns.helped, turns.helpCard, turns.helpEnding = nil, nil, nil
  turns.traded, turns.offered = {}, {}
  turns.clash, turns.clashed, turns.avoid = nil, nil, nil
  turns.approach, turns.upset, turns.leaving = nil, nil, nil
  turns.pacts = ownCopy(pacts)   -- for !undo
  clearWait("clash")
  if deal then endDeal("The trade offer is off, because the turn is over.") end
  takeNotes()
  work = {}
  clearFightWaits()
  if isBot(color) then
    local state = readTable()
    if state then
      tidyGoods(color, state.seats)
      tidySupports(color, state.seats)
      if not back then
        local ok, problem = pcall(arrangeCards, color, state.seats)
        if not ok then print("The bots couldn't line up their cards: " .. tostring(problem)) end
      end
      turns.moves = nil   -- !undo doesn't take this back
    end
  end
  announceTurn(again)
end

function announceTurn(again)
  local color = turns.current
  turns.forBot = isBot(color)
  clearWait("turn")
  clearWait("stuck")
  setGameTurn(color)
  say("It's " .. color .. "'s turn" .. (again and " again." or "."))
  if not turns.forBot then
    setWait("turn", color, "It's your turn" .. (again and " again" or "")
            .. ". Type !done when you've finished it, or !pass to pass. If you play a strategy "
            .. "card, turn it face down, so that the bots can use its secondary ability.",
            "It's your turn. Type !done after it, or !pass. Turn a strategy card face down "
            .. "when you play it.")
  end
end

-- Shows the turn in the game itself too. It may refuse a seat without a person. Then its own
-- turn system stays off during the bots' turns, so that it doesn't give them to someone else.
function setGameTurn(color)
  turnSetAt = os.time()
  local possible = color and (unseatedTurns ~= false or has(getSeatedPlayers(), color))
  pcall(function()
    if not possible then Turns.enable = false return end
    Turns.type = 2
    Turns.reverse_order = false
    Turns.order = turns.order
    Turns.enable = true
    Turns.turn_color = color
  end)
  if not possible or has(getSeatedPlayers(), color) then return end
  local number = turns.number
  Wait.time(function()
    if not turns or turns.number ~= number then return end
    local ok, now = pcall(function() return Turns.turn_color end)
    unseatedTurns = ok and now == color
    if not unseatedTurns then pcall(function() Turns.enable = false end) end
  end, 1)
end

-- The game's own "End Turn" button also ends a person's turn.
function onPlayerTurn(player, previous)
  touched = os.time()
  if not turns or turns.forBot or not previous or previous.color ~= turns.current
      or os.time() - turnSetAt < 3 then return end
  local number = turns.number
  Wait.time(function()
    if turns and turns.number == number then endPersonsTurn("done") end
  end, 0.2)
end

function saveTurn()
  table.insert(undoList, ownCopy(turns))
  if #undoList > 20 then table.remove(undoList, 1) end
end

function nextTurn(passes)
  local color = turns.current
  -- First a bot that this turn has hurt may say something about it.
  if turns.upset and not turns.leaving and auto and talksOn and isBot(turns.upset.bot) then
    turns.leaving = passes and "pass" or "done"
    clearWait("turn")
    return
  end
  saveTurn()
  if passes then
    turns.passed[color] = true
    showPassed(color, true)
    remember(color .. " passed.")
  end
  local at = 1
  for i, c in ipairs(turns.order) do
    if c == color then at = i end
  end
  for i = 1, #turns.order do
    local c = turns.order[(at + i - 1) % #turns.order + 1]
    if not turns.passed[c] then giveTurn(c) return end
  end
  endPhase()
end

function endPhase()
  local order = turns.order
  turns = nil
  clearWait("clash")
  tokensDue = true
  cancelRequest()
  clearWait("turn")
  clearWait("stuck")
  setGameTurn(nil)
  Wait.time(function()
    if turns then return end   -- someone typed !undo
    for _, color in ipairs(order) do showPassed(color, false) end
  end, 2)
  remember("The action phase ended.")
  say("Everyone has passed, so the action phase is over.")
  if auto then
    startScoring(order)
  else
    say("Type !score if the bots should score their objectives now.")
    finishScoring()
  end
end

---------------------------------------------------------------- scoring

-- The bots score in initiative order, one after the other.
function startScoring(order)
  scoring = scoring or { moves = {}, failed = {}, before = {} }
  work.settle = work.settle or {}
  local people, count = {}, 0
  for _, color in ipairs(order) do
    if not isBot(color) then
      table.insert(people, color)
    elseif not scoredNow[color] then
      scoring.before[color] = table.concat(people, ", ")
      table.insert(work.settle, { bot = color, kind = "Scoring" })
      count = count + 1
    end
  end
  if count == 0 then finishScoring() return end
  setWait("turn", "host", "The action phase is over, and the bots score their objectives first. "
          .. "Please wait with the status phase until I say that they are done.")
end

function scoringLeft()
  for _, item in ipairs(work.settle or {}) do
    if item.kind == "Scoring" then return true end
  end
  return false
end

-- Forgets the bots that haven't scored yet, and returns them.
function dropScoring()
  local rest, dropped = {}, {}
  for _, item in ipairs(work.settle or {}) do
    if item.kind == "Scoring" then table.insert(dropped, item.bot) else table.insert(rest, item) end
  end
  work.settle = rest
  scoring = nil
  return dropped
end

function finishScoring()
  local failed = scoring and scoring.failed or {}
  if #failed > 0 then
    say("Can't score an objective this round: " .. table.concat(failed, ", ") .. ".")
    scoring.failed = {}
  end
  if scoring and scoring.won then
    setWait("turn", "host", "A bot has enough victory points to win. If the game is over, type !gameover "
            .. "with the winner. The bots don't go on with the status phase by themselves.")
    return
  end
  if startUpkeep() then return end
  setWait("turn", "host", (next(scoredNow) and "The bots have scored. " or "The action phase is over. ")
          .. "Score your own objectives, do the rest of the status phase for everyone, and "
          .. "end it with \"Return Strategy Cards and End Status Phase\" on the strategy card mat. "
          .. "When action cards are dealt, type !deal actions, and the bots take theirs. "
          .. "At the end, the bots divide their command tokens themselves.")
end

-- ---- What the bots do for everyone between two action phases, with the mod's own tools

-- What a block of the mod does. Returns true if it took the call.
function tellMod(block, functionName, parameters)
  local o = named(block)[1]
  return o ~= nil and pcall(function() o.call(functionName, parameters) end)
end

-- The people who play, in initiative order. Someone who only watches isn't one of them.
function peopleOf(order)
  local people = {}
  for _, color in ipairs(order) do
    if not isBot(color) then table.insert(people, color) end
  end
  return people
end

-- How many strategy cards lie at the seats, and at how many different ones.
function cardsAtSeats(state)
  local held, at, seatsWith = 0, {}, 0
  for _, c in ipairs(state.cards) do
    if c.where ~= "mat" then
      held = held + 1
      if not at[c.where] then at[c.where], seatsWith = true, seatsWith + 1 end
    end
  end
  return held, seatsWith
end

-- After the bots have scored. Returns true if the bots do the status phase.
function startUpkeep()
  if not auto or not phases or upkeep then return upkeep ~= nil end
  local state = readTable()
  if not state or cardsAtSeats(state) == 0 then return false end
  if #named("Strategy Card Mat") == 0 or #named("TI4_STRATEGY_CARD_HELPER") == 0 then return false end
  upkeep = { step = "score", at = os.time() + 10, waiting = peopleOf(turnOrder(state)),
             open = #readObjectives(state).open }
  askToScore()
  return true
end

-- One person after the other scores. With bots only, there is a short pause.
function askToScore()
  local color = upkeep.waiting[1]
  local rest = "reveal the next public objective, deal action cards, return and hand out command "
      .. "tokens, ready cards, repair units and return the strategy cards"
  if color then
    setWait("turn", color, "Score your objectives, then type !done. "
            .. (#upkeep.waiting > 1 and "After you, " .. table.concat(upkeep.waiting, ", ", 2) .. " scores. "
                or "Then I " .. rest .. "."), "Score your objectives, then type !done.")
  else
    setWait("turn", "host", "In 10 seconds I " .. rest .. ". Type !hold if you need longer, or !done "
            .. "to go on at once.", nil, 9999, true)
    say(waits.turn.text)
  end
end

-- !done outside the action phase. Returns true if it was for this.
function upkeepDone(color)
  if not upkeep then return false end
  if upkeep.over then say("There is nothing left to do in the status phase.") return true end
  local held = upkeep.held
  upkeep.held = nil
  local to = upkeep.step == "score" and upkeep.waiting[1]
  if to then
    local host = receiver("host")
    if color ~= to and (color ~= host or has(getSeatedPlayers(), to)) then
      say("I wait for " .. to .. ", who scores first.")
      upkeep.held = held
      return true
    end
    table.remove(upkeep.waiting, 1)
    clearWait("turn")
    if upkeep.waiting[1] then askToScore() return true end
  end
  clearWait("turn")
  upkeep.at = os.time()
  touched = os.time()
  return true
end

function upkeepHold()
  upkeep.held = true
  setWait("turn", "host", (upkeep.step == "turns" and "The action phase" or "The status phase")
          .. " waits. Type !done to go on.")
end

-- The next public objective: the first stage II one comes after all of stage I.
-- Returns true, or "none" when all of them are open, or false if it can't.
function revealNext(state)
  local found = readObjectives(state)
  for stage = 1, 2 do
    local more = #found.downs[stage] > 0 or found.opens[stage] < PUBLIC_SPOTS.count
        and not (stage == 1 and #found.downs[2] > 0)
    if more then return revealPublic(1, found, stage) end
  end
  return "none"
end

-- The end of the game: nobody has enough points, but there is no objective left to reveal.
function endOfObjectives()
  upkeep.over = true
  setWait("turn", "host", "All public objectives are open already, so the game ends now. The player "
          .. "with the most victory points wins. If several have the most, it's the first of them in "
          .. "initiative order. Then type !gameover with the winner.")
end

-- Something went wrong, so a person takes over.
function upkeepFails(text)
  upkeep = nil
  setWait("turn", "host", text)
end

-- Called every 2 seconds outside the action phase, when the bots have nothing else to do.
-- Returns true if nothing else may happen now.
function driveUpkeep(state)
  if not upkeep then return false end
  if not auto or not phases or upkeep.held or upkeep.over then return true end
  local held, seatsWith = cardsAtSeats(state)
  if held == 0 then   -- someone has ended the status phase already
    if upkeep.step ~= "ending" then
      upkeep = nil
      clearWait("turn")
    end
    return false
  end
  if upkeep.step == "ending" and upkeep.kept then return false end
  if upkeep.step == "score" and upkeep.waiting[1] or os.time() < upkeep.at then
    return upkeep.step ~= "ending"
  end
  if upkeep.step == "score" then
    clearWait("turn")
    upkeep.step = "reveal"
    local found = readObjectives(state)
    local before = {}
    for _, name in ipairs(found.open) do before[name] = true end
    upkeep.before = before
    if #found.open <= upkeep.open then   -- else someone has just done it
      local done = revealNext(state)
      if done == "none" then endOfObjectives() return true end
      if not done then
        say("I can't reveal the next public objective. Please turn it up yourself.")
      end
    end
    upkeep.at = os.time() + 4
  elseif upkeep.step == "reveal" then
    for _, name in ipairs(readObjectives(state).open) do
      if not upkeep.before[name] then
        say("The new public objective is " .. name .. ".")
        remember("The new public objective is " .. name .. ".")
      end
    end
    upkeep.before = nil
    upkeep.step, upkeep.at = "people", os.time()
  elseif upkeep.step == "people" then
    local seatedNow, missing = {}, {}
    for _, color in ipairs(peopleOf(turnOrder(state))) do
      table.insert(has(getSeatedPlayers(), color) and seatedNow or missing, color)
    end
    if #missing > 0 then
      say("Please draw the action cards of " .. table.concat(missing, ", ") .. " yourselves.")
    end
    if #seatedNow > 0 and not tellMod("TI4_STRATEGY_CARD_HELPER", "dealAllActionCards", seatedNow) then
      say("I can't deal action cards to people. Please draw yours.")
    end
    -- The mod deals one card after the other, and the bots draw from the same deck.
    upkeep.step, upkeep.at = "bots", os.time() + (#seatedNow > 0 and 2 + 2 * #seatedNow or 0)
  elseif upkeep.step == "bots" then
    upkeep.step, upkeep.at = "end", os.time() + 3
    if not upkeep.dealt then dealCards("actions") end
  elseif upkeep.step == "end" then
    upkeep.step, upkeep.at = "ending", os.time() + 20
    say("The mod ends the status phase now.")
    if not tellMod("TI4_STRATEGY_CARD_HELPER", "endStatusPhase") then
      upkeepFails("I can't end the status phase. Please click \"Return Strategy Cards and End Status "
                  .. "Phase\" on the strategy card mat, twice.")
    end
  elseif upkeep.step == "ending" then
    -- A card can stay with its owner, because of Political Stability.
    if seatsWith == 1 and held <= 2 then
      upkeep.kept = true
      handled = ""
    else
      upkeepFails("The status phase isn't over: " .. held .. " strategy cards are still at the seats. Please "
                  .. "click \"Return Strategy Cards and End Status Phase\" on the strategy card mat, twice.")
    end
    return false
  elseif upkeep.step == "turns" then
    clearWait("turn")
    if upkeep.clicked then
      upkeepFails(START_BUTTON)
    else
      upkeep.clicked, upkeep.at = true, os.time() + 10
      if not tellMod("Strategy Card Mat", "placeTradeGoodsAndSetTurns") then upkeepFails(START_BUTTON) end
    end
  end
  return true
end

START_BUTTON = "Everyone has a strategy card. Click \"Place Trade Goods and Set Turns\" "
    .. "on the strategy card mat, twice. Then the action phase begins."

-- !phases turns all of this off or on.
function phasesCommand()
  phases = not phases
  say(phases and "I run the status phase, reveal the agendas and start the action phase again."
      or "I don't run the phases any more. You end the status phase, reveal agendas with !agenda and "
         .. "place the trade goods yourselves.")
  if not phases then
    if upkeep and upkeep.step == "turns" then
      upkeepFails(START_BUTTON)
    elseif upkeep then
      upkeepFails("Please do the rest of the status phase for everyone. Action cards for the bots: !deal actions. "
                  .. "End it with \"Return Strategy Cards and End Status Phase\" on the strategy card mat.")
    end
    if agenda.nextAt then agendaWaits() end
  end
end

-- For !score.
function scoreAll()
  if turns then say("The bots score after the action phase. It isn't over yet.") return end
  if isBusy() or isWorking() then say("I am still thinking.") return end
  local state, problem = readTable()
  if not state then say(problem) return end
  local order = turnOrder(state)
  if #order == 0 then
    say("I see no strategy cards at the seats, so the status phase seems to be over already.")
    return
  end
  startScoring(order)
end

-- What a bot decided to score, and if it wins the game with that.
function playScoring(item, answer)
  local bot = item.bot
  if answer and answer.nothing then
    if scoring and not scoredNow[bot] then table.insert(scoring.failed, bot) end
  elseif answer then
    scoredNow[bot] = true
    local total = answer.had + answer.points
    if answer.points > 0 and total >= answer.target then
      local before = scoring and scoring.before[bot] or ""
      local keep = scoring
      dropScoring()   -- nobody after it in initiative order can win any more
      scoring = keep
      say(bot .. " has " .. total .. " victory points and wins the game!"
          .. (before ~= "" and " Only " .. before .. " could still win instead, by scoring enough, "
              .. "because of the lower initiative." or "")
          .. " Type !gameover " .. bot .. " won when the game is over.")
      scoring = scoring or { moves = {}, failed = {}, before = {} }
      scoring.won = true   -- there is no status phase after that
      remember(bot .. " reached " .. total .. " victory points.")
    end
  end
  if not scoringLeft() then finishScoring() end
end

-- Called every 2 seconds. Returns true if it asked bot.py something.
function driveTurns(state)
  if work.checkAt then
    if os.time() >= work.checkAt then checkMoves(state) end
    return false
  end
  if turns and turns.fight then return driveFight(state) end
  if work.settle and #work.settle > 0 then return driveSettle(state) end
  if driveDeal(state) then return true end
  if not turns then return not driveUpkeep(state) and driveAgenda(state) end
  if turns.follow then return driveFollow(state) end
  if turns.leaving then return driveLeaving(state) end
  if turns.clash then return driveClash(state) end
  local color = turns.current
  local bot = isBot(color)
  if turns.confirm then return false end
  if bot ~= turns.forBot then announceTurn(false) return false end
  if not bot then
    if turns.approach and not turns.approach.answered then return driveApproach(state) end
    -- Turning the tile over is another way to pass.
    local tile = passedTile(color)
    if tile and tile.is_face_down and os.time() - turnSetAt >= 3 then
      personPasses(state)
      return false
    end
    -- A strategy card that stays face down has been played.
    local card = playedCard(state)
    if card and turns.flipped == card.guid then
      startFollow(card)
      return driveFollow(state)
    end
    turns.flipped = card and card.guid or nil
    return false
  end
  if turns.paused or not auto or os.time() - turnSetAt < 2 then return false end
  if turns.tries >= 2 then
    turns.paused = true
    setWait("stuck", "host", color .. " couldn't take its turn, because bot.py gave no usable answer twice. "
            .. "Its window may show why. Type !turn to let it try again, "
            .. "or !skip to go on.")
    return false
  end
  turns.tries = turns.tries + 1
  ask(state, "turn", color)
  return true
end

-- The strategy card that the person whose turn it is has played, if the bots haven't
-- decided about its secondary ability yet.
function playedCard(state)
  for _, c in ipairs(state and state.cards or {}) do
    if c.where == turns.current and c.used and not turns.followed[c.guid] then return c end
  end
  return nil
end

function startFollow(card)
  if card.name == "Politics" and not turns.forBot then   -- the agendas may lie in another order now
    for _, mind in pairs(minds) do mind.peek, mind.below = nil, nil end
  end
  turns.followed[card.guid] = true
  if not turns.forBot then
    remember(turns.current .. " played " .. card.name .. ".")
  end
  turns.follow = { guid = card.guid, name = card.name, by = turns.current, tries = 0 }
end

function driveFollow(state)
  if not auto then
    finishFollow("The bots don't use the secondary ability, because !auto is off.")
    return false
  end
  if turns.follow.tries >= 2 then
    finishFollow("The bots couldn't decide about the secondary ability of "
                 .. turns.follow.name .. ". The terminal may show why.")
    return false
  end
  turns.follow.tries = turns.follow.tries + 1
  ask(state, "follow")
  return true
end

-- What each bot does with the secondary ability, clockwise from the player of the card.
function playFollow(answer)
  if not turns or not turns.follow then return end
  local state, name = readTable(), turns.follow.name
  local cannot, declined = {}, {}
  for _, one in ipairs(answer.follow) do
    if not one.can then
      table.insert(cannot, one.bot)
    else
      minds[one.bot].memory = one.memory or minds[one.bot].memory
      if one.uses then
        say("uses the secondary ability of " .. name .. ": " .. one.action .. "."
            .. (one.message ~= "" and " " .. one.message or ""), one.bot)
        remember(one.bot .. " used the secondary ability of " .. name .. ": " .. one.action .. ".")
        carryOut(one.bot, one, state and state.seats or {})
      else
        table.insert(declined, one.bot)
        if one.message ~= "" then say(one.message, one.bot) end
      end
      if one.message ~= "" then remember(one.bot .. " said: " .. one.message) end
    end
  end
  if #declined > 0 then
    say("Don't use the secondary ability of " .. name .. ": " .. table.concat(declined, ", ") .. ".")
  end
  if #cannot > 0 then
    say("Can't use the secondary ability of " .. name .. " now: "
        .. table.concat(cannot, ", ") .. ".")
  end
  carryOut(turns.current, { steps = answer.agreements or {}, todo = {} }, state and state.seats or {})
  finishFollow(answer.problem and "The bots can't use the secondary ability, because "
               .. answer.problem .. ".")
end

function finishFollow(problem)
  if problem then say(problem) end
  turns.closing = turns.follow.name
  turns.follow = nil
  goOn()
end

function isWorking()
  return work.checkAt ~= nil or #(work.settle or {}) > 0 or turns ~= nil and turns.fight ~= nil
end

-- Goes on with the turn, once everything has arrived and the bots have nothing to decide.
function goOn()
  if not turns or turns.follow or turns.asked or isWorking() then return end
  local name, todo = turns.closing, turns.todo or {}
  if not name then
    if turns.forBot and turns.confirm then
      if #todo > 0 then askConfirm(nil) else endBotsTurn() end
    elseif turns.ending then
      endPersonsTurn(turns.ending)
    end
    return
  end
  local ending = turns.ending
  turns.closing, turns.ending = nil, nil
  if turns.forBot then
    askConfirm(name)
  elseif #todo > 0 then
    turns.todo = nil
    turns.helped, turns.helpEnding = true, ending or "done"
    showHelped()
  elseif ending then
    nextTurn(ending == "pass")
  end
end

-- The very end of a bot's turn: its moves, fights and the secondary abilities are done. Only now
-- the rules let it use its legendary planets and join the expedition. After that, goOn or !done
-- comes back here.
function endBotsTurn()
  local bot, last = turns.current, {}
  if turns.played and not turns.closed then
    if hasBonus(bot) then table.insert(last, { bot = bot, kind = "Bonus" }) end
    if readExpedition() then table.insert(last, { bot = bot, kind = "Expedition" }) end
  end
  if #last == 0 then nextTurn(false) return end
  turns.closed = true
  turns.confirm, turns.asked, turns.todo = true, nil, nil
  turns.helped, turns.helpCard = nil, nil
  clearWait("turn")
  work.settle = work.settle or {}
  for _, item in ipairs(last) do table.insert(work.settle, item) end
end

-- If a card from BONUS lies ready in the bot's area. This saves asking bot.py in most turns.
function hasBonus(bot)
  local positions = {}
  for _, o in ipairs(getObjects()) do
    if o.type == "Card" and not o.is_face_down then
      for _, name in ipairs(BONUS) do
        if plainName(o.getName()) == plainName(name) then positions[o.getGUID()] = o.getPosition() end
      end
    end
  end
  if next(positions) == nil then return false end
  local state = readTable()
  for _, color in pairs(areasOf(positions, state and state.seats or {})) do
    if color == bot then return true end
  end
  return false
end

-- Waits until people have moved what the bots can't, and used a secondary ability.
function askConfirm(card)
  turns.confirm, turns.asked = true, true
  turns.helped, turns.helpCard = true, card
  showHelped()
end

-- The notice for that, or for a person's turn that can't end before the bots got help.
function showHelped(quiet)
  local last
  if turns.helpEnding then
    last = "finish " .. turns.current .. "'s turn and type "
        .. (turns.helpEnding == "pass" and "!pass." or "!done.")
  else
    last = "type !done."
  end
  local use = turns.helpCard and "You may use the secondary ability of " .. turns.helpCard .. ". " or ""
  local function words(count)
    local help = helpText(count)
    if help == "" and use == "" then return string.upper(string.sub(last, 1, 1)) .. string.sub(last, 2) end
    return help .. use .. "Then " .. last
  end
  setWait("turn", "host", words(2), words(5), nil, quiet)
end

-- ---- What people have to do for the bots. Everyone reads this, so nothing here may tell what is
-- in a hand or why a bot wants something.

-- Ends a step that didn't work, and keeps the reason for the request to people. It follows the
-- words "I couldn't, because".
function cannot(why)
  reason = why
  return false
end

-- The objects that light up for a step: the piece and the place where it goes. Only what lies
-- openly on the table, so nothing that is in or above a hand.
function thingsFor(bot, step)
  local list, seen, held = {}, {}, {}
  local function add(o)
    if o and not seen[o.getGUID()] then
      seen[o.getGUID()] = true
      table.insert(list, o)
    end
  end
  local function byName(name, kind)
    for _, o in ipairs(named(name)) do
      if not kind or o.type == kind then add(o) end
    end
  end
  local kind = step["do"]
  local faction = askMod("TI4_FACTION_HELPER", "fromColor", step.of or step.to or bot)
      or askMod("TI4_FACTION_HELPER", "fromColor", bot) or {}
  if step.guid and step.to ~= "hand" then add(getObjectFromGUID(step.guid)) end
  for _, guid in ipairs(type(step.guids) == "table" and step.guids or {}) do add(getObjectFromGUID(guid)) end
  for _, number in ipairs({ step.from or false, step.tile or false, step.to or false }) do
    if number and tonumber(number) then add((findSystem(number))) end
  end
  if kind == "move" then
    local _, _, _, here = lookInto(step.from)
    for _, o in ipairs(here or {}) do
      for unit in pairs(step.units) do
        if o.getName() == bot .. " " .. unit or unit == "Flagship" and o.getName() == flagshipOf(bot)
            or string.find(o.getName(), "^x[13] " .. unit .. " Token$") then add(o) end
      end
    end
  elseif kind == "claim" or kind == "planets" then
    for _, name in ipairs(step.names) do byName(name, "Card") end
  elseif has({ "tokens", "spend", "activate", "spread", "redistribute", "pay", "goods", "convert" }, kind) then
    if faction.commandSheetGuid then add(getObjectFromGUID(faction.commandSheetGuid)) end
    if step.commodities and faction.factionSheetGuid then add(getObjectFromGUID(faction.factionSheetGuid)) end
  elseif kind == "score" then
    for _, o in ipairs(ofKind("cards")) do
      if o.type == "Card" and not o.is_face_down and plainName(o.getName()) == plainName(step.name) then add(o) end
    end
  else
    byName(({ points = "Scoreboard", speaker = "Speaker Token", custodians = "Custodians",
              secret = "Secrets Mat", support = "Secrets Mat", law = "Agendas/Laws Mat",
              expedition = "Thunder's Edge Token" })[kind] or "")
  end
  for _, color in ipairs(players) do
    for guid in pairs(handGuids(color)) do held[guid] = true end
  end
  local guids = {}
  for _, o in ipairs(list) do
    if not held[o.getGUID()] and #guids < 12 then table.insert(guids, o.getGUID()) end
  end
  return guids
end

-- Lights up the pieces and places of a request for a minute.
function lightUp(one)
  for _, guid in ipairs(one.show or {}) do
    pcall(function() getObjectFromGUID(guid).highlightOn(TINTS[one.bot] or { 1, 0.8, 0.3 }, 60) end)
  end
end

-- The open requests as bot.py gets them.
function requestList()
  local list = {}
  for _, one in ipairs(requests) do
    table.insert(list, { number = one.number, bot = one.bot, text = one.text })
  end
  return list
end

-- The first open requests in one text, or "" without any.
function helpText(count)
  if #requests == 0 then return "" end
  local parts = {}
  for i = 1, math.min(count, #requests) do
    table.insert(parts, "(" .. requests[i].number .. ") For " .. requests[i].bot .. ": " .. requests[i].text)
  end
  if #requests > count then table.insert(parts, "And " .. #requests - count .. " more, see !help.") end
  return "The bots need your help. " .. table.concat(parts, " ") .. " "
end

-- Shows open requests that no notice of the turn has shown, such as those after a fight in a
-- person's turn or in the status phase. Nothing waits for these.
function noticeRequests()
  local soon = turns and (turns.follow or turns.closing or turns.forBot and turns.confirm)
  if #requests == 0 or turns and turns.helped then
    clearWait("help")
  elseif not soon and not isWorking() and not isBusy() then
    setWait("help", "host", helpText(2) .. "Then type !help done.", helpText(5) .. "Then type !help done.")
  end
end

-- People have done everything, or only one of the requests.
function closeRequests(number)
  local rest = {}
  for _, one in ipairs(requests) do
    if number and one.number ~= number then table.insert(rest, one) end
  end
  local found = #rest < #requests
  requests = rest
  if #requests == 0 then
    clearWait("help")
    if turns then turns.todo = nil end
  end
  return found
end

-- !help
function helpCommand(rest)
  local finished, number = string.match(rest, "^done") ~= nil, tonumber(string.match(rest, "%d+"))
  if #requests == 0 then
    say("The bots don't need your help with any pieces now.")
  elseif finished then
    if not closeRequests(number) then say("There is no open request " .. number .. ".") return end
    say(#requests == 0 and "Thank you, then nothing is open any more." or "Thank you. Still open: " .. #requests .. ".")
    if turns and turns.helped then showHelped(true) end
    return
  else
    local shown = 0
    for _, one in ipairs(requests) do
      if not number or one.number == number then
        shown = shown + 1
        say("(" .. one.number .. ") Please do for " .. one.bot .. ": " .. one.text)
        lightUp(one)
      end
    end
    if shown == 0 then say("There is no open request " .. number .. ".") return end
    say("What lights up now belongs to it. Ask a bot in the chat if something isn't clear, and type "
        .. "!help done when all of it is done.")
  end
  for _, name in ipairs({ "stuck", "setup", "tiles", "turn" }) do   -- what else they wait for
    local wait = waits[name]
    if wait and not (name == "turn" and turns and turns.helped and #requests > 0) then
      say((wait.to == "host" and "" or wait.to .. ": ") .. (name == "stuck" and wait.note or wait.text))
    end
  end
end

-- A step of a bot in its own words, with the reason why it didn't work.
function withReason(text, why)
  return text .. (why and " I couldn't, because " .. why .. "." or "")
end

-- Does the steps of a bot's choice, and asks people for the rest.
function carryOut(bot, choice, seats)
  local todo = {}
  for _, step in ipairs(choice.steps) do
    reason = nil
    local ok, done = pcall(function() return STEPS[step["do"]](bot, step, seats) end)
    if not ok then
      print("The bots couldn't do this: " .. tostring(done))
      reason = "my script had an error, which the game's console shows"
    end
    -- A step can also return what is left to do.
    if ok and type(done) == "string" then
      table.insert(todo, { text = done, step = step })
    elseif not (ok and done) then
      table.insert(todo, { text = withReason(step.text, reason or step.why), step = step })
    end
  end
  for _, text in ipairs(choice.todo) do table.insert(todo, text) end
  tellTodo(bot, todo)
end

-- Asks people for something. Each entry is a text, or { text, step = what it was to do }. With
-- "later", the turn doesn't wait for it, and what is open already isn't asked again.
function tellTodo(bot, todo, later)
  for _, entry in ipairs(todo) do
    local one = type(entry) == "table" and entry or { text = entry }
    for _, open in ipairs(later and requests or {}) do
      if open.bot == bot and open.text == one.text then return end
    end
    local last = requests[#requests]
    local new = { number = last and last.number + 1 or 1, bot = bot, text = one.text,
                  turn = turns and turns.number or nil }
    if one.step then
      local ok, show = pcall(thingsFor, bot, one.step)
      new.show = ok and show or nil
    end
    table.insert(requests, new)
    if #requests > 20 then table.remove(requests, 1) end
    say("Please do for " .. bot .. " (" .. new.number .. "): " .. new.text)
    lightUp(new)
    if turns and not later then
      turns.todo = turns.todo or {}
      table.insert(turns.todo, new.text)
    end
  end
end

-- A bot's answer for its turn.
function playTurn(answer)
  local bot = answer.bot
  if not turns or turns.current ~= bot or turns.confirm then return end
  if answer.stuck then
    turns.paused = true
    say(answer.stuck, bot)
    setWait("stuck", "host", bot .. " can't take its turn: " .. answer.stuck .. " "
            .. "Then type !turn to let it try again, or !skip to go on.")
    return
  end
  local message = answer.message ~= "" and " " .. answer.message or ""
  if answer["pass"] then
    minds[bot].memory = answer.memory or minds[bot].memory
    say("I pass." .. message, bot)
    if message ~= "" then remember(bot .. " said: " .. answer.message) end
    nextTurn(true)
    return
  end
  local state = readTable()
  local card = nil
  for _, c in ipairs(state and state.cards or {}) do
    if c.guid == answer.play and c.where == bot and not c.used then card = c end
  end
  -- If someone moved the card, driveTurns asks once more.
  if not state or (answer.play ~= "tactical" and not card) then return end

  minds[bot].memory = answer.memory or minds[bot].memory
  if answer.hint and not told[answer.hint] then
    told[answer.hint] = true
    say(answer.hint)
  end
  if card then
    say("plays " .. card.name .. ": " .. answer.action .. "." .. message, bot)
    remember(bot .. " played " .. card.name .. ": " .. answer.action .. ".")
  else
    say("takes a " .. answer.action .. "." .. message, bot)
    remember(bot .. " took a " .. answer.action .. ".")
  end
  if message ~= "" then remember(bot .. " said: " .. answer.message) end
  turns.played = answer.play
  turns.confirm = true
  carryOut(bot, answer, state.seats)
  if answer.entered then
    enterSystem(bot, answer.entered.tile, answer.entered.attacked, answer.entered.upset)
  end
  if card then
    getObjectFromGUID(card.guid).flip()
    startFollow(card)   -- the other bots decide next, and then people
  else
    goOn()
  end
end

-- Remembers how a piece lies, so that !undo can put it back. "extra" can say more:
-- into = the bag or deck that it came from, new = remove it, again = it is gone, so take a
-- new one from this bag.
function noteMove(object, extra)
  local book = turns or scoring
  if not book then return end
  local p, r = object.getPosition(), object.getRotation()
  local move = { guid = object.getGUID(), x = p.x, y = p.y, z = p.z, rx = r.x, ry = r.y, rz = r.z }
  for key, value in pairs(extra or {}) do move[key] = value end
  book.moves = book.moves or {}
  table.insert(book.moves, move)
end

-- A deck or bag by its guid or name.
function containerOf(name)
  local deck = getObjectFromGUID(askMod("TI4_DECK_HELPER", "getDeck", name) or name)
  if deck then return deck end
  for _, o in ipairs(getObjects()) do
    if o.getName() == name and has({ "Deck", "Bag", "Infinite" }, o.type) then return o end
  end
  return nil
end

-- Takes something out of the deck or bag that it was put in.
function takeOut(move)
  for _, o in ipairs(getObjects()) do
    if o.type == "Deck" or o.type == "Bag" then
      for _, entry in ipairs(o.getObjects()) do
        if entry.guid == move.guid then
          return o.takeObject({ guid = move.guid, smooth = false,
            position = { move.x, move.y + 1, move.z }, rotation = { move.rx, move.ry, move.rz } })
        end
      end
    end
  end
  return nil
end

-- Puts the pieces of a turn back, last one first. Returns what a person has to do.
function putBack(moves)
  local left, shuffle, newGuid = {}, {}, {}
  laid, aimed = {}, {}
  for i = #(moves or {}), 1, -1 do
    local move = moves[i]
    local into = move.into or (move.card and "Planets")   -- "card" is from an older version
    local ok = pcall(function()
      local o = getObjectFromGUID(newGuid[move.guid] or move.guid)
      if move.remind then
        table.insert(left, move.remind)
      elseif move.again then
        newGuid[move.guid] = containerOf(move.again).takeObject({ smooth = false,
          position = { move.x, move.y + 1, move.z }, rotation = { move.rx, move.ry, move.rz } }).getGUID()
      elseif into then
        local container = containerOf(into)
        container.putObject(o)
        if container.type == "Deck" then shuffle[container.getGUID()] = true end
      elseif move.new then
        o.destruct()
      elseif o then
        o.setLock(false)
        o.setPositionSmooth({ move.x, move.y + 1, move.z }, false, false)
        o.setRotationSmooth({ move.rx, move.ry, move.rz }, false, false)
      else
        assert(takeOut(move))
      end
    end)
    if not ok then table.insert(left, "Put back " .. (move.name or "a card") .. ".") end
  end
  Wait.time(function()
    for guid in pairs(shuffle) do
      local deck = getObjectFromGUID(guid)
      if deck and deck.type == "Deck" then deck.shuffle() end
    end
  end, 1)
  return left
end

-- The tile of a system with its data from the mod, by the number on the tile.
function findSystem(tile)
  for guid, system in pairs(mapSystems()) do
    if tostring(system.tile) == tostring(tile) then
      local o = getObjectFromGUID(guid)
      if o then return o, system end
    end
  end
  return nil, nil
end

function hexesOf(positions)
  local plain = {}
  for key, p in pairs(positions) do plain[key] = { x = p.x, y = p.y, z = p.z } end
  return askMod("TI4_SYSTEM_HELPER", "hexesFromPositions", plain) or {}
end

-- The name of the planet that a position is on, or nil in space.
function planetAt(object, system, p)
  local here = object.positionToLocal({ x = p.x, y = p.y, z = p.z })
  local best, nearest = nil, nil   -- a planet token can overlap another planet
  for _, planet in ipairs(system.planets or {}) do
    local spot = planet.position
    local d = spot and math.sqrt((here.x - spot.x) ^ 2 + (here.z - spot.z) ^ 2)
    if d and d <= planetRadius(planet) and (not nearest or d < nearest) then
      best, nearest = planet.name, d
    end
  end
  return best
end

-- A position on a planet, "share" of the way to its edge. Closer to the middle if it would lie on
-- another planet there, because a planet token can overlap one.
function spotOn(tile, system, planet, angle, share)
  local p = nil
  for _, part in ipairs({ 1, 0.7, 0.4, 0 }) do
    local reach = planetRadius(planet) * share * part
    p = tile.positionToWorld({ x = planet.position.x + reach * math.cos(angle), y = planet.position.y,
                               z = planet.position.z + reach * math.sin(angle) })
    if planetAt(tile, system, p) == planet.name then break end
  end
  return p
end

-- Looks if everything is where it belongs. Then explores the new planets, and finds the
-- cards that were drawn for that.
function checkMoves(state)
  local now, wrong, todo = work, {}, {}
  work = { settle = now.settle or {}, tries = 0 }
  local function add(list, bot, text, step)
    list[bot] = list[bot] or {}
    table.insert(list[bot], { text = text, step = step })
  end
  local positions, hands = {}, {}
  for guid in pairs(now.expected or {}) do
    local o = getObjectFromGUID(guid)
    if o then positions[guid] = o.getPosition() end
  end
  local hexes = next(positions) and hexesOf(positions) or {}
  local areas = next(positions) and areasOf(positions, state.seats) or {}
  -- Where a piece is now, in words. The tiles are only looked up if a piece is missing.
  local tiles = nil
  local function lookUpTiles()
    local found, spots = {}, {}
    for guid, system in pairs(mapSystems()) do
      local o = system.tile and getObjectFromGUID(guid)
      if o then found[guid], spots[guid] = { tile = system.tile, o = o, system = system }, o.getPosition() end
    end
    tiles = {}
    for guid, hex in pairs(next(spots) and hexesOf(spots) or {}) do tiles[hex] = found[guid] end
  end
  local function whereIs(guid)
    if not positions[guid] then return "the reinforcements" end
    if not tiles then lookUpTiles() end
    local at = hexes[guid] and tiles[hexes[guid]]
    if not at then return "beside the map" end
    local planet = planetAt(at.o, at.system, positions[guid])
    return planet and planet .. " in tile " .. at.tile or "the space of tile " .. at.tile
  end
  for guid, goal in pairs(now.expected or {}) do
    if goal.hand then
      hands[goal.bot] = hands[goal.bot] or handGuids(goal.bot)
      if not hands[goal.bot][guid] then
        add(todo, goal.bot, "Put the card that lies next to " .. goal.bot .. "'s hand into that hand, "
            .. "without looking at it. It didn't land in the hand.")
      end
    elseif goal.support then
      local card = getObjectFromGUID(guid)
      local inHand = false
      for _, color in ipairs(players) do inHand = inHand or handGuids(color)[guid] ~= nil end
      if card and (inHand or supportHolder(card) ~= goal.bot)
          and (goal.tries > 1 or not laySupport(goal.bot, card, goal)) then
        add(todo, goal.bot, "Put " .. goal.name .. " face up in " .. goal.bot .. "'s column of the "
            .. "Secrets Mat, with an owner token of " .. goal.bot .. " on it. I tried it twice, but it "
            .. "didn't stay there.", { ["do"] = "support", guid = guid })
      end
    elseif goal.area then
      if areas[guid] ~= goal.bot then
        add(todo, goal.bot, "Put the card " .. goal.name .. " in " .. goal.bot .. "'s area. I moved it, but it "
            .. "didn't arrive.", { ["do"] = "put", guid = guid })
      end
    else
      local tile, system = findSystem(goal.tile)
      local where = hexes[guid] and hexes[guid] == goal.hex
      if where and goal.planet then where = planetAt(tile, system, positions[guid]) == goal.planet end
      if not where then
        local place = goal.planet and goal.planet .. " in tile " .. goal.tile or "the space of tile " .. goal.tile
        local group = goal.name .. "|" .. whereIs(guid) .. "|" .. place
        wrong[goal.bot] = wrong[goal.bot] or {}
        wrong[goal.bot][group] = wrong[goal.bot][group] or { goal = goal, place = place, guids = {} }
        table.insert(wrong[goal.bot][group].guids, guid)
      end
    end
  end
  for bot, groups in pairs(wrong) do
    local names = {}
    for group in pairs(groups) do table.insert(names, group) end
    table.sort(names)
    for _, group in ipairs(names) do
      local one = groups[group]
      local gone = #one.guids > 0 and not positions[one.guids[1]]
      add(todo, bot, "Move " .. #one.guids .. " " .. one.goal.name .. " from " .. whereIs(one.guids[1]) .. " to "
          .. one.place .. ". " .. (gone and "I moved it, but I can't find it any more."
          or "I moved it, but it isn't there."),
          { ["do"] = "arrive", tile = one.goal.tile, guids = one.guids })
    end
  end
  for _, step in ipairs(now.explore or {}) do
    reason = nil
    if not drawExploration(step) then
      add(todo, step.bot, withReason(step.text, reason), { ["do"] = "explore", tile = step.tile })
    end
  end
  for _, step in ipairs(now.explored or {}) do
    if not findExploration(step) then
      add(todo, step.bot, step.text .. " The mod should have drawn the card, but I don't see it on the tile.",
          { ["do"] = "explore", tile = step.tile })
    end
  end
  for _, limit in ipairs(now.limits or {}) do
    if cardsInHand(limit.bot, limit.deck) > limit.keep then
      table.insert(work.settle, { bot = limit.bot, kind = limit.deck, keep = limit.keep })
    end
  end
  for bot, texts in pairs(todo) do tellTodo(bot, texts) end
  goOn()
end

function later(seconds)
  work.checkAt = math.max(work.checkAt or 0, os.time() + seconds)
end

function expect(object, goal)
  work.expected = work.expected or {}
  work.expected[object.getGUID()] = goal
  later(4)
end

-- Lets the mod draw a card for a planet or a frontier token. The mod also places the tokens.
function drawExploration(step)
  local tile, system = findSystem(step.tile)
  if not tile then return cannot("I don't see tile " .. step.tile .. " on the map") end
  local before = {}
  for _, card in ipairs(cardsOnTile(tile)) do before[card.getGUID()] = true end
  for _, o in ipairs(getObjects()) do
    if o.getName() == "TI4_EXPLORE_HELPER" then
      local ok = pcall(function()
        if step.planet then
          o.call("explorePlanet", { name = step.planet, traitOverride = step.trait, guid = system.guid })
          return
        end
        local token = nil
        local tokens, positions = {}, { tile = tile.getPosition() }
        for _, piece in ipairs(getObjects()) do
          if piece.getName() == "Frontier Token" and piece.type ~= "Infinite" then
            tokens[piece.getGUID()], positions[piece.getGUID()] = piece, piece.getPosition()
          end
        end
        local hexes = hexesOf(positions)
        for guid, piece in pairs(tokens) do
          if hexes[guid] == hexes.tile then token = piece end
        end
        noteMove(assert(token), { again = "Frontier Tokens Bag", name = "Frontier Token" })
        o.call("exploreFrontier", token)
      end)
      if ok then
        step.before = before
        work.explored = work.explored or {}
        table.insert(work.explored, step)
        later(4)
      end
      if not ok then reason = "the mod's exploration tool didn't accept it" end
      return ok
    end
  end
  return cannot("I don't find the mod's exploration tool")
end

-- The cards that lie on a tile of the map.
function cardsOnTile(tile)
  local positions, cards, found = { tile = tile.getPosition() }, {}, {}
  for _, o in ipairs(ofKind("cards")) do
    if o.type == "Card" and o.getName() ~= "" then
      positions[o.getGUID()], cards[o.getGUID()] = o.getPosition(), o
    end
  end
  local hexes = hexesOf(positions)
  for guid, card in pairs(cards) do
    if hexes[guid] and hexes[guid] == hexes.tile then table.insert(found, card) end
  end
  return found
end

-- The planet closest to a position.
function nearestPlanet(tile, system, p)
  local best, distance = nil, 1000
  for _, planet in ipairs(system.planets or {}) do
    if planet.position then
      local spot = tile.positionToWorld({ x = planet.position.x, y = 0, z = planet.position.z })
      local d = math.sqrt((spot.x - p.x) ^ 2 + (spot.z - p.z) ^ 2)
      if d < distance then best, distance = planet.name, d end
    end
  end
  return best
end

function findExploration(step)
  local tile, system = findSystem(step.tile)
  for _, card in ipairs(tile and cardsOnTile(tile) or {}) do
    if not step.before[card.getGUID()]
        and (not step.planet or nearestPlanet(tile, system, card.getPosition()) == step.planet) then
      local name, kind = card.getName(), step.trait or "frontier"
      noteMove(card, { into = string.upper(string.sub(kind, 1, 1)) .. string.sub(kind, 2) .. " Exploration" })
      for _, token in ipairs(askMod("TI4_EXPLORE_HELPER", "getExploreTokenNames") or {}) do
        local first = string.match(token, "^%w+")
        if first == "DMZ" then first = "Demilitarized" end
        if string.find(name, "^" .. first) and not string.find(name, "Fragment") then
          noteMove(card, { remind = "Take the token of " .. name .. " off the map." })
          break
        end
      end
      table.insert(work.settle, { bot = step.bot, kind = "explored", guid = card.getGUID(),
                                  name = name, planet = step.planet, tile = step.tile })
      return true
    end
  end
  return false
end

-- The bot that got a card decides what it does with it. One card after the other, because
-- the table is different after each.
function driveSettle(state)
  work.tries = (work.tries or 0) + 1
  if work.tries > 2 then
    playSettle(nil)
    return false
  end
  ask(state, "settle")
  return true
end

-- What people do if bot.py couldn't decide. "help" is what bot.py knows about it.
function settleText(item, help)
  if help then return help end
  if item.kind == "Scoring" then
    return "Score up to 1 public objective that " .. item.bot .. " meets: put its owner token on the card, and "
        .. "move its token on the score track."
  elseif item.kind == "Bonus" then
    return "Use its legendary planet cards that work at the end of its turn. They lie face up in its area."
  elseif item.kind == "Tokens" then
    return "Move the new command tokens next to " .. item.bot .. "'s command sheet into its tactic pool."
  elseif item.name then
    return "Do what " .. item.name .. (item.planet and " on " .. item.planet or "") .. " says, and put the card "
        .. "away. If it leaves a choice, take the one that gives " .. item.bot .. " the most."
  end
  return "Take 1 " .. (item.kind == "Actions" and "action card" or "secret objective") .. " from " .. item.bot
      .. "'s hand without looking, and put it " .. (item.kind == "Actions" and "on the discard pile"
      or "back in its deck") .. ". It may only hold " .. item.keep .. "."
end

function playSettle(answer, why, help)
  local item = table.remove(work.settle or {}, 1)
  if not item then return end
  work.tries = 0
  if item.kind == "Scoring" and scoredNow[item.bot] or item.kind == "Expedition"
      and (not answer or not turns or turns.current ~= item.bot) then answer = { nothing = true } end
  local got = item.name and (item.planet and "explores " .. item.planet .. " and finds " or "gets ")
      .. item.name .. ": " or ""
  if not answer and item.kind == "Agendas" then   -- they go back as they were
    local top = {}
    for _, card in ipairs(item.cards) do table.insert(top, card.guid) end
    carryOut(item.bot, { todo = {}, steps = { { ["do"] = "stack", top = top, bottom = {}, place = item.place,
      text = "Put the 2 face-down cards next to the agenda deck back on top of it." } } }, {})
  elseif not answer then
    tellTodo(item.bot, { { text = withReason(settleText(item, help), why or "I got no usable answer from bot.py"),
                           step = { ["do"] = "settle", guid = item.guid, tile = item.tile } } })
  elseif not answer.nothing then
    local state = readTable()
    minds[item.bot].memory = answer.memory or minds[item.bot].memory
    local message = answer.message ~= "" and " " .. answer.message or ""
    say(got .. answer.action .. "." .. message, item.bot)
    remember(item.bot .. " " .. got .. answer.action .. ".")
    if message ~= "" then remember(item.bot .. " said: " .. answer.message) end
    carryOut(item.bot, answer, state and state.seats or {})
    if answer.again then table.insert(work.settle, 1, item) end
    if #work.settle > 0 then later(item.kind == "Scoring" and 3 or 2) end
  end
  if item.kind == "Scoring" then playScoring(item, answer) end
  goOn()
end

-- The cards in a hand, as { guid = card }.
function handGuids(bot)
  local found = {}
  pcall(function()
    for _, card in ipairs(Player[bot].getHandObjects()) do found[card.getGUID()] = card end
  end)
  return found
end

-- How many cards of a deck a bot holds.
function cardsInHand(bot, deck)
  local count = 0
  for _, card in pairs(handGuids(bot)) do
    if askMod("TI4_DECK_HELPER", "getDeckName", card.getName()) == deck then count = count + 1 end
  end
  return count
end

-- Where the hand of a seat is, also if nobody sits there.
function handSpot(bot)
  local ok, hand = pcall(function() return Player[bot].getHandTransform().position end)
  if ok and hand then return { x = hand.x, y = hand.y, z = hand.z } end
  for _, o in ipairs(getObjects()) do
    if o.type == "Hand" and o.getValue() == bot then
      local p = o.getPosition()
      return { x = p.x, y = p.y, z = p.z }
    end
  end
  return nil
end

-- The cards that lie in the players' areas, for what everyone may see. Cards in or above
-- anyone's hand are left out, and bot.py decides which of the face-down ones are public.
function openCards(seats)
  local cards, positions, hidden, zones = {}, {}, {}, {}
  for color in pairs(seats) do
    for guid in pairs(handGuids(color)) do hidden[guid] = true end
  end
  for _, o in ipairs(ofKind("hands")) do
    if o.type == "Hand" then table.insert(zones, o.getBounds()) end
  end
  for _, o in ipairs(ofKind("cards")) do
    local guid, p = o.getGUID(), o.getPosition()
    if o.type == "Card" and o.getName() ~= "" and not hidden[guid] and not o.held_by_color then
      local free = true
      for _, b in ipairs(zones) do
        if math.abs(b.center.x - p.x) <= b.size.x / 2 + 1
            and math.abs(b.center.z - p.z) <= b.size.z / 2 + 1 then free = false end
      end
      if free then cards[guid], positions[guid] = o, p end
    end
  end
  local open, holders = {}, {}
  if next(positions) == nil then return open end
  for guid, card in pairs(cards) do
    local holder, onMat = supportHolder(card)
    if onMat then holders[guid], positions[guid] = holder, nil end
  end
  local owners = areasOf(positions, seats)
  for guid, color in pairs(holders) do owners[guid] = color end
  for guid, color in pairs(owners) do
    if seats[color] then
      table.insert(open, { guid = guid, name = cards[guid].getName(), color = color,
                           down = cards[guid].is_face_down == true })
    end
  end
  return open
end

-- What the mod's report leaves out about the conditions of three commanders, only while one of
-- them lies face down: color -> { galvanized = units, breaches = tiles, captured = factions }.
function leaderFacts(open)
  local facts = {}
  for _, card in ipairs(open) do
    if card.down then
      local value = {}
      if string.find(card.name, "Nip and Tuck", 1, true) then
        value.galvanized = #tilesWith("Galvanize Token")
      elseif string.find(card.name, "Ahk Siever", 1, true) then
        value.breaches = {}
        for _, tile in ipairs(tilesWith("Breach Token")) do table.insert(value.breaches, tile.number) end
      elseif string.find(card.name, "Il Na Viroset", 1, true) then
        value.captured = capturedTokens(card.color)
      end
      if next(value) then facts[card.color] = value end
    end
  end
  return facts
end

-- How many other factions have a command token in this color's fleet pool.
function capturedTokens(color)
  local faction = askMod("TI4_FACTION_HELPER", "fromColor", color)
  local sheet = faction and getObjectFromGUID(faction.commandSheetGuid)
  if not sheet then return nil end
  local seen, count = {}, 0
  for _, o in ipairs(ofKind("commands")) do
    local name = o.getName()
    if name ~= faction.tokenName .. " Command Token" and not seen[name]
        and poolAt(sheet.positionToLocal(o.getPosition())) == "fleet" then
      seen[name], count = true, count + 1
    end
  end
  return count
end

-- Turns the leaders of the bots face up when bot.py says that their condition is met. People turn
-- their own, so they only hear about it. We do that once for each card, so if someone turns
-- a card back, it stays that way.
function unlockLeaders(list)
  for _, one in ipairs(list) do
    local card = getObjectFromGUID(one.guid)
    if card and card.is_face_down and (one.told or not leadersDone[one.guid]) then
      -- What happens after the action phase is undone together with the last turn.
      leadersDone[one.guid] = turns and turns.number or scoring and 1000000 or 0
      if one.told or isBot(one.color) and not one.unsure then
        STEPS.turn(one.color, { guid = one.guid, down = false })
        say("I unlock my " .. one.kind .. " " .. one.name .. (one.why ~= "" and ": " .. one.why or "")
            .. ".", one.color)
        remember(one.color .. " unlocked its " .. one.kind .. " " .. one.name)
      elseif isBot(one.color) then
        say("My " .. one.kind .. " " .. one.name .. " may be unlocked: " .. one.why .. ". If so, type "
            .. "!unlock " .. string.lower(one.color) .. ".", one.color)
      else
        say(one.color .. ", you may unlock your " .. one.kind .. " " .. one.name .. ": " .. one.why .. ".")
      end
    end
  end
end

-- !unlock red, or !unlock red hero
function unlockCommand(rest)
  local name, kind = string.match(string.lower(rest), "^(%a+)%s*(%a*)$")
  if not name or not has({ "", "commander", "hero" }, kind) then
    say("Type it like this: !unlock red, or !unlock red hero")
    return
  end
  local color = seatNamed(name)
  if color then askAbout("unlock", color, kind == "" and "commander" or kind) end
end

-- The Thunder's Edge token while its expedition side is up, or nil. In the mod, that is the
-- side that counts as face down.
function expeditionToken()
  for _, o in ipairs(named("Thunder's Edge Token")) do
    if o.is_face_down then return o end
  end
  return nil
end

-- The part of the expedition at a position, "middle", or nil if it is not on the token.
function partAt(token, position)
  local p = token.positionToLocal(position)
  local away = math.sqrt(p.x * p.x + p.z * p.z)
  if away > 1.65 then return nil end
  if away < 0.4 then return "middle" end
  local angle = math.deg(math.atan2(p.z, p.x))
  for part, middle in pairs(EXPEDITION) do
    if math.abs((angle - middle + 180) % 360 - 180) <= 30 then return part end
  end
  return nil
end

-- Who has claimed which part, or nil without an expedition. Also notes who has gained a
-- breakthrough: everyone with a token on the expedition, also in the middle, for those who got
-- it in another way. They keep it when the expedition is over.
function readExpedition()
  local token, colors, claimed = expeditionToken(), {}, {}
  if not token then return nil end
  for color, faction in pairs(askMod("TI4_FACTION_HELPER", "allFactions") or {}) do
    if faction.tokenName then
      colors[faction.tokenName .. " Owner Token"] = color
      colors[faction.tokenName .. " Command Token"] = color
    end
  end
  breakthroughs = {}
  for name, color in pairs(colors) do
    for _, o in ipairs(named(name)) do
      local part = not o.held_by_color and partAt(token, o.getPosition())
      if part then
        breakthroughs[color] = true
        if part ~= "middle" then claimed[part] = color end
      end
    end
  end
  return { claimed = claimed }
end

-- Named cards that lie openly in the areas of the bots or on the map, but not in a hand.
-- bot.py finds out which of them belong somewhere else.
function looseCards(seats)
  local cards, positions, inHand = {}, {}, {}
  for _, bot in ipairs(activeBots()) do
    for guid in pairs(handGuids(bot)) do inHand[guid] = true end
  end
  for _, o in ipairs(ofKind("cards")) do
    local guid = o.getGUID()
    if o.type == "Card" and o.getName() ~= "" and not inHand[guid] and not o.held_by_color
        and not select(2, supportHolder(o)) then
      cards[guid], positions[guid] = o, o.getPosition()
    end
  end
  local loose, systems, tiles = { area = {}, map = {} }, mapSystems(), {}
  if next(positions) == nil then return loose end
  for guid, color in pairs(areasOf(positions, seats)) do
    if has(activeBots(), color) then
      table.insert(loose.area, { guid = guid, name = cards[guid].getName(), color = color,
                                 down = cards[guid].is_face_down == true })
    end
  end
  local places = {}
  for guid, p in pairs(positions) do places[guid] = p end
  for _, one in ipairs(mapTiles()) do places[one.guid] = one.o.getPosition() end
  local hexes = hexesOf(places)
  for guid, hex in pairs(hexes) do
    if systems[guid] then tiles[hex] = guid end
  end
  for guid, card in pairs(cards) do
    local tile = hexes[guid] and tiles[hexes[guid]]
    if tile and systems[tile].tile then
      table.insert(loose.map, { guid = guid, name = card.getName(), tile = systems[tile].tile,
        planet = nearestPlanet(getObjectFromGUID(tile), systems[tile], positions[guid]) })
    end
  end
  return loose
end

-- Moves cards that lie in the wrong place.
function putAway(list)
  local state, count = readTable(), {}
  for _, step in ipairs(list) do
    reason = nil
    local ok, done = pcall(function() return STEPS.put(step.bot, step, state.seats) end)
    if ok and done then
      count[step.bot] = (count[step.bot] or 0) + 1
    else
      tellTodo(step.bot, { { text = withReason(step.text, reason), step = step } }, true)
    end
  end
  for bot, number in pairs(count) do
    say("puts away " .. number .. (number == 1 and " card" or " cards") .. " that lay in the wrong place.", bot)
  end
end

function tidyUp()
  if isBusy() or isWorking() then say("I am still thinking.") return end
  local state, problem = readTable()
  if not state then say(problem) return end
  for _, bot in ipairs(activeBots()) do
    tidySupports(bot, state.seats)
    local count = arrangeCards(bot, state.seats)
    if count > 0 then say("lines up " .. count .. (count == 1 and " card" or " cards") .. " in its area.", bot) end
  end
  ask(state, "tidy")
end

-- Deals cards to the bots only. The mod deals only to seats with a person.
function dealCards(what)
  if what ~= "secrets" and what ~= "actions" then
    say("Type !deal secrets at the start of the game, or !deal actions in the status phase.")
    return
  end
  if isBusy() or isWorking() then say("I am still thinking.") return end
  local state, problem = readTable()
  if not state then say(problem) return end
  if what == "actions" and upkeep then upkeep.dealt = true end
  if what == "secrets" and not shuffled and startSetup(state, "seats") then
    return   -- the check shuffles the decks first, and then deals to everyone
  end
  for _, bot in ipairs(activeBots()) do
    local deck, count, keep = "Secret Objectives", 2, 1
    local rules = drawRules[bot]
    if what == "actions" and rules then   -- conditions.py knows the laws too
      deck, count, keep = "Actions", rules.count, rules.keep
      if rules.returns > 0 then
        keep = math.min(keep, cardsInHand(bot, deck) + count - rules.returns)
      end
    elseif what == "actions" then
      deck, count, keep = "Actions", 1, 7
      local able = (askMod("TI4_FACTION_HELPER", "fromColor", bot) or {}).abilities or {}
      if ownsOpenly(bot, "Neural Motivator", state.seats) then count = count + 1 end
      if has(able, "Crafty") then keep = 99 end
      if has(able, "Scheming") then   -- draws 1 more, and then discards 1
        keep = cardsInHand(bot, deck) + count
        count = count + 1
      end
    end
    if what == "secrets" and cardsInHand(bot, deck) > 0 then
      say("I have a secret objective already.", bot)
    else
      carryOut(bot, { todo = {}, steps = { { ["do"] = "draw", deck = deck, count = count, keep = keep,
        text = "Put " .. count .. (what == "secrets" and " secret objectives" or " action card(s)")
               .. " from the deck into " .. bot .. "'s hand without looking." } } }, state.seats)
      say("draws " .. count .. (what == "secrets" and " secret objectives." or
          count == 1 and " action card." or " action cards."), bot)
    end
  end
end

-- Does a card with this name lie face up in the bot's area?
function ownsOpenly(bot, name, seats)
  local positions = {}
  for _, o in ipairs(getObjects()) do
    if o.type == "Card" and o.getName() == name and not o.is_face_down then
      positions[o.getGUID()] = o.getPosition()
    end
  end
  for _, color in pairs(next(positions) and areasOf(positions, seats) or {}) do
    if color == bot then return true end
  end
  return false
end

-- What the bots can move themselves. Each returns true if it worked.
STEPS = {}

function STEPS.tokens(bot, step)
  local faction = askMod("TI4_FACTION_HELPER", "fromColor", bot)
  if not faction then return cannot("the mod doesn't know its faction") end
  local sheet = getObjectFromGUID(faction.commandSheetGuid)
  local bag = nil
  for _, o in ipairs(getObjects()) do
    if o.getName() == faction.tokenName .. " Command Tokens Bag" then bag = o end
  end
  if not bag then return cannot("I don't find its bag of command tokens") end
  if not sheet then return cannot("I don't find its command sheet") end
  if bag.getQuantity() < step.tactics + step.fleet + step.strategy then
    return cannot("only " .. bag.getQuantity() .. " command tokens are left in its bag")
  end
  for pool, angle in pairs(POOLS) do
    for i = 1, step[pool] do
      local a = math.rad(angle + (i - 2) * 10)
      local token = bag.takeObject({ smooth = false, rotation = sheet.getRotation(),
        position = sheet.positionToWorld({ x = 2.6 * math.cos(a), y = 1 + i * 0.3,
                                           z = 2.6 * math.sin(a) }) })
      if token then noteMove(token, { into = bag.getGUID(), name = token.getName() }) end
    end
  end
  return true
end

-- The pool for a position on a command sheet, with the borders that the mod uses.
function poolAt(p)
  local angle = math.deg(math.atan2(p.z, p.x)) % 360
  if p.x * p.x + p.z * p.z >= 16 or angle < 90 or angle >= 330 then return nil end
  return angle < 180 and "strategy" or angle < 240 and "fleet" or "tactics"
end

-- A command token in one pool of a bot's command sheet, and its faction.
function poolToken(bot, pool)
  local faction = askMod("TI4_FACTION_HELPER", "fromColor", bot)
  local sheet = faction and getObjectFromGUID(faction.commandSheetGuid)
  for _, o in ipairs(sheet and getObjects() or {}) do
    if o.getName() == faction.tokenName .. " Command Token" then
      if poolAt(sheet.positionToLocal(o.getPosition())) == pool then return o, faction end
    end
  end
  return nil, faction
end

-- Pays for a secondary ability or an objective.
-- "of" is another player who loses the token.
function STEPS.spend(bot, step)
  local token, faction = poolToken(step.of or bot, step.pool or "strategy")
  for _, o in ipairs(getObjects()) do
    if token and o.getName() == faction.tokenName .. " Command Tokens Bag" then
      noteMove(token, { name = token.getName() })
      o.putObject(token)
      return true
    end
  end
  return cannot(token and "I don't find its bag of command tokens"
      or "I see no command token in the " .. (step.pool or "strategy") .. " pool of " .. (step.of or bot))
end

-- Puts a token from the tactic pool in the system that a bot activates.
function STEPS.activate(bot, step)
  local token, tile = poolToken(bot, "tactics"), findSystem(step.tile)
  if not tile then return cannot("I don't see tile " .. step.tile .. " on the map") end
  if not token then return cannot("I see no command token in " .. bot .. "'s tactic pool") end
  local p = tile.positionToWorld({ x = 1.8, y = 0, z = 0 })   -- where the mod puts it too
  noteMove(token)
  token.setPositionSmooth({ p.x, p.y + 3, p.z }, false, false)
  -- So that the mod's own combat buttons know the system too.
  askMod("TI4_SYSTEM_HELPER", "activateSystem", { guid = tile.getGUID(), color = bot })
  return true
end

-- The mod gives each flagship and its bag the name of the faction's flagship at setup, such as
-- "Genesis" instead of "Purple Flagship".
function flagshipOf(color)
  local name = (askMod("TI4_FACTION_HELPER", "fromColor", color) or {}).flagship
  return type(name) == "string" and name ~= "" and name or nil
end

-- The mod's list of units. It leaves out whose a flagship is, because the name has no color.
function listUnits()
  local units, owners = askMod("TI4_UNIT_HELPER", "getUnits") or {}, nil
  for _, unit in ipairs(units) do
    if not unit.color and unit.factionTokenName then
      if not owners then
        owners = {}
        for color, faction in pairs(askMod("TI4_FACTION_HELPER", "allFactions") or {}) do
          if faction.tokenName then owners[faction.tokenName] = color end
        end
      end
      unit.color = owners[unit.factionTokenName]
    end
  end
  return units
end

-- Changes one token for 3 fighters or infantry into three for 1. Returns the new tokens, or nil.
function splitToken(o, bot)
  local name, bag = string.gsub(o.getName(), "^x3 ", "x1 "), nil
  for _, b in ipairs(getObjects()) do
    if b.type == "Infinite" and b.getName() == name .. "s Bag" then bag = b end
  end
  if not bag then return nil end
  local p, new = o.getPosition(), {}
  for i = 1, 3 do
    local token = bag.takeObject({ smooth = false, rotation = { 0, 0, 0 },
                                   position = { p.x + (i - 2) * 0.2, p.y + 0.5, p.z } })
    if token then
      if turns then
        turns.owners = turns.owners or {}
        turns.owners[token.getGUID()] = bot
      end
      noteMove(token, { new = true })
      table.insert(new, token)
    end
  end
  noteMove(o, { again = o.getName() .. "s Bag", name = o.getName() })
  o.destruct()
  return new
end

-- Chooses pieces of one kind among a bot's units in a system. Infantry comes from space
-- first, and then from the planet with the most. The tokens for 1 or 3 fighters or
-- infantry fill up. Returns nil if the pieces can't add up to the right number, and then how many
-- units there are, and if others have such units there too.
function choosePieces(kind, count, here, tile, system)
  local singles, threes, on, alone = {}, {}, {}, true
  for _, o in ipairs(here) do
    local color = string.match(o.getName(), "^(%a+) " .. kind.unit .. "$")
    if color and o.getName() ~= kind.name then alone = false end
  end
  for _, o in ipairs(here) do
    local name = o.getName()
    -- Tokens have no color, so next to someone else's units they could be theirs.
    if not alone and string.find(name, "Token$") then name = "" end
    if name == kind.name or name == "x1 " .. kind.unit .. " Token" then
      local planet = kind.unit == "Infantry" and planetAt(tile, system, o.getPosition()) or "space"
      on[planet] = on[planet] or {}
      -- Plastic pieces last, because the last one is taken first.
      table.insert(on[planet], name == kind.name and #on[planet] + 1 or 1, o)
    elseif name == "x3 " .. kind.unit .. " Token" then
      table.insert(threes, o)
    end
  end
  local all = 3 * #threes
  for _, list in pairs(on) do all = all + #list end
  while next(on) do
    local best = on.space and "space" or nil
    for planet, list in pairs(on) do
      if not best or (best ~= "space" and #list > #on[best]) then best = planet end
    end
    table.insert(singles, table.remove(on[best]))
    if #on[best] == 0 then on[best] = nil end
  end
  for large = 0, math.min(#threes, math.floor(count / 3)) do
    if count - 3 * large <= #singles then
      local chosen = {}
      for i = 1, large do table.insert(chosen, { object = threes[i], value = 3 }) end
      for i = 1, count - 3 * large do table.insert(chosen, { object = singles[i], value = 1 }) end
      return chosen
    end
  end
  return nil, all, not alone
end

-- A free spot for a ship in the space of a system, as far as possible from other pieces.
function spaceSpot(tile, system, taken)
  local middle, best, most = tile.getPosition(), nil, -1
  for _, radius in ipairs({ 2.2, 1.6, 1 }) do
    for angle = 0, 345, 15 do
      local a = math.rad(angle)
      local p = { x = middle.x + radius * math.cos(a), y = middle.y, z = middle.z + radius * math.sin(a) }
      if not planetAt(tile, system, p) then
        local free = 3   -- more than enough
        for _, t in ipairs(taken) do
          free = math.min(free, math.sqrt((t.x - p.x) ^ 2 + (t.z - p.z) ^ 2))
        end
        if free > most + 0.01 then best, most = p, free end
      end
    end
  end
  best = best or { x = middle.x, y = middle.y, z = middle.z }
  table.insert(taken, best)
  return best
end

-- Moves units from one system to another, and lands infantry and mechs on the planets. It does
-- nothing if it can't find all the pieces.
function STEPS.move(bot, step)
  local from, fromSystem = findSystem(step.from)
  local to, toSystem = findSystem(step.to)
  if not from or not to then
    return cannot("I don't see tile " .. (from and step.to or step.from) .. " on the map")
  end
  local positions, objects = { from = from.getPosition(), to = to.getPosition() }, {}
  for _, o in ipairs(getObjects()) do
    local p, guid = o.getPosition(), o.getGUID()
    if guid ~= from.getGUID() and guid ~= to.getGUID() and not o.held_by_color
        and not has({ "Scripting", "Hand", "Bag", "Infinite" }, o.type) then
      positions[guid], objects[guid] = p, o
    end
  end
  local hexes, here, taken = hexesOf(positions), {}, {}
  if not hexes.from or not hexes.to then return cannot("the mod doesn't tell me what lies in these tiles") end
  for guid, o in pairs(objects) do
    if hexes[guid] == hexes.from then table.insert(here, o) end
    if hexes[guid] == hexes.to and o.getBounds().size.x < 5 then
      table.insert(taken, { x = positions[guid].x, z = positions[guid].z })
    end
  end
  table.sort(here, function(a, b) return a.getGUID() < b.getGUID() end)
  local token = to.positionToWorld({ x = 1.8, y = 0, z = 0 })   -- the command token comes here
  table.insert(taken, { x = token.x, z = token.z })
  -- Pieces from another system may still be on their way to here.
  work.spots = work.spots or {}
  work.spots[step.to] = work.spots[step.to] or {}
  for _, p in ipairs(work.spots[step.to]) do table.insert(taken, p) end
  local flagship = step.units.Flagship and flagshipOf(bot)

  local chosen = {}
  for unit, count in pairs(step.units) do
    local name = bot .. " " .. unit
    for _, o in ipairs(here) do
      if unit == "Flagship" and flagship and o.getName() == flagship then name = flagship end
    end
    local list, all, mixed = choosePieces({ unit = unit, name = name }, count, here, from, fromSystem)
    if not list and all >= count then   -- only tokens for 3 are left, and fewer have to go
      for i, o in ipairs(here) do
        if o.getName() == "x3 " .. unit .. " Token" then
          local new = splitToken(o, bot)
          if new then
            table.remove(here, i)
            for _, token in ipairs(new) do table.insert(here, token) end
            list, all, mixed = choosePieces({ unit = unit, name = name }, count, here, from, fromSystem)
          end
          break
        end
      end
    end
    if not list then
      return cannot(all >= count and "the tokens for " .. unit .. " in tile " .. step.from
          .. " can't be split into " .. count
          or "I found " .. (all == 0 and "no" or "only " .. all) .. " " .. unit .. " of " .. bot .. " in tile " .. step.from .. " and need " .. count
          .. (mixed and " (I don't count tokens there, because others have such units there too)" or ""))
    end
    chosen[unit] = list
  end
  local places = {}   -- how many planets each kind of unit lands on
  for _, planet in ipairs(step.land) do
    local unit = planet.unit or "Infantry"
    places[unit] = (places[unit] or 0) + 1
  end
  for unit, count in pairs(places) do
    if count > #(chosen[unit] or {}) then
      return cannot("there are fewer pieces of " .. unit .. " than planets to land on")
    end
  end
  for _, planet in ipairs(step.land) do   -- planet tokens can have moved away
    local there = false
    for _, data in ipairs(toSystem.planets or {}) do there = there or data.name == planet.planet end
    if not there then return cannot("I don't find " .. planet.planet .. " in tile " .. step.to) end
  end
  local landed = {}   -- how many ground forces each planet has got
  local function nextPlanet(unit, value)
    local best = nil
    for _, planet in ipairs(step.land) do
      local name = planet.planet
      if (planet.unit or "Infantry") ~= unit then   -- another kind of unit lands there
      elseif not best or (landed[name] or 0) < (landed[best] or 0) then best = name end
    end
    if best then landed[best] = (landed[best] or 0) + value end
    return best
  end
  local used, moved = {}, {}
  local function place(piece, p, planet)
    local o = piece.object
    noteMove(o)
    moved[o.getGUID()] = true
    if turns then
      turns.owners = turns.owners or {}
      turns.owners[o.getGUID()] = bot
    end
    table.insert(work.spots[step.to], { x = p.x, z = p.z })
    o.setLock(false)
    o.setPositionSmooth({ p.x, p.y + 1.5, p.z }, false, false)
    expect(o, { bot = bot, tile = step.to, hex = hexes.to, planet = planet, name = o.getName() })
  end
  local names = {}
  for unit in pairs(chosen) do table.insert(names, unit) end
  table.sort(names)
  for _, unit in ipairs(names) do
    for _, piece in ipairs(chosen[unit]) do
      local planet = places[unit] and nextPlanet(unit, piece.value) or nil
      if planet then
        used[planet] = (used[planet] or 0) + 1
        for _, data in ipairs(toSystem.planets) do
          if data.name == planet then
            -- In a small circle around the middle of the planet, inside its edge.
            place(piece, spotOn(to, toSystem, data, math.rad(used[planet] * 72),
                                used[planet] == 1 and 0 or 0.6), planet)
          end
        end
      else
        place(piece, spaceSpot(to, toSystem, taken), nil)
      end
    end
  end
  flagEmptyPlanets(bot, from, fromSystem, here, moved)
  return true
end

-- A planet that keeps no unit needs an owner token to stay the bot's.
function flagEmptyPlanets(bot, tile, system, here, moved)
  local left, before, faction = {}, {}, askMod("TI4_FACTION_HELPER", "fromColor", bot)
  if not faction then return end   -- neutral units
  local token = faction.tokenName .. " Owner Token"
  for _, o in ipairs(here) do
    local name = o.getName()
    local unit = string.find(name, "^" .. bot .. " ") or string.find(name, " Infantry Token$")
    local planet = (unit or name == token) and planetAt(tile, system, o.getPosition())
    if planet then
      before[planet] = true
      if not moved[o.getGUID()] then left[planet] = true end
    end
  end
  for _, bag in ipairs(getObjects()) do
    if bag.getName() == token .. "s Bag" then
      for _, planet in ipairs(system.planets or {}) do
        if before[planet.name] and not left[planet.name] then
          local p = tile.positionToWorld({ x = planet.position.x, y = planet.position.y, z = planet.position.z })
          local flag = bag.takeObject({ smooth = false, position = { p.x, p.y + 1, p.z } })
          if flag then noteMove(flag, { new = true }) end
        end
      end
    end
  end
end

-- New planets and frontier tokens are explored when the pieces have arrived.
function STEPS.explore(bot, step)
  if step.now or step.planet and step.tile then   -- nothing has to arrive there first
    work.explore = work.explore or {}
    table.insert(work.explore, { bot = bot, planet = step.planet, trait = step.trait,
                                 tile = step.tile, text = step.text })
    later(2)
    return true
  end
  for _, goal in pairs(work.expected or {}) do
    if step.planet and goal.planet == step.planet or step.tile and goal.tile == step.tile then
      work.explore = work.explore or {}
      table.insert(work.explore, { bot = bot, planet = step.planet, trait = step.trait,
                                   tile = goal.tile, text = step.text })
      return true
    end
  end
  return cannot("I don't see any units on their way there")
end

-- The bot's trade goods or commodities that add up to this number, or nil. If they can't
-- add up to it exactly, the second value says how much too much they are.
function goodsOf(bot, count, commodities, seats)
  local positions = {}
  for _, o in ipairs(getObjects()) do
    if string.find(string.lower(o.getName()), "tradegood", 1, true)
        and (o.is_face_down == true) ~= commodities and o.type ~= "Bag" and o.type ~= "Infinite" then
      positions[o.getGUID()] = o.getPosition()
    end
  end
  local small, large = {}, {}
  for guid, color in pairs(areasOf(positions, seats)) do
    local o = getObjectFromGUID(guid)
    if color == bot and o.getQuantity() <= 1 then
      table.insert(string.find(o.getName(), "x3", 1, true) and large or small, o)
    end
  end
  for threes = math.min(#large, math.floor(count / 3)), 0, -1 do
    local ones = count - 3 * threes
    if ones <= #small then
      local chosen = {}
      for i = 1, threes do table.insert(chosen, large[i]) end
      for i = 1, ones do table.insert(chosen, small[i]) end
      return chosen, 0
    end
  end
  local chosen, total = {}, 0
  for _, list in ipairs({ large, small }) do
    for _, o in ipairs(list) do
      if total < count then
        table.insert(chosen, o)
        total = total + (list == large and 3 or 1)
      end
    end
  end
  if total < count then return nil end
  return chosen, total - count
end

-- Takes trade goods or commodities away, and gives change for a token that is worth 3.
function STEPS.pay(bot, step, seats)
  bot = step.of or bot
  local chosen, change = goodsOf(bot, step.count, step.commodities == true, seats)
  if chosen and change > 0 then
    if not STEPS.goods(bot, { to = bot, count = change, commodities = step.commodities == true }, seats) then
      return cannot("I can't give change, because I don't find the bag of trade goods")
    end
  end
  for _, o in ipairs(chosen or {}) do
    noteMove(o, { again = o.getName() .. " Bag", name = o.getName() })
    laid[o.getGUID()] = nil
    o.destruct()
  end
  if not chosen then
    return cannot("I don't see that many " .. (step.commodities and "commodities" or "trade goods") .. " of "
        .. bot .. " on the table")
  end
  return true
end

-- Turns commodities over, which makes them trade goods.
function STEPS.convert(bot, step, seats)
  local chosen, change = goodsOf(bot, step.count, true, seats)
  if not chosen then return cannot("I don't see that many commodities of " .. bot .. " on the table") end
  if change > 0 then return cannot("its tokens for 3 would have to be changed into tokens for 1 first") end
  for _, o in ipairs(chosen) do
    noteMove(o)
    -- Trade goods lie on another sheet than commodities.
    if layGoods(o, bot, false) then
      o.setRotationSmooth({ 180, 0, 0 }, false, false)
    else
      o.flip()
    end
  end
  return true
end

-- Draws cards face down, straight into the hand.
function STEPS.draw(bot, step)
  local hand, drawn = handSpot(bot), 0
  if not hand then return cannot("I don't find its hand on the table") end
  for i = 1, step.count do
    local deck = getObjectFromGUID(askMod("TI4_DECK_HELPER", "getDeckWithReshuffle", step.deck) or "")
    local card = deck
    if deck and deck.type == "Deck" then
      card = deck.takeObject({ smooth = false, top = true, position = { hand.x + i - 1, hand.y, hand.z },
                               rotation = { 0, hand.z > 0 and 0 or 180, 180 } })
    elseif deck then   -- the last card
      deck.setPosition({ hand.x, hand.y, hand.z })
    end
    if not card then break end
    noteMove(card, { into = step.deck })
    expect(card, { bot = bot, hand = true })
    drawn = drawn + 1
  end
  if drawn > 0 then
    work.limits = work.limits or {}
    table.insert(work.limits, { bot = bot, deck = step.deck, keep = step.keep })
  end
  if drawn == step.count then return true end
  if drawn == 0 then return cannot("I don't find the deck, or it is empty") end
  return step.text .. " I have done " .. drawn .. " of " .. step.count .. ", and then the deck was empty."
end

-- A law can make a hand too big. The bot chooses what it discards.
function STEPS.limit(bot, step)
  work.limits = work.limits or {}
  table.insert(work.limits, { bot = bot, deck = step.deck, keep = step.keep })
  later(1)
  return true
end

-- Returns a card from the hand to its deck, or puts it on the discard pile.
function STEPS.giveback(bot, step)
  for _, card in pairs(handGuids(bot)) do
    if card.getName() == step.name then
      noteMove(card)
      if step.deck == "Actions" then
        return askMod("TI4_DECK_HELPER", "discardCard", { guid = card.getGUID(), name = step.name })
            or cannot("the mod's discard tool didn't take it")
      end
      local deck = getObjectFromGUID(askMod("TI4_DECK_HELPER", "getDeck", step.deck) or "")
      if not deck or deck.type ~= "Deck" then return cannot("I don't find that deck") end
      deck.putObject(card)
      Wait.time(function() deck.shuffle() end, 1)
      return true
    end
  end
  return cannot("I don't find the card in its hand")
end

-- Lays a card face up in the bot's area, and shows it to the bot.
function STEPS.relic(bot, step, seats)
  local deck = getObjectFromGUID(askMod("TI4_DECK_HELPER", "getDeckWithReshuffle", "Relics") or "")
  if not deck or deck.type ~= "Deck" then return cannot("I don't find the relic deck") end
  local spot = spotForCard(bot, seats, { group = "relic" })
  local card = deck.takeObject({ smooth = false, top = true, position = { spot.x, spot.y, spot.z },
                                 rotation = { 0, spot.z > 0 and 0 or 180, 0 } })
  if not card then return cannot("the relic deck gave me no card") end
  noteMove(card, { into = "Relics", name = card.getName() })
  work.settle = work.settle or {}
  table.insert(work.settle, { bot = bot, kind = "Relics", guid = card.getGUID(), name = card.getName() })
  later(2)
  return true
end

-- Puts a card where it belongs: hand, area, planet (next to its card), discard or purge.
function STEPS.put(bot, step, seats)
  local card = getObjectFromGUID(step.guid)
  if not card then return cannot("I don't find the card any more") end
  local support = supportOf(card)
  if support then clearSupport(card) end
  if support and support ~= bot and step.to == "area" and laySupport(bot, card) then
    say(bot .. " now has " .. card.getName() .. ". It lies on the Secrets Mat with " .. bot .. "'s token on it.")
    return true
  end
  noteMove(card, { name = step.to ~= "hand" and card.getName() or nil })
  card.setLock(false)
  if step.to == "discard" then
    return askMod("TI4_DECK_HELPER", "discardCard", { guid = step.guid, name = card.getName() })
        or cannot("the mod's discard tool didn't take it")
  elseif step.to == "purge" then
    for _, o in ipairs(getObjects()) do
      if o.getName() == "Purge Bag" then
        o.putObject(card)
        return true
      end
    end
    return cannot("I don't find the Purge Bag")
  elseif step.to == "hand" then
    local hand = handSpot(bot)
    if not hand then return cannot("I don't find its hand on the table") end
    -- First face down, so that nobody reads it on its way.
    card.setRotation({ 0, hand.z > 0 and 0 or 180, 180 })
    card.setPosition({ hand.x, hand.y, hand.z })
    expect(card, { bot = bot, hand = true })
    return true
  end
  local near = nil
  if step.to == "planet" then
    local positions = {}
    for _, o in ipairs(getObjects()) do
      if o.type == "Card" and o.getName() == step.planet then positions[o.getGUID()] = o.getPosition() end
    end
    for guid, color in pairs(next(positions) and areasOf(positions, seats) or {}) do
      if color == bot then near = positions[guid] end
    end
  end
  local item = { guid = step.guid, name = card.getName(), near = near }
  if step.to == "planet" then
    attached[step.guid] = step.planet
    item.group, item.planet = "attachment", step.planet
  end
  local spot = spotForCard(bot, seats, item)
  -- At once, because a card that moves slowly can fall back into the hand.
  card.setRotation({ 0, spot.turn or spot.z > 0 and 0 or 180, 0 })
  card.setPosition(spot)
  return true
end

-- The name of a card without marks like "(PoK)" or "Ω", spaces and capitals.
function plainName(name)
  name = string.gsub(string.gsub(name, "%s*%b()", ""), "Ω", "")
  return (string.gsub(string.lower(name), "[^%w]", ""))
end

-- Takes a technology card from the bot's own deck and puts it on its technology board.
function STEPS.technology(bot, step, seats)
  local decks, positions = {}, {}
  for _, o in ipairs(getObjects()) do
    if o.getName() == "Technology Cards" and o.type == "Deck" then
      decks[o.getGUID()], positions[o.getGUID()] = o, o.getPosition()
    end
  end
  for guid, color in pairs(next(positions) and areasOf(positions, seats) or {}) do
    if color == bot then
      for _, entry in ipairs(decks[guid].getObjects()) do
        local name = entry.name or entry.nickname
        if plainName(name) == plainName(step.name) then
          local place = askMod("TI4_TECHNOLOGY_HELPER", "getVacantPosOnTechBoard",
                               { cardName = name, color = bot })
          local p = place and place.position or freeSpot(seats, bot)
          local card = decks[guid].takeObject({ guid = entry.guid, smooth = false,
            position = { p.x, p.y + 1, p.z },
            rotation = { 0, place and place.rotation.y or p.z > 0 and 0 or 180, 0 } })
          if card then noteMove(card, { into = guid, name = name }) end
          return card ~= nil
        end
      end
    end
  end
  return cannot("I don't find this card in a deck named Technology Cards in its area")
end

-- The bot's own command tokens on and next to its command sheet, by pool. "loose" are the
-- new ones that the mod lays next to the sheet in the status phase.
function tokensOf(bot)
  local faction = askMod("TI4_FACTION_HELPER", "fromColor", bot)
  local sheet = faction and getObjectFromGUID(faction.commandSheetGuid)
  if not sheet then return nil end
  local found = { tactics = {}, fleet = {}, strategy = {}, loose = {} }
  for _, o in ipairs(getObjects()) do
    if o.getName() == faction.tokenName .. " Command Token" then
      local p = sheet.positionToLocal(o.getPosition())
      local pool = poolAt(p)
      if pool then
        table.insert(found[pool], o)
      elseif p.x * p.x + p.z * p.z < 50 then
        table.insert(found.loose, o)
      end
    end
  end
  return found, sheet
end

-- The bot decides next how it divides its command tokens.
function STEPS.redistribute(bot)
  local tokens = tokensOf(bot)
  if not tokens then return cannot("I don't find its command sheet") end
  work.settle = work.settle or {}
  table.insert(work.settle, { bot = bot, kind = "Tokens" })
  return true
end

-- Moves command tokens until each pool has the right number.
function STEPS.spread(bot, step)
  local tokens, sheet = tokensOf(bot)
  if not tokens then return cannot("I don't find its command sheet") end
  local free, total = tokens.loose, #tokens.loose
  for pool in pairs(POOLS) do total = total + #tokens[pool] end
  if total ~= step.tactics + step.fleet + step.strategy then
    return cannot("I count " .. total .. " command tokens at its command sheet, and this needs "
        .. step.tactics + step.fleet + step.strategy)
  end
  for pool in pairs(POOLS) do
    while #tokens[pool] > step[pool] do table.insert(free, table.remove(tokens[pool])) end
  end
  for pool, angle in pairs(POOLS) do
    local taken = {}
    for _, o in ipairs(tokens[pool]) do table.insert(taken, sheet.positionToLocal(o.getPosition())) end
    for i = #tokens[pool] + 1, step[pool] do
      -- The spot in the pool that is farthest from its other tokens.
      local best, most = nil, -1
      for _, r in ipairs({ 2.7, 2, 3.4 }) do
        for turn = -20, 20, 10 do
          local a = math.rad(angle + turn)
          local p, away = { x = r * math.cos(a), z = r * math.sin(a) }, 100
          for _, t in ipairs(taken) do away = math.min(away, (t.x - p.x) ^ 2 + (t.z - p.z) ^ 2) end
          if away > most + 0.001 then best, most = p, away end
        end
      end
      table.insert(taken, best)
      local token, r = table.remove(free), sheet.getRotation()
      noteMove(token)
      token.setLock(false)
      token.setPositionSmooth(sheet.positionToWorld({ x = best.x, y = 1 + i * 0.3, z = best.z }), false, false)
      -- The mod lays the tokens of the fleet pool upside down.
      token.setRotationSmooth({ r.x, r.y, pool == "fleet" and 180 or 0 }, false, false)
    end
  end
  return true
end

-- An owner token from the bot's bag, or nil.
function ownerToken(bot, p, turn)
  local faction = askMod("TI4_FACTION_HELPER", "fromColor", bot)
  for _, o in ipairs(faction and getObjects() or {}) do
    if o.type == "Infinite" and o.getName() == faction.tokenName .. " Owner Tokens Bag" then
      local token = o.takeObject({ smooth = false, position = { p.x, p.y, p.z }, rotation = { 0, turn, 0 } })
      if token then noteMove(token, { new = true, name = token.getName() }) end
      return token
    end
  end
  return nil
end

-- Claims a part of the expedition with an owner token.
function STEPS.expedition(bot, step)
  local expedition, token = readExpedition(), expeditionToken()
  if not expedition then return cannot("I don't see the expedition on the table") end
  if expedition.claimed[step.part] then return cannot(expedition.claimed[step.part] .. " has claimed that part already") end
  local a = math.rad(EXPEDITION[step.part])
  local p = token.positionToWorld({ x = 1.2 * math.cos(a), y = 0, z = 1.2 * math.sin(a) })
  local middle = token.getPosition()
  -- Its long side lies across the part, as printed.
  local turn = math.deg(math.atan2(p.x - middle.x, p.z - middle.z))
  if not ownerToken(bot, { x = p.x, y = middle.y + 1, z = p.z }, turn) then
    return cannot("I don't find its bag of owner tokens")
  end
  breakthroughs[bot] = true
  return true
end

-- An Ingress Token that isn't on the map yet, put at a position. The mod keeps them in the
-- bag "Fracture". "used" are the ones that have just been put somewhere.
function ingressToken(p, used)
  local place = { p.x, p.y + 2, p.z }
  for _, bag in ipairs(getObjects()) do
    if bag.type == "Bag" and bag.getName() == "Fracture" then
      for _, entry in ipairs(bag.getObjects()) do
        if entry.name == "Ingress Token" and not used[entry.guid] then
          used[entry.guid] = true
          local token = bag.takeObject({ guid = entry.guid, smooth = false, position = place,
                                         rotation = { 0, 180, 0 } })
          if token then noteMove(token, { into = bag.getGUID(), name = "an Ingress Token" }) end
          return token
        end
      end
    end
  end
  for _, o in ipairs(getObjects()) do   -- someone may have taken them out of the bag
    if o.getName() == "Ingress Token" and not used[o.getGUID()] and not o.held_by_color then
      used[o.getGUID()] = true
      noteMove(o)
      o.setLock(false)
      o.setPositionSmooth(place, false, false)
      return o
    end
  end
  return nil
end

-- Brings the Fracture into play. Whoever gains a breakthrough first rolls a die for it. The bot
-- that opens it chooses the systems for the Ingress Tokens: see fracture.py.
function STEPS.fracture(bot, step)
  if #ingressTiles() > 0 then return true end   -- it has come into play in the meantime
  if step.roll then
    local roll = math.random(1, 10)
    say("rolls " .. roll .. " for the Fracture, which comes into play on a 1 or 10.", bot)
    if roll > 1 and roll < 10 then return true end
  end
  local used, missing, laid = {}, {}, false
  for i, number in ipairs(step.tiles or {}) do
    local ok, token = pcall(function()
      local tile, system, _, here = lookInto(number)
      local taken = {}
      for _, o in ipairs(here) do
        local p = o.getPosition()
        table.insert(taken, { x = p.x, z = p.z })
      end
      return ingressToken(spaceSpot(tile, system, taken), used)
    end)
    if not ok or not token then table.insert(missing, step.places[i]) end
  end
  local places = table.concat(step.places or {}, ", ")
  local text = "opens the Fracture, with Ingress Tokens in " .. places .. "."
  if (step.moved or 0) > 0 then
    text = text .. " Its breakthrough moved " .. step.moved .. " of them to gravity rifts."
  end
  say(text, bot)
  remember("The Fracture came into play: " .. bot .. " " .. text)
  local left = {}
  if #missing > 0 then
    table.insert(left, "Put 1 Ingress Token in each of: " .. table.concat(missing, ", ") .. ".")
  end
  local systems = askMod("TI4_SYSTEM_HELPER", "systems") or {}
  for _, o in ipairs(getObjects()) do
    if systems[o.getGUID()] and systems[o.getGUID()].fracture then laid = true end
  end
  if not laid then
    table.insert(left, "Place the tiles of the Fracture along an edge of the map, with their neutral units.")
  end
  return #left == 0 or table.concat(left, " ")
end

-- Marks a public objective as scored. Each seat has its own spot on the card, where the mod
-- puts it too: like the seats around the table.
function STEPS.score(bot, step)
  local held, card = {}, nil
  for _, color in ipairs(players) do
    for guid in pairs(handGuids(color)) do held[guid] = true end
  end
  for _, o in ipairs(getObjects()) do
    if o.type == "Card" and not o.is_face_down and not o.held_by_color and not held[o.getGUID()]
        and plainName(o.getName()) == plainName(step.name) then card = o end
  end
  if not card then return cannot("I don't see that objective lying face up") end
  local zones, own = askMod("TI4_ZONE_HELPER", "zonesAttributes") or {}, nil
  local low, high = { x = 1000, z = 1000 }, { x = -1000, z = -1000 }
  for _, zone in pairs(zones) do
    if zone.color == bot then own = zone.center end
    low = { x = math.min(low.x, zone.center.x), z = math.min(low.z, zone.center.z) }
    high = { x = math.max(high.x, zone.center.x), z = math.max(high.z, zone.center.z) }
  end
  local p, size, u, v = card.getPosition(), card.getBounds().size, 0, 0
  if own then
    u = (own.x - low.x) / math.max(high.x - low.x, 1) * 2 - 1
    v = (own.z - low.z) / math.max(high.z - low.z, 1) * 2 - 1
  end
  local token = ownerToken(bot, { x = p.x + (size.x - 0.5) / 2 * u, y = p.y + 1.5,
                           z = p.z + (size.z - 0.5) / 2 * v }, card.getRotation().y + 90)
  return token ~= nil or cannot("I don't find its bag of owner tokens")
end

-- Lays a card face up in a player's column of the Secrets Mat: in the first free row, or in
-- the last one if "last" is true. Returns the position, or nil.
function layOnMat(color, card, last)
  local mat, column = named("Secrets Mat")[1], nil
  for i, zone in ipairs(askMod("TI4_ZONE_HELPER", "zones") or {}) do
    if zone == color then column = i end
  end
  if not (mat and card and column) then return nil end
  local x, spot = -8.75 + 2.5 * (column - 1), nil
  for row = 0, 5 do   -- the row after these is for the owner token of the column
    local free = true
    for _, o in ipairs(getObjects()) do
      if o.type == "Card" and o.getGUID() ~= card.getGUID() then
        local p = mat.positionToLocal(o.getPosition())
        if math.abs(p.x - x) < 1.2 and math.abs(p.z - (-10.5 + 3.5 * row)) < 1.7 then free = false end
      end
    end
    if free and (last or not spot) then spot = { x = x, y = 1, z = -10.5 + 3.5 * row } end
  end
  if not spot then return nil end
  noteMove(card)
  card.setLock(false)
  local p = mat.positionToWorld(spot)
  p = { x = p.x, y = mat.getPosition().y + 1.5, z = p.z }
  -- At once, because a card that moves slowly can fall back into the hand.
  card.setRotation({ 0, mat.getRotation().y + 180, 0 })
  card.setPosition({ p.x, p.y, p.z })
  return p
end

-- Lays a scored secret objective face up in the bot's column of the Secrets Mat.
function STEPS.secret(bot, step)
  local card = nil
  for _, o in pairs(handGuids(bot)) do
    if o.getName() == step.name then card = o end
  end
  if not card then return cannot("I don't find the card in its hand") end
  return layOnMat(bot, card) ~= nil or cannot("I find no free place for it on the Secrets Mat")
end

-- ---- Support for the Throne. Whoever gets one has it in the own column of the Secrets Mat,
-- from the last row up, with an owner token of that player on it.

-- Whose Support for the Throne a card is, or nil if it is another card.
function supportOf(card)
  return string.match(card.getName(), "^Support for the Throne %((%a+)%)$")
end

-- The owner tokens that lie on a card, as { { token, color }, ... }.
function tokensOn(card)
  local found, c = {}, card.getPosition()
  for color, faction in pairs(askMod("TI4_FACTION_HELPER", "allFactions") or {}) do
    for _, o in ipairs(faction.tokenName and named(faction.tokenName .. " Owner Token") or {}) do
      local p = o.getPosition()
      if not o.held_by_color and math.abs(p.x - c.x) < 1.5 and math.abs(p.z - c.z) < 1.5 then
        table.insert(found, { o, color })
      end
    end
  end
  return found
end

-- Who has the Support for the Throne that lies on the Secrets Mat: the player whose token is on
-- it, or else the player of the column, unless it is that player's own card. The second result
-- is true if the card lies on the mat at all.
function supportHolder(card)
  local owner = supportOf(card)
  local mat = owner and named("Secrets Mat")[1]
  if not mat then return nil, false end
  local p = mat.positionToLocal(card.getPosition())
  if math.abs(p.x) > 10.2 or math.abs(p.z) > 12.5 or card.held_by_color then return nil, false end
  for _, one in ipairs(tokensOn(card)) do
    if one[2] ~= owner then return one[2], true end
  end
  local color = (askMod("TI4_ZONE_HELPER", "zones") or {})[math.floor((p.x + 10) / 2.5) + 1]
  return color ~= owner and color or nil, true
end

-- Gives a Support for the Throne to a player. "again" is what we expected of an earlier try
-- that failed. Returns false if there is no place on the mat.
function laySupport(color, card, again)
  local p = layOnMat(color, card, true)
  if not p then return false end
  local token = again and again.token and getObjectFromGUID(again.token)
  if token then
    token.setPosition({ p.x, p.y + 1.5, p.z })
  else
    local mat = named("Secrets Mat")[1]
    token = ownerToken(color, { x = p.x, y = p.y + 1.5, z = p.z }, mat.getRotation().y + 90)
  end
  expect(card, { bot = color, support = true, name = card.getName(), token = token and token.getGUID(),
                 tries = (again and again.tries or 0) + 1 })
  if not token then
    tellTodo(color, { { text = "Put an owner token of " .. color .. " on " .. card.getName() .. " on the Secrets "
        .. "Mat. I couldn't, because I don't find its bag of owner tokens.",
        step = { ["do"] = "support", guid = card.getGUID() } } })
  end
  return true
end

-- A Support for the Throne leaves the mat, so the owner tokens on it go back into their bags.
function clearSupport(card)
  local _, there = supportHolder(card)
  if not there then return end
  for _, one in ipairs(tokensOn(card)) do
    local name = one[1].getName()
    local bag = named(name .. "s Bag")[1]
    if bag then
      noteMove(one[1], bag.type == "Infinite" and { again = name .. "s Bag", name = name } or { name = name })
      one[1].setLock(false)
      bag.putObject(one[1])
    end
  end
end

-- Lays open what a bot still has of others in its hand or its area, for example because
-- someone gave it the card by hand.
function tidySupports(bot, seats)
  if not isBot(bot) then return end
  local cards, positions, found = {}, {}, {}
  for _, o in ipairs(ofKind("cards")) do
    local owner = o.type == "Card" and not o.held_by_color and supportOf(o)
    if owner and owner ~= bot and not select(2, supportHolder(o)) then
      cards[o.getGUID()], positions[o.getGUID()] = o, o.getPosition()
    end
  end
  if not next(cards) then return end
  local hand, areas = handGuids(bot), areasOf(positions, seats)
  for _, color in ipairs(players) do   -- cards above the hand of someone else are not the bot's
    if color ~= bot then
      for guid in pairs(handGuids(color)) do cards[guid] = nil end
    end
  end
  for guid, card in pairs(cards) do
    if hand[guid] or areas[guid] == bot then table.insert(found, card) end
  end
  for _, card in ipairs(found) do
    if laySupport(bot, card) then
      say("has " .. card.getName() .. ". It lies on the Secrets Mat now, with an owner token of " .. bot
          .. " on it. If " .. bot .. "'s token on the score track hasn't moved up for it yet, please "
          .. "move it 1 step.", bot)
    end
  end
end

-- Moves the bot's token on the score track. The side for 14 points has 15 fields, and lies
-- upside down.
function STEPS.points(bot, step)
  local faction, board = askMod("TI4_FACTION_HELPER", "fromColor", bot), nil
  for _, o in ipairs(getObjects()) do
    if o.getName() == "Scoreboard" then board = o end
  end
  if not (faction and board) then return cannot("I don't find the score track") end
  local fields, side = 11, -1
  if board.is_face_down then fields, side = 15, 1 end
  local token, score, at = nil, -1, nil
  for _, o in ipairs(getObjects()) do
    if o.getName() == faction.tokenName .. " Owner Token" then
      local p = board.positionToLocal(o.getPosition())
      if math.abs(p.x) <= 3.3 and math.abs(p.z) <= 0.5 then
        local now = math.floor((side * p.x + 3.25) / 6.5 * fields)
        if now > score then token, score, at = o, now, p end
      end
    end
  end
  if not token then return cannot("I don't see its owner token on the score track") end
  local new = math.max(0, math.min(fields - 1, score + step.count))
  local p = board.positionToWorld({ x = side * (6.5 * (new + 0.5) / fields - 3.25), y = at.y, z = at.z })
  noteMove(token)
  token.setLock(false)
  token.setPositionSmooth({ p.x, token.getPosition().y + 1.5, p.z }, false, false)
  return true
end

-- Takes the Custodians Token off Mecatol Rex, with an owner token on it, so that the mod
-- knows who has it.
function STEPS.custodians(bot, step, seats)
  for _, o in ipairs(getObjects()) do
    if o.getName() == "Custodians" and o.type == "Tile" then
      noteMove(o)
      o.setLock(false)
      local spot = freeSpot(seats, bot)
      o.setPosition({ spot.x, spot.y, spot.z })
      local token = ownerToken(bot, { x = spot.x, y = spot.y + 2, z = spot.z }, 0)
      return token ~= nil or "Put an owner token of " .. bot .. " on the Custodians Token in its area. "
          .. "I couldn't, because I don't find its bag of owner tokens."
    end
  end
  return cannot("I don't find the Custodians Token")
end

-- At the end of the status phase, and for !tokens.
function redistributeAll()
  tokensDue = false
  local late = dropScoring()
  if #late > 0 then
    say("The status phase ended before these bots could score: " .. table.concat(late, ", ")
        .. ". Please check their objectives.")
  end
  for _, bot in ipairs(activeBots()) do
    if not STEPS.redistribute(bot) then
      tellTodo(bot, { { text = withReason(settleText({ bot = bot, kind = "Tokens" }), reason),
                        step = { ["do"] = "redistribute" } } })
    end
  end
end

-- Diplomacy: a command token of every other player goes in the system.
function STEPS.protect(bot, step)
  local tile = findSystem(step.tile)
  if not tile then return cannot("I don't see tile " .. step.tile .. " on the map") end
  local bags, tokens, positions = {}, {}, { tile = tile.getPosition() }
  for _, o in ipairs(getObjects()) do
    local name = o.getName()
    if string.find(name, " Command Tokens Bag$") then bags[name] = o end
    if string.find(name, " Command Token$") then
      tokens[o.getGUID()], positions[o.getGUID()] = name, o.getPosition()
    end
  end
  local hexes, there, missing, number = hexesOf(positions), {}, {}, 0
  if not hexes.tile then return cannot("the mod doesn't tell me what lies in that tile") end
  for guid, name in pairs(tokens) do
    if hexes[guid] == hexes.tile then there[name] = true end
  end
  for color, faction in pairs(askMod("TI4_FACTION_HELPER", "allFactions") or {}) do
    if color ~= bot and has(players, color) and not there[faction.tokenName .. " Command Token"] then
      local bag, a = bags[faction.tokenName .. " Command Tokens Bag"], math.rad(60 * number)
      number = number + 1
      local p = positions.tile
      local token = bag and bag.getQuantity() ~= 0 and bag.takeObject({ smooth = false,
        position = { p.x + 1.5 * math.cos(a), p.y + 2, p.z + 1.5 * math.sin(a) },
        rotation = { 0, 0, 0 } })
      if token then
        noteMove(token, { into = bag.getGUID(), name = token.getName() })
      else
        table.insert(missing, color)
      end
    end
  end
  if number == 0 then return next(there) ~= nil or cannot("I see no other players") end
  table.sort(missing)
  return #missing == 0 or "Put a command token of " .. table.concat(missing, " and ")
      .. " from their command sheet in tile " .. step.tile
      .. ". Their bag of command tokens is empty."
end

-- What lies in a system: its tile, its data, its place on the map, and all the pieces there.
function lookInto(number)
  local tile, system = findSystem(number)
  if not tile then return nil end
  local positions, objects, here = { tile = tile.getPosition() }, {}, {}
  for _, o in ipairs(getObjects()) do
    if o.getGUID() ~= tile.getGUID() and not has({ "Scripting", "Hand", "Bag", "Infinite" }, o.type) then
      positions[o.getGUID()], objects[o.getGUID()] = o.getPosition(), o
    end
  end
  local hexes = hexesOf(positions)
  for guid, o in pairs(objects) do
    if hexes.tile and hexes[guid] == hexes.tile and o.getBounds().size.x < 5 then table.insert(here, o) end
  end
  table.sort(here, function(a, b) return a.getGUID() < b.getGUID() end)
  return tile, system, hexes.tile, here
end

-- A free spot on a planet, as far as possible from other pieces.
function planetSpot(tile, system, planet, taken)
  local best, most = nil, -1
  for step = 0, 12 do
    local p = spotOn(tile, system, planet, math.rad(step * 30), step == 0 and 0 or 0.6)
    local free = 3
    for _, t in ipairs(taken) do
      free = math.min(free, math.sqrt((t.x - p.x) ^ 2 + (t.z - p.z) ^ 2))
    end
    if free > most + 0.01 then best, most = p, free end
  end
  table.insert(taken, best)
  return best
end

-- Places units from the reinforcements. Infantry and fighters can also be tokens.
function STEPS.build(bot, step)
  local tile, system, hex, here = lookInto(step.tile)
  if not hex then return cannot("I don't see tile " .. step.tile .. " on the map") end
  local target, taken, missing, names = nil, {}, {}, {}
  for _, planet in ipairs(system.planets or {}) do
    if planet.name == step.planet then target = planet end
  end
  for _, o in ipairs(here) do
    local p = o.getPosition()
    table.insert(taken, { x = p.x, z = p.z })
  end
  -- Units that an earlier step of this action moved here may still be on their way.
  for _, p in ipairs(work and work.spots and work.spots[step.tile] or {}) do table.insert(taken, p) end
  for unit in pairs(step.units) do table.insert(names, unit) end
  table.sort(names)
  for _, unit in ipairs(names) do
    local onPlanet = has({ "Infantry", "Mech", "Space Dock", "PDS" }, unit)
    if onPlanet and not target then
      return cannot("I don't know on which planet of tile " .. step.tile .. " they go")
    end
    local plastic, tokens, special = nil, nil, unit == "Flagship" and flagshipOf(bot)
    for _, o in ipairs(getObjects()) do
      if o.type == "Bag" and (o.getName() == bot .. " " .. unit or special and o.getName() == special) then plastic = o end
      if o.type == "Infinite" and o.getName() == "x1 " .. unit .. " Tokens Bag" then tokens = o end
    end
    local left = plastic and plastic.getQuantity() or 0
    for i = 1, step.units[unit] do
      local bag = i <= left and plastic or tokens
      local piece = nil
      if bag then
        local p = onPlanet and planetSpot(tile, system, target, taken) or spaceSpot(tile, system, taken)
        piece = bag.takeObject({ smooth = false, position = { p.x, p.y + 1.5, p.z },
                                 rotation = { 0, tile.getRotation().y, 0 } })
      end
      if piece then
        noteMove(piece, bag == tokens and { new = true } or { into = bag.getGUID(), name = piece.getName() })
        expect(piece, { bot = bot, tile = step.tile, hex = hex, planet = onPlanet and step.planet or nil,
                        name = piece.getName() })
      else
        missing[unit] = (missing[unit] or 0) + 1
      end
    end
  end
  if next(missing) == nil then return true end
  local words = {}
  for _, unit in ipairs(names) do
    if missing[unit] then table.insert(words, missing[unit] .. " " .. unit .. (has({ "Infantry", "Mech",
        "Space Dock", "PDS" }, unit) and " on " .. step.planet or " in the space")) end
  end
  return "Put these units of " .. bot .. " in tile " .. step.tile .. ": " .. table.concat(words, ", ") .. ". I couldn't, "
      .. "because no more of them were in its reinforcements. The rest is done."
end

-- A bot's ground forces on one planet.
function forcesOn(bot, step, tile, system, here)
  local found = {}
  for _, o in ipairs(here) do
    local name = o.getName()
    if (name == bot .. " Infantry" or name == bot .. " Mech" or string.find(name, " Infantry Token$"))
        and planetAt(tile, system, o.getPosition()) == step.planet then
      table.insert(found, o)
    end
  end
  return found
end

-- Returns 1 infantry from a planet to the reinforcements.
function STEPS.remove(bot, step)
  local tile, system, hex, here = lookInto(step.tile)
  local forces, single, three = hex and forcesOn(bot, step, tile, system, here) or {}, false, nil
  for i, o in ipairs(forces) do
    local name = o.getName()
    if name == bot .. " Infantry" or name == "x1 Infantry Token" then single = true end
    if name == "x3 Infantry Token" then three = i end
  end
  if three and not single then
    local old = forces[three]
    local new = splitToken(old, bot)
    if new then
      table.remove(forces, three)
      for i, o in ipairs(here) do
        if o == old then table.remove(here, i) break end
      end
      for _, token in ipairs(new) do
        table.insert(forces, token)
        table.insert(here, token)
      end
    end
  end
  for _, o in ipairs(forces) do
    local name = o.getName()
    if name == bot .. " Infantry" or name == "x1 Infantry Token" then
      local bag = nil
      for _, b in ipairs(getObjects()) do
        if b.type == "Bag" and b.getName() == name then bag = b end
      end
      if not bag and name ~= "x1 Infantry Token" then return cannot("I don't find the bag for its infantry") end
      flagEmptyPlanets(bot, tile, system, here, { [o.getGUID()] = true })
      if bag then
        noteMove(o, { name = name })
        bag.putObject(o)
      else
        noteMove(o, { again = "x1 Infantry Tokens Bag", name = name })
        o.destruct()
      end
      return true
    end
  end
  return cannot("I see no single infantry of " .. bot .. " there")
end

-- Moves a bot's ground forces from a planet to the space around it.
function STEPS.lift(bot, step)
  local tile, system, hex, here = lookInto(step.tile)
  if not hex then return cannot("I don't see tile " .. step.tile .. " on the map") end
  local taken, moved = {}, {}
  for _, o in ipairs(here) do
    local p = o.getPosition()
    table.insert(taken, { x = p.x, z = p.z })
  end
  for _, o in ipairs(forcesOn(bot, step, tile, system, here)) do
    local p = spaceSpot(tile, system, taken)
    noteMove(o)
    moved[o.getGUID()] = true
    o.setPositionSmooth({ p.x, p.y + 1.5, p.z }, false, false)
    expect(o, { bot = bot, tile = step.tile, hex = hex, name = o.getName() })
  end
  flagEmptyPlanets(bot, tile, system, here, moved)
  return next(moved) ~= nil or cannot("I see no ground forces of " .. bot .. " there")
end

CARD_DECKS = { "Planets", "Legendary Abilities" }

-- Finds a card that nobody has yet, and the deck that holds it, if any. The mod's map tool
-- lays the planet cards on the map, or else they are in their deck. If a planet is on the
-- map twice, the card closest to "near" counts. "from" is a player who loses the card.
function freeCard(name, near, bot, seats, from)
  local cards, positions = {}, {}
  for _, o in ipairs(getObjects()) do
    if o.type == "Card" and o.getName() == name and not o.held_by_color then
      table.insert(cards, { card = o })
      table.insert(positions, o.getPosition())
    elseif o.type == "Deck" and (o.getName() == "" or has(CARD_DECKS, o.getName())) then
      for _, entry in ipairs(o.getObjects()) do
        if (entry.name or entry.nickname) == name then
          table.insert(cards, { deck = o, guid = entry.guid })   -- guids in decks can repeat
          table.insert(positions, o.getPosition())
        end
      end
    end
  end
  local areas = next(positions) and areasOf(positions, seats) or {}
  local best, distance = nil, nil
  for i, found in ipairs(cards) do
    local p, area = positions[i], areas[i]
    local d = near and (p.x - near.x) ^ 2 + (p.z - near.z) ^ 2 or 0
    if area == bot then return { mine = true } end
    local free = not area or area == from or found.deck and has(CARD_DECKS, found.deck.getName())
    if free and (not best or d < distance) then best, distance = found, d end
  end
  return best
end

-- Puts a card that nobody has yet in the bot's area.
function claimCard(found, name, bot, spot, down)
  local at = { spot.x, spot.y, spot.z }
  local rotation = { 0, spot.turn or spot.z > 0 and 0 or 180, down and 180 or 0 }
  local card = found.card
  if card then
    noteMove(card, { name = name })
    card.setLock(false)
    card.setPosition(at)   -- at once, so that it is gone before units land there
    card.setRotation(rotation)
  else
    local deck = found.deck
    local extra = { into = deck.getGUID(), name = name }
    if not has(CARD_DECKS, deck.getName()) then   -- cards that lay on the same planet
      local p, r = deck.getPosition(), deck.getRotation()
      extra = { name = name, x = p.x, y = p.y, z = p.z, rx = r.x, ry = r.y, rz = r.z }
    end
    card = deck.takeObject({ guid = found.guid, smooth = false, position = at, rotation = rotation })
    if not card then return false end
    noteMove(card, extra)
  end
  expect(card, { bot = bot, area = true, name = name })
  return true
end

-- The attachment cards of a planet that lie next to its card in another player's area.
function attachmentsOf(name, planet, seats)
  local found, at, p = {}, nil, planet.getPosition()
  local open = openCards(seats)
  for _, card in ipairs(open) do
    if card.guid == planet.getGUID() then at = card.color end
  end
  for _, card in ipairs(open) do
    if at and card.color == at and ATTACHMENTS[plainName(card.name)] then
      local o, planets = getObjectFromGUID(card.guid), {}
      for _, other in ipairs(open) do
        if other.color == at and planetFacts().planets[other.name] then
          table.insert(planets, getObjectFromGUID(other.guid))
        end
      end
      if attachedTo(o, planets, areaFrame(seats[at]), 2.7) == name then table.insert(found, o) end
    end
  end
  return found
end

-- Takes the cards of new planets, with those of their legendary abilities, and puts them in
-- the bot's area. Planet cards are exhausted, unless the step says "ready".
function STEPS.claim(bot, step, seats)
  local tile = step.tile and findSystem(step.tile)
  local near, found = tile and tile.getPosition(), {}
  for i, name in ipairs(step.names) do
    found[i] = freeCard(name, near, bot, seats, step.from)
    if not found[i] then return cannot("I find no free card of " .. name .. " on the map or in the planet deck") end
  end
  local missing, abilities = {}, planetFacts().ability
  -- First a place for each of the cards, with the attachments of the planets.
  local coming, places, count, spot = {}, {}, 0, nil
  for i, name in ipairs(step.names) do
    if not found[i].mine then
      table.insert(coming, { group = "planet", name = name, guid = found[i].card and found[i].card.getGUID() })
      for _, card in ipairs(found[i].card and attachmentsOf(name, found[i].card, seats) or {}) do
        attached[card.getGUID()] = name
        table.insert(coming, { group = "attachment", name = card.getName(), guid = card.getGUID(),
                               planet = name, o2 = card })
      end
    end
    local ability = abilities[name] and freeCard(abilities[name], near, bot, seats, step.from)
    if ability and not ability.mine then table.insert(coming, { group = "ability", name = abilities[name] }) end
  end
  if #coming > 0 then arrangeCards(bot, seats, coming) end
  for _, item in ipairs(coming) do
    if item.group ~= "attachment" then places[item.name] = item.spot end
  end
  local function take(card, name, down)
    if card.mine then return true end
    local place = places[name]
    if not place then
      spot = spot or freeSpot(seats, bot)
      count = count + 1
      place = { x = spot.x + (count - 1) * 2.5, y = spot.y + count, z = spot.z }
    end
    return claimCard(card, name, bot, place, down)
  end
  for i, name in ipairs(step.names) do
    -- Look again, because a deck of two cards is gone when one is taken.
    local card = i == 1 and found[i] or freeCard(name, near, bot, seats, step.from)
    if not (card and take(card, name, not step.ready)) then table.insert(missing, name) end
    local ability = abilities[name]
    if ability then
      card = freeCard(ability, near, bot, seats, step.from)
      if not (card and take(card, ability, false)) then table.insert(missing, ability) end
    end
  end
  for _, item in ipairs(coming) do
    if item.o2 and item.spot then claimCard({ card = item.o2 }, item.name, bot, item.spot, false) end
  end
  if #missing == 0 then return true end
  return "Put these cards in " .. bot .. "'s area: " .. table.concat(missing, ", ") .. ". I don't find them on the map "
      .. "or in the planet deck."
end

-- "of" is another player whose planets are exhausted.
function STEPS.planets(bot, step, seats)
  local positions = {}
  for _, o in ipairs(getObjects()) do
    if o.type == "Card" and has(step.names, o.getName()) then
      positions[o.getGUID()] = o.getPosition()
    end
  end
  local seen = {}
  for guid, color in pairs(areasOf(positions, seats)) do
    if color == (step.of or bot) then
      local card = getObjectFromGUID(guid)
      if (card.is_face_down == true) ~= step.down then
        noteMove(card)
        card.flip()
      end
      seen[card.getName()] = true
    end
  end
  local missing = {}
  for _, name in ipairs(step.names) do
    if not seen[name] then table.insert(missing, name) end
  end
  if #missing == 0 then return true end
  return "Turn " .. table.concat(missing, " and ") .. " of " .. (step.of or bot) .. (step.down and " face down (exhausted)"
      or " face up (ready)") .. ". I couldn't, because I don't see " .. (#missing == 1 and "this planet card" or
      "these planet cards") .. " in the area of " .. (step.of or bot) .. "."
end

function STEPS.goods(bot, step, seats)
  local bag = nil
  for _, o in ipairs(getObjects()) do
    if o.getName() == "x1 Commodities/Tradegoods Bag" and o.type == "Infinite" then bag = o end
  end
  if not bag then return cannot("I don't find the bag of trade goods") end
  tidyGoods(step.to, seats)
  local spot = nil   -- in the open, only if the player has no sheet yet
  for i = 1, step.count do   -- the side that lies face down makes it a trade good
    local place = goodsSpot(step.to, step.commodities == true)
    if not place then
      if not spot then
        spot = freeSpot(seats, step.to)
        if step.commodities then spot.x = spot.x + 3 end   -- not on top of new trade goods
      end
      place = { x = spot.x + (i % 3) - 1, y = spot.y + 1, z = spot.z + math.floor(i / 3) }
    end
    local piece = bag.takeObject({ smooth = false, rotation = { step.commodities and 0 or 180, 0, 0 },
      position = { place.x, place.y, place.z } })
    if piece then
      laid[piece.getGUID()] = { x = place.x, z = place.z, time = os.time() }
      noteMove(piece, { new = true, name = piece.getName() })
    end
  end
  return true
end

function STEPS.speaker(bot, step, seats)
  for _, o in ipairs(getObjects()) do
    if o.getName() == "Speaker Token" then
      noteMove(o)
      o.setLock(false)
      o.setPositionSmooth(freeSpot(seats, step.to), false, false)
      return true
    end
  end
  return cannot("I don't find the Speaker Token")
end

-- ---- Fights. bot.py leads them step by step (see combat.py). Here we count the units, roll
-- the dice on the mod's own MultiRollers, and move the pieces.

-- The units in a system: { guid, type, color, count, damaged, planet }. The mod knows the
-- names of all pieces, and gives a token to the closest player. So that tokens don't change
-- sides when ground forces land next to them, we keep in mind whose they were in this turn.
-- A piece that lies upside down is damaged.
function unitsAt(number)
  local tile, system = findSystem(number)
  if not tile then return {} end
  local hex, here = hexesOf({ tile = tile.getPosition() }).tile, {}
  for _, unit in ipairs(askMod("TI4_UNIT_HELPER", "getUnits") or {}) do
    if hex and unit.hex == hex then table.insert(here, unit) end
  end
  here = askMod("TI4_UNIT_HELPER", "fillUnitColors", here) or here
  local found = {}
  for _, unit in ipairs(here) do
    local o = getObjectFromGUID(unit.guid)
    local owner = unit.color
    if o and turns and string.find(o.getName(), " Token$") then
      turns.owners = turns.owners or {}
      owner = turns.owners[unit.guid] or owner
      turns.owners[unit.guid] = owner
    end
    if o and owner then
      local z = o.getRotation().z % 360
      table.insert(found, { guid = unit.guid, type = unit.unitType, color = owner,
        count = unit.count or 1, damaged = z > 90 and z < 270,
        token = string.find(o.getName(), " Token$") ~= nil,
        planet = planetAt(tile, system, o.getPosition()) })
    end
  end
  for _, unit in ipairs(neutralUnits(number)) do table.insert(found, unit) end
  return found
end

-- A system where the player whose turn it is faces a bot: ships of both in space, or its
-- units on a planet with a bot's units. "near" is looked at first.
function contested(near)
  local mine, tiles, first = turns.current, {}, nil
  local hexes = {}
  for _, unit in ipairs(listUnits()) do
    if unit.hex and unit.color then
      hexes[unit.hex] = hexes[unit.hex] or {}
      hexes[unit.hex][unit.color] = true
    end
  end
  local positions, numbers = {}, {}
  for _, one in ipairs(mapTiles()) do
    if one.system.tile then
      positions[one.guid], numbers[one.guid] = one.o.getPosition(), tostring(one.system.tile)
    end
  end
  for guid, hex in pairs(hexesOf(positions)) do
    for color in pairs(hexes[hex] and hexes[hex][mine] and hexes[hex] or {}) do
      if color ~= mine and (isBot(color) or isBot(mine)) then tiles[numbers[guid]] = true end
    end
  end
  local order = {}
  for number in pairs(tiles) do table.insert(order, number) end
  table.sort(order, function(a, b) return (a == near and "" or a) < (b == near and "" or b) end)
  for _, number in ipairs(order) do
    local places = {}
    for _, unit in ipairs(unitsAt(number)) do
      local ground = has({ "Infantry", "Mech", "PDS", "Space Dock" }, unit.type)
      if unit.planet or not ground then
        local place = ground and unit.planet or "space"
        places[place] = places[place] or {}
        places[place][unit.color] = true
      end
    end
    for _, colors in pairs(places) do
      for color in pairs(colors) do
        if colors[mine] and color ~= mine and (isBot(color) or isBot(mine)) then
          first = first or number
        end
      end
    end
  end
  return first
end

-- The system that was activated last in this turn.
function activatedTile()
  local system = askMod("TI4_SYSTEM_HELPER", "getActivatedSystem")
  return system and system.tile and tostring(system.tile) or nil
end

-- For !fight, and when a person's turn ends with an open fight. Returns true if one starts.
-- "data" is what bot.py has to know from the start, such as what follows after space cannons.
function startFight(number, data)
  if not number then return false end
  turns.fought = turns.fought or {}
  turns.fought[number] = true
  turns.fight = { tile = number, attacker = turns.current, tries = 0, data = data }
  return true
end

function fightCommand(color)
  if not mayAct(color) then return end
  if turns.fight then
    turns.fight.tries = 0
    clearWait("stuck")
    say("The fight in tile " .. turns.fight.tile .. " goes on.")
  elseif turns.forBot then
    say("I lead the fights of the bots myself.")
  else
    local active = activatedTile()
    if not startFight(contested(active) or active) then
      say("I don't see which system you attack. Activate it with your command token first.")
    end
  end
end

-- The mod calls this when someone activates a system.
-- Support for the Throne and Alliance go back if you activate a system with the owner's units.
function remindNotes(color, number)
  local state, here = readTable(), {}
  for _, unit in ipairs(unitsAt(number)) do here[unit.color or ""] = true end
  for _, card in ipairs(state and openCards(state.seats) or {}) do
    local note, owner = string.match(card.name, "^(.-) %((%a+)%)$")
    if card.color == color and not card.down and here[owner] and owner ~= color
        and (note == "Support for the Throne" or note == "Alliance") then
      say(color .. ": you activated a system with units of " .. owner .. ", so give back " .. card.name
          .. (note == "Alliance" and "." or ", take your owner token off it, and move your token on the "
              .. "score track 1 step down."))
    end
  end
end

function onSystemActivation(system)
  touched = os.time()
  local number = system and system.tile and tostring(system.tile)
  if not number or not turns or turns.forBot then return end
  local color, others = turns.current, {}
  turns.activated = number
  remindNotes(color, number)
  if auto and talksOn and #activeBots() > 0 then
    judgeApproach()
    turns.approach = { tile = number, had = countUnits(number, color), tries = 0 }
  end
  for _, unit in ipairs(unitsAt(number)) do
    if unit.color ~= color and (isBot(unit.color) or unit.color == NEUTRAL)
        and not has(others, unit.color) then
      table.insert(others, unit.color)
    end
  end
  if #others > 0 then
    say(color .. ": when your ships are in place, type !fight to fight against "
        .. table.concat(others, " and ") .. ".")
  end
end

-- The MultiRoller closest to a player's command sheet, as the mod's own button finds it.
function rollerOf(color)
  local sheet, best, distance = nil, nil, nil
  for _, o in ipairs(named("Command Sheet (" .. color .. ")")) do sheet = o.getPosition() end
  if not sheet then return nil end
  for _, o in ipairs(ofKind("rollers")) do
    local p = o.getPosition()
    local d = (p.x - sheet.x) ^ 2 + (p.z - sheet.z) ^ 2
    if not best or d < distance then best, distance = o, d end
  end
  return best
end

-- Fills in a player's MultiRoller, and rolls the dice too if "now" is true.
function fillRoller(roll, now)
  local roller = rollerOf(roll.color)
  if not roller then return false end
  roll.roller = roller.getGUID()
  givePlanetSizes()
  local more = { roll.nebula and "Nebula Defence" or nil }
  for _, name in ipairs(roll.modifiers or {}) do table.insert(more, name) end
  local ok, problem = pcall(function()
    roller.call("inject", { clickerColor = roll.color, unitTypeToCount = roll.units,
      vsColor = roll.vs ~= NEUTRAL and roll.vs or nil,   -- the MultiRoller only knows players
      plasmaScoring = roll.plasma == true, rollType = now and roll.kind or nil,
      extraModifiers = next(more) and more or nil })
  end)
  if not ok then print("The MultiRoller didn't work: " .. tostring(problem)) end
  return ok
end

-- The dice of MultiRollers on the table: { guid, name, hit, value, resting, x, z }.
function combatDice()
  local found = {}
  for _, o in ipairs(ofKind("dice")) do
    local name, hit = string.match(o.getName(), "^(.*) hits on (%d+)$")
    if name and o.type == "Dice" then
      local p = o.getPosition()
      table.insert(found, { guid = o.getGUID(), name = name, hit = tonumber(hit),
                            value = o.getValue(), resting = o.resting, x = p.x, z = p.z })
    end
  end
  return found
end

function startRolls(rolls)
  local fight = turns.fight
  fight.rolls = rolls
  local old = {}
  for _, die in ipairs(combatDice()) do old[die.guid] = true end
  for _, roll in ipairs(rolls) do
    roll.old, roll.since, roll.bot = old, os.time(), isBot(roll.color)
    local neutral = roll.color == NEUTRAL or roll.own
    say(((roll.bot or neutral) and "rolls for " or "please roll for ") .. roll.text .. ".", roll.color)
    if neutral then
      roll.result = { failed = true }   -- they have no MultiRoller, so bot.py rolls for them
    else
      fillRoller(roll, roll.bot)
    end
    if not roll.bot and not neutral then
      setWait("fight " .. roll.color, roll.color, "Roll your dice for " .. roll.text .. ": click "
              .. roll.button .. " on your MultiRoller, which I filled in. Or type !roll, or !hits "
              .. "and how many hits you made.", "Click " .. roll.button
              .. " on your MultiRoller, or type !roll.")
    end
  end
end

-- Reads the dice that have been rolled. Returns true when all of them lie still.
function readRolls(rolls)
  local dice, rollers, done = combatDice(), {}, true
  for _, o in ipairs(ofKind("rollers")) do rollers[o.getGUID()] = o.getPosition() end
  for _, die in ipairs(dice) do
    local distance = nil
    for guid, p in pairs(rollers) do
      local d = (p.x - die.x) ^ 2 + (p.z - die.z) ^ 2
      if not distance or d < distance then die.roller, distance = guid, d end
    end
  end
  for _, roll in ipairs(rolls) do
    if not roll.result then
      local mine, key, resting = {}, "", true
      for _, die in ipairs(dice) do
        if die.roller == roll.roller and not roll.old[die.guid] then
          table.insert(mine, { name = die.name, hit = die.hit, value = die.value })
          key = key .. die.guid .. "=" .. tostring(die.value) .. " "
          resting = resting and die.resting
        end
      end
      -- The same result twice, because some units roll a second time when they miss.
      if #mine > 0 and resting and roll.last == key and os.time() - roll.since >= 4 then
        roll.result = { dice = mine }
      elseif roll.bot and os.time() - roll.since > 25 then
        roll.result = { failed = true }
      else
        roll.last, done = key, false
      end
      if roll.result then clearWait("fight " .. roll.color) end
    end
  end
  return done
end

-- True for ships if the hits are in space, and for ground forces if they are on a planet.
function takesHits(loss, unit)
  if unit.color ~= loss.color then return false end
  if loss.planet then
    return unit.planet == loss.planet and has({ "Infantry", "Mech" }, unit.type)
  end
  return not has({ "Infantry", "Mech", "PDS", "Space Dock" }, unit.type)
end

-- Asks people to take their losses, and remembers what was there before.
function startLosses(losses)
  local units = unitsAt(turns.fight.tile)
  turns.fight.losses = losses
  for _, loss in ipairs(losses) do
    loss.before, loss.flipped = 0, {}
    for _, unit in ipairs(units) do
      if takesHits(loss, unit) then
        loss.before = loss.before + unit.count
        if unit.damaged then loss.flipped[unit.guid] = true end
      end
    end
    say(loss.text)
    setWait("fight " .. loss.color, loss.color, loss.text .. " I see it when you're done. If I "
            .. "don't, type !ok.", "Take " .. loss.hits .. " hits in tile " .. turns.fight.tile .. ".")
  end
end

-- Returns true when everyone has taken their losses, twice in a row.
function checkLosses(losses)
  local units, all = unitsAt(turns.fight.tile), true
  for _, loss in ipairs(losses) do
    local taken, left, there = loss.before, 0, {}
    for _, unit in ipairs(units) do
      there[unit.guid] = true
      if takesHits(loss, unit) then
        taken, left = taken - unit.count, left + unit.count
        if unit.damaged and not loss.flipped[unit.guid] then taken = taken + 1 end
      end
    end
    for _, guid in ipairs(loss.tough) do   -- a unit that sustained damage and was then destroyed
      if not there[guid] then taken = taken + 1 end
    end
    all = all and (taken >= loss.hits or left == 0)
  end
  local twice = all and turns.fight.taken
  turns.fight.taken = all
  return twice
end

function clearFightWaits()
  local names = {}
  for name in pairs(waits) do
    if string.find(name, "^fight ") then table.insert(names, name) end
  end
  for _, name in ipairs(names) do clearWait(name) end
end

-- Called every 2 seconds while there is a fight. Returns true if it asked bot.py something.
function driveFight(state)
  local fight = turns.fight
  if fight.losses then
    if not checkLosses(fight.losses) then return false end
    fight.losses, fight.taken = nil, nil
    clearFightWaits()
  end
  if fight.ask or os.time() < (fight.waitUntil or 0) then return false end
  fight.waitUntil, fight.played = nil, nil
  if fight.rolls then
    if not readRolls(fight.rolls) then return false end
    fight.results = {}
    for i, roll in ipairs(fight.rolls) do fight.results[i] = roll.result end
    fight.rolls = nil
  end
  if fight.tries >= 3 then
    setWait("stuck", "host", "The fight in tile " .. fight.tile .. " is stuck. Type !fight to try "
            .. "again, or finish it yourselves and type !endfight.")
    return false
  end
  fight.tries = fight.tries + 1
  state.fight = { tile = fight.tile, attacker = fight.attacker, data = fight.data,
                  results = fight.results, leaving = fight.leaving, reply = fight.reply, units = unitsAt(fight.tile) }
  ask(state, "fight")
  return true
end

-- The next step of a fight, from bot.py.
function playFight(answer)
  if not turns or not turns.fight then return end
  local fight, state = turns.fight, readTable()
  fight.data, fight.tries, fight.results, fight.leaving, fight.reply = answer.data, 0, nil, nil, nil
  fight.fleets = answer.fleets
  for _, line in ipairs(answer.lines) do
    say(line.text, line.color)
    if line.event then remember((line.color and line.color .. " " or "") .. line.text) end
  end
  for _, step in ipairs(answer.steps) do
    carryOut(step.bot, { steps = { step }, todo = {} }, state and state.seats or {})
  end
  if answer.over then
    endFight()
  elseif #answer.losses > 0 then
    startLosses(answer.losses)
  elseif answer.pause then
    fight.waitUntil, fight.played = os.time() + 12, answer.pause
    say("It takes effect in 12 seconds. If you play Sabotage on it, type !sabotage.")
  elseif answer.ask then
    fight.ask = answer.ask
    setWait("fight " .. answer.ask.to, answer.ask.to, answer.ask.text)
    say(answer.ask.to .. ": " .. answer.ask.text)
  elseif #answer.rolls > 0 then
    startRolls(answer.rolls)
  end
end

function endFight()
  turns.fight = nil
  clearFightWaits()
  clearWait("stuck")
  goOn()
end

-- !hits, !roll, !ok and !retreat, for the people in a fight.
function fightReply(command, rest, color)
  local fight = turns and turns.fight
  if not fight then say("There is no fight now.") return end
  local open = nil
  for _, roll in ipairs(fight.rolls or {}) do
    if not roll.result and not roll.bot and (not open or roll.color == color) then open = roll end
  end
  if command == "ok" then
    fight.ask, fight.losses, fight.taken = nil, nil, nil
    if not fight.rolls then clearFightWaits() end
  elseif command == "retreat" then
    if isBot(color) or not has(fight.fleets or {}, color) then
      say(color .. " can't retreat now. That is possible during a space combat.")
      return
    end
    fight.leaving = color
    say(color .. " retreats after this round.")
  elseif not open then
    say("I don't wait for anyone's dice now.")
  elseif command == "roll" then
    if not fillRoller(open, true) then say("I can't use the MultiRoller. Type !hits and a number.") end
  else
    local hits = tonumber(rest)
    if not hits then say("Type how many hits you made, for example !hits 2.") return end
    open.result = { hits = hits }
    clearWait("fight " .. open.color)
  end
end

function STEPS.fight(bot, step)
  return startFight(tostring(step.tile), step.data) or cannot("I don't see that system")
end

-- Puts a piece back into the reinforcements of its owner.
function returnPiece(o, owner)
  local name, bag = o.getName(), nil
  for _, b in ipairs(getObjects()) do
    if b.type == "Bag" and (b.getName() == name or not bag and b.getName() == owner .. " Flagship") then
      bag = b
    end
  end
  if string.find(name, " Token$") then
    noteMove(o, { again = name .. "s Bag", name = name })
    o.destruct()
  elseif bag then
    noteMove(o, { name = name })
    bag.putObject(o)
  else
    return false
  end
  return true
end

-- Units that a fight destroyed go back, and damaged ones are turned over.
function STEPS.losses(bot, step)
  local tile, system, hex, here = lookInto(step.tile)
  if not hex then return cannot("I don't see tile " .. step.tile .. " on the map") end
  local gone, stuck = {}, {}
  for guid, count in pairs(step.gone) do
    local o = getObjectFromGUID(guid)
    if o and count >= (string.find(o.getName(), "^x3 ") and 3 or 1) then gone[guid] = true end
  end
  if not step.captured then flagEmptyPlanets(bot, tile, system, here, gone) end
  for guid, count in pairs(step.gone) do
    local o = getObjectFromGUID(guid)
    if o and not gone[guid] then   -- a token for 3 of which 1 or 2 are left
      local small, p = nil, o.getPosition()
      local name = string.gsub(o.getName(), "^x3 ", "x1 ")
      local plastic = bot .. " " .. string.gsub(string.gsub(name, "^x1 ", ""), " Token$", "")
      for _, b in ipairs(getObjects()) do
        if b.type == "Bag" and b.getName() == plastic and b.getQuantity() >= 3 - count
            or not small and b.type == "Infinite" and b.getName() == name .. "s Bag" then
          small = b
        end
      end
      for i = 1, small and 3 - count or 0 do
        local token = small.takeObject({ smooth = false, rotation = { 0, 0, 0 },
          position = { p.x + (i - 1.5) * 0.4, p.y + 1, p.z } })
        if token and turns then
          turns.owners = turns.owners or {}
          turns.owners[token.getGUID()] = bot
        end
        if token then noteMove(token, small.type == "Bag" and { into = small.getGUID(),
                               name = plastic } or { new = true }) end
      end
      if not small then table.insert(stuck, 3 - count .. " " .. plastic .. " go back to tile " .. step.tile) end
    end
    if o and not returnPiece(o, bot) then
      table.insert(stuck, o.getName() .. " goes from tile " .. step.tile .. " to the reinforcements")
    end
  end
  for _, guid in ipairs(step.hurt) do
    local o = getObjectFromGUID(guid)
    if o then
      noteMove(o)
      o.flip()
    end
  end
  if #stuck == 0 then return true end
  return "Please finish the losses of " .. bot .. ": " .. table.concat(stuck, ", ") .. ". I couldn't, "
      .. "because I don't find the bags for these pieces."
end

-- Turns damaged units over again.
function STEPS.repair(bot, step)
  for _, guid in ipairs(step.guids) do
    local o = getObjectFromGUID(guid)
    if o then
      noteMove(o)
      o.flip()
    end
  end
  return true
end

-- Lands ground forces from space on a planet.
function STEPS.land(bot, step)
  local tile, system, hex, here = lookInto(step.tile)
  local target, taken = nil, {}
  for _, planet in ipairs(hex and system.planets or {}) do
    if planet.name == step.planet then target = planet end
  end
  if not target then return cannot(hex and "I don't find " .. step.planet .. " in tile " .. step.tile
      or "I don't see tile " .. step.tile .. " on the map") end
  for _, o in ipairs(here) do
    local p = o.getPosition()
    table.insert(taken, { x = p.x, z = p.z })
  end
  for _, guid in ipairs(step.guids) do
    local o, p = getObjectFromGUID(guid), planetSpot(tile, system, target, taken)
    if not o then return cannot("some of these units aren't on the table any more") end
    noteMove(o)
    o.setPositionSmooth({ p.x, p.y + 1.5, p.z }, false, false)
    expect(o, { bot = bot, tile = step.tile, hex = hex, planet = step.planet, name = o.getName() })
  end
  return true
end

-- Ships that retreat, with all that they carry. A command token goes with them.
function STEPS.withdraw(bot, step)
  local tile, system, hex, here = lookInto(step.to)
  local faction, taken = askMod("TI4_FACTION_HELPER", "fromColor", bot), {}
  if not hex or not faction then return cannot("I don't see tile " .. step.to .. " on the map") end
  local name, there = faction.tokenName .. " Command Token", false
  local spot = tile.positionToWorld({ x = 1.8, y = 0, z = 0 })
  table.insert(taken, { x = spot.x, z = spot.z })
  for _, o in ipairs(here) do
    local p = o.getPosition()
    table.insert(taken, { x = p.x, z = p.z })
    there = there or o.getName() == name
  end
  for _, guid in ipairs(step.guids) do
    local o, p = getObjectFromGUID(guid), spaceSpot(tile, system, taken)
    if not o then return cannot("some of these ships aren't on the table any more") end
    noteMove(o)
    o.setPositionSmooth({ p.x, p.y + 1.5, p.z }, false, false)
    expect(o, { bot = bot, tile = step.to, hex = hex, name = o.getName() })
  end
  if there or STEPS.command(bot, { tile = step.to }) then return true end
  return "Put a command token of " .. bot .. " from its command sheet in tile " .. step.to
      .. ". The ships have moved, but " .. (reason or "the token didn't") .. "."
end

-- Takes the owner tokens of others off a planet that has been taken.
function STEPS.unflag(bot, step)
  local tile, system, hex, here = lookInto(step.tile)
  local faction = askMod("TI4_FACTION_HELPER", "fromColor", bot)
  if not hex or not faction then return cannot("I don't see tile " .. step.tile .. " on the map") end
  for _, o in ipairs(here) do
    local name = o.getName()
    if string.find(name, " Owner Token$") and name ~= faction.tokenName .. " Owner Token"
        and planetAt(tile, system, o.getPosition()) == step.planet then
      for _, bag in ipairs(getObjects()) do
        if bag.getName() == name .. "s Bag" then
          noteMove(o, bag.type == "Infinite" and { again = name .. "s Bag", name = name } or { name = name })
          bag.putObject(o)
          break
        end
      end
    end
  end
  return true
end

-- Destroys units of any player: step.units = { Cruiser = 1 }, of step.color. Tokens go first,
-- because the plastic units show whose they are.
function STEPS.strike(bot, step)
  local missing, units = {}, unitsAt(step.tile)
  table.sort(units, function(a, b)
    if a.token ~= b.token then return a.token end
    if a.damaged ~= b.damaged then return a.damaged end
    return a.guid < b.guid
  end)
  local gone = {}
  for kind, count in pairs(step.units) do
    for _, unit in ipairs(units) do
      local there = not step.planet or unit.planet == step.planet
      if count > 0 and unit.type == kind and unit.color == step.color and there then
        gone[unit.guid] = math.min(count, unit.count)
        count = count - gone[unit.guid]
      end
    end
    if count > 0 then table.insert(missing, count .. " " .. kind) end
  end
  local done = STEPS.losses(step.color, { tile = step.tile, gone = gone, hurt = {} })
  if done ~= true or #missing == 0 then return done end
  return "Remove the rest of these units of " .. step.color .. " from " .. (step.planet or "tile " .. step.tile) .. ": "
      .. table.concat(missing, ", ") .. ". I couldn't, because I don't see enough of them there."
end

-- Rolls for the infantry on a planet, and destroys 1 for each 6 or more.
function STEPS.plague(bot, step)
  local values, hits = {}, 0
  for i = 1, step.count do
    values[i] = math.random(1, 10)
    if values[i] >= 6 then hits = hits + 1 end
  end
  say("Dice for the infantry on " .. step.planet .. ": " .. table.concat(values, ", ") .. ".")
  if hits == 0 then return true end
  return STEPS.strike(bot, { color = step.color, tile = step.tile, planet = step.planet,
                             units = { Infantry = hits } })
      or "Remove " .. hits .. " infantry of " .. step.color .. " from " .. step.planet .. "." .. (reason and " I couldn't, because " .. reason .. "." or "")
end

-- Turns a card over by its guid.
function STEPS.turn(bot, step)
  local card = getObjectFromGUID(step.guid)
  if not card then return cannot("I don't find the card any more") end
  if (card.is_face_down == true) ~= step.down then
    noteMove(card)
    card.flip()
  end
  return true
end

-- Takes the bot's command token out of a system.
function STEPS.uncommand(bot, step)
  local tile, system, hex, here = lookInto(step.tile)
  local faction = askMod("TI4_FACTION_HELPER", "fromColor", bot)
  if not hex or not faction then return cannot("I don't see tile " .. step.tile .. " on the map") end
  local name = faction.tokenName .. " Command Token"
  for _, o in ipairs(here) do
    if o.getName() == name then
      for _, bag in ipairs(getObjects()) do
        if bag.getName() == name .. "s Bag" then
          noteMove(o, { name = name })
          bag.putObject(o)
          return true
        end
      end
    end
  end
  return cannot("I don't see its command token there, or not the bag for it")
end

-- Puts a command token of a player from its reinforcements in a system.
function STEPS.command(bot, step)
  local tile = findSystem(step.tile)
  local faction = tile and askMod("TI4_FACTION_HELPER", "fromColor", step.of or bot)
  if not faction then return cannot("I don't see tile " .. step.tile .. " on the map") end
  local name, spot = faction.tokenName .. " Command Token", tile.positionToWorld({ x = 1.8, y = 0, z = 0 })
  for _, bag in ipairs(getObjects()) do
    if bag.getName() == name .. "s Bag" and bag.getQuantity() ~= 0 then
      local token = bag.takeObject({ smooth = false, position = { spot.x, spot.y + 2, spot.z },
                                     rotation = { 0, 0, 0 } })
      if token then noteMove(token, { into = bag.getGUID(), name = name }) return true end
    end
  end
  return cannot("no command token of " .. (step.of or bot) .. " is left in the bag")
end

-- ---- Trades. Nothing moves before both players have agreed (see deals.py).

function pairOf(a, b)
  return a < b and a .. "+" .. b or b .. "+" .. a
end

-- The trades of this turn or this agenda: at most one between two players.
function tradeBook()
  local book = turns or agenda
  book.traded = book.traded or {}
  return book.traded
end

-- The same offer isn't made again in this round.
function noDeal()
  if turns and deal.words then
    turns.refused = turns.refused or {}
    table.insert(turns.refused, pairOf(deal.from, deal.to) .. ": " .. deal.words)
  end
end

function endDeal(why)
  if deal and why then say(why) end
  deal = nil
  clearWait("deal")
  if turns then turns.tries = 0 end
end

-- !trade red 2 tg for trade agreement
function tradeCommand(rest, color)
  local name, text = string.match(rest, "^(%a+)%s+(.+)$")
  if not name then
    say("Type it like this: !trade red 2 tg for 2 comm. The first part is what you give.")
    return
  end
  local to = seatNamed(name)
  if not to then return end
  if not isBot(to) then say("Trade with other people yourselves, as in any game.") return end
  if turns and turns.fight then
    say("Please finish the fight first.")
  elseif clashFor(color) and to == turns.clash.from then
    answerClash({ offer = text }, color)
  elseif deal then
    say("There is another offer that waits for an answer.")
  else   -- bot.py checks who may trade what now
    deal = { from = color, to = to, text = text, tries = 0, done = tradeBook()[pairOf(color, to)] }
  end
end

-- Returns true while a trade keeps the turn waiting.
function driveDeal(state)
  if not deal then return false end
  if deal.deadline then
    if os.time() < deal.deadline then return true end
    remember(deal.to .. " didn't answer the trade offer of " .. deal.from .. ".")
    noDeal()
    endDeal(deal.to .. " didn't answer, so there is no deal.")
    return true
  end
  if deal.tries >= 2 then
    endDeal("I couldn't work out this trade, so it is off.")
    return true
  end
  deal.tries = deal.tries + 1
  ask(state, "deal")
  return true
end

-- !yes and !no, from the player who got an offer.
function dealReply(yes, color)
  if not deal or not deal.deadline then say("There is no offer to answer.") return end
  if not mayAnswer(color) then say("The offer is for " .. deal.to .. ".") return end
  clearWait("deal")
  deal.deadline = nil
  if yes then
    deal.agreed, deal.tries = true, 0
  else
    remember(deal.to .. " refused the offer of " .. deal.from .. ": " .. (deal.words or "") .. ".")
    noDeal()
    endDeal(deal.to .. " refuses the deal.")
  end
end

function mayAnswer(color, to)
  local host, _ = receiver("host")
  to = to or deal.to
  return color == to or color == host and not has(getSeatedPlayers(), to)
end

-- The card in a player's hand with this name, compared by letters and digits only.
function noteOf(color, key)
  for _, card in pairs(handGuids(color)) do
    local name = string.gsub(string.lower(card.getName()), "[^%w]", "")
    if string.sub(name, 1, #key) == key then return card end
  end
  return nil
end

-- A bot offers a trade on its turn, before its action.
function offerTrade(answer)
  local bot = answer.bot
  if not turns or turns.current ~= bot or turns.confirm or deal then return end
  minds[bot].memory = answer.memory or minds[bot].memory
  local remark = answer.message ~= "" and " " .. answer.message or ""
  say("offers " .. answer.offer.to .. " a deal: " .. answer.offer.words .. "." .. remark, bot)
  remember(bot .. " offered " .. answer.offer.to .. " a deal: " .. answer.offer.words .. ".")
  if remark ~= "" then remember(bot .. " said:" .. remark) end
  turns.offered = turns.offered or {}
  table.insert(turns.offered, answer.offer.to)
  deal = { from = bot, to = answer.offer.to, data = answer.offer.data, words = answer.offer.words, tries = 0 }
end

-- What bot.py says about the trade: a problem, a question to a person, a no, or the steps.
function playDeal(answer)
  if not deal then return end
  if answer.problem then endDeal(answer.problem) return end
  deal.data, deal.words = answer.data, answer.words
  if answer.memory and minds[deal.to] then minds[deal.to].memory = answer.memory end
  if answer.ask then
    deal.deadline = os.time() + 90
    say(deal.to .. ": " .. answer.ask)
    setWait("deal", deal.to, answer.ask)
    return
  end
  local remark = answer.message and answer.message ~= "" and " " .. answer.message or ""
  if answer.refused then
    say("refuses the deal." .. remark, deal.to)
    remember(deal.to .. " refused the offer of " .. deal.from .. ": " .. answer.words .. ".")
    if remark ~= "" then remember(deal.to .. " said:" .. remark) end
    noDeal()
    endDeal()
    return
  end
  for _, step in ipairs(answer.steps) do
    if step["do"] == "handover" and not noteOf(step.from, step.key) then
      endDeal("No trade, because " .. step.from .. " doesn't have " .. step.name .. " in hand.")
      return
    end
  end
  if isBot(deal.to) then say("accepts the deal." .. remark, deal.to) end
  if remark ~= "" then remember(deal.to .. " said:" .. remark) end
  local kind = answer.goods and "Trade: " or "Deal: "
  say(kind .. answer.words .. ".")
  remember(kind .. answer.words .. ".")
  if answer.goods then tradeBook()[pairOf(deal.from, deal.to)] = true end
  local state = readTable()
  for _, step in ipairs(answer.steps) do
    carryOut(step.bot, { steps = { step }, todo = {} }, state and state.seats or {})
  end
  endDeal()
end

-- A bot's offer that came with its words, or after a move.
function proposeDeal(from, to, offer)
  if deal or turns and turns.fight then return end
  say("offers " .. to .. " a deal: " .. offer.words .. ".", from)
  remember(from .. " offered " .. to .. " a deal: " .. offer.words .. ".")
  deal = { from = from, to = to, data = offer.data, words = offer.words, tries = 0,
           done = tradeBook()[pairOf(from, to)] }
end

-- ---- Promises (see promises.py). Everyone can see them, and everyone can break them.

function activePacts()
  local list = {}
  for _, pact in ipairs(pacts) do
    if pact.status == "active" then table.insert(list, pact) end
  end
  return list
end

-- True in the agenda phase, once the strategy cards are back. The round is over for promises then.
function betweenRounds()
  return phaseOpen and (agendaDue or agenda.guid ~= nil)
end

function pactLine(pact)
  local later = pact.left and (pact.left > 1 or betweenRounds())
  local time = pact.left and ", until the end of " .. (later and "next" or "this") .. " round" or ""
  return pact.by .. " promised " .. pact.to .. " " .. pact.words .. (pact.status == "active" and time or "")
end

function pactWithId(id)
  for _, pact in ipairs(pacts) do
    if pact.id == id then return pact end
  end
  return nil
end

function STEPS.promise(bot, step)
  local new = step.promise
  for _, pact in ipairs(activePacts()) do   -- the same promise again only makes it last longer
    if pact.by == bot and pact.to == step.to and pact.kind == new.kind and pact.tile == new.tile
        and pact.color == new.color and pact.outcome == new.outcome and pact.next == new.next then
      pact.left = pact.left and math.max(pact.left, new.left or 1)
      return true
    end
  end
  local last = pacts[#pacts]
  table.insert(pacts, { id = (last and last.id or 0) + 1, by = bot, to = step.to, kind = new.kind,
                        tile = new.tile, color = new.color, outcome = new.outcome, left = new.left,
                        next = new.next,
                        words = step.words, status = "active" })
  -- Forget the oldest ones that are over, but none that was broken.
  for i = 1, #pacts - 60 do
    for k, pact in ipairs(pacts) do
      if pact.status == "kept" or pact.status == "void" then table.remove(pacts, k) break end
    end
  end
  showWaits()
  return true
end

-- A promise is over. If it was broken, the other one is free of what it was given for.
function settlePact(pact, status)
  if not pact or pact.status ~= "active" then return end
  pact.status = status
  if status ~= "broken" then showWaits() return end
  say(pact.by .. " broke a promise. " .. pactLine(pact) .. ".")
  remember(pact.by .. " broke a promise: " .. pactLine(pact) .. ".")
  local free = false
  for _, other in ipairs(activePacts()) do
    if other.by == pact.to and other.to == pact.by then other.status, free = "void", true end
  end
  if free then
    say("So the promises of " .. pact.to .. " to " .. pact.by .. " are off.")
    remember("The promises of " .. pact.to .. " to " .. pact.by .. " are off.")
  end
  showWaits()
end

-- The strategy cards are back on the mat, so a round is over.
function endRoundOfPacts()
  for _, pact in ipairs(activePacts()) do
    if pact.left then
      pact.left = pact.left - 1
      if pact.left <= 0 then settlePact(pact, "kept") end
    end
  end
  showWaits()
end

-- Promises about a vote end with that agenda, or with the agenda phase.
function endVotePacts(all)
  for _, pact in ipairs(activePacts()) do
    if pact.kind == "vote" and (all or not pact.next) then settlePact(pact, "void") end
  end
end

function showPacts()
  local none = true
  for _, status in ipairs({ "active", "broken" }) do
    for _, pact in ipairs(pacts) do
      if pact.status == status then
        none = false
        say((status == "broken" and "BROKEN: " or "") .. pactLine(pact) .. ".")
      end
    end
  end
  if none then say("Nobody has made a promise that is still open, and nobody has broken one.") end
end

-- ---- Talks about a move (see talks.py), at most one in each turn.

function countUnits(number, color)
  local count = 0
  for _, unit in ipairs(unitsAt(number)) do
    if unit.color == color then count = count + unit.count end
  end
  return count
end

function noteHeard(by, other, tile)
  turns.heard = turns.heard or {}
  table.insert(turns.heard, by .. "+" .. other .. ":" .. tile)
end

-- A player's ships went into a system: promises may be broken, and a bot may be upset.
function enterSystem(by, tile, attacked, upset)
  for _, pact in ipairs(activePacts()) do
    if pact.by == by and (pact.kind == "stay" and tostring(pact.tile) == tostring(tile)
        or (pact.kind == "peace" or pact.kind == "against") and has(attacked or {}, pact.to)) then
      settlePact(pact, "broken")
      if isBot(pact.to) then
        upset = { bot = pact.to, by = by, tile = tile, broken = true,
                  does = "break the promise that " .. pactLine({ by = by, to = pact.to, words = pact.words }) }
      end
    end
  end
  if upset then
    upset.tries = 0
    turns.upset = upset
  end
end

-- A bot has chosen a move that hurts someone. It waits, and the other one can answer.
function startClash(answer)
  local bot, c = answer.bot, answer.clash
  if not turns or turns.current ~= bot or turns.confirm then return end
  minds[bot].memory = answer.memory or minds[bot].memory
  answer.clash, answer.memory = nil, nil
  noteHeard(bot, c.with, c.tile)
  turns.clashed = c.with
  turns.clash = { from = bot, with = c.with, tile = c.tile, kind = c.kind, does = c.does,
                  action = c.action, held = answer, tries = 0 }
  say("is about to " .. c.does .. ".", bot)
  remember(bot .. " was about to " .. c.does .. ".")
  if not isBot(c.with) then
    turns.clash.deadline = os.time() + 60
    setWait("clash", c.with, bot .. " is about to " .. c.does .. ". Accept it, refuse, or make an "
            .. "offer, within a minute. You can also answer in the chat.", nil, 35)
  end
end

-- Does a bot's announced move wait for this person's answer?
function clashFor(color)
  local c = turns and turns.clash
  return c ~= nil and c.deadline ~= nil and not c.reply and mayAnswer(color, c.with)
end

function answerClash(reply, color)
  local c = turns.clash
  c.reply, c.tries = reply, 0
  clearWait("clash")
  offers[color] = nil
  if reply.offer then
    say("offers " .. c.from .. " a deal: " .. reply.offer .. ".", c.with)
  elseif not string.find(history[#history] or "", reply.text, 1, true) then
    remember(c.with .. " said: " .. reply.text)
  end
end

function acceptClash(color)
  if paused then sayPaused() return end   -- the bot would move at once
  offers[color] = nil
  say(turns.clash.with .. " accepts it.")
  remember(turns.clash.with .. " let it happen.")
  goAhead()
end

-- The bot makes the move that it had chosen.
function goAhead(message)
  local held = turns.clash.held
  turns.clash = nil
  clearWait("clash")
  if message and message ~= "" then held.message = message end
  playTurn(held)
end

-- Returns true while the talk keeps the turn waiting.
function driveClash(state)
  local c = turns.clash
  if c.deadline and not c.reply then
    if os.time() < c.deadline then return true end
    for color, offer in pairs(offers) do
      if offer.clash then offers[color] = nil end
    end
    say(c.with .. " didn't answer.")
    goAhead()
    return true
  end
  if c.tries >= 2 then goAhead() return true end
  c.tries = c.tries + 1
  if c.reply then ask(state, "resolve", c.from) else ask(state, "clash", c.with) end
  return true
end

-- What a bot answers to the move of another bot.
function playReply(answer)
  local c = turns and turns.clash
  if not c or c.with ~= answer.bot or c.reply then return end
  minds[c.with].memory = answer.memory or minds[c.with].memory
  if answer.message ~= "" then
    say(answer.message, c.with)
    remember(c.with .. " said: " .. answer.message)
  end
  if answer.offer then
    say("offers " .. c.from .. " a deal: " .. answer.offer.words .. ".", c.with)
    remember(c.with .. " offered " .. c.from .. " a deal: " .. answer.offer.words .. ".")
    c.reply, c.tries = { data = answer.offer.data, text = answer.message }, 0
  elseif answer.objects then
    c.reply, c.tries = { text = answer.message }, 0
  else
    goAhead()
  end
end

-- The bot has heard the other one: it goes ahead, takes the deal, or gives up the move.
function playResolve(answer)
  local c = turns and turns.clash
  if not c or not c.reply then return end
  if answer.problem then
    say(answer.problem)
    if c.deadline then
      c.reply, c.tries, c.deadline = nil, 0, os.time() + 60
      setWait("clash", c.with, c.from .. " is about to " .. c.does .. ". That offer didn't work: "
              .. answer.problem .. " You can make another one, accept it, or refuse.", nil, 35)
    else
      goAhead()
    end
    return
  end
  local bot = c.from
  minds[bot].memory = answer.memory or minds[bot].memory
  if answer.go then goAhead(answer.message) return end
  turns.clash = nil
  turns.avoid, turns.tries = c.tile, 0
  if answer.deal then
    deal = { from = c.with, to = bot, tries = 0 }
    playDeal(answer.deal)
  else
    say("gives up that move." .. (answer.message ~= "" and " " .. answer.message or ""), bot)
    remember(bot .. " gave up the move.")
    if answer.message ~= "" then remember(bot .. " said: " .. answer.message) end
  end
end

-- A person has activated a system. bot.py finds out whom that hurts, and one bot may speak up.
function driveApproach(state)
  local a = turns.approach
  if a.tries >= 2 then
    a.answered = true
    goOn()
    return false
  end
  a.tries = a.tries + 1
  a.late = turns.ending ~= nil or (turns.fought or {})[a.tile] == true
      or a.had == 0 and countUnits(a.tile, turns.current) > 0
  ask(state, "approach")
  return true
end

function playApproach(answer)
  local a = turns and turns.approach
  if not a or a.answered or a.tile ~= answer.tile then return end
  local color, bot = turns.current, answer.bot
  a.answered, a.attacked, a.upset = true, answer.attacked, answer.upset
  if answer.warning then
    say(answer.warning)
    alert({ to = color, text = answer.warning }, "")
  end
  if answer.talked then
    turns.clashed = bot
    noteHeard(color, bot, a.tile)
    minds[bot].memory = answer.memory or minds[bot].memory
    if answer.message ~= "" then
      say(color .. ": " .. answer.message, bot)
      remember(bot .. " said: " .. answer.message)
      lastSpeaker = bot
      if not answer.offer then alert({ to = color, text = bot .. ": " .. answer.message }, "") end
    end
    if answer.offer and not turns.ending then proposeDeal(bot, color, answer.offer) end
  end
  goOn()
end

-- Did the person's ships go into the system that they activated?
function judgeApproach()
  local a = turns.approach
  if not a or not a.answered or a.judged then return end
  a.judged = true
  if a.had == 0 and ((turns.fought or {})[a.tile] or countUnits(a.tile, turns.current) > 0) then
    enterSystem(turns.current, a.tile, a.attacked, a.upset)
  end
end

-- The turn is over, but first a bot that it has hurt may complain or ask for something.
function driveLeaving(state)
  local upset = turns.upset
  if upset and upset.tries < 2 and isBot(upset.bot) then
    upset.tries = upset.tries + 1
    ask(state, "react", upset.bot)
    return true
  end
  turns.upset = nil
  nextTurn(turns.leaving == "pass")
  return true
end

function playReact(answer)
  if not turns or not turns.upset or turns.upset.bot ~= answer.bot then return end
  local bot, by = answer.bot, turns.upset.by
  turns.upset = nil
  minds[bot].memory = answer.memory or minds[bot].memory
  if answer.message ~= "" then
    say(by .. ": " .. answer.message, bot)
    remember(bot .. " said: " .. answer.message)
    lastSpeaker = bot
  end
  if answer.offer then proposeDeal(bot, by, answer.offer) end
end

-- Gives a promissory note to "of", or to the player whose step it is.
function STEPS.handover(bot, step, seats)
  local card = step.guid and getObjectFromGUID(step.guid) or step.key and noteOf(step.from, step.key)
  if not card then return cannot("I don't find the card") end
  return STEPS.put(step.of or bot, { guid = card.getGUID(), to = step.to }, seats)
end

function STEPS.announce(bot, step)
  say(step.text)
  remember(step.text)
  return true
end

-- The mod leaves each player's general promissory notes as a deck in the player's area. The
-- bots take theirs into the hand.
function takeNotes()
  local bots = activeBots()
  for _, o in ipairs(getObjects()) do
    local bot = o.type == "Deck" and string.match(o.getName(), "^Notes %((%a+)%)$")
    local hand = bot and has(bots, bot) and handSpot(bot)
    if hand then
      for _ = 1, o.getQuantity() do
        local card = nil
        pcall(function()
          card = o.takeObject({ smooth = false, position = { hand.x, hand.y, hand.z },
                                rotation = { 0, hand.z > 0 and 0 or 180, 180 } })
        end)
        -- The last card is no deck any more. It is loose, and the bot tidies it up.
        if not card or o.remainder then break end
      end
    end
  end
end

-- ---- The agenda phase. bot.py leads each vote step by step (see agenda.py).

function findMat(name)
  return named(name)[1]
end

-- The agenda that lies face up on the mod's Agenda Phase Mat, or nil.
function openAgenda()
  local mat = findMat("Agenda Phase Mat")
  if not mat then return nil end
  local m = mat.getPosition()
  for _, o in ipairs(ofKind("cards")) do
    if not o.is_face_down and not o.held_by_color then
      local p = o.getPosition()
      if math.abs(p.x - m.x) < 4 and math.abs(p.z - m.z) < 4
          and askMod("TI4_DECK_HELPER", "isAgendaCard", o.getName()) then return o end
    end
  end
  return nil
end

-- True once the Custodians Token has left Mecatol Rex, so that rounds have an agenda phase.
function custodiansGone()
  local token = findMat("Custodians")
  if not token then return true end
  for _, one in ipairs(mapTiles()) do
    for _, planet in ipairs(one.system.planets or {}) do
      if planet.name == "Mecatol Rex" then
        local a, b = one.o.getPosition(), token.getPosition()
        return (a.x - b.x) ^ 2 + (a.z - b.z) ^ 2 > 9
      end
    end
  end
  return false
end

-- The bots reveal the next agenda after a pause, unless someone needs longer.
function agendaSoon(seconds)
  if not auto or not phases then agendaWaits() return end
  agenda.nextAt, agenda.nextHeld = os.time() + seconds, nil
  setWait("agenda", "host", "I reveal the " .. (agenda.number == 0 and "first" or "second") .. " agenda in "
          .. seconds .. " seconds. Type !hold if you need longer.", nil, 9999, true)
  say(waits.agenda.text)
end

function agendaWaits()
  if not agenda.nextHeld then agenda.nextAt = nil end
  setWait("agenda", "host", "When everyone is ready, type !agenda to reveal the "
          .. (agenda.number == 0 and "next agenda, or !agenda off to finish the agenda phase yourselves."
              or "second agenda."))
end

-- How long people get before an agenda. Bots need none.
function pauseForPeople(short, long)
  return #peopleOf(players) > 0 and long or short
end

function startAgenda(card)
  agenda.nextAt, agenda.nextHeld = nil, nil
  agenda.guid, agenda.name = card.getGUID(), card.getName()
  agenda.tries, agenda.ask, agenda.reply = 0, nil, nil
  if agenda.number == 0 and not agenda.replaced then agenda.data = nil end
  agenda.played, agenda.outcomes, agenda.replaced = nil, nil, nil
  -- What was on top of the deck lies open now, and what was below it is the next one.
  for _, mind in pairs(minds) do mind.peek, mind.below = mind.below, nil end
  agenda.startAt, agenda.held, agenda.traded = nil, nil, {}
  clearWait("turn")
  clearWait("agenda")
  clearWait("stuck")
end

-- !agenda reveals the next agenda, or goes on with the one on the mat.
function agendaCommand(rest)
  if string.lower(rest) == "off" then
    agenda, agendaDue = { number = 0 }, false
    cancelRequest()
    clearWait("agenda")
    say("I don't lead the agenda phase now. Type !pick when the strategy phase starts.")
    return
  end
  if turns then say("The agenda phase comes after the action phase and the status phase.") return end
  if #activeBots() == 0 then say("Type !bots first, so that I know which seats are bots.") return end
  if agenda.guid and getObjectFromGUID(agenda.guid) then
    agenda.tries, agenda.held = 0, nil
    agenda.startAt = agenda.startAt and os.time()
    clearWait("agenda")
    if agenda.ask then setWait("agenda", agenda.ask.to, agenda.ask.text) end
    say("The agenda goes on.")
    return
  end
  if agenda.number >= 2 then agenda.number = 0 end
  local card = openAgenda()
  if card and card.getGUID() == agenda.last then card = nil end   -- it is still on its way
  if not card then
    local mat = findMat("Agenda Phase Mat")
    local deck = getObjectFromGUID(askMod("TI4_DECK_HELPER", "getDeckWithReshuffle", "Agenda") or "")
    if not mat or not deck or deck.type ~= "Deck" then
      say("I can't find the agenda deck. Please put the top agenda face up on the Agenda Phase Mat.")
      return
    end
    local p = mat.getPosition()
    card = deck.takeObject({ smooth = false, top = true, position = { p.x, p.y + 2, p.z },
                             rotation = { 0, mat.getRotation().y, 0 } })
  end
  agendaDue = true
  startAgenda(card)
end

-- Called every 2 seconds outside the action phase. Returns true if it asked bot.py something.
function driveAgenda(state)
  if not agenda.guid and agenda.nextAt and auto and not agenda.nextHeld and os.time() >= agenda.nextAt then
    if not agendaDue then agenda.nextAt = nil return false end
    agenda.nextAt = nil
    clearWait("agenda")
    agendaCommand("")
    return false
  end
  if not agenda.guid then
    local card = auto and #activeBots() > 0 and openAgenda()
    if not card or card.getGUID() == agenda.last then agenda.seen = nil return false end
    -- Someone else revealed it. Look twice, because it may only pass by.
    if agenda.seen ~= card.getGUID() then agenda.seen = card.getGUID() return false end
    if agenda.number >= 2 then agenda.number = 0 end
    agendaDue = true
    startAgenda(card)
  end
  if agenda.ask or agenda.held or agenda.startAt and os.time() < agenda.startAt then return false end
  if agenda.tries >= 3 then
    setWait("agenda", "host", "The vote is stuck. Type !agenda to try again, or !agenda off to "
            .. "finish the agenda phase yourselves.")
    return false
  end
  agenda.tries = agenda.tries + 1
  agenda.played = nil
  state.agenda = { guid = agenda.guid, name = agenda.name, number = agenda.number + 1,
                   data = agenda.data, reply = agenda.reply }
  ask(state, "agenda")
  return true
end

-- The next step of an agenda, from bot.py.
function playAgenda(answer)
  if not agenda.guid then return end
  local state = readTable()
  agenda.data, agenda.tries, agenda.reply = answer.data, 0, nil
  agenda.outcomes = answer.outcomes
  for _, line in ipairs(answer.lines) do
    say(line.text, line.color)
    if line.event then remember((line.color and line.color .. " " or "") .. line.text) end
  end
  for _, pact in ipairs(answer.pacts or {}) do settlePact(pactWithId(pact.id), pact.status) end
  for _, mind in ipairs(answer.minds) do
    if minds[mind.bot] then minds[mind.bot].memory = mind.memory end
  end
  for _, step in ipairs(answer.steps) do
    carryOut(step.bot, { steps = { step }, todo = {} }, state and state.seats or {})
  end
  if answer.over then
    endAgenda(answer.over)
  elseif answer.ask then
    agenda.ask = answer.ask
    say(answer.ask.to .. ": " .. answer.ask.text)
    setWait("agenda", answer.ask.to, answer.ask.text)
  elseif answer.first then
    agenda.startAt = os.time() + 15
    say("Now is the time for action cards, riders and deals. The bots go on in 15 seconds. "
        .. "Type !hold if you need longer.")
  elseif answer.pause then
    agenda.startAt, agenda.played = os.time() + 12, answer.pause
    say("It takes effect in 12 seconds. If you play Sabotage on it, type !sabotage.")
  elseif answer.propose then
    proposeDeal(answer.propose.from, answer.propose.to, answer.propose)
  end
end

-- over = "again" or "veto" means that the agenda was discarded without a vote, so it doesn't
-- count. After a Veto the next one is revealed at once.
function endAgenda(over)
  local again = over == "again" or over == "veto"
  agenda.replaced, agenda.startAt, agenda.held = again or nil, nil, nil
  agenda.last, agenda.guid, agenda.ask, agenda.reply = agenda.guid, nil, nil, nil
  clearWait("agenda")
  if not again then
    agenda.number = agenda.number + 1
    endVotePacts(agenda.number >= 2)
  end
  if agenda.number < 2 then
    if over == "veto" then
      agenda.nextAt = os.time() + 4
    else
      agendaSoon(pauseForPeople(8, 20))
    end
  else
    agendaDue = false
    handled = ""   -- so that the bots look at the strategy cards again
    say("The agenda phase is over, and the next round begins. The speaker picks a strategy card first.")
  end
end

-- What only a person can do.
function STEPS.person() return false end

-- bot.py uses this when it doesn't see how many commodities a player can hold.
function STEPS.ask() return cannot("I don't see how many commodities that is") end

-- A bot looks at the top agenda. The card falls back on the deck by itself, face down.
function STEPS.peek(bot)
  local deck = getObjectFromGUID(askMod("TI4_DECK_HELPER", "getDeckWithReshuffle", "Agenda") or "")
  if not deck then return cannot("I don't find the agenda deck") end
  local card = deck
  if deck.type == "Deck" then
    local p = deck.getPosition()
    card = deck.takeObject({ smooth = false, top = true, position = { p.x, p.y + 3, p.z },
                             rotation = deck.getRotation() })
  end
  if not card then return cannot("the agenda deck gave me no card") end
  getMind(bot).peek, getMind(bot).below = card.getName(), nil
  return true
end

-- Politics: a bot takes the top 2 agendas off the deck, face down, and then decides about them.
function STEPS.agendas(bot)
  local deck = getObjectFromGUID(askMod("TI4_DECK_HELPER", "getDeckWithReshuffle", "Agenda") or "")
  if not deck or deck.type ~= "Deck" then return cannot("I don't find the agenda deck") end
  local p, held = deck.getPosition(), {}
  for i = 1, 2 do
    local card = deck.takeObject({ smooth = false, top = true, position = { p.x + 3 * i, p.y + 4, p.z },
                                   rotation = deck.getRotation() })
    if not card then break end
    card.setLock(true)
    table.insert(held, { guid = card.getGUID(), name = card.getName() })
  end
  if #held == 0 then return cannot("the agenda deck gave me no card") end
  work.settle = work.settle or {}
  table.insert(work.settle, { bot = bot, kind = "Agendas", cards = held, place = { x = p.x, y = p.y, z = p.z } })
  return true
end

-- Puts them back: step.top and step.bottom are lists of guids, the highest card first.
function STEPS.stack(bot, step)
  local deck = getObjectFromGUID(askMod("TI4_DECK_HELPER", "getDeck", "Agenda") or "")
  local place, order, missing = step.place, {}, false
  for _, guid in ipairs(step.bottom) do table.insert(order, { guid = guid }) end
  for i = #step.top, 1, -1 do table.insert(order, { guid = step.top[i], top = true }) end
  local names = {}
  for _, one in ipairs(order) do
    local card = getObjectFromGUID(one.guid)
    if card then names[one.guid] = card.getName() else missing = true end
  end
  for i, one in ipairs(order) do
    -- One after the other, so that they land in this order. The mod does it in the same way:
    -- a card at the height of the deck goes below it, and one from above goes on top.
    Wait.time(function()
      local card = getObjectFromGUID(one.guid)
      if not card then return end
      if deck then card.setRotation(deck.getRotation()) end
      card.setLock(false)
      card.setPositionSmooth({ place.x, place.y + (one.top and 3 or 0), place.z }, false, false)
    end, 0.2 + 2 * (i - 1))
  end
  later(2 * #order + 1)
  for _, mind in pairs(minds) do mind.peek, mind.below = nil, nil end   -- the others know less now
  getMind(bot).peek, getMind(bot).below = names[step.top[1] or ""], names[step.top[2] or ""]
  return not missing or cannot("one of the cards is gone")
end

-- !vote, !abstain, !hold and !sabotage.
function voteReply(command, rest, color)
  local fight = turns and turns.fight
  if command == "sabotage" and fight and fight.played then
    fight.reply, fight.waitUntil, fight.played = "sabotage", nil, nil
    say(color .. " plays Sabotage. Please discard the card yourself.")
    remember(color .. " played Sabotage.")
    return
  end
  if command == "hold" and not agenda.guid and not turns then
    if upkeep and not upkeep.over and upkeep.step ~= "ending" then upkeepHold() return end
    if agenda.nextAt then
      agenda.nextHeld = true
      agendaWaits()
      return
    end
  end
  if not agenda.guid then say(command == "sabotage" and "There is no card of a bot that you can still "
      .. "cancel." or "There is no vote now.") return end
  if command == "sabotage" then
    if not agenda.played then
      say("There is no card of a bot that you can still cancel.")
      return
    end
    agenda.reply, agenda.held, agenda.startAt, agenda.played = { text = "sabotage" }, nil, nil, nil
    say(color .. " plays Sabotage. Please discard the card yourself.")
    remember(color .. " played Sabotage.")
    return
  end
  if command == "hold" then
    agenda.held = true
    say("The vote waits. Type !agenda to go on.")
    return
  end
  if not agenda.ask then say("I don't wait for a vote now.") return end
  local host, _ = receiver("host")
  local to = agenda.ask.to
  if color ~= to and (color ~= host or has(getSeatedPlayers(), to)) then
    say("I wait for " .. to .. ".")
    return
  end
  agenda.reply = { text = command == "abstain" and "abstain" or rest }
  agenda.ask = nil
  clearWait("agenda")
end

-- Puts a law on the first free place of the mod's mat for laws.
function STEPS.law(bot, step)
  local mat, card = findMat("Agendas/Laws Mat"), getObjectFromGUID(step.guid)
  if not mat or not card then return cannot("I don't find the laws mat or the card") end
  for _, point in ipairs(mat.getSnapPoints() or {}) do
    local p, free = mat.positionToWorld(point.position), true
    for _, o in ipairs(getObjects()) do
      local q = o.getPosition()
      if (o.type == "Card" or o.type == "Deck") and (p.x - q.x) ^ 2 + (p.z - q.z) ^ 2 < 2 then free = false end
    end
    if free then
      card.setLock(false)
      card.setPositionSmooth({ p.x, p.y + 1, p.z }, false, false)
      return true
    end
  end
  return cannot("the laws mat has no free place")
end

-- Readies everyone's planets, as the button on the mod's mat does.
function STEPS.readyall()
  local mat = findMat("Agenda Phase Mat")
  if not mat then return cannot("I don't find the Agenda Phase Mat") end
  mat.call("resetPlanets")
  return true
end

-- Only the person whose turn it is may end it, or the host.
function mayAct(color)
  if not turns then
    say("I'm not leading an action phase now. Type !turns to start one.")
    return false
  end
  local host, _ = receiver("host")
  if color == host or color == turns.current or not has(getSeatedPlayers(), turns.current) then
    return true
  end
  say("It's " .. turns.current .. "'s turn, so only they or the host can do that.")
  return false
end

-- Whether a person moved ships into a system where space cannons of bots could reach them. bot.py
-- knows their range, and does nothing if there are none.
function cannonsWait()
  local tile, ships, cannons = turns.activated, false, false
  if turns.fight or not tile or (turns.fought or {})[tile] or #activeBots() == 0 then return false end
  for _, unit in ipairs(listUnits()) do
    cannons = cannons or unit.color ~= turns.current and isBot(unit.color)
        and has({ "PDS", "Flagship", "Space Dock" }, unit.unitType)
  end
  for _, unit in ipairs(cannons and unitsAt(tile) or {}) do
    ships = ships or unit.color == turns.current and not has({ "Infantry", "Mech", "PDS", "Space Dock" }, unit.type)
  end
  return ships
end

-- Before a person's turn ends, the bots may still have to decide about their card.
function endPersonsTurn(how)
  if turns.helped then   -- the notice has asked for the requests first
    turns.helped, turns.helpEnding = nil, nil
    closeRequests()
  end
  local card = playedCard((readTable()))
  if card and not turns.follow then startFollow(card) end
  local approach = turns.approach
  if approach and not approach.answered then
    if not offline and turns.ending ~= how then
      turns.ending = how
      say("The bots look at your move first.")
      return
    end
    approach.answered = true
  end
  judgeApproach()
  local number = not turns.fight and #activeBots() > 0 and contested(nil)
  if number and not (turns.fought or {})[number] then
    say("Units of " .. turns.current .. " and a bot are together in tile " .. number .. ", so they fight now.")
    startFight(number)
  elseif cannonsWait() then
    startFight(turns.activated, JSON.encode({ stage = "cannon", round = 1, only = true }))
  end
  if turns.follow or isWorking() then
    turns.ending = how
    say(turns.fight and "The turn ends after the fight."
        or turns.follow and "The bots decide about the secondary ability first."
        or "The bots finish what they are doing first.")
  else
    nextTurn(how == "pass")
  end
end

function done(color)
  if not turns and upkeepDone(color) then return end
  if not turns and agenda.nextAt then agenda.nextAt, agenda.nextHeld = os.time(), nil return end
  if not mayAct(color) then return end
  if turns.forBot and turns.follow then
    say("The bots still decide about the secondary ability. Please wait a moment.")
    return
  end
  if turns.forBot and isWorking() then
    say("I still check if all pieces have arrived. Please wait a moment.")
    return
  end
  if turns.forBot and not turns.confirm then
    say(turns.current .. " hasn't taken its turn yet. Type !turn to let it go on, or !skip.")
    return
  end
  if turns.forBot and turns.helped then closeRequests() end
  if turns.forBot then endBotsTurn() else endPersonsTurn("done") end
end

function personPasses(state)
  if not turns.warned then
    for _, c in ipairs(state and state.cards or {}) do
      if c.where == turns.current and not c.used then
        turns.warned = true
        showPassed(turns.current, false)
        say(turns.current .. " can't pass before using " .. c.name .. ". If you have used it, "
            .. "turn the card face down. To pass anyway, type !pass again.")
        return
      end
    end
  end
  if turns.ending == "pass" then return end   -- waits for the bots
  say(turns.current .. " passes.")
  endPersonsTurn("pass")
end

function passTurn(color)
  if not mayAct(color) then return end
  if turns.forBot then say("It's a bot's turn. Type !skip to skip it.") return end
  personPasses((readTable()))
end

function skipTurn(color)
  if not mayAct(color) then return end
  cancelRequest()
  say(turns.current .. "'s turn is skipped.")
  nextTurn(false)
end

-- Goes back to the start of this bot's turn if it has played, or else to the turn before.
function undoTurn()
  local back = turns
  if not (turns and turns.played) then back = table.remove(undoList) end
  if not back then say("There is no turn to go back to.") return end
  cancelRequest()
  local number = turns and turns.number or back.number
  local still = {}   -- the requests from before that turn
  for _, one in ipairs(requests) do
    if one.turn and one.turn < back.number then table.insert(still, one) end
  end
  requests = still
  for guid, number in pairs(ownCopy(leadersDone)) do
    if number >= back.number then leadersDone[guid] = nil end
  end
  local card = back.played and getObjectFromGUID(back.played)
  if card and card.is_face_down then card.flip() end
  -- First what the bots did after the action phase, if they have scored already.
  local left = scoring and putBack(scoring.moves) or {}
  dropScoring()
  upkeep = nil
  scoredNow = {}
  turns = back
  pacts = back.pacts and ownCopy(back.pacts) or pacts
  tokensDue = false
  for _, text in ipairs(putBack(back.moves)) do table.insert(left, text) end
  for i, text in ipairs(left) do say("Please put back (" .. i .. "): " .. text) end
  if back.played and turns.followed then turns.followed[back.played] = nil end
  turns.number = number
  for _, color in ipairs(turns.order) do
    showPassed(color, turns.passed[color] == true)
  end
  giveTurn(turns.current, true)
  if turns.forBot then
    turns.paused = true
    setWait("stuck", "host", "It's " .. turns.current .. "'s turn again. I put back the pieces "
            .. "and cards that I moved. Put back what you moved, then type !turn to let it play, or !skip.",
            table.concat(left, " ") .. " Then type !turn to let " .. turns.current .. " play, or !skip.")
  end
end

function showTurn(rest)
  if not turns then say("I'm not leading an action phase now. Type !turns to start one.") return end
  if rest ~= "" then
    local color = seatNamed(rest)
    if not color then return end
    if not has(turns.order, color) then say(color .. " has no strategy card, so no turn.") return end
    cancelRequest()
    saveTurn()
    turns.passed[color] = nil
    showPassed(color, false)
    giveTurn(color)
    return
  end
  local list = {}
  for _, color in ipairs(turns.order) do
    table.insert(list, color .. (turns.passed[color] and " (passed)" or ""))
  end
  say("It's " .. turns.current .. "'s turn. Order: " .. table.concat(list, ", ") .. ".")
  if turns.paused then
    turns.paused = nil
    turns.tries = 0
    clearWait("stuck")
  end
end

function pick()
  if isBusy() then say("I am still thinking.") return end
  if agendaDue and not agenda.guid then   -- a person says that the strategy phase has begun
    agendaDue, agenda.nextAt = false, nil
    clearWait("agenda")
  end
  local state, problem = readTable()
  if not state then say(problem) return end
  rememberChanges(state)
  if startSetup(state, "pick") then
    say("First I check that everyone has their objectives.")
    return
  end
  ask(state, "chat")
end

-- Something that only shows what the bots know, or changes one card: !table, !conditions, !unlock.
function askAbout(trigger, color, leader)
  if isBusy() then say("I am still thinking.") return end
  local state, problem = readTable()
  if not state then say(problem) return end
  state.unlock = leader
  ask(state, trigger, color)
end

function showTable()
  askAbout("table")
end

-- ---- the objectives, before the first strategy cards are picked

-- The places for the cards on the mat for the public objectives I, as in the mod.
PUBLIC_SPOTS = { first = 3.62, step = -2.81, count = 5, z = 0.27 }

-- The deck that each card in a list belongs to: { guid = deck name }. The names are remembered,
-- because asking the mod about every card on the table again and again would slow the game down.
deckNames = {}
function decksOf(cards)
  local block, found = findMat("TI4_DECK_HELPER"), {}
  for _, card in ipairs(cards) do
    local name = card.getName()
    if deckNames[name] == nil and block then
      local ok, deck = pcall(function() return block.call("getDeckName", name) end)
      if ok then deckNames[name] = deck or false end
    end
    found[card.getGUID()] = deckNames[name] or nil
  end
  return found
end

-- What there is of the objectives. For people this only counts the secret ones: their names
-- never leave this function.
function readObjectives(state)
  local found = { open = {}, down = {}, secrets = {}, lying = {}, moving = false,
                  opens = { 0, 0 } }   -- how many are open of stage I and II
  found.downs = { found.down, {} }
  local inHand, positions, secret, cards = {}, {}, {}, {}
  for _, o in ipairs(ofKind("cards")) do
    if o.getName() ~= "" then table.insert(cards, o) end
  end
  local decks = decksOf(cards)
  for _, color in ipairs(state.players) do
    found.secrets[color], found.lying[color] = 0, {}
    for guid in pairs(handGuids(color)) do
      inHand[guid] = true
      if decks[guid] == "Secret Objectives" then
        found.secrets[color] = found.secrets[color] + 1
      end
    end
  end
  local mats = { findMat("Public Objectives I Mat"), findMat("Public Objectives II Mat") }
  local function onMat(card)
    for _, mat in pairs(mats) do
      local p = mat.positionToLocal(card.getPosition())
      -- The deck lies at the right end.
      if math.abs(p.z) < 2.5 and p.x > -9.2 and p.x < 5.2 then return mat, p.x end
    end
  end
  for _, o in ipairs(cards) do
    if not inHand[o.getGUID()] then
      local deck = decks[o.getGUID()]
      local mat, x = onMat(o)
      if deck == "Secret Objectives" then
        if o.held_by_color then found.moving = true end
        positions[o.getGUID()], secret[o.getGUID()] = o.getPosition(), o
      elseif mat or deck == "Public Objectives I" or deck == "Public Objectives II" then
        if o.held_by_color then found.moving = true end
        local stage = (mat and mat == mats[2] or not mat and deck == "Public Objectives II") and 2 or 1
        if not o.is_face_down then
          table.insert(found.open, o.getName())
          found.opens[stage] = found.opens[stage] + 1
        elseif mat then
          table.insert(found.downs[stage], { card = o, x = x })
        end
      end
    end
  end
  for _, down in ipairs(found.downs) do
    table.sort(down, function(a, b) return a.x > b.x end)   -- the first one is next to the deck
  end
  for guid, color in pairs(next(positions) and areasOf(positions, state.seats) or {}) do
    if found.secrets[color] then
      found.secrets[color] = found.secrets[color] + 1
      table.insert(found.lying[color], secret[guid])
    end
  end
  return found
end

-- The decks that players draw from without choosing. Planet cards, technologies and the cards
-- of the factions are looked up by name, so their order doesn't matter. The last ones belong
-- to Twilight's Fall.
SHUFFLED_DECKS = { "Actions", "Agenda", "Secret Objectives", "Public Objectives I",
  "Public Objectives II", "Cultural Exploration", "Industrial Exploration",
  "Hazardous Exploration", "Frontier Exploration", "Relics",
  "TF Actions", "Edicts", "Genome", "Unit Upgrades", "Paradigm", "Abilities" }

-- Shuffles the decks once in a game, before the first cards are drawn. The mod does it only
-- when its empty table is loaded, so a game that starts from a save with factions on the table
-- would always bring the same cards.
function shuffleDecks()
  if shuffled then return end
  shuffled = true
  local done, count = {}, 0
  for _, name in ipairs(SHUFFLED_DECKS) do
    local decks = named(name)
    local guid = askMod("TI4_DECK_HELPER", "getDeck", name)
    local place = guid and getObjectFromGUID(guid)   -- a deck can have lost its name
    if place then table.insert(decks, place) end
    for _, deck in ipairs(decks) do
      if deck.type == "Deck" and not done[deck.getGUID()] then
        done[deck.getGUID()] = true
        if pcall(function() deck.shuffle() end) then count = count + 1 end
      end
    end
  end
  if count > 0 then
    say("I have shuffled all " .. count .. " decks for the new game, before anyone draws.")
  end
end

-- Starts the check if the first strategy phase of the game isn't over yet. Later in the game
-- nothing has to be checked: with 3 public objectives, a round has been played.
function startSetup(state, why)
  if setup then
    if why == "pick" then setup.why = why end
    return true
  end
  if setupDone or turns or scoring or tokensDue or agendaDue or agenda.guid or #activeBots() == 0 then
    return false
  end
  local held = 0
  for _, c in ipairs(state.cards) do
    if c.where ~= "mat" then held = held + 1 end
  end
  local limit = (#state.players == 3 or #state.players == 4) and 2 or 1
  if held >= limit * #state.players then return false end
  if #readObjectives(state).open > 2 then
    setupDone = true
    return false
  end
  setup = { why = why, tries = {} }
  if not shuffled then
    shuffleDecks()
    setup.waitUntil = os.time() + 3   -- no card is drawn while the decks still move
  end
  return true
end

-- One more try to fix something, but not more than two.
function trySetup(name)
  setup.tries[name] = (setup.tries[name] or 0) + 1
  return setup.tries[name] <= 2
end

-- Called every 2 seconds while the check runs. The bots wait with their strategy cards.
function driveSetup(state)
  if isWorking() or os.time() < (setup.waitUntil or 0) then return end
  local held = 0
  for _, c in ipairs(state.cards) do
    if c.where ~= "mat" then held = held + 1 end
  end
  if held == 0 then   -- the bots have seen the start of this strategy phase
    phaseOpen = true
    for _, bot in ipairs(botSeats) do getMind(bot).sawStart, getMind(bot).asked = true, false end
  end
  local found = readObjectives(state)
  if found.moving then return end

  local drawing, choosing, stuck, busy = {}, {}, {}, false
  for _, color in ipairs(state.players) do
    local count, lying = found.secrets[color], found.lying[color]
    if count == 0 then
      -- People also get theirs, but nobody chooses for them: the bots only limit their own hands.
      local step = { deck = "Secret Objectives", count = 2, keep = isBot(color) and 1 or 99,
                     text = "Put 2 secret objectives in " .. color .. "'s hand." }
      local ok, done = false, false
      if trySetup("draw " .. color) then
        ok, done = pcall(function() return STEPS.draw(color, step) end)
      end
      if ok and done then
        table.insert(drawing, color)
      else
        table.insert(stuck, color .. " needs 2 secret objectives, and keeps 1 of them.")
      end
    elseif isBot(color) and #lying > 0 and trySetup("pick up " .. color) then
      for _, card in ipairs(lying) do
        STEPS.put(color, { guid = card.getGUID(), to = "hand" }, state.seats)
      end
      busy = true
    elseif count > 1 and not isBot(color) then
      table.insert(choosing, color)
    elseif count > 1 and trySetup("choose " .. color) then
      work.settle = work.settle or {}
      table.insert(work.settle, { bot = color, kind = "Secret Objectives", keep = 1 })
      busy = true
    elseif count > 1 then
      table.insert(stuck, color .. " has " .. count .. " secret objectives. Please put all but 1 "
                   .. "back in the deck without looking.")
    end
  end
  if #drawing > 0 then
    say("Before the strategy phase, these players draw 2 secret objectives and keep 1: "
        .. table.concat(drawing, ", ") .. ".")
  end
  if #drawing > 0 or busy then return end

  -- The public objectives come after everyone has chosen, as in the rules.
  if #stuck == 0 and #choosing == 0 and #found.open < 2 then
    if trySetup("reveal") and revealPublic(2 - #found.open, found) then
      setup.waitUntil = os.time() + 4
      return
    end
    table.insert(stuck, "I can't reveal the public objectives. Please lay 2 stage I objectives "
                 .. "face up on their mat.")
  end
  if #stuck > 0 then
    setWait("setup", "host", table.concat(stuck, " ") .. " The strategy phase waits for that. "
            .. "Type !setup to let me try again, or !setup off to start without it.")
  elseif #choosing > 0 then
    setWait("setup", #choosing == 1 and choosing[1] or "host",
            (#choosing == 1 and "Keep" or table.concat(choosing, ", ") .. ": keep")
            .. " 1 of your secret objectives, and drop the other from your hand on the secret "
            .. "objective deck. The strategy phase waits for that. Type !setup off to start without it.")
  else
    say("Everyone has 1 secret objective. The public objectives are "
        .. table.concat(found.open, " and ") .. ".")
    remember("The first public objectives are " .. table.concat(found.open, " and ") .. ".")
    endSetup(held)
  end
end

-- Turns the next public objectives on the mat face up, or takes them from the deck if none
-- were laid out.
function revealPublic(count, found, stage)
  local name = stage == 2 and "Public Objectives II" or "Public Objectives I"
  local mat = findMat(name .. " Mat")
  if not mat then return false end
  local turn, done = mat.getRotation().y, 0
  for _, spot in ipairs(found.downs[stage or 1]) do
    if done < count then
      local p = spot.card.getPosition()
      spot.card.setLock(false)
      spot.card.setPosition({ p.x, p.y + 1.5, p.z })
      spot.card.setRotation({ 0, turn, 0 })
      done = done + 1
    end
  end
  for i = 0, PUBLIC_SPOTS.count - 1 do
    local place = mat.positionToWorld({ x = PUBLIC_SPOTS.first + PUBLIC_SPOTS.step * i, y = 1,
                                        z = PUBLIC_SPOTS.z })
    local free = done < count
    for _, o in ipairs(free and getObjects() or {}) do
      if o.type == "Card" or o.type == "Deck" then
        local p = o.getPosition()
        if math.abs(p.x - place.x) < 1.2 and math.abs(p.z - place.z) < 1.2 then free = false end
      end
    end
    local deck = free and getObjectFromGUID(askMod("TI4_DECK_HELPER", "getDeck", name) or "")
    if deck and deck.type == "Deck" then
      deck.takeObject({ smooth = false, top = true, rotation = { 0, turn, 0 },
                        position = { place.x, place.y + 1, place.z } })
      done = done + 1
    end
  end
  return done == count
end

-- Goes on with what the check held up.
function endSetup(held)
  local why = setup.why
  setup, setupDone = nil, true
  clearWait("setup")
  if why == "pick" then
    pick()
  elseif why == "change" or held > 0 then
    handled = ""   -- makes watch() look at the table again
  else
    say("The strategy phase can start. If a bot is the speaker, type !pick.")
  end
end

function setupCommand(rest)
  local state, problem = readTable()
  if not state then say(problem) return end
  if rest == "off" then
    if not setup then say("I'm not checking the objectives now.") return end
    say("The strategy phase starts without the objectives check.")
    local held = 0
    for _, c in ipairs(state.cards) do
      if c.where ~= "mat" then held = held + 1 end
    end
    endSetup(held)
    return
  end
  if setup then
    setup.tries = {}
    clearWait("setup")
  else
    setupDone = false
    if not startSetup(state, "seats") then
      say(#activeBots() == 0 and "Type !bots first, so that I know which seats are bots."
          or "I only check the objectives before and during the first strategy phase.")
      return
    end
  end
  say("I check that everyone has 1 secret objective and that 2 public objectives lie open.")
end

-- Runs every 2 seconds inside the game and only compares the table with what it
-- was before. bot.py hears about it when something changed and has settled.
-- Is there nothing to look at? Then watch() waits until something moves, someone tells the bots
-- something, or LOOK_AFTER seconds are over. While a bot has something to do or a time runs out,
-- it looks every time.
function nothingNew()
  local now = os.time()
  if now - touched <= LOOK_AFTER or now - looked >= LOOK_AFTER then return false end
  if #jobs > 0 or chatSince or pending or handled == "" or deal
      or question and now > question.deadline then return false end
  if work.checkAt or #(work.settle or {}) > 0 then return false end
  if setup and not waits.setup then return false end
  if agenda.guid and not agenda.ask and not agenda.held or agenda.seen and not agenda.guid then return false end
  if upkeep and not upkeep.held and not upkeep.over and not (upkeep.step == "score" and upkeep.waiting[1])
      or agenda.nextAt and not agenda.nextHeld then return false end
  if not turns then return true end
  if turns.fight then
    -- Bots wait here for a person's answer or losses. Dice are read every time.
    return turns.fight.ask ~= nil or turns.fight.losses ~= nil and not turns.fight.taken
  end
  if turns.follow or turns.leaving or turns.clash or turns.flipped then return false end
  if turns.approach and not turns.approach.answered then return false end
  return not turns.forBot or turns.confirm ~= nil or turns.paused ~= nil or not auto
end

function watch()
  if paused then
    showWaits()
    refresh()
    return
  end
  checkWaits()
  noticeRequests()
  refresh()
  ping()
  noticeThinking()
  if isBusy() or offline then return end
  if nothingNew() then return end
  looked = os.time()
  local bots = activeBots()
  local state, _, _, inHand = readTable()
  if not state then pending = nil return end

  if #jobs > 0 then
    local job = table.remove(jobs, 1)
    if has(bots, job.bot) then ask(state, job.trigger, job.bot) end
    return
  end
  if question and not has(bots, question.from) then question = nil end
  -- Wait for a pause in the chat, so that several lines take one check.
  if chatSince and os.time() - chatSince >= 5 then
    ask(state, "overheard")
    return
  end
  if question and os.time() > question.deadline then
    if question.onTurn then
      remember(question.to .. " did not answer.")
      ask(state, "timeout", question.from)
      return
    end
    question = nil
  end
  if inHand then pending = nil return end
  if turns then   -- the first strategy phase is over
    setup, setupDone = nil, true
    clearWait("setup")
  end
  if driveTurns(state) then return end
  if setup then driveSetup(state) return end

  local now = signature(state)
  if now == handled then pending = nil return end
  if now ~= pending then pending = now return end
  pending = nil
  botChat = 0
  rememberChanges(state)

  local held, count = 0, {}
  for _, c in ipairs(state.cards) do
    if c.where ~= "mat" then held = held + 1 end
    count[c.where] = (count[c.where] or 0) + 1
  end
  local limit = (#state.players == 3 or #state.players == 4) and 2 or 1
  -- Strategy cards that stay at a seat for the next round don't start its strategy phase.
  if held == 0 then cardsBack.kept = nil end
  if upkeep and upkeep.kept then cardsBack.kept = held end
  local keeps = cardsBack.kept or 0
  local allBack = held == 0 or upkeep ~= nil and upkeep.kept == true
  if allBack then
    if cardsBack.played then cardsBack = { count = cardsBack.count + 1, played = false, kept = cardsBack.kept } end
    if turns then   -- the cards went back before everyone had passed
      turns = nil
      tokensDue = true
      clearWait("turn")
      clearWait("stuck")
    end
    if tokensDue and not agenda.guid and agenda.number == 0 and custodiansGone() then
      agendaDue = true
      if auto and phases then
        if #peopleOf(players) > 0 then
          say("Please divide your command tokens over your pools before the agendas.")
        end
        agendaSoon(pauseForPeople(8, 30))
      else
        setWait("agenda", "host", "The agenda phase comes next. Type !agenda to reveal the first "
                .. "agenda, or !agenda off to play it without me.")
      end
    end
    upkeep = nil
    -- The mod returns the strategy cards last, so the new command tokens are there.
    if tokensDue and auto then redistributeAll() end
    lastNotice = nil
    if not phaseOpen then endRoundOfPacts() end
    phaseOpen = true
  end
  for _, bot in ipairs(botSeats) do
    if allBack then
      minds[bot].sawStart = true
      minds[bot].asked = false
    end
    if (count[bot] or 0) >= limit then minds[bot].sawStart = false end
  end

  if held > keeps and agendaDue and not agenda.guid then   -- someone goes on without the agendas
    agendaDue, agenda.nextAt = false, nil
    clearWait("agenda")
  end

  -- The table as it is when the script starts is not a change.
  if handled == nil or not auto or #bots == 0 then
    if handled ~= nil then
      clearWait("turn")
      clearWait("stuck")
    end
    handled = now
  elseif turns or agendaDue or upkeep and upkeep.step ~= "turns" then
    handled = now
  elseif phaseOpen and held >= limit * #state.players then
    handled = now
    clearWait("stuck")
    if phases then
      upkeep = { step = "turns", at = os.time() + pauseForPeople(4, 10) }
      setWait("turn", "host", "Everyone has a strategy card, so I place the trade goods and the action "
              .. "phase begins. Type !hold if you need longer.", nil, 9999, true)
      say(waits.turn.text)
    else
      setWait("turn", "host", START_BUTTON)
    end
  elseif startSetup(state, "change") then
    handled = now
  else
    ask(state, "change")
  end
  if held >= limit * #state.players then phaseOpen = false end
end

-- Asks bot.py which faction sits where, and then puts bots in the free seats.
function findSeats()
  if isBusy() then say("I am still thinking.") return end
  local seats, names = {}, {}
  for _, o in ipairs(getObjects()) do
    local color = string.match(o.getName(), "^Directionaliser %((%a+)%)$")
    if color then
      local p = o.getPosition()
      seats[color] = { x = p.x, z = p.z }
      names[color] = {}
    end
  end
  local positions, pieces = {}, {}
  for _, o in ipairs(getObjects()) do
    -- Cards are left out: they may be in someone's hand, or come from another player.
    if o.getName() ~= "" and o.type ~= "Card" and o.type ~= "Deck" then
      positions[o.getGUID()] = o.getPosition()
      pieces[o.getGUID()] = o.getName()
    end
  end
  for guid, color in pairs(areasOf(positions, seats)) do
    if names[color] then table.insert(names[color], pieces[guid]) end
  end
  -- The mod knows the factions by their sheets. That beats judging by the pieces.
  askMod("TI4_FACTION_HELPER", "updateFactions")
  for color, faction in pairs(askMod("TI4_FACTION_HELPER", "allFactions") or {}) do
    if names[color] and faction.name then names[color] = { faction.name .. " sheet" } end
  end
  for color, text in pairs(manual) do
    if names[color] then names[color] = { text .. " sheet" } end
  end
  busySince = os.time()
  request = request + 1
  local mine = request
  post({ trigger = "seats", names_by_seat = names }, function(r)
    if mine ~= request then return end
    busySince = nil
    if r.is_error then cantReach(r.error) return end
    backOnline()
    local answer = JSON.decode(r.text)
    if answer.message then say(answer.message) return end
    assignSeats(seats, answer.factions, answer.words)
  end)
end

function assignSeats(seats, found, foundWords)
  local people = {}
  for _, color in ipairs(getSeatedPlayers()) do people[color] = true end
  local order, anyFaction = {}, next(found) ~= nil
  for color in pairs(seats) do
    -- A seat without a faction is not in the game, unless someone sits there.
    if found[color] or people[color] or humanSeats[color] or not anyFaction then
      table.insert(order, color)
    end
  end
  -- Clockwise, starting at the speaker.
  local function angle(color) return math.atan2(seats[color].z, seats[color].x) end
  table.sort(order, function(a, b) return angle(a) > angle(b) end)
  local state = readTable()
  if state and has(order, state.speaker) then
    while order[1] ~= state.speaker do table.insert(order, table.remove(order, 1)) end
  end

  players, factions, words, botSeats = order, found, foundWords, {}
  for _, color in ipairs(order) do
    local free = not people[color] and not humanSeats[color]
    local chosen = not wanted.colors or has(wanted.colors, color)
    if free and chosen and #botSeats < (wanted.limit or 99) then
      table.insert(botSeats, color)
      getMind(color)
    end
  end
  handled = nil
  jobs = {}
  question = nil

  for _, color in ipairs(order) do
    say(color .. ": " .. (found[color] or "faction not recognised") .. ", "
        .. (has(botSeats, color) and "bot" or "person"))
  end
  for color in pairs(seats) do
    if not has(order, color) then
      say(color .. ": left out, because I see no faction there.")
    end
  end
  if not anyFaction then
    say("I recognised no factions. You can set them, for example: !faction red muaat")
  end
  if #botSeats > 0 then
    if not (anyFaction and state and startSetup(state, "seats")) then
      say("If it's a bot's turn to pick now, type !pick.")
    end
    if state and not has(order, state.speaker) then
      setWait("stuck", "host", "The bots can't tell who the speaker is. "
              .. "Put the Speaker Token in a player's area.")
    end
  end
end

-- Turns "red" into "Red" if there is such a seat.
function seatNamed(text)
  local color = string.upper(string.sub(text, 1, 1)) .. string.lower(string.sub(text, 2))
  for _, o in ipairs(getObjects()) do
    if o.getName() == "Directionaliser (" .. color .. ")" then return color end
  end
  say("There is no seat called " .. text .. ".")
  return nil
end

-- Reads "3" or "red yellow" after !bots and !newgame.
function chooseBots(text)
  local choice = {}
  for word in string.gmatch(text, "%w+") do
    if tonumber(word) then
      choice.limit = tonumber(word)
    else
      local color = seatNamed(word)
      if not color then return false end
      choice.colors = choice.colors or {}
      table.insert(choice.colors, color)
    end
  end
  wanted = choice
  humanSeats = {}
  return true
end

-- The bots' memories are stored in the save, so loading or rewinding a game also
-- takes them back to what they knew then.
-- Buttons, so that nobody has to type the commands. There are two kinds:
--   * a board of buttons on the block, for the commands that are useful at any time
--   * a small panel on the screen of the person the bots wait for. Its buttons come from the
--     commands in the text of the notice, so every new notice gets its buttons by itself.
-- A click does the same as typing the command.

-- The words on a button for each command in a notice.
LABELS = {
  ["done"] = "Done", ["pass"] = "Pass", ["turn"] = "Try again", ["skip"] = "Skip this turn",
  ["fight"] = "Go on with the fight", ["endfight"] = "Finish it without bots",
  ["roll"] = "Roll my dice", ["ok"] = "Done, go on", ["retreat"] = "Retreat",
  ["agenda"] = "Go on with the agenda", ["agenda off"] = "Without the bots",
  ["pick"] = "Try again", ["deal actions"] = "Bots draw action cards",
  ["deal secrets"] = "Bots draw secrets", ["setup"] = "Check again",
  ["setup off"] = "Start without it", ["yes"] = "Yes", ["no"] = "No",
  ["help"] = "Show it again", ["help done"] = "All of it is done",
  ["hold"] = "Wait, I need longer",
  ["resume"] = "Resume the bots", ["score"] = "Bots score", ["bots"] = "Look at the seats", ["abstain"] = "Abstain",
}

-- The colors of the buttons on the block, by what they do: { button, text }.
START = { { 0.35, 0.8, 0.4 }, { 0, 0, 0 } }       -- green: starts something, or lets the bots pick
INFO = { { 0.15, 0.4, 0.85 }, { 1, 1, 1 } }       -- blue: only shows something
CONTROL = { { 0.8, 0.15, 0.15 }, { 1, 1, 1 } }    -- red: interrupts the bots or the turns
OTHER = { { 1, 0.85, 0.25 }, { 0, 0, 0 } }        -- yellow: everything else
FRESH = { { 1, 1, 1 }, { 0, 0, 0 } }              -- white: a new game

-- The board on the block: { label, command, does it need a second click, tooltip, colors }.
-- Buttons of one color stand together, and each color starts a new row.
BOARD = {
  { "Bots on/off", "auto", false, "Do the bots react by themselves?", CONTROL },
  { "Skip turn", "skip", true, "Skips this turn, also a bot's", CONTROL },
  { "Undo turn", "undo", true, "Goes back to the turn before", CONTROL },
  { "Find seats", "bots", true, "Looks for free seats again, and puts bots there", START },
  { "Check objectives", "setup", false, "Before the first strategy cards: 1 secret objective for everyone, 2 public ones open", START },
  { "Bot picks now", "pick", false, "A bot takes its strategy card, if it's its turn", START },
  { "Start turns", "turns", true, "Starts the action phase", START },
  { "Bots score", "score", false, "The bots score their objectives, after the action phase", START },
  { "Deal actions", "deal actions", true, "Action cards for the bots, in the status phase", START },
  { "Agenda", "agenda", false, "Reveals the next agenda, or goes on with the vote", START },
  { "Whose turn?", "turn", false, "Shows whose turn it is, and lets a waiting bot go on", INFO },
  { "Table", "table", false, "What the bots know about the table", INFO },
  { "Conditions", "conditions", false, "Open objectives, locked leaders and laws, and who meets what", INFO },
  { "Help requests", "help", false, "What the bots need from people, and why. Lights up the pieces", INFO },
  { "Promises", "promises", false, "Who has promised what to whom, and who broke a promise", INFO },
  { "Cost", "cost", false, "About how much the LLM has cost", INFO },
  { "Trade", nil, false, "Make an offer to a bot", OTHER },
  { "Tidy up", "tidy", false, "The bots line up their cards and pick up those in the wrong place", OTHER },
  { "My panel", nil, false, "Shows the panel on your screen again", OTHER },
  { "Talks on/off", "talks", false, "Do bots negotiate before and after their moves? That makes turns longer", OTHER },
  { "Phases on/off", "phases", false, "Do the bots run the status phase, reveal the agendas and start the action phase?", OTHER },
  { "Notices on/off", "notify", false, "The notices for people", OTHER },
  { "New game", "newgame", true, "Empties the notebooks, and puts a bot in every free seat", FRESH },
}

PANEL_COLORS = { "White", "Blue", "Purple", "Yellow", "Red", "Green", "Orange", "Pink", "Black",
                 "Grey" }
PANEL_WIDTH, PANEL_ROWS, PANEL_BUTTONS = 400, 10, 18
NOTES = { "nothing", "Trade Agreement", "Ceasefire", "Political Secret", "Alliance",
          "Support for the Throne" }

boardOpen = true   -- does the block show all its buttons?
turned = false     -- has the block turned to the host once?
sure = nil         -- the button that waits for its second click: { index, untilTime }
panelReady = false
panelTries = 0
drawn = {}         -- what the panels show now: element id -> { attribute = value }
panels = {}        -- color -> { key, rows, since }
putAside = {}      -- color -> { key = true } for panels that this person has closed
numbers = {}       -- color -> what they set with + and -: { key, votes, hits, page }
offers = {}        -- color -> the trade they are putting together

function press(command, color)
  onChat("!" .. command, { color = color })
end

-- ---- what a person can click now

-- The buttons for the commands in a text, in the order of the text.
function commandsIn(text, as)
  local list, seen = {}, {}
  for first, second in string.gmatch(text, "!(%a+) ?(%a*)") do
    local command = LABELS[first .. " " .. second] and first .. " " .. second or first
    if LABELS[command] and not seen[command] then
      seen[command] = true
      table.insert(list, { LABELS[command], function() press(command, as) end })
    end
  end
  return list
end

-- Rows of buttons, "each" of them side by side.
function inRows(rows, buttons, each)
  for i = 1, #buttons, each do
    local row = {}
    for j = i, math.min(i + each - 1, #buttons) do table.insert(row, buttons[j]) end
    table.insert(rows, { buttons = row })
  end
end

-- A row with a number and buttons that change it.
function numberRow(label, holder, name, steps)
  local row = { label = label .. ": " .. (holder[name] or 0), buttons = {} }
  for _, step in ipairs(steps) do
    table.insert(row.buttons, { step > 0 and "+" .. step or tostring(step), function()
      holder[name] = math.max(0, math.min(99, (holder[name] or 0) + step))
    end })
  end
  return row
end

function voteRows(rows, mine, as)
  local ask = agenda.ask
  if not ask.tie then table.insert(rows, numberRow("Votes", mine, "votes", { -1, 1, 3 })) end
  local list, buttons = ask.outcomes or {}, {}
  local size = #list > 8 and 7 or 8
  mine.page = mine.page or 0
  if mine.page * size >= #list then mine.page = 0 end
  for i = mine.page * size + 1, math.min((mine.page + 1) * size, #list) do
    local outcome = list[i]
    table.insert(buttons, { outcome, function()
      if ask.tie then
        press("vote " .. outcome, as)
      elseif (mine.votes or 0) == 0 then
        say("First set how many votes you give, with + and -.")
      else
        press("vote " .. outcome .. " " .. mine.votes, as)
      end
    end })
  end
  if #list > size then
    table.insert(buttons, { "More ...", function() mine.page = mine.page + 1 end })
  end
  inRows(rows, buttons, 2)
end

function newOffer(color)
  local first = nil
  for _, bot in ipairs(activeBots()) do
    if turns and turns.current == bot then first = bot end
  end
  first = first or activeBots()[1]
  if not first then say("There is no bot to trade with. Type !bots first.") return end
  offers[color] = { to = first, give = { note = 1, pledge = 1 }, get = { note = 1, pledge = 1 } }
end

-- The promises that a person can choose with a button: { label, as it is typed }.
function pledgeList(color, to)
  local list = { { "nothing" }, { "peace this round", "peace" },
                 { "peace, next round too", "peace next round" }, { "the same vote", "vote with me" } }
  for _, other in ipairs(players) do
    if other ~= color and other ~= to then
      table.insert(list, { "together against " .. other, "against " .. other })
    end
  end
  if agenda.guid then
    if agenda.number == 0 then
      table.insert(list, 5, { "the same vote on the second agenda", "vote with me next agenda" })
    end
    for i, outcome in ipairs(agenda.outcomes or {}) do
      -- These words separate the parts of a deal.
      if i <= 8 and not string.find(outcome, " and ") and not string.find(outcome, " for ") then
        local simple = outcome == "For" or outcome == "Against"
        table.insert(list, 1 + i, { "a vote " .. (simple and "" or "for ") .. outcome, outcome == "Against" and "vote against"
                                    or outcome == "For" and "vote for" or "vote for " .. outcome })
      end
    end
  end
  return list
end

function offerText(side, pledges)
  local parts = {}
  if (side.tg or 0) > 0 then table.insert(parts, side.tg .. " tg") end
  if (side.comm or 0) > 0 then table.insert(parts, side.comm .. " comm") end
  if side.note > 1 then table.insert(parts, NOTES[side.note]) end
  local pledge = pledges[side.pledge or 1]
  if pledge and pledge[2] then table.insert(parts, pledge[2]) end
  return #parts > 0 and table.concat(parts, " + ") or "nothing"
end

function tradePanel(color)
  local offer, rows = offers[color], {}
  local clash = offer.clash and turns and turns.clash
  if offer.clash and not clash then offers[color] = nil return nil end
  local pledges = pledgeList(color, offer.to)
  local function nextBot()
    local bots = activeBots()
    for i, bot in ipairs(bots) do
      if bot == offer.to then offer.to = bots[i % #bots + 1] return end
    end
    offer.to = bots[1] or offer.to
  end
  if not clash then
    table.insert(rows, { label = "Deal with " .. offer.to, buttons = { { "Next bot", nextBot } } })
  end
  for _, part in ipairs(clash and { { "I give", offer.give } }
                        or { { "I give", offer.give }, { "I get", offer.get } }) do
    local side = part[2]
    table.insert(rows, numberRow(part[1] .. " trade goods", side, "tg", { -1, 1 }))
    table.insert(rows, numberRow(part[1] .. " commodities", side, "comm", { -1, 1 }))
    table.insert(rows, { label = part[1] .. ": " .. NOTES[side.note], buttons = {
      { "Next note", function() side.note = side.note % #NOTES + 1 end } } })
    if side.pledge > #pledges then side.pledge = 1 end
    table.insert(rows, { label = (part[2] == offer.give and "I promise: " or offer.to .. " promises: ")
        .. pledges[side.pledge][1], buttons = {
      { "Next promise", function() side.pledge = side.pledge % #pledges + 1 end } } })
  end
  table.insert(rows, { buttons = {
    { "Offer it", function()
      offers[color] = nil
      if agenda.startAt then agenda.startAt = math.min(agenda.startAt, os.time() + 10) end
      press("trade " .. offer.to .. " " .. offerText(offer.give, pledges) .. " for "
            .. (clash and "stay out of tile " .. clash.tile or offerText(offer.get, pledges)), color)
    end },
    { "Cancel", function() offers[color] = nil end },
  } })
  return { key = "trade", rows = rows,
           text = clash and offer.to .. " wants to " .. clash.does .. ". What do you give if "
                  .. offer.to .. " doesn't?"
                  or "Your offer. For a promise to stay out of a system, faction notes and fragments, "
                  .. "type it in the chat: !trade " .. string.lower(offer.to)
                  .. " 1 tg for stay out of bereg." }
end

-- The panel for one notice, or nil if it needs no click. "as" is whom it's for.
function waitPanel(name, wait, color)
  local as = has(getSeatedPlayers(), wait.to) and wait.to or color
  local rows, key = {}, name .. " " .. wait.text
  numbers[color] = numbers[color] or {}
  local mine = numbers[color][name]
  if not mine or mine.key ~= key then
    mine = { key = key }
    numbers[color][name] = mine
  end
  if name == "agenda" and agenda.ask then
    voteRows(rows, mine, as)
    local last = { { "Wait", function() press("hold", as) end } }
    if agenda.held then last = { { "Go on", function() press("agenda", as) end } } end
    if not agenda.ask.tie then
      table.insert(last, 1, { "Abstain", function() press("abstain", as) end })
    end
    inRows(rows, last, 2)
  elseif name == "clash" then
    inRows(rows, { { "Accept it", function() press("accept", as) end },
                   { "Refuse", function() press("refuse", as) end },
                   { "Make an offer", function()
                     if not clashFor(as) then return end
                     offers[color] = { to = turns.clash.from, clash = true,
                                       give = { note = 1, pledge = 1 }, get = { note = 1, pledge = 1 } }
                     turns.clash.deadline = math.max(turns.clash.deadline, os.time() + 90)
                   end } }, 3)
  elseif name == "question" then
    local function answer(text)
      return function()
        printToAll(color .. ": " .. text)
        hear(text, color)
      end
    end
    inRows(rows, { { "Yes", answer("Yes") }, { "No", answer("No") } }, 2)
  else
    local text = wait.text .. " " .. (wait.note or "")
    local buttons = commandsIn(text, as)
    local fleets = turns and turns.fight and turns.fight.fleets or {}
    if string.find(name, "^fight ") and has(fleets, wait.to) and not string.find(text, "!retreat")
        and turns.fight.leaving ~= wait.to then
      table.insert(buttons, { "Retreat", function() press("retreat", wait.to) end })
    end
    if name == "turn" and turns and not turns.forBot and not turns.asked then
      table.insert(buttons, { "Trade", function() newOffer(color) end })
      table.insert(buttons, { "Fight", function() press("fight", as) end })
      table.insert(buttons, { "Undo", function() press("undo", as) end })
    end
    inRows(rows, buttons, 2)
    if string.find(text, "!hits", 1, true) then
      local row = numberRow("Or my hits", mine, "hits", { -1, 1 })
      table.insert(row.buttons, { "Send", function() press("hits " .. (mine.hits or 0), as) end })
      table.insert(rows, row)
    end
  end
  if #rows == 0 then return nil end
  local who = wait.to ~= "host" and wait.to ~= color and "For " .. wait.to .. ": " or ""
  return { key = key, rows = rows, text = who .. (wait.note or wait.text) }
end

-- What each person can click now: color -> panel.
function findPanels()
  local found, open, order = {}, {}, { "paused", "deal", "clash" }
  local fights = {}
  for name in pairs(waits) do
    if string.find(name, "^fight ") then table.insert(fights, name) end
  end
  table.sort(fights)
  for _, name in ipairs(fights) do table.insert(order, name) end
  for _, name in ipairs({ "setup", "agenda", "stuck", "question", "help", "turn" }) do table.insert(order, name) end
  local function offer(color, panel)
    if not color or not panel then return end
    open[color] = open[color] or {}
    open[color][panel.key] = true
    if not found[color] and not (putAside[color] or {})[panel.key] then found[color] = panel end
  end
  for _, name in ipairs(order) do
    if name == "clash" then   -- an answer that someone puts together comes before the question
      for color, mine in pairs(offers) do
        if mine.clash then offer(color, tradePanel(color)) end
      end
    elseif name == "stuck" then
      for color, mine in pairs(offers) do
        if not mine.clash then offer(color, tradePanel(color)) end
      end
    end
    local wait = waits[name]
    local color = wait and receiver(wait.to)
    if color then offer(color, waitPanel(name, wait, color)) end
  end
  local fight = turns and turns.fight
  if fight and fight.played and os.time() < (fight.waitUntil or 0) then
    for _, color in ipairs(getSeatedPlayers()) do
      offer(color, { key = "sabotage" .. fight.tile .. fight.played.name .. fight.waitUntil,
        text = fight.played.by .. " plays " .. fight.played.name .. ".",
        rows = { { buttons = { { "I play Sabotage", function() press("sabotage", color) end } } } } })
    end
  end
  if agenda.guid and agenda.startAt and not agenda.ask and not waits.agenda
      and (agenda.held or os.time() < agenda.startAt) then
    for _, color in ipairs(getSeatedPlayers()) do
      local command, card = agenda.held and "agenda" or "hold", agenda.played
      local rows = { { buttons = { { agenda.held and (card and "Go on" or "Start the vote")
                                     or "Wait, I need longer",
                                     function() press(command, color) end } } } }
      if card then
        table.insert(rows[1].buttons, { "I play Sabotage", function() press("sabotage", color) end })
      else
        table.insert(rows[1].buttons, { "Trade", function()
          newOffer(color)
          agenda.startAt = math.max(agenda.startAt, os.time() + 60)
        end })
      end
      offer(color, { key = "start " .. command .. agenda.guid .. (card and card.name or ""),
        text = card and card.by .. " plays " .. card.name .. "." .. (agenda.held and " It waits." or "")
               or agenda.held and "The vote waits." or "The vote on " .. (agenda.name or "the agenda")
               .. " starts soon.",
        rows = rows })
    end
  end
  -- A closed panel comes back when its notice comes back later.
  for color, keys in pairs(putAside) do
    for key in pairs(keys) do
      if not (open[color] or {})[key] then keys[key] = nil end
    end
  end
  return found
end

-- ---- the panels on the screen

function panelId(color, part) return "bots_" .. color .. (part and "_" .. part or "") end

-- The mod has its own things on the screen, with defaults that would change ours. So each
-- element says itself everything that matters.
function panelXml()
  local me = self.getGUID()
  local lines = { "<Panel id=\"botsUIstart\" active=\"false\" width=\"1\" height=\"1\"></Panel>" }
  local function add(text, ...) table.insert(lines, string.format(text, ...)) end
  local place = "rectAlignment=\"UpperLeft\" offsetXY=\"0 0\" "
  for _, color in ipairs(PANEL_COLORS) do
    add("<Panel id=\"%s\" active=\"false\" visibility=\"%s\" width=\"%d\" height=\"200\" "
        .. "rectAlignment=\"MiddleLeft\" offsetXY=\"10 80\" color=\"rgba(0.07,0.09,0.15,0.94)\" "
        .. "allowDragging=\"true\" returnToOriginalPositionWhenReleased=\"false\">",
        panelId(color), color, PANEL_WIDTH)
    add("<Text id=\"%s\" %swidth=\"%d\" height=\"100\" alignment=\"UpperLeft\" fontSize=\"15\" "
        .. "color=\"#FFE08A\" text=\" \"></Text>", panelId(color, "text"), place, PANEL_WIDTH - 60)
    for i = 1, PANEL_ROWS do
      add("<Text id=\"%s\" %sactive=\"false\" width=\"200\" height=\"32\" alignment=\"MiddleLeft\" "
          .. "fontSize=\"15\" color=\"#FFFFFF\" text=\" \"></Text>", panelId(color, "l" .. i), place)
    end
    for i = 0, PANEL_BUTTONS do   -- number 0 closes the panel
      add("<Button id=\"%s\" onClick=\"%s/panelClick\" %sactive=\"%s\" width=\"%d\" height=\"%d\" "
          .. "fontSize=\"15\" textAlignment=\"MiddleCenter\" color=\"#2F5D8C\" textColor=\"#FFFFFF\" "
          .. "text=\"%s\"></Button>", panelId(color, "b" .. i), me, place,
          i == 0 and "true" or "false", 32, 32, i == 0 and "x" or " ")
    end
    add("</Panel>")
  end
  add("<Panel id=\"botsUIend\" active=\"false\" width=\"1\" height=\"1\"></Panel>")
  return table.concat(lines, "\n")
end

-- The text without the panels of an earlier block or version.
function withoutPanels(xml)
  local first = string.find(xml, "botsUIstart", 1, true)
  local last = first and string.find(xml, "botsUIend", first, true)
  if not last then return xml end
  local from = first
  while from > 1 and string.sub(xml, from, from) ~= "<" do from = from - 1 end
  local _, close = string.find(xml, ">", last, true)
  if string.sub(xml, close - 1, close - 1) ~= "/" then
    local _, stop = string.find(xml, "</Panel>", close, true)
    close = stop or close
  end
  return string.sub(xml, 1, from - 1) .. string.sub(xml, close + 1)
end

-- Adds our panels to what the mod shows, once. Later only their attributes change, because
-- a new text for the whole screen would close the menus of the mod.
function preparePanels()
  if panelReady or panelTries > 20 then return end
  panelTries = panelTries + 1
  local ok, problem = pcall(function()
    if UI.loading then return end
    local xml = UI.getXml() or ""
    if string.find(xml, self.getGUID() .. "/panelClick", 1, true)
        and string.find(xml, "botsUIend", 1, true) then
      panelReady, drawn = true, {}
    elseif panelTries % 5 == 1 then   -- it takes a moment until the new text is there
      UI.setXml(withoutPanels(xml) .. "\n" .. panelXml())
    end
  end)
  if not ok or panelTries > 20 and not panelReady then
    panelTries = 99
    print("I can't show buttons on the screen, so they are on the block: " .. tostring(problem))
  end
end

function setElement(id, values)
  local old, changed = drawn[id] or {}, {}
  for name, value in pairs(values) do
    if old[name] ~= value then
      old[name] = value
      changed[name] = value
    end
  end
  drawn[id] = old
  if next(changed) ~= nil then UI.setAttributes(id, changed) end
end

-- About how many lines a text takes.
function linesOf(text, width)
  local count = 0
  for line in string.gmatch(text .. "\n", "(.-)\n") do
    count = count + math.max(1, math.ceil(#line / width))
  end
  return count
end

function drawPanel(color, panel)
  if not panel then
    setElement(panelId(color), { active = "false" })
    return
  end
  local top = linesOf(panel.text, 42) * 19 + 16
  setElement(panelId(color, "text"), { text = panel.text, height = tostring(top - 8),
                                       offsetXY = "12 -8" })
  setElement(panelId(color, "b0"), { offsetXY = (PANEL_WIDTH - 38) .. " -6" })
  top = math.max(top, 44)
  local used = 0
  for i = 1, PANEL_ROWS do
    local row = panel.rows[i]
    local label = panelId(color, "l" .. i)
    if not row then
      setElement(label, { active = "false" })
    else
      local y, left = top + (i - 1) * 38, 12
      if row.label then
        left = 220
        setElement(label, { active = "true", text = row.label, offsetXY = "12 " .. -y })
      else
        setElement(label, { active = "false" })
      end
      local width = math.floor((PANEL_WIDTH - 12 - left + 6) / #row.buttons) - 6
      for j, button in ipairs(row.buttons) do
        used = used + 1
        if used <= PANEL_BUTTONS then
          setElement(panelId(color, "b" .. used), { active = "true", text = button[1],
            width = tostring(width), offsetXY = (left + (j - 1) * (width + 6)) .. " " .. -y })
        end
      end
    end
  end
  for i = used + 1, PANEL_BUTTONS do setElement(panelId(color, "b" .. i), { active = "false" }) end
  local bottom = top + math.min(#panel.rows, PANEL_ROWS) * 38 + 6
  setElement(panelId(color), { height = tostring(bottom) })
  if (drawn[panelId(color)] or {}).active ~= "true" then
    setElement(panelId(color), { active = "true" })
    UI.setAttribute(panelId(color), "visibility", color)   -- only works after it's active
  end
end

-- Shows the right buttons to everyone. Called every 2 seconds, and after each click.
function refresh()
  local ok, problem = pcall(function()
    preparePanels()
    local found = findPanels()
    for color, panel in pairs(found) do
      local old = panels[color]
      panel.since = old and old.key == panel.key and old.since or os.time()
    end
    panels = found
    if panelReady then
      for _, color in ipairs(PANEL_COLORS) do drawPanel(color, found[color]) end
    end
  end)
  if not ok then print("The buttons on the screen didn't work: " .. tostring(problem)) end
  drawBoard()
end

function buttonsOf(panel)
  local list = {}
  for _, row in ipairs(panel and panel.rows or {}) do
    for _, button in ipairs(row.buttons) do table.insert(list, button) end
  end
  return list
end

-- A click on a panel. TTS calls this with the player, the mouse button and the element's id.
function panelClick(player, _, id)
  local color, number = string.match(id or "", "^bots_(%a+)_b(%d+)$")
  if not color or player.color ~= color then return end
  usePanel(color, tonumber(number))
end

function usePanel(color, number)
  touched = os.time()
  local panel = panels[color]
  if not panel then return end
  if number == 0 then
    if panel.key == "trade" then offers[color] = nil end
    putAside[color] = putAside[color] or {}
    putAside[color][panel.key] = true
  else
    -- Someone who clicks just when the panel changes means the button before.
    if os.time() - panel.since < 1 then return end
    local button = buttonsOf(panel)[number]
    if button then button[2]() end
  end
  refresh()
end

-- ---- the buttons on the block

boardShown = nil   -- what the block shows now, so that it's only drawn again after a change
boardUses = {}     -- what each button on the block does

function drawBoard()
  local list, columns = {}, 3
  -- Without the panels on the screen, the block shows the answers of the first person.
  if not panelReady and panelTries > 20 then
    for _, color in ipairs(PANEL_COLORS) do
      if panels[color] and #list == 0 then
        for i, row in ipairs(panels[color].rows) do
          if row.label then table.insert(list, { row.label, function() end }) end
        end
        for i, button in ipairs(buttonsOf(panels[color])) do
          table.insert(list, { button[1], function(who)
            if who == color then usePanel(color, i) end
          end, colors = OTHER })
        end
      end
    end
  end
  table.insert(list, 1, { boardOpen and "Bots: hide" or "Bots: buttons",
                          function() boardOpen = not boardOpen end, colors = OTHER })
  -- Always there, also when the other buttons are hidden.
  table.insert(list, 2, { paused and "Resume the bots" or "Pause the bots", togglePause,
    tip = "Stops all bots at once, until you click it again", colors = CONTROL })
  if boardOpen then
    for i, item in ipairs(BOARD) do
      if i == 1 or item[5] ~= BOARD[i - 1][5] then
        while (#list - 2) % columns ~= 0 do table.insert(list, false) end
      end
      local again = sure and sure.index == i and os.time() < sure.untilTime
      table.insert(list, { again and "Sure? Click again" or item[1],
        function(who) boardClick(i, who) end, tip = item[4], colors = item[5] })
    end
  end
  local key = ""
  for _, item in ipairs(list) do key = key .. (item and item[1] or "") .. "|" end
  boardUses = {}
  for i, item in ipairs(list) do boardUses[i] = item and item[2] or nil end
  if key == boardShown then return end
  boardShown = key
  pcall(function()
    local s, height = self.getScale(), self.getBoundsNormalized().size.y
    self.clearButtons()
    for i, item in ipairs(list) do
      if item then
        local colors = item.colors or OTHER
        local column = i <= 2 and i or (i - 3) % columns
        local row = i <= 2 and 0 or math.floor((i - 3) / columns) + 1
        self.setVar("boardButton" .. i, function(_, who) useBoard(i, who) end)
        self.createButton({
          click_function = "boardButton" .. i, function_owner = self,
          label = item[1], tooltip = item.tip or "",
          position = { (column - 1) * 3.6 / s.x, (height / 2 + 0.1) / s.y, row * 0.95 / s.z },
          scale = { 1 / s.x, 1 / s.y, 1 / s.z }, width = 1700, height = 420, font_size = 200,
          color = colors[1], font_color = colors[2] })
      end
    end
  end)
end

function useBoard(index, color)
  touched = os.time()
  if boardUses[index] then boardUses[index](color) end
  refresh()
end

function boardClick(index, color)
  local label, command, twice = BOARD[index][1], BOARD[index][2], BOARD[index][3]
  if twice and not (sure and sure.index == index and os.time() < sure.untilTime) then
    sure = { index = index, untilTime = os.time() + 6 }
    return
  end
  sure = nil
  if label == "Trade" then
    putAside[color] = nil
    newOffer(color)
  elseif command == "bots" then
    findSeats()   -- keeps what was set with !bots and !human
  elseif command then
    press(command, color)
  else
    putAside[color] = nil
    if not panelReady then panelTries = 0 end
    if not panels[color] then say("The bots don't wait for " .. color .. " now.") end
  end
end

-- Turns the block once, so that the host can read its buttons.
function turnBlock()
  if turned then return end
  pcall(function()
    local host = receiver("host")
    if not host then return end
    local hand = Player[host].getHandTransform()
    self.setRotation({ 0, hand and hand.position.z > 0 and 0 or 180, 0 })
    turned = true
  end)
end

function onSave()
  return JSON.encode({ history = history, lastCards = lastCards, game = game, minds = minds,
    breakthroughs = breakthroughs, paused = paused, attached = attached,
    botSeats = botSeats, players = players, factions = factions, words = words,
    boardOpen = boardOpen, turned = turned,
    manual = manual, humanSeats = humanSeats, wanted = wanted, notify = notify,
    agenda = agenda, deal = deal, pacts = pacts, talksOn = talksOn, setup = setup, setupDone = setupDone, shuffled = shuffled, agendaDue = agendaDue, phaseOpen = phaseOpen, tokensDue = tokensDue, turns = turns, cardsBack = cardsBack, work = work,
    scoring = scoring, scoredNow = scoredNow, requests = requests, undoList = undoList, upkeep = upkeep, phases = phases, leadersDone = leadersDone, drawRules = drawRules, waits = { turn = waits.turn, stuck = waits.stuck, setup = waits.setup, agenda = waits.agenda, deal = waits.deal, clash = waits.clash } })
end

function onLoad(saved)
  newGame()
  if saved and saved ~= "" then
    local data = JSON.decode(saved)
    lastCards = data.lastCards
    game = data.game or game
    history = data.history or {}
    minds = data.minds or {}
    breakthroughs = data.breakthroughs or {}
    attached = data.attached or {}
    botSeats = data.botSeats or {}
    players = data.players or {}
    factions = data.factions or {}
    words = data.words or {}
    manual = data.manual or {}
    humanSeats = data.humanSeats or {}
    wanted = data.wanted or {}
    notify = data.notify ~= false
    boardOpen = data.boardOpen ~= false
    turned = data.turned == true
    paused = data.paused
    phaseOpen = data.phaseOpen == true
    tokensDue = data.tokensDue == true
    setup, setupDone, shuffled = data.setup, data.setupDone == true, data.shuffled == true
    agenda = data.agenda or agenda
    deal = data.deal
    pacts = data.pacts or {}
    talksOn = data.talksOn ~= false
    if deal then deal.tries = 0 end
    agenda.tries = 0
    agendaDue = data.agendaDue == true
    waits = data.waits or {}
    turns = data.turns
    cardsBack = data.cardsBack or { count = 0, played = turns ~= nil }
    work = data.work or {}
    scoring = data.scoring
    scoredNow = data.scoredNow or {}
    upkeep, phases = data.upkeep, data.phases ~= false
    undoList = data.undoList or {}
    leadersDone, drawRules = data.leadersDone or {}, data.drawRules or {}
    requests = data.requests or {}
    if turns then
      turns.tries = 0
      if not turns.followed then   -- saved by an older version
        turns.followed = {}
        local state = readTable()
        for _, c in ipairs(state and state.cards or {}) do
          if c.used then turns.followed[c.guid] = true end
        end
      end
    end
    for _, bot in ipairs(botSeats) do getMind(bot) end
  end
  if #botSeats == 0 then say("Type !bots to put bots in the free seats.") end
  if paused then showPaused() end
  -- The same commands in the menu of a right click on the table, and as keys that people
  -- can set under Options, Game Keys.
  for label, run in pairs({ ["Bots: done, go on"] = done, ["Bots: I pass"] = passTurn,
                              ["Bots: pause or resume"] = togglePause }) do
    pcall(function() addContextMenuItem(label, function(color) run(color) end) end)
    pcall(function() addHotkey(label, function(color) run(color) end) end)
  end
  Wait.time(turnBlock, 1)
  Wait.time(watch, 2, -1)
end

-- Remembers what other players move. Cards are left out, because their names
-- could tell the bots what is in someone's hand.
function onObjectDrop(color, object)
  touched = os.time()
  local name = object.getName()
  if name == "" or CARDS[name] or name == "Speaker Token"
      or object.type == "Card" or object.type == "Deck" then return end
  remember(color .. " moved: " .. name)
end

function gameOver(result)
  if isBusy() then say("I am still thinking.") return end
  remember("The game is over. " .. result)
  jobs = {}
  for _, bot in ipairs(activeBots()) do addJob(bot, "gameover") end
end

-- The bots that a chat line names. "bot" means the one that spoke last.
function namedBots(message, bots)
  local said, named = {}, {}
  for word in string.gmatch(string.lower(message), "%w+") do said[word] = true end
  for _, bot in ipairs(bots) do
    local hit = said[string.lower(bot)]
    for _, word in ipairs(words[bot] or {}) do hit = hit or said[word] end
    if hit then table.insert(named, bot) end
  end
  if #named == 0 and said.bot then table.insert(named, has(bots, lastSpeaker) and lastSpeaker or bots[1]) end
  return named
end

function hear(message, color)
  local bots = activeBots()
  remember(color .. " said: " .. message)
  if waits.question and (waits.question.to == color or not has(getSeatedPlayers(), waits.question.to)) then
    clearWait("question")
  end
  if not auto or #bots == 0 then return end
  botChat = 0
  if clashFor(color) then
    answerClash({ text = message }, color)
    return
  end
  local reached = false
  -- Anyone may answer for a seat that was set with !human while nobody sits there.
  if question and (question.to == color
      or (humanSeats[question.to] and not has(getSeatedPlayers(), question.to))) then
    addJob(question.from, question.onTurn and "answered" or "talk")
    reached = true
  end
  for _, bot in ipairs(namedBots(message, bots)) do
    local waiting = question and question.onTurn and question.from == bot
    addJob(bot, waiting and "answered" or "talk")
    reached = true
  end
  if reached then
    chatSince = nil
    newChat = {}
  else
    chatSince = os.time()
    table.insert(newChat, history[#history])
  end
end

function onChat(message, player)
  touched = os.time()
  local command, rest = string.match(message, "^!(%a+)%s*(.-)%s*$")
  command = command and string.lower(command)
  if paused and has(NOT_PAUSED, command) and not (command == "agenda" and string.lower(rest) == "off") then
    sayPaused()
  elseif command == "pause" then
    pauseBots()
  elseif command == "resume" then
    resumeBots()
  elseif command == "look" then
    look()
  elseif command == "table" then
    showTable()
  elseif command == "conditions" then
    askAbout("conditions")
  elseif command == "unlock" then
    unlockCommand(rest)
  elseif command == "pick" then
    pick()
  elseif command == "auto" then
    auto = not auto
    say(auto and "We react by ourselves again." or "We only react to !pick now.")
  elseif command == "turns" then
    if string.lower(rest) == "off" then
      turns = nil
      cancelRequest()
      clearWait("turn")
      clearWait("stuck")
      say("I don't lead the turns any more. Type !turns to start again.")
    else
      startTurns(false)
    end
  elseif command == "turn" then
    showTurn(rest)
  elseif command == "done" then
    done(player.color)
  elseif command == "pass" then
    passTurn(player.color)
  elseif command == "fight" then
    fightCommand(player.color)
  elseif command == "endfight" then
    if turns and turns.fight and mayAct(player.color) then
      say("The fight in tile " .. turns.fight.tile .. " is over for the bots. Please finish it yourselves.")
      cancelRequest()
      endFight()
    end
  elseif has({ "hits", "roll", "ok", "retreat" }, command) then
    fightReply(command, rest, player.color)
  elseif command == "agenda" then
    if isBusy() and rest == "" then say("I am still thinking.") else agendaCommand(rest) end
  elseif command == "trade" then
    tradeCommand(rest, player.color)
  elseif command == "accept" or command == "refuse"
      or not deal and clashFor(player.color) and (command == "yes" or command == "no") then
    if not clashFor(player.color) then
      say("No bot waits for your answer now.")
    elseif command == "accept" or command == "yes" then
      acceptClash(player.color)
    else
      answerClash({ text = "No, I don't accept that." }, player.color)
    end
  elseif command == "promises" then
    showPacts()
  elseif command == "talks" then
    talksOn = not talksOn
    say(talksOn and "The bots negotiate about moves again."
        or "The bots don't negotiate before or after moves now. Deals and promises still work.")
  elseif command == "yes" or command == "no" then
    dealReply(command == "yes", player.color)
  elseif has({ "vote", "abstain", "hold", "sabotage" }, command) then
    voteReply(command, rest, player.color)
  elseif command == "phases" then
    phasesCommand()
  elseif command == "skip" then
    skipTurn(player.color)
  elseif command == "setup" then
    setupCommand(string.lower(rest))
  elseif command == "deal" then
    dealCards(string.lower(rest))
  elseif command == "tokens" then
    if turns then
      say("Players can only divide their command tokens again in the status phase.")
    elseif isBusy() or isWorking() then
      say("I am still thinking.")
    else
      redistributeAll()
    end
  elseif command == "score" then
    scoreAll()
  elseif command == "help" then
    helpCommand(string.lower(rest))
  elseif command == "tidy" then
    tidyUp()
  elseif command == "undo" then
    undoTurn()
  elseif command == "notify" then
    notify = not notify
    say(notify and "I'll show notices when the bots wait for someone."
        or "Notices are off. Type !notify to turn them on again.")
    showWaits()
  elseif command == "cost" then
    showCost()
  elseif command == "bots" then
    if chooseBots(rest) then findSeats() end
  elseif command == "newgame" then
    if chooseBots(rest) then
      manual = {}
      newGame()
      say("New game, empty notebooks.")
      findSeats()
    end
  elseif command == "human" then
    local color = seatNamed(rest)
    if color then
      humanSeats[color] = true
      findSeats()
    end
  elseif command == "faction" then
    local seat, name = string.match(rest, "^(%a+)%s+(.+)$")
    local color = seat and seatNamed(seat)
    if color then
      manual[color] = name
      findSeats()
    elseif not seat then
      say("Type it like this: !faction red muaat")
    end
  elseif command == "gameover" then
    gameOver(rest)
  elseif deal and deal.deadline and mayAnswer(player.color)
      and has({ "yes", "no" }, string.lower(string.gsub(message, "[%s%.!]", ""))) then
    dealReply(string.lower(string.sub(message, 1, 1)) == "y", player.color)
  elseif string.sub(message, 1, 1) ~= "!" then
    hear(message, player.color)
  end
end
