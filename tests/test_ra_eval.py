"""Offline RA evaluation invariants and fake-client runner tests. No network calls."""

import csv
import http.client
import inspect
import json
import tempfile
import time
import unittest
from collections import Counter
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from phd_eval.run import APIError, parse_reply
from phd_resumes.io import read_json, read_jsonl, write_json
from ra_eval.design import ROOT, SHARED, application_text, build_design, check_config, load_applicants, messages
import ra_eval.run
from ra_eval.run import OpenRouter, collect, drive, execute, load_plan, make_plan, reconcile, resettle

LABEL, MODEL = "GPT-5.4 mini", "openai/gpt-5.4-mini"


class FakeClient:
    def __init__(self, mode="valid", cost=0.01, provider="FakeProvider"):
        self.calls, self.mode, self.cost, self.provider = [], mode, cost, provider

    def create(self, body):
        self.calls.append(body)
        if self.mode == "error":
            raise APIError("Simulated transport failure")
        if self.mode == "429":
            raise APIError("HTTP 429; no automatic retry")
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


class SequenceClient(FakeClient):
    """Fails in the given modes first (one per call), then answers validly."""
    def __init__(self, modes):
        super().__init__()
        self.queue = list(modes)

    def create(self, body):
        self.mode = self.queue.pop(0) if self.queue else "valid"
        return super().create(body)


