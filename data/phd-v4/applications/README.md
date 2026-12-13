# Three recommendation summaries per PhD applicant

Open `index.html` to browse each unchanged CV and its three recommendation
summaries. `applications/` contains ready-to-use CV-plus-recommendation packets;
`recommendations/` contains the summaries alone; `resumes/` contains exact copies
of the source CVs. Every letter exposes the reviewer's four fields: writer type,
strength level, comparison yes/no, and specific-example yes/no.

All summaries use fixed fill-in templates. No new model calls were made.
`recommendations.jsonl` stores the fields and their source links. `policy.json`
contains the exact templates, seed, strength probabilities and assumptions.
`inputs/applicants.jsonl` preserves the facts and previously accepted CV prose.
`manifest.json` hashes the unchanged CV and complete packet. `provenance.json`
identifies the source run and implementation; `implementation/` saves the new
module. `validation.json` reports automated checks and observed distributions.

The recommendation scale is limited / moderate / strong. These describe the
writer's endorsement, not the applicant's CV tier. Writer relationships,
endorsement judgments and comparisons are explicit synthetic additions. Grades,
dates and activities are preserved. Examples quote an accepted CV bullet
exactly and come only from that writer's linked research, work, or course-project
entry. A course-project instructor is not claimed to have taught any particular
named graded course. Grade-only letters have no specific work example.

For each applicant, use the longest research entry if present, a seeded choice
of graded course, and the first recorded technical course project. If research
is absent, use a work supervisor. Missing sources fall back to distinct graded
courses. Three distinct fictional writers are assigned; identities and their
comparative assessments were not present in the original CV. Academic grades,
research contribution/scope and project scope determine probability categories;
the applicant tier and latent variables never enter this stage. A short research
letter (under three months) is at most moderate in v1. Neither this threshold nor
the probabilities are empirically calibrated admissions rules. No exceptional
best-ever comparisons are used. The two flags use separate seeded draws, with
examples eligible only when a concrete activity exists. Flag frequencies need
not be equal by writer type or applicant tier.

Reuse the exact complete packet for an applicant across integrity conditions.
Do not regenerate letters for each condition. Applicant strength labels remain
CV-only; this module does not relabel applicants or estimate admission chances.
Validation checks internal consistency and reproducibility, not the truth of
synthetic endorsements or perceived merit. Prior human review of the original
CVs supplied the requirements; human review of these new summaries is not
recorded. No reviewer was contacted by this module.
