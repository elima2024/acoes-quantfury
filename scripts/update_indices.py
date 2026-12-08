"""Robô de cotações do site.
Sem argumentos: grava indices.json e o bloco de cotações no index.html (fechamento do último pregão).
Com --live: grava live.json com a variação atual de hoje (usado a cada 5 min)."""
import json, re, sys, urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

ASSETS = [  # chave, nome, tipo, símbolo Yahoo
    ("IBOV", "Ibovespa (INDZ26)", "Índice · B3", "^BVSP"),
    ("SPX", "S&P 500 (ESZ6)", "Índice · EUA", "^GSPC"),
    ("NDX", "Nasdaq 100 (NQZ6)", "Índice · EUA", "^NDX"),
    ("DAX", "DAX (FDAXZ6)", "Índice · Alemanha", "^GDAXI"),
    ("CAC", "CAC 40 (FCEZ6)", "Índice · França", "^FCHI"),
    ("SX5E", "Euro Stoxx 50", "Índice · Europa", "^STOXX50E"),
    ("NKY", "Nikkei 225 (NIYH7)", "Índice · Japão", "^N225"),
    ("MXX", "IPC México", "Índice · BMV (México)", "^MXX"),
    ("USDBRL", "Dólar / Real (USD/BRL)", "Câmbio", "BRL=X"),
    ("USDJPY", "Dólar / Iene (USD/JPY)", "Câmbio", "JPY=X"),
    ("EURUSD", "Euro / Dólar (EUR/USD)", "Câmbio", "EURUSD=X"),
    ("GOLD", "Ouro", "Commodity", "GC=F"),
    ("SILVER", "Prata", "Commodity", "SI=F"),
    ("WTI", "Petróleo WTI", "Commodity", "CL=F"),
    ("BRENT", "Petróleo Brent", "Commodity", "BZ=F"),
    ("BTC", "Bitcoin (BTC/USD)", "Cripto", "BTC-USD"),
]

def fetch(sym):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.request.quote(sym)}?range=15d&interval=1d"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    d = json.load(urllib.request.urlopen(req, timeout=30))["chart"]["result"][0]
    meta = d["meta"]
    tz = ZoneInfo(meta.get("exchangeTimezoneName", "UTC"))
    today = datetime.now(tz).date()
    bars = [(datetime.fromtimestamp(t, tz).date(), c)
            for t, c in zip(d["timestamp"], d["indicators"]["quote"][0]["close"]) if c is not None]
    done = [b for b in bars if b[0] < today]
    (d1, c1), (d0, c0) = done[-1], done[-2]
    out = {"data": d1.isoformat(), "fechamento_pct": round((c1 / c0 - 1) * 100, 2), "atual_pct": None}
    price, ptime = meta.get("regularMarketPrice"), meta.get("regularMarketTime")
    if price and ptime and datetime.fromtimestamp(ptime, tz).date() == today:
        out["atual_pct"] = round((price / c1 - 1) * 100, 2)
    return out

def pct(v):
    if v is None:
        return '<span class="na">—</span>'
    cls = "up" if v > 0 else "down" if v < 0 else ""
    s = ("%+.2f" % v).replace(".", ",").replace("-", "−")
    return f'<span class="{cls}">{s}%</span>'

def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;")

def render(data, html):
    rows = ""
    for k, nome, tipo, _ in ASSETS:
        r = data["ativos"].get(k)
        if r:
            dd = "/".join(reversed(r["data"].split("-")[1:]))
            fech = f'{pct(r["fechamento_pct"])} <small>{dd}</small>'
        else:
            fech = '<span class="na">—</span>'
        rows += (f'<tr data-k="{k}"><td><b>{esc(nome)}</b></td><td class="ty">{esc(tipo)}</td>'
                 f'<td class="c">{fech}</td><td class="a"><span class="na">—</span></td></tr>')
    upd = data.get("atualizado_em", "")
    block = (f'<!--IDX--><table class="qt"><thead><tr><th>Índice ou ativo</th><th>Tipo</th>'
             f'<th>Último fechamento</th><th>Atual (hoje)</th></tr></thead><tbody>{rows}</tbody></table>'
             f'<p class="ixn">Último fechamento: variação % do último pregão encerrado (data ao lado), gravada em {upd}. '
             f'Atual: variação % de hoje sobre esse fechamento, atualizada a cada 20 segundos (câmbio, bitcoin e EUA quase em tempo real; '
             f'futuros com cerca de 10 min de atraso; Ibovespa, IPC e Euro Stoxx com cerca de 15 min). "—" = mercado ainda sem negócios hoje. '
             f'Ouro, prata e petróleo pelo contrato futuro mais próximo.</p><!--/IDX-->')
    return re.sub(r"<!--IDX-->.*?<!--/IDX-->", lambda m: block, html, flags=re.S)

def collect(old):
    data = {"ativos": {}}
    for k, nome, tipo, ysym in ASSETS:
        try:
            data["ativos"][k] = {"nome": nome, "tipo": tipo, **fetch(ysym)}
        except Exception as e:
            print("falhou", ysym, e, file=sys.stderr)
            if k in old.get("ativos", {}):
                data["ativos"][k] = old["ativos"][k]
    data["atualizado_em"] = datetime.now(ZoneInfo("America/Sao_Paulo")).strftime("%d/%m/%Y %H:%M")
    return data

if __name__ == "__main__":
    live = "--live" in sys.argv
    fn = "live.json" if live else "indices.json"
    try:
        old = json.load(open(fn, encoding="utf-8"))
    except Exception:
        old = {}
    data = collect(old)
    json.dump(data, open(fn, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if not live:
        h = open("index.html", encoding="utf-8").read()
        open("index.html", "w", encoding="utf-8").write(render(data, h))
    print(json.dumps(data, ensure_ascii=False))
