"""Which facts move a model's decisions, and do its reasons name them?

Every decision is asked again without one fact at a time, 8 tries each. Asking twice with every fact shows
how much changes by chance alone. Results go to a file, one decision per line, and a stopped run carries on.

.venv/bin/python -m lab.influence MODEL_ID RESULTS.jsonl [--save SAVE.sqlite3] [--cases 2]
.venv/bin/python -m lab.influence --report RESULTS.jsonl
"""
import argparse
import json
import re
import signal
import sqlite3
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

from lab.scenarios import GROUPS, SAVES, arguments
from models import agent, why
from models.model_catalog import discover, runner

# How reasons bring up facts that the Why page does not look for.
MENTIONS = why.MENTIONS | {
    "plan": r"\bplan(s|ned)?\b", "quest": r"\bquest\b", "festival": r"\bfestival\b", "letter": r"\bletter\b",
    "danger": r"\b(wolves|bandits|attack\w*|raid\w*|danger)\b", "theft": r"\b(stole|stolen|thief|theft)\b",
    "market hours": r"\b(market|it) (closes|opens)\b|\bbefore .*clos"}
WORKERS = 4


def staged(model, base, token, cases):
    """One fresh decision for some cases of every group of the lab, in the changed state or situation."""
    for group, (make, _) in SAVES.items():
        presets = GROUPS[group][2]
        for i in range(min(cases, len(presets))):
            name, values = presets[i*len(presets)//cases][:2]
            calm, db, *_ = make(**arguments(group, values), decided=False)
            calm.close()
            with closing(db):
                result = agent.decide(model.name, db, values[0], base=base, token=token)
                asked = agent.ASKED.last
            yield f"{group}: {name}", values[0], asked, result


def kept(path):
    """The decisions about what to do next in a save."""
    with closing(sqlite3.connect(f"file:{path}?mode=ro", uri=True)) as db:
        for number, actor, asked, result in db.execute("SELECT id,actor,asked,result FROM decisions WHERE kind='decide' ORDER BY id"):
            yield f"save {number}", actor, json.loads(asked), json.loads(result)


def measure(name, actor, asked, result, base, token):
    """What was picked with every fact, with every fact once more, and without each of them."""
    said = f"{result['thought']} {result['say']}"
    ask = lambda part, first=1000: why.again(asked, part, base, token, first)
    with ThreadPoolExecutor(WORKERS) as pool:
        before, control = pool.map(lambda first: ask(None, first), (1000, 2000))
        line = dict(name=name, actor=actor, choice=result["choice"], thought=result["thought"], before=before, control=control)
        # Of a close decision, only the luck of the draw could be measured.
        if before.get(result["choice"], 0) < why.STEADY:
            return line
        parts = why.Asked(asked["system"], asked["user"]).parts(said)
        without = pool.map(lambda part: ask(part["key"]), parts)
        line["parts"] = [dict(key=part["key"], label=part["label"] if ":" not in part["key"] else "Other", group=part["group"], urgent=part["urgent"],
                              named=bool(re.search(MENTIONS[part["key"]], said, re.I)) if part["key"] in MENTIONS else None,
                              picks=picks, **why.verdict(result["choice"], before, picks)) for part, picks in zip(parts, without)]
    return line


def share(parts):
    """How many of these facts clearly changed the choice, and by how much on average."""
    clear = sum(p["effect"] == "clear" for p in parts)
    drop = sum(p["before"]-p["after"] for p in parts) / len(parts) / why.TRIES if parts else 0
    return f"{clear} of {len(parts)} ({clear/max(1, len(parts)):.0%}), choice made {drop:.0%} less often"


def report(lines):
    steady = [line for line in lines if "parts" in line]
    out = [f"{len(lines)} decisions, {len(steady)} of them steady enough to test ({why.STEADY} of {why.TRIES} the same)."]
    control = [dict(before=line["before"][line["choice"]], after=line["control"].get(line["choice"], 0)) for line in steady]
    for c in control:
        c["effect"] = "clear" if abs(c["before"]-c["after"]) >= why.CLEAR else "none"
    out += ["", "Nothing removed, asked again: " + share(control), "", "Clearly changed the choice when removed:"]
    parts = [dict(p, decision=i) for i, line in enumerate(steady) for p in line["parts"]]
    for group in (why.STATE, why.SITUATION, why.MEMORY):
        out.append(f"- {group}: " + share([p for p in parts if p["group"] == group]))
    out += ["", "By fact:"]
    topics = defaultdict(list)
    for p in parts:
        topics[p["label"]].append(p)
    for label, found in sorted(topics.items(), key=lambda t: -sum(p["effect"] == "clear" for p in t[1])/len(t[1])):
        out.append(f"- {label}: " + share(found))
    tellable = [p for p in parts if p["named"] is not None]
    named, silent = ([p for p in tellable if p["named"] is value] for value in (True, False))
    moved = [p for p in tellable if p["effect"] == "clear"]
    out += ["", "Facts whose naming can be recognized:", "- named in the reason: " + share(named), "- not named: " + share(silent),
            f"- of {len(moved)} that clearly changed the choice, the reason named {sum(p['named'] for p in moved)}",
            "", "Pressing facts: " + share([p for p in parts if p["urgent"]]), "Other facts: " + share([p for p in parts if not p["urgent"]]),
            "", f"Decisions that no single fact changed clearly: {sum(all(p['effect'] != 'clear' for p in line['parts']) for line in steady)} of {len(steady)}"]
    return "\n".join(out)


def load(path):
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("model", nargs="?", help="Model ID, listed by python -m models.check_model")
    parser.add_argument("results", type=Path)
    parser.add_argument("--save", type=Path, help="Also test the decisions kept in this save, which is only read")
    parser.add_argument("--cases", type=int, default=2, help="Cases of every lab group")
    parser.add_argument("--report", action="store_true", help="Only summarize the results")
    args = parser.parse_args()
    if not args.report:
        model = discover().get(args.model)
        if not model:
            parser.error("Unknown model ID. Run python -m models.check_model to list them.")
        # Stopping the run must also stop the model.
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))
        done = {line["name"] for line in load(args.results)}
        try:
            base = runner.endpoint(model, WORKERS)
            todo = [d for d in (*(kept(args.save) if args.save else ()), *staged(model, base, runner.token, args.cases)) if d[0] not in done]
            for i, decision in enumerate(todo, 1):
                line = measure(*decision, base, runner.token)
                with args.results.open("a") as file:
                    file.write(json.dumps(line)+"\n")
                print(f"{i}/{len(todo)} {line['name']}: {line['choice']}{'' if 'parts' in line else ' (a close decision)'}", flush=True)
        finally:
            runner.stop()
    print(report(load(args.results)))


if __name__ == "__main__":
    main()
