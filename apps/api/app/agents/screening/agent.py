from __future__ import annotations

from sqlalchemy import select

from app.agents.core.base_agent import BaseAgent
from app.agents.core.context import AgentContext
from app.agents.core.policies import SCREENING_POLICY
from app.agents.screening.schemas import ScreeningGuidanceOutput, ScreeningInput
from app.database.base import AsyncSessionLocal
from app.database.models import ScreeningRule


class ScreeningAgent(BaseAgent[ScreeningInput, ScreeningGuidanceOutput]):
    agent_id = "A05"
    agent_key = "screening"
    agent_name = "Screening Agent"
    agent_version = "2.0.0"
    description = (
        "Applies deterministic, versioned screening rules and independent symptom-based safety checks "
        "to generate responsible professional consultation guidance. Never derives severity from model confidence."
    )
    dependencies = ["A01", "A02", "A04"]
    tools = [
        "versioned_rule_evaluator",
        "symptom_red_flag_detector",
        "research_safe_fallback_guard",
    ]
    capabilities = ["symptom_safety_triage", "rule_based_consultation_guidance"]
    input_schema = ScreeningInput
    output_schema = ScreeningGuidanceOutput
    policy = SCREENING_POLICY

    async def execute(
        self, payload: ScreeningInput, ctx: AgentContext
    ) -> tuple[ScreeningGuidanceOutput, list[str], list[str]]:
        async with AsyncSessionLocal() as db:
            rules = (
                await db.execute(select(ScreeningRule).where(ScreeningRule.active.is_(True)))
            ).scalars().all()

        approved_rules = {r.rule_key: r for r in rules if r.approval_status == "CLINICALLY_APPROVED"}
        symptoms = payload.symptoms

        reported: list[str] = []
        missing: list[str] = []
        safety_warnings: list[str] = []
        applied_ids: list[str] = []
        evidence_refs: list[str] = []

        if symptoms is None:
            missing.append("No optional symptom questionnaire was provided.")
        else:
            for field_name in ("pain", "swelling", "bleeding", "discharge", "recent_injury", "rapid_changes", "fever"):
                val = getattr(symptoms, field_name)
                if val is True:
                    reported.append(field_name.replace("_", " "))
                elif val is None:
                    missing.append(field_name.replace("_", " "))
            if symptoms.symptom_duration:
                reported.append(f"duration: {symptoms.symptom_duration}")

        # 1. INDEPENDENT SYMPTOM SAFETY EVALUATION (runs even if image is REJECTED or model ABSTAINS!)
        if symptoms and symptoms.fever and (symptoms.swelling or symptoms.discharge):
            rule = approved_rules.get("RULE-SYM-URGENT-001")
            safety_warnings.append(
                "Reported fever alongside nail swelling or discharge may indicate an acute infection."
            )
            if rule:
                applied_ids.append(rule.rule_key)
                evidence_refs.append(rule.source_reference)
                return (
                    ScreeningGuidanceOutput(
                        guidance_status="GUIDANCE_AVAILABLE",
                        consultation_recommendation=(
                            "Because you reported fever together with swelling or discharge, seek urgent "
                            "in-person medical evaluation today regardless of the photograph result."
                        ),
                        attention_category="URGENT_MEDICAL_ATTENTION",
                        rule_ids_applied=applied_ids,
                        evidence_references=evidence_refs,
                        reported_symptoms_considered=reported,
                        missing_information=missing,
                        safety_warnings=safety_warnings,
                        uncertainty_disclosure=(
                            "Symptom-based safety guidance is evaluated independently of image quality or AI confidence."
                        ),
                    ),
                    evidence_refs,
                    safety_warnings,
                )

        if symptoms and (symptoms.bleeding or symptoms.rapid_changes or symptoms.pain):
            rule = approved_rules.get("RULE-SYM-PROMPT-002")
            safety_warnings.append(
                "Reported bleeding, rapid nail changes, or persistent pain warrant prompt clinical assessment."
            )
            if rule:
                applied_ids.append(rule.rule_key)
                evidence_refs.append(rule.source_reference)
                extra = (
                    " The uploaded photograph did not meet technical quality checks, so please also consider "
                    "capturing a clearer photo if needed—do not delay medical evaluation."
                    if payload.quality_status == "REJECTED"
                    else ""
                )
                return (
                    ScreeningGuidanceOutput(
                        guidance_status="GUIDANCE_AVAILABLE",
                        consultation_recommendation=(
                            "Prompt in-person evaluation by a dermatologist or healthcare professional is "
                            f"recommended based on your reported symptoms ({', '.join(reported)}).{extra}"
                        ),
                        attention_category="PROMPT_PROFESSIONAL_REVIEW",
                        rule_ids_applied=applied_ids,
                        evidence_references=evidence_refs,
                        reported_symptoms_considered=reported,
                        missing_information=missing,
                        safety_warnings=safety_warnings,
                        uncertainty_disclosure=(
                            "A normal or uncertain AI output does not override concerning physical symptoms."
                        ),
                    ),
                    evidence_refs,
                    safety_warnings,
                )

        # 2. Image rejected with no urgent symptoms
        if payload.quality_status == "REJECTED":
            return (
                ScreeningGuidanceOutput(
                    guidance_status="GUIDANCE_AVAILABLE",
                    consultation_recommendation=(
                        "The submitted photograph did not meet minimum technical quality checks. "
                        "Please retake a sharp, evenly lit photo of the nail, or consult a healthcare "
                        "professional directly if you have concerns."
                    ),
                    attention_category="RETAKE_REQUIRED",
                    rule_ids_applied=["POLICY-QUALITY-RETAKE"],
                    reported_symptoms_considered=reported,
                    missing_information=missing,
                    safety_warnings=safety_warnings,
                ),
                ["policy:quality_retake"],
                [],
            )

        # 3. Uncertain classification or model unavailable
        if payload.prediction_status in ("UNCERTAIN_PREDICTION", "MODEL_UNAVAILABLE", "INVALID_INPUT", None):
            return (
                ScreeningGuidanceOutput(
                    guidance_status="INSUFFICIENT_INFORMATION",
                    consultation_recommendation=(
                        "The AI did not produce a sufficiently confident screening output. "
                        "Consider retaking a clearer photograph or consulting a qualified healthcare professional."
                    ),
                    attention_category="INSUFFICIENT_INFORMATION",
                    rule_ids_applied=["POLICY-UNCERTAINTY-ABSTAIN"],
                    reported_symptoms_considered=reported,
                    missing_information=missing,
                    uncertainty_disclosure=(
                        "Confidence thresholding is exploratory and cannot reliably detect unfamiliar conditions."
                    ),
                ),
                ["policy:uncertainty_abstention"],
                [],
            )

        # 4. Condition-specific approved rules (never deriving severity from confidence!)
        cls_label = payload.predicted_class_label or ""
        if cls_label == "acral_lentiginous_melanoma":
            rule = approved_rules.get("RULE-COND-PIGMENT-003")
            if rule:
                applied_ids.append(rule.rule_key)
                evidence_refs.append(rule.source_reference)
                return (
                    ScreeningGuidanceOutput(
                        guidance_status="GUIDANCE_AVAILABLE",
                        consultation_recommendation=(
                            "The model detected a pigmented pattern associated with the Acral Lentiginous "
                            "Melanoma category. Schedule a prompt in-person dermoscopic examination with a "
                            "board-certified dermatologist. This output is a screening hypothesis, not a diagnosis."
                        ),
                        attention_category="PROMPT_PROFESSIONAL_REVIEW",
                        rule_ids_applied=applied_ids,
                        evidence_references=evidence_refs,
                        reported_symptoms_considered=reported,
                        missing_information=missing,
                        safety_warnings=[
                            "Pigmented nail bands require in-person dermatology evaluation to exclude subungual melanoma."
                        ],
                    ),
                    evidence_refs,
                    [],
                )

        # 5. General professional review or research-safe fallback
        general_rule = approved_rules.get("RULE-COND-GENERAL-004")
        if general_rule:
            applied_ids.append(general_rule.rule_key)
            evidence_refs.append(general_rule.source_reference)
            if cls_label == "healthy_nail":
                rec = (
                    "The visual appearance resembles the Healthy Nail reference category. Note that this "
                    "does not rule out dermatological or systemic conditions; consult a healthcare professional "
                    "if you experience symptoms or notice changes."
                )
            else:
                rec = (
                    f"The model output corresponds to the '{cls_label.replace('_', ' ').title()}' category. "
                    "Consider scheduling a routine evaluation with a dermatologist, podiatrist, or primary care "
                    "clinician to discuss these visual findings."
                )
            return (
                ScreeningGuidanceOutput(
                    guidance_status="GUIDANCE_AVAILABLE",
                    consultation_recommendation=rec,
                    attention_category="GENERAL_PROFESSIONAL_REVIEW",
                    rule_ids_applied=applied_ids,
                    evidence_references=evidence_refs,
                    reported_symptoms_considered=reported,
                    missing_information=missing,
                ),
                evidence_refs,
                [],
            )

        # Research-safe fallback when no clinically approved rule is active
        return (
            ScreeningGuidanceOutput(
                guidance_status="RESEARCH_FALLBACK",
                consultation_recommendation=(
                    "No clinically approved decision rule is active for this case. Please consult a qualified "
                    "healthcare professional for personalized evaluation."
                ),
                attention_category="GENERAL_PROFESSIONAL_REVIEW",
                rule_ids_applied=["FALLBACK-RESEARCH-SAFE"],
                reported_symptoms_considered=reported,
                missing_information=missing,
            ),
            ["policy:research_safe_fallback"],
            ["Using research-safe fallback guidance."],
        )


screening_agent = ScreeningAgent()
