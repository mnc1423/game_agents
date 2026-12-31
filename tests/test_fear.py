"""Being hurt frightens people, the fright outlasts the wound, and nothing stops a pointless potion."""
import json
import unittest

import world
from actions import defending, market, potion
from characters.layers import fade
from characters.speech import context
from lab.awareness import NAMES, START, change, stage
from models import agent
from simulation import activities as sim, attack, fear
from simulation.helping import profile
from simulation.perception import perspective


class Fear(unittest.TestCase):
    def save(self, name="Wizard", **attrs):
        db = stage(name, **attrs)
        self.addCleanup(db.close)
        return db

    def hurt(self, db, name, health, before=100):
        with db:
            change(db, name, health=health)
            return fear.frighten(db, name, before, START, "camp", "when wolves attacked the camp")

    def test_depth_and_character(self):
        scares = {(name, health): self.hurt(self.save(name), name, health) for name in NAMES for health in (90, 60, 20)}
        for name in NAMES:
            self.assertLess(scares[name, 90], scares[name, 60])
            self.assertLess(scares[name, 60], scares[name, 20])
        self.assertGreater(scares["Wizard", 60], scares["Knight", 60])
        self.assertEqual(self.hurt(self.save(), "Wizard", 100), 0)
        self.assertLess(self.hurt(self.save(courage=90), "Wizard", 60), scares["Wizard", 60])

    def test_outlasts_the_wound(self):
        node = profile(self.save(fear=80, stress=80), "Wizard")
        fade(node, 0, 12*60)
        self.assertGreaterEqual(node["fear"], 40)
        self.assertLess(node["stress"], 25)
        fade(node, 12*60, 5*1440)
        self.assertEqual(node["fear"], 0)

    def test_words(self):
        db = self.save()
        self.hurt(db, "Wizard", 30)
        layers = context(db, "Wizard")
        self.assertIn("afraid since you got badly hurt when wolves attacked the camp just now", " ".join(layers["Feelings"]))
        self.assertIn("You got badly hurt when wolves attacked the camp just now.", layers["Memories"])
        slight = self.save()
        self.hurt(slight, "Wizard", 80)
        self.assertNotIn("badly hurt", json.dumps(context(slight, "Wizard")))

    def test_after_an_attack(self):
        db = self.save("Wizard", health=60)
        with db:
            attack.put(db, dict(id=START-100, phase="raid", foe="wolves", strength=999, prepared=0, ends=START+defending.LASTS))
            sim.start(db, defending.DEFEND, "Wizard")
            db.execute("UPDATE events SET done=1")
            db.execute("UPDATE events SET done=0 WHERE kind=?", (defending.DEFEND,))
            attack.end(db, START+30, lambda *key: 0)
        a = profile(db, "Wizard")
        self.assertLess(a["health"], 50)
        self.assertGreater(a["fear"], 25)
        self.assertTrue(db.execute("SELECT 1 FROM observations WHERE observer='Wizard' AND kind='mauled'").fetchone())

    def test_pointless_potion(self):
        db = self.save(potions=2, fear=80)
        with db:
            change(db, "Knight", location="camp")
        self.assertIn("You are not hurt, so it would heal nothing now", agent.options(db, "Wizard")["drink potion@camp"][0])
        with db:
            sim.start(db, potion.KIND, "Wizard")
        sim.advance(db, START+potion.MINUTES)
        a = perspective(db, "Wizard").attributes
        self.assertEqual((a["potions"], a["health"], a["fear"]), (1, 100, 80))
        self.assertIn("You drank a healing potion without being hurt just now.", context(db, "Wizard")["Memories"])
        self.assertTrue(any("Wizard drank a healing potion without being hurt" in m for m in context(db, "Knight")["Memories"]))
        with db:
            sim.start(db, potion.KIND, "Wizard")
        sim.advance(db, START+2*potion.MINUTES)
        self.assertEqual(context(db, "Wizard")["Today"], ["So far you drank 2 healing potions."])
        self.assertNotIn("drink potion@camp", agent.options(db, "Wizard"))

    def test_shaken(self):
        db = self.save(potions=2)
        self.hurt(db, "Wizard", 10)
        self.assertNotIn(fear.DOUBT, context(db, "Wizard")["Body"])
        with db:
            change(db, "Wizard", health=100, fear=80)
        layers = context(db, "Wizard")
        self.assertEqual(layers["Body"], ["rested", fear.DOUBT])
        self.assertIn(fear.FEELS[0], layers["Feelings"])
        self.assertIn("it may heal nothing now", agent.options(db, "Wizard")["drink potion@camp"][0])
        # Less fear, or fear without a wound, and they know that they are well.
        with db:
            change(db, "Wizard", fear=fear.SHAKEN-1)
        self.assertEqual(context(db, "Wizard")["Body"], ["rested and well"])
        self.assertEqual(context(self.save(fear=80), "Wizard")["Body"], ["rested and well"])

    def test_during_an_attack(self):
        db = self.save(potions=2, health=20)
        with db:
            attack.put(db, dict(id=START-100, phase="raid", foe="wolves", strength=100, prepared=0, ends=START+defending.LASTS))
        self.assertEqual(set(agent.options(db, "Wizard")), {"defend@camp", "hide@camp", "flee@inn", "drink potion@camp"})
        for used in (1, 2):
            with db:
                sim.start(db, potion.KIND, "Wizard")
            sim.advance(db, START+used*potion.MINUTES)
        self.assertEqual(profile(db, "Wizard")["health"], 80)
        with db:
            change(db, "Wizard", potions=1)
        # The attack is over before another one would be empty.
        self.assertEqual(set(agent.options(db, "Wizard")), {"defend@camp", "hide@camp", "flee@inn"})

    def test_needed_potion(self):
        db = self.save(potions=1, health=50)
        self.assertIn("Your health is 50 of 100", agent.options(db, "Wizard")["drink potion@camp"][0])
        with db:
            sim.start(db, potion.KIND, "Wizard")
        sim.advance(db, START+potion.MINUTES)
        self.assertEqual(profile(db, "Wizard")["health"], 50+potion.HEALS)
        self.assertFalse(db.execute("SELECT 1 FROM observations WHERE kind='wasted'").fetchone())

    def cling(self, db, other="Knight", place="camp"):
        with db:
            sim.carry_out(db, perspective(db, "Wizard"), dict(choice="hide behind@"+other, kind=fear.BEHIND, place=place, thought="I am scared.", say="Stay there!"))

    def bond(self, db, value):
        with db:
            db.execute("UPDATE relations SET bond=json_patch(bond,?) WHERE source='Wizard' AND target='Knight'", (json.dumps(dict(trust=value, friendship=value)),))

    def test_hiding_behind_someone(self):
        left = []
        for value in (90, 50, 20):
            db = self.save(fear=80)
            self.bond(db, value)
            self.assertNotIn("hide behind@Knight", agent.options(db, "Wizard"))
            with db:
                change(db, "Knight", location="camp")
                change(db, "Cleric", location="camp")
            self.assertIn("get behind Knight and stay there", agent.options(db, "Wizard")["hide behind@Knight"][0])
            self.cling(db)
            for name, whom in (("Knight", "you"), ("Cleric", "Knight")):
                self.assertIn(f"Wizard is frightened and hiding behind {whom}.", context(db, name)["Situation"])
            sim.advance(db, START+fear.SLOT)
            left.append(profile(db, "Wizard")["fear"])
            self.assertIn("You hid behind Knight", " ".join(context(db, "Wizard")["Memories"]))
            self.assertIn("Wizard hid behind you", " ".join(context(db, "Knight")["Memories"]))
            self.assertIn("Wizard hid behind Knight", " ".join(context(db, "Cleric")["Memories"]))
            self.assertIn("hid behind Knight for 10 minutes", " ".join(context(db, "Wizard")["Today"]))
        # The more trust, the more it helps. Behind someone they distrust it does nothing.
        self.assertEqual(left, [71, 76, 80])

    def test_deciding_again(self):
        db = self.save(fear=80, potions=2)
        with db:
            change(db, "Knight", location="camp")
        self.cling(db)
        sim.advance(db, START+fear.SLOT)
        self.assertLessEqual({"hide behind@Knight", "drink potion@camp", "study@library"}, set(agent.options(db, "Wizard")))
        self.cling(db)
        sim.advance(db, START+2*fear.SLOT)
        self.assertIn("hid behind Knight for 20 minutes", " ".join(context(db, "Wizard")["Today"]))
        # One fright is one memory, however long it lasts.
        self.assertEqual(db.execute("SELECT count(*) FROM observations WHERE observer='Knight' AND kind='clung'").fetchone()[0], 1)

    def test_it_only_helps_if_they_stay(self):
        db = self.save(fear=80)
        self.bond(db, 90)
        with db:
            change(db, "Knight", location="camp")
        self.cling(db)
        with db:
            sim.start(db, "train", "Knight")
        sim.advance(db, START+30)
        self.assertEqual(profile(db, "Wizard")["fear"], 80)
        self.assertNotIn("hid behind", " ".join(context(db, "Wizard")["Memories"]))

    def test_running_to_someone(self):
        for still_there in (True, False):
            db = self.save(fear=80)
            with db:
                change(db, "Knight", location="camp")
                sim.start(db, "train", "Knight")
            self.assertIn("run to Knight at the training ground, where you last saw them", agent.options(db, "Wizard")["hide behind@Knight"][0])
            if not still_there:
                with db:
                    change(db, "Knight", location="library")
            self.cling(db, place="training ground")
            self.assertEqual(profile(db, "Wizard")["location"], "training ground")
            self.assertEqual(fear.behind(db, "Knight"), ["Wizard"] if still_there else [])

    def test_who_does_not_hide(self):
        db = self.save(fear=30)
        with db:
            change(db, "Knight", location="camp")
        self.assertNotIn("hide behind@Knight", agent.options(db, "Wizard"))
        with db:
            change(db, "Wizard", fear=80)
            change(db, "Knight", fear=80)
        self.cling(db)
        # Nobody hides behind the one who is hiding behind them.
        self.assertNotIn("hide behind@Wizard", agent.options(db, "Knight"))

    def test_buying(self):
        db = self.save(coins=20)
        with db:
            sim.start(db, market.POTION, "Wizard")
        sim.advance(db, START+market.TRIP_MINUTES)
        a = profile(db, "Wizard")
        self.assertEqual((a["potions"], a["coins"]), (1, 12))
        self.assertEqual(context(db, "Wizard")["Carrying"], ["You have 1 healing potion."])

    def test_calm_people_hear_little_of_it(self):
        db = self.save(coins=3)
        self.assertNotIn("potion", json.dumps([agent.impossible(db, "Wizard"), context(db, "Wizard")]))
        with db:
            change(db, "Wizard", fear=60)
        self.assertIn("a healing potion (8)", context(db, "Wizard")["Coins"][0])

    def test_old_and_new_games(self):
        import sqlite3, tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "game.sqlite3"
            world.init(path)
            db = sqlite3.connect(path)
            self.assertEqual({profile(db, n)["potions"] for n in NAMES}, {potion.START})
            with db:
                db.execute("UPDATE characters SET profile=json_remove(profile,'$.potions')")
            world.init(path)
            self.assertEqual({profile(db, n)["potions"] for n in NAMES}, {0})
            self.assertTrue(all("fear" in c and "potions" in c for c in sim.overview(db)["characters"]))
            db.close()


if __name__ == "__main__":
    unittest.main()
