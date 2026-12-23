# fm24_for_all

FM24 tactical blueprint, 25-man squad architecture (**3 GK + 22 outfield, 8+ HG**), and clean-slate Python tooling (`v0.0.1+`) built around rotating **4-2-3-1**, **3-5-2**, and **4-3-3** weekly against opponent shapes.

## Repository Layout

```text
fm24_for_all/
├── .github/workflows/smoke-test.yml   # CI check for v0.0.1 + v0.0.2 validation
├── data/exports/                      # FM24 CSV/HTML exports
├── scripts/
│   ├── v0.0.1/
│   │   ├── ingest_fm_export.py        # CSV export normalizer
│   │   └── schema.json                # Payload contract
│   └── v0.0.2/
│       ├── role_weights.json          # Formation role weights & Joker/Inf modifiers
│       └── score_squad.py             # HTML export parser & 3-formation scorer
├── .gitignore
├── README.md
└── fm24_3_formation_tactical_squad_report.md
```

## Branch Workflow

- Develop and validate changes on **`test`**.
- Open a pull request from **`test` → `main`** after GitHub Actions (`FM24 Smoke Test`) passes.

## Local Smoke Tests

```bash
# v0.0.1 (CSV)
python3 scripts/v0.0.1/ingest_fm_export.py data/exports/sample.csv /tmp/fm24_v0_0_1.json

# v0.0.2 (FM24 HTML exports)
python3 scripts/v0.0.2/score_squad.py "data/exports/begin of 32-33.html" "data/exports/Begin of 33-34.html" "data/exports/begin of 34-35.html"
```

## Roadmap

- **`v0.0.1`** — Export ingest & JSON schema validation
- **`v0.0.2`** — HTML parser & role scorers (**4-2-3-1**, **3-5-2**, **4-3-3** + Joker versatility & availability modifiers)
- **`v0.0.3`** — 25-man / 3 GK / HGN & HGC registration solver + U21 keep/loan flags
- **`v0.0.4`** — Weekly opponent-counter diff reports
