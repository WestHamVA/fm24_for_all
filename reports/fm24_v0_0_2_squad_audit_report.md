# FM For All — `v0.0.2` Squad Audit, Joker Matrix & U21 Report

> **Repository:** `WestHamVA/fm24_for_all`
> **Branch Target:** `test` -> PR -> `main`
> **Sources Analyzed:** `begin of 32-33.html`, `Begin of 33-34.html`, `begin of 34-35.html` (64 unique player-division snapshots deduplicated by highest `Mins`)

---

## Executive Command Chain Summary

| Department | Status | Gate Findings |
| :--- | :---: | :--- |
| **CI/CD & Data Engineering** | `PASS` | `scores_v0_0_2.json` generated deterministically from 75-column FM24 HTML exports; `smoke-test.yml` uses `persist-credentials: false`. |
| **Tactics & Scouting Engineering** | `PASS` | Scored all 64 unique snapshots across **4-2-3-1**, **3-5-2**, and **4-3-3**, with Joker versatility bonuses and `Inf` penalties (`Inj`/`Loa`). |
| **Debug & Quality Audit** | `NEEDS WORK` (Minor) | **No `HomeGrown` column exists** in the HTML exports (`hg_status` defaults to `UNKNOWN`). **Deduplication key** `(Name, Division)` keeps separate loan rows for players like *Jorge Sempere*, *Romario Aldbourne*, *Kayahan Şentürk*, and *Kyle Hutcheon*. |

---

## 1. Top 15 Overall Players (3-Formation Composite + Joker Bonus)

| Rank | Player | Age | Club | Position | Mins | Inf | Joker | 4-2-3-1 | 3-5-2 | 4-3-3 | Composite |
| :---: | :--- | :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 1 | **João Neves** | 31 | West Ham | `DM, M/AM (C)` | 3866 | `Int` | YES | 15.69 (PIVOT) | 15.88 (CM_ENGINE) | 15.93 (CM_TRI) | **21.83** |
| 2 | **Sergio Hernández** | 25 | West Ham | `M (RC), AM (C), ST (C)` | 3776 | `Trv` | YES | 15.96 (ST) | 14.65 (CM_ENGINE) | 16.12 (ST) | **21.58** |
| 3 | **Kannarin Kerdpol** | 25 | Chelsea | `M/AM (L), ST (C)` | 1574 | `Trn` | YES | 15.93 (ST) | 13.97 (WB) | 15.74 (ST) | **21.21** |
| 4 | **Landry Bamba** | 26 | West Ham | `D (LC), M (L)` | 3569 | `Trv` | YES | 14.85 (FB) | 15.13 (WB) | 14.62 (FB) | **20.87** |
| 5 | **Tylel Tati** | 27 | West Ham | `D (RC), DM` | 4051 | `Wnt` | YES | 14.24 (CB) | 15.43 (CB_WIDE) | 14.03 (CB) | **20.57** |
| 6 | **Samuel Bernhard** | 23 | West Ham | `DM, M (RC)` | 3176 | `Int` | YES | 14.15 (PIVOT) | 13.82 (CM_ENGINE) | 14.55 (CM_TRI) | **20.17** |
| 7 | **René Thorsen** | 24 | West Ham | `D/WB (L), DM, AM (L)` | 1774 | `-` | YES | 13.76 (FB) | 13.66 (WB) | 13.4 (FB) | **19.61** |
| 8 | **Jorge Sempere** | 23 | Leicester | `D (RC), DM, M (C)` | 2377 | `Int` | YES | 13.62 (FB) | 13.51 (WB) | 12.94 (FB) | **19.36** |
| 9 | **Romario Aldbourne** | 22 | Coventry | `DM, M/AM (C)` | 2800 | `Unr` | YES | 12.96 (FB) | 12.93 (WB) | 13.24 (FB) | **19.04** |
| 10 | **Pablo Granda** | 20 | West Ham | `M (R), AM (RC), ST (C)` | 640 | `Unr` | YES | 14.18 (AMC) | 13.82 (CM_ENGINE) | 14.13 (ST) | **18.84** |
| 11 | **Kayahan Şentürk** | 22 | Adana D.S. | `D (RC), DM, M (C)` | 3092 | `-` | YES | 12.19 (FB) | 12.57 (CB_WIDE) | 11.87 (FB) | **18.21** |
| 12 | **Jorge Sempere** | 22 | West Ham | `D (RC), DM, M (C)` | 429 | `Int` | YES | 13.76 (FB) | 13.67 (WB) | 13.26 (FB) | **18.11** |
| 13 | **Colin Bell** | 22 | West Ham | `DM, M/AM (C)` | 328 | `Wnt` | YES | 13.47 (PIVOT) | 13.89 (CM_ENGINE) | 13.58 (CM_TRI) | **18.05** |
| 14 | **Kyle Hutcheon** | 24 | Perth Glory | `D/M/AM (C)` | 2340 | `Lst` | YES | 11.69 (PIVOT) | 11.86 (WB) | 12.37 (FB) | **17.97** |
| 15 | **Miguel Sánchez** | 23 | West Ham | `DM, M/AM (C)` | 233 | `Unr` | YES | 13.11 (PIVOT) | 12.51 (CM_ENGINE) | 13.14 (CM_TRI) | **17.28** |

