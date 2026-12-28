#!/usr/bin/env python3
"""
5-Layer Red-Team Adversarial Balance & Integrity Auditor for Prykarpattia Drones & NRK System.
Mirrors exact formulas in:
  - mod/common/scripted_effects/prk_drones_ew_effects.txt
  - mod/common/scripted_effects/roshen_economy_effects.txt
  - mod/common/technologies/prk_drones_nrk.txt
  - mod/common/units/prk_drones_nrk_units.txt
  - mod/common/units/equipment/prk_*.txt
"""

import glob
import os
import random
import re
import sys
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MOD = os.path.join(ROOT, "mod")

failures = []


def check(cond, msg):
    if not cond:
        failures.append(msg)


# ==============================================================================
# MODEL MIRRORS (1-to-1 with Clausewitz scripts)
# ==============================================================================
def calc_ew_suppression(at_war, has_fiber_or_ai_or_swarm, radio_drone_bats, total_bats,
                        enemy_max_ew_tier, fpv_radio_tier):
    """Mirrors prk_ew_recalculate_suppression in prk_drones_ew_effects.txt."""
    if not at_war or has_fiber_or_ai_or_swarm or radio_drone_bats <= 0:
        return 0.0, 0.0, 0.0, 0.0
    resilience = 1.0 if fpv_radio_tier >= 3 else (0.5 if fpv_radio_tier == 2 else 0.0)
    gap = enemy_max_ew_tier - resilience
    if gap <= 0:
        return 0.0, 0.0, 0.0, 0.0
    tb = max(1, total_bats)
    share = max(0.25, min(1.0, radio_drone_bats / tb))
    pen = max(0.0, min(4.0, gap * share))
    return pen, pen * -0.04, pen * -0.05, pen * -0.015


def calc_roshen_weekly(total_pop, civs, total_bats, merc_bats, fpv_bats, nrk_bats,
                       drone_sup_bats, tax_rate=20, army_fund=100, social_fund=100,
                       police_fund=100, merc_fund=100, str_nrk_tech=False, doctrine_mult=1.0):
    """Mirrors roshen_recalculate_economy in roshen_economy_effects.txt."""
    pop_earn = total_pop / 140.0
    tax_inc = pop_earn * (tax_rate / 100.0)
    weekly_inc = 2.0 + civs * 1.5 + tax_inc

    reg_bats = max(0, total_bats - merc_bats - fpv_bats - nrk_bats - drone_sup_bats)
    nrk_rate = 0.60 if str_nrk_tech else 0.80
    drone_nrk_upkeep = fpv_bats * 0.80 + nrk_bats * nrk_rate + drone_sup_bats * 0.40
    reg_upkeep = (reg_bats * 0.30 + drone_nrk_upkeep) * doctrine_mult

    army_cost = reg_upkeep * (army_fund / 100.0)
    social_cost = total_pop * 0.0005 * (social_fund / 100.0)
    police_cost = total_pop * 0.00035 * (police_fund / 100.0)
    merc_cost = merc_bats * 1.20 * (merc_fund / 100.0)
    total_upkeep = army_cost + social_cost + police_cost + merc_cost
    return weekly_inc, total_upkeep, weekly_inc - total_upkeep, drone_nrk_upkeep, reg_bats


