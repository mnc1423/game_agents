"""Choose company and answer in character without a model."""
import hashlib

from actions import celebrating, money, potion, questing, sleeping
from actions.helping import AIDS, HEALER
from motivation.utility import Score, celebrate, defend, frightened, hide, liking, regard, SAME, score
from .consequences import offered, prospect
from .events import at, phrase
from .helping import helpable, requests
from .knowledge import untold
from .memory import KINDS, retold
from . import apologies, attack, distance, favors, fear, quests, shouting, theft
from .talking import partners, promise_actions


# What holds them back from someone they keep away from, or who asked them to.
APART = 60


def need_for(a, aid):
    hurt = max(100-a["health"], a["pain"])
    return {"tend": hurt, "bring": max(hurt, a.get("illness", 0)), "fetch": max(hurt, a.get("illness", 0)), "nurse": a.get("illness", 0), "comfort": a.get("grief", 0), "buy": a["hunger"]}.get(
        aid, max(a["fatigue"], a["hunger"]))


def tired(a):
    return max(a.get("illness", 0), a["fatigue"], a["sleepiness"], 100-a["energy"], 100-a["health"])


def asking(view, other, aid):
    a = view.attributes
    return dict(need=need_for(a, aid), exhaustion=-3*max(0, a["fatigue"]-70), trust=round(.5*view.relationships[other]["trust"]), pride=-round(.65*a["pride"]),
                trouble=-10 if aid in HEALER else 0)


def promise_scores(db, view, here):
    choices = promise_actions(db, view, here)
    if not choices:
        return []
    values = appeal(view)
    a = view.attributes
    found = []
    for key, place in choices.items():
        action, other, *_ = key.split("@")
        verb, kind = action.split(":")
        if verb == "look" and kind in AIDS:
            parts = dict(care=round(.75*a["compassion"]), need=30 if kind in ("tend", "nurse") else 21,
                         company=round(.22*regard(view.relationships[other])), tired=-round(.55*tired(a)))
            found.append(Score(key, sum(parts.values()), parts, place))
            continue
        fit = max((v for k, v in values.items() if k.startswith(kind+"@")), default=0)
        if verb == "keep":
            fit = values[kind+"@"+place]
        parts = dict(fit=fit, company=round(.35*regard(view.relationships[other])),
                     loyalty=round(.15*a.get("loyalty", 50)), duty=round(.15*a["duty"]))
        if verb == "drop":
            parts = dict(misfit=60-fit, dislike=-parts["company"], loyalty=-parts["loyalty"], duty=-parts["duty"])
        found.append(Score(key, sum(parts.values()), parts, place))
    return found


def tired_penalty(wear):
    return round(.2*wear + 3*max(0, wear-45))


def bonded(view, other):
    return regard(view.relationships[other])


