"""Conversations at one place and minute."""
import json

from actions import celebrating, lost, money, questing, searching, visiting, weather
from . import absence, apologies, celebrations, distance, favors, quests, shortage, theft
from actions.helping import AIDS
from .consequences import feasible
from .helping import helpable, occupied, requests, seekable
from .knowledge import can_defer, can_search, drop, mentioned, news, open_promises, promise, share, untold
from .events import Event, Observation, phrase
from .perception import nearby, perspective, record, save

MAX_LINES = 6
TALK_AGAIN = 120
# Someone with a promise between them may come back to it sooner.
PROMISE_AGAIN = 30
ASK_AGAIN = 360
CHATS_PER_DAY = 6


def at_limit(db, minute):
    return {name for name, in db.execute("""
        SELECT observer FROM observations WHERE kind='talked' AND source='self'
        AND minute>? AND minute<=? GROUP BY observer HAVING count(*)>=?
    """, (minute-1440, minute, CHATS_PER_DAY))}


def partners(db, actor, *, limit_listeners=False, view=None):
    view = view or perspective(db, actor)
    busy = occupied(db)
    recent = db.execute("""
        SELECT kind,other,minute FROM observations WHERE observer=? AND subject=? AND source='self'
        AND kind IN ('talked','refused') AND minute>? AND minute<=?
    """, (actor, actor, view.minute-1440, view.minute))
    if actor in busy:
        return []
    blocked = busy | {actor}
    count = 0
    promised = {other for other, kind, _ in open_promises(db, actor, view.minute) if kind != celebrating.KIND or not celebrating.ahead(view)}
    for kind, other, minute in recent:
        count += kind == "talked"
        if view.minute-minute < (ASK_AGAIN if kind == "refused" else PROMISE_AGAIN if other in promised else TALK_AGAIN):
            blocked.add(other)
    if count >= CHATS_PER_DAY:
        return []
    if limit_listeners:
        # Apply the rolling cap at both ends before offering a conversation.
        blocked.update(at_limit(db, view.minute))
    return [n for n in nearby(db, view.location) if n not in blocked]


def promise_actions(db, view, here=None):
    """Promises and searches for someone last seen in need."""
    if lost.is_lost(view):
        return {}
    if here is None:
        here = partners(db, view.actor, limit_listeners=True, view=view)
    possible = None
    places = {m.subject: m.place for m in view.memories if m.kind == "whereabouts"}
    found = {}
    for other, kind, _ in open_promises(db, view.actor, view.minute):
        if kind == celebrating.KIND and celebrating.ahead(view):
            # Nothing to do about it yet.
            continue
        suffix = f":{kind}@{other}"
        if "drop"+suffix in found:
            continue
        found["drop"+suffix] = view.location
        if kind == celebrating.KIND and celebrating.blocked(view):
            continue
        if other in here:
            if possible is None:
                possible = feasible(db, view.actor, joint=True)
            for activity, place in possible:
                if activity == kind:
                    found[f"keep{suffix}@{place}"] = place
        elif other in places and places[other] != view.location and not weather.closed(view, places[other]):
            if can_search(db, view, other):
                found["look"+suffix] = places[other]
    for other, aid, place in seekable(db, view, places):
        if can_search(db, view, other) and not weather.closed(view, place):
            found[f"look:{aid}@{other}"] = place
    return found


def aid_moves(db, speaker, listener):
    return (["help:"+kind for kind in helpable(db, speaker).get(listener, ())]
            + ["ask:"+kind for kind in requests(db, speaker).get(listener, ())])


def answers(db, speaker, listener, asked, possible, minute):
    choices = ["refuse:"+asked]
    if asked == "apology":
        return apologies.REPLIES.copy()
    if asked == distance.SPACE:
        return distance.REPLIES.copy()
    if asked == "quest":
        return quests.replies(db, speaker, listener, minute)
    if asked == "terms":
        return list(quests.TERMS)
    if asked in favors.MOVES.values():
        return favors.replies(db, speaker, listener, asked, minute)
    if asked == "theft":
        return ["deny:theft"] + ["confess:theft"] * (theft.now(db).get("thief") == speaker)
    if asked == "account":
        return theft.replies(db, speaker, listener, minute)
    if asked == "pact":
        return ["accept:pact", *choices]
    if asked == "ask:buy" and perspective(db, speaker).attributes["coins"] < money.PRICE:
        return choices
    if asked.startswith("ask:"):
        return ["accept:"+asked, *choices]
    if asked in AIDS:
        return ["accept:"+asked, *choices, "leave:"+asked]
    # No can also be the last word.
    choices.append("leave:"+asked)
    if can_defer(db, speaker, listener, asked.split("@")[0], minute):
        choices.insert(0, "later:"+asked)
    if asked in possible:
        choices.insert(0, "accept:"+asked)
    return choices


