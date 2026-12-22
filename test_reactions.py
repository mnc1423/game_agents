import json
import unittest
from unittest.mock import patch

from check_model import decide


class Reactions(unittest.TestCase):
    @patch("check_model.urlopen")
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

    @patch("check_model.urlopen")
    def test_empty_speaker_labels(self, request):
        reply = {"action": "join", "line": "Wizard:", "knight": "Knight:"}
        request.return_value.__enter__.return_value.read.return_value = json.dumps(
            {"choices": [{"message": {"content": json.dumps(reply)}}]})
        result = decide("campfire", "fully rested", base="http://localhost/v1")
        self.assertTrue(result["fallback"])
        self.assertEqual(result["action"], "join")


class PersonalityTests(unittest.TestCase):
    def test_same_fatigue_different_priorities(self):
        from personalities import invitation
        patrol = invitation(50, "patrol")
        rescue = invitation(50, "rescue")
        self.assertEqual(patrol["wizard"]["vote"], "rest")
        self.assertEqual(patrol["knight"]["vote"], "join")
        self.assertEqual(rescue["wizard"]["vote"], "join")

    def test_pride_and_limit(self):
        from personalities import invitation
        self.assertEqual(invitation(85, "patrol")["knight"]["vote"], "rest")
        self.assertEqual(invitation(85, "duel")["knight"]["vote"], "join")
        self.assertEqual(invitation(100, "duel")["knight"]["vote"], "rest")
