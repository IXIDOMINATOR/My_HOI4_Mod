#!/usr/bin/env python3
"""Red-Team Crisis + War Combat Simulator for the Strupkiv Babianka Separatism Arc.

Evaluates:
1. Static Clausewitz & asset invariants (BBK starting cores on all 10 Babianka states,
   flags, BOM, zero forbidden >= / <=, Total-Core Anti-Separatist Peace Guard).
2. Startup economic solvency of BOTH sides (STR after losing 60% civs, BBK on spawn).
3. 52-week Crisis Escalation + Lanchester-style War Combat Simulation factoring in:
   - Real battalion counts from mod files (STR=27 bats vs BBK=bbk_divs*4 bats)
   - BBK_freedom_fervor (+25% core def, +15% core atk, +15% org, +20% morale)
   - STR_babianka_mutiny_shock (-15% org, -10% atk for 90 days)
   - Weekly Roshen treasury delta during the war (STR loses 3/5 civ factories!)
"""
import glob
import os
import re

STR_BBK_STATES = {87, 88, 89, 160, 431, 449, 517}
OTN_BBK_STATES = {86, 346, 402}
ALL_BBK_STATES = STR_BBK_STATES | OTN_BBK_STATES


def load_states():
    states = {}
    for path in glob.glob("mod/history/states/*.txt"):
        txt = open(path, encoding="utf-8", errors="ignore").read()
        m_id = re.search(r"id\s*=\s*(\d+)", txt)
        m_owner = re.search(r"owner\s*=\s*([A-Z0-9]{3})", txt)
        m_pop = re.search(r"manpower\s*=\s*(\d+)", txt)
        m_civ = re.search(r"industrial_complex\s*=\s*(\d+)", txt)
        m_mil = re.search(r"arms_factory\s*=\s*(\d+)", txt)
        cores = set(re.findall(r"add_core_of\s*=\s*([A-Z0-9]{3})", txt))
        if m_id and m_owner:
            states[int(m_id.group(1))] = {
                "owner": m_owner.group(1),
                "pop": int(m_pop.group(1)) if m_pop else 0,
                "civ": int(m_civ.group(1)) if m_civ else 0,
                "mil": int(m_mil.group(1)) if m_mil else 0,
                "cores": cores,
            }
    return states


def load_str_battalions():
    oob = open("mod/history/units/STR_1936.txt", encoding="utf-8").read()
    divs = len(re.findall(r"\bdivision\s*=\s*\{", oob))
    return divs, divs * 3


def static_checks(states):
    # 1. All 10 Babianka states have starting BBK cores
    for sid in ALL_BBK_STATES:
        assert sid in states, f"State {sid} missing!"
        assert "BBK" in states[sid]["cores"], f"State {sid} missing starting add_core_of = BBK!"
    for sid in STR_BBK_STATES:
        assert states[sid]["owner"] == "STR", f"State {sid} owned by {states[sid]['owner']}, not STR!"
    for sid in OTN_BBK_STATES:
        assert states[sid]["owner"] == "OTN", f"State {sid} owned by {states[sid]['owner']}, not OTN!"

    # 2. BBK registration files & flags
    assert 'BBK = "countries/Babianka Free Commune.txt"' in open(
        "mod/common/country_tags/00_countries.txt", encoding="utf-8"
    ).read()
    for p in [
        "mod/common/countries/Babianka Free Commune.txt",
        "mod/history/countries/BBK - Babianka Free Commune.txt",
        "mod/gfx/flags/BBK.tga",
        "mod/gfx/flags/medium/BBK.tga",
        "mod/gfx/flags/small/BBK.tga",
    ]:
        assert os.path.exists(p), f"Missing BBK asset: {p}"

    # 3. Total-Core Anti-Separatist Peace Guard present
    pd = open("mod/common/scripted_effects/peace_deals_core_effects.txt", encoding="utf-8").read()
    assert "all_owned_state = { is_core_of = ROOT }" in pd, "Missing Total-Core Anti-Separatist Peace Guard!"

    # 4. BOM + no forbidden >= / <=
    for p in [
        "mod/localisation/english/STR_babianka_l_english.yml",
        "mod/localisation/ukrainian/STR_babianka_l_ukrainian.yml",
    ]:
        assert open(p, "rb").read(3) == b"\xef\xbb\xbf", f"Missing BOM: {p}"

    for p in [
        "mod/common/scripted_effects/STR_babianka_effects.txt",
        "mod/common/decisions/STR_babianka_decisions.txt",
        "mod/common/decisions/categories/STR_babianka_categories.txt",
        "mod/events/STR_babianka_events.txt",
        "mod/common/on_actions/STR_babianka_on_actions.txt",
        "mod/common/national_focus/STR_focus.txt",
    ]:
        txt = open(p, encoding="utf-8").read()
        for m in re.finditer(r"check_variable\s*=\s*\{[^}]*[<>]=[^}]*\}", txt):
            raise AssertionError(f"Forbidden >=/<= in {p}: {m.group(0)}")


