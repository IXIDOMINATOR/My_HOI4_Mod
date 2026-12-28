---
name: prykarpattia-core-mechanics
description: Master architecture of multinational shared mechanics in Prykarpattia (Peace Deals & Dynamic War Exhaustion, Railway Corridor Control, Realistic Drones & NRK Techs, Tractor Techs, Hybrid Ecology, and Soft Power/Trade).
---

# Prykarpattia Multinational Core Mechanics — Architecture & Roadmap

This skill documents the shared, multinational gameplay systems of **My HOI4 Mod (Prykarpattia)** — both implemented systems and the approved architectural roadmap for upcoming systems.

---

## 1. Peace Deals & Dynamic Multi-Factor War Exhaustion (IMPLEMENTED)

### Core Files
- **War Exhaustion Engine:** `mod/common/scripted_effects/peace_deals_we_effects.txt`, `mod/common/dynamic_modifiers/peace_deals_modifiers.txt`, `mod/common/on_actions/peace_deals_on_actions.txt`
- **Negotiation Core, Presets & Unified AI Builder:** `mod/common/scripted_effects/peace_deals_core_effects.txt`, `mod/common/ideas/peace_deals_ideas.txt`, `mod/events/peace_deals_events.txt`
- **Game Rules:** `mod/common/game_rules/peace_deals_game_rules.txt` (`PRK_PEACE_AI_BALANCED` / `PLAYER_ONLY` / `DYNAMIC`)
- **Native Diplomatic Entry & GUI:** `mod/common/scripted_diplomatic_actions/peace_deals_actions.txt`, `mod/common/scripted_guis/peace_deals_scripted_gui.txt`, `mod/interface/peace_deals.gui`, `mod/common/scripted_localisation/peace_deals_loc.txt`
- **Localisation (UTF-8 BOM):** `mod/localisation/english/peace_deals_l_english.yml`
- **5-Layer Red-Team Balance Auditor:** `tools/audit_peace_deals.py` (46 named scenarios + 500 fuzz + 200 Monte Carlo + static Clausewitz scanner; must stay synced 1-to-1 with `peace_deals_core_effects.txt`)

### Architecture & Formulas
- **Multi-Factor War Exhaustion (`prk_war_exhaustion`, `0..100%`):**
  - Proportional convergence (`35%` of gap/week, clamped `±8`, `-4/week` decay at peace) combining 7 transparent factors exposed in tooltips:
    1. War duration (`+0.5/wk`, max `25`)
    2. Frontline stalemate (`+0.75/wk`, max `30`; `prk_stalemate_weeks` resets to `0` via `on_state_control_changed`)
    3. Casualties relative to owned population (`0..30`)
    4. Occupied territory: `max(surrender_progress, occupied_states_ratio * 0.85) * 45` (max `40`, handles low-VP Prykarpattia field/forest states)
    5. Roshen economy pressure (`+16` deficit, `+7` low reserves, `-5` rich treasury `>=250`)
    6. Stability cushion/drag (`-12..+12`, neutral at `50%`)
    7. War support cushion/drag (`-14..+14`, neutral at `50%`)
  - **Low-Intensity / Asymmetric War Scaling:** Strong nations with `0` occupied states, `<5` casualty WE, and no Roshen deficit scale duration & stalemate pressure by `×0.55` so majors don't collapse against tiny non-threatening neighbors.
  - Smooth `prk_war_exhaustion_modifier` activates at `>=10%` scaling stability, war support, factory output, and army org.
