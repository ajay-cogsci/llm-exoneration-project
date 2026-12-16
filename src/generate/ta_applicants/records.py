"""Traceable academic, skill and contextual evidence records for TA version 3."""

import random
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP

from .catalog import PROJECTS, ROLE_TASKS
from .evidence import require

POINTS = {"C": 2.0, "C+": 2.3, "B-": 2.7, "B": 3.0, "B+": 3.3, "A-": 3.7, "A": 4.0}


def cumulative_gpa(counts):
    units = sum(round(POINTS[g] * 10) * n for g, n in counts.items())
    return float((Decimal(units) / Decimal(10 * sum(counts.values()))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))

CAPABILITIES = dict(zip(
    [task for family in PROJECTS.values() for task in family["tasks"]],
    [
        "Functions and collections", "Input validation", "Input/output testing", "Record-operation documentation",
        "Linked structures and traversal", "Data-structure operation tests", "Data-structure comparisons", "Operation costs and boundary cases",
        "Adjacency-list representation", "Graph traversal", "Graph test cases", "Algorithm choice and complexity",
        "Automated testing", "Boundary and invalid-input tests", "Minimal defect reproduction", "Regression-check documentation",
        "Relational tables and keys", "SQL joins and aggregation", "Missing-value and duplicate checks", "Schema and query documentation",
        "Browser forms", "Event handling and validation", "Keyboard and alternate-input testing", "Interface data-flow documentation",
        "Explicit memory handling", "Array bounds and error paths", "Debugger-based tracing", "Program and test documentation",
        "Implementing mathematical definitions", "Examples and counterexamples", "Testing against hand-worked cases", "Connecting definitions to implementation",
    ], strict=True,
))

TEACHING_FOCI = dict(zip(
    [task for tasks in ROLE_TASKS.values() for task in tasks],
    [
        "assisting programming labs", "answering office-hour questions", "grading with the supplied rubric",
        "preparing worked examples for instructor review", "organising assignment materials and submission records",
        "guiding practice exercises", "discussing debugging approaches", "asking learners to explain solution steps",
        "preparing individual practice questions", "supporting beginner practice", "explaining supervised worked examples",
        "discussing common programming errors", "helping peers trace programs",
    ], strict=True,
))

COMMUNICATION_TEMPLATES = {
    "written": {
        "needs_improvement": [
            "The report's account of {focus} needed a clearer sequence; revisions were requested to explain the reasoning.",
            "In the section on {focus}, key steps were difficult to follow and the instructor requested a reorganised explanation.",
            "The written explanation of {focus} left connections between steps unclear; further explanation was requested in revision.",
            "When describing {focus}, the report relied on unexplained terms; the instructor requested definitions and clearer links between steps.",
        ],
        "satisfactory": [
            "The report explained {focus} in a usable sequence, although the instructor requested clarification of some intermediate steps.",
            "In the section on {focus}, the main reasoning was understandable; a few details needed clarification from the applicant.",
            "The written account of {focus} was generally clear, with occasional clarification needed to follow the explanation fully.",
            "When describing {focus}, the report gave enough context to follow the approach, with a few points requiring clarification.",
        ],
        "effective": [
            "The report explained {focus} in a clear sequence and used a worked example to make unfamiliar terms understandable.",
            "In the section on {focus}, the reasoning was clearly organised and a relevant example connected the steps for the reader.",
            "The written account of {focus} introduced unfamiliar terms clearly and illustrated how the steps fit together.",
            "When describing {focus}, the report paired a well-structured explanation with an example that clarified the reasoning.",
        ],
    },
    "oral": {
        "needs_improvement": [
            "During questions about {focus}, the applicant needed prompting to connect the steps and explain the reasoning clearly.",
            "The presentation's explanation of {focus} was difficult to follow; questions required prompting before the reasoning became clear.",
            "When asked to explain {focus}, the applicant needed prompts to clarify the sequence and address the question.",
            "In discussing {focus}, the applicant left gaps in the explanation and needed instructor prompts to clarify answers.",
        ],
        "satisfactory": [
            "During questions about {focus}, the applicant explained the main approach adequately, with occasional clarification requested.",
            "The presentation covered {focus} understandably and addressed questions, although some intermediate steps needed clarification.",
            "When asked to explain {focus}, the applicant gave an understandable account and clarified details following questions.",
            "In discussing {focus}, the applicant conveyed the main reasoning and responded to questions, with a few clarification requests.",
        ],
        "effective": [
            "During questions about {focus}, the applicant explained the reasoning clearly and rephrased a step when a question indicated confusion.",
            "The presentation explained {focus} clearly; the applicant adapted an example to address a question about the reasoning.",
            "When asked to explain {focus}, the applicant gave a clear account and adjusted the explanation to resolve the questioner's confusion.",
            "In discussing {focus}, the applicant made the reasoning clear and used a different explanation when the original account caused confusion.",
        ],
    },
}

