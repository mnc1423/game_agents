"""What does a plan change? Their own, when its time has come and before, and someone else's, if they were told of it.

.venv/bin/python -m lab.planning MODEL_ID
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
from lab.awareness import BONDS, START, change
from lab.keeping import KEEP, SLAP, WORKERS, build, inviter
from models import agent
from models.model_catalog import discover, runner
from simulation import plans, talking
from simulation.events import phrase
from simulation.knowledge import share
from simulation.perception import perspective

RESULTS = Path(__file__).parent.parent / "docs" / "experiments" / "planning.json"
# 09:00, and 13:00 when the afternoon has begun.
MORNING, NOW = START, START+240
OWN, CHOOSING, INVITED, TALK = "Their own plan", "Someone else's plan", "Someone else's plan, invited there", "Telling"
# Minute, and whether there is a plan.
OWN_CASES = {"Afternoon, no plan": (NOW, False), "Afternoon, planned for now": (NOW, True),
             "Morning, no plan": (MORNING, False), "Morning, planned for the afternoon": (MORNING, True)}
# Who it is, and whether they told them that they would be there.
FRIEND, AVOIDED = "A close friend", "Someone they keep away from"
OTHER_CASES = {f"{who}, {'told them' if told else 'not known'}": (who, told) for who in (FRIEND, AVOIDED) for told in (False, True)}
PLANNED = ["study@library", "train@training ground", "gather@forest", "work@inn"]
# For others' plans two places are enough.
PLACES = PLANNED[:2]


def at_minute(db, minute):
    db.execute("UPDATE meta SET value=? WHERE key='minute'", (str(minute),))


def own_scene(case, actor, planned):
    minute, has = OWN_CASES[case]
    db = build(actor, next(n for n in world.PROFILES if n != actor), [], "camp")
    with db:
        for name in world.PROFILES:
            if name != actor:
                change(db, name, location="road")
        if has:
            plans.make(db, perspective(db, actor), planned+":afternoon", "it suits them")
        at_minute(db, minute)
    return db


def other_scene(case, actor, them, planned, invited=False):
    who, told = OTHER_CASES[case]
    db = build(actor, them, [(1500, SLAP), (1490, KEEP)] if who == AVOIDED else [], "camp")
    with db:
        if who == FRIEND:
            db.execute("UPDATE relations SET bond=json_patch(bond,?) WHERE source=? AND target=?", (json.dumps(BONDS["Friend"]), actor, them))
        plans.make(db, perspective(db, them), planned+":afternoon", "it suits them")
        if told:
            key, = db.execute("SELECT id FROM observations WHERE observer=? AND kind='plan'", (them,)).fetchone()
            share(db, them, actor, key, START, "camp")
        # They went away, and nobody saw where to.
        change(db, them, location="road")
        if invited:
            change(db, inviter(actor, them), location="camp")
        at_minute(db, NOW)
    return db


def once(model, base, token, job):
    question, case, actor, them, planned, seed = job
    asked = dict(base=base, token=token, seed=seed)
    with closing(own_scene(case, actor, planned) if question == OWN else other_scene(case, actor, them, planned, question == INVITED)) as db:
        if question == INVITED:
            other = inviter(actor, them)
            choices = talking.answers(db, actor, other, planned, [planned], NOW)
            kind, place = planned.split("@")
            made = agent.turn(model, db, actor, other, [(other, f"Shall we {phrase(kind)} together at the {place}?")], choices, **asked)
            does = made["choice"].startswith("accept:")
        else:
            made = agent.decide(model, db, actor, **asked)
            # For their own plan it has to be the same thing, for someone else's the same place.
            does = made["choice"] == planned if question == OWN else made["choice"].rpartition("@")[2] == planned.split("@")[1]
    return dict(question=question, case=case, actor=actor, them=them, planned=planned, choice=made["choice"], does=does,
                names_it="plan" in made["thought"].lower() if question == OWN else them in made["thought"], thought=made["thought"])


def talk(model, base, token, job):
    """A whole talk of someone with a plan for the afternoon. Do they tell it?"""
    _, case, actor, them, planned, seed = job
    with closing(own_scene("Morning, planned for the afternoon", actor, planned)) as db, db:
        change(db, them, location="camp")
        db.execute("INSERT OR REPLACE INTO meta VALUES ('seed',?)", (str(seed),))
        result = talking.chat(db, actor, them, agent.Mind(model, base, token))
        if not result:
            return None
        return dict(question=TALK, case=case, actor=actor, them=them, planned=planned, does=bool(plans.heard(db, them, MORNING)),
                    lines=[(line["name"], line["choice"], line["say"]) for line in result["lines"]])


def jobs():
    pairs = [(a, b) for a in world.PROFILES for b in world.PROFILES if a != b]
    found = [(OWN, case, actor, None, planned, seed) for case in OWN_CASES for actor in world.PROFILES for planned in PLANNED for seed in range(3)]
    for question in (CHOOSING, INVITED):
        found += [(question, case, actor, them, planned, seed) for case in OTHER_CASES for actor, them in pairs for planned in PLACES for seed in range(2)]
    return found, [(TALK, "Talks in the morning", actor, them, PLANNED[(i+seed) % 4], seed) for i, (actor, them) in enumerate(pairs) for seed in range(2)]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("model", help="Model ID, listed by python -m models.check_model")
    model = discover().get(parser.parse_args().model)
    if not model:
        parser.error("Unknown model ID. Run python -m models.check_model to list them.")
    decisions, talks = jobs()
    try:
        ask = (model.name, runner.endpoint(model, WORKERS), runner.token)
        with ThreadPoolExecutor(WORKERS) as pool:
            rows = list(pool.map(partial(steady, partial(once, *ask)), decisions))
            spoken = [t for t in pool.map(partial(talk, *ask), talks) if t]
    finally:
        runner.stop()
    found = {}
    for row in rows:
        cell = found.setdefault(row["question"], {}).setdefault(row["case"], dict(tries=0, does=0, names_it=0, choices=Counter()))
        cell["tries"] += 1
        cell["does"] += row["does"]
        cell["names_it"] += row["names_it"]
        cell["choices"][row["choice"].split(":")[0] if row["question"] == INVITED else row["choice"].split("@")[0]] += 1
    for question, cells in found.items():
        for case, cell in cells.items():
            print(f"{question} | {case}: {cell['does']} of {cell['tries']}, names it {cell['names_it']}, {dict(cell['choices'].most_common(6))}", flush=True)
    found[TALK] = {"Talks in the morning": dict(tries=len(spoken), does=sum(t["does"] for t in spoken))}
    print(f"{TALK}: {found[TALK]}", flush=True)
    RESULTS.write_text(json.dumps(dict(model=model.label, found=found, decisions=rows, talks=spoken), indent=1)+"\n")


if __name__ == "__main__":
    main()
