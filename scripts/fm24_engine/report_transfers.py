from __future__ import annotations

from typing import Any

from .core import TARGET_DEPTH_MINS, contract_year, utc_now_str


def _risk_points(inf: str) -> tuple[int, str]:
    table = {
        "Inj": (30, "Injury"),
        "Unh": (28, "Unhappy"),
        "Agn": (22, "Agitation"),
        "Wnt": (18, "Transfer interest"),
        "Lst": (16, "Listed"),
        "PR": (8, "Press reaction"),
        "Spt": (4, "Slight fitness"),
    }
    return table.get(inf, (0, ""))


def build_transfer_window_plan(
    senior_players: list[dict[str, Any]],
    lineups: dict[str, dict[str, Any]],
    youth_analysis: dict[str, Any],
    scout_analysis: dict[str, Any],
    window_info: dict[str, Any],
) -> dict[str, Any]:
    mode = window_info["window"]  # WINTER or SUMMER
    save_year = window_info["inferred_year"]

    depth_counts = {
        g: sum(1 for p in senior_players if g in p["groups"])
        for g in TARGET_DEPTH_MINS
    }

    xi_apps: dict[str, list[dict[str, Any]]] = {}
    for form, fdata in lineups.items():
        for item in fdata["xi"]:
            xi_apps.setdefault(item["name"], []).append({
                "form": form,
                "slot": item["slot"],
                "role": item["role"],
                "score": item["score"],
                "natural_fit": item["natural_fit"],
            })

    all_xi_scores = [x["score"] for fdata in lineups.values() for x in fdata["xi"]]
    avg_xi = round(sum(all_xi_scores) / len(all_xi_scores), 2) if all_xi_scores else 15.0

    replacements: list[dict[str, Any]] = []
    for p in senior_players:
        apps = xi_apps.get(p["name"], [])
        reasons: list[str] = []
        prio = 0.0

        if apps:
            min_sc = min(a["score"] for a in apps)
            gap = avg_xi - min_sc
            if gap > 0:
                prio += round(gap * (14.0 if mode == "WINTER" else 12.0), 1)
            if min_sc < 14.0:
                reasons.append(f"Weakest XI slot ({min_sc:.2f} vs avg {avg_xi:.2f})")
            elif min_sc < 14.8:
                reasons.append(f"Below-avg XI role score ({min_sc:.2f})")
            oob = [f"{a['form']} {a['slot']}" for a in apps if not a["natural_fit"]]
            if oob:
                prio += 26.0
                reasons.append(f"Forced out-of-position: {', '.join(oob)}")
        else:
            min_sc = p["gk_score"] if p["is_gk"] else p["best_nat_score"]
            if min_sc < 14.0:
                prio += round((14.4 - min_sc) * 9.0, 1)
                reasons.append(f"Low squad depth score ({min_sc:.2f})")

        # Risk flags weigh heavier in WINTER (immediate disruption)
        r_pts, r_label = _risk_points(p["inf"])
        if r_pts:
            mult = 1.2 if mode == "WINTER" else 1.0
            prio += round(r_pts * mult, 1)
            reasons.append(f"Flag `{p['inf']}` ({r_label})")

        # Age curve & contract expiry weigh heavier in SUMMER rebuild
        if p["age"] >= 30:
            age_mult = 3.0 if mode == "WINTER" else 6.0
            prio += (p["age"] - 29) * age_mult
            reasons.append(f"Age curve ({p['age']})")

        exp_yr = contract_year(p["expires"])
        if exp_yr is not None and exp_yr <= save_year + 2:
            exp_pts = (12.0 if mode == "WINTER" else 22.0) if exp_yr <= save_year + 1 else 10.0
            prio += exp_pts
            reasons.append(f"Contract expires `{p['expires']}`")

        if p["mins"] == 0:
            prio += 15.0
            reasons.append("0 minutes logged")

        # Recommended outgoing action
        if p["mins"] == 0 and p["age"] <= 21:
            action = "LOAN OUT"
        elif prio >= 40:
            action = "REPLACE NOW (SELL / LOAN-IN COVER)" if mode == "WINTER" else "SELL & REPLACE (SUMMER)"
        elif prio >= 25:
            action = "MONITOR / CONTINGENCY" if mode == "WINTER" else "UPGRADE / SELL"
        elif prio >= 15:
            action = "DEPTH / CONTRACT REVIEW"
        else:
            action = "KEEP"

        replacements.append({
            "name": p["name"],
            "pos": p["position"],
            "age": p["age"],
            "mins": p["mins"],
            "inf": p["inf"],
            "expires": p["expires"],
            "hg_status": p["hg_status"],
            "min_score": round(min_sc, 2),
            "priority": round(prio, 1),
            "action": action,
            "reasons": reasons,
        })

    replacements.sort(key=lambda x: (-x["priority"], x["min_score"]))

    # Match top scouted recommendations to window strategy
    recs = scout_analysis.get("recommendations", [])
    buy_targets = [r for r in recs if r["verdict"] in ("MUST BUY", "UPGRADE", "BUY & DEVELOP (U21)")]
    loan_targets = [r for r in recs if r["verdict"] == "LOAN TARGET"]

    return {
        "window_info": window_info,
        "avg_xi_score": avg_xi,
        "depth_counts": depth_counts,
        "replacements": replacements,
        "buy_targets": buy_targets,
        "loan_targets": loan_targets,
        "promoted_youth": youth_analysis.get("promoted_top3", []),
    }


