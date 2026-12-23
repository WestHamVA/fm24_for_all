from __future__ import annotations

import json
import re
from datetime import datetime, timezone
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
    cleaned = str(val).replace(",", "").replace("%", "").strip()
    if cleaned in ("", "-"):
        return 0.0
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def fixed_pos_groups(pos_str: str) -> set[str]:
    groups: set[str] = set()
    if re.search(r"\bGK\b", pos_str):
        groups.add("GK")
    if re.search(r"\bD\s*\([^)]*C|\bD\s*\(C\)", pos_str):
        groups.add("CB")
    if re.search(r"\bWB\b|\bD\s*\([^)]*[RL]", pos_str):
        groups.add("FB_WB")
    if re.search(r"\bDM\b|\bM\s*\(", pos_str) or "M/" in pos_str:
        groups.add("MID")
    if "AM" in pos_str:
        groups.add("ATT_MID_WING")
    if "ST" in pos_str:
        groups.add("ST")
    return groups


def gk_score_fn(player: dict[str, str]) -> float:
    return round(
        (
            parse_num(player.get("Ref", "0")) * 1.5
            + parse_num(player.get("Han", "0")) * 1.3
            + parse_num(player.get("Aer", "0")) * 1.4
            + parse_num(player.get("Cmd", "0")) * 1.3
            + parse_num(player.get("1v1", "0")) * 1.4
            + parse_num(player.get("Com", "0")) * 1.2
            + parse_num(player.get("Kic", "0")) * 1.1
        )
        / 9.0,
        2,
    )


def score_role(player: dict[str, str], weights: dict[str, float]) -> float:
    total_w = sum(weights.values()) or 1.0
    return round(sum(parse_num(player.get(a, "0")) * w for a, w in weights.items()) / total_w, 2)


FORMATION_SLOTS = {
    "4-2-3-1": [
        ("GK", "gk", "GK"), ("DL", "4-2-3-1", "FB"), ("DCL", "4-2-3-1", "CB"),
        ("DCR", "4-2-3-1", "CB"), ("DR", "4-2-3-1", "FB"), ("DML", "4-2-3-1", "PIVOT"),
        ("DMR", "4-2-3-1", "PIVOT"), ("AML", "4-2-3-1", "WINGER"), ("AMC", "4-2-3-1", "AMC"),
        ("AMR", "4-2-3-1", "WINGER"), ("ST", "4-2-3-1", "ST"),
    ],
    "3-5-2": [
        ("GK", "gk", "GK"), ("CB_L", "3-5-2", "CB_WIDE"), ("CB_C", "3-5-2", "CB_CORE"),
        ("CB_R", "3-5-2", "CB_WIDE"), ("WBL", "3-5-2", "WB"), ("CM1", "3-5-2", "CM_ENGINE"),
        ("CM2", "3-5-2", "CM_ENGINE"), ("CM3", "3-5-2", "CM_ENGINE"), ("WBR", "3-5-2", "WB"),
        ("ST1", "3-5-2", "ST_PAIR"), ("ST2", "3-5-2", "ST_PAIR"),
    ],
    "4-3-3": [
        ("GK", "gk", "GK"), ("DL", "4-3-3", "FB"), ("DCL", "4-3-3", "CB"),
        ("DCR", "4-3-3", "CB"), ("DR", "4-3-3", "FB"), ("CM1", "4-3-3", "CM_TRI"),
        ("CM2", "4-3-3", "CM_TRI"), ("CM3", "4-3-3", "CM_TRI"), ("LW", "4-3-3", "WING"),
        ("ST", "4-3-3", "ST"), ("RW", "4-3-3", "WING"),
    ],
}


