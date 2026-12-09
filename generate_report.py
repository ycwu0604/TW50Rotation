"""Generate HTML report for TW50Rotation strategy.

Output: docs/index.html — deployed to GitHub Pages.
"""
from __future__ import annotations
import json
import sys
from pathlib import Path
from datetime import datetime

import pandas as pd
import numpy as np

from rotation3 import run_strategy, compute_returns, compute_metrics
from config import BT_START, MA_EXIT

OUT_DIR = Path(__file__).parent / "docs"
DATA_FILE = Path(__file__).parent / "data" / "aligned.json"


def load_data() -> tuple[np.ndarray, np.ndarray, pd.DatetimeIndex]:
    with open(DATA_FILE) as f:
        d = json.load(f)
    dates = pd.DatetimeIndex(d["dates"])
    closes_1x = np.array(d["closes_1x"], dtype=float)
    closes_2x = np.array(d["closes_2x"], dtype=float)
    return closes_1x, closes_2x, dates


def pct(x: float) -> str:
    return f"+{x:.1f}%" if x >= 0 else f"{x:.1f}%"


def pos_color(label: str) -> str:
    if "2x" in label:
        return "#e74c3c"  # red for leveraged
    elif "Cash" in label:
        return "#7f8c8d"  # grey
    elif "50%" in label:
        return "#f39c12"  # orange
    else:
        return "#27ae60"  # green for 100%


