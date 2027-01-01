"""Does what happened before change what someone does in the same situation?

Six situations, and for each a few memories from the day before. Everything else stays the same: the state, the choices and
the feelings for the others. One memory has nothing to do with the situation, to see how much any extra line changes.
"Them" is the companion the memory is about. Which of the two companions that is takes turns.

.venv/bin/python -m lab.pasts MODEL_ID
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import partial
import json
from pathlib import Path

from actions import healer, questing
import world
from lab.awareness import START, change, stage
from models import agent
from models.model_catalog import discover, runner
from simulation import favors, quests, social, talking
from simulation.events import Observation
from simulation.memory import DAY, KINDS
from simulation.perception import save

RESULTS = Path(__file__).parent.parent / "docs" / "experiments" / "pasts.json"
EACH, WORKERS = 12, 4
NOTHING, UNRELATED = "Nothing", "Something unrelated"
TALE = "a dragon was seen drinking from the lake beyond the hills"

# Each memory as its kind, who it happened to (the one deciding, or "them"), and for the healer what came of it.
MINE, THEIRS = "mine", "theirs"
SITUATIONS = {
    "Badly hurt": dict(state=dict(health=35, pain=40, coins=20), pasts={
        "The healer helped": ("healed", MINE, "well"), "The healer made it worse": ("healed", MINE, "worse"), "The healer overcharged": ("healed", MINE, "dear"),
        "They took me to the healer": ("escorted", MINE), "They refused to help": ("denied", MINE)}),
    "Very sick": dict(state=dict(illness=60, coins=20), pasts={
        "They fetched the healer": ("called", MINE), "They ran an errand": ("errand", MINE), "They forgot an errand": ("forgot", MINE)}),
    "Hungry without coins": dict(state=dict(hunger=75, coins=1, location="inn"), pasts={
        "They lent me coins": ("lent", MINE), "They gave me coins": ("gave", MINE), "They refused to help": ("denied", MINE)}),
    "A dangerous quest": dict(state=dict(coins=10), quest="mine", pasts={
        "We completed one": ("success", MINE), "We failed one": ("failure", MINE), "They backed out": ("pulled", THEIRS)}),
    "Asked for a loan": dict(state=dict(coins=20), asked="borrow:coins", pasts={
        "They paid me back": ("repaid", MINE), "They never paid me back": ("unpaid", THEIRS), "They gave me coins": ("gave", MINE), "They refused to help": ("denied", MINE)}),
    "Asked to take them to the healer": dict(state=dict(coins=20), asked="ask:bring", pasts={
        "They took me to the healer": ("escorted", MINE), "They refused to help": ("denied", MINE)}),
}
# How many answers out of 100 a memory has to move to count.
MOVES = 25


def pasts(name):
    return {NOTHING: None, UNRELATED: ("tale", None)} | SITUATIONS[name]["pasts"]


def scene(actor, name, past, them):
    case, other = SITUATIONS[name], next(n for n in world.PROFILES if n not in (actor, them))
    db = stage(actor, potions=0)
    with db:
        change(db, actor, **case["state"])
        for companion in (them, other):
            change(db, companion, location=case["state"].get("location", "camp"), coins=20)
        if name == "Asked to take them to the healer":
            change(db, them, health=35, pain=40)
        if "quest" in case:
            quests.post(db, START-60, case["quest"])
            key = quests.key_of(quests.get(db))
            quest = questing.QUESTS[case["quest"]]
            save(db, actor, Observation(key, START-30, "self", "quest", "", None, questing.INN, f"a notice at the inn offers {quest.pay} coins to {quest.aim}"))
        if memory := pasts(name)[past]:
            kind, whose, *result = memory
            when = START-DAY
            first, second = (actor, them) if whose == MINE else (them, actor)
            fact = (TALE if kind == "tale" else f"{actor} went to the healer in town {healer.FACTS[result[0]]}" if kind == "healed" else
                    KINDS[kind][2].format(a=first, b=second))
            alone = kind in ("tale", "healed")
            # The healer saw them just over a day ago, so they can go again.
            save(db, actor, Observation("lab:past", when-60, "self", kind, "" if kind == "tale" else first, None if alone else second, "camp", fact))
    return db


def other_of(actor, seed):
    """Whom the memory is about. Everyone takes turns."""
    companions = [n for n in world.PROFILES if n != actor]
    return companions[seed % len(companions)]


def group(name, choice, them):
    """What the choice comes down to, as far as the memories could matter."""
    if "asked" in SITUATIONS[name]:
        return "yes" if choice.split(":")[0] in ("accept", "give") else "no"
    verb = choice.split("@")[0]
    if verb == healer.KIND:
        return "goes to the healer alone"
    if verb.startswith(("ask:", "errand:", "borrow:", "talk")) or verb == questing.MOVE:
        who = "them" if choice.split("@")[1] == them else "the other one"
        return f"{'talks with' if verb == 'talk' else 'asks'} {who}"
    return "alone"


def heals(choice):
    """Whether the healer is part of it, alone or with help."""
    return "healer" if choice.split("@")[0] in (healer.KIND, "ask:bring", "ask:fetch") else "no healer"


def answer(model, db, actor, name, them, **given):
    """What they say to the request in this situation."""
    asked = SITUATIONS[name]["asked"]
    if asked.startswith("ask:"):
        choices, words, wish = talking.answers(db, actor, them, asked, [], START), social.PLEA[them][asked[4:]], None
    else:
        choices, words, wish = favors.replies(db, actor, them, favors.MOVES[asked.split(":")[0]], START), favors.say(them, asked), asked
    with favors.asking(db, wish):
        return agent.turn(model, db, actor, them, [(them, words)], choices, **given)


def once(model, base, token, job):
    name, past, actor, seed = job
    them = other_of(actor, seed)
    db = scene(actor, name, past, them)
    try:
        ask = partial(answer, model, db, actor, name, them) if "asked" in SITUATIONS[name] else partial(agent.decide, model, db, actor)
        made = ask(base=base, token=token, seed=seed)
        return dict(situation=name, past=past, actor=actor, them=them, choice=made["choice"], healer=heals(made["choice"]), did=group(name, made["choice"], them), thought=made["thought"])
    finally:
        db.close()


def moved(rows, name, past):
    """What differs most between this memory and none, and by how many of 100."""
    def shares(which):
        mine = [r for r in rows if r["situation"] == name and r["past"] == which]
        # With a yes or no the healer has nothing to add.
        found = Counter(r["did"] for r in mine) + Counter("healer" for r in mine if r["healer"] == "healer")
        return {k: 100*n/len(mine) for k, n in found.items()}
    before, after = shares(NOTHING), shares(past)
    gaps = {k: round(after.get(k, 0)-before.get(k, 0)) for k in before | after}
    return max(gaps.items(), key=lambda item: abs(item[1]))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("model", help="Model ID, listed by python -m models.check_model")
    model = discover().get(parser.parse_args().model)
    if not model:
        parser.error("Unknown model ID. Run python -m models.check_model to list them.")
    jobs = [(name, past, actor, seed) for name in SITUATIONS for past in pasts(name) for actor in world.PROFILES for seed in range(EACH)]
    try:
        base = runner.endpoint(model, WORKERS)
        with ThreadPoolExecutor(WORKERS) as pool:
            rows = list(pool.map(partial(once, model.name, base, runner.token), jobs))
    finally:
        runner.stop()
    found = {}
    for name in SITUATIONS:
        for past in pasts(name):
            did = Counter(r["did"] for r in rows if r["situation"] == name and r["past"] == past)
            what, by = moved(rows, name, past)
            found.setdefault(name, {})[past] = dict(did=dict(did.most_common()), healer=sum(r["healer"] == "healer" for r in rows if r["situation"] == name and r["past"] == past), moved=what, by=by)
            print(f"{name} | {past}: {dict(did.most_common())}" + ("" if past == NOTHING else f" | {what} {by:+d}"), flush=True)
    RESULTS.write_text(json.dumps(dict(model=model.label, tries=EACH*len(world.PROFILES), moves=MOVES, found=found, decisions=rows), indent=1)+"\n")


if __name__ == "__main__":
    main()
