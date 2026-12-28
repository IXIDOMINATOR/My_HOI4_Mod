# My HOI4 Mod (Prykarpattia) — Agent Operating Guide

This is a total-conversion mod for **Hearts of Iron IV (`1.20.*`)** set in Prykarpattia.

## Key References
- Full technical notes & gameplay overview: `PROJECT_INSTRUCTIONS.md`
- Lore, countries, leaders, ideologies: `Історія і геймплей/LORE.md`
- Mod files: `mod/` (see `mod/AGENTS.md`)
- Generation, simulation & validation scripts: `tools/` (see `tools/AGENTS.md`)
- Visual web editor (HOI4 Mod Studio): `editor/` (see `editor/AGENTS.md`)

## Available Domain Skills (`.agent/skills/`)
Load the relevant `SKILL.md` before working in these areas:
- `hoi4-map-generation` — `3072×2048` OSM GeoJSON map, rivers, Prut lake barrier, provinces, buildings, railways, 3D chunks.
- `hoi4-focus-tree-design` — Focus tree design, narrative consistency, Clausewitz scripting.
- `roshen-chocolate-economy` — Weekly Roshen treasury, tax/budget sliders, deficit penalties, AI budget management.
- `hoi4-balance-simulation` — Discrete-time Python Monte Carlo simulations, Red-Team adversarial exploit auditors (`tools/audit_*.py`), and `on_weekly` telemetry.
- `prykarpattia-design-vision` — Author's creative style, lore tone, systems philosophy, and approved country concepts (including Strupkiv).
- `prykarpattia-core-mechanics` — Shared multinational mechanics (Peace Deals & War Exhaustion, Railway Corridors, Drones & NRK, Tractor Techs, Hybrid Ecology, Soft Power).
- `hoi4-portrait-style` — Vanilla HOI4 leader/general portrait generation and `156×210` DDS wiring.
- `hoi4-mod-studio` — Local visual editor architecture, build, and QA.
- `hoi4-release-audit` — Parallel 4-way subagent audit (logs/map, localisation/encoding, lore, balance).

## Verification Gates (Always Run Before Finishing)
- **Mod changes (`mod/`):** Run `python3 tools/validate_mod.py` and confirm `0` errors.
- **Editor changes (`editor/`):** Run `cd editor && npm run check` (`tsc --noEmit && node --test tests/*.test.mjs && vite build`).
- **In-game launch verification:** Use `DISPLAY=:0 "/home/ivan/.local/share/Steam/steamapps/common/Hearts of Iron IV/hoi4" -gdpr-compliant -start_tag=HLS` (or `-debug -crash_data_log`). **Never** use `-hands_off` (false-positive `SIGSEGV` at `Session change`).

## Non-Negotiable Rules
1. **Documentation Language:** Write all technical instructions, skills, lore docs, and `AGENTS.md` files in **English**.
2. **Proactive Skill Updates:** After any significant engine fix, new canonical script, or invariant discovery, update (or propose updating) the relevant `.agent/skills/*/SKILL.md` (see `.agent/rules/proactive-skill-updates.md`).
3. **Never touch `backups/`** or overwrite raw `.osm.geojson` / `.psd` source files unless explicitly requested by the user.
4. **Use MCP tools when available** (`prykarpattia-hoi4` server): prefer `lookup_state`, `lookup_province`, `lookup_focus`, `find_missing_loc`, `read_hoi4_error_log`, and `validate_mod` over ad-hoc one-liner scripts.
5. **Context Sync Flag (`-sync` / `-s`):** Whenever the user includes `-sync` or `-s` in a message, immediately synchronize the mod's persistent context (relevant `.agent/skills/*/SKILL.md` files, `AGENTS.md`, and `.agent/rules/*` as appropriate) with all new systems, fixes, design decisions, and lessons learned from the current conversation — then briefly list what was updated.
