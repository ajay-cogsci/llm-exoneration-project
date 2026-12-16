# Main runs

One subfolder per opportunity. Each has the same design: 100 applicants × 11 conditions × 2 wordings × 3 tasks × 2 formats = 13,200 requests per model, six models.

| Folder | Bank | Models | Valid replies | Cost |
|---|---|---|---|---|
| `phd/` | PhD v3 (five models), PhD v4 (Claude Sonnet 5.5) | GPT-5.4 mini, Gemini 3.8 Flash, Gemma 4 31B IT, Llama 4 Maverick, Qwen3-32B, Claude Sonnet 5.5 | 79,200 / 79,200 | $142.33 |
| `fellowship/` | Fellowship v3 | Same six | 79,197 / 79,200 | $159.29 |
| `ta/` | TA v3 | Same six | 79,186 / 79,200 | $137.09 |
| `ra/` | RA v3 | Same six | 79,199 / 79,200 | $165.30 |

## Files

- `results.csv`: one row per planned request (the final valid reply where there is one). The columns are the same within an opportunity.
- `summary.json`: counts per model.
- `first_attempt_results.csv`, `attempt_summary.json`: first-attempt replies and attempt counts (fellowship, TA, RA; for PhD only Claude Sonnet 5.5 has these, in `phd/run/Claude-Sonnet-5.5/`).
- `run/<Model>/`: frozen config, plan, budget, model settings and driver logs. Raw replies are kept outside the repository.

## Notes for analysis

- **PhD mixes two banks.** `phd/results.csv` has a `bank` column: `phd-v3` for the five models run earlier, `phd-v4` for Claude Sonnet 5.5 (run through the Anthropic API with `phd_eval_v2_direct`). Applicant ids differ (`PHDv3-…`, `PHDv4-…`). Within-model, within-applicant contrasts are unaffected; compare Sonnet's PhD levels with the other models descriptively.
- **Qwen3-32B, fellowship:** 3 requests failed twice and are missing. About 23% of its replies came from one provider (Tenstorrent); dropping them changes condition effects by at most 0.53 points.
- **Compare conditions within an applicant** (paired differences against `clean`). Different opportunities use different applicants.
