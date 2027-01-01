"""The ways to write a memory down, with a stand-in for the model."""
import unittest
from unittest.mock import patch

from lab import cases, wordings
from models import agent


class Wordings(unittest.TestCase):
    def test_only_the_memory_differs(self):
        for name, history in wordings.HISTORIES.items():
            case = cases.CASES[history["case"]]
            with self.subTest(name):
                self.assertEqual(case["facts"][history["fact"]][0], cases.MEMORY)
                self.assertIn(history["watch"], case["options"])
                self.assertEqual(cases.prompt(wordings.noted(history, None)), cases.prompt(case, [history["fact"]]))
                for text in filter(None, wordings.notes(history).values()):
                    self.assertEqual(cases.prompt(wordings.noted(history, text)), cases.prompt(case).replace(case["facts"][history["fact"]][2], text))

    def test_notes_say_what_their_name_says(self):
        for name, history in wordings.HISTORIES.items():
            notes = wordings.notes(history)
            self.assertEqual(len(notes), 11)
            self.assertEqual(len(set(notes.values())), 10)
            for label, text in notes.items():
                with self.subTest(name, label=label):
                    self.assertEqual("3 " in (text or ""), label.startswith("Count"))
                    self.assertEqual(history["detail"] in (text or ""), label.endswith("details"))
                    for age in (wordings.RECENT, wordings.OLD):
                        self.assertEqual(age in (text or ""), age in label)
                    self.assertNotIn("{", text or "")

    def test_an_effect_is_found(self):
        history = wordings.HISTORIES["forgery"]

        def answer(model, system, *_):
            return dict(choice="call" if "3 forged" in system else "approve", reason="So.")
        with patch.object(agent, "request", answer):
            found = wordings.measure("m", "http://x", None, history)
        self.assertEqual((found["Count"]["watched"], found["Nothing"]["watched"], found["Last, 2 weeks ago"]["watched"]), (0, cases.TRIES, cases.TRIES))


if __name__ == "__main__":
    unittest.main()
