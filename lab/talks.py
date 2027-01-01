"""When someone goes to talk to a companion because they need something, does the talk end in a request?

The five scenes of lab.errands. Whoever decides to talk has the whole talk, with the thought that led to it. Every such talk
is played twice from the same start: with the choices as the game words them, and with the fact that words alone agree on nothing.

.venv/bin/python -m lab.talks MODEL_ID
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from unittest.mock import patch

import world
from lab import errands
from models import agent
from models.model_catalog import discover, runner
from simulation import favors, talking

RESULTS = Path(__file__).parent.parent / "docs" / "experiments" / "talks.json"
EACH, WORKERS = 6, 4
PLAIN, ADDED = "As it is", "With the fact that words alone agree on nothing"
FACT = ". Nothing is agreed on by words alone"
REQUESTS = ("errand:", "borrow:", "ask:")


def meaning(choice, *args, own=agent.meaning):
    return own(choice, *args) + (FACT if choice == "talk" else "")


def start(actor, name, seed):
    db = errands.scene(actor, name)
    with db:
        db.execute("INSERT OR REPLACE INTO meta VALUES ('seed',?)", (str(seed),))
    return db


def play(mind, actor, name, seed, other, reason):
    """One whole talk, as its lines and what was requested in it. None if the model failed."""
    db = start(actor, name, seed)
    try:
        with db:
            result = talking.chat(db, actor, other, mind, reason)
        if not result:
            return None
        lines = [(line["name"], line["choice"], line["say"]) for line in result["lines"]]
        asked = [choice for who, choice, _ in lines if who == actor and choice.startswith(REQUESTS)]
        return dict(actor=actor, scene=name, seed=seed, reason=reason, lines=lines, asked=asked,
                    granted=bool(result["helper"] or favors.errands(db, asker=actor) or favors.debts(db, debtor=actor)))
    finally:
        db.close()


def measure(model, base, token):
    def decide(job):
        name, actor, seed = job
        db = start(actor, name, seed)
        try:
            return *job, agent.decide(model, db, actor, base=base, token=token, seed=seed)
        finally:
            db.close()

    jobs = [(name, actor, seed) for name in errands.SCENES for actor in world.PROFILES for seed in range(EACH)]
    with ThreadPoolExecutor(WORKERS) as pool:
        begun = [(actor, name, seed, made["choice"].split("@")[1], made["thought"]) for name, actor, seed, made in pool.map(decide, jobs)
                 if made["choice"].startswith("talk@")]
    print(f"{len(begun)} of {len(jobs)} went to talk", flush=True)
    found = {}
    for label in (PLAIN, ADDED):
        # The wording is swapped for everyone at once, so the two rounds follow each other.
        with patch.object(agent, "meaning", meaning if label == ADDED else agent.meaning), ThreadPoolExecutor(WORKERS) as pool:
            # A mind of its own for every talk, so that one failure does not silence the others.
            found[label] = list(pool.map(lambda job: play(agent.Mind(model, base, token), *job), begun))
        talks = [t for t in found[label] if t]
        print(f"{label}: {len(talks)} talks, {sum(bool(t['asked']) for t in talks)} with a request, {sum(t['granted'] for t in talks)} granted", flush=True)
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("model", help="Model ID, listed by python -m models.check_model")
    model = discover().get(parser.parse_args().model)
    if not model:
        parser.error("Unknown model ID. Run python -m models.check_model to list them.")
    try:
        found = measure(model.name, runner.endpoint(model, WORKERS), runner.token)
    finally:
        runner.stop()
    RESULTS.write_text(json.dumps(dict(model=model.label, found=found), indent=1)+"\n")


if __name__ == "__main__":
    main()
