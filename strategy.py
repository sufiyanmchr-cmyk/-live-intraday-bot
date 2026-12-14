"""Signal engine + session tracker. The same code runs live and in replay."""
import json
import datetime as dt
from dataclasses import dataclass, asdict
import pandas as pd
from config import *
from costs import round_trip_cost


@dataclass
class Signal:
    sym: str
    side: str
    time: str            # ISO time of the bar that triggered it
    entry: float
    sl: float
    target: float
    qty: int
    or_hi: float
    or_lo: float
    vwap: float
    cost_r: float
    status: str = "OPEN"
    exit_price: float = 0.0
    exit_time: str = ""
    net_pnl: float = 0.0
    net_r: float = 0.0
    skip_beyond: float = 0.0   # do-not-chase price

    @property
    def risk(self): return abs(self.entry - self.sl)


def evaluate(sym, bars, nifty_ret, used_notional=0.0):
    """bars = today's COMPLETED 1-minute candles (IST index). Returns a Signal or None."""
    if bars is None or bars.empty: return None
    orb = bars.between_time(OR_START, OR_END)
    if len(orb) < OR_MIN_BARS: return None
    orh, orl = float(orb["High"].max()), float(orb["Low"].min())
    rng = orh - orl
    if orh <= 0 or rng <= 0 or not (OR_MIN_PCT <= rng / orh <= OR_MAX_PCT): return None
    after = bars.between_time("09:30", "15:30")
    if len(after) < CONFIRM_BARS: return None
    t_last = after.index[-1]
    if t_last.time() > LAST_SIGNAL_BAR: return None
    tp = (bars["High"] + bars["Low"] + bars["Close"]) / 3
    cv = bars["Volume"].cumsum()
    if cv.iloc[-1] <= 0: return None
    vw = float(((tp * bars["Volume"]).cumsum() / cv).iloc[-1])
    recent = after.tail(CONFIRM_BARS)
    base = bars["Volume"].iloc[-(CONFIRM_BARS + 15):-CONFIRM_BARS]
    if base.empty or base.mean() <= 0: return None
    if recent["Volume"].mean() < VOL_MULT * base.mean(): return None
    prior_close = float(after["Close"].iloc[-(CONFIRM_BARS + 1)]) if len(after) > CONFIRM_BARS else None
    c = float(recent["Close"].iloc[-1])

    if (recent["Close"] > orh).all() and c > vw and nifty_ret > -NIFTY_BLOCK \
            and (c - orh) < MAX_EXT * rng and (prior_close is None or prior_close <= orh):
        side, sl = "LONG", orl
    elif (recent["Close"] < orl).all() and c < vw and nifty_ret < NIFTY_BLOCK \
            and (orl - c) < MAX_EXT * rng and (prior_close is None or prior_close >= orl):
        side, sl = "SHORT", orh
    else:
        return None

    risk = abs(c - sl)
    if not (MIN_RISK_PCT <= risk / c <= MAX_RISK_PCT): return None
    room = CAPITAL * LEVERAGE - used_notional
    qty = min(int(CAPITAL * RISK_PCT // risk), int(room // c))
    if qty < 1: return None
    cost_r = round_trip_cost(c, c, qty, side) / (qty * risk)
    if cost_r > MAX_COST_R: return None
    tg = c + RR * risk if side == "LONG" else c - RR * risk
    sig = Signal(sym, side, t_last.isoformat(), c, sl, tg, qty, orh, orl, vw, cost_r)
    sig.skip_beyond = c + CHASE_R * risk if side == "LONG" else c - CHASE_R * risk
    return sig


def _close(sig, price, when, status):
    gross = (price - sig.entry) * sig.qty * (1 if sig.side == "LONG" else -1)
    cost = round_trip_cost(sig.entry, price, sig.qty, sig.side)
    sig.status, sig.exit_price, sig.exit_time = status, price, when
    sig.net_pnl = gross - cost
    sig.net_r = sig.net_pnl / (sig.qty * sig.risk)


class Session:
    """One trading day: dedupe, limits, open-trade tracking."""
    def __init__(self, day):
        self.day = str(day)
        self.sent, self.open, self.closed = set(), [], []

    @property
    def day_r(self): return sum(s.net_r for s in self.closed)

    def step(self, now, bars_by_sym, nifty_ret, allow_new=True):
        """Call once per minute. Returns (new_signals, newly_closed)."""
        newly_closed = []
        for s in list(self.open):
            df = bars_by_sym.get(s.sym)
            if df is None or df.empty: continue
            fut = df[df.index > pd.Timestamp(s.time)]
            for ts, r in fut.iterrows():
                hit_sl = r["Low"] <= s.sl if s.side == "LONG" else r["High"] >= s.sl
                hit_tg = r["High"] >= s.target if s.side == "LONG" else r["Low"] <= s.target
                if hit_sl: _close(s, s.sl, ts.isoformat(), "STOP"); break      # stop first = conservative
                if hit_tg: _close(s, s.target, ts.isoformat(), "TARGET"); break
            if s.status == "OPEN" and now.time() >= EXIT_TIME:
                _close(s, float(df["Close"].iloc[-1]), now.isoformat(), "TIME EXIT")
            if s.status != "OPEN":
                self.open.remove(s); self.closed.append(s); newly_closed.append(s)

        new = []
        if allow_new and now.time() < EXIT_TIME and self.day_r > DAILY_STOP_R:
            for sym, df in bars_by_sym.items():
                if len(self.sent) >= MAX_SIGNALS_PER_DAY or len(self.open) >= MAX_OPEN: break
                if sym in self.sent: continue
                used = sum(o.entry * o.qty for o in self.open)
                sig = evaluate(sym, df, nifty_ret, used)
                if sig:
                    self.sent.add(sym); self.open.append(sig); new.append(sig)
        return new, newly_closed

    # ---- persistence so a restart mid-day does not forget open trades ----
    def save(self, path=STATE_FILE):
        with open(path, "w") as f:
            json.dump(dict(day=self.day, sent=sorted(self.sent),
                           open=[asdict(s) for s in self.open], closed=[asdict(s) for s in self.closed]), f)

    @classmethod
    def load(cls, day, path=STATE_FILE):
        ses = cls(day)
        try:
            d = json.load(open(path))
            if d.get("day") == str(day):
                ses.sent = set(d["sent"])
                ses.open = [Signal(**x) for x in d["open"]]
                ses.closed = [Signal(**x) for x in d["closed"]]
        except Exception:
            pass
        return ses


def stats(trades):
    if not trades: return "no trades"
    n = len(trades); w = sum(1 for t in trades if t.net_pnl > 0)
    gp = sum(t.net_pnl for t in trades if t.net_pnl > 0); gl = -sum(t.net_pnl for t in trades if t.net_pnl < 0)
    pf = gp / gl if gl > 0 else float("inf")
    return (f"{n} trades | win {w / n * 100:.0f}% | avg {sum(t.net_r for t in trades) / n:+.2f}R | "
            f"PF {pf:.2f} | net ₹{sum(t.net_pnl for t in trades):+,.0f} (after costs)")
