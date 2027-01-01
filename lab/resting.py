"""Why do they rest so much? Replays the decisions of whole days with other words about tiredness and rest.

Plays new days with the model and keeps what it was shown at every decision where resting was possible. Each of these moments
is then decided again with the same words, without the hint that rest is what helps, and with what a break is worth next to sleep.

.venv/bin/python -m lab.resting MODEL_ID [--days 4]
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
from pathlib import Path

from actions import resting, sleeping
from characters import prompts
from lab import days
from models import agent
from models.model_catalog import discover, runner

RESULTS = Path(__file__).parent.parent / "docs" / "experiments" / "resting.json"
WORKERS = 4
HINT = " until you rest"
TENTH = round(sleeping.EFFECTS["fatigue"]/resting.EFFECTS["fatigue"])
WORTH = (f"take an awake break for {sleeping.BREAK_MINUTES} minutes, eases 1/{TENTH} of the tiredness that a full sleep eases, "
         "hardly any pain, and no sleepiness or hunger")
SAME, PLAIN, WORTHS = "As it is", "Without the hint", "Without the hint, with what a break is worth"


def reworded(user, label):
    if label != SAME:
        user = user.replace(HINT, "")
    return user.replace(prompts.RECOVERY["rest"], WORTH) if label == WORTHS else user


def moments(model, base, token, count):
    """What the model was shown whenever someone could rest, over some new days."""
    def day(n):
        found = []
        def watch(minute, actor, kind, asked, result):
            if result and kind == "decide" and "\n- rest@" in asked["user"]:
                found.append(dict(day=n, minute=minute, actor=actor, asked=asked))
        with closing(days.game(None)) as db:
            with db:
                db.execute("INSERT OR REPLACE INTO meta VALUES ('seed',?)", (f"resting {n}",))
            mind = agent.Mind(model, base, token, watch=watch)
            days.play(db, 1, mind)
        print(f"Day {n}: {len(found)} moments" + (", the model failed" if mind.failed else ""), flush=True)
        return [] if mind.failed else found
    with ThreadPoolExecutor(WORKERS) as pool:
        return sum(pool.map(day, range(count)), [])


def measure(model, base, token, seen):
    def one(job):
        n, moment = job
        asked = moment["asked"]
        # The same dice for a moment in all rounds.
        reply = agent.request(model, asked["system"], reworded(asked["user"], label), asked["schema"], base, token, n, asked["temp"], asked["limit"])
        return reply["choice"], reply["thought"]
    found = {}
    for label in (SAME, PLAIN, WORTHS):
        with ThreadPoolExecutor(WORKERS) as pool:
            found[label] = list(pool.map(one, enumerate(seen)))
        print(f"{label}: {rests(found[label])} of {len(seen)} rest", flush=True)
    return found


def rests(rows):
    return sum(choice.startswith("rest@") for choice, _ in rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("model", help="Model ID, listed by python -m models.check_model")
    parser.add_argument("--days", type=int, default=4)
    args = parser.parse_args()
    model = discover().get(args.model)
    if not model:
        parser.error("Unknown model ID. Run python -m models.check_model to list them.")
    try:
        base = runner.endpoint(model, WORKERS)
        seen = moments(model.name, base, runner.token, args.days)
        found = measure(model.name, base, runner.token, seen)
    finally:
        runner.stop()
    hinted = [HINT in m["asked"]["user"] for m in seen]
    result = dict(model=model.label, moments=len(seen), hinted=sum(hinted), found={label: dict(
        rest=rests(rows), rest_hinted=rests([r for r, h in zip(rows, hinted) if h]),
        chose=dict(Counter(choice.split("@")[0].split(":")[0] for choice, _ in rows).most_common())) for label, rows in found.items()},
        decisions=[dict(day=m["day"], minute=m["minute"], actor=m["actor"], hint=h, chose={label: found[label][n] for label in found})
                   for n, (m, h) in enumerate(zip(seen, hinted))])
    RESULTS.write_text(json.dumps(result, indent=1)+"\n")


if __name__ == "__main__":
    main()
