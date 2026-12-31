"""Each NPC's own goal: chosen, worked on, set aside, reached or given up. Saved in meta, so it survives restarts."""
import json

from actions import attempting, exploring, food as food_rules, lost, weather
from motivation.goals import AGAIN, DAILY, GOALS, HOUR, PAUSE, SETBACK, STALLED, TOGETHER, chance, serves
from .events import Observation
from .memory import ago

GIVE_UP = "give up goal"
PRACTICE = {"study": "study", "train": "training", "fish": "fishing", "make music": "practice"}


def get(db, actor, key="goal"):
    row = db.execute("SELECT value FROM meta WHERE key=?", (f"{key}:{actor}",)).fetchone()
    return json.loads(row[0]) if row else {}


def put(db, actor, value, key="goal"):
    db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", (f"{key}:{actor}", json.dumps(value)))


def profile(db, actor):
    return json.loads(db.execute("SELECT profile FROM characters WHERE name=?", (actor,)).fetchone()[0])


def candidates(db, actor, minute):
    """Goals that suit them and that they have not finished or dropped lately."""
    a, before = profile(db, actor), get(db, actor, "goals")
    return [key for key, goal in GOALS.items() if actor in goal.fits
            and (key not in before or minute-before[key] >= AGAIN)
            and not (goal.held and all(a[item] >= amount for item, amount in goal.held.items()))]


def choosing(db, view):
    """The goals to pick from, if now is a time to think about one."""
    goal = get(db, view.actor)
    if goal.get("key") or view.minute < goal.get("next", 0) or view.attributes.get("raid") or lost.is_lost(view):
        return []
    return candidates(db, view.actor, view.minute)


def later(db, actor, minute):
    put(db, actor, dict(next=minute+PAUSE))


def note(db, actor, minute, text):
    db.execute("INSERT INTO journal(actor,target,note) VALUES (?,NULL,?)",
               (actor, f"Day {minute//1440+1} {minute//60%24:02d}:{minute%60:02d} · {actor} {text}"))


def remember(db, actor, minute, kind, fact, seen=False):
    """Whoever is with them now sees a success or a failure. A plan is their own until they tell someone."""
    from .perception import nearby, save
    place = profile(db, actor)["location"]
    for name in nearby(db, place) if seen else [actor]:
        save(db, name, Observation(f"{kind}:{actor}:{minute}", minute, "self" if name == actor else "seen", kind, actor, None, place, f"{actor} {fact}"))


def take(db, actor, key, minute, why):
    put(db, actor, dict(key=key, since=minute, last=None, progress=0, today=[0, 0], seen=[], tries=0, failed=None))
    remember(db, actor, minute, "aim", f"set out to {GOALS[key].aim}")
    note(db, actor, minute, f"set a goal: {GOALS[key].aim} · {why}")


def end(db, actor, minute):
    before = get(db, actor, "goals")
    put(db, actor, before | {get(db, actor)["key"]: minute}, "goals")
    later(db, actor, minute)


def give_up(db, actor, minute, why):
    aim = GOALS[get(db, actor)["key"]].aim
    end(db, actor, minute)
    remember(db, actor, minute, "gaveup", f"gave up on a goal: to {aim}")
    note(db, actor, minute, f"gave up on a goal: {aim} · {why}")


def can_give_up(goal, minute):
    return bool(goal) and minute-goal["since"] >= 1440


def stalled(goal, minute):
    return bool(goal.get("key")) and minute-max(goal["since"], goal["last"] or 0) >= STALLED


def reach(db, actor, minute):
    done = GOALS[get(db, actor)["key"]].done
    end(db, actor, minute)
    remember(db, actor, minute, "achieved", done, seen=True)
    note(db, actor, minute, f"reached a goal: {done}")
    shift(db, actor, attempting.SUCCESS)


def shift(db, actor, changes):
    a = profile(db, actor)
    for key, delta in changes.items():
        a[key] = max(0, min(100, a[key]+delta))
    db.execute("UPDATE characters SET profile=? WHERE name=?", (json.dumps(a), actor))


def practiced(goal, minute):
    """Minutes that already counted today."""
    day, done = goal["today"]
    return done if day == minute//1440 else 0


