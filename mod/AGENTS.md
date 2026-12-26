# `mod/` — HOI4 1.20 Clausewitz & Asset Invariants

When editing files inside `mod/`, strictly enforce these engine invariants:

## Localisation (`mod/localisation/`)
- All `.yml` files **must** be encoded as **UTF-8 with BOM** (`utf-8-sig`) and start with `l_english:`.
- Every `custom_cost_text = <key>` in `mod/common/decisions/` **must** define both `<key>` and `<key>_blocked` in localisation.
- Place map overrides (`STATE_*`, `VICTORY_POINTS_*`, `STRATEGICREGION_*`, `SUPPLYAREA_*`) in `mod/localisation/english/replace/`.

## Clausewitz Scripting (`common/`, `events/`, `history/`, `interface/`)
- Keep `{}` braces strictly balanced across all `.txt` and `.gui` files.
- **`common/ideas/_manpower.txt`:** Always preserve `law = yes`, `use_list_view = yes` inside `mobilization_laws`, and valid `allowed` blocks (never `allowed = { always = no }`).
- **`common/national_focus/`:** Always retain at least one `default = yes` fallback tree (`00_generic.txt`).
- **`common/autonomous_states/`:** Put dynamic conditions (`has_country_flag`) in `can_take_level`, not `allowed`.
- **Mid-game spawned tags:** Explicitly call `roshen_init_economy = yes` when spawning a country after `on_startup`.
- **Dynamic tags:** Keep `D01`–`D75` and `zz_dynamic_countries.txt` intact to prevent peace conference `SIGSEGV`.

## Map & Descriptors (`map/`, `descriptor.mod`)
- `rivers.bmp`, `terrain.bmp`, `cities.bmp`, `trees.bmp`: 8-bit indexed BMP with 256-color palette (`bits offset 1078`) and **`biClrUsed = 0`, `biClrImportant = 0`** (bytes `46..54`).
- `map/definition.csv` and `map/buildings.txt`: **no trailing blank lines**; every `coastal = true` land province must have a `naval_base_spawn` entry.
- Keep `replace_path` entries synced between `mod/descriptor.mod` and `/home/ivan/.local/share/Paradox Interactive/Hearts of Iron IV/mod/my_hoi4_mod.mod`.

## Quick Validation
Run `python3 tools/validate_mod.py` (or `--file <path>` for a single edited file).
