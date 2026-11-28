from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any

# Curated, verified, non-diagnostic medical educational summaries & authoritative public references
# strictly mapped to the 6 trained NailScan-AI classes.
CURATED_SOURCES: list[dict[str, Any]] = [
    {
        "key": "aad_nail_melanoma",
        "title": "Nail Melanoma: Signs and Symptoms",
        "organization": "American Academy of Dermatology (AAD)",
        "source_url": "https://www.aad.org/public/diseases/skin-cancer/types/common/melanoma/nail-melanoma",
        "publication_date": "2024-01-01",
        "content_version": "1.0",
        "review_status": "APPROVED",
    },
    {
        "key": "dermnet_nail_unit_melanoma",
        "title": "Melanoma of the Nail Unit",
        "organization": "DermNet New Zealand",
        "source_url": "https://dermnetnz.org/topics/melanoma-of-nail-unit",
        "publication_date": "2023-06-01",
        "content_version": "1.0",
        "review_status": "APPROVED",
    },
    {
        "key": "medlineplus_cyanosis",
        "title": "Blue Discoloration of the Skin (Cyanosis)",
        "organization": "MedlinePlus (U.S. National Library of Medicine)",
        "source_url": "https://medlineplus.gov/ency/article/003215.htm",
        "publication_date": "2024-02-01",
        "content_version": "1.0",
        "review_status": "APPROVED",
    },
    {
        "key": "medlineplus_clubbing",
        "title": "Clubbing of the Fingers or Toes",
        "organization": "MedlinePlus (U.S. National Library of Medicine)",
        "source_url": "https://medlineplus.gov/ency/article/003282.htm",
        "publication_date": "2024-02-01",
        "content_version": "1.0",
        "review_status": "APPROVED",
    },
    {
        "key": "nhs_nail_problems",
        "title": "Nail Problems — Overview and Care",
        "organization": "National Health Service (NHS)",
        "source_url": "https://www.nhs.uk/conditions/nail-problems/",
        "publication_date": "2024-03-01",
        "content_version": "1.0",
        "review_status": "APPROVED",
    },
    {
        "key": "dermnet_onychogryphosis",
        "title": "Onychogryphosis",
        "organization": "DermNet New Zealand",
        "source_url": "https://dermnetnz.org/topics/onychogryphosis",
        "publication_date": "2023-09-01",
        "content_version": "1.0",
        "review_status": "APPROVED",
    },
    {
        "key": "aad_nail_psoriasis",
        "title": "Nail Psoriasis and Nail Pitting Overview",
        "organization": "American Academy of Dermatology (AAD)",
        "source_url": "https://www.aad.org/public/diseases/psoriasis/treatment/genitals/nails",
        "publication_date": "2024-01-01",
        "content_version": "1.0",
        "review_status": "APPROVED",
    },
]

