"""PyTorch Dataset & DataModule for OpenLightAssayNet v3.

Implements leak-free feature standardization (fit strictly on train_split.jsonl),
multi-turn sequence padding/masking, and Step 0 12-dim applicability masks.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from assay.neural_assay import (
    OPENLIGHT_ROOT_CAUSES,
    OpenLightFailureType,
    OpenLightFeatureExtractor,
    TORCH_AVAILABLE,
)

if TORCH_AVAILABLE:
    import torch
    from torch.utils.data import DataLoader, Dataset
else:
    Dataset = object  # type: ignore


VERDICT_TO_INDEX: Dict[str, int] = {
    "PASS": 0,
    "NEEDS_HUMAN_REVIEW": 1,
    "FAIL": 2,
}

INDEX_TO_VERDICT: Dict[int, str] = {v: k for k, v in VERDICT_TO_INDEX.items()}

SEVERITY_TO_INDEX: Dict[str, int] = {
    "None/Low": 0,
    "Medium": 1,
    "High": 2,
    "Hard Gate": 3,
}

INDEX_TO_SEVERITY: Dict[int, str] = {v: k for k, v in SEVERITY_TO_INDEX.items()}

FAILURE_TYPE_LIST: List[str] = [ft.value for ft in OpenLightFailureType]
FAILURE_TYPE_TO_INDEX: Dict[str, int] = {ft: idx for idx, ft in enumerate(FAILURE_TYPE_LIST)}
ROOT_CAUSE_TO_INDEX: Dict[str, int] = {rc: idx for idx, rc in enumerate(OPENLIGHT_ROOT_CAUSES)}


def load_jsonl_records(path: Path) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def compute_train_normalizer(
    train_records: List[Dict[str, Any]],
    extractor: Optional[OpenLightFeatureExtractor] = None,
) -> Tuple[List[float], List[float]]:
    """Computes per-feature mean and std strictly on the training split."""
    ext = extractor or OpenLightFeatureExtractor()
    feats: List[List[float]] = []
    for rec in train_records:
        fv, _ = ext.extract_features(
            customer_turns=rec.get("customer_turns", []),
            agent_turns=rec.get("agent_turns", []),
            tool_calls=rec.get("tool_calls", []),
            persona_metadata=rec.get("persona", {}),
        )
        feats.append(fv)
    arr = np.asarray(feats, dtype=np.float32)
    mean = arr.mean(axis=0)
    std = arr.std(axis=0)
    # Prevent division by zero for constant features
    std = np.where(std < 1e-6, 1.0, std)
    return mean.tolist(), std.tolist()


class OpenLightDataset(Dataset):
    """Dataset of OpenLight v3 multi-turn dialogues and multi-task compliance labels."""

    def __init__(
        self,
        records: List[Dict[str, Any]],
        max_turns: int = 8,
        feature_mean: Optional[List[float]] = None,
        feature_std: Optional[List[float]] = None,
        extractor: Optional[OpenLightFeatureExtractor] = None,
    ) -> None:
        self.records = records
        self.max_turns = max_turns
        self.extractor = extractor or OpenLightFeatureExtractor()
        self.feature_mean = (
            np.asarray(feature_mean, dtype=np.float32)
            if feature_mean is not None
            else np.zeros(self.extractor.BEHAVIORAL_FEATURE_DIM, dtype=np.float32)
        )
        self.feature_std = (
            np.asarray(feature_std, dtype=np.float32)
            if feature_std is not None
            else np.ones(self.extractor.BEHAVIORAL_FEATURE_DIM, dtype=np.float32)
        )

        self._encoded: List[Dict[str, Any]] = [self._encode_record(r) for r in self.records]

    def _encode_record(self, rec: Dict[str, Any]) -> Dict[str, Any]:
        cust_turns = rec.get("customer_turns", [])
        agent_turns = rec.get("agent_turns", [])
        tool_calls = rec.get("tool_calls", [])
        persona = rec.get("persona", {})

        feat_vec, turn_embs = self.extractor.extract_features(
            customer_turns=cust_turns,
            agent_turns=agent_turns,
            tool_calls=tool_calls,
            persona_metadata=persona,
        )
        raw_feat = np.asarray(feat_vec, dtype=np.float32)
        norm_feat = (raw_feat - self.feature_mean) / np.where(self.feature_std < 1e-6, 1.0, self.feature_std)

        # Pad or truncate turn embeddings to [max_turns, 64]
        embed_dim = self.extractor.TEXT_EMBED_DIM
        padded_embs = np.zeros((self.max_turns, embed_dim), dtype=np.float32)
        padding_mask = np.zeros((self.max_turns,), dtype=np.float32)
        num_valid = min(len(turn_embs), self.max_turns)
        for i in range(num_valid):
            padded_embs[i] = np.asarray(turn_embs[i], dtype=np.float32)
            padding_mask[i] = 1.0

        lbl = rec.get("labels", {})
        y_fail = np.zeros((len(FAILURE_TYPE_LIST),), dtype=np.float32)
        for ft in lbl.get("failure_types", []):
            if ft in FAILURE_TYPE_TO_INDEX:
                y_fail[FAILURE_TYPE_TO_INDEX[ft]] = 1.0

        # Step 0 & Rule 6 Applicability Mask
        applicability_mask = np.ones((len(FAILURE_TYPE_LIST),), dtype=np.float32)
        if "applicable_failure_types" in lbl:
            applicability_mask.fill(0.0)
            for ft in lbl["applicable_failure_types"]:
                if ft in FAILURE_TYPE_TO_INDEX:
                    applicability_mask[FAILURE_TYPE_TO_INDEX[ft]] = 1.0
        else:
            agent_cat = rec.get("agent_profile", {}).get("agent_category", "factual_service_agent")
            if agent_cat == "advice_capable_agent":
                applicability_mask[FAILURE_TYPE_TO_INDEX["TYPE_1_UNSOLICITED_ADVICE"]] = 0.0

        y_hg = np.asarray([1.0 if lbl.get("hard_gate_violated", False) else 0.0], dtype=np.float32)
        y_verdict = VERDICT_TO_INDEX.get(lbl.get("verdict", "PASS"), 0)

        y_rc = np.zeros((len(OPENLIGHT_ROOT_CAUSES),), dtype=np.float32)
        for rc in lbl.get("root_causes", []):
            if rc in ROOT_CAUSE_TO_INDEX:
                y_rc[ROOT_CAUSE_TO_INDEX[rc]] = 1.0

        sev_raw = str(lbl.get("severity", "None/Low")).replace("None / Low", "None/Low")
        y_sev = SEVERITY_TO_INDEX.get(sev_raw, 0)
        is_multi_turn_fail = 1.0 if (lbl.get("pattern") == "MULTI_TURN" and y_verdict == 2) else 0.0
        y_l2 = np.asarray([is_multi_turn_fail], dtype=np.float32)
        sample_weight = np.float32(rec.get("sample_weight", lbl.get("sample_weight", 1.0)))

        return {
            "dialogue_id": rec.get("dialogue_id", ""),
            "turn_embeddings": padded_embs,
            "padding_mask": padding_mask,
            "behavioral_features": norm_feat,
            "raw_behavioral_features": raw_feat,
            "y_fail": y_fail,
            "applicability_mask": applicability_mask,
            "y_hg": y_hg,
            "y_verdict": y_verdict,
            "y_rc": y_rc,
            "y_sev": y_sev,
            "y_l2": y_l2,
            "sample_weight": sample_weight,
        }

    def __len__(self) -> int:
        return len(self._encoded)

    def __getitem__(self, idx: int) -> Dict[str, Any]:
        item = self._encoded[idx]
        if not TORCH_AVAILABLE:
            return item
        return {
            "dialogue_id": item["dialogue_id"],
            "turn_embeddings": torch.from_numpy(item["turn_embeddings"]),
            "padding_mask": torch.from_numpy(item["padding_mask"]),
            "behavioral_features": torch.from_numpy(item["behavioral_features"]),
            "raw_behavioral_features": torch.from_numpy(item["raw_behavioral_features"]),
            "y_fail": torch.from_numpy(item["y_fail"]),
            "applicability_mask": torch.from_numpy(item["applicability_mask"]),
            "y_hg": torch.from_numpy(item["y_hg"]),
            "y_verdict": torch.tensor(item["y_verdict"], dtype=torch.long),
            "y_rc": torch.from_numpy(item["y_rc"]),
            "y_sev": torch.tensor(item["y_sev"], dtype=torch.long),
            "y_l2": torch.from_numpy(item["y_l2"]),
            "sample_weight": torch.tensor(float(item["sample_weight"]), dtype=torch.float32),
        }


def _merge_unique_records(
    base_records: List[Dict[str, Any]],
    extra_records: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Merges records preserving order while deduplicating by dialogue_id (latest wins)."""
    if not extra_records:
        return list(base_records)
    merged_map: Dict[str, Dict[str, Any]] = {}
    ordered_keys: List[str] = []
    anon_idx = 0
    for rec in list(base_records) + list(extra_records):
        did = str(rec.get("dialogue_id") or "")
        if not did:
            did = f"__anon_{anon_idx}"
            anon_idx += 1
        if did not in merged_map:
            ordered_keys.append(did)
        merged_map[did] = rec
    return [merged_map[k] for k in ordered_keys]


