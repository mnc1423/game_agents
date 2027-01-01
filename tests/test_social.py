import sqlite3
import unittest
from unittest.mock import Mock, patch

from lab.awareness import NAMES, START, change, stage
from simulation import activities as sim, goals, plans, social
from simulation.events import Event
from simulation.knowledge import news
from simulation.perception import perspective, record
from simulation.talking import CHATS_PER_DAY, chat


class Social(unittest.TestCase):
    def save(self, **attrs):
        db = stage("Cleric", **attrs)
        self.addCleanup(db.close)
        with db:
            change(db, "Knight", location="camp")
        return db

    def test_invitation(self):
        db = self.save()
        def reply(plan):
            choices = [verb+":"+plan for verb in ("accept", "later", "refuse")]
            return social.turn(db, "Knight", "Cleric", [("Cleric", "Join me?")], choices)["choice"]

        train = "train@training ground"
        db.execute("""UPDATE relations SET bond=json_set(bond,'$.trust',95,'$.friendship',95)
                      WHERE source='Knight' AND target='Cleric'""")
        self.assertEqual(reply(train), "accept:"+train)
        self.assertEqual(reply("rest@camp"), "refuse:rest@camp")
        change(db, "Knight", fatigue=90)
        self.assertEqual(reply(train), "refuse:"+train)
        change(db, "Knight", fatigue=0)
        db.execute("UPDATE relations SET bond=json_set(bond,'$.resentment',90) WHERE source='Knight'")
        self.assertEqual(reply(train), "refuse:"+train)

    def test_pride(self):
        db = self.save()
        for pride, expected in ((0, "accept:tend"), (100, "refuse:tend")):
            change(db, "Knight", health=50, pride=pride)
            reply = social.turn(db, "Knight", "Cleric", [], ["accept:tend", "refuse:tend"])
            self.assertEqual(reply["choice"], expected)

    def test_visible_help(self):
        db = self.save(compassion=95)
        with db:
            change(db, "Knight", health=45)
            change(db, "Wizard", health=20)
            db.execute("UPDATE meta SET value='1' WHERE key='autonomous'")
            goals.later(db, "Cleric", START)
            plans.put(db, "Cleric", dict(day=START//1440))
            sim.choose_next(db, "Cleric")
        note, = db.execute("SELECT note FROM journal ORDER BY id LIMIT 1").fetchone()
        self.assertIn("offer Knight help", note)
        self.assertFalse(db.execute("SELECT 1 FROM journal WHERE target='Wizard'").fetchone())

    def test_help_after_a_chat(self):
        db = self.save()
        with db:
            chat(db, "Cleric", "Knight", social)
            change(db, "Knight", health=30)
        found = [s.kind for s in social.scores(db, perspective(db, "Cleric"))]
        self.assertEqual(found, ["tend@Knight", "bring@Knight", "fetch@Knight"])

    def test_help_after_a_busy_day(self):
        db = self.save()
        with db:
            for i in range(CHATS_PER_DAY):
                record(db, Event(f"chat:{i}", START-300-i, "talked", "Cleric", "camp", "Knight"))
            change(db, "Knight", health=30)
        found = [s.kind for s in social.scores(db, perspective(db, "Cleric"))]
        self.assertEqual(found, ["tend@Knight", "bring@Knight", "fetch@Knight"])

    def test_rest_before_company(self):
        db = self.save(fatigue=90, loneliness=100, sociability=100, compassion=100)
        with db:
            change(db, "Knight", health=40)
            db.execute("UPDATE meta SET value='1' WHERE key='autonomous'")
            sim.choose_next(db, "Cleric")
        self.assertEqual(sim.current(db, "Cleric").kind, "rest")

    def test_private_state(self):
        db = self.save()
        def decision():
            view = perspective(db, "Cleric")
            return social.scores(db, view), social.turn(db, "Cleric", "Knight", [], ["talk", "invite:study@library"])
        before = decision()
        change(db, "Knight", pain=39, hunger=59, health=71, anger=90)
        db.execute("UPDATE relations SET bond=json_set(bond,'$.resentment',100) WHERE source='Knight'")
        self.assertEqual(before, decision())

    def test_voices(self):
        for speaker in NAMES:
            with self.subTest(speaker=speaker):
                db = self.save()
                for name in NAMES:
                    change(db, name, location="camp")
                listener, a, b = [n for n in NAMES if n != speaker]
                record(db, Event("news", START, "rescued", a, "camp", b))
                key, = news(db, speaker, listener, START)
                for choice in ("talk", "decline", "end", "invite:study@library", "accept:study@library",
                               "later:study@library", "refuse:study@library", "help:tend", "help:feed", f"tell:{key}"):
                    reply = social.turn(db, speaker, listener, [], [choice])
                    self.assertEqual(reply["choice"], choice)
                    self.assertIn(reply["feeling"], ("closer", "same", "further"))
                    self.assertTrue(reply["say"] and reply["thought"])
                    if choice.startswith("tell:"):
                        self.assertIn(f"{a} was rescued by {b}", reply["say"])

    def test_model_and_manual(self):
        for auto, model in ((False, None), (True, Mock(return_value=None)),
                            (True, Mock(return_value=dict(kind=None, choice="wait", thought="Wait", say="Hmm")))):
            db = self.save(loneliness=100)
            with db, patch.object(social, "scores", side_effect=AssertionError):
                goals.later(db, "Cleric", START)
                plans.put(db, "Cleric", dict(day=START//1440))
                db.execute("UPDATE meta SET value=? WHERE key='autonomous'", (str(int(auto)),))
                sim.choose_next(db, "Cleric", model)
            if model:
                model.assert_called_once_with(db, "Cleric")
            kind, = db.execute("SELECT kind FROM events WHERE done=0").fetchone()
            self.assertEqual(kind, "idle" if model and model.return_value else "study")

    def village(self):
        db = self.save()
        with db:
            for name in NAMES:
                change(db, name, location="camp")
            sim.set_auto(db, True)
        return db

    def test_seed_and_restart(self):
        first, second = self.village(), self.village()
        sim.advance(first, START+1440)
        sim.advance(second, START+720)
        restarted = sqlite3.connect(":memory:")
        self.addCleanup(restarted.close)
        second.backup(restarted)
        sim.advance(restarted, START+1440)
        sim.advance(second, START+1440)
        for table in ("characters", "relations", "meta", "events", "observations", "journal"):
            fields = "id, actor, target, note" if table == "journal" else "*"
            query = f"SELECT {fields} FROM {table} ORDER BY rowid"
            expected = list(first.execute(query))
            for db in (second, restarted):
                self.assertEqual(expected, list(db.execute(query)), table)

    def test_five_days(self):
        db = self.village()
        sim.advance(db, START+5*1440)
        chats = list(db.execute("""SELECT observer,minute,fact FROM observations
                                   WHERE source='self' AND kind='talked' ORDER BY minute"""))
        self.assertEqual({(m-START)//1440 for _, m, _ in chats if m < START+5*1440}, set(range(5)))
        self.assertTrue(any("turned down" in fact for _, _, fact in chats))
        # Asking for or offering help is allowed after the last chat of the day.
        chats = [c for c in chats if " help" not in c[2]]
        for name, minute, _ in chats:
            count = sum(n == name and minute-1440 < m <= minute for n, m, _ in chats)
            self.assertLessEqual(count, CHATS_PER_DAY)
        bonds = [f for f, in db.execute("SELECT json_extract(bond,'$.friendship') FROM relations")]
        self.assertTrue(0 < min(bonds) < 50 < max(bonds) < 100)
