from __future__ import annotations

from typing import Any

from .core import TARGET_DEPTH_MINS, top_attr_edges, top_perf_edges, utc_now_str


def evaluate_scouted_targets(
    scout_players: list[dict[str, Any]],
    senior_players: list[dict[str, Any]],
    youth_analysis: dict[str, Any],
    lineups: dict[str, dict[str, Any]],
    weights_cfg: dict[str, Any],
) -> dict[str, Any]:
    if not scout_players:
        return {"present": False, "recommendations": []}

    senior_names = {p["name"].lower() for p in senior_players}
    depth_counts = {
        g: sum(1 for p in senior_players if g in p["groups"])
        for g in TARGET_DEPTH_MINS
    }
    promoted_youth = youth_analysis.get("promoted_top3", [])
    promoted_by_group: dict[str, list[str]] = {}
    for y in promoted_youth:
        for g in y.get("groups", []):
            promoted_by_group.setdefault(g, []).append(f"{y['name']} ({y['best_score']:.2f})")

    recs: list[dict[str, Any]] = []
    for sp in scout_players:
        if sp["name"].lower() in senior_names:
            continue

        fits: list[dict[str, Any]] = []
        for form, fdata in lineups.items():
            for slot in fdata["xi"]:
                sname = slot["slot"]
                smeta = sp["slot_scores"][form][sname]
                if not smeta["eligible"]:
                    continue
                delta = round(smeta["score"] - slot["score"], 2)
                attr_edges = top_attr_edges(
                    sp, slot["player_ref"], weights_cfg, form, slot["weight_key"], limit=3
                )
                perf_edges = top_perf_edges(
                    sp, slot["player_ref"], slot["role"], limit=3
                )
                fits.append({
                    "formation": form,
                    "slot": sname,
                    "role": slot["role"],
                    "weight_key": slot["weight_key"],
                    "scout_score": smeta["score"],
                    "scout_attr": smeta["attr_score"],
                    "scout_perf": smeta["perf_score"],
                    "incumbent": slot["name"],
                    "incumbent_score": slot["score"],
                    "incumbent_attr": slot.get("attr_score", slot["score"]),
                    "incumbent_perf": slot.get("perf_score"),
                    "incumbent_age": slot["age"],
                    "incumbent_inf": slot["inf"],
                    "incumbent_expires": slot["expires"],
                    "delta": delta,
                    "attr_edges": attr_edges,
                    "perf_edges": perf_edges,
                })

        fits.sort(key=lambda x: (-x["delta"], -x["scout_score"]))
        best = fits[0] if fits else None

        if best is None:
            recs.append({
                "name": sp["name"],
                "club": sp["club"],
                "age": sp["age"],
                "pos": sp["position"],
                "value": sp["value"],
                "hg_status": sp["hg_status"],
                "verdict": "SKIP",
                "acquisition": "PASS",
                "best_fit": None,
                "delivers": "No natural-position match in 4-2-3-1 / 3-5-2 / 4-3-3.",
                "perf_delivers": "-",
                "youth_check": "-",
                "rationale": "Out of tactical footprint.",
            })
            continue

        max_deficit = max(
            (max(0, TARGET_DEPTH_MINS.get(g, 0) - depth_counts.get(g, 0)) for g in sp["groups"]),
            default=0,
        )
        high_risk_inc = best["incumbent_inf"] in ("Inj", "Unh", "Agn", "Wnt")
        d = best["delta"]
        age = sp["age"]

        overlap_youth: list[str] = []
        for g in sp["groups"]:
            overlap_youth.extend(promoted_by_group.get(g, []))
        overlap_youth = sorted(set(overlap_youth))
        youth_note = (
            f"Overlaps promoted youth: {', '.join(overlap_youth)} — buy ONLY if instant XI upgrade"
            if overlap_youth
            else "Clear pathway (no promoted youth blocked)"
        )

        if d >= 0.60 or (d >= 0.25 and high_risk_inc):
            verdict = "MUST BUY"
            acq = "BUY NOW"
            rationale = f"Immediate XI upgrade (+{d:.2f} hybrid over {best['incumbent']})" + (
                f" & neutralizes `{best['incumbent_inf']}` risk." if high_risk_inc else "."
            )
        elif d >= 0.15 or (d >= 0.0 and (max_deficit > 0 or best["incumbent_age"] >= 30)):
            verdict = "UPGRADE"
            acq = "BUY (or LOAN-TO-BUY in Winter)"
            rationale = f"Upgrades/future-proofs {best['incumbent']} (delta {d:+.2f}, inc age {best['incumbent_age'] or '-'})."
        elif 0 < age <= 21 and d >= -1.10:
            verdict = "BUY & DEVELOP (U21)"
            acq = "BUY & DEVELOP (키워)"
            rationale = f"High-upside U21 (age {age}, delta {d:+.2f}) — groom behind {best['incumbent']}."
        elif high_risk_inc and d >= -0.40:
            verdict = "LOAN TARGET"
            acq = "SHORT-TERM LOAN"
            rationale = f"Low-cost cover if {best['incumbent']} (`{best['incumbent_inf']}`) leaves or stays out."
        else:
            verdict = "SKIP"
            acq = "PASS"
            rationale = f"Does not beat current XI/bench (best delta {d:+.2f} vs {best['incumbent']})."

        delivers = (
            "; ".join(best["attr_edges"])
            if best["attr_edges"]
            else f"Comparable attributes to {best['incumbent']}"
        )
        perf_delivers = (
            "; ".join(best["perf_edges"])
            if best["perf_edges"]
            else ("Blocked: <270 mins sample (anti-spike gate)" if sp.get("mins", 0) < 270 else "No clear per-90 edge")
        )

        recs.append({
            "name": sp["name"],
            "club": sp["club"],
            "age": age,
            "pos": sp["position"],
            "mins": sp.get("mins", 0),
            "division": sp.get("division", ""),
            "value": sp["value"],
            "hg_status": sp["hg_status"],
            "is_joker": sp["is_joker"],
            "verdict": verdict,
            "acquisition": acq,
            "best_fit": best,
            "alt_fits": fits[1:3],
            "delivers": delivers,
            "perf_delivers": perf_delivers,
            "youth_check": youth_note,
            "rationale": rationale,
        })

    order = {"MUST BUY": 0, "UPGRADE": 1, "BUY & DEVELOP (U21)": 2, "LOAN TARGET": 3, "SKIP": 4}
    recs.sort(key=lambda r: (order.get(r["verdict"], 9), -(r["best_fit"]["delta"] if r["best_fit"] else -99)))
    return {"present": True, "recommendations": recs}


