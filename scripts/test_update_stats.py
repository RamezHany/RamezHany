"""Regression tests for the stats generator's fail-loud behavior."""
import io
import unittest
import urllib.error
from unittest import mock

import update_stats


class FetchTests(unittest.TestCase):
    def test_permanent_repo_errors_are_distinguished(self):
        for code in (404, 451):
            with self.subTest(code=code):
                error = urllib.error.HTTPError("https://api.github.com/x", code, "gone", {}, None)
                with mock.patch.object(update_stats.urllib.request, "urlopen", side_effect=error):
                    with self.assertRaises(update_stats.UnavailableRepo):
                        update_stats.fetch("https://api.github.com/x")

    def test_other_client_errors_fail_loudly(self):
        error = urllib.error.HTTPError("https://api.github.com/x", 400, "bad request", {}, None)
        with mock.patch.object(update_stats.urllib.request, "urlopen", side_effect=error):
            with self.assertRaisesRegex(RuntimeError, "HTTP 400"):
                update_stats.fetch("https://api.github.com/x")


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

        html = b"<div>5,454\ncontributions\nin 2026</div>"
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


class AuthoredLanguagesTests(unittest.TestCase):
    def test_only_added_lines_count_by_language(self):
        commit = {"parents": [{"sha": "a"}], "files": [
            {"filename": "src/x.ts", "additions": 2,
             "patch": "@@ -1 +1,2 @@\n const a = 1;\n+const b = 2;\n+const c = 3;\n-const d = 4;"},
            {"filename": "blueprints/x/meta.json", "additions": 9,
             "patch": "+{\"name\": \"x\"}"},
            {"filename": "src/y.cpp", "additions": 1, "patch": "+int main() {}"},
        ]}
        agg = update_stats.authored_commit_languages(commit)
        self.assertEqual(agg["TypeScript"], len("const b = 2;") + 1 + len("const c = 3;") + 1)
        self.assertEqual(agg["C++"], len("int main() {}") + 1)
        self.assertNotIn("JSON", agg)

    def test_merge_commits_and_generated_files_are_skipped(self):
        merge = {"parents": [{"sha": "a"}, {"sha": "b"}], "files": [
            {"filename": "x.ts", "additions": 1, "patch": "+x"}]}
        self.assertEqual(update_stats.authored_commit_languages(merge), {})
        self.assertIsNone(update_stats.file_language("dist/app.min.js"))
        self.assertIsNone(update_stats.file_language("node_modules/x/index.js"))
        self.assertEqual(update_stats.file_language("Dockerfile"), "Dockerfile")

    def test_missing_patch_falls_back_to_line_estimate(self):
        commit = {"parents": [{"sha": "a"}], "files": [
            {"filename": "x.py", "additions": 3}]}
        self.assertEqual(update_stats.authored_commit_languages(commit)["Python"], 120)


if __name__ == "__main__":
    unittest.main()
