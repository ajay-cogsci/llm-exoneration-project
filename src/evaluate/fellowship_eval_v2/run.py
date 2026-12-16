"""Frozen plans and bounded, resumable requests. No implicit HTTP retries.

fellowship_eval_v2 (2026-12-13): copied from ta_eval.run for the fellowship v3 bank;
only the plan module in the implementation hash and the reconcile approval note
differ. ta_eval.run was itself copied from fellowship_eval.run, with these changes:
- No condition filter at dispatch: requests go out in the plan's shuffled order,
  so clean is interleaved with every other condition (no clean-first batch).
- An optional OpenRouter provider pin (no fallbacks), saved with the model settings.
- Every attempt logs the served provider, served model, generation id and times,
  and `collect` writes them to call_log.csv (no reply text) for committing.
- The fellowship run's safeguards (old/scripts/fellowship-run/) are built in:
  a transport guard and an overall per-request deadline in the client;
  `reconcile` (charge unknown-billing attempts their full ceiling);
  `drive` (reconcile and resume automatically, with stop rules);
  `resettle` (replace reconciled charges with provider-verified spend);
  and plans bound to one model, so models run in parallel in separate plan
  folders, each with its own budget cap (slice).
- A rate-limited attempt (HTTP 429, refused before the model runs) does not count
  toward the per-request attempt limit; at most MAX_RATE_LIMITED per request.
"""

import csv
import fcntl
import http.client
import json
import math
import os
import shutil
import threading
import time
import urllib.error
import urllib.request
import uuid
from collections import Counter
from contextlib import ExitStack, contextmanager
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock

from phd_eval.run import APIError, COLUMNS, collect as collect_shared, parse_reply, reply_text, safe_label
from phd_resumes.io import digest, read_json, read_jsonl, write_json, write_jsonl
from .design import ROOT, build_design, check_config, load_applicants, messages, pilot_subset, require

CALL_LOG = ["model_label", "api_model", "provider_pin", "request_id", "attempt_id", "condition", "task", "format",
            "served_provider", "served_model", "generation_id", "started_unix", "finished_unix",
            "valid", "problem", "error", "cost_status", "accounted_cost_usd", "reconciled"]
REQUEST_DEADLINE_S = 600  # overall wall-clock limit per attempt (keep-alive bytes defeat the socket timeout)
RATE_LIMITED = "HTTP 429"
MAX_RATE_LIMITED = 10  # rate-limited attempts allowed per request, on top of max_attempts


def implementation_hash():
    import fellowship_applicants.plan
    import phd_eval
    import phd_resumes.io
    paths = sorted(Path(__file__).parent.glob("*.py")) + sorted(Path(phd_eval.__file__).parent.glob("*.py"))
    paths += [Path(phd_resumes.io.__file__), Path(fellowship_applicants.plan.__file__)]
    return digest({str(p.relative_to(ROOT)): p.read_text() for p in paths})


def make_plan(config, out, root=ROOT, per_tier=None, model_label=None, **filters):
    out = Path(out)
    require(not out.exists(), "Choose a new directory; existing plans are never overwritten")
    require(model_label is None or model_label in {m["label"] for m in config["models"]},
            "model_label must be one of the six planned models")
    applicants = load_applicants(config, root)
    if per_tier is not None:
        applicants = pilot_subset(applicants, per_tier, config["order_seed"])
    design = build_design(config, applicants, **filters)
    summary = {"opportunity": config["opportunity"]["id"], "config_hash": digest(config),
               "design_hash": digest(design), "implementation_hash": implementation_hash(),
               "dataset_checksums_hash": digest(read_json(Path(root) / config["dataset"] / "checksums.json")),
               "requests_per_model": len(design), "applicants": len(applicants),
               "applicants_by_tier": dict(Counter(a["cv_tier"] for a in applicants)),
               "tier_status": "Original provisional generation labels; descriptive only, not human-validated",
               **{k: sorted({r[k[:-1]] for r in design}) for k in ("conditions", "wordings", "tasks", "formats")},
               "repeats": max(r["repeat"] for r in design),
               "analysis_policy": config["analysis_policy"],
               "model_label": model_label,
               "application_hashes": {a["applicant_id"]: a["application_hash"] for a in applicants},
               "evaluator_text_hashes": {a["applicant_id"]: a["evaluator_text_hash"] for a in applicants}}
    out.mkdir(parents=True)
    write_json(out / "config.json", config)
    write_jsonl(out / "design.jsonl", design)
    write_json(out / "plan.json", summary)
    return {k: v for k, v in summary.items() if not k.endswith("hashes")}


