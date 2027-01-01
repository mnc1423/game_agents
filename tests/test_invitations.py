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

    def test_both_remember_only_the_latest_answer(self):
        mine, theirs = self.note((START-3*DAY, "no", "No."), (START-2*DAY, "yes", "Fine."), (START-DAY, "no", "Too tired."))
        self.assertEqual(mine, ["You last asked Knight to train 1 day ago. They said no. Their words: \"Too tired.\""])
        self.assertEqual(theirs, ["Wizard last asked you to train 1 day ago. You said no. Your words: \"Too tired.\""])

    def test_a_later_answer_replaces_a_refusal(self):
        for answer in ("yes", "later"):
            self.assertEqual(self.note((START-DAY, "no", "No."), (START-120, answer, "Fine.")), [[], []])

    def test_old_refusals_are_forgotten(self):
        self.assertEqual(self.note((START-8*DAY, "no", "No.")), [[], []])

    def test_without_words_none_are_quoted(self):
        self.assertEqual(self.note((START-DAY, "no", ""))[0], ["You last asked Knight to train 1 day ago. They said no."])

    def test_a_chat_updates_it(self):
        for answer, noted in (("refuse", True), ("later", False)):
            with self.db:
                chat(self.db, "Wizard", "Knight", Reply(answer))
                self.db.execute("DELETE FROM observations WHERE kind='talked'")
            for name, other in (("Wizard", "Knight"), ("Knight", "Wizard")):
                notes = context(self.db, name, other)["Invitations"]
                self.assertEqual(len(notes), noted)
                self.assertTrue(all("Too tired, sorry." in note for note in notes))
        self.assertEqual(context(self.db, "Knight", "Cleric")["Invitations"], [])

    def test_the_why_page_can_leave_it_out(self):
        self.note((START-DAY, "no", "Too tired."))
        text = agent.notes(self.db, "Wizard")[1]
        asked = why.Asked(text+"Decide.", "What you can do now:\n- wait: wait")
        self.assertIn(why.MEMORY, [p["group"] for p in asked.parts("") if p["key"] == "invited"])
        self.assertNotIn("last asked Knight", asked.without("invited")[0])


if __name__ == "__main__":
    unittest.main()
