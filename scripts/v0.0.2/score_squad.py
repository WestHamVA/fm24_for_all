from __future__ import annotations

import argparse
import json
import re
from html.parser import HTMLParser
from pathlib import Path


class FMTableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.in_cell = False
        self.buf: list[str] = []
        self.rows: list[list[str]] = []
        self.curr: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("th", "td"):
            self.in_cell = True
            self.buf = []

    def handle_endtag(self, tag: str) -> None:
        if tag in ("th", "td") and self.in_cell:
            self.curr.append("".join(self.buf).strip())
            self.in_cell = False
        elif tag == "tr" and self.curr:
            self.rows.append(self.curr)
            self.curr = []

    def handle_data(self, data: str) -> None:
        if self.in_cell:
            self.buf.append(data)


def parse_num(val: str) -> float:
    cleaned = val.replace(",", "").replace("%", "").strip()
    if cleaned in ("", "-"):
        return 0.0
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def load_html_players(paths: list[Path]) -> list[dict[str, str]]:
    merged: dict[str, dict[str, str]] = {}
    for path in paths:
        parser = FMTableParser()
        parser.feed(path.read_text(encoding="utf-8", errors="replace"))
        if not parser.rows:
            continue
        headers = parser.rows[0]
        for raw in parser.rows[1:]:
            if len(raw) != len(headers):
                continue
            row = dict(zip(headers, raw))
            name = row.get("Name", "").strip()
            if not name:
                continue
            key = f"{name.lower()}|{row.get('Division', '').strip().lower()}"
            prev = merged.get(key)
            if prev is None or parse_num(row.get("Mins", "")) >= parse_num(prev.get("Mins", "")):
                merged[key] = row
    return list(merged.values())


def pos_groups(pos_str: str) -> set[str]:
    tokens = set(re.findall(r"GK|D|WB|DM|M|AM|ST", pos_str))
    groups: set[str] = set()
    if "GK" in tokens:
        groups.add("GK")
    if "D" in tokens:
        groups.add("CB")
        if "R" in pos_str or "L" in pos_str:
            groups.add("FB_WB")
    if "WB" in tokens:
        groups.add("FB_WB")
    if "DM" in tokens or "M" in tokens:
        groups.add("MID")
    if "AM" in tokens:
        groups.add("ATT_MID_WING")
    if "ST" in tokens:
        groups.add("ST")
    return groups


def score_role(player: dict[str, str], weights: dict[str, float]) -> float:
    total_w = sum(weights.values()) or 1.0
    weighted = sum(parse_num(player.get(attr, "0")) * w for attr, w in weights.items())
    return round(weighted / total_w, 2)


def main() -> None:
    parser = argparse.ArgumentParser(description="FM24 v0.0.2 HTML squad & shortlist scorer")
    parser.add_argument("html_files", nargs="+", type=Path)
    parser.add_argument("--weights", type=Path, default=Path("scripts/v0.0.2/role_weights.json"))
    parser.add_argument("--out", type=Path, default=Path("data/processed/scores_v0_0_2.json"))
    args = parser.parse_args()

    cfg = json.loads(args.weights.read_text(encoding="utf-8"))
    players = load_html_players(args.html_files)
    scored = []

    for p in players:
        mins = parse_num(p.get("Mins", ""))
        mins_factor = min(1.0, 0.85 + 0.15 * (mins / 1500.0)) if mins > 0 else 0.85
        inf_pen = cfg["inf_penalties"].get(p.get("Inf", "").strip(), 0.0)

        f_4231 = {r: score_role(p, w) for r, w in cfg["formations"]["4-2-3-1"].items()}
        f_352 = {r: score_role(p, w) for r, w in cfg["formations"]["3-5-2"].items()}
        f_433 = {r: score_role(p, w) for r, w in cfg["formations"]["4-3-3"].items()}

        best_4231 = max(f_4231.values())
        best_352 = max(f_352.values())
        best_433 = max(f_433.values())
        composite = round(((best_4231 + best_352 + best_433) / 3.0) * mins_factor + inf_pen, 2)

        groups = sorted(pos_groups(p.get("Position", "")))
        is_joker = len(groups) >= cfg["joker_bonus"]["min_groups_covered"]
        if is_joker:
            composite = round(composite + cfg["joker_bonus"]["bonus_points"], 2)

        scored.append({
            "name": p["Name"],
            "age": p.get("Age", ""),
            "club": p.get("Club", ""),
            "division": p.get("Division", ""),
            "position": p.get("Position", ""),
            "mins": mins,
            "inf": p.get("Inf", ""),
            "groups": groups,
            "is_joker": is_joker,
            "best_4231": best_4231,
            "best_352": best_352,
            "best_433": best_433,
            "composite": composite,
        })

    scored.sort(key=lambda x: x["composite"], reverse=True)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps({"version": "0.0.2", "count": len(scored), "players": scored}, indent=2), encoding="utf-8")
    print(f"Scored {len(scored)} unique players -> {args.out}")


if __name__ == "__main__":
    main()
