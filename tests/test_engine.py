import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from demo_data import build_demo  # noqa: E402
from engine import Audit, opinion_for  # noqa: E402

CHECKLIST = ROOT / "checklists" / "healthcare_it_grc.json"


def new_audit():
    return Audit.from_checklist(CHECKLIST, entity="T", site="T", lead_auditor="T",
                                period_start="2026-01-01", period_end="2026-06-30")


class Opinion(unittest.TestCase):
    def test_low_score_is_no_assurance_even_with_a_critical_finding(self):
        self.assertTrue(opinion_for(40, {"critical": 2}).startswith("No assurance"))

    def test_critical_finding_caps_a_good_score_at_limited(self):
        self.assertTrue(opinion_for(97, {"critical": 1}).startswith("Limited"))


class Counting(unittest.TestCase):
    def test_not_applicable_is_not_counted_as_tested(self):
        a = new_audit()
        a.record("ISG-01", "compliant")
        a.record("ISG-02", "not_applicable")
        self.assertEqual(a.overall()["tested"], 1)


class FileReview(unittest.TestCase):
    def test_late_target_needs_a_reason(self):
        a = new_audit()
        late = (date.today() + timedelta(days=45)).isoformat()
        full = dict(observation="o", sample_size="s", evidence_ref="WP", root_cause="c",
                    risk_statement="r", corrective_action="a", action_owner="x", due_date=late)
        a.record("IAM-01", "non_compliant", **full)
        self.assertTrue(any("deadline" in i for _, i in a.file_review()))
        a.record("IAM-01", "non_compliant", due_date_reason="Agreed, interim control in place")
        self.assertEqual(a.file_review(), [])

    def test_pass_without_evidence_is_reported(self):
        a = new_audit()
        a.record("ISG-01", "compliant")
        self.assertEqual({i for _, i in a.file_review()},
                         {"observation missing", "sample missing", "evidence reference missing"})

    def test_worked_example_passes_its_own_review(self):
        self.assertEqual(build_demo(CHECKLIST).file_review(), [])


class Programme(unittest.TestCase):
    def setUp(self):
        self.fw = new_audit().framework
        self.checks = [c for s in self.fw["sections"] for c in s["checks"]]

    def test_size(self):
        self.assertEqual((len(self.fw["sections"]), len(self.checks)), (14, 58))

    def test_every_listed_framework_is_mapped(self):
        keys = {k for c in self.checks for k in c["mappings"]}
        self.assertEqual(keys, {"iso27001", "dspt", "cyber_essentials", "uk_gdpr",
                                "hipaa_security"})
        self.assertEqual(len(self.fw["primary_frameworks"]), len(keys))

    def test_dspt_mapping_uses_the_ten_standards(self):
        for c in self.checks:
            ref = c["mappings"].get("dspt")
            if ref and ref != "All standards":
                for n in ref.replace("Standard ", "").split(", "):
                    self.assertIn(int(n), range(1, 11), c["id"])


if __name__ == "__main__":
    unittest.main()
