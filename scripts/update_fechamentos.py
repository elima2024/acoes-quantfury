"""Grava a variação % do último pregão encerrado de cada ação (coluna "Fech. anterior")."""
import json, re, html as H
from datetime import datetime
from zoneinfo import ZoneInfo
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
import yfinance as yf

html = open("index.html", encoding="utf-8").read()
syms = sorted(set(H.unescape(x) for x in re.findall(r'data-y="([^"]+)"', html)))
hoje = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
res = {}
SERIES = {}  # símbolo -> {data: variação %}
for i in range(0, len(syms), 200):
    part = syms[i:i + 200]
    df = yf.download(part, period="25d", interval="1d", group_by="ticker", auto_adjust=False,
                     threads=True, progress=False)
    for s in part:
        try:
            c = (df[s]["Close"] if len(part) > 1 else df["Close"]).dropna()
            c = c[[d.date() < hoje for d in c.index]]
            SERIES[s] = {d.date().isoformat(): round(float(v) * 100, 2) for d, v in c.pct_change().dropna().items()}
            if len(c) >= 2:
                res[s] = {"data": c.index[-1].date().isoformat(), "pct": round((c.iloc[-1] / c.iloc[-2] - 1) * 100, 2)}
        except Exception:
            pass
# segunda tentativa, uma a uma, para as que falharam no lote
for s in [x for x in syms if x not in res]:
    try:
        c = yf.download(s, period="25d", interval="1d", auto_adjust=False, progress=False)["Close"].dropna()
        if hasattr(c, "columns"): c = c.iloc[:, 0]
        c = c[[d.date() < hoje for d in c.index]]
        SERIES[s] = {d.date().isoformat(): round(float(v) * 100, 2) for d, v in c.pct_change().dropna().items()}
        if len(c) >= 2:
            res[s] = {"data": c.index[-1].date().isoformat(), "pct": round((float(c.iloc[-1]) / float(c.iloc[-2]) - 1) * 100, 2)}
    except Exception:
        pass
print(f"{len(res)} de {len(syms)} ações com fechamento")

def fp(v):
    cls = "up" if v > 0 else "down" if v < 0 else ""
    s = ("%+.2f" % v).replace(".", ",").replace("-", "−")
    return f'<span class="{cls}">{s}%</span>'

def sub(m):
    y = H.unescape(m.group(2))
    r = res.get(y)
    if not r:
        return m.group(1) + '<td class="fc" data-v=""><span class="na">—</span></td>'
    dd = "/".join(reversed(r["data"].split("-")[1:]))
    return m.group(1) + f'<td class="fc" data-v="{r["pct"]}" title="Pregão de {dd}">{fp(r["pct"])}</td>'

html = re.sub(r'(<tr [^>]*?data-y="([^"]*)"[^>]*><td>(?:(?!</td>).)*</td>)<td class="fc"[^>]*>.*?</td>', sub, html)
open("index.html", "w", encoding="utf-8").write(html)
json.dump({"gerado_em": datetime.now(ZoneInfo("America/Sao_Paulo")).strftime("%d/%m/%Y %H:%M"), "acoes": res},
          open("fechamentos.json", "w", encoding="utf-8"), ensure_ascii=False)

# ---------- página Histórico 10 dias ----------
from historico import build
build(SERIES, hoje)
