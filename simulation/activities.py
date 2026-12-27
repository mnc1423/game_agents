"""Schedule and finish solo activities in game time."""
import json
import world
from layers import fade
from motivation.utility import choose, score
from .clock import Clock, MOTIVATION_INTERVAL
from .consequences import ACTIVITIES, apply_once
from .lines import line
from .events import Event
from .perception import move, perspective, memories


def start(db, kind, actor) -> Event:
    if kind not in ACTIVITIES:
        raise ValueError("unknown activity")
    view = perspective(db, actor)
    pending = db.execute("SELECT kind FROM events WHERE actor=? AND done=0", (actor,))
    if any(row[0] in ACTIVITIES for row in pending):
        raise ValueError("actor already busy")
    clock = Clock(db)
    options = ACTIVITIES[kind].propose(view)
    if not options:
        raise ValueError("infeasible activity")
    action = options[0]
    event = Event(f"{kind}:{actor}:{view.minute}", view.minute + action.duration_minutes,
                  action.kind, actor, action.place)
    db.execute("UPDATE events SET done=1 WHERE actor=? AND done=0 AND kind='idle'", (actor,))
    clock.queue.schedule(event)
    move(db, view, event)
    return event


def autonomous(db):
    return db.execute("SELECT value FROM meta WHERE key='autonomous'").fetchone()[0] == "1"


def scores_for(db, view):
    recent = tuple(row[0] for row in db.execute("""
        SELECT kind FROM events WHERE actor=? AND done=1 AND kind IN ('study','train','rest')
        ORDER BY minute DESC, seq DESC LIMIT 3
    """, (view.actor,)))
    return [score(view, action, recent) for module in ACTIVITIES.values()
            for action in module.propose(view)]


def choice_cause(scores, kind):
    winner = next(s for s in scores if s.kind == kind)
    if any(s.kind != kind and s.total >= winner.total for s in scores):
        return "impulse"
    parts = winner.parts
    # Would someone else's presence elsewhere, or here, have changed the pick?
    alone = {s.kind: s.total - s.parts.get("company", 0) for s in scores}
    if any(total > alone[kind] for total in alone.values()):
        return "join" if parts.get("company", 0) > 0 else "avoid"
    if parts.get("feelings", 0) >= 3:
        return "feelings"
    if kind == "rest":
        return "tired"
    return "personality" if parts.get("personality", 0) > parts.get("interest", 0) else "interest"


def choose_next(db, actor):
    if db.execute("SELECT 1 FROM events WHERE actor=? AND done=0", (actor,)).fetchone():
        return
    view = perspective(db, actor)
    clock = Clock(db)
    minute = clock.minute
    scores = scores_for(db, view)
    seed = db.execute("SELECT value FROM meta WHERE key='seed'").fetchone()[0]
    kind, impulses = choose(scores, seed, actor, minute)
    if kind is None:
        event = Event(f"idle:{actor}:{minute}", minute + MOTIVATION_INTERVAL, "idle", actor, view.location)
        clock.queue.schedule(event)
        # Re-enable a review canceled by a toggle in this same minute.
        db.execute("UPDATE events SET done=0 WHERE event_id=?", (event.event_id,))
        return

    event = start(db, kind, actor)
    details = []
    for item in sorted(scores, key=lambda s: -s.total):
        detail = f"{item.kind} {item.total}"
        extras = []
        if "feelings" in item.parts:
            extras.append(f"{item.parts['feelings']:+d} feelings")
        if "company" in item.parts:
            extras.append(f"{item.parts['company']:+d} company")
        if item.kind in impulses:
            extras.append(f"{impulses[item.kind]:+d} impulse")
        if extras:
            detail += " (" + ", ".join(extras) + ")"
        details.append(detail)
    reason = kind + " · " + ", ".join(details)
    choice = json.dumps(dict(event_id=event.event_id, reason=reason, cause=choice_cause(scores, kind)))
    db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", ("choice:"+actor, choice))
    day, time = divmod(minute, 1440)
    note = f"Day {day+1} {time//60:02d}:{time%60:02d} · {actor} chose {reason}"
    db.execute("INSERT INTO journal(actor,target,note) VALUES (?,NULL,?)", (actor, note))


def set_auto(db, on):
    db.execute("UPDATE meta SET value=? WHERE key='autonomous'", (str(int(on)),))
    if on:
        for actor, in db.execute("SELECT name FROM characters ORDER BY rowid"):
            choose_next(db, actor)
    else:
        db.execute("UPDATE events SET done=1 WHERE kind='idle' AND done=0")


def advance(db, until) -> tuple[Event, ...]:
    if db.in_transaction:
        raise ValueError("advance requires an idle connection")
    clock = Clock(db)
    finished = []
    while True:
        with db:
            db.execute("BEGIN IMMEDIATE")
            before = clock.minute
            due = clock.advance_to(until)
            after = clock.minute
            if before // 60 != after // 60:
                for name, node in world.load(db).nodes.items():
                    if fade(node, before, after):
                        db.execute("UPDATE characters SET profile=? WHERE name=?",
                                   (json.dumps(node), name))
            if not due:
                return tuple(finished)
            if apply_once(db, due[0]):
                if due[0].kind != "idle":
                    finished.append(due[0])
                if autonomous(db):
                    choose_next(db, due[0].actor)


def overview(db) -> dict:
    if not db.in_transaction:
        with db:
            db.execute("BEGIN")
            return overview(db)

    minute = Clock(db).minute
    graph = world.load(db)
    pending = db.execute("""
        SELECT actor, kind, event_id, minute FROM events WHERE done=0 ORDER BY minute, seq
    """).fetchall()
    busy = {actor: dict(kind=kind, started=int(event_id.rsplit(":", 1)[1]), ends=end)
            for actor, kind, event_id, end in pending if kind in ACTIVITIES}
    choices = {key[7:]: json.loads(value) for key, value in
               db.execute("SELECT key,value FROM meta WHERE key GLOB 'choice:*'")}
    current = {}
    reasons = {}
    for actor, kind, event_id, end in pending:
        if kind in ACTIVITIES:
            choice = choices.get(actor, {})
            cause = None
            if choice.get("event_id") == event_id:
                reasons[actor] = choice["reason"]
                cause = choice.get("cause")
            current[actor] = line(actor, kind, cause, event_id)
    fields = ("fatigue", "energy", "sleepiness", "stress", "pain", "confidence",
              "motivation", "health", "mood")
    characters = []
    for name, attrs in graph.nodes.items():
        view = perspective(db, name)
        scores = {} if name in busy else {s.kind: s.total for s in scores_for(db, view)}
        speech = current.get(name) or line(name, "idle", None, f"{name}:{minute // 1440 + 1}")
        characters.append(dict(name=name, line=speech, location=view.location, memories=memories(db, name),
                               activity=busy.get(name), options=list(scores),
                               scores=scores, reason=reasons.get(name),
                               **{key: attrs[key] for key in fields}))
    journal = db.execute("SELECT note FROM journal ORDER BY id DESC LIMIT 25")
    return dict(minute=minute, characters=characters, autonomous=autonomous(db),
                next=next((end for _, kind, _, end in pending if kind in ACTIVITIES), None),
                journal=[row[0] for row in journal])
