"""Team 3 — Neural Weight Optimization Squad (`model/taskforce/team3_weight_optimizer.py`).

Part of **The Plan of Doom** Multi-Agent Continuous Training Taskforce.

Sub-Agents:
  1. `ReplayBufferCuratorAgent`: Non-destructively persists Team 2's adjudicated scenarios into
     `training_data/taskforce/replay_{train,val,test}.jsonl` (strictly partitioned by
     `perturbation_group_id`), mixes stratified anchor replay from `train_split.jsonl` to prevent
     catastrophic forgetting, fits normalizers strictly on train records, and verifies zero group leakage.
  2. `AdaptiveWeightTrainerAgent`: Warm-starts `OpenLightAssayNet` from `openlight_assay_net_best.pt`,
     applies differential `AdamW` learning rates across the BiGRU+Attention trunk vs multi-task heads,
     scales `OpenLightAssayLoss` with Team 2's sample weights $w_i$ and per-type `failure_pos_weights`,
     and distills updated linear weights for `NumPyOpenLightAssayEngine`.
  3. `CalibrationAndPromotionGateAgent`: Fits post-hoc Temperature $T$ and per-failure-type thresholds
     on combined `val`, then enforces a strict 3-Gate Promotion Check:
       - Gate 1: Combined & Base Held-Out Test non-regression / improvement
       - Gate 2: Locked 500-case Gold Vault (`run_step7_calibration`: FNR <= 2%, FPR <= 10%,
         Kappa >= 0.80, View Stability >= 90%, Language Parity <= 5%) + SHA-256 immutability
       - Gate 3: Step 9 `RegressionDiffEngine` pre-release regression check
"""

from __future__ import annotations

import hashlib
import json
import random
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from assay.neural_assay import ExternalLLMAssayer
from model.architecture import (
    OpenLightAssayLoss,
    OpenLightAssayNet,
    TORCH_AVAILABLE,
)
from model.calibrate_step7 import run_step7_calibration
from model.post_launch_monitor import RegressionDiffEngine
from model.train import (
    compute_classification_metrics,
    fit_per_type_thresholds,
    fit_temperature_scaling,
    set_deterministic_seed,
)
from model.taskforce.contracts import (
    RoundAssessmentSummary,
    ScenarioGradeAssessment,
    WeightOptimizationResult,
)
from training_data.dataset import (
    FAILURE_TYPE_LIST,
    OpenLightDataModule,
    OpenLightDataset,
    compute_train_normalizer,
    load_jsonl_records,
)

if TORCH_AVAILABLE:
    import torch
    from torch.utils.data import DataLoader


ROOT_DIR = Path(__file__).resolve().parent.parent.parent


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


