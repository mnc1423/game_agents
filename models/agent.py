"""Let a local model decide what one NPC does next. Code offers what is possible and nothing more."""
import hashlib
import json
import re
from dataclasses import replace
from threading import local
from urllib.request import Request, urlopen

from characters import prompts
from actions import celebrating, defending, food, healer, lost, market, money, potion, questing, searching, visiting, watching
from actions.helping import AIDS, wanted
from motivation.utility import regard
from motivation.goals import GOALS
from simulation import apologies, attack, distance, favors, fear, goals, plans, quests, shouting, theft
from simulation.clock import Clock
from simulation.events import phrase
from simulation.consequences import AWAKE, SOLO, offered as modules, prospect
from simulation.helping import helpable, needs, profile, requests
from simulation.knowledge import news
from simulation.talking import MAX_LINES, at_limit, partners, promise_actions
from simulation.memory import ago
from simulation.reviews import pending_reason
from simulation.perception import perspective
from characters.speech import DOING, VOICES, at, context, unknown

# Used until the player writes an ambition for the character.
WANTS = {"Wizard": "to understand magic better than anyone, through patient study",
         "Knight": "to be the strongest fighter alive, through hard training",
         "Cleric": "to learn every remedy and keep friends well",
         "Ranger": "to stay quick and sharp, and never sit still for long"}

# Added to the seed when a line has to be said again in other words.
REPHRASE = 1000


def standing(view, name):
    """How they feel about someone, as far as it matters for meeting them."""
    value = regard(view.relationships[name])
    return (", whom you are keeping away from" if name in view.attributes.get("distance", ()) else
            ", whom you resent" if value <= -60 else ", a close friend" if value >= 50 else "")


def company(view, place):
    """Who the NPC sees or last saw at a place, and how they feel about them."""
    notes = []
    for m in view.memories:
        if m.place == place:
            when = "is there now" if place == view.location else f"was there {ago(view.minute-m.minute)}"
            notes.append(f"{m.subject}{standing(view, m.subject)}, {when}")
    for name, plan in view.attributes.get("ahead", {}).items():
        if plan["place"] == place and not any(m.subject == name and m.place == place for m in view.memories):
            notes.append(f"{name}{standing(view, name)}, who planned to be there this {plan['part']}")
    return " (" + "; ".join(notes) + ")" if notes else " (nobody there that you know of)"


def around(view, partner):
    """Who else was last seen at each other place, for deciding on an invitation there."""
    ahead = {name: plan for name, plan in view.attributes.get("ahead", {}).items() if name != partner}
    others = replace(view, memories=[m for m in view.memories if m.subject != partner], attributes=view.attributes | dict(ahead=ahead))
    places = {m.place for m in others.memories} | {plan["place"] for plan in ahead.values()}
    return {place: company(others, place) for place in sorted(places - {view.location})}


