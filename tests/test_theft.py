import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import dashboard
import world
from characters.speech import context
from lab.awareness import NAMES, START, change, stage
from models import agent
from simulation import activities as sim, happenings, social, theft
from simulation.knowledge import news, share
from simulation.events import Observation
from simulation.perception import perspective, save
from simulation.talking import chat
from tests.test_helping import TABLES, Plan


class Theft(unittest.TestCase):
    def setUp(self):
        self.db = stage("Wizard", fatigue=30)
        self.addCleanup(self.db.close)

    def change(self, name, **values):
        with self.db:
            change(self.db, name, **values)

    def send(self, **rolls):
        with self.db, patch.object(happenings, "roll", side_effect=lambda db, key, *_: rolls.get(key, 0)):
            happenings.trigger(self.db, "theft")

    def situation(self, name="Wizard"):
        return " ".join(context(self.db, name)["Situation"])

    def bond(self, source, target):
        return json.loads(self.db.execute("SELECT bond FROM relations WHERE source=? AND target=?", (source, target)).fetchone()[0])

    def noticed(self):
        """Food goes while everyone is away, and Wizard comes back to it."""
        self.change("Wizard", location="library")
        self.send(witness=1)
        with self.db:
            sim.start(self.db, "rest", "Wizard", "camp")

    def test_waits_for_an_empty_camp(self):
        self.send()
        self.assertFalse(theft.now(self.db))
        self.assertTrue(happenings.prowling(self.db) is not None)
        with self.assertRaises(ValueError):
            self.send()
        self.change("Wizard", location="library")
        sim.advance(self.db, START+30)
        self.assertEqual(theft.now(self.db)["amount"], 3)
        self.assertIsNone(happenings.prowling(self.db))

    def test_apology_after_an_accusation_keeps_its_answer(self):
        self.noticed()
        self.change("Knight", location="camp")
        with self.db:
            world.apply_change(self.db, world.load(self.db), dict(kind="betrayed", actor="Knight", target="Wizard", values={}))
        before = self.bond("Knight", "Wizard")
        with self.db:
            chat(self.db, "Wizard", "Knight", Plan("accuse:theft", "deny:theft", "apologize", "accept:apology"))
        after = self.bond("Knight", "Wizard")
        # The accusation hurt as much as the apology made good.
        self.assertEqual((after["resentment"], after["grievances"]), (before["resentment"], before["grievances"]))
        self.assertIn("accepted the apology", self.db.execute(
            "SELECT fact FROM observations WHERE observer='Knight' AND kind='talked' ORDER BY id DESC").fetchone()[0])

    def test_gives_up(self):
        self.send()
        sim.advance(self.db, START+happenings.PATIENCE)
        self.assertIsNone(happenings.prowling(self.db))
        self.assertFalse(theft.now(self.db))

    def test_food_is_missed_at_camp(self):
        self.change("Wizard", location="library")
        self.send(witness=1)
        self.assertNotIn("stolen", self.situation())
        with self.db:
            sim.start(self.db, "rest", "Wizard", "camp")
        self.assertIn("3 portions of camp food were stolen. You learned of it just now. You do not know who did it.", self.situation())
        self.assertNotIn("stranger", json.dumps(context(self.db, "Wizard")))

    def test_only_the_owner_misses_coins(self):
        self.change("Wizard", sleepiness=90, coins=12)
        self.change("Knight", location="library", fatigue=30)
        with self.db:
            sim.start(self.db, "sleep", "Wizard", "camp")
        self.send(loot=1, witness=1)
        self.assertEqual(perspective(self.db, "Wizard").attributes["coins"], 2)
        self.assertNotIn("stolen", self.situation())
        with self.db:
            sim.start(self.db, "rest", "Knight", "camp")
        self.assertNotIn("stolen", self.situation("Knight"))
        sim.advance(self.db, START+480)
        self.assertIn("10 coins were stolen from Wizard", self.situation().replace("you", "Wizard"))

    def test_a_witness_can_settle_it(self):
        self.change("Wizard", location="library")
        self.change("Knight", location="forest")
        self.send()
        self.assertIn("a stranger was hurrying away", json.dumps(context(self.db, "Knight")).lower())
        with self.db:
            sim.start(self.db, "rest", "Wizard", "camp")
            change(self.db, "Knight", location="camp")
            self.assertIn("accuse:theft", theft.moves(self.db, "Wizard", "Knight", START))
            for key in news(self.db, "Knight", "Wizard", START, 9):
                share(self.db, "Knight", "Wizard", key, START, "camp")
        self.assertEqual(theft.moves(self.db, "Wizard", "Knight", START), [])
        self.assertNotIn("You do not know who did it", self.situation())

    def test_suspicion_stays_a_suspicion(self):
        self.noticed()
        self.change("Knight", location="camp")
        with self.db:
            sim.talk(self.db, "Wizard", "Knight", Plan("suspect:Ranger", "talk", "end"), "")
        self.assertIn("You suspect Ranger, without proof.", self.situation())
        said = self.situation("Knight")
        self.assertIn("Wizard told you that they suspect Ranger, without proof.", said)
        self.assertIn("You do not know who did it.", said)
        self.assertNotIn("suspect:Ranger", theft.moves(self.db, "Wizard", "Knight", START))
        self.assertNotIn("Ranger", " ".join(news(self.db, "Knight", "Ranger", START, 9).values()))

    def test_asking_what_they_know(self):
        self.noticed()
        self.change("Knight", location="camp")
        offered = []

        class Mind(Plan):
            def turn(self, db, speaker, listener, spoken, choices, reason):
                offered.append(choices)
                return super().turn(db, speaker, listener, spoken, choices, reason)
        with self.db:
            sim.talk(self.db, "Wizard", "Knight", Mind("question:theft", "account:theft", "end"), "")
        self.assertEqual(offered[1], ["account:theft", "evade:theft", "suspect:Cleric", "suspect:Ranger"])
        self.assertNotIn("question:theft", offered[2])
        # Both know about it now, so nobody spends a line on telling it.
        self.assertFalse([c for choices in offered[1:] for c in choices if c.startswith("tell:")])
        self.assertIn("You asked Knight about it just now. Knight said they did not see who did it.", self.situation())
        self.assertIn("3 portions of camp food were stolen.", self.situation("Knight"))
        self.assertNotIn("You asked", self.situation("Knight"))
        self.assertNotIn("question:theft", theft.moves(self.db, "Wizard", "Knight", START))
        self.assertIn("question:theft", theft.moves(self.db, "Wizard", "Cleric", START))

    def test_not_answering_is_remembered(self):
        self.noticed()
        self.change("Knight", location="camp")
        with self.db:
            sim.talk(self.db, "Wizard", "Knight", Plan("question:theft", "evade:theft", "end"), "")
        self.assertIn("Knight would not say what they know.", self.situation())

    def test_a_witness_answers_with_the_truth(self):
        self.noticed()
        self.change("Knight", location="camp")
        with self.db:
            save(self.db, "Knight", Observation(f"answer:{theft.now(self.db)['id']}", START, "seen", "stranger", "", "", "camp", "a stranger hurried away from camp"))
            sim.talk(self.db, "Wizard", "Knight", Plan("question:theft", "account:theft", "end"), "")
        self.assertIn("A stranger hurried away from camp.", self.situation())

    def test_the_thief_can_lie(self):
        self.change("Wizard", sleepiness=90, coins=12)
        with self.db:
            taken = theft.take(self.db, START, "Knight", "Wizard", 5)
            self.change("Wizard", sleepiness=0)
            theft.notice(self.db, "Wizard", START)
            self.change("Knight", location="camp")
            self.assertEqual(theft.replies(self.db, "Knight", "Wizard", START), ["account:theft", "evade:theft", "confess:theft"])
            self.assertIn("a lie", theft.knows(self.db, "Knight", START))
            sim.talk(self.db, "Wizard", "Knight", Plan("question:theft", "account:theft", "end"), "")
        self.assertEqual(theft.now(self.db), taken)
        self.assertIsNone(theft.known(self.db, "Knight", START))
        self.assertIn("Knight said they did not see who did it.", self.situation())
        self.assertNotIn("Knight secretly", json.dumps(context(self.db, "Wizard")))

    def test_false_accusation(self):
        self.noticed()
        self.change("Knight", location="camp")
        before = self.bond("Knight", "Wizard")
        offered = []

        class Mind:
            def turn(self, db, speaker, listener, spoken, choices, reason):
                offered.append(choices)
                return dict(choice=["accuse:theft", "deny:theft", "end"][len(offered)-1], thought="", say="Hm.", feeling="same")
        with self.db:
            sim.talk(self.db, "Wizard", "Knight", Mind(), "")
        self.assertEqual(offered[1], ["deny:theft"])
        after = self.bond("Knight", "Wizard")
        self.assertEqual((after["trust"], after["resentment"], after["grievances"]), (before["trust"]-10, before["resentment"]+15, 1))
        self.assertIn("Wizard accused you of a theft just now.", context(self.db, "Knight")["Memories"])
        self.assertLess(perspective(self.db, "Knight").warmth["Wizard"], 0)
        self.assertNotIn("accuse:theft", theft.moves(self.db, "Wizard", "Knight", START))

    def test_keeping_watch(self):
        self.noticed()
        sim.advance(self.db, START+1440-60)
        self.assertIn("keep watch@camp", agent.options(self.db, "Wizard"))
        with self.db:
            sim.start(self.db, "keep watch", "Wizard")
        stock = self.db.execute("SELECT value FROM meta WHERE key='food'").fetchone()[0]
        sim.advance(self.db, START+1440)
        self.assertFalse(theft.now(self.db))
        self.assertEqual(int(self.db.execute("SELECT value FROM meta WHERE key='food'").fetchone()[0]), int(stock)+3)
        self.assertIn("Wizard caught a stranger", self.situation())
        self.assertNotIn("keep watch@camp", agent.options(self.db, "Wizard"))

    def test_others_awake_scare_the_thief_off(self):
        self.noticed()
        sim.advance(self.db, START+1440)
        self.assertEqual(theft.now(self.db)["id"], START)
        self.assertTrue(self.db.execute("SELECT 1 FROM journal WHERE note LIKE '%saw someone awake and left.'").fetchone())

    def party_thief(self):
        self.change("Wizard", coins=0)
        self.change("Knight", location="camp", sleepiness=90, coins=12)
        with self.db:
            sim.start(self.db, "sleep", "Knight", "camp")

    def test_party_theft_needs_permission_and_need(self):
        self.party_thief()
        self.assertNotIn("steal@Knight", agent.options(self.db, "Wizard"))
        with self.db:
            happenings.set_thieves(self.db, True)
        self.assertIn("steal@Knight", agent.options(self.db, "Wizard"))
        self.change("Cleric", location="camp")
        self.assertNotIn("steal@Knight", agent.options(self.db, "Wizard"))
        self.change("Cleric", location="inn")
        self.change("Wizard", coins=10)
        self.assertNotIn("steal@Knight", agent.options(self.db, "Wizard"))

    def test_confession(self):
        self.party_thief()
        with self.db:
            happenings.set_thieves(self.db, True)
            sim.carry_out(self.db, perspective(self.db, "Wizard"), dict(choice="steal@Knight", kind="steal", place="camp", thought="", say=""))
        self.assertEqual((perspective(self.db, "Wizard").attributes["coins"], perspective(self.db, "Knight").attributes["coins"]), (10, 2))
        self.assertIn("You stole 10 coins from Knight.", self.situation())
        self.assertEqual(news(self.db, "Wizard", "Cleric", START, 9), {})
        self.assertNotIn("Wizard", json.dumps([f for f, in self.db.execute("SELECT fact FROM observations WHERE observer='Knight' AND kind!='whereabouts'")]))
        sim.advance(self.db, START+480)
        minute = START+480
        self.assertEqual(theft.moves(self.db, "Wizard", "Knight", minute), ["confess:theft"])
        self.assertEqual(theft.moves(self.db, "Wizard", "Cleric", minute), [])
        with self.db:
            sim.talk(self.db, "Knight", "Wizard", Plan("accuse:theft", "confess:theft", "end"), "")
        self.assertEqual((perspective(self.db, "Wizard").attributes["coins"], perspective(self.db, "Knight").attributes["coins"]), (0, 12))
        self.assertFalse(theft.now(self.db))
        self.assertIn("Wizard admitted to stealing from Knight and gave everything back", self.situation("Knight"))

    def test_words_without_a_model(self):
        self.assertEqual({tuple(social.THEFT[n]) for n in NAMES}, {("suspect", "accuse", "deny", "confess", "question", "account", "evade")})

    def test_dashboard_setting(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(world, "DB", Path(folder)/"save.db"):
            world.init(world.DB)
            self.assertTrue(dashboard.simulate("/sim/thieves", {"on": True})["thieves"])
            with self.assertRaises(ValueError):
                dashboard.simulate("/sim/thieves", {"on": 1})
            self.assertTrue(dashboard.simulate("/sim/event", {"kind": "theft"})["theft"])

    def test_same_result_in_small_steps_and_after_restarts(self):
        def copy(db):
            fresh = sqlite3.connect(":memory:")
            self.addCleanup(fresh.close)
            fresh.deserialize(db.serialize())
            return fresh

        def dump(db):
            return [db.execute("SELECT %s FROM %s ORDER BY rowid" % (
                "actor,target,note" if t == "journal" else "*", t)).fetchall() for t in TABLES]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"save.db"
            world.init(path)
            with closing(sqlite3.connect(path)) as disk:
                disk.execute("UPDATE meta SET value='4' WHERE key='seed'")
                disk.commit()
                whole = copy(disk)
        with whole:
            sim.set_auto(whole, True)
        sim.advance(whole, 600)
        with whole:
            happenings.trigger(whole, "theft")
        steps = copy(whole)
        sim.advance(whole, 4*1440)
        for minute in range(600, 4*1440, 47):
            sim.advance(steps, minute)
            if minute % 5 == 0:
                steps = copy(steps)
        sim.advance(steps, 4*1440)
        self.assertEqual(dump(whole), dump(steps))
        self.assertFalse(theft.now(whole))


if __name__ == "__main__":
    unittest.main()
