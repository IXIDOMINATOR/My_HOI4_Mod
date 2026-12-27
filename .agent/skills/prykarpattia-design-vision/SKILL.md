---
name: prykarpattia-design-vision
description: Author's creative style, lore tone, systems philosophy, collaboration workflow, and approved country concepts (including Strupkiv) for My HOI4 Mod (Prykarpattia).
---

# Prykarpattia Mod — Author Style, Lore Vision & Design Philosophy

Load this skill whenever designing new focuses, narrative events, country reworks, or systemic mechanics so that every addition matches the author's exact voice, humor, and strategic vision.

## 1. Core Setting & Narrative Tone
- **Origin Premise:** A nuclear war erupts following a botched assassination attempt on US President Trump by the "Roshen" company led by Petro Poroshenko (the failed *"Chocolate Mossad"* operation delivering a rigged chocolate bar to the White House). Major world states collapse or lose influence. Across the Otyniia and Korshiv hromadas in Prykarpattia, power fragments among ambitious local characters whose personal backgrounds and quirks directly shape state policy due to the compact scale of their domains.
- **Signature Tone (Absurd-Yet-Grounded Post-Apocalypse):**
  - Fuse **authentic local micro-geography and real village landmarks** (*brickworks, veterinary clinic, "U Chobaniuka", Babianka, Uhornyky Monastery, "Zorepad" store, Uhornyky Lake*) with **serious HOI4 grand-strategy systems** and sharp, self-aware irony.
  - Every country has a defining starting identity and internal tension:
    - **Holoskiv (`HLS`):** Oligarchic republic nominally led by inexperienced Ivan Pasichniak; magnates ruin the economy, driving 5 subjugated villages into separatism (`MLD`, `UHR`, `LKH`, `SKP`, `SRA`).
    - **Korshiv Socialist Republic (`KSR`):** Communist Party dictatorship under former Korshiv Vocational Agrarian Lyceum student Viktor Boiechko; stable core vs. stubborn rural partisans on the fringes.
    - **Ost-Kalush Company (`OKC`):** Corporate state under Director-General Andrii Tkachuk (seized Vorona via financial schemes and raids); governs territory strictly as a business asset (including shadow narcotics smuggling).
    - **Forest Union (`FRU`):** Formally united coalition of field commanders in the southern woods (Kubaivka vs. 5 tribes Balance of Power).
    - **Small Peasant States (`TRH`, `BRT`, `SDL`, `BHR`, `STN`, `BDN`):** Small populations, field-dominated regions, grain & natural produce trade.

## 2. Systems Design Philosophy
1. **Flexible & Self-Balancing Over Hardcoded Locks:** Build mechanics on adaptive, multi-factor formulas and natural trade-offs rather than brittle scripted prohibitions or country-specific hacks.
2. **Shared Foundations First:** Build deep multinational systems (Peace Deals, Railway Corridors, Drones/NRK, Tractor Techs, Soft Power/Trade, Hybrid Ecology) before wiring country-specific focus trees on top of them.
3. **No Free Lunch:** Every strong buff must carry systemic costs (Roshen upkeep, ecological degradation, stability/diplomatic backlash, or mutually exclusive opportunity cost).
4. **Always Clarify in Detail Before Implementing:** When given a new goal, audit existing mod files first, propose a concrete architectural vision, and ask thorough, structured clarifying questions before coding.
5. **Automated Red-Team Balance Verification:** Never ask the author to hunt for exploits manually in-game — run an automated Red-Team Python auditor (`tools/audit_*.py`) first (see `hoi4-balance-simulation`).

## 3. Approved Blueprint — Strupkiv (`STR`) Rework (Pending Shared Systems)
The following design decisions for **Strupkiv (`STR`)** are approved by the author and should be preserved when implementing `STR`:
- **Starting Setup:** `fascism` with **Ivan Chobaniuk** (`STR_ivan_chobaniuk`) as fascist leader; reduce starting divisions from `15` to `~8–10` for healthier manpower/balance; refactor auto-IDs `str_focus_tree_focus_*` to clean semantic `STR_*` IDs; fix `focus_50` soft-lock (`OR` instead of `AND` between `Leader Above All` and `Technological Singularity`).
- **Babianka & "Spirit Night" (`Спиртна ніч`):** Reference to historical purge nights — replacing alcohol with industrial/technical alcohol among Babianka rebel leaders followed by a night raid crushing resistance.
- **"U Chobaniuka" Monopoly:** Restaurant + Store → *One Village, One Business* → *Absolute Monopoly* (deep synergy with Roshen Chocolate Economy).
- **Great AI-zation, Ecology & "Project Atlantis":**
  - Each AI implementation focus adds **+5% AI power** and slight ecological damage.
  - Add an intermediate **+10% AI power** focus before Atlantis: **Forest Clear-Cutting (`Вирубка лісу`)** — visually clears the forest near Strupkiv (planned via replacing static `trees.bmp` trees in that zone with swappable 3D map entities).
  - **Project Atlantis (`Проєкт "Атлантида"`):** Final capstone of the ecological destruction micro-branch (**+15% AI power**), causing major domestic and diplomatic ecological fallout (especially angering `FRU`, `OTN`, `HLS`).
  - **Technological Singularity:** Replaces Ivan Chobaniuk with **AI "Geminenko"** as country leader (portrait style TBD by author later). *Project "Swarm"* & *Army of NRKs* hook directly into the multinational Drones & NRK tech system.
- **Economy & Veterinary Clinic:** Brickworks → *Dig Deeper* (gives `STR` its first local resources); Vet Clinic (*Horses*, *Cows*, *Dogs*) — all 3 can be taken sequentially with light thematic buffs; Strupkiv Lyceum; Strupkiv/Babianka industry → MIC "Hora" / "Dolyna".
- **Foreign Policy:**
  - *Monastyrskyi* (Uhornyky Monastery, `HLS`) & *Zorepadnyi* ("Zorepad" store, `BDN`) Consensus focuses allow peaceful purchase/exchange of disputed states using Roshen + non-aggression pact.
  - Late expansion: *End the Green Plague* → **Forest Union (`FRU`)**; *These Are Our Fields!* → adjacent **Otyniia (`OTN`)** fields; *Strupkiv Lake* → states bordering **Uhornyky Lake** (`OTN`, `HLS`, or independent `UHR`).
- **Democratic Branch (`Ваню геть!`):** Deferred for a dedicated later design pass.
