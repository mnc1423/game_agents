"""A theft at camp and what each NPC makes of it. A suspicion is only ever stored as a suspicion, never as what happened."""
import json

from actions import food, money, watching
from .events import Observation

# How angry it makes someone to be robbed, to learn who did it, or to be accused of it for nothing.
ANGERS = 25
ANSWERS = ("stranger", "caught", "confessed")


def now(db):
    """What really happened. Only the thief knows this."""
    row = db.execute("SELECT value FROM meta WHERE key='theft'").fetchone()
    return json.loads(row[0]) if row else {}


def put(db, theft):
    db.execute("INSERT OR REPLACE INTO meta VALUES ('theft',?)", (json.dumps(theft),))


def awake_at_camp(db):
    from .perception import asleep, nearby
    return [n for n in nearby(db, "camp") if not asleep(db, n)]


def fact(theft):
    amount, victim = theft["amount"], theft["victim"]
    if victim:
        return f"{money.count(amount)} {'was' if amount == 1 else 'were'} stolen from {victim}"
    return f"{amount} portion{'s' * (amount != 1)} of camp food {'was' if amount == 1 else 'were'} stolen"


def take(db, minute, thief, victim, amount):
    """Move the goods. Coins go to a thief in the party, everything else is gone for now."""
    if victim:
        for name, delta in ((victim, -amount), (thief, amount)):
            db.execute("UPDATE characters SET profile=json_set(profile,'$.coins',json_extract(profile,'$.coins')+?) WHERE name=?", (delta, name))
    else:
        food.take(db, amount)
    theft = dict(id=minute, minute=minute, thief=thief, victim=victim, amount=amount)
    put(db, theft)
    return theft


def notice(db, name, minute):
    """Whoever is awake at camp sees that food was taken. Only the owner misses coins."""
    from .perception import asleep, save
    from . import reviews
    from .attack import change
    theft = now(db)
    if not theft or name == theft["thief"] or asleep(db, name):
        return
    place, = db.execute("SELECT json_extract(profile,'$.location') FROM characters WHERE name=?", (name,)).fetchone()
    if name != theft["victim"] if theft["victim"] else place != "camp":
        return
    what = fact(theft)
    if save(db, name, Observation(f"stolen:{theft['id']}", minute, "seen", "stolen", "", "", "camp", what)):
        if name == theft["victim"]:
            change(db, name, anger=ANGERS)
        reviews.schedule(db, name, "stolen", name, what[0].upper()+what[1:]+".")


def known(db, actor, minute):
    """The latest theft this NPC has noticed or heard of, as its ID and what was taken."""
    return db.execute("""SELECT event_id,fact,minute FROM observations WHERE observer=? AND kind='stolen' AND minute>?
                         ORDER BY minute DESC,id DESC LIMIT 1""", (actor, minute-watching.FRESH)).fetchone()


def answer(db, actor, key):
    """How this NPC learned who really did it, if they have."""
    row = db.execute(f"""SELECT kind,fact FROM observations WHERE observer=? AND kind IN {ANSWERS} AND event_id=?
                         ORDER BY id LIMIT 1""", (actor, key.replace("stolen", "answer"))).fetchone()
    return row


def suspected(db, actor, key):
    """Whom this NPC has said they suspect, and what others have told them they suspect."""
    return db.execute("""SELECT subject,other,source FROM observations WHERE observer=? AND kind='suspect' AND event_id GLOB ?
                         ORDER BY id""", (actor, key.replace("stolen", "suspect")+":*")).fetchall()


def accounts(db, actor, key):
    """What each person said when this NPC asked them about the theft, and when."""
    return {n: (fact, minute) for n, fact, minute in db.execute("""SELECT subject,fact,minute FROM observations WHERE observer=? AND kind='account'
                                                                   AND event_id GLOB ? ORDER BY id""", (actor, key.replace("stolen", "account")+":*"))}


def others(db, actor):
    return [n for n, in db.execute("SELECT name FROM characters WHERE name!=? ORDER BY rowid", (actor,))]


