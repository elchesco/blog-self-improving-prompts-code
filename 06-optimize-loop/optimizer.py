"""Layer 6 — close the loop: rewrite the losers.

Daily, find underperforming prompt versions, ask an LLM to rewrite each one
given its current text + scores, and file the rewrite as a PENDING
suggestion. The A/B manager (04-) picks PENDING suggestions up and opens
tests. A human approves what enters a test — the optimizer SUGGESTS, it does
not auto-deploy prose into prod.

    seed -> resolve -> measure (outcomes) -> optimize (here) -> A/B -> promote -> ...
"""

from __future__ import annotations

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bedrock import BedrockClient
from app.models.learning import PromptImprovementSuggestion, PromptVersion

# Underperformer if ANY of these. Tunable per deploy.
LOW_SCORE = 40        # enough data, just bad
MIN_USAGE_FOR_LOW = 30
DECLINING_SCORE = 60  # rotting even if not yet terrible


async def find_underperformers(db: AsyncSession) -> list[PromptVersion]:
    return list(
        (
            await db.execute(
                select(PromptVersion).where(
                    PromptVersion.is_active.is_(True),
                    or_(
                        (PromptVersion.usage_count >= MIN_USAGE_FOR_LOW)
                        & (PromptVersion.combined_score < LOW_SCORE),
                        (PromptVersion.performance_trend == "declining")
                        & (PromptVersion.combined_score < DECLINING_SCORE),
                    ),
                )
            )
        )
        .scalars()
        .all()
    )


async def suggest_rewrites(db: AsyncSession, bedrock: BedrockClient) -> int:
    suggested = 0
    for pv in await find_underperformers(db):
        # Skip if a suggestion is already PENDING / IN_TEST for this prompt.
        exists = (
            await db.execute(
                select(PromptImprovementSuggestion.id).where(
                    PromptImprovementSuggestion.prompt_version_id == pv.id,
                    PromptImprovementSuggestion.status.in_(["PENDING", "IN_TEST"]),
                )
            )
        ).scalar_one_or_none()
        if exists:
            continue

        rewrite = await bedrock.complete(
            f"This prompt scores {pv.combined_score:.0f}/100 "
            f"(trend: {pv.performance_trend}). Rewrite it to improve real "
            f"downstream outcomes, keeping the same task + variables:\n\n"
            f"{pv.prompt_text}"
        )
        db.add(
            PromptImprovementSuggestion(
                prompt_version_id=pv.id,
                suggested_text=rewrite,
                status="PENDING",  # a human approves before it enters a test
            )
        )
        suggested += 1
    return suggested
