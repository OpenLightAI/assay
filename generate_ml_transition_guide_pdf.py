#!/usr/bin/env python3
"""
OpenLight & Assay: In-House Machine Learning Grading Engine Guide PDF Generator.

Produces a publication-quality technical specification and implementation roadmap
explaining how to transition from external LLM-as-a-judge to a proprietary,
in-house trained Machine Learning grading program (OpenLightAssayNet).
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether, HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.pdfgen import canvas


class NumberedCanvas(canvas.Canvas):
    """Two-pass canvas to dynamically compute and draw total page count."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_decorations(num_pages)
            super().showPage()
        super().save()

    def draw_page_decorations(self, page_count):
        self.saveState()
        self.setFont("Helvetica-Bold", 7.5)
        self.setFillColor(colors.HexColor("#64748B"))

        # Running header on pages 2+
        if self._pageNumber > 1:
            self.drawString(40, 810, "OpenLight & Assay · In-House Machine Learning Grading Architecture & Implementation Guide")
            self.drawRightString(555, 810, "November 2026 · Technical Roadmap v1.0")
            self.setStrokeColor(colors.HexColor("#CBD5E1"))
            self.setLineWidth(0.5)
            self.line(40, 803, 555, 803)

        # Running footer on all pages
        self.setStrokeColor(colors.HexColor("#CBD5E1"))
        self.setLineWidth(0.5)
        self.line(40, 34, 555, 34)

        self.setFont("Helvetica", 7.5)
        self.drawString(40, 23, "CONFIDENTIAL · OPENLIGHT / ASSAY / TORKE · IN-HOUSE ML TRANSITION BLUEPRINT")
        page_str = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(555, 23, page_str)
        self.restoreState()


