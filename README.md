# lead-qualifier-agent

A small, honest lead-qualification tool for a freelancer doing outreach to
small businesses. Give it a business profile; it scores how good a fit the
business is, explains every point, and drafts a short, personalised outreach
DM using only facts from the profile.

No machine learning, no paid APIs, no pip installs — Python 3.12 standard
library only. An LLM rewrite is optional if you already have an
OpenAI-compatible API key; without one, everything works on the built-in
template engine.

## What it does

1. **Scores fit 0–100** on a transparent, documented rubric (see below).
   Every point comes with a per-signal reason — nothing is a black box.
2. **Drafts a DM** from profile facts only. It never invents a website, a
   service, a price, a result, or a testimonial, and first drafts contain
   no links.
3. **Ranks a batch** of leads, highest score first, with a draft for each.

## The rubric (max 100)

| Signal | Max | Rule |
| --- | --- | --- |
| No website | 30 | No website = 30; has one = 0; unknown = 10 |
| Booking method | 20 | DM / Linktree = 20; phone = 10; website = 0; unknown = 5 |
| Recent activity | 20 | Posted ≤14 days ago = 20; 15–30 = 12; 31–60 = 5; older / unknown = 0 |
| Solo / small size | 10 | <2,000 followers = 10; 2,000–10,000 = 5; >10,000 = 0; unknown = 5 |
| Service business | 10 | Service niche = 10; other niche = 3; unknown = 5 |
| Reachable contact | 10 | Public email = 10; otherwise 0 |

Verdicts: ≥80 "high fit — contact first", 55–79 "good fit", 30–54 "low fit",
<30 "poor fit — skip". Missing fields never crash the scorer; unknown
values get partial or zero credit, as shown above.

## Install

```bash
git clone https://github.com/zenxwyi-ux/lead-qualifier-agent.git
cd lead-qualifier-agent
# No dependencies. Python 3.12+ required.
python3 --version
```

## Usage

Single profile:

```bash
python3 -m lead_qualifier qualify samples/perfect-fit.json
```

Batch (one JSON profile per line, ranked highest first):

```bash
python3 -m lead_qualifier batch samples/profiles.jsonl
python3 -m lead_qualifier batch samples/profiles.jsonl --top 5
```

JSON output (for piping into other tools):

```bash
python3 -m lead_qualifier qualify samples/perfect-fit.json --json
python3 -m lead_qualifier batch samples/profiles.jsonl --json
```

### Optional LLM rewrite

```bash
export OPENAI_API_KEY="sk-..."
# Optional: OPENAI_BASE_URL for an OpenAI-compatible endpoint,
# OPENAI_MODEL (default: gpt-4o-mini)
python3 -m lead_qualifier qualify samples/perfect-fit.json --llm
```

The LLM only rewrites the template draft and is told to use profile facts
only, keep it under 100 words, and add no links. If the key is missing or
the API call fails, the template draft is used instead — qualification
never depends on the LLM.

## Input format

A JSON object with these fields (all optional except that a name helps):

```json
{
  "name": "Luna Lash Studio",
  "niche": "lash salon",
  "location": "Houston, TX",
  "has_website": false,
  "booking_method": "dm",
  "last_post_date": "2026-11-24",
  "followers": 850,
  "has_public_email": true,
  "notes": "Solo lash artist, posts client photos most days."
}
```

`booking_method` is one of `"dm"`, `"linktree"`, `"website"`, `"phone"`.
`last_post_date` is `YYYY-MM-DD`. Anything missing is handled gracefully.

## Example output

```text
$ python3 -m lead_qualifier qualify samples/perfect-fit.json

Luna Lash Studio — 100/100 — high fit — contact first

Score breakdown:
  30/30  no_website: No website — clearest need.
  20/20  booking_method: Books by dm — no booking page yet.
  20/20  recent_activity: Posted 2 day(s) ago — active now.
  10/10  small_size: 850 followers — solo/small.
  10/10  service_business: Niche 'lash salon' is a service business.
  10/10  reachable: Has a public email — second contact channel.

DM draft (template):

Hi Luna Lash Studio — I came across your lash salon work in Houston, TX and it stood out.

I noticed you take bookings by DM and you've been posting regularly lately.

I help small businesses get found online — a simple page where people can
see what you do and book in one tap, instead of going back and forth in
DMs. Would you be open to me sending over one quick idea for yours?

No pressure at all if it's not a fit — just thought I'd ask.
```

(The exact "posted N days ago" line depends on the current date.)

A stale business scores low by contrast — see
`samples/stale-business.json` (website, books via website, last posted
months ago, 24,000 followers, no public email).

## Tests

```bash
python3 -m unittest discover -s tests -v
```

Covers: a perfect-fit profile scoring 100, a stale business scoring low,
missing/invalid fields, drafts containing the business name with no
invented claims or links, batch ranking order, and the LLM fallback
(no key → template draft; bad key → no crash).

## Project layout

```text
lead_qualifier/
  __init__.py    public API (qualify, score_profile, draft_dm)
  __main__.py    python3 -m lead_qualifier entry point
  cli.py         qualify / batch commands, human + JSON output
  scorer.py      the rubric — transparent, explainable scoring
  drafter.py     template DM drafts, facts-only
  llm.py         optional OpenAI-compatible rewrite (stdlib urllib)
samples/         3 fictional sample profiles + a .jsonl batch file
tests/           unittest suites (stdlib only)
```

## Honest scope

- This is a **heuristic rubric**, not ML. It encodes one freelancer's
  judgement about which businesses are worth contacting first; the weights
  are a starting point and should be retuned as real reply data comes in.
- Scores are a **prioritisation aid**, not a prediction of replies or sales.
- Drafts are **starting points** — read before sending, and adjust the
  tone to the person you're writing to.
- All sample profiles are fictional, invented for demo/testing.
- No usage numbers, stars, or client results are claimed for this project.

## License

MIT — see [LICENSE](LICENSE).
