import json
import unittest
from unittest.mock import patch

import world
from lab.awareness import START, change, stage
from models import agent, why
from simulation import activities as sim, distance, happenings, plans, social
from simulation.events import Event
from simulation.knowledge import mentioned, news, share
from simulation.memory import DAY
from simulation.perception import move, perspective

A, B, C = "Wizard", "Ranger", "Cleric"
STUDY = "study@library:afternoon"


class Plans(unittest.TestCase):
    def setUp(self):
        self.db = stage(A)
        self.addCleanup(self.db.close)
        with self.db:
            for name in (B, C):
                change(self.db, name, location="camp")

    def at(self, elapsed):
        self.db.execute("UPDATE meta SET value=? WHERE key='minute'", (str(START+elapsed),))

    def make(self, name=B, choice=STUDY):
        plans.make(self.db, perspective(self.db, name), choice, "why")

    def tell(self, teller, listener):
        minute = sim.Clock(self.db).minute
        key = next(k for k, text in news(self.db, teller, listener, minute).items() if "this afternoon" in text)
        share(self.db, teller, listener, key, minute, "camp")

    def heard(self, name=A):
        return agent.notes(self.db, name)[0]["Others' plans"]

    def test_once_a_day_and_only_for_later(self):
        view = perspective(self.db, B)
        keys = plans.candidates(self.db, view)
        self.assertIn(STUDY, keys)
        self.make(choice=plans.NONE)
        self.assertEqual(plans.candidates(self.db, view), [])
        self.assertIsNone(plans.current(self.db, B, START))
        self.at(DAY+4*60)
        self.assertTrue(all(k.endswith(":evening") for k in plans.candidates(self.db, perspective(self.db, B))))
        self.at(DAY+7*60)
        self.assertEqual(plans.candidates(self.db, perspective(self.db, B)), [])

    def test_private_until_told_and_then_passed_on(self):
        self.make()
        self.assertEqual((self.heard(A), self.heard(C)), ([], []))
        self.assertIn("Nobody else knows.", agent.notes(self.db, B)[0]["Plan"][0])
        self.tell(B, C)
        self.assertEqual(self.heard(C), ["Ranger told you that they will study at the library this afternoon."])
        self.assertIn("You told Cleric.", agent.notes(self.db, B)[0]["Plan"][0])
        self.assertEqual(self.heard(A), [])
        self.tell(C, A)
        self.assertEqual(self.heard(A), ["Cleric told you that Ranger will study at the library this afternoon."])

    def test_the_card_shows_it(self):
        self.make()
        cards = {c["name"]: c["plan"] for c in sim.overview(self.db)["characters"]}
        self.assertEqual((cards[B], cards[A]), ("study at the library this afternoon", None))

    def test_only_words_about_it_give_it_away(self):
        self.make()
        for words, told in (("I'm heading to the library this afternoon!", True), ("See you later.", False), ("What a lovely afternoon.", False)):
            self.assertEqual(bool(mentioned(self.db, B, A, START, words)), told, words)

    def test_it_ends_with_that_part_of_the_day(self):
        self.make()
        self.tell(B, A)
        self.at(9*60-1)
        self.assertTrue(self.heard())
        self.at(9*60)
        self.assertEqual((self.heard(), agent.notes(self.db, B)[0]["Plan"], news(self.db, A, C, START+9*60)), ([], [], {}))

    def test_seeing_them_elsewhere_at_that_time_is_stronger(self):
        self.make()
        self.tell(B, A)
        self.at(60)
        move(self.db, perspective(self.db, B), Event("early", START+60, "look", B, "inn"))
        self.assertTrue(self.heard())
        self.at(240)
        change(self.db, B, location="camp")
        move(self.db, perspective(self.db, B), Event("late", START+240, "look", B, "inn"))
        self.assertEqual(self.heard(), [])

    def test_doing_it(self):
        self.make()
        def text():
            return agent.options(self.db, B)["study@library"][0]
        self.assertIn("You planned this for this afternoon", text())
        def pull():
            return next(s for s in sim.options_for(self.db, perspective(self.db, B)) if s.kind == "study").parts.get("planned")
        self.assertIsNone(pull())
        self.at(240)
        self.assertEqual(pull(), 15)
        sim.start(self.db, "study", B, "library")
        self.assertIsNone(plans.current(self.db, B, START+240))

    def test_an_invitation_for_the_same_time(self):
        change(self.db, A, curiosity=100, knowledge=100, sociability=100)
        world.apply_change(self.db, world.load(self.db), dict(kind="struck", actor=A, target=B))
        distance.act(self.db, A, "distance@"+B, START, "why")
        self.make()
        self.tell(B, C)
        self.tell(C, A)
        choices = ["accept:study@library", "later:study@library", "refuse:study@library", "leave:study@library"]
        def thought():
            return social.turn(self.db, A, C, [(C, "Study?")], choices)["thought"]
        # Still morning: they would be gone before Ranger comes.
        self.assertNotIn(B, thought())
        self.at(120)
        change(self.db, B, location="road")
        self.assertEqual(thought(), "Ranger may be there.")
        around = agent.around(perspective(self.db, A), C)
        self.assertIn("Ranger, whom you are keeping away from, who planned to be there this afternoon", around["library"])

    def test_expected_company_comes_with_how_they_feel_about_them(self):
        self.make()
        self.tell(B, A)
        for bond, words in ((dict(trust=95, friendship=95), ", a close friend, who planned"), (dict(trust=20, friendship=20, resentment=50), ", whom you resent, who planned"),
                            (dict(trust=50, friendship=50, resentment=0), "(Ranger, who planned")):
            self.db.execute("UPDATE relations SET bond=json_patch(bond,?) WHERE source=? AND target=?", (json.dumps(bond), A, B))
            self.assertIn(words, agent.options(self.db, A)["study@library"][0])

    def test_the_model_decides(self):
        with patch.object(agent, "request", return_value=dict(choice=STUDY, thought="Books")) as ask:
            pick = agent.Mind("m", "http://x").intend(self.db, B, [STUDY])
        self.assertEqual(pick["choice"], STUDY)
        self.assertIn("- none: nothing, see how the day goes", ask.call_args.args[2])
        self.assertIn("- study@library:afternoon: study at the library this afternoon", ask.call_args.args[2])

    def test_it_shows_as_its_own_part_of_a_decision(self):
        self.make()
        self.tell(B, A)
        request = why.Asked(agent.notes(self.db, A)[1]+"Decide.", "What you can do now:\n- wait: wait")
        part, = [p for p in request.parts("") if p["key"] == "plans"]
        self.assertEqual(part["facts"], ["Ranger told you that they will study at the library this afternoon."])

    def test_not_during_an_attack(self):
        with self.db:
            happenings.trigger(self.db, "attack")
        self.db.execute("UPDATE meta SET value='1' WHERE key='autonomous'")
        view = perspective(self.db, A)
        self.assertEqual(plans.candidates(self.db, type(view)(view.actor, view.minute, view.location, dict(view.attributes, raid=True), view.relationships)), [])

    def test_a_day_without_a_model(self):
        with self.db:
            sim.set_auto(self.db, True)
        sim.advance(self.db, START+DAY)
        made = self.db.execute("SELECT count(*) FROM observations WHERE kind='plan' AND source='self'").fetchone()[0]
        self.assertGreater(made, 0)
