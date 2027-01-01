from contextlib import closing
import unittest
from unittest.mock import patch

from lab import company
from models import agent


class Company(unittest.TestCase):
    def test_the_notes_differ_only_in_the_shared_past(self):
        words = {company.NOTHING: None, company.GOOD: "You like training with Knight", company.BAD: "You did not enjoy training with Knight",
                 company.ELSE: "You like studying with Knight"}
        for question in (company.APPROACH, company.SUGGEST, company.GO, company.JOIN):
            seen = {}
            for past, text in words.items():
                with self.subTest(question, past=past), closing(company.scene(question, past, "Ranger", "Knight", "train")) as db:
                    layers = agent.notes(db, "Ranger")[0]
                    self.assertEqual([f"{text} (4 times so far)."] if text else [], layers.pop("Company"))
                    seen[past] = str(layers) + str(agent.options(db, "Ranger"))
            self.assertEqual(1, len(set(seen.values())))

    def test_every_question_can_be_answered_with_what_is_counted(self):
        wanted = {company.APPROACH: "talk@Knight", company.SUGGEST: "invite:train@training ground", company.GO: "train@training ground", company.JOIN: "accept:train@training ground"}
        for question, choice in wanted.items():
            def model(_, system, user, schema, *rest):
                self.assertIn(choice, schema["properties"]["choice"]["enum"])
                return dict(choice=choice, thought="Knight", say="Words", feeling="same")
            with self.subTest(question), patch.object(agent, "request", model):
                self.assertTrue(company.once("model", "", None, (question, company.GOOD, "Ranger", "Knight", "train", 0))["does"])

    def test_every_cell_has_as_many_tries(self):
        jobs = company.jobs()
        self.assertEqual({48}, {sum(j[:2] == key for j in jobs) for key in {j[:2] for j in jobs}})


if __name__ == "__main__":
    unittest.main()
