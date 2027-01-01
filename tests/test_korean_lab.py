import re
import unittest
from unittest.mock import patch

from lab import cases, korean as lab
from models import agent


class Korean(unittest.TestCase):
    def test_both_languages_hold_the_same_case(self):
        for name, said in lab.KOREAN.items():
            case = cases.CASES[name]
            with self.subTest(name):
                self.assertEqual(case["options"].keys(), said["options"].keys())
                self.assertEqual(len(case["facts"]), len(said["facts"]))
                for (_, label, text, _), (korean, _) in zip(case["facts"], said["facts"]):
                    # The months are words in English.
                    missing = set(re.findall(r"\d+", text)) - set(re.findall(r"\d+", korean))
                    self.assertFalse(missing, label)

    def test_a_reason_that_repeats_a_fact_counts_as_naming_it(self):
        for name, said in lab.KOREAN.items():
            for text, named in said["facts"]:
                with self.subTest(name, text=text):
                    self.assertRegex(text, named)

    def test_only_the_reason_line_changes_in_the_half_way(self):
        for name in lab.KOREAN:
            plain, half = cases.prompt(cases.CASES[name]).splitlines(), cases.prompt(lab.asked(name, lab.REASON)).splitlines()
            self.assertEqual(plain[:-1], half[:-1])
            self.assertIn("in Korean", half[-1])

    def test_everything_but_the_field_names_is_korean(self):
        with patch.object(agent, "request", return_value=dict(choice="go", reason="네")) as sent:
            for name in lab.KOREAN:
                cases.ask("m", "", None, lab.asked(name, lab.ALL), (), 0)
                system, user = sent.call_args.args[1:3]
                latin = set(re.findall(r"[A-Za-z]+", system+user))
                self.assertEqual({"choice", "reason", "ID"}, latin - set(cases.CASES[name]["options"]))
                self.assertEqual(lab.TOKENS, sent.call_args.args[-1])

    def test_what_counts_as_korean(self):
        self.assertTrue(lab.in_korean("계좌가 달라서 Halden Metals에 먼저 전화합니다."))
        self.assertFalse(lab.in_korean("The account is new."))
        self.assertFalse(lab.in_korean("은행 계좌를 確認해야 합니다."))


if __name__ == "__main__":
    unittest.main()