def render_scouting_report(scout_analysis: dict[str, Any], scout_meta: dict[str, Any], hg_loaded: bool) -> str:
    ts = utc_now_str()
    lines = [
        "# Report 3 — Scouted Players vs. Current Squad (`v0.0.8 Bayesian Hybrid: Attr + Shrunken Per-90`)",
        "",
        f"- **Generated:** {ts}",
        f"- **Source:** `data/exports/scouted_players.html` ({scout_meta.get('unique_rows', 0)} unique rows)",
        "- **Comparison:** Exact per-formation, per-FM24-role **Hybrid Score** (`70%` Attributes + `30%` Per-90 Performance blended by minutes up to 900 mins).",
        f"- **Homegrown Sidecar:** {'Loaded' if hg_loaded else '`UNKNOWN` (confirm HG before finalizing 25-man squad)'}",
        "",
    ]

    if not scout_analysis.get("present"):
        lines += [
            "## Status: Waiting for `data/exports/scouted_players.html`",
            "",
            "Drop your FM24 shortlist/scouted HTML export at `data/exports/scouted_players.html` and re-run `python3 run_fm24.py` to generate head-to-head comparisons.",
            "",
        ]
        return "\n".join(lines)

    recs = scout_analysis["recommendations"]
    counts = {
        k: sum(1 for r in recs if r["verdict"] == k)
        for k in ("MUST BUY", "UPGRADE", "BUY & DEVELOP (U21)", "LOAN TARGET", "SKIP")
    }
    lines += [
        f"- **Verdicts:** `MUST BUY`: {counts['MUST BUY']} | `UPGRADE`: {counts['UPGRADE']} | "
        f"`BUY & DEVELOP (U21)`: {counts['BUY & DEVELOP (U21)']} | `LOAN TARGET`: {counts['LOAN TARGET']} | `SKIP`: {counts['SKIP']}",
        "",
        "## 1. Decision Matrix (Hybrid Score = Attr + Per-90 Output)",
        "",
        "| Verdict | Player | Club | Age | Pos | Best Role | Hybrid (Attr / Perf) | Replaces | Delta | Attribute Edge | Per-90 Output Edge |",
        "| :--- | :--- | :--- | :---: | :--- | :--- | :---: | :--- | :---: | :--- | :--- |",
    ]
    for r in recs:
        bf = r["best_fit"]
        if bf:
            fit_s = f"{bf['formation']} {bf['slot']} `{bf['role']}`"
            p_s = f"{bf['scout_perf']:.2f}" if bf.get("scout_perf") is not None else "-"
            sc_s = f"**{bf['scout_score']:.2f}** ({bf['scout_attr']:.2f} / {p_s})"
            rep_s = f"{bf['incumbent']} ({bf['incumbent_age'] or '-'}, `{bf['incumbent_inf'] or '-'}`)"
            d_s = f"{bf['delta']:+.2f}"
        else:
            fit_s = sc_s = rep_s = d_s = "-"
        lines.append(
            f"| **{r['verdict']}** | **{r['name']}** | {r['club'] or '-'} | {r['age'] or '-'} | "
            f"`{r['pos']}` | {fit_s} | {sc_s} | {rep_s} | {d_s} | {r['delivers']} | {r['perf_delivers']} |"
        )

    actionable = [r for r in recs if r["verdict"] != "SKIP"]
    if actionable:
        lines += ["", "## 2. Tactical Usage Breakdown (Actionable Targets)", ""]
        for r in actionable:
            bf = r["best_fit"]
            alts = ", ".join(
                f"{a['formation']} {a['slot']} `{a['role']}` ({a['delta']:+.2f})"
                for a in r.get("alt_fits", [])
            ) or "None"
            perf_lbl = f"{bf['scout_perf']:.2f}" if bf.get("scout_perf") is not None else "-"
            lines += [
                f"### {r['name']} — `{r['verdict']}` ({r['acquisition']})",
                f"- **Profile:** {r['club'] or 'Unknown'} ({r['division'] or '-'}) | Age {r['age'] or '-'} | `{r['pos']}` | Mins `{r.get('mins', 0)}` | HG: `{r['hg_status']}`",
                f"- **Primary Deployment:** **{bf['formation']} — {bf['slot']} `{bf['role']}`** | Hybrid `{bf['scout_score']:.2f}` (Attr `{bf['scout_attr']:.2f}`, Perf `{perf_lbl}`) vs **{bf['incumbent']}** `{bf['incumbent_score']:.2f}` (`{bf['delta']:+.2f}`)",
                f"- **Secondary Fits:** {alts}",
                f"- **Attribute Edge:** {r['delivers']}",
                f"- **Per-90 Output Edge:** {r['perf_delivers']}",
                f"- **Why / Youth Check:** {r['rationale']} ({r['youth_check']})",
                "",
            ]
    return "\n".join(lines)
