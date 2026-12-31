"""Lê a liga na ESPN e gera site/ com os dados e os recados dos jogadores."""
import json, shutil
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


def resumo(p, h):
    return {"nome": p.name, "pos": p.position, "nba": p.proTeam, "slot": p.lineupSlot,
            "media": media(p, "total"), "ult15": media(p, "last_15"),
            "lesao": p.injuryStatus if p.injured else "",
            "troca": "TRADE" in str(p.acquisitionType or ""),
            "jv": h.get("jv", 0), "valeu": round(h.get("valeu", 0), 1),
            "jb": h.get("jb", 0), "banco": round(h.get("banco", 0), 1)}


def rodadas(liga):
    """Soma, por time e jogador, o que valeu e o que ficou no banco nas rodadas encerradas."""
    hist, ultima = {}, {}
    inicio = max(liga.firstScoringPeriod, liga.current_week - DIAS)
    for dia in range(inicio, liga.current_week):
        for jogo in liga.box_scores(scoring_period=dia, matchup_total=False):
            for time, elenco in ((jogo.home_team, jogo.home_lineup), (jogo.away_team, jogo.away_lineup)):
                time = getattr(time, "team_id", time)
                jogaram = []
                for p in elenco:
                    if not p.points:  # não jogou (ou zerou): não conta nada
                        continue
                    h = hist.setdefault(time, {}).setdefault(p.playerId, {"jv": 0, "valeu": 0, "jb": 0, "banco": 0})
                    no_banco = p.slot_position in RESERVA
                    h["jb" if no_banco else "jv"] += 1
                    h["banco" if no_banco else "valeu"] += p.points
                    jogaram.append({"nome": p.name, "slot": p.slot_position,
                                    "pts": p.points, "valeu": not no_banco})
                if jogaram:
                    ultima[time] = sorted(jogaram, key=lambda j: (not j["valeu"], -j["pts"]))
    return hist, ultima


FRASES = {
    "lesao": ("😷", ["Chefe, tô no departamento médico. Volto assim que liberarem.",
                    "Ainda no estaleiro. Segura minha vaga!"]),
    "banco": ("🪑", ["Fiz {banco} pts no banco em {jb} jogos e não valeu nada. Quero jogar!",
                    "{jb} jogos meus jogados fora, {banco} pts. Me escala, chefe.",
                    "Tô decepcionado: {banco} pts desperdiçados no banco."]),
    "reforco": ("🤝", ["Boa troca, chefe! {novo} chegou e elevou o nível.",
                      "Agora sim! Com {novo} no time dá pra brigar."]),
    "sozinho": ("😤", ["Tô carregando esse time sozinho. Reforça o elenco ou me troca.",
                      "Faço {media} por jogo e o resto não acompanha. Quero reforço."]),
    "voando": ("🔥", ["Tô voando: {ult15} de média nos últimos 15 dias.",
                     "Pode confiar em mim, chefe. Fase absurda!"]),
    "mal": ("😓", ["Sei que caí de rendimento. Vou recuperar.",
                  "Fase ruim, chefe. Não desiste de mim."]),
    "feliz": ("😎", ["Sendo titular e rendendo. Tô em casa aqui.",
                    "{valeu} pts que valeram pro time. Seguimos!"]),
}


def analisar(elenco):
    """Dá a cada jogador um humor (0-100) e, se houver motivo, um recado."""
    ativos = sorted((j for j in elenco if j["media"] > 0), key=lambda j: -j["media"])
    craque = ativos[0] if ativos else None
    apoio = mean(j["media"] for j in ativos[1:6]) if len(ativos) > 1 else 0
    meio = median(j["media"] for j in ativos) if ativos else 0
    reforcos = [j for j in ativos if j["troca"] and j["media"] >= meio and j is not craque]
    semana = date.today().isocalendar()[1]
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

        motivo = ("lesao" if j["lesao"] else "banco" if no_banco else
                  "reforco" if reforco else "sozinho" if sozinho else
                  "voando" if forma >= 1.2 else "mal" if forma <= 0.8 else
                  "feliz" if j["jv"] >= 4 and j["humor"] >= 75 else None)
        if motivo:
            emoji, opcoes = FRASES[motivo]
            frase = opcoes[(semana + sum(map(ord, j["nome"]))) % len(opcoes)]
            recados.append({"de": j["nome"], "emoji": emoji, "humor": j["humor"],
                            "texto": frase.format(novo=reforcos[0]["nome"] if reforcos else "", **j)})
    return sorted(recados, key=lambda r: r["humor"])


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
    liga = League(league_id=LIGA, year=ANO)
    hist, ultima = rodadas(liga)
    dados = {"liga": liga.settings.name,
             "atualizado": datetime.now(timezone.utc).isoformat(),
             "times": montar(liga.teams, hist, ultima)}
    Path("site").mkdir(exist_ok=True)
    shutil.copy("index.html", "site/index.html")
    Path("site/dados.json").write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    print(len(dados["times"]), "times atualizados")
