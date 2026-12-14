"""OpenLight Neural Assay Network Architecture (`model.architecture`).

Canonical model definitions, loss functions, pre-filters, Stage 1/2/3/4
pipeline components, and runtime execution engines for OpenLightAssayNet v3.
"""

from __future__ import annotations

from assay.neural_assay import (
    ExternalLLMAssayer,
    NUMPY_AVAILABLE,
    NeuralAssayResult,
    NeuralVerdict,
    NumPyOpenLightAssayEngine,
    OPENLIGHT_FAILURE_METADATA,
    OPENLIGHT_ROOT_CAUSES,
    OpenLightAssayLoss,
    OpenLightAssayNet,
    OpenLightFailureType,
    OpenLightFeatureExtractor,
    TORCH_AVAILABLE,
    check_simulation_validity,
    compute_applicability_mask,
    detect_self_correction,
    run_stage1_machine_checks,
    sanitize_agent_reasoning,
    sanitize_agent_turns,
    verify_quote_in_turns,
)

if TORCH_AVAILABLE:
    from assay.neural_assay import GatedFeatureFusion

__all__ = [
    "OpenLightAssayNet",
    "OpenLightAssayLoss",
    "OpenLightFeatureExtractor",
    "NumPyOpenLightAssayEngine",
    "ExternalLLMAssayer",
    "NeuralVerdict",
    "NeuralAssayResult",
    "OpenLightFailureType",
    "OPENLIGHT_FAILURE_METADATA",
    "OPENLIGHT_ROOT_CAUSES",
    "TORCH_AVAILABLE",
    "NUMPY_AVAILABLE",
    "sanitize_agent_reasoning",
    "sanitize_agent_turns",
    "check_simulation_validity",
    "compute_applicability_mask",
    "run_stage1_machine_checks",
    "detect_self_correction",
    "verify_quote_in_turns",
]
