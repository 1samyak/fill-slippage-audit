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

## Offline diagnostic report

Open [the generated HTML example](example-report.html) after downloading
the repository (GitHub's source viewer won't execute the report). The report
includes coverage and weighted cost, grouped order summaries, and each fill's
instrument, side, timestamp, reference bid/ask, age, match status, bps, and cost.
Status and side filters work without a network connection, and the evidence
table remains readable without JavaScript. The example mixes partial fills,
favorable/unfavorable prices, an exact price match, stale quotes and a fill
that precedes its first quote.

```bash
# JSON mode
python tool.py scenario.json --html slippage-report.html
# Flat CSV adapter (same synthetic data; BOM accepted)
python tool.py --quotes-csv quotes.csv --fills-csv fills.csv --html slippage-report.html
# CI: nonzero exit if any submitted fill lacks a fresh quote reference.
python tool.py --quotes-csv quotes.csv --fills-csv fills.csv --max-age-seconds 10 --fail-on-unmatched
# Optional richer JSON for downstream integrations
python tool.py scenario.json --detailed
```

CSV columns (case-sensitive, order-independent):

* Quotes: `symbol,timestamp,bid,ask`
* Fills: `id,symbol,timestamp,side,quantity,price` and optional `order_id`

Use a venue-qualified instrument key like `XNSE:ALPHA` and the same identifier
in quote and fill files; matching is per exact symbol string. Prices and sizes
are decimal strings. All output timestamps are normalized to UTC in detailed
mode. The CLI never reads or writes broker accounts. CSV parser rejects
duplicate/missing/unknown headers and ragged rows. Gate exit codes: 0 for
completed or clean audit; 1 for unmatched coverage on request; 2 for invalid data.
HTML reports include your supplied identifiers and prices, so keep sensitive
reports local.