- **Auto-Balanced Peace Constructor (Zero Hardcoded Locks):**
  - Native diplomacy button (`prk_negotiate_peace_action`, blocked for subjects) opens the live-refreshing constructor (`on_daily` + `on_state_control_changed`) + unclipped floating `selected_state_context` map state-picker.
  - **3 Quick Scenario Presets:** `Frontline Freeze` (`prk_pd_preset_frontline`), `Status Quo` (`prk_pd_reset_draft`), and `Auto-Balance` (`prk_pd_preset_auto_draft`).
  - Clauses: Two-way state transfers (must leave `>=1` state), 52-week DMZ, native `give_resource_rights`, one-time Roshen (`±500`), 52-week weekly Roshen reparations (`±25/wk`, auto-cancels if payer becomes a third-party subject), 365-day Disarmament, 365-day Industrial Reparations, Ideology Change, Vassalization (blocked on subjects/faction members).
  - **Anti-Exploit, Multinational & Existential Resolve ("Ethiopia") Laws:**
    - *Solvency Law:* Blocks offers exceeding treasury Roshen or weekly offers while in deficit.
    - *Non-Fungibility Cap:* Economic/temporary sweeteners cap at `+10` when taking enemy land (`+22` otherwise).
    - *War Opening Inertia:* Uses `min(our_war_wks, en_war_wks)` (`-45` at week 0 → `0` by week 12) so fresh newcomers cannot exploit an already-exhausted target; military strength scales by `combat_proof`.
    - *Coalition & Unique-Front Realism:* Counts only unique enemy blocs (independent non-faction states or faction leaders) so 1 alliance != 4 fronts; credits coalition/subject occupation and `0.7×` subject divisions; applies **Faction Backing Loyalty (`-45`)** to minor faction members while their leader is undefeated (`<50%` surrender).
    - *Homeland Core Defense:* Metropole nations strongly resist ceding their own national cores that are not cores of the proposer (`-16` occ / `-26` unocc, `×1.25` for `>=15`-state metropoles, eroded only above `65%` collapse).
    - *Existential Resolve:* Capital (`-75`), Vassalization (`-90`), Ideology (`-35`), and `>=35%` state share trigger convex resistance amplified by defender War Support (`0.75×..1.5×`), eroded only above `50%` occupation.
    - *Total-Core Anti-Separatist Guard:* AI regimes refuse partial peace deals that would leave a rump enclave containing only the AI's own national cores (`NOT = { all_owned_state = { is_core_of = ROOT } }`, plus explicit `BBK ↔ STR` AI guard).
    - *Ideology & Leadership:* Opponent ideology (`dem +10`, `neu +3`, `com -5`, `fas -12`), same-ideology affinity (`+8`) vs. ideological clash (`-10`), and leader traits (`±8`).
- **Unified AI ↔ AI & AI → Player Diplomacy:**
  - AI ↔ AI uses the **exact same engine** via `prk_pd_ai_build_and_propose` (greedy knapsack: cores/claims → adjacent border states → solvency-checked Roshen → DMZ → disarmament/ind. rep), protected by symmetric `Finishing Blow Guard`, operational lull checks, `is_historical_focus_on` stricter thresholds, `prk_peace_deals_ai_rule`, race-condition guard when player UI is open, and `prk_pd_sync_hls_crisis` (called by both manual treaties and `prk_peace.1.a`).

---

## 2. Railway Corridor Control (PLANNED — HIGH PRIORITY)
- **Corridors:** Modular segment architecture starting with **Ivano-Frankivsk — Kolomyia** (already on the map via `map/railways.txt`), designed for drop-in expansion to **Ivano-Frankivsk — Nadvirna** and **Nadvirna — Kolomyia** when the playable map expands.
- **Mechanics:** Weekly calculation of controlled segments, contiguous stretch length, and key junction stations (`Otyniia Railway`, Korshiv, Vorona).
- **Impact:** Significant economic asset — transit Roshen income, supply efficiency, construction speed, industrial output, plus diplomatic leverage (railway transit blockades amplifying embargoes/sanctions).

---

## 3. Realistic Drones & UGV/NRK Tech System (IMPLEMENTED)

### Core Files
- **Technology Tags & GUI Tab:** `mod/common/technology_tags/00_technology.txt` (`drones_nrk_folder`, `prk_drones_tech`, `prk_fpv_tech`, `prk_bomber_drone_tech`, `prk_uav_tech`, `prk_nrk_tech`, `prk_ew_tech`), `mod/interface/countrytechtreeview.gui` (`drones_nrk_folder` tab at `x=378`, replacing hidden naval tabs), `mod/interface/prk_drones_nrk.gfx`, `mod/gfx/interface/techtree/techtree_drones_nrk_tab.dds` (`182×61`, 2 frames)
- **Tech Tree:** `mod/common/technologies/prk_drones_nrk.txt` (21 visible techs across `2028–2035` + 2 hidden `STR` specialty techs `STR_project_swarm_tech`, `STR_army_of_nrk_tech`)
- **Equipment:** `mod/common/units/equipment/prk_drones_equipment.txt`, `mod/common/units/equipment/prk_nrk_equipment.txt`, `mod/common/units/equipment/prk_uav_air_equipment.txt`
- **Sub-Units:** `mod/common/units/prk_drones_nrk_units.txt` (ground line battalions & support companies), `mod/common/units/prk_drones_air.txt` (`prk_loitering_uav` CAS wing)
- **EW Counterplay Engine (Variant B):** `mod/common/scripted_effects/prk_drones_ew_effects.txt`, `mod/common/dynamic_modifiers/prk_drones_ew_modifiers.txt`, `mod/common/on_actions/prk_drones_ew_on_actions.txt`
- **Strupkiv Focus Hooks:** `mod/common/national_focus/STR_focus.txt` (`str_focus_tree_focus_46` *Project "Swarm"*, `str_focus_tree_focus_47` *Army of NRKs*)
- **Localisation (UTF-8 BOM):** `mod/localisation/english/prk_drones_nrk_l_english.yml`
- **5-Layer Red-Team Balance Auditor:** `tools/audit_drones_nrk.py` (static scanner, real 28-country baseline loader, named laws, 500-run fuzzer, 200-run 3-year Monte Carlo; must stay synced 1-to-1 with `prk_drones_ew_effects.txt` & `roshen_economy_effects.txt`)

