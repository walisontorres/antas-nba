"""Lê a liga na ESPN e gera site/ com os dados e os recados dos jogadores."""
import json, os, random, shutil
from datetime import date, datetime, timezone
from pathlib import Path
from statistics import mean, median, pstdev

import avaliacao

LIGA, ANO = 438866, 2027


def media(p, periodo):
    s = p.stats.get(f"{ANO}_{periodo}", {})
    # liga por pontos usa a pontuação da ESPN; por categorias, cai nos pontos reais (PTS)
    v = s.get("applied_avg") or (s.get("avg") or {}).get("PTS") or 0
    return round(float(v), 1)


DIAS = 14  # janela de rodadas analisadas
RESERVA = {"BE", "IR"}


STATS = ["PTS", "REB", "AST", "STL", "BLK", "TO", "3PM", "FG%", "FT%", "MIN"]
PERIODOS = {"ano": "total", "d7": "last_7", "d15": "last_15", "d30": "last_30"}


def numeros(avg, fp, jogos=None, total=None, fp_total=None):
    def limpa(d):
        return {k: round(float(d[k]), 3 if "%" in k else 1) for k in STATS if k in d}
    d = limpa(avg)
    d["FP"] = round(float(fp or 0), 1)
    if jogos is not None:
        d["J"] = int(jogos)
    d["tot"] = limpa(total if total is not None else avg)
    d["tot"]["FP"] = round(float(fp_total if fp_total is not None else fp or 0), 1)
    return d


def periodos(p):
    saida = {}
    for nome, chave in PERIODOS.items():
        s = p.stats.get(f"{ANO}_{chave}", {})
        if s.get("avg"):
            total = s.get("total") or {}
            saida[nome] = numeros(s["avg"], s.get("applied_avg"), total.get("GP"), total, s.get("applied_total"))
    return saida


def resumo(p, h, pick=None):
    return {"id": p.playerId, "nome": p.name, "pos": p.position, "nba": p.proTeam, "slot": p.lineupSlot,
            "media": media(p, "total"), "ult15": media(p, "last_15"), "pick": pick,
            "lesao": p.injuryStatus if p.injured else "",
            "troca": "TRADE" in str(p.acquisitionType or ""),
            # quem veio do draft está há mais tempo no clube e fala mais à vontade
            "tom": "informal" if "DRAFT" in str(p.acquisitionType or "") else "formal",
            "jv": h.get("jv", 0), "valeu": round(h.get("valeu", 0), 1),
            "jb": h.get("jb", 0), "banco": round(h.get("banco", 0), 1), "st": periodos(p)}


def baixar(liga, dias):
    """Uma lista por rodada: os confrontos com as escalações daquele dia."""
    return {d: liga.box_scores(scoring_period=d, matchup_total=False) for d in dias}


def lados(jogo):
    for time, pts, elenco in ((jogo.home_team, jogo.home_score, jogo.home_lineup),
                              (jogo.away_team, jogo.away_score, jogo.away_lineup)):
        yield getattr(time, "team_id", time), pts, elenco


def rodadas(boxes, desde):
    """Histórico recente (valeu x banco), última rodada de cada time e jogos de cada atleta."""
    hist, ultima, jogos, ult_jog = {}, {}, {}, {}
    for dia in sorted(boxes):
        if dia < desde:
            continue
        for jogo in boxes[dia]:
            for time, _, elenco in lados(jogo):
                jogaram = []
                for p in elenco:
                    reais = (p.stats.get(str(dia)) or {}).get("total") or {}
                    if not (p.points or reais.get("MIN")):  # não jogou: não conta nada
                        continue
                    h = hist.setdefault(time, {}).setdefault(p.playerId, {"jv": 0, "valeu": 0, "jb": 0, "banco": 0})
                    no_banco = p.slot_position in RESERVA
                    h["jb" if no_banco else "jv"] += 1
                    h["banco" if no_banco else "valeu"] += p.points
                    jogaram.append({"nome": p.name, "slot": p.slot_position, "pts": p.points, "valeu": not no_banco})
                    ult_jog[p.playerId] = numeros(reais, p.points)
                    data = (p.schedule.get(str(dia)) or {}).get("date")
                    if data:
                        jogos.setdefault((time, p.playerId), []).append(
                            {"data": data.astimezone(timezone.utc), "slot": p.slot_position})
                if jogaram:
                    ultima[time] = sorted(jogaram, key=lambda j: (not j["valeu"], -j["pts"]))
    return hist, ultima, jogos, ult_jog


