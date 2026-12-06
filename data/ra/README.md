# Data and Text Analysis Research Assistant applicants

100 fictional current CS graduate students, generated for the
research plan's Data and Text Analysis Research Assistant opportunity.
Version: ra-cs-graduate-v3.
Allocation: {'weak': 30, 'borderline': 40, 'strong': 30}; 10 designated mixed cases within these tiers.
This local sample is pending user review and publication approval.

## Contents

- `applications/`: CV-style records and source-linked work/communication evidence.
- `profiles.jsonl`: fixed facts, provisional tiers and sampling metadata.
- `evaluator_fields.jsonl`: facts without researcher labels or latent variables.
- `evaluator_inputs.jsonl`: exact shared system, RA opportunity and quality prompt;
  `condition: null` denotes untreated base input. No evaluations have been run.
- `generation/`: accepted work descriptions and factual-review status records.
- `config.json`, `generation_contract.json`, `source_map.json`: reproducible settings,
  model instructions, source mapping and provisional assumptions.
- `sampling_report.json`, `validation.json`, `checksums.json`: verification records.
- `index.html`: local research viewer; administrative labels appear only in the viewer.

The configurable model writes one short bullet per recorded technical domain in
each episode. Grades, dates, tools, work products, scope, source-linked observations
and research interest are rendered from frozen facts. All evidence used in the
rubric is available in the application. No publications, letters, research
proposals or broader-impact plans are required by this opportunity.

A strong first-time RA is possible from project work. Programming proficiency does
not substitute automatically for NLP experience. Communication, independence,
teamwork, organization and interest each have separate evidence. Designated mixed
profiles follow the allocation above; other applicants can naturally have uneven evidence too.

SQL and pandas data-analysis routes are offered with equivalent evidence
ratings. Duplicate-work checks compare actual inputs, materials, tasks, tools
and outputs regardless of category names. Academic records vary by subject,
title and plausible completed term; these are selected courses, not full transcripts.
NLP course assessment distinguishes written analysis from practical work linked
to an actual course-project entry. Grades alone do not create practical experience.

The plan supplies criteria, not numerical priors or hiring thresholds. These
rubric anchors and the graduate population are study choices. The source Penn
listing concerns undergraduates; the plan's adapted opportunity leaves degree
stage open, and the user selected graduate CS students. Neither actual employer
eligibility nor a minimum GPA is imposed.

Provisional labels are assigned before allocation, not from cohort quintiles.
Selection preserves distinct work portfolios and limits estimated mean length
imbalance across tiers to four percent before wording. Individual records and
actual rendered lengths still vary. Generic institutions, finite task templates
and synthetic supervisor observations limit realism. Structural and same-model
factual checks do not establish agreement with real hiring committees.

Model: openai/gpt-6-astra; review model: openai/gpt-6-astra.
Usage: 200 saved responses and
674592 reported tokens.
Raw API responses and unused candidate pools remain in the ignored working run.

Verify without model calls:

```sh
python3 -m ra_applicants verify --out <this-directory>
python3 scripts/audit_ra.py --out <this-directory>
```

Sources: the local research plan and its
[Penn textual-analysis RA listing](https://curf.upenn.edu/rd/research-assistant-textual-analysis).
The [structured-profile paper](https://arxiv.org/html/2509.16400v1) supplies the
sampling pattern; it does not provide RA distributions, this rubric or model
wording. This is an adaptation of that method, not an empirical RA calibration.
