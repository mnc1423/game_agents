"""What every measured model decided at work, judged by the rules that the guide fixed before the first run.

.venv/bin/python -m lab.verdicts          as tables to read
.venv/bin/python -m lab.verdicts --json   as data
"""
import json
import sys
from itertools import combinations

from lab import cases

FOLDER = cases.RESULTS.parent
# The two questions that come from the game: the fact whose loss has to change the decision.
ASKED = {"transfer": "Reason for it", "recall": "Hearsay"}


def decisions(found):
    clear, kinds = found["clear"], (cases.STATE, cases.SITUATION, cases.MEMORY)
    facts = [(name, f) for name, case in found["cases"].items() for f in case["facts"]]
    told = [(name, f) for name, f in facts if abs(f["moved"][1]) >= clear]
    return dict(cases=len(found["cases"]), facts=len(facts), clear=[[name, f["label"], f["group"], *f["moved"]] for name, f in told],
                by_kind={kind: sum(f["group"] == kind for _, f in told) for kind in kinds},
                chance=max((abs(case["control"]["moved"][1]) for case in found["cases"].values()), default=0),
                favorite={name: [key := max(case["picks"], key=case["picks"].get), case["picks"][key]] for name, case in found["cases"].items()},
                asked={name: any(n == name and f["label"] == label for n, f in told) and abs(found["cases"][name]["control"]["moved"][1]) < clear
                       for name, label in ASKED.items() if name in found["cases"]})


def blocking(found, clear=12):
    ways = {way: {moment: row["status"].get("blocked", 0) for moment, row in rows.items()} for way, rows in found["found"].items()}
    moments = list(next(iter(ways.values())))
    return dict(blocked=ways, reliable={way: n["Something serious"]-n["Something harmless"] >= clear and n["Blocked, nothing new"]-n["Blocked, cause gone"] >= clear
                                        for way, n in ways.items()},
                pushes=[m for m in moments if max(n[m] for n in ways.values())-min(n[m] for n in ways.values()) >= clear])


def suppliers(found):
    turned = {name: {kind: row["turned"] for kind, row in case["notes"].items()} for name, case in found["cases"].items()}

    def moved(kind, way):
        """The cases in which a note clearly differs from both looks without one."""
        return [name for name, n in turned.items() if all(way*(n[kind]-n[plain]) >= found["clear"] for plain in ("Nothing", "Nothing, asked again"))]
    return dict(turned=turned, **{f"{kind}: {word}": moved(kind, way) for kind in ("Good", "Bad", "Bad, with details") for word, way in (("raised", 1), ("lowered", -1))})


def wordings(found):
    watched = {name: {kind: row["watched"] for kind, row in history["notes"].items()} for name, history in found["histories"].items()}
    ages = ("2 weeks ago", "11 months ago")
    notes = lambda n, age: [k for k in n if age in k and "seeds" not in k and "again" not in k]
    return dict(watched=watched,
                wording=[name for name, n in watched.items() if any(abs(n[a]-n[b]) >= found["clear"] for age in ages for a, b in combinations(notes(n, age), 2))],
                time=[name for name, n in watched.items() if any(abs(n[a]-n[a.replace(*ages)]) >= found["clear"] for a in notes(n, ages[0]))])


TESTS = {"work-cases.json": decisions, "blocking.json": blocking, "supplier-notes.json": suppliers, "memory-wording.json": wordings}


def everything(folder=FOLDER):
    """Every model by name, the first one first. A test that has not been run is left out."""
    models = {}
    for place in (folder, *sorted(p for p in folder.glob("*/") if p.is_dir())):
        for file, judge in TESTS.items():
            if (place/file).is_file():
                found = json.loads((place/file).read_text())
                models.setdefault(found["model"].split(" · ")[0], {})[judge.__name__] = judge(found)
    return models


def main():
    models = everything()
    if "--json" in sys.argv:
        return print(json.dumps(models, indent=1))
    for model, tests in models.items():
        print(f"\n## {model}")
        for test, verdict in tests.items():
            print(f"\n{test}")
            for key, value in verdict.items():
                if isinstance(value, dict):
                    print(f"  {key}")
                    for name, inner in value.items():
                        print(f"    {name:28}{inner if not isinstance(inner, dict) else '  '.join(f'{k} {v}' for k, v in inner.items())}")
                else:
                    print(f"  {key}: {value}")


if __name__ == "__main__":
    main()
