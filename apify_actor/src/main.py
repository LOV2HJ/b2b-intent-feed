"""Apify Actor entry point: run the IntentWire collector and push leads to the dataset."""
from __future__ import annotations

import asyncio
import os
import sys
from datetime import datetime, timezone

# The collector is vendored next to this file (src/b2b_feed), so make src/
# importable whether we are launched as `python -m src.main` or as a script.
_PKG_DIR = os.path.dirname(os.path.abspath(__file__))
if _PKG_DIR not in sys.path:
    sys.path.insert(0, _PKG_DIR)

from apify import Actor  # noqa: E402

from b2b_feed import config  # noqa: E402
from b2b_feed.pipeline import run  # noqa: E402

RESERVE_SECONDS = 45  # keep enough time to push the dataset and finish cleanly


def _time_budget() -> int:
    """Seconds the collectors may use: env override, else the platform run timeout."""
    raw = os.environ.get("INTENTWIRE_BUDGET_SECONDS", "").strip()
    if raw.isdigit() and int(raw) > 0:
        return int(raw)
    timeout_at = os.environ.get("ACTOR_TIMEOUT_AT", "").strip()
    if timeout_at:
        try:
            end = datetime.fromisoformat(timeout_at.replace("Z", "+00:00"))
            left = int((end - datetime.now(timezone.utc)).total_seconds()) - RESERVE_SECONDS
            if left > 60:
                return min(left, config.BUDGET_SECONDS)
        except ValueError:
            pass
    return config.BUDGET_SECONDS


async def main() -> None:
    async with Actor:
        actor_input = await Actor.get_input() or {}

        days = int(actor_input.get("days", config.DEFAULT_WINDOW_DAYS))
        min_score = int(actor_input.get("minScore", config.MIN_SCORE))
        niches = [n for n in (actor_input.get("niches") or []) if n]
        sources = [s for s in (actor_input.get("sources") or []) if s] or None
        max_items = int(actor_input.get("maxItems", 100))
        max_age = int(actor_input.get("maxAgeHours", 0))

        budget = _time_budget()
        Actor.log.info(f"Collecting IntentWire leads: window={days}d min_score={min_score} "
                       f"sources={sources or 'all'} niches={niches or 'all'} budget={budget}s")

        result = await asyncio.to_thread(
            run, days, sources, min_score, config.MAX_LEADS,
            budget_seconds=budget, log=Actor.log.info,
        )

        leads = result["leads"]
        if niches:
            leads = [l for l in leads if l["niche"] in niches]
        if max_age > 0:
            leads = [l for l in leads if l["age_hours"] <= max_age]
        leads = leads[:max_items]

        for lead in leads:
            await Actor.push_data(lead)

        stats = dict(result["stats"])
        stats["returned"] = len(leads)
        stats["generated_at"] = result["generated_at"]
        stats["degraded"] = result.get("degraded", False)
        stats["degraded_reasons"] = result.get("degraded_reasons", [])
        stats["sources_status"] = [
            {"id": s["id"], "status": s["status"], "candidates": s["candidates"],
             "seconds": s["seconds"], "errors": s.get("errors", s.get("notes", []))}
            for s in result["sources"]
        ]
        await Actor.set_value("STATS", stats)

        Actor.log.info(f"Pushed {len(leads)} leads "
                       f"(from {stats['raw_candidates']} scanned posts, avg score {stats['avg_score']})")

        if not leads:
            Actor.log.warning("No leads matched the filters — widen 'days' or lower 'minScore'.")


if __name__ == "__main__":
    asyncio.run(main())