def plans_ahead(db, speaker, listener, view):
    """A festival that has not opened yet can only be agreed on for later."""
    return ([f"{celebrating.KIND}@{celebrating.PLACE}"] if celebrating.ahead(view)
            and can_defer(db, speaker, listener, celebrating.KIND, view.minute) and not any(
                (other, kind) == (listener, celebrating.KIND) for other, kind, _ in open_promises(db, speaker, view.minute)) else [])


def opening_move(db, view, other, aid, invitation, apologize, favor):
    actor = view.actor
    if favor == distance.SPACE:
        opening = favor
        allowed = distance.can_ask(db, actor, other, view.minute)
    elif favor == questing.MOVE:
        opening = favor
        allowed = other in favors.around(db, actor) and quests.can_ask(db, actor, other, view.minute)
    elif favor:
        opening = favor
        allowed = other in favors.around(db, actor) and favor in favors.moves(db, actor, other, view.minute)
    elif apologize:
        opening = "apologize"
        allowed = other in partners(db, actor, limit_listeners=True, view=view) and apologies.available(db, actor, other, view.minute)
    elif aid:
        opening = aid if aid.startswith("ask:") else "help:"+aid
        allowed = opening in aid_moves(db, actor, other)
    elif invitation:
        opening = "invite:"+invitation
        kind, destination = invitation.split("@")
        allowed = f"keep:{kind}@{other}@{destination}" in promise_actions(db, view)
    else:
        opening = None
        allowed = other in partners(db, actor)
    if not allowed:
        raise ValueError("Cannot talk to this person now")
    return opening


def result_text(name, partner, helper, requested, plan, later, offer):
    if requested:
        answer = "agreed" if plan else "refused"
        return f"You {answer} to help {partner}." if name == helper else f"{partner} {answer} to help you."
    if helper and (plan in AIDS or not offer):
        answer = "accepted" if plan in AIDS else "turned down"
        return f"{partner} {answer} your help." if helper == name else f"You {answer} {partner}'s help."
    if plan:
        return f"You agreed to {phrase(plan.split('@')[0])} together."
    if later:
        return f"You said you would {phrase(offer[1])} together{'' if offer[1] == celebrating.KIND else ' later'}."
    if offer and offer[0] == name:
        return f"{partner} turned down your offer to {phrase(offer[1])} together."
    if offer:
        return f"You turned down {partner}'s offer to {phrase(offer[1])} together."
    return "You agreed on no plans."