def render_transfer_plan_report(plan: dict[str, Any], hg_loaded: bool) -> str:
    ts = utc_now_str()
    w = plan["window_info"]
    mode = w["window"]

    strategy_blurb = (
        "Mid-season (~18 games) surgical window: fix immediate `Inj`/`Unh`/`Agn`/`Wnt` leaks, "
        "use **loans** for short-term cover, loan out 0-minute players, and avoid overpaying unless a `MUST BUY` appears."
        if mode == "WINTER"
        else "End-of-season / Summer rebuild window: execute permanent **BUY** upgrades, sell aging (30+) / expiring / surplus players, "
        "promote your Top 3 youth into senior reserve slots, and lock the **25-man (3 GK + 22 outfield, 8+ HG)** registration."
    )

    lines = [
        f"# Report 4 — {mode} Transfer Window Action Plan",
        "",
        f"- **Generated:** {ts}",
        f"- **Active Window Mode:** **`{mode}`** ({w['detected_by']})",
        f"- **Inferred Save Year:** `{w['inferred_year']}` | **Avg XI Score:** `{plan['avg_xi_score']:.2f}`",
        f"- **Strategy:** {strategy_blurb}",
        f"- **Homegrown Status:** {'Loaded (`data/exports/homegrown.csv`)' if hg_loaded else '`UNKNOWN` — supply `data/exports/homegrown.csv` to enforce 8+ HG'}",
        "",
        "## 1. Position-Depth Audit (25-Man Architecture)",
        "",
        "| Group | Natural Seniors | Target Min | Status |",
        "| :--- | :---: | :---: | :--- |",
    ]
    for g, target in TARGET_DEPTH_MINS.items():
        cnt = plan["depth_counts"].get(g, 0)
        status = f"SHORT (-{target - cnt})" if cnt < target else "OK"
        lines.append(f"| **{g}** | {cnt} | {target} | `{status}` |")

    lines += [
        "",
        f"## 2. Who to Replace First ({mode} Priority Ranking)",
        "",
        "| Rank | Player | Pos | Age | Mins | Inf | Expires | Score | Priority | Recommended Action | Why |",
        "| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- | :--- |",
    ]
    for idx, r in enumerate(plan["replacements"], 1):
        if idx > 15 and r["action"] == "KEEP":
            continue
        lines.append(
            f"| {idx} | **{r['name']}** | `{r['pos']}` | {r['age'] or '-'} | {r['mins']} | "
            f"`{r['inf'] or '-'}` | `{r['expires']}` | {r['min_score']:.2f} | {r['priority']:.1f} | "
            f"**{r['action']}** | {'; '.join(r['reasons']) or 'Stable'} |"
        )

    lines += ["", f"## 3. Incoming Targets ({mode}: Buy vs. Loan)", ""]
    if plan["buy_targets"] or plan["loan_targets"]:
        lines += [
            "| Action | Player | Age | Pos | Role Fit | Replaces | Delta | Notes |",
            "| :--- | :--- | :---: | :--- | :--- | :--- | :---: | :--- |",
        ]
        for r in plan["buy_targets"][:8] + plan["loan_targets"][:4]:
            bf = r["best_fit"]
            lines.append(
                f"| **{r['acquisition']}** | **{r['name']}** | {r['age'] or '-'} | `{r['pos']}` | "
                f"{bf['formation']} {bf['slot']} `{bf['role']}` | {bf['incumbent']} | {bf['delta']:+.2f} | {r['rationale']} |"
            )
    else:
        lines.append("- *No actionable `scouted_players.html` targets loaded yet. Drop `data/exports/scouted_players.html` and re-run `python3 run_fm24.py`.*")

    lines += ["", "## 4. Internal Promotions (Save Budget via Youth)", ""]
    if plan["promoted_youth"]:
        for y in plan["promoted_youth"]:
            lines.append(
                f"- **PROMOTE `{y['name']}`** (Age {y['age']}, `{y['pos']}`, `{y['best_role']}`, score `{y['best_score']:.2f}`) -> Senior Reserve & Carabao/FA starter behind **{y['successor_to']}**."
            )
    else:
        lines.append("- *Drop `data/exports/youth_squad.html` to pair internal youth promotions with your transfer plan.*")

    lines.append("")
    return "\n".join(lines)