def moves(db, speaker, listener, minute):
    """What someone can say about a theft to this person."""
    theft, mine = now(db), known(db, speaker, minute)
    if theft and theft["thief"] == speaker:
        return ["confess:theft"] if known(db, listener, minute) else []
    if not mine or answer(db, speaker, mine[0]):
        return []
    named = {who for who, by, _ in suspected(db, speaker, mine[0]) if by == speaker}
    accused = db.execute("SELECT 1 FROM observations WHERE observer=? AND kind='accused' AND subject=? AND other=? AND event_id GLOB ?",
                         (speaker, listener, speaker, mine[0].replace("stolen", "accused")+":*")).fetchone()
    ask = [] if listener in accounts(db, speaker, mine[0]) else ["question:theft"]
    return ask + ([] if accused else ["accuse:theft"]) + [f"suspect:{n}" for n in others(db, speaker) if n != listener and n not in named]


def question(db, speaker, listener, minute, place):
    """Asking someone about the theft also tells them that it happened. From then on, neither has to tell the other."""
    from .knowledge import share
    for teller, other in ((speaker, listener), (listener, speaker)):
        mine = known(db, teller, minute)
        # The thief needs no telling.
        if mine and other != now(db).get("thief"):
            row = db.execute("SELECT id FROM observations WHERE observer=? AND kind='stolen' AND event_id=?", (teller, mine[0])).fetchone()
            share(db, teller, other, row[0], minute, place)


def replies(db, speaker, listener, minute):
    """Ways to respond when asked. The thief can lie or own up."""
    mine = [m for m in moves(db, speaker, listener, minute) if m.startswith(("suspect:", "confess:"))]
    return ["account:theft", "evade:theft", *mine]


def knows(db, actor, minute):
    """What this NPC would answer when asked who did it."""
    if now(db).get("thief") == actor:
        return "say that you did not see who did it, which is a lie"
    mine = known(db, actor, minute)
    if not mine:
        return ""
    found = answer(db, actor, mine[0])
    return f"tell them what you know: {found[1]}" if found else "say that you did not see who did it"


def account(db, speaker, asker, minute, place, evaded=False):
    """The answer reaches only the person who asked. A lie sounds the same as the truth."""
    from .perception import save, tell
    key = known(db, asker, minute)[0]
    found = not evaded and answer(db, speaker, key) and now(db).get("thief") != speaker
    if found:
        row = db.execute(f"SELECT id FROM observations WHERE observer=? AND kind IN {ANSWERS} AND event_id=? ORDER BY id LIMIT 1",
                         (speaker, key.replace("stolen", "answer"))).fetchone()
        tell(db, speaker, asker, row[0])
    said = "would not say what they know" if evaded else "told you who did it" if found else "said they did not see who did it"
    save(db, asker, Observation(f"{key.replace('stolen', 'account')}:{speaker}", minute, "self", "account", speaker, asker, place, f"{speaker} {said}"))


def suspect(db, speaker, listener, person, minute, place):
    from .perception import save, tell
    key = known(db, speaker, minute)[0]
    save(db, speaker, Observation(f"{key.replace('stolen', 'suspect')}:{speaker}:{person}", minute, "self", "suspect", person, speaker, place,
                                  f"{speaker} suspected {person} of the theft, without proof"))
    for kind in ("stolen", "suspect"):
        row = db.execute("""SELECT id FROM observations WHERE observer=? AND kind=? AND (kind='stolen' OR (subject=? AND other=?))
                            ORDER BY minute DESC,id DESC LIMIT 1""", (speaker, kind, person, speaker)).fetchone()
        tell(db, speaker, listener, row[0])


def accuse(db, speaker, accused, minute, place):
    """The accusation itself. Whether it is true only shows in how the accused takes it."""
    from .perception import record, save, tell
    from .events import Event
    key = known(db, speaker, minute)[0]
    record(db, Event(f"{key.replace('stolen', 'accused')}:{speaker}:{accused}", minute, "accused", accused, place, speaker))
    row = db.execute("SELECT id FROM observations WHERE observer=? AND kind='stolen' AND event_id=?", (speaker, key)).fetchone()
    if accused != now(db).get("thief"):
        tell(db, speaker, accused, row[0])
        raw, = db.execute("SELECT bond FROM relations WHERE source=? AND target=?", (accused, speaker)).fetchone()
        bond = json.loads(raw)
        bond.update(trust=max(0, bond["trust"]-10), resentment=min(100, bond["resentment"]+15), grievances=bond["grievances"]+1)
        db.execute("UPDATE relations SET bond=? WHERE source=? AND target=?", (json.dumps(bond), accused, speaker))
        from .attack import change
        change(db, accused, anger=ANGERS)


