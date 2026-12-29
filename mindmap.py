"""What each NPC knows, for the Knowledge page. The player sees every mind. The NPCs never do."""
from simulation.clock import Clock
from simulation.knowledge import NEWSWORTHY, promises
from simulation.memory import KINDS, ago, memory_text, recall
from simulation.perception import perspective
from characters.speech import at, bond_text


def mind(db, actor, names, minute):
    view = perspective(db, actor)
    seen = {m.subject: f"last seen {at(m.place)} {ago(minute-m.minute)}" if m.place != view.location else "here now"
            for m in view.memories}
    links = [dict(a=e.subject, b=e.other, how=e.source.split(":")[0], by=e.source.partition(":")[2],
                  text=memory_text(actor, e), strength=round(e.strength))
             for e in recall(db, actor, minute, 50)]
    return dict(place=view.location, links=links, promises=promises(db, actor, minute),
                people={n: dict(feeling=bond_text(n, view.relationships[n]), seen=seen.get(n, "whereabouts unknown"))
                        for n in names if n != actor})


def spread(db, minute, limit=12):
    """Each recent piece of news, and how every NPC who knows it came to know."""
    found = {}
    for observer, event, kind, a, b, source, when, fact in db.execute("""
            SELECT observer,event_id,kind,subject,other,source,minute,fact FROM observations
            WHERE minute<=? ORDER BY minute DESC,id""", (minute,)):
        if kind in NEWSWORTHY:
            row = found.setdefault((event, kind), dict(kind=kind, a=a, b=b, fact=fact, ago=ago(minute-when), known={}))
            row["known"][observer] = ("told by " + source[5:] if source.startswith("told:") else
                                      "was part of it" if source == "self" else "saw it")
    rows = list(found.values())[:limit]
    for row in rows:
        row["text"] = KINDS[row.pop("kind")][2].format(a=row.pop("a"), b=row.pop("b"), fact=row.pop("fact"))
        row["text"] = row["text"][0].upper() + row["text"][1:]
    return rows


def everything(db):
    minute = Clock(db).minute
    names = [name for name, in db.execute("SELECT name FROM characters ORDER BY rowid")]
    return dict(minute=minute, minds={n: mind(db, n, names, minute) for n in names}, news=spread(db, minute))
