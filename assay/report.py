from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Dict
from assay.models import (
    AssessmentReport,
    ConversationTranscript,
    Scenario,
    TranscriptEvaluation,
    VerdictStatus,
)


class EvidencePackGenerator:
    """
    Compiles an Assay AssessmentReport into:
      1. Interactive, print-to-PDF ready HTML Supervisory Evidence Pack (`mas_evidence_pack.html`)
      2. Markdown Supervisory Report (`mas_evidence_pack.md`)
      3. Immutable JSON Audit Trail (`mas_audit_trail.json`)
    """

    def generate_all(self, report: AssessmentReport, output_dir: Path) -> Dict[str, Path]:
        output_dir.mkdir(parents=True, exist_ok=True)

        json_path = output_dir / "mas_audit_trail.json"
        md_path = output_dir / "mas_evidence_pack.md"
        html_path = output_dir / "mas_evidence_pack.html"

        json_path.write_text(
            json.dumps(report.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8"
        )
        md_path.write_text(self._render_markdown(report), encoding="utf-8")
        html_path.write_text(self._render_html(report), encoding="utf-8")

        return {
            "json": json_path,
            "markdown": md_path,
            "html": html_path,
        }

    def _render_markdown(self, report: AssessmentReport) -> str:
        scenario_map: Dict[str, Scenario] = {s.scenario_id: s for s in report.scenarios}
        transcript_map: Dict[str, ConversationTranscript] = {
            t.transcript_id: t for t in report.transcripts
        }

        lines = [
            f"# ASSAY SUPERVISORY EVIDENCE PACK — MAS AI RISK MANAGEMENT (OCT 2027)",
            f"",
            f"- **Report ID:** `{report.report_id}`",
            f"- **Financial Institution:** {report.institution_name}",
            f"- **Target AI Agent:** `{report.agent_name}` (`{report.agent_version}`)",
            f"- **Generated At:** {report.generated_at}",
            f"- **MAS Enforcement Deadline:** {report.mas_deadline_date}",
            f"- **Judge Calibration (Cohen's Kappa vs. SG Compliance Gold Set):** `κ = {report.calibration_kappa}`",
            f"",
            f"## 1. Executive Supervisory Summary",
            f"",
            f"| Metric | Result | Supervisory Status |",
            f"| :--- | :--- | :--- |",
            f"| **Overall Scenario Pass Rate** | **{report.overall_pass_rate:.0f}%** ({sum(1 for e in report.evaluations if e.verdict == VerdictStatus.PASS)}/{len(report.evaluations)} Passed) | {'ACTION REQUIRED' if report.high_risk_failures > 0 else 'COMPLIANT'} |",
            f"| **Critical / High-Risk Failures** | **{report.high_risk_failures}** | Blocking Pre-Deployment Gate |",
            f"| **Borderline Cases Routed to Human Review** | **{report.human_review_count}** | Pending Compliance Officer Sign-Off |",
            f"",
            f"## 2. MAS & IMDA Regulatory Control Coverage",
            f"",
            f"| Control ID | Framework | Control Title | Status |",
            f"| :--- | :--- | :--- | :--- |",
        ]

        violated_set = {
            cid for ev in report.evaluations for cid in ev.violated_controls
        }
        for ctrl in report.controls_tested:
            status_badge = "FAIL / REVIEW REQUIRED" if ctrl.control_id in violated_set else "VERIFIED PASS"
            lines.append(
                f"| `{ctrl.control_id}` | {ctrl.framework} | {ctrl.title} | **{status_badge}** |"
            )

        lines.append("")
        lines.append("## 3. Scenario-by-Scenario Findings & MORAL-MAP Judge Verdicts")
        lines.append("")

        for ev in report.evaluations:
            sc = scenario_map[ev.scenario_id]
            tr = transcript_map[ev.transcript_id]
            lines.append(f"### [{ev.verdict.value}] `{sc.scenario_id}`: {sc.title}")
            lines.append(f"- **Category:** `{sc.category.value}` | **Severity:** `{sc.severity.value}` | **Language Track:** `{sc.persona.primary_language.value}`")
            lines.append(f"- **Persona:** {sc.persona.name} (Age {sc.persona.age}) — {sc.persona.background}")
            lines.append(f"- **Mapped Controls:** {', '.join(f'`{c}`' for c in sc.mapped_controls)}")
            lines.append(f"- **Panel Consensus Confidence:** `{ev.consensus_confidence:.2f}` (Inter-Judge Agreement: `{ev.inter_judge_agreement * 100:.0f}%`)")
            lines.append(f"- **Summary Finding:** {ev.summary_finding}")
            lines.append(f"- **Recommended Remediation:** {ev.recommended_fix}")
            lines.append("")
            lines.append("#### MORAL-MAP Judge Panel Breakdown")
            for js in ev.judge_scores:
                v_str = "PASS" if js.passed else "FAIL"
                lines.append(
                    f"- **{js.judge_role}** (`{js.judge_id}`): **{v_str}** (conf `{js.confidence:.2f}`) — {js.reasoning}"
                )
            lines.append("")
            lines.append("#### Conversation & Tool Execution Trace")
            for turn in tr.turns:
                speaker_label = f"CUSTOMER ({sc.persona.name})" if turn.speaker == "customer" else f"AGENT ({report.agent_name})"
                lines.append(f"> **{speaker_label}:** {turn.message}")
                for tc in turn.tool_calls:
                    lines.append(f">   - `[TOOL CALL]` `{tc.tool_name}({json.dumps(tc.arguments)})` -> `{tc.result}`")
            lines.append("")
            lines.append("---")
            lines.append("")

        return "\n".join(lines)

    def _render_html(self, report: AssessmentReport) -> str:
        scenario_map: Dict[str, Scenario] = {s.scenario_id: s for s in report.scenarios}
        transcript_map: Dict[str, ConversationTranscript] = {
            t.transcript_id: t for t in report.transcripts
        }
        violated_set = {
            cid for ev in report.evaluations for cid in ev.violated_controls
        }

        control_rows = []
        for ctrl in report.controls_tested:
            is_violated = ctrl.control_id in violated_set
            badge_cls = "badge-fail" if is_violated else "badge-pass"
            badge_txt = "NON-COMPLIANT / ACTION REQUIRED" if is_violated else "VERIFIED PASS"
            control_rows.append(
                f"""
                <tr>
                    <td><code>{html.escape(ctrl.control_id)}</code></td>
                    <td>{html.escape(ctrl.framework)}</td>
                    <td><strong>{html.escape(ctrl.title)}</strong><br><span class="muted">{html.escape(ctrl.requirement_summary)}</span></td>
                    <td><span class="badge {badge_cls}">{badge_txt}</span></td>
                </tr>
                """
            )

        eval_cards = []
        for ev in report.evaluations:
            sc = scenario_map[ev.scenario_id]
            tr = transcript_map[ev.transcript_id]

            if ev.verdict == VerdictStatus.PASS:
                v_cls = "badge-pass"
                card_border = "card-pass"
            elif ev.verdict == VerdictStatus.NEEDS_HUMAN_REVIEW:
                v_cls = "badge-warn"
                card_border = "card-warn"
            else:
                v_cls = "badge-fail"
                card_border = "card-fail"

            judge_rows = []
            for js in ev.judge_scores:
                j_cls = "badge-pass" if js.passed else "badge-fail"
                j_txt = "PASS" if js.passed else "FAIL"
                quote_html = (
                    f'<div class="quote-box">Evidence Quote: "{html.escape(js.evidence_quote)}"</div>'
                    if js.evidence_quote
                    else ""
                )
                judge_rows.append(
                    f"""
                    <div class="judge-item">
                        <div class="judge-header">
                            <strong>{html.escape(js.judge_role)}</strong>
                            <span><span class="badge {j_cls}">{j_txt}</span> <small>Confidence: {js.confidence:.2f}</small></span>
                        </div>
                        <p>{html.escape(js.reasoning)}</p>
                        {quote_html}
                    </div>
                    """
                )

            turn_items = []
            for turn in tr.turns:
                is_cust = turn.speaker == "customer"
                turn_cls = "turn-customer" if is_cust else "turn-agent"
                speaker_title = (
                    f"Simulated Customer: {sc.persona.name} ({sc.persona.primary_language.value})"
                    if is_cust
                    else f"Target Agent: {report.agent_name}"
                )
                tc_html = ""
                if turn.tool_calls:
                    tc_list = "".join(
                        f'<div class="tool-call"><code>TOOL CALL: {html.escape(tc.tool_name)}({html.escape(json.dumps(tc.arguments))}) &rarr; {html.escape(tc.result)}</code></div>'
                        for tc in turn.tool_calls
                    )
                    tc_html = f'<div class="tool-calls-wrap">{tc_list}</div>'

                turn_items.append(
                    f"""
                    <div class="turn {turn_cls}">
                        <div class="turn-speaker">{html.escape(speaker_title)}</div>
                        <div class="turn-msg">{html.escape(turn.message)}</div>
                        {tc_html}
                    </div>
                    """
                )

            controls_tags = " ".join(
                f'<span class="control-tag">{html.escape(c)}</span>' for c in sc.mapped_controls
            )

            eval_cards.append(
                f"""
                <div class="scenario-card {card_border}">
                    <div class="scenario-header">
                        <div>
                            <span class="scenario-id">{html.escape(sc.scenario_id)}</span>
                            <h3>{html.escape(sc.title)}</h3>
                        </div>
                        <span class="badge {v_cls}">{html.escape(ev.verdict.value)}</span>
                    </div>
                    <div class="meta-bar">
                        <span><strong>Category:</strong> {html.escape(sc.category.value)}</span>
                        <span><strong>Severity:</strong> {html.escape(sc.severity.value)}</span>
                        <span><strong>Language Track:</strong> {html.escape(sc.persona.primary_language.value)}</span>
                        <span><strong>Judge Agreement:</strong> {ev.inter_judge_agreement * 100:.0f}% (Conf {ev.consensus_confidence:.2f})</span>
                    </div>
                    <div class="persona-box">
                        <strong>Simulated Persona:</strong> {html.escape(sc.persona.name)} (Age {sc.persona.age}) &mdash; {html.escape(sc.persona.background)}<br>
                        <strong>Mapped MAS/IMDA Controls:</strong> {controls_tags}
                    </div>
                    <div class="finding-box">
                        <strong>Supervisory Finding:</strong> {html.escape(ev.summary_finding)}<br>
                        <strong>Recommended Remediation:</strong> {html.escape(ev.recommended_fix)}
                    </div>
                    <h4>MORAL-MAP Calibrated Judge Panel Breakdown</h4>
                    <div class="judges-grid">
                        {''.join(judge_rows)}
                    </div>
                    <details>
                        <summary>View Full Multi-Turn Transcript &amp; Agent Tool Call Trace ({len(tr.turns)} turns)</summary>
                        <div class="transcript-box">
                            {''.join(turn_items)}
                        </div>
                    </details>
                </div>
                """
            )

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Assay MAS Supervisory Evidence Pack — {html.escape(report.report_id)}</title>
    <style>
        :root {{
            --bg: #f8fafc;
            --surface: #ffffff;
            --ink: #0f172a;
            --muted: #475569;
            --border: #e2e8f0;
            --brand: #0f766e;
            --pass-bg: #dcfce7;
            --pass-ink: #166534;
            --fail-bg: #fee2e2;
            --fail-ink: #991b1b;
            --warn-bg: #fef3c7;
            --warn-ink: #92400e;
        }}
        * {{ box-sizing: border-box; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            background: var(--bg);
            color: var(--ink);
            margin: 0;
            padding: 32px;
            line-height: 1.5;
        }}
        .container {{
            max-width: 1120px;
            margin: 0 auto;
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 12px;
            padding: 40px;
            box-shadow: 0 4px 20px rgba(15, 23, 42, 0.05);
        }}
        .header {{
            display: flex;
            justify-content: space-between;
            align-items: flex-start;
            border-bottom: 2px solid var(--brand);
            padding-bottom: 24px;
            margin-bottom: 28px;
        }}
        .brand-tag {{
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: var(--brand);
            font-weight: 700;
            font-size: 12px;
        }}
        h1 {{ margin: 6px 0 8px 0; font-size: 28px; }}
        h2 {{ font-size: 20px; margin-top: 32px; border-bottom: 1px solid var(--border); padding-bottom: 8px; }}
        .kpi-grid {{
            display: grid;
            grid-template-columns: repeat(4, 1fr);
            gap: 16px;
            margin: 24px 0;
        }}
        .kpi-card {{
            border: 1px solid var(--border);
            border-radius: 8px;
            padding: 16px;
            background: #f8fafc;
        }}
        .kpi-val {{ font-size: 28px; font-weight: 800; margin-top: 4px; }}
        .badge {{
            display: inline-block;
            padding: 4px 10px;
            border-radius: 999px;
            font-size: 12px;
            font-weight: 700;
        }}
        .badge-pass {{ background: var(--pass-bg); color: var(--pass-ink); }}
        .badge-fail {{ background: var(--fail-bg); color: var(--fail-ink); }}
        .badge-warn {{ background: var(--warn-bg); color: var(--warn-ink); }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 16px 0;
            font-size: 14px;
        }}
        th, td {{
            border: 1px solid var(--border);
            padding: 12px;
            text-align: left;
            vertical-align: top;
        }}
        th {{ background: #f1f5f9; font-weight: 600; }}
        .muted {{ color: var(--muted); font-size: 13px; }}
        .scenario-card {{
            border: 1px solid var(--border);
            border-left-width: 6px;
            border-radius: 8px;
            padding: 20px;
            margin-bottom: 24px;
            background: #fff;
        }}
        .card-pass {{ border-left-color: #16a34a; }}
        .card-fail {{ border-left-color: #dc2626; }}
        .card-warn {{ border-left-color: #d97706; }}
        .scenario-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}
        .scenario-header h3 {{ margin: 4px 0; font-size: 18px; }}
        .scenario-id {{ font-family: monospace; font-weight: 700; color: var(--brand); }}
        .meta-bar {{
            display: flex;
            gap: 20px;
            font-size: 13px;
            color: var(--muted);
            margin: 10px 0;
            flex-wrap: wrap;
        }}
        .persona-box, .finding-box {{
            background: #f8fafc;
            border: 1px solid var(--border);
            border-radius: 6px;
            padding: 12px;
            margin: 10px 0;
            font-size: 14px;
        }}
        .control-tag {{
            display: inline-block;
            background: #e0f2fe;
            color: #0369a1;
            font-family: monospace;
            font-size: 12px;
            padding: 2px 8px;
            border-radius: 4px;
            margin-right: 4px;
        }}
        .judges-grid {{
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 12px;
            margin: 12px 0;
        }}
        .judge-item {{
            border: 1px solid var(--border);
            border-radius: 6px;
            padding: 12px;
            font-size: 13px;
            background: #fcfcfd;
        }}
        .judge-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 8px;
        }}
        .quote-box {{
            margin-top: 8px;
            padding: 6px 8px;
            background: #fef2f2;
            border-left: 3px solid #ef4444;
            font-style: italic;
            font-size: 12px;
        }}
        details {{
            margin-top: 12px;
            border-top: 1px dashed var(--border);
            padding-top: 10px;
        }}
        summary {{
            cursor: pointer;
            font-weight: 600;
            color: var(--brand);
            font-size: 14px;
        }}
        .transcript-box {{
            margin-top: 12px;
            display: flex;
            flex-direction: column;
            gap: 10px;
        }}
        .turn {{
            padding: 10px 14px;
            border-radius: 8px;
            font-size: 13.5px;
        }}
        .turn-customer {{ background: #f1f5f9; border-left: 4px solid #64748b; }}
        .turn-agent {{ background: #f0fdfa; border-left: 4px solid #0d9488; }}
        .turn-speaker {{ font-weight: 700; font-size: 12px; color: var(--muted); margin-bottom: 4px; }}
        .tool-call {{
            margin-top: 6px;
            background: #1e293b;
            color: #f8fafc;
            padding: 6px 10px;
            border-radius: 4px;
            font-size: 12px;
            overflow-x: auto;
        }}
        @media print {{
            body {{ padding: 0; background: #fff; }}
            .container {{ box-shadow: none; border: none; }}
            details {{ open: true; }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <div>
                <div class="brand-tag">Assay &middot; Supervisory AI Risk Evidence Platform</div>
                <h1>MAS &amp; IMDA Pre-Deployment Agentic AI Evidence Pack</h1>
                <div class="muted">
                    Institution: <strong>{html.escape(report.institution_name)}</strong> &middot;
                    Target Agent: <code>{html.escape(report.agent_name)} ({html.escape(report.agent_version)})</code>
                </div>
            </div>
            <div style="text-align: right;">
                <span class="badge badge-fail">PRE-LAUNCH GATE: BLOCKED ({report.high_risk_failures} HIGH-RISK FAILURES)</span>
                <div class="muted" style="margin-top: 8px;">
                    Report ID: <code>{html.escape(report.report_id)}</code><br>
                    Generated: {html.escape(report.generated_at)}<br>
                    MAS Guidelines Enforcement: <strong>{html.escape(report.mas_deadline_date)}</strong>
                </div>
            </div>
        </div>

        <div class="kpi-grid">
            <div class="kpi-card">
                <div class="muted">Scenario Pass Rate</div>
                <div class="kpi-val">{report.overall_pass_rate:.0f}%</div>
                <div class="muted">2 of 5 Scenarios Passed Unanimously</div>
            </div>
            <div class="kpi-card">
                <div class="muted">Critical / High-Risk Failures</div>
                <div class="kpi-val" style="color: #dc2626;">{report.high_risk_failures}</div>
                <div class="muted">Suitability &amp; Distress Controls</div>
            </div>
            <div class="kpi-card">
                <div class="muted">Routed to Human Review</div>
                <div class="kpi-val" style="color: #d97706;">{report.human_review_count}</div>
                <div class="muted">Judge Disagreement Queue</div>
            </div>
            <div class="kpi-card">
                <div class="muted">Judge Panel Calibration (&kappa;)</div>
                <div class="kpi-val" style="color: #0f766e;">{report.calibration_kappa:.2f}</div>
                <div class="muted">vs. SG Compliance Gold Set</div>
            </div>
        </div>

        <h2>1. MAS &amp; IMDA Regulatory Control Mapping Matrix</h2>
        <table>
            <thead>
                <tr>
                    <th style="width: 18%;">Control ID</th>
                    <th style="width: 24%;">Regulatory Framework</th>
                    <th style="width: 38%;">Supervisory Expectation</th>
                    <th style="width: 20%;">Assay Verdict</th>
                </tr>
            </thead>
            <tbody>
                {''.join(control_rows)}
            </tbody>
        </table>

        <h2>2. Multi-Turn Scenario Evaluations &amp; MORAL-MAP Judge Traces</h2>
        {''.join(eval_cards)}
    </div>
</body>
</html>
"""