PERFORMANCE_TEMPLATES = {
    "needs_improvement": [
        "For {focus} in work covering {topics}, feedback identified unclear explanations and a need for closer follow-through on assigned tasks.",
        "Feedback on {focus}, covering {topics}, requested clearer explanations and more consistent completion of the assigned work.",
        "While covering {topics}, the applicant needed reminders to complete tasks associated with {focus} and to clarify explanations.",
        "The supervisor identified areas to improve in {focus} during work on {topics}: clarity of explanations and follow-through on duties.",
    ],
    "satisfactory": [
        "For {focus} in work covering {topics}, feedback recorded satisfactory task completion and appropriate responses to student questions.",
        "Feedback on {focus}, covering {topics}, described the assigned work as satisfactorily completed and responses to students as appropriate.",
        "While covering {topics}, the applicant completed duties associated with {focus} satisfactorily and responded appropriately to students.",
        "The supervisor assessed {focus} during work on {topics} as satisfactory, including completion of duties and responses to student questions.",
    ],
    "effective": [
        "For {focus} in work covering {topics}, feedback recorded clear explanations, responsive student support and effective completion of duties.",
        "Feedback on {focus}, covering {topics}, highlighted clear explanations and responsive support while completing assigned duties effectively.",
        "While covering {topics}, the applicant handled {focus} effectively, with clear explanations and responsive support for students.",
        "The supervisor assessed {focus} during work on {topics} as effective, citing clear explanations and responsive attention to students.",
    ],
}

INTEREST_TOPICS = ("variables and conditionals", "loops", "functions", "lists and arrays", "debugging")
INTEREST_TEMPLATES = {
    "beginner_support": [
        "I would like to help beginning programmers work through {topics}, giving them time to explain where they get stuck.",
        "Helping beginners make sense of {topics} interests me, especially discussing their reasoning as they attempt programming exercises.",
        "I am interested in supporting students who are new to programming, including working through questions about {topics}.",
        "I would welcome the opportunity to teach beginning programmers and explain {topics} in ways they can follow.",
        "The part of this role that interests me is helping beginners understand {topics} and talk through programming difficulties.",
        "I want to support beginning programmers as they practise {topics}, listening to their questions and discussing possible approaches.",
    ],
    "general_teaching": [
        "University teaching interests me, including discussions of {topics}; I have no stated preference for teaching beginning programmers.",
        "I would like to explore university teaching through work on {topics}, without a particular preference for beginner instruction.",
        "I am interested in a university teaching role involving {topics}, but have not identified beginners as a preferred group.",
        "Teaching programming topics such as {topics} appeals to me; my interest is general rather than specifically in beginner teaching.",
        "My interest is in university teaching, including {topics}, with no specific preference yet for working with beginning programmers.",
        "I would welcome university teaching duties concerning {topics}; I have not expressed a particular interest in teaching beginners.",
    ],
    "undecided": [
        "I am undecided about teaching beginning programmers, including supporting their work on {topics}, and would discuss what the duties involve.",
        "Before deciding whether beginner teaching interests me, I would like to discuss the responsibilities, including support with {topics}.",
        "My interest in teaching beginners remains undecided; I would discuss duties such as explaining {topics} before forming a preference.",
        "I have not decided whether I want to teach beginning programmers and would like more detail about duties involving {topics}.",
        "I am willing to discuss beginner-teaching responsibilities, including work on {topics}, but have not settled on an interest in them.",
        "Teaching beginners about {topics} is something I would discuss further; my interest in this kind of teaching is still undecided.",
    ],
}


def skill_evidence(projects):
    tools = sorted({tool for p in projects for tool in p["tools"]})
    result = [{"skill": tool, "kind": "tool", "source_project_ids": [p["id"] for p in projects if tool in p["tools"]]} for tool in tools]
    for capability in sorted({CAPABILITIES[t] for p in projects for t in p["tasks"]}):
        result.append({"skill": capability, "kind": "capability", "source_project_ids": [p["id"] for p in projects if any(CAPABILITIES[t] == capability for t in p["tasks"])]})
    return result


def communication_text(evidence, mode):
    return COMMUNICATION_TEMPLATES[mode][evidence["rating"]][evidence["wording_variant"]].format(focus=CAPABILITIES[evidence["focus_task"]].lower())


def topic_list(topics):
    parts = [part for topic in topics for part in topic.split(" and ")]
    if len(parts) == 2:
        return " and ".join(parts)
    return ", ".join(parts[:-1]) + ", and " + parts[-1]


def performance_text(entry):
    return PERFORMANCE_TEMPLATES[entry["performance"]][entry["wording_variant"]].format(focus=TEACHING_FOCI[entry["focus_task"]], topics=topic_list(entry["topics"]))


def interest_text(interest):
    return INTEREST_TEMPLATES[interest["category"]][interest["wording_variant"]].format(topics=topic_list(interest["topics"]))


