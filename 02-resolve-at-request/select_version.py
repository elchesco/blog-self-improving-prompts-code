"""Layer 2 — the A/B-aware version picker behind get_prompt.

get_prompt() calls _select_version(), then bumps usage_count + returns
(text, version_id). _select_version routes by a RUNNING A/B test if one
exists, else returns the active row.

This is the EXACT spot the 07-the-trap bug lived: the original used
scalar_one_or_none() and crashed when two RUNNING tests existed. This
version tolerates duplicates (pick newest, log) — see 07- for the story.
"""

from __future__ import annotations

import random

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.learning import ABTest, PromptVersion

logger = structlog.get_logger(__name__)


async def select_version(
    db: AsyncSession, agent_name: str, prompt_type: str
) -> PromptVersion | None:
    # RUNNING A/B test? route by traffic. Tolerate >1 (no DB constraint
    # guarantees a single running test — see 07-the-trap).
    tests = (
        (
            await db.execute(
                select(ABTest)
                .where(
                    ABTest.status == "RUNNING",
                    ABTest.agent_name == agent_name,
                    ABTest.prompt_type == prompt_type,
                )
                .order_by(ABTest.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    if len(tests) > 1:
        logger.warning(
            "multiple_running_abtests",
            agent_name=agent_name,
            prompt_type=prompt_type,
            count=len(tests),
        )
    test = tests[0] if tests else None

    if test is not None:
        roll = random.randint(1, 100)  # noqa: S311 — not security-sensitive
        chosen = (
            test.variant_version_id
            if roll <= test.variant_traffic_pct
            else test.control_version_id
        )
        return (
            await db.execute(select(PromptVersion).where(PromptVersion.id == chosen))
        ).scalars().first()

    # No test → the active row (also tolerate >1 defensively).
    versions = (
        (
            await db.execute(
                select(PromptVersion)
                .where(
                    PromptVersion.agent_name == agent_name,
                    PromptVersion.prompt_type == prompt_type,
                    PromptVersion.is_active.is_(True),
                )
                .order_by(PromptVersion.version.desc())
            )
        )
        .scalars()
        .all()
    )
    if len(versions) > 1:
        logger.warning(
            "multiple_active_prompt_versions",
            agent_name=agent_name,
            prompt_type=prompt_type,
            count=len(versions),
        )
    return versions[0] if versions else None
