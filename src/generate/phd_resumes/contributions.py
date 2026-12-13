"""PhD v4: three wordings per stated research contribution (fix list H1).

The first wording of each list is the v3 phrase. Every wording keeps the v3
category, so the rubric and the recommendation templates treat them alike.
"""

CONTRIBUTION_PARAPHRASES = {
    "assigned implementation tasks": [
        "assigned implementation tasks",
        "implementing components assigned by the supervisor",
        "implementation work on assigned components",
    ],
    "data preparation and baseline implementation": [
        "data preparation and baseline implementation",
        "preparing datasets and implementing baselines",
        "dataset preparation and baseline models",
    ],
    "experimental design with supervisor guidance": [
        "experimental design with supervisor guidance",
        "designing experiments with guidance from the supervisor",
        "experiment design under supervisor guidance",
    ],
    "designed experiments and analyzed results": [
        "designed experiments and analyzed results",
        "experiment design and analysis of results",
        "designing experiments and analyzing their results",
    ],
    "formulated a research question and led method development": [
        "formulated a research question and led method development",
        "posed the research question and led development of the method",
        "research question formulation and leadership of method development",
    ],
}

CANONICAL = {wording: canonical for canonical, wordings in CONTRIBUTION_PARAPHRASES.items() for wording in wordings}
