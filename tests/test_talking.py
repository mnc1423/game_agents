import sqlite3
import unittest

from models import agent
from lab.awareness import stage, change, talk_saves, START
from simulation import activities as sim
from simulation.talking import chat, partners, MAX_LINES
from simulation.memory import memory_text, recall, warmth
from simulation.perception import perspective


class Script:
    def __init__(self, stop=3, fail=0):
        self.stop, self.fail = stop, fail

    def __call__(self, db, actor):
        options = agent.options(db, actor)
        key = next((k for k in options if k.startswith("talk@")), "stay" if "stay" in options else "wait")
        _, kind, place = options[key]
        return dict(choice=key, kind=kind, place=place, thought="My pick", say="Waiting")

    def turn(self, db, actor, other, lines, choices, reason=""):
        self.reasons = getattr(self, "reasons", []) + [(actor, reason)]
        i = len(lines)+1
        if i == self.fail:
            return None
        assert all("secret" not in words for _, words in lines)
        plain = [c for c in choices if not c.startswith("invite:")]
        choice = plain[-1] if i == self.stop else choices[0]
        return dict(thought="secret "+actor, choice=choice, say="Hello"*i,
                    feeling="same" if i == 1 else "closer" if actor == "Wizard" else "further")


class Talking(unittest.TestCase):
    def setUp(self):
        self.db = stage("Wizard", loneliness=8)
        self.addCleanup(self.db.close)
        with self.db:
            change(self.db, "Knight", location="camp", loneliness=30)
            change(self.db, "Cleric", location="camp")

    def run_chat(self, **args):
        with self.db:
            return chat(self.db, "Wizard", "Knight", Script(**args))

    def minute(self, elapsed):
        with self.db:
            self.db.execute("UPDATE meta SET value=? WHERE key='minute'", (str(START+elapsed),))

    def test_chat(self):
        db = self.db
        result = self.run_chat()
        self.assertEqual(result["effects"], {"Wizard": 2, "Knight": -2})
        self.assertEqual(result["lines"][-1]["choice"], "end")
        notes = list(db.execute("SELECT actor,target,note FROM journal ORDER BY id"))
        self.assertEqual(notes[0], ("Wizard", "Knight", 'Day 4 09:00 · Wizard to Knight · "Hello"'))
        self.assertEqual([perspective(db, n).attributes["loneliness"] for n in ("Wizard", "Knight")], [0, 20])
        for n, words in (("Wizard", "HelloHello"), ("Knight", "HelloHelloHello"), ("Cleric", "")):
            e, = recall(db, n, START)
            self.assertEqual(e.fact.split('"')[1] if words else e.fact, words or "Wizard talked with Knight")
            self.assertNotIn("secret", str(agent.context(db, n)))
            self.assertEqual(" said: " in memory_text(n, e), bool(words))
        self.assertFalse(recall(db, "Ranger", START))
        self.assertEqual(sim.overview(db)["characters"][0]["line"], "HelloHelloHello")
        self.assertEqual({c["name"]: c["chatting"] for c in sim.overview(db)["characters"] if c["chatting"]}, {"Wizard": "Knight", "Knight": "Wizard"})
        self.minute(10)
        self.assertNotEqual(sim.overview(db)["characters"][0]["line"], "HelloHelloHello")
        self.assertFalse(any(c["chatting"] for c in sim.overview(db)["characters"]))
        self.minute(119)
        self.assertEqual(partners(db, "Wizard"), ["Cleric"])
        with self.assertRaises(ValueError):
            self.run_chat()
        self.minute(120)
        self.assertEqual(partners(db, "Wizard"), ["Knight", "Cleric"])

    def test_reason_stays_private(self):
        mind = Script(stop=4)
        with self.db:
            chat(self.db, "Wizard", "Knight", mind, "I miss him")
        self.assertEqual(mind.reasons, [("Wizard", "I miss him"), ("Knight", "")] * 2)

    def test_outcome_is_remembered(self):
        train = "train@training ground"
        for choices, mine, theirs in (
                (["talk", "talk", "end"], "You agreed on no plans.", "You agreed on no plans."),
                (["invite:"+train, "accept:"+train], "You agreed to train together.", "You agreed to train together."),
                (["invite:"+train, "refuse:"+train, "end"], "Knight turned down your offer to train together.",
                 "You turned down Wizard's offer to train together.")):
            db = stage("Wizard")
            self.addCleanup(db.close)
            with db:
                change(db, "Knight", location="camp")
                chat(db, "Wizard", "Knight", self.plan(choices))
            for name, outcome in (("Wizard", mine), ("Knight", theirs)):
                self.assertTrue(memory_text(name, recall(db, name, START)[0]).endswith(outcome))

    def test_decline(self):
        result = self.run_chat(stop=2)
        self.assertTrue(result["declined"])
        self.assertEqual(result["effects"], {})
        self.assertEqual(warmth(self.db, "Wizard", START)["Knight"], -1)
        self.assertFalse(warmth(self.db, "Knight", START))
        seen, = recall(self.db, "Cleric", START)
        self.assertEqual((seen.kind, seen.source), ("refused", "seen"))
        self.assertNotIn("Hello", seen.fact)
        self.assertIn("Wizard", partners(self.db, "Knight"))
        self.minute(359)
        self.assertNotIn("Knight", partners(self.db, "Wizard"))
        self.minute(360)
        self.assertIn("Knight", partners(self.db, "Wizard"))

    def test_limit(self):
        for i in range(6):
            self.minute(i*120)
            result = self.run_chat(stop=99)
            self.assertEqual(len(result["lines"]), MAX_LINES)
            self.assertEqual(result["lines"][-1]["choice"], "end")
        self.minute(1439)
        self.assertFalse(partners(self.db, "Wizard"))
        self.minute(1440)
        self.assertIn("Knight", partners(self.db, "Wizard"))

    def test_failure(self):
        self.assertIsNone(self.run_chat(fail=2))
        self.assertFalse(recall(self.db, "Wizard", START))
        self.assertFalse(list(self.db.execute("SELECT * FROM journal")))
        result = self.run_chat(stop=5, fail=4)
        self.assertEqual(len(result["lines"]), 3)
        self.assertFalse(result["declined"])

    def test_bounds(self):
        self.db.execute("UPDATE relations SET bond=json_set(bond,'$.friendship', CASE WHEN source='Wizard' THEN 100 ELSE 0 END)")
        self.assertEqual(self.run_chat()["effects"], {"Wizard":0, "Knight":0})

    def test_case_remembers_the_past(self):
        for doing in ("Nothing", "Studying", "Training"):
            for db in talk_saves("Wizard", "Knight", "Betrayer", doing, "Never", False):
                self.addCleanup(db.close)
                self.assertEqual(agent.context(db, "Wizard")["Memories"], ["Knight betrayed you 2 days ago."])

    def test_sleep(self):
        with self.db:
            change(self.db, "Knight", fatigue=80)
            sim.start(self.db, "sleep", "Knight", "camp")
        self.assertNotIn("Knight", partners(self.db, "Wizard"))

    def test_review(self):
        alone, db = talk_saves("Wizard", "Knight", "Betrayer", "Nothing", "Never", False)
        alone.close()
        self.addCleanup(db.close)
        with db:
            sim.start(db, "study", "Wizard", "library")
            db.execute("UPDATE meta SET value='1' WHERE key='autonomous'")
            sim.start(db, "study", "Knight", "library")
        self.assertIn("studying", agent.options(db, "Wizard")["talk@Knight"][0])
        sim.advance(db, START+10, Script())
        self.assertEqual(db.execute("SELECT kind FROM events WHERE actor='Wizard' AND done=0").fetchone(), ("study",))
        self.assertTrue(any(e.kind == "talked" for e in recall(db, "Wizard", START+10)))

    def test_slicing(self):
        self.slices(Script)

    def test_slicing_with_plans(self):
        class Inviter(Script):
            def turn(self, db, actor, other, lines, choices, reason=""):
                choice = next((c for c in choices if c.startswith("accept:")), choices[-1])
                return dict(thought="why", choice=choice, say=f"Line {len(lines)}", feeling="same")
        self.slices(Inviter)
        self.assertTrue(list(self.db.execute("SELECT * FROM events WHERE target IS NOT NULL AND done=1")))

    def slices(self, Mind):
        db = self.db
        copy = sqlite3.connect(":memory:")
        self.addCleanup(copy.close)
        db.backup(copy)
        for save in (db, copy):
            with save:
                sim.set_auto(save, True, Mind())
                sim.set_auto(save, False)
                sim.set_auto(save, True, Mind())
        sim.advance(db, START+260, Mind())
        for i in range(1, 261):
            sim.advance(copy, START+i, Mind())
        for table in ("characters", "relations", "events", "observations", "meta", "journal"):
            fields = "id, actor, target, note" if table == "journal" else "*"
            query = f"SELECT {fields} FROM {table} ORDER BY rowid"
            self.assertEqual(list(db.execute(query)), list(copy.execute(query)))

    def plan(self, choices):
        """Play a chat by fixed choices, checking each was offered."""
        class Planned(Script):
            def turn(self, db, actor, other, lines, offered, reason=""):
                self.offered = getattr(self, "offered", []) + [offered]
                pick = choices[len(lines)]
                assert pick in offered, (pick, offered)
                return dict(thought="why "+actor, choice=pick, say=f"{actor} {len(lines)}", feeling="same")
        return Planned()

    def test_do_together(self):
        db, train = self.db, "train@training ground"
        with db:
            sim.start(db, "study", "Knight", "library")
            change(db, "Knight", location="camp")
            mind = self.plan(["invite:"+train, "accept:"+train])
            self.assertTrue(sim.talk(db, "Wizard", "Knight", mind, ""))
        self.assertEqual(mind.offered[1], ["accept:"+train, "later:"+train, "refuse:"+train, "leave:"+train])
        rows = list(db.execute("SELECT actor,target,kind,location,minute FROM events WHERE done=0 ORDER BY seq"))
        self.assertEqual(rows, [("Wizard","Knight","train","training ground",START+120), ("Knight","Wizard","train","training ground",START+120)])
        self.assertEqual(agent.context(db, "Knight")["Decision"],
                         ["You chose training at the training ground together with Wizard. Your reason: why Knight"])
        sim.advance(db, START+120)
        for name, other in (("Wizard", "Knight"), ("Knight", "Wizard")):
            texts = [memory_text(name, e) for e in recall(db, name, START+120)]
            self.assertIn(f"You trained with {other} just now.", texts)
            self.assertFalse([t for t in texts if "spent time" in t])

    def test_quitting_is_not_together(self):
        db, study = self.db, "study@library"
        with db:
            sim.talk(db, "Wizard", "Knight", self.plan(["invite:"+study, "accept:"+study]), "")
            db.execute("UPDATE meta SET value=? WHERE key='minute'", (str(START+60),))
            sim.finish(db, sim.current(db, "Knight"), START+60, "left")
        sim.advance(db, START+120)
        self.assertFalse([e for e in recall(db, "Wizard", START+120) if e.kind == "study"])

    def test_refuse_plan(self):
        rest = "rest@inn"
        mind = self.plan(["talk", "invite:"+rest, "refuse:"+rest, "talk", "end"])
        with self.db:
            change(self.db, "Knight", fatigue=30)
            self.assertFalse(sim.talk(self.db, "Wizard", "Knight", mind, ""))
        self.assertFalse([c for offered in mind.offered[3:] for c in offered if ":" in c])

    def test_no_can_be_the_last_word(self):
        study = "study@library"
        mind = self.plan(["invite:"+study, "leave:"+study])
        with self.db:
            result = chat(self.db, "Wizard", "Knight", mind)
        # Remembered like any other no.
        self.assertEqual([line["choice"] for line in result["lines"]], ["invite:"+study, "refuse:"+study])
        self.assertEqual((result["plan"], result["declined"]), (None, False))
        self.assertIn("turned down your offer to study together", " ".join(memory_text("Wizard", e) for e in recall(self.db, "Wizard", START)))

    def test_later_ends_the_chat(self):
        mind = self.plan(["invite:study@library", "later:study@library"])
        with self.db:
            self.assertEqual(len(chat(self.db, "Wizard", "Knight", mind)["lines"]), 2)

    def test_too_tired_to_accept(self):
        train = "train@training ground"
        with self.db:
            change(self.db, "Knight", fatigue=65)
            mind = self.plan(["invite:"+train, "refuse:"+train, "end"])
            self.assertFalse(sim.talk(self.db, "Wizard", "Knight", mind, ""))
        self.assertEqual(mind.offered[1], ["later:"+train, "refuse:"+train, "leave:"+train])

    def test_tired_after_stopping(self):
        db = self.db
        with db:
            change(db, "Knight", fatigue=59, energy=60)
            sim.start(db, "train", "Knight", "training ground")
            db.execute("UPDATE meta SET value=? WHERE key='minute'", (str(START+110),))
        self.assertNotIn("study@library", agent.options(db, "Knight"))
        self.assertIn("rest@inn", agent.options(db, "Knight"))

    def test_without_mind(self):
        with self.db:
            sim.set_auto(self.db, True)
        sim.advance(self.db, START+300)
        self.assertTrue(list(self.db.execute("SELECT * FROM observations WHERE kind='talked'")))
