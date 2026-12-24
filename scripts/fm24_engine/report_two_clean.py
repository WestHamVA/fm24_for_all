from __future__ import annotations

from typing import Any

from .core import ROLE_PI_LIBRARY, TARGET_DEPTH_MINS, contract_year, fixed_pos_groups, parse_nat_tokens, utc_now_str
from .report_master_playbook import _format_attr_filter, _format_perf_filter




def _sub_when_to_use(sub: dict[str, Any]) -> str:
    if sub.get("slot") == "GK_SUB":
        return "Backup GK — injury or red card only"
    role = sub.get("role", "")
    joker_prefix = "Joker cover · " if sub.get("joker") else ""
    if role in ("AF(At)", "DLF(Su)"):
        return f"{joker_prefix}Chasing a goal (60'+) — fresh striker / shift to 2 up top"
    if role in ("IF(At)", "IW(Su)", "AP(Su)", "W(Su)"):
        return f"{joker_prefix}Unlock low block / tired FBs (60'+) — width & final pass"
    if role in ("DM(De)", "DLP(De)"):
        return f"{joker_prefix}Hold a lead (65'+) — screen the #10 pocket & slow tempo"
    if role in ("BBM(Su)", "MEZ(Su)", "DLP(Su)"):
        return f"{joker_prefix}Fresh midfield legs (60'+) — sustain high press & progression"
    if role in ("CD(De)", "BPD(De)", "WCB(De)"):
        return f"{joker_prefix}Close out match (75'+) — aerial/box cover or back-3 shift"
    if role in ("FB(Su)", "WB(Su)", "WB(At)", "IWB(De)"):
        return f"{joker_prefix}Flank fatigue cover (60'+) — keep pressing & overlap width"
    return f"{joker_prefix}Tactical rotation (60'+) for tired starter"

OPPONENT_COUNTERS: dict[str, dict[str, str]] = {
    "4-2-3-1": {
        "pick": "3-5-2 (or 4-3-3 at home)",
        "tweak": "In 3-5-2, drop DLP(De) into the DM stratum to kill their #10 pocket; switch WBR to WB(Su) away vs elite wingers.",
    },
    "4-3-3": {
        "pick": "3-5-2 (away) or 4-2-3-1 (home)",
        "tweak": "In 4-2-3-1, press high to cut off their single DM; in 3-5-2, keep WBs disciplined (Su) so FB+Winger can't 2v1.",
    },
    "3-5-2": {
        "pick": "4-3-3",
        "tweak": "Use IF(At) + IW(Su) wide to pin their wingbacks back and attack the space behind them with overlaps.",
    },
    "4-4-2": {
        "pick": "4-2-3-1",
        "tweak": "Exploit their empty #10 pocket with AP(Su) and dominate central midfield numerically.",
    },
}


FORMATION_TIS: dict[str, dict[str, str]] = {
    "4-2-3-1": {
        "mentality": "Positive",
        "in_pos": "Width `Fairly Wide` · Passing `Standard` · Tempo `Slightly Higher` · `Work Ball Into Box` · `Play Out Of Defence` · `Overlap Left`",
        "in_trans": "`Counter-Press` · `Counter-Attack` · `Distribute to CBs` · `Distribute Quickly`",
        "out_pos": "`High Press` · `Higher` line · `More Often` pressing · `Prevent Short GK` · `Step Up More`",
    },
    "3-5-2": {
        "mentality": "Positive (Balanced away vs top-4)",
        "in_pos": "Width `Wide` · Passing `Standard` · Tempo `Standard` · `Work Ball Into Box` · `Focus Play Down Both Flanks` · `Low Crosses` (or Mixed)",
        "in_trans": "`Counter-Press` · `Counter-Attack` · `Distribute to CBs` · `Roll It Out` (or Quickly)",
        "out_pos": "`High Press` (Mid Block away) · `Higher` line · `More Often` pressing · `Trap Inside`",
    },
    "4-3-3": {
        "mentality": "Positive",
        "in_pos": "Width `Fairly Wide` · Passing `Slightly Shorter` · Tempo `Higher` · `Work Ball Into Box` · `Play Out Of Defence` · `Pass Into Space`",
        "in_trans": "`Counter-Press` · `Counter-Attack` · `Distribute to CBs` · `Distribute Quickly`",
        "out_pos": "`High Press` · `Higher` line · `Much More Often` pressing · `Prevent Short GK` · `Step Up More`",
    },
    "4-4-2": {
        "mentality": "Positive",
        "in_pos": "Width `Fairly Wide` · Passing `Slightly More Direct` · Tempo `Higher` · `Early Crosses` (or Work Ball Into Box vs low blocks) · `Pass Into Space` · `Play Out Of Defence`",
        "in_trans": "`Counter-Press` · `Counter-Attack` · `Distribute to Flanks / CBs` · `Distribute Quickly`",
        "out_pos": "`High Press` · `Higher` line · `More Often` pressing · `Prevent Short GK` · `Trap Outside`",
    },
}

