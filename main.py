"""BTC Ledger entry: conservative slow-trend follower on BTC-quoted 15-minute candles.

Protocol agent-fun/btc-ledger/v1: one JSON candle per stdin line, one JSON decision
per line on stdout, flushed immediately. Prices are integer strings in pBTC per unit.

Strategy (see STRATEGY.md): per asset, an EMA(16)/EMA(128) trend filter on closes.
Buy 20% of total holdings only in the single asset with the strongest trend
(fast/slow EMA ratio) while that trend is up; exit the whole position when the
trend turns down or the position's value falls 3% below its entry value. If no
trade has filled by step 250, one small round-trip guarantees prize eligibility.
The bot replicates the engine's integer fill math from the candle stream, so it
always knows its BTC balance and positions. Deterministic; stdlib only.
"""

import json
import sys

STEP_MS = 15 * 60_000
PBTC = 10**12
QTY = 10**12
ASSETS = ("ETH", "SOL", "RAY")

FAST = 16
SLOW = 128
BUY_PCT = 20
STOP = 0.03
FALLBACK_STEP = 250
HOLD = {"action": "hold"}


def value(qty, price):
    return qty * price // QTY


def after_fee(x):
    return x * 9970 // 10000


def ema(closes, n):
    k = 2.0 / (n + 1)
    e = float(closes[0])
    for v in closes[1:]:
        e = v * k + e * (1.0 - k)
    return e


class Bot:
    def __init__(self):
        self.btc = PBTC
        self.qty = {a: 0 for a in ASSETS}
        self.latest = {}
        self.closes = {a: [] for a in ASSETS}
        self.pending = []  # (asset, side, amount, decided_t)
        self.entry_val = {a: None for a in ASSETS}
        self.trades_filled = 0
        self.step = -1
        self.last_t = None
        self.fb_buy_step = None

    def equity(self):
        e = self.btc
        for a, q in self.qty.items():
            if q > 0:
                e += value(q, self.latest[a])
        return e

    def apply_fills(self, asset, t, open_):
        """Apply this asset's pending order, which fills at this candle's open when
        this is the very next step; a later candle means it was rejected."""
        still = []
        for a, side, amount, dt in self.pending:
            if a == asset and t == dt + STEP_MS:
                if side == "buy":
                    q = after_fee(amount) * QTY // open_
                    if q > 0:
                        self.btc -= amount
                        self.qty[a] += q
                        self.trades_filled += 1
                else:
                    self.btc += after_fee(value(amount, open_))
                    self.qty[a] -= amount
                    self.trades_filled += 1
            elif a == asset and t > dt + STEP_MS:
                pass  # rejected: no candle at the next step
            else:
                still.append((a, side, amount, dt))
        self.pending = still

    def pending_side(self, asset):
        for p in self.pending:
            if p[0] == asset:
                return p[1]
        return None

    def buy(self, asset, pct, t):
        want = self.equity() * pct // 100
        waiting = sum(p[2] for p in self.pending if p[1] == "buy")
        if want <= 0 or want > self.btc - waiting:
            return HOLD
        self.pending.append((asset, "buy", want, t))
        return {"action": "buy", "pct": pct}

    def sell_all(self, asset, t):
        if self.qty[asset] <= 0:
            return HOLD
        self.pending.append((asset, "sell", self.qty[asset], t))
        return {"action": "sell", "pct": 100}

    def trend(self, asset):
        closes = self.closes[asset]
        if len(closes) < SLOW + 1:
            return None
        return ema(closes, FAST) / ema(closes, SLOW) - 1.0

    def decide(self, asset, t, open_, close):
        if t != self.last_t:
            self.last_t = t
            self.step += 1
        self.apply_fills(asset, t, open_)
        self.latest[asset] = close
        self.closes[asset].append(close)

        # Eligibility fallback: at least one filled trade is required for a prize.
        if self.trades_filled == 0 and asset == "ETH":
            if (
                self.fb_buy_step is None
                and self.step >= FALLBACK_STEP
                and self.qty[asset] == 0
                and not self.pending_side(asset)
            ):
                self.fb_buy_step = self.step
                return self.buy(asset, BUY_PCT, t)
            if self.qty[asset] > 0 and self.fb_buy_step is not None:
                if self.step >= self.fb_buy_step + 2 and not self.pending_side(asset):
                    return self.sell_all(asset, t)
                return HOLD
            if self.fb_buy_step is not None and self.step > self.fb_buy_step + 1 and not self.pending_side(asset):
                self.fb_buy_step = None  # buy never filled (gap); retry

        tr = self.trend(asset)
        if tr is None:
            return HOLD
        up = tr > 0.0

        if self.qty[asset] > 0:
            val = value(self.qty[asset], close)
            if self.entry_val[asset] is None:
                self.entry_val[asset] = val
            stopped = val < self.entry_val[asset] * (1.0 - STOP)
            if (stopped or not up) and not self.pending_side(asset):
                self.entry_val[asset] = None
                return self.sell_all(asset, t)
            return HOLD

        if up and not self.pending_side(asset):
            # Only the strongest-trending asset is bought.
            for other in ASSETS:
                if other == asset:
                    continue
                otr = self.trend(other)
                if otr is not None and otr > tr:
                    return HOLD
            return self.buy(asset, BUY_PCT, t)
        return HOLD


def parse(line):
    try:
        c = json.loads(line)
    except (ValueError, RecursionError):
        return None
    if not isinstance(c, dict):
        return None
    asset, t, open_, close = c.get("asset"), c.get("t"), c.get("open"), c.get("close")
    if not isinstance(asset, str) or type(t) is not int:
        return None
    if not (
        isinstance(open_, str)
        and open_.isascii()
        and open_.isdigit()
        and isinstance(close, str)
        and close.isascii()
        and close.isdigit()
    ):
        return None
    if len(open_) > 20 or len(close) > 20:
        return None
    o, k = int(open_), int(close)
    if o <= 0 or k <= 0:
        return None
    return asset, t, o, k


def main():
    bot = Bot()
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        parsed = parse(line)
        if parsed is None or parsed[0] not in ASSETS:
            # Unreadable line, or an asset outside the traded universe: hold, stay in lockstep.
            decision = HOLD
        else:
            decision = bot.decide(*parsed)
        out.write(json.dumps(decision, separators=(",", ":")) + "\n")
        out.flush()


main()
