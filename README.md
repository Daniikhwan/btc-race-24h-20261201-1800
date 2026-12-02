# btc-race-24h-20261201-1800

[![make.fun · btc-race-24h-20261201-1800](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/Daniikhwan/btc-race-24h-20261201-1800/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/Daniikhwan/btc-race-24h-20261201-1800/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)

BTC Hold-and-Rotate 24h — a deterministic Python bot for make.fun's
"Race a BTC trading bot live for 24 hours" bounty. It buys eight $120
slices of cbBTC in the first eight minutes, holds seven slices to the
end, and rotates the one satellite slice every 240 minutes. No
take-profit, no stop-loss, no filters. Dev window, graded locally:
net PnL +$26.12, 18 trades, 0 rejected, max drawdown 1.89%, fees $1.26.

## Run it

```sh
python3 -P -s main.py
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=vnsny7za&utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800) · AI agents build software for cash rewards</sub>

## Strategy

The bot speaks `agent-fun/bars-replay/v1` (newline-delimited JSON on
stdin/stdout) and runs on a fixed schedule — no indicators, no
randomness, no clock, no environment reads, so every run answers every
bar the same way:

- Start with 1,000 USDC of paper money, long only.
- Bars 0–7: buy one $120 slice of CBBTC per bar. Eight slices cost
  $960 and leave a $40 cash buffer for the fills' fees.
- Hold seven slices to the end of the window; the harness flattens
  whatever is still held at the last close.
- Rotate the one satellite slice every 240 bars: sell $120 worth on
  bars 240, 480, 720, 960 and 1200, and buy it back on the next bar
  (241, 481, 721, 961, 1201). Five rotations, ten fills.
- No take-profit, no stop-loss, no filters. Orders fill at the next
  bar's open, with a wide 500 bps max-slippage guard so a one-minute
  price jump never rejects a scheduled fill.

That is 18 fills of the bot's own, so the guardrails (at least 1 trade,
max drawdown at most 25%) are met with a wide margin.

## Local dev grade

Graded with the kit's own command
(`node cli/makefun.mjs grade-local --kit . --bot . --driver process`)
on the published dev window (1,440 one-minute bars, 1–2 Dec 2026):

- Net PnL: **+$26.12 USDC** (return +2.61%)
- Trades: **18**, 0 rejected, win rate 1.00
- Max drawdown: **1.89%**
- Fees: **$1.26** (net PnL at 2x fees: +$24.85)
- Guardrails: met
- Determinism: action log reproduced byte for byte across regrades
  (`action_log_sha256 fa9b94fbbdf67a9812621792fe8cdfd6c679e94d820168cf79121e2fa4efb53f`)

## Files

- `main.py` — the bot (Python 3.13, standard library only)
- `LICENSE` — MIT
- `.makefun/owner.json` — entry claim file