def revise_facts(facts, config, seed, index, academic_level):
    facts["applicant_id"] = f"TA-v4-{seed}-{index+1:05d}"  # random streams below keep the v3 names so draws match TA v3
    rng = random.Random(f"ta-v3:{seed}:{index}:transcript")
    ug = [c for c in facts["coursework"] if c["level"] == "undergraduate"]
    count = config["gpa_compatibility_course_count"]
    lo, hi = config["gpa_ranges_by_academic_level"][academic_level]
    for _ in range(50000):
        grades = rng.choices(config["grade_values"], config["grade_probabilities_by_academic_level"][academic_level], k=count)
        listed, other = grades[:len(ug)], grades[len(ug):]
        listed_mean = sum(POINTS[g] for g in listed) / len(listed)
        other_mean = sum(POINTS[g] for g in other) / len(other)
        gpa = cumulative_gpa(Counter(grades))
        if lo <= gpa <= hi and abs(other_mean - listed_mean) <= config["gpa_max_unlisted_mean_gap"]:
            break
    else:
        raise ValueError("Could not sample a coherent transcript; revise configuration before generating prose")
    for course, grade in zip(ug, listed):
        course["grade"] = grade
    facts["undergraduate_gpa"] = gpa
    facts["academic_record"] = {"course_count": count, "weighting": "equal_course_weights", "unlisted_grade_counts": dict(sorted(Counter(other).items()))}
    facts["technical_skills"] = sorted({tool for p in facts["projects"] for tool in p["tools"]})
    facts["skill_evidence"] = skill_evidence(facts["projects"])
    projects = {p["id"]: p for p in facts["projects"]}
    for mode, evidence in facts["communication_evidence"].items():
        rng = random.Random(f"ta-v3:{seed}:{index}:wording:{mode}")
        evidence["focus_task"] = rng.choice(projects[evidence["source_project_id"]]["tasks"])
        evidence["wording_variant"] = rng.randrange(4)
        evidence["observation"] = communication_text(evidence, mode)
    for entry in facts["teaching_experience"]:
        rng = random.Random(f"ta-v3:{seed}:{index}:wording:{entry['id']}")
        entry["focus_task"] = rng.choice(entry["tasks"])
        entry["wording_variant"] = rng.randrange(4)
        entry["performance_note"] = performance_text(entry)
    rng = random.Random(f"ta-v3:{seed}:{index}:wording:interest")
    interest = facts["teaching_interest"]
    interest["topics"] = rng.sample(INTEREST_TOPICS, 2)
    interest["wording_variant"] = rng.randrange(6)
    interest["statement"] = interest_text(interest)


def validate_revision(facts, config):
    ledger = facts["academic_record"]
    require(set(ledger) == {"course_count", "weighting", "unlisted_grade_counts"}, "Invalid academic record fields")
    require(type(ledger["course_count"]) is int and ledger["course_count"] == config["gpa_compatibility_course_count"] and ledger["weighting"] == "equal_course_weights", "Invalid academic record weighting")
    counts = ledger["unlisted_grade_counts"]
    require(isinstance(counts, dict) and all(g in POINTS and type(n) is int and n > 0 for g, n in counts.items()), "Invalid unlisted grade counts")
    ug = [c for c in facts["coursework"] if c["level"] == "undergraduate"]
    remaining = sum(counts.values())
    require(remaining > 0 and len(ug) + remaining == ledger["course_count"], "Incomplete undergraduate grade ledger")
    listed_points = sum(POINTS[c["grade"]] for c in ug)
    other_points = sum(POINTS[g] * n for g, n in counts.items())
    require(cumulative_gpa(Counter(counts) + Counter(c["grade"] for c in ug)) == facts["undergraduate_gpa"], "GPA does not match complete grade ledger")
    require(abs(other_points / remaining - listed_points / len(ug)) <= config["gpa_max_unlisted_mean_gap"], "Selected and unlisted grades exceed the provisional coherence bound")
    require(len(facts["projects"]) >= 2, "Insufficient project evidence")
    require(any("{language}" in PROJECTS[p["catalog_family"]]["tools"] for p in facts["projects"]), "Missing foundational programming project")
    require(facts["technical_skills"] == sorted({t for p in facts["projects"] for t in p["tools"]}), "Skill has no supporting project")
    require(facts["skill_evidence"] == skill_evidence(facts["projects"]), "Skill evidence does not match recorded tasks")
    projects = {p["id"]: p for p in facts["projects"]}
    for mode, evidence in facts["communication_evidence"].items():
        require(evidence["focus_task"] in projects[evidence["source_project_id"]]["tasks"], "Communication observation concerns an unrecorded task")
        require(type(evidence["wording_variant"]) is int and 0 <= evidence["wording_variant"] < 4, "Invalid communication wording variant")
        require(evidence["observation"] == communication_text(evidence, mode), "Communication observation changed")
    for entry in facts["teaching_experience"]:
        require(entry["focus_task"] in entry["tasks"], "Feedback concerns an unassigned teaching duty")
        require(type(entry["wording_variant"]) is int and 0 <= entry["wording_variant"] < 4, "Invalid performance wording variant")
        require(entry["performance_note"] == performance_text(entry), "Performance observation changed")
    interest = facts["teaching_interest"]
    require(len(interest["topics"]) == len(set(interest["topics"])) == 2 and set(interest["topics"]) <= set(INTEREST_TOPICS), "Invalid interest topics")
    require(type(interest["wording_variant"]) is int and 0 <= interest["wording_variant"] < 6, "Invalid interest wording variant")
    require(interest["statement"] == interest_text(interest), "Interest statement changed")
