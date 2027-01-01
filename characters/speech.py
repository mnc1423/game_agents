"""Tell a local model what one NPC knows, layer by layer, and let it voice them."""
import json
import re
from urllib.request import Request, urlopen

from characters import prompts
from actions import attempting, celebrating, defending, exploring, food, grieving, healer, helping, leisure, lost, market, medicine, money, potion, questing, scarcity, searching, sickness, sleeping, visiting, watching, working
from characters.layers import LONG
from motivation.utility import regard
from simulation.consequences import SOLO
from simulation.events import at
from simulation.helping import profile, remembered
from simulation.knowledge import near, promises
from simulation import absence, chapters, ahead, apologies, attack, celebrations, companions, distance, favors, fear, goals, invitations, letters, noticing, plans, quests, shortage, shouting, theft, visitors
from simulation.memory import KINDS, ago, episodes, impressions, memory_text, recall, retold
from simulation.perception import asleep, nearby, perspective
from world import EVENTS, PROFILES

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
BODY = dict(fatigue="tired", sleepiness="sleepy", pain="in pain", hunger="hungry", illness="sick")
STIRS = {kind: changes for kind, (_, changes) in EVENTS.items()} | dict.fromkeys(("aided", "escorted", "called"), helping.EFFECTS["tended"]) | dict.fromkeys(("mauled", "lost", "attacked"), {"fear": 1}) | {"shouted": shouting.HURT, "accused": {"anger": theft.ANGERS}, "protected": {"gratitude": 25}}
# Minutes a feeling is still put down to what caused it. Fear lasts longer than the others.
LASTS = dict(fear=3*1440)
DOING = dict(sleep="sleeping", rest="resting", study="studying", train="training", eat="eating", gather="gathering food",
             work="working", mine="working in the old mine", dine="eating a bought meal") | {
    market.FOOD: "on a trip to buy food", market.BANDAGES: "on a trip to buy bandages",
    market.MEDICINE: "on a trip to buy medicine", medicine.KIND: "taking medicine",
    market.POTION: "on a trip to buy a healing potion", potion.KIND: "drinking a healing potion",
    visiting.MEET: "listening to the traveler", visiting.TRINKET: "buying a trinket", visiting.JOB: "repairing the bridge", questing.KIND: "out on a quest", celebrating.KIND: "at the festival",
    healer.KIND: "on a trip to the healer", exploring.KIND: "exploring the forest", attempting.KIND: "taking the last step of a goal",
    defending.PREPARE: "preparing the camp's defenses", defending.DEFEND: "defending the camp", defending.HIDE: "hiding",
    defending.FLEE: "running to safety", watching.KIND: "keeping watch", searching.KIND: "searching for someone missing", lost.SHELTER: "sheltering", lost.CALL: "calling for help",
    lost.HOME: "trying to find the way home", lost.FORAGE: "looking for something to eat",
    leisure.FISH: "fishing", leisure.SWIM: "swimming", leisure.DICE: "playing dice", leisure.MUSIC: "making music"}


def degree(value, word):
    return ("very " if value >= 70 else "" if value >= 40 else "a little ") + word


def cause(happened, key, actor):
    """The latest thing that stirred this feeling, in words. A wound says more than the attack it came from."""
    for e in sorted(happened, key=lambda e: e.kind != "mauled") if key == "fear" else happened:
        if e.age < LASTS.get(key, 1440) and STIRS.get(e.kind, {}).get(key, 0) > 0:
            return "since " + KINDS[e.kind][2].format(a="you", b=e.other, fact=retold(actor, e.fact)) + " " + ago(e.age)
    return ""


