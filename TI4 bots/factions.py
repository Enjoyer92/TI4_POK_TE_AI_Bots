"""Finds out which faction sits where, from the names of the objects at each seat."""
import re
from pathlib import Path

import cards

# One tactical guide per faction. Change these files freely, and keep the "## " headings:
# all bots read "## Playing against it" of every faction in the game, and the rest is
# only for the bot that plays the faction.
GUIDES = Path(__file__).with_name("faction_guides")
AGAINST = "playing against it"

# Words that only appear in the names of one faction's pieces.
WORDS = {
    "The Arborec": ["arborec"], "The Argent Flight": ["argent"],
    "The Barony of Letnev": ["letnev"], "The Clan of Saar": ["saar"],
    "The Council Keleres": ["keleres"], "The Crimson Rebellion": ["crimson"],
    "The Deepwrought Scholarate": ["deepwrought"], "The Embers of Muaat": ["muaat"],
    "The Emirates of Hacan": ["hacan"], "The Empyrean": ["empyrean"],
    "The Federation of Sol": ["sol"], "The Firmament": ["firmament"],
    "The Obsidian": ["obsidian"], "The Ghosts of Creuss": ["creuss"],
    "The L1Z1X Mindnet": ["l1z1x", "mindnet"], "Last Bastion": ["bastion"],
    "The Mahact Gene-Sorcerers": ["mahact"], "The Mentak Coalition": ["mentak"],
    "The Naalu Collective": ["naalu"], "The Naaz-Rokha Alliance": ["naaz", "rokha"],
    "The Nekro Virus": ["nekro"], "The Nomad": ["nomad"],
    "The Ral Nel Consortium": ["ral", "nel"], "Sardakk N'orr": ["sardakk", "norr"],
    "The Titans of Ul": ["titans", "titan"], "The Universities of Jol-Nar": ["jol", "nar"],
    "The Vuil'Raith Cabal": ["vuil", "raith", "vuilraith", "cabal"], "The Winnu": ["winnu"],
    "The Xxcha Kingdom": ["xxcha"], "The Yin Brotherhood": ["yin"],
    "The Yssaril Tribes": ["yssaril"],
}


def score(names):
    """How strongly these object names point to each faction."""
    points = {}
    for name in names:
        said = set(re.findall(r"[a-z0-9]+", name.lower()))
        # Sheets and tokens belong to the seat. Other pieces may be traded or borrowed.
        weight = 10 if said & {"sheet", "token", "tokens"} else 1
        found = [f for f, words in WORDS.items() if said & set(words)]
        if "The Council Keleres" in found:  # named after a second faction as well
            found = ["The Council Keleres"]
        if "The Firmament" in found:  # its pieces are called "Firmament/Obsidian"
            found = ["The Firmament"]
        for faction in found:
            points[faction] = points.get(faction, 0) + weight
    return points


def recognise(names_by_seat):
    """Return {color: faction}, using every faction once. Unclear seats are left out."""
    ranking = sorted(((points, seat, faction) for seat, names in names_by_seat.items()
                      for faction, points in score(names).items()
                      if points >= 3), reverse=True)  # one stray piece proves nothing
    result = {}
    for _, seat, faction in ranking:
        if seat not in result and faction not in result.values():
            result[seat] = faction
    return result


def words(faction):
    """Words that players use for this faction in the chat."""
    if faction in ("The Firmament", "The Obsidian"):  # one faction with two sides
        return ["firmament", "obsidian"]
    return WORDS.get(faction, [])


def texts(names):
    """The card texts of these factions, always in the same order."""
    names = set(names)
    if "The Firmament" in names:
        names.add("The Obsidian")  # it can turn into this one during the game
    parts = []
    for name in sorted(names):
        text = cards.faction(name)
        if text:
            parts.append(text)
    return "\n\n".join(parts)


def guide_file(faction):
    """The guide of this faction. "The Firmament" and "The Obsidian" share one."""
    names = {"The Obsidian": "firmament", "Last Bastion": "last_bastion",
             "The Argent Flight": "argent_flight", "The Naaz-Rokha Alliance": "naaz_rokha",
             "The Ral Nel Consortium": "ral_nel", "The Universities of Jol-Nar": "jol_nar",
             "The Vuil'Raith Cabal": "vuilraith"}
    return GUIDES / f"{names.get(faction) or WORDS[faction][0]}.md"


missing = set()


def guide(faction):
    """(how to play this faction, how to play against it). Without a guide both are empty."""
    if faction not in WORDS:
        return "", ""
    file = guide_file(faction)
    try:
        text = file.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        if file.name not in missing:
            missing.add(file.name)
            print(f"I can't read {file}, so the bots play {faction} without its guide.")
        return "", ""
    own, against = [], []
    part = own
    for line in text.splitlines():
        if re.match(r"##\s", line):
            part = against if line.strip("# ").lower() == AGAINST else own
            if part is against:
                continue
        part.append(line)
    return "\n".join(own).strip(), "\n".join(against).strip()


def against(names):
    """How to play against each of these factions, always in the same order."""
    parts = [f"{name}: {text}" for name in sorted(set(names))
             for text in [guide(name)[1]] if text]
    return "\n".join(["## playing against the factions in this game", *parts]) if parts else ""