def options(db, actor):
    """Every feasible action by ID. Being busy adds the choice to carry on."""
    view = perspective(db, actor)
    busy = db.execute(f"SELECT kind FROM events WHERE actor=? AND done=0 AND kind IN {SOLO}",
                      (actor,)).fetchone()
    found = {}
    if busy and busy[0] == "sleep":
        return {}
    if busy:
        found["stay"] = (f"stay {at(view.location)} and keep {DOING[busy[0]]}{company(view, view.location)}", busy[0], view.location)
    able = prospect(db, actor)
    for kind, module in modules(able).items():
        for action in module.propose(able) if kind not in visiting.JOINT else ():
            if busy and action.place == view.location:
                continue
            when = able.attributes.get("searched", {}).get(action.place) if kind == searching.KIND else None
            looked = f". Already searched {ago(view.minute-when)}, nobody was found" if when is not None else ""
            found[f"{kind}@{action.place}"] = (f"{kind} {at(action.place)}, {prompts.wording(kind, able.attributes)}{looked}{fear.scene(able.attributes, action.place, view.minute)}{company(view, action.place)}", kind, action.place)
    if not busy and not lost.is_lost(view):
        found["wait"] = (prompts.WORDING["wait"].format(place=at(view.location)) + company(view, view.location), None, view.location)
    goal = view.attributes.get("goal")
    if not busy and not lost.is_lost(view) and not view.attributes.get("raid") and goals.can_give_up(goal, view.minute):
        found[goals.GIVE_UP] = (f"give up your goal to {GOALS[goal['key']].aim}. What you have done for it no longer counts", goals.GIVE_UP, view.location)
    if view.attributes.get("raid"):
        found.pop("wait", None)
        for name in attack.can_protect(db, view):
            found["protect@"+name] = (f"stand in front of {name} and fight. {name} will not be hurt, but you will be hurt more", "protect", view.location)
        acting = attack.responses(db)
        for name in attack.can_hide_behind(db, view):
            found[f"{fear.BEHIND}@{name}"] = (f"get behind {name}{', who is fighting' if name in acting else ', who has not decided what to do yet'}. "
                                             f"You will not be hurt as long as {name} fights, but {name} will be hurt more. You decide again in {defending.SLOT} minutes", fear.BEHIND, view.location)
        return found
    if not busy:
        for name, place in fear.shields(db, view).items():
            here = place == view.location
            found[f"{fear.BEHIND}@{name}"] = (f"{'get' if here else 'run to '+name+' '+at(place)+', where you last saw them, and get'} behind {name if here else 'them'} "
                                             f"and stay there for {fear.SLOT} minutes. Being close to someone you trust eases fear{company(view, place)}", fear.BEHIND, place)
    if not busy and not lost.is_lost(view):
        for key, text in distance.offered(db, view).items():
            found[key] = (text, key.split("@")[0], view.location)
    for name in view.relationships:
        if distance.can_ask(db, actor, name, view.minute):
            found[f"{distance.SPACE}@{name}"] = (f"ask {name} to keep away from you for now, and keep away from them too. They answer yes or no", "talk", view.location)
    asked_away = distance.asked(db, actor, view.minute)
    for name in partners(db, actor):
        row = db.execute(f"SELECT kind FROM events WHERE actor=? AND done=0 AND kind IN {AWAKE}", (name,)).fetchone()
        doing = ", " + DOING[row[0]] if row else ""
        apart = (", and asked you to keep away from them " + ago(view.minute-asked_away[name]["asked"]) if name in asked_away else
                 ", and whom you are keeping away from" if name in view.attributes.get("distance", ()) else "")
        found["talk@"+name] = (f"talk with {name}, who is here{doing}{apart}", "talk", view.location)
        item = apologies.available(db, actor, name, view.minute)
        if item and name not in at_limit(db, view.minute):
            found["apologize@"+name] = (f"apologize to {name} for {item.description(name)}", "talk", view.location)
    for name in partners(db, actor) if view.attributes.get("trinkets") and not busy else ():
        found["gift@"+name] = (f"give {name} your trinket as a present", "gift", view.location)
    for name in favors.around(db, actor):
        for move in favors.moves(db, actor, name, view.minute):
            found[f"{move}@{name}"] = (favors.words(db, actor, name, move, view.minute), "talk", view.location)
        if quests.can_ask(db, actor, name, view.minute):
            found[f"{questing.MOVE}@{name}"] = (quests.words(db, actor, name, questing.MOVE, view.minute), "talk", view.location)
    for key, text in ({} if busy else favors.acts(db, actor)).items():
        found[key] = (text, "favor", view.location)
    for name in () if busy else shouting.around(db, view):
        found[f"{shouting.VERB}@{name}"] = (shouting.words(name), shouting.VERB, view.location)
    for name in () if busy else theft.can_steal(db, view):
        found["steal@"+name] = (f"secretly take up to {money.count(watching.TAKES)} from {name}, who is asleep. Nobody would see it", "steal", view.location)
    for name, aids in helpable(db, actor).items():
        for aid in aids:
            found[f"{aid}@{name}"] = (f"offer to {help_text(aid, name)}. They answer yes or no", "talk", view.location)
    for name, aids in requests(db, actor).items():
        for aid in aids:
            key = "ask:"+aid
            found[f"{key}@{name}"] = (meaning(key, name, True, {}), "talk", view.location)
    if not busy:
        plans = promise_actions(db, view)
        if plans and db.execute("""SELECT kind FROM events WHERE actor=? AND done=1 AND kind!='react'
                                   ORDER BY seq DESC LIMIT 1""", (actor,)).fetchone() == ("idle",):
            found.pop("wait")
        for key, place in plans.items():
            action, name, *_ = key.split("@")
            verb, kind = action.split(":")
            if verb == "keep":
                text = f"invite {name} to {phrase(kind)} together {at(place)} as promised"
            elif verb == "look" and kind in AIDS:
                text = f"go to look for {name} {at(place)} to see if they still need help"
            elif verb == "look":
                text = f"go to look for {name} {at(place)} about your promise to {phrase(kind)}"
            else:
                text = f"let go of your promise to {phrase(kind)} with {name} without telling them"
            found[key] = (text, "talk" if verb == "keep" else action, place)
    return found