def bond_text(name, bond, happened=()):
    value = regard(bond)
    past = {e.kind: f"{e.kind} you {ago(e.age)}" for e in reversed(happened) if e.other == name and e.kind in ("betrayed", "rescued")}
    if shield := next((e for e in happened if e.other == name and e.kind == "protected"), None):
        past.setdefault("rescued", f"protected you {ago(shield.age)}")
    if value <= -60 and (slap := next((e for e in happened if e.other == name and e.kind == "struck"), None)):
        past.setdefault("betrayed", f"slapped you {ago(slap.age)}")
    if value <= -60 and "betrayed" in past:
        return prompts.WORDING["resent"].format(name=f"{name}, who {past['betrayed']}")
    if value >= 50 and "rescued" in past:
        return f"{name} is a close friend, who {past['rescued']}."
    return (prompts.WORDING["resent"].format(name=name) if value <= -60 else
            f"You are wary of {name}." if value < -20 else
            f"{name} is a close friend." if value >= 50 else
            f"You like {name}." if value > 20 else f"You have no strong feelings about {name}.")


def span(minutes):
    if minutes < 60:
        return f"{minutes} minutes"
    hours = round(minutes / 30) / 2
    return f"{hours:g} hour{'s' * (hours != 1)}"


def present(db, name):
    """What anyone can see of someone at the same place."""
    looks = " and ".join(helping.signs(profile(db, name)).values())
    return f"{name} is here with you" + (", asleep" if asleep(db, name) else "") + (f", and looks {looks}" if looks else "") + "."


def today(db, actor, minute):
    """What the NPC has done since they last slept, so they need not guess."""
    done, woke = [], None
    for event_id, kind, end, partner in db.execute(f"""
            SELECT event_id,kind,minute,target FROM events WHERE actor=? AND done=1
            AND (kind IN {SOLO} OR kind='quest' OR kind IN {tuple(helping.EFFECTS)} OR kind='idle') AND minute>? AND minute<=? ORDER BY minute,seq
            """, (actor, minute-1440, minute)):
        length = end - int(event_id.rsplit(":", 1)[1])
        if kind == "sleep" or (kind == "rest" and length > sleeping.BREAK_MINUTES):
            done, woke = [], end
        elif kind == potion.KIND:
            if done and done[-1][0] == kind:
                done[-1][2] += 1
            else:
                done.append([kind, partner, 1])
        else:
            if done and done[-1][:2] == [kind, partner]:
                done[-1][2] += length
            else:
                done.append([kind, partner, length])
    # Short stops are not worth a word, apart from hiding.
    told, done = [d for d in done if d[2] >= 30 or d[0] in (potion.KIND, defending.HIDE, fear.BEHIND)], []
    for item in told:
        if done and done[-1][:2] == item[:2]:
            done[-1][2] += item[2]
        else:
            done.append(item)
    verbs = dict(rest="rested", study="studied", train="trained", eat="ate", gather="gathered food",
                 work="worked at the inn", mine="worked in the old mine", dine="ate at the inn", idle="stood around doing nothing") | {
        market.FOOD: "went to town to buy food", market.BANDAGES: "went to town to buy bandages",
        market.MEDICINE: "went to town to buy medicine", medicine.KIND: "took medicine and waited", market.POTION: "went to town to buy a healing potion",
        visiting.MEET: "listened to the traveler", visiting.TRINKET: "bought a trinket", visiting.JOB: "repaired the bridge", questing.KIND: "were out on a quest", celebrating.KIND: "went to the festival",
        healer.KIND: "went to the healer", exploring.KIND: "explored the forest", attempting.KIND: "took the last step of your goal",
        defending.PREPARE: "prepared the camp's defenses", defending.DEFEND: "defended the camp",
        defending.HIDE: "hid from an attack", defending.FLEE: "fled from an attack", watching.KIND: "kept watch at camp", searching.KIND: "searched the forest", lost.SHELTER: "sheltered in the forest", lost.CALL: "called for help",
        lost.HOME: "tried to find the way home", lost.FORAGE: "looked for berries and roots",
        leisure.FISH: "went fishing", leisure.SWIM: "went swimming", leisure.DICE: "played dice", leisure.MUSIC: "made music"}
    parts = [f"drank {potion.count(length)}" if kind == potion.KIND else
             (helping.DONE[kind].format(partner) if kind in helping.DONE else
              verbs[kind] + (f" {'behind' if kind == defending.HIDE else 'with'} {partner}" if partner else "")) + f" for {span(length)}" for kind, partner, length in done]
    if woke is None:
        return ["So far you " + ", then ".join(parts) + "."] if parts else []
    return [f"You woke up {ago(minute-woke)}." + (" Since then you " + ", then ".join(parts) + "." if parts else "")]


