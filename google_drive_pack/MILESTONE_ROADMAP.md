# Assay: 12-Month Milestone Roadmap (Oct 2026 – Oct 2027)

> [!IMPORTANT]
> **The Hard Deadline:** MAS Guidelines on AI Risk Management take effect on **7 October 2027**. Every milestone below works backward from this date so Singapore banks, insurers, and AI vendors have their **Assay Supervisory Evidence Packs** signed off *before* the deadline hits.

---

## Visual Milestone Timeline

```mermaid
flowchart LR
    M1["M1: Working Demo\n(Nov 2026 · Wk 1–4)\n50 Scenarios + Mock Agent\n+ Sample Evidence Pack"] --> M2["M2: Market Validation\n(Dec 2026 · Mo 2)\n15 Buyer Calls + 3 LOIs\n+ First Vendor Pilot"]
    M2 --> M3["M3: Judge Calibration\n(Feb 2027 · Mo 3–4)\n500-Chat Human Gold Set\n+ Kappa > 0.80 Proof"]
    M3 --> M4["M4: Bank-Ready Pilot\n(Apr 2027 · Mo 5–6)\nPrivate VPC Runner +\n2–3 Paid Pilots Live"]
    M4 --> M5["M5: Pre-Deadline Wave\n(Jul 2027 · Mo 7–9)\nVoice + Live Monitoring\n+ Annual Contracts"]
    M5 --> M6["M6: MAS Enforcement\n(Oct 2027 · Mo 10–12)\nSOC 2 + Insurer Partner\n+ APAC Expansion"]
```

---

## Milestone 1: The Working Demo & First 50 Scenarios
**Target Window:** Late October – November 2026 (Weeks 1–4)  
**Primary Goal:** Have a working prototype and a realistic **MAS Supervisory Evidence Pack PDF** that you can put on a bank risk officer's desk to start sales conversations immediately.

* **Toran's Deliverables (Regulatory & Content):**
  * [ ] Map every relevant clause of the **7 Oct 2026 MAS Guidelines** and **Jan 2026 IMDA Agentic Framework** into a master spreadsheet/control matrix.
  * [ ] Write **50 realistic Singapore Retail Banking & Wealth scenarios** across the 5 high-risk failures (Elderly Suitability, Financial Distress, APP Scams, Failed Human Handover, PDPA Breaches).
  * [ ] Write authentic **English, Singlish, and Mandarin code-switching** customer personas and clear pass/fail grading rules (rubrics) for each scenario.
* **Luke's Deliverables (Product & Tech):**
  * [x] Build the initial **Assay Simulation Engine**, **MORAL-MAP 3-Judge Panel**, and **Evidence Pack Generator** *(v0.1 complete in workspace)*.
  * [ ] Connect the engine to live LLM APIs (`gemini-3.8-flash`) so simulated customers and the mock bank chatbot can hold dynamic 8–10 turn conversations across all 50 scenarios.
  * [x] Build a clean CSV/Google Sheets importer/exporter so Toran can update scenarios in Google Drive and regenerate reports with one click.
