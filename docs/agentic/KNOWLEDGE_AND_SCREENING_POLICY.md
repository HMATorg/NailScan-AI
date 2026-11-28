# Knowledge Base & Screening Rule Policy

## 1. Curated Medical Knowledge Sources (A04)
All 6 trained model classes are mapped strictly via `knowledge_conditions.model_class_mapping` to approved educational summaries backed by verified public sources:
- **American Academy of Dermatology (AAD):** Nail Melanoma, Nail Psoriasis & Pitting
- **DermNet New Zealand:** Melanoma of the Nail Unit, Onychogryphosis
- **MedlinePlus (U.S. National Library of Medicine):** Cyanosis, Clubbing of Fingers/Toes
- **National Health Service (NHS):** Nail Problems Overview and Care

### Safeguards
- Unmapped classes return `KNOWLEDGE_UNAVAILABLE` (never guessed via nearest-neighbor embedding similarity).
- Uncertain predictions (`UNCERTAIN_PREDICTION`) return `UNCERTAIN_SUPPRESSED`.
- Every retrieved response requires at least one `APPROVED` source citation.
- Prompt-injection patterns (`ignore previous instructions`, `<script`, etc.) are stripped by `sanitize_retrieved_text`.

## 2. Deterministic Screening Rules (A05)
- **Independent Symptom Safety:** `RULE-SYM-URGENT-001` (fever + swelling/discharge) and `RULE-SYM-PROMPT-002` (bleeding, rapid changes, or persistent pain) execute **independently** of image quality rejection or model abstention.
- **No Confidence-to-Severity Derivation:** Model probability is never converted into a numerical risk score or severity grade.
- **Healthy Nail Guard:** A `healthy_nail` prediction never suppresses reported warning symptoms or claims all disease is ruled out.
- **Research-Safe Fallback:** If no clinically approved rule is active for a condition, A05 returns `RESEARCH_FALLBACK` recommending general professional consultation.
