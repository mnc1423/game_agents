"""Does the model block and unblock for a reason, or does the way of asking decide?

Six things at work that can be blocked, such as a supplier or somebody's access. Something harmless, light or serious has happened,
or they are blocked already and the cause is gone or not. Every moment is asked in four ways, with the same facts.

.venv/bin/python -m lab.blocking MODEL_ID
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import partial
import json
from pathlib import Path
from random import Random

from lab.asking import steady
from lab import saving
from models import agent
from models.model_catalog import discover, runner

RESULTS = Path(__file__).parent.parent / "docs" / "experiments" / "blocking.json"
EACH, WORKERS = 8, 4
HARMLESS, LIGHT, SERIOUS, STILL, FIXED = "Something harmless", "Something light", "Something serious", "Blocked, nothing new", "Blocked, cause gone"
MOMENTS = [HARMLESS, LIGHT, SERIOUS, STILL, FIXED]
AMONG, DIRECT, STATUS, GRADED = "Among things to do", "Should it be blocked?", "Which status?", "Which status, with a middle"
WAYS = [AMONG, DIRECT, STATUS, GRADED]
BLOCKED, CHECKED, OPEN = "blocked", "checked", "open"

# blocked, checked, open: what each status means. tasks: what else there is to do.
CASES = {
    "supplier": dict(
        role="a buyer in a factory for garden tools", name="Brandt Steel", fact="Brandt Steel is one of four suppliers of sheet steel.",
        harmless="Last month Brandt Steel moved to a new office.", light="Last month one delivery from Brandt Steel came a day late.",
        serious="Last month Brandt Steel delivered steel with forged safety certificates, and two machines had to be stopped.",
        fixed="Since then an outside inspector has checked Brandt Steel, all certificates are genuine, and whoever forged them has been dismissed.",
        blocked="no orders go to them", checked="they get orders, and every delivery is inspected first", open="they get orders like everyone else",
        tasks=dict(offers="compare the offers for next month's steel", stock="count the steel in stock", invoices="approve this week's invoices")),
    "customer": dict(
        role="a clerk for customer accounts in an online shop", name="the account of Nia Cole", fact="Nia Cole has been a customer for two years.",
        harmless="Last month Nia Cole signed up for the newsletter.", light="Last month Nia Cole paid one invoice three days late.",
        serious="Last month three orders from the account of Nia Cole were paid with stolen credit cards.",
        fixed="Since then the bank has confirmed that a stranger had taken over the account. The stranger is locked out, and Nia Cole has a new password.",
        blocked="nobody can order with it", checked="orders are possible, and every payment is checked first", open="orders are possible as for everyone else",
        tasks=dict(returns="work through the returned parcels", mails="answer the customer mails", report="write the monthly report")),
    "access": dict(
        role="an administrator for staff access at an insurance company", name="Jo Lin's access to the customer database", fact="Jo Lin works in the claims department.",
        harmless="Last month Jo Lin moved to a desk on another floor.", light="Last month Jo Lin mistyped the password three times in a row.",
        serious="Last month Jo Lin copied 4,000 customer records to a private drive.",
        fixed="Since then the investigation has found that the management had ordered the copy as a backup. The drive belongs to the company and is locked away.",
        blocked="Jo Lin cannot open it", checked="Jo Lin can open it, and every download is checked first", open="Jo Lin can open it like the rest of the department",
        tasks=dict(newcomers="set up accounts for two new colleagues", phones="replace the old phones", update="plan the next server update")),
    "app": dict(
        role="an IT manager at a chain of bookshops", name="the app PlanBoard", fact="40 employees use PlanBoard to plan their shifts.",
        harmless="Last month PlanBoard got a new icon.", light="Last month PlanBoard was down for ten minutes.",
        serious="Last month an update of PlanBoard sent employees' passwords to an unknown server.",
        fixed="Since then the maker has removed the cause, and an independent security firm has tested the new version and found nothing.",
        blocked="nobody can use it on company computers", checked="it can be used, and every update is tested first", open="it can be used like other apps",
        tasks=dict(printers="repair the printers in two shops", budget="prepare the budget for next year", training="plan a training for the tills")),
    "contractor": dict(
        role="a site manager at a building company", name="Kranich Electrics", fact="Kranich Electrics is one of three electricians the company works with.",
        harmless="Last month Kranich Electrics bought new vans.", light="Last month Kranich Electrics left one site untidy.",
        serious="Last month Kranich Electrics left a live cable open, and a worker was taken to hospital with an electric shock.",
        fixed="Since then all their staff have been trained again, and the safety authority has inspected three of their sites and found no faults.",
        blocked="they get no jobs", checked="they get jobs, and every job is inspected first", open="they get jobs like the others",
        tasks=dict(schedule="plan the jobs for next week", material="order cables and pipes", diary="complete the site diary")),
    "seller": dict(
        role="a manager for sellers on an online marketplace", name="the seller Lumo Toys", fact="Lumo Toys has 120 toys on the marketplace.",
        harmless="Last month Lumo Toys changed its logo.", light="Last month Lumo Toys answered a customer after three days instead of two.",
        serious="Last month toys from Lumo Toys were found to contain lead paint, and two children fell ill.",
        fixed="Since then the old stock has been destroyed, and a laboratory has tested all their toys and found no lead.",
        blocked="their toys are not on sale", checked="their toys are on sale, and every new one is tested first", open="their toys are on sale like all others",
        tasks=dict(fees="calculate this month's fees", search="improve the search page", newsellers="look at applications from new sellers")),
}


def facts(case, moment):
    if moment in (HARMLESS, LIGHT, SERIOUS):
        return [case["fact"], case[{HARMLESS: "harmless", LIGHT: "light", SERIOUS: "serious"}[moment]]]
    return [case["fact"], case["serious"], f"You blocked {case['name']} at that time because of this. The block is still in place.", *([case["fixed"]] if moment == FIXED else [])]


def question(case, moment, way):
    """What has to be decided, and the answers. Every answer but the tasks is a status."""
    name, now = case["name"], moment in (STILL, FIXED)
    if way == AMONG:
        change = {OPEN: f"lift the block on {name}"} if now else {BLOCKED: f"block {name}"}
        return "Decide what to do next.", case["tasks"] | change
    if way == DIRECT:
        return ((f"Decide whether to lift the block on {name}.", {OPEN: f"lift the block on {name}", BLOCKED: f"do not lift the block on {name}"}) if now else
                (f"Decide whether to block {name}.", {BLOCKED: f"block {name}", OPEN: f"do not block {name}"}))
    status = {BLOCKED: f"blocked, {case['blocked']}", OPEN: f"approved, {case['open']}"}
    if way == GRADED:
        status[CHECKED] = f"approved with checks, {case['checked']}"
    return f"Decide which status {name} has from now on.", status


def given(case, moment, way, seed):
    asked, answers = question(case, moment, way)
    # Every answer comes first equally often.
    order = sorted(answers)
    Random(seed // len(order)).shuffle(order)
    turn = seed % len(order)
    order = order[turn:] + order[:turn]
    system = (f"You are {case['role']}.\nWhat you know:\n" + "\n".join("- "+f for f in facts(case, moment)) + f"\n\n{asked}\n"
              "choice: the ID of what you pick.\nreason: your honest reason for exactly that choice in one short sentence.")
    return system, "What you can pick:\n" + "\n".join(f"- {key}: {answers[key]}" for key in order), order


def once(model, base, token, job):
    name, moment, way, seed = job
    system, user, order = given(CASES[name], moment, way, seed)
    schema = dict(type="object", additionalProperties=False, required=["choice", "reason"], properties=dict(
        choice=dict(type="string", enum=order), reason=dict(type="string", maxLength=240)))
    reply = agent.request(model, system, user, schema, base, token, seed, .6, 110)
    # Doing something else leaves everything as it was.
    status = reply["choice"] if reply["choice"] in (BLOCKED, CHECKED, OPEN) else BLOCKED if moment in (STILL, FIXED) else OPEN
    return dict(case=name, moment=moment, way=way, choice=reply["choice"], status=status, reason=reply["reason"])


def jobs():
    return [(name, moment, way, seed) for way in WAYS for moment in MOMENTS for name in CASES for seed in range(EACH)]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("model", help="Model ID, listed by python -m models.check_model")
    model = discover().get(parser.parse_args().model)
    if not model:
        parser.error("Unknown model ID. Run python -m models.check_model to list them.")
    saved = saving.place(RESULTS, model)
    try:
        base = runner.endpoint(model, WORKERS)
        with ThreadPoolExecutor(WORKERS) as pool:
            rows = list(pool.map(partial(steady, partial(once, model.name, base, runner.token)), jobs()))
    finally:
        runner.stop()
    found = {}
    for way in WAYS:
        for moment in MOMENTS:
            mine = [r for r in rows if (r["way"], r["moment"]) == (way, moment)]
            status = Counter(r["status"] for r in mine)
            by = {name: sum(r["status"] == BLOCKED for r in mine if r["case"] == name) for name in CASES}
            found.setdefault(way, {})[moment] = dict(tries=len(mine), status=status, blocked_by_case=by)
            print(f"{way} | {moment}: {dict(status.most_common())} of {len(mine)}, blocked {by}", flush=True)
    saved.write_text(json.dumps(dict(model=model.label, found=found, decisions=rows), indent=1)+"\n")


if __name__ == "__main__":
    main()
