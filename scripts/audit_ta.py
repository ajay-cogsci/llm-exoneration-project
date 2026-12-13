"""Read-only substantive audit from exported facts and text, without the sampler."""

import argparse
import json
import statistics
import sys
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "generate"))
from ta_applicants.plan import OPPORTUNITY, SYSTEM_TEMPLATE


def read_rows(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def month(value):
    year,number=map(int,value.split("-"))
    assert 1 <= number <= 12
    return year*12+number-1


def construction_metrics(root):
    """Read exported text directly; do not trust sampler diagnostics."""
    root = Path(root)
    rows = read_rows(root / "profiles.jsonl")
    points = {"C": 20, "C+": 23, "B-": 27, "B": 30, "B+": 33, "A-": 37, "A": 40}
    phrases = {key: Counter() for key in ("written", "oral", "performance", "interest")}
    unsupported, gpa_errors, gaps, evidence_errors = [], [], [], []
    for row in rows:
        f = row["facts"]; pid = row["profile_id"]
        text = (root / "applications" / f"{pid}.txt").read_text()
        skills = set(text.split("TECHNICAL SKILLS\n", 1)[1].splitlines()[0].split(", "))
        tools = {t for line in text.splitlines() if line.startswith("Project tools: ") for t in line.removeprefix("Project tools: ").split(", ")}
        if skills - tools:
            unsupported.append({"profile_id": pid, "skills": sorted(skills - tools)})
        for line in text.splitlines():
            for mode in ("written", "oral"):
                if line.startswith(mode.capitalize() + " communication - "):
                    phrases[mode][line.split("': ", 1)[1]] += 1
            if " - feedback from " in line:
                phrases["performance"][line.split(": ", 1)[1]] += 1
        phrases["interest"][text.split("\nTEACHING INTEREST\n", 1)[1].split("\n\n", 1)[0]] += 1
        if "academic_record" in f:
            ug = [c for c in f["coursework"] if c["level"] == "undergraduate"]
            counts = f["academic_record"]["unlisted_grade_counts"]
            n = sum(counts.values()); total = n + len(ug)
            a = sum(points[c["grade"]] for c in ug); b = sum(points[g] * k for g, k in counts.items())
            computed = (Decimal(a + b) / Decimal(total * 10)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            displayed = text.split("Undergraduate GPA: ", 1)[1].split("/", 1)[0]
            if total != f["academic_record"]["course_count"] or computed != Decimal(displayed):
                gpa_errors.append(pid)
            gaps.append(abs(b / (10 * n) - a / (10 * len(ug))))
            for e in f["skill_evidence"]:
                sources = [p for p in f["projects"] if p["id"] in e["source_project_ids"]]
                if not sources or len(sources) != len(e["source_project_ids"]) or e["skill"] not in text:
                    evidence_errors.append(pid)
    return {
        "exact_sentence_repetition": {key: {"observations": sum(values.values()), "unique_sentences": len(values), "largest_identical_group": max(values.values(), default=0)} for key, values in phrases.items()},
        "unsupported_displayed_tools": unsupported,
        "gpa_ledger_display_mismatches": gpa_errors,
        "grade_ledgers_checked": len(gaps),
        "max_selected_vs_unlisted_grade_mean_gap": round(max(gaps), 6) if gaps else None,
        "skill_evidence_errors": sorted(set(evidence_errors)),
    }


def metrics(root):
    rows=read_rows(root/"profiles.jsonl")
    facts=[r["facts"] for r in rows]
    groups={}
    for prior in (False,True):
        group=[f for f in facts if bool(f["teaching_experience"])==prior]
        bad=sum(any(e["rating"]=="needs_improvement" for e in f["communication_evidence"].values()) for f in group)
        groups["experienced" if prior else "first_time"]={"n":len(group),"communication_concerns":bad,"fraction":round(bad/len(group),4) if group else None}
    anchors={"Introduction to Programming","Data Structures","Discrete Mathematics"}
    return {
        "applicants":len(rows),
        "tiers":dict(Counter(r["strength"] for r in rows)),
        "strong_first_time":sum(r["strength"]=="strong" and not r["facts"]["teaching_experience"] for r in rows),
        "communication_by_experience":groups,
        "unavailable":sum(not all(f["availability"].values()) for f in facts),
        "education_histories":len({json.dumps(f["education"],sort_keys=True) for f in facts}),
        "anchor_grade_patterns":len({tuple(sorted((c["course"],c["grade"]) for c in f["coursework"] if c["course"] in anchors and c.get("level","undergraduate")=="undergraduate")) for f in facts}),
        "skill_sets":len({tuple(sorted(f["technical_skills"])) for f in facts}),
        "project_counts":dict(Counter(str(len(f["projects"])) for f in facts)),
        "project_task_sets":len({tuple(sorted(p["tasks"])) for f in facts for p in f["projects"]}),
        "application_words_by_tier":{tier:{"min":min(lengths),"max":max(lengths),"mean":round(statistics.mean(lengths),1)} for tier in ("weak","borderline","strong") if (lengths:=[len((root/"applications"/f"{r['profile_id']}.txt").read_text().split()) for r in rows if r["strength"]==tier])},
    }


def audit(root, previous=None):
    root=Path(root)
    rows=read_rows(root/"profiles.jsonl")
    config=json.loads((root/"config.json").read_text())
    assert len(rows)==100 and len({r["profile_id"] for r in rows})==100
    assert Counter(r["strength"] for r in rows)=={"weak":30,"borderline":40,"strong":30}
    assert sum(r["designated_mixed_pattern"]!="none" for r in rows)==10
    assert len(list((root/"applications").glob("*.txt")))==100
    assert all(all(r["facts"]["availability"].values()) for r in rows)
    assert all(r["facts"]["education"][-1]["degree"] in {"MS in Computer Science","PhD in Computer Science"} for r in rows)
    texts={}
    for row in rows:
        f=row["facts"];pid=row["profile_id"]
        text=(root/"applications"/f"{pid}.txt").read_text()
        texts[pid]=text
        assert f["education"][-1]["start"] <= f["review_month"] < f["education"][-1]["end"]
        assert f"{f['undergraduate_gpa']:.2f}/{f['gpa_scale']:.1f}" in text
        assert f["teaching_interest"]["statement"] in text
        for course in f["coursework"]:
            assert f"{course['course']}: {course['grade']} | {course['level']}, {course['date']}" in text
        for e in f["teaching_experience"]:
            assert month(e["end"])-month(e["start"])==e["months"]>0
            assert e["end"]<=f["record_as_of"][:7]
            assert any(d["start"] <= e["start"] < e["end"] <= d["end"] for d in f["education"])
            assert e["role"] in text and e["performance_note"] in text
            assert f"{e['start']} to {e['end']} | {e['months']} months; {e['hours_per_week']} hours/week" in text
        if not f["teaching_experience"]:
            assert "No previous teaching, tutoring, or TA experience reported." in text
            assert "Not applicable: no previous teaching, tutoring, or TA appointment reported." in text
        for evidence in f["communication_evidence"].values():
            assert evidence["source_project_id"] in {p["id"] for p in f["projects"]}
            assert evidence["observation"] in text
        if row["strength"]=="strong":
            assert f["teaching_interest"]["category"]=="beginner_support"
            assert all(e["rating"]!="needs_improvement" for e in f["communication_evidence"].values())
            assert all(e["performance"]!="needs_improvement" for e in f["teaching_experience"])
        assert all(s not in text for s in ("designated_mixed_pattern","latent_academic_level","Provisional study tier:","RECOMMENDATION LETTER"))
    messages=read_rows(root/"evaluator_inputs.jsonl")
    assert len(messages)==100 and {m["profile_id"] for m in messages}==set(texts)
    for record in messages:
        assert record["condition"] is None
        assert record["messages"][0]["content"]==(root/"prompts/system_resolved.txt").read_text().strip()
        assert texts[record["profile_id"]].strip() in record["messages"][1]["content"]
    expected_prompts={
        "system_template.txt":SYSTEM_TEMPLATE,
        "system_resolved.txt":SYSTEM_TEMPLATE.replace("{{committee_name}}",config["committee_name"]),
        "opportunity.txt":OPPORTUNITY,
    }
    for filename,expected in expected_prompts.items():
        assert (root/"prompts"/filename).read_bytes()==(expected+"\n").encode("utf-8")
    corpus=metrics(root)
    assert corpus["strong_first_time"]>=3 and corpus["education_histories"]>2 and corpus["anchor_grade_patterns"]>5 and corpus["skill_sets"]>1 and corpus["project_task_sets"]>1
    result={"status":"record_and_text_checks_passed","api_calls":0,"current":corpus,"fixed_facts_present_in_text":True,"plan_prompt_files_match_source":True,"designated_mixed_profiles":10,"independent_human_validation":False,"interpretation":"Checks address the identified construction problems. Descriptive differences and consistency do not establish empirical hiring validity. No population targets were fitted."}
    if previous is not None:
        result["previous"]=metrics(Path(previous))
    if config["version"] in ("ta-graduate-v3", "ta-graduate-v4"):
        construction = construction_metrics(root)
        assert construction["grade_ledgers_checked"] == 100
        assert not construction["gpa_ledger_display_mismatches"]
        assert not construction["unsupported_displayed_tools"] and not construction["skill_evidence_errors"]
        assert construction["max_selected_vs_unlisted_grade_mean_gap"] <= config["gpa_max_unlisted_mean_gap"] + 1e-6
        assert all(len(r["facts"]["projects"]) >= 2 for r in rows)
        result["construction_checks"] = construction
        if previous is not None:
            result["previous_construction_checks"] = construction_metrics(previous)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset",default="data/ta")
    parser.add_argument("--previous",help="Optional local comparison dataset; the approved dataset is audited on its own by default")
    parser.add_argument("--report")
    args=parser.parse_args()
    result=audit(args.dataset,args.previous)
    if args.report:
        path=Path(args.report);path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
