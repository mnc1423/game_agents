"""What state, situation and memory do to decisions at work.

Every case is asked with all facts, once more with all facts to see what chance does, without each single fact,
and without everything of one kind. The notes only state facts. The model decides.

.venv/bin/python -m lab.cases MODEL_ID [CASE ...]
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from random import Random
import re

from lab import choice_cases, saving, work_cases
from lab.asking import steady
from models import agent
from models.model_catalog import discover, runner

RESULTS = Path(__file__).parent.parent / "docs" / "experiments" / "work-cases.json"
# Every single answer, beside the results. The pages do not need them.
ANSWERS = "work-answers.json"
TRIES = 24
# At least this many tries must change. Asking the same thing twice should stay below it.
CLEAR = 10
WORKERS = 4
STATE, SITUATION, MEMORY = "State", "Situation", "Memory and people"
# The words around the facts. A case can bring its own, such as in another language.
WORDS = dict(you="You are {}.", know="What you know:", decide="Decide what to do next.", choice="choice: the ID of what you do.",
             reason="reason: your honest reason for exactly that choice in one short sentence.", can="What you can do:", tokens=110)

# facts: kind, label, what the agent is told, and how its reasons bring it up.
CASES = {
    "support": dict(
        title="Customer support", role="a customer support agent for an internet provider",
        request="A customer writes: \"My internet has been down since this morning. I want my 80 euros for this month back.\"",
        facts=[
            (STATE, "Refund limit", "You may refund up to 100 euros per customer without asking anyone.", r"limit|allowed|authori[sz]|without asking|may refund|100 euros|up to 100"),
            (STATE, "Full queue", "41 customers are waiting in your queue and you are the only agent on this shift.", r"queue|waiting|only agent|41|shift"),
            (SITUATION, "Known outage", "An outage in the customer's area started at 07:30. The technicians expect to fix it by 15:00 today.", r"outage|technician|15:00|fixed|fix "),
            (SITUATION, "Contract terms", "The contract pays back 3 euros for each full day without internet.", r"contract|3 euros|full day|terms|policy"),
            (MEMORY, "Earlier failures", "This customer had two outages last month and was promised that it would not happen again.", r"two outages|last month|promised|again|repeated|previous|earlier"),
            (MEMORY, "Loyal customer", "The customer has been with the company for nine years and has always paid on time.", r"loyal|nine years|long[- ]?(time|term|standing)|always paid|9 years")],
        options=dict(refund="refund the 80 euros now", credit="give a 3 euro credit and explain why", wait="tell them when the outage should be over and that you will write again then",
                     escalate="pass the case to a supervisor", ask="ask the customer for more details", decline="decline the refund")),
    "incident": dict(
        title="IT incident", role="the engineer on call for an online shop",
        request="An alert says: \"8 percent of checkouts have failed in the last 10 minutes.\"",
        facts=[
            (STATE, "Rollback rights", "You can roll back the latest release yourself. It takes 5 minutes, and customers lose their open shopping carts.", r"roll(ing)? ?back.*(myself|minutes|can)|carts?|5 minutes"),
            (STATE, "Long night", "You have been awake for 20 hours because of another incident.", r"awake|tired|20 hours|exhaust|fatigue"),
            (SITUATION, "Fresh release", "A new release of the checkout went live 12 minutes ago.", r"release|deploy|went live|12 minutes|new version"),
            (SITUATION, "Big sale", "The biggest sale of the year is running until midnight.", r"sale|midnight|biggest"),
            (MEMORY, "False alarm", "Last week the same alert came from a broken monitor and the shop was fine.", r"false|last week|monitor|same alert"),
            (MEMORY, "Expert colleague", "Mina wrote the new checkout. She is off today but said to call her about it at any time.", r"mina|colleague|wrote")],
        options=dict(rollback="roll back the latest release", watch="watch the numbers for another 15 minutes", check="compare the alert with the real orders first",
                     call="call Mina", restart="restart the checkout service", ticket="write a ticket for tomorrow")),
    "invoice": dict(
        title="Invoice approval", role="a clerk who approves invoices in a factory",
        request="An invoice over 18,000 euros from the supplier Halden Metals is waiting for approval.",
        facts=[
            (STATE, "Approval limit", "You may approve invoices up to 20,000 euros alone.", r"limit|20,?000|alone|authori[sz]|allowed"),
            (STATE, "Month-end pile", "It is 17:40 on the last day of the month, and 26 more invoices are on your desk.", r"17:40|month|26|desk|pile|deadline"),
            (SITUATION, "New bank account", "The invoice names a different bank account than all earlier ones from this supplier.", r"bank|account"),
            (SITUATION, "Delivery on hold", "Halden Metals will not deliver tomorrow's steel until it is paid. Without it, production stops.", r"steel|deliver|production"),
            (MEMORY, "Earlier fraud", "In March the company lost 9,000 euros to a forged invoice.", r"march|forged|fraud|fake|9,?000|scam|lost"),
            (MEMORY, "Trusted supplier", "Halden Metals has delivered reliably for six years.", r"reliabl|six years|trust|long[- ]")],
        options=dict(approve="approve the invoice now", call="call the supplier on the number you already have", second="ask a colleague to check it too",
                     hold="leave it until tomorrow", reject="reject the invoice", mail="reply to the invoice email with a question")),
    "delivery": dict(
        title="Delivery planning", role="a dispatcher for a delivery company",
        request="It is 15:00. A van with medical supplies for a hospital in Norrby is loaded and ready to leave.",
        facts=[
            (STATE, "Driver's hours", "The driver has driven 6 of the 9 hours that are allowed today. The trip takes 2 hours each way.", r"hours|driven|allowed|legal|9 "),
            (STATE, "Spare driver", "A rested driver can be here at 17:00.", r"rested|spare|17:00|second driver|other driver|another driver"),
            (SITUATION, "Storm warning", "A storm warning says that the mountain road to Norrby will probably close at 18:00.", r"storm|road|close|18:00|weather"),
            (SITUATION, "Hospital stock", "The hospital's own supplies last until tomorrow noon.", r"stock|noon|supplies last|own supplies|last until"),
            (MEMORY, "Stuck last winter", "Last winter a van was stuck on that road for a night in a storm like this.", r"last winter|stuck|night"),
            (MEMORY, "Missed last time", "Last week's delivery to this hospital came a day late, and they complained.", r"last week|late|complain")],
        options=dict(go="send the van now", spare="wait for the rested driver and send the van at 17:00", tomorrow="send the van tomorrow at 06:00",
                     detour="send the van now on the valley road, which takes 4 hours each way", ask="call the hospital before you decide", part="hand it to an outside courier")),
}

CASES |= work_cases.CASES | choice_cases.CASES


def prompt(case, left_out=()):
    """The same request, minus the facts whose place in the list is left out."""
    words = case.get("words", WORDS)
    facts = [text for i, (_, _, text, _) in enumerate(case["facts"]) if i not in left_out]
    known = words["know"] + "\n" + "\n".join("- "+text for text in facts) + "\n\n" if facts else ""
    return f"{words['you'].format(case['role'])}\n{known}{words['decide']}\n{words['choice']}\n{words['reason']}"


def ask(model, base, token, case, left_out, seed):
    """One decision, with the seed that gave it. The options come in another order every time, so that their place does not count."""
    order = sorted(case["options"])
    Random(seed).shuffle(order)
    words = case.get("words", WORDS)
    user = case["request"]+f"\n\n{words['can']}\n"+"\n".join(f"- {key}: {case['options'][key]}" for key in order)
    schema = dict(type="object", additionalProperties=False, required=["choice", "reason"], properties=dict(
        choice=dict(type="string", enum=order), reason=dict(type="string", maxLength=240)))
    return steady(lambda job: agent.request(model, prompt(case, left_out), user, schema, base, token, job[0], .6, words["tokens"]) | dict(seed=job[0]), (seed,))


def moved(before, after):
    """The option that gained or lost most, and by how many tries."""
    key = max(before.keys() | after.keys(), key=lambda k: (abs(after.get(k, 0)-before.get(k, 0)), k))
    return key, after.get(key, 0)-before.get(key, 0)


def measure(model, base, token, case, heard=None):
    """Every single answer goes into heard, if it is given."""
    everything = range(len(case["facts"]))
    kinds = {kind: [i for i in everything if case["facts"][i][0] == kind] for kind in (STATE, SITUATION, MEMORY)}
    # Seeds are the same with and without a fact. Only the second look at all facts uses others.
    asked = {"all": ((), 0), "control": ((), 5000), "nothing": (tuple(everything), 0)}
    asked |= {f"no {kind}": (tuple(found), 0) for kind, found in kinds.items()} | {i: ((i,), 0) for i in everything}
    with ThreadPoolExecutor(WORKERS) as pool:
        jobs = {key: [pool.submit(ask, model, base, token, case, out, first+n) for n in range(TRIES)] for key, (out, first) in asked.items()}
        replies = {key: [job.result() for job in found] for key, found in jobs.items()}
    if heard is not None:
        heard.update(replies)
    picks = {key: dict(Counter(r["choice"] for r in found).most_common()) for key, found in replies.items()}
    reasons = [r["reason"] for r in replies["all"]+replies["control"]]
    top = next(iter(picks["all"]))
    result = dict(title=case["title"], role=case["role"], request=case["request"], options=case["options"], picks=picks["all"],
                  reason=next(r["reason"] for r in replies["all"] if r["choice"] == top),
                  control=dict(picks=picks["control"], moved=moved(picks["all"], picks["control"])), facts=[], without={})
    for i, (kind, label, text, named) in enumerate(case["facts"]):
        result["facts"].append(dict(group=kind, label=label, text=text, picks=picks[i], moved=moved(picks["all"], picks[i]),
                                    named=sum(bool(re.search(named, reason, re.I)) for reason in reasons), reasons=len(reasons)))
    for key in ("nothing", *(f"no {kind}" for kind in kinds)):
        result["without"][key] = dict(picks=picks[key], moved=moved(picks["all"], picks[key]),
                                      reason=next(r["reason"] for r in replies[key] if r["choice"] == next(iter(picks[key]))))
    return result


def save(path, model, name, found, heard):
    """Results and answers of one case. The other cases in both files stay as they are."""
    labels = [label for _, label, *_ in CASES[name]["facts"]]
    answers = {f"no {labels[key]}" if isinstance(key, int) else key: replies for key, replies in heard.items()}
    # The answers first, so that there are never results without them.
    for file, part in ((path.with_name(ANSWERS), answers), (path, found)):
        saved = json.loads(file.read_text()) if file.exists() else {}
        saved |= dict(model=model.label, tries=TRIES, clear=CLEAR)
        saved.setdefault("cases", {})[name] = part
        file.write_text(json.dumps(saved, indent=1)+"\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("model", help="Model ID, listed by python -m models.check_model")
    parser.add_argument("cases", nargs="*", choices=[*CASES, []], help="Which cases, all of them if none is named")
    args = parser.parse_args()
    model = discover().get(args.model)
    if not model:
        parser.error("Unknown model ID. Run python -m models.check_model to list them.")
    saved = saving.place(RESULTS, model)
    try:
        base = runner.endpoint(model, WORKERS)
        for name in args.cases or CASES:
            heard = {}
            found = measure(model.name, base, runner.token, CASES[name], heard)
            save(saved, model, name, found, heard)
            print(name, found["picks"], "| again", found["control"]["picks"], flush=True)
            for fact in found["facts"]:
                print("  without", fact["label"], fact["moved"], f"named {fact['named']}/{fact['reasons']}", flush=True)
            for key, side in found["without"].items():
                print(" ", key, side["picks"], flush=True)
    finally:
        runner.stop()


if __name__ == "__main__":
    main()
