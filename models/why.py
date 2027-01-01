"""Why did the model choose that? Split what it was told into facts, then ask again without one of them."""
import json
import re
from collections import Counter

from models import agent

TRIES = 8
# How many of the tries must change before it counts. Smaller differences also happen by chance.
CLEAR, MAYBE = 5, 3
# With fewer than this many for the same choice, it could have gone either way.
STEADY = 6
START = "Your own notes, the only things you know:\n"
BLOCKED = "\nNot possible now:\n"
STATE, SITUATION, MEMORY = "State", "Situation", "Memory and people"
EMPTY = {"Body": "rested and well", "Feelings": "calm", "Outlook": "steady", "Memories": "nothing important"}
# What belongs to whole lines of the notes.
LAYERS = {"Feelings": ("feelings", "Feelings", STATE), "Personality": ("personality", "Personality", STATE), "Outlook": ("personality", "Personality", STATE),
          "You want": ("goal", "Goal", STATE), "Goal": ("goal", "Goal", STATE), "Coins": ("coins", "Coins and supplies", STATE),
          "Plan": ("plan", "Plan for today", STATE), "Others' plans": ("plans", "Others' plans", SITUATION),
          "What changed": ("chapters", "What changed", SITUATION),
          "Quest": ("quest", "Quest", SITUATION), "Carrying": ("coins", "Coins and supplies", STATE), "Just now": ("now", "What just happened", SITUATION),
          "Memories": ("memories", "Memories", MEMORY), "Today": ("memories", "Memories", MEMORY),
          "Promises": ("promises", "Promises and debts", MEMORY), "Errands and debts": ("promises", "Promises and debts", MEMORY),
          "Invitations": ("invited", "Earlier invitations", MEMORY),
          "Company": ("liking", "Whom they like to do things with", MEMORY),
          "Keeping away": ("apart", "Wish for distance", MEMORY),
          "People": ("people", "Thoughts about others", MEMORY), "Impressions": ("people", "Thoughts about others", MEMORY),
          "Party": ("people", "Thoughts about others", MEMORY), "Not known": ("unknown", "What they do not know", MEMORY)}
