from __future__ import annotations

from typing import Any

from .core import ROLE_PI_LIBRARY, utc_now_str


def render_tactics_report(
    lineups: dict[str, dict[str, Any]],
    tactics_cfg: dict[str, Any],
    promoted_youth: list[dict[str, Any]],
    squad_meta: dict[str, Any],
    hg_loaded: bool,
) -> str:
    spine = tactics_cfg["shared_spine"]
    ts = utc_now_str()

    lines = [
        "# Report 1 — FM24 3-Formation Tactics, Instructions & Matchday Squad (`v0.0.8 Bayesian Hybrid`)",
        "",
        f"- **Generated:** {ts}",
        f"- **Source Squad:** `data/exports/current_squad.html` ({squad_meta.get('unique_rows', 0)} unique players)",
        "- **Scoring Formula:** **Bayesian Hybrid** = Attributes + Empirical-Bayes shrunken Per-90 (`<270 mins` = **0% perf / blocked**; `>=270 mins` shrunk toward prior `13.0` with `K=900` mins; max `35%` perf share for seniors).",
        f"- **Youth Reserves Integrated:** {len(promoted_youth)} senior-reserve youth (Carabao / FA Cup starters)",
        f"- **Homegrown Sidecar:** {'Loaded (`data/exports/homegrown.csv`)' if hg_loaded else '`UNKNOWN` (add `data/exports/homegrown.csv` for 8+ HG checks)'}",
        "",
        "## Shared Team Spine (Apply Across All 3 Formations)",
        "",
        f"- **Mentality:** `{spine['mentality']}`",
        f"- **In Possession:** Passing `{spine['in_possession']['passing_directness']}`, Tempo `{spine['in_possession']['tempo']}`, Time Wasting `{spine['in_possession']['time_wasting']}`, Final Third `{spine['in_possession']['final_third']}`",
        f"- **In Transition:** Counter-Press `{'ON' if spine['in_transition']['counter_press'] else 'OFF'}`, Counter-Attack `{'ON' if spine['in_transition']['counter_attack'] else 'OFF'}`, GK Distribution `{', '.join(spine['in_transition']['gk_distribution'])}`",
        f"- **Out of Possession:** `{spine['out_of_possession']['line_of_engagement']}`, Defensive Line `{spine['out_of_possession']['defensive_line']}`, Pressing `{spine['out_of_possession']['pressing_intensity']}`, Prevent Short GK Distribution `{'ON' if spine['out_of_possession']['prevent_short_gk_distribution'] else 'OFF'}`",
        "",
    ]

    for form, f_data in lineups.items():
        width = tactics_cfg["formations"][form].get("width", "Fairly Wide")
        lines += [
            f"## {form} (Width: `{width}`) — Starting XI, Role Clicks & Player Instructions",
            "",
            "| Slot | FM24 Role | Player | Natural Pos | Hybrid | Attr | Perf | Fit | Inf | Player Instructions (PIs) & Tactical Job |",
            "| :--- | :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |",
        ]
        for item in f_data["xi"]:
            pi_info = ROLE_PI_LIBRARY.get(item["role"], {"pis": "Default", "why": "Standard role duties."})
            fit_tag = "NAT" if item["natural_fit"] else "FALLBACK"
            perf_s = f"{item['perf_score']:.2f} ({item.get('sample_tier', 'LOW')})" if item.get("perf_score") is not None else "LOW (<270m)"
            lines.append(
                f"| **{item['slot']}** | `{item['role']}` | **{item['name']}** | `{item['pos']}` | "
                f"**{item['score']:.2f}** | {item.get('attr_score', item['score']):.2f} | {perf_s} | "
                f"`{fit_tag}` | `{item['inf'] or '-'}` | "
                f"{pi_info['pis']} — *{pi_info['why']}* |"
            )

        lines += [
            "",
            "### Matchday Bench (9 Subs)",
            "",
            "| # | Slot | Player | Natural Pos | Best Role | Hybrid | Attr | Perf | Joker | Inf |",
            "| :---: | :--- | :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: |",
        ]
        for idx, b in enumerate(f_data["bench_9"], 1):
            perf_s = f"{b['perf_score']:.2f}" if b.get("perf_score") is not None else "-"
            lines.append(
                f"| {idx} | `{b['slot']}` | **{b['name']}** | `{b['pos']}` | `{b['role']}` | "
                f"**{b['score']:.2f}** | {b.get('attr_score', b['score']):.2f} | {perf_s} | "
                f"{'YES' if b['joker'] else 'no'} | `{b['inf'] or '-'}` |"
            )

        lines += [
            "",
            "### Senior Reserve Pool (+ 3 Youth Senior Reserves for Carabao / FA Cup)",
            "",
        ]
        if promoted_youth:
            lines.append(
                "- **3 Youth Senior Reserves (Main Reserve / Always Carabao & FA Cup):** "
                + ", ".join(
                    f"**{y['name']}** (`{y['pos']}`, Age {y['age']}, `{y['best_role']}`, score `{y['best_score']:.2f}`)"
                    for y in promoted_youth
                )
            )
        else:
            lines.append(
                "- **3 Youth Senior Reserves:** *Drop `data/exports/youth_squad.html` to auto-select the top 3 youth for senior reserve & cup starts.*"
            )

        if f_data["senior_reserves"]:
            lines.append(
                "- **Remaining Registered Senior Reserves:** "
                + ", ".join(
                    f"{p['name']} (`{p['position']}`, Age {p['age']}, `{p['inf'] or '-'}`)"
                    for p in f_data["senior_reserves"]
                )
            )
        if f_data.get("unregistered"):
            lines.append(
                "- **Excluded (`Unr` Unregistered — see `05_unregistered_reregister_note.md`):** "
                + ", ".join(f"{p['name']} (`{p['position']}`, Age {p['age']})" for p in f_data["unregistered"])
            )
        lines.append("")

    return "\n".join(lines)
