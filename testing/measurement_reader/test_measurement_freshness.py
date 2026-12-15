import unittest
from datetime import datetime, timezone

from aic_app import SrsranReaderApp


class TestMeasurementFreshness(unittest.TestCase):

    def setUp(self):
        self.now = datetime(
            2026, 12, 15, 15, 20, 30,
            tzinfo=timezone.utc
        )

    def check(self, timestamp):
        return SrsranReaderApp._check_freshness(
            timestamp, now=self.now
        )

    def test_fresh_measurement(self):
        result = self.check("2026-12-15T15:20:28Z")

        self.assertEqual(result["status"], "fresh")
        self.assertEqual(result["age_seconds"], 2.0)

    def test_stale_measurement(self):
        result = self.check("2026-12-15T15:19:30Z")

        self.assertEqual(result["status"], "stale")
        self.assertEqual(result["age_seconds"], 60.0)

    def test_exact_freshness_boundary(self):
        result = self.check("2026-12-15T15:20:00Z")

        self.assertEqual(result["status"], "fresh")
        self.assertEqual(result["age_seconds"], 30.0)

    def test_just_beyond_freshness_boundary(self):
        result = self.check(
            "2026-12-15T15:19:59.999Z"
        )

        self.assertEqual(result["status"], "stale")

    def test_missing_timestamp(self):
        result = self.check(None)

        self.assertEqual(result["status"], "missing")
        self.assertIsNone(result["age_seconds"])

    def test_invalid_timestamp(self):
        result = self.check("invalid timestamp")

        self.assertEqual(result["status"], "invalid")
        self.assertIsNone(result["age_seconds"])

    def test_missing_timezone(self):
        result = self.check("2026-12-15T15:20:28")

        self.assertEqual(result["status"], "invalid")

    def test_future_timestamp(self):
        result = self.check("2026-12-15T15:20:35Z")

        self.assertEqual(result["status"], "future")
        self.assertEqual(result["age_seconds"], -5.0)

    def test_nanosecond_timestamp(self):
        result = self.check(
            "2026-12-15T15:20:28.123456789Z"
        )

        self.assertEqual(result["status"], "fresh")
        self.assertAlmostEqual(
            result["age_seconds"], 1.877
        )

    def test_non_string_timestamp(self):
        result = self.check(123456789)

        self.assertEqual(result["status"], "invalid")

    def test_timezone_offset(self):
        result = self.check(
            "2026-12-15T16:20:28+01:00"
        )

        self.assertEqual(result["status"], "fresh")
        self.assertEqual(result["age_seconds"], 2.0)

    def test_zero_age(self):
        result = self.check("2026-12-15T15:20:30Z")

        self.assertEqual(result["status"], "fresh")
        self.assertEqual(result["age_seconds"], 0.0)


if __name__ == "__main__":
    unittest.main()