def render_unregistered_note(unr_list: list[dict[str, Any]]) -> str:
    ts = utc_now_str()
    lines = [
        "# Executive Note — Unregistered (`Unr`) Players: Bring Back or Leave Out?",
        "",
        f"- **Generated:** {ts}",
        f"- **Total `Unr` Players Found:** {len(unr_list)} *(excluded from all 3 Starting XIs & 9-man Benches)*",
        "",
    ]
    if not unr_list:
        lines.append("No `Unr` players found in `data/exports/current_squad.html`.\n")
        return "\n".join(lines)

    lines += [
        "| Verdict | Player | Age | Pos | Best Role Fit | Hybrid (Attr / Perf) | Current Registered Starter | Delta | HG | Notes |",
        "| :--- | :--- | :---: | :--- | :--- | :---: | :--- | :---: | :---: | :--- |",
    ]
    for r in unr_list:
        bc = r.get("best_cmp")
        if bc:
            fit_s = f"{bc['formation']} {bc['slot']} `{bc['role']}`"
            ps = f"{bc['perf_score']:.2f}" if bc.get("perf_score") is not None else "-"
            sc_s = f"**{bc['score']:.2f}** ({bc['attr_score']:.2f} / {ps})"
            inc_s = f"{bc['incumbent']} ({bc['incumbent_score']:.2f}, `{bc['incumbent_inf'] or '-'}`)"
            d_s = f"{bc['delta']:+.2f}"
        else:
            fit_s = sc_s = inc_s = d_s = "-"
        lines.append(
            f"| **{r['verdict']}** | **{r['name']}** | {r['age'] or '-'} | `{r['pos']}` | "
            f"{fit_s} | {sc_s} | {inc_s} | {d_s} | `{r['hg_status']}` | {r['note']} |"
        )
    lines.append("")
    return "\n".join(lines)