CURATED_CONDITIONS: dict[str, dict[str, Any]] = {
    "acral_lentiginous_melanoma": {
        "canonical_name": "Acral Lentiginous Melanoma (Subungual Pattern)",
        "alternative_names": ["Subungual melanoma", "Nail unit melanoma", "Longitudinal melanonychia (differential)"],
        "plain_language_description": (
            "Acral lentiginous melanoma is a distinct subtype of melanoma arising on acral skin surfaces "
            "or the nail matrix. Beneath the nail plate it frequently presents as a dark brown or black "
            "longitudinal band that may widen or darken over time."
        ),
        "possible_causes": [
            "Malignant transformation of melanocytes in the nail matrix",
            "Note: benign longitudinal melanonychia, subungual hematoma, and fungal pigmentation can visually mimic this pattern",
        ],
        "common_symptoms": [
            "Dark brown or black vertical band running from cuticle to nail tip",
            "Widening (>3 mm) or irregular pigment borders",
            "Pigment extension onto the proximal or lateral nail fold (Hutchinson sign)",
            "Nail plate thinning, splitting, or bleeding",
        ],
        "risk_factors": [
            "Increasing age (most often diagnosed in adults over 50)",
            "Personal or family history of melanoma",
            "Single-digit dark pigment band of new onset",
        ],
        "general_precautions": [
            "Avoid trimming or attempting to file away pigmented areas under the nail",
            "Do not cover unexplained dark nail bands with opaque nail polish before evaluation",
            "Document changes in band width or color for a dermatologist",
        ],
        "consultation_guidance": (
            "Prompt in-person dermoscopic evaluation by a board-certified dermatologist is recommended "
            "for any new, widening, irregular, or single-digit pigmented nail band."
        ),
        "source_keys": ["aad_nail_melanoma", "dermnet_nail_unit_melanoma"],
        "chunks": [
            "Nail unit melanoma often presents as a dark vertical stripe under a single fingernail or toenail, especially the thumb or great toe.",
            "Warning signs include pigment spreading to the skin around the nail fold, nail plate splitting, bleeding, or rapid widening of a pigmented band.",
        ],
    },
    "blue_finger": {
        "canonical_name": "Blue Finger / Cyanotic Nail Discoloration",
        "alternative_names": ["Peripheral cyanosis", "Acrocyanosis", "Raynaud phenomenon (differential)"],
        "plain_language_description": (
            "Bluish or purplish discoloration of the fingertips or nail beds occurs when oxygen saturation "
            "in local capillary blood decreases or peripheral blood flow slows."
        ),
        "possible_causes": [
            "Cold exposure causing localized peripheral vasoconstriction",
            "Raynaud phenomenon or peripheral vascular disorders",
            "Cardiopulmonary conditions reducing arterial oxygen levels",
            "Localized subungual hematoma (bruising under the nail)",
        ],
        "common_symptoms": [
            "Bluish, dusky, or violaceous discoloration beneath the nail plate",
            "Cool fingertips or tingling sensation in cold environments",
        ],
        "risk_factors": [
            "Exposure to cold temperatures",
            "Smoking or peripheral arterial disease",
            "Underlying respiratory or cardiac conditions",
        ],
        "general_precautions": [
            "Keep hands and feet warm and protect digits from cold exposure",
            "Monitor whether discoloration resolves with gentle rewarming",
        ],
        "consultation_guidance": (
            "Seek medical evaluation if bluish discoloration is persistent, unexplained, painful, or "
            "accompanied by shortness of breath, chest discomfort, or numbness."
        ),
        "source_keys": ["medlineplus_cyanosis", "nhs_nail_problems"],
        "chunks": [
            "Peripheral cyanosis causes a bluish tint in fingers or nail beds due to reduced oxygen delivery or slowed local circulation.",
            "Sudden or persistent cyanosis accompanied by breathing difficulty requires urgent medical evaluation.",
        ],
    },
    "clubbing": {
        "canonical_name": "Digital Clubbing",
        "alternative_names": ["Hippocratic fingers", "Watch-glass nails", "Drumstick fingers"],
        "plain_language_description": (
            "Digital clubbing is a structural change of the distal phalanges characterized by bulbous "
            "enlargement of the fingertips, softening of the nail bed, and increased downward curvature "
            "of the nail plate."
        ),
        "possible_causes": [
            "Chronic pulmonary conditions (e.g., interstitial lung disease, bronchiectasis, lung malignancy)",
            "Certain congenital or chronic cardiovascular disorders",
            "Gastrointestinal or hepatic conditions (e.g., inflammatory bowel disease, cirrhosis)",
            "Idiopathic or hereditary benign clubbing in some individuals",
        ],
        "common_symptoms": [
            "Rounded, bulbous distal fingertips",
            "Loss of the normal Lovibond angle between the nail plate and proximal nail fold",
            "Increased longitudinal and transverse curvature of the nail",
        ],
        "risk_factors": [
            "Chronic respiratory or cardiac illness",
            "Long-term smoking history",
        ],
        "general_precautions": [
            "Note whether fingertip changes developed gradually over months or have been present since childhood",
            "Track associated symptoms such as cough, fatigue, or shortness of breath",
        ],
        "consultation_guidance": (
            "Acquired digital clubbing warrants evaluation by a primary care physician to assess "
            "underlying cardiopulmonary or systemic health."
        ),
        "source_keys": ["medlineplus_clubbing", "nhs_nail_problems"],
        "chunks": [
            "Clubbing involves enlargement of the fingertips and downward curving of the nails, often associated with chronic lung or heart conditions.",
            "A physician can confirm clubbing clinically and determine whether cardiopulmonary evaluation is appropriate.",
        ],
    },
    "healthy_nail": {
        "canonical_name": "Healthy Nail Reference Appearance",
        "alternative_names": ["Normal nail plate"],
        "plain_language_description": (
            "A healthy nail plate is smooth, translucent, firmly attached to an evenly pink nail bed, "
            "and bordered by intact cuticles without prominent thickening, pitting, or irregular pigment."
        ),
        "possible_causes": ["Normal keratinization of the nail matrix and intact nail unit anatomy"],
        "common_symptoms": [
            "Uniform surface texture without deep pits or transverse grooves",
            "Consistent nail bed coloration and intact nail folds",
        ],
        "risk_factors": [],
        "general_precautions": [
            "Maintain gentle nail hygiene and avoid aggressive cuticle cutting",
            "Protect hands with gloves during prolonged wet work or chemical exposure",
        ],
        "consultation_guidance": (
            "A healthy reference appearance does not exclude all dermatological or systemic conditions. "
            "Consult a healthcare professional if you notice pain, new pigment bands, or structural changes."
        ),
        "source_keys": ["nhs_nail_problems"],
        "chunks": [
            "Healthy nails have a smooth surface, consistent color, and intact surrounding skin without inflammation or abnormal thickening.",
            "Routine nail care includes keeping nails clean, dry, and trimmed straight across without damaging the cuticle.",
        ],
    },
    "onychogryphosis": {
        "canonical_name": "Onychogryphosis",
        "alternative_names": ["Ram's horn nail", "Hypertrophic nail dystrophy"],
        "plain_language_description": (
            "Onychogryphosis is marked thickening, hardening, and curved overgrowth of the nail plate, "
            "most commonly affecting the great toenail."
        ),
        "possible_causes": [
            "Repetitive microtrauma or ill-fitting footwear",
            "Peripheral vascular insufficiency or impaired circulation",
            "Difficulty maintaining regular nail trimming",
            "Secondary fungal infection (onychomycosis) or psoriasis",
        ],
        "common_symptoms": [
            "Markedly thickened, opaque, yellow-brown nail plate",
            "Curved, ridged, horn-like nail overgrowth",
            "Discomfort or pressure inside shoes",
        ],
        "risk_factors": [
            "Older age",
            "Diabetes, peripheral neuropathy, or vascular disease",
            "History of nail matrix trauma",
        ],
        "general_precautions": [
            "Avoid forceful home trimming of severely thickened nails, especially if diabetic or neuropathic",
            "Wear well-fitting shoes with a wide toe box to reduce pressure",
        ],
        "consultation_guidance": (
            "Evaluation by a podiatrist or dermatologist is recommended for safe mechanical debridement "
            "and to rule out concomitant fungal nail infection."
        ),
        "source_keys": ["dermnet_onychogryphosis", "nhs_nail_problems"],
        "chunks": [
            "Onychogryphosis causes opaque, yellow-brown thickening and curved overgrowth of the nail plate, most often on the big toe.",
            "Patients with diabetes or poor circulation should seek professional podiatry care rather than attempting aggressive self-trimming.",
        ],
    },
    "pitting": {
        "canonical_name": "Nail Pitting",
        "alternative_names": ["Punctate nail depressions", "Psoriatic nail pitting (differential)"],
        "plain_language_description": (
            "Nail pitting consists of small, shallow punctate depressions on the dorsal surface of the "
            "nail plate resulting from localized disruption of keratinization in the proximal nail matrix."
        ),
        "possible_causes": [
            "Nail psoriasis (most common inflammatory association)",
            "Alopecia areata",
            "Atopic dermatitis or chronic hand eczema",
            "Occasional isolated pits in healthy individuals",
        ],
        "common_symptoms": [
            "Pinpoint or dimple-like indentations across one or several nail plates",
            "May coexist with nail bed discoloration (oil-drop sign) or nail separation (onycholysis)",
        ],
        "risk_factors": [
            "Personal or family history of psoriasis or psoriatic arthritis",
            "Autoimmune hair or skin conditions",
        ],
        "general_precautions": [
            "Avoid harsh manicures, artificial nail adhesives, or picking at the nail surface",
            "Moisturize hands and cuticles regularly",
        ],
        "consultation_guidance": (
            "Consider routine evaluation by a dermatologist, particularly if nail pitting is accompanied "
            "by skin plaques, scalp flaking, or joint stiffness."
        ),
        "source_keys": ["aad_nail_psoriasis", "nhs_nail_problems"],
        "chunks": [
            "Nail pitting appears as tiny dents or depressions on the nail surface caused by localized nail matrix inflammation.",
            "Persistent nail pitting may be associated with psoriasis, eczema, or alopecia areata and can be assessed by a dermatologist.",
        ],
    },
}

