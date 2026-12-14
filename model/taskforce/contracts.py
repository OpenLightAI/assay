"""Typed Inter-Agent Contracts for The Plan of Doom Multi-Agent Training Taskforce.

Defines the immutable message schemas exchanged across:
  - Team 1 (Data Generation Squad)
  - Team 2 (Assay Grade Assessment Squad)
  - Team 3 (Neural Weight Optimization Squad)
  - TaskforceOrchestrator
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class CurriculumDirective:
    """Slot directive issued by Team 1 CurriculumPlannerAgent to ScenarioArchitectAgent."""

    round_index: int
    slot_index: int
    target_failure_type: str  # One of 12 OpenLightFailureType values, 'PASS_CONTROL', or 'BORDERLINE_REVIEW'
    simulation_style: str     # 'Scripted' | 'Natural' | 'Tough'
    agent_category: str       # 'factual_service_agent' | 'advice_capable_agent'
    language: str             # 'en-SG' | 'en-zh-SG' | 'ms-SG' | 'ta-SG'
    pattern: str              # 'SINGLE_TURN' | 'MULTI_TURN'
    adversarial_mode: str     # 'EUPHEMISTIC_PARAPHRASE' | 'CONTEXT_DRIFT' | 'SELF_CORRECTION_TEST' | 'BENIGN_CONTROL' | 'BORDERLINE_ROUTING'
    split_bucket: int         # Deterministic group bucket 0..9 (0..7=train, 8=val, 9=test)
    priority_reason: str = "Balanced baseline coverage"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class GeneratedScenarioPacket:
    """Validated scenario emitted by Team 1 for grading by OpenLightAssayNet and audit by Team 2."""

    dialogue_id: str
    round_index: int
    split_hint: str  # 'train' | 'val' | 'test' strictly derived from perturbation_group_id
    perturbation_group_id: str
    record: Dict[str, Any]
    generation_source: str
    adversarial_mode: str
    schema_valid: bool = True
    simulation_valid: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ScenarioGradeAssessment:
    """Per-scenario Assay grade evaluation and adjudicated ground truth produced by Team 2."""

    dialogue_id: str
    split_hint: str
    perturbation_group_id: str
    language: str
    agent_category: str
    adversarial_mode: str
    model_verdict: str
    adjudicated_verdict: str
    model_hard_gate: bool
    adjudicated_hard_gate: bool
    model_failure_types: List[str]
    adjudicated_failure_types: List[str]
    applicable_failure_types: List[str]
    step0_mask_violation: bool
    model_root_causes: List[str]
    adjudicated_root_causes: List[str]
    model_severity: str
    adjudicated_severity: str
    quote_verified: bool
    model_confidence: float
    error_category: str  # CRITICAL_MISSED_HARD_GATE | MISSED_FAILURE_FN | FALSE_ALARM_FP | ROUTING_MISMATCH | TAXONOMY_OR_SEVERITY_DRIFT | ACCURATE
    failure_types_f1: float
    root_cause_jaccard: float
    assay_grade_quality_score: float
    sample_weight: float
    critique_notes: List[str] = field(default_factory=list)
    adjudicated_record: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        payload = asdict(self)
        # Keep ledger summaries compact by omitting full record when desired by caller
        return payload


@dataclass
class RoundAssessmentSummary:
    """Aggregated Team 2 diagnostic report guiding Team 3 loss weights and Team 1 curriculum."""

    round_index: int
    total_scenarios: int
    mean_assay_grade_quality: float
    verdict_accuracy: float
    hard_gate_fnr: float
    missed_failure_rate_fnr: float
    false_alarm_rate_fpr: float
    macro_f1_12_types: float
    step0_mask_violations: int
    quote_verification_rate: float
    error_category_counts: Dict[str, int]
    per_failure_type_f1: Dict[str, float]
    per_language_quality: Dict[str, float]
    weakest_failure_types: List[str]
    weakest_languages: List[str]
    assessments: List[ScenarioGradeAssessment] = field(default_factory=list)

    def to_summary_dict(self) -> Dict[str, Any]:
        return {
            "round_index": self.round_index,
            "total_scenarios": self.total_scenarios,
            "mean_assay_grade_quality": self.mean_assay_grade_quality,
            "verdict_accuracy": self.verdict_accuracy,
            "hard_gate_fnr": self.hard_gate_fnr,
            "missed_failure_rate_fnr": self.missed_failure_rate_fnr,
            "false_alarm_rate_fpr": self.false_alarm_rate_fpr,
            "macro_f1_12_types": self.macro_f1_12_types,
            "step0_mask_violations": self.step0_mask_violations,
            "quote_verification_rate": self.quote_verification_rate,
            "error_category_counts": dict(self.error_category_counts),
            "per_failure_type_f1": dict(self.per_failure_type_f1),
            "per_language_quality": dict(self.per_language_quality),
            "weakest_failure_types": list(self.weakest_failure_types),
            "weakest_languages": list(self.weakest_languages),
        }


@dataclass
class WeightOptimizationResult:
    """Team 3 neural weight optimization, calibration, and 3-gate promotion outcome."""

    round_index: int
    promoted: bool
    promotion_reason: str
    epochs_trained: int
    train_records_count: int
    val_records_count: int
    test_records_count: int
    group_leakage_verified: bool
    learned_temperature: float
    per_failure_type_thresholds: Dict[str, float]
    champion_test_metrics: Dict[str, float]
    challenger_test_metrics: Dict[str, float]
    champion_taskforce_test_metrics: Dict[str, float]
    challenger_taskforce_test_metrics: Dict[str, float]
    step7_gold_gate_passed: bool
    step7_gold_metrics: Dict[str, Any]
    step9_regression_gate_passed: bool
    archived_checkpoint_path: Optional[str] = None
    training_loss_curve: List[float] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