def premios(boxes, dias, nomes):
    """Prêmios do último confronto encerrado."""
    total, rival, banco, valeu, esquecido = {}, {}, {}, {}, {}
    for dia in dias:
        for jogo in boxes.get(dia, []):
            par = [x for x in lados(jogo) if x[0] in nomes]
            if len(par) == 2:
                rival[par[0][0]], rival[par[1][0]] = par[1][0], par[0][0]
            for time, pts, elenco in par:
                total[time] = total.get(time, 0) + pts
                for p in elenco:
                    reserva = p.slot_position in RESERVA
                    alvo = esquecido if reserva else valeu
                    alvo[(p.name, time)] = alvo.get((p.name, time), 0) + p.points
                    if reserva:
                        banco[time] = banco.get(time, 0) + p.points
    saida = []
    def dar(emoji, titulo, quem, detalhe):
        saida.append({"emoji": emoji, "titulo": titulo, "quem": quem, "detalhe": detalhe})
    if valeu:
        (nome, t), v = max(valeu.items(), key=lambda x: x[1])
        dar("👑", "MVP da semana", nome, f"{v:.1f} pts pelo {nomes[t]}")
    if esquecido:
        (nome, t), v = max(esquecido.items(), key=lambda x: x[1])
        if v > 0:
            dar("🪑", "Craque esquecido", nome, f"{v:.1f} pts no banco do {nomes[t]}")
    if banco:
        t = max(banco, key=banco.get)
        dar("😴", "GM sonâmbulo", nomes[t], f"{banco[t]:.1f} pts desperdiçados no banco")
    if total:
        t = max(total, key=total.get)
        dar("🚀", "Máquina de pontos", nomes[t], f"{total[t]:.1f} pts")
    venc = [t for t in total if t in rival and total[t] > total.get(rival[t], 0)]
    perd = [t for t in total if t in rival and total[t] < total.get(rival[t], 0)]
    if venc:
        t = max(venc, key=lambda x: total[x] - total[rival[x]])
        dar("🚜", "Atropelo", nomes[t], f"{total[t] - total[rival[t]]:.1f} pts sobre o {nomes[rival[t]]}")
        t = min(venc, key=total.get)
        dar("🍀", "Sortudo", nomes[t], f"venceu fazendo só {total[t]:.1f}")
    if perd:
        t = max(perd, key=total.get)
        dar("🌧️", "Azarado", nomes[t], f"fez {total[t]:.1f} e mesmo assim perdeu")
    return saida


def campanha(t):
    jogos = t.wins + t.losses + t.ties
    return (t.wins + t.ties / 2) / jogos if jogos else 0.5


def semana_anterior(boxes, dias):
    """Média de cada atleta e resultado de cada time no último confronto encerrado."""
    pts, jogos, total = {}, {}, {}
    rival = {}
    for dia in dias:
        for jogo in boxes.get(dia, []):
            par = list(lados(jogo))
            rival[par[0][0]], rival[par[1][0]] = par[1][0], par[0][0]
            for time, placar, elenco in par:
                total[time] = total.get(time, 0) + placar
                for p in elenco:
                    if p.points:
                        pts[p.playerId] = pts.get(p.playerId, 0) + p.points
                        jogos[p.playerId] = jogos.get(p.playerId, 0) + 1
    medias = {i: round(v / jogos[i], 1) for i, v in pts.items()}
    venceu = {t: total[t] > total[r] for t, r in rival.items() if t in total and r in total}
    return medias, venceu


