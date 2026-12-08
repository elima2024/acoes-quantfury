"""Gera historico.html e historico.json (variação % dos últimos 11 dias úteis e TOTAL somado)."""
import json, re, html as H
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

def fp(v):
    cls = "up" if v > 0 else "down" if v < 0 else ""
    s = ("%+.2f" % v).replace(".", ",").replace("-", "−")
    return f'<span class="{cls}">{s}%</span>'

def two(t):
    """'Utilidade Pública (energia elétrica, água, gás)' -> nome em cima, parênteses embaixo em fonte menor."""
    m = re.match(r"^(.*?)\s*(\([^()]*\))$", t)
    if not m:
        return H.escape(t)
    return f'{H.escape(m.group(1))}<small>{H.escape(m.group(2))}</small>'

def build(SERIES, hoje):
    dias, d = [], hoje
    while len(dias) < 11:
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
        pa = f'<small class="pais">({E(L["pa"])})</small>' if L["pa"] else ""
        cel = "".join((f'<td class="p" data-v="{v}">{fp(v)}</td>' if v is not None else '<td class="p" data-v=""><span class="na">—</span></td>') for v in vals)
        nums = [v for v in vals if v is not None]
        tot = round(sum(nums), 2) if nums else None
        tcel = f'<td class="tt" data-v="{tot}">{fp(tot)}</td>' if tot is not None else '<td class="tt" data-v=""><span class="na">—</span></td>'
        linhas.append(f'<tr data-b="{L["bi"]}" data-s="{L["si"]}" data-y="{E(L["y"])}"><td class="nm">{E(L["n"])}{pa}</td><td>{two(L["b"])}</td>'
                      f'<td class="tk">{E(L["c"])}</td><td class="r">{two(L["r"])}</td>{cel}<td class="at" data-v=""><span class="na">—</span></td>{tcel}</tr>')
        saida.append({"nome": L["n"], "pais": L["pa"], "bolsa": L["b"], "codigo": L["c"], "ramo": L["r"],
                      "variacoes": {x.isoformat(): v for x, v in zip(dias, vals)}, "total_pct": tot})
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
    print("historico:", len(linhas), "linhas")

if __name__ == "__main__":
    # refaz a página a partir do historico.json já salvo (sem baixar cotações)
    old = json.load(open("historico.json", encoding="utf-8"))
    meta = json.load(open("linhas.json", encoding="utf-8"))
    by = {(x["codigo"], x["bolsa"]): x["variacoes"] for x in old["linhas"]}
    S = {L["y"]: {k: v for k, v in by.get((L["c"], L["b"]), {}).items() if v is not None} for L in meta["linhas"]}
    hoje = datetime.fromisoformat(old["dias"][-1]).date() + timedelta(days=1)
    while hoje.weekday() >= 5: hoje += timedelta(days=1)
    build(S, hoje)
