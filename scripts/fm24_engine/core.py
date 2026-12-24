from __future__ import annotations

import csv
import json
import re
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from statistics import median
from typing import Any


PERF_CONFIG_PATH = Path(__file__).resolve().parent / "performance_weights.json"
DEFAULT_PERF_CFG: dict[str, Any] = json.loads(PERF_CONFIG_PATH.read_text(encoding="utf-8"))


# Strata-locked Player Instructions (PIs) and tactical rationale per FM24 role click
ROLE_PI_LIBRARY: dict[str, dict[str, str]] = {
    "SK(Su)": {
        "pis": "Take Fewer Risks (optional vs high press), Distribute Quickly to CBs",
        "why": "Sweeps behind the Higher Defensive Line and launches fast transitions.",
    },
    "CD(De)": {
        "pis": "Stay Wider (if paired with BPD), Take Fewer Risks",
        "why": "Primary aerial & box-defending anchor who keeps the back line compact.",
    },
    "BPD(De)": {
        "pis": "Take More Risks (built-in), Dribble Less",
        "why": "Breaks the opponent's first press with progressive passes into midfield.",
    },
    "WCB(De)": {
        "pis": "Stay Wider, Mark Tighter",
        "why": "Covers the wide channels behind pushing wingbacks in a back three.",
    },
    "FB(Su)": {
        "pis": "Stay Wider, Cross From Byline (or Sit Narrower if winger holds width)",
        "why": "Balanced defensive security with timely overlapping support.",
    },
    "WB(Su)": {
        "pis": "Stay Wider, Cross More Often",
        "why": "Provides primary touchline width and tireless up-and-down engine.",
    },
    "WB(At)": {
        "pis": "Stay Wider, Get Further Forward, Cross From Byline",
        "why": "Acts as a secondary winger stretching the back five in 3-5-2.",
    },
    "IWB(De)": {
        "pis": "Sit Narrower, Hold Position, Take Fewer Risks",
        "why": "Tucks alongside the DM to form a 3-2 rest-defense shape in possession.",
    },
    "DM(De)": {
        "pis": "Hold Position, Tackle Harder (if high Bravery/Tackling), Take Fewer Risks",
        "why": "Screens counter-attacks and recycles possession cleanly.",
    },
    "DLP(Su)": {
        "pis": "Hold Position, Take More Risks (built-in)",
        "why": "Dictates tempo from deep and switches play to isolated wingers.",
    },
    "DLP(De)": {
        "pis": "Hold Position, Mark Tighter",
        "why": "Deep playmaking anchor at the base of the 3-5-2 midfield triangle.",
    },
    "BBM(Su)": {
        "pis": "Roam From Position (built-in), Shoot Less Often",
        "why": "Links defense to attack with late box arrivals and counter-pressing.",
    },
    "MEZ(Su)": {
        "pis": "Move Into Channels (built-in), Stay Wider",
        "why": "Attacks the half-space to create overloads with the wide player.",
    },
    "AP(Su)": {
        "pis": "Roam From Position, Take More Risks",
        "why": "Finds pockets between the lines to unlock compact low blocks.",
    },
    "IF(At)": {
        "pis": "Sit Narrower, Stay Further Forward, Shoot More Often (if high Finishing)",
        "why": "Cuts inside onto stronger foot to act as a second goal-scoring threat.",
    },
    "W(Su)": {
        "pis": "Stay Wider, Cross More Often, Cross From Byline",
        "why": "Holds true touchline width in 4-4-2 and feeds early/byline service to the twin strikers.",
    },
    "IW(Su)": {
        "pis": "Sit Narrower, Cross More Often, Roam From Position",
        "why": "Drifts inside to combine with the #10/CMs while opening overlap lanes.",
    },
    "AF(At)": {
        "pis": "Move Into Channels (built-in), Tackle Harder (press trigger)",
        "why": "Pins opposing center-backs and attacks space behind the high line.",
    },
    "DLF(Su)": {
        "pis": "Hold Up Ball (built-in), Move Into Channels",
        "why": "Drops into the #10 pocket to link play and release the AF(At) partner.",
    },
}