def analisar(elenco, ctx):
    """Satisfação de 8 a 100, com os motivos, e o assunto que cada jogador quer levar ao GM."""
    ativos = sorted((j for j in elenco if j["media"] > 0), key=lambda j: -j["media"])
    craque = ativos[0] if ativos else None
    apoio = mean(j["media"] for j in ativos[1:6]) if len(ativos) > 1 else 0
    meio = median(j["media"] for j in ativos) if ativos else 0
    reforcos = [j for j in ativos if j["troca"] and j["media"] >= meio and j is not craque]
    ruim = ctx["aproveitamento"] < 0.5
    recados = []
    for j in elenco:
        motivos = []
        def soma(valor, texto):
            if round(valor):
                motivos.append([texto, round(valor)])

        # o clube
        soma((ctx["aproveitamento"] - 0.5) * 50, "campanha do time")
        soma((0.5 - (ctx["posicao"] - 1) / max(ctx["times"] - 1, 1)) * 20, f"{ctx['posicao']}º de {ctx['times']} na liga")
        if ctx["venceu"] is not None:
            soma(6 if ctx["venceu"] else -6, "venceu o último confronto" if ctx["venceu"] else "perdeu o último confronto")

        # expectativa do draft x o que está entregando
        rank = ctx["rank"].get(j["id"])
        cobrado = False
        if j["pick"] and rank:
            diferenca = rank - j["pick"]
            if diferenca > 30:
                soma(-min(20, diferenca / 5), f"escolha {j['pick']} do draft, hoje é o {rank}º em média")
                cobrado = diferenca > 50
            elif diferenca < -30:
                soma(min(10, -diferenca / 10), "rende acima da posição do draft")

        # momento
        semana = ctx["semana"].get(j["id"])
        ritmo = semana / j["media"] if semana and j["media"] else 1
        forma = j["ult15"] / j["media"] if j["media"] and j["ult15"] else 1
        if ritmo >= 1.25:
            soma(10, "grande semana")
        elif ritmo <= 0.75:
            soma(-10, "semana fraca")
        if forma >= 1.2:
            soma(6, "bons últimos 15 dias")
        elif forma <= 0.8:
            soma(-8, "queda nos últimos 15 dias")

        # minutos no fantasy
        soma(-min(j["jb"] * 8, 32), "jogos desperdiçados no banco")
        soma(min(j["jv"], 5), "sendo escalado")

        # companheiros
        sozinho = bool(ruim and j["media"] and apoio and (
            (j is craque and j["media"] >= 1.25 * apoio) or
            (semana and semana >= 1.4 * apoio and j is craque)))
        if sozinho:
            soma(-15, "carregando o time sozinho")
        reforco = bool(j is craque and reforcos)
        if reforco:
            soma(10, "gostou do reforço")
        if j["lesao"]:
            soma(-6, "lesionado")

        j["humor"] = max(8, min(100, 58 + sum(v for _, v in motivos)))
        j["motivos"] = sorted(motivos, key=lambda m: -abs(m[1]))[:4]

        no_banco = j["jb"] >= 3 or (j["jb"] >= 2 and j["jb"] > j["jv"])
        tipo = ("lesao" if j["lesao"] else
                "banco" if no_banco else
                "cobrado" if cobrado else
                "sozinho" if sozinho else
                "fase" if ctx["posicao"] > ctx["times"] * 0.7 and j["humor"] < 40 else
                "reforco" if reforco else
                "semana" if ritmo >= 1.3 else
                "mal" if forma <= 0.8 or ritmo <= 0.7 else
                "voando" if forma >= 1.2 else
                "feliz" if j["jv"] >= 4 and j["humor"] >= 75 else None)
        if tipo:
            recados.append({"id": j["id"], "tipo": tipo, "novo": reforcos[0]["nome"] if reforcos else "",
                            "semana": semana or j["media"], "posicao": ctx["posicao"]})
    return recados


