# AGENTS.md — TW50Rotation

3-instrument rotation strategy: **0050 (1x) / 00631L (2x) / Cash**.
Daily signal + performance report deployed to GitHub Pages.

## Strategy (v1.0)

| Param | Value | Meaning |
|-------|-------|---------|
| MA short/exit | 20/100 | Regime filter: **MA20 < MA100** = bear |
| exit_days | 5 | MA20<MA100 for 5d → CASH |
| half_days | 2 | MA20<MA100 for 2d → 50% |
| bounce_pct | 20 | Re-entry: price ≥ low×1.20 |
| mom_win | 5 | 5d momentum > 0 required for re-entry |
| switch_gain_pct | 30 | 2x→1x: **0050** gain ≥ 30% from entry (NOT 00631L) |

State machine: BASE(100% 0050) ↔ HALF(50%) ↔ CASH(0%) ↔ LEV(100% 00631L)

## Core Files (must push to GH after local changes)

| File | Role |
|------|------|
| `rotation3.py` | Strategy state machine |
| `config.py` | Parameters |
| `generate_report.py` | HTML report |
| `fetch_data.py` | Yahoo Finance data |
| `.github/workflows/rotation.yml` | CI pipeline |

## Pipeline

1. Fetch 0050 + 00631L daily closes (Yahoo)
2. Run strategy → current position
3. Generate `docs/index.html`
4. Deploy to GitHub Pages

Schedule: Mon-Fri 07:35 UTC = **15:35 TST** (after TW market close 15:30)

## Verified Performance (to 2026-12-07)

| Period | Strategy | B&H 0050 | Excess | MDD |
|--------|----------|----------|--------|-----|
| 2022-2024 | +97.9% | +34.5% | +63.4pp | -21.7% |
| 2026 YTD | +51.0% | +36.9% | +14.1pp | -20.6% |
| Full 2020-26 | +574.9% | +314.9% | +260.0pp | -21.7% |
