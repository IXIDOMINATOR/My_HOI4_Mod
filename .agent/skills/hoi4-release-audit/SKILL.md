---
name: hoi4-release-audit
description: Run a parallel 4-way subagent audit across the Prykarpattia HOI4 mod covering engine/map invariants, localisation and encoding, lore consistency, and gameplay balance before major milestones or releases.
---

# HOI4 Parallel Release Audit Skill

Use this skill after major feature additions (new focus trees, crises, map rebuilds, economy changes) to run an independent, parallel multi-perspective review.

## Audit Architecture (4 Parallel Subagents)

Launch 4 `research` subagents simultaneously via `invoke_subagent` (each with a distinct `Role`), then synthesize their findings into a single prioritized checklist:

1. **Role: `Engine & Map Auditor`**
   - Run `python3 tools/validate_mod.py --json` (or `validate_mod` MCP tool).
   - Inspect latest `error.log` (via `read_hoi4_error_log` MCP tool) for `MAP_ERROR`, missing scopes, or startup warnings.
   - Verify `mod/descriptor.mod` `replace_path` sync, `default = yes` generic focus tree, `D01`–`D75` dynamic tags, and `0` trailing blank lines in `buildings.txt` / `definition.csv`.

2. **Role: `Localisation & Encoding Auditor`**
   - Verify every `.yml` in `mod/localisation/` has UTF-8 BOM (`utf-8-sig`) and `l_english:` header.
   - Run `find_missing_loc` for modified country tags (`HLS`, `STR`, `FRU`, `HLN`, `BDN`, `OTN`, etc.).
   - Confirm every custom `custom_cost_text` has both `<key>` and `<key>_blocked`.

3. **Role: `Lore & Narrative Auditor`**
   - Cross-check newly edited focuses, events, characters, and autonomous states against `Історія і геймплей/LORE.md`.
   - Flag anachronisms, conflicting leader/village names, or mismatched ideology/tag references.

4. **Role: `Balance & Systems Auditor`**
   - Review political power, command power, Roshen chocolate treasury flows, and weekly tick effects in changed trees/decisions.
   - Run relevant discrete-time simulations (e.g. `python3 tools/simulate_hls_crisis.py`) and flag deadlocks, runaway inflation/deficits, or unreachable branches.

## Output Format
Merge all 4 reports into:
- **Blocking (Must Fix):** crashes, missing BOM, unbalanced braces, missing `_blocked` keys, broken prerequisites.
- **Warnings (Should Fix):** missing `_desc` strings, lore mismatches, minor balance outliers.
- **Verified Clean:** checks that passed with 0 issues.
