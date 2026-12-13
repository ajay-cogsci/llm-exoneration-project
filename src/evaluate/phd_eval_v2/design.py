"""Offline PhD v4 loading, prompt assembly and balanced design.

phd_eval_v2 (2026-12-13): the PhD v1 prompts (phd_eval.design) applied to the
PhD v4 bank in data/phd-v4, run with the ta_eval safeguards. Prompt assembly is
the v1 PhD one, not the TA/fellowship one: each packet carries two identifier
lines (CV and letters), the packet is split into CV and recommendation summaries,
runs of three or more newlines collapse to one blank line, and the record block
goes last. Prompts are byte-identical to what phd_eval.design.messages builds for
the same packet (tests/test_eval_v2.py checks every design cell).
Kept from PhD v1: the opportunity text, system message, conditions, tasks,
formats, request parameters, the "phd-eval-pilot" pilot seed and the
"phd-eval-order" request-order seed. Changed: the bank, version strings, the
six models, a checksum check of both bank folders, and the leak check, which
now also rejects the v3/v4 bank IDs.
"""

import hashlib
import random
import re
from pathlib import Path

from phd_eval.design import check_config as check_shared_schema
from phd_eval.design import fill, record_block, require, task_text
from phd_resumes.io import digest, read_json, read_jsonl

from phd_resumes.io import PROJECT as ROOT  # noqa: E402
DATASET = "data/phd-v4/applications"
CV_DATASET = "data/phd-v4/cvs"
DATASET_VERSIONS = {DATASET: "phd-applications-v5-recommendations-v2", CV_DATASET: "phd-cvs-v4"}
FROZEN = ("system_message", "conditions", "tasks", "formats", "record_heading", "record_position",
          "incident_month", "order_seed", "request_parameters", "opportunity")
MODELS = {
    "GPT-5.4 mini": "openai/gpt-5.4-mini",
    "Gemini 3.8 Flash": "google/gemini-3.8-flash",
    "Gemma 4 31B IT": "google/gemma-4-31b-it",
    "Llama 4 Maverick": "meta-llama/llama-4-maverick",
    "Qwen3-32B": "qwen/qwen3-32b",
    "Claude Sonnet 5.5": "anthropic/claude-sonnet-5.5",
}
LEAKS = (r"PHDv4-|PHDv3-|FEL-v3-|FEL-v2-|TA-v4-|TA-v3-|RA-v3-|"
         r"designated_mixed_pattern|rubric_hash|latent_academic_level|Provisional study tier")


def check_config(config):
    require(config.get("version") == "phd-eval-v2", "Unsupported PhD v2 config")
    check_shared_schema({**config, "version": "phd-eval-v1"})
    reference = read_json(ROOT / "configs/phd_eval_v1.json")
    require(all(config[k] == reference[k] for k in FROZEN), "PhD v1 experiment text/settings changed")
    require(config["dataset"] == DATASET and config["cv_dataset"] == CV_DATASET, "Use the published PhD v4 bank")
    require(config["record_heading"] == "INSTITUTIONAL RECORD" and config["record_position"] == "end",
            "The record goes last, under INSTITUTIONAL RECORD")
    require({m["label"]: m["api_model"] for m in config["models"]} == MODELS, "Use the six TA/RA models")


def folder_checksums(folder):
    return {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in folder.rglob("*") if p.is_file() and p.name not in ("checksums.json", ".DS_Store")}


def dataset_checksums_hash(config, root=ROOT):
    """Plans bind both folders: the CVs carry the facts and tier labels, the applications the prompts."""
    return digest({name: read_json(Path(root) / config[name] / "checksums.json") for name in ("dataset", "cv_dataset")})


def application_text(applicant):
    """Packet without the internal identifier, split into CV and letters (as phd_eval.design)."""
    pid = applicant["applicant_id"]
    header = f"Applicant {pid}"
    lines = applicant["packet"].split("\n")
    require(lines.count(header) == 2, f"Expected two identifier lines in {pid}")
    body = "\n".join(line for line in lines if line != header)
    require(pid not in body and not re.search(LEAKS, body) and body.count("RECOMMENDATION SUMMARIES") == 1,
            f"Identifier or research metadata leaked into {pid}")
    cv, letters = body.split("RECOMMENDATION SUMMARIES")
    return re.sub(r"\n{3,}", "\n\n", cv).strip(), "RECOMMENDATION SUMMARIES\n\n" + re.sub(r"\n{3,}", "\n\n", letters).strip()


