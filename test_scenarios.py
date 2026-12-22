import unittest

from scenarios import evaluate, suite


class ScenarioTests(unittest.TestCase):
    def test_presets(self):
        groups = suite()
        for name, group in groups.items():
            for case in group["cases"]:
                with self.subTest(group=name, case=case["name"]):
                    self.assertTrue(case["passed"], case)

    def test_every_fatigue_level(self):
        inputs = {tuple(c["values"]) for c in suite()["Party votes"]["cases"]}
        self.assertEqual(inputs, {(m, n) for m in ("patrol", "rescue", "duel")
                                  for n in range(101)})

    def test_ungraded(self):
        result = evaluate("Growth", [2, 1, 0, 0, False])
        self.assertIsNone(result["passed"])
        self.assertIsNone(result["expected"])

    def test_invalid_case(self):
        for inputs in (["patrol", True], ["patrol", 101], ["unknown", 20], []):
            with self.assertRaises(ValueError):
                evaluate("Party votes", inputs)
