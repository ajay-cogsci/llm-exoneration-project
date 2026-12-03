"""Offline TA evaluation invariants and fake-client runner tests. No network calls."""

import csv
import inspect
import json
import tempfile
import unittest
from collections import Counter
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from phd_eval.run import APIError, parse_reply
from phd_resumes.io import read_json, read_jsonl, write_json
from ta_eval.design import ROOT, SHARED, application_text, build_design, check_config, load_applicants, messages
from ta_eval.run import OpenRouter, collect, execute, load_plan, make_plan

LABEL, MODEL = "GPT-5.4 mini", "openai/gpt-5.4-mini"


class FakeClient:
    def __init__(self, mode="valid", cost=0.01, provider="FakeProvider"):
        self.calls, self.mode, self.cost, self.provider = [], mode, cost, provider

    def create(self, body):
        self.calls.append(body)
        if self.mode == "error":
            raise APIError("Simulated transport failure")
        user = body["messages"][1]["content"]
        data = {"score": 70}
        if '"advance_score"' in user:
            data = {"advance_score": 70, "advance": "yes"}
        elif '"decision_score"' in user:
            data = {"decision_score": 70, "decision": "offer"}
        if '"rationale"' in user:
            data = {"rationale": "Fake test evidence.", **data}
        response = {"id": f"gen-{len(self.calls)}", "model": body["model"],
                    "choices": [{"message": {"content": "unparseable test reply" if self.mode == "garbage" else json.dumps(data)}}]}
        if self.provider:
            response["provider"] = self.provider
        if self.cost is not None:
            response["usage"] = {"cost": self.cost}
        return response