def confess(db, thief, listener, minute, place):
    """The truth comes out, and whatever is left of the coins goes back."""
    from .events import Event
    from .perception import nearby, asleep, save
    theft = now(db)
    has, = db.execute("SELECT json_extract(profile,'$.coins') FROM characters WHERE name=?", (thief,)).fetchone()
    back = min(has, theft["amount"])
    for name, delta in ((thief, -back), (theft["victim"], back)):
        db.execute("UPDATE characters SET profile=json_set(profile,'$.coins',json_extract(profile,'$.coins')+?) WHERE name=?", (delta, name))
    from .apologies import grievance
    from .attack import change
    grievance(db, theft["victim"], thief, 20)
    change(db, theft["victim"], anger=ANGERS)
    said = f"{thief} admitted to stealing from {theft['victim']}" + (" and gave everything back" if back == theft["amount"] else
                                                                  f" and gave back {money.count(back)}" if back else "")
    for name in nearby(db, place):
        if not asleep(db, name):
            save(db, name, Observation(f"answer:{theft['id']}", minute, "self" if name in (thief, theft["victim"]) else "seen",
                                       "confessed", thief, theft["victim"], place, said))
    db.execute("INSERT INTO journal(actor,target,note) VALUES (?,?,?)", (thief, theft["victim"],
               f"Day {minute//1440+1} {minute//60%24:02d}:{minute%60:02d} · {said}"))
    db.execute("DELETE FROM meta WHERE key='theft'")


def can_steal(db, view):
    """Off unless the player allows it. Then only for someone in real need, beside a sleeper, with nobody watching."""
    from .perception import asleep, nearby
    a = view.attributes
    if not db.execute("SELECT 1 FROM meta WHERE key='thieves' AND value='1'").fetchone() or now(db):
        return []
    if a["coins"] >= watching.POOR or (a["coins"] and a["hunger"] < watching.HUNGRY):
        return []
    others = [n for n in nearby(db, view.location) if n != view.actor]
    if not others or not all(asleep(db, n) for n in others):
        return []
    return [n for n in others if db.execute("SELECT json_extract(profile,'$.coins')>0 FROM characters WHERE name=?", (n,)).fetchone()[0]]


def steal(db, view, victim):
    from .perception import save
    has, = db.execute("SELECT json_extract(profile,'$.coins') FROM characters WHERE name=?", (victim,)).fetchone()
    amount = min(has, watching.TAKES)
    theft = take(db, view.minute, view.actor, victim, amount)
    save(db, view.actor, Observation(f"stole:{theft['id']}", view.minute, "self", "stole", view.actor, victim, view.location,
                                     f"{view.actor} secretly took {money.count(amount)} from {victim}"))
    return theft


def described(db, actor, minute):
    """What this NPC knows about the theft, in plain words, with whom they last saw where."""
    theft = now(db)
    if theft and theft["thief"] == actor:
        return [f"You stole {money.count(theft['amount'])} from {theft['victim']}. Nobody else has seen it."]
    mine = known(db, actor, minute)
    if not mine:
        return []
    from .absence import sightings
    from .memory import ago
    key, what, when = mine
    notes = [f"{what[0].upper()+what[1:]}. You learned of it {ago(minute-when)}."]
    if found := answer(db, actor, key):
        return notes + [f"{found[1][0].upper()+found[1][1:]}."]
    notes.append("You do not know who did it. It may have been a party companion or an outsider.")
    notes += [f"You last saw {n} {words} {ago(minute-seen)}." for n, (seen, words, _) in sorted(sightings(db, actor).items())]
    notes += [f"You asked {n} about it {ago(minute-asked)}. {said}." for n, (said, asked) in accounts(db, actor, key).items()]
    for person, by, source in suspected(db, actor, key):
        if person != actor:
            notes.append(f"You suspect {person}, without proof." if by == actor else f"{source[5:]} told you that {by if by != source[5:] else 'they'} "
                         f"suspect{'s' * (by != source[5:])} {person}, without proof.")
    return notes