def render_executive_summary(
    plan: dict[str, Any],
    youth_analysis: dict[str, Any],
    scout_analysis: dict[str, Any],
    meta: dict[str, Any],
    unr_list: list[dict[str, Any]] | None = None,
) -> str:
    ts = utc_now_str()
    w = plan["window_info"]
    top_rep = [r for r in plan["replacements"] if r["action"] != "KEEP"][:5]
    top_buy = plan["buy_targets"][:5]
    top_youth = youth_analysis.get("promoted_top3", [])

    lines = [
        "# FM24 Executive Reaction Dashboard (`00_executive_summary.md`)",
        "",
        f"- **Generated:** {ts} | **Window Mode:** **`{w['window']}`** (Top-11 median mins: `{w['top11_median_mins']}`)",
        f"- **Inputs Loaded:** Senior `{meta['senior']['unique_rows']}` | Youth `{meta['youth']['unique_rows']}` | Scouted `{meta['scouted']['unique_rows']}`",
        "- **Generated Reports:**",
        "  1. `reports/01_tactics_and_lineups.md` — 3 formations, PIs, 11 XI + 9 Subs + 3 Youth Reserves",
        "  2. `reports/02_youth_pathway.md` — Promote (Carabao/FA) vs. Keep in U19 (Emergency) vs. Loan vs. Sell",
        "  3. `reports/03_scouting_comparison.md` — Scouted targets head-to-head vs. XI & Youth conflict check",
        "  4. `reports/04_transfer_window_plan.md` — Winter/Summer Sell, Loan, Promote, and Buy action plan",
        "",
        "## Immediate Actions to React To",
        "",
        "### Top Senior Replacement Priorities",
    ]
    if top_rep:
        for r in top_rep:
            lines.append(
                f"- **{r['name']}** (`{r['pos']}`, Age {r['age']}, `{r['inf'] or '-'}`) -> **{r['action']}** ({'; '.join(r['reasons'])})"
            )
    else:
        lines.append("- Squad looks stable; no urgent replacement flags triggered.")

    lines += ["", "### Top 3 Youth Senior Reserves (Carabao & FA Cup)"]
    if top_youth:
        for y in top_youth:
            lines.append(
                f"- **{y['name']}** (Age {y['age']}, `{y['pos']}`) -> `{y['best_form']} {y['best_slot']} {y['best_role']}` (`{y['best_score']:.2f}`), groomed behind **{y['successor_to']}**"
            )
    else:
        lines.append("- *Drop `data/exports/youth_squad.html` to auto-rank youth promotions.*")

    lines += ["", "### Top Scouted Targets to Move On"]
    if top_buy:
        for b in top_buy:
            bf = b["best_fit"]
            lines.append(
                f"- **{b['name']}** ({b['club'] or '-'}, Age {b['age']}, `{b['pos']}`) -> **{b['verdict']}** at `{bf['formation']} {bf['slot']} {bf['role']}` (`{bf['delta']:+.2f}` vs **{bf['incumbent']}**) | {b['delivers']}"
            )
    else:
        lines.append("- *Drop `data/exports/scouted_players.html` to rank incoming targets.*")

    if unr_list:
        lines += ["", "### Unregistered (`Unr`) Watchlist — Worth Bringing Back?"]
        for r in unr_list:
            bc = r.get("best_cmp")
            if bc:
                lines.append(
                    f"- **{r['name']}** (`{r['pos']}`, Age {r['age']}) -> **{r['verdict']}** "
                    f"at `{bc['formation']} {bc['slot']} {bc['role']}` (`{bc['delta']:+.2f}` vs **{bc['incumbent']}**) — see `05_unregistered_reregister_note.md`"
                )
            else:
                lines.append(f"- **{r['name']}** (`{r['pos']}`, Age {r['age']}) -> **{r['verdict']}**")

    lines.append("")
    return "\n".join(lines)
