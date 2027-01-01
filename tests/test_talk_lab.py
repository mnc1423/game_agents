"""Whole talks that begin with a need, with a stand-in for the model."""
import unittest
from unittest.mock import patch

from lab import talks
from models import agent


class TalkLab(unittest.TestCase):
    def test_counts_requests_and_what_came_of_them(self):
        # Whoever reads the added fact asks for an errand, and everyone says yes.
        def answer(model, system, user, schema, *_):
            choices = schema["properties"]["choice"]["enum"]
            if "feeling" not in schema["properties"]:
                return dict(choice=next(c for c in choices if c.startswith("talk@")), thought="I need medicine.", say="Hm.")
            pick = next((c for c in choices if c.startswith("accept:")), None) or next(
                (c for c in choices if talks.FACT in user and c.startswith("errand:")), "talk" if "talk" in choices else choices[0])
            return dict(thought="So.", choice=pick, say=f"Line {len(user)}.", feeling="same")
        with patch.object(agent, "request", answer), patch.object(talks, "EACH", 1), patch("builtins.print"):
            found = talks.measure("m", "http://x", None)
        self.assertEqual([len(found[label]) for label in (talks.PLAIN, talks.ADDED)], [20, 20])
        self.assertFalse(any(t["asked"] or t["granted"] for t in found[talks.PLAIN]))
        self.assertTrue(all(t["asked"] and t["granted"] for t in found[talks.ADDED]))


if __name__ == "__main__":
    unittest.main()
