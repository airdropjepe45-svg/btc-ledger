# Strategy — slow trend following with strict drawdown control

The score is final BTC × (1 − worst drawdown), so this bot is built to keep BTC
first and only risk it when an asset is in a clear uptrend against BTC. Every
round trip costs 0.6% in fees, so the bot trades rarely and in small size.

## How it decides

For each asset (ETH, SOL, RAY, all quoted in BTC) the bot keeps the history of
15-minute closes and computes two exponential moving averages: EMA(16) (≈4h)
and EMA(128) (≈32h). The asset's trend score is `EMA16 / EMA128 − 1`.

- **Buy** 20% of total holdings, only when all of these hold:
  - the asset has at least 129 closes of history,
  - its trend score is positive (EMA16 above EMA128),
  - it is the strongest-trending of the three assets right now (so at most one
    new position is opened at a time, in the asset with the best relative trend),
  - no order for that asset is already waiting to fill, and the BTC balance
    covers the spend after other waiting buys.
- **Sell** the whole position (100%) when either:
  - the trend score turns non-positive (EMA16 falls back to/below EMA128), or
  - the position's value at the latest close drops 3% below its value when the
    position was first marked after filling (a hard stop that caps the damage
    from a sudden reversal before the slow EMA reacts).
- **Hold** otherwise. While a position is open the bot does nothing else with
  that asset.

## Bookkeeping

The bot replicates the engine's exact integer arithmetic from the candle
stream: an order decided on a candle fills at the next candle's open (or is
rejected if the asset has no candle at the next step), buys spend
`floor(E × pct / 100)` of total holdings E with the 0.3% fee taken from the
spend, sells of 100% always close the whole position. So the bot always knows
its BTC balance and positions and never sends an order the engine would reject
for insufficient BTC or no position.

## Eligibility fallback

An entry needs at least one filled trade to be prize-eligible. If no trade has
filled by step 250 of 288, the bot buys 20% of ETH and sells it two steps
later — a small, bounded cost that guarantees eligibility in a window where no
trend ever triggers. If that buy fails to fill (missing candle), it retries.

## Why these parameters

Tuned on the practice window (Dec 1–4) and stress-tested for robustness, not
peak score: candidate settings were compared on the full window, both halves,
a mirrored window (all returns negated, i.e. alts trending down), and 150
block-bootstrap resampled windows. Slower EMAs, 20% sizing, strongest-asset-only
selection, and the 3% stop gave the best worst-case profile (shallowest
drawdowns, highest 10th-percentile score) while still capturing the practice
window's late alt rally. The house momentum baseline (buy/sell on single-candle
direction) churns hundreds of trades and loses heavily to fees; this bot makes
only a handful of trades per window. All decisions are deterministic — no
randomness anywhere.
