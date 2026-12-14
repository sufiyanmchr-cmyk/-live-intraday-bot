# Live intraday alert bot

Scans 30 liquid NSE stocks **every minute** from 9:25 to 3:15 PM IST and sends a Telegram alert when an
opening-range breakout (with VWAP, volume and Nifty filters) appears. It also tracks every alert to its
exit and reports the result **after real costs**, so you build honest live statistics.

## Setup (10 minutes)
1. Create a new GitHub repo, upload all these files (keep the `.github/workflows/live.yml` path).
2. Settings → Secrets and variables → Actions: add secrets `TG_TOKEN` and `TG_CHAT_ID` (same bot as before is fine).
3. Actions tab → `live-intraday` → Run workflow to test. It starts at 9:25 AM IST on weekdays by itself.

**Make the repo public.** The job runs about 6 hours a day, which is about 7,900 minutes a month. Public repos
get this free; private repos get only 2,000 free minutes. Your secrets stay hidden either way.

## What the bot saves each day
- `signals_log.csv`: every closed alert with its result after costs.
- `state.json`: today's alerts and open trades, so a restart does not forget them or repeat alerts.
- `data/YYYY-MM-DD.csv.gz`: the day's 1-minute candles for all stocks. Over months this becomes your own backtest data.
- `watchdog.yml` messages you at 9:45 AM IST if the scanner did not start or stopped early.

## Honest limits
- **Data**: the free yfinance feed is unofficial and can lag several minutes. The bot pauses new signals when
  the feed is more than 3 minutes behind and tells you. For real live data, use a broker feed
  (Angel One SmartAPI, Fyers or Upstox have free APIs) and add a class with the same `fetch()` method as
  `YFinanceFeed` in `data.py`.
- **Always-on alternative**: GitHub can start late and is not built for this. A small always-on machine
  (Oracle Cloud free VM, a cheap VPS or a Raspberry Pi) running `python main.py` under systemd is more reliable.
- **Costs decide everything at small size**: on ₹25,000 a round trip costs roughly 0.17% of traded value,
  so only trades with stops of about 0.8% or wider are worth taking. The bot enforces this.
- **No edge is proven.** Run `python main.py --replay` (last ~5 days only) as a sanity check, then paper trade
  for 6 to 8 weeks and read `signals_log.csv` before risking real money. Trade by hand from the alerts; this bot
  never places orders.

## Files
`config.py` settings | `strategy.py` signals + tracking | `costs.py` charges | `data.py` feed |
`notify.py` Telegram | `main.py` loop | `test_engine.py` simulated-day test
