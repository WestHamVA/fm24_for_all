from __future__ import annotations

from typing import Any

from .core import utc_now_str


def _best_nat_in_formation(player: dict[str, Any], form: str) -> dict[str, Any] | None:
    slots = player.get("slot_scores", {}).get(form, {})
    cands = [s for s in slots.values() if s.get("eligible")]
    if not cands:
        return None
    cands.sort(key=lambda x: (-x["score"], -x["attr_score"]))
    return cands[0]


def _fmt_cell(fit: dict[str, Any] | None) -> str:
    if not fit:
        return "*No NAT fit*"
    tier = fit.get("sample_tier", "LOW")
    return f"`{fit['slot']} {fit['role']}` **{fit['score']:.2f}** *({tier})*"


def render_chairman_briefing(
    senior_players: list[dict[str, Any]],
    lineups: dict[str, dict[str, Any]],
    transfer_plan: dict[str, Any],
    master_pb: dict[str, Any],
    unr_eval: list[dict[str, Any]],
    youth_analysis: dict[str, Any],
    hg_loaded: bool,
) -> str:
    ts = utc_now_str()
    mode = transfer_plan["window_info"]["window"]
    med_mins = transfer_plan["window_info"]["top11_median_mins"]

    # Map player -> XI / Bench status across the 3 formations
    xi_count: dict[str, int] = {}
    bench_count: dict[str, int] = {}
    for form, fdata in lineups.items():
        for x in fdata["xi"]:
            xi_count[x["name"]] = xi_count.get(x["name"], 0) + 1
        for b in fdata["bench_9"]:
            bench_count[b["name"]] = bench_count.get(b["name"], 0) + 1

    action_by_name = {r["name"]: r for r in transfer_plan["replacements"]}
    unr_by_name = {u["name"]: u for u in unr_eval}

    # Sort senior squad: XI starters first, then subs, then reserves, then Unr
    def _sort_key(p: dict[str, Any]) -> tuple[int, int, float]:
        n = p["name"]
        is_unr = 1 if p.get("inf", "").strip() == "Unr" else 0
        return (is_unr, -xi_count.get(n, 0), -p.get("best_nat_score", 0.0))

    sorted_seniors = sorted(senior_players, key=_sort_key)

    lines = [
        f"# FM24 Chairman & Head Coach Master Briefing (`{mode}` Window)",
        "",
        f"- **Generated:** {ts} | **Window:** **`{mode}`** (Top-11 median mins: `{med_mins}`)",
        f"- **Squad:** `{len(senior_players)}` players in `current_squad.html` | **Homegrown (`8+ HG`):** {'Loaded' if hg_loaded else '`UNKNOWN` — add `data/exports/homegrown.csv`'}",
        "- **How To Read This:** This is the **one document** you open first. Full audit tables stay in `01`–`06`.",
        "",
        "---",
        "",
        "## 1. Head Coach Briefing — Individual Player Fit Across All 3 Formations",
        "*Shows every player's **best natural slot, FM24 role click, Bayesian Hybrid score** (`<270m` = `LOW`, zero per-90 spike bias), and squad status.*",
        "",
        "| Player | Reg | Age | Mins | Inf | `4-2-3-1` Best Fit | `3-5-2` Best Fit | `4-3-3` Best Fit | Best Overall | Coach Verdict |",
        "| :--- | :---: | :---: | :---: | :---: | :--- | :--- | :--- | :--- | :--- |",
    ]

    for p in sorted_seniors:
        name = p["name"]
        is_unr = p.get("inf", "").strip() == "Unr"
        reg = "`Unr`" if is_unr else "`REG`"
        f4231 = _best_nat_in_formation(p, "4-2-3-1")
        f352 = _best_nat_in_formation(p, "3-5-2")
        f433 = _best_nat_in_formation(p, "4-3-3")
        bn = p.get("best_nat_slot")
        best_s = f"**{bn['formation']}** `{bn['role']}` ({bn['score']:.2f})" if bn else "-"

        if is_unr:
            uv = unr_by_name.get(name, {}).get("verdict", "LEAVE UNREGISTERED")
            verdict = f"**{uv}**"
        elif xi_count.get(name, 0) >= 2:
            verdict = f"**CORE XI ({xi_count[name]}/3)**"
        elif xi_count.get(name, 0) == 1:
            verdict = "**ROTATION XI (1/3)**"
        elif bench_count.get(name, 0) >= 1:
            verdict = "**MATCHDAY SUB**"
        else:
            act = action_by_name.get(name, {}).get("action", "DEPTH")
            verdict = f"**{act}**"

        lines.append(
            f"| **{name}** | {reg} | {p['age'] or '-'} | {p['mins']} | `{p['inf'] or '-'}` | "
            f"{_fmt_cell(f4231)} | {_fmt_cell(f352)} | {_fmt_cell(f433)} | {best_s} | {verdict} |"
        )

    # Section 2: Director of Football — Who Gotta Go (Winter / Summer)
    sell_now = [r for r in transfer_plan["replacements"] if "SELL" in r["action"] or "REPLACE" in r["action"]]
    loan_out = [r for r in transfer_plan["replacements"] if r["action"] == "LOAN OUT"]
    monitor = [r for r in transfer_plan["replacements"] if r["action"] not in ("KEEP", "LOAN OUT") and r not in sell_now]

    lines += [
        "",
        "## 2. Director of Football Briefing — Who Must Go (`" + mode + "` Window)",
        "",
    ]
    if sell_now:
        lines += [
            "### A. Let Go / Replace Now",
            "| Player | Pos | Age | Mins | Inf | Expires | Score | Action | Reason |",
            "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- | :--- |",
        ]
        for r in sell_now:
            lines.append(
                f"| **{r['name']}** | `{r['pos']}` | {r['age'] or '-'} | {r['mins']} | `{r['inf'] or '-'}` | "
                f"`{r['expires']}` | {r['min_score']:.2f} | **{r['action']}** | {'; '.join(r['reasons'])} |"
            )
        lines.append("")

    if loan_out:
        lines += [
            "### B. Loan Out (Protect Development / Free Space)",
            "| Player | Pos | Age | Mins | Inf | Expires | Reason |",
            "| :--- | :--- | :---: | :---: | :---: | :---: | :--- |",
        ]
        for r in loan_out:
            lines.append(
                f"| **{r['name']}** | `{r['pos']}` | {r['age'] or '-'} | {r['mins']} | `{r['inf'] or '-'}` | "
                f"`{r['expires']}` | {'; '.join(r['reasons'])} |"
            )
        lines.append("")

    if monitor:
        lines += [
            "### C. Monitor / Contingency / Expiring Contracts",
            "| Player | Pos | Age | Mins | Inf | Expires | Score | Status | Reason |",
            "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- | :--- |",
        ]
        for r in monitor:
            lines.append(
                f"| **{r['name']}** | `{r['pos']}` | {r['age'] or '-'} | {r['mins']} | `{r['inf'] or '-'}` | "
                f"`{r['expires']}` | {r['min_score']:.2f} | **{r['action']}** | {'; '.join(r['reasons'])} |"
            )
        lines.append("")

    # Section 3: Chief Scout — Replacement Shopping List (Exact Attributes, Per-90 Stats & Loan/Buy)
    lines += [
        "## 3. Chief Scout & Youth Lead Briefing — Exact Replacement Specs (`Loan` / `Buy` / `Unr` / `Youth`)",
        "",
        "| Outgoing Player | Freed Slot & Role | Best Move | Exact Attributes to Search | Target Per-90 Stats (`>=270m`) | Named Option (Free / Scouted) |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for bp in master_pb.get("blueprints", []):
        r = bp["outgoing"]
        attrs = ", ".join(bp["attr_filters"][:5])
        perfs = ", ".join(bp["perf_filters"][:3])
        named_parts = []
        if bp.get("unr_opt"):
            named_parts.append(f"`Unr`: **{bp['unr_opt']['name']}**")
        if bp.get("youth_opt"):
            named_parts.append(f"`Youth`: **{bp['youth_opt']['name']}** (Age {bp['youth_opt']['age']})")
        if bp.get("scout_opt"):
            bf = bp["scout_opt"]["best_fit"]
            named_parts.append(
                f"`{bp['scout_opt']['acquisition']}`: **{bp['scout_opt']['name']}** (`{bf['delta']:+.2f}`)"
            )
        named_str = " · ".join(named_parts) if named_parts else "*Use filters -> export `scouted_players.html`*"
        lines.append(
            f"| **{r['name']}** | {bp['primary_form']} {bp['primary_slot']} `{bp['primary_role']}` | "
            f"**{bp['recommended_move']}** | {attrs} | {perfs} | {named_str} |"
        )

    # Compact Youth & Unr Sign-Off Footer
    promoted = youth_analysis.get("promoted_top3", [])
    unr_back = [u for u in unr_eval if u["verdict"] != "LEAVE UNREGISTERED (LOAN/SELL)"]
    lines += [
        "",
        "## 4. Chairman Sign-Off Checklist (Free Moves Before Spending Budget)",
        "",
        "- **Bring Back From `Unr` (Free):** "
        + (
            ", ".join(f"**{u['name']}** (`{u['verdict']}`)" for u in unr_back)
            if unr_back
            else "*None worth re-registering right now.*"
        ),
        "- **Promote Top 3 Youth to Senior Reserve (Always Carabao & FA Cup):** "
        + (
            ", ".join(
                f"**{y['name']}** (Age {y['age']}, `{y['best_role']}`, `{y['best_score']:.2f}`)"
                for y in promoted
            )
            if promoted
            else "*Drop `data/exports/youth_squad.html` to auto-fill.*"
        ),
        "- **Deep-Dive Audit Files:** `01_tactics_and_lineups.md` (PIs & bench) · `02_youth_pathway.md` (full U19/U21) · `03_scouting_comparison.md` (scout head-to-head) · `04_transfer_window_plan.md` · `05_unregistered_reregister_note.md` · `06_executive_master_playbook.md`.",
        "",
    ]
    return "\n".join(lines)
