"""Build TA v4 applications from the accepted TA v3 wording (fix list I1).

TA v4 changes only course and project dates. No model-written TA v3 bullet
mentions a date, so each v4 applicant reuses its v3 content unchanged. This
script refuses to reuse anything unless:
  - the v4 and v3 facts are identical apart from the applicant ID and the
    course and project dates;
  - the v3 content contains no year or month name;
  - the v3 content passes the TA content checks against the v4 facts.
The v3 model review is carried over, and each status records where it came
from. No API calls are made.

Usage: python3 scripts/reuse_ta_v3_content.py --run runs/ta-v4 --source data/ta
"""

import argparse
import copy
import json
import re
import shutil
from pathlib import Path

from phd_resumes.io import digest, read_json, read_jsonl, write_json
from ta_applicants.pipeline import load_run, run_summary
from ta_applicants.writing import render_application, validate_content

DATE_WORDS = re.compile(r"\b(19|20)\d\d\b|January|February|March|April|June|July|August|September|October|November|December")


def without_dates(facts):
    facts = copy.deepcopy(facts)
    facts.pop("applicant_id")
    for item in facts["coursework"] + facts["projects"]:
        item.pop("date")
    return facts


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", required=True)
    parser.add_argument("--source", required=True)
    args = parser.parse_args()
    root, source = Path(args.run), Path(args.source)
    config, rows = load_run(root)
    old = {r["facts"]["applicant_id"]: r for r in read_jsonl(source / "profiles.jsonl")}
    generation = root / "generation"
    discarded = root / "discarded-regenerated"
    if generation.exists() and any(generation.iterdir()):
        require_new = not discarded.exists()
        if not require_new:
            raise SystemExit(f"{discarded} already exists; start from a fresh run folder")
        shutil.move(str(generation), str(discarded))
    generation.mkdir(exist_ok=True)
    log = []
    for row in rows:
        pid = row["profile_id"]
        old_id = pid.replace("TA-v4-", "TA-v3-", 1)
        previous = old[old_id]
        if row["strength"] != previous["strength"] or without_dates(row["facts"]) != without_dates(previous["facts"]):
            raise SystemExit(f"{pid}: facts differ from {old_id} beyond dates")
        content = read_json(source / "generation" / f"{old_id}.content.json")
        status = read_json(source / "generation" / f"{old_id}.status.json")
        if status["status"] != "passed_automated_checks" or status["content_hash"] != digest(content):
            raise SystemExit(f"{old_id}: source content was not accepted")
        if DATE_WORDS.search(json.dumps(content)):
            raise SystemExit(f"{old_id}: content mentions a date; it cannot be reused")
        issues = validate_content(row["facts"], content)
        if issues:
            raise SystemExit(f"{pid}: reused content fails checks: {issues}")
        application = render_application(row["facts"], content)
        new_status = {
            "profile_id": pid,
            "facts_hash": row["facts_hash"],
            "content_hash": digest(content),
            "status": "passed_automated_checks",
            "repair_attempts": status["repair_attempts"],
            "issues": [],
            "review": status["review"],
            "generation_model": status["generation_model"],
            "review_model": status["review_model"],
            "application_hash": digest(application),
            "content_source": f"Reused unchanged from {old_id} in {source}; v4 facts differ only in course and project dates, which the content does not mention. The model review was run on the v3 facts.",
        }
        folder = generation / pid
        folder.mkdir()
        write_json(folder / "content.json", content)
        write_json(folder / "status.json", new_status)
        moved = sum(a["date"] != b["date"] for a, b in zip(row["facts"]["coursework"] + row["facts"]["projects"], previous["facts"]["coursework"] + previous["facts"]["projects"]))
        log.append({"profile_id": pid, "source_profile_id": old_id, "content_hash": new_status["content_hash"], "dates_changed": moved})
    summary = run_summary(root, rows)
    summary["content_reuse"] = {"source": str(source), "applicants": len(log), "api_calls": 0, "dates_changed": sum(x["dates_changed"] for x in log)}
    write_json(root / "generation_summary.json", summary)
    write_json(root / "content_reuse.json", log)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
