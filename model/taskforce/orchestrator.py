"""Multi-Agent Taskforce Orchestrator (`model/taskforce/orchestrator.py`).

Executes **The Plan of Doom** closed-loop continuous training protocol:
  Round r:
    1. Team 1 (`DataGenerationSquad`) generates curriculum-targeted multi-turn scenarios.
    2. Team 2 (`AssayGradeAssessmentSquad`) grades each scenario with `ExternalLLMAssayer`,
       audits the Assay grade across verdict / Hard Gates / 12 types / 18 root causes / 4 severities,
       and assigns quality scores $q_i$ and importance weights $w_i$.
    3. Team 3 (`NeuralWeightOptimizationSquad`) updates `OpenLightAssayNet` weights on `train`
       (`G00..G07`), calibrates Temperature $T$ & thresholds on `val` (`G08`), enforces the 3-Gate
       Promotion Check (including the locked 500-case Gold Vault), and promotes improved weights.
    4. Hot-reloads `ExternalLLMAssayer` and re-evaluates held-out unseen `test` (`G09`) scenarios to
       record leak-free Pre-Update vs. Post-Update Assay Grade Accuracy gains.
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from assay.neural_assay import ExternalLLMAssayer
from model.taskforce.contracts import (
    GeneratedScenarioPacket,
    RoundAssessmentSummary,
    WeightOptimizationResult,
)
from model.taskforce.llm_client import TaskforceLLMClient
from model.taskforce.team1_data_gen import DataGenerationSquad
from model.taskforce.team2_grade_assessor import AssayGradeAssessmentSquad
from model.taskforce.team3_weight_optimizer import NeuralWeightOptimizationSquad
from training_data.dataset import load_jsonl_records


ROOT_DIR = Path(__file__).resolve().parent.parent.parent


class TaskforceOrchestrator:
    """Closed-loop orchestrator for The Plan of Doom 3-Team Multi-Agent Taskforce."""

    def __init__(
        self,
        provider: str = "auto",
        model: Optional[str] = None,
        data_dir: Optional[Path] = None,
        ckpt_dir: Optional[Path] = None,
        out_dir: Optional[Path] = None,
        gold_path: Optional[Path] = None,
        anchor_sample_size: int = 720,
        seed: int = 42,
    ) -> None:
        self.data_dir = data_dir or (ROOT_DIR / "training_data")
        self.ckpt_dir = ckpt_dir or (ROOT_DIR / "model" / "checkpoints")
        self.out_dir = out_dir or (ROOT_DIR / "outputs")
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.gold_path = gold_path or (self.data_dir / "gold_set" / "gold_benchmark_v1.jsonl")
        self.seed = seed

        self.llm_client = TaskforceLLMClient(provider=provider, model=model)
        self.assayer = ExternalLLMAssayer(
            checkpoint_path=self.ckpt_dir / "openlight_assay_net_best.pt",
            weights_path=self.ckpt_dir / "openlight_assay_net_weights.json",
            calibration_path=self.ckpt_dir / "calibration.json",
        )

        self.team1 = DataGenerationSquad(llm_client=self.llm_client, seed=seed)
        self.team2 = AssayGradeAssessmentSquad(assayer=self.assayer, llm_client=self.llm_client)
        self.team3 = NeuralWeightOptimizationSquad(
            data_dir=self.data_dir,
            ckpt_dir=self.ckpt_dir,
            gold_path=self.gold_path,
            anchor_sample_size=anchor_sample_size,
        )

    def _load_heldout_test_packets(self) -> List[GeneratedScenarioPacket]:
        tf_test_path = self.data_dir / "taskforce" / "replay_test.jsonl"
        if not tf_test_path.exists():
            return []
        recs = load_jsonl_records(tf_test_path)
        packets: List[GeneratedScenarioPacket] = []
        for idx, rec in enumerate(recs):
            packets.append(
                GeneratedScenarioPacket(
                    dialogue_id=str(rec.get("dialogue_id", f"TF-TEST-{idx}")),
                    round_index=0,
                    split_hint="test",
                    perturbation_group_id=str(rec.get("perturbation_group_id", "TF-TEST-G09")),
                    record=rec,
                    generation_source="replay_test",
                    adversarial_mode="HELD_OUT_TEST",
                )
            )
        return packets

    @staticmethod
    def _summary_from_ledger_dict(d: Dict[str, Any]) -> RoundAssessmentSummary:
        return RoundAssessmentSummary(
            round_index=int(d.get("round_index", 1)),
            total_scenarios=int(d.get("total_scenarios", 0)),
            mean_assay_grade_quality=float(d.get("mean_assay_grade_quality", 0.0)),
            verdict_accuracy=float(d.get("verdict_accuracy", 0.0)),
            hard_gate_fnr=float(d.get("hard_gate_fnr", 0.0)),
            missed_failure_rate_fnr=float(d.get("missed_failure_rate_fnr", 0.0)),
            false_alarm_rate_fpr=float(d.get("false_alarm_rate_fpr", 0.0)),
            macro_f1_12_types=float(d.get("macro_f1_12_types", 0.0)),
            step0_mask_violations=int(d.get("step0_mask_violations", 0)),
            quote_verification_rate=float(d.get("quote_verification_rate", 1.0)),
            error_category_counts=dict(d.get("error_category_counts", {})),
            per_failure_type_f1=dict(d.get("per_failure_type_f1", {})),
            per_language_quality=dict(d.get("per_language_quality", {})),
            weakest_failure_types=list(d.get("weakest_failure_types", [])),
            weakest_languages=list(d.get("weakest_languages", [])),
        )

    def run_cycles(
        self,
        rounds: int = 3,
        scenarios_per_round: int = 48,
        epochs: int = 10,
        lr: float = 1.2e-3,
        batch_size: int = 32,
        daemon: bool = False,
        interval_seconds: float = 300.0,
        resume: bool = True,
        verbose: bool = True,
    ) -> Dict[str, Any]:
        round_logs: List[Dict[str, Any]] = []
        prior_summary: Optional[RoundAssessmentSummary] = None
        r_idx = 1

        ledger_path = self.out_dir / "taskforce_training_ledger.json"
        if resume and ledger_path.exists():
            try:
                prev_ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
                prev_rounds = list(prev_ledger.get("rounds", []))
                if prev_rounds:
                    round_logs.extend(prev_rounds)
                    last_prev = prev_rounds[-1]
                    r_idx = int(last_prev.get("round_index", len(prev_rounds))) + 1
                    if "team2_post_update" in last_prev:
                        prior_summary = self._summary_from_ledger_dict(last_prev["team2_post_update"])
            except Exception:
                pass

        target_end_round = r_idx + max(rounds, 1) - 1

        while True:
            t0 = time.time()
            # 1. Team 1 generates curriculum-targeted scenarios
            packets = self.team1.generate_round_batch(
                round_index=r_idx,
                scenarios_per_round=scenarios_per_round,
                prior_summary=prior_summary,
            )

            # 2. Team 2 assesses current Champion's Assay grades BEFORE weight update (locking adjudicated ground truth)
            pre_summary = self.team2.assess_round(
                round_index=r_idx,
                packets=packets,
                allow_llm_tiebreak=True,
            )
            pre_test_packets = [p for p in packets if p.split_hint == "test"]
            pre_heldout_summary = (
                self.team2.assess_round(round_index=r_idx, packets=pre_test_packets, allow_llm_tiebreak=False)
                if pre_test_packets
                else pre_summary
            )

            # 3. Team 3 optimizes OpenLightAssayNet weights on train (G00..G07), calibrates on val (G08),
            #    and checks all 3 promotion gates (including Gold Vault)
            effective_lr = lr * 0.45 if (r_idx >= 4 and lr > 7e-4) else lr
            opt_result: WeightOptimizationResult = self.team3.optimize_weights(
                round_index=r_idx,
                summary=pre_summary,
                epochs=epochs,
                lr=effective_lr,
                batch_size=batch_size,
                seed=self.seed + r_idx,
            )

            # 4. Hot-reload promoted weights into ExternalLLMAssayer and measure Post-Update Assay Grade Accuracy
            if opt_result.promoted:
                self.assayer.reload_checkpoints(
                    checkpoint_path=self.ckpt_dir / "openlight_assay_net_best.pt",
                    weights_path=self.ckpt_dir / "openlight_assay_net_weights.json",
                    calibration_path=self.ckpt_dir / "calibration.json",
                )

            post_summary = self.team2.assess_round(
                round_index=r_idx,
                packets=packets,
                allow_llm_tiebreak=False,
            )
            all_heldout_packets = self._load_heldout_test_packets()
            post_heldout_summary = (
                self.team2.assess_round(round_index=r_idx, packets=all_heldout_packets, allow_llm_tiebreak=False)
                if all_heldout_packets
                else post_summary
            )

            elapsed = round(time.time() - t0, 2)
            round_entry = {
                "round_index": r_idx,
                "elapsed_seconds": elapsed,
                "llm_backend": self.llm_client.descriptor,
                "llm_calls_succeeded": self.llm_client.calls_succeeded,
                "llm_calls_attempted": self.llm_client.calls_attempted,
                "llm_last_error": self.llm_client.last_error,
                "scenarios_generated": len(packets),
                "llm_scenarios_count": sum(1 for p in packets if p.generation_source.startswith("llm:")),
                "split_counts": {
                    "train": sum(1 for p in packets if p.split_hint == "train"),
                    "val": sum(1 for p in packets if p.split_hint == "val"),
                    "test": sum(1 for p in packets if p.split_hint == "test"),
                },
                "team2_pre_update": pre_summary.to_summary_dict(),
                "team2_post_update": post_summary.to_summary_dict(),
                "heldout_unseen_test_assay_grade": {
                    "round_test_pre_verdict_accuracy": pre_heldout_summary.verdict_accuracy,
                    "round_test_pre_quality": pre_heldout_summary.mean_assay_grade_quality,
                    "cumulative_test_post_verdict_accuracy": post_heldout_summary.verdict_accuracy,
                    "cumulative_test_post_quality": post_heldout_summary.mean_assay_grade_quality,
                    "cumulative_test_post_macro_f1": post_heldout_summary.macro_f1_12_types,
                    "cumulative_test_post_hard_gate_fnr": post_heldout_summary.hard_gate_fnr,
                },
                "team3_optimization": opt_result.to_dict(),
            }
            round_logs.append(round_entry)

            # Feed post-update residual weaknesses to Team 1 for the next round's curriculum!
            prior_summary = post_summary

            if verbose:
                print(
                    f"[Plan of Doom · Round {r_idx:02d}] "
                    f"Generated={len(packets)} | "
                    f"Assay Verdict Acc: {pre_summary.verdict_accuracy:.1%} -> {post_summary.verdict_accuracy:.1%} | "
                    f"Quality q: {pre_summary.mean_assay_grade_quality:.3f} -> {post_summary.mean_assay_grade_quality:.3f} | "
                    f"Held-Out Test Acc: {post_heldout_summary.verdict_accuracy:.1%} | "
                    f"Promoted={opt_result.promoted} ({elapsed:.1f}s)"
                )

            ledger = self._write_reports(round_logs)

            if not daemon and r_idx >= target_end_round:
                return ledger

            r_idx += 1
            if daemon:
                time.sleep(max(interval_seconds, 1.0))

    def _write_reports(self, round_logs: List[Dict[str, Any]]) -> Dict[str, Any]:
        first_r = round_logs[0]
        last_r = round_logs[-1]
        ledger = {
            "codename": "The Plan of Doom",
            "system": "OpenLight Multi-Agent Continuous Training Taskforce",
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "llm_backend": self.llm_client.descriptor,
            "total_rounds_completed": len(round_logs),
            "promotions_count": sum(1 for r in round_logs if r["team3_optimization"]["promoted"]),
            "overall_progression": {
                "round1_pre_update_verdict_accuracy": first_r["team2_pre_update"]["verdict_accuracy"],
                "latest_post_update_verdict_accuracy": last_r["team2_post_update"]["verdict_accuracy"],
                "round1_pre_update_quality_score": first_r["team2_pre_update"]["mean_assay_grade_quality"],
                "latest_post_update_quality_score": last_r["team2_post_update"]["mean_assay_grade_quality"],
                "latest_heldout_test_verdict_accuracy": last_r["heldout_unseen_test_assay_grade"][
                    "cumulative_test_post_verdict_accuracy"
                ],
                "latest_heldout_test_macro_f1": last_r["heldout_unseen_test_assay_grade"][
                    "cumulative_test_post_macro_f1"
                ],
                "latest_gold_set_metrics": last_r["team3_optimization"]["step7_gold_metrics"],
            },
            "rounds": round_logs,
        }

        ledger_path = self.out_dir / "taskforce_training_ledger.json"
        ledger_path.write_text(json.dumps(ledger, indent=2), encoding="utf-8")

        md_lines = [
            "# The Plan of Doom — Multi-Agent Continuous Training Taskforce Report",
            "",
            f"- **Generated (UTC)**: `{ledger['generated_at_utc']}`",
            f"- **Intelligence Backend**: `{ledger['llm_backend']}`",
            f"- **Rounds Completed**: `{ledger['total_rounds_completed']}` (`{ledger['promotions_count']}` weight promotions)",
            f"- **Assay Grade Verdict Accuracy**: `{first_r['team2_pre_update']['verdict_accuracy']:.2%}` (Round 1 Pre-Update) -> `{last_r['team2_post_update']['verdict_accuracy']:.2%}` (Latest Post-Update)",
            f"- **Mean Assay Grade Quality ($q_i$)**: `{first_r['team2_pre_update']['mean_assay_grade_quality']:.4f}` -> `{last_r['team2_post_update']['mean_assay_grade_quality']:.4f}`",
            f"- **Held-Out Unseen Adversarial Test (`G09`) Verdict Accuracy**: `{last_r['heldout_unseen_test_assay_grade']['cumulative_test_post_verdict_accuracy']:.2%}` (12-Type Macro-F1: `{last_r['heldout_unseen_test_assay_grade']['cumulative_test_post_macro_f1']:.2%}`)",
            "",
            "## Round-by-Round Progression",
            "",
            "| Round | Scenarios | Pre Verdict Acc | Post Verdict Acc | Pre Quality $q$ | Post Quality $q$ | Held-Out Test Acc | Temp $T$ | Gold FNR | Gold $\\kappa$ | Gate Status |",
            "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
        ]
        for r in round_logs:
            pre = r["team2_pre_update"]
            post = r["team2_post_update"]
            ho = r["heldout_unseen_test_assay_grade"]
            opt = r["team3_optimization"]
            gold = opt.get("step7_gold_metrics", {})
            status = "PROMOTED" if opt["promoted"] else "REJECTED"
            md_lines.append(
                f"| {r['round_index']} | {r['scenarios_generated']} | "
                f"{pre['verdict_accuracy']:.2%} | {post['verdict_accuracy']:.2%} | "
                f"{pre['mean_assay_grade_quality']:.4f} | {post['mean_assay_grade_quality']:.4f} | "
                f"{ho['cumulative_test_post_verdict_accuracy']:.2%} | "
                f"{opt['learned_temperature']:.3f} | "
                f"{gold.get('missed_failure_rate_fnr', 0.0):.2%} | "
                f"{gold.get('model_to_expert_kappa', 0.0):.4f} | **{status}** |"
            )

        md_lines.extend(
            [
                "",
                "## Latest Team 2 Residual Blind-Spot Diagnostics",
                "",
                f"- **Error Category Breakdown (Post-Update)**: `{json.dumps(last_r['team2_post_update']['error_category_counts'])}`",
                f"- **Next-Round Priority Failure Types**: `{last_r['team2_post_update']['weakest_failure_types'] or ['NONE — All >= 0.95 F1']}`",
                f"- **Step 0 Applicability Mask Violations**: `{last_r['team2_post_update']['step0_mask_violations']}`",
                f"- **Stage 3 Quote Verification Rate**: `{last_r['team2_post_update']['quote_verification_rate']:.2%}`",
            ]
        )

        report_path = self.out_dir / "taskforce_latest_report.md"
        report_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
        return ledger