def scores(db, view):
    """Chats keep their limits. Help has its own, so earlier chats never block it."""
    if view.attributes.get("raid"):
        found = []
        for other in attack.can_protect(db, view):
            parts = defend(view.attributes) | dict(bond=.35*bonded(view, other), care=.4*view.attributes["compassion"]-20)
            parts = {k: round(v) for k, v in parts.items()}
            found.append(Score("protect@"+other, sum(parts.values()), parts))
        fighting = attack.responses(db)
        for other in attack.can_hide_behind(db, view):
            if other in fighting and bonded(view, other) > 0:
                parts = {k: round(v) for k, v in (hide(view.attributes) | dict(bond=.35*bonded(view, other), pride=-.2*view.attributes["pride"])).items()}
                found.append(Score(f"{fear.BEHIND}@{other}", sum(parts.values()), parts))
        return found
    here = partners(db, view.actor, limit_listeners=True, view=view)
    aids = helpable(db, view.actor)
    asks = requests(db, view.actor)
    a = view.attributes
    wear = tired(a)
    penalty = tired_penalty(wear)
    found = promise_scores(db, view, here)
    for other in dict.fromkeys([*here, *aids, *asks]):
        bond = regard(view.relationships[other])
        common = dict(company=round(bond*.22), tired=-penalty)
        if other in here:
            item = apologies.available(db, view.actor, other, view.minute)
            if item and (parts := apologies.motive(view, other, item)):
                parts["tired"] = -penalty
                found.append(Score("apologize@"+other, sum(parts.values()), parts))
            talk = dict(common, sociability=round(.88*a["sociability"]), lonely=round(.55*a["loneliness"]))
            if liked := max(0, *(liking(view, other, kind) for kind in SAME)) // 2:
                talk["liking"] = liked
            if a.get("absent"):
                talk["worry"] = 20
            found.append(Score("talk@"+other, sum(talk.values()), talk))
        for aid in asks.get(other, ()):
            parts = asking(view, other, aid)
            found.append(Score(f"ask:{aid}@{other}", sum(parts.values()), parts))
        for aid in aids.get(other, ()):
            parts = dict(common, need=32 if aid in ("tend", "nurse") else 23, care=round(.75*a["compassion"]))
            if apologies.incidents(db, view.actor, other, view.minute):
                parts["amends"] = 12
            if aid in ("tend", "nurse"):
                # Sleepiness alone need not stop someone from treating a wound or an illness.
                parts["tired"] = -tired_penalty(max(a["fatigue"], 100-a["energy"], 100-a["health"]))
            if aid in HEALER:
                parts["trouble"] = -5
            if aid == "buy":
                parts["price"] = -max(0, money.SAVINGS-a["coins"])
            found.append(Score(aid+"@"+other, sum(parts.values()), parts))
    for other, place in fear.shields(db, view).items():
        if bonded(view, other) > 0:
            parts = dict(fear=round(potion.FEAR_WEIGHT*frightened(a)), company=round(.4*bonded(view, other)), pride=-round(.3*a["pride"]))
            found.append(Score(f"{fear.BEHIND}@{other}", sum(parts.values()), parts, place))
    for other in here if a.get("trinkets") else ():
        parts = dict(company=round(.6*bonded(view, other)), care=round(.4*a["compassion"]), sociability=round(.3*a["sociability"]))
        found.append(Score("gift@"+other, sum(parts.values()), parts))
    for other in shouting.around(db, view):
        parts = shouting.motive(view, other, bonded(view, other))
        found.append(Score(f"{shouting.VERB}@{other}", sum(parts.values()), parts))
    for other in theft.can_steal(db, view):
        parts = dict(need=round(.5*a["hunger"]) + 40, conscience=-a["duty"]-a["compassion"], company=-round(bonded(view, other)*.2))
        found.append(Score("steal@"+other, sum(parts.values()), parts))
    for choice, parts in (*favors.scores(db, view), *quests.scores(db, view)):
        parts = {k: round(v) for k, v in parts.items() if round(v)}
        found.append(Score(choice, sum(parts.values()), parts))
    for other in view.relationships:
        if bonded(view, other) < 0 and distance.can_ask(db, view.actor, other, view.minute):
            parts = distance.motive(view, other)
            found.append(Score(f"{distance.SPACE}@{other}", sum(parts.values()), parts))
    for i, option in enumerate(found):
        # Making amends and settling debts can still be worth it. Someone in need is still helped by whoever was sent away.
        verb, other, *_ = option.kind.split("@")
        apart = other in a.get("distance", ()) and verb not in (distance.SPACE, shouting.VERB) and not verb.startswith("drop:")
        unwanted = other in a.get("unwanted", ()) and verb not in AIDS and verb not in favors.ACTS and not verb.startswith("drop:")
        if apart or unwanted:
            found[i] = Score(option.kind, option.total-APART, dict(option.parts, distance=-APART), option.place)
    if sleeping.night(view.minute):
        for i, option in enumerate(found):
            if option.kind.startswith(("talk@", "apologize@", "look:")):
                found[i] = Score(option.kind, option.total-sleeping.NIGHT_COST,
                                 dict(option.parts, night=-sleeping.NIGHT_COST), option.place)
    return found


def concern(other, aid):
    return other + dict(tend=" looks hurt.", nurse=" looks sick.", comfort=" looks downcast.", bring=" needs the healer.", fetch=" needs the healer.").get(aid, " could use a meal.")


