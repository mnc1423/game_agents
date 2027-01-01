"""One NPC's private knowledge graph. People are the points and each observation is a link between two of them.

The observations table holds the links: what happened, who was involved, when, and how this NPC knows.
Nothing here reads another NPC's links, except to hand over news that is told aloud.
"""
import re

from actions.defending import WARNING
from actions.visiting import OPEN, STAYS
from actions import questing
from actions import celebrating, market, scarcity, watching, weather
from . import absence, attack, celebrations, chapters, goals, plans, quests, shortage, theft, visitors
from .events import Event, Observation, phrase
from .memory import DAY, ago, episodes, memory_text
from .perception import move, save, tell

GOAL_WORDS = "my goal|spell|record|by heart|every part|great stone|save up|saved up|stock"
# News, and the words that give it away when said aloud.
NEWSWORTHY = {"shortshift": "shift|work.*early", "betrayed": "betray", "struck": "slap|hit|struck", "shouted": "shout|yell", "rescued": "rescue|saved", "failure": "fail", "success": "succe|won",
              "healed": "healer", "escorted": "healer", "called": "healer", "repair": "apolog", "avoided": "walked out|avoid", "aided": "looked after|treated|tended|nursed|cared for|cooked for|bought|helped|company",
              "refused": "refuse|turned .*(down|away)|not want to talk",
              "absent": "seen|saw|missing|gone", "searched": "search|looked", "returned": "back|home|return",
              "festival": "festival", "attended": "festival", "letter": "letter|news from home|burned|teacher|farm|at sea",
              "traveler": "travel", "tale": "travel|story|tale|said", "job": "bridge|job|notice", "jobgone": "bridge|job", "quit": "bridge|job",
              "gift": "gave|gift|trinket|present", "tracks": "track|wolves|bandit", "attacked": "attack", "protected": "protect", "deserted": "fled|flee|ran|left",
              "stolen": "stole|theft|thief|missing|took", "suspect": "suspect|stole|theft|thief|steal", "accused": "accus",
              "stranger": "stranger", "caught": "caught|thief", "confessed": "admit|confess|stole|gave back",
              "scarce": "forest|gather|harvest|berr", "plenty": "forest|gather|harvest", "dear": "price|cost|coin|expensive",
              "cheap": "price|cost|coin", "spoiled": "spoil|rot",
              "plan": r"(plan|going|will|'ll|head).*(afternoon|evening)|(afternoon|evening).*(plan|going|will|'ll|head)",
              "aim": GOAL_WORDS, "achieved": GOAL_WORDS, "fellshort": "fail", "gaveup": "g(i|a)ve(n)? up",
              "chapter": "quest|road|ruins|mine|wolves|bandits|child|vault|tunnel|miners", "shifts": "mine|shift", "delivery": "market|stock|traders", "thanks": "family|supplies", "reproach": "letter|family|child",
              "quest": "quest|notice", "questgone": "quest", "pulled": "quest", "leftbehind": "quest",
              "forgot": "errand|forgot|never", "lent": "lent|loan|borrow|owe", "gave": "gave|coins", "repaid": "paid", "unpaid": "paid|owe|debt", "forgave": "debt|owe",
              "mauled": "hurt|wound|died", "wasted": "potion",
              "clouds": "cloud|storm", "soldout": "sold out|run out|ran out|market.*(no|empty)"}
PROMISE_LASTS = 2 * DAY
SEARCH_AGAIN = 6 * 60


def near(e, people):
    """Whether a memory is linked to these people: they were part of it, or they told it."""
    return bool({e.subject, e.other, e.source.removeprefix("told:")} & set(people))


def promise(db, actor, other, kind, minute, place, key):
    for name, partner in ((actor, other), (other, actor)):
        # A second "later" counts against the same deadline and search allowance.
        made = next((m for who, what, m in open_promises(db, name, minute)
                     if (who, what) == (partner, kind)), minute)
        save(db, name, Observation(key, made, "self", "promised", name, partner, place, kind))


def drop(db, actor, other, kind):
    db.execute("""DELETE FROM observations WHERE observer=? AND kind='promised'
                  AND other=? AND fact=?""", (actor, other, kind))


def can_defer(db, actor, other, kind, minute):
    return sum((who, what) == (other, kind) for who, what, _ in open_promises(db, actor, minute)) < 2


def search_key(actor, other, kind):
    return f"search:{actor}:{other}:{kind}"


def can_search(db, view, other):
    # Include searches saved under individual promise kinds in older saves.
    last, = db.execute("SELECT max(CAST(value AS INTEGER)) FROM meta WHERE key GLOB ?",
                       (search_key(view.actor, other, "*"),)).fetchone()
    return last is None or view.minute-last >= SEARCH_AGAIN


def search(db, view, other, kind, place):
    key = search_key(view.actor, other, kind)
    db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", (key, str(view.minute)))
    move(db, view, Event(f"{key}:{view.minute}", view.minute, "look", view.actor, place, other))


def open_promises(db, actor, minute):
    """Plans made for later and not yet carried out, newest first, as (person, activity, minute)."""
    return db.execute("""
            SELECT p.other,p.fact,p.minute FROM observations p WHERE p.observer=? AND p.kind='promised'
            AND p.minute BETWEEN ?-(p.fact='attend festival')*2880 AND ? AND NOT EXISTS (SELECT 1 FROM observations d WHERE d.observer=p.observer
                AND d.kind=p.fact AND d.source='self' AND d.other=p.other AND d.minute>p.minute)
            ORDER BY p.minute DESC,p.id DESC""", (actor, minute-PROMISE_LASTS, minute)).fetchall()


