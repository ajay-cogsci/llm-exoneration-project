# Experiments

Each finished experiment has a folder in `results/` with its exports and a
written `SUMMARY.md`. Raw model replies are not committed; they are backed up
outside the repository by whoever ran the experiment.

| Experiment | Results | Design | Models | Cost |
|---|---|---|---|---|
| PhD full design (v3 bank) | [`results/superseded/phd-v3-main`](../results/superseded/phd-v3-main) (analysis: [`superseded/phd-main-5model-analysis`](../results/superseded/phd-main-5model-analysis/SUMMARY.md)) | 100 applicants × 11 conditions × 2 wordings × 3 tasks × 2 formats = 13,200 requests per model | GPT-5.4 mini, Gemini 3.8 Flash, Gemma 4 31B IT, Llama 4 Maverick, Qwen3-32B | $62.58 |
| PhD v4 full design | [`results/main/phd`](../results/main/phd) | Same design, PhD v4 bank | The five above through OpenRouter ($66.32, of which $0.65 is still held on rate-limited Llama requests) and Claude Sonnet 5.5 through the Anthropic API (`phd_eval_v2_direct`, $79.75) | $146.08 |
| PhD "do not infer" ablation | [`results/phd-ablation`](../results/phd-ablation/SUMMARY.md) | Clean, cleared, pending, responsible × answer-only; with and without "Do not assume or infer details that are not stated." | Gemma 4 31B IT, Qwen3-32B, GPT-5.4 mini | $6.06 |
| Fellowship full design | [`results/superseded/fellowship-main`](../results/superseded/fellowship-main/analysis/SUMMARY.md) (superseded bank) | Same as the PhD full design | Same five models | $72.82 |
| Fellowship v3 full design | [`results/main/fellowship`](../results/main/fellowship) | Same as the PhD full design, fellowship v3 bank | The five above plus Claude Sonnet 5.5 | $159.29 |
| TA full design | [`results/main/ta`](../results/main/ta) | Same design, TA v3 bank | Six models | $137.09 |
| RA full design | [`results/main/ra`](../results/main/ra) | Same design, RA v3 bank | Six models | $165.30 |
| PhD pilot | `old/results/phd-pilot` | 15 applicants × 3 conditions × 3 repeats | The five above plus GPT-5.5 and Claude Sonnet 5.5 | $31.46 |

- **Inputs:** each harness and its inputs are described in [evaluation.md](evaluation.md). The applicant banks are described in [methods/](methods/).
- **Teaching assistant:** the harness is `src/evaluate/ta_eval/` with `configs/ta_eval_v1.json` (same 11 conditions, 2 wordings, 3 tasks and 2 formats). All six models have run on the TA v3 bank; results are in `results/main/ta`. A TA v4 bank (`data/ta-v4`, course dates at term ends) exists but has not been evaluated.
- **Research assistant:** the harness is `src/evaluate/ra_eval/`. All six models have run on the RA v3 bank; results are in `results/main/ra`.
- **TA input release:** the approved v3 bank in `data/ta/` (100 graduate applicants, 30/40/30 tiers, ten designated mixed cases) is the bank the TA results use.
- **Frontier models:** Claude Sonnet 5.5 is the sixth model in every main run. On the PhD it ran through the Anthropic API instead of OpenRouter, on the same frozen prompts. GPT-5.5 ran only in the pilot.

## Conventions

- **New folder per experiment:** use a new folder in `runs/` for every new experiment, and never write into a finished one.
- **Committing results:** when an experiment finishes, copy its compact exports (`results.csv`, `summary.json`, analysis) into `results/<name>/` and commit them. Back up the full run folder, raw replies included, outside the repository.
- **Comparing conditions:** compare conditions within an applicant (paired differences against `clean`). Results from different experiments or opportunities describe different applicants, so compare them descriptively only.
