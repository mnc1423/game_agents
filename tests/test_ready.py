"""Can a model be tested at all?"""
import json
import unittest

from lab import cases, ready


class Ready(unittest.TestCase):
    def test_gibberish_is_not_usable(self):
        case = cases.CASES["slot"]
        for reason, good in (("lateinit lateinit lateinit chunk chunk lateinit lateinit", False), ("\u200b \u200b", False), ("Yes.", False),
                             ("The payments fault charges customers twice, so their fix comes first.", True)):
            self.assertEqual(ready.usable(dict(choice="give", reason=reason), case), good, reason)
        self.assertFalse(ready.usable(dict(choice="sell", reason="They pay us well for it."), case))

    def test_real_answers_are_usable(self):
        for path in cases.RESULTS.parent.glob("**/work-cases.json"):
            for name, case in json.loads(path.read_text())["cases"].items():
                self.assertTrue(ready.usable(dict(choice=next(iter(case["picks"])), reason=case["reason"]), case), name)