def promises(db, actor, minute):
    found = {}
    for other, kind, made in open_promises(db, actor, minute):
        found.setdefault((other, kind), f"You and {other} said {ago(minute-made)} that you would {phrase(kind)} together{'' if kind == celebrating.KIND else ' later'}. "
                                        "You have not done it yet.")
    return list(found.values())[:3]


def keep(db, event):
    """Doing the promised thing side by side for an hour keeps the promise, even without agreeing again."""
    begun = int(event.event_id.rsplit(":", 1)[1])
    for other, kind, made in open_promises(db, event.actor, event.minute):
        if kind != event.kind:
            continue
        for key, end, done in db.execute("SELECT event_id,minute,done FROM events WHERE actor=? AND kind=? AND location=?",
                                         (other, kind, event.location)).fetchall():
            shared = (end if done else event.minute) - max(begun, made, int(key.rsplit(":", 1)[1]))
            if shared >= 60:
                for name, partner in ((event.actor, other), (other, event.actor)):
                    save(db, name, Observation(event.event_id+":kept", event.minute, "self", kind, name, partner,
                                               event.location, "kept a promise"))
                break


def fresh(db, actor, minute):
    """How old each passing fact can be and still matter. Nobody needs to be told of clouds under an open sky or once the storm is here."""
    sky = weather.now(db)
    place, = db.execute("SELECT json_extract(profile,'$.location') FROM characters WHERE name=?", (actor,)).fetchone()
    believed = shortage.believes(db, actor, minute)
    limits = {kind: scarcity.BELIEVED if bad in believed or kind != bad else -1 for bad, good in shortage.OPPOSITES.items() for kind in (bad, good)}
    for bad, good in shortage.OPPOSITES.items():
        if bad in believed:
            limits[good] = -1
    if mine := theft.known(db, actor, minute):
        limits |= dict(stolen=watching.FRESH, suspect=-1 if theft.answer(db, actor, mine[0]) else watching.FRESH)
    else:
        limits |= dict(stolen=-1, suspect=-1)
    limits["tracks"] = WARNING if attack.expected(db, actor, minute) else -1
    believed = visitors.senses(db, actor, minute)
    limits["festival"] = PROMISE_LASTS + DAY if celebrations.expected(db, actor, minute) is not None else -1
    limits |= dict(traveler=STAYS if "traveler" in believed else -1, sold=-1, job=OPEN if "job" in believed else -1,
                   jobgone=DAY if "job" not in believed else -1)
    offers = chapters.known(db, actor, minute)
    limits.update(shifts=4*DAY if "mine" in offers else -1, delivery=3*DAY if "delivery" in offers else -1, thanks=STAYS, reproach=4*DAY)
    known = quests.offer(db, actor, minute)
    limits |= dict(quest=questing.OPEN if known else -1, questgone=-1 if known else DAY)
    return limits | dict(spoiled=DAY, clouds=minute-sky["since"] if sky.get("phase") == "clouds" and place not in weather.OUTDOORS else -1,
                soldout=(minute-market.OPENS*60) % DAY)


def untold(db, actor, other, minute):
    """What this NPC knows that the other was not part of and has not heard from them, most pressing first."""
    told = {fact for fact, in db.execute(
        "SELECT fact FROM observations WHERE observer=? AND kind='told' AND other=?", (actor, other))}
    aim = goals.get(db, actor)
    recent, missing = fresh(db, actor, minute), absence.absent(db, actor, minute, recent=True)
    ahead = plans.news(db, actor, minute)
    found = [e for e in episodes(db, actor, minute)
             if e.kind in NEWSWORTHY and not near(e, [other]) and not (e.kind == "attended" and other in e.fact) and str(e.id) not in told and e.strength >= 10
             and (e.age <= recent[e.kind] if e.kind in recent else e.kind != "absent" or missing.get(e.other, {}).get("fact") == e.fact)
             and (e.kind != "searched" or e.other in missing)
             and (e.kind != "plan" or (e.subject, e.fact) in ahead)
             # Of goals, only their own present one is worth announcing.
             and (e.kind != "aim" or (e.subject == actor and minute-e.age == aim.get("since")))]
    return sorted(found, key=lambda e: (e.kind != "tracks", e.kind != "clouds", e.kind != "absent", -e.strength))


def news(db, actor, other, minute, limit=2):
    """What to offer as something to tell, by observation ID."""
    return {e.id: memory_text(actor, e) for e in untold(db, actor, other, minute)[:limit]}


def mentioned(db, actor, other, minute, words):
    """News given away in a spoken line: it names everyone else involved and what happened."""
    return {e.id for e in untold(db, actor, other, minute)
            if all(name in words for name in {e.subject, e.other} - {actor, None}) and re.search(NEWSWORTHY[e.kind], words, re.I)}


def share(db, actor, other, observation, minute, place, mind=None):
    tell(db, actor, other, observation, mind)
    save(db, actor, Observation(f"told:{observation}:{other}", minute, "self", "told", actor, other, place, str(observation)))