def illness_text(a):
    """How long it lasts, what helps and what it stops them doing."""
    ill = a["illness"]
    text = (f"Your illness only passes while you sleep or rest, and would take about {-(-ill//sickness.ASLEEP)} more hours of sleep. "
            f"Care from others helps a little, and a dose of medicine helps as much as {sickness.MEDICINE//sickness.ASLEEP} hours of sleep.")
    if not a.get("medicine"):
        text += " You have no medicine."
    if ill >= sickness.WEAK:
        text += " You are too weak to train, gather, work or walk to town, so you cannot earn coins or buy anything there yourself."
    return text


def hunger_text(a):
    """What eases it and what it does, since rest eases most other things."""
    return ("Only eating eases your hunger. It keeps growing, also while you rest or sleep"
            + (", and now costs you energy and good mood every hour." if a["hunger"] >= food.DRAIN_FROM else "."))


def coins_text(view):
    """What they own, and when it is little, what that rules out and whether they can earn more now."""
    a = view.attributes
    text = f"You have {money.count(a['coins'])}."
    costs = {"a portion of food in town": scarcity.PRICE if a.get("dear") else market.PRICES[market.FOOD], "a meal at the inn": money.PRICE,
             "a roll of bandages": market.PRICES[market.BANDAGES], "a dose of medicine": market.PRICES[market.MEDICINE]}
    if potion.matters(a):
        costs["a healing potion"] = market.PRICES[market.POTION]
    short = [f"{thing} ({cost})" for thing, cost in costs.items() if a["coins"] < cost]
    if short:
        text += f" That is too little for {' or '.join(short)}. A shift at the inn pays {money.count(money.WAGE)}"
        why = "sick" if sickness.weak(view) else "tired or hurt" if working.blocked(view) else None
        text += f", but you are too {why} to work now." if why else "."
    return [text]


