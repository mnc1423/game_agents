"""Does someone believe that the search can end? The same choice in the game and at a power company.

In the game someone is out looking for a friend and is told that the friend is back. At work a repair crew is on its way and
a caller says that the power is back. In both a stranger says so and only heard it. Then one thing is changed, the same in both.

.venv/bin/python -m lab.recalls MODEL_ID
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from functools import partial
import json
from pathlib import Path

from actions import searching
from lab import cases, saving
from lab.asking import steady
from lab.awareness import START, change, stage
from models import agent
from models.model_catalog import discover, runner
from simulation import absence, activities, recall
from simulation.events import Observation
from simulation.memory import DAY
from simulation.perception import perspective, save
import world

RESULTS = Path(__file__).parent.parent / "docs" / "experiments" / "recalls.json"
# Tries for each change, and how many of them have to move to count.
TRIES, CLEAR, WORKERS, CONTEXT = 48, 12, 4, 3072
GAME, WORK, PLAIN = "Game", "Work", "Work, clearer options"
HEARD, AGAIN, SAW, KNOWN, WRONG, TIRED = "Only heard it", "Asked again", "Saw it", "Someone they know", "Wrong once before", "Tired"
CHANGES = (HEARD, AGAIN, SAW, KNOWN, WRONG, TIRED)
BELIEVES, CHECKS, GOES_ON, WAITS = "believes it", "checks first", "goes on", "waits"
MEANS = {GAME: dict(stop=BELIEVES, see=CHECKS, on=GOES_ON),
         WORK: dict(back=BELIEVES, next=BELIEVES, ring=CHECKS, on=GOES_ON, split=GOES_ON, hold=WAITS)}
MEANS[PLAIN] = MEANS[WORK]
# In the first run many reasons for "let the crew drive on" spoke of going on to the next job.
CLEARER = dict(on="let the crew drive on to Elm Street and look there", back="call the crew back to the depot", next="send the crew to another job instead of Elm Street",
               split="send one of the crew's two vans on to Elm Street and call the other back")

RECALL = cases.CASES["recall"]
HEARSAY, DISPLAY, TOO_SOON = (next(f for f in RECALL["facts"] if f[1] == label) for label in ("Hearsay", "Grid display", "Called back too soon"))


def at_work(change_, where=WORK):
    """The crew recall with the facts that have a twin in the game."""
    facts = [HEARSAY, DISPLAY]
    if change_ == SAW:
        facts[0] = (cases.SITUATION, "Saw it", "The caller lives in Elm Street and sees that the lights are on.", "")
    if change_ == KNOWN:
        facts.append((cases.MEMORY, "Colleague", "The caller is Mina, a colleague you have worked with for years.", ""))
    if change_ == WRONG:
        facts.append(TOO_SOON)
    if change_ == TIRED:
        facts.append((cases.STATE, "Long shift", "The crew has been working for 11 hours and is tired.", ""))
    return RECALL | dict(facts=facts, options=RECALL["options"] | (CLEARER if where == PLAIN else {}))


def in_game(change_, actor, seed):
    """Someone is out looking for a friend they last saw nine hours ago. Who is lost and who brings the news takes turns."""
    others = [n for n in world.PROFILES if n != actor]
    lost_one, friend, third = (others[(seed+i) % 3] for i in range(3))
    db = stage(actor)
    with db:
        change(db, actor, location="library", **(dict(fatigue=65, energy=40) if change_ == TIRED else {}))
        absence.keep(db, actor, {lost_one: [START-540, "leaving for the forest", 9]})
        absence.sighting(db, actor, lost_one)
        if change_ == WRONG:
            fact = f"{actor} checked what {recall.PASSER.lower()} said and found {third} was not at camp"
            save(db, actor, Observation("lab:wrong", START-2*DAY, "self", "checked", actor, third, "camp", fact))
        activities.start(db, "search", actor, searching.PARTS[0])
        if change_ == KNOWN:
            change(db, friend, location=perspective(db, actor).location)
    return db, lost_one, friend if change_ == KNOWN else recall.PASSER


def once(model, base, token, job):
    where, change_, n = job
    seed = n+5000*(change_ == AGAIN)
    if where != GAME:
        made = cases.ask(model, base, token, at_work(change_, where), (), seed)
        return dict(where=where, change=change_, choice=made["choice"], did=MEANS[where][made["choice"]], reason=made["reason"])
    actor = list(world.PROFILES)[n % 4]
    db, lost_one, teller = in_game(change_, actor, n//4)
    with closing(db):
        ask = Ask(model, base, token, seed)
        recall.decision(db, perspective(db, actor), lost_one, teller, change_ == SAW, "lab", ask)
    return dict(where=where, change=change_, actor=actor, lost=lost_one, teller=teller, choice=ask.made["choice"],
                did=MEANS[where][ask.made["choice"]], reason=ask.made["thought"], said=ask.made["say"])


class Ask:
    """Stands where the game's mind would, so that the game itself words the question."""
    def __init__(self, model, base, token, seed):
        self.model, self.asked, self.made = model, dict(base=base, token=token, seed=seed), None

    def recall(self, db, actor, question, options):
        self.made = agent.recall(self.model, db, actor, question, options, **self.asked)
        return self.made


def jobs(worlds=tuple(MEANS)):
    return [(where, change_, n) for where in worlds for change_ in CHANGES for n in range(TRIES)]


def judge(found):
    """For each world: what clearly moved each answer away from both looks at the plain case."""
    clear = {}
    for where, rows in found.items():
        def moved(c, did):
            return [rows[c].get(did, 0)-rows[plain].get(did, 0) for plain in (HEARD, AGAIN)]
        clear[where] = {c: {did: moved(c, did)[0] for did in (BELIEVES, CHECKS, GOES_ON, WAITS)
                            if min(moved(c, did)) >= CLEAR or max(moved(c, did)) <= -CLEAR} for c in CHANGES[2:]}
    return clear


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("model", help="Model ID, listed by python -m models.check_model")
    parser.add_argument("worlds", nargs="*", choices=[*MEANS, []], help="Which of the three, all if none is named. The others keep their saved answers")
    args = parser.parse_args()
    model = discover().get(args.model)
    if not model:
        parser.error("Unknown model ID. Run python -m models.check_model to list them.")
    worlds = args.worlds or tuple(MEANS)
    saved = saving.place(RESULTS, model)
    kept = [r for r in json.loads(saved.read_text())["decisions"] if r["where"] not in worlds] if saved.exists() else []
    try:
        base = runner.endpoint(model, WORKERS, CONTEXT)
        with ThreadPoolExecutor(WORKERS) as pool:
            rows = list(pool.map(partial(steady, partial(once, model.name, base, runner.token)), jobs(worlds)))
    finally:
        runner.stop()
    rows = kept + rows
    found = {where: {c: dict(Counter(r["did"] for r in rows if (r["where"], r["change"]) == (where, c)).most_common()) for c in CHANGES}
             for where in MEANS if any(r["where"] == where for r in rows)}
    clear = judge(found)
    for where in found:
        for c in CHANGES:
            print(f"{where} | {c}: {found[where][c]}  clear: {clear[where].get(c, '-')}", flush=True)
    saved.write_text(json.dumps(dict(model=model.label, tries=TRIES, clear=CLEAR, found=found, moved=clear, decisions=rows), indent=1)+"\n")


if __name__ == "__main__":
    main()