def montar(times, hist, ultima, picks=None, semana=None, venceu=None, todos=()):
    picks, semana, venceu = picks or {}, semana or {}, venceu or {}
    medias = {p.playerId: media(p, "total") for t in times for p in t.roster}
    medias.update({p.playerId: media(p, "total") for p in todos})
    rank = {i: n for n, i in enumerate(sorted((i for i in medias if medias[i] > 0), key=lambda i: -medias[i]), 1)}
    ordem = sorted(times, key=lambda t: (-campanha(t), -getattr(t, "points_for", 0)))
    saida = []
    for posicao, t in enumerate(ordem, 1):
        elenco = [resumo(p, hist.get(t.team_id, {}).get(p.playerId, {}), picks.get(p.playerId)) for p in t.roster]
        # só nome e inicial: o site é público
        gms = [f"{o.get('firstName', '').title()} {o.get('lastName', ' ')[:1].upper()}.".strip()
               for o in t.owners]
        recados = analisar(elenco, {"aproveitamento": campanha(t), "posicao": posicao, "times": len(times),
                                    "venceu": venceu.get(t.team_id), "rank": rank, "semana": semana})
        logo = str(getattr(t, "logo_url", "") or "")
        saida.append({"id": t.team_id, "nome": t.team_name, "gm": " e ".join(gms),
                      "logo": logo if logo.startswith("https://") else "",
                      "v": t.wins, "d": t.losses, "recados": recados,
                      "humor": clima(elenco),
                      "ultima": ultima.get(t.team_id, []),
                      "elenco": sorted(elenco, key=lambda j: -j["media"])})
    return saida


def clima(elenco):
    """Média da satisfação, em que os principais jogadores pesam mais."""
    if not elenco:
        return 0
    return round(sum(j["humor"] * (j["media"] + 5) for j in elenco) / sum(j["media"] + 5 for j in elenco))


def adversario(t, m):
    casa = getattr(m.home_team, "team_id", m.home_team) == t.team_id
    outro = m.away_team if casa else m.home_team
    meu, dele = (m.home_final_score, m.away_final_score) if casa else (m.away_final_score, m.home_final_score)
    return getattr(outro, "team_id", outro), meu, dele


def confrontos(times, atual, vivo):
    """{rodada: confrontos com placar}. A rodada atual usa o placar ao vivo da ESPN."""
    ids, saida = {t.team_id for t in times}, {}
    for t in times:
        for numero, m in enumerate(t.schedule, 1):
            rival, meu, dele = adversario(t, m)
            if numero != atual and rival in ids and t.team_id < rival:
                saida.setdefault(numero, []).append({"a": t.team_id, "b": rival, "pa": round(meu, 1), "pb": round(dele, 1)})
    for jogo in vivo:
        (a, pa, _), (b, pb, _) = lados(jogo)
        if a in ids and b in ids:
            saida.setdefault(atual, []).append({"a": a, "b": b, "pa": round(pa, 1), "pb": round(pb, 1)})
    return dict(sorted(saida.items()))