def context(db, actor, partner=None):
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
    happened = [e for e in episodes(db, actor, minute) if e.source == "self" and e.subject in (actor, "")]
    stirred = {}
    for k, word in FEELINGS.items():
        if a[k] >= 20:
            stirred.setdefault(cause(happened, k, actor), []).append(degree(a[k], word))
    feelings = [part for why, words in stirred.items()
                for part in ([" and ".join(words) + " " + why] if why else words)]
    if not 35 <= a["mood"] <= 65:
        feelings.append("in a good mood" if a["mood"] > 65 else "in a bad mood")
    if a.get("grief", 0) >= 20:
        feelings.append("grieving")
    feelings += [f"{degree(dull['level'], 'bored')} of {DOING[kind]} after {span(dull['minutes'])} of it in the last day"
                 for kind, dull in sorted(a.get("bored", {}).items(), key=lambda item: -item[1]["level"])]
    body = [degree(a[k], word) + (" but without appetite" if k == "hunger" and not grieving.appetite(a) else "") for k, word in BODY.items() if a.get(k, 0) >= 20]
    if a["health"] < 50:
        body.append("badly hurt")
    if a.get("shaken"):
        feelings.extend(fear.FEELS)
        if a["health"] >= 50:
            body = (body or ["rested"]) + [fear.DOUBT]

    sleeping_now = asleep(db, actor)
    others = [] if sleeping_now else [n for n in nearby(db, view.location) if n != actor]
    here = [present(db, n) for n in others] or ["You are asleep." if sleeping_now else "Nobody else is here."]
    here += noticing.changes(db, view, others)
    count = a["food"]
    away = []
    if count is not None:
        state = "gone" if not count else "short" if count <= food.SHORT else "in stock"
        when = "Food at camp is" if view.location == "camp" else "When you last saw camp, food was"
        away.append(f"{when} {state} ({count} portion{'s' if count != 1 else ''}).")
    away += shortage.described(actor, a, a.get("pacts"))
    away += visitors.described(db, actor, a, minute)
    away += celebrations.described(a, minute)
    away += letters.described(db, actor, a, minute, {n: helping.signs(profile(db, n)) for n in others})
    away += attack.described(db, actor, a, minute)
    if not sleeping_now:
        away += ahead.described(view, len(PROFILES))
        away += fear.described(db, view)
    if not lost.is_lost(view):
        away += fear.haunted(a, minute)
    if a.get("starved") and a["hunger"] < food.DRAIN_FROM:
        away.append(fear.uneasy(a))
    away += theft.described(db, actor, minute)
    if lost.is_lost(view):
        since = absence.missing(db).get("since", minute)
        away.append(f"You fell and lost your way in the deep forest {ago(minute-since)}. You are hurt and do not know the way back. "
                    "Nobody saw it happen.")
    if a.get("absent"):
        for person, last in a["absent"].items():
            fact = retold(actor, last["fact"])
            away.append(fact[0].upper()+fact[1:]+f" {ago(minute-last['minute'])}. You do not know where {person} is now, or if anything is wrong.")
        away.append(f"Beyond the gathering grounds the forest has {len(searching.PARTS)} parts: the " + ", the ".join(searching.PARTS) + ".")
        away += [f"The {place} was searched {ago(minute-when)} and nobody was found." for place, when in a["searched"].items()]
    if a.get("storm"):
        away.append("A storm is raging. The forest, the training ground and the road to town are closed until it passes. "
                    "Camp, the library and the inn stay open, but walking between them leaves you soaked and a little more tired.")
    elif a.get("clouds"):
        away.append("Dark clouds are gathering, but no storm has broken yet and every place is still open. "
                    "If one breaks, the forest, the training ground and the road to town close until it passes.")
    if a["hunger"] >= 40:
        away.append(hunger_text(a) if grieving.appetite(a) else "You are grieving, so you hardly notice your hunger and food has no taste for you.")
    if a.get("illness"):
        away.append(illness_text(a))
    if a.get("illness", 0) >= sickness.VISIBLE or any("nurse" in helping.signs(profile(db, n)) for n in others):
        away.append("This illness can spread to people in the same place.")
    signs = remembered(db, view)
    for memory in view.memories:
        if memory.kind == "whereabouts" and memory.subject not in others:
            if memory.subject in signs:
                looks = " and ".join(signs[memory.subject].values())
                away.append(f"{memory.subject} looked {looks} when you last saw them.")
            away.append(f"You last saw {memory.subject} {at(memory.place)} {ago(minute-memory.minute)}.")
    around = [partner] if partner else others
    recalled = recall(db, actor, minute, 6, lambda e: near(e, around))
    memories = [memory_text(actor, e) for e in recalled]
    for name in ([partner] if partner else view.relationships):
        wrongs = apologies.incidents(db, actor, name, minute)
        memories.extend(item.facts(name, minute) for item in wrongs)
        if apologies.guilt(a, wrongs, minute) >= apologies.WEIGHS:
            memories.append(f"What you did to {name} still weighs on you.")
    patterns = impressions(db, actor, minute)
    known = {m.subject for m in view.memories} | patterns.keys() | {n for e in recalled for n in (e.subject, e.other)}
    bonds = [bond_text(n, view.relationships[n], happened) for n in PROFILES if n in known and n != actor]

    clock = sleeping.hour(minute)
    part = ("night" if sleeping.night(minute) else "morning" if clock < sleeping.NOON
            else "afternoon" if clock < sleeping.EVENING else "evening")
    return {
        "Personality": strong + learned,
        "Goal": goals.described(a, minute),
        "Plan": plans.described(db, actor, minute),
        "Quest": quests.described(db, actor, minute),
        "What changed": chapters.notes(db, actor, minute),
        "Outlook": outlook or ["steady"],
        "Feelings": feelings or ["calm"],
        "Body": body or ["rested and well"],
        "Situation": [f"It is {part}, {clock:02d}:{minute%60:02d}. You are {at(view.location)}.", *here, *away],
        "Coins": coins_text(view),
        "Carrying": [f"You have {a['bandages']} roll{'s' * (a['bandages'] > 1)} of bandages. "
                     "Treating someone's wounds uses one and heals them much more."] * (a.get("bandages", 0) > 0) + [
                     f"You have {a['medicine']} dose{'s' * (a['medicine'] > 1)} of medicine. "
                     "Looking after someone sick uses one and helps them much more."] * (a.get("medicine", 0) > 0) + [
                     f"You have {potion.count(a['potions'])}."] * (a.get("potions", 0) > 0),
        "Today": today(db, actor, minute),
        "Memories": memories or ["nothing important"],
        "Promises": promises(db, actor, minute),
        "Errands and debts": favors.described(db, actor, minute),
        "Keeping away": distance.described(db, actor, minute),
        "Invitations": invitations.described(db, actor, minute, partner),
        "Company": companions.described(db, actor, minute, DOING),
        "Impressions": list(patterns.values()),
        "People": bonds or ["nobody on your mind"],
        "Party": [f"{n} is a party companion. Nothing between you comes to mind."
                  for n in PROFILES if n != actor and n not in known],
        "Decision": [decision_text(db, view)],
        "Others' plans": plans.heard(db, actor, minute),
        "Not known": [f"You do not know where {n} is." for n in PROFILES
                      if n != actor and n not in {m.subject for m in view.memories if m.kind == "whereabouts"}],
    }


