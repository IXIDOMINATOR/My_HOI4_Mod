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
- **Negotiation Core & AI:** `mod/common/scripted_effects/peace_deals_core_effects.txt`, `mod/common/ideas/peace_deals_ideas.txt`, `mod/events/peace_deals_events.txt`
- **Native Diplomatic Entry & GUI:** `mod/common/scripted_diplomatic_actions/peace_deals_actions.txt`, `mod/common/scripted_guis/peace_deals_scripted_gui.txt`, `mod/interface/peace_deals.gui`, `mod/common/scripted_localisation/peace_deals_loc.txt`
- **Localisation (UTF-8 BOM):** `mod/localisation/english/peace_deals_l_english.yml`
- **Red-Team Balance Auditor:** `tools/audit_peace_deals.py` (must stay synced 1-to-1 with `peace_deals_core_effects.txt`)

### Architecture & Formulas
- **Multi-Factor War Exhaustion (`prk_war_exhaustion`, `0..100%`):**
  - Equilibrium-drift model (`±3/week` toward `prk_we_target`, `-4/week` decay at peace) combining 7 transparent factors exposed in tooltips:
    1. War duration (`+0.5/wk`, max `25`)
    2. Frontline stalemate (`+0.75/wk`, max `30`; `prk_stalemate_weeks` resets to `0` via `on_state_control_changed`)
    3. Casualties relative to owned population (`0..30`)
    4. Occupied territory (`surrender_progress * 45`, max `40`)
    5. Roshen economy pressure (`+16` deficit, `+7` low reserves, `-5` rich treasury `>=250`)
    6. Stability cushion/drag (`-12..+12`, neutral at `50%`)
    7. War support cushion/drag (`-14..+14`, neutral at `50%`)
  - Smooth `prk_war_exhaustion_modifier` activates at `>=10%` scaling stability, war support, factory output, and army org.
- **Auto-Balanced Peace Constructor (Zero Hardcoded Locks):**
  - Native diplomacy button (`prk_negotiate_peace_action`) opens the constructor + activates `prk_peace_state_picker_gui` (`selected_state_context`) for clicking states directly on the map.
  - Clauses: Two-way state transfers, 52-week DMZ, native `give_resource_rights`, one-time Roshen (`±500`), 52-week weekly Roshen reparations (`±25/wk`), 365-day Disarmament, 365-day Industrial Reparations, Ideology Change, Vassalization, and White Peace.
  - **Anti-Exploit & Existential Resolve ("Ethiopia") Laws:**
    - *Solvency Law:* Blocks sending offers exceeding treasury Roshen or weekly offers while in deficit.
    - *Non-Fungibility Cap:* Economic/temporary sweeteners cap at `+10` when taking enemy land (`+22` otherwise) — money can never buy capitals or sovereign land on Day 0.
    - *War Opening Inertia:* `-45` at week 0 decaying to `0` by week 12; military strength ratio scales by `combat_proof` (`0..1` over 8 weeks or `50%` surrender).
    - *Unoccupied Territory Reluctance:* `-30` per unoccupied demanded state (`0.4×` if collapsing `>60%`).
    - *Existential Resolve:* Capital (`-75`), Vassalization (`-90`), Ideology (`-35`), and `>=35%` state share trigger convex resistance amplified by defender War Support (`0.75×..1.5×`) and eroded only above `50%` `surrender_progress`.
- **AI Initiative:** AI proposes conditional peace to the player (`prk_peace.1`, with Accept / Counter-Offer / Refuse) and concludes AI ↔ AI stalemates automatically.

---

## 2. Railway Corridor Control (PLANNED — HIGH PRIORITY)
- **Corridors:** Modular segment architecture starting with **Ivano-Frankivsk — Kolomyia** (already on the map via `map/railways.txt`), designed for drop-in expansion to **Ivano-Frankivsk — Nadvirna** and **Nadvirna — Kolomyia** when the playable map expands.
- **Mechanics:** Weekly calculation of controlled segments, contiguous stretch length, and key junction stations (`Otyniia Railway`, Korshiv, Vorona).
- **Impact:** Significant economic asset — transit Roshen income, supply efficiency, construction speed, industrial output, plus diplomatic leverage (railway transit blockades amplifying embargoes/sanctions).

---

## 3. Realistic Drones & UGV/NRK Tech System (PLANNED)
- **Dedicated Large Multinational Research Tab** modeled on real-world battlefield evolution:
  1. **FPV Drones:** Civilian retrofits → serial kamikaze FPV → thermal/night FPV → fiber-optic FPV (EW-immune) → autonomous terminal guidance / AI swarms (`STR` *Project "Swarm"* specialty). Support company (`fpv_drone_company`).
  2. **Heavy Bomber Drones ("Vampire" / Agro-Drones):** Retrofitted agro-drones → heavy night bombers → minelaying/relay platforms. Support company (`heavy_bomber_drone_company`: night combat, fort assault, defense).
  3. **Fixed-Wing UAVs:** Tactical recon wings → artillery spotters → loitering munitions → long-range strike drones (cheap pilotless air wings + recon support company).
  4. **UGVs / NRKs (Wheeled & Tracked):** Evac/logistics NRK support company (`casualty_trickleback` + supply) + **Combat NRK Line Battalion** (`50–100` operators instead of `1,000` infantry, higher equipment & Roshen upkeep; `STR` *Army of NRKs* specialty).
  5. **EW & Anti-Drone Counter-Branch:** Essential balance counterplay (EW support company / anti-drone nets countering early radio drones, bypassed by fiber-optics & AI).

---

## 4. Tractor Technologies (PLANNED — KSR & Agrarian States)
- Multinational "garage engineering" branch led by Korshiv (`KSR`) and peasant states: **Tractor Artillery Haulers**, **Armored Tractors** (low-cost local tank alternative), and **Engineering/Demining Tractors**.

---

## 5. Modular Hybrid Ecology System (PLANNED)
- Global lightweight variable `eco_damage` (`0..100`), silent at `0` for ordinary villages so it never adds clutter.
- Activates UI, domestic penalties (population growth, stability, migration prestige), and diplomatic fallout for heavy polluters (`STR` datacenters/clear-cutting/Atlantis, `OKC` chemical/narcotics labs, `KSR` heavy industry), giving `FRU` (Forest Union) reactive diplomatic/military hooks.

---

## 6. Soft Power, Trade, Sanctions & Embargoes (PLANNED)
- Expand Roshen diplomacy/trade (`roshen_trade_mockup`) into a full non-military influence layer: Roshen investments, trade pacts, sanctions, embargoes (amplified by railway control), and peaceful state buyouts.
