import unittest
from unittest.mock import patch

from lab import cases, suppliers


class SupplierNoteTests(unittest.TestCase):
    def test_every_supplier_can_be_chosen_and_takes_the_same_number_of_turns(self):
        for name, case in suppliers.SUPPLIERS.items():
            with self.subTest(name):
                people = suppliers.names(case)
                self.assertEqual(0, suppliers.TRIES % len(people))
                for key in case.get("turns", people):
                    self.assertIn(key, case["options"])
                text = case["request"]+" ".join([*case["options"].values(), *(fact[2] for fact in case["facts"])])
                for person in people:
                    self.assertIn(person, text)

    def test_only_the_note_differs(self):
        for name, case in suppliers.SUPPLIERS.items():
            person = suppliers.names(case)[0]
            plain = cases.prompt(suppliers.noted(case, None))
            for kind, text in suppliers.notes(case, person).items():
                with self.subTest(name, kind=kind):
                    told = cases.prompt(suppliers.noted(case, text))
                    self.assertEqual(plain, told.replace(f"- {text}\n", "") if text else told)
                    self.assertEqual(kind in ("Good", "Bad", "Bad, with details"), bool(text) and person in text)

    def test_counts_the_supplier_who_was_in_the_note(self):
        case = suppliers.SUPPLIERS["steel"]
        with patch.object(cases, "ask", return_value=dict(choice="Brandt Steel", reason="Brandt Steel is fine.")):
            found = suppliers.measure("model", "base", "token", case)
        for row in found.values():
            self.assertEqual((16, 16), (row["turned"], row["named"]))


if __name__ == "__main__":
    unittest.main()
