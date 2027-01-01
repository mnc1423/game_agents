"""The rules of the guide, applied to results that were judged by hand before."""
import unittest

from lab import verdicts


class Verdicts(unittest.TestCase):
    def setUp(self):
        self.qwen = verdicts.everything()["Qwen3.5-9B-Q4_K_M"]

    def test_the_first_model_is_judged_as_in_the_guide(self):
        self.assertTrue(all(self.qwen["blocking"]["reliable"].values()))
        self.assertEqual(self.qwen["suppliers"]["Good: raised"], ["hosting", "heating", "catering", "translation"])
        self.assertEqual(self.qwen["suppliers"]["Bad: lowered"], ["heating"])
        self.assertEqual(self.qwen["suppliers"]["Bad: raised"], [])
        self.assertEqual(self.qwen["wordings"]["wording"], ["alias", "recall"])
        self.assertEqual(self.qwen["wordings"]["time"], [])

    def test_a_question_needs_a_clear_loss_and_a_steady_control(self):
        def found(moved, control):
            fact = dict(group="Situation", label="Hearsay", moved=["on", moved])
            return dict(clear=10, cases=dict(recall=dict(picks=dict(on=24), facts=[fact], control=dict(moved=["on", control]))))
        for moved, control, answer in ((-12, 2, True), (-9, 2, False), (-12, 11, False)):
            self.assertEqual(verdicts.decisions(found(moved, control))["asked"], dict(recall=answer))

    def test_a_status_that_hardly_blocks_cannot_be_relied_on(self):
        moments = {"Something harmless": 0, "Something serious": 10, "Blocked, nothing new": 20, "Blocked, cause gone": 0}
        found = dict(found=dict(status={m: dict(status=dict(blocked=n)) for m, n in moments.items()}))
        self.assertEqual(verdicts.blocking(found)["reliable"], dict(status=False))


if __name__ == "__main__":
    unittest.main()
