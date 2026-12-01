"""lead-qualifier-agent: heuristic lead qualification for freelance outreach.

Scores a small-business profile 0-100 on a transparent, documented rubric
(see scorer.RUBRIC) and drafts a short, personalised outreach DM using only
facts present in the profile. No machine learning, no paid APIs required.
An optional LLM rewrite is available when an OpenAI-compatible key is set.
"""

from .scorer import qualify, score_profile
from .drafter import draft_dm

__all__ = ["qualify", "score_profile", "draft_dm"]
__version__ = "0.1.0"
