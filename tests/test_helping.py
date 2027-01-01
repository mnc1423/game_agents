import sqlite3
import unittest

from models import agent
from characters import speech
from lab.awareness import START, change, stage
from simulation import activities as sim
from simulation.helping import helpable
from simulation.memory import impressions, memory_text, recall, warmth
from simulation.perception import perspective
from simulation.talking import partners

TABLES = ("characters", "relations", "events", "observations", "meta", "journal")


class Plan:
    """Plays fixed chat choices, checking that each was offered."""
    def __init__(self, *choices, act=None):
        self.choices, self.act, self.offered = choices, act, []

    def __call__(self, db, actor):
        options = agent.options(db, actor)
        key = self.act if self.act in options else "stay" if "stay" in options else "wait"
        _, kind, place = options[key]
        return dict(choice=key, kind=kind, place=place, thought="My pick", say="Hm")

    def turn(self, db, actor, other, lines, offered, reason=""):
        self.offered.append(offered)
        pick = self.choices[len(lines)]
        assert pick in offered, (pick, offered)
        return dict(thought="secret "+actor, choice=pick, say=f"{actor} {len(lines)}", feeling="same")


class Helper(Plan):
    """Offers help whenever it can and always says yes."""
    def __call__(self, db, actor):
        self.act = next((k for k in agent.options(db, actor) if k.startswith(("tend@", "feed@"))), "study@library")
        return super().__call__(db, actor)

    def turn(self, db, actor, other, lines, offered, reason=""):
        pick = next((c for c in offered if c.startswith(("help:", "accept:"))), offered[-1])
        return dict(thought="why", choice=pick, say=f"Line {len(lines)}", feeling="closer")


