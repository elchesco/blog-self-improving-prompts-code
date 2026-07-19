"""Layer 2 — agents resolve the prompt at request time.

Drop-in replacement for ``FOO_PROMPT.format(**vars)``. The text comes from
the registry; if there's no row (fresh deploy / unseeded), it falls back to
the hardcoded constant. So the registry is an OVERRIDE, never a hard
dependency — adopt it one agent at a time.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.learning.prompt_registry import PromptRegistry


async def resolve_prompt(
    db: AsyncSession,
    *,
    agent_name: str,
    prompt_type: str,
    template_vars: dict,
    fallback_text: str,
) -> str:
    try:
        text, _version_id = await PromptRegistry(db).get_prompt(
            agent_name=agent_name,
            prompt_type=prompt_type,
            template_vars=template_vars,
        )
        # In real code, stamp _version_id onto the request trace here so a
        # later outcome (03-) attributes to the exact version that produced
        # this response. That link is what makes the scoring meaningful.
        return text
    except LookupError:
        # No row in the registry → behave exactly like the old constant.
        return fallback_text.format(**template_vars)


# BEFORE:  prompt = SUMMARY_PROMPT.format(text=text)
# AFTER:   prompt = await resolve_prompt(db, agent_name="agent_x",
#              prompt_type="SUMMARY", template_vars={"text": text},
#              fallback_text=SUMMARY_PROMPT)
