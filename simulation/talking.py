"""Conversations at one place and minute."""
import json

from actions import celebrating, lost, money, questing, searching, visiting, weather
from . import absence, apologies, celebrations, distance, favors, healing, invitations, quests, shortage, theft
from actions.helping import AIDS, HEALER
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
    if asked.partition(":")[2] in HEALER and healing.obstacle(db, listener, speaker, minute):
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


# What each reply to an invitation counts as.
ANSWERS = dict(accept="yes", later="later", refuse="no")


class Talk:
    """Where a conversation stands. What was said decides what may be said next and what comes of it."""

    def __init__(self, starter, other):
        self.starter = self.speaker = starter
        self.listener = other
        self.lines, self.spoken, self.last = [], [], {}
        # What the listener has to answer now, and what the last line did.
        self.asked = self.verb = None
        # Plans and invitations.
        self.plan = self.offer = None
        self.invited = self.later = self.rejected = False
        # Every invitation that got an answer: who asked, for what, the answer and the words.
        self.answers = []
        # Help offered or asked for.
        self.helper = self.helped = self.turned_down = None
        self.requested = False
        # News, and people someone asked about.
        self.told, self.asked_after, self.question = set(), set(), None
        self.about_theft = []
        # Requests of other kinds: an apology, a favor, distance, a quest and its terms, saving food.
        self.apology = self.wish = self.apart = self.joining = self.condition = self.agreed = None
        # What came of it, in words.
        self.outcome, self.favored = None, {}

    def next(self):
        """The other one speaks."""
        self.speaker, self.listener = self.listener, self.speaker
        return True

    @property
    def declined(self):
        return self.lines[-1]["choice"] == "decline"

    def partner(self, name):
        return self.listener if name == self.speaker else self.speaker


def offered(db, t, i, opening, minute):
    """What the speaker can say in line number i."""
    possible = [f"{kind}@{place}" for kind, place in feasible(db, t.speaker, joint=True)]
    if t.asked:
        return answers(db, t.speaker, t.listener, t.asked, possible, minute)
    if opening and i == 0:
        return [opening]
    # They may still change their mind.
    change = ["accept:"+t.turned_down] if t.turned_down and t.speaker != t.helper else []
    if i == MAX_LINES-1:
        return ["end"] + change
    choices = ["talk"] if i == 0 else ["talk", "decline"] if i == 1 else ["talk", "end"]
    if apologies.available(db, t.speaker, t.listener, minute) and not at_limit(db, minute).intersection((t.speaker, t.listener)):
        choices.append("apologize")
    if i < MAX_LINES-1 and distance.can_ask(db, t.speaker, t.listener, minute):
        choices.append(distance.SPACE)
    # One invitation per chat, and never as the last line, so it always gets an answer.
    if not t.invited:
        choices += ["invite:"+p for p in possible+plans_ahead(db, t.speaker, t.listener, perspective(db, t.speaker))]
    if not t.helper:
        choices += aid_moves(db, t.speaker, t.listener)
    choices += change
    if t.speaker not in {name for name, _ in t.told}:
        choices += [f"tell:{key}" for key in news(db, t.speaker, t.listener, minute)]
    if i < MAX_LINES-2:
        choices += ["about:"+p for p in absence.absent(db, t.speaker, minute) if p != t.listener and p not in t.asked_after]
    if not t.agreed and i < MAX_LINES-1 and shortage.can_suggest(db, t.speaker, t.listener, minute):
        choices.append("pact:food")
    if t.speaker not in {name for _, name, _, _ in t.about_theft}:
        choices += [c for c in theft.moves(db, t.speaker, t.listener, minute) if i < MAX_LINES-1 or not c.startswith(("accuse:", "question:"))]
    if i < MAX_LINES-1:
        choices += favors.moves(db, t.speaker, t.listener, minute)
    # Leave room for an answer and for terms.
    if i < MAX_LINES-2 and not t.joining and quests.can_ask(db, t.speaker, t.listener, minute):
        choices.append(questing.MOVE)
    # Someone just asked when they last saw a person and they can say.
    if t.question and (known := [e.id for e in untold(db, t.speaker, t.listener, minute) if e.kind == "absent" and e.other == t.question]):
        return [f"tell:{known[0]}", "talk"]
    return choices


def next_line(db, t, choices, mind, reason, minute):
    """Let the speaker pick one of these. None if nobody can speak for them."""
    with favors.asking(db, t.wish if t.asked in favors.MOVES.values() else None), quests.terms(db, t.condition if t.asked == "terms" else None):
        reply = mind.turn(db, t.speaker, t.listener, t.spoken.copy(), choices, reason if t.speaker == t.starter else "")
    if reply is None and (t.asked in ("apology", distance.SPACE) or choices in (["apologize"], [distance.SPACE])):
        from .social import turn
        reply = turn(db, t.speaker, t.listener, t.spoken, choices)
    if reply is None:
        return None
    if reply["choice"] not in choices:
        raise ValueError("Invalid choice")
    line = dict(name=t.speaker, say=reply["say"], thought=reply["thought"],
                choice=reply["choice"], feeling=reply["feeling"])
    if line["choice"] == "apologize":
        t.apology = apologies.available(db, t.speaker, t.listener, minute)
    t.lines.append(line)
    t.last[t.speaker] = line
    t.spoken.append((t.speaker, line["say"]))
    return line