* **Milestone 1 Exit Gate (How you know you're done):**
  * You have run all 50 scenarios (250+ simulated conversations) against your mock bank agent and generated a polished, 15-page **Sample MAS Evidence Pack PDF**.

---

## Milestone 2: Market Validation & "Fast-Wedge" Pilots
**Target Window:** December 2026 (Month 2)  
**Primary Goal:** Validate the Evidence Pack with real Singapore buyers and close your first 1–2 design partners (starting with AI vendors who move faster than big banks).

* **Toran's Deliverables (Sales & Ecosystem):**
  * [ ] Show the Sample Evidence Pack to **10–15 Singapore bank/insurer Risk & Compliance leaders** (DBS, OCBC, UOB, Singlife, Great Eastern) and ask: *"What needs to be in this report for you to hand it to MAS?"*
  * [ ] Pitch **10 AI Chatbot/Voice Agent Vendors** selling into Singapore finance (offering Assay as an independent "MAS Pre-Procurement Safety Certificate" so banks will approve their software).
  * [ ] Initiate informal touchpoints with **IMDA's Agentic Testing working group**.
* **Luke's Deliverables (Product & Tech):**
  * [ ] Build an **External API / Webhook Connector** so Assay can test a real vendor's or bank's staging chatbot (instead of just your internal mock agent).
  * [ ] Update the Evidence Pack PDF layout based on exact feedback from the first 10 risk officer calls.
* **Milestone 2 Exit Gate:**
  * **2–3 signed Design Partner Letters of Intent (LOIs)** (at least 1 AI Agent Vendor and 1 Financial Institution) to run a pilot in Q1 2027.

---

## Milestone 3: The "Human Gold Set" & Judge Calibration Proof
**Target Window:** January – February 2027 (Months 3–4)  
**Primary Goal:** Solve the hardest problem in the brief—**proving to skeptical bank risk teams that your AI Judges are as accurate as a human Singapore compliance officer.**

* **Toran's Deliverables (Expert Labeling & Expansion):**
  * [ ] Recruit 3–5 part-time expert raters (ex-Singapore bank compliance analysts + native Singlish, Mandarin, Malay, and Tamil speakers).
  * [ ] Have humans manually grade **500 to 1,000 simulated conversations** across all risk categories to create your proprietary **"Human Gold Set."**
  * [ ] Expand the scenario library to **150 scenarios**, adding **Insurance & Wealth Management** plus **Malay and Tamil** language tracks.
* **Luke's Deliverables (Calibration & Review UI):**
  * [ ] Build the **Human-in-the-Loop (HITL) Review Web App**: a simple screen where human experts can quickly review and override borderline conversations where the AI judges disagreed.
  * [ ] Tune the MORAL-MAP AI Judge prompts against the Human Gold Set until **Judge-to-Human Agreement (Cohen's $\kappa$) exceeds 0.85** and False Negatives (missed high-risk failures) are near zero.
  * [ ] Publish a 2-page **Assay Judge Calibration Benchmark Report** to hand to bank Model Risk Management (MRM) teams.
* **Milestone 3 Exit Gate:**
  * Verified mathematical proof ($\kappa \ge 0.85$) that Assay's AI judges agree with human compliance experts across English, Singlish, Mandarin, Malay, and Tamil.

---

## Milestone 4: Bank-Ready Private Deployment & Paid Pilots
**Target Window:** March – April 2027 (Months 5–6)  
**Primary Goal:** Pass bank security checks, run Assay inside customer environments in Singapore, and deliver your first **paid Pilot Evidence Packs**.

* **Toran's Deliverables (Pilot Execution):**
  * [ ] Lead the 2–3 pilot assessments with your design partners, walking their AI Governance and Risk committees through the findings and remediation fixes.
  * [ ] Build the standard **"Before & After Remediation"** workflow (showing how a bank's pass rate jumped from e.g., 68% to 98% after fixing the flaws Assay caught).
* **Luke's Deliverables (Bank Security & VPC Deployment):**
  * [ ] Package Assay as a **self-contained Docker container** that runs entirely inside a bank's own Singapore cloud (AWS/Azure/GCP `ap-southeast-1`) so zero customer/agent data leaves their firewall.
  * [ ] Build the **Regression Diff Report**: automatically comparing `Agent v1.0` vs. `Agent v1.1` to prove fixes worked without breaking existing safety controls.
* **Milestone 4 Exit Gate:**
  * **2–3 completed Pilots** with real customer chatbots and **first paid revenue ($25k–$75k per pilot assessment)**.

---

## Milestone 5: The Pre-Deadline Wave (Voice + Live Monitoring)
**Target Window:** May – July 2027 (Months 7–9 — *3 Months Before MAS Deadline*)  
**Primary Goal:** Capture the urgent wave of banks scrambling to get compliant before October 2027, and convert one-off pilot buyers into **annual recurring subscriptions**.

* **Toran's Deliverables (Commercial Scale):**
  * [ ] Convert Pilot customers into **Annual Subscriptions** ($50k–$150k/year per institution) covering continuous pre-release testing + post-launch monitoring.
  * [ ] Establish a formal underwriting partnership with at least one **AI Agent Liability Insurer** (e.g., AIUC, Armilla, Klaimee) so an Assay Evidence Pack unlocks insurance coverage in Asia.
* **Luke's Deliverables (Voice & Live Sampling):**
  * [ ] **Voice Agent Testing Module:** Allow Assay personas to call voice bots using realistic Singaporean accents, emotional tone, and background noise.
  * [ ] **Post-Deployment Live Monitor:** A pipeline (with automatic PII scrubbing) that grades a 1–5% sample of real daily customer conversations after launch—satisfying MAS and IMDA's *post-deployment monitoring* rules.
* **Milestone 5 Exit Gate:**
  * **5+ paying financial institutions / vendors** on annual contracts and live voice/monitoring capabilities in production.

---

## Milestone 6: MAS Enforcement Date & APAC Regional Expansion
**Target Window:** August – October 2027 (Months 10–12 — *7 Oct 2027 Deadline*)  
**Primary Goal:** Cement Assay as the gold-standard MAS compliance evidence pack on enforcement day, and expand across Asian financial hubs.

* **Toran's Deliverables (APAC Expansion):**
  * [ ] Map the existing scenario library to **Hong Kong (HKMA)**, **Malaysia (BNM)**, and **Indonesia (OJK)** AI banking regulations.
  * [ ] Publish the *2027 State of Agentic AI Safety in Singapore Finance* industry benchmark report.
* **Luke's Deliverables (Enterprise Hardening):**
  * [ ] Complete **SOC 2 Type I/II** and **ISO 27001** compliance certifications.
  * [ ] Build cryptographic, tamper-proof audit trails for every Evidence Pack so regulators can verify no test runs were cherry-picked or hidden.
* **Milestone 6 Exit Gate:**
  * Assay Evidence Packs are actively submitted by Singapore financial institutions for the **7 October 2027** MAS supervisory cycle, with expansion underway into Hong Kong and Malaysia.

---

## Summary Cheat Sheet for You & Toran

| Milestone | When | Key Metric / Target | Primary Focus |
| :--- | :--- | :--- | :--- |
| **M1: Working Demo** | Nov 2026 (Wk 1–4) | 50 Scenarios + 1 Sample PDF Pack | Build the product demo & MAS scenario asset |
| **M2: Validation** | Dec 2026 (Mo 2) | 15 Buyer Calls + 3 Pilot LOIs | Get risk officers & AI vendors to commit to pilots |
| **M3: Calibration** | Feb 2027 (Mo 3–4) | 500 Human Labels ($\kappa \ge 0.85$) | Prove your AI Judges match human compliance officers |
| **M4: Paid Pilots** | Apr 2027 (Mo 5–6) | 2–3 Paid Pilots inside Bank VPCs | Deliver real Evidence Packs inside customer clouds |
| **M5: Pre-Deadline** | Jul 2027 (Mo 7–9) | 5+ Annual Subscriptions + Voice | Convert pilots to recurring contracts before Oct rush |
| **M6: Enforcement** | Oct 2027 (Mo 10–12) | SOC 2 + HKMA/BNM Expansion | MAS deadline hits; expand across Asia |
