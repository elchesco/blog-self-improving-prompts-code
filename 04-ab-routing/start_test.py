"""Layer 4 — open an A/B test from an approved rewrite suggestion.

The variant is registered NOT active (activate=False) — it never serves from
the active row, only via the test's traffic split. 90/10, not 50/50: a bad
variant taxes only 10% of traffic while it proves itself or dies.
"""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.learning.prompt_registry import PromptRegistry
from app.models.learning import ABTest


async def start_test(
    db: AsyncSession,
    *,
    agent_name: str,
    prompt_type: str,
    control_version_id: uuid.UUID,
    variant_text: str,
    name: str,
) -> ABTest:
    # Register the rewrite as a NON-active variant.
    variant = await PromptRegistry(db).register_prompt(
        agent_name=agent_name,
        prompt_type=prompt_type,
        prompt_text=variant_text,
        activate=False,
    )

    # FOLLOW-UP (07-): nothing here stops a second RUNNING test for the same
    # prompt. A partial unique index — UNIQUE (agent_name, prompt_type)
    # WHERE status='RUNNING' — would make the duplicate impossible instead of
    # merely survivable on the read side.
    test = ABTest(
        agent_name=agent_name,
        prompt_type=prompt_type,
        name=name,
        status="RUNNING",
        control_version_id=control_version_id,
        variant_version_id=variant.id,
        control_traffic_pct=90,
        variant_traffic_pct=10,
        min_samples=50,
    )
    db.add(test)
    await db.flush()
    return test
