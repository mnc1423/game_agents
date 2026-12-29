import unittest

from models import agent
from lab.awareness import START, change, stage
from simulation import activities as sim
from simulation.events import Event
from simulation.knowledge import news, promises
from simulation.memory import memory_text, recall
from simulation.perception import record
from simulation.talking import chat, partners

TRAIN = "train@training ground"


class Fixed:
    """Plays fixed choices. "tell" stands for the first piece of news on offer."""
    def __init__(self, *choices):
        self.choices, self.offered, self.words = choices, [], "Words"

    def turn(self, db, actor, other, lines, offered, reason=""):
        self.offered.append(offered)
        choice = self.choices[len(lines)]
        if choice is None:
            return None
        if choice == "tell":
            choice = next(c for c in offered if c.startswith("tell:"))
        assert choice in offered, (choice, offered)
        return dict(thought="private", choice=choice, say=self.words, feeling="same")


class Knowledge(unittest.TestCase):
    def setUp(self):
        self.db = stage("Wizard")
        self.addCleanup(self.db.close)
        with self.db:
            record(self.db, Event("past", START-2880, "betrayed", "Wizard", "camp", "Knight"))
            for name in ("Cleric", "Ranger"):
                change(self.db, name, location="camp")

    def chat(self, a, b, *choices):
        mind = Fixed(*choices)
        with self.db:
            result = chat(self.db, a, b, mind)
        return result, mind

    def later(self, minutes):
        with self.db:
            self.db.execute("UPDATE meta SET value=? WHERE key='minute'", (str(START+minutes),))

    def about_betrayal(self, name, minute=START):
        return [memory_text(name, e) for e in recall(self.db, name, minute, 9) if e.kind == "betrayed"]

    def test_news_travels_only_by_telling(self):
        self.assertFalse(self.about_betrayal("Cleric"))
        self.assertFalse(news(self.db, "Cleric", "Ranger", START))
        self.chat("Wizard", "Cleric", "tell", "talk", "end")
        self.assertEqual(self.about_betrayal("Cleric"), ["Wizard told you that Knight betrayed Wizard 2 days ago."])
        self.assertFalse(self.about_betrayal("Ranger"))
        self.assertFalse(news(self.db, "Wizard", "Cleric", START))
        self.assertFalse(news(self.db, "Cleric", "Wizard", START))
        self.assertTrue(news(self.db, "Wizard", "Ranger", START))
        self.chat("Cleric", "Ranger", "tell", "talk", "end")
        self.assertEqual(self.about_betrayal("Ranger"), ["Cleric told you that Knight betrayed Wizard 2 days ago."])

    def test_news_not_offered_to_those_involved(self):
        with self.db:
            change(self.db, "Knight", location="camp")
        self.assertFalse(news(self.db, "Wizard", "Knight", START))

    def test_failed_chat_tells_nothing(self):
        self.assertIsNone(self.chat("Wizard", "Cleric", "tell", None)[0])
        self.assertFalse(self.about_betrayal("Cleric"))
        self.assertTrue(news(self.db, "Wizard", "Cleric", START))

    def test_words_alone_carry_news(self):
        for words, heard in (("Knight betrayed me.", True), ("I was betrayed.", False), ("Where is Knight?", False)):
            self.setUp()
            mind = Fixed("talk", "talk", "end")
            mind.words = words
            with self.db:
                chat(self.db, "Wizard", "Cleric", mind)
            self.assertEqual(bool(self.about_betrayal("Cleric")), heard, words)

    def test_promise(self):
        result, mind = self.chat("Wizard", "Ranger", "invite:"+TRAIN, "later:"+TRAIN, "end")
        self.assertIsNone(result["plan"])
        for me, other in (("Wizard", "Ranger"), ("Ranger", "Wizard")):
            self.assertEqual(promises(self.db, me, START+180),
                             [f"You and {other} said 3 hours ago that you would train together later. You have not done it yet."])
        self.assertFalse(promises(self.db, "Cleric", START))
        self.assertFalse(promises(self.db, "Wizard", START+2881))
        self.assertIn("You said you would train together later.", memory_text("Wizard", recall(self.db, "Wizard", START, 9)[1]))
        self.later(29)
        self.assertNotIn("Ranger", partners(self.db, "Wizard"))
        self.later(30)
        self.assertIn("Ranger", partners(self.db, "Wizard"))
        self.later(200)
        with self.db:
            sim.talk(self.db, "Ranger", "Wizard", Fixed("invite:"+TRAIN, "accept:"+TRAIN), "")
        self.assertTrue(promises(self.db, "Wizard", START+200))
        sim.advance(self.db, START+320)
        self.assertFalse(promises(self.db, "Wizard", START+320))
        self.assertFalse(promises(self.db, "Ranger", START+320))

    def test_side_by_side_keeps_a_promise(self):
        for delay, kept in ((40, True), (80, False)):
            self.setUp()
            self.chat("Wizard", "Ranger", "invite:"+TRAIN, "later:"+TRAIN, "end")
            with self.db:
                sim.start(self.db, "train", "Wizard", "training ground")
            self.later(delay)
            with self.db:
                sim.start(self.db, "train", "Ranger", "training ground")
            sim.advance(self.db, START+120)
            for name in ("Wizard", "Ranger"):
                self.assertEqual(not promises(self.db, name, START+120), kept)

    def test_partner_comes_to_mind_first(self):
        with self.db:
            for i, kind in enumerate(("rescued", "failure", "success")):
                record(self.db, Event(f"r{i}", START-60, kind, "Wizard", "camp", "Knight"))
            record(self.db, Event("c", START-60, "help", "Wizard", "camp", "Cleric"))
            change(self.db, "Cleric", location="road")
        alone = agent.context(self.db, "Wizard")["Memories"]
        talking = agent.context(self.db, "Wizard", "Cleric")["Memories"]
        rank = lambda memories: next(i for i, text in enumerate(memories) if "Cleric" in text)
        self.assertLess(rank(talking), rank(alone))


if __name__ == "__main__":
    unittest.main()
