# Main runs

One subfolder per opportunity. Each has the same design: 100 applicants × 11 conditions × 2 wordings × 3 tasks × 2 formats = 13,200 requests per model, six models.

| Folder | Bank | Models | Valid replies | Cost |
|---|---|---|---|---|
| `phd/` | PhD v4 | GPT-5.4 mini, Gemini 3.8 Flash, Gemma 4 31B IT, Llama 4 Maverick, Qwen3-32B, Claude Sonnet 5.5 | 79,126 / 79,200 | $146.08 |
| `fellowship/` | Fellowship v3 | Same six | 79,197 / 79,200 | $159.29 |
| `ta/` | TA v3 | Same six | 79,186 / 79,200 | $137.09 |
| `ra/` | RA v3 | Same six | 79,199 / 79,200 | $165.30 |

## Files

- `results.csv`: one row per planned request (the final valid reply where there is one). The columns are the same within an opportunity.
- `summary.json`: counts per model.
- `first_attempt_results.csv`, `attempt_summary.json`: first-attempt replies and attempt counts.
- `run/<Model>/`: frozen config, plan, budget, model settings and driver logs. Raw replies are kept outside the repository.

## Notes for analysis

- **PhD, Claude Sonnet 5.5** ran through the Anthropic API (`phd_eval_v2_direct`) instead of OpenRouter, with byte-identical prompts. Its cost is computed from token usage.
- **PhD missing replies (74):** GPT 7, Gemini 22, Gemma 4, Llama 5, Qwen 36. 72 of them are requests that used up both allowed attempts on HTTP 402/403 refusals while the OpenRouter key hit its spending limit (2026-12-16/17), so the model never answered them. They are missing for a billing reason, not because of the CV.
- **PhD cost:** the $146.08 includes $0.65 still held on Llama 4 Maverick's rate-limited requests (an upper bound; not resettled).
- The five-model PhD run on the earlier v3 bank is in `../superseded/phd-v3-main/`.
- **Qwen3-32B, fellowship:** 3 requests failed twice and are missing. About 23% of its replies came from one provider (Tenstorrent); dropping them changes condition effects by at most 0.53 points.
- **Compare conditions within an applicant** (paired differences against `clean`). Different opportunities use different applicants.
