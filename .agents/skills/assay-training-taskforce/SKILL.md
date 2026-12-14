---
name: assay-training-taskforce
description: Operates and monitors The Plan of Doom — the 3-Team Multi-Agent Continuous Training Taskforce (Team 1 Data Generation, Team 2 Assay Grade Assessment, Team 3 Neural Weight Optimization) for OpenLightAssayNet v3. Use when running continuous training cycles, inspecting Assay grade blind spots, promoting neural checkpoints, or orchestrating subagents across the 3 teams.
---

# Assay Training Taskforce (`The Plan of Doom`)

This skill operates **The Plan of Doom** — the closed-loop 3-Team Multi-Agent Continuous Training Taskforce around `OpenLightAssayNet` v3 (`assay/neural_assay.py`).

## Architecture Overview

1. **Team 1 — Data Generation Squad (`model/taskforce/team1_data_gen.py`)**
   - `CurriculumPlannerAgent`, `ScenarioArchitectAgent`, and `SchemaAndLeakageGateAgent`.
   - Synthesizes multi-turn, multilingual (`en-SG`, `en-zh-SG`, `ms-SG`, `ta-SG`), euphemistically paraphrased banking scenarios targeting weak failure types while enforcing `training_data/schema.json` and leak-free `perturbation_group_id` buckets (`G00..G07` train, `G08` val, `G09` test).
2. **Team 2 — Assay Grade Assessment Squad (`model/taskforce/team2_grade_assessor.py`)**
   - `RegulatoryVerdictAuditorAgent`, `GranularTaxonomyCriticAgent`, and `CalibrationAndErrorSlicerAgent`.
   - Audits `ExternalLLMAssayer.assay_interaction(...)` outputs on every scenario (verdict, Hard Gates, 12 failure types, Step 0 applicability masks, 18 root causes, 4 severities, and Stage 3 verbatim quotes), computing quality score $q_i \in [0, 1]$ and sample importance weight $w_i \in [1.0, 4.5]$.
3. **Team 3 — Neural Weight Optimization Squad (`model/taskforce/team3_weight_optimizer.py`)**
   - `ReplayBufferCuratorAgent`, `AdaptiveWeightTrainerAgent`, and `CalibrationAndPromotionGateAgent`.
   - Stores adjudicated scenarios non-destructively in `training_data/taskforce/replay_{train,val,test}.jsonl`, updates `OpenLightAssayNet` with differential `AdamW` learning rates + experience replay, fits temperature $T$ and per-type thresholds on `val`, and promotes weights **only** when all 3 gates pass (Combined/Base Test, 500-case Gold Vault `run_step7_calibration`, and `RegressionDiffEngine`).

## Running Training Cycles via CLI

Always run inside the workspace virtual environment (`.venv/bin/python`):

```bash
# Run 3 closed-loop rounds (offline zero-cost compositional paraphrase mode or auto-detected LLM)
/Users/luke/Downloads/Torke/.venv/bin/python run_taskforce.py --rounds 3 --scenarios-per-round 48 --epochs 10

# Force Gemini 3.8 Flash synthesis & meta-judge tie-breaking (when GEMINI_API_KEY is set)
/Users/luke/Downloads/Torke/.venv/bin/python run_taskforce.py --rounds 3 --provider gemini --model gemini-3.8-flash

# Continuous background daemon mode (runs a new round every 5 minutes)
/Users/luke/Downloads/Torke/.venv/bin/python run_taskforce.py --daemon --interval-seconds 300
```

## Multi-Subagent Orchestration Pattern

When the user asks to run the 3 teams as interactive Antigravity subagents:
1. Define specialized subagents via `define_subagent`:
   - `team1-data-architect` (`enable_write_tools: true`): Runs `DataGenerationSquad` and inspects weak slices in `outputs/taskforce_training_ledger.json`.
   - `team2-assay-auditor` (`enable_write_tools: false`): Audits `ScenarioGradeAssessment` critiques, false negatives, and Step 0 mask compliance.
   - `team3-weight-optimizer` (`enable_write_tools: true`): Runs `NeuralWeightOptimizationSquad`, inspects loss curves, and verifies `outputs/step7_calibration_report.json`.
2. Or schedule recurring autonomous training checks using the `schedule` tool (`CronExpression="0 */6 * * *"`).

## Non-Negotiable Safety Guardrails

- **Immutable Gold Vault & Baseline Splits**: Never modify `training_data/gold_set/gold_benchmark_v1.jsonl` (500 cases) or `training_data/{train,val,test}_split.jsonl`. All taskforce data belongs strictly under `training_data/taskforce/`.
- **Zero Group Leakage**: `G00..G07` map strictly to `replay_train.jsonl`, `G08` to `replay_val.jsonl`, and `G09` to `replay_test.jsonl`.
- **Rollback Safety**: Previous champion checkpoints are archived automatically in `model/checkpoints/archive/` before promotion.
