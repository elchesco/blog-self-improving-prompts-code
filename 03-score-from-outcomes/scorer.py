"""Layer 3 (part 2) — roll signals up into combined_score + a trend.

    combined_score = explicit·0.4 + implicit·0.6

Implicit (downstream outcomes) outweighs explicit (ratings) ON PURPOSE: a
prompt people SAY they like but whose pitches never land is worse than a
blunt one that gets results. Outcomes are ground truth; ratings are a hint.

Runs after the implicit worker, over every version with usage.
"""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.learning import PromptVersion


async def recalculate_scores(db: AsyncSession) -> None:
    ids = [r[0] for r in await db.execute(
        text("SELECT id FROM prompt_versions WHERE usage_count > 0")
    )]
    for pv_id in ids:
        pv = await db.get(PromptVersion, pv_id)
        if pv is None:
            continue

        total_thumbs = (pv.thumbs_up or 0) + (pv.thumbs_down or 0)
        approval_rate = (pv.thumbs_up or 0) / total_thumbs * 100 if total_thumbs else 0.0
        implicit_rate = (
            (pv.implicit_success_count or 0) / (pv.implicit_total_count or 1) * 100
            if (pv.implicit_total_count or 0) > 0
            else 0.0
        )

        # explicit = 75% scaled star-rating + 25% thumbs approval
        explicit = ((pv.avg_explicit_rating or 0) / 5.0) * 100 * 0.75 + approval_rate * 0.25
        combined = explicit * 0.4 + implicit_rate * 0.6

        prev = await _score_a_week_ago(db, pv_id)
        if prev is None:
            trend = "insufficient_data"
        elif combined > prev + 5:
            trend = "improving"
        elif combined < prev - 5:
            trend = "declining"
        else:
            trend = "stable"

        pv.explicit_approval_rate = approval_rate
        pv.implicit_success_rate = implicit_rate
        pv.combined_score = combined
        pv.performance_trend = trend  # rot shows up here even when the score looks fine


async def _score_a_week_ago(db: AsyncSession, pv_id) -> float | None:
    """Recompute combined_score from prompt_feedback rows older than 7 days,
    so 'declining' means 'worse than last week', not 'low today'."""
    ...  # same arithmetic over feedback WHERE created_at < now() - interval '7 days'
