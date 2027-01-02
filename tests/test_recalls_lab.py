from collections import Counter
from contextlib import closing
import unittest
from unittest.mock import patch

from lab import recalls
from models import agent
from simulation.consequences import current


class RecallsLab(unittest.TestCase):
    def asked(self, change, n=0):
        seen = {}

        def model(_, system, user, schema, *rest):
            seen.update(system=system, user=user)
            return dict(choice=schema["properties"]["choice"]["enum"][0], thought="Why", say="Words", reason="Why")
        with patch.object(agent, "request", model):
            row = recalls.once("model", "", None, (recalls.GAME, change, n))
        return seen, row

    def test_the_game_notes_hold_only_what_was_changed(self):
        words = {recalls.SAW: "says they saw the return", recalls.WRONG: "was not at camp", recalls.TIRED: "tired"}
        plain, _ = self.asked(recalls.HEARD)
        self.assertIn("A passer-by says they only heard about the return", plain["system"])
        self.assertIn("9 hours ago", plain["system"])
        for change, text in words.items():
            with self.subTest(change):
                self.assertNotIn(text, plain["system"])
                self.assertIn(text, self.asked(change)[0]["system"])
        known, row = self.asked(recalls.KNOWN)
        self.assertNotIn("passer-by", known["system"])
        self.assertIn(row["teller"]+" says they only heard", known["system"])
        self.assertNotIn(f"You do not know where {row['teller']} is", known["system"])

    def test_every_choice_is_open_and_has_a_meaning(self):
        for change in recalls.CHANGES:
            for n in range(12):
                seen, _ = self.asked(change, n)
                for choice in recalls.MEANS[recalls.GAME]:
                    self.assertIn(f"- {choice}:", seen["user"])
        self.assertEqual(set(recalls.RECALL["options"]), set(recalls.MEANS[recalls.WORK]))

    def test_the_listener_is_out_searching_and_the_friend_is_not_there(self):
        for n in range(3):
            db, lost, teller = recalls.in_game(recalls.KNOWN, "Ranger", n)
            with closing(db):
                self.assertEqual("search", current(db, "Ranger").kind)
                self.assertIn(lost, recalls.absence.absent(db, "Ranger", recalls.START))
                self.assertNotEqual(lost, teller)

    def test_work_changes_one_thing_at_a_time(self):
        plain = recalls.at_work(recalls.HEARD)["facts"]
        self.assertEqual(plain, recalls.at_work(recalls.AGAIN)["facts"])
        for change in recalls.CHANGES[2:]:
            facts = recalls.at_work(change)["facts"]
            self.assertEqual(1, len(set(facts)-set(plain)))

    def test_clearer_options_change_only_their_words(self):
        first, second = (recalls.at_work(recalls.WRONG, where) for where in (recalls.WORK, recalls.PLAIN))
        self.assertEqual(first["facts"], second["facts"])
        self.assertEqual(set(first["options"]), set(second["options"]))
        self.assertIn("Elm Street", second["options"]["on"])

    def test_a_change_has_to_differ_from_both_plain_looks(self):
        rows = {c: {recalls.BELIEVES: 10, recalls.CHECKS: 38} for c in recalls.CHANGES}
        rows[recalls.AGAIN] = {recalls.BELIEVES: 20, recalls.CHECKS: 28}
        rows[recalls.SAW] = {recalls.BELIEVES: 25, recalls.CHECKS: 23}
        rows[recalls.TIRED] = {recalls.BELIEVES: 40, recalls.CHECKS: 8}
        found = recalls.judge({recalls.GAME: rows})[recalls.GAME]
        self.assertEqual({}, found[recalls.SAW])
        self.assertEqual({recalls.BELIEVES: 30, recalls.CHECKS: -30}, found[recalls.TIRED])

    def test_as_many_tries_for_each(self):
        self.assertEqual({recalls.TRIES}, set(Counter(j[:2] for j in recalls.jobs()).values()))


if __name__ == "__main__":
    unittest.main()
