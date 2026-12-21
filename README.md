# fm24_for_all

FM24 tactical blueprint, 25-man squad architecture (**3 GK + 22 outfield, 8+ HG**), and clean-slate Python tooling (`v0.0.1+`) built around rotating **4-2-3-1**, **3-5-2**, and **4-3-3** weekly against opponent shapes.

## Repository Layout

```text
fm24_for_all/
├── .github/workflows/smoke-test.yml   # CI check for ingest + schema validation
├── data/exports/                      # FM24 CSV/HTML exports (optional sample.csv)
├── scripts/
│   └── v0.0.1/
│       ├── ingest_fm_export.py        # Export normalizer
│       └── schema.json                # Payload contract
├── .gitignore
├── README.md
└── fm24_3_formation_tactical_squad_report.md
