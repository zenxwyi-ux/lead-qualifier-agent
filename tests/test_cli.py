"""Tests for the CLI: single qualify, batch ranking, JSON output, bad input."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TODAY_PROFILE = {
    "name": "Luna Lash Studio", "niche": "lash salon", "location": "Houston, TX",
    "has_website": False, "booking_method": "dm",
    "last_post_date": "2026-11-24", "followers": 850, "has_public_email": True,
}
STALE_PROFILE = {
    "name": "Big City Roofing Co.", "niche": "roofing", "location": "Dallas, TX",
    "has_website": True, "booking_method": "website",
    "last_post_date": "2026-08-01", "followers": 24000, "has_public_email": False,
}
PARTIAL_PROFILE = {"name": "Glow Nails by Mia", "niche": "nail salon",
                   "booking_method": "linktree"}


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "lead_qualifier", *args],
                          cwd=ROOT, capture_output=True, text=True, timeout=30)


class TestCli(unittest.TestCase):
    def test_qualify_single(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            json.dump(TODAY_PROFILE, fh)
            path = fh.name
        result = run_cli("qualify", path)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Luna Lash Studio", result.stdout)
        self.assertIn("DM draft", result.stdout)

    def test_qualify_json_output(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            json.dump(TODAY_PROFILE, fh)
            path = fh.name
        result = run_cli("qualify", path, "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["name"], "Luna Lash Studio")
        self.assertIn("score", payload)
        self.assertIn("signals", payload)
        self.assertIn("draft", payload)

    def test_qualify_missing_file_fails_cleanly(self):
        result = run_cli("qualify", "/nonexistent/profile.json")
        self.assertEqual(result.returncode, 2)
        self.assertIn("error:", result.stderr)

    def test_batch_ranking_order(self):
        """Batch must rank highest score first: Luna (100-ish) > Glow > Big City."""
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as fh:
            for profile in (STALE_PROFILE, PARTIAL_PROFILE, TODAY_PROFILE):
                fh.write(json.dumps(profile) + "\n")
            path = fh.name
        result = run_cli("batch", path)
        self.assertEqual(result.returncode, 0, result.stderr)
        table = result.stdout.split("Ranked leads")[1]
        self.assertLess(table.index("Luna Lash Studio"), table.index("Glow Nails by Mia"))
        self.assertLess(table.index("Glow Nails by Mia"), table.index("Big City Roofing Co."))

    def test_batch_skips_bad_lines(self):
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as fh:
            fh.write(json.dumps(TODAY_PROFILE) + "\n")
            fh.write("{not json\n")
            fh.write("\n")
            fh.write(json.dumps(STALE_PROFILE) + "\n")
            path = fh.name
        result = run_cli("batch", path)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Luna Lash Studio", result.stdout)
        self.assertIn("Big City Roofing Co.", result.stdout)
        self.assertIn("warning: line 2", result.stderr)

    def test_batch_top_flag(self):
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as fh:
            for profile in (STALE_PROFILE, PARTIAL_PROFILE, TODAY_PROFILE):
                fh.write(json.dumps(profile) + "\n")
            path = fh.name
        result = run_cli("batch", path, "--top", "1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Luna Lash Studio", result.stdout)
        self.assertNotIn("Big City Roofing Co.", result.stdout)


if __name__ == "__main__":
    unittest.main()