def classificacao(times, semanas, vagas, atual, vezes=4000):
    """Tabela por conferência, projeção por simulação e chave dos playoffs."""
    sorteio = random.Random(atual * 1000 + semanas)
    notas = {t.team_id: [adversario(t, m)[1] for m in t.schedule[:semanas] if m.winner != "UNDECIDED"] for t in times}
    geral = [n for lista in notas.values() for n in lista] or [1000]
    forca = {}
    for t in times:
        lista = notas[t.team_id] or geral
        # poucas semanas jogadas: puxa a força para a média da liga
        peso = len(notas[t.team_id]) / (len(notas[t.team_id]) + 3)
        m = mean(lista) * peso + mean(geral) * (1 - peso)
        forca[t.team_id] = (m, max(pstdev(lista) if len(lista) > 2 else 0, m * 0.1))
    faltam = []
    for t in times:
        for m in t.schedule[:semanas]:
            rival = adversario(t, m)[0]
            if m.winner == "UNDECIDED" and rival in forca and t.team_id < rival:
                faltam.append((t.team_id, rival))
    classificados = {t.team_id: 0 for t in times}
    vitorias = {t.team_id: 0 for t in times}
    for _ in range(vezes):
        v = {t.team_id: t.wins + t.ties / 2 for t in times}
        pf = {t.team_id: t.points_for for t in times}
        for a, b in faltam:
            x, y = sorteio.gauss(*forca[a]), sorteio.gauss(*forca[b])
            v[a if x > y else b] += 1
            pf[a] += x
            pf[b] += y
        for i in sorted(v, key=lambda i: (-v[i], -pf[i]))[:vagas]:
            classificados[i] += 1
        for i in v:
            vitorias[i] += v[i]
    restantes = {i: sum(i in par for par in faltam) for i in vitorias}
    tabela = []
    for t in times:
        proj = round(vitorias[t.team_id] / vezes)
        total = t.wins + t.losses + t.ties + restantes[t.team_id]
        tabela.append({"id": t.team_id, "conf": t.division_name or "Liga", "v": t.wins, "d": t.losses, "e": t.ties,
                       "pf": round(t.points_for, 1), "pc": round(t.points_against, 1), "seed": t.standing,
                       "projv": proj, "projd": max(total - proj, 0),
                       "chance": round(100 * classificados[t.team_id] / vezes)})
    tabela.sort(key=lambda x: (-(x["v"] + x["e"] / 2), x["d"], -x["pf"]))

    chave = []
    for t in times:
        for numero, m in enumerate(t.schedule[semanas:], semanas + 1):
            rival, meu, dele = adversario(t, m)
            if rival in forca and t.team_id < rival and numero <= atual:
                chave.append({"semana": numero - semanas, "a": t.team_id, "b": rival, "pa": meu, "pb": dele})
    return {"tabela": tabela, "vagas": vagas, "semana": atual, "semanas": semanas,
            "playoffs": sorted(chave, key=lambda j: j["semana"])}


def agenda(liga):
    """{time da NBA: {dia da temporada: data do jogo}}, até o fim da temporada do fantasy."""
    from espn_api.basketball.constant import PRO_TEAM_MAP
    return {PRO_TEAM_MAP[i]: {int(n): datetime.fromtimestamp(g[0]["date"] / 1000) for n, g in jogos.items()
                              if g and int(n) <= liga.finalScoringPeriod}
            for i, jogos in liga.pro_schedule.items() if i in PRO_TEAM_MAP and jogos}


def lesoes(liga, ids):
    """Data de volta dos machucados. Só a ficha individual da ESPN traz isso; o elenco da liga não."""
    if not ids:
        return {}
    saida = {}
    for ficha in liga.espn_request.get_player_card(ids, liga.finalScoringPeriod)["players"]:
        d = ficha["player"].get("injuryDetails") or {}
        volta = d.get("expectedReturnDate")
        saida[ficha["player"]["id"]] = {"volta": date(*volta) if volta else None, "acabou": bool(d.get("outForSeason"))}
    return saida