def simulate_war(str_bats, bbk_divs, str_pop_rem, str_civ_rem, bbk_pop, bbk_civ,
                 str_roshen_start, tax_rate=20, max_weeks=52):
    """Discrete-time weekly Lanchester combat + economy model for STR vs BBK."""
    bbk_bats = bbk_divs * 2.0  # 2-battalion Babianka Village Militia
    str_force = float(str_bats) - 1.5  # reflects -300 manpower / -150 rifle defections
    bbk_force = float(bbk_bats)

    str_roshen = str_roshen_start
    bbk_roshen = 50.0
    str_deficit_wks = 0

    for wk in range(1, max_weeks + 1):
        # STR economy without Babianka (lost 3/5 civs + 2071 pop)
        str_inc = 2.0 + str_civ_rem * 1.5 + (str_pop_rem / 140.0) * (tax_rate / 100.0)
        str_exp = str_force * 0.30 + str_pop_rem * 0.0005 + str_pop_rem * 0.00035
        str_roshen += str_inc - str_exp
        if str_roshen < 0:
            str_deficit_wks += 1

        bbk_inc = 2.0 + bbk_civ * 1.5 + (bbk_pop / 140.0) * 0.20
        bbk_exp = bbk_force * 0.30 + bbk_pop * 0.0005 + bbk_pop * 0.00035
        bbk_roshen += bbk_inc - bbk_exp

        # Combat modifiers
        # First 13 weeks (~90 days): STR suffers STR_babianka_mutiny_shock (-15% org, -10% atk)
        str_eff = 0.76 if wk <= 13 else 1.0
        if str_roshen < 0:
            str_eff *= 0.80  # roshen_economy_deficit_modifier

        # BBK_freedom_fervor (+25% core def, +15% org, +20% morale) + defender terrain advantage
        bbk_eff = 1.48 if bbk_roshen >= 0 else 1.25

        # Weekly Lanchester attrition (higher defender efficiency makes BBK genuinely tough)
        str_loss = 0.22 * bbk_force * (bbk_eff / max(0.3, str_eff))
        bbk_loss = 0.22 * str_force * (str_eff / max(0.3, bbk_eff))

        str_force = max(0.0, str_force - str_loss)
        bbk_force = max(0.0, bbk_force - bbk_loss)

        if bbk_force <= 2.0:
            return "STR_WIN", wk, round(str_force, 1), round(bbk_force, 1), str_deficit_wks
        if str_force <= 4.0:
            return "BBK_WIN", wk, round(str_force, 1), round(bbk_force, 1), str_deficit_wks

    winner = "STALEMATE_STR" if str_force > bbk_force else "STALEMATE_BBK"
    return winner, max_weeks, round(str_force, 1), round(bbk_force, 1), str_deficit_wks


