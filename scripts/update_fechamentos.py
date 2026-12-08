"""Grava a variação % do último pregão encerrado de cada ação (coluna "Fech. anterior")."""
import json, re, html as H
from datetime import datetime
from zoneinfo import ZoneInfo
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
from datetime import timedelta
dias, d = [], hoje
while len(dias) < 10:
    d -= timedelta(days=1)
    if d.weekday() < 5:
        dias.append(d)
dias.reverse()
meta = json.load(open("linhas.json", encoding="utf-8"))
E = H.escape
head = "".join(f'<th class="n"><button class="so" data-t="n">{x.strftime("%d/%m")}</button></th>' for x in dias)
linhas, saida = [], []
for L in meta["linhas"]:
    ser = SERIES.get(L["y"], {})
    vals = [ser.get(x.isoformat()) for x in dias]
    pa = f' <span class="pais">({E(L["pa"])})</span>' if L["pa"] else ""
    cel = "".join((f'<td class="p" data-v="{v}">{fp(v)}</td>' if v is not None else '<td class="p" data-v=""><span class="na">—</span></td>') for v in vals)
    linhas.append(f'<tr data-b="{L["bi"]}" data-s="{L["si"]}" data-y="{E(L["y"])}"><td class="nm">{E(L["n"])}{pa}</td><td>{E(L["b"])}</td>'
                  f'<td class="tk">{E(L["c"])}</td><td>{E(L["r"])}</td>{cel}<td class="at" data-v=""><span class="na">—</span></td></tr>')
    saida.append({"nome": L["n"], "pais": L["pa"], "bolsa": L["b"], "codigo": L["c"], "ramo": L["r"],
                  "variacoes": {x.isoformat(): v for x, v in zip(dias, vals)}})
cnt = {}
for L in meta["linhas"]:
    cnt[L["bi"]] = cnt.get(L["bi"], 0) + 1
bopts = "".join(f'<option value="{i}">{E(b)} — {cnt.get(i, 0)}</option>' for i, b in enumerate(meta["bolsas"]))
sopts = "".join(f'<option value="{i}">{E(x)}</option>' for i, x in enumerate(meta["ramos"]))
ger = datetime.now(ZoneInfo("America/Sao_Paulo")).strftime("%d/%m/%Y %H:%M")
tpl = open("scripts/historico_tpl.html", encoding="utf-8").read()
out = (tpl.replace("%ROWS%", "\n".join(linhas)).replace("%DHEAD%", head).replace("%N%", str(len(linhas)))
          .replace("%BOPTS%", bopts).replace("%SOPTS%", sopts).replace("%GERADO%", ger))
open("historico.html", "w", encoding="utf-8").write(out)
json.dump({"gerado_em": ger, "dias": [x.isoformat() for x in dias], "linhas": saida},
          open("historico.json", "w", encoding="utf-8"), ensure_ascii=False)
print("historico:", len(linhas), "linhas,", sum(1 for L in meta["linhas"] if SERIES.get(L["y"])), "com dados")
