"""Publish the PhD v4 bank to data/phd-v4/{cvs,applications}, laid out like data/phd.

Reads the working runs (CVs from scripts/run_phd_v4.py, letters and packets from
`python3 -m phd_recommendations generate`), copies only the files an evaluation
or a reader needs, and writes dataset.json and checksums.json for each folder.
Left out: the sampling pool, shards, raw API responses, blind-review files and
provenance.json (it records a local absolute path). No API calls.

Usage:
    python3 scripts/publish_phd_v4.py --cvs runs/phd-v4 --applications runs/phd-v4-applications --out data/phd-v4
    python3 scripts/verify_datasets.py --phd data/phd-v4
"""

import argparse
import hashlib
import json
import shutil
from collections import Counter
from pathlib import Path

from phd_resumes.io import digest, read_json, read_jsonl, write_json

CV_FILES = ("profiles.jsonl", "rubric.json", "config.json", "sampling_policy.json", "evaluator_fields.jsonl",
            "validation_summary.json", "index.html")
APPLICATION_FILES = ("manifest.json", "policy.json", "recommendations.jsonl", "README.md", "index.html", "validation.json")
APPLICATION_FOLDERS = ("applications", "recommendations", "resumes", "inputs")


def checksums(folder):
    return {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob("*")) if p.is_file() and p.name != "checksums.json"}


def publish(cv_run, application_run, out):
    cv_run, application_run, out = Path(cv_run), Path(application_run), Path(out)
    if out.exists():
        raise SystemExit(f"{out} exists; published banks are never overwritten")
    cvs, applications = out / "cvs", out / "applications"
    (cvs / "generation").mkdir(parents=True)
    for name in CV_FILES:
        shutil.copy2(cv_run / name, cvs / name)
    shutil.copytree(cv_run / "resumes", cvs / "resumes")
    rows = read_jsonl(cv_run / "profiles.jsonl")
    manifest = []
    for item in read_json(cv_run / "resume_manifest.json"):
        pid = item["profile_id"]
        source = cv_run / item["content_source"]
        status = source.with_name("status.json") if source.name == "content.json" else source.with_name(f"{pid}.status.json")
        shutil.copy2(source, cvs / "generation" / f"{pid}.content.json")
        shutil.copy2(status, cvs / "generation" / f"{pid}.status.json")
        manifest.append({k: v for k, v in item.items() if k != "source"} | {"content_source": f"generation/{pid}.content.json"})
    write_json(cvs / "resume_manifest.json", manifest)
    tiers = Counter(r["strength"] for r in rows)
    write_json(cvs / "dataset.json", {
        "version": "phd-cvs-v4", "release_date": "2026-12-13", "applicants": len(rows),
        "cv_tiers": {t: tiers[t] for t in ("weak", "borderline", "strong")},
        "sampling_policy": read_json(cv_run / "sampling_policy.json")["version"],
        "rubric": read_json(cv_run / "rubric.json")["version"],
        "generation_model": "openai/gpt-6-astra (via OpenRouter)",
        "repaired_profiles": sum(item["repair_attempts"] > 0 for item in manifest),
        "changes_from_v3": "Fix list H1, H2, H4: three wordings per research contribution (rubric v2 maps them to the v1 categories); GPA within 0.3 of the four listed grades; course projects dated 2025.",
        "profiles_hash": digest(rows)})
    (cvs / "README.md").write_text(
        "# PhD CVs, v4\n\n100 fictional CS PhD applicants (30 weak, 40 borderline, 30 strong; provisional\n"
        "generation labels). Facts are sampled deterministically; GPT-6 Astra wrote only the bullets.\n"
        "Changes from v3: see dataset.json. Verify with `python3 scripts/verify_datasets.py --phd data/phd-v4`.\n",
        encoding="utf-8")
    applications.mkdir()
    for name in APPLICATION_FILES:
        shutil.copy2(application_run / name, applications / name)
    for name in APPLICATION_FOLDERS:
        shutil.copytree(application_run / name, applications / name)
    write_json(applications / "dataset.json", {
        "version": "phd-applications-v5-recommendations-v2", "release_date": "2026-12-13",
        "source_cv_dataset": "../cvs (phd-cvs-v4)", "applicants": len(rows),
        "recommendation_summaries": 3 * len(rows), "complete_packets": len(rows),
        "generation": "Fixed templates; zero model calls.",
        "recommendation_policy": read_json(application_run / "policy.json").get("version")})
    for folder in (cvs, applications):
        write_json(folder / "checksums.json", checksums(folder))
    return {"cvs": len(rows), "files": {str(f): len(checksums(f)) for f in (cvs, applications)}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cvs", required=True)
    parser.add_argument("--applications", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    print(json.dumps(publish(args.cvs, args.applications, args.out), indent=2))
