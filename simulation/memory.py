"""Private episodes and patterns, derived at the current game minute."""
from collections import Counter, defaultdict
from dataclasses import dataclass

KINDS = {
    "shortshift": (40, -1, "{fact}", None),
    "report": (40, 0, "{fact}", None),
    "checked": (65, -1, "{fact}", None),
    "learned": (75, -1, "{fact}", None),
    "stopped": (70, 0, "{fact}", None),
    "reference": (50, 0, "{fact}", None),
    "betrayed": (90, -1, "{b} betrayed {a}", ("You keep betraying {person}", "{person} keeps betraying you")),
    "struck": (90, -1, "{b} slapped {a}", ("You keep hitting {person}", "{person} keeps hitting you")),
    "shouted": (45, -1, "{b} shouted at {a}", ("You keep shouting at {person}", "{person} keeps shouting at you")),
    "rescued": (90, 1, "{b} rescued {a}", ("You have rescued {person} again and again", "{person} has rescued you again and again")),
    "failure": (60, 0, "{a} and {b} failed a quest", "You often fail quests with {person}"),
    "success": (50, 1, "{a} and {b} completed a quest", "You often complete quests with {person}"),
    "apology": (50, 0, "{fact}", None),
    "repair": (50, 1, "{a} accepted an apology from {b}", "You often make amends with {person}"),
    "help": (30, 1, "{a} and {b} helped villagers", "You often help villagers with {person}"),
    "avoided": (25, -1, "{a} walked out to avoid {b}", ("{person} keeps walking out on you", "You keep walking out on {person}")),
    "aided": (30, 1, "{b} looked after {a}", ("You often look after {person}", "{person} often looks after you")),
    "escorted": (45, 1, "{b} took {a} to the healer", ("You often take {person} to the healer", "{person} often takes you to the healer")),
    "called": (45, 1, "{b} fetched the healer for {a}", ("You often fetch the healer for {person}", "{person} often fetches the healer for you")),
    "healed": (60, 0, "{fact}", None),
    "denied": (25, -1, "{b} turned down a request for help from {a}", ("You keep refusing to help {person}", "{person} keeps refusing to help you")),
    "unaided": (25, 0, "{b} did not want help from {a}", ("You keep turning down {person}'s help", "{person} keeps turning down your help")),
    "talked": (15, 1, "{a} talked with {b}", None),
    "refused": (20, -1, "{b} did not want to talk to {a}", ("You keep turning {person} away", "{person} keeps turning you away")),
    "eat": (20, 1, "{a} ate with {b}", "You often eat with {person}"),
    "gather": (20, 1, "{a} gathered food with {b}", "You often gather food with {person}"),
    "mine": (20, 1, "{a} worked with {b} in the old mine", "You often work with {person} in the mine"),
    "chapter": (70, 0, "{fact}", None),
    "shifts": (60, 0, "{fact}", None),
    "delivery": (60, 0, "{fact}", None),
    "thanks": (60, 0, "{fact}", None),
    "reproach": (60, -1, "{fact}", None),
    "work": (20, 1, "{a} worked with {b}", "You often work with {person}"),
    "dine": (20, 1, "{a} ate at the inn with {b}", "You often eat at the inn with {person}"),
    "train": (20, 1, "{a} trained with {b}", "You often train with {person}"),
    "study": (20, 1, "{a} studied with {b}", "You often study with {person}"),
    "rest": (20, 1, "{a} rested with {b}", "You often rest where {person} does"),
    "fish": (20, 1, "{a} went fishing with {b}", "You often go fishing with {person}"),
    "swim": (20, 1, "{a} went swimming with {b}", "You often go swimming with {person}"),
    "play dice": (20, 1, "{a} played dice with {b}", "You often play dice with {person}"),
    "make music": (20, 1, "{a} made music with {b}", "You often make music with {person}"),
    "clouds": (19, 0, "dark clouds were gathering", None),
    "absent": (60, 0, "{fact}", None),
    "searched": (60, 0, "{fact}", None),
    "lost": (45, 0, "{a} got lost in the forest", None),
    "returned": (45, 0, "{a} got back to camp alone after being lost in the forest", None),
    "search": (20, 1, "{a} searched the forest with {b}", "You often search the forest with {person}"),
    "scarce": (60, 0, "{fact}", None),
    "plenty": (60, 0, "{fact}", None),
    "dear": (60, 0, "{fact}", None),
    "cheap": (60, 0, "{fact}", None),
    "spoiled": (60, 0, "{fact}", None),
    "pact": (30, 1, "{a} and {b} agreed to eat camp food only when very hungry", None),
    "broke": (60, -1, "{a} ate early against the agreement with {b}", (None, "{person} keeps breaking your agreements")),
    "took": (25, -1, "{a} ate one of the last portions while {b} went hungry", (None, "{person} keeps eating while you go hungry")),
    "brought": (30, 1, "{a} brought food for {b} and the camp when it was short", (None, "{person} keeps bringing food when camp is short")),
    "stolen": (60, 0, "{fact}", None),
    "suspect": (60, 0, "{b} suspected {a} of a theft", None),
    "accused": (50, -1, "{b} accused {a} of a theft", ("You keep accusing {person}", "{person} keeps accusing you")),
    "stole": (45, 0, "{a} secretly stole from {b}", None),
    "stranger": (45, 0, "{fact}", None),
    "caught": (45, 0, "{fact}", None),
    "confessed": (45, -1, "{fact}", None),
    "keep watch": (20, 1, "{a} kept watch with {b}", "You often keep watch with {person}"),
    "tracks": (60, 0, "{fact}", None),
    "attacked": (45, 0, "{fact}", None),
    "fought": (45, 1, "{a} fought beside {b} when the camp was attacked", "You often fight beside {person}"),
    "protected": (80, 1, "{b} protected {a} when the camp was attacked", ("You have protected {person} again and again", "{person} has protected you again and again")),
    "deserted": (50, -1, "{a} fled the attack on the camp and left {b} behind", (None, "{person} keeps leaving you in danger")),
    "prepare defenses": (20, 1, "{a} prepared the camp's defenses with {b}", None),
    "traveler": (60, 0, "{fact}", None),
    "sold": (60, 0, "{fact}", None),
    "tale": (25, 0, "{fact}", None),
    "job": (60, 0, "{fact}", None),
    "jobgone": (60, 0, "{fact}", None),
    "meet traveler": (20, 1, "{a} met a traveler with {b}", None),
    "repair bridge": (35, 1, "{a} repaired the bridge with {b}", "You often take on jobs with {person}"),
    "quit": (50, -1, "{a} left the bridge job early and cost {b} the pay", (None, "{person} keeps leaving you with the work")),
    "letdown": (20, -1, "{a} and {b} never did the bridge job they had agreed on", None),
    "gift": (45, 1, "{b} gave {a} a trinket", ("You often give {person} presents", "{person} often gives you presents")),
    "festival": (60, 0, "{fact}", None),
    "attended": (35, 0, "{fact}", None),
    "attend festival": (40, 1, "{a} went to the festival with {b}", "You often celebrate with {person}"),
    "leftout": (30, -1, "{b} went to the festival without asking {a}", (None, "{person} keeps leaving you out")),
    "stoodup": (40, -1, "{a} did not come to the festival with {b} as agreed", (None, "{person} keeps letting you down")),
    "starved": (40, 0, "{fact}", None),
    "mauled": (80, 0, "{fact}", None),
    "clung": (35, 1, "{a} hid behind {b}, frightened", ("{person} often hides behind you when frightened", "You often hide behind {person} when frightened")),
    "wasted": (30, 0, "{fact}", None),
    "missed": (15, 0, "{a} and {b} never went to the festival they had agreed on", None),
    "quest": (60, 0, "{fact}", None),
    "questgone": (60, 0, "{fact}", None),
    "turned": (60, 0, "{fact}", None),
    "pulled": (35, -1, "{a} stayed behind after agreeing to go on a quest with {b}", (None, "{person} keeps backing out at the last moment")),
    "leftbehind": (45, -1, "{a} left for a quest without {b}, who had agreed to come", (None, "{person} keeps leaving you behind")),
    "letter": (70, 0, "{fact}", None),
    "errand": (30, 1, "{b} ran an errand in town for {a}", ("You often run errands for {person}", "{person} often runs errands for you")),
    "forgot": (35, -1, "{b} never ran the errand {a} had asked for", ("You keep forgetting errands for {person}", "{person} keeps forgetting your errands")),
    "lent": (35, 1, "{b} lent {a} some coins", ("You keep lending {person} coins", "{person} keeps lending you coins")),
    "gave": (45, 1, "{b} gave {a} some coins to keep", ("You keep giving {person} coins", "{person} keeps giving you coins")),
    "repaid": (25, 1, "{b} paid {a} back", (None, "{person} always pays you back")),
    "unpaid": (45, -1, "{a} did not pay {b} back in time", ("{person} keeps failing to pay you back", None)),
    "forgave": (40, 1, "{b} let {a} off a debt", None),
    "space": (45, 0, "{a} asked {b} for some distance", None),
    "respected": (30, 1, "{a} left {b} alone for a day as asked", None),
    "pressed": (30, -1, "{a} came up to {b} despite being asked to keep away", (None, "{person} keeps coming up to you when you want distance")),
    "plan": (50, 0, "{fact}", None),
    "aim": (45, 0, "{fact}", None),
    "achieved": (60, 0, "{fact}", None),
    "fellshort": (45, 0, "{fact}", None),
    "gaveup": (30, 0, "{fact}", None),
    "soldout": (19, 0, "{fact}", None),
    "buy food": (20, 1, "{a} went to market for food with {b}", "You often go to market with {person}"),
    "buy bandages": (20, 1, "{a} went to market for bandages with {b}", "You often go to market with {person}"),
    "buy medicine": (20, 1, "{a} went to market for medicine with {b}", "You often go to market with {person}"),
    "buy potion": (20, 1, "{a} went to market for a healing potion with {b}", "You often go to market with {person}"),
    "together": (10, 1, "{a} spent time with {b}", "You spend more time with {person} than with anyone else"),
}
# Passing facts, stated elsewhere while they matter.
PASSING = ("starved", "shifts", "delivery", "quest", "questgone", "plan", "space", "clouds", "soldout", "absent", "searched", "scarce", "plenty", "dear", "cheap", "spoiled", "stolen", "suspect", "tracks", "traveler", "sold", "job", "jobgone", "festival")
FORGOTTEN = 5
FAINT = 20
DAY = 1440
# Told from one side: who did it matters.
ONE_SIDED = ("pulled", "leftbehind", "betrayed", "struck", "shouted", "pressed", "rescued", "avoided", "refused", "aided", "escorted", "called", "unaided", "denied", "broke", "took", "brought", "accused", "confessed", "protected", "clung", "deserted", "quit", "gift", "leftout", "stoodup",
             "errand", "forgot", "lent", "gave", "repaid", "unpaid", "forgave")


