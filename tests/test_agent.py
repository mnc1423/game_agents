import json
import sqlite3
import unittest
from unittest.mock import patch

from models import agent
import dashboard
from characters import prompts
from lab.awareness import change, situation_saves, stage
from simulation import activities as sim
from simulation.perception import nearby

BETRAYER = ["Wizard", 0, "Knight", "Betrayer", "library"]


def scripted(db, actor):
    """A stand-in mind: a fixed function of what the NPC can do and see."""
    offered = agent.options(db, actor)
    offered = {k: v for k, v in offered.items() if v[1] != "talk"}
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
        self.assertEqual(set(agent.options(self.save("Wizard"), "Wizard")), {"study@library", "train@training ground", "gather@forest", "work@inn", "wait",
                                                                                "buy food@town", "buy bandages@town", "buy medicine@town", "buy potion@town",
                                                                                "play dice@inn", "make music@camp", "fish@river", "swim@waterfall"})
        hurt = agent.options(self.save("Wizard", health=10), "Wizard")
        self.assertEqual(set(hurt), {"study@library", "rest@camp", "rest@inn", "wait", "play dice@inn", "make music@camp"})
        for case in (["Already there", True, 0], ["Walks in later", True, 0]):
            alone, db, _ = situation_saves(*BETRAYER, *case, decided=False)
            self.addCleanup(alone.close)
            self.addCleanup(db.close)
            offered = agent.options(db, "Wizard")
            self.assertIn("Knight, whom you resent", offered.get("stay", offered.get("study@library"))[0])
            self.assertEqual("stay" in offered, case[0] == "Walks in later")

    def test_impossible(self):
        self.assertEqual(agent.impossible(self.save("Knight", fatigue=20), "Knight"), [])
        self.assertEqual(agent.impossible(self.save("Knight", fatigue=60), "Knight"),
                         ["train: you are too tired or hurt until you rest"])
        fresh = self.save("Knight", fatigue=0, sleepiness=0, energy=100, pain=0, health=100)
        self.assertEqual(agent.impossible(fresh, "Knight"), ["rest: you are already fully rested"])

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
        self.assertEqual(json.loads(db.execute("SELECT profile FROM characters WHERE name='Wizard'").fetchone()[0])["health"], 12)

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
        with patch("models.agent.urlopen", side_effect=[Reply(""), Reply(good)]) as call:
            pick = mind(db, "Wizard")
        self.assertEqual((pick["kind"], pick["place"], mind.calls, mind.failed), ("study", "library", 2, False))
        sent = json.loads(call.call_args[0][0].data)
        self.assertEqual(set(sent["response_format"]["json_schema"]["schema"]["properties"]["choice"]["enum"]),
                         set(agent.options(db, "Wizard")))
        # The model writes in this order: what it does, then why.
        self.assertEqual(list(sent["response_format"]["json_schema"]["schema"]["properties"]), ["choice", "thought", "say"])
        system = sent["messages"][0]["content"]
        self.assertLess(system.index("choice: "), system.index("thought: "))
        answer = dict(thought=" Private. ", say=" Hello. ", choice="talk", feeling="same")
        with patch("models.agent.urlopen", side_effect=[Reply(json.dumps(dict(answer, say=" "))), Reply(json.dumps(answer))]) as call:
            reply = mind.turn(db, "Wizard", "Knight", [("Knight", "Ranger!")], ["talk", "decline"])
        self.assertEqual((reply["say"], reply["thought"], call.call_count), ("Hello.", "Private.", 2))
        sent = json.loads(call.call_args[0][0].data)
        self.assertIn('Knight: "Ranger!"', sent["messages"][1]["content"])
        self.assertIn("This is line 2 of at most 6.", sent["messages"][1]["content"])
        # Their own line again, word for word, is asked for once more. Someone else's line is not theirs.
        again = Reply(json.dumps(dict(answer, say="hello")))
        for lines, calls in (([("Wizard", "Hello."), ("Knight", "Ranger!")], 2), ([("Knight", "Hello.")], 1)):
            with patch("models.agent.urlopen", side_effect=[again, Reply(json.dumps(dict(answer, say="Still here.")))]) as call:
                said = mind.turn(db, "Wizard", "Knight", lines, ["talk", "end"])["say"]
            self.assertEqual((said, call.call_count), ("Still here." if calls == 2 else "hello", calls))
        self.assertIn("Decision:", sent["messages"][0]["content"])
        self.assertEqual(sent["max_tokens"], 180)
        db.execute("UPDATE characters SET profile=json_set(profile,'$.location','camp') WHERE name='Knight'")
        self.assertEqual(agent.options(db, "Wizard")["talk@Knight"], ("talk with Knight, who is here", "talk", "camp"))
        with patch("models.agent.urlopen", return_value=Reply(json.dumps(answer))) as call:
            mind.turn(db, "Knight", "Wizard", [("Wizard", reply["say"])], ["talk", "decline"])
        messages = json.loads(call.call_args[0][0].data)["messages"]
        self.assertNotIn("Private.", str(messages))
        self.assertIn('Wizard: "Hello."', messages[1]["content"])
        cheat = json.dumps(dict(thought="", choice="fly@moon", say=""))
        with patch("models.agent.urlopen", side_effect=[Reply(cheat), Reply(cheat)]) as call:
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
            with patch("characters.prompts.WORDING", wording):
                offered = agent.options(self.save("Wizard", health=10), "Wizard")
            self.assertIn(wording["rest"], offered["rest@camp"][0])
            self.assertIn(wording["wait"].format(place="at camp"), offered["wait"][0])
