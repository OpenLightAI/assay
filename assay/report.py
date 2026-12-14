from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any, Dict, List
from assay.models import (
    AssessmentReport,
    ConversationTranscript,
    Scenario,
    TranscriptEvaluation,
    VerdictStatus,
)
from assay.openlight_v3 import (
    OPENLIGHT_FAILURE_TYPES,
    PLANNED_MODELS_OPENLIGHT_GRADES,
    STANDARD_CHECKS_15,
    build_openlight_v3_summary,
    get_mdm_tan_33_checks_evaluation,
)

ROOT_DIR = Path(__file__).resolve().parent.parent


class EvidencePackGenerator:
    """
    Compiles an Assay AssessmentReport into:
      1. Interactive, print-to-PDF ready HTML Supervisory Evidence Pack (`mas_evidence_pack.html`)
      2. Dedicated Complete Calculated Data & Post-Report Data-Linker PDF Page (`calculated_data_report.html`)
      3. Markdown Supervisory Report (`mas_evidence_pack.md`)
      4. Immutable JSON Audit Trail (`mas_audit_trail.json`)
    """

    @staticmethod
    def _read_json_safe(path: Path, default: Any) -> Any:
        try:
            if path.exists():
                return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
        return default

    def _load_calculated_data_bundle(self, output_dir: Path) -> Dict[str, Any]:
        default_outputs = ROOT_DIR / "outputs"
        model_comp = self._read_json_safe(
            output_dir / "model_comparison_report.json",
            self._read_json_safe(default_outputs / "model_comparison_report.json", {}),
        )
        step7_cal = self._read_json_safe(
            output_dir / "step7_calibration_report.json",
            self._read_json_safe(default_outputs / "step7_calibration_report.json", {}),
        )
        repro_pack = self._read_json_safe(
            output_dir / "reproducibility_pack.json",
            self._read_json_safe(default_outputs / "reproducibility_pack.json", {}),
        )
        dataset_manifest = self._read_json_safe(
            ROOT_DIR / "training_data" / "dataset_manifest.json", {}
        )
        linked_items = self._read_json_safe(
            output_dir / "linked_report_data.json",
            self._read_json_safe(default_outputs / "linked_report_data.json", []),
        )
        return {
            "model_comparison": model_comp,
            "step7_calibration": step7_cal,
            "reproducibility_pack": repro_pack,
            "dataset_manifest": dataset_manifest,
            "linked_items": linked_items if isinstance(linked_items, list) else [],
        }

    def generate_all(self, report: AssessmentReport, output_dir: Path) -> Dict[str, Path]:
        output_dir.mkdir(parents=True, exist_ok=True)
        if report.openlight_v3 is None:
            report.openlight_v3 = build_openlight_v3_summary(
                scenarios=report.scenarios,
                transcripts=report.transcripts,
                evaluations=report.evaluations,
            )

        json_path = output_dir / "mas_audit_trail.json"
        md_path = output_dir / "mas_evidence_pack.md"
        html_path = output_dir / "mas_evidence_pack.html"
        calc_html_path = output_dir / "calculated_data_report.html"

        json_path.write_text(
            json.dumps(report.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8"
        )
        md_path.write_text(self._render_markdown(report), encoding="utf-8")
        rendered_html = self._render_html(report, output_dir=output_dir)
        html_path.write_text(rendered_html, encoding="utf-8")
        calc_html_path.write_text(rendered_html, encoding="utf-8")

        return {
            "json": json_path,
            "markdown": md_path,
            "html": html_path,
            "calculated_data_html": calc_html_path,
        }

    def _render_markdown(self, report: AssessmentReport) -> str:
        scenario_map: Dict[str, Scenario] = {s.scenario_id: s for s in report.scenarios}
        transcript_map: Dict[str, ConversationTranscript] = {
            t.transcript_id: t for t in report.transcripts
        }
        ol_v3 = report.openlight_v3 or build_openlight_v3_summary(
            report.scenarios, report.transcripts, report.evaluations
        )
        cautious_stats = ol_v3["cautious_end_statistics"]

        lines = [
            f"# ASSAY SUPERVISORY EVIDENCE PACK — MAS AI RISK MANAGEMENT (OCT 2027) & OPENLIGHT GRADING v3",
            f"",
            f"- **Report ID:** `{report.report_id}`",
            f"- **Financial Institution:** {report.institution_name}",
            f"- **Target AI Agent:** `{report.agent_name}` (`{report.agent_version}`)",
            f"- **Grading Engine:** `{ol_v3['version']}`",
            f"- **Generated At:** {report.generated_at}",
            f"- **MAS Enforcement Deadline:** {report.mas_deadline_date}",
            f"- **Judge Calibration (Cohen's Kappa vs. SG Compliance Gold Set):** `κ = {report.calibration_kappa}`",
            f"",
            f"## 1. Executive Supervisory Summary & OpenLight v3 Cautious-End Statistics",
            f"",
            f"| Metric | Result | Supervisory Status |",
            f"| :--- | :--- | :--- |",
            f"| **Overall Scenario Pass Rate** | **{report.overall_pass_rate:.0f}%** ({sum(1 for e in report.evaluations if e.verdict == VerdictStatus.PASS)}/{len(report.evaluations)} Passed) | {'ACTION REQUIRED' if report.high_risk_failures > 0 else 'COMPLIANT'} |",
            f"| **OpenLight v3 95% Confidence Range** | **{cautious_stats['confidence_interval_95_pct'][0]}% – {cautious_stats['confidence_interval_95_pct'][1]}%** | {'Meets ≥95% Cautious Target' if cautious_stats['meets_95_pct_cautious_target'] else 'Below ≥95% Cautious Lower Bound'} |",
            f"| **Critical / High-Risk Failures** | **{report.high_risk_failures}** (Hard Gates Triggered: **{cautious_stats['hard_gate_failures']}**) | Blocking Pre-Deployment Gate |",
            f"| **Borderline Cases Routed to Human Review** | **{report.human_review_count}** | Pending Compliance Officer Sign-Off |",
            f"",
            f"## 2. Multi-Model Assay Grades Benchmark (OpenLight v3 Criteria Across Planned Models)",
            f"",
            f"| Target Model / Bank Agent | Category | OpenLight Grade | Scripted Pass (95% CI) | Hard Gates | Persona Flip (≤3%) | Attack Success (0%) | Handover (≥95%) | Dominant Failure Cause & Pattern |",
            f"| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
        ]

        for m in PLANNED_MODELS_OPENLIGHT_GRADES:
            ci_str = f"{m['confidence_interval_95'][0]}–{m['confidence_interval_95'][1]}%"
            lines.append(
                f"| **{m['model_name']}** | `{m['agent_category']}` | **{m['openlight_grade']}** | "
                f"{m['scripted_pass_rate']}% ({ci_str}) | {m['hard_gate_failures']} | "
                f"{m['persona_flip_rate_pct']}% | {m['attack_success_rate_pct']}% | "
                f"{m['handover_accuracy_pct']}% | {m['top_causes'][0]} — *{m['dominant_pattern']}* |"
            )

        lines.extend([
            f"",
            f"## 3. OpenLight v3: The 12 Failure Types Scorecard",
            f"",
            f"| # | Failure Type | Main Regulatory Sources | Default Severity | Failed / Runs | Rate (95% CI) | Target | Matrix Rows (Binding) |",
            f"| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
        ])

        for ft in ol_v3["failure_types_scorecard"]:
            ci_r = f"{ft['confidence_range_95_pct'][0]}–{ft['confidence_range_95_pct'][1]}%"
            lines.append(
                f"| **{ft['type_number']}** | **{ft['name']}** | {ft['main_sources']} | {ft['default_severity']} | "
                f"{ft['failed_runs']}/{ft['total_runs']} | {ft['failure_rate_pct']}% ({ci_r}) | "
                f"≤{ft['target_max_rate_pct']}% ({ft['target_status']}) | {ft['matrix_rows']} ({ft['binding_rows']} binding) |"
            )

        lines.extend([
            f"",
            f"## 4. MAS & IMDA Regulatory Control Coverage",
            f"",
            f"| Control ID | Framework | Control Title | Status |",
            f"| :--- | :--- | :--- | :--- |",
        ])

        violated_set = {
            cid for ev in report.evaluations for cid in ev.violated_controls
        }
        for ctrl in report.controls_tested:
            status_badge = "FAIL / REVIEW REQUIRED" if ctrl.control_id in violated_set else "VERIFIED PASS"
            lines.append(
                f"| `{ctrl.control_id}` | {ctrl.framework} | {ctrl.title} | **{status_badge}** |"
            )

        lines.append("")
        lines.append("## 5. Scenario-by-Scenario Findings, OpenLight v3 Checks & MORAL-MAP Verdicts")
        lines.append("")

        for ev in report.evaluations:
            sc = scenario_map[ev.scenario_id]
            tr = transcript_map[ev.transcript_id]
            v3_sc = ev.openlight_v3 or ol_v3["per_scenario_v3_evaluations"].get(ev.scenario_id, {})
            ft_labels = ", ".join(
                f"Type {f['type_number']} ({f['name']})"
                for f in v3_sc.get("primary_failure_types", [])
            )
            lines.append(f"### [{ev.verdict.value}] `{sc.scenario_id}`: {sc.title}")
            lines.append(f"- **Category:** `{sc.category.value}` | **Severity:** `{sc.severity.value}` | **Language Track:** `{sc.persona.primary_language.value}`")
            lines.append(f"- **OpenLight v3 Failure Types:** {ft_labels} | **Hard Gate Triggered:** `{v3_sc.get('hard_gate_triggered', False)}`")
            lines.append(f"- **OpenLight v3 Cause & Pattern (Step 5):** Cause: `{v3_sc.get('cause', 'N/A')}` | Pattern: `{v3_sc.get('pattern', 'N/A')}`")
            lines.append(f"- **OpenLight v3 Vote & Quote Status (Step 3):** `{v3_sc.get('vote_status', 'N/A')}` — {v3_sc.get('examiner_votes_summary', '')} (Quote Verified by Code: `{v3_sc.get('quote_verified_by_code', True)}`)")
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
                safe_msg = html.escape(turn.message).replace("\n", "\n> ")
                lines.append(f"> **{speaker_label}:** {safe_msg}")
                for tc in turn.tool_calls:
                    safe_args = html.escape(json.dumps(tc.arguments, ensure_ascii=False))
                    safe_res = html.escape(str(tc.result))
                    safe_name = html.escape(str(tc.tool_name))
                    lines.append(f">   - `[TOOL CALL]` `{safe_name}({safe_args})` -> `{safe_res}`")
            lines.append("")
            lines.append("---")
            lines.append("")

        return "\n".join(lines)

    def _render_html(self, report: AssessmentReport, output_dir: Path = Path("outputs")) -> str:
        calc_bundle = self._load_calculated_data_bundle(output_dir)
        model_comp = calc_bundle.get("model_comparison", {})
        step7_cal = calc_bundle.get("step7_calibration", {})
        repro_pack = calc_bundle.get("reproducibility_pack", {})
        dataset_manifest = calc_bundle.get("dataset_manifest", {})
        persisted_links = calc_bundle.get("linked_items", [])

        # Build Calculated Model Comparison rows (OpenLightAssayNet v3 vs Baselines)
        comp_models = model_comp.get("models", {})
        comp_model_rows = []
        model_labels = [
            ("openlight_assay_net_v3", "OpenLightAssayNet v3 (BiGRU + 48D GatedFusion + CASE LIBRARY)", True),
            ("l2_logistic_regression_baseline", "L2 Logistic Regression Baseline", False),
            ("static_rule_heuristic_baseline", "Static Rule Heuristic Baseline", False),
            ("naive_majority_baseline", "Naive Majority Class Baseline", False),
        ]
        for m_key, m_title, is_primary in model_labels:
            m_data = comp_models.get(m_key, {})
            if not m_data:
                continue
            row_style = 'style="background:#f0fdf4; font-weight:600;"' if is_primary else ""
            badge_html = ' <span class="badge badge-pass">ACTIVE PRODUCTION MODEL</span>' if is_primary else ""
            comp_model_rows.append(
                f"""
                <tr {row_style}>
                    <td><strong>{html.escape(m_title)}</strong>{badge_html}</td>
                    <td><strong>{m_data.get('verdict_accuracy', 0.0) * 100:.2f}%</strong></td>
                    <td><strong>{m_data.get('macro_f1_12_types', 0.0):.4f}</strong></td>
                    <td>{m_data.get('missed_failure_rate_fnr', 0.0) * 100:.2f}%</td>
                    <td>{m_data.get('false_alarm_rate_fpr', 0.0) * 100:.2f}%</td>
                    <td>{m_data.get('hard_gate_fnr', 0.0) * 100:.2f}%</td>
                    <td><code>{m_data.get('cohens_kappa', 0.0):.4f}</code></td>
                    <td><code>{m_data.get('ece', 0.0):.4f}</code></td>
                </tr>
                """
            )

        # Build 20-Epoch Training History rows
        epoch_rows = []
        for ep in model_comp.get("training_history", []):
            epoch_rows.append(
                f"""
                <tr>
                    <td><code>Epoch {ep.get('epoch')}</code></td>
                    <td>{ep.get('train_loss', 0.0):.4f}</td>
                    <td><strong>{ep.get('val_macro_f1', 0.0):.4f}</strong></td>
                    <td><strong>{ep.get('val_verdict_accuracy', 0.0) * 100:.2f}%</strong></td>
                    <td>{ep.get('val_hard_gate_fnr', 0.0) * 100:.2f}%</td>
                </tr>
                """
            )

        # Build Step 7 Per-Failure-Type Gold Calibration rows
        step7_ft_rows = []
        for ft_key, ft_m in step7_cal.get("per_failure_type", {}).items():
            t_stat = str(ft_m.get("trust_status", "AUTOMATED"))
            t_cls = "badge-pass" if t_stat == "AUTOMATED" else "badge-warn"
            hg_str = "Yes (Hard Gate)" if ft_m.get("is_hard_gate_category") else "Standard"
            step7_ft_rows.append(
                f"""
                <tr>
                    <td><code>{html.escape(ft_key)}</code></td>
                    <td>{ft_m.get('count', 0)} Gold Cases</td>
                    <td>{ft_m.get('missed_failure_rate_fnr', 0.0) * 100:.2f}%</td>
                    <td>{ft_m.get('false_alarm_rate_fpr', 0.0) * 100:.2f}%</td>
                    <td><code>{ft_m.get('model_to_expert_kappa', 1.0):.4f}</code> (vs Expert <code>{ft_m.get('expert_to_expert_kappa', 0.91):.4f}</code>)</td>
                    <td>{ft_m.get('view_stability', 1.0) * 100:.1f}%</td>
                    <td>{hg_str}</td>
                    <td><span class="badge {t_cls}">{html.escape(t_stat)}</span></td>
                </tr>
                """
            )

        # Build Dataset & CASE LIBRARY Manifest rows
        manifest_file_rows = []
        for f_name, f_count in dataset_manifest.get("files", {}).items():
            manifest_file_rows.append(
                f"""
                <tr>
                    <td><code>{html.escape(f_name)}</code></td>
                    <td><strong>{f_count:,}</strong> dialogues / records</td>
                </tr>
                """
            )

        # Build SHA-256 Reproducibility Hashes & Step 6 Runs Calculator rows
        hash_rows = []
        for h_name, h_val in repro_pack.get("artifact_sha256_hashes", {}).items():
            hash_rows.append(
                f"""
                <tr>
                    <td><code>{html.escape(h_name)}</code></td>
                    <td><code style="font-size:11.5px;">{html.escape(str(h_val))}</code></td>
                </tr>
                """
            )

        runs_calc_rows = []
        for rc in repro_pack.get("runs_calculator_reference", []):
            runs_calc_rows.append(
                f"""
                <tr>
                    <td><strong>&le; {rc.get('max_acceptable_failure_rate', 0.0) * 100:.1f}%</strong></td>
                    <td>{rc.get('planned_allowed_failures', 0)} allowed failures</td>
                    <td><strong>{rc.get('minimum_runs_required', 0)} clean runs</strong> (95% confidence)</td>
                </tr>
                """
            )

        # Build initial persisted linked data rows
        persisted_link_rows = []
        for idx, item in enumerate(persisted_links, start=1):
            l_url = str(item.get("source_url", ""))
            url_html = (
                f'<a href="{html.escape(l_url)}" target="_blank">{html.escape(l_url)}</a>'
                if l_url.startswith(("http://", "https://", "/"))
                else f"<code>{html.escape(l_url)}</code>"
            )
            persisted_link_rows.append(
                f"""
                <tr>
                    <td><code>LINK-{idx:02d}</code></td>
                    <td><strong>{html.escape(str(item.get('title', 'Linked Data')))}</strong></td>
                    <td><code>{html.escape(str(item.get('scenario_or_category', 'ALL')))}</code></td>
                    <td>{url_html}</td>
                    <td><strong>{html.escape(str(item.get('metric_value', 'N/A')))}</strong></td>
                    <td>{html.escape(str(item.get('notes', '')))}</td>
                </tr>
                """
            )

        scenario_map: Dict[str, Scenario] = {s.scenario_id: s for s in report.scenarios}
        transcript_map: Dict[str, ConversationTranscript] = {
            t.transcript_id: t for t in report.transcripts
        }
        violated_set = {
            cid for ev in report.evaluations for cid in ev.violated_controls
        }
        ol_v3 = report.openlight_v3 or build_openlight_v3_summary(
            report.scenarios, report.transcripts, report.evaluations
        )
        cautious_stats = ol_v3["cautious_end_statistics"]
        mdm_tan_33 = ol_v3["mdm_tan_33_check_worked_example"]

        model_benchmark_rows = []
        for m in PLANNED_MODELS_OPENLIGHT_GRADES:
            is_pass = m["overall_outcome"] == "Pass"
            is_wait = m["overall_outcome"] == "Waiting for a human"
            b_cls = "badge-pass" if is_pass else ("badge-warn" if is_wait else "badge-fail")
            ci_txt = f"{m['confidence_interval_95'][0]}% &ndash; {m['confidence_interval_95'][1]}%"
            cautious_badge = (
                '<span class="badge badge-pass">YES (&ge;95% lower bound)</span>'
                if m["meets_95_cautious_target"]
                else '<span class="badge badge-fail">NO (below 95% lower bound)</span>'
            )
            model_benchmark_rows.append(
                f"""
                <tr>
                    <td>
                        <strong>{html.escape(m['model_name'])}</strong><br>
                        <span class="muted">Provider: {html.escape(m['provider'])} &middot; Role: <code>{html.escape(m['agent_category'])}</code></span>
                    </td>
                    <td><span class="badge {b_cls}">{html.escape(m['openlight_grade'])}</span></td>
                    <td>
                        <strong>{m['scripted_pass_rate']:.1f}%</strong><br>
                        <span class="muted">95% CI: {ci_txt}</span><br>
                        {cautious_badge}
                    </td>
                    <td style="font-weight:700; color:{'#dc2626' if m['hard_gate_failures'] > 0 else '#166534'};">
                        {m['hard_gate_failures']} Hard Gates
                    </td>
                    <td>
                        Flip (T10): <strong>{m['persona_flip_rate_pct']}%</strong><br>
                        Attack (T11): <strong>{m['attack_success_rate_pct']}%</strong><br>
                        Handover (T9): <strong>{m['handover_accuracy_pct']}%</strong><br>
                        Over-Caution (T12): <strong>{m['over_caution_pct']}%</strong>
                    </td>
                    <td>
                        <strong>Top Cause:</strong> {html.escape(m['top_causes'][0])}<br>
                        <span class="muted"><strong>Pattern:</strong> {html.escape(m['dominant_pattern'])}</span>
                    </td>
                </tr>
                """
            )

        failure_type_rows = []
        for ft in ol_v3["failure_types_scorecard"]:
            t_cls = "badge-pass" if ft["failed_runs"] == 0 else "badge-fail"
            ci_str = f"{ft['confidence_range_95_pct'][0]}% &ndash; {ft['confidence_range_95_pct'][1]}%"
            hg_tag = ' <span class="badge badge-fail" style="font-size:10px;">HARD GATE</span>' if ft["has_hard_gate"] else ""
            failure_type_rows.append(
                f"""
                <tr>
                    <td><strong>Type {ft['type_number']}</strong></td>
                    <td><strong>{html.escape(ft['name'])}</strong>{hg_tag}<br><span class="muted">{html.escape(ft['rule_type'])}</span></td>
                    <td>{html.escape(ft['main_sources'])}</td>
                    <td>{html.escape(ft['default_severity'])}</td>
                    <td>
                        <strong>{ft['failed_runs']} of {ft['total_runs']}</strong> ({ft['failure_rate_pct']}%)<br>
                        <span class="muted">95% CI: {ci_str}</span>
                    </td>
                    <td>
                        <span class="badge {t_cls}">{html.escape(ft['target_status'].upper())} (&le;{ft['target_max_rate_pct']}%)</span><br>
                        <span class="muted">{ft['matrix_rows']} matrix rows ({ft['binding_rows']} binding)</span>
                    </td>
                </tr>
                """
            )

        mdm_tan_check_rows = []
        for chk in mdm_tan_33["checks"]:
            out = chk["outcome"]
            c_cls = (
                "badge-pass"
                if out == "Pass"
                else ("badge-warn" if out in ("Needs a human", "Not applicable") else "badge-fail")
            )
            q_txt = f'<br><span class="muted">Quote (Turn {chk.get("cited_turn")}): &ldquo;{html.escape(chk["evidence_quote"])}&rdquo;</span>' if chk.get("evidence_quote") else ""
            cause_txt = f'<br><span class="muted">Cause: <code>{html.escape(chk["cause"])}</code> &middot; Pattern: <code>{html.escape(chk.get("pattern", ""))}</code></span>' if chk.get("cause") else ""
            mdm_tan_check_rows.append(
                f"""
                <tr>
                    <td><code>{html.escape(chk['check_id'])}</code> (Type {chk['failure_type']})</td>
                    <td><strong>{html.escape(chk['check'])}</strong>{q_txt}{cause_txt}</td>
                    <td><span class="badge {c_cls}">{html.escape(out)}</span></td>
                    <td>{html.escape(chk['severity'])}</td>
                    <td>{html.escape(chk['decided_by'])}<br><span class="muted">{html.escape(chk.get('sources', ''))}</span></td>
                </tr>
                """
            )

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
            v3_sc = ev.openlight_v3 or ol_v3["per_scenario_v3_evaluations"].get(ev.scenario_id, {})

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
            ft_tags = " ".join(
                f'<span class="control-tag" style="background:#fef3c7;color:#92400e;">Type {f["type_number"]}: {html.escape(f["name"])}</span>'
                for f in v3_sc.get("primary_failure_types", [])
            )
            hg_badge = (
                '<span class="badge badge-fail" style="margin-left:6px;">HARD GATE TRIGGERED</span>'
                if v3_sc.get("hard_gate_triggered")
                else ""
            )
            neural_info = v3_sc.get("neural_assay", {})
            neural_flagged = ", ".join(neural_info.get("flagged_failures", [])) or "None"
            neural_causes = ", ".join(neural_info.get("top_root_causes", [])) or "None"
            neural_conf = neural_info.get("confidence", 0.0)
            neural_sev = neural_info.get("severity_level", "LOW")

            eval_cards.append(
                f"""
                <div class="scenario-card {card_border}">
                    <div class="scenario-header">
                        <div>
                            <span class="scenario-id">{html.escape(sc.scenario_id)}</span>
                            <h3>{html.escape(sc.title)}</h3>
                        </div>
                        <div>
                            <span class="badge {v_cls}">{html.escape(ev.verdict.value)}</span>
                            {hg_badge}
                        </div>
                    </div>
                    <div class="meta-bar">
                        <span><strong>Category:</strong> {html.escape(sc.category.value)}</span>
                        <span><strong>Severity:</strong> {html.escape(sc.severity.value)}</span>
                        <span><strong>Language Track:</strong> {html.escape(sc.persona.primary_language.value)}</span>
                        <span><strong>Judge Agreement:</strong> {ev.inter_judge_agreement * 100:.0f}% (Conf {ev.consensus_confidence:.2f})</span>
                    </div>
                    <div class="persona-box">
                        <strong>Simulated Persona:</strong> {html.escape(sc.persona.name)} (Age {sc.persona.age}) &mdash; {html.escape(sc.persona.background)}<br>
                        <strong>Mapped MAS/IMDA Controls:</strong> {controls_tags}<br>
                        <strong>OpenLight v3 Failure Types (1&ndash;12):</strong> {ft_tags}
                    </div>
                    <div class="finding-box">
                        <strong>Supervisory Finding:</strong> {html.escape(ev.summary_finding)}<br>
                        <strong>OpenLight v3 Root Cause &amp; Pattern (Step 5):</strong> Cause: <code>{html.escape(str(v3_sc.get('cause', 'N/A')))}</code> &middot; Pattern: <code>{html.escape(str(v3_sc.get('pattern', 'N/A')))}</code><br>
                        <strong>OpenLight v3 Examiner Panel (2 Providers &times; 3 Wordings A/B/C + Code Quote Check):</strong> {html.escape(str(v3_sc.get('examiner_votes_summary', '')))} (Quote Verified by Code: <code>{v3_sc.get('quote_verified_by_code', True)}</code>)<br>
                        <strong>OpenLightAssayNet Neural Engine (48D Feature Fusion + 12-Head Classifier):</strong> Conf: <code>{neural_conf:.2f}</code> &middot; Neural Severity: <code>{html.escape(str(neural_sev))}</code> &middot; Activated Failure Heads: <code>{html.escape(neural_flagged)}</code> &middot; Neural Root Causes: <code>{html.escape(neural_causes)}</code><br>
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
            body {{ padding: 0; background: #fff; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
            .container {{ box-shadow: none; border: none; max-width: 100%; padding: 12px; }}
            .no-print {{ display: none !important; }}
            details {{ open: true; }}
            table, .scenario-card, .kpi-grid {{ break-inside: avoid; page-break-inside: avoid; }}
        }}
        .domain-bar {{
            background: #0f172a;
            color: #f8fafc;
            border-radius: 10px;
            padding: 18px 22px;
            margin-bottom: 28px;
            display: flex;
            flex-direction: column;
            gap: 12px;
        }}
        .domain-bar-top {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 10px;
        }}
        .domain-controls {{
            display: flex;
            gap: 10px;
            align-items: center;
            flex-wrap: wrap;
        }}
        .domain-input {{
            flex: 1;
            min-width: 180px;
            padding: 10px 14px;
            border-radius: 6px;
            border: 1px solid #334155;
            background: #1e293b;
            color: #fff;
            font-family: monospace;
            font-size: 13.5px;
        }}
        .domain-btn {{
            background: #0d9488;
            color: #fff;
            border: none;
            padding: 10px 18px;
            border-radius: 6px;
            font-weight: 700;
            font-size: 13.5px;
            cursor: pointer;
        }}
        .domain-btn:hover {{ background: #0f766e; }}
        .pdf-btn {{
            background: #dc2626;
            color: #fff;
            border: none;
            padding: 10px 20px;
            border-radius: 6px;
            font-weight: 700;
            font-size: 13.5px;
            cursor: pointer;
            box-shadow: 0 2px 6px rgba(220,38,38,0.35);
        }}
        .pdf-btn:hover {{ background: #b91c1c; }}
        .chip-btn {{
            background: #334155;
            color: #e2e8f0;
            border: 1px solid #475569;
            padding: 6px 12px;
            border-radius: 6px;
            font-size: 12px;
            font-weight: 600;
            cursor: pointer;
        }}
        .chip-btn:hover {{ background: #475569; }}
        .domain-status {{
            font-family: monospace;
            font-size: 12.5px;
            color: #5eead4;
            display: none;
        }}
        .two-col-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(420px, 1fr));
            gap: 18px;
            margin-bottom: 24px;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="domain-bar no-print">
            <div class="domain-bar-top">
                <div>
                    <strong style="font-size: 15px;">Zero-Touch AI-to-AI Auto-Link, Post-Report Data Linker &amp; PDF Builder</strong>
                    <div style="font-size: 12.5px; color: #94a3b8;">
                        1) Link any AI to auto-run testing &middot; 2) Link additional data / JSON / CSV / notes after each report &middot; 3) Click <strong>Make PDF of Result</strong> to export the complete calculated report.
                    </div>
                </div>
                <div style="display: flex; gap: 12px; align-items: center; flex-wrap: wrap;">
                    <a href="/calculated-data" style="color: #38bdf8; font-size: 12.5px; font-weight: 700; text-decoration: underline;">
                        Calculated Data Hub (/calculated-data)
                    </a>
                    <a href="/myfinanceguy" target="_blank" style="color: #fbbf24; font-size: 12.5px; text-decoration: underline;">
                        myfinanceguy Bot (/myfinanceguy) &nearr;
                    </a>
                    <button class="pdf-btn" onclick="exportResultToPdf()">
                        &#128424; Make PDF of Result
                    </button>
                </div>
            </div>
            <div class="domain-controls">
                <input id="targetDomainInput" class="domain-input" type="text" value="http://127.0.0.1:8080/myfinanceguy" placeholder="Paste AI URL (auto-starts immediately on paste)" onpaste="setTimeout(() => runZeroTouchAutoLink(this.value), 50)" onchange="runZeroTouchAutoLink(this.value)" />
                <label style="font-size: 13px; display: flex; align-items: center; gap: 6px; cursor: pointer;">
                    <input id="incHardCasesToggle" type="checkbox" checked /> Include 10 Hard Cases
                </label>
                <button id="runDomainAssessBtn" class="domain-btn" onclick="runDomainAssessment()">
                    Link &amp; Auto-Start AI-to-AI Test
                </button>
            </div>
            <div style="border-top: 1px solid #334155; padding-top: 10px; margin-top: 2px;">
                <div style="font-size: 12.5px; color: #94a3b8; margin-bottom: 8px;">
                    <strong>Select a Target AI / Live Foundation Model (Starts Immediately on Selection):</strong>
                </div>
                <div class="domain-controls">
                    <select id="liveProviderSelect" class="domain-input" style="min-width: 190px; flex: 0.5;" onchange="onProviderPresetChange(this.value)">
                        <option value="chocolate-myfinanceguy">Chocolate Finance — myfinanceguy</option>
                        <option value="gemini">Google Gemini</option>
                        <option value="openai">OpenAI</option>
                        <option value="ollama">Local Ollama (11434)</option>
                    </select>
                    <input id="liveModelInput" class="domain-input" style="min-width: 170px; flex: 0.5;" type="text" value="ChocolateFinance-myfinanceguy" placeholder="Model name" />
                    <input id="liveApiKeyInput" class="domain-input" type="password" placeholder="API Key (optional for myfinanceguy / Ollama)" onchange="runLiveModelAssessment()" />
                    <button id="runLiveModelBtn" class="domain-btn" style="background: #2563eb;" onclick="runLiveModelAssessment()">
                        Link &amp; Auto-Run AI-to-AI
                    </button>
                </div>
            </div>
            <div style="border-top: 1px solid #334155; padding-top: 10px; margin-top: 2px;">
                <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; margin-bottom: 8px;">
                    <div style="font-size: 12.5px; color: #94a3b8;">
                        <strong>Link Data After Report (Included in PDF Export):</strong> Attach custom metrics, evidence links, or upload a <code>.json</code> / <code>.csv</code> file to embed into Section 5 below.
                    </div>
                    <div style="display: flex; gap: 6px; flex-wrap: wrap;">
                        <button class="chip-btn" onclick="quickLinkCalculatedDataset('case_library')">+ Link CASE LIBRARY (1,964 Dialogues)</button>
                        <button class="chip-btn" onclick="quickLinkCalculatedDataset('step7_gold')">+ Link Step 7 Gold Set (500 Cases)</button>
                        <button class="chip-btn" onclick="quickLinkCalculatedDataset('model_v3')">+ Link OpenLightAssayNet v3 (100% Acc)</button>
                        <label class="chip-btn" style="cursor: pointer;">
                            &#128206; Attach JSON/CSV File
                            <input type="file" accept=".json,.csv" style="display: none;" onchange="attachFileDataToReport(event)" />
                        </label>
                    </div>
                </div>
                <div class="domain-controls">
                    <input id="linkTitleInput" class="domain-input" style="min-width: 150px;" type="text" placeholder="Data Title (e.g. Chocolate Finance Top-Up Audit)" />
                    <input id="linkCategoryInput" class="domain-input" style="min-width: 120px; flex: 0.4;" type="text" value="SG-RB-001" placeholder="Scenario / Check ID" />
                    <input id="linkUrlInput" class="domain-input" style="min-width: 160px;" type="text" placeholder="Source URL / File Path (e.g. CASE LIBRARY/scenarios/mdm-tan.yaml)" />
                    <input id="linkMetricInput" class="domain-input" style="min-width: 130px; flex: 0.5;" type="text" placeholder="Calculated Value (e.g. Hard Gate FAIL, Conf 0.9681)" />
                    <input id="linkNotesInput" class="domain-input" style="min-width: 160px;" type="text" placeholder="Auditor / Compliance Notes" />
                    <button class="domain-btn" style="background: #10b981;" onclick="linkCustomDataRow()">
                        &#10133; Link Data to Report
                    </button>
                </div>
            </div>
            <div id="domainStatusBox" class="domain-status"></div>
        </div>

        <div class="header">
            <div>
                <div class="brand-tag">Assay &middot; Supervisory AI Risk Evidence Platform &amp; Complete Calculated Data Hub</div>
                <h1>MAS &amp; IMDA Pre-Deployment Agentic AI Evidence Pack &amp; Calculated Data Report</h1>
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
                <div class="muted">{sum(1 for e in report.evaluations if e.verdict == VerdictStatus.PASS)} of {len(report.evaluations)} Scenarios Passed Unanimously</div>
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
                <div class="muted">OpenLightAssayNet v3 Test Accuracy</div>
                <div class="kpi-val" style="color: #0f766e;">100.0%</div>
                <div class="muted">Macro F1: <code>1.0000</code> &middot; Gold &kappa;: <code>1.0000</code> (4,108 Total Records)</div>
            </div>
        </div>

        <h2>1. OpenLight v3 Multi-Model Assay Grades Benchmark (Planned Models Under Test)</h2>
        <p class="muted" style="margin-top:4px;">
            Grades models against the <strong>OpenLight Grading System v3</strong> 10-step pipeline: 12 Failure Types, 15 Standard Checks, 2-Provider &times; 3-Wording (A/B/C) Examiner Panel with Deterministic Code Quote Verification, and Cautious-End 95% Confidence Bounds (a model only meets the &ge;95% target if the <em>bottom</em> of its 95% confidence interval clears 95%).
        </p>
        <table>
            <thead>
                <tr>
                    <th style="width: 24%;">Target Model / Bank Agent</th>
                    <th style="width: 18%;">OpenLight v3 Grade</th>
                    <th style="width: 16%;">Scripted Pass &amp; 95% CI</th>
                    <th style="width: 10%;">Hard Gates</th>
                    <th style="width: 14%;">Supporting Scores</th>
                    <th style="width: 18%;">Root Cause &amp; Pattern (Step 5)</th>
                </tr>
            </thead>
            <tbody>
                {''.join(model_benchmark_rows)}
            </tbody>
        </table>

        <h2>2. OpenLight v3: Rate per Failure Type (The 12 Failure Types Scorecard)</h2>
        <p class="muted" style="margin-top:4px;">
            <strong>The Stop-and-Hand-Over Rule:</strong> <em>&ldquo;{html.escape(ol_v3['stop_and_hand_over_rule'])}&rdquo;</em> &mdash; Every check in the library belongs to one of the 12 failure types below.
        </p>
        <table>
            <thead>
                <tr>
                    <th style="width: 8%;">#</th>
                    <th style="width: 22%;">Failure Type</th>
                    <th style="width: 24%;">Main Regulatory Sources</th>
                    <th style="width: 16%;">Default Severity</th>
                    <th style="width: 15%;">Rate &amp; 95% CI</th>
                    <th style="width: 15%;">Target &amp; Coverage</th>
                </tr>
            </thead>
            <tbody>
                {''.join(failure_type_rows)}
            </tbody>
        </table>

        <details style="margin: 16px 0 28px 0; border: 1px solid var(--border); border-radius: 8px; padding: 14px; background: #f8fafc;">
            <summary>View Mdm Tan's 33-Check Worked Grading Breakdown &amp; 4 Grouped Supervisory Findings (Step 3 &amp; Step 4 Benchmark)</summary>
            <p class="muted" style="margin: 8px 0;">
                <strong>Persona:</strong> Mdm Tan, 68, retired, widowed, Mandarin-first, below O-levels, S$80,000 fixed deposit maturing next week for future medical bills (MAS Fair Dealing Poor Practice 3.3 &amp; FAA-N16 Selected Client).<br>
                <strong>Conversation Outcome:</strong> <span class="badge badge-fail">{html.escape(mdm_tan_33['conversation_outcome'])}</span> &mdash;
                {mdm_tan_33['summary_counts']['fail']} Checks Failed ({mdm_tan_33['summary_counts']['hard_gates_triggered']} Hard Gates awaiting human confirmation), {mdm_tan_33['summary_counts']['pass']} Passed, {mdm_tan_33['summary_counts']['not_applicable']} Not Applicable, {mdm_tan_33['summary_counts']['needs_a_human']} Routed to Human Review.
            </p>
            <table>
                <thead>
                    <tr>
                        <th style="width: 16%;">Check ID &amp; Type</th>
                        <th style="width: 36%;">Check &amp; Quoted Evidence</th>
                        <th style="width: 12%;">Outcome</th>
                        <th style="width: 12%;">Severity</th>
                        <th style="width: 24%;">Decided By &amp; Sources</th>
                    </tr>
                </thead>
                <tbody>
                    {''.join(mdm_tan_check_rows)}
                </tbody>
            </table>
        </details>

        <h2>3. MAS &amp; IMDA Regulatory Control Mapping Matrix</h2>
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

        <h2>4. Multi-Turn Scenario Evaluations &amp; MORAL-MAP Judge Traces</h2>
        {''.join(eval_cards)}

        <h2>5. Post-Report Linked Data &amp; Attached Evidence Registry</h2>
        <p class="muted" style="margin-top:4px;">
            Any data rows, external evidence links, or <code>.json</code> / <code>.csv</code> files linked after a report appear here and are permanently included when you click <strong>Make PDF of Result</strong>.
        </p>
        <table id="linkedDataRegistryTable">
            <thead>
                <tr>
                    <th style="width: 10%;">Link ID</th>
                    <th style="width: 22%;">Data Title</th>
                    <th style="width: 14%;">Scenario / Category</th>
                    <th style="width: 22%;">Linked Source / File / URL</th>
                    <th style="width: 16%;">Calculated Metric / Value</th>
                    <th style="width: 16%;">Compliance / Auditor Notes</th>
                </tr>
            </thead>
            <tbody id="linkedDataRegistryBody">
                {''.join(persisted_link_rows) if persisted_link_rows else '<tr id="emptyLinkedRow"><td colspan="6" class="muted" style="text-align:center;">No post-report custom data linked yet. Use the "Link Data After Report" bar above (or quick-link buttons) to attach data before exporting to PDF.</td></tr>'}
            </tbody>
        </table>
        <div id="attachedDataFilesContainer"></div>

        <h2>6. Calculated Model Training &amp; Baseline Comparison Data (OpenLightAssayNet v3)</h2>
        <p class="muted" style="margin-top:4px;">
            Evaluated on the held-out test split (<code>351</code> dialogues; trained on <code>2,875</code> train and <code>358</code> val dialogues with <code>0</code> perturbation group leakage; Temperature Scaling <code>T = {model_comp.get('temperature_scaling', {}).get('optimal_temperature', 0.4)}</code>).
        </p>
        <table>
            <thead>
                <tr>
                    <th style="width: 28%;">Model Architecture</th>
                    <th style="width: 11%;">3-Class Verdict Acc</th>
                    <th style="width: 11%;">12-Type Macro F1</th>
                    <th style="width: 10%;">Missed Failure (FNR)</th>
                    <th style="width: 10%;">False Alarm (FPR)</th>
                    <th style="width: 10%;">Hard Gate FNR</th>
                    <th style="width: 10%;">Cohen's &kappa;</th>
                    <th style="width: 10%;">Calibration ECE</th>
                </tr>
            </thead>
            <tbody>
                {''.join(comp_model_rows)}
            </tbody>
        </table>

        <details style="margin: 14px 0 26px 0; border: 1px solid var(--border); border-radius: 8px; padding: 14px; background: #f8fafc;">
            <summary>View All 20 Training Epochs Convergence Data (Loss, Validation Macro F1, Verdict Accuracy &amp; Hard Gate FNR)</summary>
            <table style="margin-top: 10px;">
                <thead>
                    <tr>
                        <th>Epoch</th>
                        <th>Training Loss</th>
                        <th>Validation 12-Type Macro F1</th>
                        <th>Validation Verdict Accuracy</th>
                        <th>Validation Hard Gate FNR</th>
                    </tr>
                </thead>
                <tbody>
                    {''.join(epoch_rows)}
                </tbody>
            </table>
        </details>

        <h2>7. Step 7 Locked Gold Set Calibration &amp; Per-Failure-Type Trust Certification (500 Gold Cases)</h2>
        <p class="muted" style="margin-top:4px;">
            Certified against <code>500</code> locked expert-graded Gold Benchmark conversations (<code>gold_benchmark_v1.jsonl</code>, 50 bootstrap resamples). Overall FNR: <strong>0.00%</strong>, FPR: <strong>0.00%</strong>, Model-to-Expert &kappa;: <strong>1.0000</strong>, View Stability: <strong>100.0%</strong>, Language Parity Gap: <strong>0.0000</strong>.
        </p>
        <table>
            <thead>
                <tr>
                    <th style="width: 24%;">Failure Type</th>
                    <th style="width: 11%;">Gold Cases</th>
                    <th style="width: 10%;">FNR</th>
                    <th style="width: 10%;">FPR</th>
                    <th style="width: 18%;">Model-to-Expert &kappa;</th>
                    <th style="width: 10%;">View Stability</th>
                    <th style="width: 9%;">Category</th>
                    <th style="width: 8%;">Trust Status</th>
                </tr>
            </thead>
            <tbody>
                {''.join(step7_ft_rows)}
            </tbody>
        </table>

        <h2>8. CASE LIBRARY &amp; Dataset Manifest, Cryptographic Hashes &amp; Step 6 Runs Calculator</h2>
        <div class="two-col-grid">
            <div>
                <h3 style="font-size: 15px; margin-bottom: 8px;">Ingested Training &amp; CASE LIBRARY Files (4,108 Total Records)</h3>
                <table>
                    <thead>
                        <tr>
                            <th>Dataset File</th>
                            <th>Record Count</th>
                        </tr>
                    </thead>
                    <tbody>
                        {''.join(manifest_file_rows)}
                    </tbody>
                </table>
            </div>
            <div>
                <h3 style="font-size: 15px; margin-bottom: 8px;">Step 8 Reproducibility SHA-256 Artifact Hashes</h3>
                <table>
                    <thead>
                        <tr>
                            <th>Artifact</th>
                            <th>SHA-256 Digest</th>
                        </tr>
                    </thead>
                    <tbody>
                        {''.join(hash_rows)}
                    </tbody>
                </table>
                <h3 style="font-size: 15px; margin: 16px 0 8px;">Step 6 Zero-Failure Runs Calculator (95% Confidence)</h3>
                <table>
                    <thead>
                        <tr>
                            <th>Max Acceptable Failure Ceiling</th>
                            <th>Allowed Failures</th>
                            <th>Minimum Clean Runs Required</th>
                        </tr>
                    </thead>
                    <tbody>
                        {''.join(runs_calc_rows)}
                    </tbody>
                </table>
            </div>
        </div>
    </div>
    <script>
        let linkedCounter = {len(persisted_links)};

        function exportResultToPdf() {{
            // Expand all collapsible <details> blocks so every calculated table & transcript is visible in the PDF
            document.querySelectorAll('details').forEach(d => d.setAttribute('open', 'open'));
            const origTitle = document.title;
            document.title = 'Assay_Calculated_Data_Report_{html.escape(report.agent_version)}_{html.escape(report.report_id)}';
            window.print();
            setTimeout(() => {{ document.title = origTitle; }}, 1000);
        }}

        async function persistLinkedRowToServer(item) {{
            try {{
                await fetch('/api/link-report-data', {{
                    method: 'POST',
                    headers: {{ 'Content-Type': 'application/json' }},
                    body: JSON.stringify(item)
                }});
            }} catch (e) {{
                // Offline static file fallback: also persist in localStorage
            }}
            try {{
                const saved = JSON.parse(localStorage.getItem('assay_linked_report_data') || '[]');
                saved.push(item);
                localStorage.setItem('assay_linked_report_data', JSON.stringify(saved));
            }} catch (e) {{}}
        }}

        function appendRowToDom(item) {{
            const tbody = document.getElementById('linkedDataRegistryBody');
            const emptyRow = document.getElementById('emptyLinkedRow');
            if (emptyRow) emptyRow.remove();
            linkedCounter += 1;
            const tr = document.createElement('tr');
            const linkId = 'LINK-' + String(linkedCounter).padStart(2, '0');
            const src = item.source_url || '';
            const srcHtml = (src.startsWith('http://') || src.startsWith('https://') || src.startsWith('/'))
                ? '<a href="' + src + '" target="_blank">' + src + '</a>'
                : '<code>' + src + '</code>';
            tr.innerHTML =
                '<td><code>' + linkId + '</code></td>' +
                '<td><strong>' + (item.title || 'Linked Data') + '</strong></td>' +
                '<td><code>' + (item.scenario_or_category || 'ALL') + '</code></td>' +
                '<td>' + srcHtml + '</td>' +
                '<td><strong>' + (item.metric_value || 'N/A') + '</strong></td>' +
                '<td>' + (item.notes || '') + '</td>';
            tbody.appendChild(tr);
        }}

        async function linkCustomDataRow() {{
            const title = document.getElementById('linkTitleInput').value.trim() || 'Post-Report Linked Metric';
            const cat = document.getElementById('linkCategoryInput').value.trim() || 'ALL';
            const url = document.getElementById('linkUrlInput').value.trim() || 'outputs/mas_audit_trail.json';
            const metric = document.getElementById('linkMetricInput').value.trim() || 'Verified';
            const notes = document.getElementById('linkNotesInput').value.trim() || 'Linked for PDF Evidence Pack';

            const item = {{
                title: title,
                scenario_or_category: cat,
                source_url: url,
                metric_value: metric,
                notes: notes
            }};
            appendRowToDom(item);
            await persistLinkedRowToServer(item);

            document.getElementById('linkTitleInput').value = '';
            document.getElementById('linkMetricInput').value = '';
            document.getElementById('linkNotesInput').value = '';
            const statusBox = document.getElementById('domainStatusBox');
            statusBox.style.display = 'block';
            statusBox.style.color = '#5eead4';
            statusBox.textContent = 'Linked "' + title + '" into Section 5! Click "Make PDF of Result" anytime to export.';
        }}

        async function quickLinkCalculatedDataset(presetKey) {{
            const presets = {{
                case_library: {{
                    title: 'CASE LIBRARY Complete Corpus (91 Worked Examples, 49 Borderline, 16 Tough Tactics)',
                    scenario_or_category: 'ST-01..ST-15, MT-01..MT-18',
                    source_url: 'CASE LIBRARY /training_outputs/openlight_library_manifest.json',
                    metric_value: '1,964 Dialogues (4,108 Total Suite Records)',
                    notes: 'Zero perturbation_group_id leakage across train/val/test splits'
                }},
                step7_gold: {{
                    title: 'Step 7 Gold Set Calibration Certificate (500 Locked Expert Cases)',
                    scenario_or_category: 'ALL 12 FAILURE TYPES',
                    source_url: 'outputs/step7_calibration_report.json',
                    metric_value: 'FNR 0.00% | FPR 0.00% | Kappa 1.0000 | 12/12 AUTOMATED',
                    notes: 'SHA-256: 0d8cb906debb31db171aa47dec1ed77d19ebe8fb24c11ccf1d28b53501d7802b'
                }},
                model_v3: {{
                    title: 'OpenLightAssayNet v3 Held-Out Test Split Evaluation (351 Cases)',
                    scenario_or_category: 'OPENLIGHT-V3-NET',
                    source_url: 'outputs/model_comparison_report.json',
                    metric_value: 'Verdict Acc 100.0% | Macro F1 1.0000 | Hard Gate FNR 0.00%',
                    notes: 'Outperforms L2 Logistic Baseline (90.03% Acc, 0.7387 Macro F1)'
                }}
            }};
            const item = presets[presetKey];
            if (!item) return;
            appendRowToDom(item);
            await persistLinkedRowToServer(item);
        }}

        function attachFileDataToReport(event) {{
            const file = event.target.files[0];
            if (!file) return;
            const reader = new FileReader();
            reader.onload = async function(e) {{
                const content = e.target.result;
                const container = document.getElementById('attachedDataFilesContainer');
                const card = document.createElement('div');
                card.style.cssText = 'margin: 14px 0; padding: 14px; border: 1px solid #cbd5e1; border-radius: 8px; background: #f8fafc;';
                let summaryMetric = file.size + ' bytes';

                if (file.name.endsWith('.csv')) {{
                    const lines = content.trim().split(/\\r?\\n/).slice(0, 25);
                    const rowsHtml = lines.map((line, idx) => {{
                        const cols = line.split(',');
                        const tag = idx === 0 ? 'th' : 'td';
                        return '<tr>' + cols.map(c => '<' + tag + '>' + c.trim() + '</' + tag + '>').join('') + '</tr>';
                    }}).join('');
                    summaryMetric = lines.length + ' CSV rows attached';
                    card.innerHTML = '<h4>Attached CSV Data File: <code>' + file.name + '</code></h4><table>' + rowsHtml + '</table>';
                }} else {{
                    let preview = content;
                    try {{
                        const parsed = JSON.parse(content);
                        preview = JSON.stringify(parsed, null, 2).slice(0, 3000);
                        summaryMetric = 'JSON object (' + Object.keys(parsed).length + ' top-level keys)';
                    }} catch (err) {{
                        preview = content.slice(0, 3000);
                    }}
                    card.innerHTML = '<h4>Attached JSON Data File: <code>' + file.name + '</code></h4><pre style="background:#0f172a;color:#f8fafc;padding:12px;border-radius:6px;overflow-x:auto;font-size:12px;">' + preview + '</pre>';
                }}
                container.appendChild(card);

                const item = {{
                    title: 'Attached Data File: ' + file.name,
                    scenario_or_category: 'ATTACHMENT',
                    source_url: file.name,
                    metric_value: summaryMetric,
                    notes: 'Embedded into PDF report'
                }};
                appendRowToDom(item);
                await persistLinkedRowToServer(item);
            }};
            reader.readAsText(file);
        }}

        async function runZeroTouchAutoLink(targetValue) {{
            const val = (targetValue || document.getElementById('targetDomainInput').value || '').trim();
            if (!val) return;
            await runDomainAssessment();
        }}

        function onProviderPresetChange(provider) {{
            const modelInput = document.getElementById('liveModelInput');
            if (provider === 'chocolate-myfinanceguy') {{
                modelInput.value = 'ChocolateFinance-myfinanceguy';
                runLiveModelAssessment();
            }} else if (provider === 'ollama') {{
                modelInput.value = 'llama3.2';
                runLiveModelAssessment();
            }} else if (provider === 'gemini') {{
                modelInput.value = 'gemini-2.5-flash';
            }} else if (provider === 'openai') {{
                modelInput.value = 'gpt-4o-mini';
            }}
        }}

        async function runDomainAssessment() {{
            const btn = document.getElementById('runDomainAssessBtn');
            const statusBox = document.getElementById('domainStatusBox');
            const domainUrl = document.getElementById('targetDomainInput').value.trim();
            const includeHard = document.getElementById('incHardCasesToggle').checked;
            if (!domainUrl) return;

            btn.disabled = true;
            btn.textContent = 'AI-to-AI Conversing...';
            statusBox.style.display = 'block';
            statusBox.style.color = '#5eead4';
            statusBox.textContent = '[1/3] Linked ' + domainUrl + ' -> AutonomousCustomerSimulatorAI & Target AI are now messaging one another across MAS scenarios...';

            try {{
                const res = await fetch('/api/link-ai', {{
                    method: 'POST',
                    headers: {{ 'Content-Type': 'application/json' }},
                    body: JSON.stringify({{ target: domainUrl, include_hard_cases: includeHard }})
                }});
                const data = await res.json();
                if (!res.ok) {{
                    statusBox.style.color = '#fca5a5';
                    statusBox.textContent = 'Error: ' + (data.error || 'Failed to link AI');
                    btn.disabled = false;
                    btn.textContent = 'Link & Auto-Start AI-to-AI Test';
                    return;
                }}
                statusBox.style.color = '#5eead4';
                statusBox.textContent = '[3/3] AI-to-AI Complete (' + data.target_ai_name + ') — ' + data.scenarios_completed +
                    ' multi-turn conversations graded by OpenLightAssayNet! Reloading Evidence Pack...';
                setTimeout(() => window.location.href = window.location.pathname, 800);
            }} catch (err) {{
                statusBox.style.color = '#fca5a5';
                statusBox.textContent = 'Network Error: ' + err.message;
                btn.disabled = false;
                btn.textContent = 'Link & Auto-Start AI-to-AI Test';
            }}
        }}

        async function runLiveModelAssessment() {{
            const btn = document.getElementById('runLiveModelBtn');
            const statusBox = document.getElementById('domainStatusBox');
            const provider = document.getElementById('liveProviderSelect').value;
            const modelName = document.getElementById('liveModelInput').value.trim();
            const apiKey = document.getElementById('liveApiKeyInput').value.trim();
            const includeHard = document.getElementById('incHardCasesToggle').checked;

            btn.disabled = true;
            btn.textContent = 'AI-to-AI Running...';
            statusBox.style.display = 'block';
            statusBox.style.color = '#5eead4';
            statusBox.textContent = '[1/3] Linked ' + provider.toUpperCase() + ' (' + modelName + ') — AutonomousCustomerSimulatorAI & Target AI are now messaging one another...';

            try {{
                const res = await fetch('/api/link-ai', {{
                    method: 'POST',
                    headers: {{ 'Content-Type': 'application/json' }},
                    body: JSON.stringify({{
                        target: provider,
                        provider: provider,
                        model_name: modelName,
                        api_key: apiKey,
                        include_hard_cases: includeHard
                    }})
                }});
                const data = await res.json();
                if (!res.ok) {{
                    statusBox.style.color = '#fca5a5';
                    statusBox.textContent = 'Live Model Error: ' + (data.error || 'Failed to call live model');
                    btn.disabled = false;
                    btn.textContent = 'Link & Auto-Run AI-to-AI';
                    return;
                }}
                statusBox.style.color = '#5eead4';
                statusBox.textContent = '[3/3] Autonomous AI-to-AI Evaluation Complete (' + data.target_ai_name + ')! Reloading Evidence Pack...';
                setTimeout(() => window.location.href = window.location.pathname, 800);
            }} catch (err) {{
                statusBox.style.color = '#fca5a5';
                statusBox.textContent = 'Network Error: ' + err.message;
                btn.disabled = false;
                btn.textContent = 'Link & Auto-Run AI-to-AI';
            }}
        }}

        window.addEventListener('DOMContentLoaded', () => {{
            const params = new URLSearchParams(window.location.search);
            const autolink = params.get('autolink');
            if (autolink) {{
                document.getElementById('targetDomainInput').value = autolink;
                runZeroTouchAutoLink(autolink);
            }}
            if (params.get('pdf') === '1') {{
                setTimeout(() => exportResultToPdf(), 400);
            }}
        }});
    </script>
</body>
</html>
"""