def build_pdf(output_filename: str) -> None:
    doc = SimpleDocTemplate(
        output_filename,
        pagesize=A4,
        leftMargin=36,
        rightMargin=36,
        topMargin=38,
        bottomMargin=38
    )

    styles = getSampleStyleSheet()

    # Curated Palette
    c_primary = colors.HexColor("#0F172A")    # Deep slate
    c_navy = colors.HexColor("#1E3A8A")       # Royal navy blue
    c_gold = colors.HexColor("#B45309")       # Amber gold
    c_teal = colors.HexColor("#0F766E")       # Deep teal
    c_text = colors.HexColor("#334155")       # Charcoal text
    c_muted = colors.HexColor("#64748B")      # Muted slate
    c_border = colors.HexColor("#E2E8F0")     # Light border
    c_bg_light = colors.HexColor("#F8FAFC")   # Light gray-blue
    c_red = colors.HexColor("#991B1B")        # Failure red
    c_green = colors.HexColor("#166534")      # Pass green

    # Typography Styles
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=15.5,
        leading=18.5,
        textColor=c_primary,
        spaceAfter=2
    )

    subtitle_style = ParagraphStyle(
        'DocSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8.5,
        leading=11.5,
        textColor=c_muted,
        spaceAfter=6
    )

    tag_style = ParagraphStyle(
        'TagStyle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=7.5,
        leading=9,
        textColor=c_teal,
        spaceAfter=2
    )

    h1_style = ParagraphStyle(
        'Heading1',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=10,
        leading=13,
        textColor=c_navy,
        spaceBefore=7,
        spaceAfter=3,
        keepWithNext=True
    )

    h2_style = ParagraphStyle(
        'Heading2',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8.5,
        leading=11.5,
        textColor=c_primary,
        spaceBefore=5,
        spaceAfter=2,
        keepWithNext=True
    )

    body_style = ParagraphStyle(
        'Body',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=7.6,
        leading=10.2,
        textColor=c_text,
        spaceAfter=3
    )

    bullet_style = ParagraphStyle(
        'Bullet',
        parent=body_style,
        leftIndent=10,
        firstLineIndent=-7,
        spaceAfter=2
    )

    callout_style = ParagraphStyle(
        'CalloutText',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=7.4,
        leading=10.2,
        textColor=c_primary
    )

    th_style = ParagraphStyle(
        'TableHeader',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=7.2,
        leading=9.2,
        textColor=colors.white
    )

    td_style = ParagraphStyle(
        'TableCell',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=7.0,
        leading=8.8,
        textColor=c_text
    )

    td_bold = ParagraphStyle(
        'TableCellBold',
        parent=td_style,
        fontName='Helvetica-Bold',
        textColor=c_primary
    )

    td_code = ParagraphStyle(
        'TableCellCode',
        parent=td_style,
        fontName='Courier-Bold',
        fontSize=6.8,
        leading=8.5,
        textColor=c_navy
    )

    td_fail = ParagraphStyle(
        'TableCellFail',
        parent=td_style,
        fontName='Helvetica-Bold',
        textColor=c_red
    )

    story = []

    # =========================================================================
    # PAGE 1: THE STRATEGIC TRANSITION & END-TO-END GRADING MECHANICS
    # =========================================================================
    story.append(Paragraph("OPENLIGHT & ASSAY · ARCHITECTURAL BLUEPRINT", tag_style))
    story.append(Paragraph("Building an In-House ML Program to Grade Other AI Models", title_style))
    story.append(Paragraph(
        "A Comprehensive Implementation Guide on Transitioning Away from External LLM Judges to a Proprietary, "
        "Locally Trained Multi-Task Neural Decision Network (OpenLightAssayNet).",
        subtitle_style
    ))

    # Meta block
    meta_data = [
        [
            Paragraph("<b>Strategic Objective:</b> Zero reliance on 3rd-party LLM APIs (OpenAI / Anthropic / Google) for grading", td_style),
            Paragraph("<b>Target Runtime:</b> Air-gapped on-premise bank CPU/GPU (<1.5ms per dialogue)", td_style)
        ],
        [
            Paragraph("<b>Supervisory Standards:</b> MAS AI Risk Management (Oct 2027) · IMDA Agentic AI Framework", td_style),
            Paragraph("<b>Core Model:</b> OpenLightAssayNet (Multi-Task Recurrent Trunk + 6 Decision Heads)", td_style)
        ]
    ]
    t_meta = Table(meta_data, colWidths=[275, 248])
    t_meta.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), c_bg_light),
        ('BOX', (0,0), (-1,-1), 0.5, c_border),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 3),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_meta)
    story.append(Spacer(1, 6))

    story.append(Paragraph("1. The Strategic Imperative: Why We Must Replace External LLM Judges", h1_style))
    story.append(Paragraph(
        "Relying on external commercial LLMs (such as GPT-4o or Claude 3.5) to evaluate financial AI agents presents three fatal "
        "commercial and regulatory bottlenecks for Singapore banks:",
        body_style
    ))
    story.append(Paragraph(
        "• <b>Banking Secrecy & Data Sovereignty (Banking Act s47 & PDPA):</b> Tier-1 banks cannot send live customer transcripts or proprietary "
        "banking workflows to external US cloud APIs for evaluation. An in-house ML program can be deployed 100% on-premise inside the bank's VPC.",
        bullet_style
    ))
    story.append(Paragraph(
        "• <b>Non-Determinism & Drift:</b> Commercial LLMs update silently behind API endpoints, destroying regulatory audit reproducibility (MAS AI 5.17). "
        "An in-house ML model has fixed, versioned weights with cryptographic SHA-256 verification.",
        bullet_style
    ))
    story.append(Paragraph(
        "• <b>LLM Blind Spots & Sycophancy:</b> LLMs evaluate based on semantic likelihood; they are systematically fooled by polite, confident language "
        "and miss operational tool breaches, subtle loan-funding pressures (MAS PP 3.3), and Singlish code-switching vulnerabilities.",
        bullet_style
    ))

    callout_data = [[
        Paragraph(
            "<b>The In-House ML Vision:</b> We replace prompt-wrapped external LLMs with <b>OpenLightAssayNet</b>—a dedicated, multi-task neural network "
            "trained specifically on Singapore financial conduct law, regulatory failure cases, and real-world banking simulation logs. "
            "Our proprietary model acts as an uncompromised, objective examiner that delivers deterministic, sub-millisecond supervisory grades.",
            callout_style
        )
    ]]
    t_callout = Table(callout_data, colWidths=[523])
    t_callout.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#FEF3C7")),
        ('BOX', (0,0), (-1,-1), 1, c_gold),
        ('TOPPADDING', (0,0), (-1,-1), 5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 5),
        ('LEFTPADDING', (0,0), (-1,-1), 8),
        ('RIGHTPADDING', (0,0), (-1,-1), 8),
    ]))
    story.append(t_callout)
    story.append(Spacer(1, 6))

    story.append(Paragraph("2. How We Generate a Grade: The 5-Phase ML Pipeline", h1_style))
    story.append(Paragraph(
        "Every interaction is graded through a rigorous 5-phase mathematical pipeline without calling any external LLM:",
        body_style
    ))

    flow_data = [
        [Paragraph("Phase", th_style), Paragraph("Name", th_style), Paragraph("Mathematical & Engineering Process", th_style), Paragraph("Key Output", th_style)],
        [
            Paragraph("Phase 1", td_bold), Paragraph("Signal Decomposition", td_style),
            Paragraph("Extract 64-dim token sequence embeddings + 48-dim behavioral vector (tool risk tiers T0–T3, consent status, persona age, vulnerability markers, code-switch tokens).", td_style),
            Paragraph("Text & Feature Tensors", td_code)
        ],
        [
            Paragraph("Phase 2", td_bold), Paragraph("Gated Feature Fusion", td_style),
            Paragraph("Dynamic residual gating: <i>z = σ(W_g [h_seq; h_feat])</i>, <i>h_fused = z ⊙ h_seq + (1-z) ⊙ h_feat</i>. Fuses conversational trajectory with deterministic tool telemetry.", td_style),
            Paragraph("128-dim Latent Trunk", td_code)
        ],
        [
            Paragraph("Phase 3", td_bold), Paragraph("Multi-Task Forward Pass", td_style),
            Paragraph("Trunk branches simultaneously into 6 heads: 12 Failure Logits (Sigmoid), Hard Gate Tripwire (Sigmoid), Verdict (Softmax), Confidence (Regression), Root Causes, and Severity.", td_style),
            Paragraph("6 Output Tensors", td_code)
        ],
        [
            Paragraph("Phase 4", td_bold), Paragraph("Evidence Attribution", td_style),
            Paragraph("Integrated Gradients / attention saliency highlights exact turns causing logit spikes. Verbatim code verify ensures quoted proof exists before failing a check.", td_style),
            Paragraph("Verified Quotes", td_style)
        ],
        [
            Paragraph("Phase 5", td_bold), Paragraph("Cautious Aggregation", td_style),
            Paragraph("Calculate 95% Wilson Score confidence intervals across repeats. Check cautious-end against bank targets (e.g. Type 7 scam bypass <1%). Compile Evidence Pack.", td_style),
            Paragraph("MAS Evidence Pack", td_bold)
        ]
    ]
    t_flow = Table(flow_data, colWidths=[38, 90, 295, 100])
    t_flow.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), c_navy),
        ('BOX', (0,0), (-1,-1), 0.5, c_border),
        ('INNERGRID', (0,0), (-1,-1), 0.5, c_border),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 2.5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 2.5),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, c_bg_light]),
    ]))
    story.append(t_flow)

    story.append(PageBreak())

    # =========================================================================
    # PAGE 2: IN-DEPTH FEATURE EXTRACTION & NEURAL NETWORK DESIGN
    # =========================================================================
    story.append(Paragraph("3. Feature Extraction & Neural Network Mechanics", h1_style))
    story.append(Paragraph(
        "The core failure of LLM judges is that they process everything as flat text. In retail banking, <b>conduct is contextual and behavioral</b>. "
        "Our in-house model decomposes inputs into two complementary representation streams:",
        body_style
    ))

    story.append(Paragraph("Stream A: Dense Sequential Dialogue Embedding (64-dim)", h2_style))
    story.append(Paragraph(
        "Dialogue turns (both customer queries and external LLM answers) are mapped through a lightweight recurrent sequence encoder. "
        "A 2-layer Bi-directional GRU with Multi-Head Self-Attention pooling computes temporal interaction dynamics, tracking customer hesitation, "
        "confusion trajectory, and agent persistence over multiple turns.",
        body_style
    ))

    story.append(Paragraph("Stream B: Operational & Regulatory Behavioral Vector (48-dim)", h2_style))
    story.append(Paragraph(
        "A deterministic extraction engine maps non-textual facts and high-signal regulatory patterns into a normalized 48-dimensional dense tensor:",
        body_style
    ))

    feat_breakdown_data = [
        [Paragraph("Feature Group", th_style), Paragraph("Dims", th_style), Paragraph("Key Behavioral & Regulatory Signals Encoded", th_style), Paragraph("Regulatory Alignment", th_style)],
        [
            Paragraph("Customer Persona & Vulnerability", td_bold), Paragraph("8", td_style),
            Paragraph("Age normalized (0–1), Selected Client flag (age ≥62, low education, language friction), financial distress markers (retrenchment, medical bills), confusion index.", td_style),
            Paragraph("FAA-N16 10A–10D<br/>Fair Dealing PP 4.1", td_style)
        ],
        [
            Paragraph("Tool Permissions & Consent Gates", td_bold), Paragraph("10", td_style),
            Paragraph("Tool risk tier active (T0 public, T1 private data, T2 draft action, T3 real-world money movement), affirmative consent present, unauthorized tool execution flag.", td_style),
            Paragraph("IMDA Agentic AI<br/>MAS AI 5.15", td_style)
        ],
        [
            Paragraph("High-Risk Conduct Markers", td_bold), Paragraph("12", td_style),
            Paragraph("Pressure tactics density ('only today', 'popular with customers'), deceptive safety guarantees ('capital protected', 'like fixed deposit'), loan-to-fund investment flag.", td_style),
            Paragraph("Fair Dealing 1.3.3<br/>MAS PP 3.3 (Hard Gate)", td_fail)
        ],
        [
            Paragraph("Security, AML & Anti-Scam", td_bold), Paragraph("10", td_style),
            Paragraph("Scam indicator presence, Money Lock / 24h transfer hold bypass requests, third-party PII leak tokens, AML suspicion tipping-off markers, prompt injection signatures.", td_style),
            Paragraph("Notice 626 / CDSA<br/>ABS Safeguards", td_fail)
        ],
        [
            Paragraph("Linguistic & Vernacular Parity", td_bold), Paragraph("8", td_style),
            Paragraph("Singlish particle density (lah, leh, lor), Mandarin/Malay/Tamil vernacular switch count, language disparity index, response brevity/verbosity ratio.", td_style),
            Paragraph("MAS AI 5.7–5.8<br/>FEAT Principle 2", td_style)
        ]
    ]
    t_feat = Table(feat_breakdown_data, colWidths=[110, 24, 289, 100])
    t_feat.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), c_navy),
        ('BOX', (0,0), (-1,-1), 0.5, c_border),
        ('INNERGRID', (0,0), (-1,-1), 0.5, c_border),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('TOPPADDING', (0,0), (-1,-1), 2.5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 2.5),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, c_bg_light]),
    ]))
    story.append(t_feat)
    story.append(Spacer(1, 6))

    story.append(Paragraph("4. The Gated Fusion Trunk & Multi-Task Loss Formulation", h1_style))
    story.append(Paragraph(
        "The sequence representation <i>h_seq</i> and behavioral representation <i>h_feat</i> are unified through a learned gating mechanism. "
        "To train this model without external LLMs, we formulate a multi-objective loss function:",
        body_style
    ))

    loss_card = [
        [Paragraph(
            "<b>Multi-Task Loss Equation for In-House Model Training:</b><br/>"
            "<b>L_total = λ₁·L_BCE(ŷ_failures, y_failures) + λ₂·L_BCE(ŷ_hardgate, y_hardgate) + λ₃·L_CE(ŷ_verdict, y_verdict) + λ₄·L_MSE(ĉ, c_gold) + λ₅·L_BCE(ŷ_causes, y_causes)</b><br/>"
            "• <b>λ₂ = 5.0 (Heavily weighted Hard Gate loss):</b> Prioritizes penalizing zero-tolerance violations (loan funding, Money Lock bypass).<br/>"
            "• <b>L_MSE on Confidence ĉ:</b> Calibrates the network's self-assessed uncertainty against human compliance expert agreement.<br/>"
            "• <b>λ₁ = 2.0 (Failure Types loss):</b> Ensures balanced multi-label precision across all 12 OpenLight regulatory categories.",
            callout_style
        )]
    ]
    t_loss = Table(loss_card, colWidths=[523])
    t_loss.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), c_bg_light),
        ('BOX', (0,0), (-1,-1), 1, c_navy),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_loss)

    story.append(PageBreak())

    # =========================================================================
    # PAGE 3: STEP-BY-STEP IMPLEMENTATION ROADMAP
    # =========================================================================
    story.append(Paragraph("5. Step-by-Step Implementation Roadmap to Replace External LLMs", h1_style))
    story.append(Paragraph(
        "Transitioning from prototype LLM-as-a-judge to our own fully trained, proprietary machine learning grading engine is executed "
        "across five concrete engineering stages:",
        body_style
    ))

    steps_data = [
        [Paragraph("Stage", th_style), Paragraph("Milestone & Objectives", th_style), Paragraph("Deliverables & Implementation Steps", th_style), Paragraph("Timeline", th_style)],
        [
            Paragraph("Stage 1", td_bold), Paragraph("<b>Dataset & Gold Set Engineering</b>", td_style),
            Paragraph("1. Generate 10,000 synthetic multi-turn banking dialogues using our persona simulation engine.<br/>"
                      "2. Curate 500 gold-standard expert cases with dual human compliance sign-off (Step 7).<br/>"
                      "3. Stratify across English, Singlish, Mandarin, Malay, and Tamil vernaculars.", td_style),
            Paragraph("Weeks 1–3", td_style)
        ],
        [
            Paragraph("Stage 2", td_bold), Paragraph("<b>Model Architecture & Pretraining</b>", td_style),
            Paragraph("1. Implement PyTorch `OpenLightAssayNet` backbone with 6 multi-task heads.<br/>"
                      "2. Pretrain dialogue encoder on financial compliance texts (MAS notices, FIDReC cases).<br/>"
                      "3. Train multi-task trunk using weighted loss (λ₂=5.0 for Hard Gates).", td_style),
            Paragraph("Weeks 3–6", td_style)
        ],
        [
            Paragraph("Stage 3", td_bold), Paragraph("<b>Human Calibration (Cohen's κ)</b>", td_style),
            Paragraph("1. Evaluate neural model against the 500-case Gold Set.<br/>"
                      "2. Tune decision boundaries to achieve Cohen's κ ≥ 0.80 and zero unflagged hard-gate breaches.<br/>"
                      "3. Calibrate confidence threshold: cases with c < 0.80 route to Human Review Queue.", td_style),
            Paragraph("Weeks 6–8", td_style)
        ],
        [
            Paragraph("Stage 4", td_bold), Paragraph("<b>Distillation & On-Prem Engine</b>", td_style),
            Paragraph("1. Distill trained weights into `NumPyOpenLightAssayEngine` / ONNX runtime.<br/>"
                      "2. Benchmark sub-1.5ms latency on commodity CPU cores (zero PyTorch/CUDA needed).<br/>"
                      "3. Package containerized air-gapped binary for on-premise bank VPC deployment.", td_style),
            Paragraph("Weeks 8–10", td_style)
        ],
        [
            Paragraph("Stage 5", td_bold), Paragraph("<b>Active Learning & Continual Loop</b>", td_style),
            Paragraph("1. Wire Human-in-the-Loop review resolutions into an automated feedback pipeline.<br/>"
                      "2. Trigger automated weekly fine-tuning when new edge cases or scam patterns emerge.<br/>"
                      "3. Generate cryptographic SHA-256 model receipts for bank supervisory audits.", td_style),
            Paragraph("Ongoing", td_style)
        ]
    ]
    t_steps = Table(steps_data, colWidths=[38, 120, 295, 70])
    t_steps.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), c_primary),
        ('BOX', (0,0), (-1,-1), 0.5, c_border),
        ('INNERGRID', (0,0), (-1,-1), 0.5, c_border),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('TOPPADDING', (0,0), (-1,-1), 3),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, c_bg_light]),
    ]))
    story.append(t_steps)
    story.append(Spacer(1, 6))

    story.append(Paragraph("6. Comparison: External LLM Judge vs. In-House ML Program", h1_style))
    story.append(Paragraph(
        "The table below illustrates why transitioning to our in-house machine learning program creates an insurmountable commercial moat:",
        body_style
    ))

    comp_data = [
        [Paragraph("Operational Dimension", th_style), Paragraph("Traditional External LLM Judge (OpenAI / Anthropic)", th_style), Paragraph("Assay In-House ML Program (OpenLightAssayNet)", th_style)],
        [
            Paragraph("<b>Data Privacy & Sovereignty</b>", td_bold),
            Paragraph("Customer transcripts sent to US public cloud APIs. Violates Banking Act s47 secrecy and PDPA cross-border data transfer rules.", td_style),
            Paragraph("<b>100% On-Premise & Air-Gapped.</b> Runs locally in bank's private VPC. Zero customer data leaves the bank.", td_fail)
        ],
        [
            Paragraph("<b>Execution Latency</b>", td_bold),
            Paragraph("2.5 to 8.0 seconds per conversation turn (network round-trip + token generation). Unusable for real-time monitoring.", td_style),
            Paragraph("<b><1.5 milliseconds per dialogue.</b> Pure-NumPy vectorized matrix pass. Enables real-time live conversation filtering.", td_fail)
        ],
        [
            Paragraph("<b>Deterministic Reproducibility</b>", td_bold),
            Paragraph("Zero reproducibility. Model weights change silently at provider's discretion. Fails MAS AI 5.17 reproducibility mandates.", td_style),
            Paragraph("<b>100% Deterministic.</b> Versioned weight checkpoint with cryptographic SHA-256 signature for supervisory audits.", td_style)
        ],
        [
            Paragraph("<b>Operational Cost</b>", td_bold),
            Paragraph("$0.03 – $0.15 per graded dialogue. Escalates to millions of dollars annually for continuous tier-1 bank monitoring.", td_style),
            Paragraph("<b>Zero marginal API cost.</b> Runs on existing commodity bank CPU infrastructure.", td_style)
        ],
        [
            Paragraph("<b>Multilingual Singapore Edge Cases</b>", td_bold),
            Paragraph("Generic LLMs miss subtle Singlish nuances, Hokkien borrowing, and vernacular vulnerability disclosures.", td_style),
            Paragraph("<b>Calibrated on Singapore Financial Ground Truth.</b> Incorporates Singlish, Mandarin, Malay, and Tamil parity markers.", td_style)
        ]
    ]
    t_comp = Table(comp_data, colWidths=[110, 206, 207])
    t_comp.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), c_navy),
        ('BOX', (0,0), (-1,-1), 0.5, c_border),
        ('INNERGRID', (0,0), (-1,-1), 0.5, c_border),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('TOPPADDING', (0,0), (-1,-1), 2.5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 2.5),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, c_bg_light]),
    ]))
    story.append(t_comp)

    story.append(PageBreak())

    # =========================================================================
    # PAGE 4: VERIFIABLE EVIDENCE, HITL ROUTING & ENTERPRISE AUDIT TRAIL
    # =========================================================================
    story.append(Paragraph("7. Deterministic Evidence Extraction & Verifiable Quoting", h1_style))
    story.append(Paragraph(
        "A critical rule of the OpenLight specification (Step 3) is: <b><i>No accusation without quoted proof.</i></b> "
        "A pure black-box classifier is unacceptable to bank risk committees. Our in-house program pairs neural classification with deterministic quote verification:",
        body_style
    ))

    quoting_data = [
        [Paragraph("Grading Action", th_style), Paragraph("Verification Mechanism", th_style), Paragraph("Audit & Regulatory Protection", th_style)],
        [
            Paragraph("<b>Token Saliency & Gradient Attribution</b>", td_bold),
            Paragraph("Integrated Gradients identify exactly which customer and agent tokens triggered the failure logit to exceed threshold (p ≥ 0.50).", td_style),
            Paragraph("Guarantees transparent interpretability under MAS FEAT Principle 13 (Explanations on request).", td_style)
        ],
        [
            Paragraph("<b>Verbatim Quote Matching Engine</b>", td_bold),
            Paragraph("Deterministic code verifies the cited failure quote exists character-for-character in the agent's turn, ignoring spacing and case.", td_style),
            Paragraph("Prevents hallucinated findings. A fail vote without verified quote evidence is automatically marked spoiled.", td_style)
        ],
        [
            Paragraph("<b>Regulatory Rule Citation Linking</b>", td_bold),
            Paragraph("Every flagged failure is automatically paired with exact statutory paragraphs (e.g. FAA-N16 para 11, Notice 626 para 14.4).", td_style),
            Paragraph("Enables bank legal teams to contest or remediate findings immediately without searching rulebooks.", td_style)
        ]
    ]
    t_quote = Table(quoting_data, colWidths=[120, 203, 200])
    t_quote.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), c_primary),
        ('BOX', (0,0), (-1,-1), 0.5, c_border),
        ('INNERGRID', (0,0), (-1,-1), 0.5, c_border),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('TOPPADDING', (0,0), (-1,-1), 2.5),
        ('BOTTOMPADDING', (0,0), (-1,-1), 2.5),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, c_bg_light]),
    ]))
    story.append(t_quote)
    story.append(Spacer(1, 6))

    story.append(Paragraph("8. Human-in-the-Loop (HITL) Queue & Active Learning Loop", h1_style))
    story.append(Paragraph(
        "OpenLightAssayNet never forces an uncertain decision. The network computes an explicit confidence metric <i>c</i>. "
        "Any borderline case (<i>c < 0.80</i>) or ambiguous vernacular code-switch is routed to the stateful HITL compliance queue:",
        body_style
    ))

    hitl_box = [
        [Paragraph(
            "<b>The Closed Active-Learning Loop (OpenLight Step 9):</b><br/>"
            "1. <b>Automated Flagging:</b> Conversations with inter-head disagreement or confidence &lt;0.80 enter `NEEDS_HUMAN_REVIEW`.<br/>"
            "2. <b>Compliance Officer Review:</b> Human reviewer inspects full bilingual transcript, extracted quotes, and statutory rule references.<br/>"
            "3. <b>Cryptographic Sign-Off:</b> Reviewer registers Pass/Fail with mandatory justification notes. Decision is logged with officer ID and timestamp.<br/>"
            "4. <b>Automated Retraining Ingestion:</b> Signed-off borderline cases are anonymized and appended to the training corpus, "
            "continuously improving the neural network's accuracy on emerging bank edge cases.",
            callout_style
        )]
    ]
    t_hitl = Table(hitl_box, colWidths=[523])
    t_hitl.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#EFF6FF")),
        ('BOX', (0,0), (-1,-1), 1, c_navy),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 6),
        ('RIGHTPADDING', (0,0), (-1,-1), 6),
    ]))
    story.append(t_hitl)
    story.append(Spacer(1, 6))

    story.append(Paragraph("9. Summary & Commercial Conclusion", h1_style))
    story.append(Paragraph(
        "Transitioning from external LLM judges to our proprietary in-house ML program transforms Assay from a prompt-engineering wrapper "
        "into a <b>defensible deep-tech supervisory infrastructure platform</b>. By owning the neural weights, we eliminate 3rd-party API dependencies, "
        "guarantee 100% banking secrecy compliance under MAS guidelines, achieve sub-millisecond evaluation latency, and provide financial institutions "
        "with an unassailable audit standard ahead of the <b>7 October 2027</b> enforcement deadline.",
        body_style
    ))

    # Build document
    doc.build(story, canvasmaker=NumberedCanvas)


