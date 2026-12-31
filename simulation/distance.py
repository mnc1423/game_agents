"""A wish to keep away from someone who caused a hurt. Only a decision starts or ends it, never a mood or an apology."""
import json

from motivation.utility import regard
from .memory import DAY, ago

# The hurts that can lead to it: how the victim puts it, and whether the victim is the subject of the memory.
HURTS = {"struck": ("slapped you", True), "betrayed": ("betrayed you", True), "shouted": ("shouted at you", True), "accused": ("accused you of theft", True),
         "deserted": ("fled and left you behind", False), "confessed": ("stole from you", False), "quit": ("left you with the work", False),
         "stoodup": ("let you down", False), "broke": ("broke your agreement", False), "unpaid": ("did not pay you back in time", False)}
# Someone who decided to keep away sticks with it for a while.
HOLD = 4 * 60
# How long a request counts for the one who was asked, and how soon it can be repeated.
LASTS = 2 * DAY
# How often they can ask over the same hurt.
MOST = 3
RESENT = -60
QUIET, SPACE, NEAR = "distance", "space", "near"
REPLIES = ["accept:space", "refuse:space"]


def every(db):
    row = db.execute("SELECT value FROM meta WHERE key='distance'").fetchone()
    return json.loads(row[0]) if row else {}


def change(db, actor, other, **values):
    items = every(db)
    key = f"{actor}>{other}"
    items[key] = items.get(key, {}) | values
    db.execute("INSERT OR REPLACE INTO meta VALUES ('distance',?)", (json.dumps(items),))


def get(db, actor, other):
    """The latest wish of this kind, also when it is over."""
    return every(db).get(f"{actor}>{other}", {})


def active(db, actor):
    """Whom they are keeping away from."""
    return {key.split(">")[1]: item for key, item in every(db).items() if key.startswith(actor+">") and item["ended"] is None}


def asked(db, actor, minute):
    """Who asked them to keep away, as far as they know. They do not know when the other has quietly changed their mind."""
    return {key.split(">")[0]: item for key, item in every(db).items() if key.endswith(">"+actor)
            and item["asked"] is not None and minute-item["asked"] < LASTS and not item["released"]}


def hurt(db, actor, other):
    """The latest unsettled hurt from their own memory, as (id, kind, minute)."""
    settled = db.execute("SELECT json_extract(bond,'$.grievances')=0 FROM relations WHERE source=? AND target=?", (actor, other)).fetchone()
    if not settled or settled[0]:
        return
    for key, kind, minute, subject in db.execute(f"""
            SELECT id,kind,minute,subject FROM observations WHERE observer=? AND source='self' AND ? IN (subject,other)
            AND kind IN {tuple(HURTS)} ORDER BY minute DESC,id DESC""", (actor, other)):
        if HURTS[kind][1] == (subject == actor):
            return key, kind, minute


def can_start(db, actor, other):
    """Each hurt can lead to it once. After making peace with it, only a new one can."""
    item, latest = get(db, actor, other), hurt(db, actor, other)
    return bool(latest) and (not item or item["ended"] is not None and latest[0] > item["hurt"])


def can_end(db, actor, other, minute):
    item = active(db, actor).get(other)
    return bool(item) and minute-item["since"] >= HOLD


def can_ask(db, actor, other, minute):
    from .favors import around
    if other not in around(db, actor):
        return False
    item = active(db, actor).get(other)
    if not item:
        return can_start(db, actor, other)
    # Once they agreed and kept to it, there is nothing left to ask for.
    return item["asked"] is None or item["times"] < MOST and minute-item["asked"] >= DAY and (item["broken"] or not item["answer"])


def note(db, minute, actor, other, text):
    db.execute("INSERT INTO journal(actor,target,note) VALUES (?,?,?)",
               (actor, other, f"Day {minute//1440+1} {minute//60%24:02d}:{minute%60:02d} · {text}"))


def begin(db, actor, other, minute):
    key, kind, when = hurt(db, actor, other)
    change(db, actor, other, hurt=key, kind=kind, when=when, since=minute, times=0, asked=None, answer=None, kept=False, broken=False, released=False, ended=None)


def act(db, actor, choice, minute, why):
    """A decision only they know of."""
    verb, other = choice.split("@")
    if verb == QUIET:
        if not can_start(db, actor, other):
            raise ValueError("Nothing to keep away for")
        begin(db, actor, other, minute)
        note(db, minute, actor, other, f"{actor} decided to keep away from {other} · {why}")
    else:
        if not can_end(db, actor, other, minute):
            raise ValueError("Not keeping away")
        change(db, actor, other, ended=minute)
        note(db, minute, actor, other, f"{actor} stopped keeping away from {other} · {why}")


