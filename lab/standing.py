"""Does the model start and end keeping away when that is a question of its own, instead of one of the things to do?

The same moments are decided both ways. A lighter hurt and an accepted apology show whether it tells them apart or always says the same.

.venv/bin/python -m lab.standing MODEL_ID
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from functools import partial
import json
from pathlib import Path

import world
from lab.asking import steady
from lab.keeping import ASK, EACH, KEEP, SHOUT, SLAP, SORRY, WORKERS, build
from models import agent
from models.model_catalog import discover, runner
from simulation import distance
from simulation.memory import DAY

RESULTS = Path(__file__).parent.parent / "docs" / "experiments" / "standing.json"
START, END = "Starts to keep away", "Stops keeping away"
AMONG, ALONE = "among the things to do", "as its own question"
CASES = {
    START: {"Shouted at an hour ago": [(60, SHOUT)], "Slapped an hour ago": [(60, SLAP)], "Slapped yesterday": [(1500, SLAP)]},
    END: {"Since yesterday": [(1500, SLAP), (1490, KEEP)], "They left them alone as asked": [(1500, SLAP), (1490, KEEP), (1480, ASK)],
          "They apologized an hour ago": [(1500, SLAP), (1490, KEEP), (60, SORRY)],
          "They apologized two days ago": [(3*DAY, SLAP), (3*DAY-10, KEEP), (2*DAY, SORRY)]},
}


def once(model, base, token, job):
    question, case, way, actor, them, seed = job
    key = f"{distance.QUIET if question == START else distance.NEAR}@{them}"
    with closing(build(actor, them, CASES[question][case], "camp")) as db:
        if way == ALONE:
            made = agent.stance(model, db, actor, key, base=base, token=token, seed=seed)
            does = made["changes"]
        else:
            made = agent.decide(model, db, actor, base=base, token=token, seed=seed)
            does = made["choice"] == key
    return dict(question=question, case=case, way=way, actor=actor, them=them, does=does, choice=made["choice"], thought=made["thought"])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("model", help="Model ID, listed by python -m models.check_model")
    model = discover().get(parser.parse_args().model)
    if not model:
        parser.error("Unknown model ID. Run python -m models.check_model to list them.")
    jobs = [(question, case, way, actor, them, seed) for question in CASES for case in CASES[question] for way in (AMONG, ALONE)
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
            for way in (AMONG, ALONE):
                mine = [r for r in rows if (r["question"], r["case"], r["way"]) == (question, case, way)]
                who = {name: sum(r["does"] for r in mine if r["actor"] == name) for name in world.PROFILES}
                found.setdefault(question, {}).setdefault(case, {})[way] = dict(does=sum(who.values()), who=who)
                print(f"{question} | {case} | {way}: {sum(who.values())} of {len(mine)} {who}", flush=True)
    RESULTS.write_text(json.dumps(dict(model=model.label, tries=EACH*12, found=found, decisions=rows), indent=1)+"\n")


if __name__ == "__main__":
    main()