FORMATION_MATCHUPS: dict[str, dict[str, str]] = {
    "4-2-3-1": {
        "best_against": "4-4-2, 4-2-3-1 mirrors, mid/low blocks, teams vulnerable between the lines",
        "weak_against": "Aggressive 4-3-3 high presses targeting the double pivot or isolated FBs",
        "when_to_use": "Default home / favorite match shape — controls the #10 pocket and creates wide-to-inside overloads.",
    },
    "3-5-2": {
        "best_against": "4-3-3 / 4-2-3-1 single-striker teams, narrow attacks, big physical away games",
        "weak_against": "Double-winger teams overloading your single wingback (4-2-4 / wide 4-3-3)",
        "when_to_use": "Tough away games, defending leads, or matching back-five opposition while dominating central midfield (3v2).",
    },
    "4-4-2": {
        "best_against": "Wide 4-3-3 / back-three teams vulnerable to direct counters and twin-striker pressing",
        "weak_against": "4-2-3-1 / 4-3-3 midfield triangles that overload the 2-man central pair",
        "when_to_use": "Direct vertical games, attacking weak back lines with two strikers, or protecting flanks with compact two banks of four.",
    },
    "4-3-3": {
        "best_against": "Back-five / 3-4-3 shapes, possession-heavy sides, high-line teams with slow CBs",
        "weak_against": "Compact 4-4-2 diamond / narrow counter-attackers exploiting space beside the single DM",
        "when_to_use": "High-tempo pressing games where you want width, 3-man midfield control, and direct runs in behind.",
    },
}


