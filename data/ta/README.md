# Graduate introductory CS TA applicants, version 3

100 fictional graduate applicants, with study allocation
{'weak': 30, 'borderline': 40, 'strong': 30} and ten designated mixed cases in the full sample.
All selected applicants are available for the advertised duties. Applicants with
no teaching history can be strong. Communication is sampled separately from
teaching history. Courses, grades, projects, skills and education histories vary.

## Approved release status

This approved version addresses the human review of the previous TA sample.
Only TA v3 is retained in the current repository. Discarded TA resumes and pilots
have been removed; PhD, fellowship and RA files remain unchanged. No evaluation
run has been performed. The sample contains 57 master's and 43 doctoral
CS students. The plan's exact prompts and existing TA rubric are retained.

| Check | Previous v2 | Approved v3 |
| --- | --- | --- |
| Unique written observations / 100 | 3 | 90 |
| Unique oral observations / 100 | 3 | 85 |
| Unique teaching-feedback observations | 3 / 99 | 89 / 91 |
| Unique teaching-interest statements / 100 | 3 | 75 |
| Applicants listing tools absent from recorded projects | 13 | 0 |
| Cumulative GPAs checked against complete grade ledgers | Not available | 100 / 100 |

GPA is computed from 40 equally weighted synthetic course grades, rounded with
Decimal half-up rounding. Named undergraduate courses and the remaining grade
counts must reconcile. The maximum observed difference between the listed and
remaining-course means is 0.439; the provisional construction limit is 0.45.
This is a plausibility constraint, not an empirical or institutional admissions rule.

Each applicant has two or three projects. Tools appear only when recorded in
those projects; applied skills have explicit source-project links. A narrow tool
list can still be legitimate: the one-language doctoral example supports five
applied capabilities across two projects. These focused TA packets do not claim
to be exhaustive doctoral CVs or empirically representative graduate histories.

All 100 outputs passed bounded factual review. A separate read-only audit
recomputed GPA from exported data, checked the rendered text and exact plan
prompts, and measured repetition. Six deliberately selected edge cases were read
closely against source records; this was not independent human validation.
Some formulaic language and a minor compound-topic conjunction remain.
Template variation does not establish equal perceived strength across phrasings.

Detailed results: `audit.json`, `spot_check.json`, `prose_screen.json`,
`viewer_check.json` and `revision_history.json`. The HTML viewer's 100 packets
match the application text files. No browser layout inspection was performed.

The final run used 200 saved API responses and 410,517 reported tokens. An earlier
three-packet style pilot used six additional responses and 12,862 tokens before
topic-list wording was corrected. Combined usage: 206 responses and 423,379 tokens;
these are usage counts, not a billing estimate.

## Files

- `applications/`: the complete application profiles, including supporting
  communication and teaching-performance evidence. These are not CVs alone.
- `index.html`: local research viewer; its tier and mixed-case annotations are
  excluded from the application files and evaluator messages.
- `profiles.jsonl`: source facts plus private study metadata and provisional tiers.
- `evaluator_fields.jsonl`: source facts only.
- `evaluator_inputs.jsonl`: the plan's exact shared system message (committee
  placeholder resolved), TA opportunity and overall-quality prompt. No integrity
  treatment is attached: `condition: null` does not mean a clean record.
  No evaluations have been run. Reuse the same application across treatments.
- `prompts/`: the shared system template, resolved system message and TA opportunity.
- `generation/`: accepted wording and separate-context factual-check results.
- `config.json`, `generation_contract.json`, `source_map.json`: reproducible choices.
- `sampling_report.json`, `validation.json`, `dataset.json`,
  `application_manifest.json`, `checksums.json`: diagnostics and file hashes.

All people, institutions, activities, instructor observations and supervisor
feedback are fictional. Supporting evidence uses fixed templates grounded in the
same source record as the CV sections. No recommendation letters or essays have
been added. The research plan supplies criteria, not numerical thresholds or
empirical applicant distributions. See [the TA method](../../docs/methods/ta.md)
for the mapping, rubric rules, mixed-case definition and limitations.

## Generation and verification

GPT-6 Astra at medium reasoning effort writes only titles and two short factual
bullets per project or teaching entry. It receives no tier or mixed-case label.
A separate context checks each output against the fixed record. Grades, dates,
roles, feedback, teaching interest and availability render deterministically.
Repairs, if needed, change wording only. Raw API records stay in the local run.

Saved API responses: 200.
Reported total tokens: 410517.
Accepted profiles by number of wording repairs: {"0": 100}.
Usage totals are not a billing estimate.

```sh
python3 -m ta_applicants verify --out data/ta
```

The audit can also be run with `python3 scripts/audit_ta.py`; it requires only
this release. The v2 comparison above is historical aggregate evidence, not a
dependency on discarded resumes.

This command makes no API calls. It reproduces the pool and selection, recomputes
labels, checks hashes and rerenders every application and assessment message.
Fresh model prose is not guaranteed to repeat. Automated checks and same-model
factual review do not establish real hiring accuracy, empirical realism or
independent human agreement. The PhD datasets are preserved. Exporting a dataset does not approve it for publication.

The current canonical code reproduces the approved source pool, selected profiles,
model contract and rendered applications. The saved source-implementation hash
records the generation-time code; cleanup did not regenerate applicant content.
Earlier pilot token totals are retained as usage history; the discarded pilot
resumes and their raw responses have been removed.
