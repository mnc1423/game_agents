"""Schedule and finish solo activities in game time."""
import world
from .clock import Clock
from .consequences import ACTIVITIES, apply_once
from .events import Event, Perspective


def start(db, kind, actor, location="camp") -> Event:
    if kind not in ACTIVITIES:
        raise ValueError("unknown activity")
    graph = world.load(db)
    if actor not in graph:
        raise ValueError("unknown actor")
    pending = db.execute("SELECT kind FROM events WHERE actor=? AND done=0", (actor,))
    if any(row[0] in ACTIVITIES for row in pending):
        raise ValueError("actor already busy")
    clock = Clock(db)
    view = Perspective(actor, clock.minute, location, graph.nodes[actor], graph[actor])
    options = ACTIVITIES[kind].propose(view)
    if not options:
        raise ValueError("infeasible activity")
    action = options[0]
    event = Event(f"{kind}:{actor}:{view.minute}", view.minute + action.duration_minutes,
                  action.kind, actor, location)
    clock.queue.schedule(event)
    return event


def advance(db, until) -> tuple[Event, ...]:
    if db.in_transaction:
        raise ValueError("advance requires an idle connection")
    clock = Clock(db)
    finished = []
    while True:
        with db:
            db.execute("BEGIN IMMEDIATE")
            due = clock.advance_to(until)
            if not due:
                return tuple(finished)
            if apply_once(db, due[0]):
                finished.append(due[0])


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
    fields = ("fatigue", "energy", "sleepiness", "stress", "pain", "confidence",
              "motivation", "health", "mood")
    characters = []
    for name, attrs in graph.nodes.items():
        view = Perspective(name, minute, "camp", attrs, graph[name])
        options = [] if name in busy else [
            kind for kind, action in ACTIVITIES.items() if action.propose(view)
        ]
        characters.append(dict(name=name, activity=busy.get(name), options=options,
                               **{key: attrs[key] for key in fields}))
    journal = db.execute("SELECT note FROM journal ORDER BY id DESC LIMIT 25")
    return dict(minute=minute, characters=characters, next=pending[0][3] if pending else None,
                journal=[row[0] for row in journal])
