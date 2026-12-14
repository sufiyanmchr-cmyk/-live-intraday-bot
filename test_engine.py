import numpy as np, pandas as pd, datetime as dt
from config import *
from strategy import Session, stats

def day_bars(kind, day=dt.date(2026, 12, 11), seed=1):
    rng = np.random.default_rng(seed)
    idx = pd.date_range(dt.datetime.combine(day, dt.time(9, 15), IST), periods=375, freq="1min")
    p, rows = 1000.0, []
    for i, t in enumerate(idx):
        if i < 15: drift, vol = 0, 3000                      # opening range ~ 997-1003
        elif kind == "up" and 20 <= i < 60: drift, vol = 1.8, 9000   # clean breakout and run
        elif kind == "down" and 20 <= i < 60: drift, vol = -1.8, 9000
        else: drift, vol = 0, 3000
        o = p; p = p + drift + rng.normal(0, 0.8)
        if i < 15: p = 1000 + rng.normal(0, 2.4)
        rows.append((o, max(o, p) + .3, min(o, p) - .3, p, vol * rng.uniform(.8, 1.2)))
    return pd.DataFrame(rows, index=idx, columns=["Open", "High", "Low", "Close", "Volume"])

if __name__ == "__main__":
    for kind in ["up", "down", "flat"]:
        df = day_bars(kind); ses = Session(df.index[0].date()); msgs = []
        for m in range(9 * 60 + 31, 15 * 60 + 16):
            now = dt.datetime.combine(df.index[0].date(), dt.time(m // 60, m % 60), IST)
            b = {"TEST": df[df.index + pd.Timedelta(minutes=1) <= now]}
            new, closed = ses.step(now, b, 0.0)
            msgs += [("NEW", s.side, s.time[11:16], round(s.entry, 1), round(s.sl, 1), round(s.target, 1), s.qty, round(s.cost_r, 2)) for s in new]
            msgs += [("CLOSED", s.status, round(s.net_r, 2), round(s.net_pnl)) for s in closed]
        print(kind, msgs, "|", stats(ses.closed))
