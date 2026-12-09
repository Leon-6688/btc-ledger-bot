# Strategy: BTC Ledger bot

## The scoring problem

The score is `final BTC x (1 - worst drawdown)`, floored once at the end.
Drawdown is therefore as expensive as losing money: a bot that gains 10%
with an 8% worst drawdown scores about the same as one that gains 2% with
almost no drawdown. Every trade also pays 0.3% each way, and every order
fills at the *next* candle's open, so a rule that trades on every candle
pays the fee far more often than the market pays it back. The kit's
momentum baseline is the cautionary example: on the practice window it
made 440 trades, paid 0.2324 BTC in fees, finished at 0.7880 BTC with a
21.20% drawdown, and scored 0.6209 BTC.

The practice window itself (Dec 1-4, 2026) is the second reason for
caution: all three assets were flat for the first two and a quarter days
(ETH +0.1%, SOL -0.9%, RAY +1.1% at step 144) and then surged 5-9% in the
last 18 hours. The gain came in one concentrated move, not a steady drift,
and the three assets move together (return correlations 0.49-0.78), so
there is little diversification to hide behind. A bot that is always
invested wins that window (buy-and-hold scored 1.0552) but loses badly
when the same shape runs the other way (0.8204 on the mirror-image window,
where the surge becomes a plunge). The final window is different days, so
this bot is built to survive all three shapes — up, flat, down — rather
than to be tuned to the one shape the practice window shows.

## What the bot does

**1. A token trade first.** On its first ETH line it buys 20% of total
holdings, and on the next ETH line it sells the position in full. An entry
needs at least one filled trade of its own to be prize-eligible, and this
guarantees it in any window at a cost of about 0.1% of holdings (on the
practice window the round trip cost 0.108%). If the
buy did not fill (the asset had no candle at the next step) the buy is
tried again instead of selling nothing.

**2. Otherwise it sits in BTC.** It only buys on a market-wide surge,
once per asset per window, after 98 closes of history:

- the close is above its 96-candle EMA (24 hours of trend),
- the 48-candle return is above +3% and the 24-candle return above +1.5%,
- at least one *other* asset is also up more than +2.5% over 48 candles.

The breadth condition is the point: the three assets surge together when
the market moves, while a single asset's pop is usually noise. On the
practice window the breadth filter is what kept the bot out of a lone RAY
pop mid-window that a single-asset rule would have bought and sold at a
loss. Each entry buys 30% of total holdings.

**3. Wide exits only.** A position is sold in full when its close falls
back below its 96-candle EMA, or 4% below its highest close since entry
(a trailing stop). There is no take-profit and no re-entry after an exit
beyond a 24-step cooldown, so a position rides a real trend instead of
being whipsawed out of it. In the practice window no exit fired: all three
positions were held to the end and closed at their latest closes.

## What it does not do

- No shorting (the market does not offer it) and no leverage.
- No floats, no randomness, no wall clock, no network: every comparison
  is exact integer math — a fixed-point EMA scaled by 2^20, returns by
  cross-multiplication — so two runs give byte-identical decisions.
- No fitted parameters beyond the four thresholds above, all chosen for
  robustness across windows rather than for the best practice score: the
  same rules were checked on both halves of the practice window, on the
  mirror-image (downtrend) window, and on 40 zero-drift shuffled windows.

## How it tracks its own orders

Orders fill at the next candle's open, so the bot models each pending
order itself: when an asset's next line arrives exactly one step (15
minutes) after the decision, the order filled at that candle's open; when
the next line arrives later (the asset had no candle at the next step)
the order was rejected and nothing changed. A decision on the last step
never fills. This is the same fill model the rules describe.

## Practice-window results (official grade-local, process driver)

| | score (pBTC) | final BTC | worst drawdown | trades |
|---|---|---|---|---|
| This bot | 1,032,391,292,211 | 1.0512 | 1.79% | 5 |
| Momentum baseline | 620,892,344,722 | 0.7880 | 21.20% | 440 |

Robustness of the same rules (own exact-integer replay harness):

| window | score |
|---|---|
| Practice, first half (flat) | 0.9978 — only the token trade fired |
| Practice, second half (the rally) | 1.0227 |
| Mirror image (downtrend) | 0.9992 — only the token trade fired |
| 40 zero-drift shuffled windows | median 0.9902, worst 0.9504 |

The bot deliberately gives up part of the practice window's upside
(buy-and-hold scored 1.0552 there) in exchange for staying near 1.0 in
flat and down windows, where buy-and-hold scored 0.96 and 0.82.
