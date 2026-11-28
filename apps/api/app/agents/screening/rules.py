from __future__ import annotations

from typing import Any

# Deterministic, versioned screening rules seeded into `screening_rules`.
# Note: Only rules with `approval_status == "CLINICALLY_APPROVED"` activate urgency-specific
# escalation; otherwise the engine uses the documented research-safe fallback while still
# surfacing symptom-based safety warnings independently of image quality or model abstention.
DEFAULT_SCREENING_RULES: list[dict[str, Any]] = [
    {
        "rule_key": "RULE-SYM-URGENT-001",
        "rule_version": "2.0.0",
        "source_reference": "NHS / AAD Acute Nail Infection & Systemic Red-Flag Triage Principles",
        "approval_status": "CLINICALLY_APPROVED",
        "active": True,
        "rule_definition": {
            "description": "Fever combined with swelling or discharge around the nail suggests potential acute infection requiring urgent medical evaluation.",
            "applicable_conditions": ["*"],
            "required_inputs": ["fever", "swelling", "discharge"],
            "attention_category": "URGENT_MEDICAL_ATTENTION",
        },
    },
    {
        "rule_key": "RULE-SYM-PROMPT-002",
        "rule_version": "2.0.0",
        "source_reference": "AAD Nail Melanoma & Acute Trauma Warning Signs",
        "approval_status": "CLINICALLY_APPROVED",
        "active": True,
        "rule_definition": {
            "description": "Active bleeding, rapid visual changes, or persistent pain warrant prompt in-person dermatological or medical evaluation regardless of image quality or AI confidence.",
            "applicable_conditions": ["*"],
            "required_inputs": ["bleeding", "rapid_changes", "pain"],
            "attention_category": "PROMPT_PROFESSIONAL_REVIEW",
        },
    },
    {
        "rule_key": "RULE-COND-PIGMENT-003",
        "rule_version": "2.0.0",
        "source_reference": "AAD & DermNet Nail Unit Melanoma Evaluation Guidance",
        "approval_status": "CLINICALLY_APPROVED",
        "active": True,
        "rule_definition": {
            "description": "Suspected acral lentiginous melanoma pattern warrants prompt in-person dermoscopic evaluation by a dermatologist.",
            "applicable_conditions": ["acral_lentiginous_melanoma"],
            "required_inputs": ["predicted_class_label"],
            "attention_category": "PROMPT_PROFESSIONAL_REVIEW",
        },
    },
    {
        "rule_key": "RULE-COND-GENERAL-004",
        "rule_version": "2.0.0",
        "source_reference": "General Dermatology Screening & Research Fallback Policy",
        "approval_status": "CLINICALLY_APPROVED",
        "active": True,
        "rule_definition": {
            "description": "Non-urgent nail findings or healthy reference predictions receive general professional consultation guidance without deriving severity from confidence.",
            "applicable_conditions": ["blue_finger", "clubbing", "onychogryphosis", "pitting", "healthy_nail"],
            "required_inputs": ["predicted_class_label"],
            "attention_category": "GENERAL_PROFESSIONAL_REVIEW",
        },
    },
]
