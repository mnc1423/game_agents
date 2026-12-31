"""The experiment that removes one fact at a time, with a stand-in for the model."""
import json
import unittest
from unittest.mock import patch

from lab import influence
from models import agent


def answer(model, system, user, schema, base, token, seed, temp, limit):
    """Sleeps when sick, otherwise always the same other thing."""
    agent.ASKED.last = dict(model=model, system=system, user=user, schema=schema, temp=temp, limit=limit)
    picks = sorted(schema["properties"]["choice"]["enum"])
    awake = next(c for c in picks if not c.startswith("sleep@"))
    choice = next((c for c in picks if c.startswith("sleep@")), awake) if "you are too sick" in user else awake
    return dict(choice=choice, thought="I am sick.", say="Goodnight.")


class Influence(unittest.TestCase):
    def test_finds_the_fact_that_matters_and_reports_it(self):
        with patch.object(agent, "request", answer), patch.dict(influence.SAVES, {"Sickness": influence.SAVES["Sickness"]}, clear=True):
            cases = list(influence.staged(type("M", (), {"name": "m"}), "http://x", None, 2))
            lines = [json.loads(json.dumps(influence.measure(*case, "http://x", None))) for case in cases]
        self.assertEqual(len(lines), 2)
        sick = [line for line in lines if line["choice"].startswith("sleep@")]
        self.assertEqual(len(sick), 1)
        effects = {p["key"]: (p["effect"], p["named"]) for p in sick[0]["parts"]}
        self.assertEqual(effects["illness"], ("clear", True))
        self.assertEqual({e for key, (e, _) in effects.items() if key != "illness"}, {"none"})
        text = influence.report(lines)
        self.assertIn("Nothing removed, asked again: 0 of 2 (0%)", text)
        self.assertIn("Being sick: 1 of 2 (50%), choice made 50% less often", text)

    def test_close_decisions_are_left_out(self):
        turns = iter(range(100))

        def torn(model, system, user, schema, *rest):
            return dict(choice=schema["properties"]["choice"]["enum"][next(turns) % 3], thought="Why not.", say="Hm.")
        with patch.object(agent, "request", answer):
            case = next(influence.staged(type("M", (), {"name": "m"}), "http://x", None, 1))
        with patch.object(agent, "request", torn):
            line = influence.measure(*case, "http://x", None)
        self.assertNotIn("parts", line)
        self.assertIn("1 decisions, 0 of them steady", influence.report([line]))