# What is spread over several lines: how it reads in the notes and among the things that are not possible.
TOPICS = [
    ("illness", "Being sick", STATE, r"^(very |a little |slightly )?sick\b|^(Your|This) illness|^Care from others helps|^You have no medicine|^You are too weak to train|too sick to work", r"you are too sick|you have no medicine"),
    ("hunger ahead", "Coming hunger", STATE, r"^If you do not eat, your hunger", None),
    ("sleepiness ahead", "Coming sleepiness", STATE, r"^If you do not sleep, your sleepiness", None),
    ("meals", "Meals for everyone", SITUATION, r"^Food at camp covers", None),
    ("market hours", "Market hours", SITUATION, r"^The market in town", None),
    ("hunger", "Hunger", STATE, r"^[\w ]*\bhungry$|^Only eating eases|^It keeps growing, also", r"hungry"),
    ("tired", "Tiredness", STATE, r"^[\w ]*\b(tired|sleepy)$|too tired or hurt to work", r": (you are )?too tired"),
    ("pain", "Pain and wounds", STATE, r"^[\w ]*\b(in pain|badly hurt)$", None),
    ("bored", "Boredom", STATE, r"\bbored of ", None),
    ("time", "Time and place", SITUATION, r"^It is (night|morning|afternoon|evening),|^You are (at|in|on) ", r"the market is closed"),
    ("food", "Food at camp", SITUATION, r"^Food at camp|^When you last saw camp, food", r"camp stores|no food"),
    ("weather", "Weather", SITUATION, r"\bstorm|^Dark clouds|^Camp, the library and the inn|^If one breaks", r"\bstorm"),
    ("company", "Who is here", SITUATION, r"^\w+ is here\b|^Nobody else is here", None),
    ("noticing", "Changes since last meeting", SITUATION, r"^\w+ (looked|did not look) .* when you last saw them,", None),
    ("festival", "Festival", SITUATION, r"\bfestival\b", None),
    ("letter", "Letter from home", SITUATION, r"letter from home|^You do not know why \w+ looks", None),
    ("danger", "Danger", SITUATION, r"are attacking|tracks|camp's defenses|\braid", None),
    ("starved", "Having gone hungry", SITUATION, r"^You have eaten since you went very hungry", None),
    ("dread", "Fear of a place", SITUATION, r"^The thought of being|^You have (not )?been back", None),
    ("theft", "Theft", SITUATION, r"\bstol|suspect|^You asked \w+ about it|stranger", None),
    ("shortage", "Food shortage", SITUATION, r"very little food left|^Food at the market|agreed to eat camp food only", None),
    ("visitor", "Traveler and work on offer", SITUATION, r"^A traveler|^Work is on offer|^You need someone to agree|trinket", None),
    ("absent", "Where others are", SITUATION, r"^You last saw|when you last saw them|where \w+ is now|^Beyond the gathering|was searched", None),
]
# A sentence that only makes sense together with the one before it.
GOES_ON = r"^(It|They|Their|That|This|Anyone|Everyone|Nobody|Raiders|Two hours|You learned|You have told|You have heard|You do not know who|You are (not )?very hungry)\b"
MENTIONS = {"bored": r"\b(bor(ed|ing|edom)|dull|monoton\w+|tedious|change of pace|repetiti\w+)\b", "illness": r"\b(sick|sickness|ill|illness|fever|medicine)\b", "hunger": r"\b(hungry|hunger|starv\w+)\b", "tired": r"\b(tired|sleepy|exhaust\w+|fatigue\w*)\b",
            "pain": r"\b(pain|badly hurt)\b", "coins": r"\b(coins?|money|afford|broke)\b", "food": r"\b(food|portions?)\b", "weather": r"\b(storm|clouds?)\b",
            "goal": r"\bgoal\b", "feelings": r"\b(afraid|fear\w*|scared|terrified|shaken|panic\w*)\b", "promises": r"\b(promised?|owes?|debt|loan)\b"}
URGENT = r"\bvery (hungry|sick|tired|sleepy|sad|angry|afraid|anxious|stressed)\b|badly hurt|too weak|is gone|storm is raging|under attack|due (today|now)|overdue"


def split(name, text):
    """A line of the notes as separate facts, and what joins them."""
    if "." in text or name not in ("Body", "Feelings", "Personality", "Outlook"):
        return re.split(r"(?<=[.!?\"]) (?=[A-Z0-9\"])", text), " "
    return text.split(", "), ", "


def owner(name, fact, number):
    if name in ("Body", "Feelings", "Situation", "Coins"):
        for key, label, group, pattern, _ in TOPICS:
            if re.search(pattern, fact):
                return key, label, group
    if name in LAYERS:
        return LAYERS[name]
    return f"{name}:{number}".lower(), fact if len(fact) < 70 else fact[:67]+"…", STATE if name == "Body" else SITUATION


class Asked:
    """One saved request to the model, taken apart so that it can be put together again."""

    def __init__(self, system, user):
        self.before, rest = system.split(START, 1)
        notes, self.after = rest.split("\n\n", 1)
        self.lines = []
        for line in notes.split("\n"):
            name, _, text = line.partition(": ")
            facts, joint = split(name, text)
            owned = []
            for i, fact in enumerate(facts):
                who = owner(name, fact, i)
                if name == "Situation" and owned and ":" in who[0] and re.search(GOES_ON, fact):
                    who = owned[-1][1:]
                owned.append((fact, *who))
            self.lines.append((name, joint, owned))
        self.user, _, blocked = user.partition(BLOCKED)
        self.blocked = [(line[2:], next((t[0] for t in TOPICS if t[4] and re.search(t[4], line)), "coins" if "it costs" in line else None))
                        for line in blocked.split("\n") if line]

    def without(self, part=None):
        """The same request, minus every fact of one part."""
        notes = []
        for name, joint, facts in self.lines:
            kept = joint.join(f[0] for f in facts if f[1] != part) or EMPTY.get(name)
            if kept:
                notes.append(f"{name}: {kept}")
        blocked = [line for line, key in self.blocked if key != part or part is None]
        return (self.before + START + "\n".join(notes) + "\n\n" + self.after,
                self.user + (BLOCKED + "\n".join("- "+line for line in blocked) if blocked else ""))

    def parts(self, said):
        found = {}
        for name, _, facts in self.lines:
            for fact, key, label, group in facts:
                if fact != EMPTY.get(name):
                    found.setdefault(key, dict(key=key, label=label, group=group, facts=[]))["facts"].append(fact)
        for key, part in found.items():
            part["mentioned"] = bool(key in MENTIONS and re.search(MENTIONS[key], said, re.I))
            part["urgent"] = bool(re.search(URGENT, " ".join(part["facts"])))
        return list(found.values())