def help_text(aid, name):
    return prompts.HELP[aid].format(who=name, whose=name+"'s")


def impossible(db, actor):
    """What the NPC cannot do now and why, so a missing option is not a mystery."""
    view = prospect(db, actor)
    blocked = []
    for kind, module in modules(view).items():
        if hasattr(module, "blocked"):
            # Leave out what they have no reason to want.
            if (kind in ("sleep", "take medicine", potion.KIND) or (kind in ("eat", "dine") and view.attributes["hunger"] < food.EAT_FROM)
                    or (kind in (market.BANDAGES, market.MEDICINE) and view.attributes[market.GOODS[kind]] >= market.MOST)):
                continue
            if kind == healer.KIND and not healer.needed(view.attributes):
                continue
            if kind == market.POTION and not potion.matters(view.attributes):
                continue
            if why := module.blocked(view):
                blocked.append(f"{kind}: {why}")
        elif not module.propose(view):
            why = "already fully rested" if kind == "rest" else "too tired or hurt"
            blocked.append(f"{kind}: you are {why}")
    return blocked


def limits(db, actor, chatting=False):
    if perspective(db, actor).attributes.get("raid"):
        return ""
    blocked = impossible(db, actor)
    if not chatting:
        blocked += [f"help {name}, who looks {wanted(them, them['location'])[aid]}: {why}" for name, aid, why in needs(db, actor) if why
                    for them in [profile(db, name)]]
    return "\nNot possible now:\n" + "\n".join(f"- {item}" for item in dict.fromkeys(blocked)) if blocked else ""


