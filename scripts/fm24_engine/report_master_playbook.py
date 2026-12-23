from __future__ import annotations

from typing import Any

from .core import (
    ATTR_LABELS,
    DEFAULT_PERF_CFG,
    TARGET_DEPTH_MINS,
    fixed_pos_groups,
    parse_nat_tokens,
    utc_now_str,
)


def _format_attr_filter(
    weights_cfg: dict[str, Any],
    form: str,
    weight_key: str,
    incumbent_score: float,
) -> list[str]:
    """Build concrete FM24 Player Search minimum attribute thresholds (key weights >= 1.2)."""
    target_floor = max(13, min(17, round(incumbent_score + 0.5)))
    if weight_key == "GK":
        keys = ["Ref", "Han", "Aer", "Cmd", "1v1", "Com", "Kic"]
        return [f"{ATTR_LABELS.get(k, k)} ≥ {target_floor}" for k in keys[:5]]

    wmap = weights_cfg["formations"].get(form, {}).get(weight_key, {})
    ranked = sorted(wmap.items(), key=lambda x: (-x[1], x[0]))
    filters: list[str] = []
    for attr, w in ranked[:6]:
        lvl = target_floor if w >= 1.4 else max(12, target_floor - 1)
        filters.append(f"{ATTR_LABELS.get(attr, attr)} ≥ {lvl}")
    return filters


def _format_perf_filter(
    role_click: str,
    perf_cfg: dict[str, Any] = DEFAULT_PERF_CFG,
) -> list[str]:
    """Build target per-90 scouting benchmarks for the FM24 role click (65th-percentile anchor)."""
    rweights = perf_cfg.get("role_perf_weights", {}).get(role_click, {})
    anchors = perf_cfg.get("metric_anchors", {})
    labels = perf_cfg.get("metric_labels", {})
    ranked = sorted(rweights.items(), key=lambda x: -abs(x[1]))
    out: list[str] = []
    for col, w in ranked[:4]:
        if col not in anchors:
            continue
        fl, cl = anchors[col]
        lbl = labels.get(col, col)
        if w < 0:
            # Lower is better (e.g. Poss Lost/90) -> cap at 45th percentile
            cap = fl + (cl - fl) * 0.45
            out.append(f"{lbl} ≤ {cap:.1f}")
        else:
            bench = fl + (cl - fl) * 0.60
            if "%" in col or "Cr" in col:
                out.append(f"{lbl} ≥ {bench:.0f}%")
            else:
                out.append(f"{lbl} ≥ {bench:.2f}")
    return out


