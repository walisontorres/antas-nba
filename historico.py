"""Histórico das franquias: quem jogou em cada time e quem foi campeão.

Rodado sozinho (python historico.py), lê as temporadas passadas e salva historico_passado.json.
O atualizar.py junta esse arquivo com a temporada atual.
"""
import hashlib, json, urllib.request
from pathlib import Path

LIGA, ANO = 438866, 2027
ARQUIVO = Path("historico_passado.json")
RESERVA = {"BE", "IR"}


def chave(dono):
    """Identifica o GM entre temporadas sem publicar o código dele na ESPN."""
    return hashlib.sha256(str(dono).encode()).hexdigest()[:12]


def acumular(jogadores, p, ano):
    reserva = p.slot_position in RESERVA
    if not p.points:
        return
    j = jogadores.setdefault(str(p.playerId), {"nome": p.name, "j": 0, "pts": 0, "banco": 0, "max": 0, "anos": [ano]})
    if reserva:
        j["banco"] += p.points
    else:
        j["j"] += 1
        j["pts"] += p.points
        j["max"] = max(j["max"], p.points)


def temporada(times, boxes, ano, encerrada):
    """times = objetos da ESPN; boxes = lista de confrontos, um dia de cada vez."""
    saida = {t.team_id: {"donos": [chave(o.get("id")) for o in t.owners], "nome": t.team_name,
                         "pos": (t.final_standing or t.standing) if encerrada else t.standing,
                         "campeao": bool(encerrada and t.final_standing == 1), "jogadores": {}}
             for t in times}
    for jogo in boxes:
        for time, elenco in ((jogo.home_team, jogo.home_lineup), (jogo.away_team, jogo.away_lineup)):
            alvo = saida.get(getattr(time, "team_id", time))
            if alvo:
                for p in elenco:
                    acumular(alvo["jogadores"], p, ano)
    for t in times:  # sem dia a dia (anos antigos): guarda ao menos o elenco final
        if not saida[t.team_id]["jogadores"]:
            saida[t.team_id]["jogadores"] = {str(p.playerId): {"nome": p.name, "j": 0, "pts": 0, "banco": 0, "max": 0, "anos": [ano]}
                                             for p in t.roster}
    return saida


def numeros_camisa():
    """Número atual de cada jogador em atividade na NBA. Se a ESPN falhar, o site mostra uma estrela no lugar."""
    numeros = {}
    for time in range(1, 31):
        try:
            url = f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/{time}/roster"
            with urllib.request.urlopen(url, timeout=10) as resposta:
                for a in json.load(resposta)["athletes"]:
                    if a.get("jersey"):
                        numeros[int(a["id"])] = str(a["jersey"])
        except Exception as erro:
            print(f"::warning::Números do time {time} não vieram: {type(erro).__name__} {erro}")
    return numeros


def juntar(anos, times_atuais, numeros=None):
    """Para cada time de hoje, soma tudo o que os GMs dele fizeram em todas as temporadas."""
    saida = {}
    for atual in times_atuais:
        donos = {chave(o.get("id")) for o in atual.owners}
        jogadores, temporadas, titulos = {}, [], []
        for ano in sorted(anos, key=int):
            meus = [t for t in anos[ano].values() if donos & set(t["donos"])]
            for t in meus[:1]:
                if t["campeao"]:
                    titulos.append(int(ano))
                for pid, x in t["jogadores"].items():
                    j = jogadores.setdefault(pid, {"id": int(pid), "nome": x["nome"], "j": 0, "pts": 0, "banco": 0, "max": [0, 0], "temp": [0, 0], "anos": []})
                    for k in ("j", "pts", "banco"):
                        j[k] += x[k]
                    j["anos"].append(int(ano))
                    # recordes: [pontos, temporada] do melhor jogo e do melhor ano
                    j["max"] = max(j["max"], [x.get("max", 0), int(ano)])
                    j["temp"] = max(j["temp"], [x["pts"], int(ano)])
                elenco = sorted(t["jogadores"].values(), key=lambda x: -x["pts"])[:12]
                temporadas.append({"ano": int(ano), "nome": t["nome"], "pos": t["pos"],
                                   "elenco": [[x["nome"], round(x["pts"])] for x in elenco]})
        idolos = sorted(jogadores.values(), key=lambda j: (-j["pts"], -len(j["anos"])))  # todos: o GM pode homenagear quem quiser
        for j in idolos:
            if numeros and j["id"] in numeros:
                j["num"] = numeros[j["id"]]
            j["pts"], j["banco"] = round(j["pts"]), round(j["banco"])
            j["max"][0], j["temp"][0] = round(j["max"][0]), round(j["temp"][0])
        # sugestão do site: os três maiores que têm história de verdade com a franquia
        sugeridos = [j["id"] for j in idolos if j["j"] >= 50 or (len(j["anos"]) >= 2 and j["j"] >= 15)][:3]
        saida[atual.team_id] = {"titulos": titulos, "idolos": idolos, "sugeridos": sugeridos,
                                "temporadas": temporadas[::-1]}
    return saida


def dias_da_temporada(liga):
    for confronto, dias in sorted(liga.matchup_ids.items()):
        for dia in sorted(int(d) for d in dias):
            yield from liga.box_scores(matchup_period=confronto, scoring_period=dia, matchup_total=False)


def main():
    from espn_api.basketball import League
    anos = json.loads(ARQUIVO.read_text(encoding="utf-8")) if ARQUIVO.exists() else {}
    for ano in range(2018, ANO):
        if str(ano) in anos:
            continue
        try:
            liga = League(league_id=LIGA, year=ano)
            boxes = list(dias_da_temporada(liga)) if ano >= 2019 else []
            anos[str(ano)] = temporada(liga.teams, boxes, ano, True)
            print(ano, "lido:", len(boxes), "confrontos-dia")
        except Exception as erro:  # ano fechado ou indisponível: segue para o próximo
            print(f"::warning::{ano} não abriu: {type(erro).__name__} {erro}")
    ARQUIVO.write_text(json.dumps(anos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


if __name__ == "__main__":
    main()
