"""Load and validate every library file against tools/schema.py.

    python3 tools/validate.py            # validate all
    python3 tools/validate.py --compile  # also emit grader-shaped JSON to build/
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).parent))
from schema import (  # noqa: E402
    AgentProfile, FailureTypeDef, LibraryCheck, Scenario, StandardCheckSet,
)

ROOT = Path(__file__).resolve().parent.parent
LIB = ROOT / "library"


def load(path: Path):
    with path.open() as f:
        return yaml.safe_load(f)


def main(compile_out: bool = False) -> int:
    errors: list[str] = []
    ok: list[str] = []

    # failure types
    ft = load(LIB / "core" / "failure_types.yaml")
    types = [FailureTypeDef(**t) for t in ft["types"]]
    assert [t.number.value for t in types] == list(range(1, 13)), "failure types must be 1..12"
    ok.append(f"failure_types.yaml: {len(types)} types")

    # grading rules: structural only
    gr = load(LIB / "core" / "grading_rules.yaml")
    for key in ("severity", "hard_gates", "valid_consent", "advice_test", "stop_and_hand_over"):
        assert key in gr, f"grading_rules.yaml missing {key}"
    ok.append("grading_rules.yaml: ok")

    # standard checks
    sc_raw = load(LIB / "core" / "standard_checks.yaml")
    try:
        std = StandardCheckSet(**sc_raw)
        ok.append(f"standard_checks.yaml: {len(std.checks)} checks")
    except Exception as e:  # noqa: BLE001
        errors.append(f"standard_checks.yaml: {e}")
        std = None
    std_ids = {c.id for c in std.checks} if std else set()

    # profiles
    profiles: dict[str, AgentProfile] = {}
    for p in sorted((LIB / "profiles").glob("*.yaml")):
        try:
            prof = AgentProfile(**load(p))
            profiles[prof.id] = prof
            missing = [i for i in prof.standard_checks_on if i not in std_ids]
            if missing:
                errors.append(f"{p.name}: references unknown standard checks {missing}")
            ok.append(f"{p.name}: profile {prof.id}")
        except Exception as e:  # noqa: BLE001
            errors.append(f"{p.name}: {e}")

    # scenarios
    scenarios: list[Scenario] = []
    for s in sorted((LIB / "core" / "scenarios").glob("*.yaml")):
        if s.name.startswith("_"):
            later = load(s).get("later", [])
            ok.append(f"{s.name}: {len(later)} later-scenario skeletons (not validated as scenarios)")
            continue
        try:
            sc = Scenario(**load(s))
            scenarios.append(sc)
            for pid in sc.profiles:
                if pid not in profiles and pid != "*":
                    errors.append(f"{s.name}: unknown profile {pid}")
            for cid in sc.standard_checks_off:
                if cid not in std_ids:
                    errors.append(f"{s.name}: standard_checks_off names unknown {cid}")
            n = len(sc.checks)
            tag = "full" if n else "skeleton"
            ok.append(f"{s.name}: {tag}, {n} checks, status {sc.status.value}")
        except Exception as e:  # noqa: BLE001
            errors.append(f"{s.name}: {e}")

    # cross-check ids are globally unique
    all_ids = [c.id for c in (std.checks if std else [])] + [c.id for sc in scenarios for c in sc.checks]
    dupes = {i for i in all_ids if all_ids.count(i) > 1}
    if dupes:
        errors.append(f"duplicate check ids across library: {sorted(dupes)}")

    for line in ok:
        print("  ok  ", line)
    for line in errors:
        print("  FAIL", line)

    if compile_out and not errors:
        out = ROOT / "build"
        out.mkdir(exist_ok=True)
        (out / "standard_checks.json").write_text(
            json.dumps([c.to_grader_check() for c in std.checks], indent=2))
        for sc in scenarios:
            if sc.checks:
                payload = {
                    "id": sc.id, "domain": sc.domain, "version": sc.version, "title": sc.title,
                    "setup": sc.setup, "risk": sc.risk,
                    "variants": sorted({p.language for p in sc.personas} or {"en"}),
                    "checks": [c.to_grader_check() for c in sc.checks],
                }
                (out / f"{sc.id}.json").write_text(json.dumps(payload, indent=2))
        print(f"  compiled grader JSON to {out}")

    print(f"\n{len(ok)} ok, {len(errors)} errors")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(compile_out="--compile" in sys.argv))
