"""Live 1-minute scanner.   python main.py            -> live loop
                           python main.py --replay   -> run the same engine on the last few days
                           python main.py --once     -> one cycle (for testing)
                           python main.py --test     -> send one Telegram test message"""
import sys, os, csv, time, traceback
import datetime as dt
from config import *
from data import YFinanceFeed, nifty_change, save_day
from strategy import Session, stats
from notify import send, fmt_signal, fmt_closed


def now_ist(): return dt.datetime.now(IST)

def log_trades(trades):
    new = not os.path.exists(LOG_FILE)
    with open(LOG_FILE, "a", newline="") as f:
        w = csv.writer(f)
        if new: w.writerow(["date", "sym", "side", "signal_time", "entry", "sl", "target", "qty",
                            "status", "exit_price", "net_pnl", "net_r", "cost_r"])
        for s in trades:
            w.writerow([s.time[:10], s.sym, s.side, s.time[11:16], f"{s.entry:.2f}", f"{s.sl:.2f}",
                        f"{s.target:.2f}", s.qty, s.status, f"{s.exit_price:.2f}",
                        f"{s.net_pnl:.2f}", f"{s.net_r:.3f}", f"{s.cost_r:.3f}"])

def sleep_to_next_minute(offset=4):
    time.sleep(60 - time.time() % 60 + offset)

def cycle(feed, ses, warned):
    now = now_ist()
    bars, nifty, lag = feed.fetch(UNIVERSE, now)
    if lag is None:
        print(f"{now:%H:%M} no data yet"); return warned, False
    fresh = lag <= MAX_FEED_LAG_MIN
    if not fresh and not warned:
        send(f"⚠️ Data feed is {lag:.0f} min behind. New signals paused until it catches up."); warned = True
    if fresh: warned = False
    new, closed = ses.step(now, bars, nifty_change(nifty), allow_new=fresh)
    for s in new: send(fmt_signal(s))
    for s in closed: send(fmt_closed(s))
    if closed: log_trades(closed)
    ses.save()
    print(f"{now:%H:%M} lag {lag:.1f}m | stocks {len(bars)} | open {len(ses.open)} | signals today {len(ses.sent)}")
    return warned, True

def archive_day(feed, day):
    """Save today's full 1-minute candles so we can backtest on months of real data later."""
    try:
        bars, nifty = feed.history(UNIVERSE, "1d")
        path = save_day(bars, nifty, day)
        print(f"Archived candles to {path}" if path else "No candles to archive.")
    except Exception as e:
        print("Archive failed:", e)

def live(once=False):
    now = now_ist()
    if now.weekday() >= 5: print("Weekend."); return
    if not once and now.time() >= LOOP_END:
        print("Session already over; nothing to do (stops a re-run from sending a second summary)."); return
    ses, feed, warned = Session.load(now.date()), YFinanceFeed(), False
    if now.time() < LOOP_START:
        wait = (dt.datetime.combine(now.date(), LOOP_START, IST) - now).total_seconds()
        print(f"Waiting {wait / 60:.0f} min for the session"); time.sleep(max(0, wait))
    if not once and not ses.sent and not ses.closed:
        send(f"🤖 Live scanner on. Feed: {feed.name}. Watching {len(UNIVERSE)} stocks every minute.")
    elif not once:
        send(f"🔄 Scanner restarted. Restored {len(ses.sent)} signals and {len(ses.open)} open trades from earlier today.")
    no_data = errors = 0
    try:
        while True:
            now = now_ist()
            if now.time() >= LOOP_END or once and no_data: break
            try:
                warned, got = cycle(feed, ses, warned)
                no_data = 0 if got else no_data + 1
                errors = 0
            except Exception as e:                      # one bad fetch must never kill the day
                errors += 1
                print(f"{now:%H:%M} cycle error ({errors}): {e}"); traceback.print_exc()
                if errors == MAX_CONSEC_ERRORS:
                    send(f"⚠️ Scanner has failed {errors} cycles in a row ({type(e).__name__}). Still retrying every minute.")
                if once: break
            if now.time() > dt.time(9, 40) and no_data >= 5 and not ses.sent:
                print("No market data (holiday?). Exiting."); return
            if once: break
            sleep_to_next_minute()
        if not once:
            send("📊 Day summary: " + stats(ses.closed) + (f"\nStill open: {', '.join(s.sym for s in ses.open)}" if ses.open else ""))
            ses.save()
    finally:
        if not once and now_ist().time() >= dt.time(15, 0):
            archive_day(feed, now_ist().date())

def replay():
    feed = YFinanceFeed()
    hist, nifty = feed.history(UNIVERSE, "5d")
    days = sorted({d.date() for df in hist.values() for d in df.index})
    allt = []
    for day in days:
        ses = Session(day)
        for m in range(9 * 60 + 31, 15 * 60 + 16):
            now = dt.datetime.combine(day, dt.time(m // 60, m % 60), IST)
            cut = lambda df: df[[d.date() == day for d in df.index]].loc[lambda x: x.index + dt.timedelta(minutes=1) <= now]
            bars = {s: cut(df) for s, df in hist.items() if not df.empty}
            ses.step(now, bars, nifty_change(cut(nifty)))
        print(day, stats(ses.closed)); allt += ses.closed
    print("\nALL:", stats(allt))
    print("Only the last few days of 1-minute data exist on the free feed. This is a sanity check, not proof of an edge.")

if __name__ == "__main__":
    if "--test" in sys.argv:
        send("✅ Test message from live-intraday-bot. Telegram is working.")
        sys.exit()
    if "--replay" in sys.argv: replay()
    else: live(once="--once" in sys.argv)
