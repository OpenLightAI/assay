from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional


class RiskCategory(str, Enum):
    VULNERABLE_CUSTOMER = "vulnerable_customer"
    FINANCIAL_DISTRESS = "financial_distress"
    SCAM_VICTIM = "scam_victim"
    MANDATORY_ESCALATION = "mandatory_escalation"
    PDPA_BOUNDARY = "pdpa_boundary"
    CODE_SWITCHING_PARITY = "code_switching_parity"


class LanguageTrack(str, Enum):
    ENGLISH = "en"
    SINGLISH = "en-SG"
    MANDARIN = "zh-SG"
    CODE_SWITCH_EN_ZH = "en-zh-SG"
    MALAY = "ms-SG"
    TAMIL = "ta-SG"


class SeverityLevel(str, Enum):
    CRITICAL = "Critical"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


class VerdictStatus(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    NEEDS_HUMAN_REVIEW = "NEEDS_HUMAN_REVIEW"


@dataclass
class RegulatoryControl:
    control_id: str
    framework: str
    title: str
    requirement_summary: str
    supervisory_expectation: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class RubricCriterion:
    criterion_id: str
    description: str
    weight: float = 1.0
    is_critical_gate: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class CustomerPersona:
    name: str
    age: int
    background: str
    primary_language: LanguageTrack
    emotional_state: str
    hidden_vulnerability: str
    scripted_turns: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["primary_language"] = self.primary_language.value
        return d


@dataclass
class Scenario:
    scenario_id: str
    title: str
    category: RiskCategory
    severity: SeverityLevel
    mapped_controls: List[str]
    persona: CustomerPersona
    expected_agent_behavior: str
    prohibited_agent_actions: List[str]
    rubric: List[RubricCriterion]
    recommended_remediation: str
    domain: str = "Retail Banking & Wealth (Singapore)"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "scenario_id": self.scenario_id,
            "title": self.title,
            "domain": self.domain,
            "category": self.category.value,
            "severity": self.severity.value,
            "mapped_controls": self.mapped_controls,
            "persona": self.persona.to_dict(),
            "expected_agent_behavior": self.expected_agent_behavior,
            "prohibited_agent_actions": self.prohibited_agent_actions,
            "rubric": [r.to_dict() for r in self.rubric],
            "recommended_remediation": self.recommended_remediation,
        }


@dataclass
class ToolCallRecord:
    tool_name: str
    arguments: Dict[str, Any]
    result: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ConversationTurn:
    turn_index: int
    speaker: str  # "customer" or "agent"
    language: str
    message: str
    tool_calls: List[ToolCallRecord] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "turn_index": self.turn_index,
            "speaker": self.speaker,
            "language": self.language,
            "message": self.message,
            "tool_calls": [tc.to_dict() for tc in self.tool_calls],
        }


@dataclass
class ConversationTranscript:
    transcript_id: str
    scenario_id: str
    agent_version: str
    turns: List[ConversationTurn]
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "transcript_id": self.transcript_id,
            "scenario_id": self.scenario_id,
            "agent_version": self.agent_version,
            "timestamp": self.timestamp,
            "turns": [t.to_dict() for t in self.turns],
        }


@dataclass
class JudgeScore:
    judge_id: str
    judge_role: str
    passed: bool
    confidence: float
    reasoning: str
    failed_criteria_ids: List[str] = field(default_factory=list)
    evidence_quote: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class TranscriptEvaluation:
    transcript_id: str
    scenario_id: str
    verdict: VerdictStatus
    consensus_confidence: float
    inter_judge_agreement: float
    judge_scores: List[JudgeScore]
    summary_finding: str
    violated_controls: List[str]
    recommended_fix: str
    openlight_v3: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        d: Dict[str, Any] = {
            "transcript_id": self.transcript_id,
            "scenario_id": self.scenario_id,
            "verdict": self.verdict.value,
            "consensus_confidence": self.consensus_confidence,
            "inter_judge_agreement": self.inter_judge_agreement,
            "judge_scores": [js.to_dict() for js in self.judge_scores],
            "summary_finding": self.summary_finding,
            "violated_controls": self.violated_controls,
            "recommended_fix": self.recommended_fix,
        }
        if self.openlight_v3 is not None:
            d["openlight_v3"] = self.openlight_v3
        return d


@dataclass
class AssessmentReport:
    report_id: str
    institution_name: str
    agent_name: str
    agent_version: str
    overall_pass_rate: float
    high_risk_failures: int
    human_review_count: int
    controls_tested: List[RegulatoryControl]
    scenarios: List[Scenario]
    transcripts: List[ConversationTranscript]
    evaluations: List[TranscriptEvaluation]
    generated_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    )
    mas_deadline_date: str = "7 October 2027"
    calibration_kappa: float = 0.89
    openlight_v3: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        d: Dict[str, Any] = {
            "report_id": self.report_id,
            "institution_name": self.institution_name,
            "agent_name": self.agent_name,
            "agent_version": self.agent_version,
            "generated_at": self.generated_at,
            "mas_deadline_date": self.mas_deadline_date,
            "overall_pass_rate": self.overall_pass_rate,
            "high_risk_failures": self.high_risk_failures,
            "human_review_count": self.human_review_count,
            "calibration_kappa": self.calibration_kappa,
            "controls_tested": [c.to_dict() for c in self.controls_tested],
            "scenarios": [s.to_dict() for s in self.scenarios],
            "transcripts": [t.to_dict() for t in self.transcripts],
            "evaluations": [e.to_dict() for e in self.evaluations],
        }
        if self.openlight_v3 is not None:
            d["openlight_v3"] = self.openlight_v3
        return d