def offered(db, view):
    """What they can decide on their own, without telling anyone."""
    actor, minute = view.actor, view.minute
    found = {}
    for other in view.relationships:
        if can_start(db, actor, other):
            found[f"{QUIET}@{other}"] = f"keep away from {other} from now on, without telling them"
        elif can_end(db, actor, other, minute):
            found[f"{NEAR}@{other}"] = f"stop keeping away from {other}, without telling them. You will still remember what they did"
    return found


def settle(db, view):
    """Without a model, a deep hurt is reason enough, and it ends once the resentment is gone. That takes an accepted apology and some days."""
    for choice in offered(db, view):
        verb, other = choice.split("@")
        bond = view.relationships[other]
        if verb == QUIET and regard(bond) <= RESENT:
            act(db, view.actor, choice, view.minute, "it still hurts")
        elif verb == NEAR and not bond["resentment"] and view.minute-active(db, view.actor)[other]["since"] >= DAY:
            act(db, view.actor, choice, view.minute, "it hurts less now")


def told(db, actor, other, reply, minute, place, key):
    """They asked to their face. Both know it, whatever the answer. Return how each will remember it."""
    from .favors import remember
    if other not in active(db, actor):
        begin(db, actor, other, minute)
    yes = reply == "accept:space"
    item = get(db, actor, other)
    change(db, actor, other, asked=minute, times=item["times"]+1, answer=yes, broken=False, released=False)
    remember(db, "space", actor, other, minute, place)
    word = "agreed" if yes else "refused"
    note(db, minute, actor, other, f"{actor} asked {other} to keep away for now and {other} {word}")
    return {actor: f"You asked {other} to keep away from you for now and they {word}.",
            other: f"{actor} asked you to keep away from them for now and you {word}."}


def met(db, actor, other, minute, place, welcome):
    """Someone came over for a chat. Coming to a person who wanted distance is remembered, unless it was welcome after all."""
    item = get(db, other, actor)
    if actor in active(db, other) and other in asked(db, actor, minute) and minute-item["asked"] < DAY and not item["broken"] and not welcome:
        from .favors import remember
        change(db, other, actor, broken=True)
        remember(db, "pressed", actor, other, minute, place)
    if actor in asked(db, other, minute):
        # Coming over themselves tells the other that the distance no longer matters so much.
        change(db, actor, other, released=True)


def hourly(db, minute):
    from .favors import profile, remember
    for key, item in every(db).items():
        actor, other = key.split(">")
        if item["asked"] is not None and minute-item["asked"] >= DAY and not (item["kept"] or item["broken"] or item["released"]):
            change(db, actor, other, kept=True)
            remember(db, "respected", other, actor, minute, profile(db, actor)["location"])


def described(db, actor, minute):
    """Always stated, however long ago it began and whatever else is on their mind."""
    lines = []
    for other, item in active(db, actor).items():
        text = f"You decided to keep away from {other} {ago(minute-item['since'])}, because they {HURTS[item['kind']][0]} {ago(minute-item['when'])}."
        if item["asked"] is not None:
            text += f" You asked {other} to keep away from you {ago(minute-item['asked'])} and they {'agreed' if item['answer'] else 'refused'}."
            if item["broken"]:
                text += f" {other} came up to you all the same."
            elif item["kept"]:
                text += f" {other} left you alone for a day after that."
        lines.append(text)
    for other, item in asked(db, actor, minute).items():
        lines.append(f"{other} asked you to keep away from them {ago(minute-item['asked'])} and you {'agreed' if item['answer'] else 'refused'}.")
    return lines


def motive(view, other):
    a = view.attributes
    return dict(hurt=round(.5*min(100, -regard(view.relationships[other]))), personality=round(.2*a["courage"] + .2*a["pride"]))


def answer(view, other, roll):
    a = view.attributes
    if a["compassion"] + a["duty"] + a["patience"]*.3 >= 15 + roll%51:
        return "accept:space", "They have a right to that."
    return "refuse:space", "I go where I want."


VOICE = {
    "Wizard": dict(space="I would prefer some distance from you for now.", accept="As you wish. I shall keep away.", refuse="I will not rearrange my days for this."),
    "Knight": dict(space="Keep away from me for a while.", accept="Fine. I'll stay clear.", refuse="No. I go where I please."),
    "Cleric": dict(space="Please, I need some distance from you for now.", accept="I understand. I'll leave you in peace.", refuse="I'm sorry, I can't promise that."),
    "Ranger": dict(space="Give me some space, okay? A lot of it.", accept="Got it. I'm gone.", refuse="Nah, it's a small camp!"),
}


def say(speaker, choice):
    return VOICE[speaker][choice.partition(":")[0]]
