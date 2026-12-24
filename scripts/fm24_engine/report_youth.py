from __future__ import annotations

from typing import Any

from .core import YOUTH_DEV_FLOOR_OUTFIELD
from .core import TARGET_DEPTH_MINS, utc_now_str


def evaluate_youth_squad(
    youth_players: list[dict[str, Any]],
    senior_players: list[dict[str, Any]],
    lineups: dict[str, dict[str, Any]],
    max_youth_age: int = 21,
) -> dict[str, Any]:
    """
    Classify youth into 4 clear pathways matching club policy:
      1. PROMOTE (SENIOR RESERVE - CARABAO/FA): Top 3 ready prospects who enter senior squad
         as main reserves and ALWAYS start Carabao & FA Cup matches.
      2. KEEP IN U19 (EMERGENCY ONLY): Young/developing U19s (<=19) kept in U19 full-time,
         called up ONLY if XI + Subs are unavailable (no bloated senior reserve list).
      3. LOAN OUT (NEED MINUTES): Ready for senior minutes (age 18-22) but blocked from top-3
         senior reserve spots -> loan for guaranteed starts.
      4. SELL / RELEASE: Aging out (21+) with low score / no clear pathway.
    """
    senior_names = {s["name"].lower() for s in senior_players}
    youth_players = [
        yp for yp in youth_players
        if yp["name"].lower() not in senior_names
        and (yp["age"] == 0 or yp["age"] <= max_youth_age)
        and (yp.get("inf") or "").strip().upper() not in {"UNR", "LST", "LOA"}
    ]
    if not youth_players:
        return {"present": False, "promoted_top3": [], "all_evaluated": []}

    # Compute senior depth counts & benchmark per slot
    depth_counts = {
        g: sum(1 for p in senior_players if g in p["groups"])
        for g in TARGET_DEPTH_MINS
    }

    # Build lookup of weakest incumbent per formation slot
    slot_incumbents: dict[tuple[str, str], dict[str, Any]] = {}
    for form, fdata in lineups.items():
        for item in fdata["xi"]:
            slot_incumbents[(form, item["slot"])] = item

    evaluated: list[dict[str, Any]] = []
    for yp in youth_players:
        best_fit = None
        for form, sdict in yp["slot_scores"].items():
            for sname, smeta in sdict.items():
                if not smeta["eligible"]:
                    continue
                inc = slot_incumbents.get((form, sname))
                inc_score = inc["score"] if inc else 14.5
                inc_name = inc["name"] if inc else "-"
                inc_age = inc["age"] if inc else 0
                inc_inf = inc["inf"] if inc else ""
                delta = round(smeta["score"] - inc_score, 2)
                cand = {
                    "formation": form,
                    "slot": sname,
                    "role": smeta["role"],
                    "score": smeta["score"],
                    "incumbent": inc_name,
                    "incumbent_score": inc_score,
                    "incumbent_age": inc_age,
                    "incumbent_inf": inc_inf,
                    "delta": delta,
                }
                if best_fit is None or (cand["score"], cand["delta"]) > (best_fit["score"], best_fit["delta"]):
                    best_fit = cand

        # Readiness score for top-3 senior reserve selection
        best_score = best_fit["score"] if best_fit else yp["best_nat_score"]
        deficit_bonus = 0.4 if any(depth_counts.get(g, 0) < TARGET_DEPTH_MINS.get(g, 0) for g in yp["groups"]) else 0.0
        joker_bonus = 0.35 if yp["is_joker"] else 0.0
        risk_cover_bonus = 0.25 if (best_fit and best_fit["incumbent_inf"] in ("Inj", "Unh", "Agn", "Wnt")) else 0.0
        readiness = round(best_score + deficit_bonus + joker_bonus + risk_cover_bonus, 2)

        evaluated.append({
            "name": yp["name"],
            "age": yp["age"],
            "pos": yp["position"],
            "groups": yp["groups"],
            "is_joker": yp["is_joker"],
            "mins": yp["mins"],
            "inf": yp["inf"],
            "expires": yp["expires"],
            "hg_status": yp["hg_status"],
            "best_score": best_score,
            "best_form": best_fit["formation"] if best_fit else "-",
            "best_slot": best_fit["slot"] if best_fit else "-",
            "best_role": best_fit["role"] if best_fit else "-",
            "successor_to": best_fit["incumbent"] if best_fit else "-",
            "delta_vs_xi": best_fit["delta"] if best_fit else -9.99,
            "readiness": readiness,
            "decision": "",
            "rationale": "",
        })

    # Sort by readiness descending to pick the top 3 senior-reserve youth (prefer diverse groups)
    evaluated.sort(key=lambda x: (-x["readiness"], x["age"]))
    promoted_top3: list[dict[str, Any]] = []
    used_groups: set[str] = set()

    # Pass 1: pick highest-readiness prospects covering distinct position groups (score >= 12.5)
    for item in evaluated:
        if len(promoted_top3) >= 3:
            break
        if item["best_score"] < YOUTH_DEV_FLOOR_OUTFIELD:
            continue
        primary_g = item["groups"][0] if item["groups"] else "ANY"
        if primary_g not in used_groups or len(evaluated) <= 3:
            item["decision"] = "PROMOTE (SENIOR RESERVE - CARABAO/FA)"
            item["rationale"] = (
                f"Top-3 ready prospect (score {item['best_score']:.2f}); bring to senior squad as main reserve & "
                f"guaranteed Carabao/FA starter behind {item['successor_to']}."
            )
            promoted_top3.append(item)
            used_groups.add(primary_g)

    # Pass 2: fill up to 3 if group diversity left a slot open
    for item in evaluated:
        if len(promoted_top3) >= 3:
            break
        if item["decision"]:
            continue
        if item["best_score"] >= YOUTH_DEV_FLOOR_OUTFIELD:
            item["decision"] = "PROMOTE (SENIOR RESERVE - CARABAO/FA)"
            item["rationale"] = (
                f"Top-3 ready prospect (score {item['best_score']:.2f}); senior reserve & Carabao/FA starter "
                f"groomed behind {item['successor_to']}."
            )
            promoted_top3.append(item)

    # Classify the remaining youth players
    for item in evaluated:
        if item["decision"]:
            continue
        age = item["age"]
        sc = item["best_score"]
        if age >= 21 and sc < YOUTH_DEV_FLOOR_OUTFIELD:
            item["decision"] = "SELL / RELEASE"
            item["rationale"] = f"Age {age} with role score {sc:.2f} — below senior trajectory; cash in or release."
        elif age >= 19 and sc >= YOUTH_DEV_FLOOR_OUTFIELD:
            item["decision"] = "LOAN OUT (NEED MINUTES)"
            item["rationale"] = (
                f"Ready for senior football (age {age}, score {sc:.2f}) but blocked from top-3 reserve slots; "
                f"loan out for regular starts."
            )
        elif age <= 19 and sc >= 11.0:
            item["decision"] = "KEEP IN U19 (EMERGENCY ONLY)"
            item["rationale"] = (
                f"High-upside U19 (age {age}, score {sc:.2f}); keep in U19 for full training/matches — "
                f"call up ONLY if XI + Subs are unavailable."
            )
        else:
            item["decision"] = "SELL / RELEASE"
            item["rationale"] = f"Age {age} with low role score ({sc:.2f}); below development floor — sell/release instead of loaning."

    order = {
        "PROMOTE (SENIOR RESERVE - CARABAO/FA)": 0,
        "LOAN OUT (NEED MINUTES)": 1,
        "KEEP IN U19 (EMERGENCY ONLY)": 2,
        "SELL / RELEASE": 3,
    }
    evaluated.sort(key=lambda x: (order.get(x["decision"], 9), -x["readiness"]))

    return {
        "present": True,
        "promoted_top3": promoted_top3,
        "all_evaluated": evaluated,
    }


