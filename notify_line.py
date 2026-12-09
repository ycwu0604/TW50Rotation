"""
LINE Notification for TW50Rotation
===================================
Sends position-change alerts and daily summaries via LINE Messaging API.

Environment variables:
    LINE_CHANNEL_ACCESS_TOKEN : Long-lived channel access token
    LINE_USER_ID              : Recipient's LINE userId (Uxxxx...)
                                (optional: LINE_USER_ID_2 for a second recipient)

Usage:
    from notify_line import send_position_alert, send_daily_summary
    send_position_alert(prev_label, new_label, price_1x, price_2x, date_str, reason)
    send_daily_summary(position_label, price_1x, price_2x, date_str)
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
━━━━━━━━━━━━━━━━
{prev_label}  →  {new_label}
━━━━━━━━━━━━━━━━
0050: ${p1x}
00631L: ${p2x}
📅 {date}
{reason}
━━━━━━━━━━━━━━━━"""

SUMMARY_TEMPLATE = """\
📊 TW50Rotation {date}
━━━━━━━━━━━━━━━━
倉位: {label}
0050: ${p1x}
00631L: ${p2x}
━━━━━━━━━━━━━━━━"""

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

def send_position_alert(prev_label: str, new_label: str,
                        price_1x: float, price_2x: float,
                        date_str: str, reason: str = "") -> bool:
    """Send a position-change alert with special rendering."""
    msg = ALERT_TEMPLATE.format(
        prev_label=prev_label,
        new_label=new_label,
        p1x=f"{price_1x:.2f}",
        p2x=f"{price_2x:.2f}",
        date=date_str,
        reason=reason,
    )
    print(f"[LINE] Position alert: {prev_label} → {new_label}")
    return _send_line(msg)


def send_daily_summary(position_label: str,
                       price_1x: float, price_2x: float,
                       date_str: str) -> bool:
    """Send a daily status summary (no position change)."""
    msg = SUMMARY_TEMPLATE.format(
        label=position_label,
        p1x=f"{price_1x:.2f}",
        p2x=f"{price_2x:.2f}",
        date=date_str,
    )
    print(f"[LINE] Daily summary: {position_label}")
    return _send_line(msg)
