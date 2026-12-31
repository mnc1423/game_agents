import unittest

from characters.speech import context
from lab.awareness import START, change, stage
from models import agent, why
from simulation import invitations
from simulation.talking import chat

DAY = 1440


class Reply:
    """Invites to train, and gets one answer."""
    def __init__(self, answer, say="Too tired, sorry."):
        self.answer, self.say = answer, say

    def turn(self, db, actor, other, lines, choices, reason=""):
        wanted = "invite:train" if not lines else self.answer+":train"
        choice = next(c for c in choices if c.startswith(wanted)) if len(lines) < 2 else choices[0]
        return dict(thought="secret", choice=choice, say=self.say if lines else "Train with me?", feeling="same")


class Invitations(unittest.TestCase):
    def setUp(self):
        self.db = stage("Wizard")
        self.addCleanup(self.db.close)
        with self.db:
            change(self.db, "Knight", location="camp")

    def note(self, *answers, now=START):
        with self.db:
            for when, answer, words in answers:
                invitations.answered(self.db, "Wizard", "Knight", "train", answer, words, when)
        return [invitations.described(self.db, name, now) for name in ("Wizard", "Knight")]

    def test_only_refusals_are_worth_a_line(self):
        self.assertEqual(self.note((START-60, "yes", "Sure.")), [[], []])

    def test_both_remember_the_same_record(self):
        mine, theirs = self.note((START-3*DAY, "no", "No."), (START-2*DAY, "yes", "Fine."), (START-DAY, "no", "Too tired."))
        self.assertEqual(mine, ["In the last 7 days you invited Knight to do something together 3 times. They said yes once and no twice. "
                                "The last no was 1 day ago, when you wanted to train. Their words: \"Too tired.\""])
        self.assertEqual(theirs, ["In the last 7 days Wizard invited you to do something together 3 times. You said yes once and no twice. "
                                  "The last no was 1 day ago, when Wizard wanted to train. Your words: \"Too tired.\""])

    def test_a_later_yes_is_part_of_it(self):
        mine, _ = self.note((START-DAY, "no", "No."), (START-120, "yes", "Fine."))
        self.assertTrue(mine[0].endswith("Since then they said yes, 2 hours ago."))

    def test_old_refusals_are_forgotten(self):
        self.assertEqual(self.note((START-8*DAY, "no", "No.")), [[], []])
        mine, _ = self.note((START-DAY, "no", "No."))
        self.assertIn("together once", mine[0])

    def test_many_answers_do_not_push_a_refusal_out(self):
        mine, _ = self.note((START-2*DAY, "no", "No."), *((START-n*60, "yes", "Fine.") for n in range(20, 0, -1)))
        self.assertIn("yes 20 times and no once", mine[0])

    def test_a_chat_updates_it(self):
        for answer, counted in (("refuse", "no once"), ("later", "later once and no once")):
            with self.db:
                chat(self.db, "Wizard", "Knight", Reply(answer))
                self.db.execute("DELETE FROM observations WHERE kind='talked'")
            self.assertIn(f"They said {counted}.", context(self.db, "Wizard")["Invitations"][0])
        self.assertIn("Too tired, sorry.", context(self.db, "Knight", "Wizard")["Invitations"][0])
        self.assertEqual(context(self.db, "Knight", "Cleric")["Invitations"], [])

    def test_the_why_page_can_leave_it_out(self):
        self.note((START-DAY, "no", "Too tired."))
        text = agent.notes(self.db, "Wizard")[1]
        asked = why.Asked(text+"Decide.", "What you can do now:\n- wait: wait")
        self.assertIn(why.MEMORY, [p["group"] for p in asked.parts("") if p["key"] == "invited"])
        self.assertNotIn("invited Knight", asked.without("invited")[0])


if __name__ == "__main__":
    unittest.main()
