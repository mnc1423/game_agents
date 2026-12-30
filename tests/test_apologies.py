import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import world
from actions import defending
from lab.awareness import START, change, stage
from models import agent
from motivation.utility import regard
from simulation import activities as sim, apologies, distance, happenings, shortage, social, theft, visitors
from simulation.events import Event, Observation
from simulation.knowledge import keep, promise
from simulation.memory import DAY, warmth
from simulation.perception import perspective, save
from simulation.talking import CHATS_PER_DAY, chat
from tests.test_helping import Plan, TABLES

A, B = "Wizard", "Knight"
ACTION = "apologize@Knight"


class Apologies(unittest.TestCase):
    def setUp(self):
        self.db = stage(A)
        self.addCleanup(self.db.close)
        with self.db:
            change(self.db, B, location="camp")

    def event(self, kind="betrayed", actor=B, target=A, **values):
        world.apply_change(self.db, world.load(self.db), dict(kind=kind, actor=actor, target=target, values=values))

    def at(self, elapsed):
        self.db.execute("UPDATE meta SET value=? WHERE key='minute'", (START+elapsed,))

    def bond(self):
        return perspective(self.db, B).relationships[A]

    def offered(self):
        return ACTION in agent.options(self.db, A)

    def scores(self):
        return {s.kind: s for s in social.scores(self.db, perspective(self.db, A))}

    def apologize(self, answer):
        mind = Plan("apologize", answer+":apology")
        result = chat(self.db, A, B, mind, apologize=True)
        self.assertEqual(mind.offered, [["apologize"], ["accept:apology", "time:apology", "refuse:apology"]])
        self.assertEqual(result["effects"], {A: 0, B: 0})

    def test_accept_in_conversation_matches_player_repair(self):
        self.event()
        self.assertLessEqual(regard(self.bond()), -60)
        expected = world.load(self.db)
        world.apply(expected, dict(actor=B, target=A, kind="repair"))
        chat(self.db, B, A, Plan("talk", "apologize", "accept:apology"))
        self.assertEqual(self.bond(), expected[B][A])
        self.assertEqual(world.load(self.db).nodes[B], expected.nodes[B])
        self.assertFalse(self.offered())
        self.assertLess(self.bond()["trust"], 50)
        for person in sim.overview(self.db)["characters"][:2]:
            self.assertIn("accepted the apology", person["reason"])
            self.assertIn("betray", person["reason"])
            self.assertIn("accepted the apology", agent.notes(self.db, person["name"])[1])
        self.assertIn("accepted the apology", sim.overview(self.db)["journal"][0])
        self.event("edit", resentment=90)
        self.at(DAY)
        self.assertFalse(self.offered())

    def test_two_incidents_and_player_button(self):
        self.event()
        self.event()
        self.apologize("accept")
        self.at(120)
        self.assertTrue(self.offered())
        self.assertEqual(self.bond()["grievances"], 1)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"save.db"
            path.write_bytes(self.db.serialize())
            def button(kind, **values):
                revision = world.snapshot(path)["revision"]
                return world.snapshot(path, dict(actor=B, target=A, kind=kind, revision=revision, values=values))
            button("repair")
            button("edit", resentment=90)
            with sqlite3.connect(path) as db:
                self.assertNotIn(ACTION, agent.options(db, A))
            db.close()
            state = button("repair")
            self.assertEqual(state["edges"][B][A]["grievances"], 0)
            self.assertEqual(button("repair")["edges"], state["edges"])

    def test_accuser_needs_the_answer_for_this_theft(self):
        theft.take(self.db, START, "", "", 1)
        theft.notice(self.db, A, START)
        theft.accuse(self.db, A, B, START, "camp")
        self.at(300)
        for when in (START-1, START):
            self.assertFalse(self.offered())
            self.assertNotIn(ACTION, self.scores())
            self.assertNotIn("wrongly", agent.notes(self.db, A)[1])
            save(self.db, A, Observation(f"answer:{when}", START, "seen", "caught", "", "", "camp", "A stranger was caught"))
        self.assertIn("wrongly accusing", agent.options(self.db, A)[ACTION][0])
        self.apologize("accept")

    def test_secret_even_with_unrelated_grievance(self):
        self.event("edit", resentment=10)
        theft.steal(self.db, perspective(self.db, A), B)
        theft.notice(self.db, B, START)
        self.at(240)
        self.assertFalse(self.offered())
        self.assertNotIn(ACTION, self.scores())
        self.assertNotIn("stealing from", agent.notes(self.db, A)[1])
        prompt = agent.notes(self.db, B, A)[1]
        self.assertIn("You do not know who did it", prompt)
        self.assertNotIn("Wizard stole", prompt)
        self.assertNotIn("secretly", prompt)
        self.assertNotIn("apolog", prompt)
        theft.confess(self.db, A, B, START+240, "camp")
        self.assertIn("stealing", agent.options(self.db, A)[ACTION][0])
        self.assertEqual(self.bond()["grievances"], 2)
        self.assertIn("4 hours ago", agent.notes(self.db, A)[1])
        self.apologize("accept")
        self.at(DAY)
        self.assertFalse(self.offered())

    def test_broken_agreement(self):
        happenings.trigger(self.db, "shortage")
        shortage.agree(self.db, A, B, START, "camp", "deal")
        shortage.eaten(self.db, A, START, 20, 3)
        self.assertIn("eating early", agent.options(self.db, A)[ACTION][0])
        self.assertTrue(0 < self.bond()["resentment"] < 30)
        self.apologize("accept")

    def test_left_behind(self):
        with self.db:
            happenings.trigger(self.db, "attack")
        raid = START+defending.WARNING
        sim.advance(self.db, raid)
        with self.db:
            sim.start(self.db, "flee", A)
            sim.start(self.db, "defend", B)
        sim.advance(self.db, raid+defending.LASTS)
        self.assertFalse(self.offered())
        change(self.db, A, location="camp")
        self.assertIn("leaving Knight behind", agent.options(self.db, A)[ACTION][0])
        self.assertTrue(0 < self.bond()["resentment"] < 30)

    def test_time_blocks_both_directions_for_one_day(self):
        self.event()
        self.event(actor=A, target=B)
        before = self.bond(), warmth(self.db, B, START)
        self.apologize("time")
        self.assertEqual((self.bond(), warmth(self.db, B, START)), before)
        self.at(DAY-1)
        self.assertFalse(self.offered())
        self.assertNotIn("apologize@Wizard", agent.options(self.db, B))
        self.assertIn("asked for time", agent.notes(self.db, A)[1])
        self.at(DAY)
        self.assertTrue(self.offered())
        self.apologize("accept")

    def test_refusal_needs_new_amends_and_day_each_time(self):
        change(self.db, A, trinkets=3)
        self.event()
        for attempt in range(3):
            before = self.bond()
            self.apologize("refuse")
            self.assertEqual(self.bond(), before)
            self.at(attempt*DAY+DAY-1)
            self.assertFalse(self.offered())
            if attempt == 1:
                self.at(2*DAY)
                self.assertFalse(self.offered())
            visitors.give(self.db, perspective(self.db, A), B)
            self.assertIn("gave a present", agent.notes(self.db, A)[1])
            if attempt == 0:
                self.assertFalse(self.offered())
            self.at((attempt+1)*DAY)
            self.assertEqual(self.offered(), attempt < 2)
        self.at(10*DAY)
        self.assertFalse(self.offered())

    def test_help_return_and_kept_promise(self):
        change(self.db, B, health=40)
        before = self.scores()["tend@Knight"].total
        self.event()
        self.assertGreater(self.scores()["tend@Knight"].total, before)
        self.apologize("refuse")
        self.at(60)
        sim.complete(self.db, Event("help", START+60, "tend", A, "camp", B))
        self.at(DAY)
        self.apologize("refuse")
        self.at(DAY+120)
        promise(self.db, A, B, "study", START+DAY+120, "camp", "plan")
        for name in (A, B):
            event = sim.start(self.db, "study", name, "library")
        self.at(DAY+240)
        keep(self.db, event)
        self.at(2*DAY)
        self.apologize("refuse")
        self.assertIn("kept a promise", agent.notes(self.db, A)[1])

    def test_return_after_refusal(self):
        self.event()
        self.apologize("refuse")
        self.at(60)
        theft.take(self.db, START+60, A, B, 1)
        theft.confess(self.db, A, B, START+60, "camp")
        self.at(DAY)
        self.assertIn("betraying", agent.options(self.db, A)[ACTION][0])
        self.assertIn("returned stolen coins", agent.notes(self.db, A)[1])

    def test_model_choice_prompt_and_answer(self):
        self.event()
        replies = [dict(choice=ACTION, thought="My private regret", say="Hello"),
                   dict(choice="apologize", thought="Private thought", say="Sorry for betraying you.", feeling="closer"),
                   dict(choice="refuse:apology", thought="No.", say="No.", feeling="closer")]
        before = self.bond()
        with patch.object(agent, "request", side_effect=replies) as request:
            sim.choose_next(self.db, A, agent.Mind("test", "offline"))
        self.assertEqual(request.call_count, 3)
        system, user = request.call_args.args[1:3]
        self.assertIn("Sorry for betraying you.", user)
        self.assertNotIn("Private", system+user)
        self.assertIn("ask for time", user)
        self.assertEqual(self.bond(), before)
        self.assertIn("refused the apology", agent.notes(self.db, A)[1])

    def test_unforgiving_listener_answers_even_when_tired(self):
        change(self.db, B, fatigue=95, forgivingness=0)
        change(self.db, A, trinkets=3)
        self.event()
        self.event("edit", resentment=100)
        for i in range(3):
            self.at(i*DAY+300)
            result = chat(self.db, A, B, social, apologize=True)
            self.assertEqual(result["lines"][-1]["choice"], "refuse:apology")
            self.at(i*DAY+500)
            visitors.give(self.db, perspective(self.db, A), B)
        self.at(4*DAY)
        self.assertFalse(self.offered())
        self.assertEqual(self.bond()["resentment"], 100)

    def test_own_words_and_missing_model_answer(self):
        self.event()
        self.at(240)
        change(self.db, B, forgivingness=100)
        class Interrupted(Plan):
            def turn(self, db, actor, other, lines, offered, reason=""):
                if lines:
                    return None
                return super().turn(db, actor, other, lines, offered, reason)
        result = chat(self.db, A, B, Interrupted("apologize"), apologize=True)
        # The model's own words stay. The journal names the incident.
        self.assertEqual(result["lines"][0]["say"], Interrupted("apologize").turn(self.db, A, B, [], ["apologize"])["say"])
        self.assertIn("apologized for betraying", sim.overview(self.db)["journal"][0])
        self.assertEqual(result["lines"][1]["choice"], "accept:apology")

    def test_limits_at_either_end(self):
        self.event()
        self.at(300)
        for name in (A, B):
            for kind in ("sleep", "tend"):
                self.db.execute("INSERT INTO events(event_id,minute,actor,location,kind) VALUES ('busy',?,?, 'camp',?)",
                                (START+400, name, kind))
                self.assertFalse(self.offered())
                self.db.execute("DELETE FROM events WHERE event_id='busy'")
            for i in range(CHATS_PER_DAY):
                save(self.db, name, Observation(str(i), START, "self", "talked", name, "Ranger", "camp", "chat"))
            self.assertFalse(self.offered())
            self.assertNotIn(ACTION, self.scores())
            with self.assertRaises(ValueError):
                chat(self.db, A, B, social, apologize=True)
            self.db.execute("DELETE FROM observations WHERE kind='talked'")

    def test_direction_matters(self):
        self.event("edit", resentment=80)
        self.event(actor=A, target=B)
        self.assertFalse(self.offered())
        self.assertIn("apologize@Wizard", agent.options(self.db, B))
        chat(self.db, B, A, Plan("apologize", "refuse:apology"), apologize=True)
        self.at(300)
        change(self.db, A, trinkets=1)
        visitors.give(self.db, perspective(self.db, A), B)
        self.at(DAY)
        self.assertNotIn("apologize@Wizard", agent.options(self.db, B))

    def test_pending_avoidance_rechecks_the_bond(self):
        with self.db:
            change(self.db, B, forgivingness=100)
            self.event()
            sim.start(self.db, "study", B, "library")
            self.db.execute("UPDATE meta SET value='1' WHERE key='autonomous'")
            sim.start(self.db, "study", A, "library")
            self.assertTrue(self.db.execute("SELECT 1 FROM events WHERE kind='react' AND done=0").fetchone())
            self.apologize("accept")
        sim.advance(self.db, START+10)
        self.assertEqual(sim.current(self.db, B).kind, "study")
        self.assertFalse(self.db.execute("SELECT 1 FROM meta WHERE key='reviews:Knight'").fetchone())

    def test_joint_activity_keeps_a_promise(self):
        with self.db:
            self.event()
            self.apologize("refuse")
            self.at(120)
            promise(self.db, A, B, "study", START+120, "camp", "plan")
            study = "study@library"
            sim.talk(self.db, A, B, Plan("invite:"+study, "accept:"+study), "")
        sim.advance(self.db, START+DAY)
        self.assertTrue(self.offered())
        self.assertIn("kept a promise", agent.notes(self.db, A)[1])

    def test_resentment_fades_only_once_settled(self):
        for settled in (True, False):
            self.event()
            if settled:
                self.apologize("accept")
            before = self.bond()["resentment"]
            self.assertGreater(before, 0)
            apologies.heal(self.db)
            self.assertEqual(before-self.bond()["resentment"], 2 if settled else 0)
        self.event("repair", actor=B, target=A)
        for _ in range(60):
            apologies.heal(self.db)
        self.assertEqual(self.bond()["resentment"], 0)

    def test_no_incident(self):
        before = agent.options(self.db, A), self.scores(), agent.notes(self.db, A)
        self.event("edit", resentment=90)
        self.assertEqual((agent.options(self.db, A), self.scores(), agent.notes(self.db, A)), before)
        mind = Plan("talk", "talk", "end")
        chat(self.db, A, B, mind)
        self.assertTrue(all("apologize" not in choices for choices in mind.offered))

    def pair(self, forgiving):
        db = stage(A, pride=0 if forgiving else 90)
        self.addCleanup(db.close)
        with db:
            db.execute("DELETE FROM characters WHERE name NOT IN (?,?)", (A, B))
            db.execute("DELETE FROM relations WHERE source NOT IN (?,?) OR target NOT IN (?,?)", (A, B, A, B))
            change(db, B, location="camp", forgivingness=100 if forgiving else 0, pride=90)
            world.apply_change(db, world.load(db), dict(kind="betrayed", actor=B, target=A))
            self.assertNotIn(ACTION, [s.kind for s in social.scores(db, perspective(db, A))])
            sim.set_auto(db, True)
        return db

    def test_fourteen_days(self):
        for forgiving in (True, False):
            db = self.pair(forgiving)
            sim.advance(db, START+14*DAY)
            bond = perspective(db, B).relationships[A]
            self.assertEqual(regard(bond) > -60, forgiving)
            attempts = db.execute("SELECT minute FROM observations WHERE observer=? AND kind='apology'", (A,)).fetchall()
            self.assertEqual(len(attempts), int(forgiving))
            self.assertEqual(bond["grievances"], int(not forgiving))
            if forgiving:
                # The apology does not end their wish for distance. They decide that some days later, and only then stop avoiding them.
                ended = distance.get(db, B, A)["ended"]
                self.assertGreater(ended, attempts[0][0]+DAY)
                self.assertFalse(db.execute("SELECT 1 FROM observations WHERE kind='avoided' AND minute>?", (ended,)).fetchone())

    def test_small_steps_and_restart(self):
        whole, steps = self.pair(True), self.pair(True)
        sim.advance(whole, START+4*DAY)
        for i in range(1, 97):
            sim.advance(steps, START+i*60)
            if i in (20, 36):
                data = steps.serialize()
                steps.close()
                steps = sqlite3.connect(":memory:")
                self.addCleanup(steps.close)
                steps.deserialize(data)
        self.assertTrue(whole.execute("SELECT 1 FROM observations WHERE kind='apology'").fetchone())
        for table in TABLES:
            fields = "id,actor,target,note" if table == "journal" else "*"
            query = f"SELECT {fields} FROM {table} ORDER BY rowid"
            self.assertEqual(whole.execute(query).fetchall(), steps.execute(query).fetchall(), table)
