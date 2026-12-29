import sqlite3
import unittest
from dataclasses import replace
from unittest.mock import patch

from actions import sleeping
from characters.speech import today
from lab.awareness import NAMES, START, change, stage
from models import agent
from simulation import activities as sim
from simulation.consequences import feasible, finish
from simulation.events import Event
from simulation.helping import helpable, requests
from simulation.knowledge import promise, promises
from simulation.perception import perspective, record
from simulation.talking import partners
from tests.test_helping import Plan


class Sleep(unittest.TestCase):
    def save(self, minute=START, **attrs):
        db = stage("Wizard", **attrs)
        self.addCleanup(db.close)
        with db:
            db.execute("UPDATE meta SET value=? WHERE key='minute'", (minute,))
        return db

    def test_hourly(self):
        for step in (180, 7):
            db = self.save(1, sleepiness=73)
            for minute in range(step, 180, step):
                sim.advance(db, minute)
            sim.advance(db, 180)
            a = perspective(db, "Wizard").attributes
            self.assertEqual((a["sleepiness"], a["energy"], a["mood"], a["health"]), (85, 98, 48, 100))

    def test_offers(self):
        view = perspective(self.save(), "Wizard")
        for minute, threshold in [(359, 30), (360, 75), (1319, 75), (1320, 30)]:
            def places(**state):
                now = replace(view, minute=minute, attributes=view.attributes | state)
                return [a.place for a in sleeping.propose(now)]
            self.assertEqual(places(sleepiness=threshold-1), [])
            self.assertEqual(places(sleepiness=threshold), ["camp", "inn"])
            self.assertTrue(places(fatigue=80))
            self.assertTrue(places(energy=20))

    def test_full_sleep(self):
        db = self.save(22*60, sleepiness=100, fatigue=100, energy=0, pain=20, health=40)
        with db:
            event = sim.start(db, "sleep", "Wizard", "camp")
        sim.advance(db, event.minute)
        a = perspective(db, "Wizard").attributes
        self.assertEqual([a[k] for k in sleeping.EFFECTS], [0, 20, 80, 0, 10, 60])
        self.assertEqual(a["hunger"], 20)
        self.assertEqual(today(db, "Wizard", event.minute), ["You woke up just now."])

    def test_early_waking(self):
        db = self.save(sleepiness=90, fatigue=80, energy=10, stress=30, pain=30, health=60)
        with db:
            event = sim.start(db, "sleep", "Wizard", "inn")
        self.assertEqual(event.minute, START+480)
        sim.advance(db, START+240)
        stress = perspective(db, "Wizard").attributes["stress"]
        with db:
            finish(db, event, START+240, "woke early")
        a = perspective(db, "Wizard").attributes
        self.assertEqual([a[k] for k in sleeping.EFFECTS], [40, 40, 50, stress-8, 25, 70])
        sim.advance(db, START+360)
        self.assertEqual(today(db, "Wizard", START+360), ["You woke up 2 hours ago."])

    def test_recovery(self):
        db = self.save(health=0, hunger=100, fatigue=100, sleepiness=100, energy=0)
        with db:
            db.execute("UPDATE meta SET value=0 WHERE key='food'")
            db.execute("UPDATE meta SET value=1 WHERE key='autonomous'")
            sim.choose_next(db, "Wizard")
        sim.advance(db, START+1440)
        a = perspective(db, "Wizard").attributes
        self.assertGreater(min(a["health"], a["energy"]), 0)
        self.assertLess(max(a["fatigue"], a["hunger"], a["sleepiness"]), 100)

    def test_company(self):
        for kind in ("rest", "sleep"):
            db = self.save(health=40, sleepiness=80)
            awake = kind == "rest"
            with db:
                change(db, "Knight", location="camp", health=40)
                sim.start(db, kind, "Wizard", "camp")
                before = list(db.execute("SELECT * FROM observations WHERE observer='Wizard'"))
                self.assertEqual("Wizard" in partners(db, "Knight"), awake)
                self.assertEqual("Wizard" in helpable(db, "Knight"), awake)
                self.assertEqual("Wizard" in requests(db, "Knight"), awake)
                record(db, Event("news", START, "help", "Knight", "camp", "Ranger"))
                sim.start(db, "study", "Knight")
                db.execute("UPDATE meta SET value=1 WHERE key='autonomous'")
                db.execute("UPDATE relations SET bond=json_set(bond,'$.resentment',100) WHERE source='Wizard'")
                change(db, "Cleric", fatigue=20)
                sim.start(db, "rest", "Cleric", "camp")
            sim.advance(db, START+10)
            seen = list(db.execute("SELECT kind,subject FROM observations WHERE observer='Wizard'"))
            if awake:
                self.assertIn(("help", "Knight"), seen)
                self.assertIn(("whereabouts", "Knight"), seen)
                self.assertIn(("whereabouts", "Cleric"), seen)
            else:
                self.assertEqual(sim.current(db, "Wizard").kind, "sleep")
                sim.advance(db, START+120)
                self.assertEqual(list(db.execute("SELECT * FROM observations WHERE observer='Wizard'")), before)

    def test_joint_break(self):
        db = self.save(sleepiness=80, fatigue=20)
        with db:
            change(db, "Knight", location="camp", sleepiness=80, fatigue=20)
            self.assertNotIn(("sleep", "inn"), feasible(db, "Wizard", joint=True))
            promise(db, "Wizard", "Knight", "rest", START-60, "camp", "old")
            mind = Plan("invite:rest@inn", "accept:rest@inn", act="keep:rest@Knight@inn")
            sim.choose_next(db, "Wizard", mind)
            self.assertEqual(sim.current(db, "Wizard").target, "Knight")
        sim.advance(db, START+60)
        self.assertFalse(promises(db, "Wizard", START+60))
        self.assertEqual(today(db, "Wizard", START+60), ["So far you rested with Knight for 1 hour."])
        self.assertEqual(perspective(db, "Wizard").attributes["sleepiness"], 84)

    def test_old_save(self):
        db = self.save(fatigue=60)
        event = Event(f"rest:Wizard:{START-120}", START+120, "rest", "Wizard", "camp")
        with db:
            sim.Clock(db).queue.schedule(event)
        self.assertEqual(sim.advance(db, START+240), (event,))
        self.assertEqual(perspective(db, "Wizard").attributes["fatigue"], 20)
        self.assertEqual(today(db, "Wizard", START+240), ["You woke up 2 hours ago."])

    def test_decisions(self):
        for answer in ("sleep@inn", OSError(), None):
            db = self.save(22*60, sleepiness=85)
            mind = agent.Mind("test", "") if answer else None
            reply = dict(choice=answer, thought="I'm tired.", say="Good night.")
            with db, patch.object(agent, "request", return_value=reply,
                                  side_effect=answer if isinstance(answer, OSError) else None) as request:
                sim.choose_next(db, "Wizard", mind)
            event = sim.current(db, "Wizard")
            self.assertEqual(event.kind, "sleep")
            if answer == "sleep@inn":
                self.assertEqual(event.location, "inn")
                self.assertIn("night, 22:00", request.call_args.args[1])
            elif answer:
                self.assertTrue(mind.failed)

    def test_urgent_needs_at_night(self):
        for hungry in (True, False):
            db = self.save(22*60, sleepiness=85, hunger=90 if hungry else 0, compassion=100)
            with db:
                change(db, "Knight", health=35, location="camp", pride=0)
                db.execute("UPDATE meta SET value=1 WHERE key='autonomous'")
                sim.choose_next(db, "Wizard")
            kind, = db.execute("SELECT kind FROM events WHERE actor='Wizard' AND done=0").fetchone()
            self.assertEqual(kind, "eat" if hungry else "tend")

    def test_restart(self):
        db = self.save(22*60, sleepiness=90)
        with db:
            sim.set_auto(db, True)
        sim.advance(db, 25*60)
        self.assertEqual(sim.current(db, "Wizard").kind, "sleep")
        copy = sqlite3.connect(":memory:")
        self.addCleanup(copy.close)
        db.backup(copy)
        sim.advance(db, 33*60)
        for minute in range(25*60+10, 33*60+1, 10):
            sim.advance(copy, minute)
        for table in ("characters", "events", "observations", "relations", "meta"):
            query = f"SELECT * FROM {table} ORDER BY rowid"
            self.assertEqual(list(db.execute(query)), list(copy.execute(query)), table)

    def test_week(self):
        db = self.save(0)
        with db:
            for name in NAMES:
                change(db, name, location="camp")
            sim.set_auto(db, True)
        end = 7*1440
        hunger = dict.fromkeys(NAMES, 0)
        for minute in range(60, end+1, 60):
            sim.advance(db, minute)
            for name, value in db.execute("SELECT name,json_extract(profile,'$.hunger') FROM characters"):
                hunger[name] += value
        self.assertTrue(db.execute("SELECT 1 FROM observations WHERE kind='talked' AND source='self'").fetchone())
        bedtimes = []
        for name in NAMES:
            awake_since = total = night = 0
            practice = set()
            beds = []
            for key, stop, kind in db.execute("SELECT event_id,minute,kind FROM events WHERE actor=? ORDER BY seq", (name,)):
                start = int(key.rsplit(":", 1)[1])
                if kind in ("study", "train") and stop <= end and stop > start:
                    practice.add(start//1440)
                if kind == "sleep" and start < end:
                    self.assertLessEqual(start-awake_since, 1440, name)
                    awake_since = min(stop, end)
                    total += awake_since-start
                    night += sum(m%1440 < 480 or m%1440 >= 1260 for m in range(start, awake_since))
                    if start >= 1440:
                        beds.append(start%1440)
            self.assertLessEqual(end-awake_since, 1440, name)
            self.assertTrue(6 <= total/420 <= 10, name)
            self.assertGreaterEqual(night/total, .8, name)
            self.assertLess(hunger[name]/168, 60, name)
            self.assertEqual(practice, set(range(7)), name)
            bedtimes.append(tuple(beds))
        self.assertEqual(len(set(bedtimes)), len(NAMES))
