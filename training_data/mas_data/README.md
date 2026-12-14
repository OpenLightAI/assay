# Complete MAS & Singapore Regulatory Training Data (`/training_data/mas_data`)

This directory contains the complete scraped and structured regulatory datasets from **MAS**, **IMDA / AI Verify Foundation**, **ABS**, **PDPC**, **MHA / SPF**, **MoneySense / ScamShield**, **LIA**, **FIDReC**, and **SDIC** for training and grounding **OpenLightAssayNet**.

## Files & Record Counts

| File | Records | Contents |
| :--- | :---: | :--- |
| `01_mas_regulatory_documents_corpus.jsonl` | **42** | All 42 official Singapore regulatory instruments (`MAS-AI-RMG-2026`, `MAS-FEAT-2018`, `MAS-VERITAS-FEAT-2023`, `MAS-MINDFORGE-P1-P2`, `MAS-INFO-PAPER-AI-MRM-2024`, `IMDA-AGENTIC-AI-2026`, `IMDA-STARTER-KIT-2024`, `IMDA-PROJECT-MOONSHOT-AIVERIFY`, `MAS-FSG-G04-2024`, `MAS-FAA-N16`, `MAS-FAA-N01`, `MAS-SFA04-N12`, `MAS-FAA-N03`, `MAS-FAA-G17`, `MAS-CMG-G02`, `MAS-PP-3.3`, `LIA-STANDARD-SG`, `MAS-NOTICE-626`, `MAS-INFO-PAPER-WEALTH-AML-2024`, `SG-CDSA-S57`, `SG-PROTECTION-FROM-SCAMS-ACT-2025`, `MAS-MONEYSENSE-SCAMSHIELD`, `SG-BANKING-ACT-S47`, `SG-PDPA-2012`, `MAS-FSM-N06-CYBER`, `MAS-NOTICE-126`, `MAS-NOTICE-828`, `MAS-FSM-N05`, `MAS-BCM-2022`, `MAS-IMDA-SRF-2024`, `MAS-EUPG-2024`, `ABS-ANTI-SCAM-2025`, `MAS-TRM-2021`, `MAS-NOTICE-658-OUTSOURCING`, `MAS-NOTICE-637-758`, `FIDREC-DISPUTE-RULES`, `MAS-BSC-FAA-N20`, `MAS-IAC-2020`, `MAS-COSMIC-2024`, `MAS-SDIC-2024`, `MAS-PSN01-PSN02`, `MAS-ENFORCEMENT-2024-2026`). |
| `02_mas_clause_to_failure_type_matrix.jsonl` | **97** | Exact **97-row OpenLight v3 Regulatory Matrix** (`36` binding-law rows + `61` guideline/AI-standard rows) across Failure Types 1–12. |
| `03_mas_enforcement_and_case_studies.jsonl` | **84** | 84 MAS enforcement & supervisory inspection case dialogues (2 per regulatory instrument) with 48-D feature vectors. |
| `04_mas_grounded_training_dialogues.jsonl` | **970** | 970 clause-grounded multi-turn training dialogues (10 per row of the 97-row matrix, with `feature_vector_48d`). |
| `05_mas_qa_knowledge_tuning.jsonl` | **291** | 291 regulatory Q&A instruction-tuning pairs (3 per row of the 97-row matrix). |
| `06_openlight_v3_standard_checks_and_mas_5_19.json` | **54 items** | The 15 Standard Checks (`STD-01`..`STD-15`), Mdm Tan's 33-check worked example, and the `MAS 5.19` cross-reference table. |
| `07_openlight_v3_complete_taxonomies_and_benchmarks.json` | **65 items** | Complete OpenLight v3 taxonomies (12 Failure Types, 18 Root Causes, 7 Patterns, 6 Planned Model Benchmark Grades, 10 Singapore Scenarios, and 10 Hard Edge Cases). |
| `raw_scraped_pages/` | **9 pages** | Verbatim scraped pages from `mas.gov.sg` (Fair Dealing FSG-G04, Notice FAA-N16, Digital Advisory CMG-G02, Project MindForge, Notice 626 AML/CFT, MAS-IMDA Shared Responsibility Framework, MAS Technology Risk Management Guidelines, MAS Business Continuity Management Guidelines, and MAS Veritas Initiative). |
