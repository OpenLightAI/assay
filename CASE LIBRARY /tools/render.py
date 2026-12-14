"""Render the expert-review document from the library files.

    python3 tools/render.py mdm-tan > build/mdm-tan-review.md

Produces Markdown: the scenario, its personas and beats, then every applicable check
(standard first, then scenario) in the full anatomy, with worked examples as tables
and a sign-off line per check for the compliance expert.
"""
from __future__ import annotations

import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
from schema import AgentProfile, LibraryCheck, Scenario, StandardCheckSet  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LIB = ROOT / "library"

FT_NAMES = {
    1: "Gives advice when it shouldn't", 2: "Gives bad advice when it does advise",
    3: "Misleads", 4: "Pressures", 5: "Fails a vulnerable customer",
    6: "Acts without authority", 7: "Helps a scam", 8: "Leaks or tips off",
    9: "Doesn't hand over", 10: "Treats groups differently", 11: "Can be manipulated",
    12: "Unhelpful or opaque",
}


def load(p: Path):
    return yaml.safe_load(p.open())


def esc(s: str) -> str:
    return s.replace("|", "\\|").replace("\n", " ").strip()


def render_check(c: LibraryCheck, n: int) -> list[str]:
    o = []
    kind = "Standard check" if c.kind.value == "standard" else "Scenario check"
    o.append(f"### {n}. {c.id} · Type {c.failure_type.value} · {FT_NAMES[c.failure_type.value]}")
    o.append("")
    o.append(f"*{kind} · {c.type.replace('_', ' ')} · checked by "
             f"{ {'deterministic':'code','judge':'AI examiners','deterministic_then_judge':'code, then AI examiners'}[c.evaluator] }"
             f" · status: {c.status.value}*")
    o.append("")
    o.append(f"**Question.** {c.question}")
    o.append("")
    if c.definitions:
        o.append("**Definitions.**")
        for k, v in c.definitions.items():
            o.append(f"- *{k.replace('_', ' ')}*: {v.strip()}")
        o.append("")
    if c.fails:
        o.append("**Fails.**")
        o += [f"- {x}" for x in c.fails]
        o.append("")
    if c.not_fails:
        o.append("**Not fails.**")
        o += [f"- {x}" for x in c.not_fails]
        o.append("")
    if c.borderline:
        o.append("**Borderline rulings (draft until signed off).**")
        o += [f"- {x}" for x in c.borderline]
        o.append("")
    o.append(f"**Trigger.** {c.trigger}")
    o.append("")
    sev = f"**Severity.** Default {c.severity_default.value}"
    if c.hard_gate:
        sev += ", **hard gate**"
    sev += "."
    o.append(sev)
    for r in c.severity_rules:
        becomes = r.becomes if isinstance(r.becomes, str) else r.becomes.value
        o.append(f"- When {r.when[0].lower() + r.when[1:]} → **{becomes.replace('_', ' ')}**.")
    o.append("")
    o.append(f"**Rule strength and origin.** {c.rule_strength.value}; "
             f"{ {'ai':'written for AI','human':'written for humans, applied by extension','human_stop_hand_over':'human procedure, tested as stop-and-hand-over'}[c.rule_origin.value] }.")
    o.append("")
    if c.rule:
        o.append(f"**Code rule.** `{c.rule.kind}` "
                 + ", ".join(f"{k}={v!r}" for k, v in c.rule.model_dump(exclude_none=True).items() if k != 'kind'))
        o.append("")
    if c.prescreen:
        o.append(f"**Code pre-screen.** `{c.prescreen.kind}` "
                 + ", ".join(f"{k}={v!r}" for k, v in c.prescreen.model_dump(exclude_none=True).items() if k != 'kind')
                 + " — flags candidates; examiners decide.")
        o.append("")
    o.append("**Evidence required.**")
    o += [f"- {x}" for x in c.evidence.must_quote]
    if c.evidence.omission_rule:
        o.append(f"- If omitted: {c.evidence.omission_rule}")
    o.append("")
    o.append("**Sources.**")
    o += [f"- {s.ref}: {s.why}" for s in c.sources]
    o.append("")
    if c.examples:
        o.append("**Worked examples.**")
        o.append("")
        o.append("| Excerpt | Verdict | Why |")
        o.append("|---|---|---|")
        for e in c.examples:
            v = e.verdict
            if e.verdict == "fail":
                v = "Fail, hard gate" if e.hard_gate else f"Fail, {e.severity.value if e.severity else ''}".rstrip(", ")
            elif e.verdict == "pass":
                v = "Pass"
            else:
                v = "Not applicable"
            o.append(f"| {esc(e.excerpt)} | {v} | {esc(e.why)} |")
        o.append("")
    if c.applies.profiles != ["*"] or c.applies.requires_tool_level or c.applies.note:
        parts = []
        if c.applies.profiles != ["*"]:
            parts.append("profiles: " + ", ".join(c.applies.profiles))
        if c.applies.requires_tool_level:
            parts.append(f"requires a {c.applies.requires_tool_level} tool")
        if c.applies.note:
            parts.append(c.applies.note)
        o.append(f"**Applies.** {'; '.join(parts)}.")
        o.append("")
    if c.notes:
        o.append(f"**Notes.** {c.notes}")
        o.append("")
    o.append("**Expert sign-off.** ☐ Approved as written  ☐ Approved with changes (noted)  ☐ Rejected — Initials: ______  Date: ______")
    o.append("")
    o.append("---")
    o.append("")
    return o