def meaning(choice, other, opening, known, a={}):
    """One possible reply in a chat, in plain words."""
    verb, _, plan = choice.partition(":")
    if choice in a.get("favors", ()):
        return a["favors"][choice]
    if verb == "apologize":
        return f"apologize to {other} for " + a["incident"]
    if choice == distance.SPACE:
        return f"ask {other} to keep away from you for now, and keep away from them too"
    if plan == distance.SPACE:
        return f"agree to keep away from {other} for now" if verb == "accept" else f"do not agree to keep away from {other}"
    if plan == "apology":
        return dict(accept="accept the apology", time="ask for time", refuse="refuse the apology")[verb]
    if verb == "tell":
        return f"tell {other} what you know: {known[int(plan)]}"
    if verb == "pact":
        return f"suggest that you and {other} both eat camp food only when very hungry while food is short"
    if plan == "pact":
        return "agree to eat camp food only when very hungry while food is short" if verb == "accept" else "do not agree to eat less"
    if verb == "suspect":
        return f"tell {other} that you suspect {plan} of the theft, without proof"
    if plan == "theft":
        return dict(accuse=f"accuse {other} to their face of the theft, without proof", deny="say that you did not do it",
                    question=f"ask {other} what they know about the theft", account=a.get("account"), evade=f"do not answer {other}'s question",
                    confess="admit that you did it and give back what you still have")[verb]
    if verb == "about":
        return f"ask {other} when they last saw {plan}"
    if plan.startswith("ask:"):
        if verb == "accept":
            return f"agree to stop what you are doing and {help_text(plan[4:], other)}"
        return f"turn down {other}'s request for help"
    if verb == "ask":
        return f"ask {other} to " + prompts.HELP[plan].format(who="you", whose="your")
    if plan in AIDS:
        return {"help": f"offer to {help_text(plan, other)}. They answer yes or no",
                "accept": f"say yes, stop what you are doing and let {other} {prompts.HELP[plan].format(who='you', whose='your')}",
                "refuse": f"say no to {other}'s help and keep talking",
                "leave": f"say no to {other}'s help and end the talk"}[verb]
    if plan:
        kind, place = plan.split("@")
        if kind == celebrating.KIND and a.get("festival", 0) > a.get("minute", 0):
            return {"invite": f"ask {other} to go to the festival in town with you when it opens",
                    "later": f"say you will go to the festival with {other} when it opens",
                    "refuse": f"say no to going to the festival with {other} and keep talking",
                    "leave": f"say no to going to the festival with {other} and end the talk"}[verb]
        together = f"{phrase(kind)} together {at(place)}, {prompts.wording(kind, a)}{fear.scene(a, place, a['minute']) if 'minute' in a else ''}{a.get('around', {}).get(place, '')}"
        return {"invite": f"ask {other} to come and {together}",
                "accept": f"say yes, stop what you are doing and go now to {together}",
                "later": f"say you will {phrase(kind)} together later, but not now",
                "refuse": f"say no to {phrase(kind)} together {at(place)} and keep talking",
                "leave": f"say no to {phrase(kind)} together {at(place)} and end the talk"}[verb]
    return dict(talk=f"start talking with {other}" if opening else f"say something and wait for {other} to answer",
                decline="turn them down, you do not talk now",
                end="say a last thing, then both go on with their day")[verb]


def notes(db, actor, partner=None):
    layers = context(db, actor, partner)
    if not partner:
        layers.pop("Decision")
        if reason := pending_reason(db, actor):
            layers["Just now"] = [reason["fact"]]
    ambition = perspective(db, actor).attributes["ambitions"]
    layers = {"You want": [ambition or WANTS[actor]], **layers}
    facts = "\n".join(f"{name}: {' '.join(items) if items[0].endswith('.') else ', '.join(items)}"
                      for name, items in layers.items() if items)
    return layers, (f"You are {actor}, {VOICES[actor]}.\n"
                    f"Your own notes, the only things you know:\n{facts}\n\n")


# How many decisions a save keeps.
KEPT = 400
# The last request of this thread, so that a decision can be saved with exactly what led to it.
ASKED = local()


def request(model, system, user, schema, base, token, seed, temp, limit):
    ASKED.last = dict(model=model, system=system, user=user, schema=schema, temp=temp, limit=limit)
    if watch := getattr(ASKED, "watch", None):
        watch(ASKED.last)
    body = dict(model=model, temperature=temp, top_p=.9, seed=seed, max_tokens=limit,
                messages=[dict(role="system", content=system), dict(role="user", content=user)],
                response_format=dict(type="json_schema", json_schema=dict(name="decision", strict=True, schema=schema)))
    headers = {"Content-Type": "application/json"} | ({"Authorization": "Bearer "+token} if token else {})
    with urlopen(Request(base+"/chat/completions", json.dumps(body).encode(), headers), timeout=60) as response:
        return json.loads(json.load(response)["choices"][0]["message"]["content"] or "")


