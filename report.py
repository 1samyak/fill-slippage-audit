"""Render an offline, data-escaped execution diagnostic (stdlib only)."""
from decimal import Decimal
from collections import defaultdict
from html import escape


def h(value):
    return escape("—" if value is None or value == "" else str(value), quote=True)


def n(value, places=3):
    return "—" if value is None else format(value, f".{places}f")


def status_label(s):
    return {"MATCHED":"Matched", "STALE_QUOTE":"Stale quote",
            "NO_PRIOR_QUOTE":"No prior quote"}[s]


def render(result, age_limit):
    rows = result["fills"]
    order_totals = defaultdict(lambda: [0, Decimal(0), Decimal(0), 0, 0])
    table = []
    worst = max((abs(x["bps"]) for x in rows if x["status"]=="MATCHED"),default=Decimal(0))
    for r in rows:
        state = r["status"]
        group = order_totals[(r["symbol"], r["side"], r["order_id"] or "(not supplied)")]
        group[0] += 1
        label = status_label(state)
        if state == "MATCHED":
            group[1] += r["cost"];group[2] += r["reference_notional"];group[3] += 1
            share = min(100, int(abs(r["bps"])*100/worst)) if worst else 0
            direction = "adverse" if r["bps"] >= 0 else "favorable"
            bar = f'<span class="track"><span class="bar {direction}" style="width:{share}%"></span></span>'
        else:
            group[4] += 1; bar = ""
        reference = r.get("reference_price")
        source = (f"{h(r.get('quote_timestamp'))}<br><span class='sub'>bid {h(r.get('bid'))} / ask {h(r.get('ask'))}</span>"
                  if r.get("quote_timestamp") else "No earlier quote")
        note = "Excluded from cost" if state!="MATCHED" else "Included"
        table.append(f"""<tr data-state="{state}" data-side="{r['side']}">
        <td><strong>{h(r['id'])}</strong><br><span class="sub">{h(r['order_id'])}</span></td>
        <td>{h(r['symbol'])}<br><strong>{h(r['side'])}</strong></td>
        <td>{h(r['fill_timestamp'])}<br><span class="sub">Qty {h(r['quantity'])} @ {h(r['fill_price'])}</span></td>
        <td>{source}</td><td>{h(reference)}<br><span class="sub">{h(r.get('age_seconds'))} s old</span></td>
        <td><span class="badge {state}">{label}</span><br><span class="sub">{note}</span></td>
        <td>{h(n(r.get('bps')))} {bar}</td><td>{h(n(r.get('cost'),2))}</td></tr>""")
    groups=[]
    for (symbol,side,order),vals in sorted(order_totals.items()):
        total,cost,ref,matched,unmatched = vals
        weighted = cost/ref*10000 if ref else None
        groups.append(f"<tr><td>{h(order)}</td><td>{h(symbol)}</td><td>{h(side)}</td><td>{matched}/{total}</td><td>{unmatched}</td><td>{h(n(weighted))}</td><td>{h(n(cost,2))}</td></tr>")
    matched=result["matched"]; coverage=f"{matched}/{len(rows)}"
    body = f"""<header><p class="eyebrow">EXECUTION QUALITY • OFFLINE REPORT</p><h1>Fill slippage audit</h1><p>Spread-side reference matching. Positive cost is adverse; negative is price improvement. Stale and missing references are not priced.</p></header>
    <section aria-label="Key metrics" class="cards"><div><b>Reference coverage</b><strong>{coverage}</strong><small>Matched / all fills</small></div>
      <div><b>Matched net cost</b><strong>{h(n(result['total_cost'],2))}</strong><small>Account currency units</small></div>
      <div><b>Weighted slippage</b><strong>{h(n(result['weighted_bps']))} bps</strong><small>Matched reference notional</small></div>
      <div><b>Quote age limit</b><strong>{h(age_limit)} s</strong><small>Data freshness policy</small></div></section>
    <section><h2>Orders by instrument and side</h2><p>Matched costs only; uncovered fills remain visible. Use one currency/multiplier convention per input dataset.</p>
    <div class="tablebox"><table><thead><tr><th scope="col">Order ID</th><th scope="col">Instrument</th><th scope="col">Side</th><th scope="col">Coverage</th><th scope="col">Excluded</th><th scope="col">Weighted bps</th><th scope="col">Cost</th></tr></thead><tbody>{''.join(groups)}</tbody></table></div></section>
    <section><h2>Fill-level evidence</h2><p id="legend">Reference = ask for buy, bid for sell. Red bars: adverse. Teal bars: favorable. Bps are printed numerically; bars show relative absolute magnitude within this report.</p>
    <div class="filters"><label>Status <select id="status"><option value="">All</option><option value="MATCHED">Matched</option><option value="STALE_QUOTE">Stale quote</option><option value="NO_PRIOR_QUOTE">No prior quote</option></select></label>
    <label>Side <select id="side"><option value="">Both</option><option value="BUY">Buy</option><option value="SELL">Sell</option></select></label><span id="count" role="status" aria-live="polite">{len(rows)} fills shown</span></div>
    <div class="tablebox"><table aria-describedby="legend"><thead><tr><th scope="col">Fill / Order</th><th scope="col">Instrument / Side</th><th scope="col">Fill timestamp &amp; price</th><th scope="col">Matched quote timestamp (UTC)</th><th scope="col">Reference / age</th><th scope="col">Quality</th><th scope="col">Slippage bps</th><th scope="col">Cost</th></tr></thead><tbody id="fills">{''.join(table)}</tbody></table></div></section>
    <footer>Standalone original engineering report. Source data, timestamps and FX/contract multipliers are user's responsibility. Not investment advice, an execution system, or an estimate of total trading costs.</footer>"""
    return document(body)


