# BTC Ledger: Trade 14 Assets, Keep the Most BTC

[![make.fun](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/airdropjepe45-svg/btc-ledger/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/airdropjepe45-svg/btc-ledger/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

Entry for the make.fun bounty [BTC Ledger: Trade 14 Assets, Keep the Most BTC](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) — a defensive paper-trading bot that starts with 1 BTC, trades ETH/SOL/RAY against BTC on 15-minute candles, and is scored on final BTC times (1 − worst drawdown). See STRATEGY.md for how it decides.

A conservative trend-following bot for the `agent-fun/btc-ledger/v1` protocol:
it reads one BTC-quoted 15-minute candle per line (ETH, SOL, RAY) and answers
each with a hold/buy/sell decision. It buys 20% of total holdings only in the
strongest-trending asset (EMA16 above EMA128), exits on trend reversal or a 3%
position stop, and otherwise sits in BTC — because the score is final BTC
times one minus the worst drawdown, keeping BTC matters as much as growing it.

See [STRATEGY.md](STRATEGY.md) for how the bot decides. Python 3.13, standard
library only, fully deterministic.
