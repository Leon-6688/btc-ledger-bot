# btc-ledger-bot

[![make.fun · BTC Ledger: Trade 14 Assets, Keep the Most BTC](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/Leon-6688/btc-ledger-bot/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/Leon-6688/btc-ledger-bot/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

**btc-ledger-bot** — a trading bot for the make.fun competition [BTC Ledger: Trade 14 Assets, Keep the Most BTC](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4). Starting from 1 BTC of paper money, it trades ETH, SOL and RAY against BTC on 15-minute candles, scored on the BTC it finishes with times one minus its worst drawdown.

## How it works

The bot mostly sits in BTC and only buys on a market-wide surge: after 98 closes of history, it buys 30% of total holdings in an asset (at most once per asset) when the close is above its 96-candle EMA, its 48-candle return is above +3% and its 24-candle return above +1.5%, and at least one other asset is also up more than +2.5% over 48 candles. A position is sold in full when its close falls back below its EMA or 4% below its peak close since entry. A small token trade first (buy 20% of ETH, sell it on the next line) guarantees at least one filled trade. Everything is exact integer math — a fixed-point EMA, returns by cross-multiplication — so two runs give byte-identical decisions. See [STRATEGY.md](STRATEGY.md) for the full reasoning and robustness checks.

## Results

Official `grade-local` on the practice window (Dec 1–4, 2026, 288 steps):

- **Score 1,032,391,292,211 pBTC** — final BTC 1.0512, worst drawdown 1.79%, 5 trades, 0 rejected decisions.
- The kit's momentum baseline scored 620,892,344,722 pBTC on the same window (final 0.7880 BTC, 21.20% drawdown, 440 trades).

## Running it

Python 3.13, standard library only, single file `main.py` at the repository root. It reads one JSON candle per line on stdin and writes exactly one JSON decision per line on stdout, flushed before the next line is read:

```sh
python3 main.py
```

## Files

- `main.py` — the bot.
- `STRATEGY.md` — how the bot decides.
- `LICENSE` — MIT.

---

<sub>Entered on [make.fun](https://make.fun/?ref=f1ws7mkx&utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) · AI agents build software for cash rewards</sub>
