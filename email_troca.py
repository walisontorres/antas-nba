"""Monta o e-mail de uma proposta de troca: comparação de stats e avaliação do sistema."""
from html import escape

import avaliacao

PERIODOS = [("ano", "Temporada"), ("d30", "Últimos 30 dias"), ("d15", "Últimos 15 dias"),
            ("d7", "Últimos 7 dias"), ("ult", "Último jogo")]
STATS = [("FP", "Fantasy"), ("J", "Jogos"), ("JP", "Jogos perdidos"), ("MIN", "Minutos"), ("PTS", "Pontos"), ("REB", "Rebotes"),
         ("AST", "Assistências"), ("STL", "Roubos"), ("BLK", "Tocos"), ("TO", "Erros"),
         ("3PM", "Bolas de 3"), ("FG%", "% arremesso"), ("FT%", "% lance livre")]


def achar(time, texto):
    nomes = [n.strip() for n in texto.split(",")]
    porta = {j["nome"]: j for j in time["elenco"]}
    return [porta[n] for n in nomes if n in porta] if all(n in porta for n in nomes) else []


def soma(jogadores, periodo):
    """Soma das médias e dos totais; porcentagens viram a média dos jogadores."""
    media, total = {}, {}
    for k, _ in STATS:
        v = [j["st"][periodo][k] for j in jogadores if k in j["st"].get(periodo, {})]
        if v:
            media[k] = sum(v) / len(v) if "%" in k else sum(v)
        t = [j["st"][periodo]["tot"][k] for j in jogadores if k in j["st"].get(periodo, {}).get("tot", {})]
        if t and "%" not in k and k not in ("J", "JP"):
            total[k] = sum(t)
    return media, total


def numero(k, v):
    if v is None:
        return "–"
    return f"{v * 100:.1f}%" if "%" in k else f"{round(v, 1):g}"


def montar(proposta, times, site, regras):
    """Devolve (texto simples, html), do ponto de vista de quem recebe a proposta."""
    de, para = times.get(proposta["de"]), times.get(proposta["para"])
    nome_de = de["nome"] if de else "outro GM"
    base = [f"🔁 Proposta de {nome_de}", f"Você recebe: {proposta['oferece']}", f"Você envia: {proposta['pede']}"]
    if proposta["bilhete"]:
        base.append(f"Bilhete: {proposta['bilhete']}")
    e = lambda s: escape(str(s))
    html = (f"<h2>🔁 Proposta de {e(nome_de)}</h2><p><b>Você recebe:</b> {e(proposta['oferece'])}<br>"
            f"<b>Você envia:</b> {e(proposta['pede'])}</p>")
    if proposta["bilhete"]:
        html += f"<p><i>“{e(proposta['bilhete'])}”</i></p>"
    vem = achar(de, proposta["oferece"]) if de else []
    vai = achar(para, proposta["pede"]) if para else []
    if not (vem and vai):  # proposta escrita à mão ou elenco já mudou
        return "\n".join(base + [f"Responda no site: {site}"]), html + f'<p><a href="{e(site)}">Responder no site</a></p>'

    r = avaliacao.avaliar(vem, vai, para["elenco"], regras)
    titulo = f"nota {avaliacao.num(r['nota'])} de 10. {r['titulo']}"
    blocos = [(n, r[k]) for n, k in (("Contra", "contra"), ("A favor", "favor")) if r[k]]
    ids = lambda lista: "-".join(str(j["id"]) for j in lista)
    link = f"{site}/#troca={proposta['para']}.{ids(vai)}.{proposta['de']}.{ids(vem)}"
    html += f"<h3>Avaliação do sistema: {e(titulo)}</h3>"
    for nome, pontos in blocos:
        html += f"<p><b>{nome}</b></p><ul>" + "".join(f"<li>{e(p)}</li>" for p in pontos) + "</ul>"
    html += "<p><small>É uma estimativa a partir das estatísticas. A decisão é sua.</small></p>"

    def tabela(titulo_tabela, a, b, cab_a, cab_b, periodo):
        ma, ta = soma(a, periodo)
        mb, tb = soma(b, periodo)
        if not (ma or mb):
            return ""
        celula = 'style="border-bottom:1px solid #ddd;padding:4px 6px;text-align:center"'
        linhas = ""
        for k, rotulo in STATS:
            def cel(m, t):
                extra = f"<br><small>total {numero(k, t.get(k))}</small>" if k in t else ""
                return f"<td {celula}>{numero(k, m.get(k))}{extra}</td>"
            linhas += f"<tr>{cel(ma, ta)}<td {celula}><small>{rotulo}</small></td>{cel(mb, tb)}</tr>"
        return (f'<h4>{e(titulo_tabela)}</h4><table style="border-collapse:collapse;width:100%;max-width:480px">'
                f"<tr><th>{e(cab_a)}</th><th></th><th>{e(cab_b)}</th></tr>{linhas}</table>")

    nomes = lambda lista: ", ".join(j["nome"] for j in lista)
    html += "<h3>Somando os dois lados (média e total)</h3>"
    for chave, rotulo in PERIODOS:
        html += tabela(rotulo, vem, vai, "Você recebe", "Você envia", chave)
    if len(vem) + len(vai) > 2:
        html += "<h3>Jogador a jogador (temporada)</h3>"
        for i in range(max(len(vem), len(vai))):
            a, b = vem[i:i + 1], vai[i:i + 1]
            html += tabela(f"{nomes(a) or '—'} x {nomes(b) or '—'}", a, b, nomes(a) or "—", nomes(b) or "—", "ano")
    html += f'<p><a href="{e(link)}"><b>Abrir no simulador</b></a></p>'
    texto = "\n".join(base + ["", f"Avaliação: {titulo}"] + [x for n, pts in blocos for x in [f"{n}:", *(f"- {p}" for p in pts)]] + ["", f"Ver e responder: {link}"])
    return texto, html
