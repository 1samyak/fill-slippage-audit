"""Audit executed fills against strictly earlier or equal timestamp quote snapshots."""
import argparse
import json
from decimal import Decimal, InvalidOperation
from datetime import datetime, timezone


def dec(value, field, *, minimum=None, strict=False):
    if isinstance(value, bool) or not isinstance(value, (int, float, str, Decimal)):
        raise ValueError(f"{field}: expected decimal")
    try:
        n = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError(f"{field}: expected finite decimal") from None
    if not n.is_finite():
        raise ValueError(f"{field}: expected finite decimal")
    if minimum is not None and (n <= minimum if strict else n < minimum):
        raise ValueError(f"{field}: out of range")
    return n


def ts(value):
    try:
        d = datetime.fromisoformat(value[:-1] + "+00:00" if isinstance(value, str) and value.endswith("Z") else value)
        if d.tzinfo is None or d.utcoffset() is None:
            raise ValueError
        return d.astimezone(timezone.utc)
    except (TypeError, ValueError):
        raise ValueError("timestamp must be ISO-8601 with explicit timezone") from None


def side(value):
    if value not in ("BUY", "SELL"):
        raise ValueError("side must be BUY or SELL")
    return 1 if value == "BUY" else -1


def nonempty(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field}: expected nonempty string")
    return value

from bisect import bisect_right

def analyze(payload, *, detailed=False):
    quotes = {}
    for q in payload["quotes"]:
        symbol = nonempty(q["symbol"], "symbol")
        stamp = ts(q["timestamp"])
        bid = dec(q["bid"], "bid", minimum=0, strict=True)
        ask = dec(q["ask"], "ask", minimum=0, strict=True)
        if bid > ask:
            raise ValueError("crossed quote")
        quotes.setdefault(symbol, []).append((stamp, bid, ask))
    for book in quotes.values():
        book.sort()
        if len({q[0] for q in book}) != len(book):
            raise ValueError("duplicate quote timestamp")
    times = {s: [q[0] for q in book] for s, book in quotes.items()}
    max_age = dec(payload.get("max_age_seconds", 30), "max_age_seconds", minimum=0)
    details = []
    total = Decimal(0)
    matched_notional = Decimal(0)
    seen = set()
    for f in payload["fills"]:
        identifier = nonempty(f["id"], "id")
        if identifier in seen:
            raise ValueError("duplicate fill")
        seen.add(identifier)
        symbol = nonempty(f["symbol"], "symbol")
        fill_time = ts(f["timestamp"])
        direction = side(f["side"])
        quantity = dec(f["quantity"], "quantity", minimum=0, strict=True)
        price = dec(f["price"], "price", minimum=0, strict=True)
        metadata = {"symbol": symbol, "side": f["side"], "order_id": f.get("order_id", ""),
                    "fill_timestamp": fill_time.isoformat(), "fill_price": price,
                    "quantity": quantity}
        if metadata["order_id"] != "":
            nonempty(metadata["order_id"], "order_id")
        i = bisect_right(times.get(symbol, []), fill_time) - 1
        if i < 0:
            details.append({"id": identifier, "status": "NO_PRIOR_QUOTE", **(metadata if detailed else {})})
            continue
        qtime, bid, ask = quotes[symbol][i]
        age = dec((fill_time - qtime).total_seconds(), "quote_age")
        reference = ask if direction == 1 else bid
        metadata.update({"quote_timestamp": qtime.isoformat(), "bid": bid, "ask": ask,
                         "reference_price": reference, "reference_notional": reference*quantity})
        if age > max_age:
            details.append({"id": identifier, "status": "STALE_QUOTE", "age_seconds": age,
                            **(metadata if detailed else {})})
            continue
        cost = direction * (price - reference) * quantity
        total += cost
        matched_notional += reference * quantity
        details.append({"id": identifier, "status": "MATCHED",
                        "reference_price": reference, "age_seconds": age,
                        "cost": cost, "bps": direction * (price-reference) / reference * 10000,
                        **(metadata if detailed else {})})
    return {"fills": details, "matched": sum(x["status"] == "MATCHED" for x in details),
            "matched_reference_notional": matched_notional, "total_cost": total,
            "weighted_bps": total / matched_notional * 10000 if matched_notional else None}


def load_csv(path, required, optional=()):
    """Read strict, named columns; preserve decimal text and reject ragged rows."""
    import csv
    with open(path, newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        headings = reader.fieldnames or []
        if len(set(headings)) != len(headings) or set(required) - set(headings):
            raise ValueError(f"{path}: missing or duplicate CSV headings")
        if set(headings) - set(required) - set(optional):
            raise ValueError(f"{path}: unknown CSV headings")
        result = []
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"{path}: ragged CSV row at line {reader.line_num}")
            result.append(row)
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", help="Path to a JSON input file")
    parser.add_argument("--quotes-csv", help="Quote CSV (symbol,timestamp,bid,ask)")
    parser.add_argument("--fills-csv", help="Fills CSV (id,symbol,timestamp,side,quantity,price,optional order_id)")
    parser.add_argument("--max-age-seconds", help="Override maximum permitted quote age")
    parser.add_argument("--detailed", action="store_true", help="Include order and quote metadata in JSON output")
    parser.add_argument("--html", help="Write standalone diagnostic report to this path")
    parser.add_argument("--fail-on-unmatched", action="store_true", help="Exit 1 if any fill lacks a fresh reference")
    args = parser.parse_args()
    try:
        if args.input and not (args.quotes_csv or args.fills_csv):
            with open(args.input, encoding="utf-8") as f:
                payload = json.load(f, parse_float=Decimal)
        elif not args.input and args.quotes_csv and args.fills_csv:
            payload = {"quotes": load_csv(args.quotes_csv, ("symbol","timestamp","bid","ask")),
                       "fills": load_csv(args.fills_csv, ("id","symbol","timestamp","side","quantity","price"), ("order_id",))}
        else:
            raise ValueError("provide a JSON file OR both CSV files")
        if args.max_age_seconds is not None:
            payload["max_age_seconds"] = args.max_age_seconds
        result = analyze(payload, detailed=args.detailed)
        if args.html:
            from report import render
            from pathlib import Path
            html = render(analyze(payload, detailed=True), payload.get("max_age_seconds", 30))
            Path(args.html).write_text(html, encoding="utf-8")
        print(json.dumps(result, indent=2, default=str, allow_nan=False))
        if args.fail_on_unmatched and result["matched"] != len(result["fills"]):
            return 1
        return 0
    except (ValueError, TypeError, KeyError, OSError, ArithmeticError) as exc:
        parser.exit(2, f"error: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
