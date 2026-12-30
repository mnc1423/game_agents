import json
import unittest

import world
from lab.awareness import START, change, stage
from models import agent
from simulation import activities as sim, apologies, distance, happenings, reviews, social
from simulation.memory import DAY, memory_text, recall
from simulation.perception import move, perspective
from simulation.events import Event
from simulation.talking import chat
from tests.test_helping import Plan

A, B, C = "Wizard", "Ranger", "Cleric"


class Distance(unittest.TestCase):
    def setUp(self):
        self.db = stage(A)
        self.addCleanup(self.db.close)
        with self.db:
            change(self.db, B, location="camp")

    def slap(self, victim=A, other=B):
        world.apply_change(self.db, world.load(self.db), dict(kind="struck", actor=victim, target=other))

    def repair(self):
        world.apply_change(self.db, world.load(self.db), dict(kind="repair", actor=A, target=B))

    def at(self, elapsed):
        self.db.execute("UPDATE meta SET value=? WHERE key='minute'", (str(START+elapsed),))

    def options(self, name=A):
        return {k: v[0] for k, v in agent.options(self.db, name).items() if k.split("@")[0] in ("distance", "space", "near")}

    def act(self, choice, minute=START):
        distance.act(self.db, A, choice, minute, "why")

    def notes(self, name=A, partner=None):
        return agent.notes(self.db, name, partner)[0]["Keeping away"]

    def go(self, name, place, minute=START):
        move(self.db, perspective(self.db, name), Event(f"look:{name}:{minute}", minute, "look", name, place))

    def test_only_a_hurt_makes_it_possible(self):
        self.assertEqual(self.options(), {})
        self.slap()
        self.assertEqual(set(self.options()), {"distance@Ranger", "space@Ranger"})
        self.assertEqual(self.options(B), {})
        self.assertEqual(self.notes(), [])

    def test_the_decision_outlives_apology_and_mood(self):
        self.slap()
        self.act("distance@Ranger")
        self.assertEqual(self.options().keys(), {"space@Ranger"})
        self.repair()
        change(self.db, A, mood=100, anger=0)
        self.db.execute("UPDATE relations SET bond=json_set(bond,'$.trust',100,'$.friendship',100,'$.resentment',0)")
        self.at(20*DAY)
        self.assertEqual(self.notes(), ["You decided to keep away from Ranger 20 days ago, because they slapped you 20 days ago."])
        self.assertIn("near@Ranger", self.options())
        self.act("near@Ranger", START+20*DAY)
        self.assertEqual((self.notes(), self.options()), ([], {}))
        self.assertIn("slapped you", " ".join(memory_text(A, e) for e in recall(self.db, A, START+20*DAY, 9)))

    def test_no_flip_flop(self):
        self.slap()
        self.act("distance@Ranger")
        with self.assertRaises(ValueError):
            self.act("near@Ranger", START+60)
        self.act("near@Ranger", START+distance.HOLD)
        # The same slap does not start it again, but a new one can.
        self.at(distance.HOLD)
        self.assertEqual(self.options(), {})
        self.slap()
        self.assertIn("distance@Ranger", self.options())

    def test_a_private_decision_stays_private(self):
        self.slap()
        self.act("distance@Ranger")
        for name in (B, C):
            self.assertEqual(self.notes(name), [])
            self.assertNotIn("unwanted", perspective(self.db, name).attributes)

    def test_asking_to_their_face(self):
        self.slap()
        for reply, word in (("accept", "agreed"), ("refuse", "refused")):
            with self.subTest(reply):
                self.db.execute("SAVEPOINT here")
                mind = Plan("space", reply+":space")
                result = chat(self.db, A, B, mind, favor="space")
                self.assertEqual(mind.offered, [["space"], ["accept:space", "refuse:space"]])
                self.assertIsNone(result["plan"])
                self.assertIn(f"they {word}", self.notes()[0])
                self.assertEqual(self.notes(B), [f"Wizard asked you to keep away from them just now and you {word}."])
                self.assertEqual(self.notes(C), [])
                self.assertNotIn("space@Ranger", self.options())
                self.db.execute("ROLLBACK TO here")

    def test_space_can_come_up_in_a_chat_they_started(self):
        self.slap()
        mind = Plan("talk", "space", "accept:space")
        chat(self.db, B, A, mind)
        self.assertIn("space", mind.offered[1])
        self.assertTrue(distance.get(self.db, A, B)["answer"])
        # Being told so in that very chat is not a broken wish.
        self.assertFalse(distance.get(self.db, A, B)["broken"])

    def ask(self):
        self.slap()
        chat(self.db, A, B, Plan("space", "accept:space"), favor="space")

    def test_a_day_of_space_makes_amends(self):
        self.ask()
        distance.hourly(self.db, START+DAY-60)
        self.assertFalse(distance.get(self.db, A, B)["kept"])
        for _ in range(2):
            distance.hourly(self.db, START+DAY)
        self.assertEqual(self.db.execute("SELECT count(*) FROM observations WHERE kind='respected'").fetchone(), (2,))
        item, = apologies.incidents(self.db, B, A, START+DAY)
        self.assertEqual(item.description(A), "slapping Wizard")
        self.assertEqual([a for _, a in item.amends], ["gave the space they asked for to"])
        self.at(DAY)
        self.assertIn("left you alone for a day", self.notes()[0])

    def test_asking_again_only_when_it_did_not_help(self):
        for reply, came, again in (("accept", False, False), ("accept", True, True), ("refuse", False, True)):
            with self.subTest(reply=reply, came=came):
                self.db.execute("SAVEPOINT here")
                self.slap()
                for day in range(distance.MOST):
                    self.at(day*1500)
                    chat(self.db, A, B, Plan("space", reply+":space"), favor="space")
                    if came:
                        self.at(day*1500+240)
                        chat(self.db, B, A, Plan("talk", "talk", "end"))
                    self.at((day+1)*1500)
                    last = day == distance.MOST-1
                    self.assertEqual("space@Ranger" in self.options(), again and not last)
                    if not again:
                        break
                self.db.execute("ROLLBACK TO here")

    def test_coming_over_anyway_is_remembered_once(self):
        self.ask()
        for later in (180, 360):
            self.at(later)
            chat(self.db, B, A, Plan("talk", "talk", "end"))
        self.assertEqual(self.db.execute("SELECT count(*) FROM observations WHERE kind='pressed'").fetchone(), (2,))
        self.assertIn("Ranger came up to you all the same.", self.notes()[0])
        distance.hourly(self.db, START+DAY)
        self.assertFalse(distance.get(self.db, A, B)["kept"])

    def test_a_welcome_apology_does_not_break_it(self):
        self.ask()
        self.at(240)
        chat(self.db, B, A, Plan("apologize", "accept:apology"), apologize=True)
        self.assertFalse(distance.get(self.db, A, B)["broken"])
        self.assertIn(B, distance.active(self.db, A))

    def test_coming_over_themselves_releases_the_other(self):
        self.ask()
        self.at(240)
        self.assertEqual(perspective(self.db, B).attributes["unwanted"], [A])
        chat(self.db, A, B, Plan("talk", "talk", "end"))
        self.assertNotIn("unwanted", perspective(self.db, B).attributes)

    def test_scores_avoid_only_where_they_believe_them_to_be(self):
        self.slap()
        self.act("distance@Ranger")
        def study():
            return next(s for s in sim.options_for(self.db, perspective(self.db, A)) if (s.kind, s.place) == ("study", "library"))
        self.assertNotIn("distance", study().parts)
        self.go(B, "library")
        self.assertEqual(study().parts["distance"], -40)
        # Gone again, but unseen: the belief stays until it is too old.
        self.db.execute("UPDATE characters SET profile=json_set(profile,'$.location','inn') WHERE name=?", (B,))
        self.assertEqual(study().parts["distance"], -40)
        self.at(300)
        self.assertNotIn("distance", study().parts)

    def test_an_invitation_names_who_may_be_there(self):
        change(self.db, C, location="camp")
        change(self.db, A, curiosity=100, knowledge=100, sociability=100)
        self.slap()
        self.act("distance@Ranger")
        choices = ["accept:study@library", "later:study@library", "refuse:study@library", "leave:study@library"]
        lines = [(C, "Shall we study?")]
        def reply():
            return social.turn(self.db, A, C, lines, choices)
        self.assertNotIn("Ranger", reply()["thought"])
        self.go(B, "library")
        self.assertEqual(reply()["thought"], "Ranger may be there.")
        self.assertNotEqual(reply()["choice"], choices[0])
        around = agent.around(perspective(self.db, A), C)
        self.assertEqual(agent.meaning(choices[0], C, False, {}, dict(around=around)).split(" (")[1], "Ranger, whom you are keeping away from, was there just now)")
        # Cleric has no such wish and can still go.
        self.assertNotIn("distance", perspective(self.db, C).attributes)

    def test_arrival_is_a_reason_to_reconsider_even_without_resentment(self):
        self.slap()
        self.act("distance@Ranger")
        self.db.execute("UPDATE relations SET bond=json_set(bond,'$.trust',50,'$.friendship',50,'$.resentment',0)")
        self.db.execute("UPDATE meta SET value='1' WHERE key='autonomous'")
        change(self.db, B, location="inn")
        sim.start(self.db, "study", A, "library")
        self.go(B, "library")
        self.assertEqual(reviews.pending_reason(self.db, A)["kind"], "resent")

    def test_without_a_model_it_starts_and_ends(self):
        self.slap()
        self.db.execute("UPDATE meta SET value='1' WHERE key='autonomous'")
        self.db.commit()
        sim.set_auto(self.db, True)
        self.assertIn(B, distance.active(self.db, A))
        self.repair()
        self.at(DAY)
        distance.settle(self.db, perspective(self.db, A))
        self.assertIn(B, distance.active(self.db, A))
        self.db.execute("UPDATE relations SET bond=json_set(bond,'$.resentment',0)")
        distance.settle(self.db, perspective(self.db, A))
        self.assertEqual(distance.active(self.db, A), {})

    def test_quarrel(self):
        with self.db:
            happenings.trigger(self.db, "quarrel")
        rows = self.db.execute("SELECT subject,other FROM observations WHERE kind='struck'").fetchall()
        self.assertEqual(len(rows), 2)
        for name, place in ((B, "inn"), (C, "library"), ("Knight", "forest")):
            change(self.db, name, location=place)
        with self.assertRaises(ValueError):
            happenings.trigger(self.db, "quarrel")

    def test_it_survives_a_restart(self):
        self.ask()
        self.db.commit()
        import sqlite3
        copy = sqlite3.connect(":memory:")
        self.addCleanup(copy.close)
        copy.deserialize(self.db.serialize())
        self.assertEqual(distance.described(copy, A, START), distance.described(self.db, A, START))
        self.assertEqual(json.loads(copy.execute("SELECT value FROM meta WHERE key='distance'").fetchone()[0]), distance.every(self.db))