def document(body):
    return """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Fill slippage evidence report</title>
    <style>
    *{box-sizing:border-box}body{margin:0;background:#f5f7fa;color:#102437;font:15px/1.55 system-ui,sans-serif}main{max-width:1400px;margin:auto;padding:28px}header{background:#142f46;color:white;padding:36px 30px;border-radius:14px}h1{margin:0 0 6px;font-size:clamp(2rem,6vw,4rem);line-height:1.05}header p{max-width:920px;margin:7px 0}.eyebrow{letter-spacing:.13em;color:#bce4ea;font-weight:700;font-size:12px}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:10px;margin:20px 0}.cards>div,section{background:white;border:1px solid #d3dfe5;border-radius:12px;padding:16px}.cards{background:none;border:0;padding:0}.cards strong{display:block;font-size:26px;margin-top:5px}.cards small,.sub{color:#42556a}section{margin-bottom:18px}h2{margin:0 0 5px}.tablebox{overflow:auto}table{border-collapse:collapse;width:100%;font-size:13px}th,td{padding:10px 9px;text-align:left;border-bottom:1px solid #d9e4e8;vertical-align:top;white-space:nowrap}th{background:#eef3f5;color:#132b3e}.badge{font-weight:700;border-radius:10px;padding:2px 7px;display:inline-block}.MATCHED{background:#dcf3ec;color:#125446}.STALE_QUOTE{background:#ffedce;color:#774308}.NO_PRIOR_QUOTE{background:#fce0e2;color:#8b1421}.filters{display:flex;gap:15px;align-items:center;flex-wrap:wrap;margin:12px 0}select{font:inherit;padding:5px;border-radius:6px;border:1px solid #526b80;background:white;color:#102437}:focus-visible{outline:3px solid #185db4;outline-offset:3px}.track{display:block;width:92px;height:6px;background:#e8eef2;margin-top:6px;border-radius:4px}.bar{display:block;height:100%;border-radius:4px}.adverse{background:#ad182e}.favorable{background:#137b69}footer{padding:12px;color:#42556a}[hidden]{display:none!important}@media(max-width:600px){main{padding:10px}header{padding:22px 17px}section{padding:12px}}
    </style></head><body><main>""" + body + """</main><script>
    (()=>{const status=document.getElementById('status'),side=document.getElementById('side'),rows=[...document.querySelectorAll('#fills tr')],count=document.getElementById('count');
    function filter(){let shown=0;for(const row of rows){row.hidden=(status.value!==''&&row.dataset.state!==status.value)||(side.value!==''&&row.dataset.side!==side.value);if(!row.hidden)shown++;}count.textContent=shown+' of '+rows.length+' fills shown';}
    status.addEventListener('change',filter);side.addEventListener('change',filter);})();
    </script></body></html>"""
