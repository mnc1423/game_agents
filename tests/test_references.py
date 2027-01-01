import json
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import world
from models import agent
from simulation import activities, favors, happenings, references as ref
from simulation.consequences import finish
from simulation.memory import DAY, episodes
from simulation.perception import tell

A, B = "Wizard", "Knight"
START = 480


class References(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(dir=".")
        self.addCleanup(folder.cleanup)
        self.path = folder.name+"/save.db"
        world.init(self.path, START)
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        self.db.execute("UPDATE meta SET value='17' WHERE key='seed'")
        self.mind = agent.Mind("test", "http://test.invalid")

    def debt(self):
        favors.remember(self.db, "unpaid", A, B, START, "camp")

    def ask(self, choice):
        self.debt()
        def reply(*args):
            agent.ASKED.last = dict(system=args[1], user=args[2])
            return dict(choice=choice, thought="Private reason.", say="My answer.")
        with patch.object(agent, "request", side_effect=reply):
            happenings.trigger(self.db, "reference", self.mind)
        self.assertEqual(self.mind.calls, 1)

    def shift(self, start, length=120, helper=None):
        self.db.execute("UPDATE meta SET value=? WHERE key='minute'", (str(start),))
        event = activities.start(self.db, "work", A)
        finish(self.db, event, start+length, "worked", helping_person=helper)

    def facts(self, name, minute=START):
        return " ".join(e.fact for e in episodes(self.db, name, minute) if e.kind == "reference")

    def test_back(self):
        self.ask("back")
        self.assertIn(B, self.facts(A))
        self.assertNotIn("pay", self.facts(A))
        self.assertGreater(favors.profile(self.db, A)["gratitude"], 0)
        before = favors.profile(self.db, A)["coins"]
        self.shift(START)
        self.shift(START+120)
        self.shift(START+DAY)
        self.assertEqual(favors.profile(self.db, A)["coins"], before+32)
        self.assertFalse(ref.status(self.db, START+5*DAY))
        self.shift(START+5*DAY)
        self.assertEqual(favors.profile(self.db, A)["coins"], before+40)

    def test_trial(self):
        self.ask("trial")
        self.assertIn("pay", self.facts(A))
        self.assertTrue(ref.post(self.db, START)["trial"])
        self.shift(START)
        self.assertFalse(ref.post(self.db, START+120)["trial"])
        self.shift(START+120, 30)
        self.assertIsNotNone(ref.pair(self.db, START+150))

    def test_trial_left_early(self):
        self.ask("trial")
        self.shift(START, 30)
        self.assertFalse(ref.post(self.db, START+30))
        for name in (A, B):
            self.assertIn("lost the post", self.facts(name, START+30))

    def test_nobody_is_blamed_without_grounds(self):
        for kind in ("missed", "letdown"):
            favors.remember(self.db, kind, A, B, START, "camp")
        self.assertIsNone(ref.pair(self.db, START))

    def test_no(self):
        self.ask("no")
        self.assertFalse(ref.post(self.db, START))
        self.assertIn("pay", self.facts(A))
        self.assertIn("did not get", self.facts(A))
        kind, result = self.db.execute("SELECT kind,result FROM decisions").fetchone()
        self.assertEqual(kind, "reference")
        self.assertEqual(json.loads(result)["thought"], "Private reason.")
        notes = str(self.db.execute("SELECT note FROM journal").fetchall())
        self.assertIn("My answer.", notes)
        self.assertNotIn("Private", notes+self.facts(A)+self.facts(B))

    def test_pass(self):
        self.ask("pass")
        self.assertFalse(ref.post(self.db, START))
        self.assertIn(B, self.facts(A))
        self.assertNotIn("pay", self.facts(A))

    def test_found_out(self):
        self.ask("back")
        self.shift(START, 30)
        self.assertIn("left out", self.facts(B, START+30))
        favors.remember(self.db, "unpaid", A, B, START+DAY, "camp")
        self.assertIsNone(ref.pair(self.db, START+6*DAY))
        self.assertIsNotNone(ref.pair(self.db, START+30+ref.FORTNIGHT))

    def test_witness_and_listener(self):
        self.db.execute("UPDATE characters SET profile=json_set(profile,'$.location','inn') WHERE name=?", (B,))
        self.shift(START, 30, "Ranger")
        lapse = next(e for e in episodes(self.db, B, START+30) if e.kind == "shortshift")
        self.assertIn("to help Ranger", lapse.fact)
        self.assertFalse(any(e.kind == "shortshift" for e in episodes(self.db, "Cleric", START+30)))
        self.db.execute("UPDATE characters SET profile=json_set(profile,'$.location','inn') WHERE name='Cleric'")
        tell(self.db, B, "Cleric", lapse.id)
        self.assertIn("to help Ranger", next(episodes(self.db, "Cleric", START+30)).fact)

    def test_old_save_and_no_witness(self):
        self.db.commit()
        world.init(self.path)
        self.assertIsNone(ref.status(self.db, START))
        self.shift(START, 30)
        with self.assertRaisesRegex(ValueError, "No one"):
            happenings.trigger(self.db, "reference")
        self.debt()
        self.assertIsNone(ref.pair(self.db, START+ref.FORTNIGHT+1))

    def test_bad_reply_and_seed(self):
        self.debt()
        match = ref.pair(self.db, START)
        expected = ref.decision(self.db, *match, None)
        with patch.object(agent, "request", return_value=dict(choice="other", say="Yes", thought="Why")):
            self.assertEqual(ref.decision(self.db, *match, self.mind), expected)
        self.assertTrue(self.mind.failed)
        self.assertEqual(ref.decision(self.db, *match, None), expected)
