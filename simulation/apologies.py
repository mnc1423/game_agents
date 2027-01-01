"""An apology refers to the speaker's own observation of a particular incident."""
from dataclasses import dataclass, field

import world
from .events import Observation
from .knowledge import PROMISE_LASTS
from .memory import DAY, ago
from .perception import save

REASONS = dict(betrayed="betraying {}", struck="slapping {}", shouted="shouting at {}", accused="wrongly accusing {} of theft",
               confessed="stealing from {}", broke="eating early despite the agreement with {}",
               unpaid="not paying {} back in time", deserted="running away and leaving {} behind during the attack")
# Resentment lost per day once every grievance is settled.
HEALING = 2
# How much guilt weighs without a model at first, and how long until time alone has eased it.
GUILT, GUILT_LASTS = 60, 5*DAY
WEIGHS = 10
ANSWERS = dict(accept="accepted the apology", time="asked for time", refuse="refused the apology")
REPLIES = [verb+":apology" for verb in ANSWERS]
AMENDS = dict(aided="helped", repaid="paid back", errand="ran an errand for", gift="gave a present to", gave="gave coins to", confessed="returned stolen coins to", respected="gave the space they asked for to")


def grievance(db, victim, speaker, amount):
    db.execute("""UPDATE relations SET bond=json_set(bond,
                  '$.grievances',json_extract(bond,'$.grievances')+1,
                  '$.resentment',min(100,json_extract(bond,'$.resentment')+?))
                  WHERE source=? AND target=?""", (amount, victim, speaker))


def heal(db):
    """Each midnight, what is left of a settled hurt fades a little."""
    db.execute("""UPDATE relations SET bond=json_set(bond,'$.resentment',max(0,json_extract(bond,'$.resentment')-?))
                  WHERE json_extract(bond,'$.grievances')=0 AND json_extract(bond,'$.resentment')>0""", (HEALING,))


@dataclass
class Incident:
    id: int
    kind: str
    when: int
    attempts: list[tuple[int, str]] = field(default_factory=list)
    amends: list[tuple[int, str]] = field(default_factory=list)

    def ready(self, minute):
        if not self.attempts:
            return True
        when, answer = self.attempts[-1]
        return (len(self.attempts) < 3 and minute-when >= DAY
                and (answer == "time" or any(t > when for t, _ in self.amends)))

    def description(self, other):
        return REASONS[self.kind].format(other)

    def facts(self, other, minute):
        text = f"You remember {self.description(other)} {ago(minute-self.when)}."
        if not self.attempts:
            text += " You have not apologized for it."
        for when, answer in self.attempts:
            text += f" You apologized {ago(minute-when)} and {other} {ANSWERS[answer]}."
        for when, action in self.amends:
            text += f" You {action} {other} {ago(minute-when)}."
        return text


def incidents(db, speaker, listener, minute):
    """Replay only personal observations. A player repair settles the oldest outstanding hurt."""
    count, = db.execute("SELECT json_extract(bond,'$.grievances') FROM relations WHERE source=? AND target=?",
                        (listener, speaker)).fetchone()
    if not count:
        return []
    pending, promises = {}, {}
    rows = db.execute("""
        SELECT id,event_id,minute,kind,fact FROM observations WHERE observer=? AND source='self' AND minute<=?
        AND ((subject=? AND other=? AND kind IN ('betrayed','struck','shouted','accused','repair','gift','gave','aided','escorted','called','errand','repaid'))
          OR (subject=? AND other=? AND kind NOT IN ('betrayed','struck','shouted','accused','repair','gift','gave','aided','escorted','called','errand','repaid')))
        ORDER BY minute,id""", (speaker, minute, listener, speaker, speaker, listener))
    for oid, key, when, kind, fact in rows:
        if kind == "promised":
            promises[fact] = when
            continue
        # An agreed outing is recorded by its activity. Independently doing
        # the same thing together for an hour explicitly says it was kept.
        made = promises.pop(kind, None)
        lasts = PROMISE_LASTS * (2 if kind == "attend festival" else 1)
        kept = fact == "kept a promise" or (made is not None and 0 < when-made <= lasts)
        if kind == "repair":
            original = key.removeprefix("repair:")
            if key.startswith("repair:") and original.isdigit():
                pending.pop(int(original), None)
            elif pending:
                pending.pop(next(iter(pending)))
            continue
        if kind == "apology":
            _, original, answer, _ = key.split(":")
            if item := pending.get(int(original)):
                item.attempts.append((when, answer))
            continue
        if kind == "accused":
            if not key.startswith("accused:"):
                continue
            answer = db.execute("""SELECT subject FROM observations WHERE observer=? AND event_id=?
                                   AND kind IN ('caught','confessed','stranger') AND minute<=? LIMIT 1""",
                                (speaker, "answer:"+key.split(":")[1], minute)).fetchone()
            if answer == (listener,):
                continue
            if not answer:
                # Reserve its place for player repairs, without offering it.
                pending[oid] = None
                continue
        if kind in REASONS:
            # A confession's event key identifies the minute of the theft.
            stolen = key.removeprefix("answer:")
            occurred = int(stolen) if kind == "confessed" and stolen.isdigit() else when
            pending[oid] = Incident(oid, kind, occurred)
        if kind in ("gift", "gave", "aided", "escorted", "called", "errand", "repaid", "respected") or kept or (kind == "confessed" and "gave" in fact):
            for item in pending.values():
                if item:
                    item.amends.append((when, AMENDS.get(kind, "kept a promise to")))
    return [item for item in pending.values() if item][-count:]