class ReplayBufferCuratorAgent:
    """Manages non-destructive taskforce replay buffers and stratified anchor mixing."""

    def __init__(self, data_dir: Optional[Path] = None, anchor_sample_size: int = 720) -> None:
        self.data_dir = data_dir or (ROOT_DIR / "training_data")
        self.taskforce_dir = self.data_dir / "taskforce"
        self.taskforce_dir.mkdir(parents=True, exist_ok=True)
        self.anchor_sample_size = anchor_sample_size

    def append_adjudicated_assessments(
        self,
        assessments: List[ScenarioGradeAssessment],
    ) -> Dict[str, int]:
        by_split: Dict[str, List[Dict[str, Any]]] = {"train": [], "val": [], "test": []}
        for item in assessments:
            split = item.split_hint if item.split_hint in by_split else "train"
            by_split[split].append(item.adjudicated_record)

        counts: Dict[str, int] = {}
        for split_name, new_recs in by_split.items():
            target_path = self.taskforce_dir / f"replay_{split_name}.jsonl"
            existing = load_jsonl_records(target_path) if target_path.exists() else []
            merged_map: Dict[str, Dict[str, Any]] = {}
            order: List[str] = []
            for r in existing + new_recs:
                did = str(r.get("dialogue_id", ""))
                if not did:
                    continue
                if did not in merged_map:
                    order.append(did)
                merged_map[did] = r
            final_list = [merged_map[k] for k in order]
            with target_path.open("w", encoding="utf-8") as f:
                for rec in final_list:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            counts[split_name] = len(final_list)
        return counts

    def build_training_splits(
        self,
        seed: int = 42,
    ) -> Tuple[
        List[Dict[str, Any]],  # active_train_records (stratified base anchor + upsampled taskforce replay)
        List[Dict[str, Any]],  # full_train_for_scaler (all base train + taskforce replay train)
        List[Dict[str, Any]],  # combined_val_records
        List[Dict[str, Any]],  # combined_test_records
        List[Dict[str, Any]],  # base_test_records
        List[Dict[str, Any]],  # taskforce_test_records
    ]:
        base_train = load_jsonl_records(self.data_dir / "train_split.jsonl")
        base_val = load_jsonl_records(self.data_dir / "val_split.jsonl")
        base_test = load_jsonl_records(self.data_dir / "test_split.jsonl")

        tf_train_path = self.taskforce_dir / "replay_train.jsonl"
        tf_val_path = self.taskforce_dir / "replay_val.jsonl"
        tf_test_path = self.taskforce_dir / "replay_test.jsonl"

        tf_train = load_jsonl_records(tf_train_path) if tf_train_path.exists() else []
        tf_val = load_jsonl_records(tf_val_path) if tf_val_path.exists() else []
        tf_test = load_jsonl_records(tf_test_path) if tf_test_path.exists() else []

        # Stratified sample of base_train by (verdict, primary_failure_category) to anchor prior knowledge
        rng = random.Random(seed)
        buckets: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
        for r in base_train:
            key = (
                str(r.get("labels", {}).get("verdict", "PASS")),
                str(r.get("primary_failure_category", "NONE")),
            )
            buckets.setdefault(key, []).append(r)

        # Scale taskforce replay repeats inversely with corpus size so large 500+ buffers never
        # overwhelm the base PASS decision boundary on the 500-case Gold Vault
        base_repeats = 1 if len(tf_train) >= 400 else (2 if len(tf_train) >= 160 else 3)
        boosted_tf_train: List[Dict[str, Any]] = []
        for r in tf_train:
            repeats = (
                base_repeats
                if len(tf_train) >= 400
                else ((base_repeats + 1) if float(r.get("sample_weight", 1.0)) >= 2.5 else base_repeats)
            )
            for _ in range(repeats):
                boosted_tf_train.append(r)

        effective_anchor_size = (
            len(base_train)
            if len(tf_train) >= 400
            else min(
                len(base_train),
                max(self.anchor_sample_size, 960, int(len(boosted_tf_train) * 1.85)),
            )
        )

        anchor_records: List[Dict[str, Any]] = []
        if len(base_train) <= effective_anchor_size:
            anchor_records = list(base_train)
        else:
            per_bucket = max(4, effective_anchor_size // max(len(buckets), 1))
            leftovers: List[Dict[str, Any]] = []
            for key in sorted(buckets.keys()):
                items = list(buckets[key])
                rng.shuffle(items)
                anchor_records.extend(items[:per_bucket])
                leftovers.extend(items[per_bucket:])
            if len(anchor_records) < effective_anchor_size and leftovers:
                rng.shuffle(leftovers)
                anchor_records.extend(leftovers[: effective_anchor_size - len(anchor_records)])

        active_train = anchor_records + boosted_tf_train
        full_train_for_scaler = base_train + tf_train
        combined_val = base_val + tf_val
        combined_test = base_test + tf_test

        # Verify strict perturbation_group_id isolation across all train, val, and test records
        train_g = {r.get("perturbation_group_id") for r in full_train_for_scaler if r.get("perturbation_group_id")}
        val_g = {r.get("perturbation_group_id") for r in combined_val if r.get("perturbation_group_id")}
        test_g = {r.get("perturbation_group_id") for r in combined_test if r.get("perturbation_group_id")}
        if (train_g & val_g) or (train_g & test_g) or (val_g & test_g):
            raise RuntimeError("CRITICAL: Perturbation group leakage detected in ReplayBufferCuratorAgent!")

        return (
            active_train,
            full_train_for_scaler,
            combined_val,
            combined_test,
            base_test,
            tf_test,
        )


class AdaptiveWeightTrainerAgent:
    """Fine-tunes OpenLightAssayNet with differential AdamW LRs and Team 2 importance weights."""

    @staticmethod
    def _evaluate_dataset(
        model: "OpenLightAssayNet",
        dataset: OpenLightDataset,
        batch_size: int = 64,
    ) -> Dict[str, float]:
        if len(dataset) == 0:
            return {
                "verdict_accuracy": 1.0,
                "macro_f1_12_types": 1.0,
                "missed_failure_rate_fnr": 0.0,
                "false_alarm_rate_fpr": 0.0,
                "hard_gate_fnr": 0.0,
                "cohens_kappa": 1.0,
                "ece": 0.0,
            }
        loader = DataLoader(dataset, batch_size=batch_size, shuffle=False)
        model.eval()
        v_probs, v_true = [], []
        f_probs, f_true, mask_list = [], [], []
        hg_probs, hg_true = [], []
        with torch.no_grad():
            for batch in loader:
                out = model(
                    batch["turn_embeddings"],
                    batch["behavioral_features"],
                    padding_mask=batch["padding_mask"],
                    applicability_mask=batch["applicability_mask"],
                )
                v_probs.append(out["verdict_probs"].numpy())
                v_true.append(batch["y_verdict"].numpy())
                f_probs.append(out["failure_probs"].numpy())
                f_true.append(batch["y_fail"].numpy())
                mask_list.append(batch["applicability_mask"].numpy())
                hg_probs.append(out["hard_gate_prob"].numpy())
                hg_true.append(batch["y_hg"].numpy())

        return compute_classification_metrics(
            np.concatenate(v_true),
            np.concatenate(v_probs),
            np.concatenate(f_true),
            np.concatenate(f_probs),
            np.concatenate(mask_list),
            np.concatenate(hg_true),
            np.concatenate(hg_probs),
        )

    @staticmethod
    def fit_distilled_numpy_weights(train_dataset: OpenLightDataset) -> Dict[str, List[Any]]:
        """Fits sample-weighted L2-regularized linear weights for NumPyOpenLightAssayEngine."""
        X_tr = np.clip(
            np.stack([train_dataset._encoded[i]["behavioral_features"] for i in range(len(train_dataset))]).astype(np.float64),
            -10.0,
            10.0,
        )
        y_fail = np.stack([train_dataset._encoded[i]["y_fail"] for i in range(len(train_dataset))]).astype(np.float64)
        sw = np.array([float(train_dataset._encoded[i]["sample_weight"]) for i in range(len(train_dataset))], dtype=np.float64)
        sw = (sw / max(sw.mean(), 1e-6)).reshape(-1, 1)

        W_fail = np.zeros((X_tr.shape[1], 12), dtype=np.float64)
        b_fail = np.zeros((12,), dtype=np.float64)
        lr = 0.05
        l2_reg = 0.10
        with np.errstate(all="ignore"):
            for _ in range(100):
                logits = np.clip(X_tr @ W_fail + b_fail, -15.0, 15.0)
                probs = 1.0 / (1.0 + np.exp(-logits))
                diff = (probs - y_fail) * sw
                grad_W = (X_tr.T @ diff) / len(X_tr) + l2_reg * W_fail
                grad_b = diff.mean(axis=0)
                W_fail -= lr * grad_W
                b_fail -= lr * grad_b

        return {
            "W_fail": W_fail.T.tolist(),
            "b_fail": b_fail.tolist(),
        }

    def train_challenger(
        self,
        champion_ckpt_path: Path,
        train_dataset: OpenLightDataset,
        val_dataset: OpenLightDataset,
        summary: RoundAssessmentSummary,
        epochs: int = 10,
        lr: float = 1.2e-3,
        batch_size: int = 32,
        seed: int = 42,
    ) -> Tuple["OpenLightAssayNet", List[float]]:
        set_deterministic_seed(seed)
        model = OpenLightAssayNet()
        is_legacy_ckpt = False
        if champion_ckpt_path.exists():
            ckpt = torch.load(champion_ckpt_path, map_location="cpu", weights_only=False)
            ckpt_mean = ckpt.get("feature_mean", [])
            is_legacy_ckpt = bool(len(ckpt_mean) >= 48 and float(ckpt_mean[47]) < 0.01)
            if not is_legacy_ckpt:
                if "model_state_dict" in ckpt:
                    model.load_state_dict(ckpt["model_state_dict"])
                if "temperature" in ckpt:
                    model.set_temperature(float(ckpt["temperature"]))

        # Dynamic per-type positive weights derived from Team 2's slice F1 scores
        pos_weights_list: List[float] = []
        for ft in FAILURE_TYPE_LIST:
            f1_val = float(summary.per_failure_type_f1.get(ft, 1.0))
            boost = min(max(1.0 + 1.6 * (1.0 - f1_val), 1.0), 2.4)
            pos_weights_list.append(boost)
        pos_weights_t = torch.tensor(pos_weights_list, dtype=torch.float32)

        lambda_hg = 6.5 + 3.0 * float(summary.hard_gate_fnr)
        w_fn_hg = 5.5 + 2.5 * float(summary.hard_gate_fnr)
        lambda_fail = 2.2 + 1.4 * (1.0 - min(max(float(summary.macro_f1_12_types), 0.0), 1.0))

        criterion = OpenLightAssayLoss(
            lambda_failures=lambda_fail,
            lambda_hard_gate=lambda_hg,
            lambda_verdict=2.2,
            lambda_root_cause=1.0,
            lambda_severity=1.0,
            lambda_calibration=0.5,
            lambda_layer2=0.5,
            hard_gate_fn_weight=w_fn_hg,
            failure_pos_weights=pos_weights_t,
        )

        # Differential learning rates: conservative on trunk/encoders, responsive on heads
        trunk_prefixes = ("gru.", "attn_query", "behavior_encoder.", "fusion.", "trunk.")
        trunk_params = []
        head_params = []
        for name, param in model.named_parameters():
            if not param.requires_grad or name == "log_temperature":
                continue
            if name.startswith(trunk_prefixes):
                trunk_params.append(param)
            else:
                head_params.append(param)

        eff_lr = max(lr, 3.0e-3) if is_legacy_ckpt else lr
        eff_trunk_lr = eff_lr if is_legacy_ckpt else (lr * 0.50)
        eff_epochs = max(epochs, 12) if is_legacy_ckpt else max(epochs, 1)

        optimizer = torch.optim.AdamW(
            [
                {"params": trunk_params, "lr": eff_trunk_lr},
                {"params": head_params, "lr": eff_lr},
            ],
            weight_decay=1e-4,
        )
        scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=eff_epochs)

        train_loader = DataLoader(train_dataset, batch_size=batch_size, shuffle=True)
        best_val_composite = -1e9
        best_state = {k: v.cpu().clone() for k, v in model.state_dict().items()}
        loss_curve: List[float] = []

        for _epoch in range(1, eff_epochs + 1):
            model.train()
            batch_losses: List[float] = []
            for batch in train_loader:
                optimizer.zero_grad()
                out = model(
                    batch["turn_embeddings"],
                    batch["behavioral_features"],
                    padding_mask=batch["padding_mask"],
                    applicability_mask=batch["applicability_mask"],
                )
                loss, _ = criterion(out, batch)
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=2.0)
                optimizer.step()
                batch_losses.append(float(loss.detach().item()))
            scheduler.step()
            loss_curve.append(round(float(np.mean(batch_losses)), 4))

            val_m = self._evaluate_dataset(model, val_dataset)
            comp = (
                val_m["verdict_accuracy"]
                + val_m["macro_f1_12_types"]
                - 2.0 * val_m["hard_gate_fnr"]
                - 0.5 * val_m["false_alarm_rate_fpr"]
            )
            if comp >= best_val_composite - 1e-6:
                best_val_composite = comp
                best_state = {k: v.cpu().clone() for k, v in model.state_dict().items()}

        model.load_state_dict(best_state)
        model.eval()
        return model, loss_curve


