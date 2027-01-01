import unittest
from unittest.mock import patch

from lab import standing
from models import agent


class Standing(unittest.TestCase):
    def answers(self, question, case, way, pick, seed=0):
        def model(_, system, user, schema, *rest):
            seen.append((system, user, schema["properties"]["choice"]["enum"]))
            return dict(choice=pick(seen[-1][2]), thought="Why", say="Words")
        seen = []
        with patch.object(agent, "request", model):
            row = standing.once("model", "", None, (question, case, way, "Cleric", "Knight", seed))
        return row, seen[0]

    def test_both_ways_hold_the_same_decision(self):
        for question, cases in standing.CASES.items():
            key, yes = ("distance@Knight", "apart") if question == standing.START else ("near@Knight", "together")
            for case in cases:
                with self.subTest(case):
                    row, (notes, _, choices) = self.answers(question, case, standing.AMONG, lambda c: key)
                    self.assertIn(key, choices)
                    self.assertTrue(row["does"])
                    row, (same, user, choices) = self.answers(question, case, standing.ALONE, lambda c: yes)
                    self.assertTrue(row["does"])
                    self.assertEqual({"apart", "together"}, set(choices))
                    # Word for word the same notes, only the question differs.
                    self.assertEqual(notes.split("\n\nDecide")[0], same.split("\n\nDecide")[0])
                    self.assertFalse(self.answers(question, case, standing.ALONE, lambda c: next(k for k in c if k != yes))[0]["does"])

    def test_yes_and_no_take_turns_at_coming_first(self):
        first = {self.answers(standing.START, "Slapped yesterday", standing.ALONE, lambda c: "apart", seed)[1][2][0] for seed in range(8)}
        self.assertEqual({"apart", "together"}, first)


if __name__ == "__main__":
    unittest.main()
