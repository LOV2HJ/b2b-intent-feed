#!/usr/bin/env python3
"""IntentWire collector CLI.

Examples
--------
    python collector.py                          # default window -> data/ + docs/
    python collector.py --days 3                 # daily refresh window
    python collector.py --diagnose               # per-source yield, no files written
    python collector.py --sources hn,reddit      # subset of sources (aliases allowed)
    python collector.py --min-score 55 --limit 100

Exit code: 0 when the run published (degraded runs — a source unavailable or fewer than
DEGRADED_MIN_LEADS leads — are still published and flagged ``degraded: true``);
2 only when zero leads were found and the run is not flagged degraded (use --allow-empty
to treat that as success too).
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone

from b2b_feed import config
from b2b_feed.export import write_all
from b2b_feed.pipeline import run


def _print_sources(result: dict) -> None:
    for s in result["sources"]:
        notes = "; ".join((s.get("notes") or s.get("errors") or [])[:2])
        print(f"  {s['id']:<14} {s['status']:<11} candidates={s['candidates']:<5} "
              f"requests={s.get('requests', 0):<3} {s['seconds']:>5}s  {notes}")


def _print_diagnose(result: dict) -> None:
    print(f"\n=== IntentWire diagnose · window {result['window_days']}d ===")
    _print_sources(result)
    st = result["stats"]
    print(f"\n  raw candidates      {st['raw_candidates']}")
    print(f"  scored >= {result['marginal_score']:<3}      {st['intent_candidates'] + st['marginal'] + st['below_threshold']}")
    print(f"  passed filters      {st['intent_candidates']} standard / {st['marginal']} marginal "
          f"(standard >= {result['min_score']})")
    print(f"  below marginal      {st['below_threshold']}")
    print(f"  duplicates removed  {st['duplicates_removed']}")
    print(f"  published leads     {st['leads']}")
    print(f"  score min/med/max   {st['score_min']} / {st['score_median']} / {st['score_max']}")
    print(f"  degraded            {result['degraded']} {result['degraded_reasons']}")
    print(f"  rejected            {json.dumps(st['rejected'], ensure_ascii=False)}")
    print(f"  by niche            {json.dumps(st['by_niche'], ensure_ascii=False)}")
    print(f"  by source           {json.dumps(st['by_source'], ensure_ascii=False)}")
    print("\n  top 5:")
    for lead in result["leads"][:5]:
        print(f"   {lead['intent_score']:>3} | {lead.get('quality_tier', 'standard'):<8} | "
              f"{lead['niche']:<20} | {lead['source']:<10} | {lead['title'][:70]}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Collect and publish the IntentWire intent feed.")
    ap.add_argument("--days", type=int, default=config.DEFAULT_WINDOW_DAYS,
                    help="look-back window in days (default 7)")
    ap.add_argument("--sources", default=None,
                    help="comma separated (default: hn,lobsters,discourse,bluesky,"
                         "reddit_arctic,reddit_oauth)")
    ap.add_argument("--min-score", type=int, default=config.MIN_SCORE)
    ap.add_argument("--marginal-score", type=int, default=config.MARGINAL_SCORE,
                    help="boundary leads kept with quality_tier='marginal' (default 44)")
    ap.add_argument("--limit", type=int, default=config.MAX_LEADS)
    ap.add_argument("--sample-size", type=int, default=config.SAMPLE_SIZE)
    ap.add_argument("--budget", type=float, default=None,
                    help="global budget in seconds (default: INTENTWIRE_BUDGET_SECONDS or "
                         "config.BUDGET_SECONDS)")
    ap.add_argument("--per-source-cap", type=float, default=None,
                    help="override every source's budget cap (seconds)")
    ap.add_argument("--out", default="data")
    ap.add_argument("--docs", default="docs")
    ap.add_argument("--no-docs", action="store_true", help="only write data/, skip docs/")
    ap.add_argument("--diagnose", action="store_true", help="print source yield, write nothing")
    ap.add_argument("--allow-empty", action="store_true",
                    help="exit 0 even when zero leads are found (degraded runs already do)")
    args = ap.parse_args(argv)

    sources = [s.strip() for s in args.sources.split(",") if s.strip()] if args.sources else None

    started = datetime.now(timezone.utc)
    result = run(days=args.days, sources=sources, min_score=args.min_score,
                 max_leads=args.limit, budget_seconds=args.budget,
                 marginal_score=args.marginal_score, per_source_cap=args.per_source_cap)
    elapsed = (datetime.now(timezone.utc) - started).total_seconds()

    if args.diagnose:
        _print_diagnose(result)
        return 0

    written = write_all(result, out_dir=args.out, docs_dir=args.docs,
                        sample_size=args.sample_size)
    st = result["stats"]
    print(f"[{result['generated_at']}] {st['leads']} leads (standard {st['standard']} / "
          f"marginal {st['marginal']}) from {st['raw_candidates']} posts "
          f"in {elapsed:.1f}s | degraded={result['degraded']} {result['degraded_reasons']} "
          f"| rejected={st['rejected']} | dupes={st['duplicates_removed']}")
    _print_sources(result)
    for label, path in written.items():
        print(f"  {label:<10} {path}")

    if st["leads"] == 0 and not result["degraded"] and not args.allow_empty:
        print("WARNING: zero leads published — check source status above.", file=sys.stderr)
        return 2
    if st["leads"] == 0:
        print("WARNING: zero leads published (degraded run still published).", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
