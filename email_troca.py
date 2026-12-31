"""Monta o e-mail de uma proposta de troca: comparação de stats e avaliação do sistema."""
from html import escape

PERIODOS = [("ano", "Temporada"), ("d30", "Últimos 30 dias"), ("d15", "Últimos 15 dias"),
            ("d7", "Últimos 7 dias"), ("ult", "Último jogo")]
STATS = [("FP", "Fantasy"), ("J", "Jogos"), ("MIN", "Minutos"), ("PTS", "Pontos"), ("REB", "Rebotes"),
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
        if t and "%" not in k and k != "J":
            total[k] = sum(t)
    return media, total


def numero(k, v):
    if v is None:
        return "–"
    return f"{v * 100:.1f}%" if "%" in k else f"{round(v, 1):g}"


def avaliar(vem, vai):
    """Parecer do ponto de vista de quem recebe a proposta."""
    pesos = [("ano", 0.5), ("d30", 0.3), ("d15", 0.2)]
    def valor(lista):
        total = 0
        for j in lista:
            partes = [(j["st"][p]["FP"], w) for p, w in pesos if p in j["st"]]
            total += sum(v * w for v, w in partes) / sum(w for _, w in partes) if partes else j["media"]
        return total
    ganho, perda = valor(vem), valor(vai)
    saldo = (ganho - perda) / max(perda, ganho, 1)
    titulo = ("✅ Vale a pena" if saldo >= 0.08 else "❌ Não compensa" if saldo <= -0.08 else
              "⚖️ Troca equilibrada: depende do que o seu time precisa")
    pontos = [f"Valor ponderado (temporada, 30 e 15 dias): você recebe {ganho:.1f} FP e entrega {perda:.1f} FP."]
    melhor = max(vem + vai, key=lambda j: valor([j]))
    pontos.append(f"O melhor jogador da troca é {melhor['nome']}, que {'vem para você' if melhor in vem else 'sai do seu time'}.")
    a, b = soma(vem, "ano")[0], soma(vai, "ano")[0]
    rotulos = dict(STATS)
    sobe = [rotulos[k].lower() for k in ("PTS", "REB", "AST", "STL", "BLK", "3PM") if a.get(k, 0) > b.get(k, 0)]
    cai = [rotulos[k].lower() for k in ("PTS", "REB", "AST", "STL", "BLK", "3PM") if a.get(k, 0) < b.get(k, 0)]
    if sobe:
        pontos.append("Você melhora em: " + ", ".join(sobe) + ".")
    if cai:
        pontos.append("Você piora em: " + ", ".join(cai) + ".")
    for lista, lado in ((vem, "vem"), (vai, "sai")):
        for j in lista:
            if j["lesao"]:
                pontos.append(f"Atenção: {j['nome']}, que {lado}, está no departamento médico.")
            elif j["media"] and j["ult15"]:
                if j["ult15"] >= j["media"] * 1.15:
                    pontos.append(f"{j['nome']} ({lado}) está em alta nos últimos 15 dias.")
                elif j["ult15"] <= j["media"] * 0.85:
                    pontos.append(f"{j['nome']} ({lado}) está em queda nos últimos 15 dias.")
    if len(vem) < len(vai):
        pontos.append("Você fica com menos jogadores e abre vaga para buscar alguém entre os livres.")
    elif len(vem) > len(vai):
        pontos.append("Você recebe mais jogadores do que envia: vai precisar abrir vaga no elenco.")
    return titulo, pontos


def montar(proposta, times, site):
    """Devolve (texto simples, html)."""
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

    titulo, pontos = avaliar(vem, vai)
    ids = lambda lista: "-".join(str(j["id"]) for j in lista)
    link = f"{site}/#troca={proposta['para']}.{ids(vai)}.{proposta['de']}.{ids(vem)}"
    html += f"<h3>Avaliação do sistema: {e(titulo)}</h3><ul>" + "".join(f"<li>{e(p)}</li>" for p in pontos) + "</ul>"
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
    texto = "\n".join(base + ["", f"Avaliação: {titulo}"] + pontos + ["", f"Ver e responder: {link}"])
    return texto, html
