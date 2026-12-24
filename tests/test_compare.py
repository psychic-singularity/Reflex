import unittest

from benchmarks.compare import ROOT, check_pairs, read


class ComparisonTest(unittest.TestCase):
    def setUp(self):
        self.original = read(ROOT / "trials.csv")
        self.replay = [dict(row, pause_before_ms="30000") for row in self.original]

    def test_matching_rows(self):
        check_pairs(self.original, self.replay)

    def test_order_changed(self):
        self.replay.reverse()
        with self.assertRaisesRegex(ValueError, "Mismatched input"):
            check_pairs(self.original, self.replay)

    def test_missing_cooldown(self):
        self.replay[1]["pause_before_ms"] = "0"
        with self.assertRaisesRegex(ValueError, "Short pause"):
            check_pairs(self.original, self.replay)

    def test_rate_limit_backoff(self):
        i = next(i for i,r in enumerate(self.original) if "429" in r["provider"])
        self.replay[i+1]["pause_before_ms"] = "10000"
        with self.assertRaisesRegex(ValueError, "Short pause"):
            check_pairs(self.original, self.replay)