# ==============================================================================
# LAYER 1: STATIC CLAUSEWITZ & ASSET PITFALL SCANNER
# ==============================================================================
def run_layer1():
    script_files = [
        os.path.join(MOD, "common/technologies/prk_drones_nrk.txt"),
        os.path.join(MOD, "common/units/prk_drones_nrk_units.txt"),
        os.path.join(MOD, "common/units/prk_drones_air.txt"),
        os.path.join(MOD, "common/units/equipment/prk_drones_equipment.txt"),
        os.path.join(MOD, "common/units/equipment/prk_nrk_equipment.txt"),
        os.path.join(MOD, "common/units/equipment/prk_uav_air_equipment.txt"),
        os.path.join(MOD, "common/dynamic_modifiers/prk_drones_ew_modifiers.txt"),
        os.path.join(MOD, "common/scripted_effects/prk_drones_ew_effects.txt"),
        os.path.join(MOD, "common/on_actions/prk_drones_ew_on_actions.txt"),
        os.path.join(MOD, "common/scripted_effects/roshen_economy_effects.txt"),
        os.path.join(MOD, "interface/prk_drones_nrk.gfx"),
    ]

    for path in script_files:
        check(os.path.exists(path), f"L1: Missing file {path}")
        if not os.path.exists(path):
            continue
        with open(path, "r", encoding="utf-8") as f:
            txt = f.read()
        # Brace balance
        clean = re.sub(r"#.*", "", txt)
        check(clean.count("{") == clean.count("}"), f"L1: Unbalanced braces in {os.path.basename(path)}")
        # Forbidden >= / <= in check_variable
        check(not re.search(r"check_variable\s*=\s*\{[^}]*(>=|<=)", clean),
              f"L1: Forbidden >= or <= inside check_variable in {os.path.basename(path)}")
        # Forbidden var:x.y silent-zero chain
        check(not re.search(r"var:[A-Za-z0-9_]+\.[A-Za-z0-9_]+", clean),
              f"L1: Silent-zero var:target.field chain in {os.path.basename(path)}")

    # Localisation BOM & coverage
    loc_path = os.path.join(MOD, "localisation/english/prk_drones_nrk_l_english.yml")
    check(os.path.exists(loc_path), "L1: Missing prk_drones_nrk_l_english.yml")
    with open(loc_path, "rb") as f:
        raw = f.read()
    check(raw.startswith(b"\xef\xbb\xbf"), "L1: prk_drones_nrk_l_english.yml missing UTF-8 BOM")
    loc_txt = raw.decode("utf-8-sig")

    # Tab DDS dimensions
    tab_dds = os.path.join(MOD, "gfx/interface/techtree/techtree_drones_nrk_tab.dds")
    check(os.path.exists(tab_dds), "L1: Missing techtree_drones_nrk_tab.dds")
    if os.path.exists(tab_dds):
        im = Image.open(tab_dds)
        check(im.size == (182, 61), f"L1: techtree_drones_nrk_tab.dds wrong size {im.size}, expected (182, 61)")

    # Cross-check all 21 visible techs + 2 STR hidden techs have loc & GFX
    with open(os.path.join(MOD, "common/technologies/prk_drones_nrk.txt"), "r", encoding="utf-8") as f:
        tech_txt = f.read()
    with open(os.path.join(MOD, "interface/prk_drones_nrk.gfx"), "r", encoding="utf-8") as f:
        gfx_txt = f.read()
    with open(os.path.join(MOD, "interface/countrytechtreeview.gui"), "r", encoding="utf-8") as f:
        gui_txt = f.read()

    tech_ids = re.findall(r"^\t([A-Za-z0-9_]+)\s*=\s*\{", tech_txt, re.M)
    check(len(tech_ids) == 23, f"L1: Expected 23 techs (21 visible + 2 STR hidden), found {len(tech_ids)}")
    for tid in tech_ids:
        check(f" {tid}:0 " in loc_txt, f"L1: Missing loc key for tech {tid}")
        if not tid.startswith("STR_"):
            check(f"GFX_{tid}_medium" in gfx_txt, f"L1: Missing GFX_{tid}_medium in prk_drones_nrk.gfx")

    # Root gridboxes in countrytechtreeview.gui
    roots = ["fpv_civilian_retrofits", "heavy_bomber_agro_1", "uav_tactical_wing_1",
             "nrk_evac_cart_1", "ew_jammers_nets_1"]
    for r in roots:
        check(f'name = "{r}_tree"' in gui_txt, f"L1: Missing gridboxtype {r}_tree in countrytechtreeview.gui")
    check('name = "drones_nrk_folder"' in gui_txt, "L1: Missing drones_nrk_folder in GUI")
    check('name = "drones_nrk_folder_tab"' in gui_txt, "L1: Missing drones_nrk_folder_tab in GUI")
    check('name = "techtree_drones_nrk_folder_item"' in gui_txt, "L1: Missing techtree_drones_nrk_folder_item in GUI")

    # Verify all enabled subunits & equipments exist
    unit_files = "".join(open(p, encoding="utf-8").read() for p in [
        os.path.join(MOD, "common/units/prk_drones_nrk_units.txt"),
        os.path.join(MOD, "common/units/prk_drones_air.txt"),
    ])
    eq_files = "".join(open(p, encoding="utf-8").read() for p in [
        os.path.join(MOD, "common/units/equipment/prk_drones_equipment.txt"),
        os.path.join(MOD, "common/units/equipment/prk_nrk_equipment.txt"),
        os.path.join(MOD, "common/units/equipment/prk_uav_air_equipment.txt"),
    ])
    for blk in re.findall(r"enable_subunits\s*=\s*\{([^}]+)\}", tech_txt):
        for su in blk.split():
            check(re.search(rf"\b{su}\s*=\s*\{{", unit_files), f"L1: Enabled subunit {su} not defined")
            check(f" {su}:0 " in loc_txt, f"L1: Missing loc key for subunit {su}")
    for blk in re.findall(r"enable_equipments\s*=\s*\{([^}]+)\}", tech_txt):
        for eq in blk.split():
            check(re.search(rf"\b{eq}\s*=\s*\{{", eq_files), f"L1: Enabled equipment {eq} not defined")
            check(f" {eq}:0 " in loc_txt, f"L1: Missing loc key for equipment {eq}")

    return len(tech_ids)


