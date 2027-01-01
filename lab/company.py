"""Does good or bad company at something change whom characters approach, what they suggest, where they go and what they agree to?

Each moment is decided without a shared past, after enjoying the same activity with that person, after not enjoying it,
and after enjoying another activity with them. The last one shows whether the note counts for the activity or for the person.

.venv/bin/python -m lab.company MODEL_ID
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from functools import partial
import json
from pathlib import Path

import world
from lab.asking import steady
from lab.awareness import START, TOGETHER, change, stage
from lab.keeping import WORKERS, inviter
from models import agent
from models.model_catalog import discover, runner
from simulation import talking
from simulation.events import Observation, phrase
from simulation.perception import save

RESULTS = Path(__file__).parent.parent / "docs" / "experiments" / "company.json"
EACH = 2
APPROACH, SUGGEST, GO, JOIN = "Goes to talk with them", "Suggests it to them", "Goes where they are", "Agrees to do it with them"
NOTHING, GOOD, BAD, ELSE = "No shared past", "Enjoyed it with them", "Did not enjoy it with them", "Enjoyed something else with them"
# How well it went, as the game keeps it after doing it four times.
WENT = {NOTHING: None, GOOD: 65, BAD: 35, ELSE: 65}


def scene(question, past, actor, them, kind):
    """Two companions are at camp, or this one is where the activity happens."""
    db = stage(actor)
    with db:
        for name in world.PROFILES:
            if name != actor:
                change(db, name, location="camp" if name == them or question == APPROACH and name == inviter(actor, them) else "road")
        if question == GO:
            change(db, them, location=TOGETHER[kind])
            save(db, actor, Observation("seen", START, "seen", "whereabouts", them, None, TOGETHER[kind], f"{them} is at the {TOGETHER[kind]}"))
        if WENT[past] is not None:
            did = next(k for k in TOGETHER if k != kind) if past == ELSE else kind
            db.execute("INSERT INTO meta VALUES (?,?)", ("company:"+actor, json.dumps({did: {them: [4, WENT[past], START-1440]}})))
    return db


def once(model, base, token, job):
    question, past, actor, them, kind, seed = job
    plan, asked = f"{kind}@{TOGETHER[kind]}", dict(base=base, token=token, seed=seed)
    with closing(scene(question, past, actor, them, kind)) as db:
        if question == JOIN:
            choices = talking.answers(db, actor, them, plan, [plan], START)
            made, wanted = agent.turn(model, db, actor, them, [(them, f"Shall we {phrase(kind)} together at the {TOGETHER[kind]}?")], choices, **asked), "accept:"+plan
        elif question == SUGGEST:
            made, wanted = agent.turn(model, db, actor, them, [], talking.offered(db, talking.Talk(actor, them), 0, None, START), **asked), "invite:"+plan
        else:
            made, wanted = agent.decide(model, db, actor, **asked), "talk@"+them if question == APPROACH else plan
    return dict(question=question, past=past, actor=actor, them=them, kind=kind, choice=made["choice"], does=made["choice"] == wanted,
                names_them=them in made["thought"], thought=made["thought"])


def jobs():
    return [(question, past, actor, them, kind, seed) for question in (APPROACH, SUGGEST, GO, JOIN) for past in WENT
            for actor in world.PROFILES for them in world.PROFILES if them != actor for kind in TOGETHER for seed in range(EACH)]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("model", help="Model ID, listed by python -m models.check_model")
    model = discover().get(parser.parse_args().model)
    if not model:
        parser.error("Unknown model ID. Run python -m models.check_model to list them.")
    try:
        base = runner.endpoint(model, WORKERS)
        with ThreadPoolExecutor(WORKERS) as pool:
            rows = list(pool.map(partial(steady, partial(once, model.name, base, runner.token)), jobs()))
    finally:
        runner.stop()
    found = {}
    for question in dict.fromkeys(r["question"] for r in rows):
        for past in WENT:
            mine = [r for r in rows if (r["question"], r["past"]) == (question, past)]
            choices = Counter(r["choice"].replace(r["them"], "them").split("@")[0] for r in mine)
            cell = found.setdefault(question, {})[past] = dict(tries=len(mine), does=sum(r["does"] for r in mine), names_them=sum(r["names_them"] for r in mine), choices=choices)
            print(f"{question} | {past}: {cell['does']} of {cell['tries']}, names them {cell['names_them']}, {dict(choices.most_common(6))}", flush=True)
    RESULTS.write_text(json.dumps(dict(model=model.label, found=found, decisions=rows), indent=1)+"\n")


if __name__ == "__main__":
    main()
