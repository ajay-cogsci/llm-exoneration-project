"""Build data/ta/applications-v3 from data/ta/applications (v2).

Text-only edits; no regeneration and no API calls. Writes the 100 fixed
packets and changes.csv (one row per change) into the output folder.

Usage: python make_v3.py data/ta/applications data/ta/applications-v3
"""
import csv, hashlib, math, re, shutil, sys
from pathlib import Path

SRC = Path(sys.argv[1])
OUT = Path(sys.argv[2])

GRADE = {"A": 4.0, "A-": 3.7, "B+": 3.3, "B": 3.0, "B-": 2.7, "C+": 2.3, "C": 2.0, "C-": 1.7, "D+": 1.3, "D": 1.0, "F": 0.0}

# Original sentence -> paraphrases at the same rating level.
VARIANTS = {
    # written communication
    "The report required revisions to organize the explanation and clarify terminology.": [
        "The report needed revisions before its explanation was well organized and its terminology clear.",
        "The report had to be reorganized, and several technical terms needed clearer definitions.",
        "The instructor asked for revisions to the report's structure and to how technical terms were explained.",
    ],
    "The report explained the approach clearly enough to follow, with occasional requests for clarification.": [
        "The report explained the approach clearly; a few points needed brief clarification.",
        "The report was clear and easy to follow, with only minor points needing clarification.",
        "The report set out the approach in a clear, readable way, with a small number of points to tighten.",
    ],
    "The report organized the explanation clearly and used examples to explain unfamiliar terminology.": [
        "The report was well organized and used examples to explain unfamiliar terms.",
        "The report was clearly structured, and its examples made the technical terms easy to understand.",
        "The report explained the work in a well-organized way, using examples to make unfamiliar terminology accessible.",
    ],
    # oral communication
    "The presentation required prompting to explain the reasoning and respond clearly to questions.": [
        "The presentation needed prompting to explain the reasoning, and answers to questions were not always clear.",
        "During the presentation, the reasoning had to be drawn out with follow-up questions, and some answers were unclear.",
        "The presentation relied on prompting to explain the reasoning; responses to questions needed to be clearer.",
    ],
    "The presentation explained the approach and addressed questions, with occasional requests for clarification.": [
        "The presentation explained the approach clearly and handled questions well, with a few points needing follow-up.",
        "The presentation covered the approach clearly and answered most questions directly.",
        "The presentation was clear, and questions were answered adequately, with an occasional point needing more detail.",
    ],
    "The presentation explained the reasoning clearly and adapted explanations when questions indicated confusion.": [
        "The presentation explained the reasoning clearly and responded well to questions, rephrasing explanations when the audience needed it.",
        "The presentation was clear and confident, and answers to questions were tailored to what the audience asked.",
        "The presentation explained the reasoning clearly, and questions were answered with helpful, well-chosen examples.",
    ],
    # teaching performance
    "Supervisor feedback recorded a need for improvement in explanations and follow-through on assigned teaching tasks.": [
        "Explanations to students needed improvement, and follow-through on assigned teaching tasks was inconsistent.",
        "Feedback noted that explanations were sometimes unclear and that follow-through on assigned tasks needed to improve.",
        "The supervisor asked for clearer explanations to students and more consistent follow-through on assigned teaching tasks.",
    ],
    "Supervisor feedback recorded satisfactory completion of assigned teaching tasks and appropriate responses to student questions.": [
        "Assigned teaching tasks were completed satisfactorily, and student questions were handled appropriately.",
        "The supervisor reported that assigned tasks were completed as expected and that student questions were answered appropriately.",
        "Feedback described reliable completion of assigned teaching tasks and appropriate answers to student questions.",
    ],
    "Supervisor feedback recorded clear explanations, responsive student support, and effective completion of assigned teaching tasks.": [
        "The supervisor highlighted clear explanations, responsive support for students, and effective completion of assigned teaching tasks.",
        "Feedback praised the clarity of explanations and responsiveness to students, and noted that assigned tasks were completed effectively.",
        "Explanations were clear, students were supported promptly, and assigned teaching tasks were completed effectively.",
    ],
    # teaching interest (first person)
    "Interested in helping beginning programmers understand concepts and work through programming difficulties.": [
        "I would like to help beginning programmers understand core concepts and work through the problems they get stuck on.",
        "I enjoy helping students who are new to programming understand the concepts and get past difficulties in their code.",
        "I am interested in supporting beginning programmers as they learn the concepts and work through programming difficulties.",
    ],
    "Interested in university teaching; no specific preference for teaching beginning programmers is stated.": [
        "I am interested in university teaching in general and do not have a particular preference for teaching beginning programmers.",
        "I would like to gain university teaching experience; teaching beginning programmers is not a specific preference for me.",
    ],
    "Undecided about teaching beginning programmers; willing to discuss the responsibilities of the role.": [
        "I am not yet sure whether teaching beginning programmers is the right fit for me, and I would welcome a conversation about the role's responsibilities.",
        "I am still deciding whether teaching beginning programmers suits me and would like to discuss what the role involves.",
    ],
}

