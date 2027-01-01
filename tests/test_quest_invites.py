import io
import json
import sqlite3
import unittest
from unittest.mock import patch

from actions import lost
from actions.questing import EXTRA, MINUTES, MOVE
from simulation import invites
from tests.test_quests import A, B, C, D, START, MORNING, Party, stage, change, quests, sim, agent, perspective


class Invitations(unittest.TestCase):
    def setUp(self):
        self.db = stage(A)
        for n in (B, C, D):
            change(self.db, n, location="camp")
        quests.post(self.db, START, "mine")
        self.mind = agent.Mind("test", "http://test.invalid")
        self.request = agent.request
        self.mock = self.enterContext(patch.object(agent, "request", return_value=self.reply()))
        self.addCleanup(lambda: self.db.close())

    def reply(self, choice=invites.YES, say="Yes."):
        return dict(choice=choice, say=say, thought="Private reason.")

    def stamp(self):
        return dict(quest=START, revision=len(quests.get(self.db).get("offers", [])))

    def ask(self, members=(A,B), bonus=0, **terms):
        invites.apply(self.db, START, dict(self.stamp(), members=list(members), bonus=bonus, **terms), mind=self.mind)
        return quests.overview(self.db, START)["invite"]["current"]

    def notes(self, actor):
        return " ".join(agent.notes(self.db, actor)[0]["Quest"])

    def test_revision_restart_and_limit(self):
        first = self.ask()
        self.assertNotIn("Private reason", json.dumps(first))
        self.assertNotIn("Private reason", self.notes(A))
        self.assertEqual(self.mind.calls, 2)
        self.db.commit()
        data = self.db.serialize()
        self.db.close()
        self.db = sqlite3.connect(":memory:")
        self.db.deserialize(data)
        self.assertEqual(first, self.ask((B,A)))
        self.assertEqual(self.mind.calls, 2)
        self.ask(bonus=10)
        self.assertEqual(self.mind.calls, 4)
        for _ in range(3):
            self.assertEqual(first, self.ask())
        self.assertEqual(self.mind.calls, 4)
        with self.assertRaises(ValueError):
            self.ask()
        invites.apply(self.db, START, self.stamp(), True)

    def test_record_and_separate_answers(self):
        self.mock.side_effect = self.request

        def response(line):
            content = json.dumps(self.reply(say=line))
            return io.BytesIO(json.dumps(dict(choices=[dict(message=dict(content=content))])).encode())
        with patch.object(agent, "urlopen", side_effect=[response("My own line."), response("I shall come.")]) as asked:
            offer = self.ask(bonus=10)
        self.assertNotIn("Private reason", json.dumps(offer))
        self.assertNotIn("My own line.", json.loads(asked.call_args.args[0].data)["messages"][0]["content"])
        rows = self.db.execute("SELECT actor,result FROM decisions WHERE kind='invite'").fetchall()
        self.assertEqual(len(rows), 2)
        for name, result in rows:
            self.assertEqual(json.loads(result)["thought"], "Private reason.")
            self.assertEqual(json.loads(result)["say"], offer["answers"][name]["say"])

    def test_perceived_signs_and_scores(self):
        change(self.db, C, location="inn", health=30)
        change(self.db, A, confidence=100, pride=100, caution=0, adventure=100, courage=100)
        self.db.execute("UPDATE relations SET bond=json_set(bond,'$.trust',100,'$.friendship',100) WHERE source=?", (A,))
        group = dict(kind="mine", quest=START, leader=None, members=dict.fromkeys([A,B,C], 0))
        view = perspective(self.db, A)
        choices = invites.options(self.db, view, group, [A,B,C,D])
        self.assertNotIn("rest:"+C, choices)
        self.assertEqual(invites.score(self.db, view, group, choices), "with:"+D)
        change(self.db, C, location="camp")
        choices = invites.options(self.db, view, group, [A,B,C,D])
        self.assertEqual(invites.score(self.db, view, group, choices), "rest:"+C)
        change(self.db, C, health=100)
        self.assertEqual(invites.score(self.db, view, group, invites.options(self.db, view, group, [A,B,C,D])), "with:"+D)

    def test_terms(self):
        self.db.execute("UPDATE relations SET bond=json_set(bond,'$.trust',100,'$.friendship',100) WHERE source=? AND target=?", (A,D))
        change(self.db, C, health=30)
        self.db.execute("UPDATE relations SET bond=json_set(bond,'$.resentment',100) WHERE source=? AND target=?", (A,B))
        for bonus, choice, roster in ((0, "with:"+D, [A,B,C,D]), (10, "rest:"+C, [A,B]), (20, "without:"+B, [A,C])):
            self.mock.side_effect = [self.reply(choice, "My request."), self.reply(), self.reply()]
            old = self.ask([A,B,C], bonus)
            self.assertEqual(old["answers"][A]["choice"], choice)
            self.assertNotIn("My request.", self.mock.call_args.args[1])
            self.mock.side_effect = None
            new = self.ask(roster, grant=A)
            self.assertTrue(new["ready"])
            self.assertIn("met your condition", self.notes(A))
            self.assertNotIn("My request.", self.notes(B))
        self.assertIn("left you out", self.notes(C))
        self.assertNotIn("to rest", self.notes(C))

    def test_pay_and_leaving(self):
        self.mock.side_effect = [self.reply(invites.MORE), self.reply()]
        self.ask()
        with self.assertRaises(ValueError):
            invites.apply(self.db, START, self.stamp(), True)
        self.mock.side_effect = None
        self.ask(bonus=20, grant=A)
        invites.apply(self.db, START, self.stamp(), True)
        group = quests.party(self.db)
        self.assertIsNone(group["leader"])
        self.assertIn("agreed with the innkeeper", self.notes(A))
        self.assertNotIn("None", self.notes(B))
        self.assertFalse(quests.can_ask(self.db, A, C, START))
        self.assertEqual(quests.share(group, A)-quests.share(group, B), EXTRA)
        self.db.commit()
        sim.advance(self.db, MORNING, Party())
        self.assertEqual(quests.get(self.db)["phase"], "out")
        before = {n: perspective(self.db, n).attributes["coins"] for n in (A,B)}
        with patch.object(quests, "odds", return_value=101):
            sim.advance(self.db, MORNING+MINUTES)
        for n in before:
            self.assertEqual(perspective(self.db, n).attributes["coins"]-before[n], quests.share(group, n))

    def test_invalid_and_unavailable(self):
        change(self.db, C, location=lost.PLACE)
        change(self.db, D, sleepiness=85)
        sim.start(self.db, "sleep", D, "camp")
        for bad in (dict(members=[A]), dict(members=[A,A]), dict(members=[A,C]), dict(members=[A,D]),
                    dict(members=[A,{}]), dict(bonus=False), dict(bonus=5), dict(revision=True), dict(grant=A), dict(mind="x")):
            with self.assertRaises(ValueError):
                invites.apply(self.db, START, dict(self.stamp(), members=[A,B], bonus=0) | bad)
        change(self.db, B, health=10)
        self.ask()
        self.assertEqual(self.mind.calls, 2)

    def test_new_morning_and_expiry(self):
        self.ask()
        with self.assertRaises(ValueError):
            invites.apply(self.db, MORNING, self.stamp(), True)
        quests.expire(self.db, START + quests.OPEN)
        self.assertIsNone(quests.overview(self.db, START + quests.OPEN))
        with self.assertRaises(ValueError):
            self.ask()

    def test_scores_after_failure(self):
        self.mock.side_effect = OSError()
        first = self.ask()
        self.assertEqual(self.mind.calls, 1)
        self.assertTrue(self.mind.failed)
        self.assertEqual(first, self.ask())

    def test_one_bad_answer_is_asked_again(self):
        self.mock.side_effect = [dict(choice="maybe", thought="t", say="s"), self.reply(), self.reply()]
        self.assertTrue(self.ask()["ready"])
        self.assertFalse(self.mind.failed)

    def test_the_offers_are_forgotten_with_the_quest(self):
        self.ask()
        self.assertIn("innkeeper asked you", self.notes(A))
        quests.put(self.db, None)
        self.assertEqual(invites.memories(self.db, A), [])

    def test_another_party(self):
        change(self.db, A, location="inn")
        quests.notice(self.db, A, START)
        change(self.db, A, location="camp")
        self.ask()
        sim.talk(self.db, A, B, Party(MOVE, invites.YES), "", favor=MOVE)
        self.assertNotIn("offers", quests.get(self.db))
        with self.assertRaises(ValueError):
            self.ask()
