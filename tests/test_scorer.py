"""Tests for the scoring rubric (lead_qualifier.scorer)."""

import unittest
from datetime import date

from lead_qualifier.scorer import score_profile

# Pin "today" so recency tests never go stale.
TODAY = date(2026, 11, 26)

PERFECT_FIT = {
    "name": "Luna Lash Studio",
    "niche": "lash salon",
    "location": "Houston, TX",
    "has_website": False,
    "booking_method": "dm",
    "last_post_date": "2026-11-24",
    "followers": 850,
    "has_public_email": True,
}

STALE = {
    "name": "Big City Roofing Co.",
    "niche": "roofing",
    "location": "Dallas, TX",
    "has_website": True,
    "booking_method": "website",
    "last_post_date": "2026-08-01",
    "followers": 24000,
    "has_public_email": False,
}


class TestScorer(unittest.TestCase):
    def test_perfect_fit_scores_100(self):
        result = score_profile(PERFECT_FIT, today=TODAY)
        self.assertEqual(result.score, 100)
        self.assertEqual(result.verdict, "high fit — contact first")
        self.assertEqual(len(result.signals), 6)
        # Every point is explainable: points sum to the score.
        self.assertEqual(sum(s.points for s in result.signals), result.score)
        for signal in result.signals:
            self.assertTrue(signal.reason, f"{signal.name} has no reason")
            self.assertEqual(signal.points, signal.max_points)

    def test_stale_business_scores_low(self):
        result = score_profile(STALE, today=TODAY)
        # website 0 + website booking 0 + stale 0 + large 0 + service 10 + no email 0
        self.assertEqual(result.score, 10)
        self.assertEqual(result.verdict, "poor fit — skip")

    def test_missing_fields_do_not_crash(self):
        result = score_profile({}, today=TODAY)
        self.assertEqual(result.name, "Unnamed business")
        self.assertTrue(0 <= result.score <= 100)
        # Missing website 10 + missing booking 5 + no date 0 +
        # missing followers 5 + missing niche 5 + no email 0 = 25
        self.assertEqual(result.score, 25)

    def test_partial_profile_scores_mid(self):
        result = score_profile({"name": "Glow Nails by Mia", "niche": "nail salon",
                                "booking_method": "linktree"}, today=TODAY)
        # 10 + 20 + 0 + 5 + 10 + 0 = 45
        self.assertEqual(result.score, 45)
        self.assertEqual(result.verdict, "low fit — contact only if time allows")

    def test_bad_date_and_followers_handled(self):
        profile = dict(PERFECT_FIT, last_post_date="not-a-date", followers="lots")
        result = score_profile(profile, today=TODAY)
        # Loses 20 (recency) + 5 (size: 10 -> 5 partial) vs perfect fit.
        self.assertEqual(result.score, 75)

    def test_recency_bands(self):
        base = dict(PERFECT_FIT)
        self.assertEqual(score_profile(dict(base, last_post_date="2026-11-20"),
                                       today=TODAY).score, 100)   # 6 days: 20
        self.assertEqual(score_profile(dict(base, last_post_date="2026-11-01"),
                                       today=TODAY).score, 92)    # 25 days: 12
        self.assertEqual(score_profile(dict(base, last_post_date="2026-10-01"),
                                       today=TODAY).score, 85)    # 56 days: 5
        self.assertEqual(score_profile(dict(base, last_post_date="2026-09-01"),
                                       today=TODAY).score, 80)    # 86 days: 0


if __name__ == "__main__":
    unittest.main()