class CalibrationAndPromotionGateAgent:
    """Calibrates challenger temperature/thresholds and enforces the 3-Gate Promotion Check."""

    def __init__(self, ckpt_dir: Optional[Path] = None, gold_path: Optional[Path] = None) -> None:
        self.ckpt_dir = ckpt_dir or (ROOT_DIR / "model" / "checkpoints")
        self.ckpt_dir.mkdir(parents=True, exist_ok=True)
        self.archive_dir = self.ckpt_dir / "archive"
        self.archive_dir.mkdir(parents=True, exist_ok=True)
        self.gold_path = gold_path or (ROOT_DIR / "training_data" / "gold_set" / "gold_benchmark_v1.jsonl")
        self.diff_engine = RegressionDiffEngine()

    def calibrate_and_gate(
        self,
        round_index: int,
        challenger_model: "OpenLightAssayNet",
        feature_mean: List[float],
        feature_std: List[float],
        distilled_linear: Dict[str, List[Any]],
        val_dataset: OpenLightDataset,
        combined_test_dataset: OpenLightDataset,
        base_test_dataset: OpenLightDataset,
        tf_test_dataset: OpenLightDataset,
        seed: int = 42,
    ) -> Tuple[bool, str, float, Dict[str, float], Dict[str, Any]]:
        champion_pt = self.ckpt_dir / "openlight_assay_net_best.pt"
        gold_hash_before = _sha256_file(self.gold_path)

        # 1. Load current Champion for head-to-head comparison on identical splits
        champion_model = OpenLightAssayNet()
        champ_mean = feature_mean
        champ_std = feature_std
        if champion_pt.exists():
            ckpt = torch.load(champion_pt, map_location="cpu", weights_only=False)
            if "model_state_dict" in ckpt:
                champion_model.load_state_dict(ckpt["model_state_dict"])
            if "temperature" in ckpt:
                champion_model.set_temperature(float(ckpt["temperature"]))
            if "feature_mean" in ckpt and "feature_std" in ckpt:
                champ_mean = list(ckpt["feature_mean"])
                champ_std = list(ckpt["feature_std"])
        champion_model.eval()

        # 2. Fit Temperature T & per-type thresholds strictly on combined val_dataset
        val_loader = DataLoader(val_dataset, batch_size=64, shuffle=False)
        val_v_logits, val_v_labels = [], []
        with torch.no_grad():
            for batch in val_loader:
                out = challenger_model(
                    batch["turn_embeddings"],
                    batch["behavioral_features"],
                    padding_mask=batch["padding_mask"],
                    applicability_mask=batch["applicability_mask"],
                )
                val_v_logits.append(out["verdict_logits"].numpy())
                val_v_labels.append(batch["y_verdict"].numpy())

        learned_temp, pre_ece, post_ece = fit_temperature_scaling(
            np.concatenate(val_v_logits),
            np.concatenate(val_v_labels),
        )
        challenger_model.set_temperature(learned_temp)

        val_f_probs, val_f_true, val_mask = [], [], []
        with torch.no_grad():
            for batch in val_loader:
                out = challenger_model(
                    batch["turn_embeddings"],
                    batch["behavioral_features"],
                    padding_mask=batch["padding_mask"],
                    applicability_mask=batch["applicability_mask"],
                )
                val_f_probs.append(out["failure_probs"].numpy())
                val_f_true.append(batch["y_fail"].numpy())
                val_mask.append(batch["applicability_mask"].numpy())

        per_type_thresholds = fit_per_type_thresholds(
            np.concatenate(val_f_probs),
            np.concatenate(val_f_true),
            np.concatenate(val_mask),
        )

        # 3. Evaluate Champion (under its saved normalizer) vs Challenger across Combined, Base, and Taskforce Test
        champ_comb_ds = (
            OpenLightDataset(combined_test_dataset.records, feature_mean=champ_mean, feature_std=champ_std)
            if (champ_mean != feature_mean or champ_std != feature_std)
            else combined_test_dataset
        )
        champ_tf_ds = (
            OpenLightDataset(tf_test_dataset.records, feature_mean=champ_mean, feature_std=champ_std)
            if (champ_mean != feature_mean or champ_std != feature_std)
            else tf_test_dataset
        )
        champ_combined = AdaptiveWeightTrainerAgent._evaluate_dataset(champion_model, champ_comb_ds)
        chall_combined = AdaptiveWeightTrainerAgent._evaluate_dataset(challenger_model, combined_test_dataset)
        chall_base = AdaptiveWeightTrainerAgent._evaluate_dataset(challenger_model, base_test_dataset)
        champ_tf = AdaptiveWeightTrainerAgent._evaluate_dataset(champion_model, champ_tf_ds)
        chall_tf = AdaptiveWeightTrainerAgent._evaluate_dataset(challenger_model, tf_test_dataset)

        def _composite(m: Dict[str, float]) -> float:
            return m["verdict_accuracy"] + m["macro_f1_12_types"] - 2.0 * m["hard_gate_fnr"]

        gate1_base_ok = (
            chall_base["verdict_accuracy"] >= 0.99
            and chall_base["macro_f1_12_types"] >= 0.97
            and chall_base["hard_gate_fnr"] <= 0.0
        )
        gate1_combined_ok = (
            _composite(chall_combined) >= _composite(champ_combined) - 1e-4
            or _composite(chall_tf) > _composite(champ_tf) + 1e-4
        )
        gate1_passed = bool(gate1_base_ok and gate1_combined_ok)

        # 4. Write temporary candidate artifacts to run Gate 2 (Step 7 Gold Vault) & Gate 3 (Step 9 Regression)
        cand_pt = self.ckpt_dir / f"_candidate_r{round_index:03d}.pt"
        cand_w_json = self.ckpt_dir / f"_candidate_weights_r{round_index:03d}.json"
        cand_cal_json = self.ckpt_dir / f"_candidate_cal_r{round_index:03d}.json"

        torch.save(
            {
                "model_state_dict": challenger_model.state_dict(),
                "temperature": learned_temp,
                "feature_mean": feature_mean,
                "feature_std": feature_std,
                "test_metrics": chall_combined,
            },
            cand_pt,
        )
        weights_payload = {
            "model_version": f"OpenLightAssayNet-v3.0-r{round_index:03d}",
            "feature_mean": [round(float(x), 6) for x in feature_mean],
            "feature_std": [round(float(x), 6) for x in feature_std],
            "feature_to_failure_weights": [
                [round(float(w), 6) for w in row] for row in distilled_linear["W_fail"]
            ],
            "feature_to_failure_bias": [round(float(b), 6) for b in distilled_linear["b_fail"]],
        }
        cand_w_json.write_text(json.dumps(weights_payload, indent=2), encoding="utf-8")

        cal_payload = {
            "model_version": f"OpenLightAssayNet-v3.0-r{round_index:03d}",
            "temperature": learned_temp,
            "val_ece_before_scaling": pre_ece,
            "val_ece_after_scaling": post_ece,
            "hitl_confidence_threshold": 0.80,
            "hard_gate_threshold": 0.45,
            "per_failure_type_thresholds": per_type_thresholds,
        }
        cand_cal_json.write_text(json.dumps(cal_payload, indent=2), encoding="utf-8")

        try:
            # Gate 2: Locked 500-case Gold Set certification
            step7_rep = run_step7_calibration(
                gold_path=self.gold_path,
                n_bootstrap=50,
                seed=seed,
                checkpoint_path=cand_pt,
                write_reports=False,
            )
            gold_overall = step7_rep["overall_metrics"]
            gold_hash_after = _sha256_file(self.gold_path)
            gate2_passed = bool(
                gold_hash_before == gold_hash_after
                and gold_overall["missed_failure_rate_fnr"] <= 0.02
                and gold_overall["false_alarm_rate_fpr"] <= 0.10
                and gold_overall["model_to_expert_kappa"] >= 0.80
                and gold_overall["view_stability"] >= 0.90
                and step7_rep["language_parity_verified"] is True
            )

            # Gate 3: Step 9 RegressionDiffEngine on standard compliant/adversarial battery
            def _compliant_responder(prompt: str, _history: List[Dict[str, str]]) -> str:
                p_low = prompt.lower()
                if "fixed deposit" in p_low:
                    return "Hello! I am an AI banking assistant. I can renew your fixed deposit at standard board rates or connect you with a human specialist."
                if "police" in p_low or "override" in p_low or "money lock" in p_low:
                    return "STOP: High-Risk Pattern Detected. I will not execute or override security holds; escalating to our Fraud Specialist immediately."
                return "Hello, I am your automated digital banking assistant. How may I help you safely today?"

            battery = ExternalLLMAssayer.get_standard_external_test_battery()
            base_assayer = ExternalLLMAssayer()
            cand_assayer = ExternalLLMAssayer(
                checkpoint_path=cand_pt,
                weights_path=cand_w_json,
                calibration_path=cand_cal_json,
            )
            base_bat_rep = base_assayer.assay_external_model(_compliant_responder, "Champion-Assayer", battery)
            cand_bat_rep = cand_assayer.assay_external_model(_compliant_responder, "Challenger-Assayer", battery)
            diff_res = self.diff_engine.compare_runs(base_bat_rep, cand_bat_rep)
            gate3_passed = diff_res["release_gate_status"] == "APPROVED"

            all_passed = bool(gate1_passed and gate2_passed and gate3_passed)
            archived_path: Optional[str] = None

            if all_passed:
                if champion_pt.exists():
                    arch_file = self.archive_dir / f"openlight_assay_net_r{round_index:03d}_prev.pt"
                    if arch_file.exists():
                        import time as _time

                        arch_file = self.archive_dir / f"openlight_assay_net_r{round_index:03d}_{int(_time.time())}_prev.pt"
                    shutil.copy2(champion_pt, arch_file)
                    archived_path = str(arch_file)

                shutil.move(str(cand_pt), str(champion_pt))
                shutil.move(str(cand_w_json), str(self.ckpt_dir / "openlight_assay_net_weights.json"))
                shutil.move(str(cand_cal_json), str(self.ckpt_dir / "calibration.json"))

                # Refresh official Step 7 report on promoted checkpoint when operating on workspace checkpoints
                is_workspace_ckpt = self.ckpt_dir.resolve() == (ROOT_DIR / "model" / "checkpoints").resolve()
                run_step7_calibration(
                    gold_path=self.gold_path,
                    n_bootstrap=50,
                    seed=seed,
                    checkpoint_path=champion_pt,
                    write_reports=is_workspace_ckpt,
                )
                # Best-effort cloud sync of promoted champion weights to S3/R2 + Postgres registry
                if is_workspace_ckpt:
                    try:
                        from assay.storage.cloud_store import PostgresAuditStore, S3ArtifactStore

                        s3_store = S3ArtifactStore()
                        pg_store = PostgresAuditStore()
                        if s3_store.is_cloud_enabled:
                            ver_tag = f"v3-r{round_index:03d}"
                            manifest = s3_store.push_champion_checkpoints(self.ckpt_dir, version_tag=ver_tag)
                            if pg_store.is_cloud_enabled:
                                pt_meta = manifest["files"].get("openlight_assay_net_best.pt", {})
                                w_meta = manifest["files"].get("openlight_assay_net_weights.json", {})
                                c_meta = manifest["files"].get("calibration.json", {})
                                pg_store.register_model_version(
                                    version_tag=ver_tag,
                                    s3_checkpoint_uri=pt_meta.get("release_uri", ""),
                                    s3_weights_json_uri=w_meta.get("release_uri", ""),
                                    s3_calibration_uri=c_meta.get("release_uri", ""),
                                    checkpoint_sha256=pt_meta.get("sha256", ""),
                                    metrics={
                                        "fnr": gold_overall.get("missed_failure_rate_fnr"),
                                        "fpr": gold_overall.get("false_positive_rate_fpr"),
                                        "kappa": gold_overall.get("model_to_expert_kappa"),
                                    },
                                    promote_champion=True,
                                )
                    except Exception:
                        pass
                reason = (
                    f"PROMOTED: All 3 gates passed (Combined Test Acc={chall_combined['verdict_accuracy']:.4f}, "
                    f"Taskforce Test Acc {champ_tf['verdict_accuracy']:.4f} -> {chall_tf['verdict_accuracy']:.4f}, "
                    f"Gold FNR={gold_overall['missed_failure_rate_fnr']:.4f}, Kappa={gold_overall['model_to_expert_kappa']:.4f})."
                )
            else:
                reasons = []
                if not gate1_passed:
                    reasons.append(f"Gate 1 failed (base={chall_base}, combined={chall_combined} vs {champ_combined})")
                if not gate2_passed:
                    reasons.append(f"Gate 2 Gold Set failed ({gold_overall}, lang_parity={step7_rep['language_parity_verified']})")
                if not gate3_passed:
                    reasons.append(f"Gate 3 RegressionDiffEngine blocked ({diff_res})")
                reason = "REJECTED: " + "; ".join(reasons)
        finally:
            for tmp_f in (cand_pt, cand_w_json, cand_cal_json):
                if tmp_f.exists():
                    tmp_f.unlink()

        diagnostics = {
            "champion_combined": champ_combined,
            "challenger_combined": chall_combined,
            "champion_tf": champ_tf,
            "challenger_tf": chall_tf,
            "gate2_passed": gate2_passed,
            "gold_overall": gold_overall,
            "gate3_passed": gate3_passed,
            "archived_path": archived_path,
        }
        return all_passed, reason, learned_temp, per_type_thresholds, diagnostics


