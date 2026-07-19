"""Layer 1 — the prompt becomes data.

Three tables carry the whole loop:
  * PromptVersion  — one row per (agent, type, version); one is active.
                     Carries the rolled-up quality the scorer fills in (03).
  * PromptFeedback — one row per signal (explicit rating/thumbs OR an
                     implicit downstream outcome) tied to a version.
  * ABTest         — control vs variant + traffic split (04).
"""

from __future__ import annotations

import uuid
from datetime import datetime

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base  # your declarative base


class PromptVersion(Base):
    __tablename__ = "prompt_versions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    agent_name: Mapped[str] = mapped_column(sa.String(50))
    prompt_type: Mapped[str] = mapped_column(sa.String(80))
    version: Mapped[int] = mapped_column(sa.Integer, default=1)
    prompt_text: Mapped[str] = mapped_column(sa.Text)
    is_active: Mapped[bool] = mapped_column(sa.Boolean, default=False)
    is_control: Mapped[bool] = mapped_column(sa.Boolean, default=False)
    ab_test_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)

    # Usage + rolled-up quality (written by the scorer, see 03-).
    usage_count: Mapped[int] = mapped_column(sa.Integer, default=0)
    avg_explicit_rating: Mapped[float] = mapped_column(sa.Float, default=0.0)
    thumbs_up: Mapped[int] = mapped_column(sa.Integer, default=0)
    thumbs_down: Mapped[int] = mapped_column(sa.Integer, default=0)
    explicit_approval_rate: Mapped[float] = mapped_column(sa.Float, default=0.0)
    implicit_success_count: Mapped[int] = mapped_column(sa.Integer, default=0)
    implicit_total_count: Mapped[int] = mapped_column(sa.Integer, default=0)
    implicit_success_rate: Mapped[float] = mapped_column(sa.Float, default=0.0)
    combined_score: Mapped[float] = mapped_column(sa.Float, default=0.0)
    performance_trend: Mapped[str] = mapped_column(
        sa.String(20), default="insufficient_data"
    )  # improving | stable | declining | insufficient_data
    last_evaluated_at: Mapped[datetime | None] = mapped_column(nullable=True)

    # NOTE: nothing here enforces "one active per (agent, type)" or "one
    # RUNNING test per prompt". See 07-the-trap. If you want it to be an
    # invariant, add a partial unique index — don't just assume it.


class PromptFeedback(Base):
    __tablename__ = "prompt_feedback"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    prompt_version_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("prompt_versions.id")
    )
    feedback_type: Mapped[str] = mapped_column(sa.String(32))  # explicit | implicit
    rating: Mapped[int | None] = mapped_column(nullable=True)  # 1–5
    thumbs_up: Mapped[bool | None] = mapped_column(nullable=True)
    implicit_signal: Mapped[str | None] = mapped_column(
        sa.String(64), nullable=True
    )  # cfp_accepted | post_published | message_converted | contract_reuploaded ...
    created_at: Mapped[datetime] = mapped_column(server_default=sa.func.now())


class ABTest(Base):
    __tablename__ = "prompt_ab_tests"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    agent_name: Mapped[str] = mapped_column(sa.String(50))
    prompt_type: Mapped[str] = mapped_column(sa.String(80))
    name: Mapped[str] = mapped_column(sa.String(200))
    status: Mapped[str] = mapped_column(
        sa.String(20), default="RUNNING"
    )  # RUNNING | COMPLETED | CANCELLED
    control_version_id: Mapped[uuid.UUID] = mapped_column()
    variant_version_id: Mapped[uuid.UUID] = mapped_column()
    winner_version_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    control_traffic_pct: Mapped[int] = mapped_column(sa.Integer, default=90)
    variant_traffic_pct: Mapped[int] = mapped_column(sa.Integer, default=10)
    min_samples: Mapped[int] = mapped_column(sa.Integer, default=50)
    created_at: Mapped[datetime] = mapped_column(server_default=sa.func.now())
