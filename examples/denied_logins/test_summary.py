import copy
import unittest

from summary import denied_counts


class TestSummary(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(denied_counts([]), {})

    def test_allow(self):
        self.assertEqual(denied_counts([dict(account="user-003", outcome="allowed")]), {})

    def test_malformed(self):
        data = [None, "raw", {}, {"account": []}, {"outcome": "denied", "account": 5}]
        self.assertEqual(denied_counts(data), {})

    def test_unapproved_identifiers(self):
        for key in ("user-001\n", "user-１２３", "real-name", "user-9"):
            self.assertFalse(denied_counts([dict(account=key, outcome="denied")]))

    def test_repeated(self):
        event = dict(account="user-055", outcome="denied")
        self.assertEqual(denied_counts([event, event]), {"user-055": 2})

    def test_mixed_no_mutation_or_extra_fields(self):
        rows = [dict(account="user-002", outcome="denied", comment="omit me"),
                dict(account="user-001", outcome="denied"),
                dict(account="user-001", outcome="allowed")]
        saved = copy.deepcopy(rows)
        self.assertEqual(denied_counts(rows), {"user-001": 1, "user-002": 1})
        self.assertEqual(rows, saved)


if __name__ == "__main__":
    unittest.main()
