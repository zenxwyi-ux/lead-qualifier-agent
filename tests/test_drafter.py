"""Tests for DM drafting (lead_qualifier.drafter) and the LLM fallback."""

import os
import unittest
import unittest.mock
from datetime import date

from lead_qualifier.drafter import draft_dm
from lead_qualifier.llm import llm_available, rewrite_with_llm

TODAY = date(2026, 11, 26)

PROFILE = {
    "name": "Luna Lash Studio",
    "niche": "lash salon",
    "location": "Houston, TX",
    "has_website": False,
    "booking_method": "dm",
    "last_post_date": "2026-11-24",
    "followers": 850,
    "has_public_email": True,
}


class TestDrafter(unittest.TestCase):
    def test_draft_contains_business_name(self):
        self.assertIn("Luna Lash Studio", draft_dm(PROFILE, today=TODAY))

    def test_draft_uses_only_profile_facts(self):
        draft = draft_dm(PROFILE, today=TODAY)
        # Grounded in the profile: niche, location, DM booking.
        self.assertIn("lash salon", draft)
        self.assertIn("Houston, TX", draft)
        self.assertIn("bookings by DM", draft)
        # No invented claims: no link, no price, no result, no testimonial.
        self.assertNotIn("http", draft)
        self.assertNotIn("www.", draft)
        self.assertNotIn("$", draft)
        for invented in ("guarantee", "doubled", "10x", "clients love",
                         "best in Houston", "award-winning"):
            self.assertNotIn(invented.lower(), draft.lower())

    def test_draft_never_quotes_follower_count(self):
        # Quoting a follower count back reads as surveillance; it must not appear.
        self.assertNotIn("850", draft_dm(PROFILE, today=TODAY))

    def test_draft_with_missing_fields_still_works(self):
        draft = draft_dm({"name": "Glow Nails by Mia"}, today=TODAY)
        self.assertIn("Glow Nails by Mia", draft)
        self.assertNotIn("http", draft)

    def test_draft_with_no_name_falls_back_gracefully(self):
        draft = draft_dm({}, today=TODAY)
        self.assertIn("Hi there", draft)

    def test_stale_profile_does_not_claim_recent_activity(self):
        stale = dict(PROFILE, last_post_date="2026-08-01")
        self.assertNotIn("posting regularly", draft_dm(stale, today=TODAY))


class TestLlmFallback(unittest.TestCase):
    def test_no_key_means_unavailable_and_none(self):
        env = {k: v for k, v in os.environ.items() if k != "OPENAI_API_KEY"}
        with unittest.mock.patch.dict(os.environ, env, clear=True):
            self.assertFalse(llm_available())
            self.assertIsNone(rewrite_with_llm("hello", PROFILE))

    def test_bad_key_returns_none_not_exception(self):
        # A bad key / unreachable endpoint must fail soft, never raise.
        with unittest.mock.patch.dict(
                os.environ, {"OPENAI_API_KEY": "sk-test-invalid",
                             "OPENAI_BASE_URL": "http://127.0.0.1:9/v1"}):
            self.assertIsNone(rewrite_with_llm("hello", PROFILE, timeout=5))


if __name__ == "__main__":
    unittest.main()