def understood(db, t, line, invitation, minute, place):
    """Take in what was just said. Return whether the conversation goes on."""
    verb, _, activity = line["choice"].partition(":")
    t.verb = verb
    if t.asked == "apology":
        return False
    if t.asked == "quest":
        t.joining = t.listener, t.speaker, line["choice"], None
        if verb in ("more", "without"):
            t.condition, t.asked = dict(choice=line["choice"]), "terms"
            return t.next()
        return False
    if t.asked == "terms":
        t.joining = t.speaker, t.listener, t.joining[2], line["choice"]
        return False
    if line["choice"] == questing.MOVE:
        for e in untold(db, t.speaker, t.listener, minute):
            if e.kind == "quest":
                share(db, t.speaker, t.listener, e.id, minute, place)
        t.asked = "quest"
        return t.next()
    if t.asked in favors.MOVES.values():
        t.wish = t.wish, line["choice"], t.listener, t.speaker
        return False
    if verb in favors.MOVES:
        t.wish, t.asked = line["choice"], favors.MOVES[verb]
        return t.next()
    if t.asked == distance.SPACE:
        t.apart = t.listener, line["choice"]
        return False
    if verb == distance.SPACE:
        t.asked = distance.SPACE
        return t.next()
    if verb == "apologize":
        t.asked = "apology"
        return t.next()
    leaving = verb == "leave"
    if leaving:
        t.verb = verb = "refuse"
        line["choice"] = "refuse:"+activity
    t.question = activity if verb == "about" else None
    if t.question:
        t.asked_after.add(t.question)
        absence.sighting(db, t.listener, t.question)
    if "@" in activity and verb in ANSWERS:
        t.answers.append((t.listener, activity.split("@")[0], ANSWERS[verb], line["say"]))
    secret = {searching.KIND: "absent", visiting.JOB: "job", celebrating.KIND: "festival"}.get(activity.split("@")[0]) if verb == "invite" else None
    if secret:
        # Asking someone to join a search or a job tells them about it.
        for e in untold(db, t.speaker, t.listener, minute):
            if e.kind == secret:
                share(db, t.speaker, t.listener, e.id, minute, place)
    if verb == "invite" and activity.startswith(celebrating.KIND):
        celebrations.invited(db, t.speaker, t.listener, minute, place)
    if verb in ("decline", "end"):
        return False
    if verb == "accept" and activity == "pact":
        t.agreed = "yes"
    elif verb == "accept":
        t.plan = activity.removeprefix("ask:")
        t.helped = t.plan in AIDS
        return False
    if verb == "tell":
        t.told.add((t.speaker, int(activity)))
    if verb == "refuse" and activity.startswith("ask:"):
        return False
    if verb == "refuse" and "@" in activity:
        t.rejected = True
    if verb == "refuse" and activity in AIDS:
        t.turned_down = activity
    t.later = t.later or verb == "later"
    if verb == "invite":
        t.offer = t.speaker, activity.split("@")[0]
    if verb == "help":
        t.helper = t.speaker
    if t.asked == "account":
        theft.account(db, t.speaker, t.listener, minute, place, evaded=verb == "evade")
    t.asked = activity if verb in ("invite", "help") else None
    if verb in ("suspect", "accuse", "confess", "deny"):
        t.about_theft.append((verb, t.speaker, t.listener, activity))
    if verb == "accuse":
        t.asked = "theft"
    if verb == "question":
        t.asked = "account"
        theft.question(db, t.speaker, t.listener, minute, place)
    if verb == "pact":
        t.asked, t.agreed = "pact", "no"
    if verb == "ask":
        t.requested = True
        t.helper = t.listener
        t.asked = line["choice"]
    if verb == "later" or leaving or (invitation and verb == "refuse"):
        # They have a plan, or this was all they came for.
        return False
    t.invited = t.invited or verb == "invite"
    return t.next()


def spread(db, t, minute, place, mind):
    """Write down what was said. The other now knows whatever news it held."""
    stamp = clock_text(minute)
    for name, words in t.spoken:
        target = t.partner(name)
        note = f'{stamp} · {name} to {target} · "{words}"'
        db.execute("INSERT INTO journal(actor,target,note) VALUES (?,?,?)", (name, target, note))
    heard = set(t.told)
    for name, words in t.spoken:
        heard |= {(name, key) for key in mentioned(db, name, t.partner(name), minute, words)}
    for name, observation in sorted(heard):
        share(db, name, t.partner(name), observation, minute, place, mind)
    for charge, name, partner, person in t.about_theft:
        if charge == "suspect":
            theft.suspect(db, name, partner, person, minute, place)
        elif charge == "accuse":
            theft.accuse(db, name, partner, minute, place)
        elif charge == "confess":
            theft.confess(db, name, partner, minute, place)