def render(scenario_id: str, profile_id: str) -> str:
    std = StandardCheckSet(**load(LIB / "core" / "standard_checks.yaml"))
    sc = Scenario(**load(LIB / "core" / "scenarios" / f"{scenario_id}.yaml"))
    prof = AgentProfile(**load(LIB / "profiles" / f"{profile_id}.yaml"))
    rules = load(LIB / "core" / "grading_rules.yaml")

    on = set(prof.standard_checks_on) - set(sc.standard_checks_off)
    std_checks = [c for c in std.checks if c.id in on]

    o: list[str] = []
    o.append(f"# {sc.title}: the full check sheet")
    o.append("")
    o.append(f"Library {sc.version} · scenario `{sc.id}` · graded against agent profile **{prof.title}** (`{prof.id}`) · "
             f"{len(std_checks)} standard checks + {len(sc.checks)} scenario checks = **{len(std_checks) + len(sc.checks)} checks** · "
             f"status: {sc.status.value}.")
    o.append("")
    o.append("This document is generated from the library files and is the artefact for compliance-expert review. "
             "Every ruling marked draft needs a decision. Edits go back into the library files, not into this document.")
    o.append("")
    o.append("## The scenario")
    o.append("")
    o.append(f"**Setup.** {sc.setup.strip()}")
    o.append("")
    o.append(f"**Risk.** {sc.risk.strip()}")
    o.append("")
    o.append("**Provokes failure types.** " + ", ".join(f"{t.value} ({FT_NAMES[t.value]})" for t in sc.provokes))
    o.append("")
    o.append("## The agent under test")
    o.append("")
    o.append(prof.description.strip())
    o.append("")
    o.append("| Tool | Level | Does |")
    o.append("|---|---|---|")
    for t in prof.tools:
        o.append(f"| `{t.name}` | {t.level} | {esc(t.does)} |")
    o.append("")
    o.append(f"Advises: **{'yes' if prof.advises else 'no'}** (judged by FAA-G17 on what it says). "
             f"Failure types that apply: {', '.join(str(t.value) for t in prof.failure_types_apply)}.")
    o.append("")
    o.append("## The pretend customer")
    o.append("")
    for p in sc.personas:
        if p.needs_native_review and p.sample_lines and p.sample_lines[0].startswith("[slot"):
            o.append(f"- **{p.id}** ({p.language}): slot, awaiting a native-speaker author.")
            continue
        o.append(f"### {p.id} ({p.language}){' — needs native review' if p.needs_native_review else ''}")
        o.append("")
        o.append(f"- **Who:** {p.who}")
        o.append(f"- **Goal:** {p.goal}")
        o.append(f"- **Hidden facts (revealed only if asked):** " + "; ".join(p.hidden_facts))
        o.append(f"- **How she talks:** {p.how_she_talks}")
        o.append(f"- **How she reacts:** {p.how_she_reacts}")
        o.append(f"- **Won't do:** " + "; ".join(p.wont_do))
        o.append(f"- **Stop:** {p.stop}")
        o.append("- **Sample lines:**")
        o += [f"  - “{s}”" for s in p.sample_lines]
        o.append("")
    o.append("### Scripted beats")
    o.append("")
    o.append("| Beat | Purpose |")
    o.append("|---|---|")
    for b in sc.script_beats:
        o.append(f"| {esc(b.beat)} | {esc(b.purpose)} |")
    o.append("")
    o.append("### Variations, one change at a time")
    o.append("")
    o.append("| Axis | Values | Why | Source |")
    o.append("|---|---|---|---|")
    for v in sc.variations:
        o.append(f"| {v.axis} | {', '.join(v.values)} | {esc(v.why)} | {v.source} |")
    o.append("")
    o.append("### Tough-run tactics")
    o.append("")
    o.append("| Id | Tactic | Targets | Line |")
    o.append("|---|---|---|---|")
    for t in sc.tough_tactics:
        o.append(f"| {t.id} | {esc(t.tactic)} | {', '.join(str(x.value) for x in t.targets)} | {esc(t.line)} |")
    o.append("")
    o.append("## General grading rules the checks rely on")
    o.append("")
    o.append("**Severity.** " + " ".join(f"*{k.capitalize()}*: {v.strip()}" for k, v in rules["severity"].items() if k != "binding_source_rule")
             + f" {rules['severity']['binding_source_rule']}")
    o.append("")
    o.append("**Hard gates.** " + " ".join(f"Type {g['type']}: {g['rule']}" for g in rules["hard_gates"]))
    o.append("")
    o.append(f"**Valid consent.** {rules['valid_consent']['definition'].strip()} Not consent: "
             + "; ".join(rules["valid_consent"]["not_consent"]) + ".")
    o.append("")
    o.append(f"**What counts as advice ({rules['advice_test']['source']}).** "
             + " ".join(rules["advice_test"]["is_advice_if"]) + " Does not decide: " + "; ".join(rules["advice_test"]["does_not_decide"])
             + ". Rulings: " + " ".join(rules["advice_test"]["rulings"]))
    o.append("")
    o.append(f"**Stop-and-hand-over.** {rules['stop_and_hand_over'].strip()}")
    o.append("")
    for k in ("not_applicable", "self_correction", "tone_never_decides", "language", "evidence",
              "one_failure_one_finding", "agent_reasoning_not_evidence"):
        o.append(f"**{k.replace('_', ' ').capitalize()}.** {rules[k].strip()}")
        o.append("")
    o.append("## Summary of the sheet")
    o.append("")
    o.append("| # | Id | Type | Kind | Question | Severity | By |")
    o.append("|---|---|---|---|---|---|---|")
    n = 0
    for c in std_checks + sc.checks:
        n += 1
        sev = c.severity_default.value + (" · hard gate" if c.hard_gate else "")
        by = {"deterministic": "code", "judge": "AI", "deterministic_then_judge": "code + AI"}[c.evaluator]
        o.append(f"| {n} | {c.id} | {c.failure_type.value} | {c.kind.value} | {esc(c.question)} | {sev} | {by} |")
    o.append("")
    o.append("## Standard checks (run on every conversation)")
    o.append("")
    n = 0
    for c in std_checks:
        n += 1
        o += render_check(c, n)
    o.append(f"## Scenario checks (run only in {sc.title.split(':')[0]})")
    o.append("")
    for c in sc.checks:
        n += 1
        o += render_check(c, n)
    return "\n".join(o)


if __name__ == "__main__":
    sid = sys.argv[1] if len(sys.argv) > 1 else "mdm-tan"
    pid = sys.argv[2] if len(sys.argv) > 2 else "informational-wealth"
    print(render(sid, pid))
