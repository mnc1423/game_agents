from collections import Counter
import unittest
from unittest.mock import patch

from lab import blocking as lab
from models import agent


class Blocking(unittest.TestCase):
    def test_every_way_of_asking_holds_the_same_facts(self):
        for name, case in lab.CASES.items():
            for moment in lab.MOMENTS:
                with self.subTest(name, moment=moment):
                    self.assertEqual(1, len({lab.given(case, moment, way, 0)[0].split("\n\n")[0] for way in lab.WAYS}))
                    self.assertIn(case["name"], lab.question(case, moment, lab.DIRECT)[0])

    def test_only_the_direct_question_and_the_list_name_the_change(self):
        for case in lab.CASES.values():
            for moment in lab.MOMENTS:
                asked, answers = lab.question(case, moment, lab.STATUS)
                self.assertNotIn("block", asked)
                self.assertEqual({lab.BLOCKED, lab.OPEN}, set(answers))
                self.assertEqual({lab.BLOCKED, lab.OPEN, lab.CHECKED}, set(lab.question(case, moment, lab.GRADED)[1]))

    def test_answers_take_turns_at_coming_first(self):
        for way in lab.WAYS:
            first = Counter(lab.given(lab.CASES["app"], lab.LIGHT, way, seed)[2][0] for seed in range(lab.EACH))
            self.assertLessEqual(max(first.values())-min(first.values()), 1)
            self.assertEqual(len(lab.question(lab.CASES["app"], lab.LIGHT, way)[1]), len(first))

    def test_doing_something_else_changes_nothing(self):
        for moment, status in ((lab.SERIOUS, lab.OPEN), (lab.FIXED, lab.BLOCKED)):
            with patch.object(agent, "request", return_value=dict(choice="stock", reason="Why")):
                self.assertEqual(status, lab.once("m", "", None, ("supplier", moment, lab.AMONG, 0))["status"])

    def test_every_cell_has_as_many_tries(self):
        self.assertEqual({48}, set(Counter(j[1:3] for j in lab.jobs()).values()))


if __name__ == "__main__":
    unittest.main()