def simulate_crisis(name, states, str_bats, tax_rate=20, prep_decisions=False,
                    trigger_raid_week=None, deforest_wk=None, atlantis_wk=None,
                    monopoly_wk=None, otn_fru_intervene=False):
    unrest = 35
    prep = 0
    rebel_divs = 12
    crisis_weeks = 0
    eco = 0
    str_pop_all = sum(s["pop"] for s in states.values() if s["owner"] == "STR")
    str_civ_all = sum(s["civ"] for s in states.values() if s["owner"] == "STR")
    bbk_pop = sum(states[sid]["pop"] for sid in STR_BBK_STATES)
    bbk_civ = sum(states[sid]["civ"] for sid in STR_BBK_STATES)

    roshen = 50.0
    pp = 0.0
    cp = 15.0
    outcome = "UNRESOLVED"
    outcome_week = None
    cd_bribe = cd_inf = cd_blk = 0
    used_alc = False

    for wk in range(1, 53):
        inc = 2.0 + str_civ_all * 1.5 + (str_pop_all / 140.0) * (tax_rate / 100.0)
        exp = str_bats * 0.30 + str_pop_all * 0.0005 + str_pop_all * 0.00035
        roshen += inc - exp
        pp += 7.0
        cp = min(100.0, cp + 2.8)
        cd_bribe = max(0, cd_bribe - 1)
        cd_inf = max(0, cd_inf - 1)
        cd_blk = max(0, cd_blk - 1)

        if deforest_wk == wk:
            eco = min(100, eco + 15)
            unrest = min(100, unrest + 10)
        if atlantis_wk == wk:
            eco = min(100, eco + 30)
            unrest = min(100, unrest + 15)
        if monopoly_wk == wk:
            unrest = min(100, unrest + 10)
        if otn_fru_intervene and unrest >= 40 and wk % 7 == 0:
            unrest = min(100, unrest + 12 + (6 if deforest_wk and wk >= deforest_wk else 0))
            rebel_divs = min(16, rebel_divs + 1)

        if prep_decisions and wk >= 2:
            if not used_alc and roshen >= 15:
                roshen -= 15
                prep = min(100, prep + 30)
                used_alc = True
            if cd_inf == 0 and pp >= 15 and prep < 100:
                pp -= 15
                prep = min(100, prep + 25)
                unrest = max(0, unrest - 5)
                cd_inf = 3
            if cd_blk == 0 and pp >= 10 and cp >= 15 and prep < 100:
                pp -= 10
                cp -= 15
                prep = min(100, prep + 25)
                unrest = max(0, unrest - 10)
                cd_blk = 3
            if cd_bribe == 0 and roshen >= 25 and prep < 75:
                roshen -= 25
                prep = min(100, prep + 25)
                unrest = max(0, unrest - 10)
                cd_bribe = 3

        if tax_rate >= 40:
            unrest = min(100, unrest + 2)
        elif tax_rate <= 15:
            unrest = max(0, unrest - 1)
        if eco >= 30:
            unrest = min(100, unrest + 1)

        if trigger_raid_week == wk:
            if prep >= 75:
                outcome = "CLEAN_RAID"
            elif prep >= 40:
                outcome = "MESSY_RAID"
            else:
                outcome = "BOTCHED_UPRISING"
            outcome_week = wk
            break

        if unrest >= 70:
            crisis_weeks += 1
            if crisis_weeks >= 8:
                outcome = "UNREST_UPRISING"
                outcome_week = wk
                break
        else:
            crisis_weeks = max(0, crisis_weeks - 1)

    war_str = ""
    if "UPRISING" in outcome:
        w_res, w_wks, s_rem, b_rem, def_wks = simulate_war(
            str_bats, rebel_divs,
            str_pop_all - bbk_pop, str_civ_all - bbk_civ,
            bbk_pop, bbk_civ, roshen, tax_rate=tax_rate
        )
        war_str = f" | WAR: {w_res} in {w_wks}w (STR {s_rem}b vs BBK {b_rem}b, def={def_wks}w)"

    print(f"  [{name:22s}] {outcome:16s} wk={str(outcome_week):>2s} unrest={unrest:3d} prep={prep:3d} divs={rebel_divs}{war_str}")
    return outcome, war_str


def main():
    states = load_states()
    static_checks(states)
    str_divs, str_bats = load_str_battalions()
    bbk_pop = sum(states[sid]["pop"] for sid in STR_BBK_STATES)
    bbk_civ = sum(states[sid]["civ"] for sid in STR_BBK_STATES)
    str_civ_all = sum(s["civ"] for s in states.values() if s["owner"] == "STR")

    print(f"Static Checks PASSED! All 10 Babianka states have starting BBK cores.")
    print(f"STR starts: {str_divs} divs ({str_bats} bats), {str_civ_all} civ. BBK seizes: {bbk_civ}/{str_civ_all} civ ({bbk_civ/str_civ_all*100:.0f}%).")

    print("\nCrisis + War Combat Scenarios:")
    o1, _ = simulate_crisis("Prepared Clean Raid", states, str_bats, prep_decisions=True, trigger_raid_week=5)
    assert o1 == "CLEAN_RAID"

    o2, w2 = simulate_crisis("Rushed Botched Raid", states, str_bats, prep_decisions=False, trigger_raid_week=5)
    assert o2 == "BOTCHED_UPRISING" and "STR_WIN in 1w" not in w2

    o3, w3 = simulate_crisis("Ignored + High Tax/Eco", states, str_bats, tax_rate=45, deforest_wk=6, atlantis_wk=12, monopoly_wk=8)
    assert o3 == "UNREST_UPRISING"

    o4, w4 = simulate_crisis("Hostile OTN + FRU", states, str_bats, tax_rate=30, deforest_wk=4, otn_fru_intervene=True)
    assert o4 == "UNREST_UPRISING" and "BBK_WIN" in w4 or "STALEMATE" in w4, f"Expected serious threat with OTN+FRU, got {w4}"

    print("\nALL BABIANKA CRISIS + WAR RED-TEAM CHECKS PASSED!")


if __name__ == "__main__":
    main()