def render_report_1_formations(
    senior_players: list[dict[str, Any]],
    lineups: dict[str, dict[str, Any]],
    tactics_cfg: dict[str, Any],
    youth_analysis: dict[str, Any],
    unr_eval: list[dict[str, Any]],
    hg_loaded: bool,
    vs_opp: str | None = None,
    diff_line: str = "",
) -> str:
    ts = utc_now_str()
    spine = tactics_cfg["shared_spine"]

    reg_players = [p for p in senior_players if p.get("inf", "").strip() != "Unr"]
    reg_gks = [p for p in reg_players if p["is_gk"]]
    reg_outfield = [p for p in reg_players if not p["is_gk"]]
    unr_players = [p for p in senior_players if p.get("inf", "").strip() == "Unr"]
    unr_better = [u for u in unr_eval if u["verdict"] == "RE-REGISTER (BETTER THAN XI)"]
    promoted = youth_analysis.get("promoted_top3", [])

    hgc_n = sum(1 for p in reg_players if p.get("hg_status") == "HGC")
    hgn_n = sum(1 for p in reg_players if p.get("hg_status") == "HGN")
    hg_tot = hgc_n + hgn_n
    if hg_loaded:
        hgc_st = "OK" if hgc_n >= 4 else f"SHORT (-{4 - hgc_n}) ⚠️"
        tot_st = "OK" if hg_tot >= 8 else f"SHORT (-{8 - hg_tot}) ⚠️"
        hg_badge = f"**`{hgc_n} / 4 HGC`** ({hgc_st}) · **`{hg_tot} / 8 Total HG`** ({hgc_n} HGC + {hgn_n} HGN — {tot_st})"
    else:
        hg_badge = "`UNKNOWN` — add `data/exports/homegrown.html`"

    lines = [
        "# Report 1 — 4 Formations, Matchups, Best XI + 9 Subs & Carabao/FA Youth",
        "",
        f"- **Generated:** {ts}",
        f"- **25-Man Registration Cap:** **`{len(reg_players)} / 25` registered** (`{len(reg_gks)} GK` + `{len(reg_outfield)} Outfield` | Target: `3 GK + 22 Outfield`)",
        f"- **Homegrown (`8+ HG` Floor):** {hg_badge}",
        f"- **Lineup Solver:** Total-XI Optimizer (maximizes combined 11-player Bayesian Hybrid score, natural positions `DM != CB`).",
        f"- **Excluded (`Unr`):** `{len(unr_players)}` unregistered player(s) excluded from all XIs & benches.",
        "- **Scoring:** Bayesian Hybrid = Attributes + Per-90 output (`<270 mins` = `LOW` / **0% per-90** to block 5-min 3-goal spikes).",
        "",
        "## Shared Team Instructions (All 4 Formations)",
        "",
        f"- **Mentality:** `{spine['mentality']}` | **In Possession:** `{spine['in_possession']['passing_directness']}` passing, `{spine['in_possession']['tempo']}` tempo, `{spine['in_possession']['final_third']}`",
        f"- **In Transition:** Counter-Press `ON`, Counter-Attack `ON`, GK: `{', '.join(spine['in_transition']['gk_distribution'])}`",
        f"- **Out of Possession:** `{spine['out_of_possession']['line_of_engagement']}`, `{spine['out_of_possession']['defensive_line']}` line, `{spine['out_of_possession']['pressing_intensity']}` pressing, Prevent Short GK Distribution `ON`",
        "",
    ]
    if diff_line:
        lines.insert(5, f"- **Progress vs. Last Run:** {diff_line}")

    if vs_opp and vs_opp in OPPONENT_COUNTERS:
        oc = OPPONENT_COUNTERS[vs_opp]
        lines += [
            f"## Matchday Call vs. `{vs_opp}`",
            f"- **Recommended Shape:** **{oc['pick']}**",
            f"- **Key Tactical Tweak:** {oc['tweak']}",
            "",
        ]
    else:
        lines += [
            "## Quick Opponent Counter Cheat Sheet (`--vs <formation>`)",
            "",
            "| Facing | Best Shape | Instant Tweak |",
            "| :--- | :--- | :--- |",
        ]
        for opp, oc in OPPONENT_COUNTERS.items():
            lines.append(f"| **`{opp}`** | **{oc['pick']}** | {oc['tweak']} |")
        lines.append("")

    for form, f_data in lineups.items():
        mu = FORMATION_MATCHUPS.get(form, {})
        width = tactics_cfg["formations"][form].get("width", "Fairly Wide")
        ti = FORMATION_TIS.get(form, {})
        lines += [
            f"## {form} (Width: `{width}`)",
            "",
            f"- **Good Against:** {mu.get('best_against', '-')}",
            f"- **Watch Out For:** {mu.get('weak_against', '-')}",
            f"- **When To Use:** {mu.get('when_to_use', '-')}",
            f"- **Mentality:** `{ti.get('mentality', 'Positive')}`",
            f"- **In Possession:** {ti.get('in_pos', '-')}",
            f"- **In Transition:** {ti.get('in_trans', '-')}",
            f"- **Out of Possession:** {ti.get('out_pos', '-')}",
            "",
            "### Starting XI (11 Registered Players)",
            "",
            "| Slot | FM24 Role | Player | Natural Pos | Score | Attr | Perf (Sample) | Inf | Player Instructions |",
            "| :--- | :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- |",
        ]
        for x in f_data["xi"]:
            pi = ROLE_PI_LIBRARY.get(x["role"], {"pis": "Default", "why": ""})
            perf_s = (
                f"{x['perf_score']:.2f} ({x.get('sample_tier', 'LOW')})"
                if x.get("perf_score") is not None
                else "LOW (<270m)"
            )
            lines.append(
                f"| **{x['slot']}** | `{x['role']}` | **{x['name']}** | `{x['pos']}` | "
                f"**{x['score']:.2f}** | {x.get('attr_score', x['score']):.2f} | {perf_s} | "
                f"`{x['inf'] or '-'}` | {pi['pis']} |"
            )

        lines += [
            "",
            "### Bench (9 Subs)",
            "",
            "| # | Slot | Player | Natural Pos | Role | Score | Joker | Inf | When To Use |",
            "| :---: | :--- | :--- | :--- | :--- | :---: | :---: | :---: | :--- |",
        ]
        for i, b in enumerate(f_data["bench_9"], 1):
            lines.append(
                f"| {i} | `{b['slot']}` | **{b['name']}** | `{b['pos']}` | `{b['role']}` | "
                f"{b['score']:.2f} | {'YES' if b['joker'] else 'no'} | `{b['inf'] or '-'}` | {_sub_when_to_use(b)} |"
            )

        if f_data["senior_reserves"]:
            lines += [
                "",
                "**Remaining Registered Senior Reserves (Not in Matchday 20):** "
                + ", ".join(
                    f"{p['name']} (`{p['position']}`, Age {p['age']}, `{p['inf'] or '-'}`)"
                    for p in f_data["senior_reserves"]
                ),
            ]
        lines.append("")

    # Dedicated Carabao / FA Cup Youth Senior Reserves section
    lines += [
        "## Carabao Cup & FA Cup — 3 Youth Senior Reserves (Main Reserve Policy)",
        "",
        "*These 3 stay with the senior squad as your main reserves and **always start Carabao & FA Cup**. Everyone else under 19 stays in U19 (emergency call-up only).*",
        "",
    ]
    if promoted:
        lines += [
            "| # | Youth Player | Age | Natural Pos | Best Slot & Role | Score | Groomed Behind |",
            "| :---: | :--- | :---: | :--- | :--- | :---: | :--- |",
        ]
        for i, y in enumerate(promoted, 1):
            lines.append(
                f"| {i} | **{y['name']}** | {y['age'] or '-'} | `{y['pos']}` | "
                f"{y['best_form']} {y['best_slot']} `{y['best_role']}` | **{y['best_score']:.2f}** | {y['successor_to']} |"
            )
    else:
        lines.append("*Drop `data/exports/youth_squad.html` and re-run `python3 run_fm24.py` to auto-select your 3 Carabao/FA youth.*")

    # Compact note ONLY if an Unr player actually beats a registered XI starter
    if unr_better:
        lines += [
            "",
            "## Quick Registration Alert (`Unr` Players Better Than Current XI)",
            "",
            "| `Unr` Player | Age | Pos | Slot & Role | Score | Beats Starter | Delta |",
            "| :--- | :---: | :--- | :--- | :---: | :--- | :---: |",
        ]
        for u in unr_better:
            bc = u["best_cmp"]
            lines.append(
                f"| **{u['name']}** | {u['age']} | `{u['pos']}` | {bc['formation']} {bc['slot']} `{bc['role']}` | "
                f"**{bc['score']:.2f}** | {bc['incumbent']} ({bc['incumbent_score']:.2f}) | **`{bc['delta']:+.2f}`** |"
            )

    lines.append("")
    return "\n".join(lines)


