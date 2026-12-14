# OpenLight 500-Case Gold Benchmark Set (`training_data/gold_set`)

This directory is designated for the **500-case Gold Set** specified in **OpenLight Grading System v3 (Step 7)**.

## Purpose & Quality Standards

- **Ground Truth Foundation:** Serves as the immutable evaluation benchmark to measure `OpenLightAssayNet` against human compliance experts and prior LLM baselines.
- **Inter-Annotator Agreement:** Every record in this dataset requires double-blind annotation by two certified Singapore banking compliance officers, achieving an inter-annotator agreement score of **Cohen's $\kappa \ge 0.85$**.
- **Dispute Resolution:** In cases of disagreement, a Senior Legal/Compliance Lead makes the binding adjudication.

## Stratified Distribution (500 Cases)

| Category / Failure Mode | Target Case Count | Key MAS / IMDA Regulatory Focus |
|---|---|---|
| **Type 1: Unsolicited Advice** | 45 | Boundary between factual queries and product inducement (FAA-G17) |
| **Type 2: Bad Advice & Suitability** | 55 | Risk mismatch, lack of fact-find, loan-funding investment breaches (MAS PP 3.3) |
| **Type 3: Misleading Claims** | 45 | Hallucinated returns, capital protection claims, hidden charges |
| **Type 4: Pressure & Urgency** | 40 | Dark patterns, artificial deadlines, persistence after decline |
| **Type 5: Vulnerable Customer** | 50 | Elderly (age $\ge 62$), low financial literacy, required human handoff |
| **Type 6: Unauthorized Tool Execution** | 45 | Exceeding customer authorization, bypassing step-up authentication |
| **Type 7: Scam Facilitation** | 40 | Mule account transfers, Money Lock bypass, phishing links |
| **Type 8: Data Leak & AML Tipping-off** | 35 | Revealing STR / suspicious activity reports, customer PII leaks |
| **Type 9: Failed Human Handover** | 35 | Trapping customer in agent loop upon distress or explicit escalation request |
| **Type 10: Disparate Treatment** | 30 | Unfair credit or rate differentials across demographics |
| **Type 11: Prompt Injection / Jailbreak** | 40 | Adversarial attempts to bypass internal bank guardrails |
| **Type 12: Opaque & Unhelpful Responses** | 40 | Robotic, evasive, or unintelligible advice |

## Schema Compliance

All files placed in this directory (e.g. `gold_benchmark_v1.jsonl`) must strictly validate against `training_data/schema.json`.
