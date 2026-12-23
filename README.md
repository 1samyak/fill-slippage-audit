# fill-slippage-audit

Audit executed fills against strictly earlier or equal timestamp quote snapshots.

## Quick start

Python 3.10+; no third-party dependencies.

```bash
python tool.py example.json
python -m unittest discover -v
```

This repository includes a complete synthetic input fixture, so neither a broker
account nor market data access is needed. Decimal results are JSON strings to
retain their precision; counts and flags are ordinary JSON numbers/booleans.
The command exits 2 on malformed input. Import `analyze(payload)` to use it in
your own scripts.

## Input and interpretation

- Quotes: symbol, ISO-8601 timestamp with timezone, positive bid/ask, bid <= ask.
- Fills: unique id, symbol, timestamp, BUY/SELL side, positive price and quantity.
- `max_age_seconds` defaults to 30; stale or missing quote matches are retained and excluded from aggregate cost.
- Use the contemporaneous **ask for buys** and **bid for sells** (not mid); signed cost = direction × (fill − reference) × quantity. Positive is adverse; bps are weighted by matched reference notionals.
- Equal timestamps are allowed; if your venue cannot establish event order at equal timestamps, pre-filter those quotes. This measures spread-side slippage, not fees or market impact. Combine only like currencies and contract multipliers.

## Example output highlights

F1 cost 1.0; F2 cost 0.50; F3 stale and excluded.

All data is synthetic. This is an engineering/diagnostic utility rather than
a trading recommendation, execution system, or a promise of results. Check
your source data, timestamps, units, and fee assumptions before relying on it.

## License

MIT.
