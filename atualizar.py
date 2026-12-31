"""Lê a liga na ESPN e gera site/ com os dados e os recados dos jogadores."""
import json, shutil
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median

LIGA, ANO = 438866, 2027


def media(p, periodo):
    s = p.stats.get(f"{ANO}_{periodo}", {})
    # liga por pontos usa a pontuação da ESPN; por categorias, cai nos pontos reais (PTS)
    v = s.get("applied_avg") or (s.get("avg") or {}).get("PTS") or 0
    return round(float(v), 1)


def resumo(p):
    return {"nome": p.name, "pos": p.position, "nba": p.proTeam, "slot": p.lineupSlot,
            "media": media(p, "total"), "ult15": media(p, "last_15"),
            "lesao": p.injuryStatus if p.injured else "",
            "troca": "TRADE" in str(p.acquisitionType or "")}


def recados(elenco):
    """Cada jogador manda no máximo um recado; o primeiro motivo que valer ganha."""
    ativos = sorted((j for j in elenco if j["media"] > 0), key=lambda j: -j["media"])
    if len(ativos) < 4:
        return []
    craque, apoio = ativos[0], mean(j["media"] for j in ativos[1:6])
    meio = median(j["media"] for j in ativos)
    reforcos = [j for j in ativos if j["troca"] and j["media"] >= meio and j is not craque]
    saida = []
    for j in elenco:
        msg = None
        forma = j["ult15"] / j["media"] if j["media"] and j["ult15"] else 1
        if j["lesao"]:
            msg = ("😷", "Chefe, tô no departamento médico. Volto assim que liberarem.")
        elif j is craque and reforcos:
            msg = ("🤝", f"Boa troca, chefe! {reforcos[0]['nome']} chegou e elevou o nível.")
        elif j is craque and j["media"] >= 1.25 * apoio:
            msg = ("😤", "Tô carregando esse time sozinho. Reforça o elenco ou me troca.")
        elif j["slot"] == "BE" and j["media"] > meio:
            msg = ("🪑", "Banco, sério? Quero jogar ou quero sair.")
        elif forma >= 1.2:
            msg = ("🔥", "Tô voando nos últimos 15 dias. Pode confiar em mim.")
        elif forma <= 0.8:
            msg = ("😓", "Sei que caí de rendimento. Vou recuperar.")
        if msg:
            saida.append({"de": j["nome"], "emoji": msg[0], "texto": msg[1]})
    return saida


def montar(times):
    saida = []
    for t in times:
        elenco = [resumo(p) for p in t.roster]
        # só nome e inicial: o site é público
        gms = [f"{o.get('firstName', '').title()} {o.get('lastName', ' ')[:1].upper()}.".strip()
               for o in t.owners]
        saida.append({"id": t.team_id, "nome": t.team_name, "gm": " e ".join(gms),
                      "v": t.wins, "d": t.losses,
                      "elenco": sorted(elenco, key=lambda j: -j["media"]),
                      "recados": recados(elenco)})
    return sorted(saida, key=lambda t: (-t["v"], t["d"]))


if __name__ == "__main__":
    from espn_api.basketball import League
    liga = League(league_id=LIGA, year=ANO)
    dados = {"liga": liga.settings.name,
             "atualizado": datetime.now(timezone.utc).isoformat(),
             "times": montar(liga.teams)}
    Path("site").mkdir(exist_ok=True)
    shutil.copy("index.html", "site/index.html")
    Path("site/dados.json").write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    print(len(dados["times"]), "times atualizados")