@dataclass(frozen=True)
class Episode:
    kind: str
    subject: str
    other: str
    source: str
    age: int
    strength: float
    fact: str = ""
    id: int = 0


def strength(kind, age_minutes, source):
    importance = KINDS[kind][0]
    half_life = 30 if importance >= 80 else importance / 10
    value = importance * .5 ** (age_minutes / DAY / half_life)
    if importance >= 80:
        value = max(value, .6 * importance)
    if source.startswith("told:"):
        return value * .6
    return value * .8 if source == "seen" else value


def episodes(db, actor, minute, since=0):
    rows = db.execute("""
        SELECT kind,subject,other,source,minute,fact,id FROM observations
        WHERE observer=? AND minute BETWEEN ? AND ? AND kind!='whereabouts' ORDER BY minute DESC, id DESC
    """, (actor, since, minute))
    for kind, subject, other, source, when, fact, key in rows:
        if kind in KINDS:
            age = minute - when
            yield Episode(kind, subject, other, source, age, strength(kind, age, source), fact, key)


def recall(db, actor, minute, limit=4, linked=lambda e: False):
    """The strongest memories. Those linked to whoever is on their mind come up three times as easily."""
    latest = {}
    for e in episodes(db, actor, minute):
        latest.setdefault((e.kind, e.subject, e.other), e)
    remembered = (e for e in latest.values() if e.strength >= FORGOTTEN and e.kind not in PASSING
                  # Their own goal is stated elsewhere, with how far they have come.
                  and (e.kind, e.subject) != ("aim", actor))
    return sorted(remembered, key=lambda e: -e.strength * (3 if linked(e) else 1))[:limit]