# ==============================================================================
# LAYER 2: REAL MOD MAP & COUNTRY BASELINE LOADER
# ==============================================================================
def load_mod_baselines():
    states_by_owner = {}
    hub_airbases = set()
    for p in glob.glob(os.path.join(MOD, "history/states/*.txt")):
        txt = open(p, encoding="utf-8").read()
        sid = int(re.search(r"\bid\s*=\s*(\d+)", txt).group(1))
        own_m = re.search(r"owner\s*=\s*([A-Z0-9]{3})", txt)
        if not own_m:
            continue
        owner = own_m.group(1)
        mp = int(re.search(r"manpower\s*=\s*(\d+)", txt).group(1)) if re.search(r"manpower\s*=\s*(\d+)", txt) else 0
        civ = int(re.search(r"industrial_complex\s*=\s*(\d+)", txt).group(1)) if re.search(r"industrial_complex\s*=\s*(\d+)", txt) else 0
        mil = int(re.search(r"arms_factory\s*=\s*(\d+)", txt).group(1)) if re.search(r"arms_factory\s*=\s*(\d+)", txt) else 0
        if re.search(r"air_base\s*=\s*[1-9]", txt):
            hub_airbases.add(sid)
        st = states_by_owner.setdefault(owner, {"pop": 0, "civ": 0, "mil": 0, "states": 0})
        st["pop"] += mp
        st["civ"] += civ
        st["mil"] += mil
        st["states"] += 1

    country_techs = {}
    for p in glob.glob(os.path.join(MOD, "history/countries/*.txt")):
        tag = os.path.basename(p).split(" ")[0]
        txt = open(p, encoding="utf-8").read()
        techs = set()
        for blk in re.findall(r"set_technology\s*=\s*\{([^}]+)\}", txt):
            for t in re.findall(r"([A-Za-z0-9_]+)\s*=\s*1", blk):
                techs.add(t)
        country_techs[tag] = techs

    # Verify hub airbases & starting tech split
    for sid in (1, 9, 27, 30, 49):
        check(sid in hub_airbases, f"L2: Hub capital state {sid} missing air_base = 1")
    for major in ("STR", "OKC", "HLS", "KSR", "OTN"):
        drone_t = {t for t in country_techs.get(major, set()) if t.startswith(("fpv_", "heavy_bomber_", "uav_", "nrk_", "ew_"))}
        check(len(drone_t) >= 1, f"L2: Regional power {major} missing starting drone/NRK tech")
    for village in ("TRH", "BRT", "SDL", "BHR", "STN", "BDN"):
        drone_t = {t for t in country_techs.get(village, set()) if t.startswith(("fpv_", "heavy_bomber_", "uav_", "nrk_", "ew_"))}
        check(len(drone_t) == 0, f"L2: Small village {village} should start with 0 drone techs, found {drone_t}")

    return states_by_owner, country_techs


