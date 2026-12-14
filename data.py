"""Market data. YFinanceFeed is free but delayed and unofficial; swap in a broker feed for true live data."""
import pandas as pd
import yfinance as yf
from config import *


def _tidy(df, now=None):
    if df is None: return pd.DataFrame()
    df = df.dropna(subset=["Close"])
    if df.empty: return df
    df = df.copy()
    df.index = (df.index.tz_localize("UTC") if df.index.tz is None else df.index).tz_convert(IST)
    if now is not None:
        df = df[[d.date() == now.date() for d in df.index]]
        df = df[df.index + pd.Timedelta(minutes=1) <= now]      # completed candles only
    return df


def _split(raw, tickers):
    out = {}
    if raw is None or raw.empty: return out
    top = set(raw.columns.get_level_values(0)) if isinstance(raw.columns, pd.MultiIndex) else set()
    for t in tickers:
        try:
            out[t] = raw[t] if t in top else (raw if len(tickers) == 1 else pd.DataFrame())
        except Exception:
            out[t] = pd.DataFrame()
    return out


class YFinanceFeed:
    name = "yfinance (free, delayed, unofficial)"

    def fetch(self, symbols, now):
        tickers = [s + ".NS" for s in symbols] + ["^NSEI"]
        raw = yf.download(tickers, period="1d", interval="1m", group_by="ticker",
                          auto_adjust=True, progress=False, threads=True)
        parts = _split(raw, tickers)
        bars = {s: _tidy(parts.get(s + ".NS"), now) for s in symbols}
        nifty = _tidy(parts.get("^NSEI"), now)
        bars = {s: d for s, d in bars.items() if not d.empty}
        latest = max([d.index[-1] for d in list(bars.values()) + ([nifty] if not nifty.empty else [])], default=None)
        lag = (now - (latest + pd.Timedelta(minutes=1))).total_seconds() / 60 if latest is not None else None
        return bars, nifty, lag

    def history(self, symbols, period="5d"):
        tickers = [s + ".NS" for s in symbols] + ["^NSEI"]
        raw = yf.download(tickers, period=period, interval="1m", group_by="ticker",
                          auto_adjust=True, progress=False, threads=True)
        parts = _split(raw, tickers)
        return {s: _tidy(parts.get(s + ".NS")) for s in symbols}, _tidy(parts.get("^NSEI"))


def nifty_change(nifty):
    if nifty is None or nifty.empty: return 0.0
    return float(nifty["Close"].iloc[-1] / nifty["Open"].iloc[0] - 1)


def save_day(bars_by_sym, nifty, day, folder=DATA_DIR):
    """Archive one day of 1-minute candles to data/YYYY-MM-DD.csv.gz. Returns the path or None."""
    import os
    frames = []
    items = list(bars_by_sym.items()) + [("NIFTY", nifty)]
    for sym, df in items:
        if df is None or df.empty: continue
        df = df[[ts.date() == day for ts in df.index]]
        if df.empty: continue
        out = df[["Open", "High", "Low", "Close", "Volume"]].copy()
        out.insert(0, "symbol", sym)
        out.index.name = "time"
        frames.append(out)
    if not frames: return None
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{day}.csv.gz")
    pd.concat(frames).to_csv(path, compression="gzip")
    return path