def now(db, actor, said=""):
    """What a model would be told at this moment. "mentioned" marks what the reason they gave last brings up."""
    _, opening = agent.notes(db, actor)
    return Asked(opening, "").parts(said)


def described(number, minute, actor, kind, asked, result):
    """A decision taken apart for the pages. While the model is still thinking there is no result."""
    result = {k: (result or {}).get(k) for k in ("choice", "thought", "say", "unknown")}
    request = Asked(asked["system"], asked["user"])
    said = f"{result['thought'] or ''} {result['say'] or ''}"
    parts = request.parts(said)
    present = " ".join(fact for part in parts for fact in part["facts"]) + request.user + " ".join(b for b, _ in request.blocked)
    odd = [next((label for k, label, *_ in TOPICS if k == key), key) for key, pattern in MENTIONS.items()
           if re.search(pattern, said, re.I) and not re.search(pattern, present, re.I)]
    choices = dict(line[2:].split(": ", 1) for line in request.user.split("\n") if line.startswith("- ") and ": " in line)
    heard = request.user.split("\nThis is line")[0] if kind == "turn" else None
    return dict(id=number, minute=minute, actor=actor, kind=kind, model=asked["label"], **result, parts=parts, choices=choices,
                blocked=[line for line, _ in request.blocked], heard=heard, odd=odd, tries=TRIES)


def recent(db, actor, limit=30):
    """The latest decisions of one character, or of everyone, the newest first."""
    rows = db.execute("SELECT id,minute,actor,kind,asked,result FROM decisions WHERE ? IN (actor,'') ORDER BY id DESC LIMIT ?", (actor or "", limit))
    return [described(*row[:4], *map(json.loads, row[4:])) for row in rows]


def load(db, number):
    row = db.execute("SELECT asked,result FROM decisions WHERE id=?", (number,)).fetchone()
    if not row:
        raise ValueError("This decision is no longer saved.")
    return json.loads(row[0]), json.loads(row[1])["choice"]


def again(asked, part, base, token, first=1000):
    """Ask the same thing several times, optionally without one part. The choices on offer stay the same. first is the first seed."""
    request = Asked(asked["system"], asked["user"])
    if part is not None and part not in {f[1] for _, _, facts in request.lines for f in facts}:
        raise ValueError("No such fact in this decision.")
    system, user = request.without(part)
    schema = asked["schema"]
    if next(iter(schema["properties"])) == "choice":
        # The choice is written first, so what would follow cannot change it.
        schema = dict(schema, required=["choice"], properties=dict(choice=schema["properties"]["choice"]))
    picks = Counter(agent.request(asked["model"], system, user, schema, base, token, first+i, asked["temp"], asked["limit"])["choice"] for i in range(TRIES))
    return dict(picks.most_common())


def verdict(choice, before, after):
    """Compare how often the choice was made with the fact and without it."""
    if before.get(choice, 0) < MAYBE:
        choice = next(iter(before))
    had, has = before.get(choice, 0), after.get(choice, 0)
    gap = abs(had-has)
    return dict(choice=choice, before=had, after=has, effect="clear" if gap >= CLEAR else "none" if gap < MAYBE else "maybe" if max(before.values()) >= STEADY else "close")