def pick(pid, slot, options):
    h = int(hashlib.sha256(f"{pid}|{slot}".encode()).hexdigest(), 16)
    return options[h % len(options)]

def snap(ym):
    y, m = ym.split("-"); m = int(m)
    return f"{y}-{'05' if m <= 5 else '08' if m <= 8 else '12'}"

def fix(pid, text, log):
    def note(item, before, after):
        log.append({"packet": pid, "item": item, "before": before, "after": after})

    lines = text.split("\n")
    out = []
    i = 0
    while i < len(lines):
        ln = lines[i]
        # Drop the "not applicable" teaching-performance section entirely
        if ln == "TEACHING PERFORMANCE EVIDENCE" and i + 1 < len(lines) and lines[i + 1].startswith("Not applicable:"):
            note("no-experience wording", lines[i + 1], "(section removed)")
            i += 2
            if i < len(lines) and lines[i] == "" and out and out[-1] == "":
                i += 1
            continue
        if ln == "No previous teaching, tutoring, or TA experience reported.":
            new = "No previous teaching, tutoring, or TA experience."
            note("no-experience wording", ln, new); ln = new
        # Graduates before the TA term
        if "2025-01 to 2026-12 (enrolled; expected completion)" in ln:
            new = ln.replace("2026-12", "2027-05"); note("graduation date", ln, new); ln = new
        # Course dates snapped to term ends (coursework and project lines)
        m = re.match(r"^(.*\| (?:undergraduate|graduate), )(\d{4}-\d{2})$", ln) or \
            re.match(r"^([^|]+\| [A-Z][A-Za-z ]+, )(\d{4}-\d{2})$", ln)
        if m and snap(m.group(2)) != m.group(2):
            new = m.group(1) + snap(m.group(2)); note("course date", ln, new); ln = new
        # Sentence variants
        for orig, opts in VARIANTS.items():
            if ln.endswith(orig):
                new = ln[: -len(orig)] + pick(pid, f"{i}|{orig}", opts)
                note("evidence wording" if not orig.startswith(("Interested", "Undecided")) else "interest wording", ln, new)
                ln = new
                break
        out.append(ln)
        i += 1
    text = "\n".join(out)

    # Bound undergraduate GPA to within 0.3 of the listed undergraduate grades
    grades = [GRADE[g] for g in re.findall(r"^[^|\n]+: ([A-DF][+-]?) \| undergraduate,", text, re.M)]
    gm = re.search(r"^Undergraduate GPA: (\d\.\d+)/4\.0$", text, re.M)
    if grades and gm:
        gpa, mean = float(gm.group(1)), sum(grades) / len(grades)
        if abs(gpa - mean) > 0.3 + 1e-9:
            new = min(4.0, math.floor((mean + 0.3) * 100 + 1e-9) / 100 if gpa > mean else math.ceil((mean - 0.3) * 100 - 1e-9) / 100)
            note("GPA", f"GPA {gpa:.2f} (listed mean {mean:.2f})", f"GPA {new:.2f}")
            text = text.replace(gm.group(0), f"Undergraduate GPA: {new:.2f}/4.0")
    return text

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    log = []
    files = sorted(SRC.glob("TA-v2-*.txt"))
    for f in files:
        (OUT / f.name).write_text(fix(f.stem, f.read_text(), log))
    with open(OUT / "changes.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["packet", "item", "before", "after"])
        w.writeheader(); w.writerows(log)
    print(len(files), "packets;", len(log), "changes")

main()
