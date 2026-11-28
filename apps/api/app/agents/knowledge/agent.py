from __future__ import annotations

from sqlalchemy import select

from app.agents.core.base_agent import BaseAgent
from app.agents.core.context import AgentContext
from app.agents.core.policies import KNOWLEDGE_POLICY
from app.agents.knowledge.repository import CURATED_CONDITIONS, rank_chunks_hybrid, sanitize_retrieved_text
from app.agents.knowledge.schemas import CitationItem, KnowledgeInput, KnowledgeOutput
from app.database.base import AsyncSessionLocal
from app.database.models import KnowledgeChunk, KnowledgeCondition, KnowledgeSource


class KnowledgeAgent(BaseAgent[KnowledgeInput, KnowledgeOutput]):
    agent_id = "A04"
    agent_key = "knowledge"
    agent_name = "Knowledge Agent"
    agent_version = "2.0.0"
    description = (
        "Retrieves curated, citation-validated medical educational information mapped strictly "
        "to verified condition entries. Never receives raw patient photographs."
    )
    dependencies = ["A02"]
    tools = [
        "canonical_condition_lookup",
        "approved_citation_validator",
        "hybrid_chunk_retriever",
        "prompt_injection_sanitizer",
    ]
    capabilities = ["verified_medical_rag", "citation_validation"]
    input_schema = KnowledgeInput
    output_schema = KnowledgeOutput
    policy = KNOWLEDGE_POLICY

    async def execute(
        self, payload: KnowledgeInput, ctx: AgentContext
    ) -> tuple[KnowledgeOutput, list[str], list[str]]:
        if payload.prediction_status == "UNCERTAIN_PREDICTION":
            return (
                KnowledgeOutput(
                    knowledge_status="UNCERTAIN_SUPPRESSED",
                    limitations=(
                        "Condition-specific educational content is suppressed because the model "
                        "prediction was uncertain. Please retake a clearer image or consult a professional."
                    ),
                ),
                [],
                ["Condition-specific knowledge suppressed due to uncertain classification."],
            )

        cls_key = (payload.predicted_class_label or "").strip().lower()
        if not cls_key:
            return (
                KnowledgeOutput(knowledge_status="KNOWLEDGE_UNAVAILABLE"),
                [],
                ["No predicted class provided for knowledge retrieval."],
            )

        # Primary retrieval from PostgreSQL/SQLite curated knowledge tables (approved entries only)
        async with AsyncSessionLocal() as db:
            cond_res = await db.execute(
                select(KnowledgeCondition).where(
                    KnowledgeCondition.model_class_mapping == cls_key,
                    KnowledgeCondition.review_status == "APPROVED",
                )
            )
            cond = cond_res.scalar_one_or_none()
            if cond is None:
                return (
                    KnowledgeOutput(
                        knowledge_status="KNOWLEDGE_UNAVAILABLE",
                        canonical_class=cls_key,
                        limitations=(
                            f"No approved medical knowledge entry exists for category '{cls_key}'. "
                            "NailScan-AI does not guess the nearest condition by similarity alone."
                        ),
                    ),
                    [],
                    [f"Approved knowledge unavailable for class '{cls_key}'."],
                )

            chunk_rows = (
                await db.execute(
                    select(KnowledgeChunk, KnowledgeSource)
                    .join(KnowledgeSource, KnowledgeChunk.source_id == KnowledgeSource.id)
                    .where(
                        KnowledgeChunk.condition_id == cond.id,
                        KnowledgeSource.review_status == "APPROVED",
                    )
                )
            ).all()

        citations_map: dict[str, CitationItem] = {}
        raw_chunks: list[str] = []
        for ch, src in chunk_rows:
            raw_chunks.append(ch.permitted_content)
            if src.id not in citations_map:
                citations_map[src.id] = CitationItem(
                    source_id=src.id,
                    title=src.title,
                    organization=src.organization,
                    source_url=src.source_url,
                    publication_date=src.publication_date,
                    content_version=src.content_version,
                    review_status=src.review_status,
                )

        # Validate that every retrieved educational response is backed by at least one approved citation
        citations = list(citations_map.values())
        if not citations:
            return (
                KnowledgeOutput(
                    knowledge_status="KNOWLEDGE_UNAVAILABLE",
                    canonical_class=cls_key,
                    limitations="No approved source citations found for this condition entry.",
                ),
                [],
                ["Knowledge entry lacked approved source citations."],
            )

        content = cond.structured_content or CURATED_CONDITIONS.get(cls_key, {})
        query_tokens = cls_key.split("_") + list(payload.query_terms)
        ranked_excerpts = rank_chunks_hybrid(query_tokens, raw_chunks, top_k=3)

        output = KnowledgeOutput(
            knowledge_status="AVAILABLE",
            condition_name=cond.canonical_name,
            canonical_class=cls_key,
            educational_summary=sanitize_retrieved_text(content.get("plain_language_description", "")),
            possible_causes=[sanitize_retrieved_text(x) for x in content.get("possible_causes", [])],
            common_symptoms=[sanitize_retrieved_text(x) for x in content.get("common_symptoms", [])],
            risk_factors=[sanitize_retrieved_text(x) for x in content.get("risk_factors", [])],
            general_precautions=[sanitize_retrieved_text(x) for x in content.get("general_precautions", [])],
            consultation_guidance=sanitize_retrieved_text(content.get("consultation_guidance", "")),
            citations=citations,
            retrieved_excerpts=ranked_excerpts,
            evidence_version=cond.content_version,
            review_status=cond.review_status,
        )
        evidence_refs = [f"source:{c.organization}:{c.title}" for c in citations]
        return output, evidence_refs, []


knowledge_agent = KnowledgeAgent()
