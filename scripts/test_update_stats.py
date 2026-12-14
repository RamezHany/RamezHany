"""Regression tests for the stats generator's fail-loud behavior."""
import io
import unittest
from unittest import mock

import update_stats


class ContributionsTests(unittest.TestCase):
    def test_scrape_miss_raises_instead_of_returning_zero(self):
        class Response(io.BytesIO):
            pass

        with mock.patch.object(update_stats, "fetch", return_value=Response(b"<html>no figures</html>")):
            with self.assertRaisesRegex(RuntimeError, "could not parse"):
                update_stats.contributions(2026)

    def test_scrape_hit_returns_the_count(self):
        class Response(io.BytesIO):
            pass

        html = b"<div>5,454</div><div>contributions</div><div>in 2026</div>"
        with mock.patch.object(update_stats, "fetch", return_value=Response(html)):
            self.assertEqual(update_stats.contributions(2026), 5454)


class ParseCountTests(unittest.TestCase):
    def test_zero_and_negative_are_rejected(self):
        for value in ("0", 0, -5, "0+"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    update_stats.parse_count(value, "test count")

    def test_comma_formatted_count_is_accepted(self):
        self.assertEqual(update_stats.parse_count("6,097", "test count"), 6097)


if __name__ == "__main__":
    unittest.main()
