"""The bots' long-term memory, kept in the folder "memory" next to this file.

Each bot has one notebook per game. The file keeps every version of it, and the
game save remembers which version it belongs to. So when an older save is loaded,
the bot gets the notebook it had back then and doesn't know the future.

lessons.json holds a few general lessons that carry over to new games.
"""
import copy
import json
import re
import uuid
from pathlib import Path

FOLDER = Path(__file__).with_name("memory")
MAX_TEXT = 200      # characters per note
MAX_PLAN = 500      # the plan covers the objectives of two rounds
MAX_DEALS = 12
MAX_DECISIONS = 6
MAX_LESSONS = 12


def notebook_file(state):
    name = re.sub(r"[^A-Za-z0-9]", "", f"{state['game']}{state['bot']}")
    return FOLDER / f"{name}.jsonl"


def load_notebook(state):
    """The notebook version that belongs to the table as it is now."""
    file, version = notebook_file(state), state.get("memory")
    if version and file.exists():
        for line in reversed(file.read_text(encoding="utf-8").splitlines()):
            entry = json.loads(line)
            if entry["version"] == version:
                return entry["notebook"]
    if version:
        print("I can't find this game's notebook, so I start an empty one.")
    return {"plan": "", "deals": {}, "players": {}, "decisions": []}


def load_lessons():
    file = FOLDER / "lessons.json"
    return json.loads(file.read_text(encoding="utf-8")) if file.exists() else {}


def put(notes, key, text, limit):
    """Set a keyed note, or delete it if the text is empty. The oldest go first."""
    notes.pop(key, None)
    if text:
        notes[key] = text
    while len(notes) > limit:
        del notes[next(iter(notes))]


def save_changes(state, changes, game_over=False):
    """Apply the LLM's changes and return the version the game should remember."""
    old = load_notebook(state)
    new, lessons = copy.deepcopy(old), load_lessons()
    for change in changes:
        kind = change["kind"]
        key = " ".join(change["key"].split())[:40]
        text = " ".join(change["text"].split())[:MAX_PLAN if kind == "plan" else MAX_TEXT]
        if kind == "plan":
            new["plan"] = text
        elif kind == "deal" and key:
            put(new["deals"], key, text, MAX_DEALS)
        elif kind == "player" and key in state["players"] and key != state["bot"]:
            put(new["players"], key, text, len(state["players"]))
        elif kind == "decision" and text:
            new["decisions"] = (new["decisions"] + [text])[-MAX_DECISIONS:]
        elif kind == "lesson" and key and game_over:
            put(lessons, key, text, MAX_LESSONS)
    if state.get("round_plan"):   # see plans.py
        new["round_plan"] = state["round_plan"]
    FOLDER.mkdir(exist_ok=True)
    if lessons != load_lessons():
        (FOLDER / "lessons.json").write_text(
            json.dumps(lessons, indent=1, ensure_ascii=False), encoding="utf-8")
        print("Lessons saved.")
    if new == old:
        return state.get("memory")
    version = uuid.uuid4().hex[:12]
    with open(notebook_file(state), "a", encoding="utf-8") as f:
        f.write(json.dumps({"version": version, "notebook": new}, ensure_ascii=False) + "\n")
    print("Notebook saved.")
    return version
