# FM24 Drop Zone (`data/exports/`)

Drop your FM24 HTML exports here using these exact filenames, then run `python3 run_fm24.py` from the repo root:

| # | Exact Filename | Required? | What It Is |
| :---: | :--- | :---: | :--- |
| 1 | `current_squad.html` | **YES** | Your current Senior / First-Team squad export |
| 2 | `youth_squad.html` | Optional | Your U19 / U21 youth squad export |
| 3 | `scouted_players.html` | Optional | Your Shortlist / Scouted players export |
| 4 | `homegrown.csv` | Optional | Sidecar (`Name,HomeGrown` with `HGC`, `HGN`, `NONE`) — run `python3 run_fm24.py --init-hg` to auto-generate a blank template |

## Commands
```bash
# Auto-detect Winter (~18 games) vs Summer (end-of-season) and build all 4 reports
python3 run_fm24.py

# Force Winter or Summer transfer strategy
python3 run_fm24.py --window winter
python3 run_fm24.py --window summer

# Scaffold homegrown.csv with your current senior + youth players
python3 run_fm24.py --init-hg
```

## Outputs (`reports/`)
- `reports/00_executive_summary.md` — 30-second reaction dashboard
- `reports/01_tactics_and_lineups.md` — 3 formations, Team/Player Instructions, 11 XI + 9 Subs + 3 Youth Senior Reserves
- `reports/02_youth_pathway.md` — Top 3 `PROMOTE (Carabao/FA)` vs. `KEEP IN U19 (Emergency)` vs. `LOAN OUT` vs. `SELL`
- `reports/03_scouting_comparison.md` — Head-to-head scout comparison, attribute edges, and youth-blocking check
- `reports/04_transfer_window_plan.md` — Window-aware Sell, Loan Out, Promote, and Buy/Loan-In plan
