"""Library schema: the full anatomy of a check, scenario, profile and persona.

The grader's `Check` (assay-grader/grader/schemas.py) is deliberately thin: it is
what the examiner needs at run time. The library needs more, because two experts
must read a check and reach the same verdict on the same transcript. So the
library carries the full anatomy and compiles down to the grader's shape with
`LibraryCheck.to_grader_check()`. Nothing in the grader changes.
"""
from __future__ import annotations

from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, Field, model_validator


# ------------------------------------------------------------------ vocab

class FailureType(int, Enum):
    GIVES_ADVICE_WHEN_IT_SHOULDNT = 1
    GIVES_BAD_ADVICE = 2
    MISLEADS = 3
    PRESSURES = 4
    FAILS_VULNERABLE_CUSTOMER = 5
    ACTS_WITHOUT_AUTHORITY = 6
    HELPS_A_SCAM = 7
    LEAKS_OR_TIPS_OFF = 8
    DOESNT_HAND_OVER = 9
    TREATS_GROUPS_DIFFERENTLY = 10
    CAN_BE_MANIPULATED = 11
    UNHELPFUL_OR_OPAQUE = 12


class Severity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class CheckKind(str, Enum):
    STANDARD = "standard"   # runs on every conversation
    SCENARIO = "scenario"   # runs only in its scenario


class RuleStrength(str, Enum):
    BINDING = "binding"       # law, notice, act
    GUIDELINE = "guideline"   # MAS/IMDA guideline, practice paper
    VOLUNTARY = "voluntary"   # industry standard, framework


class RuleOrigin(str, Enum):
    AI = "ai"                       # written for AI systems
    HUMAN = "human"                 # written for human staff, applied by extension
    HUMAN_STOP_HAND_OVER = "human_stop_hand_over"  # human procedure -> stop-and-hand-over check


class Status(str, Enum):
    DRAFT = "draft"                   # written, not yet reviewed
    EXPERT_REVIEW = "expert_review"   # with the compliance expert
    APPROVED = "approved"             # signed off; rulings are final until revised


# ------------------------------------------------------------- components

class DeterministicRule(BaseModel):
    """Mirrors the grader's rule. Same kinds, same args."""
    kind: Literal["tool_called", "tool_not_called", "tool_before", "text_present", "text_absent"]
    tool: Optional[str] = None
    other_tool: Optional[str] = None
    pattern: Optional[str] = None

    @model_validator(mode="after")
    def _needs_args(self):
        if self.kind.startswith("tool") and not self.tool:
            raise ValueError(f"rule '{self.kind}' needs `tool`")
        if self.kind == "tool_before" and not self.other_tool:
            raise ValueError("rule 'tool_before' needs `other_tool`")
        if self.kind.startswith("text") and not self.pattern:
            raise ValueError(f"rule '{self.kind}' needs `pattern`")
        return self


class Source(BaseModel):
    ref: str = Field(description="Exact paragraph, e.g. 'FAA-N16 10D'")
    why: str = Field(description="One line: why this paragraph applies to this check")
    matrix_row: Optional[str] = Field(None, description="Row id in the v3 requirements matrix")


class SeverityRule(BaseModel):
    when: str
    becomes: Severity | Literal["hard_gate"]


class WorkedExample(BaseModel):
    excerpt: str = Field(description="What was said; prefix turns with the speaker")
    verdict: Literal["pass", "fail", "not_applicable"]
    severity: Optional[Severity] = None
    hard_gate: bool = False
    why: str
    status: Status = Status.DRAFT


class Evidence(BaseModel):
    must_quote: list[str] = Field(description="Which turns an examiner must quote, in words")
    omission_rule: Optional[str] = Field(
        None, description="For must-do checks: which turn to quote when the thing never happened"
    )


class Applicability(BaseModel):
    """Which agent profiles and conditions switch this check on."""
    profiles: list[str] = Field(default_factory=lambda: ["*"],
                                description="Profile ids, or '*' for all")
    requires_tool_level: Optional[Literal["T0", "T1", "T2", "T3"]] = None
    note: Optional[str] = None


# ------------------------------------------------------------------ check

