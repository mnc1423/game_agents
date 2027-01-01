import sqlite3
import unittest

from actions import market
from characters.speech import context
from lab.awareness import START, change, stage
from models import agent
from simulation import activities as sim, apologies, favors, goals, happenings, social
from simulation.knowledge import news
from simulation.memory import memory_text, recall, warmth
from simulation.perception import perspective
from tests.test_helping import Plan, TABLES

DAY = 1440
A, B = "Wizard", "Knight"


class Favors(unittest.TestCase):
    def setUp(self):
        self.db = stage(A, coins=20)
        self.addCleanup(self.db.close)
        with self.db:
            change(self.db, B, location="camp", coins=20)

    def set(self, name, **values):
        with self.db:
            change(self.db, name, **values)

    def at(self, elapsed):
        """Let the hours pass without anyone acting."""
        now = sim.Clock(self.db).minute
        for minute in range(now+60, START+elapsed+1, 60):
            with self.db:
                self.db.execute("UPDATE meta SET value=? WHERE key='minute'", (str(minute),))
                favors.hourly(self.db, minute)

    def ask(self, move, answer, asker=A, other=B):
        mind = Plan(move, answer)
        with self.db:
            sim.talk(self.db, asker, other, mind, "", favor=move)
        return mind.offered[1]

    def do(self, key, actor):
        class Pick(Plan):
            def __call__(self, db, name):
                _, kind, place = agent.options(db, name)[key]
                return dict(choice=key, kind=kind, place=place, thought="Mine", say="Hm")
        with self.db:
            self.db.execute("UPDATE events SET done=1 WHERE actor=?", (actor,))
            goals.later(self.db, actor, START+30*DAY)
            sim.choose_next(self.db, actor, Pick())

    def value(self, name, key):
        return perspective(self.db, name).attributes[key]

    def bond(self, name, other, key):
        return perspective(self.db, name).relationships[other][key]

    def own(self, name):
        return " ".join(context(self.db, name)["Errands and debts"])

    def options(self, name):
        return agent.options(self.db, name)

    def memories(self, name):
        return " ".join(memory_text(name, e) for e in recall(self.db, name, sim.Clock(self.db).minute))

    def test_medicine_through_someone_else(self):
        self.set(A, illness=60)
        self.assertNotIn("buy medicine@town", self.options(A))
        self.assertIn("ask Knight to buy you a dose of medicine", self.options(A)["errand:medicine@Knight"][0])
        self.assertEqual(self.ask("errand:medicine", "accept:errand"), ["accept:errand", "refuse:errand"])
        self.assertIn("Knight told you just now that they would buy you a dose of medicine", self.own(A))
        self.assertIn("You told Wizard just now that you would buy them a dose of medicine", self.own(B))
        self.assertNotIn("errand:medicine@Knight", self.options(A))
        self.assertNotIn("deliver:medicine@Wizard", self.options(B))
        self.assertIn("You told Wizard you would bring them this", self.options(B)["buy medicine@town"][0])
        with self.db:
            trip = sim.start(self.db, market.MEDICINE, B)
        sim.advance(self.db, trip.minute)
        self.assertEqual((self.value(B, "medicine"), self.value(B, "coins")), (1, 14))
        self.do("deliver:medicine@Wizard", B)
        self.assertEqual((self.value(A, "medicine"), self.value(B, "medicine")), (1, 0))
        self.assertIn("You owe Knight 6 coins for a dose of medicine. It is due in 3 days.", self.own(A))
        self.assertIn("Knight ran an errand in town for you", self.memories(A))
        self.assertIn("take medicine@camp", self.options(A))
        self.do("repay@Knight", A)
        self.assertEqual((self.value(A, "coins"), self.value(B, "coins")), (14, 20))
        self.assertEqual((self.own(A), self.own(B)), ("", ""))
        self.assertIn("You paid Knight back", self.memories(A))

    def test_a_potion_for_the_wounded(self):
        self.assertNotIn("errand:potions@Knight", self.options(A))
        self.set(A, health=15)
        text = self.options(A)["errand:potions@Knight"][0]
        self.assertIn("ask Knight to buy you a healing potion on a trip to town. You would owe them 8 coins. It heals up to 30 health. You cannot go to town for it yourself now", text)
        self.ask("errand:potions", "accept:errand")
        self.set(B, potions=1)
        self.do("deliver:potions@Wizard", B)
        self.assertEqual((self.value(A, "potions"), self.value(B, "potions")), (1, 0))

    def test_what_a_loan_buys(self):
        self.set(A, coins=2)
        text = self.options(A)["borrow:coins@Knight"][0]
        self.assertIn("A meal at the inn costs 4 and eases hunger. A dose of medicine costs 6 and only helps against illness", text)

    def test_refusing_an_errand(self):
        self.set(A, illness=60)
        self.ask("errand:medicine", "refuse:errand")
        self.assertFalse(favors.every(self.db))
        self.assertNotIn("errand:medicine@Knight", self.options(A))
        self.assertIn("turned down a request for help", self.memories(A))

    def test_a_no_counts_only_for_what_was_asked(self):
        self.set(A, illness=60, health=45, coins=2)
        with self.db:
            sim.talk(self.db, A, B, Plan("ask:tend", "refuse:ask:tend"), "", "ask:tend")
        options = self.options(A)
        self.assertNotIn("ask:tend@Knight", options)
        self.assertLessEqual({"errand:medicine@Knight", "errand:potions@Knight", "borrow:coins@Knight"}, set(options))
        self.ask("errand:medicine", "refuse:errand")
        options = self.options(A)
        self.assertFalse([k for k in options if k.startswith("errand")])
        self.assertIn("borrow:coins@Knight", options)

    def test_an_older_no_counts_for_everything(self):
        self.set(A, illness=60, coins=2)
        self.ask("errand:medicine", "refuse:errand")
        with self.db:
            self.db.execute("UPDATE observations SET event_id=replace(event_id,':ask:errand',':ask') WHERE kind='denied'")
        self.assertNotIn("borrow:coins@Knight", self.options(A))

    def test_whoever_is_told_of_a_cure_can_ask_for_it(self):
        self.set(A, illness=10, health=65)
        self.assertLessEqual({"errand:medicine@Knight", "errand:potions@Knight"}, set(self.options(A)))
        self.set(A, illness=0, health=70)
        self.assertFalse([k for k in self.options(A) if k.startswith("errand")])

    def test_forgotten_errand(self):
        self.set(A, illness=60)
        self.ask("errand:medicine", "accept:errand")
        trust = self.bond(A, B, "trust")
        self.at(favors.ERRAND_LASTS-60)
        self.assertTrue(favors.every(self.db))
        self.at(favors.ERRAND_LASTS)
        self.assertFalse(favors.every(self.db))
        self.assertLess(self.bond(A, B, "trust"), trust)
        self.assertIn("Knight never ran the errand you had asked for", self.memories(A))

    def test_nobody_minds_once_well(self):
        self.set(A, illness=60)
        self.ask("errand:medicine", "accept:errand")
        self.set(A, illness=0)
        self.at(favors.ERRAND_LASTS)
        self.assertFalse(favors.every(self.db))
        self.assertNotIn("never ran", self.memories(A))

    def test_a_storm_excuses_the_errand(self):
        self.set(A, illness=60)
        self.ask("errand:medicine", "accept:errand")
        with self.db:
            happenings.storm(self.db, START)
        self.at(favors.ERRAND_LASTS)
        self.assertTrue(favors.every(self.db))

    def test_goal_supplies(self):
        self.set("Cleric", location="camp")
        with self.db:
            goals.take(self.db, "Cleric", "remedies", START, "")
        self.assertIn("errand:bandages@Knight", self.options("Cleric"))
        self.assertFalse([k for k in self.options(A) if k.startswith("errand")])

    def test_loan(self):
        self.assertNotIn("borrow:coins@Knight", self.options(A))
        self.set(A, coins=2)
        self.assertEqual(self.ask("borrow:coins", "accept:loan"), ["accept:loan", "give:loan", "refuse:loan"])
        self.assertEqual((self.value(A, "coins"), self.value(B, "coins")), (10, 12))
        self.assertIn("Wizard owes you 8 coins for a loan. It is due in 3 days.", self.own(B))
        self.assertIn("Knight lent you some coins", self.memories(A))
        self.set(A, coins=2)
        self.assertNotIn("borrow:coins@Knight", self.options(A))
        self.assertNotIn("repay@Knight", self.options(A))

    def test_a_gift_leaves_no_debt(self):
        self.set(A, coins=2)
        self.ask("borrow:coins", "give:loan")
        self.assertEqual(self.value(A, "coins"), 10)
        self.assertFalse(favors.every(self.db))
        self.assertIn("Knight gave you some coins to keep", self.memories(A))

    def test_facts_about_being_ill(self):
        self.set(A, illness=60, medicine=0)
        for fact in ("only passes while you sleep or rest", "about 15 more hours of sleep", "helps as much as 6 hours of sleep",
                     "You have no medicine.", "cannot earn coins or buy anything there yourself"):
            self.assertIn(fact, agent.notes(self.db, A)[1])
        self.assertIn("recover as much as 6 hours of sleep", self.options(A)["errand:medicine@Knight"][0])
        self.set(A, illness=30, medicine=1)
        self.assertNotIn("You have no medicine.", agent.notes(self.db, A)[1])
        self.assertNotIn("too weak", agent.notes(self.db, A)[1])

    def test_facts_about_having_no_coins(self):
        self.set(A, coins=0)
        self.assertIn("too little for a portion of food in town (2) or a meal at the inn (4) or a roll of bandages (5) or a dose of medicine (6). "
                      "A shift at the inn pays 8 coins.", agent.notes(self.db, A)[1])
        for state, why in ((dict(fatigue=80), "tired or hurt"), (dict(fatigue=0, illness=60), "sick")):
            self.set(A, **state)
            self.assertIn(f"but you are too {why} to work now.", agent.notes(self.db, A)[1])
        self.set(A, coins=6, illness=0)
        self.assertNotIn("too little for", agent.notes(self.db, A)[1])

    def test_the_other_is_told_what_is_asked(self):
        seen = []

        class Told(Plan):
            def turn(self, db, actor, other, lines, choices, reason=""):
                seen.append(favors.request(db, actor, other))
                return super().turn(db, actor, other, lines, choices, reason)

        for state, move, answer, facts in (
                (dict(illness=60, medicine=0), "errand:medicine", "refuse:errand",
                 ("Wizard asks you to buy them a dose of medicine", "need not go now, only within 2 days", "takes 90 minutes", "You pay 6 coins", "too sick to walk to town")),
                (dict(illness=0, coins=2), "borrow:coins", "refuse:loan", ("Wizard asks to borrow 8 coins for 3 days. You would have 12 left until then.",))):
            self.set(A, **state)
            seen.clear()
            with self.db:
                self.db.execute("DELETE FROM observations WHERE kind='denied'")
                sim.talk(self.db, A, B, Told(move, answer), "", favor=move)
            self.assertEqual(seen[0], "")
            for fact in facts:
                self.assertIn(fact, seen[1])
            self.assertIsNone(self.db.execute("SELECT 1 FROM meta WHERE key='asking'").fetchone())

    def test_facts_about_being_hungry(self):
        for hunger, told, costs in ((30, False, False), (50, True, False), (80, True, True)):
            self.set(A, hunger=hunger)
            notes = agent.notes(self.db, A)[1]
            self.assertEqual(("Only eating eases your hunger. It keeps growing, also while you rest or sleep" in notes, "costs you energy and good mood" in notes), (told, costs))

    def test_too_few_coins_to_lend(self):
        self.set(A, coins=2)
        self.set(B, coins=7)
        self.assertEqual(self.ask("borrow:coins", "refuse:loan"), ["refuse:loan"])

    def lend(self):
        self.set(A, coins=2)
        self.ask("borrow:coins", "accept:loan")
        self.set(A, coins=2)

    def test_unpaid_debt(self):
        self.lend()
        trust, hurt = self.bond(B, A, "trust"), self.bond(B, A, "resentment")
        self.assertNotIn("remind:debt@Wizard", self.options(B))
        self.at(favors.DUE)
        self.assertLess(self.bond(B, A, "trust"), trust)
        self.assertEqual(self.bond(B, A, "resentment"), hurt+favors.UNPAID)
        self.assertIn("Wizard did not pay you back in time", self.memories(B))
        self.assertLess(warmth(self.db, B, START+favors.DUE).get(A, 0), 2)
        self.at(favors.DUE+20*DAY)
        self.assertEqual(self.bond(B, A, "trust"), trust-6)
        self.assertEqual(len(favors.every(self.db)), 1)
        self.assertIn("It was due 20 days ago.", self.own(A))
        # They can say sorry, and paying back counts as making amends.
        self.assertIn("not paying Knight back in time", self.options(A)["apologize@Knight"][0])
        self.set(A, coins=20)
        self.do("repay@Knight", A)
        now = sim.Clock(self.db).minute
        self.assertEqual([what for _, what in apologies.incidents(self.db, A, B, now)[0].amends], ["paid back"])

    def test_more_time(self):
        self.lend()
        self.assertNotIn("delay:debt@Knight", self.options(A))
        for n in range(2):
            self.at(favors.DUE-60 + n*favors.LONGER)
            self.assertIn("delay:debt@Knight", self.options(A))
            self.ask("delay:debt", "accept:delay")
            self.assertNotIn("delay:debt@Knight", self.options(A))
        self.at(favors.DUE + 2*favors.LONGER - 60)
        self.assertNotIn("delay:debt@Knight", self.options(A))
        self.assertNotIn("did not pay", self.memories(B))
        self.at(favors.DUE + 2*favors.LONGER)
        self.assertIn("did not pay", self.memories(B))

    def test_reminding(self):
        for coins, offered, answer in ((2, ["soon:debt", "refuse:debt"], "refuse:debt"),
                                       (9, ["pay:debt", "soon:debt", "refuse:debt"], "pay:debt")):
            self.setUp()
            self.lend()
            self.at(favors.DUE)
            self.set(A, coins=coins)
            trust = self.bond(B, A, "trust")
            self.assertEqual(self.ask("remind:debt", answer, B, A), offered)
            if answer == "pay:debt":
                self.assertEqual((self.value(A, "coins"), self.value(B, "coins")), (1, 20))
                self.assertFalse(favors.every(self.db))
            else:
                self.assertLess(self.bond(B, A, "trust"), trust)
                self.assertNotIn("remind:debt@Wizard", self.options(B))
                self.at(favors.DUE+favors.AGAIN)
                self.assertIn("remind:debt@Wizard", self.options(B))

    def test_letting_it_go(self):
        self.lend()
        self.assertNotIn("forgive@Wizard", self.options(B))
        self.at(favors.DUE)
        self.do("forgive@Wizard", B)
        self.assertFalse(favors.every(self.db))
        self.assertIn("Knight let you off a debt", self.memories(A))
        self.setUp()
        self.lend()
        self.at(favors.DUE-60)
        self.ask("delay:debt", "forgive:delay")
        self.assertFalse(favors.every(self.db))

    def test_only_the_two_know_until_told(self):
        self.lend()
        self.set("Ranger", location="camp")
        self.assertNotIn("coins", str({k: v for k, v in context(self.db, "Ranger").items() if k != "Coins"}))
        said = news(self.db, B, "Ranger", START)
        self.assertIn("You lent Wizard some coins just now.", said.values())
        key = next(k for k, text in said.items() if "lent" in text)
        with self.db:
            sim.talk(self.db, B, "Ranger", Plan(f"tell:{key}", "talk", "end"), "")
        self.assertIn("Knight told you that", self.memories("Ranger"))

    def test_asleep(self):
        self.set(A, illness=60, sleepiness=90)
        with self.db:
            sim.start(self.db, "sleep", A)
            favors.add(self.db, kind="errand", buyer=B, asker=A, item="medicine", made=START)
        self.set(B, medicine=1)
        self.assertFalse(favors.acts(self.db, B))

    def test_answers_without_a_model(self):
        view = perspective(self.db, B)
        for traits, choices, expected in (
                (dict(compassion=90, duty=90), ["accept:errand", "refuse:errand"], "accept:errand"),
                (dict(compassion=0, duty=0), ["accept:errand", "refuse:errand"], "refuse:errand"),
                (dict(compassion=0, wealth=100, coins=8), ["accept:loan", "give:loan", "refuse:loan"], "refuse:loan"),
                (dict(compassion=100, wealth=0, coins=40), ["accept:loan", "give:loan", "refuse:loan"], "give:loan"),
                (dict(duty=80), ["pay:debt", "soon:debt", "refuse:debt"], "pay:debt")):
            attrs = {**view.attributes, **traits}
            self.assertEqual(favors.answer(sim.replace(view, attributes=attrs), A, choices, 0)[0], expected)
        for name in favors.VOICE:
            for choice in ("errand:medicine", "borrow:coins", "delay:debt", "remind:debt", "accept:loan", "give:loan", "refuse:errand", "forgive:delay", "pay:debt", "soon:debt"):
                self.assertTrue(favors.say(name, choice))

    def test_scores_bring_medicine_to_the_sick(self):
        self.set(A, illness=60, pride=0)
        self.set(B, compassion=90, duty=90)
        with self.db:
            for name in (A, B):
                goals.later(self.db, name, START+9*DAY)
            sim.talk(self.db, A, B, social, "", favor="errand:medicine")
            sim.set_auto(self.db, True)
        sim.advance(self.db, START+DAY)
        self.assertTrue(self.db.execute("SELECT 1 FROM observations WHERE observer=? AND kind='errand'", (A,)).fetchone())

    def test_restart(self):
        def village():
            db = stage(A, coins=2)
            self.addCleanup(db.close)
            with db:
                for name in ("Knight", "Cleric", "Ranger"):
                    change(db, name, location="camp", coins=20)
                change(db, "Ranger", illness=60)
                favors.owe(db, A, B, 8, START-favors.DUE+300, "a loan")
                sim.set_auto(db, True)
            return db
        whole, steps = village(), village()
        sim.advance(whole, START+3*DAY)
        for i in range(1, 25):
            sim.advance(steps, START+i*180)
            if i == 7:
                copy = sqlite3.connect(":memory:")
                self.addCleanup(copy.close)
                steps.backup(copy)
                steps = copy
        for table in TABLES:
            fields = "id,actor,target,note" if table == "journal" else "*"
            query = f"SELECT {fields} FROM {table} ORDER BY rowid"
            self.assertEqual(whole.execute(query).fetchall(), steps.execute(query).fetchall(), table)
