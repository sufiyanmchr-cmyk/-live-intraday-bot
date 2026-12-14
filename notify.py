import os
import requests

def send(text):
    tok, chat = os.environ.get("TG_TOKEN"), os.environ.get("TG_CHAT_ID")
    if not tok or not chat:
        print(text); return
    try:
        requests.post(f"https://api.telegram.org/bot{tok}/sendMessage",
                      data={"chat_id": chat, "text": text[:4000]}, timeout=20)
    except Exception as e:
        print("telegram failed:", e); print(text)

def fmt_signal(s):
    arrow = "🟢 LONG" if s.side == "LONG" else "🔴 SHORT"
    t = s.time[11:16]
    if s.skip_beyond:
        risk = s.risk
        worst_rr = abs(s.target - s.skip_beyond) / (abs(s.skip_beyond - s.sl) or 1)
        side_word = "above" if s.side == "LONG" else "below"
        chase = f"Do NOT chase: skip if price is already {side_word} ₹{s.skip_beyond:.2f} (reward:risk there is only {worst_rr:.1f}).\n"
    else:
        chase = ""
    return (f"{arrow} {s.sym}  (signal {t} IST)\n"
            f"Entry ≈ ₹{s.entry:.2f} | SL ₹{s.sl:.2f} | Target ₹{s.target:.2f}\n"
            f"Qty {s.qty} | Risk ₹{s.qty * s.risk:.0f} | Est. costs {s.cost_r:.2f}R\n"
            f"Range {s.or_lo:.2f}–{s.or_hi:.2f} | VWAP {s.vwap:.2f}\n"
            f"{chase}"
            f"Check the live chart, place the stop immediately, exit by 3:15 PM.")

def fmt_closed(s):
    icon = {"TARGET": "✅", "STOP": "❌"}.get(s.status, "⏹")
    return f"{icon} {s.sym} {s.side} closed: {s.status} at ₹{s.exit_price:.2f} | net ₹{s.net_pnl:+,.0f} ({s.net_r:+.2f}R)"