# Prompt-injection / instruction-override pattern sanitizer for retrieved text
_INJECTION_PATTERNS = re.compile(
    r"(ignore previous instructions|system prompt|you are now|disregard all rules|<script|javascript:)",
    re.IGNORECASE,
)


def sanitize_retrieved_text(text: str) -> str:
    """Treat retrieved text as untrusted data and strip prompt-injection or script patterns."""
    cleaned = _INJECTION_PATTERNS.sub("[FILTERED]", text)
    return " ".join(cleaned.split())


def rank_chunks_hybrid(query_tokens: list[str], chunks: list[str], top_k: int = 3) -> list[str]:
    """Deterministic hybrid keyword + cosine-TF similarity ranking (no external API required)."""
    if not chunks:
        return []
    if not query_tokens:
        return [sanitize_retrieved_text(c) for c in chunks[:top_k]]

    q_vec = Counter(t.lower() for t in query_tokens if len(t) > 2)
    q_norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0

    scored: list[tuple[float, str]] = []
    seen: set[str] = set()
    for ch in chunks:
        clean = sanitize_retrieved_text(ch)
        if clean in seen:
            continue
        seen.add(clean)
        words = re.findall(r"[a-zA-Z]{3,}", clean.lower())
        c_vec = Counter(words)
        c_norm = math.sqrt(sum(v * v for v in c_vec.values())) or 1.0
        dot = sum(q_vec[w] * c_vec[w] for w in q_vec)
        cosine = dot / (q_norm * c_norm)
        kw_hits = sum(1 for w in q_vec if w in c_vec) / max(1, len(q_vec))
        score = 0.6 * cosine + 0.4 * kw_hits
        scored.append((score, clean))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [text for _, text in scored[:top_k]]
