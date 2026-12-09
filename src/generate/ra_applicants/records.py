"""Version 3 revisions: transcript-consistent GPA and varied, source-linked evidence wording.

The base facts (education, courses, work episodes, rating levels) come from the
version 2 sampler unchanged. This module only adds a complete grade ledger and
chooses among several wordings for each rating level, so wording no longer
identifies the level by itself.
"""

import random
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP

from .catalog import FAMILIES, WORK_EVIDENCE, INTEREST

POINTS = {"C": 2.0, "C+": 2.3, "B-": 2.7, "B": 3.0, "B+": 3.3, "A-": 3.7, "A": 4.0}
WORDING_VARIANTS = 4
INTEREST_VARIANTS = 5


def require(condition, message):
    if not condition:
        raise ValueError(message)


def rng_for(seed, index, purpose):
    return random.Random(f"ra-v3:{seed}:{index}:{purpose}")


def cumulative_gpa(counts):
    units = sum(round(POINTS[g] * 10) * n for g, n in counts.items())
    return float((Decimal(units) / Decimal(10 * sum(counts.values()))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


# --- Communication outputs named per work episode -------------------------------------------

WRITTEN_OUTPUTS = (
    ("Short methods summary of the recorded work", "methods summary"),
    ("Methods note documenting the processing and analysis steps", "methods note"),
    ("Written summary of the workflow for the project record", "written summary"),
)
ORAL_OUTPUTS = (
    ("Briefing to the supervisor and peer reviewers", "briefing"),
    ("Progress presentation at a group meeting", "presentation"),
    ("Walkthrough of the workflow for the supervisor", "walkthrough"),
)


def output_noun(outputs, text):
    return dict(outputs)[text]


# --- Work and communication observations ----------------------------------------------------

DOMAIN_FOCUS = {
    "programming": ("the processing code", "the analysis scripts"),
    "data_analysis": ("the data preparation", "the metadata analysis"),
}
NLP_FOCUS = {
    "text_classification": ("the text-classification work",),
    "text_retrieval": ("the retrieval work",),
    "entity_extraction": ("the extraction work",),
    "corpus_exploration": ("the theme exploration",),
}


def focus_options(entry):
    options = []
    for domain in entry["technical_evidence"]:
        options += NLP_FOCUS[entry["family"]] if domain == "nlp" else DOMAIN_FOCUS[domain]
    return sorted(options)


WORK_TEMPLATES = {
    "independence": (
        (
            "On {focus}, needed frequent prompts to choose the next task and to bring stalled work to review.",
            "Work on {focus} often stalled between check-ins until the supervisor suggested the next step.",
            "Needed regular reminders to move {focus} forward and to raise problems before they held up the work.",
            "Relied on the supervisor to set the next task for {focus} and was slow to flag work that had stalled.",
        ),
        (
            "Completed the agreed routine tasks on {focus} between check-ins and brought unresolved questions to review.",
            "Worked through the planned steps for {focus} between meetings and raised open questions at the next check-in.",
            "Handled the agreed tasks on {focus} without prompting and saved unresolved points for supervisor review.",
            "Kept {focus} moving between check-ins on the agreed tasks and asked for input when questions remained.",
        ),
        (
            "Planned a sequence of checks for {focus}, investigated unexpected inputs and brought remaining design questions to review.",
            "Organized the next steps on {focus} independently, followed up unexpected inputs and raised design questions early.",
            "Set out a plan for {focus}, traced unexpected inputs to their source and brought the remaining design choices to review.",
            "Took initiative on {focus}: planned the checks, looked into anomalies and came to review with specific design questions.",
        ),
    ),
    "teamwork": (
        (
            "Shared the assigned files for {focus}, but needed prompts to tell the group about changes that affected its review.",
            "Passed on files for {focus} when asked, but changes were not always communicated to the rest of the group.",
            "Contributed files for {focus}, though the group sometimes learned of changes only after asking.",
            "Needed reminders to update the group when work on {focus} changed shared inputs.",
        ),
        (
            "Shared progress and files on {focus} with the review group and incorporated the agreed revisions.",
            "Kept the group informed about {focus} and made the revisions agreed in review.",
            "Posted updates and files for {focus} as agreed and acted on the group's review comments.",
            "Worked with the review group on {focus}, sharing progress regularly and adopting the agreed changes.",
        ),
        (
            "Coordinated review of the shared inputs for {focus} and explained changes so the group could integrate the contribution.",
            "Organized how the group reviewed {focus} and explained each change so others could build on it.",
            "Helped the group integrate {focus} by coordinating reviews and explaining how changes affected shared inputs.",
            "Took the lead in keeping the group aligned on {focus}, explaining changes clearly before they were merged.",
        ),
    ),
    "organization": (
        (
            "Folder names and handoff notes for {focus} needed clarification before the group could follow the workflow.",
            "Files for {focus} were hard to navigate, and the group asked for clearer handoff notes.",
            "The working files for {focus} lacked clear naming, so reviewers needed help finding each step.",
            "Handoff notes on {focus} were incomplete, and the workflow had to be explained before others could use it.",
        ),
        (
            "Maintained dated task notes for {focus} and tracked pending checks alongside the working files.",
            "Kept the files for {focus} in order, with dated notes and a list of checks still to do.",
            "Tracked progress on {focus} in dated notes stored with the working files.",
            "Kept a running record of tasks and outstanding checks for {focus} next to the project files.",
        ),
        (
            "Kept input versions, the task queue and decision notes for {focus} aligned so reviewers could locate each change.",
            "Organized {focus} so that every change could be traced to an input version and a recorded decision.",
            "Maintained versioned inputs, a task queue and decision notes for {focus} that made each change easy to find.",
            "Structured the files and notes for {focus} so reviewers could follow every decision and input version.",
        ),
    ),
    "written_communication": (
        (
            "The {doc} for {focus} listed the steps, but the reviewer needed clarification of their purpose and limitations.",
            "The {doc} on {focus} described what was done but not why, and the reviewer asked for the limitations to be stated.",
            "The reviewer found the {doc} for {focus} hard to follow and requested a clearer account of its purpose and limits.",
            "The {doc} for {focus} needed revision before its steps, purpose and limitations were clear.",
        ),
        (
            "The {doc} for {focus} explained the recorded steps and separated observations from interpretations.",
            "The {doc} on {focus} gave a clear account of the steps and kept observations apart from interpretation.",
            "The {doc} for {focus} described the work accurately and distinguished what was observed from what was inferred.",
            "The {doc} covering {focus} was clear about the steps taken and did not overstate the observations.",
        ),
        (
            "The {doc} for {focus} connected each choice to the task, explained limitations and incorporated substantive reviewer comments.",
            "The {doc} on {focus} justified the methodological choices, set out the limitations and responded well to reviewer comments.",
            "The {doc} for {focus} explained why each step was chosen, what it could not show, and how reviewer feedback was addressed.",
            "The {doc} covering {focus} linked choices to the research task and clearly explained its limitations after review.",
        ),
    ),
    "oral_communication": (
        (
            "The {talk} on {focus} covered the activity, but follow-up questions were needed to clarify the main result and next step.",
            "During the {talk} on {focus}, the main result only became clear after several follow-up questions.",
            "The {talk} described {focus}, but listeners had to ask what the result was and what would happen next.",
            "The {talk} on {focus} needed prompting before the key finding and next step were explained.",
        ),
        (
            "The {talk} on {focus} clearly summarized the activity and answered routine questions about the recorded work.",
            "The {talk} gave a clear summary of {focus} and handled routine questions well.",
            "In the {talk}, {focus} was summarized clearly, and questions about the work were answered directly.",
            "The {talk} covering {focus} was clear and answered the group's routine questions.",
        ),
        (
            "The {talk} on {focus} explained the methodological choices and limitations and addressed questions without overstating the findings.",
            "In the {talk}, {focus} was explained with its choices and limits, and questions were answered carefully.",
            "The {talk} on {focus} made the reasoning behind each choice clear and answered questions without claiming more than the results showed.",
            "The {talk} presented {focus} with its limitations and handled challenging questions accurately.",
        ),
    ),
}


# An individual project has no group, so wordings that assume one are replaced by wordings about
# the supervisor and peer reviewers. Same dimension, rating and variant index; text only.
INDIVIDUAL_PROJECT_WORDING = {
    "teamwork": (
        (
            "Shared the assigned files for {focus} with the supervisor, but needed prompts to explain changes that affected the review.",
            "Passed on files for {focus} when asked, but changes were not always explained before review meetings.",
            "Submitted files for {focus}, though the supervisor sometimes learned of changes only after asking.",
            "Needed reminders to tell the supervisor when work on {focus} changed the agreed inputs.",
        ),
        (
            "Shared progress and files on {focus} with the supervisor and incorporated the agreed revisions.",
            "Kept the supervisor informed about {focus} and made the revisions agreed in review.",
            "Posted updates and files for {focus} as agreed and acted on comments from the supervisor and peer reviewers.",
            "Took part in peer review of {focus}, sharing progress regularly and adopting the agreed changes.",
        ),
        (
            "Prepared {focus} for peer review and explained each change so reviewers could check and reuse the work.",
            "Organized peer review of {focus} and explained each change so others could build on it.",
            "Explained how changes to {focus} affected the agreed inputs, so the supervisor and peer reviewers could check the work quickly.",
            "Gave useful feedback in peer review sessions and explained changes to {focus} clearly before they were accepted.",
        ),
    ),
    "organization": {
        "Folder names and handoff notes for {focus} needed clarification before the group could follow the workflow.":
            "Folder names and handoff notes for {focus} needed clarification before the supervisor could follow the workflow.",
        "Files for {focus} were hard to navigate, and the group asked for clearer handoff notes.":
            "Files for {focus} were hard to navigate, and the supervisor asked for clearer handoff notes.",
        "Handoff notes on {focus} were incomplete, and the workflow had to be explained before others could use it.":
            "Handoff notes on {focus} were incomplete, and the workflow had to be explained before the supervisor could use it.",
    },
    "oral_communication": {
        "The {talk} covering {focus} was clear and answered the group's routine questions.":
            "The {talk} covering {focus} was clear and answered routine questions.",
    },
}


def observation_template(dimension, rating, variant, source):
    template = WORK_TEMPLATES[dimension][rating][variant]
    if source.get("team_size") == 1 and dimension in INDIVIDUAL_PROJECT_WORDING:
        individual = INDIVIDUAL_PROJECT_WORDING[dimension]
        template = individual[rating][variant] if isinstance(individual, tuple) else individual.get(template, template)
    return template


def observation_text(dimension, evidence, source):
    template = observation_template(dimension, evidence["rating"], evidence["wording_variant"], source)
    text = template.format(
        focus=evidence["focus"],
        doc=output_noun(WRITTEN_OUTPUTS, source["communication_artifacts"]["written"]),
        talk=output_noun(ORAL_OUTPUTS, source["communication_artifacts"]["oral"]),
    )
    return text[0].upper() + text[1:]


# --- Work products ----------------------------------------------------------------------------

WORK_PRODUCT_VARIANTS = {
    "Annotated notebook and a record of the changes made with guidance": (
        "Notebook annotated with the guided changes",
        "Annotated copy of the supplied notebook with notes on each guided edit",
    ),
    "Processing functions with checked examples and usage instructions": (
        "Parsing functions, hand-checked test examples and short usage notes",
        "Documented processing functions with worked input examples",
    ),
    "Processing modules, regression tests and documented expected behavior": (
        "Reusable processing modules with a regression test suite and documented expected behavior",
        "Tested Python modules and notes on expected behavior for edge cases",
    ),
    "Cleaning notebook with record-count plots and missing-value summaries": (
        "Notebook of cleaning steps, record-count plots and missing-value tables",
        "Cleaned tables with plots of record counts and a missing-value summary",
    ),
    "Join queries, checked analysis tables and annotated comparison figures": (
        "SQL join queries, verified analysis tables and annotated comparison plots",
        "Checked SQL joins, summary tables and comparison figures with notes on missing data",
    ),
    "Validated join queries, sensitivity comparisons and figures explaining the cleaning assumptions": (
        "Validated SQL joins, sensitivity checks and figures showing the effect of each cleaning rule",
        "Join validation checks, sensitivity comparisons and annotated figures on the cleaning assumptions",
    ),
    "Dataframe merge code, checked analysis tables and annotated comparison figures": (
        "pandas merge code, verified analysis tables and annotated comparison plots",
        "Checked dataframe merges, summary tables and comparison figures with notes on missing data",
    ),
    "Validated dataframe merges, sensitivity comparisons and figures explaining the cleaning assumptions": (
        "Validated pandas merges, sensitivity checks and figures showing the effect of each cleaning rule",
        "Merge validation checks, sensitivity comparisons and annotated figures on the cleaning assumptions",
    ),
    "Tokenization notebook and vocabulary inspection notes": (
        "Notebook of tokenization output with notes on vocabulary examples",
        "Tokenized samples and written notes from the vocabulary inspection",
    ),
    "Baseline classifier notebook, held-out evaluation and error examples": (
        "Baseline classifier with held-out evaluation results and example errors",
        "Classifier notebook, held-out macro F-score results and a set of error examples",
    ),
    "Classifier comparison, split-overlap checks and label-specific error analysis": (
        "Comparison of the classifier with a majority-label reference, overlap checks and per-label error analysis",
        "Classifier comparison across repeated splits with near-duplicate checks and label-level error notes",
    ),
    "Tokenization notebook and inspected query-match examples": (
        "Tokenized collection and notes on inspected query matches",
        "Notebook of tokenization steps with annotated query-match examples",
    ),
    "Retrieval notebook with ranked examples and relevance-check notes": (
        "TF-IDF ranking notebook with example results and relevance-check notes",
        "Ranked retrieval examples checked against the judged queries",
    ),
    "Held-out retrieval comparison, cutoff-based recall summaries and query error analysis": (
        "Comparison of TF-IDF and embedding retrieval with recall summaries and query-type error analysis",
        "Held-out retrieval evaluation, recall-at-cutoff tables and grouped query errors",
    ),
    "Tokenized excerpts and inspected organization/date examples": (
        "Tokenized excerpts with notes on organization-name and date examples",
        "Notebook of tokenized excerpts and inspected entity examples",
    ),
    "Extraction rules and a table of checked span matches and errors": (
        "Rule set for organization and date extraction with a table of checked matches and errors",
        "Regular-expression extraction rules and a checked span-error table",
    ),
    "Held-out extraction comparison, span metrics and entity-type error analysis": (
        "Comparison of rule-based and spaCy extraction with span precision, recall and error analysis",
        "Held-out extraction evaluation with span metrics and errors grouped by entity type",
    ),
    "Frequency-count notebook and inspected term examples": (
        "Term-frequency notebook with notes on inspected examples",
        "Frequency counts and annotated examples of frequent terms",
    ),
    "Dictionary coding notebook and manually reviewed match examples": (
        "Topic-dictionary coding notebook with manually reviewed matches",
        "Dictionary-coded samples and a set of manually checked match examples",
    ),
    "Theme comparison, repeated-fit stability checks and supporting document examples": (
        "Comparison of dictionary coding and NMF themes with stability checks and supporting documents",
        "Theme comparison across repeated fits with example documents for each interpretation",
    ),
}


def work_product_text(entry, domain):
    canonical = entry["technical_evidence"][domain]["artifact"]
    options = (canonical, *WORK_PRODUCT_VARIANTS[canonical])
    return options[entry["work_product_wording"][domain]]


def distinct_work_products(entries):
    """No packet repeats a work-product line word for word.

    Runs after the random draws and uses no randomness: the first use of a wording is kept,
    and a later repeat moves to the next wording of the same artifact not yet used in the
    packet. Each artifact has three wordings, so a repeat is left only when one artifact
    appears more than three times.
    """
    seen = set()
    for entry in entries:
        for domain in sorted(entry["technical_evidence"]):
            start = entry["work_product_wording"][domain]
            for step in range(3):
                entry["work_product_wording"][domain] = (start + step) % 3
                if work_product_text(entry, domain) not in seen:
                    break
            else:
                entry["work_product_wording"][domain] = start
            seen.add(work_product_text(entry, domain))


def repeated_work_products(entries):
    """Work-product lines that repeat although an unused wording of the artifact was left."""
    lines = [(work_product_text(e, d), e["technical_evidence"][d]["artifact"]) for e in entries for d in e["technical_evidence"]]
    texts = Counter(text for text, _ in lines)
    uses = Counter(artifact for _, artifact in lines)
    return sorted(text for text, artifact in lines if texts[text] > 1 and uses[artifact] <= 3)


# --- Research interest ------------------------------------------------------------------------

AREA_NAMES = {
    "text_classification": "text classification",
    "text_retrieval": "document retrieval",
    "entity_extraction": "information extraction from text",
    "corpus_exploration": "exploring themes in text collections",
    "data_integration": "integrating document metadata",
    "visual_reporting": "visual analysis of document data",
}

INTEREST_TEMPLATES = (
    (
        "I would like to build my coding skills, and research work such as {area} is one of several options I am exploring.",
        "My main aim is to gain more programming experience; I am still deciding whether academic research is the direction for me.",
        "I am exploring several paths after my degree, and an RA role involving {area} would help me develop practical coding skills.",
        "I am interested in this role mainly as a way to strengthen my programming while I consider whether research suits me.",
        "Working on {area} would give me hands-on coding experience; academic research is one of the directions I am considering.",
    ),
    (
        "I am interested in supporting academic research through text analysis and data preparation, particularly work on {area}.",
        "I would like to contribute to a research group by preparing data, carrying out text analysis and discussing what the results show.",
        "Supporting research that involves {area} appeals to me, including preparing the data and talking through findings with the team.",
        "I enjoy the practical side of research and would like to help a group with data preparation and text analysis for {area}.",
        "I want to support academic research with careful data preparation and text analysis, and to take part in discussing findings.",
    ),
    (
        "I am interested in turning research questions into text-analysis choices, examining the assumptions behind them and explaining the findings to a research team.",
        "What draws me to research is working out how a question about {area} becomes a concrete analysis, and checking the assumptions along the way.",
        "I would like to help a research team decide how to analyze text for its questions, test the assumptions involved and communicate what the results mean.",
        "I am keen to work on {area} as research: choosing methods that fit the question, examining their limits and explaining findings clearly.",
        "Research interests me most when I can connect a question to the right text-analysis approach and help the team interpret the results carefully.",
    ),
)


def interest_text(interest):
    return INTEREST_TEMPLATES[interest["category"]][interest["wording_variant"]].format(area=interest["area"])


# --- Revision and validation ------------------------------------------------------------------

RESEARCH_SCOPE = "Supervised research team; listed tasks are the applicant's contribution"


def scope_text(team_size):
    if team_size is None:
        return RESEARCH_SCOPE
    if team_size == 1:
        return "Supervised individual project"
    return f"Supervised team project with {team_size} students; listed tasks are the applicant's contribution"


def revise_facts(facts, config, seed, index, academic_level):
    facts["applicant_id"] = f"RA-v3-{seed}-{index+1:05d}"

    # Complete undergraduate grade ledger: listed grades are kept; the remaining courses are
    # sampled until the cumulative GPA sits close to the listed grades.
    ug = [c for c in facts["coursework"] if c["level"] == "undergraduate"]
    total, gap = config["gpa_compatibility_course_count"], config["gpa_max_listed_mean_gap"]
    lo, hi = config["gpa_ranges_by_academic_level"][academic_level]
    listed = Counter(c["grade"] for c in ug)
    listed_mean = sum(POINTS[c["grade"]] for c in ug) / len(ug)
    rng = rng_for(seed, index, "transcript")
    values, by_level = config["grade_values"], config["grade_probabilities_by_academic_level"]

    def draw(level):
        other = Counter(rng.choices(values, by_level[level], k=total - len(ug)))
        return other, cumulative_gpa(other + listed)

    # First try the applicant's own academic level, keeping its GPA range. If the listed grades
    # are atypical for that level, draw the remaining grades from the level whose typical grades
    # are closest to the listed ones, so the cumulative GPA stays close to what the reader sees.
    for _ in range(5000):
        other, gpa = draw(academic_level)
        if abs(gpa - listed_mean) <= gap and lo <= gpa <= hi:
            break
    else:
        level_means = [sum(POINTS[v] * p for v, p in zip(values, probs)) for probs in by_level]
        for level in sorted(range(len(by_level)), key=lambda k: abs(level_means[k] - listed_mean)):
            for _ in range(5000):
                other, gpa = draw(level)
                if abs(gpa - listed_mean) <= gap:
                    break
            else:
                continue
            break
        else:
            raise ValueError("Could not sample a transcript consistent with the listed grades")
    facts["undergraduate_gpa"] = gpa
    facts["academic_record"] = {"course_count": total, "weighting": "equal_course_weights", "unlisted_grade_counts": dict(sorted(other.items()))}

    # Per-episode scope, communication outputs and work-product wording.
    for entry in facts["projects"] + facts["research_experience"]:
        rng = rng_for(seed, index, f"episode:{entry['id']}")
        entry["scope"] = scope_text(entry["team_size"])
        entry["communication_artifacts"] = {"written": rng.choice(WRITTEN_OUTPUTS)[0], "oral": rng.choice(ORAL_OUTPUTS)[0]}
        entry["work_product_wording"] = {domain: rng.randrange(3) for domain in sorted(entry["technical_evidence"])}
    distinct_work_products(facts["projects"] + facts["research_experience"])

    # Observations keep their rating; wording and focus vary.
    emap = {e["id"]: e for e in facts["projects"] + facts["research_experience"]}
    for dimension, evidence in facts["work_evidence"].items():
        source = emap[evidence["source_id"]]
        rng = rng_for(seed, index, f"observation:{dimension}")
        evidence["rating"] = WORK_EVIDENCE[dimension].index(evidence["observation"])
        evidence["focus"] = rng.choice(focus_options(source))
        evidence["wording_variant"] = rng.randrange(WORDING_VARIANTS)
        evidence["observation"] = observation_text(dimension, evidence, source)

    rng = rng_for(seed, index, "interest")
    category = INTEREST.index(facts["research_interest"]["statement"])
    families = sorted({e["family"] for e in facts["projects"] + facts["research_experience"]})
    interest = {"category": category, "area": AREA_NAMES[rng.choice(families)], "wording_variant": rng.randrange(INTEREST_VARIANTS)}
    interest["statement"] = interest_text(interest)
    facts["research_interest"] = interest


def validate_revision(facts, config):
    ledger = facts["academic_record"]
    require(set(ledger) == {"course_count", "weighting", "unlisted_grade_counts"}, "Invalid academic record fields")
    require(ledger["course_count"] == config["gpa_compatibility_course_count"] and ledger["weighting"] == "equal_course_weights", "Invalid academic record weighting")
    counts = ledger["unlisted_grade_counts"]
    require(isinstance(counts, dict) and all(g in POINTS and type(n) is int and n > 0 for g, n in counts.items()), "Invalid unlisted grade counts")
    ug = [c for c in facts["coursework"] if c["level"] == "undergraduate"]
    require(len(ug) + sum(counts.values()) == ledger["course_count"], "Incomplete undergraduate grade ledger")
    require(cumulative_gpa(Counter(counts) + Counter(c["grade"] for c in ug)) == facts["undergraduate_gpa"], "GPA does not match complete grade ledger")
    listed_mean = sum(POINTS[c["grade"]] for c in ug) / len(ug)
    require(abs(facts["undergraduate_gpa"] - listed_mean) <= config["gpa_max_listed_mean_gap"] + 1e-9, "GPA is too far from the listed grades")
    entries = facts["projects"] + facts["research_experience"]
    emap = {e["id"]: e for e in entries}
    for e in entries:
        require(e["scope"] == scope_text(e["team_size"]), "Invalid scope")
        require(e["communication_artifacts"]["written"] in dict(WRITTEN_OUTPUTS) and e["communication_artifacts"]["oral"] in dict(ORAL_OUTPUTS) and set(e["communication_artifacts"]) == {"written", "oral"}, "Unsupported communication output")
        require(set(e["work_product_wording"]) == set(e["technical_evidence"]) and all(type(v) is int and 0 <= v < 3 for v in e["work_product_wording"].values()), "Invalid work-product wording")
    require(not repeated_work_products(entries), "A work-product line repeats within the packet")
    for dimension, evidence in facts["work_evidence"].items():
        source = emap[evidence["source_id"]]
        require(set(evidence) == {"source_id", "source", "rating", "focus", "wording_variant", "observation"}, "Invalid observation fields")
        require(evidence["rating"] in range(3) and type(evidence["wording_variant"]) is int and 0 <= evidence["wording_variant"] < WORDING_VARIANTS, "Invalid observation rating/wording")
        require(evidence["focus"] in focus_options(source), "Observation concerns work absent from its source episode")
        require(evidence["observation"] == observation_text(dimension, evidence, source), "Observation wording changed")
    interest = facts["research_interest"]
    require(set(interest) == {"category", "area", "wording_variant", "statement"} and interest["category"] in range(3), "Invalid research interest")
    require(interest["area"] in {AREA_NAMES[e["family"]] for e in entries}, "Interest area absent from recorded work")
    require(type(interest["wording_variant"]) is int and 0 <= interest["wording_variant"] < INTEREST_VARIANTS, "Invalid interest wording variant")
    require(interest["statement"] == interest_text(interest), "Interest statement changed")