def settle(db, t, minute, place, key):
    """Agreements, refusals, apologies and favors take effect."""
    actor, other = t.starter, t.partner(t.starter)
    if t.agreed == "yes":
        shortage.agree(db, actor, other, minute, place, key)
    if t.later:
        promise(db, actor, other, t.offer[1], minute, place, key)
    for asker, kind, answer, words in t.answers:
        invitations.answered(db, asker, t.partner(asker), kind, answer, words, minute)
    if t.rejected:
        drop(db, actor, other, t.offer[1])
        drop(db, other, actor, t.offer[1])
    if t.requested:
        asker = t.partner(t.helper)
        if not t.helped:
            record(db, Event(key+":ask:help", minute, "denied", asker, place, t.helper))
            db.execute("INSERT INTO journal(actor,target,note) VALUES (?,?,?)",
                       (t.helper, asker, f"{clock_text(minute)} · {t.helper} turned down {asker}'s request for help"))
    elif t.helper and not t.helped:
        record(db, Event(key+":help", minute, "unaided", t.helper, place, t.partner(t.helper)))
    # What each will remember, unless it follows from the plan or the help alone.
    if t.apology:
        t.outcome = apologies.finish(db, t.apology, t.listener, t.speaker, t.verb, minute, place)
    if t.wish:
        _, _, asker, asked_one = t.wish
        t.favored = dict(zip((asker, asked_one), favors.settle(db, *t.wish, minute, place, key)))
    if t.joining:
        t.favored = dict(zip(t.joining[:2], quests.settle(db, *t.joining, minute, place)))
    if t.apart:
        asker, reply = t.apart
        t.favored = distance.told(db, asker, t.partner(asker), reply, minute, place, key)
    else:
        distance.met(db, actor, other, minute, place, bool(t.plan) or bool(t.apology) and t.verb == "accept")


def remember(db, t, name, view, minute, place, key):
    """What one of the two keeps of it. Return how much closer they feel, if the conversation meant anything."""
    partner = t.partner(name)
    bubble = dict(minute=minute, say=t.last[name]["say"], other=partner)
    if t.apology:
        bubble["reason"] = t.outcome
    db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", ("talk:"+name, json.dumps(bubble)))
    if t.apology:
        save(db, name, Observation(key, minute, "self", "talked", name, partner, place,
                                   f'{partner} said: "{t.last[partner]["say"][:160]}" {t.outcome}'))
        return 0
    if t.declined:
        return None
    outcome = result_text(name, partner, t.helper, t.requested, t.plan, t.later, t.offer)
    if t.agreed == "yes":
        outcome = "You agreed to eat camp food only when very hungry." + (" " + outcome if t.plan or t.later else "")
    if t.favored:
        outcome = t.favored[name]
    words = max((w for n, w in t.spoken if n == partner), key=len)
    save(db, name, Observation(key, minute, "self", "talked", name, partner, place,
                               f'{partner} said: "{words[:160]}" {outcome}'))
    friendship = (view or perspective(db, name)).relationships[partner]["friendship"]
    delta = dict(closer=round(3*(100-friendship)/100), further=-round(3*friendship/100), same=0)[t.last[name]["feeling"]]
    if t.requested and not t.helped:
        delta = -min(2, friendship) if name != t.helper else 0
    db.execute("UPDATE relations SET bond=json_set(bond,'$.friendship',?) WHERE source=? AND target=?",
               (friendship+delta, name, partner))
    db.execute("""
        UPDATE characters SET profile=json_set(profile,'$.loneliness',
            max(0,json_extract(profile,'$.loneliness')-10)) WHERE name=?
    """, (name,))
    return delta


def clock_text(minute):
    return f"Day {minute//1440+1} {minute//60%24:02d}:{minute%60:02d}"


def chat(db, actor, other, mind, reason="", aid=None, invitation=None, apologize=False, favor=None):
    """An optional opening move still needs an answer from the other person."""
    view = perspective(db, actor)
    minute, place = view.minute, view.location
    opening = opening_move(db, view, other, aid, invitation, apologize, favor)
    t = Talk(actor, other)
    for i in range(MAX_LINES):
        line = next_line(db, t, offered(db, t, i, opening, minute), mind, reason, minute)
        if line is None:
            if i < 2 or t.asked:
                return None
            break
        if not understood(db, t, line, invitation, minute, place):
            break

    key = f"talk:{actor}:{minute}:{other}"
    spread(db, t, minute, place, mind)
    settle(db, t, minute, place, key)
    if t.declined:
        record(db, Event(key, minute, "refused", actor, place, other))
    else:
        for witness in nearby(db, place):
            if witness not in t.last:
                save(db, witness, Observation(key, minute, "seen", "talked", actor, other, place,
                                              f"{actor} talked with {other}"))
    # Their feelings before the conversation count for the one who began it.
    effects = {name: remember(db, t, name, view if name == actor else None, minute, place, key) for name in (actor, other)}
    return dict(lines=t.lines, declined=t.declined, effects={name: n for name, n in effects.items() if n is not None}, plan=t.plan,
                helper=t.helper if t.helped else None, requested=t.requested)