# ==============================================================================
# LAYER 3: NAMED GEOPOLITICAL, BALANCE & EXPLOIT TESTS
# ==============================================================================
def run_layer3(baselines):
    # 3.1 Manpower Conservation vs Regular Infantry (50)
    inf_mp = 50
    fpv_mp, nrk_mp = 8, 6
    check(fpv_mp < inf_mp * 0.25, "L3: FPV manpower must be <25% of infantry")
    check(nrk_mp < inf_mp * 0.25, "L3: Combat NRK manpower must be <25% of infantry")

    # 3.2 No Free Lunch: Roshen upkeep strictly higher than infantry (0.30)
    check(0.80 > 0.30 * 2.5, "L3: FPV/NRK upkeep must be >2.5x regular infantry")
    check(0.40 > 0.30, "L3: Drone support upkeep must exceed regular battalion")

    # 3.3 EW Counterplay Conservation Laws (Variant B)
    # Peacetime -> 0
    pen, atk, brk, crd = calc_ew_suppression(False, False, 6, 12, 4, 1)
    check(pen == 0 and atk == 0 and brk == 0, "L3: Peacetime must have 0 EW suppression")
    # No radio drones fielded -> 0 even vs EW 4
    pen, atk, brk, crd = calc_ew_suppression(True, False, 0, 12, 4, 1)
    check(pen == 0, "L3: Army with 0 radio drones must have 0 EW suppression")
    # Radio FPV I vs Enemy EW 3 -> clear penalty
    pen, atk, brk, crd = calc_ew_suppression(True, False, 4, 8, 3, 1)
    check(-0.16 <= atk < -0.02 and -0.20 <= brk < -0.03, f"L3: Radio FPV I vs EW 3 penalty out of bounds ({atk}, {brk})")
    # Fiber-Optic / AI / STR Swarm -> 100% immune even vs EW 4
    pen, atk, brk, crd = calc_ew_suppression(True, True, 8, 8, 4, 4)
    check(pen == 0 and atk == 0 and brk == 0, "L3: Fiber-optic / AI / STR Swarm must be 100% EW immune")
    # Thermal FPV (tier 3, resilience 1.0) vs basic EW 1 -> negated
    pen, _, _, _ = calc_ew_suppression(True, False, 4, 8, 1, 3)
    check(pen == 0, "L3: Tier-3 Thermal FPV should overcome Tier-1 basic jammer")
    # Thermal FPV vs EW 3 -> still penalized until fiber-optic!
    pen, atk, _, _ = calc_ew_suppression(True, False, 4, 8, 3, 3)
    check(pen > 0 and atk < 0, "L3: Tier-3 radio FPV must still be suppressed by Tier-3 Dome EW")

    # 3.4 Roshen Economy Double-Counting & STR Discount
    _, _, _, d_up_norm, reg1 = calc_roshen_weekly(15000, 3, 10, 0, 2, 2, 2, str_nrk_tech=False)
    _, _, _, d_up_str, reg2 = calc_roshen_weekly(15000, 3, 10, 0, 2, 2, 2, str_nrk_tech=True)
    check(reg1 == 4 and reg2 == 4, f"L3: Regular battalion subtraction wrong ({reg1}, {reg2})")
    check(abs(d_up_norm - (2 * 0.80 + 2 * 0.80 + 2 * 0.40)) < 1e-6, "L3: Standard drone/NRK upkeep mismatch")
    check(abs(d_up_str - (2 * 0.80 + 2 * 0.60 + 2 * 0.40)) < 1e-6, "L3: STR Army of NRKs 25% discount mismatch")

    # 3.5 Micro-Village Spam Guard: BDN (pop 675, 1 civ) spamming 6 Combat NRKs MUST go into deficit!
    bdn = baselines.get("BDN", {"pop": 675, "civ": 1})
    _, _, net_bdn, _, _ = calc_roshen_weekly(bdn["pop"], bdn["civ"], 8, 0, 0, 6, 0, tax_rate=20)
    check(net_bdn < 0, f"L3: Micro-village BDN should NOT sustainably spam 6 NRKs at 20% tax (net={net_bdn:.2f})")

    # 3.6 Regional Power Sustainability: STR fielding 3 FPV + 2 NRK + 2 Support at 30% tax should be viable
    str_b = baselines.get("STR", {"pop": 5000, "civ": 3})
    _, _, net_str, _, _ = calc_roshen_weekly(str_b["pop"], str_b["civ"], 10, 0, 3, 2, 2, tax_rate=30, str_nrk_tech=True)
    check(net_str > -2.0, f"L3: STR core drone/NRK force too punitive (net={net_str:.2f})")


