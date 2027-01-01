"""The innkeeper asks one person about a five-day post."""
from actions import lost, working
from actions.helping import signs
from motivation.utility import regard
from . import favors, helping, visitors
from .consequences import began
from .events import Observation
from .happenings import journal, people, roll
from .memory import DAY, episodes, memory_text
from .perception import nearby, perspective, save

FORTNIGHT = 14 * DAY
FAULTS = {"shortshift", "forgot", "stoodup", "unpaid", "pulled"}  # only notes that say whose fault it was
GOOD = {"aided", "rescued", "protected", "errand", "repaid", "gave", "lent", "gift"}
OPTIONS = {
    "back": "Say yes and mention nothing else. They get the post.",
    "trial": "Say yes and tell what happened. They get one shift on trial.",
    "no": "Say no and tell what happened. They do not get the post.",
    "pass": "Say you would rather not answer. The innkeeper keeps looking.",
}


def post(db, minute):
    job = visitors.get(db, "post")
    return job if minute < job.get("until", 0) else {}


def status(db, minute):
    if job := post(db, minute):
        trial = " on trial" if job["trial"] else ""
        return f"{job['name']} has the inn post{trial} until day {job['until']//DAY+1} at {job['until']//60%24:02d}:{job['until']%60:02d}. A shift pays 12 coins."


def responsible(e):
    return e.other if e.kind == "forgot" else e.subject


def pair(db, minute):
    busy = helping.occupied(db)
    available = [n for n in people(db) if n not in busy and helping.profile(db, n)["location"] != lost.PLACE]
    fit = [n for n in available if not working.blocked(perspective(db, n))]
    found = []
    for actor in available:
        if visitors.get(db, "barred:"+actor).get("until", 0) > minute:
            continue
        view = perspective(db, actor)
        for e in episodes(db, actor, minute, minute-FORTNIGHT):
            name = responsible(e)
            if e.kind in FAULTS and name in fit and name != actor:
                found.append((regard(view.relationships[name]), view, name, e))
    if found:
        return max(found, key=lambda item: item[0])[1:]


def decision(db, view, name, lapse, mind):
    actor, minute = view.actor, view.minute
    good = [memory_text(actor, e) for e in episodes(db, actor, minute, minute-FORTNIGHT)
            if e.kind in GOOD and e.other == name][:3]
    question = (f'The innkeeper asks about {name}: "Can I count on them?" Your answer decides. '
                "The post lasts five days. Each day one shift counts as steady work and pays 12 coins instead of 8. "
                "A completed trial shift secures the rest of the post.\n"
                + " ".join([memory_text(actor, lapse), *good]))
    ask = getattr(mind, "reference", None)
    pick = ask(db, actor, question, OPTIONS) if ask else None
    if isinstance(pick, dict) and all(isinstance(pick.get(k), str) and pick[k].strip() for k in ("choice", "say", "thought")) and pick["choice"] in OPTIONS and len(pick["say"]) <= 160:
        return pick["choice"], pick["say"].strip()

    a = view.attributes
    bond = regard(view.relationships[name]) + 5*len(good)
    duty = (a["duty"] + a["honesty"] - a["loyalty"] - 50) / 2
    harm = dict(unpaid=30, pulled=25, stoodup=20, forgot=15).get(lapse.kind, 10)
    if lapse.kind == "shortshift" and " early to help " in lapse.fact:
        harm = -20
    elif lapse.kind == "shortshift" and " looked " in lapse.fact:
        harm = -5
    scores = {"back": bond-duty-harm, "trial": bond/2+duty, "no": duty+harm-bond, "pass": 25-abs(bond)/2}
    choice = max(scores, key=lambda k: scores[k]+roll(db, "reference", minute, actor, lapse.id, k)%51)
    line = dict(back=f"Yes, you can count on {name}.", trial="Yes. ", no="No. ").get(choice, "I'd rather not answer.")
    if choice in ("trial", "no"):
        line += lapse.fact.rstrip(".") + "."
    return choice, line


def remember(db, minute, actor, name, fact):
    save(db, actor, Observation(f"reference:{minute}:{actor}:{name}:{fact}", minute, "self", "reference", actor, name,
                                helping.profile(db, actor)["location"], fact))


def ask(db, minute, mind=None, manual=False):
    if post(db, minute):
        if manual:
            raise ValueError("The inn post is already filled.")
        return
    match = pair(db, minute)
    if not match:
        if manual:
            raise ValueError("No one available knows of a recent broken commitment by someone fit for work.")
        return
    view, name, lapse = match
    actor = view.actor
    choice, line = decision(db, view, name, lapse, mind)
    hired = choice in ("back", "trial")
    result = {"back": f"{name} got the post", "trial": f"{name} got a trial shift",
               "no": f"{name} did not get the post", "pass": "the innkeeper kept looking"}[choice]
    journal(db, minute, f'The innkeeper asked {actor} about {name}. {actor} said, “{line}”')
    journal(db, minute, result[0].upper()+result[1:]+".")
    remember(db, minute, actor, name, f"The innkeeper asked {actor} about {name}. {actor} said, “{line}”")
    news = f"The innkeeper asked {actor} for a reference and told {name} the result. " + result[0].upper()+result[1:]
    if choice in ("trial", "no"):
        news += f". The innkeeper said {actor} mentioned that {lapse.fact}"
    remember(db, minute, name, actor, news)
    if hired:
        visitors.put(db, "post", dict(name=name, actor=actor, start=minute, until=minute+5*DAY, trial=choice=="trial", silent=choice=="back"))
        favors.warm(db, name, actor, trust=2)
        favors.shift(db, name, "gratitude", min(100-helping.profile(db, name)["gratitude"], 4 if choice=="back" else 2))
    elif choice == "no":
        favors.warm(db, name, actor, trust=-2, resentment=3)


def wage(db, event, end, ordinary, profile, helper):
    name = event.actor
    job = post(db, end)
    covered = job and job["name"] == name and began(event) >= job["start"]
    if end >= event.minute:
        if not covered or job.get("day") == end//DAY:
            return ordinary
        if job["trial"]:
            job["trial"] = False
            journal(db, end, f"{name} finished the trial shift and kept the post.")
            remember(db, end, name, job["actor"], f"{name} finished the trial shift and kept the post")
        visitors.put(db, "post", dict(job, day=end//DAY))
        return 12

    fact = f"{name} left a shift at the inn early"
    looks = signs(profile).get("feed", "")
    if helper:
        fact += " to help " + helper
    elif "exhausted" in looks or "hungry" in looks:
        fact += " and looked " + looks
    for witness in nearby(db, "inn"):
        source = "self" if witness == name else "seen"
        save(db, witness, Observation(event.event_id+":early", end, source, "shortshift", name, None, "inn", fact))
    if covered and job["silent"]:
        actor = job["actor"]
        text = f"The innkeeper told {actor} that {name} left a shift early and that {actor} had left out an earlier incident"
        remember(db, end, actor, name, text)
        journal(db, end, text+".")
        visitors.put(db, "barred:"+actor, dict(until=end+FORTNIGHT))
        visitors.put(db, "post", dict(job, silent=False))
    elif covered and job["trial"]:
        text = f"{name} left the trial shift early and lost the post"
        for person in (name, job["actor"]):
            remember(db, end, person, job["actor"] if person == name else name, text)
        journal(db, end, text+".")
        visitors.put(db, "post", {})
    return ordinary
