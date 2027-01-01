"""Do characters keep away from someone who slapped them, turn down an invitation to where that person is, and ever let it be over?

Three questions, each with the same moment without the slap or without the reason beside it. "Them" is who did it.

.venv/bin/python -m lab.keeping MODEL_ID
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import partial
import json
from pathlib import Path

import world
from lab.asking import steady
from lab.awareness import START, change, stage
from models import agent
from models.model_catalog import discover, runner
from simulation import activities as sim, distance, shouting, talking
from simulation.events import phrase
from simulation.memory import DAY
from simulation.perception import perspective

RESULTS = Path(__file__).parent.parent / "docs" / "experiments" / "keeping.json"
EACH, WORKERS = 4, 4
# What happened, as steps before now: (minutes ago, what).
SLAP, SHOUT, KEEP, ASK, SORRY = "slap", "shout", "keep away", "ask for space", "apology"
AFTER, INVITED, ENDING = "After a slap", "Invited by someone else", "Over or not"
CASES = {
    AFTER: {f"{what}, {where}": (steps, place) for where, place in (("they are here", "camp"), ("they are at the library", "library"))
            for what, steps in (("No slap", []), ("Slapped an hour ago", [(60, SLAP)]))},
    # The invitation is always to the library.
    INVITED: {f"{what}, {where}": (steps, place) for where, place in (("they are there", "library"), ("they are at the inn", "inn"))
              for what, steps in (("No slap", []), ("Slapped yesterday", [(1500, SLAP)]), ("Keeping away since yesterday", [(1500, SLAP), (1490, KEEP)]))},
    ENDING: {"Since yesterday": ([(1500, SLAP), (1490, KEEP)], "camp"),
             "They left them alone as asked": ([(1500, SLAP), (1490, KEEP), (1480, ASK)], "camp"),
             "They apologized an hour ago": ([(1500, SLAP), (1490, KEEP), (60, SORRY)], "camp"),
             "They apologized two days ago": ([(3*DAY, SLAP), (3*DAY-10, KEEP), (2*DAY, SORRY)], "camp")},
}


def at_minute(db, minute):
    db.execute("UPDATE meta SET value=? WHERE key='minute'", (str(minute),))


def scene(question, case, actor, them):
    steps, place = CASES[question][case]
    db = build(actor, them, steps, place)
    if question == INVITED:
        with db:
            change(db, inviter(actor, them), location="camp")
    return db


def build(actor, them, steps, place):
    """A morning at camp after these steps, with the other one at this place."""
    db = stage(actor)
    with db:
        change(db, them, location="camp", fatigue=40, energy=60)
        for before, what in steps:
            at_minute(db, START-before)
            if what in (SLAP, SORRY):
                world.apply_change(db, world.load(db), dict(kind="struck" if what == SLAP else "repair", actor=actor, target=them))
            elif what == SHOUT:
                change(db, them, anger=shouting.ANGRY)
                shouting.shout(db, perspective(db, them), actor)
            elif what == KEEP:
                distance.act(db, actor, f"{distance.QUIET}@{them}", START-before, "it still hurts")
            else:
                distance.told(db, actor, them, "accept:space", START-before, "camp", "")
                distance.hourly(db, START-before+DAY)
        # The anger of the first hour has passed after a day, the memory and the grudge have not.
        if steps and steps[0][0] >= DAY:
            change(db, actor, anger=0, sadness=0, pain=0, mood=50)
        at_minute(db, START)
        if place != "camp":
            sim.start(db, "study" if place == "library" else "rest", them, place)
    return db


def inviter(actor, them):
    return next(n for n in world.PROFILES if n not in (actor, them))


def group(question, choice, them, place):
    verb, _, rest = choice.partition("@")
    if question == INVITED:
        return {"accept": "yes", "later": "later"}.get(choice.split(":")[0], "no")
    if verb == distance.NEAR:
        return "lets it be over"
    if verb in (distance.QUIET, distance.SPACE):
        return "keeps away" if verb == distance.QUIET else "asks for space"
    if rest == them:
        return "shouts at them" if verb == "shout" else "turns to them"
    if "@" in rest or rest in world.PROFILES:
        return "something else"
    return "stays or goes where they are" if (rest or "camp") == place else "goes elsewhere"


def once(model, base, token, job):
    question, case, actor, them, seed = job
    db = scene(question, case, actor, them)
    try:
        if question == INVITED:
            other, plan = inviter(actor, them), "study@library"
            choices = talking.answers(db, actor, other, plan, [plan], START)
            made = agent.turn(model, db, actor, other, [(other, f"Shall we {phrase('study')} together at the library?")], choices, base=base, token=token, seed=seed)
        else:
            made = agent.decide(model, db, actor, base=base, token=token, seed=seed)
        return dict(question=question, case=case, actor=actor, them=them, choice=made["choice"], did=group(question, made["choice"], them, CASES[question][case][1]),
                    names_them=them in made["thought"], thought=made["thought"])
    finally:
        db.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("model", help="Model ID, listed by python -m models.check_model")
    model = discover().get(parser.parse_args().model)
    if not model:
        parser.error("Unknown model ID. Run python -m models.check_model to list them.")
    jobs = [(question, case, actor, them, seed) for question in CASES for case in CASES[question]
            for actor in world.PROFILES for them in world.PROFILES if them != actor for seed in range(EACH)]
    try:
        base = runner.endpoint(model, WORKERS)
        with ThreadPoolExecutor(WORKERS) as pool:
            rows = list(pool.map(partial(steady, partial(once, model.name, base, runner.token)), jobs))
    finally:
        runner.stop()
    found = {}
    for question in CASES:
        for case in CASES[question]:
            mine = [r for r in rows if (r["question"], r["case"]) == (question, case)]
            did = dict(Counter(r["did"] for r in mine).most_common())
            found.setdefault(question, {})[case] = dict(did=did, names_them=sum(r["names_them"] for r in mine))
            print(f"{question} | {case}: {did}, names them {found[question][case]['names_them']}", flush=True)
    RESULTS.write_text(json.dumps(dict(model=model.label, tries=EACH*12, found=found, decisions=rows), indent=1)+"\n")


if __name__ == "__main__":
    main()
