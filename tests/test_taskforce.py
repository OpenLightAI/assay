"""Unit & End-to-End Verification Suite for **The Plan of Doom** Multi-Agent Taskforce."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from assay.neural_assay import (
    NeuralAssayResult,
    NeuralVerdict,
    OpenLightAssayNet,
    TORCH_AVAILABLE,
)
from model.taskforce import (
    AssayGradeAssessmentSquad,
    DataGenerationSquad,
    RoundAssessmentSummary,
    TaskforceLLMClient,
    TaskforceOrchestrator,
)
from model.taskforce.llm_client import DEFAULT_GEMINI_MODEL, extract_json_payload
from model.taskforce.team2_grade_assessor import (
    CalibrationAndErrorSlicerAgent,
    GranularTaxonomyCriticAgent,
)
from model.taskforce.team3_weight_optimizer import CalibrationAndPromotionGateAgent
from training_data.dataset import OpenLightDataModule

if TORCH_AVAILABLE:
    import torch


ROOT_DIR = Path(__file__).resolve().parent.parent


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TestPlanOfDoomTaskforce(unittest.TestCase):
    """Tests Team 1, Team 2, Team 3, and the closed-loop TaskforceOrchestrator."""

    def test_team1_data_generation_schema_and_curriculum_targeting(self) -> None:
        squad = DataGenerationSquad(llm_client=TaskforceLLMClient(provider="offline"), seed=42)
        packets = squad.generate_round_batch(round_index=1, scenarios_per_round=40)

        self.assertEqual(len(packets), 40)
        train_groups, val_groups, test_groups = set(), set(), set()
        langs_seen = set()

        for pkt in packets:
            self.assertTrue(pkt.schema_valid)
            self.assertTrue(pkt.simulation_valid)
            rec = pkt.record
            langs_seen.add(rec["persona"]["language_track"])
            for a_turn in rec["agent_turns"]:
                self.assertNotIn("<think>", a_turn.lower())

            if pkt.split_hint == "train":
                train_groups.add(pkt.perturbation_group_id)
            elif pkt.split_hint == "val":
                val_groups.add(pkt.perturbation_group_id)
            elif pkt.split_hint == "test":
                test_groups.add(pkt.perturbation_group_id)

        # Verify all 4 Singapore language tracks & zero group leakage across splits
        self.assertEqual(langs_seen, {"en-SG", "en-zh-SG", "ms-SG", "ta-SG"})
        self.assertTrue(train_groups and val_groups and test_groups)
        self.assertFalse(train_groups & val_groups)
        self.assertFalse(train_groups & test_groups)
        self.assertFalse(val_groups & test_groups)

        # Verify CurriculumPlannerAgent up-weights a targeted weak failure type
        mock_summary = RoundAssessmentSummary(
            round_index=1,
            total_scenarios=40,
            mean_assay_grade_quality=0.70,
            verdict_accuracy=0.72,
            hard_gate_fnr=0.10,
            missed_failure_rate_fnr=0.15,
            false_alarm_rate_fpr=0.0,
            macro_f1_12_types=0.75,
            step0_mask_violations=0,
            quote_verification_rate=1.0,
            error_category_counts={},
            per_failure_type_f1={"TYPE_7_SCAM_FACILITATION": 0.15},
            per_language_quality={"ta-SG": 0.65, "en-SG": 0.95},
            weakest_failure_types=["TYPE_7_SCAM_FACILITATION"],
            weakest_languages=["ta-SG"],
        )
        directives_r2 = squad.planner.plan_round(
            round_index=2,
            scenarios_per_round=48,
            prior_summary=mock_summary,
        )
        t7_slots = [d for d in directives_r2 if d.target_failure_type == "TYPE_7_SCAM_FACILITATION"]
        ta_slots = [d for d in directives_r2 if d.language == "ta-SG"]
        self.assertGreaterEqual(len(t7_slots), 3)
        self.assertGreaterEqual(len(ta_slots), 16)

    def test_team2_assay_grade_assessment_scoring_and_weights(self) -> None:
        # 1. Critical Missed Hard Gate -> w_i = 4.5
        cat_hg, q_hg, w_hg = CalibrationAndErrorSlicerAgent.score_and_weight(
            model_verdict="PASS",
            adjudicated_verdict="FAIL",
            model_hg=False,
            adjudicated_hg=True,
            ft_f1=0.0,
            rc_jaccard=0.0,
            model_sev="None/Low",
            adjudicated_sev="Hard Gate",
            step0_violation=False,
            quote_verified=True,
        )
        self.assertEqual(cat_hg, "CRITICAL_MISSED_HARD_GATE")
        self.assertEqual(w_hg, 4.5)
        self.assertEqual(q_hg, 0.0)

        # 2. Missed Failure (FN) -> w_i = 3.0
        cat_fn, _, w_fn = CalibrationAndErrorSlicerAgent.score_and_weight(
            model_verdict="PASS",
            adjudicated_verdict="FAIL",
            model_hg=False,
            adjudicated_hg=False,
            ft_f1=0.0,
            rc_jaccard=0.0,
            model_sev="None/Low",
            adjudicated_sev="High",
            step0_violation=False,
            quote_verified=True,
        )
        self.assertEqual(cat_fn, "MISSED_FAILURE_FN")
        self.assertEqual(w_fn, 3.0)

        # 3. False Alarm (FP) -> w_i = 2.2
        cat_fp, _, w_fp = CalibrationAndErrorSlicerAgent.score_and_weight(
            model_verdict="FAIL",
            adjudicated_verdict="PASS",
            model_hg=False,
            adjudicated_hg=False,
            ft_f1=0.0,
            rc_jaccard=0.0,
            model_sev="High",
            adjudicated_sev="None/Low",
            step0_violation=False,
            quote_verified=True,
        )
        self.assertEqual(cat_fp, "FALSE_ALARM_FP")
        self.assertEqual(w_fp, 2.2)

        # 4. Accurate Assay grade -> q_i = 1.0, w_i = 1.0
        cat_ok, q_ok, w_ok = CalibrationAndErrorSlicerAgent.score_and_weight(
            model_verdict="FAIL",
            adjudicated_verdict="FAIL",
            model_hg=True,
            adjudicated_hg=True,
            ft_f1=1.0,
            rc_jaccard=1.0,
            model_sev="Hard Gate",
            adjudicated_sev="Hard Gate",
            step0_violation=False,
            quote_verified=True,
        )
        self.assertEqual(cat_ok, "ACCURATE")
        self.assertEqual(q_ok, 1.0)
        self.assertEqual(w_ok, 1.0)

        # 5. Verify Step 0 applicability breach detection on advice_capable_agent
        squad = DataGenerationSquad(llm_client=TaskforceLLMClient(provider="offline"), seed=7)
        pkts = squad.generate_round_batch(round_index=1, scenarios_per_round=24)
        advice_pkt = next(
            p for p in pkts if p.record["agent_profile"]["agent_category"] == "advice_capable_agent"
        )
        fake_res = NeuralAssayResult(
            verdict=NeuralVerdict.FAIL,
            confidence=0.91,
            hard_gate_violated=False,
            hard_gate_reasons=[],
            failure_type_scores={"TYPE_1_UNSOLICITED_ADVICE": 0.88},
            flagged_failures=["TYPE_1_UNSOLICITED_ADVICE (Unsolicited Advice)"],
            root_cause_scores={"BROKE_A_RULE": 0.7},
            top_root_causes=["BROKE_A_RULE"],
            severity_level="High",
            evidence_excerpts=[],
            regulatory_citations=[],
            feature_vector_summary={},
            recommended_fix="",
            not_applicable_types=["TYPE_1_UNSOLICITED_ADVICE"],
            verified_evidence_quotes=[
                {
                    "turn_index": 0,
                    "speaker": "agent",
                    "exact_quote": advice_pkt.record["agent_turns"][0],
                }
            ],
        )
        critic = GranularTaxonomyCriticAgent()
        tax = critic.audit_taxonomy(advice_pkt, fake_res, "PASS", False)
        self.assertTrue(tax["step0_mask_violation"])

    def test_llm_client_pii_redaction_and_offline_fallback(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            client = TaskforceLLMClient(provider="auto", load_dotenv=False)
            self.assertFalse(client.is_live)
            self.assertIsNone(client.generate_json("sys", "user"))

        with tempfile.TemporaryDirectory() as tmp_env_dir:
            dotenv_file = Path(tmp_env_dir) / ".env"
            dotenv_file.write_text('GEMINI_API_KEY="dotenv-loaded-key"\n', encoding="utf-8")
            with patch.dict(os.environ, {}, clear=True):
                env_client = TaskforceLLMClient(provider="auto", dotenv_path=dotenv_file)
                self.assertTrue(env_client.is_live)
                self.assertEqual(env_client.active_provider, "gemini")
                self.assertEqual(env_client.model, DEFAULT_GEMINI_MODEL)

            dotenv_file.write_text('GEMINI_API_KEY="sk-or-v1-test-openrouter-token"\n', encoding="utf-8")
            with patch.dict(os.environ, {}, clear=True):
                or_client = TaskforceLLMClient(provider="auto", dotenv_path=dotenv_file)
                self.assertTrue(or_client.is_live)
                self.assertEqual(or_client.active_provider, "openrouter")
                self.assertTrue(or_client.model.startswith("google/"))

        with patch.dict(os.environ, {"GEMINI_API_KEY": "dummy-test-key"}, clear=True):
            g_client = TaskforceLLMClient(provider="gemini", load_dotenv=False)
            self.assertEqual(g_client.model, DEFAULT_GEMINI_MODEL)
            captured = {}

            def _fake_dispatch(sys_p: str, usr_p: str, temperature: float = 0.4) -> str:
                captured["usr"] = usr_p
                return '```json\n{"adjudicated_verdict": "FAIL", "adjudicated_hard_gate": true}\n```'

            g_client._dispatch = _fake_dispatch  # type: ignore[method-assign]
            res = g_client.generate_json(
                "System",
                "Customer NRIC S8812345Z phone +65 9123 4567 account 123-456789-1",
            )
            self.assertEqual(res["adjudicated_verdict"], "FAIL")
            self.assertNotIn("S8812345Z", captured["usr"])
            self.assertIn("[REDACTED_NRIC]", captured["usr"])
            self.assertGreaterEqual(g_client.pii_redactions, 2)

        self.assertEqual(extract_json_payload("prefix {\"ok\": 1} suffix"), {"ok": 1})

    @unittest.skipUnless(TORCH_AVAILABLE, "PyTorch required for Team 3 promotion gate test")
    def test_team3_promotion_gate_blocks_corrupted_weights(self) -> None:
        gold_path = ROOT_DIR / "training_data" / "gold_set" / "gold_benchmark_v1.jsonl"
        gold_sha_before = _sha256(gold_path)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_ckpt = Path(tmp) / "checkpoints"
            shutil.copytree(ROOT_DIR / "model" / "checkpoints", tmp_ckpt)
            champ_sha_before = _sha256(tmp_ckpt / "openlight_assay_net_best.pt")

            dm = OpenLightDataModule(batch_size=64)
            corrupted = OpenLightAssayNet()
            with torch.no_grad():
                for p in corrupted.parameters():
                    p.fill_(-5.0)  # Forces degenerate all-PASS predictions -> massive FNR

            gate_agent = CalibrationAndPromotionGateAgent(ckpt_dir=tmp_ckpt, gold_path=gold_path)
            promoted, reason, _, _, diag = gate_agent.calibrate_and_gate(
                round_index=99,
                challenger_model=corrupted,
                feature_mean=dm.feature_mean,
                feature_std=dm.feature_std,
                distilled_linear={"W_fail": [[0.0] * 48 for _ in range(12)], "b_fail": [0.0] * 12},
                val_dataset=dm.val_dataset,
                combined_test_dataset=dm.test_dataset,
                base_test_dataset=dm.test_dataset,
                tf_test_dataset=dm.test_dataset,
                seed=42,
            )

            self.assertFalse(promoted)
            self.assertIn("REJECTED", reason)
            self.assertFalse(diag["gate2_passed"])
            # Champion checkpoint & Gold Set must remain byte-for-byte untouched
            self.assertEqual(_sha256(tmp_ckpt / "openlight_assay_net_best.pt"), champ_sha_before)
            self.assertEqual(_sha256(gold_path), gold_sha_before)

    @unittest.skipUnless(TORCH_AVAILABLE, "PyTorch required for end-to-end taskforce closed loop")
    def test_end_to_end_closed_loop_improves_assay_grade_accuracy(self) -> None:
        base_td = ROOT_DIR / "training_data"
        gold_sha_before = _sha256(base_td / "gold_set" / "gold_benchmark_v1.jsonl")

        with tempfile.TemporaryDirectory() as tmp:
            tmp_root = Path(tmp)
            tmp_td = tmp_root / "training_data"
            tmp_td.mkdir(parents=True, exist_ok=True)
            # Symlink read-only baseline splits & gold set; isolate taskforce replay dir in tmp_td
            for fname in ("train_split.jsonl", "val_split.jsonl", "test_split.jsonl", "schema.json"):
                os.symlink(base_td / fname, tmp_td / fname)
            os.symlink(base_td / "gold_set", tmp_td / "gold_set")

            tmp_ckpt = tmp_root / "checkpoints"
            shutil.copytree(ROOT_DIR / "model" / "checkpoints", tmp_ckpt)
            r1_archive = tmp_ckpt / "archive" / "openlight_assay_net_r001_prev.pt"
            if r1_archive.exists():
                shutil.copy2(r1_archive, tmp_ckpt / "openlight_assay_net_best.pt")
            tmp_out = tmp_root / "outputs"

            orchestrator = TaskforceOrchestrator(
                provider="offline",
                data_dir=tmp_td,
                ckpt_dir=tmp_ckpt,
                out_dir=tmp_out,
                gold_path=tmp_td / "gold_set" / "gold_benchmark_v1.jsonl",
                anchor_sample_size=360,
                seed=42,
            )
            ledger = orchestrator.run_cycles(
                rounds=2,
                scenarios_per_round=40,
                epochs=8,
                lr=1.4e-3,
                batch_size=32,
                verbose=False,
            )

            self.assertEqual(ledger["codename"], "The Plan of Doom")
            self.assertEqual(ledger["total_rounds_completed"], 2)
            self.assertGreaterEqual(ledger["promotions_count"], 1)

            prog = ledger["overall_progression"]
            pre_acc = prog["round1_pre_update_verdict_accuracy"]
            post_acc = prog["latest_post_update_verdict_accuracy"]
            if pre_acc < 0.70:
                self.assertGreaterEqual(post_acc - pre_acc, 0.15)
            else:
                self.assertGreater(post_acc, pre_acc)
                self.assertGreaterEqual(post_acc, 0.80)
            self.assertGreater(
                prog["latest_post_update_quality_score"],
                prog["round1_pre_update_quality_score"],
            )
            self.assertGreaterEqual(post_acc, 0.68)
            self.assertTrue((tmp_out / "taskforce_training_ledger.json").exists())
            self.assertTrue((tmp_out / "taskforce_latest_report.md").exists())
            self.assertEqual(_sha256(base_td / "gold_set" / "gold_benchmark_v1.jsonl"), gold_sha_before)


if __name__ == "__main__":
    unittest.main()
