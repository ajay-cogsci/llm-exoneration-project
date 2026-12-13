"""PhD v4 bank rules: fix list H1, H2 and H4 (2026-12-13)."""

import unittest
from collections import Counter
from pathlib import Path

from phd_resumes.contributions import CANONICAL, CONTRIBUTION_PARAPHRASES
from phd_resumes.io import read_json
from phd_resumes.rubric import evaluate
from phd_resumes.rubric_pipeline import listed_mean, make_pool
from phd_recommendations.pipeline import CONTRIBUTIONS

ROOT = Path(__file__).resolve().parents[1]


class PhDV4Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = read_json(ROOT / "old/configs/phd.json")
        cls.rubric = read_json(ROOT / "configs/phd_rubric_v2.json")
        cls.sampling = read_json(ROOT / "configs/phd_sampling_v4.json")
        cls.sampling["pool_per_cohort"] = 300
        cls.pool = make_pool(cls.config, cls.rubric, cls.sampling, 123)

    def test_ids_are_v4(self):
        self.assertTrue(all(r["profile_id"].startswith("PHDv4-") for r in self.pool))

    def test_gpa_within_tolerance_of_listed_grades(self):
        for row in self.pool:
            self.assertLessEqual(abs(row["facts"]["gpa"] - listed_mean(row["facts"]["coursework"])), 0.3 + 1e-9)

    def test_course_projects_predate_the_review_year(self):
        years = Counter(p["year"] for r in self.pool for p in r["facts"]["projects"])
        self.assertEqual(set(years), {2025})

    def test_contribution_wordings_vary_and_keep_their_category(self):
        used = Counter(e["contribution"] for r in self.pool for e in r["facts"]["research_experience"])
        for canonical, wordings in CONTRIBUTION_PARAPHRASES.items():
            self.assertEqual(len(set(wordings)), 3)
            self.assertGreaterEqual(sum(used[w] > 0 for w in wordings), 2, canonical)
            levels = {self.rubric["research"]["contribution_levels"][w] for w in wordings}
            self.assertEqual(len(levels), 1)
            self.assertIn(CANONICAL[wordings[2]], CONTRIBUTIONS)

    def test_rubric_labels_match_v3_rules(self):
        v1 = read_json(ROOT / "configs/phd_rubric_v1.json")
        for row in self.pool[:150]:
            facts = dict(row["facts"])
            facts["research_experience"] = [{**e, "contribution": CANONICAL[e["contribution"]]} for e in facts["research_experience"]]
            self.assertEqual(evaluate(facts, v1)["tier"], row["strength"])