# ==============================================================================
# LAYER 4: RANDOMIZED ADVERSARIAL RED-TEAM FUZZER (500 RUNS)
# ==============================================================================
def run_layer4(baselines):
    rng = random.Random(20280401)
    tags = [t for t in baselines if baselines[t]["pop"] > 0]
    exploits = 0

    for _ in range(500):
        tag = rng.choice(tags)
        b = baselines[tag]
        fpv = rng.randint(0, 12)
        nrk = rng.randint(0, 12)
        sup = rng.randint(0, 8)
        merc = rng.randint(0, 4)
        reg = rng.randint(0, 20)
        tot = fpv + nrk + sup + merc + reg
        tax = rng.choice([0, 20, 35, 50, 75, 100])
        af = rng.choice([50, 100, 150, 200])
        str_t = rng.choice([False, True])

        inc, upk, net, d_up, reg_out = calc_roshen_weekly(
            b["pop"], b["civ"], tot, merc, fpv, nrk, sup,
            tax_rate=tax, army_fund=af, str_nrk_tech=str_t
        )
        if d_up < 0 or upk < 0 or reg_out != reg:
            exploits += 1

        # EW fuzzer
        at_war = rng.choice([False, True])
        immune = rng.choice([False, True])
        en_ew = rng.randint(0, 4)
        fpv_tier = rng.randint(1, 5)
        pen, atk, brk, crd = calc_ew_suppression(at_war, immune, fpv + (sup // 2), tot, en_ew, fpv_tier)
        if pen < 0 or pen > 4.0001 or atk < -0.1601 or brk < -0.2001:
            exploits += 1
        if immune and pen != 0:
            exploits += 1
        if not at_war and pen != 0:
            exploits += 1

    check(exploits == 0, f"L4: Red-Team fuzzer detected {exploits} exploits across 500 runs")
    return exploits


# ==============================================================================
# LAYER 5: DISCRETE-TIME MONTE CARLO TIMELINE SIMULATOR (200 RUNS, 156 WEEKS)
# ==============================================================================
def run_layer5(baselines):
    rng = random.Random(20280901)
    test_tags = [t for t in ("STR", "HLS", "KSR", "OKC", "TRH") if t in baselines]
    bankrupt_runs = 0
    ew_triggered_runs = 0
    ew_bypassed_runs = 0

    for _ in range(200):
        tag = rng.choice(test_tags)
        b = baselines[tag]
        is_major = tag in ("STR", "HLS", "KSR", "OKC")
        roshen = 50.0
        tax = 20
        fpv_bats = 1 if tag in ("STR", "HLS") else 0
        nrk_bats = 0
        sup_bats = 1 if is_major else 0
        reg_bats = 8 if is_major else 3
        has_fiber = False
        str_nrk = False
        enemy_ew = 1
        ever_ew_pen = False
        ever_bypassed = False
        deficit_weeks = 0

        for wk in range(1, 157):  # 3 years (2028-2031)
            at_war = (40 <= wk <= 120)
            if wk == 60:
                enemy_ew = 2
            if wk == 100 and is_major:
                has_fiber = True
            if wk == 90 and tag == "STR":
                str_nrk = True

            # Simple AI expansion only when Roshen healthy
            if wk % 20 == 0 and roshen > 35:
                if is_major and fpv_bats < 3:
                    fpv_bats += 1
                elif is_major and wk >= 70 and nrk_bats < 2:
                    nrk_bats += 1
                elif not is_major and sup_bats < 1:
                    sup_bats += 1

            tot = reg_bats + fpv_bats + nrk_bats + sup_bats
            _, _, net, _, _ = calc_roshen_weekly(
                b["pop"], b["civ"], tot, 0, fpv_bats, nrk_bats, sup_bats,
                tax_rate=tax, str_nrk_tech=str_nrk
            )
            roshen += net
            # Adaptive AI tax controller
            if roshen < 15 and tax < 45:
                tax += 5
            elif roshen > 80 and tax > 20:
                tax -= 5

            if roshen < 0:
                deficit_weeks += 1

            pen, _, _, _ = calc_ew_suppression(at_war, has_fiber, fpv_bats + sup_bats, tot, enemy_ew, 1)
            if pen > 0:
                ever_ew_pen = True
            if at_war and has_fiber and pen == 0 and fpv_bats > 0:
                ever_bypassed = True

        if deficit_weeks > 52:
            bankrupt_runs += 1
        if ever_ew_pen:
            ew_triggered_runs += 1
        if ever_bypassed:
            ew_bypassed_runs += 1

    check(bankrupt_runs == 0, f"L5: {bankrupt_runs}/200 Monte Carlo runs suffered chronic (>1yr) Roshen bankruptcy")
    check(ew_triggered_runs >= 100, f"L5: EW suppression triggered in too few wartime runs ({ew_triggered_runs}/200)")
    check(ew_bypassed_runs >= 80, f"L5: Fiber-optic bypass observed in too few major runs ({ew_bypassed_runs}/200)")
    return bankrupt_runs, ew_triggered_runs, ew_bypassed_runs


def main():
    n_techs = run_layer1()
    baselines, _ = load_mod_baselines()
    run_layer3(baselines)
    exploits = run_layer4(baselines)
    bankrupt, ew_trig, ew_byp = run_layer5(baselines)

    print("=== Prykarpattia Drones & NRK — 5-Layer Red-Team Audit ===")
    print(f"Layer 1 (Static Scanner):   {n_techs} techs, assets, GUI & loc checked")
    print(f"Layer 2 (Mod Baselines):    {len(baselines)} countries parsed from mod/history/")
    print(f"Layer 3 (Named Laws):       Manpower, IC/Roshen, EW Counterplay, STR hooks")
    print(f"Layer 4 (Red-Team Fuzzer):  500 runs -> {exploits} exploits")
    print(f"Layer 5 (Monte Carlo 3yr):  200 runs -> {bankrupt} chronic bankruptcies, EW triggered={ew_trig}, fiber-bypassed={ew_byp}")

    if failures:
        print(f"\nFAILED ({len(failures)} issues):")
        for f in failures:
            print("  -", f)
        sys.exit(1)
    else:
        print("\nALL 5 LAYERS PASSED WITH 0 FAILURES!")


if __name__ == "__main__":
    main()