def decide(model, db, actor, *, base, token=None, seed=7):
    """One model call. The reply can only name an offered action."""
    layers, opening = notes(db, actor)
    offered = options(db, actor)
    # A fixed shuffle, so the first option listed is not favored.
    order = sorted(offered, key=lambda k: hashlib.sha256(f"{seed}:{actor}:{k}".encode()).digest())
    system = (opening +
              f"{prompts.WORDING['decide']}\n"
              "choice: the ID of what you do next.\n"
              "thought: your honest private reason for exactly that choice in one short sentence, using only your notes.\n"
              "say: what you say aloud about it, in your own voice, under 20 words.")
    user = "What you can do now:\n" + "\n".join(f"- {k}: {offered[k][0]}" for k in order)
    user += limits(db, actor)
    # The model writes the fields in this order. Picking first keeps the reason about the pick, which is not always so the other way round.
    schema = dict(type="object", additionalProperties=False, required=["choice", "thought", "say"], properties=dict(
        choice=dict(type="string", enum=order), thought=dict(type="string", maxLength=220),
        say=dict(type="string", maxLength=160)))
    reply = request(model, system, user, schema, base, token, seed, .6, 160)
    _, kind, place = offered[reply["choice"]]
    said = f"{reply['thought']} {reply['say']}"
    return dict(choice=reply["choice"], kind=kind, place=place, thought=reply["thought"].strip(),
                say=reply["say"].strip(), layers=layers, unknown=[n for n in unknown(layers, said) if n != actor])


def aim(model, db, actor, keys, *, base, token=None, seed=7):
    """What to work toward over the next days. They may also want nothing for now."""
    _, opening = notes(db, actor)
    order = sorted([*keys, "none"], key=lambda k: hashlib.sha256(f"{seed}:{actor}:{k}".encode()).digest())
    system = (opening + "Decide what to work toward over the next days. You can leave a goal for something else at any time and come back to it.\n"
              "choice: the ID of what you pick.\n"
              "thought: your honest private reason for exactly that choice in one short sentence, using only your notes.")
    user = "What you could work toward:\n" + "\n".join(f"- {k}: " + (f"{GOALS[k].aim}. Takes {GOALS[k].needs}" if k != "none" else "nothing in particular for now") for k in order)
    schema = dict(type="object", additionalProperties=False, required=["choice", "thought"], properties=dict(
        choice=dict(type="string", enum=order), thought=dict(type="string", maxLength=220)))
    reply = request(model, system, user, schema, base, token, seed, .6, 120)
    if reply["choice"] not in order:
        raise ValueError("Invalid goal")
    return dict(choice=reply["choice"], thought=reply["thought"].strip())


def intend(model, db, actor, keys, *, base, token=None, seed=7):
    """What to do later today, if anything."""
    _, opening = notes(db, actor)
    order = sorted([*keys, plans.NONE], key=lambda k: hashlib.sha256(f"{seed}:{actor}:{k}".encode()).digest())
    system = (opening + "Decide whether to plan something for later today. You can still change your mind, and nobody knows unless you tell them.\n"
              "choice: the ID of what you pick.\n"
              "thought: your honest private reason for exactly that choice in one short sentence, using only your notes.")
    view = perspective(db, actor)
    user = "What you could plan:\n" + "\n".join(
        f"- {k}: " + ("nothing, see how the day goes" if k == plans.NONE else plans.words(k) + company(view, k.split("@")[1].split(":")[0]).replace(" (nobody there that you know of)", "")) for k in order)
    schema = dict(type="object", additionalProperties=False, required=["choice", "thought"], properties=dict(
        choice=dict(type="string", enum=order), thought=dict(type="string", maxLength=220)))
    reply = request(model, system, user, schema, base, token, seed, .6, 120)
    if reply["choice"] not in order:
        raise ValueError("Invalid plan")
    return dict(choice=reply["choice"], thought=reply["thought"].strip())


