import sqlite3
import unittest
from itertools import groupby

from lab.awareness import NAMES, START, change, stage
from models import agent
from simulation import activities as sim, social
from simulation.events import Observation
from simulation.knowledge import PROMISE_LASTS, SEARCH_AGAIN, promises
from simulation.perception import perspective, save
from simulation.talking import CHATS_PER_DAY, PROMISE_AGAIN, chat
from tests.test_helping import Plan

STUDY = "study@library"
KEEP = "keep:study@Cleric@library"
LOOK = "look:study@Cleric"
DROP = "drop:study@Cleric"


class Promises(unittest.TestCase):
    def setUp(self):
        self.db = db = stage("Wizard")
        self.addCleanup(db.close)
        with db:
            change(db, "Cleric", location="camp")
            chat(db, "Wizard", "Cleric", Plan("invite:"+STUDY, "later:"+STUDY, "end"))

    def options(self):
        return agent.options(self.db, "Wizard")

    def act(self, key, *lines):
        mind = Plan(*lines, act=key)
        self.assertIn(key, self.options())
        with self.db:
            sim.choose_next(self.db, "Wizard", mind)
        return mind

    def test_keep(self):
        db = self.db
        self.assertNotIn(KEEP, self.options())
        sim.advance(db, START+PROMISE_AGAIN)
        mind = self.act(KEEP, "invite:"+STUDY, "accept:"+STUDY)
        self.assertEqual(mind.offered[0], ["invite:"+STUDY])
        for name in ("Wizard", "Cleric"):
            self.assertEqual(sim.current(db, name).kind, "study")
        sim.advance(db, START+PROMISE_AGAIN+120)
        for name in ("Wizard", "Cleric"):
            self.assertFalse(promises(db, name, sim.Clock(db).minute))

    def test_scores_keep(self):
        db = self.db
        sim.advance(db, START+PROMISE_AGAIN)
        with db:
            db.execute("UPDATE relations SET bond=json_set(bond,'$.trust',95,'$.friendship',95)")
            db.execute("UPDATE meta SET value='1' WHERE key='autonomous'")
            sim.choose_next(db, "Wizard")
        self.assertEqual(sim.current(db, "Wizard").target, "Cleric")
        self.assertIn("as promised", db.execute("SELECT note FROM journal WHERE note LIKE '%chose%'").fetchone()[0])

    def test_limits(self):
        db = self.db
        sim.advance(db, START+PROMISE_AGAIN)
        with db:
            change(db, "Cleric", fatigue=90)
            self.assertIn(KEEP, self.options())
            sim.start(db, "sleep", "Cleric", "camp")
            self.assertNotIn(KEEP, self.options())
        sim.advance(db, START+PROMISE_AGAIN+480)
        with db:
            for i in range(CHATS_PER_DAY):
                save(db, "Cleric", Observation(str(i), START+200, "self", "talked", "Cleric", "Ranger", "camp", ""))
            self.assertNotIn(KEEP, self.options())

    def test_drop(self):
        self.act(DROP)
        self.assertFalse(promises(self.db, "Wizard", START))
        self.assertTrue(promises(self.db, "Cleric", START))
        self.assertNotIn(DROP, self.options())

    def test_later_then_refuse(self):
        db = self.db
        sim.advance(db, START+PROMISE_AGAIN)
        self.act(KEEP, "invite:"+STUDY, "later:"+STUDY)
        sim.advance(db, START+2*PROMISE_AGAIN)
        mind = self.act(KEEP, "invite:"+STUDY, "refuse:"+STUDY)
        self.assertEqual(mind.offered[1], ["accept:"+STUDY, "refuse:"+STUDY, "leave:"+STUDY])
        for name in ("Wizard", "Cleric"):
            self.assertFalse(promises(db, name, sim.Clock(db).minute))

    def test_no_repeated_wait(self):
        self.act("wait")
        sim.advance(self.db, START+30)
        self.assertNotIn("wait", self.options())
        self.assertIn(KEEP, self.options())

    def test_stale_sighting(self):
        with self.db:
            change(self.db, "Cleric", location="library")
        self.sighting("library")
        sim.advance(self.db, START+241)
        self.assertNotIn(LOOK, self.options())
        self.assertNotIn(KEEP, self.options())
        self.assertIn(DROP, self.options())

    def test_scores_drop(self):
        db = self.db
        with db:
            change(db, "Wizard", duty=0, loyalty=0)
            db.execute("UPDATE relations SET bond=json_set(bond,'$.resentment',100) WHERE source='Wizard'")
            db.execute("UPDATE meta SET value='1' WHERE key='autonomous'")
            sim.choose_next(db, "Wizard")
        self.assertFalse(promises(db, "Wizard", START))
        self.assertTrue(promises(db, "Cleric", START))

    def test_expiry(self):
        sim.advance(self.db, START+PROMISE_LASTS+1)
        self.assertNotIn(DROP, self.options())
        self.assertNotIn(KEEP, self.options())

    def sighting(self, place):
        with self.db:
            minute = sim.Clock(self.db).minute
            save(self.db, "Wizard", Observation(str(minute), minute, "seen", "whereabouts",
                                               "Cleric", None, place, "last seen"))

    def test_search_and_restart(self):
        db = self.db
        with db:
            change(db, "Cleric", location="road")
            change(db, "Knight", location="library")
        self.assertNotIn(LOOK, self.options())
        self.sighting("library")
        before = self.options()
        with db:
            change(db, "Cleric", location="inn")
        self.assertEqual(before, self.options())
        self.assertIn(LOOK, [s.kind for s in social.scores(db, perspective(db, "Wizard"))])
        self.act(LOOK)
        self.assertEqual(perspective(db, "Wizard").location, "library")
        self.assertNotIn("Cleric", [m.subject for m in perspective(db, "Wizard").memories])
        self.assertIn("Wizard", [m.subject for m in perspective(db, "Knight").memories])
        sim.advance(db, START+SEARCH_AGAIN-1)
        self.sighting("inn")
        self.assertNotIn(LOOK, self.options())
        copy = sqlite3.connect(":memory:")
        self.addCleanup(copy.close)
        db.backup(copy)
        for connection in (db, copy):
            sim.advance(connection, START+SEARCH_AGAIN)
            with connection:
                sim.choose_next(connection, "Wizard", Plan(act=LOOK))
            self.assertEqual(perspective(connection, "Wizard").location, "inn")
        for table in ("characters", "observations", "events", "meta", "journal"):
            fields = "actor,target,note" if table == "journal" else "*"
            query = f"SELECT {fields} FROM {table} ORDER BY rowid"
            self.assertEqual(list(db.execute(query)), list(copy.execute(query)))

    def test_five_days(self):
        db = self.db
        with db:
            for name in NAMES:
                change(db, name, location="camp")
            sim.set_auto(db, True)
        sim.advance(db, START+5*1440)
        for name in NAMES:
            kinds = [k for k, in db.execute("SELECT kind FROM events WHERE actor=? AND kind!='react' ORDER BY seq", (name,))]
            self.assertTrue(kinds)
            for kind, run in groupby(kinds):
                if kind == "idle":
                    self.assertLessEqual(len(list(run)), 5, name)
