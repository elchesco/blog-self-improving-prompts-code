"""Layer 3 (part 1) — implicit signals = real downstream outcomes.

The crux of the whole system. These are NOT the model judging itself — they
are business events that happened AFTER the agent's response left the system,
attributed back to the prompt version that produced it (via the trace stamped
in 02-).

A worker runs periodically, finds outcomes that haven't been recorded yet,
and writes one PromptFeedback row each (success or failure).
"""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

# Signal → did it count as success? Negative signals (a re-upload means the
# first pass missed something) record a failure.
SIGNALS = {
    "cfp_accepted": True,  # the talk the agent helped pitch got ACCEPTED
    "cfp_rejected": False,
    "post_published": True,  # the draft the agent wrote got published
    "message_converted": True,  # the outreach the agent drafted converted a lead
    "contract_reuploaded": False,  # user re-uploaded → first analysis missed something
}


async def record_outcome(
    db: AsyncSession, *, prompt_version_id, signal: str
) -> None:
    """Write one implicit feedback row + bump the rolled-up counters on the
    version. Idempotency (don't double-count the same outcome) is enforced by
    the caller's NOT-EXISTS query — see the worker below."""
    success = SIGNALS[signal]
    await db.execute(
        text(
            """
            INSERT INTO prompt_feedback
              (id, prompt_version_id, feedback_type, implicit_signal, created_at)
            VALUES (gen_random_uuid(), :pv, 'implicit', :sig, now())
            """
        ),
        {"pv": prompt_version_id, "sig": signal},
    )
    await db.execute(
        text(
            """
            UPDATE prompt_versions
               SET implicit_total_count   = implicit_total_count + 1,
                   implicit_success_count = implicit_success_count + :inc
             WHERE id = :pv
            """
        ),
        {"pv": prompt_version_id, "inc": 1 if success else 0},
    )


# The worker that finds new outcomes (sketch — one query per signal type):
#
#   SELECT pf.prompt_version_id, c.status
#   FROM cfp_applications c
#   JOIN prompt_feedback pf ON pf.agent_usage_log_id = c.usage_log_id
#   WHERE c.decision IS NOT NULL
#     AND NOT EXISTS (                       -- idempotency: skip already-recorded
#       SELECT 1 FROM prompt_feedback x
#       WHERE x.agent_usage_log_id = c.usage_log_id
#         AND x.implicit_signal IN ('cfp_accepted','cfp_rejected'))
#
# For each row: record_outcome(signal='cfp_accepted' if ACCEPTED else 'cfp_rejected').