def generate():
    closes_1x, closes_2x, dates = load_data()
    print(f"Data: {len(dates)} bars, {dates[0].date()} → {dates[-1].date()}")

    # Run strategy
    result = run_strategy(closes_1x, closes_2x, dates)
    positions = result["positions"]
    trades = result["trades"]
    current_date, current_pos, current_label = result["current"]

    # Compute returns
    rets = compute_returns(positions, closes_1x, closes_2x)
    # Filter out warmup
    rets = rets[rets["date"] >= pd.Timestamp(BT_START)].reset_index(drop=True)

    # Period metrics
    def slice_metrics(start: str, end: str | None = None) -> dict:
        mask = rets["date"] >= pd.Timestamp(start)
        if end:
            mask &= rets["date"] <= pd.Timestamp(end)
        return compute_metrics(rets[mask])

    m_2022_24 = slice_metrics("2022-01-01", "2024-12-31")
    m_ytd = slice_metrics(f"{datetime.now().year}-01-01")
    m_full = compute_metrics(rets)

    # Position distribution (full period)
    pos_days = {}
    for _, pos, label in positions:
        if label == "WARMUP":
            continue
        pos_days[label] = pos_days.get(label, 0) + 1
    total_days = sum(pos_days.values())

    # --- Build HTML ---
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M TST")
    latest_1x = closes_1x[-1]
    latest_2x = closes_2x[-1]

    # Trade timeline table (newest first, #1 = most recent)
    trade_rows = ""
    for i, (td, t_from, t_to) in enumerate(reversed(trades)):
        to_color = pos_color(t_to)
        trade_rows += f"""<tr>
            <td>{i+1}</td>
            <td>{td.strftime('%Y-%m-%d')}</td>
            <td>{t_from}</td>
            <td>→</td>
            <td style="color:{to_color};font-weight:bold">{t_to}</td>
        </tr>\n"""

    # Performance table
    perf_rows = ""
    for name, m in [("2022-2024 (震盪)", m_2022_24),
                    (f"{datetime.now().year} YTD", m_ytd),
                    ("Full (2020-26)", m_full)]:
        exc_class = "pos" if m["excess"] >= 0 else "neg"
        perf_rows += f"""<tr>
            <td>{name}</td>
            <td>{pct(m['total_ret'])}</td>
            <td>{pct(m['total_bh'])}</td>
            <td class="{exc_class}">{pct(m['excess'])}</td>
            <td>{m['mdd']:.1f}%</td>
            <td>{m['days']}</td>
        </tr>\n"""

    # Position distribution
    dist_rows = ""
    for label in ["100% 00631L (2x)", "100% 0050", "50% 0050", "Cash (or Bond)"]:
        if label in pos_days:
            days = pos_days[label]
            pct_d = days / total_days * 100
            color = pos_color(label)
            dist_rows += f"""<tr>
                <td style="color:{color};font-weight:bold">{label}</td>
                <td>{days} days ({pct_d:.0f}%)</td>
            </tr>\n"""

    # Build current allocation bar segments
    # Determine current allocation percentages
    if current_pos == 0.0:
        bar_segs = [(0, 100, "#546e7a", "100% Cash (or Bond)")]
    elif current_pos == 2.0:
        bar_segs = [(0, 100, "#e74c3c", "100% 00631L (2x)")]
    elif current_pos == 1.0:
        bar_segs = [(0, 100, "#27ae60", "100% 0050")]
    elif current_pos == 0.5:
        bar_segs = [(0, 50, "#27ae60", "50% 0050"), (50, 50, "#546e7a", "50% Bond")]
    else:
        bar_segs = [(0, 100, "#546e7a", f"{current_pos*100:.0f}%")]

    bar_html = ""
    for left, width, color, label in bar_segs:
        bar_html += f'<div class="bar-fill" style="left:{left}%;width:{width}%;background:{color}">{label}</div>'

    # Build distribution stacked bar
    dist_order = [("100% 00631L (2x)", "#e74c3c"), ("100% 0050", "#27ae60"), ("50% 0050", "#f39c12"), ("Cash (or Bond)", "#546e7a")]
    dist_bar_html = ""
    dist_legend_html = ""
    cursor = 0
    for label, color in dist_order:
        if label in pos_days and pos_days[label] > 0:
            w = pos_days[label] / total_days * 100
            dist_bar_html += f'<div class="bar-fill" style="left:{cursor:.1f}%;width:{w:.1f}%;background:{color}">{w:.0f}%</div>'
            dist_legend_html += f'<span style="display:inline-flex;align-items:center;gap:4px;margin-right:16px"><span style="width:12px;height:12px;background:{color};border-radius:2px;display:inline-block"></span>{label} {pos_days[label]}d</span>'
            cursor += w

    html = f"""<!DOCTYPE html>
<html lang="zh-TW">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>TW50Rotation — {current_label}</title>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{font-family:-apple-system,'Segoe UI',sans-serif;background:#0f1419;color:#e7e9ea;padding:20px;max-width:900px;margin:0 auto}}
h1{{font-size:1.4em;margin-bottom:4px}}
h2{{font-size:1.1em;margin:24px 0 8px;color:#71767b}}
.subtitle{{color:#71767b;font-size:0.85em;margin-bottom:20px}}
.signal-box{{background:#1c2732;border-radius:12px;padding:24px;text-align:center;margin:16px 0}}
.signal-label{{font-size:2.2em;font-weight:bold;margin:8px 0}}
.signal-date{{color:#71767b;font-size:0.9em}}
.prices{{display:flex;gap:16px;justify-content:center;margin-top:12px;font-size:0.9em;color:#a0a8b0}}
table{{width:100%;border-collapse:collapse;margin:8px 0;font-size:0.9em}}
th{{text-align:left;padding:8px 6px;border-bottom:1px solid #2f3941;color:#71767b;font-weight:600}}
td{{padding:7px 6px;border-bottom:1px solid #222d34}}
.pos{{color:#27ae60}}
.neg{{color:#e74c3c}}
.trade-table td:nth-child(5){{font-weight:bold}}
footer{{margin-top:32px;color:#4a5557;font-size:0.8em;text-align:center}}
.bar-track{{position:relative;height:40px;background:#2f3941;border-radius:6px;overflow:hidden;margin:12px 0}}
.bar-fill{{position:absolute;top:0;height:100%;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:.8em;color:#fff;white-space:nowrap;overflow:hidden}}
.dist-bar{{height:32px;margin:8px 0 4px}}
.dist-legend{{font-size:.8em;color:#a0a8b0;margin-top:6px}}
</style>
</head>
<body>
<h1>TW50Rotation</h1>
<p class="subtitle">0050 / 00631L (2x) / Cash — MA20/100 + Bounce20% + Momentum</p>

<div class="signal-box">
  <div style="color:#71767b">今日訊號 ({current_date.strftime('%Y-%m-%d')})</div>
  <div class="signal-label" style="color:{pos_color(current_label)}">{current_label}</div>
  <div class="prices">
    <span>0050: {latest_1x:.2f}</span>
    <span>00631L: {latest_2x:.2f}</span>
  </div>
  <div class="bar-track">{bar_html}</div>
</div>

<h2>Trade Timeline</h2>
<table class="trade-table">
<tr><th>#</th><th>日期</th><th>From</th><th></th><th>To</th></tr>
{trade_rows}
</table>

<h2>Position Distribution (Full)</h2>
<div class="bar-track dist-bar">{dist_bar_html}</div>
<div class="dist-legend">{dist_legend_html}</div>

<footer>Generated {now_str} · Data to {dates[-1].date()} · TW50Rotation v1.0</footer>
</body>
</html>"""

    OUT_DIR.mkdir(exist_ok=True)
    out_path = OUT_DIR / "index.html"
    out_path.write_text(html, encoding="utf-8")
    print(f"Report saved → {out_path}")
    print(f"  Current: {current_label} (since last trade {trades[-1][0].date() if trades else 'N/A'})")
    print(f"  Full: {pct(m_full['total_ret'])} vs B&H {pct(m_full['total_bh'])} | MDD {m_full['mdd']:.1f}%")
    print(f"  2022-24: {pct(m_2022_24['total_ret'])} vs B&H {pct(m_2022_24['total_bh'])} | Exc {pct(m_2022_24['excess'])}")


if __name__ == "__main__":
    generate()
