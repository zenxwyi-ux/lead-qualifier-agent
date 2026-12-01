"""Transparent heuristic scoring for lead qualification.

The rubric is deliberately simple and fully explainable: every point comes
from one named signal, and :func:`score_profile` returns the reason for
each signal alongside its points. There is no ML model here — the score is
a weighted checklist, and the weights are documented in RUBRIC so anyone
can audit or retune them.

Rubric (max 100 points)
-----------------------
1. No website            30 pts — the core fit signal. A business with no
                              website is the one a web-presence freelancer
                              can help most directly.
2. Booking method        20 pts — books by DM / Linktree (20), by phone (10),
                              via its own website (0). Missing = 5 (unknown,
                              not penalised as a bad fit).
3. Recent activity       20 pts — posted within 14 days (20), 15-30 days
                              (12), 31-60 days (5), over 60 days / missing /
                              unparseable (0).
4. Solo / small size     10 pts — under 2,000 followers (10), 2,000-10,000
                              (5), over 10,000 (0). Missing = 5 (unknown).
5. Service business      10 pts — service niche (10), product / retail /
                              other niche (3), missing / unknown (5).
6. Reachable contact     10 pts — has a public email (10), otherwise 0.

A "perfect fit" therefore scores 100: no website, books by DM, posted
in the last two weeks, small following, service business, public email.
A stale business with a website, website booking, old posts, a large
following and no public email scores near 0.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any

# Niches treated as service businesses (the freelancer's offer fits best).
SERVICE_NICHES = {
    "beauty", "lash", "nail", "salon", "barber", "spa", "massage",
    "fitness", "gym", "pilates", "yoga", "personal training",
    "dental", "clinic", "physio", "chiropractor", "vet", "veterinary",
    "plumbing", "electrician", "roofing", "landscaping", "cleaning",
    "hvac", "painting", "photography", "real estate", "realtor",
    "coaching", "tutoring", "legal", "accounting", "consulting",
}

RUBRIC = {
    "no_website": {"max": 30, "why": "No website = clearest need for a web presence."},
    "booking_method": {"max": 20, "why": "DM/Linktree booking means no booking page exists yet."},
    "recent_activity": {"max": 20, "why": "Recently active businesses are reachable and operating."},
    "small_size": {"max": 10, "why": "Solo/small accounts are likelier to decide quickly."},
    "service_business": {"max": 10, "why": "Service businesses benefit most from bookings online."},
    "reachable": {"max": 10, "why": "A public email gives a second way to reach them."},
}

MAX_SCORE = sum(v["max"] for v in RUBRIC.values())  # 100


@dataclass
class Signal:
    """One scored signal: its name, points awarded, max points, and reason."""

    name: str
    points: int
    max_points: int
    reason: str


@dataclass
class Qualification:
    """The full, explainable result for one profile."""

    name: str
    score: int
    verdict: str
    signals: list[Signal] = field(default_factory=list)
    profile: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "score": self.score,
            "verdict": self.verdict,
            "signals": [
                {"signal": s.name, "points": s.points,
                 "max_points": s.max_points, "reason": s.reason}
                for s in self.signals
            ],
            "profile": self.profile,
        }


def verdict_for(score: int) -> str:
    """Plain-language verdict from a 0-100 score."""
    if score >= 80:
        return "high fit — contact first"
    if score >= 55:
        return "good fit — worth contacting"
    if score >= 30:
        return "low fit — contact only if time allows"
    return "poor fit — skip"


def _parse_date(value: Any) -> date | None:
    """Parse an ISO date (YYYY-MM-DD); return None for missing/bad values."""
    if not value or not isinstance(value, str):
        return None
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


def _is_service_niche(niche: Any) -> bool | None:
    """True = service niche, False = known non-service niche, None = unknown."""
    if not niche or not isinstance(niche, str):
        return None
    lowered = niche.lower()
    if any(word in lowered for word in SERVICE_NICHES):
        return True
    return False


def score_profile(profile: dict[str, Any], today: date | None = None) -> Qualification:
    """Score one business profile dict. Missing fields are handled gracefully.

    Unknown/missing values score partial or zero points (never crash, never
    assumed in the business's favour on the core signals). ``today`` exists
    so tests can pin the recency calculation.
    """
    today = today or date.today()
    profile = dict(profile or {})
    signals: list[Signal] = []

    # 1. No website — 30 pts.
    has_website = profile.get("has_website")
    if has_website is False:
        signals.append(Signal("no_website", 30, 30, "No website — clearest need."))
    elif has_website is True:
        signals.append(Signal("no_website", 0, 30, "Already has a website."))
    else:
        signals.append(Signal("no_website", 10, 30, "Website status unknown — partial credit."))

    # 2. Booking method — 20 pts.
    booking = (profile.get("booking_method") or "").strip().lower() if isinstance(
        profile.get("booking_method"), str) else ""
    if booking in ("dm", "linktree", "instagram dm", "instagram"):
        signals.append(Signal("booking_method", 20, 20,
                              f"Books by {booking or 'DM'} — no booking page yet."))
    elif booking == "phone":
        signals.append(Signal("booking_method", 10, 20, "Books by phone — no online booking."))
    elif booking == "website":
        signals.append(Signal("booking_method", 0, 20, "Already books via its website."))
    elif booking:
        signals.append(Signal("booking_method", 5, 20, f"Booking method '{booking}' — unclear fit."))
    else:
        signals.append(Signal("booking_method", 5, 20, "Booking method unknown — partial credit."))

    # 3. Recent activity — 20 pts.
    last_post = _parse_date(profile.get("last_post_date"))
    if last_post is None:
        signals.append(Signal("recent_activity", 0, 20, "Last post date unknown — no activity signal."))
    else:
        days = (today - last_post).days
        if days < 0:
            signals.append(Signal("recent_activity", 0, 20, "Last post date is in the future — ignored."))
        elif days <= 14:
            signals.append(Signal("recent_activity", 20, 20, f"Posted {days} day(s) ago — active now."))
        elif days <= 30:
            signals.append(Signal("recent_activity", 12, 20, f"Posted {days} days ago — fairly recent."))
        elif days <= 60:
            signals.append(Signal("recent_activity", 5, 20, f"Posted {days} days ago — going quiet."))
        else:
            signals.append(Signal("recent_activity", 0, 20, f"Posted {days} days ago — stale."))

    # 4. Solo / small size — 10 pts.
    followers = profile.get("followers")
    if isinstance(followers, bool) or not isinstance(followers, (int, float)):
        signals.append(Signal("small_size", 5, 10, "Follower count unknown — partial credit."))
    elif followers < 2000:
        signals.append(Signal("small_size", 10, 10, f"{int(followers)} followers — solo/small."))
    elif followers <= 10000:
        signals.append(Signal("small_size", 5, 10, f"{int(followers)} followers — mid-size."))
    else:
        signals.append(Signal("small_size", 0, 10, f"{int(followers)} followers — large account."))

    # 5. Service business — 10 pts.
    niche_kind = _is_service_niche(profile.get("niche"))
    if niche_kind is True:
        signals.append(Signal("service_business", 10, 10,
                              f"Niche '{profile.get('niche')}' is a service business."))
    elif niche_kind is False:
        signals.append(Signal("service_business", 3, 10,
                              f"Niche '{profile.get('niche')}' is not a service business."))
    else:
        signals.append(Signal("service_business", 5, 10, "Niche unknown — partial credit."))

    # 6. Reachable contact — 10 pts.
    if profile.get("has_public_email") is True:
        signals.append(Signal("reachable", 10, 10, "Has a public email — second contact channel."))
    else:
        signals.append(Signal("reachable", 0, 10, "No public email listed."))

    score = sum(s.points for s in signals)
    name = profile.get("name") or "Unnamed business"
    return Qualification(name=str(name), score=score, verdict=verdict_for(score),
                         signals=signals, profile=profile)


def load_profile(path: str | Path) -> dict[str, Any]:
    """Load one JSON profile file. Raises ValueError on bad JSON / wrong shape."""
    text = Path(path).read_text(encoding="utf-8")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path}: invalid JSON — {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected a JSON object, got {type(data).__name__}")
    return data


def qualify(profile: dict[str, Any], today: date | None = None) -> Qualification:
    """Convenience alias for :func:`score_profile`."""
    return score_profile(profile, today=today)