def personal(db, actor, minute, since=0):
    for e in episodes(db, actor, minute, since):
        if e.source == "self" and e.other and actor in (e.subject, e.other):
            yield (e.other if actor == e.subject else e.subject), e


def impressions(db, actor, minute):
    counts = defaultdict(Counter)
    for person, e in personal(db, actor, minute, minute-30*DAY):
        subject = e.subject if e.kind in ONE_SIDED else actor
        counts[person][e.kind, subject] += 1
    shared = sorted((c["together", actor] for c in counts.values()), reverse=True) + [0, 0]
    result = {}
    for person, in db.execute("SELECT name FROM characters ORDER BY rowid"):
        best = 0
        for (kind, subject), count in counts.get(person, {}).items():
            importance, _, _, phrase = KINDS[kind]
            if phrase is None:
                continue
            if kind == "together" and (count < shared[0] or count < 1.25*shared[1]):
                continue
            if count < (6 if kind == "together" else 3) or importance*count <= best:
                continue
            if isinstance(phrase, tuple):
                phrase = phrase[subject == actor]
                if phrase is None:
                    continue
            best = importance*count
            result[person] = phrase.format(person=person) + "."
    return result


def warmth(db, actor, minute):
    # Only the strongest memory of each kind counts, so routine contact cannot pile up.
    strongest = defaultdict(dict)
    memories = list(personal(db, actor, minute))
    neutral_chats = {(person, e.age) for person, e in memories if e.kind in ("denied", "apology", "space")}
    for person, e in memories:
        # Neither an apology nor a refused request counts as a friendly chat.
        if e.kind == "apology" or (e.kind == "talked" and (person, e.age) in neutral_chats):
            continue
        if e.kind in ("betrayed", "struck", "shouted", "rescued", "refused", "aided", "escorted", "called", "denied", "accused", "protected", "gift",
                      "errand", "forgot", "lent", "gave", "repaid", "forgave") and actor != e.subject:
            continue
        if e.kind in ("pulled", "leftbehind", "avoided", "respected", "pressed", "broke", "took", "brought", "confessed", "deserted", "quit", "stoodup", "unpaid") and actor != e.other:
            continue
        strongest[person][e.kind] = max(e.strength, strongest[person].get(e.kind, 0))
    return {person: max(-5, min(5, round(sum(KINDS[k][1]*v for k, v in kinds.items()) / 20)))
            for person, kinds in strongest.items()}