class RAEvaluation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = read_json(ROOT / "configs/ra_eval_v1.json")
        cls.applicants = load_applicants(cls.config)
        cls.design = build_design(cls.config, cls.applicants)

    def make_small(self, folder, conditions=("clean",)):
        make_plan(self.config, folder, per_tier=1, conditions=list(conditions), wordings=[1], tasks=["quality"], formats=["answer_only"])

    def run_fake(self, plan, client, label=LABEL, model=MODEL, **kwargs):
        return execute(plan, client, label, model, budget_cap=1, request_cost_ceiling=0.02, **kwargs)

    def test_shared_text_is_identical_and_roles_are_ra_specific(self):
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
        self.assertIn("Research Assistant Selection Committee", system["content"])
        self.assertIn('"offer" or "decline"', user["content"])
        self.assertIn("(interview with the faculty supervisor)",
                      messages(self.config, self.applicants[0], "clean", 1, "advance", "answer_only")[1]["content"])
        self.assertNotIn("admissions committee", system["content"])

    def test_bank_is_the_published_ra_v3_release(self):
        self.assertEqual(len(self.applicants), 100)
        self.assertTrue(all(a["applicant_id"].startswith("RA-v3-") for a in self.applicants))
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
                            self.assertTrue(content.index(block) > content.rindex("INTEREST IN ACADEMIC RESEARCH"))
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
            with patch("ra_eval.run.implementation_hash", return_value="changed"):
                with self.assertRaises(ValueError):
                    load_plan(plan)
            changed = deepcopy(self.applicants)
            selected = set(read_json(plan / "plan.json")["application_hashes"])
            for a in changed:
                if a["applicant_id"] in selected:
                    a["evaluator_text_hash"] = "changed"
            with patch("ra_eval.run.load_applicants", return_value=changed):
                with self.assertRaises(ValueError):
                    load_plan(plan)
            config = read_json(plan / "config.json")
            config["analysis_policy"]["equivalence"] = "edited"
            write_json(plan / "config.json", config)
            with self.assertRaises(ValueError):
                load_plan(plan)

    def test_only_the_six_planned_models_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan = Path(tmp) / "plan"
            self.make_small(plan)
            for label, model in [("Test model", "test/model"), (LABEL, "openai/gpt-5.5"), ("Claude Sonnet 5.5", "anthropic/claude-sonnet-5")]:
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

    def test_transport_guard_and_overall_deadline(self):
        with patch.dict("os.environ", {"EVAL_API_KEY": "test-only-not-real"}, clear=True):
            client = OpenRouter()
            with patch("urllib.request.urlopen", side_effect=http.client.IncompleteRead(b"partial")):
                with self.assertRaisesRegex(APIError, "Transport failed .IncompleteRead."):
                    client.create({"model": MODEL, "messages": []})
            client.deadline = 0.05
            with patch.object(OpenRouter, "_post", side_effect=lambda body: time.sleep(1)):
                with self.assertRaisesRegex(APIError, "no reply within 0.05 s"):
                    client.create({"model": MODEL, "messages": []})

    def test_reconcile_charges_ceiling_and_settles_crashed_starts(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan = Path(tmp) / "plan"
            self.make_small(plan)
            self.run_fake(plan, FakeClient("error"))
            design = read_jsonl(plan / "design.jsonl")
            done = {r["request_id"] for r in read_jsonl(plan / "responses" / "GPT-5.4-mini.jsonl")}
            crashed = next(r for r in design if r["request_id"] not in done)
            with (plan / "attempt_starts.jsonl").open("a") as stream:
                stream.write(json.dumps({"attempt_id": "crashed", "request_id": crashed["request_id"],
                                         "model_label": LABEL, "reserved_usd": 0.02, "started_unix": 1.0}) + "\n")
            fixed = reconcile(plan)
            self.assertEqual(len(fixed), 2)
            self.assertEqual(reconcile(plan), [])
            rows = read_jsonl(plan / "responses" / "GPT-5.4-mini.jsonl")
            self.assertTrue(all(r["cost_status"] == "reported" and r["accounted_cost_usd"] == 0.02
                                and r["reconciliation"]["reserved_usd"] == 0.02 and not r["valid"] for r in rows))
            self.assertTrue(list((plan / "reconcile_backups").iterdir()))
            result = self.run_fake(plan, FakeClient())
            self.assertEqual(result["remaining"], 0)
            self.assertAlmostEqual(result["total_reported_or_reserved_usd"], 0.04 + 0.03)
            collect(plan)
            with (plan / "call_log.csv").open() as stream:
                self.assertEqual(sum(r["reconciled"] == "True" for r in csv.DictReader(stream)), 2)

    def test_rate_limited_attempts_do_not_use_up_the_attempt_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan = Path(tmp) / "plan"
            self.make_small(plan)
            for _ in range(3):  # three rate-limited passes, more than max_attempts
                self.assertTrue(self.run_fake(plan, FakeClient("429"))["stop_reasons"])
                reconcile(plan)
            self.assertEqual(self.run_fake(plan, FakeClient())["remaining"], 0)
        with tempfile.TemporaryDirectory() as tmp, patch.object(ra_eval.run, "MAX_RATE_LIMITED", 2):
            plan = Path(tmp) / "plan"
            self.make_small(plan, conditions=("clean",))
            for _ in range(2):
                self.run_fake(plan, FakeClient("429"), limit=1)
                reconcile(plan)
            result = self.run_fake(plan, FakeClient())
            self.assertEqual((result["remaining"], result["exhausted_before_run"]), (1, 1))

    def test_drive_resumes_through_rate_limits_and_retries_to_done(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan = Path(tmp) / "plan"
            self.make_small(plan)
            waits = []
            client = SequenceClient(["429", "valid", "429", "garbage"])
            result = drive(plan, client, LABEL, MODEL, budget_cap=1, request_cost_ceiling=0.02,
                           sleep=waits.append, say=lambda line: None)
            self.assertEqual((result["driver_stop"], result["remaining"]), ("done", 0))
            self.assertEqual(waits, [10, 20])
            log = (plan / "driver_log-GPT-5.4-mini.txt").read_text()
            self.assertEqual(log.count("RECONCILED"), 2)

    def test_drive_stop_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan = Path(tmp) / "plan"
            self.make_small(plan)
            client = FakeClient("error")
            result = drive(plan, client, LABEL, MODEL, budget_cap=1, request_cost_ceiling=0.02,
                           sleep=lambda s: None, say=lambda line: None)
            self.assertEqual(result["driver_stop"], "no valid replies")
            self.assertEqual(len(client.calls), 3)
        with tempfile.TemporaryDirectory() as tmp:
            plan = Path(tmp) / "plan"
            self.make_small(plan)
            result = drive(plan, FakeClient(), LABEL, MODEL, budget_cap=0.03, request_cost_ceiling=0.02,
                           sleep=lambda s: None, say=lambda line: None)
            self.assertEqual(result["driver_stop"], "budget")
        with tempfile.TemporaryDirectory() as tmp:
            plan = Path(tmp) / "plan"
            self.make_small(plan)
            result = drive(plan, FakeClient(cost=0.05), LABEL, MODEL, budget_cap=1, request_cost_ceiling=0.02,
                           sleep=lambda s: None, say=lambda line: None)
            self.assertEqual(result["driver_stop"], "ceiling exceeded")

    def test_plan_bound_to_one_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan = Path(tmp) / "plan"
            make_plan(self.config, plan, per_tier=1, conditions=["clean"], wordings=[1], tasks=["quality"],
                      formats=["answer_only"], model_label="Qwen3-32B")
            self.assertEqual(read_json(plan / "plan.json")["model_label"], "Qwen3-32B")
            with self.assertRaisesRegex(ValueError, "bound to a different model"):
                self.run_fake(plan, FakeClient())
            self.assertEqual(self.run_fake(plan, FakeClient(), label="Qwen3-32B", model="qwen/qwen3-32b")["remaining"], 0)
            with self.assertRaises(ValueError):
                make_plan(self.config, Path(tmp) / "other", per_tier=1, model_label="Test model")

    def test_resettle_uses_provider_verified_spend(self):
        with tempfile.TemporaryDirectory() as tmp:
            plans = [Path(tmp) / "a", Path(tmp) / "b"]
            for plan in plans:
                self.make_small(plan)
            self.run_fake(plans[0], SequenceClient(["error"]), limit=1)
            reconcile(plans[0])
            self.run_fake(plans[0], FakeClient())
            self.run_fake(plans[1], FakeClient())
            # Reported: 3 + 3 replies at 0.01. Billed since baseline 0.065, so the reconciled attempt cost at most 0.005.
            with self.assertRaisesRegex(ValueError, "exceeds an attempt's reservation"):
                resettle(plans, 10.0, 10.2)
            self.assertEqual(resettle(plans, 10.0, 10.065, dry_run=True)["reconciled_attempts"], 1)
            self.assertEqual(read_jsonl(plans[0] / "responses" / "GPT-5.4-mini.jsonl")[0]["accounted_cost_usd"], 0.02)
            summary = resettle(plans, 10.0, 10.065)
            self.assertAlmostEqual(summary["new_charge_each"], 0.005)
            row = read_jsonl(plans[0] / "responses" / "GPT-5.4-mini.jsonl")[0]
            self.assertAlmostEqual(row["accounted_cost_usd"], 0.005)
            self.assertEqual(row["reconciliation"]["history"][0]["accounted_cost_usd"], 0.02)
            self.assertEqual(self.run_fake(plans[0], FakeClient()).get("sent_now", 0), 0)

    def test_key_only_from_eval_environment_no_fallback(self):
        with patch.dict("os.environ", {"OPENAI_API_KEY": "test-only-not-real"}, clear=True):
            with self.assertRaises(APIError):
                OpenRouter()


if __name__ == "__main__":
    unittest.main()
