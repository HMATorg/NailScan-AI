from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.base import get_db
from app.database.models import KnowledgeCondition, KnowledgeSource

router = APIRouter(prefix="/knowledge", tags=["Knowledge Base"])


@router.get("/conditions")
async def list_knowledge_conditions(db: Annotated[AsyncSession, Depends(get_db)]):
    rows = (
        await db.execute(
            select(KnowledgeCondition).where(KnowledgeCondition.review_status == "APPROVED")
        )
    ).scalars().all()
    return {
        "items": [
            {
                "id": c.id,
                "canonical_name": c.canonical_name,
                "model_class_mapping": c.model_class_mapping,
                "review_status": c.review_status,
                "content_version": c.content_version,
                "last_reviewed_at": c.last_reviewed_at.isoformat() if c.last_reviewed_at else None,
                "structured_content": c.structured_content,
            }
            for c in rows
        ]
    }


@router.get("/conditions/{condition_id}")
async def get_knowledge_condition(condition_id: str, db: Annotated[AsyncSession, Depends(get_db)]):
    res = await db.execute(
        select(KnowledgeCondition).where(
            (KnowledgeCondition.id == condition_id)
            | (KnowledgeCondition.model_class_mapping == condition_id)
        )
    )
    c = res.scalar_one_or_none()
    if c is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Condition knowledge entry not found.")
    return {
        "id": c.id,
        "canonical_name": c.canonical_name,
        "model_class_mapping": c.model_class_mapping,
        "review_status": c.review_status,
        "content_version": c.content_version,
        "last_reviewed_at": c.last_reviewed_at.isoformat() if c.last_reviewed_at else None,
        "structured_content": c.structured_content,
    }


@router.get("/sources")
async def list_knowledge_sources(db: Annotated[AsyncSession, Depends(get_db)]):
    rows = (
        await db.execute(
            select(KnowledgeSource).where(KnowledgeSource.review_status == "APPROVED")
        )
    ).scalars().all()
    return {
        "items": [
            {
                "id": s.id,
                "title": s.title,
                "organization": s.organization,
                "source_url": s.source_url,
                "publication_date": s.publication_date,
                "content_version": s.content_version,
                "review_status": s.review_status,
                "retrieved_at": s.retrieved_at.isoformat() if s.retrieved_at else None,
            }
            for s in rows
        ]
    }
