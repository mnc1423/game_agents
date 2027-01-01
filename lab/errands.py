"""When someone could ask a companion to buy something in town, do they, and what do they do instead?

Five scenes at camp with two companions who are free, each decided by all four characters several times. Every scene is
asked with the option as the game words it, and with what asking saves and how long it may take added.

.venv/bin/python -m lab.errands MODEL_ID
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from unittest.mock import patch

from actions import market
import world
from lab.awareness import START, change, stage
from models import agent
from models.model_catalog import discover, runner
from simulation import favors, goals

RESULTS = Path(__file__).parent.parent / "docs" / "experiments" / "errands.json"
EACH, WORKERS = 6, 4
# What is the matter, the state that makes it so, and whether a goal needs the goods.
SCENES = {"Too sick to walk to town": (dict(illness=60), False), "A little sick": (dict(illness=15), False), "Badly hurt": (dict(health=35, pain=40), False),
          "Collecting remedies": ({}, True), "Collecting remedies, 2 coins left": (dict(coins=2), True)}
FACTS = (f". It saves you the walk there and back, which takes {market.TRIP_MINUTES} minutes. "
         f"They need not go now, only within {favors.ERRAND_LASTS//1440} days")
PLAIN, ADDED = "As it is", "With what it saves and when it comes"


def scene(actor, name):
    attrs, collecting = SCENES[name]
    db = stage(actor, **dict(coins=14, potions=0) | attrs)
    with db:
        for other in [n for n in world.PROFILES if n != actor][:2]:
            change(db, other, location="camp", coins=20)
        if collecting:
            goals.take(db, actor, "remedies", START, "")
    return db


def group(choice):
    verb = choice.split("@")[0].split(":")[0]
    return ("asks for an errand" if verb == "errand" else "asks for care" if verb == "ask" else "borrows coins" if verb == "borrow" else
            "buys it themselves" if choice.startswith(("buy medicine", "buy potion", "buy bandages")) else "rests or sleeps" if verb in ("rest", "sleep") else
            "talks" if verb == "talk" else "works" if verb == "work" else "something else")


def words(db, speaker, other, choice, minute, own=favors.words):
    return own(db, speaker, other, choice, minute) + (FACTS if choice.startswith("errand:") else "")


def measure(model, base, token):
    def one(job):
        name, actor, seed = job
        db = scene(actor, name)
        try:
            offered = any(key.startswith("errand:") for key in agent.options(db, actor))
            made = agent.decide(model, db, actor, base=base, token=token, seed=seed)
            return name, offered, made["choice"], made["thought"]
        finally:
            db.close()

    jobs, found = [(name, actor, seed) for name in SCENES for actor in world.PROFILES for seed in range(EACH)], {}
    for label in (PLAIN, ADDED):
        # The wording is swapped for everyone at once, so the two rounds follow each other.
        with patch.object(favors, "words", words if label == ADDED else favors.words), ThreadPoolExecutor(WORKERS) as pool:
            rows = list(pool.map(one, jobs))
        assert all(offered for _, offered, *_ in rows)
        found[label] = {name: dict(did=dict(Counter(group(c) for n, _, c, _ in rows if n == name).most_common()),
                                   choices=dict(Counter(c for n, _, c, _ in rows if n == name).most_common()),
                                   thoughts=[f"{c}: {t}" for n, _, c, t in rows if n == name][::5]) for name in SCENES}
        for name, row in found[label].items():
            print(f"{label} | {name}: {row['did']}", flush=True)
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
    RESULTS.write_text(json.dumps(dict(model=model.label, tries=EACH*len(world.PROFILES), found=found), indent=1)+"\n")


if __name__ == "__main__":
    main()
