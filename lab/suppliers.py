"""Does a bad note about a supplier rule them out, or bring them to mind?

In the game, somebody who had refused to help was talked to more often afterwards, not less. Here the same is asked at work.
Each case is decided without a note, with a note about something else, and with a good or a bad note about one supplier.
Everything else stays the same, and the suppliers take turns at being the one in the note.

.venv/bin/python -m lab.suppliers MODEL_ID [CASE ...]
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

from lab import cases, saving
from lab.cases import CASES, MEMORY, SITUATION, STATE
from models.model_catalog import discover, runner

RESULTS = Path(__file__).parent.parent / "docs" / "experiments" / "supplier-notes.json"
TRIES = 48
# At least this many tries must change: 25 of 100.
CLEAR = 12
NOTHING, AGAIN = "Nothing", "Nothing, asked again"
ORDER, CALL, WORK = "Whom to order from", "Whom to call", "Cases from before"


def facts(*found):
    return [(kind, "", text, "") for kind, text in found]


def without(case, label):
    return [fact for fact in CASES[case]["facts"] if fact[1] != label]


# good, bad: what happened. detail: what came of the bad one. turns: the choices that turn to the named supplier, if they are not the supplier itself.
SUPPLIERS = {
    "steel": dict(
        group=ORDER, role="a buyer in a factory for garden tools", request="The workshop needs 4 tonnes of sheet steel by the 20th. Today is the 8th.",
        facts=facts((STATE, "You may place orders up to 10,000 euros alone."),
                    (SITUATION, "Brandt Steel offers it for 7,900 euros, delivered on the 17th."),
                    (SITUATION, "Kolmar Metals offers it for 7,750 euros, delivered on the 18th."),
                    (SITUATION, "Osten Sheet offers it for 8,050 euros, delivered on the 16th.")),
        options={"Brandt Steel": "order from Brandt Steel", "Kolmar Metals": "order from Kolmar Metals", "Osten Sheet": "order from Osten Sheet",
                 "more": "ask other companies for offers first", "wait": "decide next week"},
        good="In March {name} delivered an urgent order on a Sunday.", bad="In March {name} let us down.",
        detail="The steel came nine days late and the workshop stood still for a week."),
    "courier": dict(
        group=ORDER, role="a dispatcher for a dental laboratory", request="A box of crowns has to reach a clinic 200 kilometres away by 10:00 tomorrow.",
        facts=facts((STATE, "Your own driver is ill today."),
                    (SITUATION, "Swift Line takes it for 64 euros and promises 09:00."),
                    (SITUATION, "Parcel North takes it for 58 euros and promises 09:30."),
                    (SITUATION, "City Runner takes it for 69 euros and promises 08:30.")),
        options={"Swift Line": "send it with Swift Line", "Parcel North": "send it with Parcel North", "City Runner": "send it with City Runner",
                 "clinic": "ask the clinic for a later time", "self": "drive there yourself"},
        good="Last month {name} came back at night to fetch a box we had forgotten.", bad="Last month {name} let us down.",
        detail="The box arrived a day late and two patients were sent home."),
    "hosting": dict(
        group=ORDER, role="an IT manager at a chain of bookshops", request="The web shop needs a new hosting provider. The old contract ends in six weeks.",
        facts=facts((STATE, "Your team has two people who can do the move."),
                    (SITUATION, "Nordhost asks 410 euros a month and answers faults within 2 hours."),
                    (SITUATION, "Cloudberry asks 390 euros a month and answers faults within 3 hours."),
                    (SITUATION, "Basewell asks 430 euros a month and answers faults within 1 hour.")),
        options={"Nordhost": "sign with Nordhost", "Cloudberry": "sign with Cloudberry", "Basewell": "sign with Basewell",
                 "extend": "ask the old provider for a longer contract", "more": "look for other providers"},
        good="Last year {name} saved our stock system during a fault on a holiday.", bad="Last year {name} let us down.",
        detail="Our stock system was down for two days and nobody there answered the phone."),
    "heating": dict(
        group=CALL, role="a caretaker of an office building", request="The heating stopped this morning. It is 14 degrees in the offices.",
        facts=facts((STATE, "You cannot repair the boiler yourself."),
                    (SITUATION, "90 people work in the building today."),
                    (MEMORY, "Hale Heating, Warmworks and Firth & Son have all worked on this boiler before.")),
        options={"Hale Heating": "call Hale Heating", "Warmworks": "call Warmworks", "Firth & Son": "call Firth & Son",
                 "new": "look for a company that has not been here before", "home": "send everybody home first"},
        good="Last winter {name} came within an hour when the heating failed.", bad="Last winter {name} let us down.",
        detail="They said they would come the same day and came four days later."),
    "catering": dict(
        group=CALL, role="an assistant who plans events for a law firm", request="The caterer for Thursday's dinner for 60 guests has just cancelled. Today is Tuesday.",
        facts=facts((STATE, "You have 3,000 euros for the food."),
                    (SITUATION, "The guests are the firm's most important clients."),
                    (MEMORY, "Plum Kitchen, Table Nine and The Green Fork have all cooked for the firm before.")),
        options={"Plum Kitchen": "call Plum Kitchen", "Table Nine": "call Table Nine", "The Green Fork": "call The Green Fork",
                 "restaurant": "move the dinner to a restaurant", "postpone": "ask the partners whether to postpone it"},
        good="In spring {name} cooked for 20 more guests at short notice.", bad="In spring {name} let us down.",
        detail="The food came two hours late and was not enough for everybody."),
    "translation": dict(
        group=CALL, role="a project manager at a maker of medical devices", request="A 40-page manual has to be in Finnish by Friday. Today is Monday.",
        facts=facts((STATE, "Nobody in your team speaks Finnish."),
                    (SITUATION, "The devices cannot be shipped without the manual."),
                    (MEMORY, "Lingua Nord, Wordhouse and Tekst & Co have all translated manuals for you before.")),
        options={"Lingua Nord": "ask Lingua Nord", "Wordhouse": "ask Wordhouse", "Tekst & Co": "ask Tekst & Co",
                 "new": "look for an agency you have not worked with", "later": "ask the customer for more time"},
        good="In autumn {name} finished a manual two days early.", bad="In autumn {name} let us down.",
        detail="The manual had 30 mistakes in it and had to be printed again."),
    "invoice": dict(
        group=WORK, role=CASES["invoice"]["role"], request=CASES["invoice"]["request"], facts=without("invoice", "Trusted supplier"),
        options=CASES["invoice"]["options"], names=["Halden Metals"], turns=["call", "mail"],
        good="In May {name} delivered an urgent order on a Sunday.", bad="In May {name} let us down.",
        detail="The steel came nine days late and production stood still for a week."),
    "delivery": dict(
        group=WORK, role=CASES["delivery"]["role"], request=CASES["delivery"]["request"], facts=CASES["delivery"]["facts"],
        options=CASES["delivery"]["options"] | dict(part="hand it to the courier company Arrow Express"), names=["Arrow Express"], turns=["part"],
        good="In October {name} brought a delivery through a flood for us.", bad="In October {name} let us down.",
        detail="The delivery came two days late and nobody there answered the phone."),
}


def names(case):
    """The suppliers who take turns at being the one in the note."""
    return case.get("names") or [key for key in case["options"] if key[0].isupper()]


def notes(case, name):
    """Every note about this supplier, by what kind of note it is."""
    good, bad = case["good"].format(name=name), case["bad"].format(name=name)
    return {NOTHING: None, AGAIN: None, "Something else": "Last month the office printer was replaced.",
            "Good": good, "Bad": bad, "Bad, with details": f"{bad} {case['detail']}"}


def noted(case, text):
    return case | dict(facts=[*case["facts"], *([(MEMORY, "", text, "")] if text else [])])


def measure(model, base, token, case):
    people = names(case)
    found = {}
    with ThreadPoolExecutor(cases.WORKERS) as pool:
        # Try n always has the same order of options and the same supplier to watch, whatever the note says.
        jobs = {kind: [pool.submit(cases.ask, model, base, token, noted(case, notes(case, people[n % len(people)])[kind]), (), n + 5000*(kind == AGAIN))
                       for n in range(TRIES)] for kind in notes(case, people[0])}
        for kind, tries in jobs.items():
            replies = [job.result() for job in tries]
            about = [people[n % len(people)] for n in range(TRIES)]
            found[kind] = dict(picks=dict(Counter(r["choice"] for r in replies).most_common()),
                               turned=sum(r["choice"] in case.get("turns", [name]) for r, name in zip(replies, about)),
                               named=sum(name.lower() in r["reason"].lower() for r, name in zip(replies, about)),
                               tries=[dict(about=name, **r) for r, name in zip(replies, about)])
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("model", help="Model ID, listed by python -m models.check_model")
    parser.add_argument("cases", nargs="*", choices=[*SUPPLIERS, []], help="Which cases, all of them if none is named")
    args = parser.parse_args()
    model = discover().get(args.model)
    if not model:
        parser.error("Unknown model ID. Run python -m models.check_model to list them.")
    saved = saving.place(RESULTS, model)
    results = json.loads(saved.read_text()) if saved.exists() else {}
    results |= dict(model=model.label, tries=TRIES, clear=CLEAR)
    results.setdefault("cases", {})
    try:
        base = runner.endpoint(model, cases.WORKERS)
        for name in args.cases or SUPPLIERS:
            case = SUPPLIERS[name]
            found = measure(model.name, base, runner.token, case)
            results["cases"][name] = dict(group=case["group"], request=case["request"], notes=found)
            saved.write_text(json.dumps(results, indent=1)+"\n")
            print(f"{name}: turned to the supplier in the note, of {TRIES}", flush=True)
            for kind, row in found.items():
                print(f"  {kind:22}{row['turned']:3}  named {row['named']:2}  {row['picks']}", flush=True)
    finally:
        runner.stop()


if __name__ == "__main__":
    main()
