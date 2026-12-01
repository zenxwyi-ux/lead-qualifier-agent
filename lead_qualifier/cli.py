"""Command-line interface.

Usage:
    python3 -m lead_qualifier qualify profile.json [--llm] [--json]
    python3 -m lead_qualifier batch profiles.jsonl [--llm] [--json] [--top N]

``qualify`` prints one profile's score, verdict, per-signal reasons and
its DM draft. ``batch`` reads one JSON object per line, scores each,
prints a ranked table (highest score first) plus a draft for each, and
skips blank lines; a malformed line is reported on stderr and skipped
rather than aborting the whole batch. ``--llm`` requests an LLM rewrite
of each draft when OPENAI_API_KEY is set; without a key it prints a
one-line note and keeps the template draft. ``--json`` emits machine-
readable JSON instead of the human-readable report.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any

from .drafter import draft_dm
from .llm import llm_available, rewrite_with_llm
from .scorer import Qualification, load_profile, score_profile


def _maybe_rewrite(draft: str, profile: dict[str, Any], use_llm: bool) -> tuple[str, str]:
    """Return (draft_to_show, source_label). LLM only when asked and available."""
    if not use_llm:
        return draft, "template"
    rewritten = rewrite_with_llm(draft, profile)
    if rewritten:
        return rewritten, "llm"
    return draft, "template (llm unavailable)"


def _render_single(result: Qualification, draft: str, source: str) -> str:
    lines = [
        f"{result.name} — {result.score}/100 — {result.verdict}",
        "",
        "Score breakdown:",
    ]
    for signal in result.signals:
        lines.append(f"  {signal.points:>2}/{signal.max_points:<2}  {signal.name}: {signal.reason}")
    lines += ["", f"DM draft ({source}):", "", draft]
    return "\n".join(lines)


def _render_batch(results: list[tuple[Qualification, str, str]]) -> str:
    lines = ["Ranked leads (highest score first):", ""]
    header = f"  {'Score':>5}  {'Verdict':<32}  Name"
    lines.append(header)
    lines.append("  " + "-" * (len(header) - 2))
    for result, _, _ in results:
        lines.append(f"  {result.score:>5}  {result.verdict:<32}  {result.name}")
    for result, draft, source in results:
        lines += ["", "=" * 60, "", _render_single(result, draft, source)]
    return "\n".join(lines)


def _qualify_one(profile: dict[str, Any], use_llm: bool,
                 today: date | None = None) -> tuple[Qualification, str, str]:
    result = score_profile(profile, today=today)
    draft = draft_dm(profile, today=today)
    draft, source = _maybe_rewrite(draft, profile, use_llm)
    return result, draft, source


def cmd_qualify(args: argparse.Namespace) -> int:
    try:
        profile = load_profile(args.profile)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    result, draft, source = _qualify_one(profile, args.llm)
    if args.json:
        payload = result.to_dict()
        payload["draft"] = draft
        payload["draft_source"] = source
        print(json.dumps(payload, indent=2))
    else:
        print(_render_single(result, draft, source))
        if args.llm and not llm_available():
            print("\n(note: --llm requested but OPENAI_API_KEY is not set; "
                  "template draft used.)", file=sys.stderr)
    return 0


def cmd_batch(args: argparse.Namespace) -> int:
    path = Path(args.profiles)
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    scored: list[tuple[Qualification, str, str]] = []
    for lineno, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            profile = json.loads(line)
        except json.JSONDecodeError as exc:
            print(f"warning: line {lineno}: invalid JSON, skipped — {exc}",
                  file=sys.stderr)
            continue
        if not isinstance(profile, dict):
            print(f"warning: line {lineno}: expected a JSON object, skipped",
                  file=sys.stderr)
            continue
        scored.append(_qualify_one(profile, args.llm))

    # Ranked: highest score first; ties broken by name for determinism.
    scored.sort(key=lambda item: (-item[0].score, item[0].name.lower()))

    if args.top is not None:
        scored = scored[: args.top]

    if args.json:
        print(json.dumps([
            {**result.to_dict(), "draft": draft, "draft_source": source}
            for result, draft, source in scored
        ], indent=2))
    else:
        if not scored:
            print("No valid profiles found.")
        else:
            print(_render_batch(scored))
        if args.llm and not llm_available():
            print("\n(note: --llm requested but OPENAI_API_KEY is not set; "
                  "template drafts used.)", file=sys.stderr)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lead_qualifier",
        description="Score small-business leads and draft personalised outreach DMs.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_qualify = sub.add_parser("qualify", help="Score and draft for one JSON profile.")
    p_qualify.add_argument("profile", help="Path to a JSON profile file.")
    p_qualify.add_argument("--llm", action="store_true",
                           help="Rewrite the draft with an LLM if OPENAI_API_KEY is set.")
    p_qualify.add_argument("--json", action="store_true", help="Emit JSON output.")
    p_qualify.set_defaults(func=cmd_qualify)

    p_batch = sub.add_parser("batch", help="Score and draft for a .jsonl file, ranked.")
    p_batch.add_argument("profiles", help="Path to a JSONL file (one profile per line).")
    p_batch.add_argument("--llm", action="store_true",
                         help="Rewrite drafts with an LLM if OPENAI_API_KEY is set.")
    p_batch.add_argument("--json", action="store_true", help="Emit JSON output.")
    p_batch.add_argument("--top", type=int, default=None,
                         help="Show only the top N leads.")
    p_batch.set_defaults(func=cmd_batch)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