def chat(db, actor, other, mind, reason="", aid=None, invitation=None, apologize=False, favor=None):
    """An optional opening move still needs an answer from the other person."""
    view = perspective(db, actor)
    minute, place = view.minute, view.location
    opening = opening_move(db, view, other, aid, invitation, apologize, favor)
    apology = wish = apart = joining = condition = None
    lines, spoken, last = [], [], {}
    asked = plan = offer = None
    invited = later = requested = rejected = False
    helper = helped = turned_down = None
    told, asked_after, question, agreed = set(), set(), None, None
    about_theft = []
    speaker, listener = actor, other
    for i in range(MAX_LINES):
        possible = [f"{kind}@{place}" for kind, place in feasible(db, speaker, joint=True)]
        if asked:
            choices = answers(db, speaker, listener, asked, possible, minute)
        elif opening and i == 0:
            choices = [opening]
        elif i == MAX_LINES-1:
            choices = ["end"]
            if turned_down and speaker != helper:
                choices += ["accept:"+turned_down]
        else:
            choices = ["talk"] if i == 0 else ["talk", "decline"] if i == 1 else ["talk", "end"]
            if apologies.available(db, speaker, listener, minute) and not at_limit(db, minute).intersection((speaker, listener)):
                choices.append("apologize")
            if i < MAX_LINES-1 and distance.can_ask(db, speaker, listener, minute):
                choices.append(distance.SPACE)
            # One invitation per chat, and never as the last line, so it always gets an answer.
            if not invited:
                choices += ["invite:"+p for p in possible+plans_ahead(db, speaker, listener, perspective(db, speaker))]
            if not helper:
                choices += aid_moves(db, speaker, listener)
            # They may still change their mind.
            if turned_down and speaker != helper:
                choices += ["accept:"+turned_down]
            if speaker not in {name for name, _ in told}:
                choices += [f"tell:{key}" for key in news(db, speaker, listener, minute)]
            if i < MAX_LINES-2:
                choices += ["about:"+p for p in absence.absent(db, speaker, minute) if p != listener and p not in asked_after]
            if not agreed and i < MAX_LINES-1 and shortage.can_suggest(db, speaker, listener, minute):
                choices.append("pact:food")
            if speaker not in {name for _, name, _, _ in about_theft}:
                choices += [c for c in theft.moves(db, speaker, listener, minute) if i < MAX_LINES-1 or not c.startswith(("accuse:", "question:"))]
            if i < MAX_LINES-1:
                choices += favors.moves(db, speaker, listener, minute)
            # Leave room for an answer and for terms.
            if i < MAX_LINES-2 and not joining and quests.can_ask(db, speaker, listener, minute):
                choices.append(questing.MOVE)
            # Someone just asked when they last saw a person and they can say.
            if question and (known := [e.id for e in untold(db, speaker, listener, minute) if e.kind == "absent" and e.other == question]):
                choices = [f"tell:{known[0]}", "talk"]
        with favors.asking(db, wish if asked in favors.MOVES.values() else None), quests.terms(db, condition if asked == "terms" else None):
            reply = mind.turn(db, speaker, listener, spoken.copy(), choices, reason if speaker == actor else "")
        if reply is None and (asked in ("apology", distance.SPACE) or choices in (["apologize"], [distance.SPACE])):
            from .social import turn
            reply = turn(db, speaker, listener, spoken, choices)
        if reply is None:
            if i < 2 or asked:
                return None
            break
        if reply["choice"] not in choices:
            raise ValueError("Invalid choice")
        line = dict(name=speaker, say=reply["say"], thought=reply["thought"],
                    choice=reply["choice"], feeling=reply["feeling"])
        if line["choice"] == "apologize":
            apology = apologies.available(db, speaker, listener, minute)
        lines.append(line)
        last[speaker] = line
        spoken.append((speaker, line["say"]))
        verb, _, activity = line["choice"].partition(":")
        if asked == "apology":
            break
        if asked == "quest":
            joining = listener, speaker, line["choice"], None
            if verb in ("more", "without"):
                condition, asked = dict(choice=line["choice"]), "terms"
                speaker, listener = listener, speaker
                continue
            break
        if asked == "terms":
            joining = speaker, listener, joining[2], line["choice"]
            break
        if line["choice"] == questing.MOVE:
            for e in untold(db, speaker, listener, minute):
                if e.kind == "quest":
                    share(db, speaker, listener, e.id, minute, place)
            asked = "quest"
            speaker, listener = listener, speaker
            continue
        if asked in favors.MOVES.values():
            wish = wish, line["choice"], listener, speaker
            break
        if verb in favors.MOVES:
            wish, asked = line["choice"], favors.MOVES[verb]
            speaker, listener = listener, speaker
            continue
        if asked == distance.SPACE:
            apart = listener, line["choice"]
            break
        if verb == distance.SPACE:
            asked = distance.SPACE
            speaker, listener = listener, speaker
            continue
        if verb == "apologize":
            asked = "apology"
            speaker, listener = listener, speaker
            continue
        leaving = verb == "leave"
        if leaving:
            verb, line["choice"] = "refuse", "refuse:"+activity
        question = activity if verb == "about" else None
        if question:
            asked_after.add(question)
            absence.sighting(db, listener, question)
        secret = {searching.KIND: "absent", visiting.JOB: "job", celebrating.KIND: "festival"}.get(activity.split("@")[0]) if verb == "invite" else None
        if secret:
            # Asking someone to join a search or a job tells them about it.
            for e in untold(db, speaker, listener, minute):
                if e.kind == secret:
                    share(db, speaker, listener, e.id, minute, place)
        if verb == "invite" and activity.startswith(celebrating.KIND):
            celebrations.invited(db, speaker, listener, minute, place)
        if verb in ("decline", "end"):
            break
        if verb == "accept" and activity == "pact":
            agreed = "yes"
        elif verb == "accept":
            plan = activity.removeprefix("ask:")
            helped = plan in AIDS
            break
        if verb == "tell":
            told.add((speaker, int(activity)))
        if verb == "refuse" and activity.startswith("ask:"):
            break
        if verb == "refuse" and "@" in activity:
            rejected = True
        if verb == "refuse" and activity in AIDS:
            turned_down = activity
        later = later or verb == "later"
        if verb == "invite":
            offer = speaker, activity.split("@")[0]
        if verb == "help":
            helper = speaker
        if asked == "account":
            theft.account(db, speaker, listener, minute, place, evaded=verb == "evade")
        asked = activity if verb in ("invite", "help") else None
        if verb in ("suspect", "accuse", "confess", "deny"):
            about_theft.append((verb, speaker, listener, activity))
        if verb == "accuse":
            asked = "theft"
        if verb == "question":
            asked = "account"
            theft.question(db, speaker, listener, minute, place)
        if verb == "pact":
            asked, agreed = "pact", "no"
        if verb == "ask":
            requested = True
            helper = listener
            asked = line["choice"]
        if verb == "later" or leaving or (invitation and verb == "refuse"):
            # They have a plan, or this was all they came for.
            break
        invited = invited or verb == "invite"
        speaker, listener = listener, speaker

    key = f"talk:{actor}:{minute}:{other}"
    stamp = f"Day {minute//1440+1} {minute//60%24:02d}:{minute%60:02d}"
    for name, words in spoken:
        target = other if name == actor else actor
        note = f'{stamp} · {name} to {target} · "{words}"'
        db.execute("INSERT INTO journal(actor,target,note) VALUES (?,?,?)", (name, target, note))
    heard = set(told)
    for name, words in spoken:
        heard |= {(name, key) for key in mentioned(db, name, other if name == actor else actor, minute, words)}
    for name, observation in sorted(heard):
        share(db, name, other if name == actor else actor, observation, minute, place)
    for verb, name, partner, person in about_theft:
        if verb == "suspect":
            theft.suspect(db, name, partner, person, minute, place)
        elif verb == "accuse":
            theft.accuse(db, name, partner, minute, place)
        elif verb == "confess":
            theft.confess(db, name, partner, minute, place)
    if agreed == "yes":
        shortage.agree(db, actor, other, minute, place, key)
    if later:
        promise(db, actor, other, offer[1], minute, place, key)
    if rejected:
        drop(db, actor, other, offer[1])
        drop(db, other, actor, offer[1])
    if requested:
        asker = other if helper == actor else actor
        if not helped:
            record(db, Event(key+":ask", minute, "denied", asker, place, helper))
            db.execute("INSERT INTO journal(actor,target,note) VALUES (?,?,?)",
                       (helper, asker, f"{stamp} · {helper} turned down {asker}'s request for help"))
    elif helper and not helped:
        record(db, Event(key+":help", minute, "unaided", helper, place, other if helper == actor else actor))
    if apology:
        outcome = apologies.finish(db, apology, listener, speaker, verb, minute, place)
    favored = {}
    if wish:
        _, _, asker, asked_one = wish
        favored = dict(zip((asker, asked_one), favors.settle(db, *wish, minute, place, key)))
    if joining:
        favored = dict(zip(joining[:2], quests.settle(db, *joining, minute, place)))
    if apart:
        asker, reply = apart
        favored = distance.told(db, asker, other if asker == actor else actor, reply, minute, place, key)
    else:
        distance.met(db, actor, other, minute, place, bool(plan) or bool(apology) and verb == "accept")
    declined = lines[-1]["choice"] == "decline"
    effects = {}
    if declined:
        record(db, Event(key, minute, "refused", actor, place, other))
    else:
        for witness in nearby(db, place):
            if witness not in last:
                save(db, witness, Observation(key, minute, "seen", "talked", actor, other, place,
                                              f"{actor} talked with {other}"))
    for name, partner in ((actor, other), (other, actor)):
        bubble = dict(minute=minute, say=last[name]["say"], other=partner)
        if apology:
            bubble["reason"] = outcome
        db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", ("talk:"+name, json.dumps(bubble)))
        if apology:
            effects[name] = 0
            save(db, name, Observation(key, minute, "self", "talked", name, partner, place,
                                       f'{partner} said: "{last[partner]["say"][:160]}" {outcome}'))
            continue
        if declined:
            continue
        outcome = result_text(name, partner, helper, requested, plan, later, offer)
        if agreed == "yes":
            outcome = "You agreed to eat camp food only when very hungry." + (" " + outcome if plan or later else "")
        if favored:
            outcome = favored[name]
        words = max((w for n, w in spoken if n == partner), key=len)
        save(db, name, Observation(key, minute, "self", "talked", name, partner, place,
                                   f'{partner} said: "{words[:160]}" {outcome}'))
        side = view if name == actor else perspective(db, name)
        friendship = side.relationships[partner]["friendship"]
        delta = dict(closer=round(3*(100-friendship)/100), further=-round(3*friendship/100), same=0)[last[name]["feeling"]]
        if requested and not helped:
            delta = -min(2, friendship) if name == asker else 0
        effects[name] = delta
        db.execute("UPDATE relations SET bond=json_set(bond,'$.friendship',?) WHERE source=? AND target=?",
                   (friendship+delta, name, partner))
        db.execute("""
            UPDATE characters SET profile=json_set(profile,'$.loneliness',
                max(0,json_extract(profile,'$.loneliness')-10)) WHERE name=?
        """, (name,))
    return dict(lines=lines, declined=declined, effects=effects, plan=plan,
                helper=helper if helped else None, requested=requested)
