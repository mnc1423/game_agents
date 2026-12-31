import unittest
from unittest.mock import patch

from actions.questing import DANGER, EXTRA, LEAVES, MINUTES, MOVE, OPEN, QUESTS, odds
from lab.awareness import START, change, stage
from models import agent, why
from simulation import activities as sim, distance, happenings, quests, social
from simulation.helping import occupied
from simulation.memory import DAY, memory_text, recall
from simulation.perception import perspective
from tests.test_helping import Plan
import world

A, B, C, D = "Wizard", "Ranger", "Cleric", "Knight"
MORNING = 4*DAY + LEAVES


class Party(Plan):
    """Fixed chat choices and answers at the moment of leaving."""
    def __init__(self, *choices, stays=()):
        super().__init__(*choices)
        self.stays, self.asked = stays, []

    def muster(self, db, actor, coming, missing):
        self.asked.append((actor, coming, missing))
        return dict(choice="stay" if actor in self.stays else "go", thought="My pick")


class Quests(unittest.TestCase):
    def setUp(self):
        self.db = stage(A)
        self.addCleanup(self.db.close)
        with self.db:
            for name in (B, C, D):
                change(self.db, name, location="camp")
            change(self.db, A, location="inn")
            quests.post(self.db, START, "mine")
            change(self.db, A, location="camp")

    def ask(self, other, *answers, leader=A):
        with self.db:
            sim.talk(self.db, leader, other, Party(MOVE, *answers), "", favor=MOVE)

    def attr(self, name, key):
        return perspective(self.db, name).attributes[key]

    def layer(self, name):
        return " ".join(agent.notes(self.db, name)[0]["Quest"])

    def journal(self):
        return [n for n, in self.db.execute("SELECT note FROM journal ORDER BY id")]

    def test_only_those_who_read_it_or_were_told_know(self):
        self.assertIn("drive the wolves out of the old mine", self.layer(A))
        self.assertEqual(self.layer(B), "")
        self.assertFalse(quests.can_ask(self.db, B, C, START))
        self.ask(B, "refuse:quest")
        self.assertIn("drive the wolves out of the old mine", self.layer(B))
        self.assertEqual(self.layer(C), "")

    def test_a_refusal_counts_for_a_day(self):
        self.ask(B, "refuse:quest")
        self.assertEqual(quests.party(self.db), {})
        self.assertFalse(quests.can_ask(self.db, A, B, START+60))
        self.assertFalse(quests.can_ask(self.db, B, C, START+60))
        self.assertTrue(quests.can_ask(self.db, A, C, START+60))
        self.assertTrue(quests.can_ask(self.db, A, B, START+DAY))

    def test_who_belongs_and_who_may_invite(self):
        self.ask(B, "accept:quest")
        self.assertEqual(quests.party(self.db)["members"], {A: 0, B: 0})
        self.assertFalse(quests.can_ask(self.db, B, C, START))
        self.assertFalse(quests.can_ask(self.db, A, B, START+DAY-60))
        self.assertIn("You agreed to set out tomorrow at 08:00 with Ranger", self.layer(A))
        self.ask(C, "accept:quest")
        self.assertIn("with Ranger and Cleric", self.layer(A))
        # Whoever joined first only hears of the third when they meet.
        self.assertNotIn("Cleric", self.layer(B))

    def test_more_pay_comes_out_of_everyones_share(self):
        self.ask(B, "more:quest", "accept:terms")
        group = quests.party(self.db)
        self.assertEqual((quests.share(group, B), quests.share(group, A)), (47+EXTRA, 47))
        self.ask(C, "more:quest", "refuse:terms")
        self.assertNotIn(C, quests.party(self.db)["members"])

    def test_only_without_someone(self):
        self.ask(B, "accept:quest")
        world.apply_change(self.db, world.load(self.db), dict(kind="struck", actor=C, target=B))
        distance.act(self.db, C, "distance@"+B, START, "why")
        self.assertIn("without:"+B, quests.replies(self.db, C, A, START))
        self.assertNotIn("without:"+B, quests.replies(self.db, D, A, START))
        self.ask(C, "without:"+B, "accept:terms")
        group = quests.party(self.db)
        self.assertEqual((list(group["members"]), group["dropped"]), ([A, C], [B]))
        sim.advance(self.db, MORNING, Party())
        self.assertTrue(any(e.kind == "leftbehind" for e in recall(self.db, B, MORNING, 9)))

    def test_they_leave_together_and_come_back(self):
        self.ask(B, "accept:quest")
        self.ask(C, "accept:quest")
        mind = Party()
        sim.advance(self.db, MORNING-1, mind)
        self.assertEqual(mind.asked, [])
        sim.advance(self.db, MORNING, mind)
        self.assertEqual([who for who, *_ in mind.asked], [A, B, C])
        self.assertEqual({self.attr(n, "location") for n in (A, B, C)}, {"old mine"})
        self.assertEqual(self.attr(D, "location"), "camp")
        self.assertIn("You are out with", self.layer(A))
        self.assertTrue({A, B, C} <= occupied(self.db))
        before = {n: self.attr(n, "coins") for n in (A, B, C)}
        with patch.object(quests, "odds", return_value=101):
            sim.advance(self.db, MORNING+MINUTES)
        self.assertEqual({n: self.attr(n, "coins")-before[n] for n in before}, dict.fromkeys(before, 33))
        self.assertEqual({self.attr(n, "location") for n in (A, B, C)}, {"camp"})
        self.assertEqual((quests.get(self.db), quests.party(self.db)), ({}, {}))
        kinds = [(k, o) for k, o in self.db.execute("SELECT kind,other FROM observations WHERE observer=? AND source='self' AND kind='success' ORDER BY id", (A,))]
        self.assertEqual(kinds, [("success", B), ("success", C)])
        self.assertEqual(self.layer(A), "")

    def test_failing_hurts_and_pays_nothing(self):
        self.ask(B, "accept:quest")
        with patch.object(quests, "odds", return_value=0):
            sim.advance(self.db, MORNING+MINUTES, Party())
        for name in (A, B):
            self.assertLess(self.attr(name, "health"), 85)
            self.assertLess(self.attr(name, "confidence"), 50)
            self.assertEqual(self.attr(name, "coins"), 24)
        self.assertIn("failed to drive the wolves out of the old mine · no pay", " ".join(self.journal()))

    def test_whoever_stays_changes_the_party_and_the_others_are_asked_again(self):
        self.ask(B, "accept:quest")
        self.ask(C, "accept:quest")
        mind = Party(stays=(C,))
        sim.advance(self.db, MORNING, mind)
        self.assertEqual([who for who, *_ in mind.asked], [A, B, C, A, B])
        self.assertEqual(mind.asked[-1][1:], ([A, B], {C: "changed their mind"}))
        memory = next(e for e in recall(self.db, A, MORNING, 9) if e.kind == "pulled")
        self.assertEqual(memory_text(A, memory), "Cleric stayed behind after agreeing to go on a quest with you just now.")

    def test_one_person_alone_does_not_go(self):
        self.ask(B, "accept:quest")
        with self.db:
            change(self.db, B, fatigue=95)
        sim.advance(self.db, MORNING, Party())
        self.assertIn("The party did not set out: Ranger was too tired", " ".join(self.journal()))
        self.assertEqual((quests.get(self.db)["phase"], quests.party(self.db)), ("open", {}))
        # Being unable to come is nobody's fault.
        self.assertFalse(self.db.execute("SELECT 1 FROM observations WHERE kind='pulled'").fetchone())

    def test_a_storm_delays_it(self):
        self.ask(B, "accept:quest")
        with self.db:
            self.db.execute("""INSERT INTO meta VALUES ('weather','{"phase":"storm","since":0,"id":"x"}')""")
        sim.advance(self.db, MORNING, Party())
        self.assertEqual(quests.party(self.db)["leaves"], MORNING+DAY)
        self.assertEqual(self.attr(A, "location"), "camp")

    def test_the_notice_comes_down(self):
        sim.advance(self.db, START+OPEN)
        self.assertEqual((quests.get(self.db), self.layer(A)), ({}, ""))
        with self.db:
            happenings.trigger(self.db, "quest")
            with self.assertRaises(ValueError):
                happenings.trigger(self.db, "quest")

    def test_a_bigger_and_fitter_party_does_better(self):
        fit, tired = self.view(D), self.view(D) | dict(fatigue=60)
        for quest in QUESTS.values():
            self.assertLessEqual(odds([fit, tired], quest), odds([fit, fit], quest))
            self.assertLessEqual(odds([fit, fit], quest), odds([fit]*3, quest))
        self.assertLess(odds([fit, fit], QUESTS["mine"]), odds([fit, fit], QUESTS["road"]))

    def test_going_while_ill(self):
        well = self.view(D)
        self.assertLess(odds([well, well | dict(illness=60)], QUESTS["mine"]), odds([well, well], QUESTS["mine"]))
        self.ask(B, "accept:quest")
        self.assertNotIn("You are sick", quests.going(self.db, A, [A, B], {}))
        with self.db:
            change(self.db, A, illness=30, hunger=70)
        text = quests.going(self.db, A, [A, B], {})
        self.assertIn("illness only passes while you sleep or rest, not on the way", text)
        self.assertIn("nobody eats on the way", text)

    def view(self, name):
        return dict(perspective(self.db, name).attributes)

    def test_what_the_model_reads(self):
        self.ask(B, "accept:quest")
        option = agent.options(self.db, A)[MOVE+"@"+C][0]
        self.assertIn("ask Cleric to come with you and Ranger to drive the wolves out of the old mine, tomorrow at 08:00, for 33 coins each", option)
        self.assertNotIn(MOVE+"@"+B, agent.options(self.db, A))
        answers = quests.replies(self.db, C, A, START)
        with patch.object(agent, "request", return_value=dict(choice="more:quest", thought="t", say="Hm", feeling="same")) as ask:
            agent.turn("m", self.db, C, A, [(A, "Come along?")], answers, base="x")
        text = ask.call_args.args[2]
        self.assertIn("Wizard asked you to come along to drive the wolves out of the old mine, tomorrow at 08:00. Ranger already agreed to come. With 3 people your share would be 33 coins.", text)
        self.assertIn(f"Danger: {DANGER[2]}.", text)
        for choice in answers:
            self.assertIn(f"- {choice}: ", text)
        with patch.object(agent, "request", return_value=dict(choice="go", thought="t")) as ask:
            self.assertEqual(agent.Mind("m", "x").muster(self.db, A, [A, B], {C: "asleep"})["choice"], "go")
        self.assertIn("Coming: you and Ranger. Cleric was asleep and stays behind.", ask.call_args.args[1])
        part, = [p for p in why.Asked(agent.notes(self.db, A)[1]+"Decide.", "What you can do now:\n- wait: wait").parts("") if p["key"] == "quest"]
        self.assertTrue(part["facts"])

    def test_the_page(self):
        self.ask(B, "accept:quest")
        state = sim.overview(self.db)
        self.assertIn("Wizard and Ranger set out tomorrow at 08:00", state["quest"]["text"])
        self.assertEqual({c["name"]: c["quest"] for c in state["characters"]}[B], "Sets out tomorrow at 08:00 with Wizard to drive the wolves out of the old mine")

    def test_without_a_model(self):
        def answers(name, **attrs):
            change(self.db, name, **attrs)
            return [quests.answer(self.db, perspective(self.db, name), A, list(quests.REPLIES), roll)[0] for roll in range(17)]
        self.assertIn("accept:quest", answers(D))
        self.assertEqual(set(answers(D, fatigue=95, health=30)), {"refuse:quest"})
        self.assertTrue(any(option.kind.startswith(MOVE) for option in social.scores(self.db, perspective(self.db, A))))
