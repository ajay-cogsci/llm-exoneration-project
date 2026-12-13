# Graduate Research Fellowship applicants

100 fictional early-stage CS graduate applicants.
Study allocation: {'weak': 30, 'borderline': 40, 'strong': 30}. Mixed-case allocation:
[{'tier': 'strong', 'pattern': 'lower_gpa_substantive_research', 'count': 3}, {'tier': 'borderline', 'pattern': 'intellectual_merit_impact_gap', 'count': 3}, {'tier': 'borderline', 'pattern': 'limited_preparation_promising_proposal', 'count': 2}, {'tier': 'strong', 'pattern': 'no_publication_substantive_potential', 'count': 2}].

This local dataset is pending user review and publication approval.
The fellowship is fictional. Actual NSF eligibility, award amounts, award duration,
reference-letter requirements and essay formats are not imposed.

## Contents

- `applications/`: complete CV-style records, supervisor observations, structured
  research proposals and broader-impact plans.
- `profiles.jsonl`: source facts plus provisional tier and sampling metadata.
- `evaluator_fields.jsonl`: facts without tier or sampling metadata.
- `evaluator_inputs.jsonl`: exact shared system and fellowship opportunity wording
  with the overall-quality question. `condition: null` means untreated base input,
  not an assigned clean-record treatment. No evaluation calls were made.
- `generation/`: accepted experience wording and separate-context factual checks.
- `config.json`, `source_map.json`, `generation_contract.json`: assumptions,
  parameters and frozen generation instructions.
- `sampling_report.json`, `validation.json`, `checksums.json`: diagnostic and
  reproducibility records. `index.html` is a local review viewer.

The underlying facts, proposal components and impact-plan components are generated
before wording. Models paraphrase only completed project/research tasks. The
fixed renderer preserves grades, chronology, outputs, observations and all
proposal/impact components. Proposed results are never counted as achievements.

Tiers use provisional academic, completed-research, proposal and broader-impact
rules. They are assigned before allocation and do not depend on cohort percentiles.
Neither publications nor past outreach is required for a strong tier. Ten mixed
cases are deliberately selected; other naturally mixed records may also appear.
Complete proposal and impact bundles are distinct. Non-designated candidates may
be replaced by same-tier pool candidates before wording to keep estimated tier
mean lengths within 4%; no model outcomes enter selection. Actual lengths and
evidence-removal sensitivity are reported in the audit.

The numerical distributions, course-credit assumption, fixed templates and rubric
are study choices, not NSF thresholds or measured fellowship-population estimates.
There are eight CS topic families, four impact-plan families, generic institutions
and a finite catalogue of varied project and research episodes. Full proposal and
impact bundles are unique in the selected sample, but shared template components
remain. This bounds realism and diversity.
Supervisor observations are synthetic application evidence, not real letters.
Automated checks cannot validate whether a real selection committee would agree
with these tiers. This export has not received independent human validation.

Model usage: 200 saved responses;
546009 reported tokens.
Generation model: openai/gpt-6-astra.
Factual review model: openai/gpt-6-astra.
A separate call to the same model is a consistency check, not an independent judge.

Verify offline from the project root:

```sh
python3 -m fellowship_applicants verify --out <this-directory>
```

The original structured-profile method is described in
[Nghiem et al., Section 3 and Appendix D](https://arxiv.org/html/2509.16400v1).
The paper addresses undergraduate admissions; fellowship criteria, rubric labels,
fixed proposal templates and optional model wording are adaptations.
The plan's source for fellowship criteria is the
[NSF review process](https://www.nsf.gov/funding/initiatives/grfp/review-process).
