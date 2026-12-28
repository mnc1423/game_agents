"""Tell a local model what one NPC knows, layer by layer, and let it voice them."""
import json
import re
from urllib.request import Request, urlopen

from layers import LONG
from motivation.utility import regard
from simulation.clock import Clock
from simulation.perception import nearby, perspective
from world import PROFILES

QUESTION = "How are you, and what are you up to?"
VOICES = {
    "Wizard": "a watchful wizard. You speak quietly, with dry understatement",
    "Knight": "a proud knight. You speak in short, punchy, competitive sentences",
    "Cleric": "a patient healer. You speak warmly and gently",
    "Ranger": "a bold adventurer. You speak fast, playfully and restlessly",
}
# These four start on a lower scale than the other traits, so compare them with the party's average.
CENTER = {key: sum(getattr(p, key) for p in PROFILES.values()) / len(PROFILES)
          for key in ("caution", "compassion", "pride", "duty")}
FEELINGS = dict(anger="angry", sadness="sad", fear="afraid", anxiety="anxious", stress="stressed",
                loneliness="lonely", gratitude="grateful", excitement="excited", jealousy="jealous",
                embarrassment="embarrassed")
BODY = dict(fatigue="tired", sleepiness="sleepy", pain="in pain", hunger="hungry")
DOING = dict(rest="resting", study="studying", train="training")


def degree(value, word):
    return ("very " if value >= 70 else "" if value >= 40 else "a little ") + word


