"""Add Phase II multi-agent orchestration, knowledge base, and screening rule tables.

Revision ID: 0002_multi_agent_schema
Revises: 0001_initial_schema
Create Date: 2026-11-28
"""
from __future__ import annotations

from alembic import op
from app.database.base import Base
import app.database.models  # noqa: F401

revision = "0002_multi_agent_schema"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None

NEW_TABLES = [
    "agent_definitions",
    "agent_workflow_runs",
    "agent_executions",
    "agent_events",
    "workflow_checkpoints",
    "knowledge_sources",
    "knowledge_conditions",
    "knowledge_chunks",
    "screening_rules",
    "screening_guidance",
]


def upgrade() -> None:
    bind = op.get_bind()
    tables = [Base.metadata.tables[name] for name in NEW_TABLES if name in Base.metadata.tables]
    Base.metadata.create_all(bind=bind, tables=tables, checkfirst=True)


def downgrade() -> None:
    for name in reversed(NEW_TABLES):
        op.drop_table(name)