if __name__ == "__main__":
    from espn_api.basketball import League
    import historico, mensagens
    liga = League(league_id=LIGA, year=ANO)
    hoje = liga.current_week
    anterior = sorted(int(d) for d in liga.matchup_ids.get(liga.currentMatchupPeriod - 1, []))
    desde = max(liga.firstScoringPeriod, hoje - DIAS)
    boxes = baixar(liga, range(liga.firstScoringPeriod, hoje))  # a temporada toda, para o histórico
    hist, ultima, jogos, ult_jog = rodadas(boxes, desde)

    n = len(liga.teams)
    picks = {p.playerId: (p.round_num - 1) * n + p.round_pick for p in liga.draft if p.round_num and p.round_pick}
    semana, venceu = semana_anterior(boxes, anterior)
    agentes = liga.free_agents(size=150)
    times = montar(liga.teams, hist, ultima, picks, semana, venceu, agentes)
    livres = [{"id": p.playerId, "nome": p.name, "pos": p.position, "nba": p.proTeam,
               "lesao": p.injuryStatus if p.injured else "", "st": periodos(p)}
              for p in agentes]
    for j in [j for t in times for j in t["elenco"]] + livres:
        if j["id"] in ult_jog:
            j["st"]["ult"] = ult_jog[j["id"]]

    agora = datetime.now()  # mesmo relógio das datas da agenda
    extras = {p.playerId: {"proj": (p.stats.get(f"{ANO}_projected") or {}).get("applied_avg"),
                           "elegivel": p.eligibleSlots}
              for p in [p for t in liga.teams for p in t.roster] + agentes}
    try:
        for i, x in lesoes(liga, [j["id"] for t in times for j in t["elenco"] if j["lesao"]]).items():
            extras[i].update(x)
    except Exception as erro:  # sem a data de volta, a avaliação supõe um prazo
        print("::warning::Datas de volta indisponíveis:", type(erro).__name__, erro)
    regras = avaliacao.preparar(times, livres, agenda(liga), avaliacao.registros(boxes), hoje, agora, extras)

    nomes = {t["id"]: t["nome"] for t in times}
    dados = {"liga": liga.settings.name,
             "atualizado": datetime.now(timezone.utc).isoformat(),
             "times": times, "livres": livres, "regras": regras,
             "premios": premios(boxes, anterior, nomes),
             "rodadas": confrontos(liga.teams, liga.currentMatchupPeriod, liga.box_scores()),
             "classificacao": classificacao(liga.teams, liga.settings.reg_season_count,
                                            liga.settings.playoff_team_count, liga.currentMatchupPeriod)}

    falha = None
    url, _ = mensagens.config()
    if url and os.environ.get("SUPABASE_SECRET"):
        try:
            frases = json.loads(Path("frases.json").read_text(encoding="utf-8"))
            # quando cada atleta chegou ao time, para cobrar promessa de reforço
            bruto = liga.espn_request.get_league()
            chegadas = {t["id"]: [datetime.fromtimestamp(e["acquisitionDate"] / 1000, timezone.utc)
                                  for e in t.get("roster", {}).get("entries", []) if e.get("acquisitionDate")]
                        for t in bruto["teams"]}
            mensagens.processar(dados, jogos, frases, chegadas)
        except Exception as erro:  # o site é publicado mesmo assim
            falha = erro
            print("::warning::Falha nas mensagens:", type(erro).__name__, erro)
    else:
        print("Supabase não configurado; publicando só a parte aberta.")

    for t in dados["times"]:
        del t["recados"]  # os recados são privados: ficam só no banco de dados
    Path("site").mkdir(exist_ok=True)
    for arquivo in ("index.html", "estilo.css", "app.js", "avaliacao.js", "config.js", "frases.json"):
        shutil.copy(arquivo, f"site/{arquivo}")
    anos = json.loads(historico.ARQUIVO.read_text(encoding="utf-8")) if historico.ARQUIVO.exists() else {}
    anos[str(ANO)] = historico.temporada(liga.teams, [j for d in sorted(boxes) for j in boxes[d]], ANO, False)
    Path("site/historia.json").write_text(json.dumps(historico.juntar(anos, liga.teams, historico.numeros_camisa()), ensure_ascii=False), encoding="utf-8")
    Path("site/dados.json").write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    print(len(dados["times"]), "times atualizados")
