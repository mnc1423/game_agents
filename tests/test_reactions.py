import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import world
from characters.attributes import WEIGHTS
from models.check_model import NEUTRAL, REFUSALS, decide


class Reactions(unittest.TestCase):
    @patch("models.check_model.urlopen")
    def test_repeat_preserves_decision_and_changes_lines(self, request):
        previous = {"action": "rest", "line": "Time to sleep.", "knight": "Fine.", "fatigue": 50}
        reply = dict(previous, line="Wizard: Time to sleep!")
        request.return_value.__enter__.return_value.read.return_value = json.dumps(
            {"choices": [{"message": {"content": json.dumps(reply)}}]})
        result = decide("campfire", "tired", [previous], 50, base="http://localhost/v1")
        body = json.loads(request.call_args.args[0].data)
        self.assertEqual(body["response_format"]["json_schema"]["schema"]["properties"]["action"]["enum"], ["rest"])
        self.assertTrue(result["fallback"])
        self.assertNotEqual(result["knight"], previous["knight"])
        self.assertEqual(request.call_count, 1)

    @patch("models.check_model.urlopen")
    def test_empty_speaker_labels(self, request):
        reply = {"action": "join", "line": "Wizard:", "knight": "Knight:"}
        request.return_value.__enter__.return_value.read.return_value = json.dumps(
            {"choices": [{"message": {"content": json.dumps(reply)}}]})
        result = decide("campfire", "fully rested", base="http://localhost/v1")
        self.assertTrue(result["fallback"])
        self.assertEqual(result["action"], "join")

    def ask(self, edits, fatigue, mission="patrol", knight="Lead on."):
        """Run one decision on a fresh world. Return the prompt and the result."""
        with TemporaryDirectory() as tmp, patch("models.check_model.urlopen") as request:
            path = Path(tmp) / "test.sqlite3"
            world.init(path)
            state = world.snapshot(path)
            if edits:
                state = world.snapshot(path, dict(actor="Wizard", target="Knight", kind="edit",
                                                  revision=0, values=edits))
            votes = world.votes(state, fatigue, mission)
            action = "join" if all(v["vote"] == "join" for v in votes.values()) else "rest"
            reply = {"action": action, "line": "", "knight": knight}
            request.return_value.__enter__.return_value.read.return_value = json.dumps(
                {"choices": [{"message": {"content": json.dumps(reply)}}]})
            result = decide("campfire", "", (), fatigue, mission, votes, state, base="http://localhost/v1")
            return json.loads(request.call_args.args[0].data)["messages"][0]["content"], result

    def test_tired_knight_admits_it(self):
        prompt, _ = self.ask({}, 85)
        self.assertIn("Refuse to go because Knight needs sleep", prompt)
        self.assertIn("admit YOU need sleep", prompt)
        self.assertNotIn("doubts", prompt)

    def test_tired_wizard_is_not_blamed_on_knight(self):
        prompt, result = self.ask({"fatigue": 96}, 0)
        self.assertIn("Knight is fresh. Wizard is barely standing.", prompt)
        self.assertIn("YOU are exhausted", prompt)
        self.assertIn("because Wizard needs sleep", prompt)
        self.assertNotIn("Knight needs sleep", prompt)
        self.assertIn(result["line"], NEUTRAL["wizard"]["rest"])

    def test_distrust_is_the_stated_reason(self):
        prompt, result = self.ask({"trust": 0, "resentment": 60}, 40)
        self.assertIn("doubts about working with Knight", prompt)
        self.assertNotIn("needs sleep", prompt)
        self.assertIn(result["line"], NEUTRAL["wizard"]["rest"])

    def test_impulse_direction(self):
        from models.check_model import refusal
        from characters.personalities import evaluate, WIZARD, MISSIONS
        vote = evaluate(WIZARD, MISSIONS["patrol"], 45, roll=-1)
        self.assertEqual(vote["cause"], "impulse")
        self.assertIn("something about today does not feel right", refusal("Wizard", "Knight", vote))

    def test_every_cause_has_a_direction(self):
        causes = set(WEIGHTS) | {"relationship", "morale", "caution", "health", "energy", "impulse"}
        self.assertEqual(causes, set(REFUSALS))


class PersonalityTests(unittest.TestCase):
    def test_same_fatigue_different_priorities(self):
        from characters.personalities import invitation
        patrol = invitation(50, "patrol")
        rescue = invitation(50, "rescue")
        self.assertEqual(patrol["wizard"]["vote"], "rest")
        self.assertEqual(patrol["knight"]["vote"], "join")
        self.assertEqual(rescue["wizard"]["vote"], "join")

    def test_pride_and_limit(self):
        from characters.personalities import invitation
        self.assertEqual(invitation(85, "patrol")["knight"]["vote"], "rest")
        self.assertEqual(invitation(85, "duel")["knight"]["vote"], "join")
        self.assertEqual(invitation(100, "duel")["knight"]["vote"], "rest")