def pick(view, choice):
    kind, other, *_ = choice.split("@")
    verb, _, plan = kind.partition(":")
    if verb == "ask":
        why = dict(tend="I need help with my wounds.", nurse="I feel too ill to manage alone.", comfort="I don't want to be alone with this.", bring="I need the healer, and help to get there.", fetch="I need the healer to come to me.").get(plan, "I could use a meal.")
    elif verb in (*favors.MOVES, *favors.ACTS):
        why = favors.reason(kind, other)
    elif kind == questing.MOVE:
        why = "I cannot do that quest alone."
    elif verb == distance.SPACE:
        why = f"I don't want {other} near me."
    elif verb == "apologize":
        why = f"I owe {other} an apology."
    elif verb == "protect":
        why = f"Nobody touches {other}."
    elif kind == fear.BEHIND:
        why = f"I feel safer behind {other}."
    elif verb == "gift":
        why = f"This made me think of {other}."
    elif verb == shouting.VERB:
        why = f"I have had enough of {other}." if bonded(view, other) < 0 else "I cannot hold it in any longer."
    elif verb == "steal":
        why = "I need the coins more than they do."
    elif verb == "drop":
        why = f"I don't feel like {(plan.replace("buy", "buying") if plan.startswith("buy ") else {"train": "training", "dine": "dining", "repair bridge": "repairing the bridge",
               "prepare defenses": "preparing defenses", "meet traveler": "meeting the traveler", "attend festival": "going to the festival", "explore": "exploring", "swim": "swimming", "play dice": "playing dice", "make music": "making music"}.get(plan, plan + "ing"))} with {other} any more."
    elif verb == "look" and plan in AIDS:
        why = f"I want to see if {other} still needs help."
    elif verb in ("keep", "look"):
        why = f"We said we'd {phrase(plan)} together."
    elif kind in AIDS:
        why = concern(other, kind)
    elif view.attributes["loneliness"] >= 20:
        why = "I'm lonely."
    elif regard(view.relationships[other]) >= 30:
        why = f"I like spending time with {other}."
    else:
        why = "I'd like some company."
    return dict(kind=kind, choice=choice, thought=why)


def appeal(view):
    """How much each possible plan suits me if I stop now."""
    return {f"{action.kind}@{action.place}": score(view, action, ()).total
            for module in offered(view).values() for action in module.propose(view)}


def wish(a):
    """How much someone looks forward to a festival."""
    return sum(celebrate(a).values())


def answer(view, other, choices, bond, roll):
    a = view.attributes
    no = next(c for c in choices if c.startswith("refuse:"))
    plan = no[7:]
    yes = "accept:"+plan
    if plan.startswith("ask:"):
        if yes in choices and a["compassion"] + .4*bond - .7*tired(a) >= 25 + roll%21:
            return yes, "I can spare the time to help."
        return no, "I can't help right now."
    if bond <= -40:
        return no, "I don't trust them."
    if "@" in plan and not plan.startswith("ask:"):
        place = plan.split("@")[1]
        if who := (next((m.subject for m in view.memories if m.kind == "whereabouts" and m.place == place and m.subject in a.get("distance", ())), None)
                or next((n for n, p in a.get("ahead", {}).items() if p["place"] == place and p["begins"] < view.minute+120 and n in a.get("distance", ())), None)):
            later = "later:"+plan
            return (later if later in choices and bond >= 0 else no), f"{who} may be there."
    if plan in AIDS:
        need = need_for(a, plan)
        if yes not in choices or a["pride"] > need*.6 + bond*.3 + roll%31:
            return no, "I'd rather manage on my own."
        return yes, "I could use the help."
    kind = plan.split("@")[0]
    if kind != "rest" and tired(a) >= 65:
        return no, "I'm too tired for that."
    value, liked = appeal(view).get(plan, 0), liking(view, other, kind)
    if yes in choices and value >= 20 and value + liked + bond*.3 + a["sociability"]*.1 >= 32 + roll%17:
        return yes, f"I like to {phrase(kind)} with them." if liked >= 2 else f"I'd like to {phrase(kind)} with them."
    if kind == celebrating.KIND and yes not in choices and celebrating.ahead(view):
        if "later:"+plan in choices and wish(a) + bond*.3 >= 30 + roll%21:
            return "later:"+plan, "I'd like to go with them."
        return no, "I don't want to go with them."
    if "later:"+plan in choices and bond >= 0 and value >= 20 and roll%2:
        return "later:"+plan, f"I'd rather {phrase(kind)} another time."
    return no, f"I don't like to {phrase(kind)} with them." if liked <= -2 else f"I don't want to {phrase(kind)}."


