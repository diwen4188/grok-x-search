"""Command line interface for grok-x-search.

Usage:
    grok-x-search "free VPS" --limit 5
    grok-x-search "Grok 4.7" --lang zh-CN --json
    grok-x-search "SpaceX" --handles SpaceX,NASA --from 2026-12-01
"""

from __future__ import annotations

import argparse
import json
import sys

from .api import DEFAULT_MODEL, GrokXSearchError, search


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="grok-x-search",
        description=(
            "Search X (Twitter) with Grok's live X search and print the "
            "matching posts plus a summary."
        ),
    )
    parser.add_argument("query", help="What to search for on X")
    parser.add_argument(
        "--limit",
        type=int,
        default=10,
        help="Maximum number of posts to show (default: 10)",
    )
    parser.add_argument(
        "--lang",
        default=None,
        help="Language for Grok's answer, e.g. en, zh-CN (default: model default)",
    )
    parser.add_argument(
        "--handles",
        default=None,
        help="Comma-separated X handles to search only, without @ (max 20)",
    )
    parser.add_argument(
        "--exclude",
        default=None,
        help="Comma-separated X handles to exclude, without @ (max 20)",
    )
    parser.add_argument(
        "--from",
        dest="from_date",
        default=None,
        help="Only posts on or after this date (YYYY-MM-DD)",
    )
    parser.add_argument(
        "--to",
        dest="to_date",
        default=None,
        help="Only posts before this date (YYYY-MM-DD)",
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        help=f"Grok model to use (default: {DEFAULT_MODEL})",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable JSON instead of human-readable text",
    )
    return parser


def _split_csv(value: str | None) -> list[str] | None:
    if not value:
        return None
    return [item.strip() for item in value.split(",") if item.strip()]


def _print_human(result: dict) -> None:
    summary = result["summary"]
    posts = result["posts"]
    if summary:
        print(summary)
        print()
    if posts:
        print(f"Posts ({len(posts)}):")
        for i, post in enumerate(posts, 1):
            handle = post["handle"] or "?"
            date = post["date"] or "date unknown"
            title = f" — {post['title']}" if post.get("title") else ""
            print(f"  {i}. @{handle} · {date}{title}")
            print(f"     {post['url']}")
    else:
        print("(No X post links were returned in the citations.)")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.limit < 1:
        print("error: --limit must be at least 1", file=sys.stderr)
        return 2
    try:
        result = search(
            args.query,
            model=args.model,
            handles=_split_csv(args.handles),
            exclude=_split_csv(args.exclude),
            from_date=args.from_date,
            to_date=args.to_date,
            limit=args.limit,
            lang=args.lang,
        )
    except GrokXSearchError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        _print_human(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
