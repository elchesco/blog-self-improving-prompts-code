"""07 — the bug that took down every query for a prompt.

A self-serve feature started failing with:

    Multiple rows were found when one or none was required

Root cause: nothing enforces a single RUNNING A/B test per prompt, and two
had been opened 13 seconds apart. The version-selector used
scalar_one_or_none(), which raises MultipleResultsFound on >1 row — so EVERY
request for that prompt threw. Worse, resolve_prompt only caught LookupError,
so the exception sailed past the fallback out to the user.
"""

# ─────────────────────────────────────────────────────────────────────────
# BEFORE — a latent crash. "There should only be one" wasn't a constraint.
# ─────────────────────────────────────────────────────────────────────────
#
#   test = (await db.execute(
#       select(ABTest).where(ABTest.status == "RUNNING",
#                            ABTest.agent_name == name,
#                            ABTest.prompt_type == ptype))
#   ).scalar_one_or_none()        # raises MultipleResultsFound on 2 rows
#
# ─────────────────────────────────────────────────────────────────────────
# AFTER — tolerate the violation: fetch ordered, pick newest, log it.
# (full version in 02-resolve-at-request/select_version.py)
# ─────────────────────────────────────────────────────────────────────────
#
#   tests = (await db.execute(
#       select(ABTest).where(...).order_by(ABTest.created_at.desc())
#   )).scalars().all()
#   if len(tests) > 1:
#       logger.warning("multiple_running_abtests", count=len(tests), ...)
#   test = tests[0] if tests else None
#
# ─────────────────────────────────────────────────────────────────────────
# DATA FIX — dedupe the rows that already exist.
# ─────────────────────────────────────────────────────────────────────────
#
#   UPDATE prompt_ab_tests SET status = 'CANCELLED' WHERE id = '<older>';
#
# ─────────────────────────────────────────────────────────────────────────
# REAL FIX — make it impossible, not merely survivable (follow-up).
# ─────────────────────────────────────────────────────────────────────────
#
#   CREATE UNIQUE INDEX one_running_test_per_prompt
#   ON prompt_ab_tests (agent_name, prompt_type)
#   WHERE status = 'RUNNING';
#
# Lesson: scalar_one_or_none() is a time bomb anywhere the "only one"
# invariant isn't a DB constraint. If a unique index doesn't guarantee it,
# the read path must tolerate the second row — don't assume it away.