def decide(view, other, choices, count, roll, reason):
    a = view.attributes
    bond = regard(view.relationships[other])
    if any(c.startswith("refuse:") for c in choices) and "refuse:pact" not in choices:
        return answer(view, other, choices, bond, roll)
    if len(choices) == 1 and choices[0].startswith("invite:"):
        return choices[0], reason or "I'd like company."
    asks = [c for c in choices if c.startswith("ask:")]
    if asks:
        def urgency(choice):
            return sum(asking(view, other, choice[4:]).values())
        best_ask = max(asks, key=urgency)
        if len(choices) == 1 or urgency(best_ask) >= 40 + roll%20:
            return best_ask, "I could use some help."
    tell = next((c for c in choices if c.startswith("tell:")), None)
    if tell and len(choices) == 2 and "talk" in choices:
        return tell, "They need to know what I saw."
    if "account:theft" in choices:
        if "confess:theft" in choices and bond > -20 and a["duty"] + a["compassion"] >= 25 + roll%51:
            return "confess:theft", "I cannot lie about this."
        if bond <= -40:
            return "evade:theft", "I owe them no answer."
        return "account:theft", "They may as well hear it from me."
    if "deny:theft" in choices:
        if "confess:theft" in choices and a["duty"] + a["compassion"] >= 25 + roll%51:
            return "confess:theft", "I cannot lie about this."
        return "deny:theft", "I'm not the thief." if "confess:theft" not in choices else "They cannot prove it."
    if "confess:theft" in choices and bond > -20 and a["duty"] + a["compassion"] >= 50 + roll%51:
        return "confess:theft", "It weighs on me."
    if "accuse:theft" in choices and bond <= -20 and a["pride"] + a["courage"] >= 40 + roll%41:
        return "accuse:theft", "Who else would do it?"
    blamed = [c for c in choices if c.startswith("suspect:") and bonded(view, c[8:]) <= -20]
    if blamed and bond > -20:
        return min(blamed, key=lambda c: bonded(view, c[8:])), "I never trusted them."
    if "question:theft" in choices and bond > -40 and count < 3 and roll%2:
        return "question:theft", "They may have seen something."
    if "accept:pact" in choices:
        if a["compassion"] + a["duty"] + .4*bond - .4*a["hunger"] >= 20 + roll%31:
            return "accept:pact", "That seems fair to everyone."
        return "refuse:pact", "I eat when I need to."
    if "decline" in choices:
        if tired(a) >= 70:
            return "decline", "I'm worn out."
        if bond <= -40 or a["sociability"] + a["loneliness"] + bond < roll%30:
            return "decline", "I want to be alone."
    if bond > -40 and (about := next((c for c in choices if c.startswith("about:")), None)):
        return about, f"I am worried about {about[6:]}."
    if "pact:food" in choices and bond > -20 and a["compassion"] + a["duty"] >= 30 + roll%41:
        return "pact:food", "There is too little food for everyone."
    party = f"invite:{celebrating.KIND}@{celebrating.PLACE}"
    if party in choices and celebrating.ahead(view) and bond > 0 and wish(a) + bond*.3 >= 35 + roll%31:
        return party, f"I'd like to go to the festival with {other}."
    invites = [c for c in choices if c.startswith("invite:")]
    if "end" in choices and (count >= 3 or roll%3 or tired(a) >= 50 or not invites):
        return "end", "That's enough conversation for now."
    help_choice = next((c for c in choices if c.startswith("help:")), None)
    if help_choice and (len(choices) == 1 or a["compassion"] + bond*.2 > 30 + tired(a)*.4):
        return help_choice, concern(other, help_choice[5:])
    if tell and bond >= 0 and roll%100 < a["sociability"] + 20:
        return tell, "I want to pass this on."
    if invites and bond >= -10 and roll%100 < 15 + a["sociability"]*.6 + bond*.4:
        values = {plan: value + liking(view, other, plan.split("@")[0]) for plan, value in appeal(view).items()}
        best = max(invites, key=lambda c: values.get(c[7:], 0))
        if values.get(best[7:], 0) >= 24:
            return best, "I'd like company while I " + phrase(best[7:].split("@")[0]) + "."
    if "end" in choices:
        return "end", "I'll let them get on with their day."
    if "talk" in choices:
        return "talk", reason if not count and reason else "I'd like to chat."
    choice = choices[0]
    verb = choice.partition(":")[0]
    why = dict(accept="I'd like that.", later="I'd rather wait.", decline="I'd like some quiet.",
               invite="I'd like company.", tell="I want to share this.")
    return choice, why.get(verb, "I want to help.")


