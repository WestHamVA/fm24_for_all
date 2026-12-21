from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

REQUIRED_COLUMNS = {"Name", "Position", "Age", "HomeGrown"}


def load_export(csv_path: Path) -> list[dict[str, str]]:
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        headers = set(reader.fieldnames or [])
        missing = REQUIRED_COLUMNS - headers
        if missing:
            raise ValueError(f"Missing required FM24 export columns: {sorted(missing)}")
        return [row for row in reader if row.get("Name")]


def main() -> None:
    parser = argparse.ArgumentParser(description="FM24 v0.0.1 export normalizer")
    parser.add_argument("input_csv", type=Path, help="Path to FM24 squad/shortlist CSV")
    parser.add_argument("output_json", type=Path, help="Destination normalized JSON")
    args = parser.parse_args()

    records = load_export(args.input_csv)
    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": "0.0.1",
        "squad_target": {"total": 25, "gk": 3, "outfield": 22, "min_hg": 8},
        "player_count": len(records),
        "players": records,
    }
    args.output_json.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote {len(records)} players to {args.output_json}")


if __name__ == "__main__":
    main()