def build_master_playbook(
    senior_players: list[dict[str, Any]],
    lineups: dict[str, dict[str, Any]],
    transfer_plan: dict[str, Any],
    youth_analysis: dict[str, Any],
    scout_analysis: dict[str, Any],
    unr_eval: list[dict[str, Any]],
    weights_cfg: dict[str, Any],
    tactics_cfg: dict[str, Any],
) -> dict[str, Any]:
    mode = transfer_plan["window_info"]["window"]

    # Map every player -> all formation slots where they currently start
    xi_slots_by_player: dict[str, list[dict[str, Any]]] = {}
    for form, fdata in lineups.items():
        for item in fdata["xi"]:
            xi_slots_by_player.setdefault(item["name"], []).append({
                "form": form,
                "slot": item["slot"],
                "role": item["role"],
                "weight_key": item["weight_key"],
                "score": item["score"],
            })

    player_by_name = {p["name"]: p for p in senior_players}
    # Determine outgoing queue (anyone flagged REPLACE, UPGRADE, MONITOR, LOAN OUT, or DEPTH REVIEW)
    outgoings = [r for r in transfer_plan["replacements"] if r["action"] != "KEEP"]

    # Compute post-sale depth impact per group
    depth_before = {
        g: sum(1 for p in senior_players if p.get("inf") != "Unr" and g in p["groups"])
        for g in TARGET_DEPTH_MINS
    }
    outgoing_hard_names = {
        r["name"] for r in outgoings if "SELL" in r["action"] or "REPLACE" in r["action"] or "LOAN OUT" in r["action"]
    }
    depth_after = {
        g: sum(
            1 for p in senior_players
            if p.get("inf") != "Unr" and p["name"] not in outgoing_hard_names and g in p["groups"]
        )
        for g in TARGET_DEPTH_MINS
    }

    scout_recs = scout_analysis.get("recommendations", [])
    youth_all = youth_analysis.get("all_evaluated", [])

    # Build one-stop replacement blueprint for every outgoing player
    blueprints: list[dict[str, Any]] = []
    for r in outgoings:
        pname = r["name"]
        pobj = player_by_name.get(pname)
        pgroups = set(pobj["groups"]) if pobj else fixed_pos_groups(r["pos"])
        xi_list = xi_slots_by_player.get(pname, [])

        # Choose primary target role/formation to replace
        if xi_list:
            primary_slot = xi_list[0]
            p_form = primary_slot["form"]
            p_slot = primary_slot["slot"]
            p_role = primary_slot["role"]
            p_wk = primary_slot["weight_key"]
            p_score = primary_slot["score"]
            impact_label = f"Starter in {len(xi_list)} shape(s): " + ", ".join(
                f"{s['form']} {s['slot']} `{s['role']}`" for s in xi_list
            )
        elif pobj and pobj.get("best_nat_slot"):
            bn = pobj["best_nat_slot"]
            p_form, p_slot, p_role, p_wk, p_score = bn["formation"], bn["slot"], bn["role"], bn["weight_key"], bn["score"]
            impact_label = f"Depth / bench cover (`{p_form} {p_slot} {p_role}`)"
        else:
            p_form, p_slot, p_role, p_wk, p_score = "4-2-3-1", "SUB", "BENCH", "PIVOT", r["min_score"]
            impact_label = "Squad depth slot"

        attr_filters = _format_attr_filter(weights_cfg, p_form, p_wk, p_score)
        perf_filters = _format_perf_filter(p_role)

        # Exact natural-position tokens required for the freed formation slot
        slot_elig = set()
        for sl in tactics_cfg["formations"].get(p_form, {}).get("slots", []):
            if sl["slot"] == p_slot:
                slot_elig = set(sl["eligible"])
                break

        def _matches_slot(pos_str: str) -> bool:
            toks = parse_nat_tokens(pos_str)
            return bool(toks & slot_elig) if slot_elig else bool(fixed_pos_groups(pos_str) & pgroups)

        # Match Option A: Unregistered (Unr) player who naturally plays THIS exact slot
        unr_matches = [
            u for u in unr_eval
            if _matches_slot(u["pos"]) and u["verdict"] != "LEAVE UNREGISTERED (LOAN/SELL)"
        ]
        unr_opt = unr_matches[0] if unr_matches else None

        # Match Option B: Youth prospect who naturally plays THIS exact slot
        youth_matches = [
            y for y in youth_all
            if _matches_slot(y["pos"]) and y["decision"] in (
                "PROMOTE (SENIOR RESERVE - CARABAO/FA)",
                "KEEP IN U19 (EMERGENCY ONLY)",
                "LOAN OUT (NEED MINUTES)",
            )
        ]
        youth_matches.sort(key=lambda y: -y["best_score"])
        youth_opt = youth_matches[0] if youth_matches else None

        # Match Option C: Best Scouted Player who naturally plays THIS exact slot
        scout_matches = [
            s for s in scout_recs
            if s["verdict"] != "SKIP"
            and s.get("best_fit")
            and _matches_slot(s["pos"])
        ]
        scout_matches.sort(key=lambda s: -s["best_fit"]["delta"])
        scout_opt = scout_matches[0] if scout_matches else None

        # Decide final recommended move
        if unr_opt and unr_opt["verdict"] == "RE-REGISTER (BETTER THAN XI)":
            move = f"RE-REGISTER `{unr_opt['name']}` (Free Upgrade)"
        elif scout_opt and scout_opt["verdict"] in ("MUST BUY", "UPGRADE"):
            move = f"{'BUY' if mode == 'SUMMER' else scout_opt['acquisition']} `{scout_opt['name']}`"
        elif youth_opt and youth_opt["decision"] == "PROMOTE (SENIOR RESERVE - CARABAO/FA)" and not xi_list:
            move = f"PROMOTE YOUTH `{youth_opt['name']}` (Free)"
        elif unr_opt:
            move = f"RE-REGISTER `{unr_opt['name']}` (Cover) or {'BUY' if mode == 'SUMMER' else 'LOAN'} External"
        elif scout_opt:
            move = f"{scout_opt['acquisition']} `{scout_opt['name']}`"
        else:
            move = (
                "LOAN-IN COVER (Winter) / Search Filter Below"
                if mode == "WINTER"
                else "BUY EXTERNAL (Summer) Using Search Filter Below"
            )

        # Flag if any group drops short after selling
        short_groups = [
            f"{g} ({depth_after[g]}/{TARGET_DEPTH_MINS[g]})"
            for g in pgroups
            if depth_after.get(g, 0) < TARGET_DEPTH_MINS.get(g, 0)
        ]

        blueprints.append({
            "outgoing": r,
            "primary_form": p_form,
            "primary_slot": p_slot,
            "primary_role": p_role,
            "impact_label": impact_label,
            "short_groups": short_groups,
            "attr_filters": attr_filters,
            "perf_filters": perf_filters,
            "unr_opt": unr_opt,
            "youth_opt": youth_opt,
            "scout_opt": scout_opt,
            "recommended_move": move,
        })

    return {
        "mode": mode,
        "depth_before": depth_before,
        "depth_after": depth_after,
        "outgoing_hard_count": len(outgoing_hard_names),
        "unr_bring_back": [u for u in unr_eval if u["verdict"] != "LEAVE UNREGISTERED (LOAN/SELL)"],
        "promoted_youth": youth_analysis.get("promoted_top3", []),
        "blueprints": blueprints,
    }


