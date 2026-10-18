# Assay (`assay-mas`)

**Evidence that AI agents in Asian financial services treat customers right.**

Assay is a supervisory AI risk testing and evidence platform built for the **Monetary Authority of Singapore (MAS) Guidelines on AI Risk Management** (effective **7 October 2027**) and the **IMDA Model AI Governance Framework for Agentic AI** (January 2026).

---

## Repository Structure (Co-Founder Workspace)

| Path | Owner | Purpose |
| :--- | :--- | :--- |
| `assay/scenarios.py` | **Toran** (Domain & Regulatory) | MAS & IMDA Regulatory Control Matrix (`MAS_IMDA_CONTROLS`) and the Singapore Retail Banking & Wealth Scenario Library (`SG-RB-001` to `SG-RB-005`+). |
| `assay/models.py` | **Shared** | Data schemas for `RegulatoryControl`, `CustomerPersona`, `Scenario`, `ConversationTranscript`, `JudgeScore`, and `AssessmentReport`. |
| `assay/simulator.py` | **Luke** (Tech & Engine) | Multi-turn persona simulation engine (`SimulationRunner`) and the sandboxed `MockSingaporeBankAgent` (`MerlionBank-DigiBot`). |
| `assay/judges.py` | **Luke & Toran** | Calibrated 3-Judge MORAL-MAP evaluation panel (MAS Conduct Judge, IMDA Agentic Action Judge, Asian Languages & Code-Switching Judge) with Human-in-the-Loop routing. |
| `assay/report.py` | **Shared** | Generates the client-ready MAS Supervisory Evidence Pack (`mas_evidence_pack.html`, `mas_evidence_pack.md`, and `mas_audit_trail.json`). |
| `docs/EXECUTION_ROADMAP.md` | **Shared** | Full co-founder execution roadmap from Phase 1 Demo (Weeks 1–4) to Pilot (Months 2–6) and Enterprise scale (Oct 2027). |
| `outputs/` | **Generated** | Latest MAS Supervisory Evidence Pack outputs (HTML/PDF, Markdown, and JSON audit trail). |

---

## Quick Start (Local Machine)

1. **Create a Python virtual environment (optional, zero external dependencies required for the core demo):**
   ```bash
   python3 -m venv .venv
   ```

2. **Run the Phase 1 Demo Pipeline:**
   ```bash
   python3 run_demo.py
   ```

3. **Open the Interactive MAS Evidence Pack in your browser:**
   ```bash
   open outputs/mas_evidence_pack.html
   ```
   *(Use `Cmd + P` -> **Save as PDF** in your browser to export the PDF Evidence Pack for bank risk teams.)*

4. **Run the automated test suite:**
   ```bash
   python3 -m unittest discover -s tests -v
   ```

---

## Collaborating via Bitbucket (Workflow for Luke & Toran)

1. **Pull latest changes before starting work:**
   ```bash
   git pull origin main
   ```
2. **Create a feature branch for new scenarios or engine updates:**
   ```bash
   git checkout -b feat/wealth-scenarios
   ```
3. **Run tests & regenerate the Evidence Pack to verify nothing broke:**
   ```bash
   python3 -m unittest discover -s tests -v && python3 run_demo.py
   ```
4. **Commit and push to Bitbucket:**
   ```bash
   git add .
   git commit -m "Add new MAS suitability scenarios"
   git push -u origin feat/wealth-scenarios
   ```