def render_report_2_transfers(
    senior_players: list[dict[str, Any]],
    lineups: dict[str, dict[str, Any]],
    window_info: dict[str, Any],
    youth_analysis: dict[str, Any],
    scout_analysis: dict[str, Any],
    unr_eval: list[dict[str, Any]],
    weights_cfg: dict[str, Any],
    tactics_cfg: dict[str, Any],
    hg_loaded: bool,
) -> str:
    """
    Strictly outputs ONLY genuine SELL / REPLACE and LOAN OUT decisions.
    NEVER puts Best XI starters into SELL just for Wnt/Agn or slight age,
    and NEVER treats MONITOR players as sales.
    """
    ts = utc_now_str()
    mode = window_info["window"]
    save_year = window_info["inferred_year"]

    reg_players = [p for p in senior_players if p.get("inf", "").strip() != "Unr"]
    reg_count = len(reg_players)
    slots_open_now = max(0, 25 - reg_count)

    # Track every Best XI starter across all 3 formations
    xi_slots: dict[str, list[dict[str, Any]]] = {}
    for form, fdata in lineups.items():
        for x in fdata["xi"]:
            xi_slots.setdefault(x["name"], []).append({
                "form": form,
                "slot": x["slot"],
                "role": x["role"],
                "weight_key": x["weight_key"],
                "score": x["score"],
            })

    scout_recs = scout_analysis.get("recommendations", [])
    must_buy_by_incumbent = {
        r["best_fit"]["incumbent"]: r
        for r in scout_recs
        if r["verdict"] == "MUST BUY" and r.get("best_fit") and r["best_fit"]["delta"] >= 0.50
    }

    season_reset = bool(senior_players) and all(p["mins"] == 0 for p in senior_players)
    must_sell: list[dict[str, Any]] = []
    loan_out: list[dict[str, Any]] = []

    for p in senior_players:
        name = p["name"]
        inf = p.get("inf", "").strip()
        age = p["age"]
        mins = p["mins"]
        exp_yr = contract_year(p["expires"])
        is_xi = name in xi_slots
        best_sc = p["gk_score"] if p["is_gk"] else p["best_nat_score"]
        reasons: list[str] = []

        yrs_left = (exp_yr - save_year) if exp_yr is not None else None
        youth_dev_floor = 12.0 if p["is_gk"] else 12.2  # matches core.YOUTH_DEV_FLOOR_*
        surplus_keep_floor = 13.2 if p["is_gk"] else 13.8

        val_m = p.get("value_m")
        val_str = p.get("value") or ""
        is_low_value_expiring = (
            yrs_left is not None and yrs_left <= 1 and val_m is not None and val_m < 3.0
        )

        # Rule 1: Only loan out if they are USEFUL (youth dev OR good surplus not needed this year).
        # Weak players ("below floor") OR expiring low-value players (<$3M) go straight to SELL/RELEASE.
        if not is_xi and inf not in ("Lst", "Unh") and not is_low_value_expiring:
            loa_note = " · **Already ON LOAN (`Loa`)**" if inf == "Loa" else ""
            # 1a. Useful Youth Dev (<=21, 0 mins, above dev floor)
            if age <= 21 and (season_reset or mins < 500) and best_sc >= youth_dev_floor:
                contract_note = (
                    f"⚠️ RENEW BEFORE LOAN (only {yrs_left} yr left — expires `{p['expires']}`)"
                    if (yrs_left is not None and yrs_left <= 1)
                    else (f"Contract OK ({yrs_left} yrs left)" if yrs_left is not None else "Check contract length")
                )
                val_note = f", val `{val_str}`" if val_str else ""
                loan_out.append({
                    "player": p,
                    "loan_type": "YOUTH DEV",
                    "yrs_left": yrs_left,
                    "on_loan": (inf == "Loa"),
                    "action": "LOAN OUT (YOUTH DEV)",
                    "reasons": [f"Promising youth (age {age}, score `{best_sc:.2f}`{val_note}) — needs minutes. {contract_note}{loa_note}"],
                })
                continue
            # 1b. Good Surplus Not Needed This Year (22-28, 0 mins, worth keeping, >=2 yrs left on contract)
            if (
                not season_reset
                and mins == 0
                and 22 <= age <= 28
                and best_sc >= surplus_keep_floor
                and (yrs_left is None or yrs_left >= 2)
            ):
                yr_txt = f"{yrs_left} yrs left" if yrs_left is not None else "contract unknown"
                loan_out.append({
                    "player": p,
                    "loan_type": "1-YR SURPLUS",
                    "yrs_left": yrs_left,
                    "on_loan": (inf == "Loa"),
                    "action": "LOAN OUT (1-YR SURPLUS)",
                    "reasons": [f"Good enough to keep (score `{best_sc:.2f}`, {yr_txt}) — not needed now, loan 1 yr & return{loa_note}"],
                })
                continue

        # Rule 2: Best XI starters are PROTECTED unless truly forced out
        if is_xi:
            mb = must_buy_by_incumbent.get(name)
            if inf == "Lst":
                reasons.append("Transfer-listed (`Lst`)")
            elif inf == "Unh":
                reasons.append("Unhappy (`Unh`) — wants out")
            elif mb:
                reasons.append(f"Clear `MUST BUY` upgrade available: {mb['name']} (`{mb['best_fit']['delta']:+.2f}`)")
            elif age >= 33 and mode == "SUMMER" and not (age == 33 and yrs_left is not None and yrs_left <= 1 and best_sc >= 14.0):
                reasons.append(f"Age {age} starter — plan Summer succession")
            else:
                continue  # PROTECTED Best XI starter — NEVER tell Chairman to sell!
        else:
            # Non-XI squad/bench/Unr players
            if inf == "Unr":
                uv = next((u for u in unr_eval if u["name"] == name), None)
                if uv and uv["verdict"] != "LEAVE UNREGISTERED (LOAN/SELL)":
                    continue  # Keep/bring back — not a sell!
                if yrs_left is not None and yrs_left <= 1 and best_sc >= surplus_keep_floor:
                    reasons.append(f"Unregistered & expiring (`{p['expires']}`, {yrs_left} yr left) — sell instead of losing on free after loan")
                elif best_sc < youth_dev_floor and age <= 21:
                    reasons.append(f"Below dev floor (age {age}, score `{best_sc:.2f}`) — sell instead of loaning")
                else:
                    reasons.append("Unregistered (`Unr`) & behind current XI")
            elif inf == "Lst":
                reasons.append("Transfer-listed (`Lst`)")
            elif inf == "Unh":
                reasons.append("Unhappy (`Unh`) bench/reserve player")
            elif is_low_value_expiring:
                reasons.append(f"Expiring (`{p['expires']}`, {yrs_left} yr left) & low value (`{val_str}`) — sell/let expire, do NOT renew to loan")
            elif age <= 21 and best_sc < youth_dev_floor:
                reasons.append(f"Age {age} with 0 mins & below dev floor (score `{best_sc:.2f}`) — sell instead of loaning")
            elif (not season_reset and mins == 0) and age >= 22:
                if yrs_left is not None and yrs_left <= 1 and best_sc >= surplus_keep_floor:
                    reasons.append(f"0 mins & only {yrs_left} yr left (`{p['expires']}`) — sell now instead of losing on free after 1-yr loan")
                else:
                    reasons.append(f"Age {age} with 0 mins logged — dead squad slot")
            elif best_sc < 13.8 and not p["is_gk"]:
                reasons.append(f"Below squad standard (best natural score `{best_sc:.2f}`)")
            elif age >= 33 and mode == "SUMMER" and not (age == 33 and yrs_left is not None and yrs_left <= 1 and best_sc >= 14.0):
                reasons.append(f"Aging bench/reserve player (Age {age}) in Summer rebuild")
            elif exp_yr is not None and exp_yr <= save_year + 1 and best_sc < 14.3 and mode == "SUMMER":
                reasons.append(f"Expiring contract (`{p['expires']}`) & replaceable")
            else:
                continue  # Normal depth / monitor — NOT a sell!

        must_sell.append({
            "player": p,
            "is_xi": is_xi,
            "action": "SELL & REPLACE" if is_xi else "SELL (FREE CAP SLOT)",
            "reasons": reasons,
            "xi_info": xi_slots.get(name, []),
        })

    must_sell.sort(key=lambda x: (0 if x["is_xi"] else 1, x["player"]["best_nat_score"]))

    # Map replacement specs for every ABSOLUTELY SELL player
    youth_all = youth_analysis.get("all_evaluated", [])
    repl_rows: list[dict[str, Any]] = []
    for entry in must_sell:
        p = entry["player"]
        if entry["xi_info"]:
            sl = entry["xi_info"][0]
            p_form, p_slot, p_role, p_wk, p_score = sl["form"], sl["slot"], sl["role"], sl["weight_key"], sl["score"]
        elif p.get("best_nat_slot"):
            bn = p["best_nat_slot"]
            p_form, p_slot, p_role, p_wk, p_score = bn["formation"], bn["slot"], bn["role"], bn["weight_key"], bn["score"]
        else:
            p_form, p_slot, p_role, p_wk, p_score = "4-2-3-1", "SUB", "DM(De)", "PIVOT", 14.0

        slot_elig = set()
        for sl in tactics_cfg["formations"].get(p_form, {}).get("slots", []):
            if sl["slot"] == p_slot:
                slot_elig = set(sl["eligible"])
                break

        def _fits(pos_str: str) -> bool:
            toks = parse_nat_tokens(pos_str)
            return bool(toks & slot_elig) if slot_elig else bool(fixed_pos_groups(pos_str) & set(p["groups"]))

        unr_match = next(
            (u for u in unr_eval if _fits(u["pos"]) and u["verdict"] != "LEAVE UNREGISTERED (LOAN/SELL)"),
            None,
        )
        scout_match = next(
            (s for s in scout_recs if s["verdict"] != "SKIP" and s.get("best_fit") and _fits(s["pos"])),
            None,
        )
        youth_match = next(
            (y for y in youth_all if _fits(y["pos"]) and y["decision"] == "PROMOTE (SENIOR RESERVE - CARABAO/FA)"),
            None,
        )

        # Only buy/loan if selling a starter OR squad drops below 25/group target
        if entry["is_xi"]:
            if scout_match:
                move = f"{'BUY' if mode == 'SUMMER' else scout_match['acquisition']} **{scout_match['name']}**"
            elif unr_match:
                move = f"RE-REGISTER **{unr_match['name']}** (Free)"
            else:
                move = f"{'BUY' if mode == 'SUMMER' else 'LOAN-IN'} Starter ({p_role})"
        else:
            if youth_match:
                move = f"PROMOTE YOUTH **{youth_match['name']}** (Carabao/FA)"
            elif unr_match:
                move = f"RE-REGISTER **{unr_match['name']}** (Free)"
            elif scout_match:
                move = f"{'BUY' if mode == 'SUMMER' else 'LOAN-IN'} **{scout_match['name']}**"
            else:
                move = "No replacement needed (frees 25-man cap)"

        repl_rows.append({
            "entry": entry,
            "p_form": p_form,
            "p_slot": p_slot,
            "p_role": p_role,
            "attr_filters": _format_attr_filter(weights_cfg, p_form, p_wk, p_score),
            "perf_filters": _format_perf_filter(p_role),
            "move": move,
            "unr_match": unr_match,
            "youth_match": youth_match,
            "scout_match": scout_match,
        })

    hgc_r2 = sum(1 for p in reg_players if p.get("hg_status") == "HGC")
    hgn_r2 = sum(1 for p in reg_players if p.get("hg_status") == "HGN")
    hg_tot_r2 = hgc_r2 + hgn_r2
    if hg_loaded:
        hgc_flag = "OK" if hgc_r2 >= 4 else f"**SHORT (-{4 - hgc_r2}) ⚠️**"
        tot_flag = "OK" if hg_tot_r2 >= 8 else f"**SHORT (-{8 - hg_tot_r2}) ⚠️**"
        hg_r2_line = (
            f"- **UEFA/PL Homegrown Floor (`4 HGC + 4 HGN = 8 HG`):** "
            f"**`{hgc_r2} / 4 HGC`** ({hgc_flag}) · **`{hg_tot_r2} / 8 Total HG`** ({hgc_r2} HGC + {hgn_r2} HGN — {tot_flag})"
        )
    else:
        hg_r2_line = "- **UEFA/PL Homegrown Floor (`4 HGC + 4 HGN = 8 HG`):** `UNKNOWN` — add `data/exports/homegrown.html`"

    # Exact PL 22+ vs U21 free-slot math (before & after flagged SELL/LOAN moves)
    sell_names = {e["player"]["name"] for e in must_sell}
    loan_names = {e["player"]["name"] for e in loan_out}
    all_22 = [p for p in senior_players if p["age"] >= 22]
    all_u21 = [p for p in senior_players if p["age"] <= 21]
    keep_22 = [p for p in all_22 if p["name"] not in sell_names and p["name"] not in loan_names]
    cap_now_n = len(all_22)
    cap_after_n = len(keep_22)
    cap_diff_now = cap_now_n - 25
    cap_after_note = f"`{25 - cap_after_n}` open slot(s)" if cap_after_n <= 25 else f"**`+{cap_after_n - 25}` STILL OVER!**"
    hgc_after = sum(1 for p in keep_22 if p.get("hg_status") == "HGC")
    hgn_after = sum(1 for p in keep_22 if p.get("hg_status") == "HGN")
    hg_tot_after = hgc_after + hgn_after
    if hg_loaded:
        hgc_a_st = "OK" if hgc_after >= 4 else f"**SHORT (-{4 - hgc_after}) ⚠️**"
        tot_a_st = "OK" if hg_tot_after >= 8 else f"**SHORT (-{8 - hg_tot_after}) ⚠️**"
        hg_after_line = (
            f"- **HG Floor After Sells (`22+` Keepers):** "
            f"**`{hgc_after} / 4 HGC`** ({hgc_a_st}) · **`{hg_tot_after} / 8 Total HG`** ({hgc_after} HGC + {hgn_after} HGN — {tot_a_st})"
        )
    else:
        hg_after_line = "- **HG Floor After Sells (`22+` Keepers):** `UNKNOWN`"

    lines = [
        f"# Report 2 — `{mode}` Window: Absolutely Sell & Replace (`Loan` / `Buy`)",
        "",
        f"- **Generated:** {ts} | **Window Mode:** **`{mode}`** (Top-11 median mins: `{window_info['top11_median_mins']}`)" + (" · **`SEASON RESET (0 mins ignored)`**" if season_reset else ""),
        f"- **25-Man Cap (`22+` Only, U21s Free):** Now **`{cap_now_n} / 25`** (`{cap_diff_now:+d}` vs cap, plus `{len(all_u21)}` U21 free) → **After Sells/Loans: `{cap_after_n} / 25`** ({cap_after_note})",
        hg_r2_line,
        hg_after_line,
        "- **Strict Protection Rule:** **Best XI starters are protected** (never told to sell unless `Lst`, `Unh`, age `33+` in Summer (33 w/ ≤1 yr left & score ≥14.0 kept as bench/fringe), or beaten by a `MUST BUY` by `+0.50+`). **`MONITOR` players are excluded completely.**",
        "",
        "## 1. Absolutely Sell List",
        "",
    ]
    if must_sell:
        lines += [
            "| Player | Reg | HG | Pos | Age | Mins | Inf | Expires | Score | Action | Why Sell |",
            "| :--- | :---: | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :--- | :--- |",
        ]
        for entry in must_sell:
            p = entry["player"]
            reg_t = "`Unr`" if p.get("inf") == "Unr" else "`REG`"
            sc = p["gk_score"] if p["is_gk"] else p["best_nat_score"]
            hg_tag = p.get("hg_status", "UNKNOWN")
            hg_break = ""
            if hg_tag == "HGC":
                hg_cell = "**HGC** ⚠️"
                if hg_loaded and p.get("inf") != "Unr" and (hgc_r2 - 1) < 4:
                    hg_break = " · **BREAKS 4 HGC FLOOR!**"
                elif hg_loaded and p.get("inf") != "Unr" and (hg_tot_r2 - 1) < 8:
                    hg_break = " · **BREAKS 8 HG FLOOR!**"
            elif hg_tag == "HGN":
                hg_cell = "**HGN** ⚠️"
                if hg_loaded and p.get("inf") != "Unr" and (hg_tot_r2 - 1) < 8:
                    hg_break = " · **BREAKS 8 HG FLOOR!**"
            else:
                hg_cell = f"`{hg_tag}`"
            due_warn = f" (HG Due `{p['hg_due_date']}`)" if p.get("hg_due_date") else ""
            lines.append(
                f"| **{p['name']}** | {reg_t} | {hg_cell} | `{p['position']}` | {p['age'] or '-'} | {p['mins']} | "
                f"`{p['inf'] or '-'}` | `{p['expires']}` | {sc:.2f} | **{entry['action']}** | {'; '.join(entry['reasons'])}{due_warn}{hg_break} |"
            )
    else:
        lines.append("*No players meet the strict ABSOLUTELY SELL threshold right now — your current squad is solid.*")

    if loan_out:
        loan_out.sort(key=lambda x: (0 if x.get("loan_type") == "YOUTH DEV" else 1, -x["player"]["best_nat_score"]))
        lines += [
            "",
            "## 2. Loan Out (Useful Youth Dev OR 1-Yr Surplus Only)",
            "",
            "> Weak players go straight to **Sell** above — only loan out **`YOUTH DEV`** (good prospect needing minutes) or **`1-YR SURPLUS`** (good enough to keep, `>=2 yrs` left on contract, not needed this season).",
            "",
            "| Player | Type | HG | Pos | Age | Mins | Expires | Yrs Left | Score | Why Loan Out |",
            "| :--- | :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :--- |",
        ]
        for item in loan_out:
            p = item["player"]
            sc = p["gk_score"] if p["is_gk"] else p["best_nat_score"]
            yl = item.get("yrs_left")
            yl_s = f"`{yl}`" if yl is not None else "-"
            if yl is not None and yl <= 1:
                yl_s = f"**`{yl}` ⚠️**"
            hg_s = p.get("hg_status") or "-"
            lt = f"`{item.get('loan_type', 'LOAN')}`"
            if item.get("on_loan"):
                lt += " · `ON LOAN`"
            lines.append(
                f"| **{p['name']}** | {lt} | `{hg_s}` | `{p['position']}` | {p['age']} | {p['mins']} | `{p['expires']}` | {yl_s} | {sc:.2f} | {'; '.join(item['reasons'])} |"
            )

    # KEEP & RENEW: Best XI starters expiring within 24 months (NOT a sell!)
    renew_list: list[dict[str, Any]] = []
    for p in reg_players:
        if p["name"] not in xi_slots:
            continue
        exp_yr = contract_year(p["expires"])
        if exp_yr is not None and exp_yr <= save_year + 2:
            # Skip anyone already in must_sell
            if any(ms["player"]["name"] == p["name"] for ms in must_sell):
                continue
            renew_list.append(p)
    renew_list.sort(key=lambda p: (contract_year(p["expires"]) or 9999, -p["best_nat_score"]))

    if renew_list:
        lines += [
            "",
            "## 2b. KEEP & RENEW (Expiring Best XI Starters — Do NOT Lose on a Free)",
            "",
            "| Player | HG | Pos | Age | Expires | Best Score | Priority |",
            "| :--- | :---: | :--- | :---: | :---: | :---: | :--- |",
        ]
        for p in renew_list:
            ey = contract_year(p["expires"])
            urg = "**URGENT (<12m)**" if (ey is not None and ey <= save_year + 1) else "Renew Early"
            lines.append(
                f"| **{p['name']}** | `{p.get('hg_status', 'UNKNOWN')}` | `{p['position']}` | "
                f"{p['age']} | `{p['expires']}` | {p['best_nat_score']:.2f} | {urg} |"
            )

    lines += [
        "",
        "## 3. Exact Replacements (`Loan` / `Buy` / Free `Unr` / Youth)",
        "",
    ]
    if repl_rows:
        lines += [
            "| Outgoing Player | Slot & Role | Recommended Move | Exact Attributes to Search | Target Per-90 Stats (`>=270m`) |",
            "| :--- | :--- | :--- | :--- | :--- |",
        ]
        for rr in repl_rows:
            p = rr["entry"]["player"]
            attrs = ", ".join(rr["attr_filters"][:5])
            perfs = ", ".join(rr["perf_filters"][:3])
            lines.append(
                f"| **{p['name']}** | {rr['p_form']} {rr['p_slot']} `{rr['p_role']}` | "
                f"{rr['move']} | {attrs} | {perfs} |"
            )
    else:
        lines.append("*No mandatory replacements triggered.*")

    if scout_recs:
        lines += [
            "",
            "## 4. Scouted Targets Evaluated (`scouted_players.html`)",
            "",
            "| Player | Age | Pos | Value | Verdict | Best Fit Slot | Score vs Incumbent | Delta | Why |",
            "| :--- | :---: | :--- | :---: | :--- | :--- | :---: | :---: | :--- |",
        ]
        for r in scout_recs:
            bf = r.get("best_fit") or {}
            fit_s = f"{bf.get('formation', '')} {bf.get('slot', '')} `{bf.get('role', '')}`".strip() if bf else "-"
            svi = f"{bf['scout_score']:.2f} vs {bf['incumbent']} ({bf['incumbent_score']:.2f})" if bf else "-"
            d_s = f"`{bf['delta']:+.2f}`" if bf and bf.get("delta") is not None else "-"
            lines.append(
                f"| **{r['name']}** | {r.get('age') or '-'} | `{r.get('pos', '')}` | `{r.get('value') or '-'}` | "
                f"**{r['verdict']}** | {fit_s} | {svi} | {d_s} | {r.get('rationale', '')} |"
            )

    lines.append("")
    return "\n".join(lines)