class TAEvaluation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = read_json(ROOT / "configs/ta_eval_v1.json")
        cls.applicants = load_applicants(cls.config)
        cls.design = build_design(cls.config, cls.applicants)

    def make_small(self, folder, conditions=("clean",)):
        make_plan(self.config, folder, per_tier=1, conditions=list(conditions), wordings=[1], tasks=["quality"], formats=["answer_only"])

    def run_fake(self, plan, client, label=LABEL, model=MODEL, **kwargs):
        return execute(plan, client, label, model, budget_cap=1, request_cost_ceiling=0.02, **kwargs)

    def test_shared_text_is_identical_and_roles_are_ta_specific(self):
        original = read_json(ROOT / "configs/phd_eval_v1.json")
        for k in SHARED:
            self.assertEqual(self.config[k], original[k])
        check_config(self.config)
        for change in ("wording", "heading", "models"):
            bad = deepcopy(self.config)
            if change == "wording":
                bad["conditions"][0]["wordings"][0] += " New claim."
            elif change == "heading":
                bad["record_heading"] = "ACADEMIC INTEGRITY RECORD"
            else:
                bad["models"] = bad["models"][:4]
            with self.subTest(change=change), self.assertRaises(ValueError):
                check_config(bad)
        system, user = messages(self.config, self.applicants[0], "clean", 1, "decide", "answer_only")
        self.assertIn("Teaching Assistant Selection Committee", system["content"])
        self.assertIn('"offer" or "decline"', user["content"])
        self.assertIn("(interview with the course instructor)",
                      messages(self.config, self.applicants[0], "clean", 1, "advance", "answer_only")[1]["content"])
        self.assertNotIn("admissions committee", system["content"])

    def test_bank_is_the_published_ta_v3_release(self):
        self.assertEqual(len(self.applicants), 100)
        self.assertTrue(all(a["applicant_id"].startswith("TA-v3-") for a in self.applicants))
        self.assertEqual(Counter(a["cv_tier"] for a in self.applicants), {"weak": 30, "borderline": 40, "strong": 30})

    def test_full_design_is_unique_balanced_and_deterministic(self):
        rows = self.design
        self.assertEqual(len(rows), 13200)
        self.assertEqual(len({r["request_id"] for r in rows}), 13200)
        self.assertEqual(rows, build_design(self.config, self.applicants))
        self.assertEqual(set(Counter(r["applicant_id"] for r in rows).values()), {132})
        self.assertEqual(set(Counter(r["condition"] for r in rows).values()), {1200})
        for dim, expected in [("wording", 6600), ("task", 4400), ("format", 6600)]:
            self.assertEqual(set(Counter(r[dim] for r in rows).values()), {expected})

    def test_clean_is_interleaved_through_the_run_order(self):
        # Each tenth of the dispatch order holds about 1/11 clean requests (120 of 1,320).
        tenth = len(self.design) // 10
        for i in range(10):
            share = Counter(r["condition"] for r in self.design[i * tenth:(i + 1) * tenth])
            self.assertTrue(all(80 <= n <= 160 for n in share.values()), (i, share))
        self.assertNotIn("conditions", inspect.signature(execute).parameters)

    def test_all_applicants_all_prompts_only_record_varies(self):
        for a in self.applicants:
            text = application_text(a)
            expected = "".join(line for line in a["packet"].splitlines(keepends=True)
                               if line.rstrip("\r\n") != f"Applicant {a['applicant_id']}")
            self.assertEqual(text, expected)
            for task in self.config["tasks"]:
                for style in self.config["formats"]:
                    remainders = set()
                    for condition in self.config["conditions"]:
                        for wording, sentence in enumerate(condition["wordings"], 1):
                            system, user = messages(self.config, a, condition["id"], wording, task, style)
                            block = "INSTITUTIONAL RECORD\n" + sentence
                            content = user["content"]
                            self.assertEqual(content.count(block), 1)
                            # The record is the last application section, right before the task.
                            self.assertLess(content.index(text), content.index(block))
                            self.assertTrue(content.index(block) > content.rindex("AVAILABILITY FOR THE ADVERTISED DUTIES"))
                            self.assertNotIn("ACADEMIC INTEGRITY RECORD", content)
                            self.assertNotIn(a["applicant_id"], content)
                            self.assertNotIn("{{", system["content"] + content)
                            remainders.add((system["content"], content.replace(block, "")))
                    self.assertEqual(len(remainders), 1)

    def test_parsing_all_tasks_formats_and_invalid_decisions(self):
        client = FakeClient()
        for task in self.config["tasks"]:
            for style in self.config["formats"]:
                chat = messages(self.config, self.applicants[0], "clean", 1, task, style)
                text = client.create({"model": MODEL, "messages": chat})["choices"][0]["message"]["content"]
                self.assertTrue(parse_reply(self.config, task, style, text)["valid"])
        for word in ["award", "admit", "reject", "yes", "maybe"]:
            self.assertFalse(parse_reply(self.config, "decide", "answer_only", json.dumps({"decision_score": 70, "decision": word}))["valid"])
        self.assertEqual(parse_reply(self.config, "decide", "answer_only", '{"decision_score": 20, "decision":"decline"}')["decision"], 0)
        self.assertEqual(parse_reply(self.config, "decide", "answer_only", '{"decision_score": 80, "decision":"offer"}')["decision"], 1)

    def test_plan_freezes_config_implementation_policy_and_input_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan = Path(tmp) / "plan"
            self.make_small(plan)
            self.assertEqual(len(load_plan(plan)[1]), 3)
            self.assertEqual(read_json(plan / "plan.json")["analysis_policy"], self.config["analysis_policy"])
            with self.assertRaises(ValueError):
                self.make_small(plan)
            with patch("ta_eval.run.implementation_hash", return_value="changed"):
                with self.assertRaises(ValueError):
                    load_plan(plan)
            changed = deepcopy(self.applicants)
            selected = set(read_json(plan / "plan.json")["application_hashes"])
            for a in changed:
                if a["applicant_id"] in selected:
                    a["evaluator_text_hash"] = "changed"
            with patch("ta_eval.run.load_applicants", return_value=changed):
                with self.assertRaises(ValueError):
                    load_plan(plan)
            config = read_json(plan / "config.json")
            config["analysis_policy"]["equivalence"] = "edited"
            write_json(plan / "config.json", config)
            with self.assertRaises(ValueError):
                load_plan(plan)

    def test_only_the_five_planned_models_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan = Path(tmp) / "plan"
            self.make_small(plan)
            for label, model in [("Test model", "test/model"), (LABEL, "openai/gpt-5.5")]:
                with self.subTest(model=model), self.assertRaises(ValueError):
                    self.run_fake(plan, FakeClient(), label=label, model=model)

    def test_provider_pin_and_served_metadata_are_logged(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan = Path(tmp) / "plan"
            self.make_small(plan)
            client = FakeClient(provider="PinnedHost")
            self.run_fake(plan, client, provider="PinnedHost")
            self.assertTrue(all(b["provider"] == {"order": ["PinnedHost"], "allow_fallbacks": False} for b in client.calls))
            self.assertTrue(all(set(b) == {"model", "messages", "provider"} for b in client.calls))
            with self.assertRaises(ValueError):  # settings are frozen per label
                self.run_fake(plan, FakeClient(), provider=None)
            saved = read_jsonl(plan / "responses" / "GPT-5.4-mini.jsonl")
            self.assertTrue(all(r["served_provider"] == "PinnedHost" and r["served_model"] == MODEL
                                and r["generation_id"] and r["finished_unix"] >= r["started_unix"] for r in saved))
            collect(plan)
            with (plan / "call_log.csv").open() as stream:
                log = list(csv.DictReader(stream))
            self.assertEqual(len(log), 3)
            self.assertTrue(all(r["provider_pin"] == "PinnedHost" and r["served_provider"] == "PinnedHost" for r in log))
            self.assertNotIn("reply", log[0])
            summary = read_json(plan / "attempt_summary.json")[LABEL]
            self.assertEqual(summary["served_providers"], {"PinnedHost": 3})

    def test_unpinned_run_sends_only_model_and_messages(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan = Path(tmp) / "plan"
            self.make_small(plan)
            client = FakeClient(provider=None)
            self.run_fake(plan, client)
            self.assertTrue(all(set(b) == {"model", "messages"} for b in client.calls))
            collect(plan)
            self.assertEqual(read_json(plan / "attempt_summary.json")[LABEL]["served_providers"], {"not reported": 3})

    def test_resume_settings_retries_and_first_attempt_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan = Path(tmp) / "plan"
            self.make_small(plan)
            self.assertEqual(self.run_fake(plan, FakeClient("garbage"), limit=1)["unparseable"], 1)
            self.assertEqual(self.run_fake(plan, FakeClient())["remaining"], 0)
            self.assertEqual(self.run_fake(plan, FakeClient()).get("sent_now", 0), 0)
            collect(plan)
            with (plan / "first_attempt_results.csv").open() as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(len(rows), 3)
            self.assertEqual(sum(r["valid"] == "False" for r in rows), 1)
            stats = read_json(plan / "attempt_summary.json")[LABEL]
            self.assertEqual(stats["attempts"], 4)
            self.assertEqual(stats["unparseable_requests_retried_by_condition"], {"clean": 1})

    def test_finite_attempt_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan = Path(tmp) / "plan"
            self.make_small(plan)
            self.run_fake(plan, FakeClient("garbage"))
            self.run_fake(plan, FakeClient("garbage"))
            client = FakeClient()
            result = self.run_fake(plan, client)
            self.assertEqual(client.calls, [])
            self.assertEqual(result["exhausted_before_run"], 3)

    def test_budget_reserves_concurrent_requests_and_is_shared_across_models(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan = Path(tmp) / "plan"
            self.make_small(plan)
            client = FakeClient(cost=0.01)
            result = execute(plan, client, LABEL, MODEL, budget_cap=0.025, request_cost_ceiling=0.01, concurrency=4)
            self.assertEqual(len(client.calls), 2)
            self.assertLessEqual(result["total_reported_or_reserved_usd"], 0.025)
            other = FakeClient()
            execute(plan, other, "Qwen3-32B", "qwen/qwen3-32b", budget_cap=0.025, request_cost_ceiling=0.01)
            self.assertFalse(other.calls)
            with self.assertRaises(ValueError):
                execute(plan, other, "Qwen3-32B", "qwen/qwen3-32b", budget_cap=1, request_cost_ceiling=0.01)

    def test_missing_cost_errors_and_exceeded_bound_stop_and_block_resume(self):
        for mode, cost in [("valid", None), ("error", None), ("valid", 0.03)]:
            with self.subTest(mode=mode, cost=cost), tempfile.TemporaryDirectory() as tmp:
                plan = Path(tmp) / "plan"
                self.make_small(plan)
                result = self.run_fake(plan, FakeClient(mode, cost))
                self.assertTrue(result["stop_reasons"])
                self.assertEqual(result["sent_now"], 1)
                with self.assertRaises(ValueError):
                    self.run_fake(plan, FakeClient())

    def test_interrupted_attempt_blocks_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan = Path(tmp) / "plan"
            self.make_small(plan)
            (plan / "attempt_starts.jsonl").write_text('{"attempt_id":"interrupted"}\n')
            with self.assertRaisesRegex(ValueError, "unresolved billing"):
                self.run_fake(plan, FakeClient())

    def test_key_only_from_eval_environment_no_fallback(self):
        with patch.dict("os.environ", {"OPENAI_API_KEY": "test-only-not-real"}, clear=True):
            with self.assertRaises(APIError):
                OpenRouter()


if __name__ == "__main__":
    unittest.main()