def worked(db, event, end, food):
    """Count what an activity brought, even one that was cut short."""
    goal = get(db, event.actor)
    if not goal.get("key"):
        return
    wanted = GOALS[goal["key"]]
    gained = 0
    if event.kind == wanted.measure in PRACTICE:
        gained = end - max(goal["since"], int(event.event_id.rsplit(":", 1)[1]))
        day, done = end//1440, practiced(goal, end)
        gained = min(DAILY-done, int(gained*TOGETHER) if event.target else gained)
        # What counts is how hungry they were when they began, which is what they were told.
        if profile(db, event.actor)["hunger"] - food_rules.AWAKE_RATE*(end-int(event.event_id.rsplit(":", 1)[1]))//HOUR >= food_rules.DRAIN_FROM:
            gained //= 2
        goal["today"] = [day, done+max(0, gained)]
    elif wanted.measure == "food" and serves(senses(db, event.actor, profile(db, event.actor), end), event.kind):
        gained = food
    if gained > 0:
        put(db, event.actor, goal | dict(progress=min(wanted.amount, goal["progress"]+gained), last=end))


def finished(db, event):
    """After an activity runs its full time: a new place seen, a test taken, or a goal reached."""
    actor, minute = event.actor, event.minute
    goal = get(db, actor)
    if not goal.get("key"):
        return
    wanted = GOALS[goal["key"]]
    if event.kind == exploring.KIND and wanted.measure == "explore" and event.location not in goal["seen"]:
        goal = goal | dict(seen=goal["seen"]+[event.location], progress=goal["progress"]+1, today=[minute//1440, DAILY], last=minute)
        put(db, actor, goal)
    if event.kind == attempting.KIND and wanted.test and goal["progress"] >= wanted.amount:
        from .happenings import roll
        if roll(db, attempting.KIND, actor, minute) % 100 < chance(profile(db, actor), goal["tries"]):
            return reach(db, actor, minute)
        put(db, actor, goal | dict(progress=wanted.amount-SETBACK, tries=goal["tries"]+1, failed=minute, last=minute))
        remember(db, actor, minute, "fellshort", f"tried to {wanted.test} and failed", seen=True)
        note(db, actor, minute, f"tried to {wanted.test} and failed")
        return shift(db, actor, attempting.FAILURE)
    a = profile(db, actor)
    if wanted.held and all(a[item] >= amount for item, amount in wanted.held.items()) or (
            not wanted.held and not wanted.test and goal["progress"] >= wanted.amount):
        reach(db, actor, minute)


def senses(db, actor, a, minute):
    """The goal as the NPC knows it, for their perspective."""
    goal = get(db, actor)
    if not goal.get("key"):
        return None
    wanted = GOALS[goal["key"]]
    return goal | dict(full=practiced(goal, minute) >= DAILY, ready=bool(wanted.test) and goal["progress"] >= wanted.amount, held={item: a.get(item, 0) for item in wanted.held})


def progress(goal):
    """How far along they are, in words."""
    wanted = GOALS[goal["key"]]
    if goal["ready"]:
        return f"All {wanted.amount//HOUR} hours of {PRACTICE[wanted.measure]} done"
    if wanted.test:
        return f"{goal['progress']/HOUR:.3g} of {wanted.amount//HOUR} hours of {PRACTICE[wanted.measure]} done"
    if wanted.measure == "food":
        return f"{goal['progress']} of {wanted.amount} portions brought"
    if wanted.measure == "explore":
        return f"{len(goal['seen'])} of {wanted.amount} parts explored"
    return " and ".join(f"{min(goal['held'][item], amount)} of {amount} "
                        + dict(medicine="doses of medicine", bandages="rolls of bandages", coins="coins")[item] for item, amount in wanted.held.items())


def summary(a):
    """One line for the player."""
    if goal := a.get("goal"):
        return f"{GOALS[goal['key']].aim} · {progress(goal)}"


def described(a, minute):
    """The goal line in an NPC's own notes. Facts only."""
    goal = a.get("goal")
    if not goal:
        return []
    wanted = GOALS[goal["key"]]
    text = [f"Your goal: {wanted.aim}. {progress(goal)}."]
    if wanted.measure == "explore":
        text.append("Still unknown to you: the " + ", the ".join(part for part in weather.PARTS if part not in goal["seen"]) + ".")
    if goal["failed"] is not None:
        text.append(f"You tried to {wanted.test} {ago(minute-goal['failed'])} and failed.")
    if goal["ready"]:
        text.append(f"What is left is to {wanted.test}.")
    elif wanted.test:
        text.append(f"After that you still have to {wanted.test}. An hour of {PRACTICE[wanted.measure]} together with someone counts as one and a half. "
                    f"More than {DAILY//HOUR} hours a day do not help" + (", and today's are done." if goal["full"] else ".")
                    + (" You are too hungry to do it well: until you eat, an hour counts only half." if a["hunger"] >= food_rules.DRAIN_FROM and not goal["full"] else ""))
    text.append(f"You set this goal {ago(minute-goal['since'])}" + (
        "." if wanted.held else " and have not worked on it yet." if goal["last"] is None else f" and last worked on it {ago(minute-goal['last'])}."))
    return text
