"""Play days on a copy and count finished activities. Sleep breaks a run and is counted apart."""
import argparse
import json
import signal
import sqlite3
import sys
from collections import Counter
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

import world
from models.agent import Mind
from models.model_catalog import discover, runner
from simulation import compare
from simulation.activities import advance
from simulation.clock import Clock
from simulation.consequences import EFFECTS


def game(path):
    if path is None:
        with TemporaryDirectory() as folder:
            save = Path(folder) / "new.db"
            world.init(save, world.START)
            return game(save)
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)) as source:
        return compare.copy(source)


def summary(minutes, longest):
    awake = sum(minutes.values()) - minutes["sleep"]
    hours = {k: v/60 for k, v in minutes.items() if k != "sleep"}
    return dict(hours=hours, sleep=minutes["sleep"]/60, different=len(hours), longest=longest,
                study_train=(minutes["study"]+minutes["train"])/awake if awake else 0)


def play(db, days, mind=None):
    begun = Clock(db).minute
    minutes = {name: Counter() for name in world.PROFILES}
    last, runs, longest = {}, Counter(), Counter()
    for event in advance(db, begun+days*1440, mind):
        name, kind = event.actor, event.kind
        if name not in minutes or kind not in EFFECTS:
            continue
        start = int(event.event_id.rsplit(":", 1)[1])
        duration = event.minute - max(start, begun)
        if duration <= 0:
            continue
        minutes[name][kind] += duration
        runs[name] = runs[name]+1 if last.get(name) == kind else 1
        last[name] = kind
        if kind != "sleep":
            longest[name] = max(longest[name], runs[name])
    result = {name: summary(times, longest[name]) for name, times in minutes.items()}
    result[compare.EVERYONE] = summary(sum(minutes.values(), Counter()), max(longest.values()))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", nargs="?")
    parser.add_argument("--days", type=int, default=1)
    parser.add_argument("--save", type=Path, default=world.DB)
    parser.add_argument("--fresh", action="store_true")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.days < 1:
        parser.error("Expected at least one day.")
    if args.out and args.save.exists() and args.out.exists() and args.out.samefile(args.save):
        parser.error("Choose an output file separate from the save.")
    mind = None
    with closing(game(None if args.fresh else args.save)) as db:
        if args.model:
            model = discover().get(args.model)
            if not model:
                parser.error("Unknown model ID.")
            signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))
            try:
                mind = Mind(model.name, runner.endpoint(model), runner.token, model.key, model.label)
                result = play(db, args.days, mind)
            finally:
                runner.stop()
        else:
            result = play(db, args.days)
    for name, row in result.items():
        hours = ", ".join(f"{k} {v:.2f}" for k, v in sorted(row["hours"].items()))
        print(f"{name}: {row['different']} activities, longest run {row['longest']}, "
              f"study + training {row['study_train']:.1%} of waking hours, sleep {row['sleep']:.2f} h")
        print("  Hours:", hours)
    if mind and mind.failed:
        print(f"WARNING: The model failed after {mind.calls} requests and the scores decided the rest. "
              "These days do not show what the model does.", file=sys.stderr)
    if args.out:
        if mind:
            result |= dict(decisions=mind.calls, mind_failed=mind.failed)
        args.out.write_text(json.dumps(result, indent=2)+"\n")


if __name__ == "__main__":
    main()