def guilt(a, items, minute):
    """How heavily the worst unsettled wrong weighs on whoever did it. Time and every amends ease it, pride shuts it out."""
    conscience = max(0, min(1, (a["duty"] + a["compassion"] - .5*a["pride"])/100))
    return max((round(GUILT*conscience*max(0, 1-(minute-i.when)/GUILT_LASTS) / 2**len(i.amends)) for i in items), default=0)


def available(db, speaker, listener, minute):
    items = incidents(db, speaker, listener, minute)
    if not items:
        return
    if db.execute("""SELECT 1 FROM observations WHERE observer=? AND kind='apology' AND event_id LIKE 'apology:%:time:%'
                     AND (subject=? OR other=?) AND minute>? AND minute<=?""",
                  (speaker, listener, listener, minute-DAY, minute)).fetchone():
        return
    return next((item for item in items if item.ready(minute)), None)


def finish(db, item, speaker, listener, answer, minute, place):
    fact = f"{speaker} apologized for {item.description(listener)} and {listener} {ANSWERS[answer]}"
    key = f"apology:{item.id}:{answer}:{minute}"
    for name in (speaker, listener):
        save(db, name, Observation(key, minute, "self", "apology", speaker, listener, place, fact))
    if answer == "accept":
        world.apply_change(db, world.load(db), dict(actor=listener, target=speaker, kind="repair"), f"repair:{item.id}")
    stamp = f"Day {minute//1440+1} {minute//60%24:02d}:{minute%60:02d}"
    db.execute("INSERT INTO journal(actor,target,note) VALUES (?,?,?)", (speaker, listener, f"{stamp} · {fact}"))
    return fact + "."


def motive(view, other, item):
    if view.minute-item.when < 180:
        return
    a = view.attributes
    return dict(duty=a["duty"], compassion=a["compassion"], pride=-a["pride"],
                closeness=round(.4*view.relationships[other]["friendship"]), regret=15)


def answer(view, other, item, roll):
    hurt = view.relationships[other]["resentment"]
    days = (view.minute-item.when) / DAY
    value = (view.attributes["forgivingness"] - hurt + min(20, days*6)
             + min(24, 12*len(item.amends)) + roll%11 - 5)
    if value >= 25:
        return "accept:apology", "I can forgive that."
    if value >= 0:
        return "time:apology", "I need more time."
    return "refuse:apology", "It still hurts too much."


VOICE = {
    "Wizard": dict(apologize="I was wrong. I apologize for {}.", accept="Apology accepted. Let us move on.",
                   time="I need time to think it over.", refuse="I cannot forgive that."),
    "Knight": dict(apologize="I was out of line. Sorry for {}.", accept="We're square.",
                   time="Give me a day.", refuse="No. Words won't fix it."),
    "Cleric": dict(apologize="I'm so sorry for {}. I hurt you.", accept="Thank you for saying that. I forgive you.",
                   time="Please give me a little time.", refuse="I'm sorry, I can't forgive that."),
    "Ranger": dict(apologize="I messed up! I'm sorry for {}.", accept="All right! Let's put it behind us.",
                   time="Whoa, give me some time!", refuse="No way. That cut deep!"),
}
