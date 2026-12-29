import sqlite3
import unittest

import agent
from awareness import stage, change, talk_saves, START
from simulation import activities as sim
from simulation.talking import chat, partners, MAX_LINES
from simulation.memory import memory_text, recall, warmth
from simulation.perception import perspective


class Script:
    def __init__(self, stop=3, fail=0):
        self.stop, self.fail = stop, fail

    def __call__(self, db, actor):
        options = agent.options(db, actor)
        key = next((k for k in options if k.startswith("talk@")), "stay" if "stay" in options else "wait")
        _, kind, place = options[key]
        return dict(choice=key, kind=kind, place=place, thought="My pick", say="Waiting")

    def turn(self, db, actor, other, lines, choices, reason=""):
        self.reasons = getattr(self, "reasons", []) + [(actor, reason)]
        i = len(lines)+1
        if i == self.fail:
            return None
        assert all("secret" not in words for _, words in lines)
        choice = choices[-1] if i == self.stop else choices[0]
        return dict(thought="secret "+actor, choice=choice, say="Hello"*i,
                    feeling="same" if i == 1 else "closer" if actor == "Wizard" else "further")


class Talking(unittest.TestCase):
    def setUp(self):
        self.db = stage("Wizard", loneliness=8)
        self.addCleanup(self.db.close)
        with self.db:
            change(self.db, "Knight", location="camp", loneliness=30)
            change(self.db, "Cleric", location="camp")

    def run_chat(self, **args):
        with self.db:
            return chat(self.db, "Wizard", "Knight", Script(**args))

    def minute(self, elapsed):
        with self.db:
            self.db.execute("UPDATE meta SET value=? WHERE key='minute'", (str(START+elapsed),))

    def test_chat(self):
        db = self.db
        result = self.run_chat()
        self.assertEqual(result["effects"], {"Wizard": 2, "Knight": -2})
        self.assertEqual(result["lines"][-1]["choice"], "end")
        notes = list(db.execute("SELECT actor,target,note FROM journal ORDER BY id"))
        self.assertEqual(notes[0], ("Wizard", "Knight", 'Day 4 09:00 · Wizard to Knight · "Hello"'))
        self.assertEqual([perspective(db, n).attributes["loneliness"] for n in ("Wizard", "Knight")], [0, 20])
        for n, words in (("Wizard", "HelloHello"), ("Knight", "HelloHelloHello"), ("Cleric", "")):
            e, = recall(db, n, START)
            self.assertEqual(e.fact.split('"')[1] if words else e.fact, words or "Wizard talked with Knight")
            self.assertNotIn("secret", str(agent.context(db, n)))
            self.assertEqual(" said: " in memory_text(n, e), bool(words))
        self.assertFalse(recall(db, "Ranger", START))
        self.assertEqual(sim.overview(db)["characters"][0]["line"], "HelloHelloHello")
        self.minute(10)
        self.assertNotEqual(sim.overview(db)["characters"][0]["line"], "HelloHelloHello")
        self.minute(119)
        self.assertEqual(partners(db, "Wizard"), ["Cleric"])
        with self.assertRaises(ValueError):
            self.run_chat()
        self.minute(120)
        self.assertEqual(partners(db, "Wizard"), ["Knight", "Cleric"])

    def test_reason_stays_private(self):
        mind = Script(stop=4)
        with self.db:
            chat(self.db, "Wizard", "Knight", mind, "I miss him")
        self.assertEqual(mind.reasons, [("Wizard", "I miss him"), ("Knight", "")] * 2)

    def test_decline(self):
        result = self.run_chat(stop=2)
        self.assertTrue(result["declined"])
        self.assertEqual(result["effects"], {})
        self.assertEqual(warmth(self.db, "Wizard", START)["Knight"], -1)
        self.assertFalse(warmth(self.db, "Knight", START))
        seen, = recall(self.db, "Cleric", START)
        self.assertEqual((seen.kind, seen.source), ("refused", "seen"))
        self.assertNotIn("Hello", seen.fact)
        self.assertIn("Wizard", partners(self.db, "Knight"))
        self.minute(359)
        self.assertNotIn("Knight", partners(self.db, "Wizard"))
        self.minute(360)
        self.assertIn("Knight", partners(self.db, "Wizard"))

    def test_limit(self):
        for i in range(6):
            self.minute(i*120)
            result = self.run_chat(stop=99)
            self.assertEqual(len(result["lines"]), MAX_LINES)
            self.assertEqual(result["lines"][-1]["choice"], "end")
        self.minute(1439)
        self.assertFalse(partners(self.db, "Wizard"))
        self.minute(1440)
        self.assertIn("Knight", partners(self.db, "Wizard"))

    def test_failure(self):
        self.assertIsNone(self.run_chat(fail=2))
        self.assertFalse(recall(self.db, "Wizard", START))
        self.assertFalse(list(self.db.execute("SELECT * FROM journal")))
        result = self.run_chat(stop=5, fail=4)
        self.assertEqual(len(result["lines"]), 3)
        self.assertFalse(result["declined"])

    def test_bounds(self):
        self.db.execute("UPDATE relations SET bond=json_set(bond,'$.friendship', CASE WHEN source='Wizard' THEN 100 ELSE 0 END)")
        self.assertEqual(self.run_chat()["effects"], {"Wizard":0, "Knight":0})

    def test_sleep(self):
        with self.db:
            change(self.db, "Knight", fatigue=80)
            sim.start(self.db, "rest", "Knight", "camp")
        self.assertNotIn("Knight", partners(self.db, "Wizard"))

    def test_review(self):
        alone, db = talk_saves("Wizard", "Knight", "Betrayer", "Nothing", "Never", False)
        alone.close()
        self.addCleanup(db.close)
        with db:
            sim.start(db, "study", "Wizard", "library")
            db.execute("UPDATE meta SET value='1' WHERE key='autonomous'")
            sim.start(db, "study", "Knight", "library")
        self.assertIn("studying", agent.options(db, "Wizard")["talk@Knight"][0])
        sim.advance(db, START+10, Script())
        self.assertEqual(db.execute("SELECT kind FROM events WHERE actor='Wizard' AND done=0").fetchone(), ("study",))
        self.assertTrue(any(e.kind == "talked" for e in recall(db, "Wizard", START+10)))

    def test_slicing(self):
        db = self.db
        copy = sqlite3.connect(":memory:")
        self.addCleanup(copy.close)
        db.backup(copy)
        for save in (db, copy):
            with save:
                sim.set_auto(save, True, Script())
                sim.set_auto(save, False)
                sim.set_auto(save, True, Script())
        sim.advance(db, START+260, Script())
        for i in range(1, 261):
            sim.advance(copy, START+i, Script())
        for table in ("characters", "relations", "events", "observations", "meta", "journal"):
            fields = "id, actor, target, note" if table == "journal" else "*"
            query = f"SELECT {fields} FROM {table} ORDER BY rowid"
            self.assertEqual(list(db.execute(query)), list(copy.execute(query)))

    def test_without_mind(self):
        with self.db:
            sim.set_auto(self.db, True)
        sim.advance(self.db, START+300)
        self.assertFalse(list(self.db.execute("SELECT * FROM observations WHERE kind='talked'")))
