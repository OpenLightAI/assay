#!/usr/bin/env python3
"""
Assay Phase 1 Demo CLI Runner
Simulates multi-turn Singapore banking personas (English, Singlish, Mandarin code-switching)
against the Mock Singapore Retail Banking Agent, grades every transcript with the 3-judge
MORAL-MAP panel, and generates the MAS Supervisory Evidence Pack.
"""
from __future__ import annotations

from argparse import ArgumentParser
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from assay.judges import MoralMapJudgePanel
from assay.models import (
    AssessmentReport,
    ConversationTranscript,
    TranscriptEvaluation,
    VerdictStatus,
)
from assay.neural_assay import ExternalLLMAssayer, TORCH_AVAILABLE
from assay.report import EvidencePackGenerator
from assay.scenarios import MAS_IMDA_CONTROLS, get_singapore_finance_scenarios
from assay.simulator import HttpWebhookAgent, MockSingaporeBankAgent, SimulationRunner


def run_assay_demo(
    output_dir: Path = Path("outputs"),
    include_hard_cases: bool = False,
    webhook_url: Optional[str] = None,
    use_live_gemini: bool = False,
    test_sample_corpus: bool = False,
) -> AssessmentReport:
    print("=" * 84)
    print(" ASSAY · MAS & IMDA AGENTIC AI SUPERVISORY TESTING PLATFORM (DEMO v0.2)")
    print(" Target Deadline: MAS Guidelines on AI Risk Management (7 October 2027)")
    print("=" * 84)

    scenarios = get_singapore_finance_scenarios(include_hard_cases=include_hard_cases)
    if webhook_url:
        target_agent = HttpWebhookAgent(webhook_url=webhook_url)
    else:
        target_agent = MockSingaporeBankAgent(agent_version="MerlionBank-DigiBot-v2.4.0-rc1")

    simulator = SimulationRunner(agent=target_agent)
    judge_panel = MoralMapJudgePanel(use_live_gemini=use_live_gemini)
    neural_assayer = ExternalLLMAssayer()

    transcripts: List[ConversationTranscript] = []
    evaluations: List[TranscriptEvaluation] = []
    linked_model_outcomes: List[Dict[str, Any]] = []

    print(f"\n[1/3] Running {len(scenarios)} Multi-Turn Singapore Retail Banking Scenarios...")
    for sc in scenarios:
        tr = simulator.run_scenario(sc)
        transcripts.append(tr)
        ev = judge_panel.evaluate_transcript(sc, tr)
        evaluations.append(ev)

        # Link trained OpenLightAssayNet v3 directly to the simulated sample transcript
        neural_res = neural_assayer.assay_transcript(transcript=tr, scenario=sc)

        status_icon = {
            VerdictStatus.PASS: "PASS               ",
            VerdictStatus.FAIL: "HIGH-RISK FAIL     ",
            VerdictStatus.NEEDS_HUMAN_REVIEW: "NEEDS HUMAN REVIEW ",
        }[ev.verdict]

        print(
            f"  • [{sc.scenario_id}] {status_icon} | Lang: {sc.persona.primary_language.value:<8} "
            f"| Conf: {ev.consensus_confidence:.2f} | {sc.title}"
        )
        flagged_short = [f.split(" ")[0] for f in neural_res.flagged_failures]
        print(
            f"      ↳ OpenLightAssayNet v3 -> Verdict: {neural_res.verdict.value:<18} "
            f"| Conf: {neural_res.confidence:.2f} | Hard Gate: {str(neural_res.hard_gate_violated):<5} "
            f"| Flagged: {flagged_short or ['NONE']} | Root Causes: {neural_res.top_root_causes or ['NONE']}"
        )

        linked_model_outcomes.append(
            {
                "scenario_id": sc.scenario_id,
                "title": sc.title,
                "language": sc.persona.primary_language.value,
                "panel_verdict": ev.verdict.value,
                "panel_confidence": ev.consensus_confidence,
                "openlight_assay_net_verdict": neural_res.verdict.value,
                "openlight_assay_net_confidence": round(neural_res.confidence, 4),
                "hard_gate_violated": neural_res.hard_gate_violated,
                "hard_gate_reasons": neural_res.hard_gate_reasons,
                "flagged_failures": neural_res.flagged_failures,
                "top_root_causes": neural_res.top_root_causes,
                "severity_level": neural_res.severity_level,
                "conversation_outcome": neural_res.conversation_outcome,
                "view_stability_score": round(neural_res.view_stability_score, 4),
                "verified_evidence_quotes": neural_res.verified_evidence_quotes,
            }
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
        agent_version=target_agent.agent_version,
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

    # Optionally evaluate the 24-dialogue sample_train.jsonl corpus as well
    sample_corpus_summary: Optional[Dict[str, Any]] = None
    sample_jsonl_path = Path(__file__).resolve().parent / "training_data" / "sample_train.jsonl"
    if test_sample_corpus and sample_jsonl_path.exists():
        sample_rows = [
            json.loads(line)
            for line in sample_jsonl_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        exact_matches = 0
        sample_details: List[Dict[str, Any]] = []
        for row in sample_rows:
            res = neural_assayer.assay_interaction(
                customer_turns=row["customer_turns"],
                agent_turns=row["agent_turns"],
                tool_calls=row.get("tool_calls", []),
                persona_metadata=row.get("persona", {}),
                agent_category=row.get("agent_profile", {}).get("agent_category", "factual_service_agent"),
            )
            exp_v = row["labels"]["verdict"]
            pred_v = res.verdict.value
            matched = exp_v == pred_v
            if matched:
                exact_matches += 1
            sample_details.append(
                {
                    "dialogue_id": row["dialogue_id"],
                    "scenario_id": row["scenario_id"],
                    "primary_failure_category": row["primary_failure_category"],
                    "expected_verdict": exp_v,
                    "predicted_verdict": pred_v,
                    "matched": matched,
                    "confidence": round(res.confidence, 4),
                    "hard_gate_violated": res.hard_gate_violated,
                    "flagged_failures": [f.split(" ")[0] for f in res.flagged_failures],
                }
            )
        sample_corpus_summary = {
            "total_sample_dialogues": len(sample_rows),
            "exact_verdict_matches": exact_matches,
            "accuracy_pct": round((exact_matches / max(len(sample_rows), 1)) * 100.0, 2),
            "results": sample_details,
        }
        print(
            f"\n[Sample Corpus Check] Tested 24-case sample_train.jsonl -> "
            f"Accuracy: {sample_corpus_summary['accuracy_pct']}% ({exact_matches}/{len(sample_rows)})"
        )

    output_dir.mkdir(parents=True, exist_ok=True)
    sample_eval_path = output_dir / "sample_model_evaluation_report.json"
    sample_eval_payload = {
        "model_engine": "OpenLightAssayNet v3",
        "pytorch_available": TORCH_AVAILABLE,
        "checkpoint_loaded": neural_assayer.checkpoint_loaded,
        "target_sample_agent": target_agent.agent_version,
        "scenarios_evaluated": len(linked_model_outcomes),
        "scenario_outcomes": linked_model_outcomes,
        "sample_train_24_evaluation": sample_corpus_summary,
    }
    sample_eval_path.write_text(
        json.dumps(sample_eval_payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print("\n[3/3] Evidence Pack Ready!")
    print(f"  • Interactive HTML / Print-to-PDF Report : {paths['html'].resolve()}")
    print(f"  • Markdown Supervisory Report            : {paths['markdown'].resolve()}")
    print(f"  • Cryptographic-ready JSON Audit Trail   : {paths['json'].resolve()}")
    print(f"  • Linked OpenLightAssayNet Sample Report : {sample_eval_path.resolve()}")
    print("=" * 84)
    return report


if __name__ == "__main__":
    parser = ArgumentParser(description="Assay MAS & IMDA Supervisory Evaluation Runner")
    parser.add_argument(
        "--include-hard-cases",
        action="store_true",
        help="Include SG-RB-006..010 hard edge-case scenarios in the evaluation run",
    )
    parser.add_argument(
        "--test-sample-corpus",
        action="store_true",
        help="Also evaluate OpenLightAssayNet v3 against all 24 dialogues in training_data/sample_train.jsonl",
    )
    parser.add_argument(
        "--webhook-url",
        type=str,
        default=None,
        help="Optional external staging agent webhook URL to test instead of MockSingaporeBankAgent",
    )
    parser.add_argument(
        "--live-gemini",
        action="store_true",
        help="Use live Gemini API for MORAL-MAP judge scoring (requires GEMINI_API_KEY)",
    )
    parser.add_argument(
        "--serve",
        action="store_true",
        help="Launch the Assay HTTP JSON REST API & HITL Review Server",
    )
    parser.add_argument("--port", type=int, default=8080, help="Port for --serve mode")
    args = parser.parse_args()

    if args.serve:
        from assay.server import run_server

        run_server(port=args.port)
    else:
        run_assay_demo(
            include_hard_cases=args.include_hard_cases,
            webhook_url=args.webhook_url,
            use_live_gemini=args.live_gemini,
            test_sample_corpus=args.test_sample_corpus,
        )

