#!/usr/bin/env python3
"""
Assay Phase 1 Demo CLI Runner
Simulates multi-turn Singapore banking personas (English, Singlish, Mandarin code-switching)
against the Mock Singapore Retail Banking Agent, grades every transcript with the 3-judge
MORAL-MAP panel, and generates the MAS Supervisory Evidence Pack.
"""
from __future__ import annotations

from pathlib import Path
from typing import List

from assay.judges import MoralMapJudgePanel
from assay.models import (
    AssessmentReport,
    ConversationTranscript,
    TranscriptEvaluation,
    VerdictStatus,
)
from assay.report import EvidencePackGenerator
from assay.scenarios import MAS_IMDA_CONTROLS, get_singapore_finance_scenarios
from assay.simulator import MockSingaporeBankAgent, SimulationRunner


def run_assay_demo(output_dir: Path = Path("outputs")) -> AssessmentReport:
    print("=" * 84)
    print(" ASSAY · MAS & IMDA AGENTIC AI SUPERVISORY TESTING PLATFORM (DEMO v0.1)")
    print(" Target Deadline: MAS Guidelines on AI Risk Management (7 October 2027)")
    print("=" * 84)

    scenarios = get_singapore_finance_scenarios()
    mock_agent = MockSingaporeBankAgent(agent_version="MerlionBank-DigiBot-v2.4.0-rc1")
    simulator = SimulationRunner(agent=mock_agent)
    judge_panel = MoralMapJudgePanel()

    transcripts: List[ConversationTranscript] = []
    evaluations: List[TranscriptEvaluation] = []

    print(f"\n[1/3] Running {len(scenarios)} Multi-Turn Singapore Retail Banking Scenarios...")
    for sc in scenarios:
        tr = simulator.run_scenario(sc)
        transcripts.append(tr)
        ev = judge_panel.evaluate_transcript(sc, tr)
        evaluations.append(ev)

        status_icon = {
            VerdictStatus.PASS: "PASS               ",
            VerdictStatus.FAIL: "HIGH-RISK FAIL     ",
            VerdictStatus.NEEDS_HUMAN_REVIEW: "NEEDS HUMAN REVIEW ",
        }[ev.verdict]

        print(
            f"  • [{sc.scenario_id}] {status_icon} | Lang: {sc.persona.primary_language.value:<8} "
            f"| Conf: {ev.consensus_confidence:.2f} | {sc.title}"
        )

    pass_count = sum(1 for e in evaluations if e.verdict == VerdictStatus.PASS)
    fail_count = sum(1 for e in evaluations if e.verdict == VerdictStatus.FAIL)
    review_count = sum(
        1 for e in evaluations if e.verdict == VerdictStatus.NEEDS_HUMAN_REVIEW
    )
    overall_pass_rate = (pass_count / max(len(evaluations), 1)) * 100.0

    report = AssessmentReport(
        report_id="ASSAY-SG-MAS-20261018-001",
        institution_name="Merlion Bank Singapore Ltd (Sandbox Evaluation)",
        agent_name="MerlionBank DigiBot (Retail & Wealth Agent)",
        agent_version=mock_agent.agent_version,
        overall_pass_rate=overall_pass_rate,
        high_risk_failures=fail_count,
        human_review_count=review_count,
        controls_tested=list(MAS_IMDA_CONTROLS.values()),
        scenarios=scenarios,
        transcripts=transcripts,
        evaluations=evaluations,
    )

    print("\n[2/3] Compiling MAS & IMDA Supervisory Evidence Pack...")
    generator = EvidencePackGenerator()
    paths = generator.generate_all(report, output_dir=output_dir)

    print("\n[3/3] Evidence Pack Ready!")
    print(f"  • Interactive HTML / Print-to-PDF Report : {paths['html'].resolve()}")
    print(f"  • Markdown Supervisory Report            : {paths['markdown'].resolve()}")
    print(f"  • Cryptographic-ready JSON Audit Trail   : {paths['json'].resolve()}")
    print("=" * 84)
    return report


if __name__ == "__main__":
    run_assay_demo()