def ago(minutes):
    if minutes < 60:
        return "just now" if minutes < 15 else f"{minutes} minutes ago"
    count, unit = (minutes // 60, "hour") if minutes < 1440 else (minutes // 1440, "day")
    return f"{count} {unit}{'s' * (count > 1)} ago"


def at(place):
    return "at camp" if place == "camp" else f"at the {place}"


def bond_text(name, bond):
    value = regard(bond)
    return (f"You resent {name} and want to keep away from them." if value <= -60 else
            f"You are wary of {name}." if value < -20 else
            f"{name} is a close friend." if value >= 50 else
            f"You like {name}." if value > 20 else f"You have no strong feelings about {name}.")


def memory_text(actor, minute, row):
    when, source, kind, subject, other = row
    if subject == actor:
        return f"{other} {kind} you {ago(minute-when)}."
    if other == actor:
        return f"You {kind} {subject} {ago(minute-when)}."
    event = f"{other} {kind} {subject} {ago(minute-when)}."
    return (f"{source[5:]} told you that " if source.startswith("told:") else "You saw it happen: ") + event


def context(db, actor):
    """Every layer in plain words. Only this NPC's own state, senses and memories."""
    view = perspective(db, actor)
    a, minute = view.attributes, view.minute
    traits = sorted(LONG, key=lambda k: (-abs(a[k]-CENTER.get(k, 50)), k))
    strong = [("high " if a[k] > CENTER.get(k, 50) else "low ") + k
              for k in traits if abs(a[k]-CENTER.get(k, 50)) >= 10][:4]
    learned = [f"{'more' if a[k] > a['core'][k] else 'less'} {k} than you used to have"
               for k in traits if abs(a[k]-a["core"][k]) >= 5][:2]
    outlook = [("high " if a[k] >= 70 else "low ") + k.replace("_", "-")
               for k in ("confidence", "motivation", "hope", "self_esteem") if not 30 < a[k] < 70]
    feelings = [degree(a[k], word) for k, word in FEELINGS.items() if a[k] >= 20]
    if not 35 <= a["mood"] <= 65:
        feelings.append("in a good mood" if a["mood"] > 65 else "in a bad mood")
    body = [degree(a[k], word) for k, word in BODY.items() if a[k] >= 20]
    if a["health"] < 50:
        body.append("badly hurt")

    others = [n for n in nearby(db, view.location) if n != actor]
    here = [f"{n} is here with you." for n in others] or ["Nobody else is here."]
    away = []
    for memory in view.memories:
        if memory.kind == "whereabouts" and memory.subject not in others:
            away.append(f"You last saw {memory.subject} {at(memory.place)} {ago(minute-memory.minute)}.")
    rows = db.execute("""
        SELECT minute,source,kind,subject,other FROM observations
        WHERE observer=? AND kind IN ('betrayed','rescued') ORDER BY id DESC LIMIT 3
    """, (actor,)).fetchall()
    memories = [memory_text(actor, minute, row) for row in rows]
    known = {m.subject for m in view.memories} | {n for row in rows for n in row[3:5]}
    bonds = [bond_text(n, view.relationships[n]) for n in PROFILES if n in known and n != actor]

    clock = minute % 1440 // 60
    part = ("night" if clock < 6 or clock >= 22 else "morning" if clock < 12
            else "afternoon" if clock < 18 else "evening")
    return {
        "Personality": strong + learned,
        "Outlook": outlook or ["steady"],
        "Feelings": feelings or ["calm"],
        "Body": body or ["rested and well"],
        "Situation": [f"It is {part}. You are {at(view.location)}.", *here, *away],
        "Memories": memories or ["nothing important"],
        "People": bonds or ["nobody on your mind"],
        "Decision": [decision_text(db, view)],
        "Not known": [f"You do not know where {n} is." for n in PROFILES
                      if n != actor and n not in {m.subject for m in view.memories if m.kind == "whereabouts"}],
    }


def decision_text(db, view):
    row = db.execute("SELECT event_id,kind,location FROM events WHERE actor=? AND done=0 AND kind IN ('rest','study','train')",
                     (view.actor,)).fetchone()
    if not row:
        return "You have no plans right now."
    saved = db.execute("SELECT value FROM meta WHERE key=?", ("choice:"+view.actor,)).fetchone()
    choice = json.loads(saved[0]) if saved else {}
    cause = choice.get("cause") if choice.get("event_id") == row[0] else None
    liked = {m.subject: regard(view.relationships[m.subject]) for m in view.memories if m.kind == "whereabouts"}
    names = " and ".join(n for n, v in liked.items() if (v < 0 if cause == "avoid" else v > 0))
    why = {"avoid": f" to keep away from {names or 'someone'}", "join": f" to be near {names or 'a friend'}",
           "tired": " because you need rest", "feelings": " because of how you feel",
           "interest": " because it interests you", "personality": " because it suits you",
           "impulse": " on a whim"}.get(cause, "")
    return f"You chose {DOING[row[1]]} {at(row[2])}{why}."


def prompt(actor, layers):
    facts = "\n".join(f"{name}: {' '.join(items) if items and items[0].endswith('.') else ', '.join(items)}"
                      for name, items in layers.items() if items)
    return (f"You are {actor}, {VOICES[actor]}.\n"
            f"Your own notes, the only things you know:\n{facts}\n\n"
            "Answer the question directly, out loud, in one or two short sentences under 35 words.\n"
            "- Asked how you are: name your strongest feeling or ache plainly, then what you are doing and why. Name the person if someone is the reason.\n"
            "- Asked about someone: use what you saw, what you remember and how you feel about them.\n"
            "- Asked about the past or who hurt you: your Memories are true. Name the person and what they did.\n"
            "- If your notes do not answer it, say you do not know. Never guess, and never invent people, places or events.\n"
            "Keep your own voice. Do not list traits, quote the notes or describe gestures.")


def unknown(layers, text, question=""):
    """People the NPC brings up without having any knowledge of them."""
    facts = json.dumps({key: value for key, value in layers.items() if key != "Not known"}) + question
    return [name for name in PROFILES if name in text and name not in facts]


def speak(model, actor, layers, question=QUESTION, *, base, token=None, seed=7):
    body = dict(model=model, temperature=.7, top_p=.9, seed=seed, max_tokens=90, messages=[
        dict(role="system", content=prompt(actor, layers)), dict(role="user", content=question)])
    headers = {"Content-Type": "application/json"} | ({"Authorization": "Bearer "+token} if token else {})
    with urlopen(Request(base+"/chat/completions", json.dumps(body).encode(), headers), timeout=180) as response:
        text = json.load(response)["choices"][0]["message"]["content"] or ""
    text = re.sub(r"\*[^*]*\*", "", text).replace("\n", " ").strip()
    text = re.sub(rf"^{actor}\s*:\s*", "", text).strip('"“” ')
    return dict(line=text, unknown=[n for n in unknown(layers, text, question) if n != actor])
