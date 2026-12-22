"""Generate HTML report for TW50Rotation (0050 rotation + 00981A MACD slope).

Layout: 00981A LEFT (top), 0050 RIGHT (bottom). Vibrant card colors.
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
from macd_slope import run_macd_slope, run_macd_short
from config import BT_START, MA_EXIT

OUT_DIR = Path(__file__).parent / "docs"
DATA_FILE = Path(__file__).parent / "data" / "aligned.json"
MACD_DATA_FILE = Path(__file__).parent / "data" / "00981A.json"


def load_data() -> tuple:
    with open(DATA_FILE) as f:
        d = json.load(f)
    dates = pd.DatetimeIndex(d["dates"])
    closes_1x = np.array(d["closes_1x"], dtype=float)
    closes_2x = np.array(d["closes_2x"], dtype=float)
    return closes_1x, closes_2x, dates


def load_macd_data() -> tuple:
    with open(MACD_DATA_FILE) as f:
        d = json.load(f)
    dates = pd.DatetimeIndex(d["dates"])
    closes = np.array(d["closes"], dtype=float)
    return closes, dates


def pct(x: float) -> str:
    return f"+{x:.1f}%" if x >= 0 else f"{x:.1f}%"


def pos_color(label: str) -> str:
    if "2x" in label:
        return "#ff2d78"
    elif "Cash" in label:
        return "#ffffff"
    elif "50%" in label:
        return "#ff8c00"
    elif "100% 0050" in label:
        return "#00e676"
    elif "100% 00981A" in label:
        return "#00b0ff"
    return "#2979ff"


def alloc_bar_html(position: float) -> str:
    if position >= 2.0:
        return (f'<div class="ab"><div class="ab-s" style="width:100%;'
                f'background:linear-gradient(90deg,#ff2d78,#ff6b9d)">'
                f'00631L 100%</div></div>')
    elif position == 1.0:
        return (f'<div class="ab"><div class="ab-s" style="width:100%;'
                f'background:linear-gradient(90deg,#00e676,#69f0ae)">'
                f'0050 100%</div></div>')
    elif position == 0.5:
        return (f'<div class="ab"><div class="ab-s" style="width:50%;'
                f'background:linear-gradient(90deg,#00e676,#69f0ae)">'
                f'0050 50%</div>'
                f'<div class="ab-s" style="width:50%;background:#3a3a4e">'
                f'Cash 50%</div></div>')
    else:
        return (f'<div class="ab"><div class="ab-s" style="width:100%;'
                f'background:linear-gradient(90deg,#808098,#5a5a6e)">'
                f'Cash (or Bond) 100%</div></div>')


def macd_bar_html(in_pos: bool) -> str:
    if in_pos:
        return (f'<div class="ab"><div class="ab-s" style="width:100%;'
                f'background:linear-gradient(90deg,#00b0ff,#40c4ff)">'
                f'00981A 100%</div></div>')
    else:
        return (f'<div class="ab"><div class="ab-s" style="width:100%;'
                f'background:linear-gradient(90deg,#808098,#5a5a6e)">'
                f'Cash 100%</div></div>')


def main():
    # ── 0050 Rotation ──
    try:
        closes_1x, closes_2x, dates = load_data()
        result = run_strategy(closes_1x, closes_2x, dates)
        positions_list = result["positions"]  # list of (Timestamp, pos_float, label)
        trades_0050 = result["trades"]  # list of (Timestamp, from_label, to_label)
        current_0050 = result["current"]  # (Timestamp, pos_float, label)

        pos_0050 = current_0050[1]
        label_0050 = current_0050[2]
        price_1x = float(closes_1x[-1])
        price_2x = float(closes_2x[-1])
        last_date = str(dates[-1].strftime("%Y-%m-%d"))

        # Compute returns (full period)
        df = compute_returns(positions_list, closes_1x, closes_2x)
        metrics = compute_metrics(df)

        # Filter trades since BT_START
        bt_start_ts = pd.Timestamp(BT_START)
        bt_trades = [t for t in trades_0050 if t[0] >= bt_start_ts]

        # Position distribution (full period)
        pos_days = {}
        for (_, p, _) in positions_list:
            key = 0 if p == 0 else (0.5 if p == 0.5 else (1 if p == 1 else 2))
            pos_days[key] = pos_days.get(key, 0) + 1

        has_0050 = True
        print(f"0050 data: {len(dates)} bars, {dates[0]} ~ {dates[-1]}")
    except Exception as e:
        has_0050 = False
        last_date = "N/A"
        print(f"0050 data unavailable: {e}", file=sys.stderr)

    # ── 00981A MACD Slope ──
    try:
        macd_closes, macd_dates = load_macd_data()
        macd_result = run_macd_slope(macd_closes, macd_dates)
        macd_current = macd_result["current"]  # (Timestamp, pos_float, label)
        macd_trades = macd_result["trades"]  # list of dicts
        in_pos = macd_current[1] == 1.0
        label_981a = macd_current[2]
        price_981a = float(macd_closes[-1])
        if not has_0050:
            last_date = str(macd_dates[-1].strftime("%Y-%m-%d"))

        # Open trade (if still holding)
        open_trade = None
        if in_pos and macd_trades:
            last_t = macd_trades[-1]
            if last_t["reason"] == "OPEN":
                open_trade = last_t

        # Run short strategy
        macd_short_result = run_macd_short(macd_closes, macd_dates)
        macd_short_current = macd_short_result["current"]  # (Timestamp, pos_float, label)
        macd_short_trades = macd_short_result["trades"]
        short_in_pos = macd_short_current[1] == -1.0
        short_label = macd_short_current[2]

        has_macd = True
        print(f"00981A data: {len(macd_dates)} bars, {macd_dates[0]} ~ {macd_dates[-1]}")
    except Exception as e:
        has_macd = False
        print(f"00981A data unavailable: {e}", file=sys.stderr)
        macd_result = None
        macd_short_result = None
        macd_short_trades = []
        short_in_pos = False
        short_label = "FLAT"
        price_981a = 0

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

    # ── 00981A card (LEFT) ──
    if has_macd:
        ind = macd_result["indicators"]
        rsi_now = ind["rsi"][-1]
        hist_now = ind["hist"][-1]
        slope_now = ind["slope"][-1]

        if in_pos:
            sig_detail = (f"RSI: {rsi_now:.1f} | Hist: {hist_now:.4f} | "
                          f"Slope: {slope_now:.5f}")
            if open_trade:
                sig_detail += f" | held {open_trade['days']}d | {pct(open_trade['ret_pct'])}"
        else:
            sig_detail = (f"RSI: {rsi_now:.1f} | Hist: {hist_now:.4f} | "
                          f"Slope: {slope_now:.5f}")

        color_981a = pos_color(label_981a)
        bar_981a = macd_bar_html(in_pos)

        # Short status line
        if short_in_pos:
            # Find open trade for entry info
            short_open = None
            for t in macd_short_trades:
                if t["reason"] == "OPEN":
                    short_open = t
            if short_open:
                short_pnl = short_open["ret_pct"]
                short_days = short_open["days"]
                short_row = (f'<div class="short-row" style="color:#ff8c00;font-weight:600">'
                             f'&#9660; Short: {short_days}d, {pct(short_pnl)}</div>')
            else:
                short_row = '<div class="short-row" style="color:#ff8c00;font-weight:600">&#9660; Short: ACTIVE</div>'
        else:
            short_row = '<div class="short-row" style="color:#666;font-weight:600">&#9660; Short: FLAT</div>'

        macd_card = f'''<div class="card macd-card">
  <div class="card-header"><span class="dot" style="background:#00b0ff"></span> 00981A &middot; MACD Slope</div>
  <div class="signal" style="color:{color_981a}">{label_981a}</div>
  <div class="signal-meta">{price_981a:.2f} | {sig_detail}</div>
  <div style="margin-top:12px">{bar_981a}</div>
  {short_row}
</div>'''

        # 00981A recent trades table — merged long + short, newest first, last 12
        all_trades = []
        for t in macd_trades:
            all_trades.append({**t, "side": "L"})
        for t in macd_short_trades:
            all_trades.append({**t, "side": "S"})
        all_trades.sort(key=lambda t: t["exit_date"])
        display_trades = all_trades[-12:]

        macd_rows = ""
        for t in reversed(display_trades):
            rc = "#ff3d3d" if t["ret_pct"] >= 0 else "#00c853"
            prefix = "&#9660; " if t["side"] == "S" else ""
            bg = ' style="background:rgba(255,140,0,0.08)"' if t["side"] == "S" else ""
            macd_rows += (f'<tr{bg}><td>{prefix}{t["entry_date"].date()}</td><td>{t["exit_date"].date()}</td>'
                          f'<td style="color:{rc};font-weight:600">{pct(t["ret_pct"])}</td>'
                          f'<td>{t["days"]}d</td><td>{t["reason"]}</td></tr>')
        total_count = len(all_trades)
        macd_trades_html = f'''<div class="section macd-section">
  <div class="section-title">00981A &middot; Trades ({total_count} total, &#9660;=short)</div>
  <table><tr><th>Entry</th><th>Exit</th><th>Ret%</th><th>Days</th><th>Exit</th></tr>{macd_rows}</table>
</div>''' if all_trades else ''
    else:
        macd_card = '<div class="card macd-card"><div class="card-header"><span class="dot" style="background:#00b0ff"></span> 00981A &middot; MACD Slope</div><div class="signal" style="color:#808098">Data unavailable</div></div>'
        macd_trades_html = ""

    # ── 0050 card (RIGHT) ──
    if has_0050:
        color_0050 = pos_color(label_0050)
        bar_0050 = alloc_bar_html(pos_0050)
        card_0050 = f'''<div class="card rot-card">
  <div class="card-header"><span class="dot" style="background:#00e676"></span> 0050 / 00631L &middot; Rotation</div>
  <div class="signal" style="color:{color_0050}">{label_0050}</div>
  <div class="signal-meta">0050: {price_1x:.2f} | 00631L: {price_2x:.2f}</div>
  <div style="margin-top:12px">{bar_0050}</div>
</div>'''

        # 0050 trade timeline (newest first)
        def _pos_color(label):
            if "2x" in label:
                return "#ff2d78"
            elif "0050" in label and "50%" not in label:
                return "#00e676"
            elif "50%" in label:
                return "#ff8c00"
            elif "Cash" in label:
                return "#ffffff"
            return "#ccc"
        tl_rows = ""
        for idx, t in enumerate(reversed(bt_trades)):
            tl_rows += (f'<tr><td style="color:#808098">{idx + 1}</td>'
                        f'<td>{t[0].strftime("%Y-%m-%d")}</td>'
                        f'<td><span style="color:{_pos_color(t[1])}">{t[1]}</span>'
                        f' &rarr; <span style="color:{_pos_color(t[2])};font-weight:700">{t[2]}</span></td></tr>')
        timeline_html = f'''<div class="section" style="margin-top:20px">
  <div class="section-title">0050 &middot; Trade Timeline ({len(bt_trades)} trades since {BT_START})</div>
  <table><tr><th>#</th><th>Date</th><th>Position</th></tr>{tl_rows}</table>
</div>''' if bt_trades else ''

        # Position distribution
        total = sum(pos_days.get(k, 0) for k in [2, 1, 0.5, 0]) or 1
        dist_order = [2, 1, 0.5, 0]
        dist_labels = {2: "100% 00631L", 1: "100% 0050", 0.5: "50% 0050", 0: "Cash (or Bond)"}
        dist_colors = {2: "linear-gradient(90deg,#ff2d78,#ff6b9d)",
                       1: "linear-gradient(90deg,#00e676,#69f0ae)",
                       0.5: "linear-gradient(90deg,#ff8c00,#ffab40)",
                       0: "linear-gradient(90deg,#808098,#5a5a6e)"}
        segs = ""
        legend_items = ""
        for k in dist_order:
            d = pos_days.get(k, 0)
            if d == 0:
                continue
            w = d / total * 100
            segs += f'<div class="ab-s" style="width:{w:.1f}%;background:{dist_colors[k]}">{dist_labels[k]} {d}d</div>'
            legend_items += f'<span class="lg"><span class="sw" style="background:{dist_colors[k]}"></span>{dist_labels[k]} {d}d</span>'
        dist_html = f'''<div class="section" style="margin-top:20px">
  <div class="section-title">0050 &middot; Position Distribution</div>
  <div class="ab" style="height:28px">{segs}</div>
  <div class="legend">{legend_items}</div>
</div>'''
    else:
        card_0050 = '<div class="card rot-card"><div class="card-header"><span class="dot" style="background:#00e676"></span> 0050 / 00631L &middot; Rotation</div><div class="signal" style="color:#808098">Data unavailable</div></div>'
        timeline_html = ""
        dist_html = ""

    html = f'''<!DOCTYPE html>
<html lang="zh-TW">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>TW50Rotation</title>
<style>
* {{ margin:0; padding:0; box-sizing:border-box; }}
body {{ font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
  background:#000; min-height:100vh;
  color:#e8eaf6; padding:24px 16px; }}
.wrap {{ max-width:900px; margin:0 auto; }}
h1 {{ font-size:1.7rem; font-weight:700; margin-bottom:4px;
  background:linear-gradient(90deg,#40c4ff,#69f0ae,#ff6b9d);
  -webkit-background-clip:text; -webkit-text-fill-color:transparent; }}
.sub {{ color:#8e99a4; font-size:.82rem; margin-bottom:20px; }}
.cards {{ display:flex; gap:16px; flex-wrap:wrap; }}
.card {{ flex:1; min-width:280px; border-radius:14px; padding:20px;
  backdrop-filter:blur(12px); border:1px solid rgba(255,255,255,.12); }}
.macd-card {{ background:linear-gradient(135deg,rgba(0,176,255,.18),rgba(64,196,255,.06));
  border-color:rgba(0,176,255,.25); }}
.rot-card {{ background:linear-gradient(135deg,rgba(0,230,118,.15),rgba(105,240,174,.05));
  border-color:rgba(0,230,118,.2); }}
.card-header {{ font-size:.72rem; text-transform:uppercase; letter-spacing:.08em;
  color:#8e99a4; font-weight:600; margin-bottom:10px; display:flex; align-items:center; gap:6px; }}
.dot {{ width:8px; height:8px; border-radius:50%; display:inline-block; }}
.signal {{ font-size:1.6rem; font-weight:700; line-height:1.2; }}
.signal-meta {{ font-size:.82rem; color:#8e99a4; margin-top:6px; }}
.ab {{ display:flex; border-radius:6px; overflow:hidden; font-size:.72rem; font-weight:600;
  color:#fff; line-height:26px; height:26px; margin-top:4px; }}
.ab-s {{ padding:0 10px; white-space:nowrap; overflow:hidden; }}
.ab-s:last-child {{ border-radius:0 6px 6px 0; }}
.ab-s:first-child {{ border-radius:6px 0 0 6px; }}
.ab-s:only-child {{ border-radius:6px; }}
.section {{ margin-top:20px; }}
.macd-section {{ max-width:540px; }}
.section-title {{ font-size:.82rem; font-weight:600; color:#8e99a4; margin-bottom:10px;
  text-transform:uppercase; letter-spacing:.05em; }}
table {{ width:100%; border-collapse:collapse; font-size:.82rem; }}
th {{ text-align:left; color:#8e99a4; font-weight:500; padding:6px 8px;
  border-bottom:1px solid rgba(255,255,255,.1); }}
td {{ padding:6px 8px; border-bottom:1px solid rgba(255,255,255,.05); }}
tr:last-child td {{ border-bottom:none; }}
.legend {{ display:flex; flex-wrap:wrap; gap:12px; margin-top:10px; font-size:.75rem; color:#8e99a4; }}
.sw {{ width:12px; height:12px; border-radius:3px; display:inline-block; vertical-align:middle;
  margin-right:4px; }}
.lg {{ display:flex; align-items:center; }}
footer {{ text-align:center; margin-top:28px; font-size:.72rem; color:#62727b; }}
@media (max-width:600px) {{
  .cards {{ flex-direction:column; }}
  .signal {{ font-size:1.3rem; }}
}}
</style>
</head>
<body>
<div class="wrap">
<h1>TW50Rotation</h1>
<div class="sub">00981A MACD Slope &middot; 0050/00631L Rotation &middot; {last_date}</div>

<div class="cards">
{macd_card}
{card_0050}
</div>

{macd_trades_html}

{timeline_html}

{dist_html}

<footer>Generated {now_str} | Data {last_date} | TW50Rotation</footer>
</div>
</body>
</html>'''

    OUT_DIR.mkdir(exist_ok=True)
    out_path = OUT_DIR / "index.html"
    out_path.write_text(html, encoding="utf-8")
    print(f"Report saved \u2192 {out_path}")
    if has_0050:
        print(f"  0050: {label_0050} | Full: {pct(metrics['total_ret'])} vs B&H {pct(metrics['total_bh'])} | MDD {metrics['mdd']:.1f}%")
    if has_macd:
        print(f"  00981A: {label_981a}")


if __name__ == "__main__":
    main()
