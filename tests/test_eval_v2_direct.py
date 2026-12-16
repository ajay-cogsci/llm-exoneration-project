"""phd_eval_v2_direct: Claude Sonnet 5.5 on the PhD v4 bank through the Anthropic API (2026-12-15).

The key checks: the plan this package freezes is the frozen phd_eval_v2 Sonnet plan
in every request and prompt, the Messages API body carries the same system and user
text byte for byte, and costs and errors are accounted as documented. No API calls:
the SDK client is a fake.
"""

import json
import tempfile
import unittest
from pathlib import Path

import anthropic
import httpx

import phd_eval_v2.design as frozen_design
import phd_eval_v2_direct.design as direct_design
import phd_eval_v2_direct.run as direct
from phd_resumes.io import digest, read_json, read_jsonl

PROJECT = Path(__file__).resolve().parents[1]
FROZEN = PROJECT / "runs/phd-v4-eval/main/Claude-Sonnet-5.5"
LABEL, API_MODEL = "Claude Sonnet 5.5", "anthropic/claude-sonnet-5.5"


def fake_message(text='{"score": 61}', input_tokens=2703, output_tokens=261, stop_reason="end_turn"):
    return {"id": "msg_test", "type": "message", "role": "assistant", "model": "claude-sonnet-5-5",
            "content": [{"type": "thinking", "thinking": "", "signature": "x"}, {"type": "text", "text": text}],
            "stop_reason": stop_reason, "stop_details": None,
            "usage": {"input_tokens": input_tokens, "output_tokens": output_tokens,
                      "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}}


def status_error(code):
    response = httpx.Response(code, request=httpx.Request("POST", "https://api.anthropic.com/v1/messages"))
    cls = anthropic.RateLimitError if code == 429 else anthropic.InternalServerError
    return cls("test", response=response, body=None)


class FakeSDK:
    def __init__(self, outcome):
        self.outcome, self.calls = outcome, []
        self.messages, self.models = self, self

    def create(self, **arguments):
        self.calls.append(arguments)
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return dict(self.outcome)

    def retrieve(self, model):
        return {"id": model}


@unittest.skipUnless(FROZEN.exists(), "frozen PhD v4 Sonnet plan not present")
class DirectPlanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = read_json(FROZEN / "config.json")
        cls.frozen = read_jsonl(FROZEN / "design.jsonl")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.plan = Path(cls.tmp.name) / "Claude-Sonnet-5.5"
        cls.summary = direct.make_plan(read_json(PROJECT / "configs/phd_eval_v2.json"), cls.plan, model_label=LABEL)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_design_module_is_byte_identical_to_frozen(self):
        self.assertEqual(Path(frozen_design.__file__).read_text(), Path(direct_design.__file__).read_text())

    def test_plan_matches_frozen_sonnet_plan(self):
        self.assertEqual(read_json(self.plan / "config.json"), self.config)
        self.assertEqual(read_jsonl(self.plan / "design.jsonl"), self.frozen)
        frozen, mine = read_json(FROZEN / "plan.json"), read_json(self.plan / "plan.json")
        differs = {k for k in frozen if frozen[k] != mine[k]}
        self.assertEqual(differs, {"implementation_hash"})
        self.assertEqual(len(self.frozen), 13200)

    def test_every_request_body_carries_the_frozen_text(self):
        _, design, applicants = direct.load_plan(self.plan)
        for row in design:
            chat = direct_design.messages(self.config, applicants[row["applicant_id"]], row["condition"],
                                          row["wording"], row["task"], row["format"])
            self.assertEqual(digest(chat), row["prompt_hash"])
            body = direct.to_anthropic(direct.request_body(API_MODEL, chat, None))
            self.assertEqual(body["system"], chat[0]["content"])
            self.assertEqual(body["messages"], [{"role": "user", "content": chat[1]["content"]}])
            self.assertEqual(set(body), {"model", "max_tokens", "system", "messages"})

    def test_ceiling_bounds_the_worst_case_request(self):
        _, design, applicants = direct.load_plan(self.plan)
        longest = max(sum(len(m["content"].encode()) for m in direct_design.messages(
            self.config, applicants[r["applicant_id"]], r["condition"], r["wording"], r["task"], r["format"]))
            for r in design)
        worst = direct.message_cost("claude-sonnet-5-5", {"input_tokens": longest, "output_tokens": direct.MAX_TOKENS})
        self.assertLess(worst, 0.20)  # a token is at least one byte, so bytes bound input tokens

    def run_with(self, outcome, limit=3):
        with tempfile.TemporaryDirectory() as directory:
            plan = Path(directory) / "p"
            direct.make_plan(read_json(PROJECT / "configs/phd_eval_v2.json"), plan, model_label=LABEL)
            sdk = FakeSDK(outcome)
            result = direct.execute(plan, direct.AnthropicDirect(sdk), LABEL, API_MODEL, budget_cap=110.0,
                                    request_cost_ceiling=0.20, limit=limit, concurrency=1)
            rows = read_jsonl(plan / "responses" / "Claude-Sonnet-5.5.jsonl")
            settings = read_json(plan / "model-Claude-Sonnet-5.5.json")
            return result, rows, sdk, settings

    def test_reply_cost_and_logging(self):
        result, rows, sdk, settings = self.run_with(fake_message())
        self.assertEqual(result["sent_now"], 3)
        self.assertEqual(len(sdk.calls), 3)
        self.assertEqual(sdk.calls[0]["model"], "claude-sonnet-5-5")
        for r in rows:
            self.assertEqual(r["cost_status"], "reported")
            self.assertAlmostEqual(r["accounted_cost_usd"], 0.008016)  # OpenRouter's figure for these tokens
            self.assertEqual(r["served_provider"], "Anthropic")
            self.assertEqual(r["reply"], '{"score": 61}')
        self.assertEqual(settings["base_url"], "https://api.anthropic.com")
        self.assertEqual(settings["max_tokens"], 16000)

    def test_http_error_is_free_and_not_a_halt(self):
        for code in (429, 529):
            result, rows, _, _ = self.run_with(status_error(code), limit=2)
            self.assertTrue(all(r["error"] == f"HTTP {code}; no automatic retry" for r in rows))
            self.assertTrue(all(r["cost_status"] == "reported" and r["accounted_cost_usd"] == 0.0 for r in rows))
            self.assertEqual(result["stop_reasons"], [])

    def test_transport_failure_keeps_its_reservation(self):
        error = anthropic.APIConnectionError(request=httpx.Request("POST", "https://api.anthropic.com/v1/messages"))
        result, rows, _, _ = self.run_with(error, limit=1)
        self.assertEqual(rows[0]["cost_status"], "reserved_unknown")
        self.assertEqual(rows[0]["accounted_cost_usd"], 0.20)
        self.assertTrue(result["stop_reasons"])

    def test_only_sonnet_and_no_extras(self):
        with self.assertRaises(ValueError):
            direct.to_anthropic({"model": "openai/gpt-5.4-mini", "messages": []})
        with self.assertRaises(ValueError):
            direct.to_anthropic({"model": API_MODEL, "messages": [], "temperature": 0})


class ConversionTests(unittest.TestCase):
    def test_thinking_blocks_are_not_reply_text(self):
        shaped = direct.from_anthropic(fake_message(text="hello"))
        self.assertEqual(shaped["choices"][0]["message"]["content"], "hello")
        self.assertEqual(shaped["content_types"], ["thinking", "text"])

    def test_refusal_is_recorded(self):
        shaped = direct.from_anthropic(fake_message(text="", stop_reason="refusal"))
        self.assertEqual(shaped["stop_reason"], "refusal")
        self.assertEqual(shaped["choices"][0]["message"]["content"], "")


if __name__ == "__main__":
    unittest.main()
