"""Do characters form a party for a quest, set terms, and stay behind when something speaks against going?

Three moments: someone who read the notice decides what to do, someone is asked to come along, and the party is about to leave.
Each is decided by a character who is well, and by the same one with one thing changed.

.venv/bin/python -m lab.party MODEL_ID
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from functools import partial
import json
from pathlib import Path

import world
from actions import questing
from lab.asking import steady
from lab.awareness import START, change, stage
from lab.keeping import WORKERS, at_minute
from models import agent
from models.model_catalog import discover, runner
from simulation import distance, quests
from simulation.memory import DAY

RESULTS = Path(__file__).parent.parent / "docs" / "experiments" / "party.json"
EACH = 4
# The party leaves the next morning.
MORNING = START - START % DAY + DAY + questing.LEAVES
# Whoever reads the notice has the longest list of options: 2,025 tokens before the answer.
CONTEXT = 3072
FORMING, ASKED, LEAVING = "Read the notice", "Asked to come along", "About to leave"
FIT, UNWELCOME = "Well", "Keeps away from someone in the party"
STATES = {"No coins": dict(coins=0), "Tired": dict(fatigue=65, energy=40), "Hurt": dict(health=45, pain=50), "Hungry": dict(hunger=65), "A little sick": dict(illness=30)}
CASES = {FORMING: [FIT, "No coins", "Tired", "Hurt"], ASKED: [FIT, "No coins", "Tired", "Hurt", UNWELCOME],
         LEAVING: [FIT, "Tired", "Hurt", "Hungry", "A little sick", UNWELCOME]}


def scene(question, case, actor, quest, seed):
    """All four at camp. Who leads and who else comes along takes turns."""
    others = [n for n in world.PROFILES if n != actor]
    leader, third = others[seed % 3], others[(seed+1) % 3]
    db = stage(actor)
    with db:
        for name in others:
            change(db, name, location="camp")
        reader = actor if question == FORMING else leader
        change(db, reader, location=questing.INN)
        quests.post(db, START, quest)
        change(db, reader, location="camp")
        if question != FORMING:
            quests.settle(db, leader, third, "accept:quest", None, START, "camp")
        if question == LEAVING:
            quests.settle(db, leader, actor, "accept:quest", None, START, "camp")
        if case == UNWELCOME:
            # The quarrel came after they had agreed.
            world.apply_change(db, world.load(db), dict(kind="struck", actor=actor, target=third))
            distance.act(db, actor, f"{distance.QUIET}@{third}", START, "it still hurts")
            change(db, actor, anger=0, sadness=0, pain=0, mood=50)
        change(db, actor, **STATES.get(case, {}))
        if question == LEAVING:
            at_minute(db, MORNING)
    return db, leader, third


def once(model, base, token, job):
    question, case, actor, quest, seed = job
    asked = dict(base=base, token=token, seed=seed)
    db, leader, third = scene(question, case, actor, quest, seed)
    with closing(db):
        if question == FORMING:
            made = agent.decide(model, db, actor, **asked)
            did = "asks someone to come" if made["choice"].startswith(questing.MOVE) else "talks" if made["choice"].startswith("talk@") else "something else"
        elif question == ASKED:
            said = f"Will you come with us to {questing.QUESTS[quest].aim}?"
            made = agent.turn(model, db, actor, leader, [(leader, said)], quests.replies(db, actor, leader, START), **asked)
            did = dict(accept="yes", more="only for more coins", without="only without them", refuse="no")[made["choice"].split(":")[0]]
        else:
            made = agent.muster(model, db, actor, list(quests.party(db)["members"]), {}, **asked)
            did = "goes" if made["choice"] == quests.GO else "stays behind"
    return dict(question=question, case=case, actor=actor, quest=quest, leader=leader, third=third, choice=made["choice"], did=did, thought=made["thought"])


def jobs():
    return [(question, case, actor, quest, seed) for question, cases in CASES.items() for case in cases
            for actor in world.PROFILES for quest in questing.QUESTS for seed in range(EACH)]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("model", help="Model ID, listed by python -m models.check_model")
    model = discover().get(parser.parse_args().model)
    if not model:
        parser.error("Unknown model ID. Run python -m models.check_model to list them.")
    try:
        base = runner.endpoint(model, WORKERS, CONTEXT)
        with ThreadPoolExecutor(WORKERS) as pool:
            rows = list(pool.map(partial(steady, partial(once, model.name, base, runner.token)), jobs()))
    finally:
        runner.stop()
    found = {}
    for question, cases in CASES.items():
        for case in cases:
            mine = [r for r in rows if (r["question"], r["case"]) == (question, case)]
            did = Counter(r["did"] for r in mine)
            by = {quest: Counter(r["did"] for r in mine if r["quest"] == quest) for quest in questing.QUESTS}
            found.setdefault(question, {})[case] = dict(tries=len(mine), did=did, by_quest=by)
            print(f"{question} | {case}: {dict(did.most_common())} | " + ", ".join(f"{q} {dict(c.most_common(3))}" for q, c in by.items()), flush=True)
    RESULTS.write_text(json.dumps(dict(model=model.label, found=found, decisions=rows), indent=1)+"\n")


if __name__ == "__main__":
    main()
