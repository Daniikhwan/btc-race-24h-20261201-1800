#!/usr/bin/env python3
"""BTC Hold-and-Rotate 24h — entry for make.fun btc-race-24h-20261201-1800.

A deterministic agent-fun/bars-replay/v1 bot in Python 3.13, standard
library only. It speaks newline-delimited JSON on stdin/stdout: the harness
sends hello, one batch per minute bar, then done; the bot answers every
batch with exactly one reply echoing its seq.

Strategy — fixed schedule, no indicators, no randomness, no clock:
  * Start with 1,000 USDC of paper money, long only.
  * Bars 0-7: buy one $120 slice of CBBTC per bar. Eight slices cost
    $960, leaving a $40 cash buffer for the fills' fees.
  * Hold seven slices to the end of the window.
  * Rotate the one satellite slice every 240 bars: sell $120 worth on
    bars 240, 480, 720, 960 and 1200, and buy it back on the next bar
    (241, 481, 721, 961, 1201). Five rotations, ten fills.
  * No take-profit, no stop-loss, no filters. The harness flattens
    whatever is still held at the last close.
  * That is 18 fills of our own, so the guardrails (>= 1 trade, max
    drawdown <= 25%) are met with a wide margin.

Money is integer micro-USDC everywhere (quote_scale 6). A buy names its
notional in quote units; a sell names its quantity in qty units
(qty_scale 8). A $120 slice at close price P (raw, price_scale 5) is
qty = 120_000_000 * 10**7 // P, from value = qty * P // 10**7.
Orders decided on bar k fill at bar k+1's open, so the satellite sell
decided on bar k fills on bar k+1's open and its buy-back, decided on
bar k+1, fills on bar k+2's open. max_slippage_bps 500 is a wide guard
against a one-minute price jump rejecting a scheduled fill; the modelled
slippage (2 bps) and the pool impact of a $120 trade (about 1 bp) sit
far inside it.
"""

import json
import sys

PROTOCOL = "agent-fun/bars-replay/v1"
SYMBOL = "CBBTC"

START_CASH_UNITS = 1_000_000_000  # 1,000 USDC at quote_scale 6
SLICE_NOTIONAL = 120_000_000  # $120 per slice, in quote units
SLICES = 8  # slices bought on bars 0..7
ROTATE_EVERY_BARS = 240  # bars between satellite rotations
ROTATE_COUNT = 5  # satellite rotations in the window
ROTATE_BARS = tuple(ROTATE_EVERY_BARS * (i + 1) for i in range(ROTATE_COUNT))
MAX_SLIPPAGE_BPS = 500
MIN_NOTIONAL_UNITS = 1_000_000  # $1, the harness's minimum fill


class Bot:
    """The strategy's whole state: cash, position and latest close."""

    def __init__(self, hello):
        self.warmup_bars = int(hello.get("warmup_bars") or 0)
        self.cash = int(hello["capital"]["quote_units"])
        self.qty_scale = 8
        self.price_scale = 5
        self.quote_scale = 6
        for symbol in hello.get("symbols", []):
            if symbol.get("symbol") == SYMBOL:
                self.qty_scale = int(symbol["qty_scale"])
                self.price_scale = int(symbol["price_scale"])
        self.quote_scale = int(hello["capital"].get("quote_scale", 6))
        self.close_raw = None
        self.position_qty = 0
        self.seq = -1

    def apply_batch(self, batch):
        """Fold a batch in: latest close, cash and position from the account."""
        self.seq = int(batch["seq"])
        for bar in batch.get("bars", []):
            if bar.get("symbol") == SYMBOL:
                self.close_raw = int(bar["c"])
        account = batch.get("account", {})
        self.cash = int(account.get("cash_quote_units", self.cash))
        self.position_qty = 0
        for held in account.get("positions", []):
            if held.get("symbol") == SYMBOL:
                self.position_qty = int(held["qty"])

    def _scale_shift(self):
        """Power of ten converting qty * price into quote units."""
        return self.qty_scale + self.price_scale - self.quote_scale

    def _value(self, qty):
        """What qty is worth at the latest close, in quote units."""
        return qty * self.close_raw // 10 ** self._scale_shift()

    def _slice_qty(self):
        """Quantity worth one $120 slice at the latest close."""
        return SLICE_NOTIONAL * 10 ** self._scale_shift() // self.close_raw

    def _buy(self, client_id, notional):
        return {
            "side": "buy",
            "client_id": client_id,
            "symbol": SYMBOL,
            "notional_quote_units": str(notional),
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }

    def _sell(self, client_id, qty):
        return {
            "side": "sell",
            "client_id": client_id,
            "symbol": SYMBOL,
            "qty": str(qty),
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }

    def decide(self):
        """The orders for the batch just applied (at most one)."""
        idx = self.seq - self.warmup_bars
        if idx < 0 or self.close_raw is None:
            return []
        if 0 <= idx < SLICES:
            if self.cash >= SLICE_NOTIONAL:
                return [self._buy("buy%04d" % idx, SLICE_NOTIONAL)]
            return []
        if idx in ROTATE_BARS:
            qty = min(self._slice_qty(), self.position_qty)
            if qty > 0 and self._value(qty) >= MIN_NOTIONAL_UNITS:
                return [self._sell("sell%04d" % idx, qty)]
            return []
        if idx - 1 in ROTATE_BARS:
            if self.cash >= SLICE_NOTIONAL:
                return [self._buy("rebuy%04d" % idx, SLICE_NOTIONAL)]
            return []
        return []


def main():
    """Speak agent-fun/bars-replay/v1 until done, then exit 0."""
    bot = None
    for raw in sys.stdin.buffer:
        line = raw.strip()
        if not line:
            continue
        msg = json.loads(line.decode("utf-8"))
        kind = msg.get("type")
        if kind == "hello":
            if msg.get("protocol") != PROTOCOL:
                raise SystemExit("unexpected protocol: %r" % (msg.get("protocol"),))
            bot = Bot(msg)
        elif kind == "batch":
            if bot is None:
                raise SystemExit("batch before hello")
            bot.apply_batch(msg)
            reply = {"type": "reply", "seq": int(msg["seq"]), "orders": bot.decide()}
            sys.stdout.write(json.dumps(reply, separators=(",", ":")) + "\n")
            sys.stdout.flush()
        elif kind == "done":
            return 0
        else:
            raise SystemExit("unknown message type: %r" % (kind,))
    raise SystemExit("input ended before done")


if __name__ == "__main__":
    raise SystemExit(main())
