#!/usr/bin/env python3
"""IntentWire collector CLI.

Examples
--------
    python collector.py                          # 7-day window -> data/ + docs/
    python collector.py --days 2                 # daily refresh window
    python collector.py --diagnose               # per-source yield, no files written
    python collector.py --sources hn,reddit      # subset of sources
    python collector.py --min-score 55 --limit 100
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone

from b2b_feed import config
from b2b_feed.export import write_all
from b2b_feed.pipeline import run


def _print_diagnose(result: dict) -> None:
    print(f"\n=== IntentWire diagnose · window {result['window_days']}d ===")
    for s in result["sources"]:
        print(f"  {s['id']:<14} {s['status']:<8} candidates={s['candidates']:<5} "
              f"{s['seconds']:>5}s  {('; '.join(s['errors'][:2])) if s['errors'] else ''}")
    st = result["stats"]
    print(f"\n  raw candidates      {st['raw_candidates']}")
    print(f"  passed filters      {st['intent_candidates']} (score >= {result['min_score']})")
    print(f"  below threshold     {st['below_threshold']}")
    print(f"  duplicates removed  {st['duplicates_removed']}")
    print(f"  published leads     {st['leads']}")
    print(f"  score min/med/max   {st['score_min']} / {st['score_median']} / {st['score_max']}")
    print(f"  rejected            {json.dumps(st['rejected'], ensure_ascii=False)}")
    print(f"  by niche            {json.dumps(st['by_niche'], ensure_ascii=False)}")
    print(f"  by source           {json.dumps(st['by_source'], ensure_ascii=False)}")
    print("\n  top 5:")
    for lead in result["leads"][:5]:
        print(f"   {lead['intent_score']:>3} | {lead['niche']:<20} | {lead['source']:<13} | "
              f"{lead['title'][:78]}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Collect and publish the IntentWire intent feed.")
    ap.add_argument("--days", type=int, default=config.DEFAULT_WINDOW_DAYS,
                    help="look-back window in days (default 7)")
    ap.add_argument("--sources", default=None,
                    help="comma separated: hn,reddit,stackexchange,lobsters (default: all)")
    ap.add_argument("--min-score", type=int, default=config.MIN_SCORE)
    ap.add_argument("--limit", type=int, default=config.MAX_LEADS)
    ap.add_argument("--sample-size", type=int, default=config.SAMPLE_SIZE)
    ap.add_argument("--out", default="data")
    ap.add_argument("--docs", default="docs")
    ap.add_argument("--no-docs", action="store_true", help="only write data/, skip docs/")
    ap.add_argument("--diagnose", action="store_true", help="print source yield, write nothing")
    args = ap.parse_args(argv)

    sources = [s.strip() for s in args.sources.split(",") if s.strip()] if args.sources else None

    started = datetime.now(timezone.utc)
    result = run(days=args.days, sources=sources, min_score=args.min_score, max_leads=args.limit)
    elapsed = (datetime.now(timezone.utc) - started).total_seconds()

    if args.diagnose:
        _print_diagnose(result)
        return 0

    written = write_all(result, out_dir=args.out, docs_dir=args.docs,
                        sample_size=args.sample_size)
    st = result["stats"]
    print(f"[{result['generated_at']}] {st['leads']} leads from {st['raw_candidates']} posts "
          f"in {elapsed:.1f}s | rejected={st['rejected']} | dupes={st['duplicates_removed']}")
    for label, path in written.items():
        print(f"  {label:<10} {path}")

    if st["leads"] == 0:
        print("WARNING: zero leads published — check source status above.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