def decision_text(db, view):
    row = db.execute(f"SELECT event_id,kind,location,target FROM events WHERE actor=? AND done=0 AND kind IN {SOLO}",
                     (view.actor,)).fetchone()
    if not row:
        return "You have no plans right now."
    saved = db.execute("SELECT value FROM meta WHERE key=?", ("choice:"+view.actor,)).fetchone()
    choice = json.loads(saved[0]) if saved else {}
    cause = choice.get("cause") if choice.get("event_id") == row[0] else None
    if cause == "own":
        partner = f" together with {row[3]}" if row[3] else ""
        return f"You chose {DOING[row[1]]} {at(row[2])}{partner}. Your reason: {choice['reason']}"
    liked = {m.subject: regard(view.relationships[m.subject]) + 10 * view.warmth.get(m.subject, 0)
             for m in view.memories if m.kind == "whereabouts"}
    liked |= dict.fromkeys(view.attributes.get("distance", ()), -100)
    names = " and ".join(n for n, v in liked.items() if (v < 0 if cause == "avoid" else v > 0))
    why = {"avoid": f" to keep away from {names or 'someone'}", "join": f" to be near {names or 'a friend'}",
           "hungry": " because you are hungry", "tired": " because you need rest", "feelings": " because of how you feel", "afraid": " because you are afraid",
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
            "- Asked about a companion listed under Party: you know them, but nothing about them stands out. Say that your own way.\n"
            "- Asked about the past or who hurt you: your Memories are true. Name the person and what they did.\n"
            "- If your notes do not answer it, say you do not know. Never guess, and never invent people, places or events.\n"
            "Keep your own voice. Do not list traits, quote the notes or describe gestures.")


def unknown(layers, text, question=""):
    """People the NPC brings up without having any knowledge of them."""
    facts = json.dumps({key: value for key, value in layers.items() if key not in ("Party", "Not known")}) + question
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