def render_master_playbook(pb: dict[str, Any], hg_loaded: bool) -> str:
    ts = utc_now_str()
    mode = pb["mode"]

    lines = [
        f"# Report 6 — Executive Master Transfer & Squad Playbook (`{mode}` Window)",
        "",
        f"- **Generated:** {ts} | **Window Mode:** **`{mode}`**",
        f"- **Homegrown Status:** {'Loaded (`data/exports/homegrown.csv`)' if hg_loaded else '`UNKNOWN` — verify 8+ HG before selling HG players or registering outsiders'}",
        "- **What This Playbook Shows:** After you sell/loan out flagged players, this maps **every single open slot**, the **exact FM24 search attributes & per-90 stats** to filter for, and the **best Free Internal (`Unr` / Youth) vs. External (`Buy` / `Loan`) replacement**.",
        "",
        "## 1. Squad Depth Balance Sheet (Before vs. After Sales)",
        "",
        "| Position Group | Registered Now | After Outgoings | Target Min | Post-Sale Status |",
        "| :--- | :---: | :---: | :---: | :--- |",
    ]
    for g, target in TARGET_DEPTH_MINS.items():
        b = pb["depth_before"].get(g, 0)
        a = pb["depth_after"].get(g, 0)
        status = f"NEED +{target - a} PLAYER(S)" if a < target else "COVERED"
        lines.append(f"| **{g}** | {b} | {a} | {target} | **`{status}`** |")

    lines += [
        "",
        "## 2. One-Stop Action Matrix (Who Leaves -> Exact Replacement Move)",
        "",
        "| Outgoing Player | Action | Role / Slot Freed | Recommended Move | Free `Unr` Option | Youth Option | Best Scouted Option |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for bp in pb["blueprints"]:
        r = bp["outgoing"]
        u_str = f"`{bp['unr_opt']['name']}` ({bp['unr_opt']['verdict'].replace('RE-REGISTER ', '')})" if bp["unr_opt"] else "-"
        y_str = f"`{bp['youth_opt']['name']}` ({bp['youth_opt']['best_score']:.2f})" if bp["youth_opt"] else "-"
        s_str = (
            f"`{bp['scout_opt']['name']}` ({bp['scout_opt']['verdict']}, `{bp['scout_opt']['best_fit']['delta']:+.2f}`)"
            if bp["scout_opt"]
            else "*Search w/ specs below*"
        )
        lines.append(
            f"| **{r['name']}** (`{r['pos']}`, Age {r['age'] or '-'}) | **{r['action']}** | "
            f"{bp['primary_form']} {bp['primary_slot']} `{bp['primary_role']}` | **{bp['recommended_move']}** | "
            f"{u_str} | {y_str} | {s_str} |"
        )

    lines += ["", "## 3. Exact FM24 Player Search Specs (Per Outgoing Slot)", ""]
    for idx, bp in enumerate(pb["blueprints"], 1):
        r = bp["outgoing"]
        short_warn = f" | **DEPTH WARNING:** {', '.join(bp['short_groups'])}" if bp["short_groups"] else ""
        lines += [
            f"### {idx}. Replacing **{r['name']}** (`{r['pos']}`, Age {r['age'] or '-'}, `{r['inf'] or '-'}`, Expires `{r['expires']}`)",
            f"- **Outgoing Action:** **{r['action']}** — {'; '.join(r['reasons']) or 'Upgrade review'}",
            f"- **Slot Impact:** {bp['impact_label']}{short_warn}",
            f"- **FM24 Search — Minimum Attributes (`{bp['primary_role']}`):** " + " · ".join(bp["attr_filters"]),
            f"- **FM24 Search — Target Per-90 Stats (`>=270m`):** " + " · ".join(bp["perf_filters"]),
        ]
        if bp["unr_opt"]:
            u = bp["unr_opt"]
            bc = u.get("best_cmp")
            dtxt = f", `{bc['delta']:+.2f}` vs `{bc['incumbent']}`" if bc else ""
            lines.append(f"- **Option A (Re-Register `Unr` — Free):** **{u['name']}** (Age {u['age']}, `{u['pos']}`{dtxt}) — *{u['verdict']}*")
        else:
            lines.append("- **Option A (Re-Register `Unr` — Free):** None matching position.")
        if bp["youth_opt"]:
            y = bp["youth_opt"]
            lines.append(f"- **Option B (Promote Youth — Free):** **{y['name']}** (Age {y['age']}, `{y['pos']}`, score `{y['best_score']:.2f}`) — *{y['decision']}*")
        else:
            lines.append("- **Option B (Promote Youth — Free):** None in `youth_squad.html` covering this position.")
        if bp["scout_opt"]:
            s = bp["scout_opt"]
            bf = s["best_fit"]
            lines.append(
                f"- **Option C (External `{s['acquisition']}`):** **{s['name']}** ({s['club'] or '-'}, Age {s['age']}, `{s['pos']}`, "
                f"score `{bf['scout_score']:.2f}`, `{bf['delta']:+.2f}` vs `{bf['incumbent']}`) — *Edges:* {s['delivers']} | {s['perf_delivers']}"
            )
        else:
            lines.append("- **Option C (External Buy/Loan):** No match in `scouted_players.html` yet — paste the attribute & per-90 filters above into FM24 Player Search and re-export.")
        lines.append(f"- **Bottom-Line Call:** **{bp['recommended_move']}**")
        lines.append("")

    return "\n".join(lines)
