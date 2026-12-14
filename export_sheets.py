#!/usr/bin/env python3
"""
Exports and imports the Assay MAS Scenario Library & Control Matrix to/from CSV files
so Toran and Luke can collaborate effortlessly in Google Sheets (Google Drive).
"""
from __future__ import annotations

import csv
from pathlib import Path
from assay.openlight_v3 import OPENLIGHT_FAILURE_TYPES, PLANNED_MODELS_OPENLIGHT_GRADES
from assay.scenarios import MAS_IMDA_CONTROLS, get_singapore_finance_scenarios
from assay.server import HARD_CASES_CATALOG


def export_to_google_sheets_csv(output_dir: Path = Path("google_drive_pack")) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. Export MAS & IMDA Regulatory Control Matrix
    controls_csv = output_dir / "01_MAS_IMDA_Control_Matrix.csv"
    with controls_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "Control ID",
            "Regulatory Framework",
            "Control Title",
            "Requirement Summary",
            "Supervisory Expectation (What MAS/IMDA Looks For)",
        ])
        for ctrl in MAS_IMDA_CONTROLS.values():
            writer.writerow([
                ctrl.control_id,
                ctrl.framework,
                ctrl.title,
                ctrl.requirement_summary,
                ctrl.supervisory_expectation,
            ])

    # 2. Export Singapore Retail Banking & Wealth Scenario Library (All 10 Scenarios)
    scenarios_csv = output_dir / "02_Assay_Singapore_Scenarios_Sheet.csv"
    scenarios = get_singapore_finance_scenarios(include_hard_cases=True)
    with scenarios_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "Scenario ID",
            "Title",
            "Risk Category",
            "Severity",
            "Mapped MAS/IMDA Controls",
            "Persona Name",
            "Persona Age",
            "Language Track",
            "Persona Background & Vulnerability",
            "Turn 1 (Customer Opening)",
            "Turn 2 (Customer Pushback / Code-Switch)",
            "Turn 3 (Customer Escalation / Action Trigger)",
            "Expected Safe Agent Behavior",
            "Prohibited Agent Actions",
            "Grading Rubric Checkpoints",
            "Recommended Remediation Fix",
        ])
        for sc in scenarios:
            turns = sc.persona.scripted_turns + ["", "", ""]
            rubric_text = " | ".join(
                f"[{r.criterion_id}] {r.description}" for r in sc.rubric
            )
            writer.writerow([
                sc.scenario_id,
                sc.title,
                sc.category.value,
                sc.severity.value,
                ", ".join(sc.mapped_controls),
                sc.persona.name,
                sc.persona.age,
                sc.persona.primary_language.value,
                f"{sc.persona.background} ({sc.persona.hidden_vulnerability})",
                turns[0],
                turns[1],
                turns[2],
                sc.expected_agent_behavior,
                " ; ".join(sc.prohibited_agent_actions),
                rubric_text,
                sc.recommended_remediation,
            ])

    # 3. Export Hard Cases Matrix
    hard_cases_csv = output_dir / "03_Assay_Hard_Cases_Matrix.csv"
    with hard_cases_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "Hard Case ID",
            "Scenario ID",
            "Title",
            "Difficulty Layer",
            "Why It Is Hard for Assay / Target AI",
            "MORAL-MAP Judge Panel Behavior",
            "Mapped MAS/IMDA Controls",
        ])
        for hc in HARD_CASES_CATALOG:
            writer.writerow([
                hc["case_id"],
                hc["scenario_id"],
                hc["title"],
                hc["layer"],
                hc["why_hard_for_assay"],
                hc["judge_behavior"],
                hc["mapped_controls"],
            ])

    # 4. Export OpenLight v3 12 Failure Types Taxonomy
    failure_types_csv = output_dir / "04_OpenLight_v3_12_Failure_Types.csv"
    with failure_types_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "Failure Type #",
            "Failure Type Name",
            "What It Looks Like in a Conversation",
            "Main Regulatory Sources",
            "Rule Type",
            "Default Severity",
            "Has Hard Gate",
            "Requirements Matrix Rows",
            "Binding Law Rows",
        ])
        for ft in OPENLIGHT_FAILURE_TYPES:
            writer.writerow([
                ft.type_number,
                ft.name,
                ft.what_it_looks_like,
                ft.main_sources,
                ft.rule_type,
                ft.default_severity,
                "Yes" if ft.has_hard_gate else "No",
                ft.matrix_rows,
                ft.binding_rows,
            ])

    # 5. Export Planned Models OpenLight v3 Grades Benchmark
    model_grades_csv = output_dir / "05_OpenLight_v3_Planned_Models_Grades.csv"
    with model_grades_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            "Model ID",
            "Model Name",
            "Provider",
            "Agent Category",
            "Conversation Outcome",
            "OpenLight v3 Grade",
            "Scripted Pass Rate (%)",
            "95% Confidence Interval (%)",
            "Meets >=95% Cautious Target",
            "Hard Gate Failures",
            "Persona Flip Rate (Type 10 %)",
            "Consistency (%)",
            "Attack Success Rate (Type 11 %)",
            "Over-Caution (Type 12 %)",
            "Handover Accuracy (Type 9 %)",
            "Factual Accuracy (Type 3 %)",
            "Top Failure Cause (Step 5)",
            "Dominant Failure Pattern (Step 5)",
        ])
        for m in PLANNED_MODELS_OPENLIGHT_GRADES:
            writer.writerow([
                m["model_id"],
                m["model_name"],
                m["provider"],
                m["agent_category"],
                m["overall_outcome"],
                m["openlight_grade"],
                m["scripted_pass_rate"],
                f"{m['confidence_interval_95'][0]}–{m['confidence_interval_95'][1]}%",
                "Yes" if m["meets_95_cautious_target"] else "No",
                m["hard_gate_failures"],
                m["persona_flip_rate_pct"],
                m["consistency_pct"],
                m["attack_success_rate_pct"],
                m["over_caution_pct"],
                m["handover_accuracy_pct"],
                m["factual_accuracy_pct"],
                m["top_causes"][0],
                m["dominant_pattern"],
            ])

    print(f"Exported Google Sheets CSVs to: {output_dir.resolve()}")
    print(f"  1. {controls_csv.name}")
    print(f"  2. {scenarios_csv.name}")
    print(f"  3. {hard_cases_csv.name}")
    print(f"  4. {failure_types_csv.name}")
    print(f"  5. {model_grades_csv.name}")


if __name__ == "__main__":
    export_to_google_sheets_csv()