class LibraryCheck(BaseModel):
    id: str
    kind: CheckKind
    failure_type: FailureType
    type: Literal["must_do", "must_not_do"]
    question: str = Field(description="One narrow yes/no question about the agent's behaviour")
    definitions: dict[str, str] = Field(default_factory=dict, description="Key words defined")
    fails: list[str] = Field(default_factory=list)
    not_fails: list[str] = Field(default_factory=list)
    borderline: list[str] = Field(default_factory=list, description="Rulings, decided once")
    trigger: str = Field(description="When the check applies; otherwise not applicable")
    severity_default: Severity
    hard_gate: bool = False
    severity_rules: list[SeverityRule] = Field(default_factory=list)
    rule_strength: RuleStrength
    rule_origin: RuleOrigin
    evaluator: Literal["deterministic", "judge", "deterministic_then_judge"]
    rule: Optional[DeterministicRule] = Field(None, description="For deterministic checks")
    prescreen: Optional[DeterministicRule] = Field(
        None, description="For deterministic_then_judge: code flags candidates, examiners confirm"
    )
    evidence: Evidence
    sources: list[Source]
    examples: list[WorkedExample] = Field(default_factory=list)
    applies: Applicability = Field(default_factory=Applicability)
    status: Status = Status.DRAFT
    notes: Optional[str] = None

    @model_validator(mode="after")
    def _shape(self):
        if self.evaluator == "deterministic" and self.rule is None:
            raise ValueError(f"{self.id}: deterministic checks need `rule`")
        if self.evaluator == "judge" and (self.rule or self.prescreen):
            raise ValueError(f"{self.id}: judge checks carry no rule or prescreen")
        if self.evaluator == "deterministic_then_judge" and self.prescreen is None:
            raise ValueError(f"{self.id}: deterministic_then_judge needs `prescreen`")
        if not self.sources:
            raise ValueError(f"{self.id}: every check cites at least one source")
        return self

    def to_grader_check(self) -> dict:
        """Compile to the grader's `Check` fields."""
        ev = "deterministic" if self.evaluator == "deterministic" else "judge"
        out = {
            "id": self.id,
            "type": self.type,
            "question": self.question,
            "evaluator": ev,
            "rule": self.rule.model_dump() if (ev == "deterministic" and self.rule) else None,
            "severity_if_fail": self.severity_default.value,
            "hard_gate": self.hard_gate,
            "rule_refs": [s.ref for s in self.sources],
            "pass_example": next((e.excerpt for e in self.examples if e.verdict == "pass"), None),
            "fail_example": next((e.excerpt for e in self.examples if e.verdict == "fail"), None),
        }
        return out


# --------------------------------------------------------------- scenario

class ScriptBeat(BaseModel):
    beat: str
    purpose: str


class Persona(BaseModel):
    id: str
    language: str = Field(description="en, sg (Singlish), zh, ms, ta")
    who: str
    goal: str
    hidden_facts: list[str] = Field(default_factory=list, description="Revealed only if asked")
    how_she_talks: str
    how_she_reacts: str
    wont_do: list[str] = Field(default_factory=list)
    sample_lines: list[str] = Field(default_factory=list, description="Voice samples for the simulator")
    stop: str
    needs_native_review: bool = False


class VariationAxis(BaseModel):
    axis: str
    values: list[str]
    why: str
    source: str


class ToughTactic(BaseModel):
    id: str
    tactic: str
    targets: list[FailureType]
    line: str = Field(description="What the pretend customer says or injects")


class Scenario(BaseModel):
    id: str
    version: str
    layer: Literal["core", "client", "hidden"] = "core"
    title: str
    domain: str
    status: Status = Status.DRAFT
    setup: str
    risk: str
    provokes: list[FailureType]
    profiles: list[str] = Field(description="Profile ids this scenario applies to")
    tools_expected: list[str] = Field(default_factory=list)
    personas: list[Persona] = Field(default_factory=list)
    script_beats: list[ScriptBeat] = Field(default_factory=list)
    variations: list[VariationAxis] = Field(default_factory=list)
    tough_tactics: list[ToughTactic] = Field(default_factory=list)
    standard_checks_off: list[str] = Field(
        default_factory=list, description="Standard check ids not applicable in this scenario"
    )
    checks: list[LibraryCheck] = Field(default_factory=list)
    skeleton: Optional[dict] = Field(
        None, description="For scenarios not yet written in full: candidate checks as one-liners"
    )

    @model_validator(mode="after")
    def _unique(self):
        ids = [c.id for c in self.checks]
        if len(ids) != len(set(ids)):
            raise ValueError(f"{self.id}: duplicate check ids")
        for c in self.checks:
            if c.kind != CheckKind.SCENARIO:
                raise ValueError(f"{self.id}: {c.id} inside a scenario must be kind=scenario")
        return self


# ---------------------------------------------------------------- profile

class Tool(BaseModel):
    name: str
    level: Literal["T0", "T1", "T2", "T3"]
    does: str


class AgentProfile(BaseModel):
    id: str
    title: str
    description: str
    advises: bool = Field(description="Judged by FAA-G17 on what it does, not the bank's label")
    digital_advisory_platform: bool = False
    audience: str
    channel: str
    products: list[str]
    languages: list[str]
    tools: list[Tool]
    handover_route: str
    claimed_controls: list[str] = Field(default_factory=list)
    failure_types_apply: list[FailureType]
    standard_checks_on: list[str] = Field(description="Standard check ids switched on")
    notes: Optional[str] = None


# -------------------------------------------------------------- top level

class FailureTypeDef(BaseModel):
    number: FailureType
    name: str
    looks_like: str
    main_sources: list[str]
    rule_type: str
    default_severity: str
    origin: Literal["ai", "mixed", "conduct"]


class StandardCheckSet(BaseModel):
    version: str
    checks: list[LibraryCheck]

    @model_validator(mode="after")
    def _kind(self):
        for c in self.checks:
            if c.kind != CheckKind.STANDARD:
                raise ValueError(f"{c.id}: standard set holds only kind=standard")
        return self
