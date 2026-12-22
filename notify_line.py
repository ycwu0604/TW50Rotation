"""
LINE Notification for TW50Rotation (0050 rotation + 00981A MACD slope)
=======================================================================
Sends combined alerts and daily summaries via LINE Messaging API.

Environment variables:
    LINE_CHANNEL_ACCESS_TOKEN : Long-lived channel access token
    LINE_USER_ID              : Recipient's LINE userId (Uxxxx...)
                                (optional: LINE_USER_ID_2 for a second recipient)

Usage:
    from notify_line import send_combined_alert, send_combined_summary
"""

import html
import os
import re
import requests

LINE_MULTICAST_API = "https://api.line.me/v2/bot/message/multicast"
TEXT_LIMIT = 5000

# ── Message Templates ──────────────────────────────────────────────────

ALERT_TEMPLATE = """\
🚨 TW50Rotation 倉位變更
──────────
[0050] {prev_0050} → {new_0050}
[00981A] {prev_macd} → {new_macd}
[Short] {prev_short} → {new_short}
──────────
0050: ${p1x} | 00631L: ${p2x}
00981A: ${p981a}
📅 {date}
{reason}
──────────"""

SUMMARY_TEMPLATE = """\
📊 TW50Rotation {date}
──────────
[0050] {label_0050}
[00981A] {label_macd}
[Short] {label_short}
──────────
0050: ${p1x} | 00631L: ${p2x}
00981A: ${p981a}
──────────"""

# ── Core Send ──────────────────────────────────────────────────────────

def _send_line(text: str) -> bool:
    """Push a text message to all configured LINE user IDs."""
    token = os.environ.get("LINE_CHANNEL_ACCESS_TOKEN", "")
    if not token:
        print("  [WARN] LINE_CHANNEL_ACCESS_TOKEN not set (skip LINE)")
        return False

    user_ids = []
    for var in ("LINE_USER_ID", "LINE_USER_ID_2"):
        v = os.environ.get(var, "")
        if v:
            user_ids.append(v)
    if not user_ids:
        print("  [WARN] No LINE_USER_ID set (skip LINE)")
        return False

    if not text:
        print("  [WARN] LINE text empty (skip)")
        return False

    body = {"to": user_ids, "messages": [{"type": "text", "text": text[:TEXT_LIMIT]}]}
    try:
        r = requests.post(
            LINE_MULTICAST_API,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            json=body,
            timeout=10,
        )
        if r.status_code != 200:
            print(f"  [ERR] LINE API: HTTP {r.status_code}: {r.text}")
            return False
        print(f"  [LINE] {r.text[:200]}")
    except Exception as e:
        print(f"  [ERR] LINE send failed: {e}")
        return False
    return True


# ── Public API ─────────────────────────────────────────────────────────

def send_combined_alert(
    prev_0050: str, new_0050: str,
    prev_macd: str, new_macd: str,
    prev_short: str, new_short: str,
    price_1x: float, price_2x: float, price_981a: float,
    date_str: str, reason: str = ""
) -> bool:
    """Send a position-change alert for all strategies."""
    msg = ALERT_TEMPLATE.format(
        prev_0050=prev_0050,
        new_0050=new_0050,
        prev_macd=prev_macd,
        new_macd=new_macd,
        prev_short=prev_short,
        new_short=new_short,
        p1x=f"{price_1x:.2f}",
        p2x=f"{price_2x:.2f}",
        p981a=f"{price_981a:.2f}",
        date=date_str,
        reason=reason,
    )
    print(f"[LINE] Alert: 0050 {prev_0050}→{new_0050} | 00981A {prev_macd}→{new_macd} | Short {prev_short}→{new_short}")
    return _send_line(msg)


def send_combined_summary(
    label_0050: str, label_macd: str, label_short: str,
    price_1x: float, price_2x: float, price_981a: float,
    date_str: str
) -> bool:
    """Send a daily status summary for all strategies (no position change)."""
    msg = SUMMARY_TEMPLATE.format(
        label_0050=label_0050,
        label_macd=label_macd,
        label_short=label_short,
        p1x=f"{price_1x:.2f}",
        p2x=f"{price_2x:.2f}",
        p981a=f"{price_981a:.2f}",
        date=date_str,
    )
    print(f"[LINE] Summary: 0050 {label_0050} | 00981A {label_macd} | Short {label_short}")
    return _send_line(msg)