### Architecture & Unit Scale (Calibrated to `infantry = 50` manpower)
1. **FPV Drones (Line Battalion `fpv_drone_battalion`, `8` manpower, width `1`, `0.80` Roshen/wk):** Civilian retrofits (`2028`) → Serial kamikaze (`2029`) → Thermal/night (`2031`) → Fiber-optic (`2032`, EW-immune) → Autonomous AI swarm (`2034`).
2. **Heavy Bomber Drones (Support Company `heavy_bomber_drone_company`, `10` manpower, `0.40` Roshen/wk):** Retrofitted agro-drones (`2028`) → Heavy night bomber "Vampire" (`2030`) → Minelaying & relay platforms (`2032`).
3. **Fixed-Wing UAVs (Hybrid Model):**
   - *Tactical Recon ("Leleka" / "Shark"):* Support company `uav_recon_company` (`8` manpower, `0.40` Roshen/wk, no airfield needed, recon + artillery spotting).
   - *Loitering Munitions (`2032`):* Pilotless CAS air wing `prk_loitering_uav` (`20`/wing, `1` manpower).
   - *Deep-Strike One-Way UAVs "Liutyi" (`2034`):* `type = missile`, `one_use_only = yes` launched from `rocket_site`.
   - 5 hub capitals (`OTN` 1, `OKC` 9, `KSR` 27, `HLS` 30, `STR` 49) start with `air_base = 1` (field launch strips).
4. **UGVs / NRKs:** Logistics/evac support `nrk_logistics_company` (`6` manpower, `0.40` Roshen/wk) + **Combat NRK Line Battalion** `combat_nrk` (`6` manpower, width `2`, `0.80` Roshen/wk, or `0.60` with `STR_army_of_nrk_tech`). Wheeled (`2031`) → Tracked assault (`2033`) → Autonomous (`2035`).
5. **EW & Anti-Drone Counter-Branch:** Support company `ew_antidrone_company` (`10` manpower, `0.40` Roshen/wk) + dynamic `prk_ew_suppression_modifier` (up to `-16%` attack / `-20%` breakthrough / `-0.06` coordination based on enemy EW tier vs. radio resilience × radio drone share). Fully bypassed by `fpv_fiber_optic`, `fpv_ai_swarm`, or `STR_project_swarm_tech`.
- **Starting Tech Split (`2028`):** Regional leaders (`STR`, `OKC`, `HLS`, `KSR`, `OTN`) start with 1–2 tier-1 drone/EW techs; small villages start with `0`.

---

## 4. Tractor Technologies (PLANNED — KSR & Agrarian States)
- Multinational "garage engineering" branch led by Korshiv (`KSR`) and peasant states: **Tractor Artillery Haulers**, **Armored Tractors** (low-cost local tank alternative), and **Engineering/Demining Tractors**.

---

## 5. Modular Hybrid Ecology System (IMPLEMENTED)
- Core files: `mod/common/dynamic_modifiers/prk_ecology_modifiers.txt`, `mod/common/scripted_effects/prk_ecology_effects.txt`, `mod/common/on_actions/prk_ecology_on_actions.txt`, `mod/localisation/english/prk_ecology_l_english.yml` (+ `ukrainian/`).
- Global lightweight variable `eco_damage` (`0..100`), **silent at `0`** for ordinary villages so it never adds clutter or removes/skips `prk_ecology_damage_modifier`.
- Smooth penalties at `>0`: Stability (`-0.25%/pt`, max `-25%`), Monthly Population (`-0.40%/pt`, max `-40%`), War Support (`-0.10%/pt`, max `-10%`), Factory Output (`-0.10%/pt`, max `-10%`).
- Wired into `STR` (AI-zation, *Deforestation*, *Project Atlantis*, *Clean Oprashyna*, and *Uhornyky Lake Sanctuary* joint focus).

## 6. Joint Focus Branch — Uhornyky Lake Pact (IMPLEMENTED)
- `mod/common/national_focus/PRK_uhornyky_lake_joint_focus.txt` (Saadabad-Pact style `joint_focus` tree, 5 nodes: `UHR_LAKE_joint_pact`, fishing, tourism, boat ferries, clean sanctuary).
- Shared across `STR`, `OTN`, `HLS`, and `UHR` once `STR` sets `PRK_uhornyky_lake_pact_active` via `STR_uhornyky_lake_initiative`.

## 7. Soft Power, Trade, Sanctions & Embargoes (PLANNED)
- Expand Roshen diplomacy/trade (`roshen_trade_mockup`) into a full non-military influence layer: Roshen investments, trade pacts, sanctions, embargoes (amplified by railway control), and peaceful state buyouts.
