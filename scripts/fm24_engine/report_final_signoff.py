"""Generate Report 3: Final Pre-Season Sign-Off comparing current_squad.html vs a_current_squad.html."""
from __future__ import annotations

from typing import Any

from .core import contract_year, utc_now_str


def assign_playing_time(p: dict[str, Any], xi_count: int, season_reset: bool = False) -> str:
    """Suggest safe FM24 Agreed Playing Time tier (ignores mins when season just reset to 0)."""
    inf = (p.get("inf") or "").strip()
    age = p["age"]
    mins = p["mins"]
    sc = p["gk_score"] if p["is_gk"] else p["best_nat_score"]
    if p["is_gk"]:
        if xi_count >= 3 or (not season_reset and mins >= 2500):
            return "Star Player" if xi_count == 4 else "Important Player"
        return "Backup" if sc >= 13.5 else "Surplus to Requirements"
    if inf in ("Lst", "Unh"):
        return "Surplus / Check Morale"
    if age <= 21:
        return "Breakthrough Prospect" if (xi_count >= 1 or sc >= 14.0) else "Future Prospect"
    if xi_count == 4 and (season_reset or mins >= 3000) and sc >= 15.1:
        return "Star Player"
    if xi_count >= 3 and (season_reset or mins >= 2500 or sc >= 15.0):
        return "Important Player"
    if xi_count >= 1 or (not season_reset and mins >= 3000):
        return "Regular Starter"
    if (not season_reset and mins >= 1200) or sc >= 14.3:
        return "Squad Player"
    if not season_reset and mins >= 500:
        return "Impact Sub"
    return "Fringe Player" if sc >= 13.8 else "Surplus to Requirements"