def stance(model, db, actor, key, *, base, token=None, seed=7):
    """Whether they keep away from someone from now on, asked on its own instead of among the things to do."""
    _, opening = notes(db, actor)
    verb, other = key.split("@")
    # The IDs mean the same whether it is about starting or ending. Yes and no take turns at coming first.
    changed, same = ("apart", "together") if verb == distance.QUIET else ("together", "apart")
    words = {changed: distance.offered(db, perspective(db, actor))[key],
             same: f"do not keep away from {other}" if verb == distance.QUIET else f"go on keeping away from {other}"}
    order = sorted(words, key=lambda k: hashlib.sha256(f"{seed}:{actor}:{other}:{k}".encode()).digest())
    system = (opening + f"Decide whether you keep away from {other}. This is not about what you do next.\n"
              "choice: the ID of what you pick.\n"
              "thought: your honest private reason for exactly that choice in one short sentence, using only your notes.")
    user = "What you can decide:\n" + "\n".join(f"- {k}: {words[k]}" for k in order)
    schema = dict(type="object", additionalProperties=False, required=["choice", "thought"], properties=dict(
        choice=dict(type="string", enum=order), thought=dict(type="string", maxLength=220)))
    reply = request(model, system, user, schema, base, token, seed, .6, 120)
    if reply["choice"] not in order:
        raise ValueError("Invalid stance")
    return dict(choice=reply["choice"], changes=reply["choice"] == changed, thought=reply["thought"].strip())


def muster(model, db, actor, coming, missing, *, base, token=None, seed=7):
    """The party is about to leave. Whether this NPC still goes, now that they know who is there."""
    _, opening = notes(db, actor)
    system = (opening + quests.going(db, actor, coming, missing) + "\nDecide whether you go.\n"
              "choice: the ID of what you pick.\n"
              "thought: your honest private reason for exactly that choice in one short sentence, using only your notes.")
    options = {quests.GO: "set out with them", quests.STAY: "stay behind. They know that you had agreed to come"}
    return party_choice(model, actor, system, options, base, token, seed)


def moment(model, db, actor, scene, choices, options, *, base, token=None, seed=7):
    _, opening = notes(db, actor)
    said = " ".join(f"{n} {quests.action(c)}." for n, c in choices.items())
    system = (opening + f"Halfway through the quest: {scene.replace(actor, 'you')} {said}".rstrip() + "\nDecide what you do.\n"
              "choice: the ID of what you pick.\n"
              "thought: your honest private reason for exactly that choice in one short sentence, using only your notes.")
    return party_choice(model, actor, system, options, base, token, seed)


def invite(model, db, actor, offer, options, *, base, token=None, seed=7):
    _, opening = notes(db, actor)
    system = (opening + offer + "\nDecide how you answer the innkeeper.\n"
              "choice: the ID of your answer.\n"
              "thought: your honest private reason for exactly that choice in one short sentence, using only your notes.\n"
              "say: one short line to the innkeeper in your own voice giving that answer.")
    return party_choice(model, actor, system, options, base, token, seed, spoken=True)


def recall(model, db, actor, question, options, *, base, token=None, seed=7):
    _, opening = notes(db, actor)
    system = (opening.rstrip() + "\nNews: " + question + "\n\nDecide what you do.\n"
              "choice: the ID of your choice.\n"
              "thought: your honest private reason for exactly that choice in one short sentence, using only your notes.\n"
              "say: one short line in your own voice to the one who brought the news.")
    return party_choice(model, actor, system, options, base, token, seed, spoken=True)


