"""A/B reports must detect changed or removed rows sharing a source key."""
import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.ab_fixture_diff import changed_rows


def row(monthly, product="OCI Storage"):
    return {"key": ["Storage", "Data Stored", 100.0, 4.0],
            "ociProduct": product, "monthly": monthly, "carried": False}


class FixtureDiffTest(unittest.TestCase):
    def test_changed_duplicate_is_not_hidden_by_unchanged_last_row(self):
        before, after, unchanged = row(4.0), row(8.0), row(2.0)
        changes = list(changed_rows([before, unchanged], [after, unchanged]))
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0][1:], (before, after))

    def test_identical_duplicate_removal_is_reported(self):
        duplicate = row(4.0)
        changes = list(changed_rows([duplicate, duplicate], [duplicate]))
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0][1:], (duplicate, None))

    def test_identical_duplicate_addition_is_reported(self):
        duplicate = row(4.0)
        changes = list(changed_rows([duplicate], [duplicate, duplicate]))
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0][1:], (None, duplicate))

    def test_reordering_duplicate_keys_is_not_a_change(self):
        first, second = row(4.0), row(8.0, "OCI Archive Storage")
        self.assertEqual(list(changed_rows([first, second, first],
                                           [first, first, second])), [])


if __name__ == "__main__":
    unittest.main()