def main() -> None:
    html_path = Path("data/exports/current_squad.html")
    weights_path = Path("scripts/v0.0.2/role_weights.json")
    out_dir = Path("reports")
    out_dir.mkdir(parents=True, exist_ok=True)

    parser = FMTableParser()
    parser.feed(html_path.read_text(encoding="utf-8", errors="replace"))
    headers = parser.rows[0]
    rows = [dict(zip(headers, r)) for r in parser.rows[1:] if len(r) == len(headers)]
    cfg = json.loads(weights_path.read_text(encoding="utf-8"))

    scored = []
    for r in rows:
        mins = parse_num(r.get("Mins", ""))
        inf = r.get("Inf", "").strip()
        mins_factor = min(1.0, 0.85 + 0.15 * (mins / 1500.0)) if mins > 0 else 0.85
        inf_pen = cfg["inf_penalties"].get(inf, 0.0)
        groups = sorted(fixed_pos_groups(r.get("Position", "")))
        is_joker = len(groups) >= cfg["joker_bonus"]["min_groups_covered"]
        is_gk = r.get("Position", "").strip() == "GK"

        roles = {f: {role: score_role(r, w) for role, w in rmap.items()} for f, rmap in cfg["formations"].items()}
        best_4231 = max(roles["4-2-3-1"].values())
        best_352 = max(roles["3-5-2"].values())
        best_433 = max(roles["4-3-3"].values())
        comp = round(((best_4231 + best_352 + best_433) / 3.0) * mins_factor + inf_pen + (6.0 if is_joker else 0.0), 2)

        scored.append({
            "name": r["Name"],
            "pos": r.get("Position", ""),
            "inf": inf,
            "is_gk": is_gk,
            "is_joker": is_joker,
            "gk_score": gk_score_fn(r),
            "roles": roles,
            "comp": comp,
        })

    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    result = {"generated_at": ts, "squad_size": len(scored), "formations": {}}
    md = [f"# FM24 Latest Lineups ({ts})", "", f"- **Source:** `{html_path}` ({len(scored)} players)", ""]

    for form, slots in FORMATION_SLOTS.items():
        used: set[str] = set()
        xi = []
        for slot, f, role in slots:
            if f == "gk":
                cands = [p for p in scored if p["is_gk"] and p["name"] not in used]
                cands.sort(key=lambda p: (1 if p["inf"] == "Inj" else 0, -p["gk_score"]))
                val_fn = lambda p: p["gk_score"]
            else:
                cands = [p for p in scored if not p["is_gk"] and p["name"] not in used]
                cands.sort(key=lambda p: (1 if p["inf"] == "Inj" else 0, -(p["roles"][f][role] + (2.0 if p["is_joker"] else 0.0))))
                val_fn = lambda p, f=f, role=role: p["roles"][f][role]
            pick = cands[0]
            used.add(pick["name"])
            xi.append({"slot": slot, "name": pick["name"], "pos": pick["pos"], "score": val_fn(pick), "joker": pick["is_joker"], "inf": pick["inf"]})

        gk_subs = sorted([p for p in scored if p["is_gk"] and p["name"] not in used], key=lambda p: (1 if p["inf"] == "Inj" else 0, -p["gk_score"]))
        bench = [{"slot": "GK_SUB", "name": gk_subs[0]["name"], "pos": gk_subs[0]["pos"], "score": gk_subs[0]["gk_score"], "joker": False, "inf": gk_subs[0]["inf"]}]
        used.add(gk_subs[0]["name"])

        out_subs = sorted([p for p in scored if not p["is_gk"] and p["name"] not in used], key=lambda p: (1 if p["inf"] == "Inj" else 0, -(p["comp"] + (3.0 if p["is_joker"] else 0.0))))
        for p in out_subs[:8]:
            bench.append({"slot": "SUB", "name": p["name"], "pos": p["pos"], "score": p["comp"], "joker": p["is_joker"], "inf": p["inf"]})
            used.add(p["name"])

        result["formations"][form] = {"xi": xi, "bench_9": bench}

        md += [f"## {form} — 11 XI + 9 Subs", "", "| Slot | Player | Natural Pos | Score | Joker | Inf |", "| :--- | :--- | :--- | :---: | :---: | :---: |"]
        for item in xi:
            md.append(f"| **{item['slot']}** | {item['name']} | `{item['pos']}` | {item['score']} | {'YES' if item['joker'] else 'no'} | `{item['inf'] or '-'}` |")
        md += ["", "**Subs (9):** " + ", ".join(f"{b['name']} (`{b['pos']}`)" for b in bench), ""]

    (out_dir / "lineups_current_squad.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    (out_dir / "latest_lineups.md").write_text("\n".join(md), encoding="utf-8")
    print(f"Generated reports/latest_lineups.md and reports/lineups_current_squad.json ({len(scored)} players)")


if __name__ == "__main__":
    main()