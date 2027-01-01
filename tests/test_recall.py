import sqlite3
import tempfile
import unittest
from contextlib import closing
from unittest.mock import patch

import world
from actions import searching
from lab.awareness import START, change, stage
from models import agent, why
from simulation import absence, activities, happenings, recall
from simulation.consequences import current
from simulation.events import Event, Observation
from simulation.memory import episodes
from simulation.perception import move, perspective, save, tell

A, B, C = "Wizard", "Knight", "Cleric"


class Recall(unittest.TestCase):
    def setUp(self):
        self.db = stage(A)
        self.addCleanup(self.db.close)
        self.db.execute("UPDATE meta SET value='17' WHERE key='seed'")
        self.mind = agent.Mind("test", "http://test.invalid")
        change(self.db, A, location="library")
        change(self.db, C, location="library")

    def lose(self):
        with patch.object(happenings, "roll", side_effect=[1, 0]):
            happenings.trigger(self.db, "missing")
        self.assertEqual(absence.missing(self.db)["name"], B)
        absence.keep(self.db, A, {B: [START-540, "leaving for the forest", 9]})
        absence.sighting(self.db, A, B)

    def reply(self, choice):
        def answer(*args):
            agent.ASKED.last = dict(system=args[1], user=args[2])
            return dict(choice=choice, thought="Private.", say="My answer.")
        return patch.object(agent, "request", side_effect=answer)

    def facts(self, actor):
        return " ".join(e.fact for e in episodes(self.db, actor, START+600))

    def test_stop(self):
        self.lose()
        activities.start(self.db, "search", A, searching.PARTS[0])
        with self.reply("stop"):
            happenings.trigger(self.db, "report", self.mind)
        self.assertIsNone(current(self.db, A))
        self.assertNotIn(B, absence.absent(self.db, A, START))
        self.assertIn("called off", self.facts(A))
        self.assertNotIn("called off", self.facts(B))
        self.assertIn("My answer.", str(self.db.execute("SELECT note FROM journal").fetchall()))
        self.assertEqual(why.recent(self.db, A)[0]["kind"], "recall")
        for hour in range(1, 8):
            absence.hourly(self.db, START+hour*60, set())
        self.assertNotIn(B, absence.absent(self.db, A, START+420))
        absence.hourly(self.db, START+480, set())
        self.assertIn(B, absence.absent(self.db, A, START+480))
        happenings.come_home(self.db, B, START+480)
        self.assertNotIn("called off", self.facts(B))
        move(self.db, perspective(self.db, A), Event("meet", START+480, "walk", A, "camp"))
        self.assertIn("called off", self.facts(B))

    def test_on_and_rescue(self):
        self.lose()
        activities.start(self.db, "search", A, searching.PARTS[0])
        with self.reply("on"):
            happenings.trigger(self.db, "report", self.mind)
            happenings.trigger(self.db, "report", self.mind)
        self.assertEqual(self.mind.calls, 1)
        self.assertIn(B, absence.absent(self.db, A, START))
        self.db.commit()
        activities.advance(self.db, START+90)
        self.assertFalse(absence.missing(self.db))
        self.assertNotIn("called off", self.facts(B))

    def test_wrong(self):
        self.lose()
        with self.reply("see"):
            happenings.trigger(self.db, "report", self.mind)
        self.assertEqual(perspective(self.db, A).location, "camp")
        self.assertIn(B, absence.absent(self.db, A, START))
        self.assertIn("passer-by", self.facts(A))
        self.assertIn("was not at camp", self.facts(A))

    def friend(self, source):
        save(self.db, C, Observation("home", START, source, "returned", B, None, "camp", "Knight returned"))
        number, = self.db.execute("SELECT id FROM observations WHERE event_id='home' AND observer=?", (C,)).fetchone()
        with self.reply("see") as ask:
            tell(self.db, C, A, number, self.mind)
            change(self.db, C, location="camp")
            tell(self.db, C, A, number, self.mind)
        self.assertEqual(self.mind.calls, 1)
        return ask.call_args.args[1:3]

    def test_heard(self):
        self.lose()
        system, choices = self.friend("told:Ranger")
        self.assertIn("Cleric says they only heard", system)
        self.assertIn("9 hours ago", system)
        self.assertIn(B, absence.absent(self.db, A, START))
        self.assertIn(C, self.facts(A))

    def test_seen(self):
        self.lose()
        happenings.come_home(self.db, B, START)
        system, choices = self.friend("seen")
        self.assertIn("Cleric says they saw", system)
        self.assertNotIn(B, absence.absent(self.db, A, START))

    def test_same_notes_and_choices(self):
        self.lose()
        self.db.commit()
        first = self.friend("seen")
        self.db.rollback()
        self.mind.calls = 0
        happenings.put(self.db, B, location="camp")
        self.assertEqual(first, self.friend("seen"))

    def test_witness(self):
        self.lose()
        absence.saw(self.db, A, [B], START, "camp")
        recall.hear(self.db, A, B, C, True, "news", self.mind)
        self.assertEqual(self.mind.calls, 0)

    def test_bad_reply_and_seed(self):
        self.assertNotIn(B, absence.absent(self.db, A, START))
        self.lose()
        args = self.db, perspective(self.db, A), B, C, False, "news"
        expected = recall.decision(*args, None)
        with self.reply("other"):
            self.assertEqual(recall.decision(*args, self.mind), expected)
        self.assertTrue(self.mind.failed)
        self.assertEqual(self.mind.calls, 2)
        self.assertEqual(recall.decision(*args, None), expected)

    def test_already_at_camp(self):
        self.lose()
        change(self.db, A, location="camp")
        with self.reply("on") as ask:
            happenings.trigger(self.db, "report", self.mind)
        self.assertNotIn("- see:", ask.call_args.args[2])
        self.assertIn(B, absence.absent(self.db, A, START))

    def test_on_after_a_friend_tells_me(self):
        self.lose()
        save(self.db, C, Observation("news", START, "seen", "rescued", B, "Ranger", "forest", "rescued"))
        number, = self.db.execute("SELECT id FROM observations WHERE event_id='news'").fetchone()
        with self.reply("on"):
            tell(self.db, C, A, number, self.mind)
        self.assertIn(B, absence.absent(self.db, A, START))
        self.assertEqual(self.mind.calls, 1)

    def test_old_report(self):
        self.lose()
        save(self.db, A, Observation("old", START, "told:"+C, "returned", B, None, "camp", "back"))
        self.db.commit()
        with tempfile.TemporaryDirectory(dir=".") as folder:
            path = folder+"/save.db"
            with open(path, "wb") as out:
                out.write(self.db.serialize())
            world.init(path)
            with closing(sqlite3.connect(path)) as old:
                self.assertNotIn(B, absence.absent(old, A, START))
                self.assertFalse(old.execute("SELECT 1 FROM observations WHERE kind='report'").fetchone())

    def test_same_random_event_after_reload(self):
        self.lose()
        happenings.set_random(self.db, True)
        self.db.commit()
        saved = self.db.serialize()

        def run():
            with self.db, patch.object(happenings, "REPORT", 1):
                happenings.daily(self.db, START)
            activities.advance(self.db, START+1)
            self.assertIn("passer-by", self.facts(A))
            return self.db.execute("SELECT note FROM journal ORDER BY id").fetchall()
        first = run()
        self.db.deserialize(saved)
        self.assertEqual(run(), first)

    def test_button(self):
        with self.assertRaisesRegex(ValueError, "Nobody is missing"):
            happenings.trigger(self.db, "report", self.mind)
        self.assertFalse(self.mind.calls)