def render_youth_report(youth_analysis: dict[str, Any], youth_meta: dict[str, Any]) -> str:
    ts = utc_now_str()
    lines = [
        "# Report 2 — Youth Pathway Plan (Promote / U19 Emergency / Loan / Sell)",
        "",
        f"- **Generated:** {ts}",
        f"- **Source:** `data/exports/youth_squad.html` ({youth_meta.get('unique_rows', 0)} unique youth players)",
        "- **Club Reserve Policy:**",
        "  - **Top 3 `PROMOTE`** -> Added to senior squad as main reserves; **always start Carabao Cup & FA Cup** and rotate in when needed.",
        "  - **`KEEP IN U19`** -> Stay in U19 full-time; **only called up if XI + 9 Subs are unavailable** (no bloated senior reserve pool).",
        "  - **`LOAN OUT`** -> Blocked from top-3 senior reserve slots; loan out for guaranteed competitive minutes.",
        "  - **`SELL / RELEASE`** -> Aging out or below senior trajectory.",
        "",
    ]

    if not youth_analysis.get("present"):
        lines += [
            "## Status: Waiting for `data/exports/youth_squad.html`",
            "",
            "Drop your FM24 youth/U19/U21 HTML export at `data/exports/youth_squad.html` and re-run `python3 run_fm24.py` to populate this report automatically.",
            "",
        ]
        return "\n".join(lines)

    all_y = youth_analysis["all_evaluated"]
    counts = {
        k: sum(1 for x in all_y if x["decision"] == k)
        for k in (
            "PROMOTE (SENIOR RESERVE - CARABAO/FA)",
            "LOAN OUT (NEED MINUTES)",
            "KEEP IN U19 (EMERGENCY ONLY)",
            "SELL / RELEASE",
        )
    }
    lines += [
        f"- **Summary:** `PROMOTE`: {counts['PROMOTE (SENIOR RESERVE - CARABAO/FA)']} | "
        f"`LOAN OUT`: {counts['LOAN OUT (NEED MINUTES)']} | "
        f"`KEEP IN U19`: {counts['KEEP IN U19 (EMERGENCY ONLY)']} | "
        f"`SELL/RELEASE`: {counts['SELL / RELEASE']}",
        "",
        "## 1. Top 3 Senior Reserves (Carabao & FA Cup Starters)",
        "",
        "| # | Player | Age | Natural Pos | Best Fit & Role | Score | Groomed To Succeed | Delta vs XI |",
        "| :---: | :--- | :---: | :--- | :--- | :---: | :--- | :---: |",
    ]
    for i, y in enumerate(youth_analysis["promoted_top3"], 1):
        lines.append(
            f"| {i} | **{y['name']}** | {y['age'] or '-'} | `{y['pos']}` | "
            f"{y['best_form']} {y['best_slot']} `{y['best_role']}` | {y['best_score']:.2f} | "
            f"{y['successor_to']} | {y['delta_vs_xi']:+.2f} |"
        )

    lines += [
        "",
        "## 2. Full Youth Squad Action Table",
        "",
        "| Decision | Player | Age | Pos | Best Fit & Role | Score | Groomed For | Why |",
        "| :--- | :--- | :---: | :--- | :--- | :---: | :--- | :--- |",
    ]
    for y in all_y:
        lines.append(
            f"| **{y['decision']}** | **{y['name']}** | {y['age'] or '-'} | `{y['pos']}` | "
            f"{y['best_form']} {y['best_slot']} `{y['best_role']}` | {y['best_score']:.2f} | "
            f"{y['successor_to']} | {y['rationale']} |"
        )
    lines.append("")
    return "\n".join(lines)