def moment(db, actor, options):
    from .happenings import roll
    view = prospect(db, actor)
    a = view.attributes
    risk = a["fear"] + 100-a["health"]
    scores = {"press": (.5*a["courage"] + .5*a["duty"] - .4*risk, "I want to finish this."),
              "careful": (12 + .6*a["caution"] + .25*risk, "I could get hurt here."),
              "back": (10 + risk + .4*a["caution"] - .3*a["duty"], "I want to get home alive.")}
    for choice in options:
        if choice.startswith("protect@"):
            other = choice[8:]
            scores[choice] = (19 + .5*a["duty"] + .4*regard(view.relationships[other]) - .3*risk, f"I want {other} to get home safe.")
    pick = max(options, key=lambda c: scores[c][0] + roll(db, "moment", view.minute, actor, c)%26)
    return dict(choice=pick, thought=scores[pick][1])


def muster(db, actor, coming, group):
    """Whether someone sets out with the party, without a model."""
    seed, = db.execute("SELECT value FROM meta WHERE key='seed'").fetchone()
    view = prospect(db, actor)
    return quests.decide(db, view, coming, hashlib.sha256(f"{seed}:muster:{view.minute}:{actor}".encode()).digest()[0])


def turn(db, speaker, listener, spoken, choices, reason=""):
    view = prospect(db, speaker)
    seed, = db.execute("SELECT value FROM meta WHERE key='seed'").fetchone()
    key = f"{seed}:chat:{view.minute}:{speaker}:{listener}:{len(spoken)}"
    roll, variant, mood = hashlib.sha256(key.encode()).digest()[:3]
    if "accept:apology" in choices:
        item = apologies.available(db, listener, speaker, view.minute)
        choice, thought = apologies.answer(view, listener, item, roll)
        return dict(choice=choice, thought=thought, say=apologies.VOICE[speaker][choice.split(":")[0]], feeling="same")
    if "accept:space" in choices:
        choice, thought = distance.answer(view, listener, roll)
        return dict(choice=choice, thought=thought, say=distance.say(speaker, choice), feeling="same")
    if distance.SPACE in choices:
        if len(choices) == 1 or listener in view.attributes.get("distance", ()):
            return dict(choice=distance.SPACE, thought=reason or f"I don't want {listener} near me.", say=distance.say(speaker, distance.SPACE), feeling="same")
        choices = [c for c in choices if c != distance.SPACE]
    if quests.ours(choices):
        choice, thought = quests.answer(db, view, listener, choices, roll)
        return dict(choice=choice, thought=thought, say=quests.say(speaker, choice), feeling="same")
    if choices == [questing.MOVE]:
        return dict(choice=questing.MOVE, thought=reason or "I cannot do that quest alone.", say=quests.say(speaker, questing.MOVE), feeling="same")
    if favors.ours(choices):
        choice, thought = favors.answer(view, listener, choices, roll)
        return dict(choice=choice, thought=thought, say=favors.say(speaker, choice), feeling="same")
    if len(choices) == 1 and choices[0].partition(":")[0] in favors.MOVES:
        return dict(choice=choices[0], thought=reason or favors.reason(choices[0], listener), say=favors.say(speaker, choices[0]), feeling="same")
    # Whoever wants something comes over to ask for it, so it does not come up in passing.
    choices = [c for c in choices if c.partition(":")[0] not in favors.MOVES and c != questing.MOVE]
    if "apologize" in choices:
        item = apologies.available(db, speaker, listener, view.minute)
        parts = apologies.motive(view, listener, item)
        if len(choices) == 1 or parts and sum(parts.values()) >= 45 + roll%21:
            words = apologies.VOICE[speaker]["apologize"].format(item.description("you"))
            return dict(choice="apologize", thought="I was wrong.", say=words, feeling="same")
        choices = [c for c in choices if c != "apologize"]
    choice, thought = decide(view, listener, choices, len(spoken), roll, reason)
    verb, _, plan = choice.partition(":")
    words = None
    if verb == "ask":
        words = PLEA[speaker][plan]
    elif plan.startswith("ask:"):
        words = PLEA[speaker]["no" if verb == "refuse" else "yes"]
    elif verb == "tell":
        item = next(e for e in untold(db, speaker, listener, view.minute) if e.id == int(plan))
        source = item.source[5:] + " told me " if item.source.startswith("told:") else ""
        words = retold(speaker, KINDS[item.kind][2].format(a=item.subject, b=item.other, fact=item.fact) if item.kind == "returned" else item.fact, "I")
        if source:
            words = retold(item.source[5:], words, "they")
        plan, words = source + words.rstrip(".") + ".", None
        plan = plan[0].upper() + plan[1:]
    elif verb == "help":
        verb = plan
    elif "@" in plan:
        kind, place = plan.split("@")
        plan = phrase(kind) + " " + at(place)
    if verb == "talk" and spoken:
        verb = "reply"
    if verb in THEFT[speaker]:
        words = THEFT[speaker][verb].format(plan)
    if verb == "account" and view.attributes.get("solved"):
        fact = theft.answer(db, speaker, theft.known(db, speaker, view.minute)[0])[1]
        words = retold(speaker, fact[0].upper()+fact[1:].rstrip(".")+".", "I")
    if plan == "pact" or verb == "pact":
        words = PACT[speaker][dict(accept="yes", refuse="no").get(verb, "ask")]
    if words is None:
        words = VOICE[speaker][verb][variant%2].format(plan)
    feeling = reaction(view.relationships[listener], verb, mood)
    return dict(choice=choice, thought=thought, say=words, feeling=feeling)


