"""The cases from work, with a stand-in for the model."""
from collections import Counter
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from lab import cases, choice_cases
from models import agent


class Cases(unittest.TestCase):
    def test_every_case_is_complete(self):
        for name, case in cases.CASES.items():
            with self.subTest(name):
                self.assertEqual({kind for kind, *_ in case["facts"]}, {cases.STATE, cases.SITUATION, cases.MEMORY})
                self.assertIn("reason", cases.prompt(case))
                # The saved answers are found by these names.
                self.assertEqual(len({label for _, label, *_ in case["facts"]} | {cases.STATE, cases.SITUATION, cases.MEMORY}), len(case["facts"])+3)

    def test_choices_from_the_game_match_the_other_cases(self):
        self.assertEqual(len(cases.CASES), 18)
        for name, case in choice_cases.CASES.items():
            with self.subTest(name):
                self.assertEqual([kind for kind, *_ in case["facts"]], [k for k in (cases.STATE, cases.SITUATION, cases.MEMORY) for _ in range(2)])
                self.assertEqual(len(case["options"]), 6)
                # A reason that repeats a fact counts as naming it, and the request alone does not.
                for _, label, text, named in case["facts"]:
                    self.assertRegex(text, "(?i)"+named, label)
                    self.assertNotRegex(case["request"], "(?i)"+named, label)

    def test_a_fact_left_out_is_gone_and_its_effect_is_found(self):
        case = cases.CASES["support"]

        def answer(model, system, user, schema, *_):
            self.assertEqual(sorted(schema["properties"]["choice"]["enum"]), sorted(case["options"]))
            return dict(choice="wait" if "outage in" in system else "refund", reason="There is a known outage.")
        with patch.object(agent, "request", answer):
            found = cases.measure("m", "http://x", None, case)
        facts = {f["label"]: f for f in found["facts"]}
        self.assertEqual(found["picks"], {"wait": cases.TRIES})
        self.assertEqual(found["control"]["moved"][1], 0)
        self.assertEqual(abs(facts["Known outage"]["moved"][1]), cases.TRIES)
        self.assertEqual(facts["Known outage"]["named"], facts["Known outage"]["reasons"])
        self.assertEqual({f["moved"][1] for label, f in facts.items() if label != "Known outage"}, {0})
        self.assertEqual(found["without"]["no Situation"]["picks"], {"refund": cases.TRIES})
        self.assertEqual(found["without"]["no State"]["picks"], {"wait": cases.TRIES})
        self.assertNotIn("What you know", cases.prompt(case, range(6)))

    def test_every_answer_is_saved_and_gives_the_same_counts(self):
        model, case = SimpleNamespace(label="m · a · 1 GB"), cases.CASES["support"]
        asked = []

        def answer(name, system, user, schema, base, token, seed, *_):
            asked.append(seed)
            # One answer is cut off and asked for again.
            if seed == 3 and asked.count(3) == 1:
                raise ValueError
            return dict(choice=schema["properties"]["choice"]["enum"][0], reason=f"Because of {seed}.")
        with TemporaryDirectory() as folder, patch.object(agent, "request", answer):
            path, heard = Path(folder)/"work-cases.json", {}
            found = cases.measure("m", "http://x", None, case, heard)
            cases.save(path, model, "support", found, heard)
            cases.save(path, model, "invoice", dict(old=1), {})
            # Measured once more, a case replaces itself and leaves the others alone.
            cases.save(path, model, "support", found, heard)
            results, answers = (json.loads(path.with_name(name).read_text())["cases"] for name in (path.name, cases.ANSWERS))
        self.assertEqual((results["invoice"], answers["invoice"]), (dict(old=1), {}))
        mine = answers["support"]
        self.assertEqual(sum(map(len, mine.values())), 12*cases.TRIES)
        counts = {key: dict(Counter(r["choice"] for r in replies)) for key, replies in mine.items()}
        self.assertEqual(counts["all"], results["support"]["picks"])
        self.assertEqual(counts["control"], results["support"]["control"]["picks"])
        for fact in results["support"]["facts"]:
            self.assertEqual(counts["no "+fact["label"]], fact["picks"])
        for key, side in results["support"]["without"].items():
            self.assertEqual(counts[key], side["picks"])
        for reply in (r for replies in mine.values() for r in replies):
            self.assertEqual(reply["reason"], f"Because of {reply['seed']}.")
