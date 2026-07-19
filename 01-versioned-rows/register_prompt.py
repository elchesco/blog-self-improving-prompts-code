"""Layer 1 — publish a new prompt version (one DB write, not a deploy).

Activating a new version deactivates the previous active one in the same
transaction, so "ship a new prompt" is atomic. The seed step (not shown)
inserts each hardcoded prompt as version 1 the first time — that seed is
also the fallback the resolver uses (see 02-).
"""

from __future__ import annotations

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.learning import PromptVersion


class PromptRegistry:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def _max_version(self, agent_name: str, prompt_type: str) -> int:
        cur = (
            await self.db.execute(
                select(func.max(PromptVersion.version)).where(
                    PromptVersion.agent_name == agent_name,
                    PromptVersion.prompt_type == prompt_type,
                )
            )
        ).scalar_one_or_none()
        return cur or 0

    async def register_prompt(
        self,
        *,
        agent_name: str,
        prompt_type: str,
        prompt_text: str,
        activate: bool,
    ) -> PromptVersion:
        if activate:
            # Deactivate the current active row first — atomic with the insert.
            await self.db.execute(
                update(PromptVersion)
                .where(
                    PromptVersion.agent_name == agent_name,
                    PromptVersion.prompt_type == prompt_type,
                    PromptVersion.is_active.is_(True),
                )
                .values(is_active=False)
            )

        pv = PromptVersion(
            agent_name=agent_name,
            prompt_type=prompt_type,
            version=await self._max_version(agent_name, prompt_type) + 1,
            prompt_text=prompt_text,
            is_active=activate,
        )
        self.db.add(pv)
        await self.db.flush()
        return pv
