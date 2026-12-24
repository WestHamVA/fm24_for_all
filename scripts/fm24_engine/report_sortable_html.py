"""Generate a sleek, offline, click-to-sort HTML table companion for Report 2."""
from __future__ import annotations

import html
import json
from typing import Any

from .core import contract_year, parse_transfer_value_m, utc_now_str


def _parse_iso_date(expires: str) -> str:
    """Convert FM24 M/D/YYYY or D/M/YYYY into sortable YYYY-MM-DD."""
    s = str(expires or "").strip()
    parts = s.split("/")
    if len(parts) == 3 and all(p.isdigit() for p in parts):
        a, b, y = int(parts[0]), int(parts[1]), int(parts[2])
        if a > 12:
            d, m = a, b
        else:
            m, d = a, b
        return f"{y:04d}-{m:02d}-{d:02d}"
    yr = contract_year(s)
    return f"{yr:04d}-06-30" if yr else "9999-12-31"


def build_sortable_rows(
    senior_players: list[dict[str, Any]],
    lineups: dict[str, dict[str, Any]],
    window_info: dict[str, Any],
    scout_analysis: dict[str, Any],
    unr_eval: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    mode = window_info["window"]
    save_year = window_info["inferred_year"]

    xi_by_name: dict[str, list[str]] = {}
    for form_name, data in lineups.items():
        for x in data.get("xi", []):
            xi_by_name.setdefault(x["name"], []).append(f"{form_name} {x['role']}")

    must_buy_by_incumbent = {
        r["best_fit"]["incumbent"]: r
        for r in scout_analysis.get("recommendations", [])
        if r.get("verdict") == "MUST BUY" and r.get("best_fit") and r["best_fit"]["delta"] >= 0.50
    }

    action_rank = {
        "SELL & REPLACE": 1,
        "SELL / RELEASE": 2,
        "LOAN OUT (YOUTH DEV)": 3,
        "LOAN OUT (1-YR SURPLUS)": 4,
        "KEEP & RENEW": 5,
        "KEEP (XI / DEPTH)": 6,
    }

    season_reset = bool(senior_players) and all(p['mins'] == 0 for p in senior_players)
    rows: list[dict[str, Any]] = []
    for p in senior_players:
        name = p["name"]
        inf = (p.get("inf") or "").strip()
        age = p["age"]
        mins = p["mins"]
        expires = p.get("expires") or "UNKNOWN"
        exp_yr = contract_year(expires)
        yrs_left = (exp_yr - save_year) if exp_yr is not None else None
        is_xi = name in xi_by_name
        sc = p["gk_score"] if p["is_gk"] else p["best_nat_score"]
        val_str = p.get("value") or "-"
        val_m = p.get("value_m")
        hg = p.get("hg_status") or "UNKNOWN"

        youth_dev_floor = 12.0 if p["is_gk"] else 12.2
        surplus_keep_floor = 13.2 if p["is_gk"] else 13.8
        is_low_value_expiring = (
            yrs_left is not None and yrs_left <= 1 and val_m is not None and val_m < 3.0
        )

        action = "KEEP (XI / DEPTH)"
        bucket = "KEEP"
        why = "Protected Best XI starter" if is_xi else "Squad depth / monitor"

        # 1. Useful Loan Out
        if not is_xi and inf not in ("Lst", "Unh") and not is_low_value_expiring:
            loa_note = " · Already ON LOAN (Loa)" if inf == "Loa" else ""
            if age <= 21 and (season_reset or mins < 500) and best_ge(sc, youth_dev_floor):
                action = "LOAN OUT (YOUTH DEV)"
                bucket = "LOAN"
                cn = f"RENEW FIRST ({yrs_left} yr left)" if (yrs_left is not None and yrs_left <= 1) else f"Contract OK ({yrs_left} yrs left)"
                why = f"Promising youth (score {sc:.2f}) — needs minutes. {cn}{loa_note}"
                rows.append(_pack(p, action, bucket, why, xi_by_name, exp_yr, yrs_left, sc, val_str, val_m, hg, action_rank))
                continue
            if (not season_reset and mins == 0) and 22 <= age <= 28 and best_ge(sc, surplus_keep_floor) and (yrs_left is None or yrs_left >= 2):
                action = "LOAN OUT (1-YR SURPLUS)"
                bucket = "LOAN"
                why = f"Good surplus (score {sc:.2f}, {yrs_left} yrs left) — loan 1 yr & return{loa_note}"
                rows.append(_pack(p, action, bucket, why, xi_by_name, exp_yr, yrs_left, sc, val_str, val_m, hg, action_rank))
                continue

        # 2. Best XI checks
        if is_xi:
            mb = must_buy_by_incumbent.get(name)
            if inf == "Lst":
                action, bucket, why = "SELL & REPLACE", "SELL", "Transfer-listed (Lst)"
            elif inf == "Unh":
                action, bucket, why = "SELL & REPLACE", "SELL", "Unhappy (Unh) — wants out"
            elif mb:
                action, bucket, why = "SELL & REPLACE", "SELL", f"MUST BUY upgrade: {mb['name']} ({mb['best_fit']['delta']:+.2f})"
            elif age >= 33 and mode == "SUMMER" and not (age == 33 and yrs_left is not None and yrs_left <= 1 and sc >= 14.0):
                action, bucket, why = "SELL & REPLACE", "SELL", f"Age {age} starter — Summer succession"
            elif yrs_left is not None and yrs_left <= 2:
                action, bucket = "KEEP & RENEW", "RENEW"
                why = f"URGENT: expiring starter ({expires})" if yrs_left <= 1 else f"Plan renewal ({expires})"
        else:
            if inf == "Unr":
                uv = next((u for u in unr_eval if u["name"] == name), None)
                if uv and uv["verdict"] != "LEAVE UNREGISTERED (LOAN/SELL)":
                    action, bucket, why = "KEEP (XI / DEPTH)", "KEEP", f"Re-register candidate ({uv['verdict']})"
                elif is_low_value_expiring:
                    action, bucket, why = "SELL / RELEASE", "SELL", f"Expiring ({expires}) & low value ({val_str}) — let expire / sell"
                else:
                    action, bucket, why = "SELL / RELEASE", "SELL", "Unregistered (Unr) & behind current XI"
            elif inf == "Lst":
                action, bucket, why = "SELL / RELEASE", "SELL", "Transfer-listed (Lst)"
            elif inf == "Unh":
                action, bucket, why = "SELL / RELEASE", "SELL", "Unhappy (Unh) bench/reserve player"
            elif is_low_value_expiring:
                action, bucket, why = "SELL / RELEASE", "SELL", f"Expiring ({expires}, {yrs_left} yr left) & low value ({val_str}) — do NOT renew to loan"
            elif age <= 21 and sc < youth_dev_floor:
                action, bucket, why = "SELL / RELEASE", "SELL", f"Age {age} with 0 mins & below dev floor ({sc:.2f})"
            elif (not season_reset and mins == 0) and age >= 22:
                if yrs_left is not None and yrs_left <= 1 and sc >= surplus_keep_floor:
                    action, bucket, why = "SELL / RELEASE", "SELL", f"0 mins & only {yrs_left} yr left ({expires}) — sell instead of losing free"
                else:
                    action, bucket, why = "SELL / RELEASE", "SELL", f"Age {age} with 0 mins logged — dead squad slot"
            elif sc < 13.8 and not p["is_gk"]:
                action, bucket, why = "SELL / RELEASE", "SELL", f"Below squad standard ({sc:.2f})"
            elif age >= 33 and mode == "SUMMER" and not (age == 33 and yrs_left is not None and yrs_left <= 1 and sc >= 14.0):
                action, bucket, why = "SELL / RELEASE", "SELL", f"Aging bench/reserve player (Age {age}) in Summer rebuild"
            elif exp_yr is not None and exp_yr <= save_year + 1 and sc < 14.3 and mode == "SUMMER":
                action, bucket, why = "SELL / RELEASE", "SELL", f"Expiring contract ({expires}) & replaceable"

        rows.append(_pack(p, action, bucket, why, xi_by_name, exp_yr, yrs_left, sc, val_str, val_m, hg, action_rank))

    for r in scout_analysis.get("recommendations", []):
        bf = r.get("best_fit") or {}
        val_str = r.get("value") or "-"
        val_m = parse_transfer_value_m(val_str)
        sc = float(bf["scout_score"]) if bf.get("scout_score") is not None else 0.0
        delta_txt = f" ({bf['delta']:+.2f} vs {bf['incumbent']})" if bf and bf.get("delta") is not None else ""
        fit_txt = f"{bf.get('formation','')} {bf.get('slot','')} {bf.get('role','')}{delta_txt}".strip() if bf else ""
        rows.append({
            "name": r["name"],
            "action": f"SCOUT: {r['verdict']}",
            "action_rank": 7,
            "bucket": "SCOUT",
            "hg": r.get("hg_status") or "NONE",
            "pos": r.get("pos") or "",
            "age": r.get("age") or 0,
            "mins": r.get("mins") or 0,
            "inf": "SCOUT",
            "on_loan": False,
            "expires": r.get("club") or "-",
            "expires_iso": "9999-12-30",
            "yrs_left": None,
            "value": val_str,
            "value_m": -1.0 if val_m is None else float(val_m),
            "score": round(sc, 2),
            "xi_count": 0,
            "xi_roles": fit_txt,
            "why": f"{fit_txt} — {r.get('rationale', '')}".strip(" —"),
        })

    rows.sort(key=lambda r: (r["action_rank"], r["expires_iso"], -r["score"]))
    return rows


def best_ge(val: float, floor: float) -> bool:
    return val >= floor


def _pack(p, action, bucket, why, xi_by_name, exp_yr, yrs_left, sc, val_str, val_m, hg, action_rank) -> dict[str, Any]:
    inf = (p.get("inf") or "").strip()
    expires = p.get("expires") or "UNKNOWN"
    return {
        "name": p["name"],
        "action": action,
        "action_rank": action_rank.get(action, 9),
        "bucket": bucket,
        "hg": hg,
        "pos": p.get("position") or "",
        "age": p["age"],
        "mins": p["mins"],
        "inf": inf or "-",
        "on_loan": inf == "Loa",
        "expires": expires,
        "expires_iso": _parse_iso_date(expires),
        "yrs_left": yrs_left,
        "value": val_str,
        "value_m": -1.0 if val_m is None else float(val_m),
        "score": round(float(sc), 2),
        "xi_count": len(xi_by_name.get(p["name"], [])),
        "xi_roles": ", ".join(xi_by_name.get(p["name"], [])),
        "why": why,
    }


def render_sortable_transfers_html(
    senior_players: list[dict[str, Any]],
    lineups: dict[str, dict[str, Any]],
    window_info: dict[str, Any],
    scout_analysis: dict[str, Any],
    unr_eval: list[dict[str, Any]],
    hg_loaded: bool,
) -> str:
    rows = build_sortable_rows(senior_players, lineups, window_info, scout_analysis, unr_eval)
    reg_players = [p for p in senior_players if (p.get("inf") or "").strip() != "Unr"]
    hgc_n = sum(1 for p in reg_players if p.get("hg_status") == "HGC")
    hgn_n = sum(1 for p in reg_players if p.get("hg_status") == "HGN")
    hg_tot = hgc_n + hgn_n
    c_sell = sum(1 for r in rows if r["bucket"] == "SELL")
    c_loan = sum(1 for r in rows if r["bucket"] == "LOAN")
    c_renew = sum(1 for r in rows if r["bucket"] == "RENEW")
    c_keep = sum(1 for r in rows if r["bucket"] == "KEEP")
    c_scout = sum(1 for r in rows if r["bucket"] == "SCOUT")
    sq_rows = [r for r in rows if r["bucket"] != "SCOUT"]
    cap_22_now = sum(1 for r in sq_rows if r["age"] >= 22)
    u21_free_n = sum(1 for r in sq_rows if r["age"] <= 21)
    keep_22_rows = [r for r in sq_rows if r["age"] >= 22 and r["bucket"] in ("KEEP", "RENEW")]
    cap_22_after = len(keep_22_rows)
    hgc_after = sum(1 for r in keep_22_rows if r["hg"] == "HGC")
    hgn_after = sum(1 for r in keep_22_rows if r["hg"] == "HGN")
    ts = utc_now_str()
    hg_kpi = f"{hgc_after}/4 HGC · {hgc_after + hgn_after}/8 HG" if hg_loaded else "No homegrown.html"
    data_json = json.dumps(rows, ensure_ascii=False).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FM24 Sortable Squad & Transfers</title>
<style>
  :root {{
    --bg: #0f1419; --card: #161d24; --line: #27323d; --text: #e6edf3;
    --muted: #8b9bb0; --accent: #58a6ff; --sell: #f85149; --loan: #d29922;
    --renew: #a371f7; --keep: #3fb950; --scout: #39c5cf;
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
          background: var(--bg); color: var(--text); padding: 18px; }}
  h1 {{ margin: 0 0 6px; font-size: 20px; }}
  .sub {{ color: var(--muted); font-size: 13px; margin-bottom: 14px; }}
  .kpis {{ display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px; }}
  .kpi {{ background: var(--card); border: 1px solid var(--line); border-radius: 8px;
          padding: 8px 12px; font-size: 12px; }}
  .kpi strong {{ display: block; font-size: 15px; margin-top: 2px; }}
  .controls {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 12px; }}
  .btn {{ background: var(--card); color: var(--text); border: 1px solid var(--line);
          border-radius: 999px; padding: 6px 12px; font-size: 12px; cursor: pointer; }}
  .btn:hover {{ border-color: var(--accent); }}
  .btn.active {{ background: var(--accent); color: #08111b; border-color: var(--accent); font-weight: 600; }}
  input[type=search] {{ background: var(--card); color: var(--text); border: 1px solid var(--line);
                        border-radius: 8px; padding: 6px 10px; font-size: 13px; min-width: 220px; margin-left: auto; }}
  .wrap {{ overflow-x: auto; background: var(--card); border: 1px solid var(--line); border-radius: 10px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 12.5px; }}
  th, td {{ padding: 9px 10px; border-bottom: 1px solid var(--line); text-align: left; white-space: nowrap; }}
  th {{ position: sticky; top: 0; background: #1c252e; cursor: pointer; user-select: none; color: #c9d6e3; font-weight: 600; }}
  th:hover {{ color: var(--accent); }}
  th .arr {{ opacity: .45; margin-left: 4px; font-size: 10px; }}
  th.sorted .arr {{ opacity: 1; color: var(--accent); }}
  tr:hover td {{ background: rgba(88,166,255,.06); }}
  td.why {{ white-space: normal; min-width: 240px; color: #cbd5e1; }}
  td.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  .badge {{ display: inline-block; padding: 2px 7px; border-radius: 999px; font-size: 11px; font-weight: 600; }}
  .b-SELL {{ background: rgba(248,81,73,.16); color: #ff8b85; border: 1px solid rgba(248,81,73,.35); }}
  .b-LOAN {{ background: rgba(210,153,34,.18); color: #f2c94c; border: 1px solid rgba(210,153,34,.4); }}
  .b-RENEW {{ background: rgba(163,113,247,.18); color: #d2b6ff; border: 1px solid rgba(163,113,247,.4); }}
  .b-KEEP {{ background: rgba(63,185,80,.15); color: #7ee787; border: 1px solid rgba(63,185,80,.35); }}
  .b-SCOUT {{ background: rgba(57,197,207,.16); color: #56d4dd; border: 1px solid rgba(57,197,207,.4); }}
  .tag {{ font-size: 11px; padding: 1px 6px; border-radius: 4px; background: #24303c; color: #c9d6e3; }}
  .tag-hg {{ background: rgba(63,185,80,.18); color: #8ff099; }}
  .tag-loa {{ background: rgba(210,153,34,.2); color: #f5d061; margin-left: 4px; }}
  .tag-exp {{ background: rgba(248,81,73,.2); color: #ff9c97; }}
  .muted {{ color: var(--muted); }}
</style>
</head>
<body>
  <h1>FM24 Sortable Squad &amp; Transfers</h1>
  <div class="sub">Generated {html.escape(ts)} · Window: <strong>{html.escape(window_info['window'])}</strong> · Click any column header to sort</div>
  <div class="kpis">
    <div class="kpi">22+ Cap (U21 Free: {u21_free_n})<strong>{cap_22_now}/25 &rarr; {cap_22_after}/25</strong></div>
    <div class="kpi">HG After Sells<strong>{html.escape(hg_kpi)}</strong></div>
    <div class="kpi">Sell / Release<strong style="color:var(--sell)">{c_sell}</strong></div>
    <div class="kpi">Loan Out<strong style="color:var(--loan)">{c_loan}</strong></div>
    <div class="kpi">Keep &amp; Renew<strong style="color:var(--renew)">{c_renew}</strong></div>
    <div class="kpi">Keep / Depth<strong style="color:var(--keep)">{c_keep}</strong></div>
    <div class="kpi">Scouted Targets<strong style="color:var(--scout)">{c_scout}</strong></div>
  </div>
  <div class="controls">
    <button class="btn active" data-filter="ALL">All ({len(rows)})</button>
    <button class="btn" data-filter="SELL">Sell ({c_sell})</button>
    <button class="btn" data-filter="LOAN">Loan Out ({c_loan})</button>
    <button class="btn" data-filter="RENEW">Keep &amp; Renew ({c_renew})</button>
    <button class="btn" data-filter="KEEP">Keep / XI ({c_keep})</button>
    <button class="btn" data-filter="SCOUT">Scouted ({c_scout})</button>
    <button class="btn" data-filter="ONLOAN">Already On Loan</button>
    <button class="btn" data-filter="HG">HGC / HGN</button>
    <button class="btn" data-filter="EXP1">Expiring &le;1 yr</button>
    <input id="q" type="search" placeholder="Search player, position, note...">
  </div>
  <div class="wrap">
    <table id="tbl">
      <thead>
        <tr>
          <th data-k="action_rank" data-t="num">Action<span class="arr">▲</span></th>
          <th data-k="name" data-t="str">Player<span class="arr">▲</span></th>
          <th data-k="hg" data-t="str">HG<span class="arr">▲</span></th>
          <th data-k="pos" data-t="str">Pos<span class="arr">▲</span></th>
          <th data-k="age" data-t="num">Age<span class="arr">▲</span></th>
          <th data-k="mins" data-t="num">Mins<span class="arr">▲</span></th>
          <th data-k="inf" data-t="str">Inf<span class="arr">▲</span></th>
          <th data-k="expires_iso" data-t="str">Expires<span class="arr">▲</span></th>
          <th data-k="yrs_left" data-t="num">Yrs Left<span class="arr">▲</span></th>
          <th data-k="value_m" data-t="num">Value<span class="arr">▲</span></th>
          <th data-k="score" data-t="num">Score<span class="arr">▲</span></th>
          <th data-k="xi_count" data-t="num">XI Spots<span class="arr">▲</span></th>
          <th data-k="why" data-t="str">Why / Notes<span class="arr">▲</span></th>
        </tr>
      </thead>
      <tbody></tbody>
    </table>
  </div>
<script>
const ROWS = {data_json};
let filterMode = "ALL", query = "", sortKey = "action_rank", sortDir = 1;
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}}[c]));

function matchFilter(r) {{
  if (filterMode === "SELL" && r.bucket !== "SELL") return false;
  if (filterMode === "LOAN" && r.bucket !== "LOAN") return false;
  if (filterMode === "RENEW" && r.bucket !== "RENEW") return false;
  if (filterMode === "KEEP" && r.bucket !== "KEEP") return false;
  if (filterMode === "SCOUT" && r.bucket !== "SCOUT") return false;
  if (filterMode === "ONLOAN" && !r.on_loan) return false;
  if (filterMode === "HG" && !(r.hg === "HGC" || r.hg === "HGN")) return false;
  if (filterMode === "EXP1" && !(r.yrs_left !== null && r.yrs_left <= 1)) return false;
  if (query) {{
    const blob = (r.name + " " + r.pos + " " + r.action + " " + r.hg + " " + r.why + " " + r.xi_roles).toLowerCase();
    if (!blob.includes(query)) return false;
  }}
  return true;
}}

function render() {{
  const filtered = ROWS.filter(matchFilter).sort((a, b) => {{
    let va = a[sortKey], vb = b[sortKey];
    if (va === null || va === undefined) va = sortDir > 0 ? 9999 : -9999;
    if (vb === null || vb === undefined) vb = sortDir > 0 ? 9999 : -9999;
    if (typeof va === "number" && typeof vb === "number") return (va - vb) * sortDir || (b.score - a.score);
    return String(va).localeCompare(String(vb)) * sortDir || (b.score - a.score);
  }});
  const tb = document.querySelector("#tbl tbody");
  tb.innerHTML = filtered.map(r => {{
    const hgHtml = (r.hg === "HGC" || r.hg === "HGN") ? `<span class="tag tag-hg">${{esc(r.hg)}}</span>` : `<span class="muted">${{esc(r.hg)}}</span>`;
    const loaHtml = r.on_loan ? `<span class="tag tag-loa">ON LOAN</span>` : "";
    const ylHtml = r.yrs_left === null ? "-" : (r.yrs_left <= 1 ? `<span class="tag tag-exp">${{r.yrs_left}}</span>` : r.yrs_left);
    const xiHtml = r.xi_count ? `<span title="${{esc(r.xi_roles)}}">${{r.xi_count}}</span>` : `<span class="muted">0</span>`;
    return `<tr>
      <td><span class="badge b-${{esc(r.bucket)}}">${{esc(r.action)}}</span></td>
      <td><strong>${{esc(r.name)}}</strong>${{loaHtml}}</td>
      <td>${{hgHtml}}</td>
      <td><code>${{esc(r.pos)}}</code></td>
      <td class="num">${{r.age}}</td>
      <td class="num">${{r.mins.toLocaleString()}}</td>
      <td><code>${{esc(r.inf)}}</code></td>
      <td><code>${{esc(r.expires)}}</code></td>
      <td class="num">${{ylHtml}}</td>
      <td class="num">${{esc(r.value)}}</td>
      <td class="num"><strong>${{r.score.toFixed(2)}}</strong></td>
      <td class="num">${{xiHtml}}</td>
      <td class="why">${{esc(r.why)}}</td>
    </tr>`;
  }}).join("");

  document.querySelectorAll("#tbl th").forEach(th => {{
    const isS = th.dataset.k === sortKey;
    th.classList.toggle("sorted", isS);
    th.querySelector(".arr").textContent = isS ? (sortDir > 0 ? "▲" : "▼") : "▲";
  }});
}}

document.querySelectorAll("#tbl th").forEach(th => {{
  th.addEventListener("click", () => {{
    const k = th.dataset.k;
    if (sortKey === k) sortDir *= -1;
    else {{ sortKey = k; sortDir = (k === "score" || k === "value_m" || k === "mins" || k === "xi_count") ? -1 : 1; }}
    render();
  }});
}});
document.querySelectorAll(".btn").forEach(b => {{
  b.addEventListener("click", () => {{
    document.querySelectorAll(".btn").forEach(x => x.classList.remove("active"));
    b.classList.add("active");
    filterMode = b.dataset.filter;
    render();
  }});
}});
document.getElementById("q").addEventListener("input", e => {{
  query = e.target.value.trim().toLowerCase();
  render();
}});
render();
</script>
</body>
</html>
"""