---

## 2. Primary Jokers (All-Formation Glue)

Players covering **3+ position groups** receive the `+6.0` Joker bonus in `v0.0.2`. Key West Ham & tracked options:

* **João Neves** (`DM, M/AM (C)`, Age 31, West Ham) — Elite engine across all three shapes (`15.69` Pivot, `15.88` CM Engine, `15.93` CM Triangle; Composite **`21.83`**).
* **Sergio Hernández** (`M (RC), AM (C), ST (C)`, Age 25, West Ham) — Top attacking utility (`15.96` ST, `14.65` CM Engine, `16.12` ST; Composite **`21.58`**).
* **Landry Bamba** (`D (LC), M (L)`, Age 26, West Ham) — Flank/CB switcher (`14.85` FB, `15.13` WB, `14.62` FB; Composite **`20.87`**).
* **Tylel Tati** (`D (RC), DM`, Age 27, West Ham) — Wide-CB/DM anchor (`14.24` CB, `15.43` CB Wide, `14.03` CB; Composite **`20.57`**).
* **Samuel Bernhard** (`DM, M (RC)`, Age 23, West Ham) — Midfield/flank rotation cover (`20.17` Composite).
* **René Thorsen** (`D/WB (L), DM, AM (L)`, Age 24, West Ham) — Left-flank Joker for 3-5-2 wingback stamina burn (`19.61` Composite).
* **Pablo Granda** (`M (R), AM (RC), ST (C)`, Age 20, West Ham) — Top U21 attacking Joker to **keep in-house** for cup/late-sub minutes (`18.84` Composite).

---

## 3. COO Operational Check & Known Gaps for `v0.0.3`

* **25-Man Cap (`3 GK + 22 Outfield`) & `8+ HG` Floor:** Cannot auto-solve registration until a `HomeGrown` sidecar CSV (`Name,HomeGrown`) mapping `HGN` / `HGC` / `NON_HG` is added.
* **Deduplication Refinement (`v0.0.3`):** Switch deduplication key from `(Name, Division)` to `Name` (keeping the latest contract expiry / highest minutes) so loaned players do not appear twice.
* **Pure-Attribute vs. Per-90 Blending:** `v0.0.2` uses FM24 attributes + minutes shrinkage (`0.85`–`1.00`). Add per-90 efficiency (`xG/90`, `xA/90`, `Pr passes/90`, `Poss Won/90`) in `v0.0.3` for tie-breaking.

## 4. Head of the Board Action / Sign-Off

1. Unzip the updated **`DROPBOX-FM.zip`** onto your **`test`** branch and push to `WestHamVA/fm24_for_all`.
2. Verify the **FM24 Smoke Test** workflow passes on `test`.
3. Supply a quick `Name,HomeGrown` CSV list when ready to kick off **`v0.0.3`** (automated 25-man / 3 GK / HGN+HGC solver).
