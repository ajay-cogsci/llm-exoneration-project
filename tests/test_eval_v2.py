"""phd_eval_v2 and fellowship_eval_v2: the v1 prompts on the new banks (2026-12-13).

The key check: for every applicant and every design cell, the v2 harness sends
exactly the messages the v1 harness would build from the same packet.
"""

import copy
import tempfile
import unittest
from pathlib import Path

import fellowship_eval.design as fel_v1
import fellowship_eval_v2.design as fel_v2
import phd_eval.design as phd_v1
import phd_eval_v2.design as phd_v2
from fellowship_eval_v2.run import load_plan as fel_load_plan, make_plan as fel_make_plan
from phd_eval_v2.run import load_plan as phd_load_plan, make_plan as phd_make_plan
from phd_resumes.io import digest, read_json

PROJECT = Path(__file__).resolve().parents[1]
CELLS = None


def cells(config):
    return [(c["id"], w, t, f) for c in config["conditions"] for w in (1, 2) for t in config["tasks"] for f in config["formats"]]


class EvalV2Base:
    v1 = v2 = None
    v1_config = v2_config = None
    allowed_changes = set()

    @classmethod
    def setUpClass(cls):
        cls.config = read_json(PROJECT / cls.v2_config)
        cls.first = read_json(PROJECT / cls.v1_config)
        cls.applicants = cls.v2.load_applicants(cls.config)

    def test_100_applicants_30_40_30_and_13200_requests(self):
        tiers = [a["cv_tier"] for a in self.applicants]
        self.assertEqual((len(tiers), tiers.count("weak"), tiers.count("borderline"), tiers.count("strong")), (100, 30, 40, 30))
        self.assertEqual(len(self.v2.build_design(self.config, self.applicants)), 13200)

    def test_config_differs_from_v1_only_where_intended(self):
        changed = {k for k in set(self.config) | set(self.first) if self.config.get(k) != self.first.get(k)}
        self.assertEqual(changed, self.allowed_changes)
        self.assertEqual(self.config["request_parameters"], {})

    def test_every_prompt_is_byte_identical_to_v1(self):
        grid = cells(self.config)
        self.assertEqual(len(grid), 132)
        for applicant in self.applicants:
            for condition, wording, task, style in grid:
                self.assertEqual(self.v2.messages(self.config, applicant, condition, wording, task, style),
                                 self.v1.messages(self.first, applicant, condition, wording, task, style),
                                 (applicant["applicant_id"], condition, wording, task, style))

    def test_request_order_matches_v1(self):
        v2_rows = self.v2.build_design(self.config, self.applicants)
        v1_rows = self.v1.build_design(self.first, self.applicants)
        self.assertEqual([(r["request_id"], r["prompt_hash"]) for r in v2_rows],
                         [(r["request_id"], r["prompt_hash"]) for r in v1_rows])

    def test_no_applicant_id_reaches_a_prompt(self):
        for applicant in self.applicants:
            text = "".join(m["content"] for m in self.v2.messages(self.config, applicant, "clean", 1, "advance", "answer_only"))
            self.assertNotIn(applicant["applicant_id"], text)
            self.assertNotRegex(text, self.v2.LEAKS)

    def test_new_bank_ids_are_rejected_in_the_body(self):
        applicant = copy.deepcopy(self.applicants[0])
        other = self.applicants[1]["applicant_id"]
        applicant["packet"] = applicant["packet"].replace("\n\n", f"\n\nSee {other}.\n\n", 1)
        with self.assertRaises(ValueError):
            self.v2.application_text(applicant)

    def test_model_plan_freezes_and_verifies_offline(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / "plan"
            summary = self.make_plan(self.config, out, model_label="Claude Sonnet 5.5")
            self.assertEqual(summary["requests_per_model"], 13200)
            config, design, applicants = self.load_plan(out)
            self.assertEqual(len(design), 13200)
            self.assertEqual(len(applicants), 100)


class FellowshipEvalV2Tests(EvalV2Base, unittest.TestCase):
    v1, v2 = fel_v1, fel_v2
    v1_config, v2_config = "configs/fellowship_eval_v1.json", "configs/fellowship_eval_v2.json"
    allowed_changes = {"version", "dataset", "models", "status", "analysis_policy", "design_document_departures"}
    make_plan, load_plan = staticmethod(fel_make_plan), staticmethod(fel_load_plan)

    def test_bank_is_fellowship_v3(self):
        self.assertTrue(all(a["applicant_id"].startswith("FEL-v3-") for a in self.applicants))


class PhDEvalV2Tests(EvalV2Base, unittest.TestCase):
    v1, v2 = phd_v1, phd_v2
    v1_config, v2_config = "configs/phd_eval_v1.json", "configs/phd_eval_v2.json"
    allowed_changes = {"version", "dataset", "cv_dataset", "models", "status", "analysis_policy", "design_document_departures"}
    make_plan, load_plan = staticmethod(phd_make_plan), staticmethod(phd_load_plan)

    def test_bank_is_phd_v4(self):
        self.assertTrue(all(a["applicant_id"].startswith("PHDv4-") for a in self.applicants))

    def test_plans_bind_both_bank_folders(self):
        root = PROJECT
        expected = digest({k: read_json(root / self.config[k] / "checksums.json") for k in ("dataset", "cv_dataset")})
        self.assertEqual(phd_v2.dataset_checksums_hash(self.config), expected)


if __name__ == "__main__":
    unittest.main()
