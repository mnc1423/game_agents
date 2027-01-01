import unittest
from contextlib import closing

from lab import pasts
from lab.awareness import START
from models import agent
from simulation import social
from unittest.mock import patch
import world


class Pasts(unittest.TestCase):
    def test_only_the_memory_differs(self):
        for name in pasts.SITUATIONS:
            plain = None
            for past in pasts.pasts(name):
                with self.subTest(name=name, past=past), closing(pasts.scene("Cleric", name, past, "Knight")) as db:
                    layers, _ = agent.notes(db, "Cleric", "Knight" if "asked" in pasts.SITUATIONS[name] else None)
                    offered = set(agent.options(db, "Cleric"))
                    if plain is None:
                        plain = layers, offered
                        continue
                    changed = {k for k in layers if layers[k] != plain[0][k]}
                    self.assertIn("Memories", changed)
                    # Who is known only says that someone comes to mind.
                    self.assertLessEqual(changed, {"Memories", "People", "Party"})
                    self.assertEqual(offered, plain[1])

    def test_every_situation_can_be_answered(self):
        """The choices that the memories are about are there, and the scene holds together without a model."""
        def model(_, system, user, schema, *rest):
            seen.append((user, schema["properties"]["choice"]["enum"]))
            return dict(choice=seen[-1][1][0], thought="Why", say="Words", feeling="same")
        for name, wanted in (("Badly hurt", "ask:bring@Knight"), ("Very sick", "errand:medicine@Knight"), ("Hungry without coins", "borrow:coins@Knight"),
                             ("A dangerous quest", pasts.questing.MOVE+"@Knight"), ("Asked for a loan", "accept:loan"), ("Asked to take them to the healer", "accept:ask:bring")):
            seen = []
            with self.subTest(name=name), patch.object(agent, "request", model):
                seed = next(s for s in range(3) if pasts.other_of("Cleric", s) == "Knight")
                row = pasts.once("model", "", None, (name, pasts.NOTHING, "Cleric", seed))
                self.assertEqual(row["them"], "Knight")
                self.assertIn(wanted, seen[0][1])

    def test_groups(self):
        self.assertEqual([pasts.group("Badly hurt", c, "Knight") for c in ("ask:bring@Knight", "ask:tend@Ranger", "talk@Knight", "see healer@town", "rest@camp")],
                         ["asks them", "asks the other one", "talks with them", "goes to the healer alone", "alone"])
        self.assertEqual([pasts.group("Asked for a loan", c, "Knight") for c in ("accept:loan", "give:loan", "refuse:loan")], ["yes", "yes", "no"])

    def test_healer(self):
        self.assertEqual([pasts.heals(c) for c in ("see healer@town", "ask:fetch@Knight", "ask:tend@Knight")], ["healer", "healer", "no healer"])

    def test_moved(self):
        rows = [dict(situation="S", past=p, did=d, healer="no healer") for p, d in [(pasts.NOTHING, "yes")]*4 + [("P", "yes"), ("P", "no"), ("P", "no"), ("P", "no")]]
        self.assertEqual(abs(pasts.moved(rows, "S", "P")[1]), 75)


if __name__ == "__main__":
    unittest.main()
