# TA applications v3

These are the 100 TA packets from `../applications/` (v2) with text fixes applied. The edits were made by `make_v3.py`, which edits the text directly: nothing was regenerated and no API calls were made. `changes.csv` lists every change, with the text before and after.

The packet IDs inside the files are unchanged (`TA-v2-…`).

## Changes

| Change | Count |
|---|---|
| Expected completion `2026-12` changed to `2027-05`, so the applicant is still enrolled for the TA term | 17 packets |
| Undergraduate GPA brought within 0.3 of the mean of the listed undergraduate grades | 42 packets |
| Evidence sentences (written, oral, teaching performance) now use one of 3 paraphrases per rating level instead of one fixed sentence. The satisfactory and effective levels are reworded to read clearly positive | 299 lines |
| Teaching interest is written in the first person | 100 lines |
| "…experience reported." changed to "…experience.", and the empty "Not applicable" teaching-performance section removed | 26 packets |
| Course and project dates moved to term ends (May, August, December) | 308 lines |

## Not changed

- The availability block.
- "Fictional University A/B".
- Skills that no project uses (13 packets).
- Repeated project titles.

## Notes

- `profiles.jsonl`, `checksums.json`, `index.html` and the other files in `data/ta/` still describe v2.
- The GPA and wording changes can shift how strong an applicant looks, so the v2 tier labels haven't been re-checked against v3.
- v3 hasn't been evaluated.
