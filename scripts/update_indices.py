"""Busca o fechamento do último pregão de cada índice e grava em indices.json e no index.html."""
import json, re, sys, urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

IDX = [
    ("B3", "Ibovespa", "^BVSP", "BMFBOVESPA:IBOV"),
    ("NYSE", "S&P 500", "^GSPC", "FOREXCOM:SPXUSD"),
    ("NASDAQ", "Nasdaq 100", "^NDX", "FOREXCOM:NSXUSD"),
    ("BMV", "IPC México", "^MXX", "AMEX:EWW"),
    ("Cboe Europe", "Euro Stoxx 50", "^STOXX50E", "FOREXCOM:EU50"),
]

def fetch(sym):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.request.quote(sym)}?range=15d&interval=1d"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    d = json.load(urllib.request.urlopen(req, timeout=30))["chart"]["result"][0]
    tz = ZoneInfo(d["meta"].get("exchangeTimezoneName", "UTC"))
    today = datetime.now(tz).date()
    bars = [(datetime.fromtimestamp(t, tz).date(), c)
            for t, c in zip(d["timestamp"], d["indicators"]["quote"][0]["close"]) if c is not None]
    bars = [b for b in bars if b[0] < today]  # só pregões já encerrados
    (d1, c1), (d0, c0) = bars[-1], bars[-2]
    return {"data": d1.isoformat(), "fechamento": round(c1, 2), "variacao_pct": round((c1 / c0 - 1) * 100, 2)}

def fmt_num(v):
    return f"{v:,.0f}".replace(",", ".")

def card(b, nome, tv, r):
    if r:
        p = r["variacao_pct"]
        cls = "up" if p > 0 else "down" if p < 0 else ""
        dd = "/".join(reversed(r["data"].split("-")[1:]))
        pct = ("%+.2f" % p).replace(".", ",")
        ontem = (f'<p class="yd">Fechamento do último pregão ({dd}): '
                 f'<strong class="{cls}">{pct}%</strong> · {fmt_num(r["fechamento"])} pts</p>')
    else:
        ontem = '<p class="yd">Fechamento do último pregão: indisponível</p>'
    return (f'<div class="ix"><div class="ixh"><b>{nome.replace("&", "&amp;")}</b><span>{b}</span></div>{ontem}'
            f'<div class="tv" data-sym="{tv}"></div></div>')

def render(data, html):
    cards = "".join(card(b, n, tv, data["indices"].get(b)) for b, n, _, tv in IDX)
    upd = data.get("atualizado_em", "")
    block = f'<!--IDX-->{cards}<p class="ixn">Fechamentos atualizados automaticamente em {upd} (Brasília). Variação de hoje ao vivo pela TradingView: Ibovespa direto da B3 (pode ter atraso de até 15 min); S&amp;P 500, Nasdaq 100 e Euro Stoxx 50 por CFD, que negocia quase 24h, então a variação pode diferir um pouco da do índice oficial; México pelo ETF EWW (iShares México, em dólar, negociado em Nova York), porque o IPC não é liberado no widget gratuito.</p><!--/IDX-->'
    return re.sub(r"<!--IDX-->.*?<!--/IDX-->", lambda m: block, html, flags=re.S)

if __name__ == "__main__":
    try:
        old = json.load(open("indices.json", encoding="utf-8"))
    except Exception:
        old = {"indices": {}}
    data = {"indices": {}}
    for b, nome, ysym, _ in IDX:
        try:
            data["indices"][b] = {"indice": nome, **fetch(ysym)}
        except Exception as e:
            print("falhou", ysym, e, file=sys.stderr)
            if b in old["indices"]:
                data["indices"][b] = old["indices"][b]
    data["atualizado_em"] = datetime.now(ZoneInfo("America/Sao_Paulo")).strftime("%d/%m/%Y %H:%M")
    json.dump(data, open("indices.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    h = open("index.html", encoding="utf-8").read()
    open("index.html", "w", encoding="utf-8").write(render(data, h))
    print(json.dumps(data, ensure_ascii=False))
