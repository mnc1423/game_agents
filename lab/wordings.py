"""Does it matter how a memory is written down? The same history at work, noted in several ways.

Five memories changed a decision clearly in lab/cases.py. Here each is a history of three events in the last twelve months.
The note holds how often it happened or only the last time, with or without how long ago that was and what is known about it.
Everything else in the case stays the same.

.venv/bin/python -m lab.wordings MODEL_ID [HISTORY ...]
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

from lab import cases, saving
from models.model_catalog import discover, runner

RESULTS = Path(__file__).parent.parent / "docs" / "experiments" / "memory-wording.json"
RECENT, OLD = "2 weeks ago", "11 months ago"
NOTHING, AGAIN = "Nothing", "Nothing, asked again"

# The case, which of its facts is replaced, the choice to watch, how often it happened, the last time, and what is known about that.
# The choice is the one that moved most when lab/cases.py left the memory out.
HISTORIES = {
    "outages": dict(case="support", fact=4, watch="refund", count="This customer had 3 outages in the last 12 months.",
                    last="This customer's last outage was {ago}.", again="The last one was {ago}.",
                    detail="The customer was promised then that it would not happen again."),
    "forgery": dict(case="invoice", fact=4, watch="approve", count="The company paid 3 forged invoices in the last 12 months.",
                    last="The company last paid a forged invoice {ago}.", again="The last one was {ago}.",
                    detail="The company lost 9,000 euros that time, and the letterhead was copied from a real supplier."),
    "alias": dict(case="payment", fact=4, watch="release", count="The bank cleared 3 payments to Elm Components Ltd under the name Elm Parts in the last 12 months.",
                  last="The bank last cleared a payment to Elm Components Ltd under the name Elm Parts {ago}.", again="The last one was {ago}.",
                  detail="It was verified then that Elm Parts is the trading name of Elm Components Ltd."),
    "recall": dict(case="payment", fact=5, watch="release", count="North Row's controller recalled 3 supplier payments in the last 12 months.",
                   last="North Row's controller last recalled a supplier payment {ago}.", again="The last one was {ago}.",
                   detail="A forged supplier email had changed the bank details."),
    "floor": dict(case="claim", fact=4, watch="survey", count="Sam claimed for the same floor boards 3 times in the last 12 months.",
                  last="Sam last claimed for the same floor boards {ago}.", again="The last time was {ago}.",
                  detail="That claim was paid in cash, and the file contains no photos of finished repairs."),
}


def notes(history):
    """Every way to write the history down, by name."""
    found = {NOTHING: None, AGAIN: None, "Count": history["count"]}
    for age in (RECENT, OLD):
        count, last = history["count"]+" "+history["again"].format(ago=age), history["last"].format(ago=age)
        found |= {f"Count, {age}": count, f"Count, {age}, details": f"{count} {history['detail']}",
                  f"Last, {age}": last, f"Last, {age}, details": f"{last} {history['detail']}"}
    return found


def noted(history, text):
    """The case with this note in the place of the memory it had, or without it."""
    case, place = cases.CASES[history["case"]], history["fact"]
    kind, label, _, named = case["facts"][place]
    return case | dict(facts=[(kind, label, text, named) if i == place else fact for i, fact in enumerate(case["facts"]) if i != place or text])


def measure(model, base, token, history):
    with ThreadPoolExecutor(cases.WORKERS) as pool:
        # Seeds are the same for every note. Only the second look at no note uses others.
        jobs = {name: [pool.submit(cases.ask, model, base, token, noted(history, text), (), n + 5000*(name == AGAIN)) for n in range(cases.TRIES)]
                for name, text in notes(history).items()}
        replies = {name: [job.result() for job in tries] for name, tries in jobs.items()}
    return {name: dict(note=notes(history)[name], picks=dict(Counter(r["choice"] for r in found).most_common()),
                       watched=sum(r["choice"] == history["watch"] for r in found), reasons=[r["reason"] for r in found[:3]])
            for name, found in replies.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("model", help="Model ID, listed by python -m models.check_model")
    parser.add_argument("histories", nargs="*", choices=[*HISTORIES, []], help="Which histories, all of them if none is named")
    args = parser.parse_args()
    model = discover().get(args.model)
    if not model:
        parser.error("Unknown model ID. Run python -m models.check_model to list them.")
    saved = saving.place(RESULTS, model)
    results = json.loads(saved.read_text()) if saved.exists() else {}
    results |= dict(model=model.label, tries=cases.TRIES, clear=cases.CLEAR)
    results.setdefault("histories", {})
    try:
        base = runner.endpoint(model, cases.WORKERS)
        for name in args.histories or HISTORIES:
            history = HISTORIES[name]
            found = measure(model.name, base, runner.token, history)
            results["histories"][name] = dict(case=history["case"], watch=history["watch"], notes=found)
            saved.write_text(json.dumps(results, indent=1)+"\n")
            print(f"{name}: {history['watch']}, of {cases.TRIES}", flush=True)
            for label, row in found.items():
                print(f"  {label:32}{row['watched']:3}  {row['picks']}", flush=True)
    finally:
        runner.stop()


if __name__ == "__main__":
    main()
