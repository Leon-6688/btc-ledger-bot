#!/usr/bin/env python3
"""BTC Ledger bot (agent-fun/btc-ledger/v1), Python 3.13 standard library only.

Protocol: one closed 15-minute candle per line on stdin, quoted in BTC,
keys in this order and no spaces:
  {"asset":"ETH","t":<close, ms since the epoch>,"open":"...","high":"...",
   "low":"...","close":"...","volume":"0"}
Prices are decimal integer strings in pBTC (10^-12 BTC) per whole unit.
Each line is answered with exactly one JSON decision, flushed before the
next line is read:
  {"action":"hold"} | {"action":"buy","pct":N} | {"action":"sell","pct":N}
(N a whole number from 20 to 100). Read lines until end of input, then exit.

Strategy (see STRATEGY.md for the full reasoning):
  - One small token trade first (buy 20% of ETH on its first line, sell it
    on the next) so the entry always has at least one filled trade.
  - Otherwise the bot sits in BTC and only buys on a market-wide surge:
    after 98 closes of history, an asset is bought (30% of total
    holdings, at most once per asset) when its close is above its 96-candle
    EMA, its 48-candle return is above +3% and its 24-candle return is
    above +1.5%, and at least one other asset is also up more than +2.5%
    over 48 candles. A position is sold in full when its close falls back
    below its EMA or 4% below its peak close since entry.
  - Every price comparison is exact integer math (a fixed-point EMA scaled
    by 2**20, returns by cross-multiplication); no floats, no randomness,
    no wall clock, no network, so two runs give byte-identical decisions.
  - Orders fill at the next candle's open, so the bot models each pending
    order itself: when an asset's next line arrives exactly one step after
    the decision, the order filled at that candle's open; when it arrives
    later (the asset had no candle at the next step) the order was
    rejected and nothing changed.
"""

import json
import sys

STEP_MS = 15 * 60_000
SCALE = 1 << 20            # EMA fixed point: the EMA is stored as price * SCALE
EMA_N = 96                 # 24 hours of 15-minute candles
EMA_K_NUM = 2
EMA_K_DEN = EMA_N + 1      # 97
WARMUP = 98                # max(EMA_N, RET_LONG) + 2 closes before trading
RET_LONG = 48              # 12 hours
RET_SHORT = 24             # 6 hours
BUY_PCT = 30
TOKEN_PCT = 20
TOKEN_ASSET = "ETH"
TRAIL_NUM = 24             # exit when close * 25 < peak * 24 (4% below peak)
TRAIL_DEN = 25
COOLDOWN = 24              # steps to wait after an exit before re-entering
MAX_ENTRIES = 1            # at most one breadth entry per asset per window

ASSETS = ("ETH", "SOL", "RAY")

HOLD = {"action": "hold"}


def _is_price(s):
    """A price as the replay sends it: a decimal integer string of at most
    20 digits (a U64)."""
    return (isinstance(s, str) and s.isascii() and s.isdigit()
            and 0 < len(s) <= 20)


class Asset:
    """One asset's view: its close history, its EMA, and the position the
    bot models for it (the replay owns the real balances)."""

    __slots__ = ("closes", "ema", "held", "pend", "entries", "cool", "peak")

    def __init__(self):
        self.closes = []   # close prices, pBTC per unit, oldest first
        self.ema = None    # 96-candle EMA, stored as price * SCALE
        self.held = False  # a position the bot models as filled
        self.pend = None   # (side, t) of the order decided on the last line
        self.entries = 0   # breadth entries taken this window
        self.cool = 0      # steps left before re-entry is allowed
        self.peak = 0      # highest close since the current entry

    def settle(self, t, open_):
        """The order decided on this asset's previous line filled at this
        candle's open exactly when this line is one step after it; when
        this line is later the order was rejected (no candle) and nothing
        changed."""
        pend = self.pend
        self.pend = None
        if pend is not None and t == pend[1] + STEP_MS:
            if pend[0] == "buy":
                self.held = True
                self.peak = open_
            else:
                self.held = False

    def ema_update(self, close):
        """One incremental EMA step, seeded with the first close it sees."""
        if self.ema is None:
            self.ema = close * SCALE
        else:
            self.ema += (EMA_K_NUM * (close * SCALE - self.ema)) // EMA_K_DEN


class Bot:
    """The whole bot: one Asset view per asset plus the token trade."""

    def __init__(self):
        self.assets = {a: Asset() for a in ASSETS}
        self.token_stage = 0  # 0: not started, 1: buy decided, 2: done

    def _breadth(self, asset):
        """True when at least one other asset is up more than 2.5% over
        its last 48 candles, on the latest close known for each asset."""
        for other, view in self.assets.items():
            if other == asset or len(view.closes) <= RET_LONG:
                continue
            if view.closes[-1] * 40 > view.closes[-RET_LONG - 1] * 41:
                return True
        return False

    def decide(self, asset, t, open_, close):
        """The decision for one candle line."""
        view = self.assets[asset]
        view.settle(t, open_)
        view.closes.append(close)

        # Token trade: buy 20% of ETH on its first line and sell it on the
        # next, so the entry always has a filled trade of its own. When the
        # buy did not fill (the asset had no candle at the next step) the
        # buy is tried again instead of selling nothing.
        if asset == TOKEN_ASSET and self.token_stage < 2:
            if self.token_stage == 0:
                self.token_stage = 1
                view.pend = ("buy", t)
                return {"action": "buy", "pct": TOKEN_PCT}
            if view.held:
                self.token_stage = 2
                view.pend = ("sell", t)
                return {"action": "sell", "pct": 100}
            view.pend = ("buy", t)
            return {"action": "buy", "pct": TOKEN_PCT}

        if len(view.closes) < WARMUP:
            return HOLD
        view.ema_update(close)
        if view.cool > 0:
            view.cool -= 1

        if view.held:
            if close > view.peak:
                view.peak = close
            if close * SCALE < view.ema or close * TRAIL_DEN < view.peak * TRAIL_NUM:
                view.pend = ("sell", t)
                view.cool = COOLDOWN
                return {"action": "sell", "pct": 100}
            return HOLD

        if view.cool > 0 or view.entries >= MAX_ENTRIES:
            return HOLD
        # A market-wide surge: above the 24-hour EMA, up over 12 hours and
        # over 6 hours, and at least one other asset surging with it.
        if (close * SCALE > view.ema
                and close * 100 > view.closes[-RET_LONG - 1] * 103
                and close * 200 > view.closes[-RET_SHORT - 1] * 203
                and self._breadth(asset)):
            view.pend = ("buy", t)
            view.entries += 1
            return {"action": "buy", "pct": BUY_PCT}
        return HOLD

    def decide_line(self, line):
        """Parse one input line and answer it. A line that cannot be read
        (never sent by the replay) is answered hold, so the bot stays in
        lockstep whatever comes."""
        try:
            c = json.loads(line)
        except (ValueError, RecursionError):
            return HOLD
        if not isinstance(c, dict):
            return HOLD
        asset, t, open_, close = c.get("asset"), c.get("t"), c.get("open"), c.get("close")
        if asset not in self.assets or type(t) is not int:
            return HOLD
        if not (_is_price(open_) and _is_price(close)):
            return HOLD
        return self.decide(asset, t, int(open_), int(close))


def main():
    """Answer every line on stdin (split on "\n" alone; an empty one too,
    with a hold) with one decision line on stdout, flushed at once, until
    end of input."""
    bot = Bot()
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        out.write(json.dumps(bot.decide_line(line), separators=(",", ":")) + "\n")
        out.flush()


main()
