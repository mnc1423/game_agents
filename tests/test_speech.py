import json
import unittest
from unittest.mock import patch

from characters import speech
from lab.awareness import START, situation_saves, stage, state_saves
from lab.scenarios import hear
from simulation.events import Event
from simulation.perception import record

BETRAYER = ["Wizard", 0, "Knight", "Betrayer", "library", "Already there"]


class Speech(unittest.TestCase):
    def layers(self, *case):
        alone, db, _ = situation_saves(*case)
        self.addCleanup(alone.close)
        self.addCleanup(db.close)
        return speech.context(db, case[0])

    def test_state(self):
        before, after = state_saves("Wizard", fatigue=80, energy=20, sadness=90, confidence=10)
        self.addCleanup(before.close)
        self.addCleanup(after.close)
        calm, now = (speech.context(db, "Wizard") for db in (before, after))
        self.assertEqual((calm["Feelings"], calm["Body"], calm["Outlook"]), (["calm"], ["rested and well"], ["steady"]))
        self.assertEqual((now["Feelings"], now["Body"], now["Outlook"]), (["very sad"], ["very tired"], ["low confidence"]))
        self.assertEqual(calm["Personality"], now["Personality"])

    def test_situation(self):
        layers = self.layers(*BETRAYER, True, 3)
        self.assertIn("You last saw Knight at the library 3 hours ago.", layers["Situation"])
        self.assertEqual(layers["Memories"], ["Knight betrayed you 2 days ago."])
        self.assertIn("to keep away from Knight", layers["Decision"][0])

    def test_unseen_is_unknown(self):
        alone, db, _ = situation_saves(*BETRAYER[:3], "Neutral", "training ground", "Already there", False, 0)
        self.addCleanup(alone.close)
        self.addCleanup(db.close)
        layers = speech.context(db, "Wizard")
        self.assertIn("You do not know where Knight is.", layers.pop("Not known"))
        self.assertIn("Knight is a party companion. Nothing between you comes to mind.", layers.pop("Party"))
        self.assertNotIn("Knight", json.dumps(layers))

    def test_private_memory(self):
        alone, db, _ = situation_saves(*BETRAYER, True, 0)
        self.addCleanup(alone.close)
        self.addCleanup(db.close)
        self.assertEqual(speech.context(db, "Knight")["Memories"], ["You betrayed Wizard 2 days ago."])
        self.assertNotIn("betrayed", json.dumps(speech.context(db, "Cleric")))

    def test_learned(self):
        db = stage("Wizard")
        self.addCleanup(db.close)
        db.execute("UPDATE characters SET profile=json_set(profile,'$.caution',45) WHERE name='Wizard'")
        self.assertIn("more caution than you used to have", speech.context(db, "Wizard")["Personality"])

    def test_causes(self):
        db = stage("Wizard", anger=60, sadness=30, loneliness=50)
        self.addCleanup(db.close)
        with db:
            db.execute("UPDATE relations SET bond=json_set(bond,'$.resentment',60) WHERE source='Wizard' AND target='Knight'")
            record(db, Event("x", START-120, "betrayed", "Wizard", "camp", "Knight"))
        layers = speech.context(db, "Wizard")
        self.assertEqual(layers["Feelings"], ["angry and a little sad since Knight betrayed you 2 hours ago", "lonely"])
        self.assertEqual(layers["People"], ["You resent Knight, who betrayed you 2 hours ago."])
        db.execute("UPDATE meta SET value=? WHERE key='minute'", (str(START+1440),))
        self.assertEqual(speech.context(db, "Wizard")["Feelings"], ["angry", "a little sad", "lonely"])

    def test_today(self):
        db = stage("Wizard")
        self.addCleanup(db.close)
        self.assertEqual(speech.context(db, "Wizard")["Today"], [])
        rows = [("rest",0,240,None),("study",240,360,None),("study",360,480,None),("idle",480,490,None),("idle",490,520,None),("train",520,640,"Knight")]
        with db:
            for kind, start, end, partner in rows:
                db.execute("INSERT INTO events(event_id,minute,kind,actor,location,target,done) VALUES (?,?,?,?,?,?,1)",
                           (f"{kind}:Wizard:{START+start}", START+end, kind, "Wizard", "camp", partner))
            db.execute("UPDATE meta SET value=? WHERE key='minute'", (str(START+640),))
        self.assertEqual(speech.context(db, "Wizard")["Today"], ["You woke up 6 hours ago. Since then you studied for 4 hours, "
                         "then stood around doing nothing for 40 minutes, then trained with Knight for 2 hours."])

    def test_every_voice(self):
        self.assertEqual(set(speech.VOICES), set(speech.PROFILES))

    def test_speak(self):
        class Reply:
            __enter__ = lambda self: self
            __exit__ = lambda *_: None
            def read(self):
                return json.dumps({"choices": [{"message": {"content": 'Wizard: "Ranger went home." *sighs*'}}]}).encode()

        def voice(actor, layers):
            return speech.speak("m", actor, layers, "Where is Knight?", base="http://x/v1", token="t")
        with patch("characters.speech.urlopen", return_value=Reply()) as call:
            sides = hear("Situation awareness", BETRAYER + [True, 0], voice)
        self.assertEqual([s["title"] for s in sides], ["Alone", "With them"])
        self.assertEqual(sides[1]["line"], "Ranger went home.")
        self.assertEqual(sides[1]["unknown"], ["Ranger"])
        sent = json.loads(call.call_args[0][0].data)["messages"]
        self.assertIn("Knight betrayed you 2 days ago.", sent[0]["content"])
        self.assertEqual(sent[1]["content"], "Where is Knight?")
