"""Decisions are saved with what led to them, and can be asked again without one fact."""
import json
import unittest
from unittest.mock import patch

from lab import awareness as L
from models import agent, why

A, B = "Wizard", "Knight"


def answer(model, system, user, schema, base, token, seed, temp, limit):
    """Sleeps when told of being sick, otherwise studies."""
    agent.ASKED.last = dict(model=model, system=system, user=user, schema=schema, temp=temp, limit=limit)
    picks = schema["properties"]["choice"]["enum"]
    pick = next(c for c in picks if c.startswith("sleep@" if "sick" in system else "study@"))
    return dict(choice=pick, thought="I am sick and have no coins to spare.", say="Goodnight.")


class Why(unittest.TestCase):
    def setUp(self):
        self.db = L.stage(A, coins=0)
        self.addCleanup(self.db.close)
        with self.db:
            L.change(self.db, A, illness=80, hunger=75, medicine=0)
            L.change(self.db, B, location="camp")
        with patch.object(agent, "request", answer), self.db:
            self.pick = agent.Mind("Test", "http://x")(self.db, A)
        self.saved = why.recent(self.db, A)[0]
        self.asked, _ = why.load(self.db, self.saved["id"])

    def part(self, key):
        return next((p for p in self.saved["parts"] if p["key"] == key), None)

    def test_a_decision_is_saved_with_what_led_to_it(self):
        self.assertEqual((self.saved["choice"], self.saved["actor"], self.saved["minute"]), (self.pick["choice"], A, L.START))
        self.assertIn(self.pick["choice"], self.saved["choices"])
        self.assertIn("very sick", self.part("illness")["facts"])
        self.assertEqual(self.part("hunger")["facts"][:2], ["very hungry", "Only eating eases your hunger."])
        self.assertTrue(self.part("illness")["mentioned"] and self.part("coins")["mentioned"])
        self.assertFalse(self.part("hunger")["mentioned"])
        self.assertTrue(self.part("hunger")["urgent"])
        self.assertEqual((self.part("company")["group"], self.part("company")["facts"]), ("Situation", ["Knight is here with you."]))

    def test_taking_it_apart_loses_nothing(self):
        for group in (dict(hunger=80), dict(fatigue=80, pain=50, health=40), dict(grief=60, stress=50), {}):
            db = L.stage(B)
            with db:
                L.change(db, B, **group)
            _, opening = agent.notes(db, B)
            user = "What you can do now:\n- wait: wait" + agent.limits(db, B)
            self.assertEqual(why.Asked(opening+"Decide.", user).without(), (opening+"Decide.", user))
            db.close()

    def test_a_fact_is_gone_everywhere(self):
        system, user = why.Asked(self.asked["system"], self.asked["user"]).without("illness")
        for word in ("sick", "illness passes", "medicine helps", "too weak"):
            self.assertNotIn(word, system)
        self.assertNotIn("you are too sick", user)
        self.assertIn("very hungry", system)
        self.assertEqual(user.split("\nNot possible")[0], self.asked["user"].split("\nNot possible")[0])

    def test_asking_again(self):
        with patch.object(agent, "request", answer):
            before = why.again(self.asked, None, "", None)
            without = why.again(self.asked, "illness", "", None)
            other = why.again(self.asked, "hunger", "", None)
            with self.assertRaises(ValueError):
                why.again(self.asked, "nonsense", "", None)
        self.assertEqual(before, {self.pick["choice"]: why.TRIES})
        self.assertEqual(why.verdict(self.pick["choice"], before, without)["effect"], "clear")
        self.assertEqual(why.verdict(self.pick["choice"], before, other)["effect"], "none")
        self.assertEqual(self.db.execute("SELECT count(*) FROM decisions").fetchone(), (1,))

    def test_small_differences_are_not_called_clear(self):
        for after, effect in ((8, "none"), (6, "none"), (5, "maybe"), (3, "clear")):
            self.assertEqual(why.verdict("a", {"a": 8}, {"a": after, "b": 8-after})["effect"], effect)
        self.assertEqual(why.verdict("a", {"b": 7, "a": 1}, {"b": 1})["choice"], "b")
        self.assertEqual(why.verdict("a", {"a": 5, "b": 3}, {"a": 2, "b": 6})["effect"], "close")

    def test_news_stays_together(self):
        notes = ("Situation: It is night, 01:22. You are at camp. A festival opens in town in 17 hours and lasts until 22:00 that evening. "
                 "Anyone may go, alone or with others. 7 portions of camp food were stolen. You learned of it 1 day ago. Cleric is here with you, asleep.")
        asked = why.Asked("You are Wizard.\n"+why.START+notes+"\n\nDecide.", "What you can do now:\n- wait: wait")
        self.assertEqual({p["label"]: len(p["facts"]) for p in asked.parts("")}, {"Time and place": 2, "Festival": 2, "Theft": 2, "Who is here": 1})

    def test_a_reason_without_a_source_is_flagged(self):
        db = L.stage(B)
        with patch.object(agent, "request", lambda *a: answer(*a) | dict(thought="A storm is coming.")), db:
            agent.Mind("Test", "http://x")(db, B)
        self.assertEqual(why.recent(db, B)[0]["odd"], ["Weather"])
        db.close()

    def test_only_the_latest_are_kept(self):
        with patch.object(agent, "KEPT", 3), self.db:
            for minute in range(6):
                agent.record(self.db, minute, A, "decide", self.asked, dict(choice="x"))
        self.assertEqual([m for m, in self.db.execute("SELECT minute FROM decisions ORDER BY id")], [3, 4, 5])


if __name__ == "__main__":
    unittest.main()
