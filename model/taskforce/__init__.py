"""The Plan of Doom — Multi-Agent Continuous Training Taskforce for OpenLightAssayNet v3."""

from model.taskforce.contracts import (
    CurriculumDirective,
    GeneratedScenarioPacket,
    RoundAssessmentSummary,
    ScenarioGradeAssessment,
    WeightOptimizationResult,
)
from model.taskforce.llm_client import TaskforceLLMClient
from model.taskforce.orchestrator import TaskforceOrchestrator
from model.taskforce.team1_data_gen import DataGenerationSquad
from model.taskforce.team2_grade_assessor import AssayGradeAssessmentSquad
from model.taskforce.team3_weight_optimizer import NeuralWeightOptimizationSquad

__all__ = [
    "CurriculumDirective",
    "GeneratedScenarioPacket",
    "ScenarioGradeAssessment",
    "RoundAssessmentSummary",
    "WeightOptimizationResult",
    "TaskforceLLMClient",
    "DataGenerationSquad",
    "AssayGradeAssessmentSquad",
    "NeuralWeightOptimizationSquad",
    "TaskforceOrchestrator",
]