ATTR_LABELS: dict[str, str] = {
    "Pac": "Pace",
    "Acc": "Acceleration",
    "Sta": "Stamina",
    "Wor": "Work Rate",
    "Jum": "Jumping Reach",
    "Hea": "Heading",
    "Str": "Strength",
    "Pos": "Positioning",
    "Cnt": "Concentration",
    "Cmp": "Composure",
    "Pas": "Passing",
    "Tck": "Tackling",
    "Mar": "Marking",
    "Cro": "Crossing",
    "Dec": "Decisions",
    "Fir": "First Touch",
    "Ant": "Anticipation",
    "Dri": "Dribbling",
    "OtB": "Off the Ball",
    "Vis": "Vision",
    "Fin": "Finishing",
    "Tea": "Teamwork",
    "Ref": "Reflexes",
    "Han": "Handling",
    "Aer": "Aerial Reach",
    "Cmd": "Command of Area",
    "1v1": "One on Ones",
    "Com": "Communication",
    "Kic": "Kicking",
}

TARGET_DEPTH_MINS: dict[str, int] = {
    "GK": 3,
    "CB": 4,
    "FB_WB": 4,
    "MID": 5,
    "ATT_MID_WING": 4,
    "ST": 3,
}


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


def parse_num(val: Any) -> float:
    cleaned = str(val or "").replace(",", "").replace("%", "").strip()
    if cleaned in ("", "-", "N/A"):
        return 0.0
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def parse_age(val: Any) -> int:
    m = re.search(r"\d+", str(val or ""))
    return int(m.group(0)) if m else 0


def contract_year(expires: str) -> int | None:
    m = re.search(r"(20\d{2})", str(expires or ""))
    return int(m.group(1)) if m else None


def load_html_rows(path: Path) -> tuple[list[dict[str, str]], dict[str, Any]]:
    """Parse FM24 HTML export, deduplicating by Name (keeping highest Mins)."""
    if not path.exists():
        return [], {"exists": False, "raw_rows": 0, "unique_rows": 0, "skipped_rows": 0}
    parser = FMTableParser()
    parser.feed(path.read_text(encoding="utf-8", errors="replace"))
    if not parser.rows:
        return [], {"exists": True, "raw_rows": 0, "unique_rows": 0, "skipped_rows": 0}

    headers = parser.rows[0]
    seen: dict[str, dict[str, str]] = {}
    skipped = 0
    raw_count = len(parser.rows) - 1
    for raw in parser.rows[1:]:
        if len(raw) != len(headers):
            skipped += 1
            continue
        row = dict(zip(headers, raw))
        name = row.get("Name", "").strip()
        if not name:
            skipped += 1
            continue
        key = name.lower()
        prev = seen.get(key)
        if prev is None or parse_num(row.get("Mins", "")) >= parse_num(prev.get("Mins", "")):
            seen[key] = row
    return list(seen.values()), {
        "exists": True,
        "raw_rows": raw_count,
        "unique_rows": len(seen),
        "skipped_rows": skipped,
        "col_count": len(headers),
    }


def classify_hg_status(raw_status: str) -> str:
    s = (raw_status or "").strip().lower()
    if "trained at club" in s or s == "hgc":
        return "HGC"
    if "trained in nation" in s or "trained in country" in s or s == "hgn":
        return "HGN"
    if not s or s == "-":
        return "NONE"
    return "NONE"


def load_homegrown_html(path: Path | None) -> tuple[dict[str, str], dict[str, str]]:
    """Parse FM24 data/exports/homegrown.html -> (status_map, due_date_map)."""
    if not path or not path.exists():
        return {}, {}
    rows, _ = load_html_rows(path)
    status_map: dict[str, str] = {}
    due_map: dict[str, str] = {}
    for row in rows:
        name = (row.get("Name") or "").strip()
        if not name:
            continue
        raw_st = row.get("Home Grown Status") or row.get("HomeGrown") or ""
        due = (row.get("Due Date") or "").strip()
        status_map[name.lower()] = classify_hg_status(raw_st)
        if due and due != "-":
            due_map[name.lower()] = due
    return status_map, due_map


