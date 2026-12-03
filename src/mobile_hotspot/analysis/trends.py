"""Ranking comparison that refuses insufficiently separated snapshots."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta


MINIMUM_TREND_INTERVAL = timedelta(hours=24)


@dataclass(frozen=True)
class RankComparison:
    eligible: bool
    trend: str
    rank_change: int | None
    elapsed: timedelta
    reason: str | None = None


def compare_ranks(previous_rank: int, previous_observed_at: datetime,
                  current_rank: int, current_observed_at: datetime) -> RankComparison:
    """Compare ranks only where lower rank numbers are better.

    A same-day refresh is still stored as evidence, but must not be surfaced as
    a trend signal because it can overstate normal within-day list movement.
    """
    if previous_rank <= 0 or current_rank <= 0:
        raise ValueError("rank positions must be positive")
    elapsed = current_observed_at - previous_observed_at
    if elapsed < MINIMUM_TREND_INTERVAL:
        return RankComparison(False, "insufficient_history", None, elapsed, "snapshots are less than 24 hours apart")
    change = previous_rank - current_rank
    trend = "rising" if change > 0 else "falling" if change < 0 else "stable"
    return RankComparison(True, trend, change, elapsed)
