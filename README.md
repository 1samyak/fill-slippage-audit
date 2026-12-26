# Fill Slippage Audit

A fill can look expensive simply because the quote used for comparison arrived after it. This tool reads a set of executions and quote snapshots, matches each fill to the latest quote at or before its timestamp, and calculates spread-side slippage. A missing or stale quote is a coverage problem, not a zero-cost fill.

![Synthetic execution report: six of nine fills matched, three excluded, 2.087 bps matched slippage.](example-preview.svg)

[View the example report source](example-report.html) — download and open locally to interact with or view the complete report.

## Try the reports

Run locally with Python 3.10 or newer; no packages or account setup are required.

```sh
git clone https://github.com/1samyak/fill-slippage-audit.git
cd fill-slippage-audit
python tool.py example.json
python tool.py scenario.json --html slippage-report.html
python tool.py --quotes-csv quotes.csv --fills-csv fills.csv --html slippage-report.html
```

The little [JSON fixture](example.json) produces two matched fills and one stale quote:

| Fill | Reference result | Cost |
| --- | --- | ---: |
| F1 | Fresh ask | 1.00 |
| F2 | Fresh bid | 0.50 |
| F3 | Stale | — |

Aggregate cost is 1.50, or about 7.50 bps on matched reference notional. F3 is deliberately excluded from that figure.

Open [the generated HTML example](example-report.html) in a browser after downloading it; GitHub's source view does not run the report. The larger scenario groups fills by venue-qualified instrument, order ID and side. Filter by matched/stale/missing or buy/sell, then inspect timestamps, quote age and individual prices. The evidence remains readable without JavaScript. All example data is synthetic.

## What counts as a match?

The reference is the best ask for buys and best bid for sells, not the midpoint. An exact price match has zero cost; a price improvement has negative cost. Bps are normalized against matched reference notional. The age cutoff defaults to 30 seconds (`max_age_seconds` in JSON or `--max-age-seconds` on the command line). Equal timestamps qualify, so pre-filter if your feed cannot establish event order at the same timestamp.

The CSV adapter takes case-sensitive columns in any order:

- Quotes: `symbol,timestamp,bid,ask`
- Fills: `id,symbol,timestamp,side,quantity,price`, with optional `order_id`

Use the same `symbol` string (e.g. `XNSE:ALPHA`) in both files. IDs must be unique, bid ≤ ask, and prices and quantities positive. Timestamps require an explicit timezone. Detailed output normalizes timestamps to UTC; decimals are serialized as strings. CSVs with duplicate, missing or unknown headers or ragged rows are rejected.

```sh
python tool.py scenario.json --detailed
python tool.py --quotes-csv quotes.csv --fills-csv fills.csv --max-age-seconds 10 --fail-on-unmatched
```

Without the gate flag the command exits 0 for a completed audit, even when some quotes did not match. `--fail-on-unmatched` returns 1 when fresh reference coverage is incomplete; invalid input returns 2. Python callers can import `analyze(payload)`, or set `detailed=True` to keep the extra evidence.

This compares fill prices with the quote-side reference, not total execution costs. Fees, market impact, FX and contract multipliers are outside its scope; combine only comparable currencies and multipliers. Keep reports with sensitive order IDs and prices local.

## Tests and license

```sh
python -m unittest discover -v
```

MIT. See [LICENSE](LICENSE).
