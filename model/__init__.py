"""OpenLight Model Package.

Hosts model definitions, neural network weights, hyperparameters,
and runtime execution engines for assaying financial AI agents.
"""

from .architecture import (
    ExternalLLMAssayer,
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
    "sanitize_agent_reasoning",
    "sanitize_agent_turns",
    "check_simulation_validity",
    "compute_applicability_mask",
    "run_stage1_machine_checks",
    "detect_self_correction",
    "verify_quote_in_turns",
]
