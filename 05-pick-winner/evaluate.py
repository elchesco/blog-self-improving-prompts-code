"""Layer 5 — decide a winner (or don't). Runs on a schedule.

Boring thresholds on purpose — boring is what stops you promoting noise:
  * min_samples (50)        : below this a 'win' is RNG. Don't look yet.
  * WINNER_DIFF_PTS (10)    : a 2-pt edge is noise. Demand a real gap.
  * HARD_STOP_SAMPLES (500) : if 500 uses can't separate them, keep control.

Promotion = activate(winner) — the same one-write hot-swap as registering a
version. Live on the next request.
"""

from __future__ import annotations

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.learning import ABTest, PromptVersion

WINNER_DIFF_PTS = 10
HARD_STOP_SAMPLES = 500


async def evaluate_running_tests(db: AsyncSession) -> dict[str, int]:
    tests = (
        (await db.execute(select(ABTest).where(ABTest.status == "RUNNING")))
        .scalars()
        .all()
    )
    out = {"variant_win": 0, "control_win": 0, "inconclusive": 0, "waiting": 0}
    for test in tests:
        out[await _evaluate_one(db, test)] = out.get(await _evaluate_one(db, test), 0)
    return out


async def _activate(db: AsyncSession, version_id) -> None:
    v = await db.get(PromptVersion, version_id)
    await db.execute(
        update(PromptVersion)
        .where(
            PromptVersion.agent_name == v.agent_name,
            PromptVersion.prompt_type == v.prompt_type,
            PromptVersion.is_active.is_(True),
        )
        .values(is_active=False)
    )
    v.is_active = True


async def _evaluate_one(db: AsyncSession, test: ABTest) -> str:
    control = await db.get(PromptVersion, test.control_version_id)
    variant = await db.get(PromptVersion, test.variant_version_id)

    if (variant.usage_count or 0) < test.min_samples:
        return "waiting"  # not enough samples yet

    diff = (variant.combined_score or 0.0) - (control.combined_score or 0.0)

    if abs(diff) >= WINNER_DIFF_PTS:
        winner = variant if diff > 0 else control
        await _activate(db, winner.id)  # promote — hot-swap
        test.status = "COMPLETED"
        test.winner_version_id = winner.id
        return "variant_win" if diff > 0 else "control_win"

    if (variant.usage_count or 0) >= HARD_STOP_SAMPLES:
        await _activate(db, control.id)  # no clear edge → keep the incumbent
        test.status = "COMPLETED"
        test.winner_version_id = control.id
        return "inconclusive"

    return "waiting"  # not enough separation yet — keep running
