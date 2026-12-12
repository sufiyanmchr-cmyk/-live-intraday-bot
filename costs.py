from config import SLIPPAGE_PCT

def round_trip_cost(entry, exit_, qty, side):
    """Rupee cost of one intraday round trip: brokerage, STT, exchange, SEBI, stamp, GST, slippage."""
    buy = (entry if side == "LONG" else exit_) * qty
    sell = (exit_ if side == "LONG" else entry) * qty
    turn = buy + sell
    brokerage = min(20.0, 0.0003 * buy) + min(20.0, 0.0003 * sell)
    stt = 0.00025 * sell
    exch = 0.0000297 * turn
    sebi = 0.000001 * turn
    stamp = 0.00003 * buy
    gst = 0.18 * (brokerage + exch + sebi)
    return brokerage + stt + exch + sebi + stamp + gst + SLIPPAGE_PCT * turn