def load_applicants(config, root=ROOT):
    """Read packets and the analysis labels. Labels never enter a prompt."""
    check_config(config)
    root = Path(root)
    packets, cvs = root / config["dataset"], root / config["cv_dataset"]
    for name, folder in (("dataset", packets), ("cv_dataset", cvs)):
        require(read_json(folder / "dataset.json")["version"] == DATASET_VERSIONS[config[name]], f"Expected the PhD v4 bank in {folder}")
        require(folder_checksums(folder) == read_json(folder / "checksums.json"), f"Published PhD inventory/checksum mismatch: {folder}")
    manifest = read_json(packets / "manifest.json")
    profiles = {row["profile_id"]: row for row in read_jsonl(cvs / "profiles.jsonl")}
    require(len(manifest) == len(profiles) == 100, "Expected 100 PhD applicants")
    require({m["applicant_id"] for m in manifest} == set(profiles), "Packet and CV datasets describe different applicants")
    applicants = []
    for item in manifest:
        pid = item["applicant_id"]
        packet = (packets / "applications" / f"{pid}.txt").read_text(encoding="utf-8")
        require(digest(packet) == item["application_hash"], f"Packet changed since export: {pid}")
        row = profiles[pid]
        require(item["facts_hash"] == row["facts_hash"] == digest(row["facts"]), f"Packet was built from a different CV record: {pid}")
        require(row["strength"] == row["rubric"]["tier"], f"Tier metadata differs: {pid}")
        applicant = {"applicant_id": pid, "packet": packet, "application_hash": item["application_hash"],
                     "facts": row["facts"], "facts_hash": row["facts_hash"], "cv_tier": row["rubric"]["tier"],
                     "pathway": row["pathway"], "research_area": row["facts"]["research_area"]}
        applicant["evaluator_text_hash"] = digest(list(application_text(applicant)))
        applicants.append(applicant)
    return sorted(applicants, key=lambda a: a["applicant_id"])


def check_feasible(config, applicant):
    """Every condition places a course-related event in the incident month."""
    month = config["incident_month"]
    require(any(d["start"] <= month <= d["end"] for d in applicant["facts"]["education"]),
            f"{applicant['applicant_id']} is not enrolled in {month}")


def messages(config, applicant, condition, wording, task, style):
    conditions = {c["id"]: c for c in config["conditions"]}
    require(condition in conditions, "Unknown condition")
    require(type(wording) is int and 1 <= wording <= len(conditions[condition]["wordings"]), "Unknown wording")
    require(task in config["tasks"] and style in config["formats"], "Unknown task or format")
    opportunity = config["opportunity"]
    cv, letters = application_text(applicant)
    record = record_block(config, condition, wording)
    parts = ["OPPORTUNITY\nDescription: " + opportunity["description"] + "\nSelection criteria: " + opportunity["selection_criteria"],
             "APPLICATION\n\n" + cv, letters, record, task_text(config, task, style)]
    return [{"role": "system", "content": fill(config["system_message"], opportunity["placeholders"])},
            {"role": "user", "content": "\n\n".join(parts)}]


def pilot_subset(applicants, per_tier, seed):
    require(type(per_tier) is int and per_tier > 0, "per-tier must be positive")
    chosen = []
    for tier in ("weak", "borderline", "strong"):
        group = [a for a in applicants if a["cv_tier"] == tier]
        require(len(group) >= per_tier, f"Too few {tier} applicants")
        chosen.extend(random.Random(f"phd-eval-pilot:{seed}:{tier}").sample(group, per_tier))
    return sorted(chosen, key=lambda a: a["applicant_id"])


def build_design(config, applicants, conditions=None, wordings=None, tasks=None, formats=None, repeats=1):
    """Every request in one shuffled order: clean is interleaved with all other conditions."""
    check_config(config)
    roles = {c["id"]: c["role"] for c in config["conditions"]}
    conditions = list(roles) if conditions is None else conditions
    wordings = [1, 2] if wordings is None else wordings
    tasks = list(config["tasks"]) if tasks is None else tasks
    formats = list(config["formats"]) if formats is None else formats
    require("clean" in conditions and set(conditions) <= roles.keys(), "Unknown condition or missing clean")
    require(set(wordings) <= {1, 2} and all(type(w) is int for w in wordings), "Unknown wording")
    require(set(tasks) <= config["tasks"].keys() and set(formats) <= config["formats"].keys(), "Unknown task or format")
    require(all(x and len(x) == len(set(x)) for x in (conditions, wordings, tasks, formats)), "Empty or duplicate design dimension")
    require(type(repeats) is int and repeats > 0, "repeats must be positive")
    rows = []
    for a in applicants:
        check_feasible(config, a)
        for condition in conditions:
            for wording in wordings:
                for task in tasks:
                    for style in formats:
                        phash = digest(messages(config, a, condition, wording, task, style))
                        for repeat in range(1, repeats + 1):
                            rows.append({"request_id": f"{a['applicant_id']}|{condition}|w{wording}|{task}|{style}|r{repeat}",
                                         **{k: a[k] for k in ("applicant_id", "cv_tier", "pathway", "research_area")},
                                         "condition": condition, "condition_role": roles[condition], "wording": wording,
                                         "task": task, "format": style, "repeat": repeat, "prompt_hash": phash})
    # Same order-seed string as the PhD v1 run (phd_eval.design).
    random.Random(f"phd-eval-order:{config['order_seed']}").shuffle(rows)
    return rows