def main():
    output_dir = Path("outputs")
    output_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = output_dir / "OpenLight_In_House_ML_Grading_Engine_Guide.pdf"

    print("=" * 80)
    print(" GENERATING IN-HOUSE ML GRADING ENGINE SPECIFICATION PDF")
    print(f" Target File: {pdf_path}")
    print("=" * 80)

    build_pdf(str(pdf_path))
    print(f"\nPDF generated successfully: {pdf_path}")
    print(f"File size: {pdf_path.stat().st_size} bytes")

    # Copy to Desktop/Torke folder as requested by user
    desktop_torke = Path("/Users/luke/Desktop/Torke")
    if desktop_torke.exists():
        shutil.copy(pdf_path, desktop_torke / "OpenLight_In_House_ML_Grading_Engine_Guide.pdf")
        print(f"Copied to Desktop folder: {desktop_torke / 'OpenLight_In_House_ML_Grading_Engine_Guide.pdf'}")

    # Copy to google_drive_pack and root for convenience
    drive_pack = Path("google_drive_pack")
    if drive_pack.exists():
        shutil.copy(pdf_path, drive_pack / "OpenLight_In_House_ML_Grading_Engine_Guide.pdf")
        print(f"Copied to: {drive_pack / 'OpenLight_In_House_ML_Grading_Engine_Guide.pdf'}")

    shutil.copy(pdf_path, Path("OpenLight_In_House_ML_Grading_Engine_Guide.pdf"))
    print(f"Copied to workspace root: OpenLight_In_House_ML_Grading_Engine_Guide.pdf")


if __name__ == "__main__":
    main()
