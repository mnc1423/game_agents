import json
import sqlite3
import unittest
from unittest.mock import patch

import agent
import dashboard
import prompts
from awareness import change, situation_saves, stage, state_saves
from simulation import activities as sim
from simulation.perception import nearby

BETRAYER = ["Wizard", 0, "Knight", "Betrayer", "library"]


def scripted(db, actor):
    """A stand-in mind: a fixed function of what the NPC can do and see."""
    offered = agent.options(db, actor)
    minute = sim.Clock(db).minute
    key = sorted(offered)[(minute//10 + len(nearby(db, offered[min(offered)][2])) + len(actor)) % len(offered)]
    _, kind, place = offered[key]
    return dict(choice=key, kind=kind, place=place, thought=f"I pick {key}.", say="As I like.")


class Agent(unittest.TestCase):
    def save(self, *args, **kwargs):
        db = stage(*args, **kwargs)
        self.addCleanup(db.close)
        return db

    def test_options(self):
        self.assertEqual(set(agent.options(self.save("Wizard"), "Wizard")), {"study@library", "train@training ground", "wait"})
        hurt = agent.options(self.save("Wizard", health=10), "Wizard")
        self.assertEqual(set(hurt), {"study@library", "rest@camp", "rest@inn", "wait"})
        for case in (["Already there", True, 0], ["Walks in later", True, 0]):
            alone, db, _ = situation_saves(*BETRAYER, *case, decided=False)
            self.addCleanup(alone.close)
            self.addCleanup(db.close)
            offered = agent.options(db, "Wizard")
            self.assertIn("Knight, whom you resent", offered.get("stay", offered.get("study@library"))[0])
            self.assertEqual("stay" in offered, case[0] == "Walks in later")

    def test_carry_out(self):
        db = self.save("Wizard")
        pick = dict(choice="train@training ground", kind="train", place="training ground", thought="I must.", say="Onward.")
        with db:
            sim.choose_next(db, "Wizard", lambda *_: pick)
        wizard = sim.overview(db)["characters"][0]
        self.assertEqual((wizard["activity"]["kind"], wizard["reason"], wizard["line"]), ("train", "I must.", "Onward."))
        self.assertIn("Your reason: I must.", agent.context(db, "Wizard")["Decision"][0])

    def test_wait(self):
        db = self.save("Wizard")
        with db:
            sim.choose_next(db, "Wizard", lambda *_: dict(choice="wait", kind=None, place="camp", thought="Later.", say="Hm."))
        wizard = sim.overview(db)["characters"][0]
        self.assertEqual((wizard["activity"], wizard["line"]), (None, "Hm."))

    def test_stay_or_leave(self):
        for choice, kind, place in (("stay", "study", "library"), ("rest@inn", "rest", "inn")):
            alone, db, _ = situation_saves(*BETRAYER, "Walks in later", True, 0, decided=False)
            self.addCleanup(alone.close)
            self.addCleanup(db.close)
            with db:
                change(db, "Wizard", fatigue=10)
            sim.advance(db, sim.Clock(db).minute+5, lambda *_: dict(choice=choice, kind=kind, place=place, thought="So.", say="So."))
            wizard = sim.overview(db)["characters"][0]
            self.assertEqual((wizard["activity"]["kind"], wizard["location"]), (kind, place))

    def test_slicing(self):
        db = self.save("Wizard")
        with db:
            sim.set_auto(db, True, scripted)
        copy = sqlite3.connect(":memory:")
        self.addCleanup(copy.close)
        db.backup(copy)
        start = sim.Clock(db).minute
        sim.advance(db, start+2000, scripted)
        for minute in range(start+7, start+2000, 7):
            sim.advance(copy, minute, scripted)
        sim.advance(copy, start+2000, scripted)
        for table in ("characters", "relations", "events", "observations", "meta"):
            query = f"SELECT * FROM {table} ORDER BY rowid"
            self.assertEqual(list(copy.execute(query)), list(db.execute(query)))

    def test_hurt_heals(self):
        db = self.save("Wizard", health=10)
        with db:
            sim.choose_next(db, "Wizard")
        sim.advance(db, sim.Clock(db).minute+240)
        self.assertEqual(json.loads(db.execute("SELECT profile FROM characters WHERE name='Wizard'").fetchone()[0])["health"], 20)

    def test_mind(self):
        class Reply:
            __enter__ = lambda self: self
            __exit__ = lambda *_: None
            def __init__(self, content):
                self.content = content
            def read(self):
                return json.dumps({"choices": [{"message": {"content": self.content}}]}).encode()

        good = json.dumps(dict(thought="Magic waits.", choice="study@library", say="To the books."))
        db = self.save("Wizard")
        mind = agent.Mind("m", "http://x/v1")
        with patch("agent.urlopen", side_effect=[Reply(""), Reply(good)]) as call:
            pick = mind(db, "Wizard")
        self.assertEqual((pick["kind"], pick["place"], mind.calls, mind.failed), ("study", "library", 2, False))
        sent = json.loads(call.call_args[0][0].data)
        self.assertEqual(set(sent["response_format"]["json_schema"]["schema"]["properties"]["choice"]["enum"]),
                         set(agent.options(db, "Wizard")))
        cheat = json.dumps(dict(thought="", choice="fly@moon", say=""))
        with patch("agent.urlopen", side_effect=[Reply(cheat), Reply(cheat)]) as call:
            with db:
                sim.choose_next(db, "Wizard", mind)
            self.assertIsNone(mind(db, "Wizard"))
            self.assertEqual(call.call_count, 2)
        self.assertTrue(mind.failed)
        self.assertEqual(sim.overview(db)["characters"][0]["activity"]["kind"], "study")

    def test_unknown_mind(self):
        for key in ("none", 5, []):
            with self.assertRaisesRegex(ValueError, "Model unavailable"):
                dashboard.simulate("/sim/advance", {"minutes": 30, "mind": key})

    def test_wording(self):
        self.assertEqual(prompts.ORIGINAL.keys(), prompts.NEUTRAL.keys())
        for wording in (prompts.ORIGINAL, prompts.NEUTRAL):
            with patch("prompts.WORDING", wording):
                offered = agent.options(self.save("Wizard", health=10), "Wizard")
            self.assertIn(wording["rest"], offered["rest@camp"][0])
            self.assertIn(wording["wait"].format(place="at camp"), offered["wait"][0])