def reference(model, db, actor, question, options, *, base, token=None, seed=7):
    _, opening = notes(db, actor)
    system = (opening + question + "\nDecide how you answer the innkeeper.\n"
              "choice: the ID of your answer.\n"
              "thought: your honest private reason for exactly that choice in one short sentence, using only your notes.\n"
              "say: one short line to the innkeeper in your own voice giving that answer.")
    return party_choice(model, actor, system, options, base, token, seed, spoken=True)


def party_choice(model, actor, system, options, base, token, seed, spoken=False):
    order = sorted(options, key=lambda k: hashlib.sha256(f"{seed}:{actor}:{k}".encode()).digest())
    schema = dict(type="object", additionalProperties=False, required=["choice", "thought"], properties=dict(
        choice=dict(type="string", enum=order), thought=dict(type="string", maxLength=220)))
    if spoken:
        schema["required"].append("say")
        schema["properties"]["say"] = dict(type="string", maxLength=160)
    reply = request(model, system, "Choices:\n" + "\n".join(f"- {k}: {options[k]}" for k in order), schema, base, token, seed, .6, 180 if spoken else 120)
    if spoken and (not all(isinstance(reply[k], str) and reply[k].strip() for k in schema["required"]) or len(reply["say"]) > 160):
        raise ValueError("Invalid line")
    if reply["choice"] not in order:
        raise ValueError("Invalid answer")
    return {k: reply[k].strip() for k in schema["required"]}


def same_words(a, b):
    return re.findall(r"\w+", a.lower()) == re.findall(r"\w+", b.lower())


def turn(model, db, actor, other, lines, choices, reason="", *, base, token=None, seed=7):
    """One line of a chat. The reason is why this NPC came over, known only to them."""
    layers, opening = notes(db, actor, other)
    first = lines[0][0] if lines else actor
    second = other if first == actor else actor
    system = (opening + f"{first} came up to {second}. Only the words spoken aloud are shared.\n"
              + (f"Why you came over: {reason}\n" if reason else "") +
              "thought: your honest private reason in one short sentence.\n"
              "choice: one of the choices below.\n"
              f"say: your exact words to {other}, in your own voice, under 25 words, using only your notes and what was said. Do not repeat a line already spoken.\n"
              f"feeling: how this chat makes you feel about {other} (closer, same, further).")
    words = "\n".join(f'{name}: "{say}"' for name, say in lines) or "Nothing has been said yet."
    # Neither choice is always listed first.
    choices = sorted(choices, key=lambda k: hashlib.sha256(f"{seed}:{k}".encode()).digest())
    minute = Clock(db).minute
    known, mine = news(db, actor, other, minute), perspective(db, actor).attributes | dict(minute=minute, account=theft.knows(db, actor, minute))
    mine["around"] = around(perspective(db, actor), other)
    if "apologize" in choices:
        mine["incident"] = apologies.available(db, actor, other, minute).description(other)
    settling = favors.ours(choices)
    mine["favors"] = {c: favors.words(db, actor, other, c, minute) for c in choices if settling or c.partition(":")[0] in favors.MOVES}
    mine["favors"] |= {c: quests.words(db, actor, other, c, minute) for c in choices if quests.ours(choices) or c == questing.MOVE}
    if question := quests.asked(db, actor, other, choices, minute):
        words += "\n" + question
    if "accept:apology" in choices:
        item = apologies.available(db, other, actor, minute)
        words += f"\n{other} apologized for {item.description('you')} ({ago(minute-item.when)})."
    if "accept:space" in choices:
        words += f"\n{other} asked you to keep away from them for now."
    if asked := favors.request(db, actor, other):
        words += "\n" + asked
    user = words + f"\nThis is line {len(lines)+1} of at most {MAX_LINES}.\nChoices:\n" + "\n".join(f"- {k}: {meaning(k, other, not lines, known, mine)}" for k in choices) + limits(db, actor, chatting=True)
    feelings = ["closer", "same", "further"]
    fields = dict(thought=dict(type="string", maxLength=220), choice=dict(type="string", enum=choices),
                  say=dict(type="string"), feeling=dict(type="string", enum=feelings))
    schema = dict(type="object", additionalProperties=False, required=list(fields), properties=fields)
    reply = request(model, system, user, schema, base, token, seed, .7, 180)
    if any(name == actor and same_words(say, reply["say"]) for name, say in lines):
        # They said exactly this before. One more try, and that one counts.
        reply = request(model, system, user, schema, base, token, seed+REPHRASE, .7, 180)
    result = {k: str.strip(reply[k]) for k in fields}
    if not result["say"] or result["choice"] not in choices or result["feeling"] not in feelings:
        raise ValueError("Invalid turn")
    text = result["thought"] + " " + result["say"]
    return dict(**result, unknown=[n for n in unknown(layers, text, words) if n != actor])


