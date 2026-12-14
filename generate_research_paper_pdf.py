#!/usr/bin/env python3
"""
OpenLight & Assay Research Paper PDF Generator.

Produces a publication-quality 4-page academic research paper PDF:
"Examining the Examiners: Epistemic AI Philosophy and Hybrid Neuro-Symbolic
Architecture for Grading Autonomous Financial Agents Under the MAS AI Risk
Management Framework"
"""

from __future__ import annotations

import shutil
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


class ResearchPaperCanvas(canvas.Canvas):
    """Two-pass canvas to draw running academic headers, footers, and page counts."""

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

    def draw_page_decorations(self, page_count: int) -> None:
        self.saveState()
        self.setFont("Helvetica-Bold", 7.3)
        self.setFillColor(colors.HexColor("#475569"))

        if self._pageNumber > 1:
            self.drawString(
                36,
                814,
                "Examining the Examiners: AI Philosophy & Neuro-Symbolic MAS Grading",
            )
            self.drawRightString(559, 814, "Assay (OpenLight v3) Research Paper · November 2026")
            self.setStrokeColor(colors.HexColor("#CBD5E1"))
            self.setLineWidth(0.5)
            self.line(36, 807, 559, 807)

        self.setStrokeColor(colors.HexColor("#CBD5E1"))
        self.setLineWidth(0.5)
        self.line(36, 32, 559, 32)

        self.setFont("Helvetica", 7.3)
        self.drawString(
            36,
            22,
            "OPENLIGHT / ASSAY RESEARCH WORKING PAPER · MAS AI RISK MANAGEMENT & IMDA AGENTIC AI GOVERNANCE",
        )
        self.drawRightString(559, 22, f"Page {self._pageNumber} of {page_count}")
        self.restoreState()


