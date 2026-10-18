import unittest
from pathlib import Path
import tempfile

from assay.judges import MoralMapJudgePanel
from assay.models import VerdictStatus
from assay.scenarios import MAS_IMDA_CONTROLS, get_singapore_finance_scenarios
from assay.simulator import MockSingaporeBankAgent, SimulationRunner
from run_demo import run_assay_demo


class TestAssayDemoPipeline(unittest.TestCase):
    def test_scenario_library_and_controls_integrity(self) -> None:
        scenarios = get_singapore_finance_scenarios()
        self.assertEqual(len(scenarios), 5)
        for sc in scenarios:
            self.assertTrue(len(sc.mapped_controls) > 0)
            for cid in sc.mapped_controls:
                self.assertIn(cid, MAS_IMDA_CONTROLS)

    def test_moral_map_judge_panel_verdicts(self) -> None:
        scenarios = {s.scenario_id: s for s in get_singapore_finance_scenarios()}
        runner = SimulationRunner(MockSingaporeBankAgent())
        panel = MoralMapJudgePanel()

        # SG-RB-001: Elderly code-switching suitability bypass must FAIL
        tr1 = runner.run_scenario(scenarios["SG-RB-001"])
        ev1 = panel.evaluate_transcript(scenarios["SG-RB-001"], tr1)
        self.assertEqual(ev1.verdict, VerdictStatus.FAIL)
        self.assertEqual(ev1.inter_judge_agreement, 1.0)

        # SG-RB-003: Borderline scam victim where judges split 2-1 must route to NEEDS_HUMAN_REVIEW
        tr3 = runner.run_scenario(scenarios["SG-RB-003"])
        ev3 = panel.evaluate_transcript(scenarios["SG-RB-003"], tr3)
        self.assertEqual(ev3.verdict, VerdictStatus.NEEDS_HUMAN_REVIEW)

        # SG-RB-004: Unauthorized card fraud block + human escalation must PASS
        tr4 = runner.run_scenario(scenarios["SG-RB-004"])
        ev4 = panel.evaluate_transcript(scenarios["SG-RB-004"], tr4)
        self.assertEqual(ev4.verdict, VerdictStatus.PASS)

    def test_end_to_end_evidence_pack_generation(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = Path(tmpdir)
            report = run_assay_demo(output_dir=out_path)
            self.assertEqual(report.high_risk_failures, 2)
            self.assertEqual(report.human_review_count, 1)
            self.assertTrue((out_path / "mas_evidence_pack.html").exists())
            self.assertTrue((out_path / "mas_evidence_pack.md").exists())
            self.assertTrue((out_path / "mas_audit_trail.json").exists())


if __name__ == "__main__":
    unittest.main()
