import json
import unittest

from lab.asking import TRIES, steady


class Steady(unittest.TestCase):
    def test_a_cut_off_answer_is_asked_again_with_another_seed(self):
        seeds = []
        def ask(job):
            seeds.append(job[-1])
            return json.loads('{"choice": "a"}' if len(seeds) == 2 else '{"choice": "a')
        self.assertEqual(dict(choice="a"), steady(ask, ("case", 5)))
        self.assertEqual(5, seeds[0])
        for turns in (2, 3, 4, 6):
            self.assertEqual(5 % turns, seeds[1] % turns)

    def test_it_gives_up_in_the_end(self):
        seeds = []
        def ask(job):
            seeds.append(job[-1])
            raise ValueError("never")
        with self.assertRaises(ValueError):
            steady(ask, (0,))
        self.assertEqual(TRIES, len(set(seeds)))


if __name__ == "__main__":
    unittest.main()
