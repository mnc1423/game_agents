from contextlib import closing
import tempfile
from pathlib import Path
import unittest

import world
from characters.personalities import invitation, MISSIONS


class WorldTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / 'test.sqlite3'
        world.init(self.path)

    def event(self, kind, revision=0, **kwargs):
        return world.snapshot(self.path, dict(actor="Wizard",target="Knight",
                                              kind=kind,revision=revision,**kwargs))

    def test_impulse(self):
        state = world.snapshot(self.path)
        def vote(state, fatigue, seed):
            return world.votes(state, fatigue, "patrol", seed=seed)["wizard"]

        seed = state["seed"]
        first = vote(state, 45, seed)
        world.init(self.path)
        self.assertEqual(first, vote(world.snapshot(self.path), 45, seed))
        rolls = [vote(state, 45, str(i)).get("roll", 0) for i in range(20)]
        self.assertGreater(len(set(rolls)), 1)
        seed = str(next(i for i, roll in enumerate(rolls) if roll))
        for i, values in enumerate([{"fatigue":40}, {"likes":"rain"}, {"trust":50}]):
            state = self.event("edit", i, values=values)
            self.assertEqual(vote(state, 46, seed)["roll"], vote(state, 45, seed)["roll"])
            self.assertEqual(vote(state, 45, seed)["roll"], rolls[int(seed)])

    def test_impulse_limits(self):
        from characters.personalities import evaluate, WIZARD
        def score(margin, roll, social=0):
            return evaluate(WIZARD, MISSIONS["patrol"], 45 + social - margin,
                            social=social, roll=roll)

        for margin in (-6, 6):
            self.assertEqual(score(margin, 3), score(margin, 0))
        for margin in (-5, 5):
            self.assertEqual(score(margin, 3)["margin"], margin + 3)
        self.assertEqual(score(-1, 5, -12), score(-1, 0, -12))
        joined = score(-1, 3)
        self.assertNotIn("cause", joined)
        self.assertTrue(joined["reason"].endswith("+3 impulse = 2"))

    def test_defaults(self):
        state = world.snapshot(self.path)
        for mission in MISSIONS:
            for fatigue in range(101):
                self.assertEqual(invitation(fatigue, mission), world.votes(state, fatigue, mission))

    def test_rescue_and_restart(self):
        state = self.event("rescued")
        self.assertEqual(state["edges"]["Knight"]["Wizard"]["trust"], 50)
        self.assertEqual(state["edges"]["Wizard"]["Knight"]["trust"], 70)
        self.assertEqual(world.votes(state,50,"patrol")["wizard"]["vote"],"join")
        world.init(self.path)
        self.assertEqual(world.snapshot(self.path), state)
        with self.assertRaises(world.StaleState):
            self.event("rescued")
        self.assertEqual(world.snapshot(self.path), state)

    def test_growth(self):
        for i in range(3):
            state = self.event("failure", i)
        self.assertEqual(state["characters"]["Wizard"]["caution"],32)
        self.assertEqual(state["characters"]["Knight"]["caution"],8)
        for i in range(3,6):
            state = self.event("success", i)
        self.assertEqual(state["characters"]["Wizard"]["caution"],30)

    def test_edit_and_validation(self):
        for changes in [dict(caution=-1),dict(trust=101),dict(mood=True),dict(experience=5)]:
            with self.assertRaises(ValueError):
                self.event("edit", values=changes)
        state = self.event("edit",values={"caution":0,"trust":100})
        self.assertEqual(state["revision"],1)
        self.assertEqual(state["characters"]["Wizard"]["caution"],0)
        self.assertEqual(state["edges"]["Wizard"]["Knight"]["trust"],100)

    def test_new_fields_persist_and_are_directional(self):
        from characters.attributes import DEFAULTS, RELATIONS, TEXT
        edits = {key: 61 for key in (*DEFAULTS, *RELATIONS)}
        edits.update(dict.fromkeys(TEXT, "봄의 숲"))
        state = self.event("edit", values=edits)
        world.init(self.path)
        self.assertEqual(world.snapshot(self.path), state)
        for key, value in edits.items():
            if key in RELATIONS:
                self.assertEqual(state["edges"]["Wizard"]["Knight"][key], value)
                self.assertEqual(state["edges"]["Knight"]["Wizard"][key], RELATIONS[key])
            else:
                self.assertEqual(state["characters"]["Wizard"][key], value)

    def test_preserve_old_save(self):
        import sqlite3
        self.event("edit",values={"pride":73,"friendship":74})
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("DROP TABLE meta")
            db.execute("UPDATE characters SET profile=json_remove(profile, '$.energy', '$.likes')")
            db.execute("UPDATE relations SET bond=json_remove(bond, '$.rivalry')")
        world.init(self.path)
        state = world.snapshot(self.path)
        self.assertRegex(state["seed"], "^[0-9a-f]{32}$")
        world.init(self.path)
        self.assertEqual(world.snapshot(self.path), state)
        self.assertEqual(state["revision"],1)
        self.assertEqual(state["characters"]["Wizard"]["pride"],73)
        self.assertEqual(state["characters"]["Wizard"]["energy"],100)
        self.assertEqual(state["characters"]["Wizard"]["likes"],"")
        self.assertEqual(state["edges"]["Wizard"]["Knight"]["friendship"],74)
        self.assertEqual(state["edges"]["Wizard"]["Knight"]["rivalry"],0)

    def test_saved_fatigue_and_rest(self):
        state = self.event("edit", values={"fatigue":96, "energy":0})
        self.assertEqual(world.votes(state,0,"patrol")["knight"]["vote"], "rest")
        state = self.event("rest",1)
        self.assertEqual(state["characters"]["Wizard"]["energy"],30)
        self.assertEqual(state["characters"]["Wizard"]["fatigue"],56)
        self.assertEqual(world.votes(state,0,"patrol")["knight"]["vote"], "join")

    def test_interests_and_emotions(self):
        state = self.event("edit",values={"combat":100})
        self.assertEqual(world.votes(state,40,"duel")["wizard"]["vote"],"join")
        state = self.event("edit",1,values={"fear":100})
        self.assertEqual(world.votes(state,40,"duel")["wizard"]["vote"],"rest")
        for invalid in [123, "x"*121]:
            with self.assertRaises(ValueError):
                self.event("edit",2,values={"likes":invalid})

    def test_legacy_roster_migration(self):
        import sqlite3
        state = self.event("betrayed")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE characters SET name='Lumi' WHERE name='Wizard'")
            db.execute("UPDATE relations SET source='Lumi' WHERE source='Wizard'")
            db.execute("UPDATE relations SET target='Lumi' WHERE target='Wizard'")
            db.execute("UPDATE journal SET actor='Lumi',note=replace(note,'Wizard','Lumi')")
        world.init(self.path)
        world.init(self.path)
        self.assertEqual(world.snapshot(self.path),state)

    def test_one_apology_per_grievance(self):
        start = world.snapshot(self.path)["edges"]["Wizard"]["Knight"]
        state = self.event("repair")
        self.assertEqual(state["edges"]["Wizard"]["Knight"], start)
        self.assertIn("changed nothing", state["journal"][0]["note"])
        self.event("betrayed", 1)
        state = self.event("repair", 2)
        bond = state["edges"]["Wizard"]["Knight"]
        self.assertEqual((bond["trust"], bond["resentment"]), (25, 15))
        world.init(self.path)
        state = self.event("repair", 3)
        self.assertEqual(state["edges"]["Wizard"]["Knight"], bond)
        state = self.event("edit", 4, values={"resentment": 40})
        state = self.event("repair", 5)
        self.assertEqual(state["edges"]["Wizard"]["Knight"]["resentment"], 25)

    def test_old_resentment_accepts_one_apology(self):
        import sqlite3
        self.event("betrayed")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE relations SET bond=json_remove(bond, '$.grievances')")
        world.init(self.path)
        edges = world.snapshot(self.path)["edges"]
        self.assertEqual(edges["Wizard"]["Knight"]["grievances"], 1)
        self.assertEqual(edges["Knight"]["Wizard"]["grievances"], 0)

    def test_refusal_causes(self):
        def vote(fatigue, name="wizard"):
            return world.votes(world.snapshot(self.path), fatigue, "patrol")[name]
        self.assertNotIn("cause", vote(0))
        self.assertEqual((vote(85, "knight")["cause"], vote(85, "knight")["tired"]), ("fatigue", "Knight"))
        self.event("betrayed")
        self.assertEqual(vote(40)["cause"], "relationship")
        self.assertEqual(vote(85)["cause"], "fatigue")
        self.event("edit", 1, values={"caution": 100, "trust": 50, "resentment": 0})
        self.assertEqual(vote(0)["cause"], "caution")
        self.event("edit", 2, values={"fatigue": 96})
        self.assertEqual((vote(0, "knight")["cause"], vote(0, "knight")["tired"]), ("fatigue", "Wizard"))
        self.event("edit", 3, values={"energy": 0})
        self.assertEqual(vote(0)["cause"], "energy")