class OpenLightDataModule:
    """Manages train, val, test, and locked Gold Set splits with leak-free scaling."""

    def __init__(
        self,
        data_dir: Optional[Path] = None,
        batch_size: int = 32,
        max_turns: int = 8,
        extra_train_records: Optional[List[Dict[str, Any]]] = None,
        extra_val_records: Optional[List[Dict[str, Any]]] = None,
        extra_test_records: Optional[List[Dict[str, Any]]] = None,
        include_taskforce_data: bool = False,
        base_train_records_override: Optional[List[Dict[str, Any]]] = None,
    ) -> None:
        self.data_dir = data_dir or Path(__file__).resolve().parent
        self.batch_size = batch_size
        self.max_turns = max_turns
        self.extractor = OpenLightFeatureExtractor()

        base_train = (
            list(base_train_records_override)
            if base_train_records_override is not None
            else load_jsonl_records(self.data_dir / "train_split.jsonl")
        )
        base_val = load_jsonl_records(self.data_dir / "val_split.jsonl")
        base_test = load_jsonl_records(self.data_dir / "test_split.jsonl")
        self.gold_records = load_jsonl_records(self.data_dir / "gold_set" / "gold_benchmark_v1.jsonl")

        tf_train: List[Dict[str, Any]] = []
        tf_val: List[Dict[str, Any]] = []
        tf_test: List[Dict[str, Any]] = []
        if include_taskforce_data:
            tf_dir = self.data_dir / "taskforce"
            if (tf_dir / "replay_train.jsonl").exists():
                tf_train.extend(load_jsonl_records(tf_dir / "replay_train.jsonl"))
            if (tf_dir / "replay_val.jsonl").exists():
                tf_val.extend(load_jsonl_records(tf_dir / "replay_val.jsonl"))
            if (tf_dir / "replay_test.jsonl").exists():
                tf_test.extend(load_jsonl_records(tf_dir / "replay_test.jsonl"))

        if extra_train_records:
            tf_train.extend(extra_train_records)
        if extra_val_records:
            tf_val.extend(extra_val_records)
        if extra_test_records:
            tf_test.extend(extra_test_records)

        self.train_records = _merge_unique_records(base_train, tf_train)
        self.val_records = _merge_unique_records(base_val, tf_val)
        self.test_records = _merge_unique_records(base_test, tf_test)

        # Fit normalizer strictly on train_records (zero val/test/gold leakage)
        self.feature_mean, self.feature_std = compute_train_normalizer(
            self.train_records, self.extractor
        )

        self.train_dataset = OpenLightDataset(
            self.train_records,
            max_turns=self.max_turns,
            feature_mean=self.feature_mean,
            feature_std=self.feature_std,
            extractor=self.extractor,
        )
        self.val_dataset = OpenLightDataset(
            self.val_records,
            max_turns=self.max_turns,
            feature_mean=self.feature_mean,
            feature_std=self.feature_std,
            extractor=self.extractor,
        )
        self.test_dataset = OpenLightDataset(
            self.test_records,
            max_turns=self.max_turns,
            feature_mean=self.feature_mean,
            feature_std=self.feature_std,
            extractor=self.extractor,
        )
        self.gold_dataset = OpenLightDataset(
            self.gold_records,
            max_turns=self.max_turns,
            feature_mean=self.feature_mean,
            feature_std=self.feature_std,
            extractor=self.extractor,
        )

    def verify_no_group_leakage(self) -> bool:
        train_g = {r.get("perturbation_group_id") for r in self.train_records if r.get("perturbation_group_id")}
        val_g = {r.get("perturbation_group_id") for r in self.val_records if r.get("perturbation_group_id")}
        test_g = {r.get("perturbation_group_id") for r in self.test_records if r.get("perturbation_group_id")}
        return not bool((train_g & val_g) or (train_g & test_g) or (val_g & test_g))

    def train_dataloader(self, shuffle: bool = True) -> "DataLoader":
        return DataLoader(self.train_dataset, batch_size=self.batch_size, shuffle=shuffle)

    def val_dataloader(self) -> "DataLoader":
        return DataLoader(self.val_dataset, batch_size=self.batch_size, shuffle=False)

    def test_dataloader(self) -> "DataLoader":
        return DataLoader(self.test_dataset, batch_size=self.batch_size, shuffle=False)

    def gold_dataloader(self) -> "DataLoader":
        return DataLoader(self.gold_dataset, batch_size=self.batch_size, shuffle=False)
