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
