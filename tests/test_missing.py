import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import world
from actions import lost, searching
from characters.speech import context
from lab.awareness import NAMES, START, change, stage
from models import agent
from simulation import absence, activities as sim, happenings, reviews, social
from simulation.knowledge import news, share
from simulation.perception import perspective
from tests.test_helping import TABLES, Plan


class Missing(unittest.TestCase):
    def setUp(self):
        self.db = stage("Wizard")
        self.addCleanup(self.db.close)

    def change(self, name, **values):
        with self.db:
            change(self.db, name, **values)

    def lose(self, who="Knight", part=0):
        rolls = {"stray": NAMES.index(who), "part": part}
        with self.db, patch.object(happenings, "roll", side_effect=lambda db, key, *_: rolls[key]):
            happenings.trigger(self.db, "missing")

    def apart(self, name, person, hours):
        """Pretend that they last saw each other this long ago."""
        with self.db:
            seen = absence.sightings(self.db, name)
            absence.keep(self.db, name, seen | {person: [START-hours*60, "leaving for the forest", hours]})
            absence.sighting(self.db, name, person)

    def attrs(self, name="Wizard"):
        return perspective(self.db, name).attributes

    def test_only_the_lost_one_knows(self):
        self.change("Knight", location="camp")
        self.lose()
        self.assertEqual(self.attrs("Knight")["location"], lost.PLACE)
        self.assertLessEqual(self.attrs("Knight")["health"], lost.HEALTH)
        words = json.dumps(context(self.db, "Wizard"))
        self.assertIn("You last saw Knight at the forest", words)
        self.assertNotIn("lost", words)
        self.assertNotIn("deep forest", words)
        self.assertIn("lost your way", " ".join(context(self.db, "Knight")["Situation"]))
        with self.assertRaises(ValueError):
            self.lose("Cleric")

    def test_what_the_lost_can_do(self):
        self.lose()
        self.assertEqual(set(agent.options(self.db, "Knight")), {f"{k}@{lost.PLACE}" for k in lost.KINDS if k != lost.FORAGE})
        self.change("Knight", potions=1)
        self.assertIn(f"drink potion@{lost.PLACE}", agent.options(self.db, "Knight"))
        with self.assertRaises(ValueError), self.db:
            sim.start(self.db, "rest", "Knight", "camp")
        with self.assertRaises(ValueError), self.db:
            sim.start(self.db, lost.SHELTER, "Wizard")
        self.change("Knight", energy=5)
        self.assertNotIn(f"{lost.HOME}@{lost.PLACE}", agent.options(self.db, "Knight"))

    def test_finding_something_to_eat(self):
        self.lose()
        self.change("Knight", hunger=80, energy=60)
        with self.db:
            sim.start(self.db, lost.FORAGE, "Knight")
        sim.advance(self.db, START+lost.FORAGING)
        self.assertEqual(self.attrs("Knight")["hunger"], 80+5-lost.FOUND)
        self.assertIn("looked for berries and roots for 1 hour", " ".join(context(self.db, "Knight")["Today"]))
        self.assertNotIn(f"{lost.FORAGE}@camp", agent.options(self.db, "Wizard"))

    def test_noticing_takes_waking_hours(self):
        self.change("Knight", location="camp")
        self.lose()
        sim.advance(self.db, START+7*60)
        self.assertNotIn("absent", self.attrs())
        self.assertFalse([k for k in agent.options(self.db, "Wizard") if k.startswith("search")])
        sim.advance(self.db, START+8*60)
        self.assertEqual(list(self.attrs()["absent"]), ["Knight"])
        self.assertEqual({k for k in agent.options(self.db, "Wizard") if k.startswith("search")},
                         {"search@"+p for p in searching.PARTS})
        said = " ".join(context(self.db, "Wizard")["Situation"])
        self.assertIn("You last saw Knight leaving for the forest 8 hours ago.", said)
        # Those who never saw anyone leave have nothing to miss.
        self.assertNotIn("absent", self.attrs("Cleric"))

    def test_sleepers_do_not_notice(self):
        self.change("Knight", location="camp")
        self.lose()
        self.change("Wizard", sleepiness=90)
        with self.db:
            sim.start(self.db, "sleep", "Wizard", "camp")
        sim.advance(self.db, START+9*60)
        self.assertNotIn("absent", self.attrs())

    def test_nobody_is_missed_without_an_event(self):
        self.change("Knight", location="camp")
        with self.db:
            sim.start(self.db, "study", "Wizard")
        sim.advance(self.db, START+20*60)
        self.assertFalse(self.db.execute("SELECT 1 FROM observations WHERE kind='absent'").fetchone())

    def test_search(self):
        self.lose(part=0)
        self.apart("Wizard", "Knight", 9)
        with self.db:
            sim.start(self.db, "search", "Wizard", searching.PARTS[1])
        sim.advance(self.db, START+90)
        self.assertEqual(self.attrs()["location"], "camp")
        self.assertEqual(list(self.attrs()["searched"]), [searching.PARTS[1]])
        self.assertIn("Already searched just now", agent.options(self.db, "Wizard")["search@river"][0])
        self.assertIn("The river was searched", " ".join(context(self.db, "Wizard")["Situation"]))
        with self.db:
            sim.start(self.db, "search", "Wizard", searching.PARTS[0])
        before = self.db.execute("SELECT json_extract(bond,'$.trust') FROM relations WHERE source='Knight' AND target='Wizard'").fetchone()[0]
        sim.advance(self.db, START+180)
        self.assertEqual({n: self.attrs(n)["location"] for n in ("Wizard", "Knight")}, dict(Wizard="camp", Knight="camp"))
        self.assertFalse(absence.missing(self.db))
        self.assertNotIn("absent", self.attrs())
        self.assertIn("You rescued Knight just now.", " ".join(context(self.db, "Wizard")["Memories"]))
        after = self.db.execute("SELECT json_extract(bond,'$.trust') FROM relations WHERE source='Knight' AND target='Wizard'").fetchone()[0]
        self.assertEqual(after, before+20)
        self.assertFalse(self.db.execute("SELECT 1 FROM events WHERE kind='home' AND done=0").fetchone())

    def test_calling_out_is_heard(self):
        self.lose(part=0)
        self.apart("Wizard", "Knight", 9)
        with self.db:
            sim.start(self.db, "search", "Wizard", searching.PARTS[1])
            sim.start(self.db, lost.CALL, "Knight")
        sim.advance(self.db, START+90)
        self.assertFalse(absence.missing(self.db))

    def test_together(self):
        self.change("Cleric", location="camp")
        self.lose(part=2)
        self.apart("Wizard", "Knight", 9)
        plan = "search@"+searching.PARTS[2]
        with self.db:
            # Cleric knew nothing until the invitation.
            self.assertTrue(sim.talk(self.db, "Wizard", "Cleric", Plan("invite:"+plan, "accept:"+plan), ""))
        self.assertIn("Knight", self.attrs("Cleric")["absent"])
        sim.advance(self.db, START+90)
        rescuers = {o for o, in self.db.execute("SELECT other FROM observations WHERE observer='Knight' AND kind='rescued'")}
        self.assertEqual(rescuers, {"Wizard", "Cleric"})
        self.assertEqual({self.attrs(n)["location"] for n in ("Wizard", "Knight", "Cleric")}, {"camp"})

    def test_asking_and_telling(self):
        self.change("Cleric", location="camp")
        self.lose()
        self.apart("Wizard", "Knight", 9)
        with self.db:  # Cleric saw Knight later than Wizard did and has not begun to worry.
            absence.keep(self.db, "Cleric", {"Knight": [START-500, "leaving for the forest", 5]})
        self.assertFalse(news(self.db, "Cleric", "Wizard", START))
        offered = []

        class Ask:
            def turn(self, db, speaker, listener, spoken, choices, reason):
                offered.append(choices)
                choice = ["about:Knight", next(c for c in choices if c.startswith("tell:")) if len(offered) == 2 else "", "end"][len(offered)-1]
                return dict(choice=choice, thought="", say="Hm.", feeling="same")
        with self.db:
            sim.talk(self.db, "Wizard", "Cleric", Ask(), "")
        self.assertEqual(len(offered[1]), 2)
        self.assertEqual(self.attrs()["absent"]["Knight"]["fact"], "Cleric last saw Knight leaving for the forest")
        self.assertIn("Cleric last saw Knight leaving for the forest 8 hours ago", " ".join(context(self.db, "Wizard")["Situation"]))

    def test_hearing_of_the_rescue_ends_the_worry(self):
        self.lose()
        for name in ("Wizard", "Cleric"):
            self.apart(name, "Knight", 9)
        with self.db:
            sim.start(self.db, "search", "Wizard", searching.PARTS[0])
        sim.advance(self.db, START+90)
        self.assertIn("absent", self.attrs("Cleric"))  # Out of sight and not told yet.
        self.change("Cleric", location="camp")
        with self.db:
            key, = [k for k, text in news(self.db, "Wizard", "Cleric", START+90, 9).items() if "rescued" in text]
            share(self.db, "Wizard", "Cleric", key, START+90, "camp")
        self.assertNotIn("absent", self.attrs("Cleric"))

    def test_getting_home_alone(self):
        self.lose()
        with self.db:
            sim.start(self.db, lost.HOME, "Knight")
        with patch.object(happenings, "roll", return_value=1):
            sim.advance(self.db, START+120)
        self.assertEqual(absence.missing(self.db)["part"], searching.PARTS[1])
        with self.db:
            sim.start(self.db, lost.HOME, "Knight")
        with patch.object(happenings, "roll", return_value=0):
            sim.advance(self.db, START+240)
        self.assertEqual(self.attrs("Knight")["location"], "camp")
        self.assertIn("You got back to camp alone", " ".join(context(self.db, "Knight")["Memories"]))

    def test_always_home_in_two_days(self):
        self.lose()
        sim.advance(self.db, START+lost.LONGEST)
        self.assertEqual(self.attrs("Knight")["location"], "camp")
        self.assertGreaterEqual(self.attrs("Knight")["health"], lost.LOWEST)
        self.assertFalse(absence.missing(self.db))

    def test_storms_stop_searches(self):
        self.lose()
        self.apart("Wizard", "Knight", 9)
        with self.db:
            sim.start(self.db, "search", "Wizard", searching.PARTS[0])
        sim.advance(self.db, START+30)
        with self.db:
            happenings.storm(self.db, START+30)
        self.assertEqual(self.attrs()["location"], "camp")
        self.assertEqual(self.attrs("Knight")["location"], lost.PLACE)
        self.assertIn("search: the storm has closed the forest", agent.impossible(self.db, "Wizard"))

    def test_reconsidering(self):
        self.change("Knight", location="camp")
        self.lose()
        self.apart("Wizard", "Knight", 7)
        with self.db:
            self.db.execute("DELETE FROM observations WHERE kind='absent'")
            self.db.execute("UPDATE meta SET value='1' WHERE key='autonomous'")
            sim.start(self.db, "study", "Wizard")
            reviewed = START+60
        sim.advance(self.db, reviewed)
        self.assertEqual(reviews.pending_reason(self.db, "Wizard")["fact"], "You have not seen Knight for hours.")

    def test_words_without_a_model(self):
        for name in NAMES:
            self.assertIn("about", social.VOICE[name])

    def test_same_result_in_small_steps_and_after_restarts(self):
        def copy(db):
            fresh = sqlite3.connect(":memory:")
            self.addCleanup(fresh.close)
            fresh.deserialize(db.serialize())
            return fresh

        def dump(db):
            return [db.execute("SELECT %s FROM %s ORDER BY rowid" % (
                "actor,target,note" if t == "journal" else "*", t)).fetchall() for t in TABLES]
        for seed in ("4", "5"):
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder)/"save.db"
                world.init(path)
                with closing(sqlite3.connect(path)) as disk:
                    disk.execute("UPDATE meta SET value=? WHERE key='seed'", (seed,))
                    disk.commit()
                    whole = copy(disk)
            with whole:
                sim.set_auto(whole, True)
            sim.advance(whole, 600)
            with whole:
                happenings.trigger(whole, "missing")
            steps = copy(whole)
            sim.advance(whole, 3*1440)
            for minute in range(600, 3*1440, 47):
                sim.advance(steps, minute)
                if minute % 5 == 0:
                    steps = copy(steps)
            sim.advance(steps, 3*1440)
            self.assertEqual(dump(whole), dump(steps))
            self.assertFalse(absence.missing(whole))


if __name__ == "__main__":
    unittest.main()