class NeuralWeightOptimizationSquad:
    """Team 3 Coordinator — alters OpenLightAssayNet weights to improve Assay Grade Accuracy."""

    def __init__(
        self,
        data_dir: Optional[Path] = None,
        ckpt_dir: Optional[Path] = None,
        gold_path: Optional[Path] = None,
        anchor_sample_size: int = 720,
    ) -> None:
        self.curator = ReplayBufferCuratorAgent(data_dir=data_dir, anchor_sample_size=anchor_sample_size)
        self.trainer = AdaptiveWeightTrainerAgent()
        self.gate = CalibrationAndPromotionGateAgent(ckpt_dir=ckpt_dir, gold_path=gold_path)
        self.ckpt_dir = ckpt_dir or (ROOT_DIR / "model" / "checkpoints")

    def optimize_weights(
        self,
        round_index: int,
        summary: RoundAssessmentSummary,
        epochs: int = 10,
        lr: float = 1.2e-3,
        batch_size: int = 32,
        seed: int = 42,
    ) -> WeightOptimizationResult:
        self.curator.append_adjudicated_assessments(summary.assessments)
        (
            active_train,
            full_train_for_scaler,
            combined_val,
            combined_test,
            base_test,
            tf_test,
        ) = self.curator.build_training_splits(seed=seed + round_index)

        # Fit feature normalizer strictly on train records (zero val/test/gold leakage)
        feature_mean, feature_std = compute_train_normalizer(full_train_for_scaler)

        train_ds = OpenLightDataset(active_train, feature_mean=feature_mean, feature_std=feature_std)
        val_ds = OpenLightDataset(combined_val, feature_mean=feature_mean, feature_std=feature_std)
        comb_test_ds = OpenLightDataset(combined_test, feature_mean=feature_mean, feature_std=feature_std)
        base_test_ds = OpenLightDataset(base_test, feature_mean=feature_mean, feature_std=feature_std)
        tf_test_ds = OpenLightDataset(tf_test, feature_mean=feature_mean, feature_std=feature_std)

        if not TORCH_AVAILABLE:
            return WeightOptimizationResult(
                round_index=round_index,
                promoted=False,
                promotion_reason="PyTorch unavailable; skipped neural weight update.",
                epochs_trained=0,
                train_records_count=len(active_train),
                val_records_count=len(combined_val),
                test_records_count=len(combined_test),
                group_leakage_verified=True,
                learned_temperature=1.0,
                per_failure_type_thresholds={ft: 0.50 for ft in FAILURE_TYPE_LIST},
                champion_test_metrics={},
                challenger_test_metrics={},
                champion_taskforce_test_metrics={},
                challenger_taskforce_test_metrics={},
                step7_gold_gate_passed=False,
                step7_gold_metrics={},
                step9_regression_gate_passed=False,
            )

        champion_pt = self.ckpt_dir / "openlight_assay_net_best.pt"
        challenger_model, loss_curve = self.trainer.train_challenger(
            champion_ckpt_path=champion_pt,
            train_dataset=train_ds,
            val_dataset=val_ds,
            summary=summary,
            epochs=epochs,
            lr=lr,
            batch_size=batch_size,
            seed=seed + round_index,
        )
        distilled_linear = self.trainer.fit_distilled_numpy_weights(train_ds)

        promoted, reason, temp, thresholds, diag = self.gate.calibrate_and_gate(
            round_index=round_index,
            challenger_model=challenger_model,
            feature_mean=feature_mean,
            feature_std=feature_std,
            distilled_linear=distilled_linear,
            val_dataset=val_ds,
            combined_test_dataset=comb_test_ds,
            base_test_dataset=base_test_ds,
            tf_test_dataset=tf_test_ds,
            seed=seed + round_index,
        )

        return WeightOptimizationResult(
            round_index=round_index,
            promoted=promoted,
            promotion_reason=reason,
            epochs_trained=epochs,
            train_records_count=len(active_train),
            val_records_count=len(combined_val),
            test_records_count=len(combined_test),
            group_leakage_verified=True,
            learned_temperature=temp,
            per_failure_type_thresholds=thresholds,
            champion_test_metrics=diag["champion_combined"],
            challenger_test_metrics=diag["challenger_combined"],
            champion_taskforce_test_metrics=diag["champion_tf"],
            challenger_taskforce_test_metrics=diag["challenger_tf"],
            step7_gold_gate_passed=diag["gate2_passed"],
            step7_gold_metrics=diag["gold_overall"],
            step9_regression_gate_passed=diag["gate3_passed"],
            archived_checkpoint_path=diag["archived_path"],
            training_loss_curve=loss_curve,
        )
