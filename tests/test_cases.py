"""The cases from work, with a stand-in for the model."""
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