def reaction(bond, verb, mood):
    # A good exchange matters more early on. Familiarity leaves room for friction.
    feeling = "same"
    if verb in ("refuse", "decline") or regard(bond) <= -40:
        if mood < 120 or regard(bond) <= -40:
            feeling = "further"
    elif mood < 100 - bond["friendship"] or verb == "accept" and mood < 130:
        feeling = "closer"
    elif mood >= 256 - bond["friendship"]//2 and verb != "accept":
        feeling = "further"
    return feeling


# After a theft: naming a suspect, accusing someone, and answering that.
THEFT = {
    "Wizard": dict(suspect="I have no proof, but I suspect {} of the theft.", accuse="Things have gone missing. Was it you?", deny="It was not. Look elsewhere.", confess="It was I. I regret it. Here.",
                   question="Something was stolen. Did you see who did it?", account="I did not see who did it.", evade="I would rather not discuss it."),
    "Knight": dict(suspect="My money's on {} for the theft. Can't prove it.", accuse="You stole it. Admit it!", deny="How dare you! I'm no thief!", confess="It was me. Take it back.",
                   question="We've been robbed. See anything?", account="Didn't see who did it.", evade="Not talking about it."),
    "Cleric": dict(suspect="I hate to say it, but I wonder if {} took it.", accuse="Please be honest with me. Did you take it?", deny="I would never do that.", confess="I'm so sorry. It was me. Please, have it back.",
                   question="Something was taken. Did you happen to see who did it?", account="I'm sorry, I didn't see who did it.", evade="Please, I'd rather not talk about it."),
    "Ranger": dict(suspect="Bet you it was {} who took it! Just a hunch.", accuse="Hey! It was you, wasn't it?", deny="What? No way! Not me!", confess="Okay, okay! It was me! Here!",
                   question="Somebody robbed us! See who it was?", account="Nope, didn't see who did it!", evade="Not in the mood for questions!"),
}

