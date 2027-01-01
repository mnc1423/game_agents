import unittest
from collections import Counter
from unittest.mock import patch

from actions.questing import MINUTES, MOMENTS, QUESTS
from tests.test_quests import A, B, C, D, MORNING, Party, stage, change, sim, quests, agent, memory_text, recall, occupied, perspective
from simulation import happenings

HALF = MORNING + MINUTES//2
END = MORNING + MINUTES


class Picks(Party):
    def __init__(self, choices):
        super().__init__()
        self.choices = choices
        self.calls = []

    def moment(self, db, actor, scene, earlier, options):
        self.calls.append((actor, earlier))
        return dict(choice=self.choices.get(actor, "careful"), thought="My reason.")


class Moments(unittest.TestCase):
    def setUp(self):
        self.db = stage(A)
        self.addCleanup(self.db.close)

    def leave(self, members, kind="mine"):
        db = self.db
        for n in members:
            change(db, n, location="camp")
        quests.put(db, dict(id=1, kind=kind, phase="open", asked={}))
        quests.put(db, dict(quest=1, kind=kind, leader=A, leaves=MORNING, members=dict.fromkeys(members, 0), dropped=[]), "party")
        db.execute("UPDATE meta SET value=? WHERE key='minute'", (str(MORNING),))
        quests.muster(db, MORNING, Party())
        db.commit()
        sim.advance(db, MORNING, Party())

    def test_story_and_order(self):
        db = self.db
        self.leave([A, B, C])
        mind = Picks({A: "press", B: "back"})
        sim.advance(db, HALF, mind)
        group = quests.party(db)
        self.assertEqual([earlier for _, earlier in mind.calls], [dict(list(group["choices"].items())[:i]) for i in range(3)])
        self.assertEqual({n for n, _ in mind.calls}, {A, B, C})
        self.assertIn(group["moment"], quests.overview(db, HALF)["text"])
        self.assertIn("You pressed on", quests.described(db, A, HALF)[0])
        self.assertEqual(db.execute("SELECT count(*) FROM journal WHERE note LIKE '%My reason.%'").fetchone()[0], 3)
        with patch.object(quests, "odds", return_value=100):
            sim.advance(db, END, mind)
        self.assertEqual([perspective(db, n).attributes["coins"] for n in (A, B, C)], [74, 24, 74])
        self.assertTrue(any(B+" turned back" in memory_text(A, e) and group["moment"][:-1] in e.fact for e in recall(db, A, END, 20)))
        self.assertFalse(occupied(db) & {A, B, C})

    def test_too_few(self):
        self.leave([A, B])
        sim.advance(self.db, END, Picks({A: "back"}))
        for n in (A,B):
            a = perspective(self.db, n).attributes
            self.assertEqual((a["coins"], a["health"], a["location"]), (24,100,"camp"))
        self.assertFalse(quests.party(self.db))

    def test_old_save(self):
        self.leave([A, B])
        with self.db:
            self.db.execute("DELETE FROM events WHERE kind='moment'")
        with patch.object(quests, "odds", return_value=100):
            sim.advance(self.db, END)
        self.assertEqual(perspective(self.db, A).attributes["coins"], 74)
        self.assertFalse(quests.get(self.db))

    def test_wounds_and_memory(self):
        db = self.db
        self.leave([A, B, C])
        snapshot = db.serialize()
        def finish(choice):
            db.deserialize(snapshot)
            with patch.object(quests, "odds", return_value=0):
                sim.advance(db, END, Picks({A: choice, B: "press"}))
            return [perspective(db, n).attributes["health"] for n in (A,B)]
        slow, fast, guard = finish("careful"), finish("press"), finish("protect@"+B)
        self.assertGreater(slow[0], fast[0])
        self.assertLess(guard[0], slow[0])
        self.assertGreater(guard[1], fast[1])
        self.assertGreater(perspective(db, B).attributes["gratitude"], 0)
        self.assertTrue(any("Wizard protected you on the quest" in memory_text(B, e) for e in recall(db, B, END, 20)))

    def test_chance(self):
        db = self.db
        self.leave([A, B])
        snapshot = db.serialize()
        for choice, won in (("press", True), ("careful", False)):
            db.deserialize(snapshot)
            sim.advance(db, HALF, Picks({A: choice, B: "protect@"+A}))
            with patch.object(quests, "odds", return_value=50), patch.object(happenings, "roll", return_value=50):
                sim.advance(db, END)
            self.assertEqual(perspective(db, A).attributes["coins"] > 24, won)

    def test_prompt(self):
        self.leave([A, B])
        options = quests.options(A, [A, B])
        with patch.object(agent, "request", return_value=dict(choice="protect@"+C, thought="t")) as ask:
            with self.assertRaises(ValueError):
                agent.moment("m", self.db, A, "Wolves surround the party.", {B: "press"}, options, base="x")
        system, user = ask.call_args.args[1:3]
        self.assertIn("Decide what you do.", system)
        self.assertIn("Wolves surround the party. Ranger pressed on.", system)
        self.assertIn("You are out with Ranger", system)
        for k, v in options.items():
            self.assertIn(f"- {k}: {v}", user)

    def test_whoever_it_happens_to_is_addressed(self):
        self.leave([A, B])
        with patch.object(agent, "request", return_value=dict(choice="press", thought="t")) as ask:
            for actor, said in ((A, "under you."), (B, f"under {A}.")):
                agent.moment("m", self.db, actor, f"The floor gives way under {A}.", {}, quests.options(actor, [A, B]), base="x")
                self.assertIn(said, ask.call_args.args[1])

    def test_model_and_fallback(self):
        db = self.db
        self.leave([A, B])
        mind = agent.Mind("m", "x")
        with patch.object(agent, "request", side_effect=[dict(choice="careful", thought="Loose stones."), OSError()]) as ask:
            sim.advance(db, HALF, mind)
        self.assertEqual(ask.call_count, 2)
        choices = quests.party(db)["choices"]
        first, second = choices
        self.assertEqual(choices[first], "careful")
        self.assertIn(first+" went carefully.", ask.call_args.args[1])
        self.assertIn(choices[second], quests.options(second, choices))

    def test_balance(self):
        db = self.db
        self.leave([A, B, C, D])
        db.execute("UPDATE meta SET value=? WHERE key='minute'", (str(HALF),))
        initial = quests.party(db)
        seen, counts = set(), Counter()
        before = after = 0
        for seed in range(600):
            db.execute("UPDATE meta SET value=? WHERE key='seed'", (str(seed),))
            kind = list(QUESTS)[seed%3]
            members = [A, B, C, D][:2+seed//3%3]
            quests.put(db, initial | dict(kind=kind, members=dict.fromkeys(members,0)), "party")
            quests.put(db, quests.get(db) | dict(kind=kind))
            db.execute("SAVEPOINT trial")
            quests.resolve(db, END)
            before += self.won()
            db.execute("ROLLBACK TO trial")
            quests.moment(db, HALF)
            group = quests.party(db)
            first = next(iter(group["choices"]))
            seen.add(next(scene for scene in MOMENTS[kind] if scene.format(name=first) == group["moment"]))
            counts.update(c.partition("@")[0] for c in group["choices"].values())
            if seed == 0:
                db.execute("ROLLBACK TO trial")
                quests.moment(db, HALF)
                self.assertEqual(quests.party(db), group)
            quests.resolve(db, END)
            after += self.won()
            db.execute("ROLLBACK TO trial")
            db.execute("RELEASE trial")
        self.assertEqual(set(counts), {"press","careful","protect","back"})
        self.assertEqual(len(seen), sum(map(len, MOMENTS.values())))
        self.assertLessEqual(abs(after-before), 60)

    def won(self):
        return bool(self.db.execute("SELECT 1 FROM observations WHERE kind='success' AND minute=?", (END,)).fetchone())