def parse_transfer_value_m(val: str) -> float | None:
    """Parse FM24 Transfer Value string (e.g. '$70K - $400K', '$64M - $88M', '$0') into midpoint $M."""
    s = str(val or "").strip()
    if not s or s in ("-", "N/A", "Not for sale"):
        return None
    nums = re.findall(r"([0-9]+(?:\.[0-9]+)?)\s*([KMBkmb]?)", s)
    vals: list[float] = []
    for num_s, unit in nums:
        n = float(num_s)
        u = unit.upper()
        if u == "B":
            vals.append(n * 1000.0)
        elif u == "M":
            vals.append(n)
        elif u == "K":
            vals.append(n / 1000.0)
        else:
            vals.append(n / 1_000_000.0 if n >= 1000 else n)
    if not vals:
        return None
    return round(sum(vals) / len(vals), 3)


def load_homegrown_values(path: Path | None) -> dict[str, str]:
    """Parse Transfer Value map (name.lower() -> raw value string) from homegrown.html."""
    if not path or not path.exists():
        return {}
    rows, _ = load_html_rows(path)
    val_map: dict[str, str] = {}
    for row in rows:
        name = (row.get("Name") or "").strip()
        tv = (row.get("Transfer Value") or row.get("Value") or "").strip()
        if name and tv and tv != "-":
            val_map[name.lower()] = tv
    return val_map


def load_homegrown_sidecar(path: Path | None) -> dict[str, str]:
    if not path or not path.exists():
        return {}
    if path.suffix.lower() in (".html", ".htm"):
        st, _ = load_homegrown_html(path)
        return st
    mapping: dict[str, str] = {}
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            name = (row.get("Name") or "").strip()
            hg = (row.get("HomeGrown") or "").strip().upper()
            if name:
                mapping[name.lower()] = hg or "UNKNOWN"
    return mapping


def parse_nat_tokens(pos_str: str) -> set[str]:
    """Parse FM24 Position string into exact natural-position tokens (DM != CB)."""
    tokens: set[str] = set()
    s = (pos_str or "").strip()
    if re.search(r"\bGK\b", s):
        tokens.add("GK")
    if re.search(r"\bDM\b", s):
        tokens.add("DM")

    for part in [p.strip() for p in s.split(",") if p.strip()]:
        m = re.match(r"^([A-Za-z/]+)\s*\(([RLC]+)\)$", part)
        if m:
            lines = m.group(1).split("/")
            sides = m.group(2)
            for line in lines:
                line = line.upper().strip()
                if line == "ST":
                    tokens.add("ST_C")
                elif line in ("D", "WB", "M", "AM"):
                    for side in sides:
                        tokens.add(f"{line}_{side}")
        else:
            bare = part.upper()
            if bare == "ST":
                tokens.add("ST_C")
            elif bare == "DM":
                tokens.add("DM")
            elif bare == "GK":
                tokens.add("GK")
    return tokens


def fixed_pos_groups(pos_str: str) -> set[str]:
    toks = parse_nat_tokens(pos_str)
    groups: set[str] = set()
    if "GK" in toks:
        groups.add("GK")
    if "D_C" in toks:
        groups.add("CB")
    if toks & {"D_L", "D_R", "WB_L", "WB_R"}:
        groups.add("FB_WB")
    if toks & {"DM", "M_C", "M_L", "M_R"}:
        groups.add("MID")
    if toks & {"AM_L", "AM_C", "AM_R"}:
        groups.add("ATT_MID_WING")
    if "ST_C" in toks:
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


def normalize_perf_metric(val: float, floor: float, ceil: float, invert: bool = False) -> float:
    """Linearly map a per-90 metric onto a 6.0-20.0 FM-compatible scale."""
    if ceil <= floor:
        return 13.0
    ratio = (val - floor) / (ceil - floor)
    ratio = max(0.0, min(1.0, ratio))
    if invert:
        ratio = 1.0 - ratio
    return 6.0 + 14.0 * ratio


