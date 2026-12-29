"""Card texts for the bot, read from ti4_cards.txt next to this file.

    import cards
    cards.ACTION_CARDS                         all action cards, for the cached system prompt
    cards.lookup(["Sabotage", "Gravity Drive"])  the texts of just these components
    cards.faction("Embers of Muaat")           everything about one faction
    cards.playable(hand, "ACTION")             which cards in hand fit this moment

Try it in a terminal: py cards.py Sabotage "Flank Speed"
"""
import difflib
import re
import sys
import unicodedata
from pathlib import Path

FILE = Path(__file__).with_name("ti4_cards.txt")


# Tabletop Simulator numbers the copies of a card and marks some others: "Sabotage (1)",
# "Representative Government (PoK)", "Ceasefire (Red)".
SUFFIX = re.compile(r"\s*\((\d+|PoK|Exploration|L|White|Blue|Purple|Yellow|Red|Green|Orange"
                    r"|Pink|Brown)\)\s*$")

# Cards that Tabletop Simulator calls something else than the wiki does.
OTHER_NAMES = {
    "Minister of Antiquities": "Minister of Antiques",
    "Mine Rare Minerals": "Mine Rare Metals",
    "Trilossa Aun Mirik": "Trillossa Aun Mirik",
    "Ssruu": "Clever Clever Ssruu",
    "Wave Function Collapse": "Ta Zern",
    "Signal Intrusion": "Director Nel",
    "Fragment Reality": "Homesick Phantom",
    'Entity 4X41A "Apollo"': "Lyra Keen",
    "The Blade Beckons": "Sharsiss",
    "The Blade Revealed": "Sharsiss Hollow",
    "Al'Riath Ix Ianovar": "Al'Raith Ix Ianovar",
    "The Sowing/The Reaping": "The Sowing",
    "Corsair": "The Table's Grace",
    "Eidolon Maximum": "Absolute Synergy",
    '4X41C "Helios"': '4X41C "Helios" V1',
    "Deep Abyss": "Ocean card",
    "Specialist Enclave": "Specialized Compounds",
}


def key(name):
    """Spelling differences that don't matter: case, accents, punctuation, Ω, "The",
    and the number or mark that Tabletop Simulator puts after a name."""
    name = SUFFIX.sub("", name)
    name = unicodedata.normalize("NFKD", name.replace("Ω", " ")).lower()
    name = re.sub(r"\bomega\b", " ", name)
    name = re.sub(r"^\s*the\s+", "", name)
    return "".join(c for c in name if c.isascii() and c.isalnum())


def _load():
    legend, sections, entries, factions = [], {}, {}, {}
    section = faction = None
    for line in FILE.read_text(encoding="utf-8").splitlines():
        if line.startswith("### "):
            faction = line[4:]
            factions[key(faction)] = [line]
        elif line.startswith("## "):
            section, faction = line[3:].split(":")[0], None
            sections[section] = [line]
        elif not line:
            continue
        elif section is None:
            legend.append(line)
        elif faction:
            factions[key(faction)].append(line)
            kind, name = line.split("|")[:2]
            if kind != "start":
                entries.setdefault(key(name), []).append((f"{faction}, {kind}", line))
        else:
            sections[section].append(line)
            if not line.startswith("#"):
                fields = line.split("|")
                entries.setdefault(key(fields[0]), []).append((section, line))
                if section == "legendary_abilities" and key(fields[1]) != key(fields[0]):
                    entries.setdefault(key(fields[1]), []).append((section, line))
    for other, name in OTHER_NAMES.items():
        entries.setdefault(key(other), entries[key(name)])
    return "\n".join(legend), {s: "\n".join(t) for s, t in sections.items()}, entries, factions


LEGEND, SECTIONS, ENTRIES, FACTIONS = _load()
ACTION_CARDS = SECTIONS["action_cards"]


def _action_card(name):
    """The fields of an action card, or None if there is no such card."""
    for section, line in ENTRIES.get(key(name), []):
        if section == "action_cards":
            return dict(zip(("name", "copies", "window", "when", "effect"), line.split("|")))
    return None


def lookup(names):
    """The texts of these components, one per line. Unknown names are reported, not guessed."""
    lines = []
    for name in dict.fromkeys(names):
        found = ENTRIES.get(key(name))
        if found:
            lines += [f"[{where}] {line}" for where, line in found]
            continue
        close = difflib.get_close_matches(key(name), ENTRIES, n=1, cutoff=0.85)
        hint = f" Similar name: {ENTRIES[close[0]][0][1].split('|')[0]}." if close else ""
        lines.append(f"[unknown] {name}: not in the card database, don't guess what it does.{hint}")
    return "\n".join(dict.fromkeys(lines))  # two copies of a card need one text


def faction(name):
    """Everything about one faction, or None if the name is unknown."""
    lines = FACTIONS.get(key(name))
    return "\n".join(lines) if lines else None


def playable(hand, *windows):
    """The names in hand whose timing fits. This checks only the moment, so conditions
    such as "in a system with your ships" still have to be checked."""
    fits = []
    for name in hand:
        card = _action_card(name)
        if card and card["window"] in windows:
            fits.append(name)
    return fits


if __name__ == "__main__":
    for word in sys.argv[1:]:
        print(faction(word) or lookup([word]))
