#!/usr/bin/env python3
"""
FM24 For All — Clean 2-Report Engine (v0.1.1)
=============================================
Inputs in `data/exports/`:
  1. current_squad.html    (REQUIRED)
  2. youth_squad.html      (OPTIONAL)
  3. scouted_players.html  (OPTIONAL)
  4. homegrown.csv         (OPTIONAL — Name,HomeGrown sidecar)

Outputs in `reports/` (EXACTLY 2 human reports + JSON snapshot):
  1. reports/01_FORMATIONS_AND_LINEUPS.md
  2. reports/02_TRANSFERS_SELL_AND_REPLACE.md
  3. reports/fm24_snapshot.json
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from fm24_engine.core import (
    build_strict_lineup,
    detect_season_window,
    evaluate_unregistered_players,
    load_homegrown_html,
    load_homegrown_values,
    load_html_rows,
    score_player,
    utc_now_str,
)
from fm24_engine.report_scouting import evaluate_scouted_targets
from fm24_engine.report_final_signoff import render_report_3_signoff
from fm24_engine.report_sortable_html import render_sortable_transfers_html
from fm24_engine.report_two_clean import render_report_1_formations, render_report_2_transfers
from fm24_engine.report_youth import evaluate_youth_squad


def strip_refs(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: strip_refs(v) for k, v in obj.items() if k != "player_ref"}
    if isinstance(obj, list):
        return [strip_refs(v) for v in obj]
    return obj


def write_hg_template(path: Path, senior: list[dict[str, Any]], youth: list[dict[str, Any]]) -> None:
    existing = load_homegrown_sidecar(path)
    seen: dict[str, str] = {}
    for p in senior + youth:
        seen[p["name"]] = existing.get(p["name"].lower(), "UNKNOWN")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["Name", "HomeGrown"])
        for name, status in sorted(seen.items()):
            writer.writerow([name, status])
    print(f"Wrote Homegrown template -> {path} ({len(seen)} players)")


def main() -> None:
    ap = argparse.ArgumentParser(description="FM24 For All — Generate the 2 clean Chairman & Coach reports")
    ap.add_argument("--squad", type=Path, default=Path("data/exports/current_squad.html"))
    ap.add_argument("--youth", type=Path, default=Path("data/exports/youth_squad.html"))
    ap.add_argument("--scouted", type=Path, default=Path("data/exports/scouted_players.html"))
    ap.add_argument("--homegrown", type=Path, default=Path("data/exports/homegrown.html"))
    ap.add_argument("--after", type=Path, default=Path("data/exports/a_current_squad.html"))
    ap.add_argument("--weights", type=Path, default=Path("scripts/v0.0.2/role_weights.json"))
    ap.add_argument("--tactics", type=Path, default=Path("scripts/v0.0.2/tactics_presets.json"))
    ap.add_argument("--out-dir", type=Path, default=Path("reports"))
    ap.add_argument("--window", choices=["auto", "winter", "summer"], default="auto")
    ap.add_argument("--vs", choices=["4-2-3-1", "4-3-3", "3-5-2", "4-4-2"], default=None, help="Highlight weekend counter tactic")
    ap.add_argument("--history", type=Path, default=Path("data/processed/history.json"), help="Run-to-run squad trend log")
    ap.add_argument("--max-youth-age", type=int, default=21, help="Max age for Carabao/FA youth reserves (default: 21)")
    ap.add_argument("--keep-old", action="store_true", help="Do not delete legacy 00-06/CHAIRMAN_BRIEFING files")
    args = ap.parse_args()

    if not args.squad.exists():
        raise SystemExit(
            f"ERROR: Required senior squad file not found: {args.squad}\n"
            "Export your FM24 senior squad view as HTML and save it to data/exports/current_squad.html"
        )

    weights_cfg = json.loads(args.weights.read_text(encoding="utf-8"))
    tactics_cfg = json.loads(args.tactics.read_text(encoding="utf-8"))
    hg_map, hg_due_map = load_homegrown_html(args.homegrown)
    hg_value_map = load_homegrown_values(args.homegrown)

    senior_rows, senior_meta = load_html_rows(args.squad)
    youth_rows, youth_meta = load_html_rows(args.youth)
    scout_rows, scout_meta = load_html_rows(args.scouted)

    senior_players = [score_player(r, weights_cfg, tactics_cfg, hg_map, "senior", hg_due_map=hg_due_map, hg_value_map=hg_value_map) for r in senior_rows]
    youth_players = [score_player(r, weights_cfg, tactics_cfg, hg_map, "youth", hg_due_map=hg_due_map, hg_value_map=hg_value_map) for r in youth_rows]
    scout_players = [score_player(r, weights_cfg, tactics_cfg, hg_map, "scouted", hg_due_map=hg_due_map) for r in scout_rows]


    lineups = {
        form: build_strict_lineup(senior_players, tactics_cfg, form)
        for form in tactics_cfg["formations"]
    }
    unregistered_eval = evaluate_unregistered_players(senior_players, lineups)
    youth_analysis = evaluate_youth_squad(youth_players, senior_players, lineups, max_youth_age=args.max_youth_age)
    scout_analysis = evaluate_scouted_targets(
        scout_players, senior_players, youth_analysis, lineups, weights_cfg
    )
    window_info = detect_season_window(senior_players, override=args.window)

    out = args.out_dir
    out.mkdir(parents=True, exist_ok=True)

    # Remove old cluttered report files so ONLY the 2 clean reports remain
    if not args.keep_old:
        legacy = [
            "00_executive_summary.md",
            "01_tactics_and_lineups.md",
            "02_youth_pathway.md",
            "03_scouting_comparison.md",
            "04_transfer_window_plan.md",
            "05_unregistered_reregister_note.md",
            "06_executive_master_playbook.md",
            "CHAIRMAN_BRIEFING.md",
        ]
        for fname in legacy:
            p = out / fname
            if p.exists():
                p.unlink()

    # Lightweight window-to-window diff tracker
    reg_p = [p for p in senior_players if p.get("inf", "").strip() != "Unr"]
    hgc_c = sum(1 for p in reg_p if p.get("hg_status") == "HGC")
    hgn_c = sum(1 for p in reg_p if p.get("hg_status") == "HGN")
    hg_tot = hgc_c + hgn_c if hg_map else None
    avg_age = round(sum(p["age"] for p in reg_p if p["age"] > 0) / max(1, sum(1 for p in reg_p if p["age"] > 0)), 1)
    avg_xis = {
        f: round(sum(x["score"] for x in d["xi"]) / max(1, len(d["xi"])), 2)
        for f, d in lineups.items()
    }
    avg_all_xi = round(sum(avg_xis.values()) / max(1, len(avg_xis)), 2)

    curr_entry = {
        "ts": utc_now_str(),
        "window": window_info["window"],
        "reg_count": len(reg_p),
        "hg_total": hg_tot,
        "avg_age": avg_age,
        "avg_xi_overall": avg_all_xi,
        "avg_xi": avg_xis,
    }
    hist: list[dict[str, Any]] = []
    if args.history.exists():
        try:
            hist = json.loads(args.history.read_text(encoding="utf-8"))
        except Exception:
            hist = []
    diff_line = ""
    if hist:
        prev = hist[-1]
        d_xi = avg_all_xi - prev.get("avg_xi_overall", avg_all_xi)
        d_age = avg_age - prev.get("avg_age", avg_age)
        hg_prev = prev.get("hg_total")
        hg_diff = f" | HG `{hg_prev}` -> `{hg_tot}`" if (hg_prev is not None and hg_tot is not None) else ""
        diff_line = f"Avg XI `{prev.get('avg_xi_overall', 0):.2f}` -> **`{avg_all_xi:.2f}`** (`{d_xi:+.2f}`) | Avg Age `{d_age:+.1f}`{hg_diff} *(vs {prev.get('ts', 'prev')})*"
    else:
        diff_line = f"Baseline recorded (Avg XI **`{avg_all_xi:.2f}`**, Avg Age `{avg_age}`)"

    hist.append(curr_entry)
    hist = hist[-30:]  # keep last 30 runs
    args.history.parent.mkdir(parents=True, exist_ok=True)
    args.history.write_text(json.dumps(hist, indent=2), encoding="utf-8")

    (out / "01_FORMATIONS_AND_LINEUPS.md").write_text(
        render_report_1_formations(
            senior_players, lineups, tactics_cfg, youth_analysis, unregistered_eval,
            bool(hg_map), vs_opp=args.vs, diff_line=diff_line
        ),
        encoding="utf-8",
    )
    (out / "02_TRANSFERS_SELL_AND_REPLACE.md").write_text(
        render_report_2_transfers(
            senior_players, lineups, window_info, youth_analysis, scout_analysis,
            unregistered_eval, weights_cfg, tactics_cfg, bool(hg_map)
        ),
        encoding="utf-8",
    )
    (out / "02_TRANSFERS_SORTABLE.html").write_text(
        render_sortable_transfers_html(
            senior_players, lineups, window_info, scout_analysis,
            unregistered_eval, bool(hg_map)
        ),
        encoding="utf-8",
    )

    after_report_path = None
    if args.after and args.after.exists():
        after_rows, _ = load_html_rows(args.after)
        if after_rows:
            after_players = [
                score_player(r, weights_cfg, tactics_cfg, hg_map, "senior", hg_due_map=hg_due_map, hg_value_map=hg_value_map)
                for r in after_rows
            ]
            after_lineups = {f: build_strict_lineup(after_players, tactics_cfg, f) for f in tactics_cfg["formations"]}
            after_report_path = out / "03_FINAL_SIGN_OFF.md"
            after_report_path.write_text(
                render_report_3_signoff(senior_players, after_players, lineups, after_lineups, bool(hg_map)),
                encoding="utf-8",
            )

    snapshot = {
        "generated_at": utc_now_str(),
        "window_info": window_info,
        "meta": {"senior": senior_meta, "youth": youth_meta, "scouted": scout_meta},
        "homegrown_loaded": bool(hg_map),
        "lineups": strip_refs(lineups),
        "youth_analysis": strip_refs(youth_analysis),
        "scout_analysis": strip_refs(scout_analysis),
        "unregistered_eval": strip_refs(unregistered_eval),
    }
    (out / "fm24_snapshot.json").write_text(json.dumps(snapshot, indent=2), encoding="utf-8")

    reg_n = sum(1 for p in senior_players if p.get("inf", "").strip() != "Unr")
    print("=" * 60)
    print(f"FM24 FOR ALL — {window_info['window']} | REGISTERED: {reg_n}/25")
    print("=" * 60)
    print(f"1. {out / '01_FORMATIONS_AND_LINEUPS.md'}")
    print(f"2. {out / '02_TRANSFERS_SELL_AND_REPLACE.md'}")
    print(f"3. {out / '02_TRANSFERS_SORTABLE.html'}  (click column headers to sort)")
    if after_report_path:
        print(f"4. {after_report_path}  (final pre-season sign-off)")
    print(f"   {diff_line}")


if __name__ == "__main__":
    main()
