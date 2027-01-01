from contextlib import closing
import unittest
from unittest.mock import patch

from lab import party
from models import agent
from simulation import quests


class PartyLab(unittest.TestCase):
    def test_everyone_asked_could_really_go(self):
        for case in party.CASES[party.LEAVING]:
            for seed in range(3):
                db, leader, third = party.scene(party.LEAVING, case, "Ranger", "mine", seed)
                with self.subTest(case, seed=seed), closing(db):
                    self.assertIsNone(quests.unable(db, "Ranger"))
                    self.assertEqual({leader, third, "Ranger"}, set(quests.party(db)["members"]))
                    self.assertEqual(party.MORNING, quests.party(db)["leaves"])

    def test_the_notes_hold_what_was_changed(self):
        words = {party.FIT: "rested and well", "No coins": "You have 0 coins", "Tired": "tired", "Hurt": "in pain", "Hungry": "hungry", "A little sick": "sick", party.UNWELCOME: "You decided to keep away from"}
        for question, cases in party.CASES.items():
            for case in cases:
                with self.subTest(question, case=case), closing(party.scene(question, case, "Ranger", "ruins", 0)[0]) as db:
                    notes = str(agent.notes(db, "Ranger")[0])
                    self.assertIn(words[case].lower(), notes.lower())

    def test_every_answer_has_a_group(self):
        def model(_, system, user, schema, *rest):
            offered.update(schema["properties"]["choice"]["enum"])
            return dict(choice=pick(schema["properties"]["choice"]["enum"]), thought="Why", say="Words", feeling="same")
        offered, seen = set(), set()
        for start in ("accept", "more", "without", "refuse", "party:quest", "talk@", "go", "stay"):
            def pick(choices):
                return next((c for c in choices if c.startswith(start)), choices[0])
            for question in party.CASES:
                with patch.object(agent, "request", model):
                    seen.add(party.once("model", "", None, (question, party.UNWELCOME if question != party.FORMING else party.FIT, "Ranger", "road", 1))["did"])
        self.assertTrue({"asks someone to come", "talks", "yes", "only for more coins", "only without them", "no", "goes", "stays behind"} <= seen, seen)

    def test_every_case_has_as_many_tries(self):
        jobs = party.jobs()
        self.assertEqual({48}, {sum(j[:2] == key for j in jobs) for key in {j[:2] for j in jobs}})


if __name__ == "__main__":
    unittest.main()
