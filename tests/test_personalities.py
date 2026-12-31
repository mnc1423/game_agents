import unittest

from characters.personalities import invitation


class PersonalityTests(unittest.TestCase):
    def test_same_fatigue_different_priorities(self):
        patrol = invitation(50, "patrol")
        rescue = invitation(50, "rescue")
        self.assertEqual(patrol["wizard"]["vote"], "rest")
        self.assertEqual(patrol["knight"]["vote"], "join")
        self.assertEqual(rescue["wizard"]["vote"], "join")

    def test_pride_and_limit(self):
        self.assertEqual(invitation(85, "patrol")["knight"]["vote"], "rest")
        self.assertEqual(invitation(85, "duel")["knight"]["vote"], "join")
        self.assertEqual(invitation(100, "duel")["knight"]["vote"], "rest")
