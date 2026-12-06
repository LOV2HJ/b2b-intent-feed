"""Data model for a raw candidate and a scored lead."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any


@dataclass
class Candidate:
    """A raw post/comment pulled from a public source."""

    source: str                  # hn | reddit | stackexchange | lobsters
    source_id: str
    url: str
    title: str
    body: str
    author: str
    created_at: datetime
    points: int | None = None
    comments: int | None = None
    meta: dict[str, Any] = field(default_factory=dict)

    @property
    def age_hours(self) -> float:
        now = datetime.now(timezone.utc)
        return max(0.0, (now - self.created_at).total_seconds() / 3600.0)

    @property
    def full_text(self) -> str:
        return f"{self.title}\n{self.body}".strip()

    def key(self) -> str:
        return hashlib.sha1((self.source + "|" + self.source_id).encode()).hexdigest()[:16]


@dataclass
class Lead:
    """A scored, filtered buying-intent lead ready for publication."""

    id: str
    title: str
    url: str
    source: str
    source_label: str
    author: str
    created_at: str
    age_hours: float
    excerpt: str
    intent_score: int
    intent_phrases: list[str]
    competitors: list[str]
    niche: str
    niche_label: str
    budget_signal: str | None
    team_size_signal: str | None
    urgency_signal: str | None
    points: int | None
    comments: int | None
    channel: str | None
    collected_at: str

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        # keep a stable key order for CSV / consumers
        order = [
            "id", "intent_score", "title", "url", "source", "source_label", "channel",
            "author", "created_at", "age_hours", "niche", "niche_label", "competitors",
            "intent_phrases", "budget_signal", "team_size_signal", "urgency_signal",
            "points", "comments", "excerpt", "collected_at",
        ]
        return {k: d[k] for k in order}