def ago(minutes):
    if minutes < 60:
        return "just now" if minutes < 15 else f"{minutes} minutes ago"
    count, unit = (minutes // 60, "hour") if minutes < DAY else (minutes // DAY, "day")
    return f"{count} {unit}{'s' * (count > 1)} ago"


def sentence(text):
    return text[0].upper() + text[1:] + "."


def retold(actor, fact, me="you"):
    """A sighting names its witness first. That is "you" to themselves."""
    return me + fact[len(actor):] if fact.startswith(actor+" ") else fact


def memory_text(actor, e):
    a, b = ("you" if name == actor else name for name in (e.subject, e.other))
    if b == "you" and e.kind in ("success", "failure", "help", "together", "talked", "train", "study", "rest", "eat", "gather", "work", "dine", "buy food", "buy bandages", "buy medicine", "buy potion", "search", "pact", "keep watch", "fought", "prepare defenses", "meet traveler", "repair bridge", "letdown", "attend festival", "missed", "fish", "swim", "play dice", "make music"):
        a, b = b, a
    importance, _, phrase, _ = KINDS[e.kind]
    if e.kind == "protected" and e.fact.endswith("on the quest"):
        phrase = "{b} protected {a} on the quest"
    prefix = ""
    if importance >= FAINT and e.strength < FAINT:
        prefix = "You vaguely remember that "
    if e.source.startswith("told:"):
        prefix += f"{e.source[5:]} told you that "
    elif e.source == "seen" and not prefix:
        prefix = "you saw that "
    said = phrase.format(a=a, b=b, fact=retold(actor, e.fact))
    if e.source.startswith("told:"):
        said = retold(e.source[5:], said, "they")
    # What someone will do is about later, not about when it was decided.
    text = sentence(prefix + said + ("" if e.kind == "plan" else " " + ago(e.age)))
    if e.kind == "talked" and e.source == "self" and " said: " in e.fact:
        text += " " + e.fact
    return text