class Helping(unittest.TestCase):
    def setUp(self):
        self.db = stage("Cleric")
        self.addCleanup(self.db.close)
        with self.db:
            change(self.db, "Knight", location="camp", health=40, pain=50)
            change(self.db, "Ranger", location="camp")

    def minute(self, elapsed):
        with self.db:
            self.db.execute("UPDATE meta SET value=? WHERE key='minute'", (str(START+elapsed),))

    def help(self, mind=None):
        with self.db:
            return sim.talk(self.db, "Cleric", "Knight", mind or Plan("help:tend", "accept:tend"), "", "tend")

    def test_only_visible_needs(self):
        db = self.db
        self.assertEqual(helpable(db, "Cleric"), {"Knight": ["tend", "bring", "fetch"]})
        self.assertIn("Knight is here with you, and looks badly hurt.", speech.context(db, "Cleric")["Situation"])
        self.assertIn("Ranger is here with you.", speech.context(db, "Cleric")["Situation"])
        self.assertIn("treat Knight's wounds", agent.options(db, "Cleric")["tend@Knight"][0])
        self.assertEqual(helpable(db, "Wizard"), {})
        self.assertNotIn("hurt", str(speech.context(db, "Wizard")))
        with db:
            change(db, "Knight", fatigue=85)
        self.assertEqual(helpable(db, "Cleric"), {"Knight": ["tend", "feed", "bring", "fetch"]})
        self.assertIn("Knight is here with you, and looks badly hurt and exhausted.", speech.context(db, "Cleric")["Situation"])
        with db:
            sim.start(db, "sleep", "Knight", "camp")
        self.assertEqual(helpable(db, "Cleric"), {})
        self.assertIn("Knight is here with you, asleep, and looks badly hurt and exhausted.", speech.context(db, "Cleric")["Situation"])
        with self.assertRaises(ValueError):
            self.help()

    def test_accept(self):
        db = self.db
        before = {(a, b): perspective(db, a).relationships[b] for a, b in (("Cleric", "Knight"), ("Knight", "Cleric"))}
        mind = Plan("help:tend", "accept:tend")
        self.assertTrue(self.help(mind))
        self.assertEqual(mind.offered, [["help:tend"], ["accept:tend", "refuse:tend", "leave:tend"]])
        rows = list(db.execute("SELECT actor,kind,target,location,minute FROM events WHERE done=0 ORDER BY seq"))
        self.assertEqual(rows, [("Cleric", "tend", "Knight", "camp", START+30), ("Knight", "tended", "Cleric", "camp", START+30)])
        self.assertNotIn("Knight", partners(db, "Ranger"))
        self.assertEqual(helpable(db, "Ranger"), {})
        self.assertEqual(perspective(db, "Knight").attributes["health"], 40)
        self.assertEqual([p["activity"]["kind"] for p in sim.overview(db)["characters"] if p["activity"]], ["tended", "tend"])
        with self.assertRaises(ValueError), db:
            sim.start(db, "rest", "Knight", "camp")
        sim.advance(db, START+30)
        a = perspective(db, "Knight").attributes
        self.assertEqual((a["health"], a["pain"], a["gratitude"]), (50, 35, 10))
        knight, cleric = (perspective(db, a).relationships[b] for a, b in (("Knight", "Cleric"), ("Cleric", "Knight")))
        self.assertGreater(knight["trust"], before["Knight", "Cleric"]["trust"])
        self.assertGreater(cleric["friendship"], before["Cleric", "Knight"]["friendship"])
        self.assertEqual(cleric["trust"], before["Cleric", "Knight"]["trust"])
        texts = {n: " ".join(memory_text(n, e) for e in recall(db, n, START+30)) for n in ("Knight", "Cleric", "Ranger")}
        self.assertIn("Cleric looked after you just now.", texts["Knight"])
        self.assertIn("You accepted Cleric's help.", texts["Knight"])
        self.assertIn("You looked after Knight just now.", texts["Cleric"])
        self.assertIn("Knight accepted your help.", texts["Cleric"])
        self.assertIn("You saw that Cleric looked after Knight just now.", texts["Ranger"])
        self.assertNotIn("secret", str(texts))
        self.assertNotIn("spent time", str(texts))
        self.assertEqual(warmth(db, "Knight", START+30)["Cleric"], 2)
        self.assertIn("treated Knight's wounds for 30 minutes", speech.context(db, "Cleric")["Today"][0])
        self.assertIn("had wounds treated by Cleric for 30 minutes", speech.context(db, "Knight")["Today"][0])
        with db:
            change(db, "Knight", gratitude=40)
        self.assertIn("grateful since Cleric looked after you just now", speech.context(db, "Knight")["Feelings"])

    def test_not_again_too_soon(self):
        self.help()
        sim.advance(self.db, START+30)
        # The need still shows, but nobody can stack the same help.
        self.assertEqual((helpable(self.db, "Cleric"), helpable(self.db, "Ranger")), ({}, {}))
        with self.db:
            change(self.db, "Knight", fatigue=70)
        self.assertEqual(helpable(self.db, "Ranger"), {"Knight": ["feed"]})
        self.minute(269)
        self.assertEqual(helpable(self.db, "Ranger"), {"Knight": ["feed"]})
        self.minute(270)
        self.assertEqual(helpable(self.db, "Ranger"), {"Knight": ["tend", "feed"]})

    def test_refuse(self):
        db = self.db
        mind = Plan("help:tend", "refuse:tend", "talk", "end")
        self.assertFalse(self.help(mind))
        self.assertFalse([c for offered in mind.offered[2:] for c in offered if c.startswith("help:")])
        self.assertFalse(list(db.execute("SELECT * FROM events WHERE done=0")))
        texts = {n: " ".join(memory_text(n, e) for e in recall(db, n, START)) for n in ("Knight", "Cleric", "Ranger")}
        self.assertIn("Knight did not want help from you just now.", texts["Cleric"])
        self.assertIn("Knight turned down your help.", texts["Cleric"])
        self.assertIn("You did not want help from Cleric just now.", texts["Knight"])
        self.assertIn("You saw that Knight did not want help from Cleric just now.", texts["Ranger"])
        self.assertFalse(helpable(db, "Cleric"))
        self.assertTrue(helpable(db, "Ranger"))
        self.minute(360)
        self.assertTrue(helpable(db, "Cleric"))

    def test_change_of_mind(self):
        for extra in ([], ["talk", "talk"]):
            db = stage("Cleric")
            self.addCleanup(db.close)
            with db:
                change(db, "Knight", location="camp", health=40)
                mind = Plan("help:tend", "refuse:tend", "talk", *extra, "accept:tend")
                self.assertTrue(sim.talk(db, "Cleric", "Knight", mind, "", "tend"))
            self.assertNotIn("accept:tend", mind.offered[2])
            self.assertFalse(list(db.execute("SELECT * FROM observations WHERE kind='unaided'")))
            self.assertEqual(db.execute("SELECT kind FROM events WHERE actor='Cleric' AND done=0").fetchone(), ("tend",))

    def test_says_why_not(self):
        db = self.db
        self.assertNotIn("help Knight", agent.limits(db, "Cleric"))
        self.help(Plan("help:tend", "refuse:tend", "end"))
        self.assertIn("help Knight, who looks badly hurt: they turned you down a while ago", agent.limits(db, "Cleric"))
        self.assertNotIn("help Knight", agent.limits(db, "Ranger") + agent.limits(db, "Wizard"))
        self.assertNotIn("help Knight", agent.limits(db, "Cleric", chatting=True))
        with db:
            change(db, "Knight", sleepiness=75)
            sim.start(db, "sleep", "Knight", "camp")
        self.assertIn("help Knight, who looks badly hurt: they are asleep", agent.limits(db, "Ranger"))

    def test_offer_during_a_chat(self):
        db, train = self.db, "train@training ground"
        with db:
            sim.start(db, "study", "Ranger", "library")
            change(db, "Ranger", location="camp", fatigue=60)
            db.execute("UPDATE meta SET value=? WHERE key='minute'", (str(START+60),))
            mind = Plan("invite:"+train, "refuse:"+train, "help:feed", "accept:feed")
            self.assertTrue(sim.talk(db, "Cleric", "Ranger", mind, ""))
        rows = list(db.execute("SELECT actor,kind FROM events WHERE done=0 ORDER BY seq"))
        self.assertEqual(rows, [("Cleric", "feed"), ("Ranger", "fed")])

    def test_the_one_approached_can_offer(self):
        with self.db:
            sim.talk(self.db, "Knight", "Cleric", Plan("talk", "help:tend", "accept:tend"), "")
        rows = list(self.db.execute("SELECT actor,kind FROM events WHERE done=0 ORDER BY seq"))
        self.assertEqual(rows, [("Knight", "tended"), ("Cleric", "tend")])
        sim.advance(self.db, START+30)
        self.assertEqual(perspective(self.db, "Knight").attributes["health"], 50)
        self.assertIn("You looked after Knight just now.", [memory_text("Cleric", e) for e in recall(self.db, "Cleric", START+30)])

    def test_chosen_by_the_mind(self):
        with self.db:
            sim.choose_next(self.db, "Cleric", Plan("help:tend", "accept:tend", act="tend@Knight"))
        self.assertEqual(self.db.execute("SELECT kind FROM events WHERE actor='Cleric' AND done=0").fetchone(), ("tend",))
        notes = " ".join(n for n, in self.db.execute("SELECT note FROM journal"))
        self.assertIn("Cleric chose to offer Knight help · My pick", notes)
        self.assertIn("Knight accepted Cleric's help", notes)

    def test_no_answer(self):
        class Silent(Plan):
            def turn(self, *args, **named):
                return None
        self.assertFalse(self.help(Silent()))
        self.assertFalse(list(self.db.execute("SELECT * FROM observations WHERE kind IN ('aided','unaided','talked')")))

    def test_habit(self):
        for i in range(3):
            self.minute(i*300)
            self.help()
            sim.advance(self.db, START+i*300+30)
        self.assertEqual(impressions(self.db, "Knight", START+700)["Cleric"], "Cleric often looks after you.")
        self.assertEqual(impressions(self.db, "Cleric", START+700)["Knight"], "You often look after Knight.")

    def test_wording(self):
        text = {c: agent.meaning(c, "Knight", False, {}) for c in ("help:tend", "accept:feed", "refuse:tend")}
        self.assertTrue(text["help:tend"].startswith("offer to treat Knight's wounds for half an hour"))
        self.assertIn("let Knight cook you a warm meal", text["accept:feed"])
        self.assertEqual(text["refuse:tend"], "say no to Knight's help and keep talking")

    def test_slicing_and_crashes(self):
        class Crash(Exception):
            pass
        copies = []
        for i in range(3):
            db = self.db if i == 0 else sqlite3.connect(":memory:")
            if i:
                self.addCleanup(db.close)
                self.db.backup(db)
            copies.append(db)
        for db in copies:
            with db:
                sim.set_auto(db, True, Helper())
        sim.advance(copies[0], START+600, Helper())
        for m in range(7, 600, 7):
            sim.advance(copies[1], START+m, Helper())
        sim.advance(copies[1], START+600, Helper())
        real, count = sim.complete, [0]

        def flaky(*args):
            real(*args)
            count[0] += 1
            if count[0] % 2:
                raise Crash
        sim.complete = flaky
        try:
            while True:
                try:
                    sim.advance(copies[2], START+600, Helper())
                    break
                except Crash:
                    pass
        finally:
            sim.complete = real
        self.assertGreater(count[0], 1)
        for table in TABLES:
            fields = "id, actor, target, note" if table == "journal" else "*"
            rows = [list(db.execute(f"SELECT {fields} FROM {table} ORDER BY rowid")) for db in copies]
            self.assertEqual(rows[0], rows[1], table)
            self.assertEqual(rows[0], rows[2], table)


if __name__ == "__main__":
    unittest.main()