def score_role_performance(
    row: dict[str, str],
    role_click: str,
    perf_cfg: dict[str, Any] = DEFAULT_PERF_CFG,
) -> float | None:
    """Score per-90 performance output for an exact FM24 role click on a 6-20 scale."""
    rweights = perf_cfg.get("role_perf_weights", {}).get(role_click)
    anchors = perf_cfg.get("metric_anchors", {})
    if not rweights:
        return None

    weighted_sum = 0.0
    weight_total = 0.0
    for col, w in rweights.items():
        if col not in row or col not in anchors:
            continue
        raw = str(row.get(col, "")).strip()
        if raw in ("", "-", "N/A"):
            continue
        val = parse_num(raw)
        fl, cl = anchors[col]
        abs_w = abs(w)
        norm = normalize_perf_metric(val, fl, cl, invert=(w < 0))
        weighted_sum += norm * abs_w
        weight_total += abs_w

    if weight_total == 0.0:
        return None
    return round(weighted_sum / weight_total, 2)


def score_player(
    row: dict[str, str],
    weights_cfg: dict[str, Any],
    tactics_cfg: dict[str, Any],
    hg_map: dict[str, str],
    source_tag: str = "senior",
    perf_cfg: dict[str, Any] = DEFAULT_PERF_CFG,
    hg_due_map: dict[str, str] | None = None,
    hg_value_map: dict[str, str] | None = None,
) -> dict[str, Any]:
    name = row["Name"].strip()
    pos = row.get("Position", "").strip()
    inf = row.get("Inf", "").strip()
    age = parse_age(row.get("Age", "0"))
    mins = int(parse_num(row.get("Mins", "0")))
    expires = (row.get("Expires") or "").strip() or "UNKNOWN"
    nat_tokens = parse_nat_tokens(pos)
    groups = sorted(fixed_pos_groups(pos))
    is_joker = len(groups) >= weights_cfg["joker_bonus"]["min_groups_covered"]
    is_gk = "GK" in nat_tokens and not (nat_tokens - {"GK"})
    gk_score = gk_score_fn(row)

    blend_cfg = perf_cfg.get("blend_config", {})
    min_sample_mins = int(blend_cfg.get("min_sample_mins", 270))
    shrink_k = float(blend_cfg.get("shrinkage_k_mins", 900.0))
    prior_score = float(blend_cfg.get("role_prior_score", 13.0))
    # Empirical-Bayes reliability: 0 if < min_sample_mins (blocks 5-min 3-goal spikes!)
    if mins < min_sample_mins:
        perf_reliability = 0.0
        sample_tier = "LOW"
    else:
        perf_reliability = mins / (mins + shrink_k)
        sample_tier = "HIGH" if mins >= 1800 else ("MED" if mins >= 900 else "SMALL")
    perf_conf = round(perf_reliability, 3)
    max_share_key = f"{source_tag}_max_perf_share"
    max_perf_share = float(blend_cfg.get(max_share_key, 0.35))
    perf_share = round(max_perf_share * perf_reliability, 3)

    role_scores: dict[str, dict[str, float]] = {}
    for form, f_weights in weights_cfg["formations"].items():
        role_scores[form] = {rk: score_role(row, w) for rk, w in f_weights.items()}

    slot_scores: dict[str, dict[str, dict[str, Any]]] = {}
    best_nat_score = 0.0
    best_nat_meta: dict[str, Any] | None = None

    for form, f_meta in tactics_cfg["formations"].items():
        slot_scores[form] = {}
        for slot in f_meta["slots"]:
            sname = slot["slot"]
            wk = slot["weight_key"]
            role_click = slot["role"]
            elig = bool(nat_tokens & set(slot["eligible"]))
            attr_sc = gk_score if wk == "GK" else role_scores[form][wk]
            raw_perf_sc = score_role_performance(row, role_click, perf_cfg) if mins > 0 else None
            if raw_perf_sc is not None and mins >= min_sample_mins:
                # Bayesian shrinkage toward role prior (13.0) so small samples can't dominate
                perf_sc = round((mins * raw_perf_sc + shrink_k * prior_score) / (mins + shrink_k), 2)
            else:
                perf_sc = None

            if perf_sc is not None and perf_share > 0:
                hybrid_sc = round((1.0 - perf_share) * attr_sc + perf_share * perf_sc, 2)
            else:
                hybrid_sc = attr_sc

            entry = {
                "formation": form,
                "slot": sname,
                "role": role_click,
                "stratum": slot["stratum"],
                "weight_key": wk,
                "eligible": elig,
                "attr_score": attr_sc,
                "raw_perf_score": raw_perf_sc,
                "perf_score": perf_sc,
                "perf_share": perf_share if perf_sc is not None else 0.0,
                "sample_tier": sample_tier,
                "score": hybrid_sc,
            }
            slot_scores[form][sname] = entry
            if elig and hybrid_sc > best_nat_score:
                best_nat_score = hybrid_sc
                best_nat_meta = entry

    mins_factor = min(1.0, 0.85 + 0.15 * (mins / 1500.0)) if mins > 0 else 0.85
    inf_pen = weights_cfg["inf_penalties"].get(inf, 0.0)
    best_per_form = [max(v["score"] for v in slot_scores[f].values()) for f in slot_scores]
    composite = round(
        (sum(best_per_form) / len(best_per_form)) * mins_factor
        + inf_pen
        + (weights_cfg["joker_bonus"]["bonus_points"] if is_joker else 0.0),
        2,
    )

    attrs = {k: parse_num(row.get(k, "0")) for k in ATTR_LABELS if k in row}
    perf_raw = {
        col: (None if str(row.get(col, "")).strip() in ("", "-", "N/A") else parse_num(row.get(col)))
        for col in perf_cfg.get("metric_anchors", {})
        if col in row
    }

    return {
        "name": name,
        "club": row.get("Club", "").strip(),
        "division": row.get("Division", "").strip(),
        "age": age,
        "position": pos,
        "nat_tokens": sorted(nat_tokens),
        "groups": groups,
        "is_joker": is_joker,
        "is_gk": is_gk,
        "mins": mins,
        "perf_confidence": round(perf_conf, 2),
        "inf": inf,
        "expires": expires,
        "wage": (row.get("Wage") or "").strip(),
        "value": (row.get("Transfer Value") or row.get("Value") or "").strip() or (hg_value_map or {}).get(name.lower(), ""),
        "value_m": parse_transfer_value_m(
            (row.get("Transfer Value") or row.get("Value") or "").strip() or (hg_value_map or {}).get(name.lower(), "")
        ),
        "hg_status": hg_map.get(name.lower(), "NONE" if hg_map else "UNKNOWN"),
        "hg_due_date": (hg_due_map or {}).get(name.lower(), ""),
        "source": source_tag,
        "gk_score": gk_score,
        "role_scores": role_scores,
        "slot_scores": slot_scores,
        "best_nat_score": round(best_nat_score, 2),
        "best_nat_slot": best_nat_meta,
        "composite": composite,
        "attrs": attrs,
        "perf_raw": perf_raw,
    }


