"""The replayed days, with a stand-in for the model."""
import unittest
from unittest.mock import patch

from characters import prompts
from lab import resting
from models import agent


class RestingLab(unittest.TestCase):
    def test_only_the_words_about_rest_change(self):
        user = f"- rest@camp: rest at camp, {prompts.RECOVERY['rest']}\n- train: you are too tired or hurt until you rest"
        self.assertEqual(resting.reworded(user, resting.SAME), user)
        self.assertEqual(resting.reworded(user, resting.PLAIN), user.replace(" until you rest", ""))
        self.assertIn("eases 1/10 of the tiredness", resting.reworded(user, resting.WORTHS))

    def test_replays_every_moment_in_each_round(self):
        def answer(model, system, user, schema, *_):
            keys = schema["properties"]
            if "say" in keys and "feeling" not in keys:
                agent.ASKED.last = dict(model=model, system=system, user=user, schema=schema, temp=.6, limit=160)
                pick = next(c for c in keys["choice"]["enum"] if c.startswith("rest@") == ("1/10" not in user))
                return dict(choice=pick, thought="So.", say="Hm.")
            pick = keys["choice"]["enum"][0]
            return {k: pick if k == "choice" else v["enum"][0] if "enum" in v else "So it is." for k, v in keys.items()}
        moment = dict(asked=dict(system="", user=f"- rest@camp: {prompts.RECOVERY['rest']}", temp=.6, limit=160,
                                 schema=dict(properties=dict(choice=dict(enum=["rest@camp", "wait"]), thought={}, say={}))))
        with patch.object(agent, "request", answer), patch("builtins.print"):
            found = resting.measure("m", "http://x", None, [moment]*3)
        self.assertEqual([resting.rests(found[label]) for label in (resting.SAME, resting.PLAIN, resting.WORTHS)], [3, 3, 0])


if __name__ == "__main__":
    unittest.main()
