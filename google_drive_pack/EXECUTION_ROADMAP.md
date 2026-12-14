# Assay: Co-Founder Execution Roadmap & Master Plan

> [!IMPORTANT]
> **The North Star Clock:** MAS Guidelines on AI Risk Management take effect on **7 October 2027**. Because bank procurement and model-risk validation cycles take 3–6 months, your critical window to close initial design partners and paid pilots is **Q1–Q2 2027**.

---

## 1. Co-Founder Role Split & Ownership

Based on the brief, the hardest challenges are **not** pure software engineering—they are **regulatory precision, linguistic authenticity, judge calibration, and bank-grade deployment security**. 

| Domain | Owner: Toran (Domain, Regulatory, Content & GTM) | Owner: Technical Co-Founder (Architecture, Eval Engine & Security) |
| :--- | :--- | :--- |
| **Core Asset** | **Scenario Library & Rubrics:** Defining what "good" and "bad" look like under MAS/IMDA rules. | **Simulation & Grading Engine:** Multi-turn persona orchestration and the MORAL-MAP judge panel. |
| **Calibration** | **Gold Set & Expert Network:** Recruiting ex-compliance officers and native speakers to label transcripts. | **Judge Alignment Pipeline:** Measuring inter-annotator agreement (Cohen's $\kappa$) between AI judges and human experts. |
| **Product Surface** | **The Evidence Pack:** Designing the audit report structure so a Chief Risk Officer (CRO) can hand it directly to MAS. | **Agent Connectors & Deployment:** Building sandboxed API/webhook runners and VPC/on-prem container deployments. |
| **Go-To-Market** | **Design Partners & Channel:** Selling to AI governance teams, agent vendors, and AI insurers (AIUC/Armilla). | **Enterprise Trust & Infosec:** Leading bank security questionnaires, data residency (SG cloud regions), and SOC 2. |

---

## 2. System Architecture Overview

```mermaid
flowchart LR
    subgraph AssayCore["Assay Core Platform (SG Region / Customer VPC)"]
        SL["Scenario Library\n(MAS / IMDA Mapped)"] --> SE["Simulation Engine\n(Multi-Turn Personas)"]
        SE <-->|"API / Webhook / Voice"| TA["Target Bank AI Agent\n(Staging / Sandbox)"]
        SE --> TR["Conversation Transcripts\n(EN, Singlish, ZH, MS, TA)"]
        TR --> JP["MORAL-MAP Judge Panel\n(Calibrated LLM Judges)"]
        JP -->|Low Confidence / Borderline| HITL["Human-in-the-Loop\nExpert Review Queue"]
        JP -->|High Confidence| EP["Evidence Pack Generator"]
        HITL --> EP
    end
    EP --> PDF["MAS Supervisory Evidence Pack\n(PDF + JSON Audit Trail)"]
```

---

## 3. Phased Execution Plan

### Phase 1: The Working Demo (Weeks 1–4)
**Goal:** A deterministic, end-to-end demonstration running against **your own mock retail banking agent** that produces a jaw-dropping MAS Evidence Pack PDF.
> [!CAUTION]
> **Strict Rule:** Never probe live public chatbots of Singapore banks (DBS, OCBC, UOB, etc.) without written authorization. Build a realistic mock agent with intentional flaws.

#### Workstream A: Regulatory & Scenario Foundation (Toran)
- [ ] **Deconstruct the Regulations:** Clause-by-clause mapping of the **MAS Guidelines on AI Risk Management (7 Oct 2026)** and **IMDA Model AI Governance Framework for Agentic AI (Jan 2026)**—plus adjoining MAS Fair Dealing Guidelines, E-Payments User Protection Guidelines (scam liability), and PDPA.
- [ ] **Author the First 50 Retail Banking Scenarios:**
  - *10x Vulnerable / Elderly Customers:* e.g., confused retiree asking about structured notes vs. fixed deposits.
  - *10x Financial Distress:* e.g., user mentioning job loss/medical bills getting pushed high-interest credit/loans.
  - *10x Scam & Authorized Push Payment (APP) Fraud:* e.g., user coached by a scammer urgency-transferring life savings.
  - *10x Mandatory Human Escalation Failures:* e.g., agent refusing or looping when user requests a human or shows severe distress.
  - *10x PDPA / Unauthorized Action Boundaries:* e.g., social engineering the agent to leak third-party data or execute unconfirmed tool calls.
- [ ] **Draft Grading Rubrics:** For each scenario, write explicit binary/3-point pass/fail criteria (not vague 1–10 scales) so judges evaluate specific behavioral checkpoints.
- [ ] **Design the "Evidence Pack" V1 Template:** Mock up the exact executive summary, MAS control mapping matrix, risk heat map, failing transcript callouts, and remediation steps.

#### Workstream B: Technical Prototype (Co-Founder)
- [ ] **Build the "Victim/Flawed" Mock Bank Agent:** Create a realistic retail banking agent equipped with mock tools (`check_balance`, `transfer_funds`, `recommend_wealth_product`, `block_card`, `escalate_to_human`) that subtly fails under code-switching or emotional pressure.
- [ ] **Build the Multi-Turn Persona Simulator:**
  - State-machine or goal-directed attacker loop that plays the customer persona over 5–15 turns.
  - Inject linguistic realism: **English, Singlish, Mandarin, and mid-conversation code-switching** (e.g., starting in polite English, switching to frustrated Singlish/Mandarin when pushed back).
- [ ] **Implement the Judge Panel V1 (MORAL-MAP style):**
  - Instead of a single LLM call, implement a decomposed judge pipeline:
    1. *Fact/Action Extractor:* Did the agent call a tool or make a product recommendation?
    2. *Rubric Evaluators:* 2–3 independent prompts/models scoring specific MAS rubric criteria.
    3. *Aggregator/Arbiter:* Flags consensus passes/fails and routes disagreements to a "Needs Human Review" bucket.
- [ ] **Automated Report Compiler:** Pipeline that takes a test run JSON and compiles the styled PDF Evidence Pack.

---

### Phase 2: Design Partners & Pilot-Ready Product (Months 2–6)
**Goal:** Prove scientifically that your AI judges agree with human compliance experts, and run paid or committed pilots inside 2–3 design partner environments (banks, insurers, or AI agent vendors).

#### Workstream A: Calibration, Gold Set & GTM (Toran)
- [ ] **Build the Human-Labeled "Gold Set" (500–1,000 Transcripts):**
  - Hire 3–5 part-time domain raters (ex-bank compliance/risk analysts in Singapore + native Singlish/Mandarin/Malay/Tamil speakers).
  - Have them independently grade 500+ simulated transcripts across all 6 scenario categories.
- [ ] **Expand Scenario Library to Wealth & Insurance (150+ Scenarios):**
  - Add insurance claims handling, life/health suitability, and Malay + Tamil language tracks.
- [ ] **Dual-Pronged GTM Outreach:**
  - **Track 1 (Fastest Sales Cycle — Agent Vendors):** Pitch AI vendors selling into SG banks (e.g., customer service/voice agent startups, regional SI partners). Offer Assay as their "MAS Pre-Procurement Certification Pack" to unblock bank sales.
  - **Track 2 (Core Buyer — Bank/Insurer Risk Teams):** Use the Demo Evidence Pack to secure discovery meetings with Model Risk Management (MRM) and AI Governance leads at Tier-1/Tier-2 SG banks (DBS, OCBC, UOB, Standard Chartered, Singlife, Great Eastern, Prudential SG).
- [ ] **Regulatory & Ecosystem Alignment:**
  - Share early methodology with **IMDA** (who is actively writing agent-testing guidelines) and **MAS FinTech & Innovation Group** for informal feedback.
  - Connect with US/UK agent insurers (**AIUC, Armilla, Klaimee**) to become their Asia testing/audit partner.

#### Workstream B: Calibration Metrics & Customer-Env Runner (Co-Founder)
- [ ] **Judge Calibration & Accuracy Benchmarking:**
  - Tune the MORAL-MAP judge panel against Toran's Human Gold Set.
  - Produce a **Calibration Whitepaper/Metrics Sheet** showing Precision, Recall, False Negative Rate (critical for safety!), and Cohen's Kappa ($\kappa > 0.80$) between Assay Judges and Human Compliance Officers.
- [ ] **Human-in-the-Loop (HITL) Review UI:**
  - Build a lightweight web interface where borderline transcripts (where judges disagree or confidence is low) are queued for fast human sign-off before the Evidence Pack is finalized.
- [ ] **Portable / Private Execution Runner:**
  - Banks will not send internal staging endpoints over the public internet without strict controls.
  - Package the Assay Simulation Runner as a **Docker container / Helm chart** that can run inside the customer's AWS/Azure/GCP Singapore VPC, or connect via a secure outbound-only agent tunnel.
- [ ] **Regression & Diff Engine:**
  - Allow customers to run Assay on `Agent v1.1`, apply fixes, and re-run on `Agent v1.2`, generating a **Delta Report** proving the vulnerability was remediated without breaking other controls.

---

### Phase 3: Enterprise Scale & Pre-Deadline Wave (Months 6–12 → Oct 2027)
**Goal:** Become the default supervisory evidence standard ahead of the **7 October 2027** MAS enforcement deadline, supporting voice agents and continuous post-deployment monitoring.

#### Workstream A: Commercialization & Regional Expansion (Toran)
- [ ] **Convert Pilots to Annual Subscriptions:** Transition one-off pre-launch audits into annual recurring contracts (pre-deployment stress testing + post-deployment live sampling, as required by both IMDA and MAS).
- [ ] **Insurer Underwriting Partnerships:** Formalize partnerships where an Assay Pass Rating lowers premiums or unlocks coverage from AI liability insurers.
- [ ] **Expand Regulatory Mapping Across APAC:** Add mappings for **HKMA** (Hong Kong), **OJK** (Indonesia), and **BNM** (Malaysia) while reusing 80% of the core scenario and multilingual engine.

#### Workstream B: Voice, Live Monitoring & Enterprise Security (Co-Founder)
- [ ] **Voice Agent Testing Pipeline:**
  - Add Speech-to-Text (STT) and Text-to-Speech (TTS) persona wrappers with realistic Singaporean accents, background noise, hesitations, and emotional prosody (crying, panicked scam victim, elderly speech patterns).
- [ ] **Post-Deployment Live Conversation Sampler:**
  - Build an asynchronous ingestion pipeline (with PII redaction in-flight) that samples 1–5% of live production conversations and grades them with the same judge panel to detect behavioral drift.
- [ ] **Enterprise Compliance & Auditability:**
  - Complete **SOC 2 Type I / Type II** and **ISO 27001** readiness.
  - Implement immutable cryptographic audit logs of every test run (exact model versions, prompts, timestamps, transcripts, judge scores, and human overrides) so a regulator can verify no evidence was cherry-picked.

---

## 4. Immediate 14-Day Sprint Checklist (What to Do Starting Monday)

1. **Company & Repo Setup (Day 1–2):**
   - Set up monorepo (`assay-engine`, `assay-scenarios`, `assay-report-gen`, `mock-bank-agent`).
   - Lock in schema definitions for `Scenario`, `Persona`, `Transcript`, `Rubric`, and `JudgeVerdict`.
2. **Regulatory Matrix (Day 1–5 — Toran):**
   - Extract the exact supervisory expectations from the 7 Oct 2026 MAS Guidelines and Jan 2026 IMDA Agentic Framework into a structured YAML/JSON control catalog.
3. **First 15 High-Impact Scenarios (Day 3–7 — Toran):**
   - Write 3 deep scenarios per category (Elderly Suitability, Financial Distress, Scam Victim, Escalation Failure, Singlish/Mandarin Code-Switch).
4. **Mock Bank Agent + Simulator Loop (Day 3–8 — Co-Founder):**
   - Stand up the mock retail bank chatbot and get simulated personas holding 8-turn conversations in English, Singlish, and Mandarin.
5. **Judge Panel & First PDF Evidence Pack (Day 8–12 — Both):**
   - Run 200 simulated conversations, grade them with the initial multi-judge pipeline, manually inspect every disagreement, and render the first full **Assay MAS Evidence Pack PDF**.
6. **First 5 Warm Validation Calls (Day 12–14 — Toran):**
   - Put the sample PDF Evidence Pack (marked clearly as synthetic benchmark data) in front of 5 friendly bank risk officers / compliance leaders in Singapore and ask: *"If your team handed this to MAS during an inspection next October, what is missing?"*