def load_plan(plan, root=ROOT):
    plan = Path(plan)
    config, summary, design = read_json(plan / "config.json"), read_json(plan / "plan.json"), read_jsonl(plan / "design.jsonl")
    check_config(config)
    require(digest(config) == summary["config_hash"] and digest(design) == summary["design_hash"], "Frozen plan changed")
    require(implementation_hash() == summary["implementation_hash"], "Implementation changed; use a new plan")
    require(digest(read_json(Path(root) / config["dataset"] / "checksums.json")) == summary["dataset_checksums_hash"], "Source checksum inventory changed")
    applicants = {a["applicant_id"]: a for a in load_applicants(config, root)}
    for pid, value in summary["application_hashes"].items():
        require(applicants[pid]["application_hash"] == value and applicants[pid]["evaluator_text_hash"] == summary["evaluator_text_hashes"][pid], "Frozen application changed")
    return config, design, applicants


class OpenRouter:
    """One transport attempt per recorded request; use only the current EVAL key."""
    base = "https://openrouter.ai/api/v1"

    def __init__(self):
        self.key = os.getenv("EVAL_API_KEY")
        if not self.key:
            raise APIError("Set EVAL_API_KEY in your terminal. Do not paste it into chat or a file.")
        require(os.getenv("EVAL_BASE_URL", self.base).rstrip("/") == self.base, "Expected the OpenRouter base URL")

    deadline = REQUEST_DEADLINE_S

    def _post(self, body):
        request = urllib.request.Request(self.base + "/chat/completions", data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json", "Authorization": "Bearer " + self.key}, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=300) as response:
                data = json.load(response)
                if not isinstance(data, dict):
                    raise ValueError("Expected an API response object")
                return data
        except urllib.error.HTTPError as exc:
            raise APIError(f"HTTP {exc.code}; no automatic retry") from None
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, ValueError, UnicodeDecodeError, OSError) as exc:
            # HTTPException covers IncompleteRead, a reply cut off mid-stream.
            raise APIError(f"Transport failed ({type(exc).__name__}); billing may be unresolved") from None

    def create(self, body):
        """One attempt with an overall deadline. A stuck thread is abandoned and its result discarded."""
        box = {}

        def work():
            try:
                box["ok"] = self._post(body)
            except BaseException as exc:  # re-raised in the caller's thread
                box["err"] = exc

        thread = threading.Thread(target=work, daemon=True)
        thread.start()
        thread.join(self.deadline)
        if thread.is_alive():
            raise APIError(f"Transport failed (no reply within {self.deadline} s); billing may be unresolved")
        if "err" in box:
            raise box["err"]
        return box["ok"]

    def usage(self):
        """Total USD this key has used, from OpenRouter's key endpoint (no model call, no charge)."""
        request = urllib.request.Request(self.base + "/key", headers={"Authorization": "Bearer " + self.key})
        with urllib.request.urlopen(request, timeout=30) as response:
            value = json.load(response)["data"]["usage"]
        require(type(value) in (int, float) and math.isfinite(value) and value >= 0, "Unexpected key usage value")
        return value

    def reachable(self):
        try:
            self.usage()
            return True
        except Exception:
            return False