def detect_season_window(senior_players: list[dict[str, Any]], override: str = "auto") -> dict[str, Any]:
    if override.lower() in ("winter", "summer"):
        mode = override.upper()
        return {
            "window": mode,
            "detected_by": "manual override",
            "top11_median_mins": _top11_median_mins(senior_players),
            "inferred_year": infer_save_year(senior_players),
        }

    med_mins = _top11_median_mins(senior_players)
    if med_mins >= 2200:
        mode = "SUMMER"
        reason = f"Top-11 median minutes is {med_mins} (>= 2,200 -> full season / end-of-season rebuild)"
    elif med_mins >= 600:
        mode = "WINTER"
        reason = f"Top-11 median minutes is {med_mins} (600-2,199 -> mid-season / ~18-game winter window)"
    else:
        mode = "SUMMER"
        reason = f"Top-11 median minutes is {med_mins} (< 600 -> preseason / summer window)"

    return {
        "window": mode,
        "detected_by": reason,
        "top11_median_mins": med_mins,
        "inferred_year": infer_save_year(senior_players),
    }


def _top11_median_mins(players: list[dict[str, Any]]) -> int:
    mins_list = sorted((p["mins"] for p in players), reverse=True)
    top11 = mins_list[:11]
    return int(median(top11)) if top11 else 0


def infer_save_year(players: list[dict[str, Any]]) -> int:
    years = [contract_year(p["expires"]) for p in players]
    valid = sorted(y for y in years if y is not None)
    if not valid:
        return datetime.now(timezone.utc).year
    return valid[0] - 1


