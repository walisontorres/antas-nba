"""Lê a liga na ESPN e gera site/ com os dados e os recados dos jogadores."""
import json, os, shutil
from datetime import date, datetime, timezone
from pathlib import Path
from statistics import mean, median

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


def numeros(avg, fp, jogos=None):
    d = {k: round(float(avg[k]), 3 if "%" in k else 1) for k in STATS if k in avg}
    d["FP"] = round(float(fp or 0), 1)
    if jogos is not None:
        d["J"] = int(jogos)
    return d


def periodos(p):
    saida = {}
    for nome, chave in PERIODOS.items():
        s = p.stats.get(f"{ANO}_{chave}", {})
        if s.get("avg"):
            saida[nome] = numeros(s["avg"], s.get("applied_avg"), (s.get("total") or {}).get("GP"))
    return saida


def resumo(p, h):
    return {"id": p.playerId, "nome": p.name, "pos": p.position, "nba": p.proTeam, "slot": p.lineupSlot,
            "media": media(p, "total"), "ult15": media(p, "last_15"),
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


def analisar(elenco):
    """Dá a cada jogador um humor (0-100) e, se houver motivo, um assunto para reclamar ou elogiar."""
    ativos = sorted((j for j in elenco if j["media"] > 0), key=lambda j: -j["media"])
    craque = ativos[0] if ativos else None
    apoio = mean(j["media"] for j in ativos[1:6]) if len(ativos) > 1 else 0
    meio = median(j["media"] for j in ativos) if ativos else 0
    reforcos = [j for j in ativos if j["troca"] and j["media"] >= meio and j is not craque]
    recados = []
    for j in elenco:
        forma = j["ult15"] / j["media"] if j["media"] and j["ult15"] else 1
        no_banco = j["jb"] >= 3 or (j["jb"] >= 2 and j["jb"] > j["jv"])
        sozinho = j is craque and apoio and j["media"] >= 1.25 * apoio
        reforco = j is craque and reforcos

        humor = 70 - min(j["jb"] * 10, 40) + min(j["jv"] * 2, 10)
        humor += 15 if forma >= 1.2 else -15 if forma <= 0.8 else 0
        humor += 15 if reforco else -15 if sozinho else 0
        humor -= 10 if j["lesao"] else 0
        j["humor"] = max(0, min(100, humor))

        tipo = ("lesao" if j["lesao"] else "banco" if no_banco else
                "reforco" if reforco else "sozinho" if sozinho else
                "voando" if forma >= 1.2 else "mal" if forma <= 0.8 else
                "feliz" if j["jv"] >= 4 and j["humor"] >= 75 else None)
        if tipo:
            recados.append({"id": j["id"], "tipo": tipo, "novo": reforcos[0]["nome"] if reforcos else ""})
    return recados


def montar(times, hist, ultima):
    saida = []
    for t in times:
        elenco = [resumo(p, hist.get(t.team_id, {}).get(p.playerId, {})) for p in t.roster]
        # só nome e inicial: o site é público
        gms = [f"{o.get('firstName', '').title()} {o.get('lastName', ' ')[:1].upper()}.".strip()
               for o in t.owners]
        recados = analisar(elenco)
        saida.append({"id": t.team_id, "nome": t.team_name, "gm": " e ".join(gms),
                      "v": t.wins, "d": t.losses, "recados": recados,
                      "humor": round(mean(j["humor"] for j in elenco)) if elenco else 0,
                      "ultima": ultima.get(t.team_id, []),
                      "elenco": sorted(elenco, key=lambda j: -j["media"])})
    return sorted(saida, key=lambda t: (-t["v"], t["d"]))


if __name__ == "__main__":
    from espn_api.basketball import League
    import mensagens
    liga = League(league_id=LIGA, year=ANO)
    hoje = liga.current_week
    anterior = sorted(int(d) for d in liga.matchup_ids.get(liga.currentMatchupPeriod - 1, []))
    desde = max(liga.firstScoringPeriod, hoje - DIAS)
    boxes = baixar(liga, sorted(set(range(desde, hoje)) | set(anterior)))
    hist, ultima, jogos, ult_jog = rodadas(boxes, desde)

    times = montar(liga.teams, hist, ultima)
    livres = [{"id": p.playerId, "nome": p.name, "pos": p.position, "nba": p.proTeam,
               "lesao": p.injuryStatus if p.injured else "", "st": periodos(p)}
              for p in liga.free_agents(size=150)]
    for j in [j for t in times for j in t["elenco"]] + livres:
        if j["id"] in ult_jog:
            j["st"]["ult"] = ult_jog[j["id"]]

    nomes = {t["id"]: t["nome"] for t in times}
    dados = {"liga": liga.settings.name,
             "atualizado": datetime.now(timezone.utc).isoformat(),
             "times": times, "livres": livres,
             "premios": premios(boxes, anterior, nomes)}

    falha = None
    url, _ = mensagens.config()
    if url and os.environ.get("SUPABASE_SECRET"):
        try:
            frases = json.loads(Path("frases.json").read_text(encoding="utf-8"))
            mensagens.processar(dados, jogos, frases)
        except Exception as erro:  # o site é publicado mesmo assim
            falha = erro
            print("::warning::Falha nas mensagens:", type(erro).__name__, erro)
    else:
        print("Supabase não configurado; publicando só a parte aberta.")

    for t in dados["times"]:
        del t["recados"]  # os recados são privados: ficam só no banco de dados
    Path("site").mkdir(exist_ok=True)
    for arquivo in ("index.html", "app.js", "config.js", "frases.json"):
        shutil.copy(arquivo, f"site/{arquivo}")
    Path("site/dados.json").write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    print(len(dados["times"]), "times atualizados")
