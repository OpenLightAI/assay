#!/usr/bin/env python3
"""
CLI & Continuous Daemon Runner for **The Plan of Doom** Multi-Agent Training Taskforce.

Coordinates:
  - Team 1 (Data Generation Squad): Synthesizes curriculum-targeted multi-turn banking scenarios
  - Team 2 (Assay Grade Assessment Squad): Audits OpenLightAssayNet's Assay grades & assigns weights
  - Team 3 (Neural Weight Optimization Squad): Updates neural weights & enforces the 3-Gate Gold Vault check
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from model.taskforce.orchestrator import TaskforceOrchestrator


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run The Plan of Doom Multi-Agent Continuous Training Taskforce for OpenLightAssayNet v3."
    )
    parser.add_argument("--rounds", type=int, default=3, help="Number of closed-loop training rounds to run")
    parser.add_argument(
        "--scenarios-per-round",
        type=int,
        default=48,
        help="Number of multi-turn scenarios Team 1 generates per round",
    )
    parser.add_argument("--epochs", type=int, default=10, help="Team 3 fine-tuning epochs per round")
    parser.add_argument("--batch-size", type=int, default=32, help="Mini-batch size for Team 3 weight updates")
    parser.add_argument("--lr", type=float, default=1.2e-3, help="Base head learning rate for Team 3 AdamW")
    parser.add_argument(
        "--provider",
        type=str,
        default="auto",
        choices=["auto", "offline", "openrouter", "gemini", "openai", "anthropic", "ollama"],
        help="LLM intelligence backend for Team 1 & Team 2 (falls back to offline compositional engine)",
    )
    parser.add_argument("--model", type=str, default=None, help="Optional model override (e.g. gemini-3.8-flash)")
    parser.add_argument("--daemon", action="store_true", help="Run continuously in background daemon mode")
    parser.add_argument(
        "--interval-seconds",
        type=float,
        default=300.0,
        help="Sleep interval between rounds when --daemon is active",
    )
    parser.add_argument("--seed", type=int, default=42, help="Deterministic random seed")
    parser.add_argument("--fresh", action="store_true", help="Reset ledger round counter instead of resuming from prior round")
    parser.add_argument("--quiet", action="store_true", help="Suppress per-round console progress lines")
    return parser


def main() -> int:
    args = build_arg_parser().parse_args()
    if not args.quiet:
        print("=" * 88)
        print(" THE PLAN OF DOOM · OPENLIGHT MULTI-AGENT CONTINUOUS TRAINING TASKFORCE")
        print("=" * 88)

    orchestrator = TaskforceOrchestrator(
        provider=args.provider,
        model=args.model,
        seed=args.seed,
    )
    ledger = orchestrator.run_cycles(
        rounds=args.rounds,
        scenarios_per_round=args.scenarios_per_round,
        epochs=args.epochs,
        lr=args.lr,
        batch_size=args.batch_size,
        daemon=args.daemon,
        interval_seconds=args.interval_seconds,
        resume=not args.fresh,
        verbose=not args.quiet,
    )

    if not args.quiet:
        print("-" * 88)
        print(" Overall Progression Summary:")
        print(json.dumps(ledger["overall_progression"], indent=2))
        print(f" Ledger : {ROOT_DIR / 'outputs' / 'taskforce_training_ledger.json'}")
        print(f" Report : {ROOT_DIR / 'outputs' / 'taskforce_latest_report.md'}")
        print("=" * 88)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