# Agreeing to eat less while food is short.
PACT = {
    "Wizard": dict(ask="Food is short. Shall we eat only when we must?", yes="A sensible measure. Agreed.", no="I would rather decide that myself."),
    "Knight": dict(ask="Food's low. We eat only when we're starving. Deal?", yes="Deal. I can take it.", no="No. A fighter needs to eat."),
    "Cleric": dict(ask="There's so little left. Shall we save it for those who need it?", yes="Yes, let's leave some for the others.", no="I'm sorry, I can't promise that."),
    "Ranger": dict(ask="Stores are thin! Only eat when we're starving, deal?", yes="Deal! Belt's getting tighter!", no="Nah, I eat when I'm hungry!"),
}

# Asking for help, and answering someone who asks.
PLEA = {
    "Wizard": dict(tend="This wound needs a steadier hand. Yours, perhaps?", feed="I seem to have forgotten to eat. Would you cook?", buy="My purse is empty and my stomach agrees. A loan of supper?", nurse="I am unwell. Would you sit with me?", bring="I doubt I can walk to the healer alone. Your arm?", fetch="The healer should see this. Would you fetch them?", comfort="I had bad news. Your company would not be unwelcome.",
                   yes="Very well. Hold still a while.", no="Not now, I'm afraid."),
    "Knight": dict(tend="I'm hurt. Patch me up?", feed="I'm spent. Cook me something?", buy="Out of coins. Stand me a meal?", nurse="I'm sick. Help me out?", bring="Can't make it to the healer alone. Take me?", fetch="Get the healer. Please.", comfort="Rough day. Sit with me?",
                   yes="Done. Sit down.", no="Can't. Ask someone else."),
    "Cleric": dict(tend="Would you see to my wounds, please?", feed="I'm worn out. Could you make me something warm?", buy="I can't pay for supper. Would you treat me, just this once?", nurse="I feel poorly. Would you look after me a while?", bring="Would you walk me to the healer, please?", fetch="Could you fetch the healer for me, dear?", comfort="My heart is heavy. Would you sit with me?",
                   yes="Of course. Let me look after you.", no="Forgive me, I can't just now."),
    "Ranger": dict(tend="Ow! Got a bandage and a minute?", feed="I'm running on fumes! Cook me a bite?", buy="Pockets empty, belly empty! Buy me a bite?", nurse="Ugh, I feel awful. Stay and help?", bring="Drag me to the healer, will you?", fetch="Run and get the healer? Quick!", comfort="I'm not myself today. Keep me company?",
                   yes="On it! Sit tight!", no="Sorry, no can do!"),
}

