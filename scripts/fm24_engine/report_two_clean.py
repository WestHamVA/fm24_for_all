from __future__ import annotations

from typing import Any

from .core import ROLE_PI_LIBRARY, TARGET_DEPTH_MINS, contract_year, fixed_pos_groups, parse_nat_tokens, utc_now_str
from .report_master_playbook import _format_attr_filter, _format_perf_filter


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
) -> str:
    ts = utc_now_str()
    spine = tactics_cfg["shared_spine"]

    reg_players = [p for p in senior_players if p.get("inf", "").strip() != "Unr"]
    reg_gks = [p for p in reg_players if p["is_gk"]]
    reg_outfield = [p for p in reg_players if not p["is_gk"]]
    unr_players = [p for p in senior_players if p.get("inf", "").strip() == "Unr"]
    unr_better = [u for u in unr_eval if u["verdict"] == "RE-REGISTER (BETTER THAN XI)"]
    promoted = youth_analysis.get("promoted_top3", [])

    lines = [
        "# Report 1 — 3 Formations, Matchups, Best XI + 9 Subs & Carabao/FA Youth",
        "",
        f"- **Generated:** {ts}",
        f"- **25-Man Registration Cap:** **`{len(reg_players)} / 25` registered** (`{len(reg_gks)} GK` + `{len(reg_outfield)} Outfield` | Target: `3 GK + 22 Outfield`, `8+ HG`)",
        f"- **Homegrown Status:** {'Loaded (`data/exports/homegrown.csv`)' if hg_loaded else '`UNKNOWN` — add `data/exports/homegrown.csv` (`Name,HomeGrown`) to verify `8+ HG`'}",
        f"- **Excluded (`Unr`):** `{len(unr_players)}` unregistered player(s) excluded from all XIs & benches.",
        "- **Scoring:** Bayesian Hybrid = Attributes + Per-90 output (`<270 mins` = `LOW` / **0% per-90** to block 5-min 3-goal spikes).",
        "",
        "## Shared Team Instructions (All 3 Formations)",
        "",
        f"- **Mentality:** `{spine['mentality']}` | **In Possession:** `{spine['in_possession']['passing_directness']}` passing, `{spine['in_possession']['tempo']}` tempo, `{spine['in_possession']['final_third']}`",
        f"- **In Transition:** Counter-Press `ON`, Counter-Attack `ON`, GK: `{', '.join(spine['in_transition']['gk_distribution'])}`",
        f"- **Out of Possession:** `{spine['out_of_possession']['line_of_engagement']}`, `{spine['out_of_possession']['defensive_line']}` line, `{spine['out_of_possession']['pressing_intensity']}` pressing, Prevent Short GK Distribution `ON`",
        "",
    ]

    for form, f_data in lineups.items():
        mu = FORMATION_MATCHUPS.get(form, {})
        width = tactics_cfg["formations"][form].get("width", "Fairly Wide")
        lines += [
            f"## {form} (Width: `{width}`)",
            "",
            f"- **Good Against:** {mu.get('best_against', '-')}",
            f"- **Watch Out For:** {mu.get('weak_against', '-')}",
            f"- **When To Use:** {mu.get('when_to_use', '-')}",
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
            "| # | Slot | Player | Natural Pos | Role | Score | Joker | Inf |",
            "| :---: | :--- | :--- | :--- | :--- | :---: | :---: | :---: |",
        ]
        for i, b in enumerate(f_data["bench_9"], 1):
            lines.append(
                f"| {i} | `{b['slot']}` | **{b['name']}** | `{b['pos']}` | `{b['role']}` | "
                f"{b['score']:.2f} | {'YES' if b['joker'] else 'no'} | `{b['inf'] or '-'}` |"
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

        # Rule 1: 0-min young player (<=21) -> LOAN OUT (never sell unless aging)
        if mins == 0 and age <= 21 and inf != "Lst":
            loan_out.append({
                "player": p,
                "action": "LOAN OUT",
                "reasons": [f"Age {age} with 0 mins — needs competitive loan minutes"],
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
            elif age >= 32 and mode == "SUMMER":
                reasons.append(f"Age {age} starter — plan Summer succession")
            else:
                continue  # PROTECTED Best XI starter — NEVER tell Chairman to sell!
        else:
            # Non-XI squad/bench/Unr players
            if inf == "Unr":
                uv = next((u for u in unr_eval if u["name"] == name), None)
                if uv and uv["verdict"] != "LEAVE UNREGISTERED (LOAN/SELL)":
                    continue  # Keep/bring back — not a sell!
                reasons.append("Unregistered (`Unr`) & behind current XI")
            elif inf == "Lst":
                reasons.append("Transfer-listed (`Lst`)")
            elif inf == "Unh":
                reasons.append("Unhappy (`Unh`) bench/reserve player")
            elif mins == 0 and age >= 22:
                reasons.append(f"Age {age} with 0 mins logged — dead squad slot")
            elif best_sc < 13.8 and not p["is_gk"]:
                reasons.append(f"Below squad standard (best natural score `{best_sc:.2f}`)")
            elif age >= 30 and mode == "SUMMER":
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

    lines = [
        f"# Report 2 — `{mode}` Window: Absolutely Sell & Replace (`Loan` / `Buy`)",
        "",
        f"- **Generated:** {ts} | **Window Mode:** **`{mode}`** (Top-11 median mins: `{window_info['top11_median_mins']}`)",
        f"- **25-Man Registration Cap:** **`{reg_count} / 25` registered** (`{slots_open_now}` open slot(s) now — selling opens **1-for-1** registration room).",
        "- **Strict Protection Rule:** **Best XI starters are protected** (never told to sell unless `Lst`, `Unh`, age `32+` in Summer, or beaten by a `MUST BUY` by `+0.50+`). **`MONITOR` players are excluded completely.**",
        "",
        "## 1. Absolutely Sell List",
        "",
    ]
    if must_sell:
        lines += [
            "| Player | Reg | Pos | Age | Mins | Inf | Expires | Score | Action | Why Sell |",
            "| :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :--- | :--- |",
        ]
        for entry in must_sell:
            p = entry["player"]
            reg_t = "`Unr`" if p.get("inf") == "Unr" else "`REG`"
            sc = p["gk_score"] if p["is_gk"] else p["best_nat_score"]
            lines.append(
                f"| **{p['name']}** | {reg_t} | `{p['position']}` | {p['age'] or '-'} | {p['mins']} | "
                f"`{p['inf'] or '-'}` | `{p['expires']}` | {sc:.2f} | **{entry['action']}** | {'; '.join(entry['reasons'])} |"
            )
    else:
        lines.append("*No players meet the strict ABSOLUTELY SELL threshold right now — your current squad is solid.*")

    if loan_out:
        lines += [
            "",
            "## 2. Loan Out (Keep Contract, Get Minutes)",
            "",
            "| Player | Pos | Age | Mins | Inf | Why Loan Out |",
            "| :--- | :--- | :---: | :---: | :---: | :--- |",
        ]
        for item in loan_out:
            p = item["player"]
            lines.append(
                f"| **{p['name']}** | `{p['position']}` | {p['age']} | {p['mins']} | `{p['inf'] or '-'}` | {'; '.join(item['reasons'])} |"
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

    lines.append("")
    return "\n".join(lines)