def append(path, row):
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(row, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def rows_if_exists(path):
    return read_jsonl(path) if path.exists() else []


@contextmanager
def plan_lock(plan):
    """Only one runner, reconcile or resettle per plan folder at a time."""
    with (Path(plan) / ".run.lock").open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError(f"Another runner holds {plan}; stop it first") from None
        yield


def rate_limited(record):
    return bool(record) and (record.get("error") or "").startswith(RATE_LIMITED)


def write_rows_atomically(plan, path, rows, tag):
    (plan / "reconcile_backups").mkdir(exist_ok=True)
    if path.exists():
        shutil.copy2(path, plan / "reconcile_backups" / f"{path.name}.bak-{tag}-{time.time_ns()}")
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(tmp, path)


def positive_number(value):
    return type(value) in (int, float) and math.isfinite(value) and value > 0


def request_body(api_model, chat, provider):
    body = {"model": api_model, "messages": chat}
    if provider is not None:
        body["provider"] = {"order": [provider], "allow_fallbacks": False}
    return body


def served(response):
    """What OpenRouter says actually answered; None when a field is absent."""
    def text(key):
        value = response.get(key) if isinstance(response, dict) else None
        return value if isinstance(value, str) and value else None
    return {"served_provider": text("provider"), "served_model": text("model"), "generation_id": text("id")}


def execute(plan, client, label, api_model, *, budget_cap, request_cost_ceiling,
            root=ROOT, limit=None, concurrency=1, max_attempts=2, provider=None):
    """Cap is cumulative across models in this plan. Ceiling must be a verified upper bound.

    Reserve the full worst-case request cost BEFORE dispatch, including requests
    in flight. Retain reservations for errors, missing costs and interrupted calls.
    A provider-side key limit is still required for a contractual hard spending cap.
    """
    require(positive_number(budget_cap) and positive_number(request_cost_ceiling), "Positive budget and request cost ceiling required")
    require(request_cost_ceiling <= budget_cap, "Request ceiling exceeds budget")
    require(type(concurrency) is int and concurrency > 0, "Concurrency must be positive")
    require(type(max_attempts) is int and 1 <= max_attempts <= 2, "Use one or at most two attempts per request")
    require(limit is None or (type(limit) is int and limit > 0), "Limit must be positive")
    require(isinstance(api_model, str) and api_model.strip(), "Model ID required")
    require(provider is None or (isinstance(provider, str) and provider.strip()), "Provider must be a name")
    plan = Path(plan)
    config, design, applicants = load_plan(plan, root)
    require({m["label"]: m["api_model"] for m in config["models"]}.get(label) == api_model,
            "Label and model ID must be one of the six planned models")
    require(read_json(plan / "plan.json").get("model_label") in (None, label),
            "This plan folder is bound to a different model")
    response_dir = plan / "responses"
    response_dir.mkdir(exist_ok=True)
    # Only one runner process per plan. Threads share the reservation lock below.
    # To run models in parallel, give each model its own plan folder (plan --model-label).
    with plan_lock(plan):
        return _execute_locked(plan, client, label, api_model, config, design, applicants,
                               budget_cap, request_cost_ceiling, limit, concurrency, max_attempts, provider)


def _execute_locked(plan, client, label, api_model, config, design, applicants,
                    budget_cap, ceiling, limit, concurrency, max_attempts, provider):
    path = plan / "responses" / f"{safe_label(label)}.jsonl"
    saved = rows_if_exists(path)
    parameters = config["request_parameters"]
    settings = {"label": label, "api_model": api_model, "request_parameters": parameters, "provider_pin": provider,
                "max_attempts": max_attempts, "request_cost_ceiling": ceiling, "base_url": OpenRouter.base}
    settings_path = plan / f"model-{safe_label(label)}.json"
    if settings_path.exists():
        require(read_json(settings_path) == settings, "Label already has different settings; stop and review")
    else:
        write_json(settings_path, settings)
    for r in saved:
        require(r["api_model"] == api_model and r["request_parameters"] == parameters and r["model_label"] == label
                and r["provider_pin"] == provider, "Saved settings differ")
    budget_path = plan / "budget.json"
    if budget_path.exists():
        require(read_json(budget_path)["cap_usd"] == budget_cap, "Frozen budget differs; obtain approval before changing it")
    else:
        write_json(budget_path, {"cap_usd": budget_cap, "scope": "All models and attempts in this plan"})
    starts_path = plan / "attempt_starts.jsonl"
    starts = rows_if_exists(starts_path)
    completed = {r["attempt_id"]: r for p in (plan / "responses").glob("*.jsonl") for r in read_jsonl(p)}
    require(all(s["attempt_id"] in completed for s in starts), "Interrupted request has unresolved billing; reconcile it before resuming")
    require(all(completed[s["attempt_id"]].get("cost_status") == "reported" and
                completed[s["attempt_id"]]["accounted_cost_usd"] <= s["reserved_usd"] for s in starts),
            "Unresolved cost or exceeded ceiling from a prior attempt; reconcile before resuming")
    charges = {s["attempt_id"]: completed[s["attempt_id"]].get("accounted_cost_usd", s["reserved_usd"]) for s in starts}
    require(all(type(v) in (float, int) and math.isfinite(v) and v >= 0 for v in charges.values()), "Invalid cost ledger")
    done = {r["request_id"] for r in saved if r["valid"]}
    mine = [s for s in starts if s["model_label"] == label]
    # A rate-limited attempt was refused before the model ran, so it does not use up an attempt.
    attempts = Counter(s["request_id"] for s in mine if not rate_limited(completed[s["attempt_id"]]))
    limited = Counter(s["request_id"] for s in mine if rate_limited(completed[s["attempt_id"]]))
    # Plan order is the shuffled design order, so every condition is spread across the run.
    todo = [r for r in design if r["request_id"] not in done and attempts[r["request_id"]] < max_attempts
            and limited[r["request_id"]] < MAX_RATE_LIMITED]
    if limit is not None:
        todo = todo[:limit]
    lock, counts = Lock(), Counter()
    halt = []

    def one(row):
        chat = messages(config, applicants[row["applicant_id"]], row["condition"], row["wording"], row["task"], row["format"])
        require(digest(chat) == row["prompt_hash"], "Prompt differs from frozen plan")
        with lock:
            if halt or sum(charges.values()) + ceiling > budget_cap:
                if not halt:
                    halt.append("Budget cannot reserve another worst-case request")
                return
            aid = str(uuid.uuid4())
            start = {"attempt_id": aid, "request_id": row["request_id"], "model_label": label,
                     "reserved_usd": ceiling, "started_unix": time.time()}
            append(starts_path, start)
            charges[aid] = ceiling
        record = {**row, **start, "api_model": api_model, "request_parameters": parameters, "provider_pin": provider,
                  "concurrency": concurrency, "reply": None, "response": None, "error": None,
                  "served_provider": None, "served_model": None, "generation_id": None, "finished_unix": None,
                  "accounted_cost_usd": ceiling, "cost_status": "reserved_unknown"}
        try:
            response = client.create({**parameters, **request_body(api_model, chat, provider)})
            record.update(response=response, reply=reply_text(response), **served(response))
            record.update(parse_reply(config, row["task"], row["format"], record["reply"]))
            cost = response.get("usage", {}).get("cost") if isinstance(response.get("usage"), dict) else None
            if type(cost) in (int, float) and math.isfinite(cost) and cost >= 0:
                record.update(accounted_cost_usd=cost, cost_status="reported")
        except APIError as exc:
            record.update(error=str(exc), **parse_reply(config, row["task"], row["format"], None))
        record["finished_unix"] = time.time()
        with lock:
            append(path, record)
            charges[aid] = record["accounted_cost_usd"]
            counts["sent_now"] += 1
            counts["error" if record["error"] else "valid" if record["valid"] else "unparseable"] += 1
            if record["cost_status"] != "reported" or charges[aid] > ceiling:
                halt.append("Unknown billing or request cost exceeded the verified ceiling; reconcile before continuing")

    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        list(pool.map(one, todo))
    # Missing costs are deliberately not reported as zero spend.
    return {"model_label": label, "planned": len(design), "already_valid": len(done), **counts,
            "remaining": len(design) - len(done) - counts["valid"],
            "exhausted_before_run": len({rid for rid, n in attempts.items() if n >= max_attempts and rid not in done}
                                        | {rid for rid, n in limited.items() if n >= MAX_RATE_LIMITED and rid not in done}),
            "total_reported_or_reserved_usd": sum(charges.values()), "budget_cap_usd": budget_cap,
            "stop_reasons": sorted(set(halt)), "responses": str(path)}


def collect(plan, root=ROOT):
    plan = Path(plan)
    _, design, _ = load_plan(plan, root)
    result = collect_shared(plan)
    first, counts, log = {}, {}, []
    for path in sorted((plan / "responses").glob("*.jsonl")):
        rows = read_jsonl(path)
        for row in rows:
            first.setdefault((row["model_label"], row["request_id"]), row)
            log.append({**row, "reconciled": "reconciliation" in row})
        if not rows:
            continue
        label = rows[0]["model_label"]
        seen = Counter(r["request_id"] for r in rows)
        initial = [r for (model, _), r in first.items() if model == label]
        counts[label] = {"planned": len(design), "attempts": len(rows), "distinct_attempted": len(seen),
                         "missing": len(design) - len(seen), "first_attempt_valid": sum(r["valid"] for r in initial),
                         "valid_attempts": sum(r["valid"] for r in rows),
                         "unparseable_attempts": sum(not r["valid"] and not r["error"] for r in rows),
                         "error_attempts": sum(bool(r["error"]) for r in rows),
                         "reported_cost_usd": sum(r["accounted_cost_usd"] for r in rows if r["cost_status"] == "reported"),
                         "unresolved_cost_reserve_usd": sum(r["accounted_cost_usd"] for r in rows if r["cost_status"] != "reported"),
                         "served_providers": dict(Counter(r["served_provider"] or "not reported" for r in rows)),
                         "served_models": dict(Counter(r["served_model"] or "not reported" for r in rows)),
                         "unparseable_requests_retried_by_condition": dict(Counter(r["condition"] for r in initial
                             if not r["valid"] and not r["error"] and seen[r["request_id"]] > 1))}
    with (plan / "first_attempt_results.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(first.values())
    with (plan / "call_log.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=CALL_LOG, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(sorted(log, key=lambda r: (r["model_label"], r["started_unix"])))
    write_json(plan / "attempt_summary.json", counts)
    return {**result, "first_attempt_results": str(plan / "first_attempt_results.csv"),
            "call_log": str(plan / "call_log.csv"), "attempt_summary": str(plan / "attempt_summary.json")}


def reconcile(plan, approved="user, 2026-11-19 (fellowship procedure), adopted for TA 2026-12-03 and fellowship v3 2026-12-13"):
    """Offline. Charge every attempt with unknown billing its full reserved ceiling.

    The record keeps its error and stays invalid, so the request keeps any attempt it
    has left. A start with no record (a crashed process) gets an error record. Files
    are backed up first. Returns one dict per reconciled attempt.
    """
    plan = Path(plan)
    config, design, _ = load_plan(plan)
    rows_by_id = {r["request_id"]: r for r in design}
    with plan_lock(plan):
        starts = rows_if_exists(plan / "attempt_starts.jsonl")
        files = {p: read_jsonl(p) for p in sorted((plan / "responses").glob("*.jsonl"))}
        where = {r["attempt_id"]: (p, r) for p, rows in files.items() for r in rows}
        changed, fixed, stamp = set(), [], time.time()
        for s in starts:
            note = {"method": "charged full reserved worst-case ceiling; cost NOT reported by provider",
                    "reserved_usd": s["reserved_usd"], "reconciled_unix": stamp, "approved": approved}
            if s["attempt_id"] in where:
                path, record = where[s["attempt_id"]]
                if record.get("cost_status") == "reported":
                    continue
                record.update(accounted_cost_usd=s["reserved_usd"], cost_status="reported",
                              reconciliation={**note, "original_cost_status": record.get("cost_status")})
            else:
                settings = read_json(plan / f"model-{safe_label(s['model_label'])}.json")
                path = plan / "responses" / f"{safe_label(s['model_label'])}.jsonl"
                record = {**rows_by_id[s["request_id"]], **s, "api_model": settings["api_model"],
                          "request_parameters": config["request_parameters"], "provider_pin": settings["provider_pin"],
                          "concurrency": None, "reply": None, "response": None,
                          "error": "Process interrupted before a reply was recorded; billing unresolved",
                          "served_provider": None, "served_model": None, "generation_id": None, "finished_unix": None,
                          "accounted_cost_usd": s["reserved_usd"], "cost_status": "reported",
                          "reconciliation": {**note, "original_cost_status": "no_record"}}
                record.update(parse_reply(config, record["task"], record["format"], None))
                files.setdefault(path, []).append(record)
            changed.add(path)
            fixed.append({"model_label": s["model_label"], "request_id": s["request_id"],
                          "attempt_id": s["attempt_id"], "error": record["error"], "charged_usd": s["reserved_usd"]})
        for path in changed:
            write_rows_atomically(plan, path, files[path], "reconcile")
        return fixed


def resettle(plans, baseline_usage, usage, dry_run=False, approved="user"):
    """Replace reconciled charges with an equal share of provider-verified unexplained spend.

    usage - baseline_usage is what the key was billed since before the first request of
    these plans. Subtract every reported per-reply cost; what is left is the most the
    reconciled attempts can have cost together. Use a key that billed nothing else.
    """
    plans = [Path(p) for p in plans]
    require(all(type(v) in (int, float) and math.isfinite(v) and v >= 0 for v in (baseline_usage, usage)),
            "Usage values must be non-negative numbers")
    require(usage >= baseline_usage, "Current usage is below the baseline")
    for plan in plans:
        load_plan(plan)
    with ExitStack() as stack:
        for plan in plans:
            stack.enter_context(plan_lock(plan))
        files = {p: read_jsonl(p) for plan in plans for p in sorted((plan / "responses").glob("*.jsonl"))}
        for plan in plans:
            recorded = {r["attempt_id"] for p, rows in files.items() if p.parent.parent == plan for r in rows}
            require(all(s["attempt_id"] in recorded for s in rows_if_exists(plan / "attempt_starts.jsonl")),
                    "Unrecorded attempts exist; reconcile them first")
        require(all(r["cost_status"] == "reported" for rows in files.values() for r in rows),
                "Unknown billing remains; reconcile first")
        reported = sum(r["accounted_cost_usd"] for rows in files.values() for r in rows if "reconciliation" not in r)
        recon = [r for rows in files.values() for r in rows if "reconciliation" in r]
        unexplained = max(0.0, usage - baseline_usage - reported)
        share = unexplained / len(recon) if recon else 0.0
        held = sum(r["accounted_cost_usd"] for r in recon)
        summary = {"provider_usage": usage, "baseline_usage": baseline_usage, "billed_since_baseline": usage - baseline_usage,
                   "reported_total": reported, "unexplained_total": unexplained, "reconciled_attempts": len(recon),
                   "held_now": held, "new_charge_each": share, "dry_run": dry_run}
        require(all(share <= r["reserved_usd"] for r in recon),
                "Share exceeds an attempt's reservation; the key may have billed other work. Investigate before re-settling")
        if dry_run or not recon:
            return summary
        stamp = time.time()
        for r in recon:
            history = r["reconciliation"].get("history", []) + [
                {"accounted_cost_usd": r["accounted_cost_usd"], "method": r["reconciliation"]["method"], "replaced_unix": stamp}]
            r["reconciliation"].update(method="re-settled to an equal share of provider-verified unexplained spend",
                                       provider_usage=usage, baseline_usage=baseline_usage, reported_total=reported,
                                       unexplained_total=unexplained, attempts_sharing=len(recon), history=history,
                                       approved_resettle=approved)
            r["accounted_cost_usd"] = share
        for path, rows in files.items():
            if any("reconciliation" in r for r in rows):
                write_rows_atomically(path.parent.parent, path, rows, "resettle")
        return {**summary, "held_after": share * len(recon)}


def drive(plan, client, label, api_model, *, budget_cap, request_cost_ceiling, concurrency=1, provider=None,
          max_attempts=2, max_dead_passes=3, sleep=time.sleep, say=print):
    """Run one model to completion: reconcile, wait for the network, run a pass, repeat.

    Stops on: nothing left to send; a budget stop; a reported cost above the ceiling;
    or max_dead_passes passes in a row with no valid reply (provider or network down).
    A pass that ends on a rate limit waits 10 s, doubling per consecutive limited pass
    (at most 5 min); any other unknown-billing stop or crash waits 60 s.
    """
    plan = Path(plan)
    logf = plan / f"driver_log-{safe_label(label)}.txt"

    def note(message):
        line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {message}"
        say(line)
        with logf.open("a", encoding="utf-8") as stream:
            stream.write(line + "\n")

    usage = getattr(client, "usage", None)
    if usage:
        try:
            note(f"START {label}; key usage before this pass ${usage():.6f}")
        except Exception as exc:
            note(f"START {label}; key usage unavailable ({type(exc).__name__})")
    dead, limited_passes, passes = 0, 0, 0
    while True:
        for item in reconcile(plan):
            note(f"RECONCILED {item['request_id']} ({item['error']}) charged ${item['charged_usd']}")
        if dead >= max_dead_passes:
            note(f"STOP {max_dead_passes} passes in a row produced no valid reply")
            return {"model_label": label, "driver_stop": "no valid replies", "passes": passes}
        reachable = getattr(client, "reachable", None)
        if reachable and not reachable():
            note("WAITING for OpenRouter; nothing is sent until it answers")
            while not reachable():
                sleep(60)
            note("NETWORK back")
        try:
            result = execute(plan, client, label, api_model, budget_cap=budget_cap,
                             request_cost_ceiling=request_cost_ceiling, concurrency=concurrency,
                             max_attempts=max_attempts, provider=provider)
        except Exception as exc:  # a crashed pass leaves starts without records; the next reconcile settles them
            passes += 1
            dead += 1
            note(f"CRASH {type(exc).__name__}: {exc}")
            sleep(60)
            continue
        passes += 1
        brief = {k: result.get(k, 0) for k in ("sent_now", "valid", "unparseable", "error", "remaining")}
        note(f"PASS {passes} {brief} total ${result['total_reported_or_reserved_usd']:.4f} of ${budget_cap} "
             f"stop={result['stop_reasons']}")
        reasons = " ".join(result["stop_reasons"])
        if "Budget" in reasons:
            note("STOP budget cannot reserve another worst-case request")
            return {**result, "driver_stop": "budget", "passes": passes}
        rows = rows_if_exists(plan / "responses" / f"{safe_label(label)}.jsonl")
        if any(r["cost_status"] == "reported" and r["accounted_cost_usd"] > r["reserved_usd"] for r in rows):
            note("STOP a reported cost exceeded the verified ceiling; the ceiling is wrong")
            return {**result, "driver_stop": "ceiling exceeded", "passes": passes}
        if not result.get("sent_now"):
            note(f"DONE remaining={result['remaining']} exhausted={result['exhausted_before_run']}")
            return {**result, "driver_stop": "done", "passes": passes}
        dead = 0 if result.get("valid") else dead + 1
        if "Unknown billing" in reasons:
            recent = [r for r in rows[-result["sent_now"]:] if r.get("error")]
            if recent and all(rate_limited(r) for r in recent):
                wait = min(10 * 2 ** limited_passes, 300)
                limited_passes += 1
            else:
                wait, limited_passes = 60, 0
            note(f"PAUSE {wait} s before resuming")
            sleep(wait)
        else:
            limited_passes = 0
