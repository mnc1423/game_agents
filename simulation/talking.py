"""Conversations at one place and minute."""
import json

from actions.helping import AIDS
from .consequences import feasible
from .helping import helpable, occupied
from .knowledge import mentioned, news, open_promises, promise, share
from .events import Event, Observation
from .perception import nearby, perspective, record, save

MAX_LINES = 6
TALK_AGAIN = 120
# Someone with a promise between them may come back to it sooner.
PROMISE_AGAIN = 30
ASK_AGAIN = 360
CHATS_PER_DAY = 6


def partners(db, actor, *, limit_listeners=False):
    view = perspective(db, actor)
    busy = occupied(db)
    recent = db.execute("""
        SELECT kind,other,minute FROM observations WHERE observer=? AND subject=? AND source='self'
        AND kind IN ('talked','refused') AND minute>? AND minute<=?
    """, (actor, actor, view.minute-1440, view.minute))
    if actor in busy:
        return []
    blocked = busy | {actor}
    count = 0
    promised = {other for other, _, _ in open_promises(db, actor, view.minute)}
    for kind, other, minute in recent:
        count += kind == "talked"
        if view.minute-minute < (ASK_AGAIN if kind == "refused" else PROMISE_AGAIN if other in promised else TALK_AGAIN):
            blocked.add(other)
    if count >= CHATS_PER_DAY:
        return []
    if limit_listeners:
        # Apply the rolling cap at both ends before offering a conversation.
        blocked.update(name for name, in db.execute("""
            SELECT observer FROM observations WHERE kind='talked' AND source='self'
            AND minute>? AND minute<=? GROUP BY observer HAVING count(*)>=?
        """, (view.minute-1440, view.minute, CHATS_PER_DAY)))
    return [n for n in nearby(db, view.location) if n not in blocked]


def chat(db, actor, other, mind, reason="", aid=None):
    """Play one chat. With an aid, it opens with an offer of that help."""
    if aid not in helpable(db, actor).get(other, ()) if aid else other not in partners(db, actor):
        raise ValueError("Cannot talk to this person now")
    lines, spoken, last = [], [], {}
    asked = plan = offer = None
    invited = later = False
    helper = helped = turned_down = None
    told = {}
    speaker, listener = actor, other
    for i in range(MAX_LINES):
        possible = [f"{kind}@{place}" for kind, place in feasible(db, speaker)]
        if asked:
            choices = (["accept:"+asked, "refuse:"+asked] if asked in AIDS else
                       ["accept:"+asked] * (asked in possible) + ["later:"+asked, "refuse:"+asked])
        elif aid and i == 0:
            choices = ["help:"+aid]
        elif i == MAX_LINES-1:
            choices = ["end"]
            if turned_down and speaker != helper:
                choices += ["accept:"+turned_down]
        else:
            choices = ["talk"] if i == 0 else ["talk", "decline"] if i == 1 else ["talk", "end"]
            # One invitation per chat, and never as the last line, so it always gets an answer.
            if not invited:
                choices += ["invite:"+p for p in possible]
            if not helper:
                choices += ["help:"+kind for kind in helpable(db, speaker).get(listener, ())]
            # They may still change their mind.
            if turned_down and speaker != helper:
                choices += ["accept:"+turned_down]
            if speaker not in told:
                choices += [f"tell:{key}" for key in news(db, speaker, listener, perspective(db, speaker).minute)]
        reply = mind.turn(db, speaker, listener, spoken.copy(), choices, reason if speaker == actor else "")
        if reply is None:
            if i < 2:
                return None
            break
        if reply["choice"] not in choices:
            raise ValueError("Invalid choice")
        line = dict(name=speaker, say=reply["say"], thought=reply["thought"],
                    choice=reply["choice"], feeling=reply["feeling"])
        lines.append(line)
        last[speaker] = line
        spoken.append((speaker, line["say"]))
        verb, _, activity = line["choice"].partition(":")
        if verb in ("decline", "end"):
            break
        if verb == "accept":
            plan = activity
            helped = activity in AIDS
            break
        if verb == "tell":
            told[speaker] = int(activity)
        if verb == "refuse" and activity in AIDS:
            turned_down = activity
        later = later or verb == "later"
        if verb == "invite":
            offer = speaker, activity.split("@")[0]
        if verb == "help":
            helper = speaker
        asked = activity if verb in ("invite", "help") else None
        invited = invited or verb == "invite"
        speaker, listener = listener, speaker

    view = perspective(db, actor)
    minute, place = view.minute, view.location
    key = f"talk:{actor}:{minute}:{other}"
    for name, words in spoken:
        target = other if name == actor else actor
        note = f'Day {minute//1440+1} {minute//60%24:02d}:{minute%60:02d} · {name} to {target} · "{words}"'
        db.execute("INSERT INTO journal(actor,target,note) VALUES (?,?,?)", (name, target, note))
    heard = {(name, observation) for name, observation in told.items()}
    for name, words in spoken:
        heard |= {(name, key) for key in mentioned(db, name, other if name == actor else actor, minute, words)}
    for name, observation in sorted(heard):
        share(db, name, other if name == actor else actor, observation, minute, place)
    if later:
        promise(db, actor, other, offer[1], minute, place, key)
    if helper and not helped:
        record(db, Event(key+":help", minute, "unaided", helper, place, other if helper == actor else actor))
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
        bubble = json.dumps(dict(minute=minute, say=last[name]["say"]))
        db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", ("talk:"+name, bubble))
        if declined:
            continue
        if helper and (helped or not offer):
            answer = "accepted" if helped else "turned down"
            outcome = f"{partner} {answer} your help." if helper == name else f"You {answer} {partner}'s help."
        elif plan:
            outcome = f"You agreed to {plan.split('@')[0]} together."
        elif later:
            outcome = f"You said you would {offer[1]} together later."
        elif offer and offer[0] == name:
            outcome = f"{partner} turned down your offer to {offer[1]} together."
        elif offer:
            outcome = f"You turned down {partner}'s offer to {offer[1]} together."
        else:
            outcome = "You agreed on no plans."
        words = max((w for n, w in spoken if n == partner), key=len)
        save(db, name, Observation(key, minute, "self", "talked", name, partner, place,
                                   f'{partner} said: "{words[:160]}" {outcome}'))
        side = view if name == actor else perspective(db, name)
        friendship = side.relationships[partner]["friendship"]
        delta = dict(closer=round(3*(100-friendship)/100), further=-round(3*friendship/100), same=0)[last[name]["feeling"]]
        effects[name] = delta
        db.execute("UPDATE relations SET bond=json_set(bond,'$.friendship',?) WHERE source=? AND target=?",
                   (friendship+delta, name, partner))
        db.execute("""
            UPDATE characters SET profile=json_set(profile,'$.loneliness',
                max(0,json_extract(profile,'$.loneliness')-10)) WHERE name=?
        """, (name,))
    return dict(lines=lines, declined=declined, effects=effects, plan=plan,
                helper=helper if helped else None)
