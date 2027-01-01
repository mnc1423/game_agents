import json
import sqlite3
import unittest
from unittest.mock import patch

from actions import market, money, visiting, working
from actions.questing import STORIES, SCENES, INN, OPEN
from simulation import attack, chapters, visitors
from simulation.perception import tell
from tests.test_quests import A, B, C, D, START, DAY, change, stage, sim, quests, perspective


class Chapters(unittest.TestCase):
    def setUp(self):
        self.db = stage(A)
        self.addCleanup(self.db.close)
        with self.db:
            for n in (A, B, C, D):
                change(self.db, n, location="camp")

    def end(self, kind, won=True, minute=START):
        chapters.ended(self.db, minute, dict(id=minute, kind=kind), [A, B], won)

    def tell(self, kind, speaker=A, listener=C):
        row = self.db.execute("SELECT id FROM observations WHERE observer=? AND kind=? ORDER BY id DESC LIMIT 1", (speaker, kind)).fetchone()
        tell(self.db, speaker, listener, row[0])

    def test_cycle(self):
        db = self.db
        minute = START
        for story, path in STORIES.items():
            for kind in path:
                self.assertEqual(len(SCENES[kind]), 2)
                quests.post(db, minute, story)
                self.assertEqual(quests.get(db)["kind"], kind)
                self.end(kind, minute=minute)
                quests.put(db, None)
                minute += 3*DAY
            if story != "mine":
                self.assertFalse(quests.post(db, minute, story))
        self.assertEqual(sum("complete" in line for line in chapters.world(db, minute)), 3)
        quests.post(db, minute)
        self.assertIn(quests.get(db)["kind"], STORIES)

    def test_failure_and_expiry(self):
        db = self.db
        quests.post(db, START, "road")
        quests.expire(db, START+OPEN)
        self.assertFalse(quests.get(db, "stories"))
        self.end("road", False)
        self.assertFalse(quests.post(db, START+2*DAY-1, "road"))
        quests.post(db, START+1)
        self.assertNotEqual(quests.get(db)["kind"], "road")
        quests.put(db, None)
        quests.post(db, START+2*DAY, "road")
        self.assertEqual(quests.get(db)["kind"], "road")

    def test_road(self):
        db = self.db
        self.end("road")
        self.assertGreater(market.stock(db, START)[market.FOOD], market.STOCK[market.FOOD])
        self.assertFalse(chapters.notes(db, C, START))
        change(db, C, location=market.PLACE)
        quests.notice(db, C, START)
        self.assertIn(A, " ".join(chapters.notes(db, C, START)))
        self.assertFalse(chapters.notes(db, D, START))
        self.assertEqual(market.stock(db, START+3*DAY), market.STOCK)
        self.assertFalse(chapters.notes(db, C, START+3*DAY))

    def test_mine(self):
        db = self.db
        self.end("mine")
        self.assertNotIn("mine", perspective(db, C).attributes)
        change(db, A, location=INN)
        quests.notice(db, A, START)
        change(db, A, location="camp")
        self.tell("shifts")
        self.assertIn("12 coins", " ".join(chapters.notes(db, C, START)))
        self.assertNotIn("mine", perspective(db, D).attributes)
        before = perspective(db, C).attributes
        db.commit()
        event = sim.start(db, "mine", C)
        db.commit()
        sim.advance(db, event.minute)
        after = perspective(db, C).attributes
        self.assertEqual(after["coins"]-before["coins"], working.SHIFT)
        self.assertGreater(after["fatigue"]-before["fatigue"], money.EFFORT)
        self.assertFalse(chapters.known(db, C, START+4*DAY))

    def test_family(self):
        db = self.db
        change(db, A, bandages=0)
        self.end("ruins")
        self.assertEqual(perspective(db, A).attributes["bandages"], 1)
        self.assertTrue(visitors.get(db, "traveler"))
        self.assertFalse(chapters.notes(db, C, START))
        change(db, C, location=INN)
        visitors.notice(db, C, START)
        self.assertIn("family", " ".join(chapters.notes(db, C, START)))
        db.commit()
        sim.advance(db, START+visiting.STAYS)
        self.assertFalse(visitors.get(db, "traveler"))
        self.assertFalse(chapters.notes(db, C, START+visiting.STAYS))

    def test_letter(self):
        db = self.db
        before = {n: perspective(db, n).attributes for n in (A, B, C, D)}
        self.end("ruins", False)
        owner = json.loads(db.execute("SELECT value FROM meta WHERE key='family_letter'").fetchone()[0])["name"]
        self.assertIn(owner, (A, B))
        after = perspective(db, owner).attributes
        self.assertFalse(after["grief"])
        self.assertGreater(after["sadness"], before[owner]["sadness"])
        self.assertIn("You got a letter from the child's family", " ".join(chapters.notes(db, owner, START)))
        self.assertNotIn(owner, " ".join(chapters.notes(db, owner, START)))
        self.assertNotIn("family", " ".join(chapters.notes(db, C, START)))
        self.assertIn(owner, " ".join(chapters.world(db, START)))
        self.assertNotIn("letter", " ".join(chapters.world(db, START+4*DAY)))
        self.tell("reproach", owner)
        self.assertIn(f"You heard that {owner} got a letter", " ".join(chapters.notes(db, C, START)))

    def test_tracks(self):
        for story, foe in (("road", "bandits"), ("mine", "wolves")):
            db = self.db
            with db:
                self.end(story, False, START)
                due = quests.get(db, "pursuit")["due"]
                self.assertTrue(DAY <= due-START <= 2*DAY)
                change(db, C, location="forest")
                chapters.pursuit(db, due)
                self.assertEqual(attack.now(db)["foe"], foe)
                self.assertIn(foe, attack.expected(db, C, due)[2])
                self.assertFalse(attack.expected(db, D, due))
                attack.put(db, {})
                db.execute("DELETE FROM observations WHERE kind='tracks'")
                change(db, C, location="camp")

    def test_only_one_pursuit_and_a_storm_stops_it(self):
        db = self.db
        self.end("mine", False)
        first = quests.get(db, "pursuit")
        self.end("road", False, START+60)
        self.assertEqual(quests.get(db, "pursuit"), first)
        quests.put(db, dict(phase="storm"), "weather")
        chapters.pursuit(db, first["due"])
        self.assertFalse(quests.get(db, "pursuit"))
        self.assertFalse(attack.now(db))

    def test_no_second_guest(self):
        self.end("ruins")
        guest = visitors.get(self.db, "traveler")
        self.end(STORIES["ruins"][1], True, START+DAY)
        self.assertEqual(visitors.get(self.db, "traveler"), guest)
        self.assertEqual(self.db.execute("SELECT count(*) FROM events WHERE kind='leaves' AND done=0").fetchone()[0], 1)

    def test_seeded_notices_after_restart(self):
        db = self.db
        self.end("road")
        db.commit()
        snapshot = db.serialize()
        results = []
        for restart in (False, True):
            with db:
                db.deserialize(snapshot)
                kinds = []
                for i in range(8):
                    minute = START+(i+1)*OPEN
                    quests.post(db, minute)
                    kinds.append(quests.get(db)["kind"])
                    quests.expire(db, minute+OPEN)
                    if restart and i == 3:
                        db.commit()
                        db.deserialize(db.serialize())
                results.append(kinds)
        self.assertEqual(*results)

    def test_previous_chapter(self):
        db = self.db
        self.end("mine")
        quests.post(db, START+1, "mine")
        kind = quests.get(db)["kind"]
        self.assertIn(B, quests.before(db, kind, A))
        self.assertFalse(quests.before(db, kind, C))
        self.tell("chapter")
        self.assertIn(B, quests.before(db, kind, C))
        for n in (C, D):
            change(db, n, location=INN)
            quests.notice(db, n, START+2)
        self.assertIn(B, " ".join(quests.plans(db, C, START+2)))
        self.assertNotIn(B, " ".join(quests.plans(db, D, START+2)))

    def test_old_save_and_restart(self):
        db = self.db
        quests.put(db, dict(id=START, kind="mine", phase="open", asked={}))
        self.assertIn("wolves", quests.overview(db, START)["text"])
        quests.put(db, quests.get(db) | dict(phase="out"))
        quests.put(db, dict(members={A: 0, B: 0}, kind="mine", leader=A, quest=START), "party")
        db.commit()
        snapshot = db.serialize()
        results = []
        for restart in (False, True):
            copy = sqlite3.connect(":memory:")
            self.addCleanup(copy.close)
            with copy:
                copy.deserialize(snapshot)
                with patch.object(quests, "odds", return_value=0):
                    quests.resolve(copy, START+360)
                copy.commit()
                if restart:
                    saved = copy.serialize()
                    copy.deserialize(saved)
                due = quests.get(copy, "pursuit")["due"]
                sim.advance(copy, due)
                results.append((quests.get(copy, "stories"), attack.now(copy), list(copy.execute("SELECT note FROM journal"))))
        self.assertEqual(results[0], results[1])
        self.assertEqual(results[0][1]["foe"], "wolves")