def build_strict_lineup(
    senior_players: list[dict[str, Any]],
    tactics_cfg: dict[str, Any],
    form: str,
) -> dict[str, Any]:
    slots = tactics_cfg["formations"][form]["slots"]
    registered = [p for p in senior_players if p.get("inf", "").strip().upper() not in {"UNR", "LST", "LOA"}]
    # Fallback only if filtering Unr leaves zero players
    pool_base = registered if len(registered) >= 11 else senior_players
    # Build top-K candidate lists per slot (strictly fit > injured; natural > fallback)
    def _cand_val(p: dict[str, Any], sname: str, is_nat: bool) -> float:
        base = p["slot_scores"][form][sname]["score"]
        if p["inf"] == "Inj":
            base -= 100.0
        if not is_nat:
            base -= 15.0
        return base

    slot_cands: list[list[tuple[float, dict[str, Any], bool]]] = []
    for slot in slots:
        sname = slot["slot"]
        wk = slot["weight_key"]
        if wk == "GK":
            nat = [p for p in pool_base if p["is_gk"]]
            c_list = [(_cand_val(p, sname, True), p, True) for p in nat]
        else:
            nat = [p for p in pool_base if not p["is_gk"] and p["slot_scores"][form][sname]["eligible"]]
            if nat:
                c_list = [(_cand_val(p, sname, True), p, True) for p in nat]
            else:
                fb = [p for p in pool_base if not p["is_gk"]]
                c_list = [(_cand_val(p, sname, False), p, False) for p in fb]
        c_list.sort(key=lambda t: -t[0])
        slot_cands.append(c_list[:5])  # top-5 per slot keeps branch-and-bound instant

    # Solve most-constrained slots first for fast optimal assignment
    order_idx = sorted(range(len(slots)), key=lambda i: len(slot_cands[i]))
    suffix_max = [0.0] * (len(order_idx) + 1)
    for pos_i in range(len(order_idx) - 1, -1, -1):
        si = order_idx[pos_i]
        top_v = slot_cands[si][0][0] if slot_cands[si] else 0.0
        suffix_max[pos_i] = suffix_max[pos_i + 1] + top_v

    best_total = -1e9
    best_assign: dict[int, tuple[dict[str, Any], bool]] = {}
    curr_used: set[str] = set()
    curr_assign: dict[int, tuple[dict[str, Any], bool]] = {}

    def _dfs(pos_i: int, curr_sum: float) -> None:
        nonlocal best_total, best_assign
        if pos_i == len(order_idx):
            if curr_sum > best_total:
                best_total = curr_sum
                best_assign = dict(curr_assign)
            return
        if curr_sum + suffix_max[pos_i] <= best_total + 1e-9:
            return
        si = order_idx[pos_i]
        for val, cand_p, is_nat in slot_cands[si]:
            nm = cand_p["name"]
            if nm in curr_used:
                continue
            curr_used.add(nm)
            curr_assign[si] = (cand_p, is_nat)
            _dfs(pos_i + 1, curr_sum + val)
            del curr_assign[si]
            curr_used.remove(nm)

    _dfs(0, 0.0)

    used: set[str] = set()
    xi: list[dict[str, Any]] = []
    for i, slot in enumerate(slots):
        if i not in best_assign:
            continue
        pick, is_nat = best_assign[i]
        sname = slot["slot"]
        wk = slot["weight_key"]
        role = slot["role"]
        used.add(pick["name"])
        sinfo = pick["slot_scores"][form][sname]
        xi.append({
            "slot": sname,
            "role": role,
            "stratum": slot["stratum"],
            "weight_key": wk,
            "name": pick["name"],
            "pos": pick["position"],
            "age": pick["age"],
            "mins": pick["mins"],
            "inf": pick["inf"],
            "expires": pick["expires"],
            "hg_status": pick["hg_status"],
            "hg_due_date": pick.get("hg_due_date", ""),
            "joker": pick["is_joker"],
            "attr_score": sinfo["attr_score"],
            "perf_score": sinfo["perf_score"],
            "raw_perf_score": sinfo.get("raw_perf_score"),
            "perf_share": sinfo["perf_share"],
            "sample_tier": sinfo.get("sample_tier", "LOW"),
            "score": sinfo["score"],
            "natural_fit": is_nat,
            "player_ref": pick,
        })

    gk_subs = sorted(
        [p for p in pool_base if p["is_gk"] and p["name"] not in used],
        key=lambda p: (1 if p["inf"] == "Inj" else 0, -p["slot_scores"][form]["GK"]["score"]),
    )
    bench: list[dict[str, Any]] = []
    if gk_subs:
        g = gk_subs[0]
        used.add(g["name"])
        gs = g["slot_scores"][form]["GK"]
        bench.append({
            "slot": "GK_SUB",
            "role": "SK(Su)",
            "name": g["name"],
            "pos": g["position"],
            "age": g["age"],
            "mins": g["mins"],
            "inf": g["inf"],
            "expires": g["expires"],
            "hg_status": g["hg_status"],
            "joker": False,
            "attr_score": gs["attr_score"],
            "perf_score": gs["perf_score"],
            "score": gs["score"],
            "player_ref": g,
        })

    out_subs = sorted(
        [p for p in pool_base if not p["is_gk"] and p["name"] not in used],
        key=lambda p: (1 if p["inf"] == "Inj" else 0, -(p["composite"] + (2.0 if p["is_joker"] else 0.0))),
    )
    for p in out_subs[:8]:
        used.add(p["name"])
        bn = p["best_nat_slot"]
        bench.append({
            "slot": "SUB",
            "role": bn["role"] if bn else "BENCH",
            "name": p["name"],
            "pos": p["position"],
            "age": p["age"],
            "mins": p["mins"],
            "inf": p["inf"],
            "expires": p["expires"],
            "hg_status": p["hg_status"],
            "joker": p["is_joker"],
            "attr_score": bn["attr_score"] if bn else p["composite"],
            "perf_score": bn["perf_score"] if bn else None,
            "score": p["best_nat_score"] or p["composite"],
            "player_ref": p,
        })

    unregistered = [p for p in senior_players if p.get("inf", "").strip() == "Unr"]
    senior_reserves = [p for p in senior_players if p["name"] not in used and p.get("inf", "").strip().upper() not in {"UNR", "LST", "LOA"}]
    return {"xi": xi, "bench_9": bench, "senior_reserves": senior_reserves, "unregistered": unregistered}