def render_report_3_signoff(
    before_players: list[dict[str, Any]],
    after_players: list[dict[str, Any]],
    before_lineups: dict[str, dict[str, Any]],
    after_lineups: dict[str, dict[str, Any]],
    hg_loaded: bool,
) -> str:
    ts = utc_now_str()
    b_map = {p["name"]: p for p in before_players}
    a_map = {p["name"]: p for p in after_players}

    departed = [p for n, p in b_map.items() if n not in a_map]
    arrived = [p for n, p in a_map.items() if n not in b_map]
    retained = [p for n, p in a_map.items() if n in b_map]

    a_22 = [p for p in after_players if p["age"] >= 22]
    a_u21 = [p for p in after_players if p["age"] <= 21]
    a_gks = [p for p in a_22 if p["is_gk"]]
    hgc_n = sum(1 for p in a_22 if p.get("hg_status") == "HGC")
    hgn_n = sum(1 for p in a_22 if p.get("hg_status") == "HGN")
    hg_tot = hgc_n + hgn_n

    cap_ok = len(a_22) <= 25
    gk_ok = 2 <= len(a_gks) <= 3
    hgc_ok = (hgc_n >= 4) if hg_loaded else None
    hg_tot_ok = (hg_tot >= 8) if hg_loaded else None

    def _badge(ok: bool | None, detail: str) -> str:
        if ok is None:
            return f"`UNKNOWN` — {detail}"
        return f"**`PASS`** ✅ — {detail}" if ok else f"**`FAIL`** ❌ — {detail}"

    def _xi_avg(d: dict[str, Any]) -> float:
        xi = d.get("xi", [])
        return round(sum(x.get("score", 0.0) for x in xi) / len(xi), 2) if xi else 0.0

    avg_b = sum(_xi_avg(d) for d in before_lineups.values()) / max(1, len(before_lineups))
    avg_a = sum(_xi_avg(d) for d in after_lineups.values()) / max(1, len(after_lineups))
    age_b = sum(p["age"] for p in before_players) / max(1, len(before_players))
    age_a = sum(p["age"] for p in after_players) / max(1, len(after_players))

    season_reset_after = bool(after_players) and all(p['mins'] == 0 for p in after_players)
    xi_counts_after: dict[str, int] = {}
    for data in after_lineups.values():
        for x in data.get("xi", []):
            xi_counts_after[x["name"]] = xi_counts_after.get(x["name"], 0) + 1

    lines = [
        "# Report 3 — Final Pre-Season Sign-Off (`a_current_squad.html`)",
        "",
        f"- **Generated:** {ts}",
        f"- **Squad Transition:** `{len(before_players)}` → **`{len(after_players)}`** players (`{len(departed)}` out, `{len(arrived)}` in, `{len(retained)}` kept)",
        f"- **Avg Best XI Score (All Formations):** `{avg_b:.2f}` → **`{avg_a:.2f}`** (`{avg_a - avg_b:+.2f}`)",
        f"- **Average Age:** `{age_b:.1f}` → **`{age_a:.1f}`** (`{age_a - age_b:+.1f}`)",
        "",
        "## 1. Registration & Compliance Checklist",
        "",
        "| Check | Status |",
        "| :--- | :--- |",
        f"| **25-Man Cap (`22+` Only, U21s Free)** | {_badge(cap_ok, f'`{len(a_22)} / 25` senior slots used + `{len(a_u21)}` U21 free')} |",
        f"| **Goalkeepers (`22+`)** | {_badge(gk_ok, f'`{len(a_gks)}` senior GK(s) (target: 2–3)')} |",
        f"| **Homegrown — Club (`4+ HGC`)** | {_badge(hgc_ok, f'`{hgc_n} / 4 HGC`' if hg_loaded else 'add `data/exports/homegrown.html`')} |",
        f"| **Homegrown — Total (`8+ HG = HGC+HGN`)** | {_badge(hg_tot_ok, f'`{hg_tot} / 8 HG` ({hgc_n} HGC + {hgn_n} HGN)' if hg_loaded else 'add `data/exports/homegrown.html`')} |",
        "",
        "## 2. Formation Strength (Before → After)",
        "",
        "| Formation | Before XI Avg | After XI Avg | Change |",
        "| :--- | :---: | :---: | :---: |",
    ]
    for form_name in after_lineups:
        sb = _xi_avg(before_lineups.get(form_name, {}))
        sa = _xi_avg(after_lineups[form_name])
        lines.append(f"| **{form_name}** | {sb:.2f} | **{sa:.2f}** | `{sa - sb:+.2f}` |")

    lines += ["", "## 3. Departures Confirmed (No Longer in `a_current_squad.html`)"]
    if departed:
        lines += [
            "",
            "| Player | Age | Pos | HG | Score |",
            "| :--- | :---: | :--- | :---: | :---: |",
        ]
        for p in sorted(departed, key=lambda x: -(x["gk_score"] if x["is_gk"] else x["best_nat_score"])):
            sc = p["gk_score"] if p["is_gk"] else p["best_nat_score"]
            lines.append(f"| **{p['name']}** | {p['age']} | `{p['position']}` | `{p.get('hg_status', '-')}` | {sc:.2f} |")
    else:
        lines.append("\n*No departures detected between `current_squad.html` and `a_current_squad.html`.*")

    lines += ["", "## 4. New Arrivals / Returns (Added in `a_current_squad.html`)"]
    if arrived:
        lines += [
            "",
            "| Player | Age | Pos | HG | Value | Score | Suggested Playing Time |",
            "| :--- | :---: | :--- | :---: | :---: | :---: | :--- |",
        ]
        for p in sorted(arrived, key=lambda x: -(x["gk_score"] if x["is_gk"] else x["best_nat_score"])):
            sc = p["gk_score"] if p["is_gk"] else p["best_nat_score"]
            pt = assign_playing_time(p, xi_counts_after.get(p["name"], 0), season_reset=season_reset_after)
            lines.append(
                f"| **{p['name']}** | {p['age']} | `{p['position']}` | `{p.get('hg_status', '-')}` | `{p.get('value') or '-'}` | {sc:.2f} | **{pt}** |"
            )
    else:
        lines.append("\n*No new players added in `a_current_squad.html`.*")

    lines += [
        "",
        "## 5. Final Squad — Suggested Agreed Playing Time (Click-Through Guide)",
        "",
        "| Player | Cap Slot | HG | Age | XI Spots | Score | Expires | Suggested Tier |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |",
    ]
    for p in sorted(after_players, key=lambda x: (-xi_counts_after.get(x["name"], 0), -(x["gk_score"] if x["is_gk"] else x["best_nat_score"]))):
        sc = p["gk_score"] if p["is_gk"] else p["best_nat_score"]
        slot_s = "`22+`" if p["age"] >= 22 else "`U21`"
        xc = xi_counts_after.get(p["name"], 0)
        pt = assign_playing_time(p, xc, season_reset=season_reset_after)
        lines.append(
            f"| **{p['name']}** | {slot_s} | `{p.get('hg_status', '-')}` | {p['age']} | `{xc}` | {sc:.2f} | `{p['expires']}` | **{pt}** |"
        )

    lines.append("")
    return "\n".join(lines)
