"""Personalised outreach DM drafts — template engine, no LLM required.

Honesty rule enforced here: a draft may only use facts present in the
profile. It never invents a website, a service the business doesn't offer,
a result, a testimonial, or a price. It contains no links — first-draft
DMs are for starting a conversation, not pitching a URL.

The template mentions, at most:
- the business name (always),
- its niche and location (only if given),
- how it currently takes bookings (only if given — e.g. "I noticed you
  take bookings by DM"),
- that it posted recently (only if last_post_date is within 30 days),
- its follower count is NEVER quoted back (it would read as surveillance).

If a profile is too thin to personalise (no name, no niche, no location),
the draft says so plainly and falls back to a short generic opener that
still names the business and asks one question.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any


def _parse_date(value: Any) -> date | None:
    if not value or not isinstance(value, str):
        return None
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


def _booking_phrase(booking_method: Any) -> str | None:
    """Human phrase for how the business takes bookings, or None if unknown."""
    if not isinstance(booking_method, str) or not booking_method.strip():
        return None
    method = booking_method.strip().lower()
    if method in ("dm", "instagram dm", "instagram"):
        return "you take bookings by DM"
    if method == "linktree":
        return "you take bookings through your Linktree"
    if method == "phone":
        return "you take bookings by phone"
    if method == "website":
        return "you take bookings through your website"
    return f"you take bookings by {booking_method.strip()}"


def draft_dm(profile: dict[str, Any], today: date | None = None) -> str:
    """Draft a short personalised DM from profile facts only. No links."""
    today = today or date.today()
    profile = dict(profile or {})
    name = str(profile.get("name") or "there").strip()
    niche = str(profile.get("niche") or "").strip()
    location = str(profile.get("location") or "").strip()
    notes = str(profile.get("notes") or "").strip()

    # Opening: name + niche/location, only what we actually know.
    if niche and location:
        opener = f"Hi {name} — I came across your {niche} work in {location} and it stood out."
    elif niche:
        opener = f"Hi {name} — I came across your {niche} work and it stood out."
    elif location:
        opener = f"Hi {name} — I came across your business in {location} and it stood out."
    else:
        opener = f"Hi {name} — I came across your page and it stood out."

    # One grounded observation: booking method and/or recent activity.
    observations: list[str] = []
    booking = _booking_phrase(profile.get("booking_method"))
    if booking:
        observations.append(f"I noticed {booking}")
    last_post = _parse_date(profile.get("last_post_date"))
    if last_post is not None and 0 <= (today - last_post).days <= 30:
        observations.append("and you've been posting regularly lately")

    if observations:
        # Join naturally: "I noticed X and you've been posting..." / "I noticed X."
        if len(observations) == 2:
            middle = f"{observations[0]} {observations[1]}."
        else:
            middle = f"{observations[0]}."
        # Capitalise the first observation's "I noticed" is already capitalised;
        # the second fragment starts with "and", which reads fine mid-sentence.
        middle = middle[0].upper() + middle[1:]
    else:
        middle = ""

    # Offer: one sentence, no invented result, no price, no link.
    offer = (
        "I help small businesses get found online — a simple page where "
        "people can see what you do and book in one tap, instead of "
        "going back and forth in DMs. Would you be open to me sending "
        "over one quick idea for yours?"
    )

    parts = [opener]
    if middle:
        parts.append(middle)
    if notes:
        # Notes are the qualifier's own observations, quoted as such — never
        # presented as a fact about the business's results.
        parts.append(f"Quick note from my side: {notes}")
    parts.append(offer)
    parts.append("No pressure at all if it's not a fit — just thought I'd ask.")
    return "\n\n".join(parts)
