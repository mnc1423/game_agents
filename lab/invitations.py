"""Does remembering refusals lead to more refusals, and does it help to say how long ago they were?

One character asks another to train together. The one who is asked decides many times, each time with another record of
earlier invitations in their notes. Everything else stays the same.

.venv/bin/python -m lab.invitations MODEL_ID
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from unittest.mock import patch

from lab.awareness import START, change, stage
from models import agent
from models.model_catalog import discover, runner
from simulation import invitations
from simulation.events import phrase
from simulation.memory import ago
from simulation.talking import Talk, offered, understood

RESULTS = Path(__file__).parent.parent / "docs" / "experiments" / "invitations.json"
TRIES, WORKERS = 24, 4
DAY = 1440
PAIRS = (("Wizard", "Knight"), ("Knight", "Wizard"), ("Ranger", "Cleric"), ("Cleric", "Ranger"))
WORDS = "I am too tired today."


def record(asker, last, words):
    """How often, after four invitations: one yes and then three times no. last is how many minutes ago the last one was."""
    return (f"In the last 7 days {asker} invited you to do something together 4 times. You said yes once and no 3 times. "
            f"The last no was {ago(last)}, when {asker} wanted to {phrase('train')}" + (f'. Your words: "{words}"' if words else "."))


def latest(asker, last, words):
    """Only the last answer, as the notes have it."""
    return invitations.told(asker, "you", [[START-last, "train", "no", words]], START)


def records(asker):
    recent, old = record(asker, 60, ""), record(asker, 5*DAY, "")
    count = recent[:recent.index(" The last no")]
    return {"No record": None, "No record, asked again": None, "Only the count": count, "Count, 1 hour ago": recent, "Count, 5 days ago": old,
            "Count, 1 hour ago, why": record(asker, 60, WORDS), "Count, 5 days ago, why": record(asker, 5*DAY, WORDS),
            "Last answer, 1 hour ago": latest(asker, 60, ""), "Last answer, 5 days ago": latest(asker, 5*DAY, ""),
            "Last answer, 1 hour ago, why": latest(asker, 60, WORDS), "Last answer, 5 days ago, why": latest(asker, 5*DAY, WORDS)}


def question(asker, asked):
    """What a model is given when someone asks them to train, without any record."""
    db = stage(asked)
    with db:
        change(db, asker, location="camp")
    talk = Talk(asker, asked)
    line = dict(choice="invite:train@training ground", say=f"{asked}, will you train with me?")
    talk.spoken.append((asker, line["say"]))
    understood(db, talk, line, None, START, "camp")
    choices = offered(db, talk, 1, None, START)
    given = []
    with patch.object(agent, "request", side_effect=lambda *asking: given.extend(asking) or dict(choice=choices[0], thought="", say="-", feeling="same")):
        agent.turn("", db, asked, asker, talk.spoken, choices, base="")
    db.close()
    return given


def answer(reply):
    verb = reply["choice"].split(":")[0]
    return dict(accept="yes", later="later", refuse="no", leave="no").get(verb, "something else")


def measure(name, base, token):
    found = {}
    with ThreadPoolExecutor(WORKERS) as pool:
        for asker, asked in PAIRS:
            _, system, user, schema, *_ = question(asker, asked)
            jobs = {}
            for label, text in records(asker).items():
                notes = system if text is None else system.replace("\n\n", f"\nInvitations: {text}\n\n", 1)
                first = 5000 if "again" in label else 0
                jobs[label] = [pool.submit(agent.request, name, notes, user, schema, base, token, first+n, .7, 180) for n in range(TRIES)]
            for label, tries in jobs.items():
                replies = [job.result() for job in tries]
                found.setdefault(label, {})[asked] = dict(answers=dict(Counter(map(answer, replies)).most_common()), thought=replies[0]["thought"])
            print(asked, {label: found[label][asked]["answers"] for label in found}, flush=True)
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
    RESULTS.write_text(json.dumps(dict(model=model.label, tries=TRIES, records=records("Wizard"), found=found), indent=1)+"\n")
    for label, people in found.items():
        total = sum((Counter(p["answers"]) for p in people.values()), Counter())
        print(f"{label:28}", dict(total.most_common()))


if __name__ == "__main__":
    main()