def evaluate_unregistered_players(
    senior_players: list[dict[str, Any]],
    lineups: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Audit Unr (unregistered) players against current registered XI to recommend who to bring back."""
    unr = [p for p in senior_players if p.get("inf", "").strip() == "Unr"]
    if not unr:
        return []

    results: list[dict[str, Any]] = []
    for p in unr:
        best_cmp = None
        for form, fdata in lineups.items():
            for slot in fdata["xi"]:
                sname = slot["slot"]
                smeta = p["slot_scores"][form][sname]
                if not smeta["eligible"]:
                    continue
                delta = round(smeta["score"] - slot["score"], 2)
                cand = {
                    "formation": form,
                    "slot": sname,
                    "role": slot["role"],
                    "score": smeta["score"],
                    "attr_score": smeta["attr_score"],
                    "perf_score": smeta["perf_score"],
                    "incumbent": slot["name"],
                    "incumbent_score": slot["score"],
                    "incumbent_inf": slot["inf"],
                    "delta": delta,
                }
                if best_cmp is None or (cand["delta"], cand["score"]) > (best_cmp["delta"], best_cmp["score"]):
                    best_cmp = cand

        if best_cmp is None:
            verdict = "LEAVE UNREGISTERED (LOAN/SELL)"
            note = "No natural-position slot match in 4-2-3-1 / 3-5-2 / 4-3-3."
        elif best_cmp["delta"] >= 0.0:
            verdict = "RE-REGISTER (BETTER THAN XI)"
            note = f"Outscores registered starter {best_cmp['incumbent']} by {best_cmp['delta']:+.2f}!"
        elif best_cmp["delta"] >= -0.75 or (best_cmp["incumbent_inf"] in ("Inj", "Unh", "Agn", "Wnt") and best_cmp["delta"] >= -1.0):
            verdict = "RE-REGISTER (BENCH/COVER)"
            note = f"Close to XI level ({best_cmp['delta']:+.2f} vs {best_cmp['incumbent']}); useful registered cover."
        else:
            verdict = "LEAVE UNREGISTERED (LOAN/SELL)"
            note = f"Behind registered XI ({best_cmp['delta']:+.2f} vs {best_cmp['incumbent']})."

        results.append({
            "name": p["name"],
            "age": p["age"],
            "pos": p["position"],
            "mins": p["mins"],
            "expires": p["expires"],
            "hg_status": p["hg_status"],
            "verdict": verdict,
            "note": note,
            "best_cmp": best_cmp,
        })

    order = {"RE-REGISTER (BETTER THAN XI)": 0, "RE-REGISTER (BENCH/COVER)": 1, "LEAVE UNREGISTERED (LOAN/SELL)": 2}
    results.sort(key=lambda r: (order.get(r["verdict"], 9), -(r["best_cmp"]["delta"] if r["best_cmp"] else -99)))
    return results


def top_attr_edges(
    challenger: dict[str, Any],
    incumbent: dict[str, Any],
    weights_cfg: dict[str, Any],
    form: str,
    weight_key: str,
    limit: int = 3,
) -> list[str]:
    if weight_key == "GK":
        keys = ["Ref", "Han", "Aer", "Cmd", "1v1", "Com", "Kic"]
    else:
        keys = list(weights_cfg["formations"][form][weight_key].keys())

    diffs: list[tuple[float, str, float, float]] = []
    for k in keys:
        c_val = challenger["attrs"].get(k, 0.0)
        i_val = incumbent["attrs"].get(k, 0.0)
        if c_val > i_val:
            diffs.append((c_val - i_val, k, c_val, i_val))
    diffs.sort(key=lambda x: (-x[0], -x[2]))
    return [f"{ATTR_LABELS.get(k, k)} {int(cv)} vs {int(iv)} (+{int(d)})" for d, k, cv, iv in diffs[:limit]]


def top_perf_edges(
    challenger: dict[str, Any],
    incumbent: dict[str, Any],
    role_click: str,
    limit: int = 3,
    perf_cfg: dict[str, Any] = DEFAULT_PERF_CFG,
) -> list[str]:
    """Compare real per-90 performance output between challenger and incumbent for a role click."""
    rweights = perf_cfg.get("role_perf_weights", {}).get(role_click, {})
    labels = perf_cfg.get("metric_labels", {})
    anchors = perf_cfg.get("metric_anchors", {})
    min_mins = int(perf_cfg.get("blend_config", {}).get("min_sample_mins", 270))
    if not rweights or challenger.get("mins", 0) < min_mins:
        return []

    edges: list[tuple[float, str]] = []
    for col, w in rweights.items():
        if col not in anchors:
            continue
        cv = challenger.get("perf_raw", {}).get(col)
        iv = incumbent.get("perf_raw", {}).get(col)
        if cv is None or iv is None:
            continue
        fl, cl = anchors[col]
        c_norm = normalize_perf_metric(cv, fl, cl, invert=(w < 0))
        i_norm = normalize_perf_metric(iv, fl, cl, invert=(w < 0))
        gain = (c_norm - i_norm) * abs(w)
        if gain > 0.35:
            lbl = labels.get(col, col)
            if "%" in col or "Cr" in col:
                fmt = f"{lbl} {cv:.1f}% vs {iv:.1f}%"
            else:
                fmt = f"{lbl} {cv:.2f} vs {iv:.2f}"
            edges.append((gain, fmt))

    edges.sort(key=lambda x: -x[0])
    return [text for _, text in edges[:limit]]


def utc_now_str() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


# Unified squad decision thresholds (SINGLE SOURCE OF TRUTH across all reports)
YOUTH_DEV_FLOOR_OUTFIELD = 12.2
YOUTH_DEV_FLOOR_GK = 12.0
SURPLUS_KEEP_FLOOR_OUTFIELD = 13.8
SURPLUS_KEEP_FLOOR_GK = 13.2
LOW_VALUE_EXPIRING_M = 3.0
