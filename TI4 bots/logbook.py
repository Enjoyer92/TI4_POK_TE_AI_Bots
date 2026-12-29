"""The decision log: what the bots saw, what they could choose and what they did, for looking for
mistakes after a game.

Each game has a file in the folder "decision_logs" next to this one, with one entry per line:
    request   what the script in the game sent, and what it got back
    call      one question to the LLM, and its answer
    backup    a choice that the code made because the LLM didn't answer
It holds everything the bots know: their hands, secret objectives, plans and notes, and the game
chat. It never holds the API key. Nothing of it goes to the chat, the terminal or the internet.

Large parts that come again and again, such as the map, are written once: {"=": name, "value": ...}
the first time, and {"=": name} after that. read(file) puts them back.
"""
import json
import re
import time
import zlib
from pathlib import Path
from threading import Lock

ON = True          # False turns the log off
FOLDER = Path(__file__).with_name("decision_logs")
KEEP = 20          # the oldest files go when there are more than this
MAX_BYTES = 20_000_000   # then the game goes on in a new file
LONG = 200         # shorter parts are always written out
DEPTH = 5          # how deep it looks for parts that come again

NOT_LOGGED = ("ping", "cost", "seats")
KEYS = re.compile(r"sk-ant-[\w-]+")

lock = Lock()
files = {}         # game -> its file since bot.py started
written = {}       # file -> the names of the parts that it holds


def pack(value, known, depth=0):
    """The value without the large parts that the file already holds."""
    if not isinstance(value, (dict, list)) or depth > DEPTH:
        return value
    if depth:
        text = json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
        if len(text) < LONG:
            return value
        name = f"{zlib.crc32(text.encode()):08x}{len(text):x}"
        if name in known:
            return {"=": name}
        known.add(name)
    if isinstance(value, dict):
        inside = {str(k): pack(v, known, depth + 1) for k, v in value.items()}
    else:
        inside = [pack(v, known, depth + 1) for v in value]
    return {"=": name, "value": inside} if depth else inside


def read(file):
    """The entries of a log file, with everything in its place again."""
    parts = {}

    def whole(value):
        if isinstance(value, list):
            return [whole(v) for v in value]
        if not isinstance(value, dict):
            return value
        if "=" in value:
            if "value" in value:
                parts[value["="]] = whole(value["value"])
            return parts.get(value["="])
        return {k: whole(v) for k, v in value.items()}
    with open(file, encoding="utf-8") as f:
        return [whole(json.loads(line)) for line in f if line.strip()]


def file_of(game):
    file = files.get(game)
    if file and file.exists() and file.stat().st_size < MAX_BYTES:
        return file
    FOLDER.mkdir(exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9]", "", str(game or "")) or "game"
    file = FOLDER / f"{time.strftime('%Y-%m-%d_%H%M%S')}_{safe}.jsonl"
    number = 1
    while file.exists():
        number += 1
        file = FOLDER / f"{time.strftime('%Y-%m-%d_%H%M%S')}_{safe}_{number}.jsonl"
    file.touch()
    files[game], written[file] = file, set()
    for old in sorted(FOLDER.glob("20*.jsonl"))[:-KEEP]:
        old.unlink()
    return file


def add(game, kind, **entry):
    """Write one entry. A problem with the log must never stop the bots."""
    if not ON:
        return
    try:
        with lock:
            file = file_of(game)
            line = json.dumps(pack({"kind": kind, "at": time.strftime("%Y-%m-%d %H:%M:%S"), **entry},
                                   written[file]), ensure_ascii=False, separators=(",", ":"),
                              default=str)
            with open(file, "a", encoding="utf-8") as f:
                f.write(KEYS.sub("(API key removed)", line) + "\n")
    except Exception as error:
        print(f"I couldn't write the decision log: {type(error).__name__}: {error}")


def request(state, answer, seconds):
    if state.get("trigger") not in NOT_LOGGED and "scan" not in state:
        add(state.get("game"), "request", trigger=state.get("trigger"), bot=state.get("target"),
            seconds=round(seconds, 1), answer=answer, state=state)
