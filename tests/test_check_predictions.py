"""Tests for scripts/check_predictions.py."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_predictions  # noqa: E402


class CheckFolderTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.chapter = Path(self.temp.name) / "01-example"
        self.chapter.mkdir()
        (self.chapter / "demo.py").write_text(
            "LIMIT = 10\nprint(f'limit={LIMIT}')\n",
            encoding="utf-8",
        )
        self.readme = self.chapter / "README.md"

    def test_valid_experiment_passes(self) -> None:
        self.readme.write_text(
            "<!-- predict: LIMIT = 10 => LIMIT = 20 -->\n"
            "```text\nlimit=20\n```\n",
            encoding="utf-8",
        )

        count, problems = check_predictions.check_folder(self.chapter)

        self.assertEqual(count, 1)
        self.assertEqual(problems, [])

    def test_malformed_marker_typo_is_reported(self) -> None:
        self.readme.write_text(
            "<!-- predict: LIMIT = 10 -> LIMIT = 20 -->\n"
            "```text\nlimit=20\n```\n",
            encoding="utf-8",
        )

        count, problems = check_predictions.check_folder(self.chapter)

        self.assertEqual(count, 0)
        self.assertEqual(len(problems), 1)
        self.assertIn(self.readme.as_posix(), problems[0])
        self.assertIn("1", problems[0])

    def test_text_between_marker_and_block_is_reported(self) -> None:
        self.readme.write_text(
            "<!-- predict: LIMIT = 10 => LIMIT = 20 -->\n"
            "The demo prints the new limit:\n"
            "```text\nlimit=20\n```\n",
            encoding="utf-8",
        )

        count, problems = check_predictions.check_folder(self.chapter)

        self.assertEqual(count, 0)
        self.assertEqual(len(problems), 1)
        self.assertIn(self.readme.as_posix(), problems[0])

    def test_empty_quote_block_is_reported(self) -> None:
        self.readme.write_text(
            "<!-- predict: LIMIT = 10 => LIMIT = 20 -->\n"
            "```text\n```\n",
            encoding="utf-8",
        )

        count, problems = check_predictions.check_folder(self.chapter)

        self.assertEqual(count, 1)
        self.assertEqual(len(problems), 1)
        self.assertIn(self.readme.as_posix(), problems[0])
        self.assertIn("no non-blank lines", problems[0])

    def test_whitespace_only_quote_block_is_reported(self) -> None:
        self.readme.write_text(
            "<!-- predict: LIMIT = 10 => LIMIT = 20 -->\n"
            "```text\n   \n\t\n```\n",
            encoding="utf-8",
        )

        count, problems = check_predictions.check_folder(self.chapter)

        self.assertEqual(count, 1)
        self.assertEqual(len(problems), 1)
        self.assertIn(self.readme.as_posix(), problems[0])
        self.assertIn("no non-blank lines", problems[0])

    def test_malformed_marker_still_checks_valid_experiments(self) -> None:
        self.readme.write_text(
            "<!-- predict: LIMIT = 10 -> LIMIT = 20 -->\n"
            "```text\nlimit=20\n```\n\n"
            "<!-- predict: LIMIT = 10 => LIMIT = 30 -->\n"
            "```text\nlimit=30\n```\n",
            encoding="utf-8",
        )

        count, problems = check_predictions.check_folder(self.chapter)

        self.assertEqual(count, 1)
        self.assertEqual(len(problems), 1)
        self.assertIn(self.readme.as_posix(), problems[0])


if __name__ == "__main__":
    unittest.main()