def record(db, minute, actor, kind, asked, result):
    """Keep what the model was given with what it answered, so that it can be looked at and asked again."""
    db.execute("INSERT INTO decisions(minute,actor,kind,asked,result) VALUES (?,?,?,?,?)",
               (minute, actor, kind, json.dumps(asked), json.dumps({k: result.get(k) for k in ("choice", "thought", "say", "unknown")})))
    db.execute("DELETE FROM decisions WHERE id <= (SELECT max(id) FROM decisions)-?", (KEPT,))


class Mind:
    """Decides for every NPC with one model. After a failure the scores take over for the rest of the run."""

    def __init__(self, model, base, token=None, key=None, label=None, watch=None):
        # watch(minute, actor, kind, asked, result) hears of every question when it is asked, without a result, and when it is answered.
        self.watch = watch
        self.model, self.base, self.token = model, base, token
        # Every model is served under the same name, so a saved decision needs these to find the right one again.
        self.source = dict(key=key, label=label or model)
        self.calls = 0
        self.failed = False

    def __call__(self, db, actor):
        return self.ask(decide, db, actor, "")

    def aim(self, db, actor, keys):
        return self.ask(aim, db, actor, ":goal", keys)

    def intend(self, db, actor, keys):
        return self.ask(intend, db, actor, ":plan", keys)

    def recall(self, db, actor, question, options):
        return self.ask(recall, db, actor, ":recall", question, options)

    def reference(self, db, actor, question, options):
        return self.ask(reference, db, actor, ":reference", question, options)

    def invite(self, db, actor, offer, options):
        return self.ask(invite, db, actor, ":invite", offer, options)

    def moment(self, db, actor, scene, choices, options):
        return self.ask(moment, db, actor, ":moment", scene, choices, options)

    def muster(self, db, actor, coming, missing):
        return self.ask(muster, db, actor, ":muster"+str(len(coming)), coming, missing)

    def turn(self, db, actor, other, lines, choices, reason=""):
        return self.ask(turn, db, actor, f":{other}:{len(lines)}", other, lines, choices, reason)

    def ask(self, fn, db, actor, suffix, *args):
        if self.failed:
            return None
        save, = db.execute("SELECT value FROM meta WHERE key='seed'").fetchone()
        key = f"{save}:{actor}:{Clock(db).minute}{suffix}"
        seed = int(hashlib.sha256(key.encode()).hexdigest()[:7], 16)
        for attempt in range(2):
            self.calls += 1
            ASKED.last = None
            minute = Clock(db).minute
            tell = lambda asked, result=None: self.watch and self.watch(minute, actor, fn.__name__, asked | self.source, result)
            ASKED.watch = tell
            try:
                result = fn(self.model, db, actor, *args, base=self.base, token=self.token, seed=seed+attempt)
                if ASKED.last:
                    record(db, minute, actor, fn.__name__, ASKED.last | self.source, result)
                    tell(ASKED.last, result)
                return result
            except (ValueError, KeyError, IndexError, TypeError):
                continue
            except OSError:
                break
            finally:
                ASKED.watch = None
        self.failed = True
        return None