VOICE = {
    "Wizard": dict(
        talk=("A quiet word?", "Care for a little speculation?"),
        reply=("I'm listening.", "Go on. I'm curious."),
        decline=("I'd prefer silence.", "Another time, perhaps."),
        end=("I'll leave it there.", "Back to my thoughts, then."),
        invite=("Shall we {}?", "We could {} together. Interested?"),
        accept=("Quite. Let's do that.", "Yes, that would suit me."),
        later=("Let's {} later.", "Perhaps later. We'll {} then."),
        refuse=("No, thank you.", "I think I'll pass."),
        tend=("May I see to that injury?", "Shall I dress that wound?"),
        feed=("Shall I cook something?", "A warm meal, perhaps? My treat."),
        nurse=("You look unwell. May I help?", "Let me see to that fever."),
        comfort=("You seem far away. Shall I sit with you?", "Silence is easier shared. May I?"),
        buy=("Supper is on me, if you like.", "Allow me to pay for a meal."),
        bring=("The healer should see this. Shall I take you?", "Lean on me. We shall visit the healer."),
        fetch=("Stay there. Shall I fetch the healer?", "The healer could come here. Shall I ask?"),
        about=("Have you seen {} of late?", "When did you last see {}?"),
        tell=("Of some interest. {}", "A small report. {}")),
    "Knight": dict(
        talk=("Got a moment?", "Spare a word?"),
        reply=("Speak up. I'm listening.", "Go on. You've got my ear."),
        decline=("No time for talk.", "Can't talk now."),
        end=("Enough talk.", "Right. Carry on."),
        invite=("Let's {}. You in?", "Ready to {} with me?"),
        accept=("I'm in!", "Yes. Let's get to it."),
        later=("We'll {} later.", "Later. Then we'll {}."),
        refuse=("No. I'll pass.", "Count me out."),
        tend=("Let me patch you up.", "Want that wound bound?"),
        feed=("I'll cook. Hungry?", "Hot food? I'll make it."),
        nurse=("You're sick. Let me help.", "Lie down. I'll look after you."),
        comfort=("You look down. I'm staying.", "Chin up. I'm right here."),
        buy=("Sit. I'm paying.", "You need food. My coin."),
        bring=("You need the healer. I'll carry you if I must.", "Healer. Now. I'm taking you."),
        fetch=("Don't move. I'll get the healer.", "Want me to fetch the healer?"),
        about=("Where's {}? Seen them?", "When did you last see {}?"),
        tell=("Listen up. {}", "Word of the day. {}")),
    "Cleric": dict(
        talk=("Have a moment to talk?", "May I sit with you a moment?"),
        reply=("I'm here. Take your time.", "I'm glad to listen."),
        decline=("I need a little quiet, please.", "Forgive me, I need a moment alone."),
        end=("Take care of yourself.", "Be well, dear."),
        invite=("Would you like to {} with me?", "Shall we {} together?"),
        accept=("Yes, thank you kindly.", "I'd be grateful for that."),
        later=("Let's {} a little later.", "Give me a moment. We'll {} later."),
        refuse=("No, but thank you.", "I'll pass, if you don't mind."),
        tend=("May I tend to your wounds?", "Let me ease that hurt, if I may."),
        feed=("May I make you some soup?", "Would you like me to cook for you?"),
        nurse=("You look poorly, dear. May I care for you?", "Let me look after you a while."),
        comfort=("You look sad, dear. May I sit with you?", "You need not carry it alone."),
        buy=("Let me buy you something warm.", "May I treat you to a meal?"),
        bring=("This is beyond me, dear. May I take you to the healer?", "Let me walk you to the healer."),
        fetch=("Stay and rest. Shall I fetch the healer?", "May I bring the healer to you, dear?"),
        about=("Have you seen {}? I'm worried.", "When did you last see {}, dear?"),
        tell=("I wanted you to know. {}", "Something to share. {}")),
    "Ranger": dict(
        talk=("Hey, got a tick?", "Quick chat before I dash?"),
        reply=("Go on, I'm all ears!", "You've got me curious. What is it?"),
        decline=("Can't stop, sorry!", "Gotta run!"),
        end=("And off I go!", "Catch you around!"),
        invite=("Quick, want to {}?", "Fancy a bit of company? Let's {}!"),
        accept=("Count me in!", "Sure, let's go!"),
        later=("Rain check! We'll {} later.", "Let's {} later, deal?"),
        refuse=("Nah, I'll skip it.", "Nope, not for me!"),
        tend=("Quick patch-up? I can do it!", "Let me wrap that up for you!"),
        feed=("Want me to whip up a bite?", "Quick stew? I'll cook!"),
        nurse=("You look rough! Need a hand?", "Sick? I've got you!"),
        comfort=("Hey, why the long face? Budge up!", "You look glum! Want some company?"),
        buy=("Grub's on me!", "Hungry? I'll pay!"),
        bring=("That's healer business! Hop on!", "Come on, I'll take you to the healer!"),
        fetch=("Sit tight! I'll run for the healer!", "Want the healer here? I'm fast!"),
        about=("Hey, seen {} anywhere?", "Any sign of {}? When did you last see them?"),
        tell=("Psst! {}", "Guess what? {}")),
}