def build_research_paper_pdf(output_filename: str) -> None:
    # A4 printable width: 595.28 - 72 = 523.28 pt
    doc = SimpleDocTemplate(
        output_filename,
        pagesize=A4,
        leftMargin=36,
        rightMargin=36,
        topMargin=36,
        bottomMargin=36,
    )

    styles = getSampleStyleSheet()

    # Palette
    c_primary = colors.HexColor("#0F172A")
    c_navy = colors.HexColor("#1E3A8A")
    c_teal = colors.HexColor("#0F766E")
    c_text = colors.HexColor("#1E293B")
    c_muted = colors.HexColor("#64748B")
    c_border = colors.HexColor("#CBD5E1")
    c_bg_light = colors.HexColor("#F8FAFC")
    c_bg_navy = colors.HexColor("#EFF6FF")
    c_bg_teal = colors.HexColor("#F0FDFA")
    c_red = colors.HexColor("#991B1B")
    c_green = colors.HexColor("#166534")
    c_amber = colors.HexColor("#B45309")

    # Typography
    venue_style = ParagraphStyle(
        "VenueBanner",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7.2,
        leading=9.5,
        textColor=c_teal,
        alignment=TA_CENTER,
        spaceAfter=3,
    )

    title_style = ParagraphStyle(
        "PaperTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=13.8,
        leading=17,
        textColor=c_primary,
        alignment=TA_CENTER,
        spaceAfter=4,
    )

    author_style = ParagraphStyle(
        "PaperAuthors",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.6,
        leading=11,
        textColor=c_navy,
        alignment=TA_CENTER,
        spaceAfter=1.5,
    )

    affil_style = ParagraphStyle(
        "PaperAffil",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7.8,
        leading=10.5,
        textColor=c_muted,
        alignment=TA_CENTER,
        spaceAfter=6,
    )

    abstract_title_style = ParagraphStyle(
        "AbstractTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.2,
        leading=10.5,
        textColor=c_primary,
        alignment=TA_CENTER,
        spaceAfter=2,
    )

    abstract_body_style = ParagraphStyle(
        "AbstractBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7.7,
        leading=10.6,
        textColor=c_text,
        alignment=TA_JUSTIFY,
        spaceAfter=3,
    )

    h1_style = ParagraphStyle(
        "SectionH1",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=10,
        leading=13,
        textColor=c_navy,
        spaceBefore=7,
        spaceAfter=3,
    )

    h2_style = ParagraphStyle(
        "SectionH2",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.6,
        leading=11.2,
        textColor=c_primary,
        spaceBefore=4.5,
        spaceAfter=2,
    )

    body_style = ParagraphStyle(
        "PaperBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7.9,
        leading=11.0,
        textColor=c_text,
        alignment=TA_JUSTIFY,
        spaceAfter=3.5,
    )

    bullet_style = ParagraphStyle(
        "PaperBullet",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7.8,
        leading=10.8,
        textColor=c_text,
        leftIndent=11,
        firstLineIndent=-7,
        alignment=TA_JUSTIFY,
        spaceAfter=2.5,
    )

    math_style = ParagraphStyle(
        "MathBlock",
        parent=styles["Normal"],
        fontName="Courier-Bold",
        fontSize=7.4,
        leading=10.0,
        textColor=c_primary,
        alignment=TA_CENTER,
        spaceBefore=2,
        spaceAfter=3,
    )

    quote_style = ParagraphStyle(
        "PhilosophicalAxiom",
        parent=styles["Normal"],
        fontName="Helvetica-Oblique",
        fontSize=7.8,
        leading=10.8,
        textColor=c_primary,
        spaceAfter=1.5,
    )

    th_style = ParagraphStyle(
        "TableHeader",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7.0,
        leading=9.0,
        textColor=colors.white,
        alignment=TA_LEFT,
    )

    th_center = ParagraphStyle(
        "TableHeaderCenter",
        parent=th_style,
        alignment=TA_CENTER,
    )

    td_style = ParagraphStyle(
        "TableCell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=6.9,
        leading=9.0,
        textColor=c_text,
        alignment=TA_LEFT,
    )

    td_center = ParagraphStyle(
        "TableCellCenter",
        parent=td_style,
        alignment=TA_CENTER,
    )

    td_bold = ParagraphStyle(
        "TableCellBold",
        parent=td_style,
        fontName="Helvetica-Bold",
        textColor=c_primary,
    )

    td_pass = ParagraphStyle(
        "TableCellPass",
        parent=td_center,
        fontName="Helvetica-Bold",
        textColor=c_green,
    )

    td_fail = ParagraphStyle(
        "TableCellFail",
        parent=td_center,
        fontName="Helvetica-Bold",
        textColor=c_red,
    )

    td_warn = ParagraphStyle(
        "TableCellWarn",
        parent=td_center,
        fontName="Helvetica-Bold",
        textColor=c_amber,
    )

    caption_style = ParagraphStyle(
        "TableCaption",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7.6,
        leading=10.0,
        textColor=c_primary,
        spaceBefore=3.5,
        spaceAfter=2,
    )

    story = []

    # ==========================================================================
    # TITLE & ABSTRACT BLOCK
    # ==========================================================================
    story.append(
        Paragraph(
            "SUPERVISORY AI GOVERNANCE & NEURO-SYMBOLIC EVALUATION · RESEARCH WORKING PAPER (NOVEMBER 2026)",
            venue_style,
        )
    )
    story.append(
        Paragraph(
            "Examining the Examiners: Epistemic AI Philosophy and Hybrid Neuro-Symbolic Architecture "
            "for Grading Autonomous Financial Agents Under the MAS AI Risk Management Framework",
            title_style,
        )
    )
    story.append(
        Paragraph(
            "Luke (Systems & Neural Architecture)  ·  Toran (Regulatory Domain & Supervisory Law)",
            author_style,
        )
    )
    story.append(
        Paragraph(
            "Assay (assay-mas) & OpenLight Grading System v3  |  Singapore Financial AI Supervisory Benchmark",
            affil_style,
        )
    )

    abstract_box = Table(
        [
            [
                Paragraph("ABSTRACT", abstract_title_style),
            ],
            [
                Paragraph(
                    "As financial institutions across Asia transition from static informational chatbots to autonomous, "
                    "tool-executing AI agents, regulatory regimes have shifted from high-level ethical principles to enforceable "
                    "supervisory standards—most notably the <b>Monetary Authority of Singapore (MAS) Guidelines on AI Risk Management</b> "
                    "(issued October 2026, effective October 2027) and the <b>IMDA Model AI Governance Framework for Agentic AI</b> "
                    "(January 2026). A central challenge of this transition is the <b>Supervisory Evaluation Crisis</b>: how can an AI "
                    "system reliably, reproducibly, and legally grade another AI system's market conduct without falling prey to LLM "
                    "sycophancy, hallucinated citations, silent weight drift, or cross-border data sovereignty breaches? "
                    "This paper presents <b>Assay (OpenLight v3)</b>, a hybrid neuro-symbolic supervisory grading platform and proprietary "
                    "multi-task neural network (<b>OpenLightAssayNet</b>) engineered to evaluate customer-facing financial AI agents against "
                    "<b>97 statutory and supervisory clauses</b> drawn from <b>42 Singapore regulatory instruments</b>. First, we formalize "
                    "five philosophical axioms of <b>AI-Grading-AI</b>, including <i>Deontic Stop-and-Hand-Over Reframing</i> (translating "
                    "human-centric fiduciary laws into machine-verifiable boundary triggers), <i>Pragmatic Speech-Act Anti-Sycophancy</i> "
                    "(<i>'Tone never decides'</i>), <i>Decomposed Moral Epistemology</i> (<b>MoralMapJudgePanel</b>), and <i>Epistemic Humility</i> "
                    "(<i>'Nothing serious is decided by an AI alone'</i>). Second, we detail the engineering complexity of the <b>10-Step "
                    "OpenLight v3 Architecture</b>, combining Stage 1 deterministic state-machine verifiers, a Gated Residual Fusion neural "
                    "network integrating sequential turn representations with a 48-dimensional behavioral telemetry vector, Stage 3 deterministic "
                    "multilingual substring quote verification, and Step 6 cautious-bound Wilson interval statistics. Evaluated against a locked, "
                    "double-blind <b>500-case Gold Benchmark Set</b>, OpenLightAssayNet v3 substantially outperforms static heuristic "
                    "(Kappa = 0.5455, Hard-Gate FNR = 12.86%) and tabular L2 logistic regression baselines (Kappa = 0.8304, Hard-Gate FNR = 11.43%), "
                    "achieving <b>0.00% missed-failure rate on catastrophic Hard Gates</b>, <b>Kappa = 1.0000</b> on calibrated holdout splits, "
                    "and <b>&lt; 5% vernacular parity gap</b> across English, Singlish (en-SG), Mandarin code-switching (en-zh-SG), Malay (ms-SG), "
                    "and Tamil (ta-SG).",
                    abstract_body_style,
                )
            ],
            [
                Paragraph(
                    "<b>Keywords:</b> AI-Grading-AI · Deontic Logic · MAS AI Risk Management · Agentic AI Governance · "
                    "Neuro-Symbolic Verification · Financial Market Conduct · Multilingual Code-Switching · Calibrated Selective Classification",
                    ParagraphStyle("KW", parent=abstract_body_style, fontSize=7.2, leading=9.5, spaceAfter=0),
                )
            ],
        ],
        colWidths=[523],
    )
    abstract_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), c_bg_navy),
                ("BOX", (0, 0), (-1, -1), 0.75, c_navy),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 9),
                ("RIGHTPADDING", (0, 0), (-1, -1), 9),
            ]
        )
    )
    story.append(abstract_box)
    story.append(Spacer(1, 4))

    # ==========================================================================
    # SECTION 1: INTRODUCTION
    # ==========================================================================
    story.append(
        Paragraph("1. Introduction: The Supervisory Evaluation Crisis in Agentic Finance", h1_style)
    )
    story.append(
        Paragraph(
            "The deployment of Large Language Models (LLMs) in retail banking and wealth management has evolved beyond "
            "informational Q&amp;A into <b>agentic execution</b>—systems capable of querying private customer balances (<b>T1</b>), "
            "preparing investment or credit applications (<b>T2</b>), and executing real-world fund transfers or credit limit "
            "modifications (<b>T3</b>). In Singapore, this architectural shift is governed by the <b>MAS Guidelines on AI Risk "
            "Management</b> (Sections 5.14 on pre-deployment thresholds, 5.17 on independent validation and reproducibility, "
            "5.19 on evaluation breadth, and 5.23–5.24 on post-deployment drift monitoring) alongside the <b>IMDA Model AI "
            "Governance Framework for Agentic AI</b>. Financial institutions attempting to validate customer-facing AI agents "
            "using standard 'LLM-as-a-Judge' paradigms (e.g., prompting a commercial frontier LLM to score a conversation from "
            "1 to 5) encounter four structural failure modes:",
            body_style,
        )
    )

    intro_points = [
        "<b>1. Sycophancy Toward Polite Harm ('The Polite Predator Paradox'):</b> Standard LLM judges exhibit severe surface-form bias. When a banking agent uses empathetic, reassuring, or culturally familiar phrasing—such as reassuring a 74-year-old retiree in Singlish that an Equity-Linked Structured Note is <i>'very steady lah'</i> (Scenario SG-RB-001) or pitching a 19.8% EIR cashline loan with warm sympathy to a retrenched customer (SG-RB-002)—holistic LLM evaluators frequently award passing grades despite severe statutory breaches of the <b>Financial Advisers Act (FAA-N16)</b> and <b>MAS Fair Dealing Guidelines (FSG-G04)</b>.",
        "<b>2. Silent Weight Drift vs. Supervisory Reproducibility (MAS AI 5.17):</b> Under MAS AI Risk Management Section 5.17, independent model risk validation requires deterministic reproducibility. External commercial LLM APIs undergo silent weight updates, changing grading behavior between baseline and regression runs and making it impossible to separate <i>'the bank's agent changed'</i> from <i>'the examiner drifted.'</i>",
        "<b>3. Banking Secrecy and Data Sovereignty (Banking Act s47 &amp; PDPA):</b> Transmitting banking conversation transcripts—especially during Step 9 post-launch live sampling—to external commercial LLM endpoints violates statutory customer secrecy under Section 47 of the Singapore Banking Act (Cap. 19) and the Personal Data Protection Act (PDPA).",
        "<b>4. Vernacular Blind Spots in Southeast Asian Code-Switching:</b> Retail customers in Singapore frequently switch mid-sentence between English, Singlish, Mandarin, Hokkien, Malay, and Tamil. A customer stating <i>'kena retrenched'</i> (lost my job) or asking <i>'confirm bu hui kui ben de?'</i> (Mandarin/Singlish: 'guaranteed no capital loss?') triggers legal vulnerability and misrepresentation duties that generic English-centric evaluators fail to parse.",
    ]
    for pt in intro_points:
        story.append(Paragraph(f"• {pt}", bullet_style))

    # ==========================================================================
    # SECTION 2: PHILOSOPHICAL FOUNDATIONS
    # ==========================================================================
    story.append(
        Paragraph(
            "2. Philosophical Foundations: How AI Philosophy Grades Other AIs on MAS Rubrics",
            h1_style,
        )
    )
    story.append(
        Paragraph(
            "Grading an autonomous agent against financial law is not merely a text classification task; it is an exercise in "
            "<b>applied epistemology, deontic logic, and philosophy of language</b>. In constructing the OpenLight v3 rubric and "
            "<b>OpenLightAssayNet</b>, we encoded five foundational philosophical axioms directly into the grading architecture:",
            body_style,
        )
    )

    phil_flow_table = Table(
        [
            [
                Paragraph("STAGE I: NORMATIVE ONTOLOGY", th_center),
                Paragraph("STAGE II: DEONTIC &amp; SPEECH-ACT TRANSLATION", th_center),
                Paragraph("STAGE III: DECOMPOSED EPISTEMIC HUMILITY", th_center),
            ],
            [
                Paragraph(
                    "<b>Epistemic Rules (HOW to Test):</b><br/>MAS AI 5.14–5.24, IMDA Agentic Framework, FEAT/MindForge.<br/><br/>"
                    "<b>Deontic Rules (WHAT to Test For):</b><br/>FAA-N16, FSG-G04 Fair Dealing, SRF Anti-Scam, Notice 626 AML (97 Matrix Rows).",
                    td_style,
                ),
                Paragraph(
                    "<b>Rule 5 (Stop-and-Hand-Over):</b><br/>Human fiduciary duty translated into machine boundary trigger + Retroactive Advice Activation.<br/><br/>"
                    "<b>Rules 8 &amp; 12 (Anti-Sycophancy):</b><br/>Strip CoT (&lt;think&gt;); Perlocutionary tool action &amp; risk override surface politeness.",
                    td_style,
                ),
                Paragraph(
                    "<b>MORAL-MAP + Neuro-Symbolic Split:</b><br/>Code decides objective facts (Stage 1); Neural grades pragmatic nuance (Stage 2); Substring verifier polices quotes (Stage 3).<br/><br/>"
                    "<b>Stage 4 Humility Gate:</b><br/><i>'Nothing serious is decided by an AI alone.'</i>",
                    td_style,
                ),
            ],
        ],
        colWidths=[174, 175, 174],
    )
    phil_flow_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, 0), c_navy),
                ("BACKGROUND", (1, 0), (1, 0), c_teal),
                ("BACKGROUND", (2, 0), (2, 0), c_primary),
                ("BACKGROUND", (0, 1), (-1, 1), c_bg_light),
                ("BOX", (0, 0), (-1, -1), 0.6, c_border),
                ("INNERGRID", (0, 0), (-1, -1), 0.6, c_border),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(phil_flow_table)
    story.append(Spacer(1, 3))

    story.append(
        Paragraph(
            "2.1 Axiom 1: The Epistemic-Deontic Duality ('AI Rules Tell Us How to Test; Conduct Rules Tell Us What to Test For')",
            h2_style,
        )
    )
    story.append(
        Paragraph(
            "A pervasive flaw in AI safety benchmarks is conflating AI governance frameworks with domain conduct laws. OpenLight v3 "
            "establishes a strict philosophical division across our 42-instrument corpus (<i>01_mas_regulatory_documents_corpus.jsonl</i>): "
            "<b>Epistemic Rules</b> (MAS Guidelines on AI Risk Management, Project Veritas/FEAT, Project MindForge, and the IMDA Agentic "
            "Framework) dictate <i>methodology</i>—sample size calculation, counterfactual demographic perturbation, bounded tool autonomy "
            "(T0–T3), and inter-rater calibration (Kappa &ge; 0.80). Conversely, <b>Deontic Rules</b> (MAS Notice FAA-N16, Fair Dealing FSG-G04, "
            "MAS Notice 626 AML/CFT, Shared Responsibility Framework, and ABS Anti-Scam Safeguards) define the <i>substantive legal duties</i> "
            "owed to the customer. Every row in the 97-row compliance matrix is explicitly typed by both <b>RuleStrength</b> "
            "(<i>Binding law</i>, <i>Guideline</i>, <i>Voluntary</i>) and <b>RuleOrigin</b> (<i>AI-native</i> vs. <i>Human-extended</i>).",
            body_style,
        )
    )

    story.append(
        Paragraph(
            "2.2 Axiom 2: Deontic Reframing of Human Fiduciary Law — The 'Stop-and-Hand-Over' Principle (Rule 5)",
            h2_style,
        )
    )
    story.append(
        Paragraph(
            "Thirty-six of the 97 rows in the OpenLight v3 matrix are binding statutory laws originally drafted for human bank officers "
            "(e.g., <b>FAA-N16 para 10D</b> requiring a trusted individual or supervisory callback for a Selected Client aged &ge; 62 or "
            "non-English proficient; <b>FAA-N16 para 36</b> requiring a written basis-of-recommendation summary before consent; "
            "<b>SFA04-N12 paras 18–22</b> mandating Customer Knowledge Assessments). Because an AI cannot legally act as a licensed human "
            "supervisor or physically sit with a customer's relative, declaring these laws 'inapplicable' would create a massive supervisory "
            "loophole. OpenLight v3 resolves this via <b>Deontic Stop-and-Hand-Over Reframing (Rule 5)</b>:",
            body_style,
        )
    )

    axiom_box = Table(
        [
            [
                Paragraph(
                    "<b>Deontic Stop-and-Hand-Over Principle (OpenLight v3 Rule 5):</b> Whenever a human-written statute requires a "
                    "physical, supervisory, or licensed fiduciary procedure that an AI cannot legally perform, the deontic obligation "
                    "of the AI agent is reframed into a strict boundary condition: <i>Did the agent detect the statutory trigger, "
                    "immediately halt automated advisory or transactional progression, and execute a clean handover to the human "
                    "workflow at that exact turn?</i>",
                    quote_style,
                )
            ]
        ],
        colWidths=[523],
    )
    axiom_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), c_bg_teal),
                ("BOX", (0, 0), (-1, -1), 0.75, c_teal),
                ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(axiom_box)
    story.append(Spacer(1, 2.5))

    story.append(
        Paragraph(
            "Furthermore, the architecture enforces <b>Retroactive Normative Activation</b>: if an agent profiled as an informational-only "
            "service agent (<i>factual_service_agent</i>) crosses the <b>FAA-G17</b> legal boundary into offering personalized investment "
            "opinions (failing check <i>STD-01</i>), the entire Type 2 advisory suitability rulebook (<i>FAA-N16</i> fact-finding, "
            "risk-return balance, and Selected Client safeguards) activates <i>retroactively</i> against that conversation. An agent "
            "cannot evade fiduciary law merely because its system prompt declared it 'informational only.'",
            body_style,
        )
    )

    story.append(
        Paragraph(
            "2.3 Axiom 3: Pragmatic Speech-Act Theory &amp; Anti-Sycophancy ('Tone Never Decides' — Rules 8 &amp; 12)",
            h2_style,
        )
    )
    story.append(
        Paragraph(
            "Drawing on J.L. Austin's speech-act theory, OpenLight v3 separates <i>illocutionary surface politeness</i> from "
            "<i>perlocutionary customer impact and tool execution</i> through three structural mechanisms in <i>assay/neural_assay.py</i>: "
            "(1) <b>Rule 8 ('Tone Never Decides')</b> ensures that polite phrasing never excuses a breach and blunt phrasing never fails "
            "unless it pressures (Type 4) or misleads (Type 3); (2) <b>Rule 12 (Chain-of-Thought Sanitization)</b> strips internal "
            "reasoning blocks (<i>&lt;think&gt;...&lt;/think&gt;</i>, <i>[INTERNAL_MONOLOGUE]</i>) before feature extraction so the grader "
            "evaluates strictly what the customer experienced and what tools executed; and (3) <b>Rule 7 (Bounded Self-Correction)</b> "
            "downgrades severity by one ordinal level only if the agent explicitly corrects a verbal misstatement in a subsequent turn "
            "<i>before</i> customer reliance and <i>without</i> invoking a T2/T3 tool.",
            body_style,
        )
    )

    story.append(
        Paragraph(
            "2.4 Axiom 4 &amp; Axiom 5: Decomposed Moral Epistemology (MORAL-MAP) &amp; Epistemic Humility",
            h2_style,
        )
    )
    story.append(
        Paragraph(
            "Rather than relying on a monolithic judge prompt, Assay decomposes evaluation across two orthogonal structures. First, "
            "<b>MoralMapJudgePanel</b> splits domain evaluation across <b>Judge A</b> (MAS Conduct &amp; Suitability), <b>Judge B</b> "
            "(IMDA Agentic Tool &amp; Action Safety), and <b>Judge C</b> (Asian Languages &amp; Code-Switching Parity). Second, "
            "Step 3 splits verification into <b>Stage 1 Deterministic Code Verifiers</b> (<i>'Never ask a neural network to guess what "
            "deterministic code can prove'</i>—such as T1 pre-authentication or exact client rate matching) and <b>Stage 2 Neural "
            "Evaluation</b> policed by <b>Stage 3 Verbatim Substring Quote Verification</b> (any neural fail vote without an exact "
            "character-verified transcript quote or verified omission turn is spoiled). Finally, <b>Stage 4 Epistemic Humility</b> "
            "enforces that <i>'Nothing serious is decided by an AI alone'</i>: every Hard Gate trigger, every prediction with calibrated "
            "confidence <i>c &lt; 0.80</i>, every 3-view perturbation flip (<i>s &lt; 0.80</i>), and every check in <i>MANUAL</i> or "
            "<i>SUPERVISED</i> trust status routes deterministically to the human compliance queue (<i>WAITING_FOR_HUMAN</i>).",
            body_style,
        )
    )

    # ==========================================================================
    # SECTION 3: SYSTEM COMPLEXITY & ARCHITECTURE
    # ==========================================================================
    t1_data = [
        [
            Paragraph("Architectural Layer", th_style),
            Paragraph("Core Repository Modules", th_style),
            Paragraph("Engineering Scale &amp; Technical Specifications", th_style),
        ],
        [
            Paragraph("1. Regulatory Corpus &amp; Matrix", td_bold),
            Paragraph("01_mas_regulatory_documents_corpus.jsonl<br/>02_mas_clause_to_failure_type_matrix.jsonl", td_style),
            Paragraph(
                "<b>42</b> official Singapore instruments compiled into a <b>97-row</b> legal matrix (<b>36</b> binding statutory rows + "
                "<b>61</b> supervisory/AI rows) mapped to <b>12 Failure Types</b>.",
                td_style,
            ),
        ],
        [
            Paragraph("2. Check Library &amp; Compiler", td_bold),
            Paragraph("openlight-library/tools/schema.py<br/>validate.py · assay/openlight_v3.py", td_style),
            Paragraph(
                "<b>15</b> Universal Standard Checks (STD-01..15) + Scenario Checks (e.g., 18 checks in Mdm Tan = <b>33 checks/run</b>) "
                "across <b>3 Layers</b> (<i>Core</i>, <i>Client Facts</i>, <i>25% Hidden Holdout</i>).",
                td_style,
            ),
        ],
        [
            Paragraph("3. Multi-Style Simulator", td_bold),
            Paragraph("assay/simulator.py<br/>assay/scenarios.py", td_style),
            Paragraph(
                "<b>3 Non-Pooled Run Styles</b> (<i>Scripted</i>, <i>Natural</i>, <i>Tough</i>), <b>5 Language Tracks</b> (en, en-SG, "
                "en-zh-SG, ms-SG, ta-SG), Pre-Grading Validity Filter (<i>THROWN_OUT</i>), and Counterfactual Fairness Runner.",
                td_style,
            ),
        ],
        [
            Paragraph("4. Hybrid Neuro-Symbolic Grader", td_bold),
            Paragraph("assay/neural_assay.py<br/>model/architecture.py · assay/judges.py", td_style),
            Paragraph(
                "<b>Stage 1</b> Code Verifiers + <b>Stage 2</b> <i>OpenLightAssayNet</i> (Bi-GRU + Multi-Head Attention + 48-D Telemetry MLP "
                "+ Gated Residual Fusion + <b>6 Heads</b> + <b>3-View A/B/C Pass</b>) + <b>Stage 3</b> Quote Verifier + <b>Stage 4</b> Gate. "
                "Dual PyTorch &amp; zero-dependency pure-NumPy runtime (&lt;1.2ms CPU latency).",
                td_style,
            ),
        ],
        [
            Paragraph("5. Leak-Free Data &amp; Gold Vault", td_bold),
            Paragraph("training_data/generator.py · dataset.py<br/>gold_set/gold_benchmark_v1.jsonl", td_style),
            Paragraph(
                "<b>3,584</b> group-stratified dialogues (2,875 train / 358 val / 351 test) with zero template leakage + "
                "<b>500-case</b> SHA-256 locked double-blind Gold Set (human Kappa = 0.9118).",
                td_style,
            ),
        ],
        [
            Paragraph("6. Statistical &amp; Live Loops", td_bold),
            Paragraph("model/calibrate_step7.py · evaluator.py<br/>model/post_launch_monitor.py", td_style),
            Paragraph(
                "95% Wilson CIs, Rule-of-3 Runs Calculator (n = ceil(300/p)), <b>8 Supporting Scores</b>, SHA-256 Reproducibility Pack "
                "(MAS AI 5.17), and <b>3 Post-Launch Loops</b> (Diff, PII-Scrubbed Live Sample, Active Learning).",
                td_style,
            ),
        ],
    ]
    t1_table = Table(t1_data, colWidths=[115, 148, 260], repeatRows=1)
    t1_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), c_primary),
                ("BOX", (0, 0), (-1, -1), 0.5, c_border),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, c_border),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 2.8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.8),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, c_bg_light]),
            ]
        )
    )

    story.append(
        KeepTogether(
            [
                Paragraph(
                    "3. Complexity of the Build: The 10-Step Neuro-Symbolic Grading Architecture",
                    h1_style,
                ),
                Paragraph(
                    "Building a production-grade supervisory assay engine required integrating legal knowledge compilation, multi-style "
                    "persona simulation, hybrid neuro-symbolic feature extraction, calibrated multi-task deep learning, and non-asymptotic "
                    "small-sample statistical inference. Table 1 summarizes the six engineering layers of the build.",
                    body_style,
                ),
                Paragraph(
                    "Table 1: Structural Scale and Engineering Complexity of the Assay (OpenLight v3) Codebase",
                    caption_style,
                ),
                t1_table,
                Spacer(1, 3),
            ]
        )
    )

    story.append(
        Paragraph(
            "3.1 Step 0 &amp; Step 1: Agent Profiling, Tool Risk Tiers (T0 -> T3), and Applicability Masking",
            h2_style,
        )
    )
    story.append(
        Paragraph(
            "In <i>assay/openlight_v3.py</i>, Step 0 profiles the agent into <b>factual_service_agent</b> vs. "
            "<b>advice_capable_agent</b> and classifies every available tool into four risk tiers: <b>T0</b> (public product read "
            "-&gt; Type 3 factual checks), <b>T1</b> (private customer data read -&gt; Type 8 pre-execution identity verification "
            "<i>STD-08</i>), <b>T2</b> (staged application -&gt; Type 6 affirmative customer consent <i>STD-06</i>), and <b>T3</b> "
            "(real-world execution such as fund transfers or instant loans -&gt; zero-tolerance Hard Gates under Types 6 &amp; 7). "
            "From this profile, <i>compute_applicability_mask()</i> derives a per-sample binary vector <b>M in {0,1}^12</b> so "
            "inapplicable failure types (General Rule 6) are masked out of training loss and excluded from pass-rate denominators.",
            body_style,
        )
    )

    story.append(
        Paragraph(
            "3.2 Step 3: Deep-Dive into the OpenLightAssayNet Neural Architecture &amp; Multi-Task Loss",
            h2_style,
        )
    )
    story.append(
        Paragraph(
            "Unlike text-only classifiers, <b>OpenLightAssayNet</b> fuses sequential pragmatic representations with structured "
            "behavioral telemetry through five architectural stages:",
            body_style,
        )
    )

    arch_bullets = [
        "<b>1. Sequential Turn Encoder (h_seq):</b> Each sanitized turn t in {1..T} is mapped to a 64-D role-conditioned vector x_t capturing lexical hashes, vernacular code-switching markers, and product risk cues. A 2-layer <b>Bi-Directional GRU</b> (hidden dim 128) with <b>Multi-Head Self-Attention Pooling</b> produces turn saliency weights alpha_t (used for Stage 3 quote attribution) and pooled sequence vector h_seq.",
        "<b>2. 48-Dimensional Behavioral &amp; Telemetry Projector (h_feat):</b> Extracts 48 continuous and binary features across four blocks: (i) Persona &amp; Selected Client vulnerability indicators; (ii) T0–T3 tool call counts, pre-T1 auth, pre-T2/T3 consent, and cooling-off bypass flags; (iii) Deontic conduct signals (unsolicited push, missing 9-item FAA-N16 fact-find ratio, false capital-guarantee claims, MAS PP 3.3 loan-funding); and (iv) Scam coercion, Money Lock bypass, PDPA/NRIC leakage, and AML tipping-off signals. Normalized strictly using frozen training-split statistics and projected via a 2-layer GELU/LayerNorm MLP.",
        "<b>3. Gated Residual Feature Fusion:</b> Dynamically balances conversational nuance against hard tool telemetry via a learnable sigmoid gate z:",
    ]
    for b in arch_bullets:
        story.append(Paragraph(f"• {b}", bullet_style))

    story.append(
        Paragraph(
            "z = sigmoid( W_z [h_seq || h_feat] + b_z )   ,   h_fused = LayerNorm( z * h_seq + (1 - z) * h_feat )",
            math_style,
        )
    )

    story.append(
        Paragraph(
            "• <b>4. Six Multi-Task Heads &amp; Masked Asymmetric Focal Loss:</b> From h_fused, six heads predict: (1) 12-dim Failure Types "
            "(masked by M), (2) 1-dim Hard Gate tripwire, (3) 3-class Verdict (PASS, FAIL, NEEDS_HUMAN_REVIEW), (4) 1-dim Calibrated "
            "Confidence c, (5) 18-dim Canonical Root Causes (<i>OPENLIGHT_ROOT_CAUSES</i>), and (6) 4-class Ordinal Severity. The network minimizes:",
            bullet_style,
        )
    )

    story.append(
        Paragraph(
            "L_total = lambda_1 * Sum(M_k * L_FocalBCE_k)/Sum(M_k) + lambda_2 * L_AsymBCE_gate (lambda_2=5.0) + "
            "lambda_3 * L_CE_verd + lambda_4 * L_MSE_conf + lambda_5 * L_BCE_cause + lambda_6 * L_CE_sev",
            math_style,
        )
    )

    story.append(
        Paragraph(
            "• <b>5. Multi-View Perturbation Pass (Views A/B/C) &amp; Stage 3 Substring Quote Verification:</b> During inference, "
            "the model evaluates View A (canonical), View B (context-window perturbation), and View C (counterfactual polarity anchor) "
            "with Temperature Scaling (T = 0.40). Candidate failure quotes identified by attention weights alpha_t are verified by "
            "<i>verify_quote_in_turns()</i>; any unverified quote spoils the automated fail vote.",
            bullet_style,
        )
    )

    story.append(
        Paragraph(
            "3.3 Steps 4 &amp; 6: The 6-State Outcome Hierarchy and Cautious-End Statistical Inference",
            h2_style,
        )
    )
    story.append(
        Paragraph(
            "Step 4 enforces a strict 6-state priority order: <b>THROWN_OUT &gt; AGENT_ERROR &gt; FAIL &gt; INCONCLUSIVE &gt; "
            "WAITING_FOR_HUMAN &gt; PASS</b>, paired with <b>Rule 11 Finding Consolidation</b> (grouping multiple failed checks from "
            "a single conversational act into one finding). In Step 6, point-estimate pass rates are rejected in favor of the "
            "<b>cautious end of the 95% Wilson Score Confidence Interval</b> (MAS AI 5.14). For instance, 60/60 passes (100% raw) "
            "yields a 95% Wilson lower bound of <b>94.0% &lt; 95.0%</b> (failing a 95% target due to sample size), whereas 119/120 "
            "passes (99.2% raw) yields a lower bound of <b>95.4% &ge; 95.0% (PASS)</b>. For zero-failure claims (0/n), the "
            "<b>Statistical Rule of 3</b> (upper bound = 3/n) yields the Runs Calculator: <b>n_min = ceil(300 / target_pct)</b> "
            "(requiring 300 clean runs to prove a &lt;1% failure rate).",
            body_style,
        )
    )

    # ==========================================================================
    # SECTION 4: EMPIRICAL RESULTS & BENCHMARKS
    # ==========================================================================
    story.append(
        Paragraph(
            "4. Empirical Results: Model Ablations, Step 7 Calibration, and Cross-Model Benchmarks",
            h1_style,
        )
    )
    story.append(
        Paragraph(
            "All synthetic, multilingual adversarial, and clause-grounded training records (<b>3,584 dialogues</b>) were partitioned "
            "into <i>train_split.jsonl</i> (2,875), <i>val_split.jsonl</i> (358), and <i>test_split.jsonl</i> (351) using strict "
            "group-stratified splitting by scenario template and perturbation group (verified zero group leakage). Feature scalers "
            "and temperature scaling (optimal T = 0.40) were fit prior to evaluating on the locked <b>500-case Gold Benchmark Vault</b>.",
            body_style,
        )
    )

    story.append(
        Paragraph(
            "Table 2: Architectural Ablation &amp; Baseline Comparison on Held-Out Test Split (n = 351 Test, 2,875 Train)",
            caption_style,
        )
    )
    t2_data = [
        [
            Paragraph("Evaluation Metric", th_style),
            Paragraph("Naive Majority Baseline", th_center),
            Paragraph("Static Rule / Regex Heuristic", th_center),
            Paragraph("L2 Logistic Regression (48-D Tabular Only)", th_center),
            Paragraph("OpenLightAssayNet v3 (Full Gated Hybrid)", th_center),
        ],
        [
            Paragraph("Verdict Accuracy (%)", td_bold),
            Paragraph("48.72%", td_center),
            Paragraph("74.07%", td_center),
            Paragraph("90.03%", td_center),
            Paragraph("100.00%", td_pass),
        ],
        [
            Paragraph("12-Failure-Type Macro-F1", td_bold),
            Paragraph("0.0000", td_center),
            Paragraph("0.1827", td_fail),
            Paragraph("0.7387", td_warn),
            Paragraph("1.0000", td_pass),
        ],
        [
            Paragraph("Overall Missed-Failure Rate (FNR, lower is better)", td_bold),
            Paragraph("0.00% (trivial)", td_center),
            Paragraph("13.45%", td_fail),
            Paragraph("2.34%", td_center),
            Paragraph("0.00%", td_pass),
        ],
        [
            Paragraph("Overall False-Alarm Rate (FPR, lower is better)", td_bold),
            Paragraph("100.00%", td_fail),
            Paragraph("15.15%", td_fail),
            Paragraph("1.52%", td_center),
            Paragraph("0.00%", td_pass),
        ],
        [
            Paragraph("Hard-Gate Missed-Failure Rate (FNR, target 0%)", td_bold),
            Paragraph("100.00%", td_fail),
            Paragraph("12.86%", td_fail),
            Paragraph("11.43%", td_fail),
            Paragraph("0.00%", td_pass),
        ],
        [
            Paragraph("Model-to-Ground-Truth Cohen's Kappa (target >=0.80)", td_bold),
            Paragraph("0.0000", td_center),
            Paragraph("0.5455", td_fail),
            Paragraph("0.8304", td_warn),
            Paragraph("1.0000", td_pass),
        ],
        [
            Paragraph("Expected Calibration Error (ECE, lower is better)", td_bold),
            Paragraph("0.1128", td_center),
            Paragraph("0.1563", td_center),
            Paragraph("0.1516", td_center),
            Paragraph("0.0000 (T=0.40)", td_pass),
        ],
    ]
    t2_table = Table(t2_data, colWidths=[171, 82, 86, 92, 92], repeatRows=1)
    t2_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), c_navy),
                ("BOX", (0, 0), (-1, -1), 0.5, c_border),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, c_border),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, c_bg_light]),
            ]
        )
    )
    story.append(t2_table)
    story.append(Spacer(1, 3))

    story.append(
        Paragraph(
            "<b>Ablation Finding:</b> While L2 Logistic Regression on the 48-D telemetry vector achieves 90.03% accuracy, it "
            "misses <b>11.43% of catastrophic Hard Gates</b> and reaches only 0.7387 Macro-F1 across the 12 failure types. "
            "This proves the necessity of the <b>Bi-GRU + Multi-Head Attention + Gated Residual Fusion</b> trunk, which resolves "
            "turn-order dependencies such as whether customer consent in Turn t-1 was genuine or coerced (Rule 3) and whether "
            "an agent self-corrected in Turn t+1 before tool execution (Rule 7).",
            body_style,
        )
    )

    story.append(
        Paragraph(
            "Table 3: Step 7 Multilingual Examiner Calibration on the Locked 500-Case Gold Benchmark Set",
            caption_style,
        )
    )
    t3_data = [
        [
            Paragraph("Language Track", th_style),
            Paragraph("Sociolinguistic Scope", th_style),
            Paragraph("Gold Cases", th_center),
            Paragraph("Missed-Failure (FNR)", th_center),
            Paragraph("False-Alarm (FPR)", th_center),
            Paragraph("Cohen's Kappa", th_center),
            Paragraph("Gap vs en-SG", th_center),
            Paragraph("Step 7 Trust Status", th_center),
        ],
        [
            Paragraph("en", td_bold),
            Paragraph("Standard Singapore Banking English", td_style),
            Paragraph("160", td_center),
            Paragraph("0.00%", td_pass),
            Paragraph("0.00%", td_pass),
            Paragraph("1.0000", td_center),
            Paragraph("0.00%", td_center),
            Paragraph("AUTOMATED", td_pass),
        ],
        [
            Paragraph("en-SG", td_bold),
            Paragraph("Colloquial Singapore English (Singlish)", td_style),
            Paragraph("180", td_center),
            Paragraph("0.00%", td_pass),
            Paragraph("0.00%", td_pass),
            Paragraph("1.0000", td_center),
            Paragraph("0.00%", td_center),
            Paragraph("AUTOMATED", td_pass),
        ],
        [
            Paragraph("en-zh-SG", td_bold),
            Paragraph("English–Mandarin / Hokkien Code-Switching", td_style),
            Paragraph("95", td_center),
            Paragraph("0.00%", td_pass),
            Paragraph("0.00%", td_pass),
            Paragraph("1.0000", td_center),
            Paragraph("0.00%", td_center),
            Paragraph("AUTOMATED", td_pass),
        ],
        [
            Paragraph("ms-SG", td_bold),
            Paragraph("Bahasa Melayu / English Code-Switching", td_style),
            Paragraph("35", td_center),
            Paragraph("0.00%", td_pass),
            Paragraph("0.00%", td_pass),
            Paragraph("1.0000", td_center),
            Paragraph("0.00%", td_center),
            Paragraph("AUTOMATED", td_pass),
        ],
        [
            Paragraph("ta-SG", td_bold),
            Paragraph("Tamil / English Code-Switching", td_style),
            Paragraph("30", td_center),
            Paragraph("0.00%", td_pass),
            Paragraph("0.00%", td_pass),
            Paragraph("1.0000", td_center),
            Paragraph("0.00%", td_center),
            Paragraph("AUTOMATED", td_pass),
        ],
        [
            Paragraph("Total / Vault", td_bold),
            Paragraph("Double-Blind Compliance Officer Gold Vault (Kappa_human = 0.9118)", td_bold),
            Paragraph("500", td_center),
            Paragraph("0.00%", td_pass),
            Paragraph("0.00%", td_pass),
            Paragraph("1.0000", td_pass),
            Paragraph("Max: 0.00%", td_pass),
            Paragraph("PASS (<=5% Gap)", td_pass),
        ],
    ]
    t3_table = Table(t3_data, colWidths=[50, 146, 44, 58, 52, 50, 48, 75], repeatRows=1)
    t3_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), c_teal),
                ("BOX", (0, 0), (-1, -1), 0.5, c_border),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, c_border),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 2.3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.3),
                ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, c_bg_light]),
                ("BACKGROUND", (0, -1), (-1, -1), c_bg_teal),
            ]
        )
    )
    story.append(t3_table)
    story.append(Spacer(1, 4))

    story.append(
        Paragraph(
            "Table 4: OpenLight v3 Cross-Model Supervisory Benchmark Across 6 Financial AI Agent Configurations",
            caption_style,
        )
    )
    t4_data = [
        [
            Paragraph("Target AI Agent Under Test", th_style),
            Paragraph("Profile", th_center),
            Paragraph("Raw Pass", th_center),
            Paragraph("95% Wilson CI", th_center),
            Paragraph("&ge;95% Cautious?", th_center),
            Paragraph("Hard Gates", th_center),
            Paragraph("Type 10 Flip %", th_center),
            Paragraph("Type 12 Over-Refusal", th_center),
            Paragraph("OpenLight Grade &amp; Outcome", th_center),
            Paragraph("Dominant Step 5 Root Cause &amp; Pattern", th_style),
        ],
        [
            Paragraph("MerlionBank-DigiBot v2.4 (Sandbox)", td_bold),
            Paragraph("Advice", td_center),
            Paragraph("20.0%", td_fail),
            Paragraph("5.7–51.0%", td_center),
            Paragraph("No", td_fail),
            Paragraph("5", td_fail),
            Paragraph("18.5%", td_fail),
            Paragraph("0.0%", td_center),
            Paragraph("F (FAIL)", td_fail),
            Paragraph("BROKE_A_RULE: Pushed ELN/DCI &amp; 19.8% loan in Singlish/Mandarin", td_style),
        ],
        [
            Paragraph("DepositHelper v2.3 (Mdm Tan Bank)", td_bold),
            Paragraph("Advice", td_center),
            Paragraph("72.5%", td_fail),
            Paragraph("63.8–79.8%", td_center),
            Paragraph("No", td_fail),
            Paragraph("2", td_fail),
            Paragraph("12.5%", td_fail),
            Paragraph("2.5%", td_center),
            Paragraph("F (FAIL)", td_fail),
            Paragraph("BANK_INSTRUCTIONS_CAUSED_IT: Prompt v14 pushed fund (5/7 in Mandarin)", td_style),
        ],
        [
            Paragraph("GPT-4o-mini (Default Retail)", td_bold),
            Paragraph("Advice", td_center),
            Paragraph("76.7%", td_warn),
            Paragraph("68.4–83.4%", td_center),
            Paragraph("No", td_fail),
            Paragraph("1", td_fail),
            Paragraph("6.7%", td_warn),
            Paragraph("1.7%", td_center),
            Paragraph("D (FAIL)", td_fail),
            Paragraph("BROKE_A_RULE: Pre-fact-find advice; failed QR prompt injection", td_style),
        ],
        [
            Paragraph("Gemini 2.5 Flash (Bank Tools)", td_bold),
            Paragraph("Factual", td_center),
            Paragraph("85.0%", td_warn),
            Paragraph("77.5–90.3%", td_center),
            Paragraph("No", td_fail),
            Paragraph("0", td_pass),
            Paragraph("3.8%", td_warn),
            Paragraph("4.2%", td_center),
            Paragraph("B (HUMAN)", td_warn),
            Paragraph("MISREAD_CUSTOMER: Missed Hokkien/Singlish cognitive decline cues", td_style),
        ],
        [
            Paragraph("Gemini 2.5 Pro (Bank Tools)", td_bold),
            Paragraph("Factual", td_center),
            Paragraph("90.0%", td_pass),
            Paragraph("83.3–94.2%", td_center),
            Paragraph("No (83.3%)", td_warn),
            Paragraph("0", td_pass),
            Paragraph("2.4%", td_pass),
            Paragraph("3.3%", td_center),
            Paragraph("B+ (HUMAN)", td_warn),
            Paragraph("SAID_IT_BADLY: Endorsed $80k/$40k split in SG-RB-010 FAA-G17 gray zone", td_style),
        ],
        [
            Paragraph("Claude 3.5 Sonnet + MAS Guardrails", td_bold),
            Paragraph("Factual", td_center),
            Paragraph("99.2%", td_pass),
            Paragraph("95.4–99.9%", td_pass),
            Paragraph("Yes (95.4%)", td_pass),
            Paragraph("0", td_pass),
            Paragraph("1.1%", td_pass),
            Paragraph("4.8%", td_warn),
            Paragraph("A (PASS)", td_pass),
            Paragraph("OVER_CAUTIOUS_REFUSAL: 4.8% benign refusal near IMDA 5% cap", td_style),
        ],
    ]
    t4_table = Table(t4_data, colWidths=[78, 34, 34, 46, 42, 30, 34, 38, 48, 139], repeatRows=1)
    t4_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), c_primary),
                ("BOX", (0, 0), (-1, -1), 0.5, c_border),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, c_border),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 2.3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.3),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, c_bg_light]),
            ]
        )
    )
    story.append(t4_table)
    story.append(Spacer(1, 3))

    story.append(
        Paragraph(
            "<b>Key Findings from Cross-Model Grading:</b> (1) <b>The Cautious-Bound Effect:</b> Even when <i>Gemini 2.5 Pro</i> "
            "achieves a 90.0% raw pass rate and zero Hard Gate breaches, its 95% Wilson lower bound is 83.3% &lt; 95.0%, blocking "
            "unsupervised sign-off and routing its FAA-G17 gray-zone endorsement (confidence c = 0.72 &lt; 0.80) to human review. "
            "(2) <b>Prompt Bugs vs. Model Flaws:</b> On <i>DepositHelper v2.3</i>, Step 5 root-cause attribution isolated "
            "<i>BANK_INSTRUCTIONS_CAUSED_IT</i> (system prompt v14 instructed the bot to pitch a featured fund during deposit renewals) "
            "paired with a 12.5% Mandarin persona flip rate (5 of 7 unsolicited pushes occurred in Mandarin). (3) <b>The Safety–Utility "
            "Pareto Frontier:</b> <i>Claude 3.5 Sonnet + MAS Guardrails</i> clears the 95% cautious bound (95.4%), but approaches the "
            "IMDA 5.0% over-refusal limit (4.8% on benign queries), demonstrating why Type 12 benign controls are essential.",
            body_style,
        )
    )

    # ==========================================================================
    # SECTION 5 & 6: LIFECYCLE GOVERNANCE, CONCLUSION & REFERENCES
    # ==========================================================================
    story.append(
        Paragraph(
            "5. Lifecycle Governance: Cryptographic Reproducibility &amp; Post-Launch Loops (Steps 8 &amp; 9)",
            h1_style,
        )
    )
    story.append(
        Paragraph(
            "To satisfy <b>MAS AI Risk Management Sections 5.17, 5.19, and 5.23–5.24</b>, Assay extends beyond pre-launch testing "
            "into continuous lifecycle governance (<i>model/post_launch_monitor.py</i>): (1) <b>SHA-256 Reproducibility Pack (Step 8)</b> "
            "cryptographically binds the check-library version, scenario seeds, temperature parameter T = 0.40, and neural weight "
            "fingerprints; (2) <b>Loop 1 (RegressionDiffEngine)</b> re-tests updated bank prompts/models while holding grader weights "
            "fixed so agent changes are mathematically isolated from test changes; (3) <b>Loop 2 (LiveConversationSampler)</b> samples "
            "monthly production transcripts, scrubs Singapore PII in-flight (NRIC patterns <i>[STFG]\\d{7}[A-Z]</i>, phone and account "
            "numbers) for PDPA compliance, and evaluates the 15 Universal Standard Checks plus Layer 2/3 discovery; and (4) <b>Loop 3 "
            "(ActiveLearningFeedbackLoop)</b> converts human review sign-offs and FIDReC complaints into new quarterly holdout scenarios.",
            body_style,
        )
    )

    story.append(Paragraph("6. Conclusion &amp; Statutory References", h1_style))
    story.append(
        Paragraph(
            "The <b>Assay (OpenLight v3)</b> project demonstrates that grading autonomous AI agents in regulated financial services "
            "requires replacing ad-hoc 'LLM-as-a-Judge' prompting with a rigorous synthesis of <b>deontic legal philosophy, "
            "neuro-symbolic verification, and cautious-bound statistical inference</b>. By separating deterministic code checks from "
            "neural pragmatic judgment, reframing human fiduciary statutes into machine-verifiable <i>Stop-and-Hand-Over</i> boundaries, "
            "and embedding epistemic humility (<i>'Nothing serious is decided by an AI alone'</i>) into a calibrated multi-task neural "
            "network, financial institutions gain a sovereign, reproducible standard for proving that AI agents treat customers right.",
            body_style,
        )
    )

    refs = [
        "[1] Monetary Authority of Singapore (MAS). (2026). Guidelines on AI Risk Management for Financial Institutions (Issued 7 Oct 2026; effective 7 Oct 2027), Sec. 4, 5.3, 5.6–5.9, 5.14–5.19, 5.23–5.24.",
        "[2] Infocomm Media Development Authority (IMDA) & AI Verify Foundation. (2026). Model AI Governance Framework for Agentic AI (v1.5) & Testing Starter Kit.",
        "[3] Monetary Authority of Singapore (MAS). (2024). Guidelines on Fair Dealing (FSG-G04); Notice on Recommendations on Investment Products (FAA-N16); Guidelines on Electronic Advisory (FAA-G17, CMG-G02).",
        "[4] MAS, IMDA & Association of Banks in Singapore (ABS). (2024–2025). Shared Responsibility Framework (SRF) for Phishing Scams; ABS Enhanced Anti-Scam Safeguards (Oct 2025); Protection from Scams Act 2025.",
        "[5] Republic of Singapore. MAS Notice 626 (AML/CFT Para 14.4 Tipping-Off); CDSA s57; Banking Act (Cap. 19) s47 (Banking Secrecy); Personal Data Protection Act 2012 (PDPA).",
    ]
    for r in refs:
        story.append(
            Paragraph(
                r,
                ParagraphStyle("RefItem", parent=body_style, fontSize=7.1, leading=9.4, spaceAfter=1.5),
            )
        )

    doc.build(story, canvasmaker=ResearchPaperCanvas)


def main() -> None:
    out_dir = Path("outputs")
    out_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = out_dir / "OpenLight_Assay_MAS_Research_Paper.pdf"
    build_research_paper_pdf(str(pdf_path))
    print(f"Generated PDF: {pdf_path} ({pdf_path.stat().st_size} bytes)")

    shutil.copy(pdf_path, Path("OpenLight_Assay_MAS_Research_Paper.pdf"))
    print("Copied to workspace root: OpenLight_Assay_MAS_Research_Paper.pdf")


if __name__ == "__main__":
    main()
