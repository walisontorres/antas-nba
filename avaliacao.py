"""Avaliação fantasy: quanto cada jogador vale para um GM e se uma troca compensa.

O valor de um jogador (v) é a pontuação fantasy esperada por jogo do time dele da NBA. Jogo perdido vale zero,
então quem faz 30 pontos mas falta a cada três jogos vale perto de 20.

preparar() roda no atualizar.py e grava v e os motivos em dados.json. avaliar() junta tudo para uma troca;
avaliacao.js faz a mesma conta no site, e testes/teste_avaliacao.py confere que os dois dão o mesmo resultado.
"""
from datetime import date, timedelta
from math import floor
from statistics import mean, median, pstdev

RESERVA = {"BE", "IR", ""}
JANELAS = {"d7": 7, "d15": 15, "d30": 30}
BANCO = 0.35  # quanto pesa quem fica no banco: ele só entra nos dias em que o titular não joga
VAGAS_BANCO = 4


def num(v, casas=1):
    """Número com vírgula, arredondado igual ao do site."""
    n = floor(abs(v) * 10 ** casas + 0.5 + 1e-9) / 10 ** casas
    return f"{'-' if v < 0 and n else ''}{n:.{casas}f}".replace(".", ",")


# ---------- jogador ----------
def registros(boxes):
    """Pontuação de cada jogo disputado, com os atletas que estavam em algum time da liga no dia."""
    saida = {}
    for dia in sorted(boxes):
        for jogo in boxes[dia]:
            for p in list(jogo.home_lineup) + list(jogo.away_lineup):
                reais = (p.stats.get(str(dia)) or {}).get("total") or {}
                if p.points or reais.get("MIN"):
                    saida.setdefault(p.playerId, {})[dia] = p.points
    return {i: list(v.values()) for i, v in saida.items()}


def presenca(st, dias, hoje):
    """{período: [jogou, perdeu]}, comparando com os jogos que o time da NBA já fez."""
    if not dias:
        return {}
    saida = {}
    for nome in ("ano", "d30", "d15", "d7"):
        inicio = hoje - JANELAS[nome] if nome in JANELAS else 0
        total = sum(inicio <= d < hoje for d in dias)
        jogou = st.get(nome, {}).get("J", 0)
        # quem trocou de time na NBA pode ter mais jogos que o time atual
        saida[nome] = [jogou, max(0, total - jogou)]
    return saida


def quantil(lista, q):
    s = sorted(lista)
    return s[min(len(s) - 1, int(q * len(s)))]


def jogador(j, ctx):
    """Valor e motivos de um atleta. Cada motivo é [sinal, peso em pontos, texto]."""
    st, pres = j["st"], j["pres"]
    ano = st.get("ano", {})
    jogos = ano.get("J", 0)
    motivos = []
    def diz(sinal, peso, texto):
        motivos.append([sinal, round(abs(peso), 1), texto])

    # quanto rende quando joga: temporada, com peso extra para o momento; pouca amostra puxa para a projeção da ESPN
    partes = [(ano["FP"], 0.55)] if ano else []
    partes += [(st[k]["FP"], p * min(1, st[k].get("J", 0) / cheio)) for k, p, cheio in (("d30", 0.30, 8), ("d15", 0.15, 5)) if k in st]
    peso = sum(p for _, p in partes)
    fp = sum(v * p for v, p in partes) / peso if peso else 0
    if j.get("proj"):
        fp = (fp * jogos + j["proj"] * 6) / (jogos + 6)
    fp = max(fp, 0)

    # quanto joga: começa em 85% e vai acreditando no histórico conforme os jogos passam
    jogou, perdeu = pres.get("ano", [jogos, 0])
    total = jogou + perdeu
    disp = (jogou + 17) / (total + 20)
    fora = perdeu / total if total else 0
    j30, p30 = pres.get("d30", [0, 0])
    if not j["lesao"] and j30 + p30:
        disp = 0.75 * disp + 0.25 * (j30 + 2.55) / (j30 + p30 + 3)
    if jogos and total >= 10 and fora >= 0.2:
        diz(-1, fp * fora, f"perde muito jogo: jogou {jogou} e perdeu {perdeu} dos {total} do time ({num(fora * 100, 0)}%)")
    elif total >= 15 and fora <= 0.05:
        diz(1, fp * 0.1, f"quase não perde jogo: jogou {jogou} de {total}")
    elif not j["lesao"] and p30 >= 4:
        diz(-1, fp * 0.12, f"perdeu {p30} dos últimos {j30 + p30} jogos do time")

    # lesão: desconta os jogos que ainda vai perder
    dias_fora = 0
    if j["lesao"]:
        futuros = ctx["futuros"].get(j["nba"], [])
        volta = j.get("volta")
        sem_data = 3 if j["lesao"] == "DAY_TO_DAY" else 45 if p30 and not j30 else 14
        retorno = date.max if j.get("acabou") else volta or ctx["agora"].date() + timedelta(days=sem_data)
        dias_fora = max(0, (retorno - ctx["agora"].date()).days)
        perdera = sum(d.date() < retorno for d in futuros) / len(futuros) if futuros else 0
        disp *= 1 - perdera
        quando = "fora do resto da temporada" if j.get("acabou") else f"volta prevista para {volta:%d/%m}" if volta else "sem data de volta informada"
        diz(-1, fp * max(perdera, 0.1), f"está machucado, {quando}")
    v = fp * disp

    # momento e minutos
    d15 = st.get("d15", {})
    if d15.get("J", 0) >= 4 and ano.get("FP", 0) > 0:
        ritmo = d15["FP"] / ano["FP"]
        if abs(ritmo - 1) >= 0.15:
            diz(1 if ritmo > 1 else -1, d15["FP"] - ano["FP"],
                f"está em {'alta' if ritmo > 1 else 'queda'}: {num(d15['FP'])} pontos fantasy por jogo nos últimos 15 dias, contra {num(ano['FP'])} na temporada")
        minutos = d15.get("MIN", 0) / ano["MIN"] if ano.get("MIN") else 1
        if abs(minutos - 1) >= 0.12:
            v *= 1.03 if minutos > 1 else 0.96
            diz(1 if minutos > 1 else -1, fp * abs(minutos - 1) / 2,
                f"{'ganhou' if minutos > 1 else 'perdeu'} espaço na rotação: {num(d15['MIN'], 0)} minutos nos últimos 15 dias, contra {num(ano['MIN'], 0)} na temporada")

    # regularidade: num confronto semanal, quem oscila demais derruba a semana
    serie = ctx["registros"].get(j["id"], [])
    faixa = None
    if len(serie) >= 10 and mean(serie) > 0:
        faixa = [round(quantil(serie, 0.2)), round(quantil(serie, 0.8))]
        oscila = pstdev(serie) / mean(serie) / ctx["oscilacao"]
        if oscila >= 1.25:
            v *= 0.95
            diz(-1, fp * 0.05, f"é imprevisível: em noite ruim faz {faixa[0]}, em noite boa faz {faixa[1]}")
        elif oscila <= 0.65:
            v *= 1.03
            diz(1, fp * 0.05, f"é regular: costuma ficar entre {faixa[0]} e {faixa[1]} pontos fantasy")

    if jogos < 8:
        diz(-1, fp * 0.15, f"tem só {jogos} {'jogo' if jogos == 1 else 'jogos'} na temporada, pouco para confiar na média" if jogos
            else "ainda não jogou na temporada")

    # calendário das próximas duas semanas
    prox = ctx["proximos"].get(j["nba"])
    if prox is not None and dias_fora < 7 and abs(prox - ctx["prox_medio"]) >= 2:
        mais = prox > ctx["prox_medio"]
        diz(1 if mais else -1, fp * 0.06, f"tem {'calendário cheio' if mais else 'calendário fraco'}: {prox} jogos nos próximos 14 dias")

    return {"fp": round(fp, 1), "v": round(v, 1), "faixa": faixa, "prox": prox,
            "risco": bool((total >= 10 and fora >= 0.35) or dias_fora > 21 or jogos < 8),
            "motivos": sorted(motivos, key=lambda m: -m[1])}


def preparar(times, livres, agenda, registros_, hoje, agora, extras):
    """Põe j["pres"], j["av"] e os jogos perdidos de cada período em todo mundo; devolve o que a troca precisa saber.

    agenda = {time da NBA: {dia da temporada: data do jogo}}; extras = {id: {"proj", "volta", "acabou", "elegivel"}}.
    """
    elencos = [j for t in times for j in t["elenco"]]
    ctx = {"agora": agora, "registros": registros_,
           "futuros": {t: [d for n, d in g.items() if n >= hoje] for t, g in agenda.items()},
           "proximos": {t: sum(hoje <= n < hoje + 14 for n in g) for t, g in agenda.items()}}
    ctx["prox_medio"] = median(ctx["proximos"].values()) if agenda else 0
    ctx["oscilacao"] = median([pstdev(s) / mean(s) for s in registros_.values() if len(s) >= 10 and mean(s) > 0] or [0.5]) or 0.5
    for j in elencos + livres:
        x = extras.get(j["id"], {})
        j["pres"] = presenca(j["st"], agenda.get(j["nba"]), hoje)
        for nome, (_, perdeu) in j["pres"].items():
            if nome in j["st"]:
                j["st"][nome]["JP"] = perdeu
        j["av"] = jogador({**j, "proj": x.get("proj"), "volta": x.get("volta"), "acabou": x.get("acabou")}, ctx)
    for j in elencos:
        j["eleg"] = [s for s in x if s not in RESERVA] if (x := extras.get(j["id"], {}).get("elegivel")) else [j["pos"]]

    saudaveis = sorted((j["av"]["v"] for j in livres if not j["lesao"]), reverse=True)[:5]
    livre = round(mean(saudaveis), 1) if saudaveis else 0
    for j in elencos:
        if j["av"]["v"] <= livre * 1.05:
            j["av"]["motivos"].append([-1, round(j["av"]["fp"] * 0.1, 1), f"rende quase o mesmo que um jogador livre, que vale {num(livre)}"])
            j["av"]["motivos"].sort(key=lambda m: -m[1])
    vagas = {}
    for j in elencos:
        if j["slot"] not in RESERVA:
            vagas[j["slot"]] = vagas.get(j["slot"], 0) + 1
    titulares = [s for s in sorted(vagas) for _ in range(floor(vagas[s] / len(times) + 0.5))]
    return {"livre": livre, "titulares": titulares}


# ---------- troca (igual ao avaliacao.js) ----------
def forca(elenco, regras):
    """Melhor time titular possível, respeitando as posições, mais uma parte do banco."""
    vagas = regras["titulares"]
    # três jogadores livres completam o elenco: ninguém precisa jogar com vaga vazia
    fila = sorted([(j["av"]["v"], j["eleg"]) for j in elenco] + [(regras["livre"], vagas)] * 3, key=lambda x: -x[0])
    dono, total, banco = {}, 0, []

    def encaixa(i, vistas):
        for n, s in enumerate(vagas):
            if s in fila[i][1] and n not in vistas:
                vistas.add(n)
                if n not in dono or encaixa(dono[n], vistas):
                    dono[n] = i
                    return True
        return False
    for i, (v, _) in enumerate(fila):
        if encaixa(i, set()):
            total += v
        elif len(banco) < VAGAS_BANCO:
            banco.append(v)
    return total + BANCO * sum(banco)


def limita(x, a, b):
    return max(a, min(b, x))


TITULOS = [(8, "Excelente para você"), (6.5, "Boa para você"), (5.5, "Leve vantagem para você"),
           (4.5, "Troca equilibrada"), (3.5, "Leve desvantagem para você"), (2, "Ruim para você"), (-1, "Péssima para você")]


def avaliar(vem, vai, elenco, regras):
    """Nota de 0 a 10 (5 = neutra) para o dono do elenco, que recebe vem e entrega vai."""
    livre = regras["livre"]
    valor = lambda lista: sum(j["av"]["v"] for j in lista)
    bruto = lambda lista: sum(j["av"]["fp"] for j in lista)
    sobra = len(vai) - len(vem)  # vaga que abre é preenchida com um jogador livre, e vice-versa
    ganho, perda = valor(vem) + livre * max(0, sobra), valor(vai) + livre * max(0, -sobra)
    base = max(ganho, perda, 20)  # entre reservas, uma diferença pequena não vira nota extrema
    saem = {j["id"] for j in vai}
    impacto = forca([j for j in elenco if j["id"] not in saem] + vem, regras) - forca(elenco, regras)
    nota = limita(5 + 15 * (0.7 * (ganho - perda) / base + 0.3 * impacto / base), 0, 10)
    # aposta: se uma parte importante do que chega é arriscada, a troca não passa de 6
    apostas = [j for j in vem if j["av"]["risco"] and j["av"]["fp"] >= 0.3 * max(bruto(vem), 1)]
    arriscada = bool(apostas) and nota > 6
    if arriscada:
        nota = 6
    nota = floor(nota * 10 + 0.5 + 1e-9) / 10
    titulo = "Arriscada para você" if arriscada else next(t for corte, t in TITULOS if nota >= corte)

    contra, favor = [], []
    def diz(x, peso, texto):
        (favor if x > 0 else contra).append([peso, texto])
    if abs(ganho - perda) / base >= 0.03:
        vaga = f", contando {num(livre)} por vaga {'aberta' if sobra > 0 else 'ocupada'} (o que rende um jogador livre)" if sobra else ""
        diz(ganho - perda, abs(ganho - perda) + 100,
            f"Você recebe {num(ganho)} e entrega {num(perda)} de valor fantasy por jogo, já descontados os jogos perdidos{vaga}.")
    if abs(impacto) >= 0.5:
        diz(impacto, abs(impacto) + 50, f"Seu time fica {num(abs(impacto))} pontos por jogo mais {'forte' if impacto > 0 else 'fraco'}, contando as posições de titular e o banco.")
    media = bruto(vem) - bruto(vai)
    if not sobra and abs(media) >= 1 and media * (ganho - perda) < 0:
        diz(ganho - perda, 99, f"Só pela média você {'ganharia' if media > 0 else 'perderia'} {num(abs(media))} pontos por jogo, mas jogos perdidos e riscos viram a conta.")
    for lista, lado in ((vem, 1), (vai, -1)):
        for j in lista:
            for sinal, peso, texto in j["av"]["motivos"][:4]:
                diz(sinal * lado, peso, f"{j['nome']}{'' if lado > 0 else ' (sai)'} {texto}.")
    if arriscada:
        contra.append([200, f"A nota para em 6,0 porque {' e '.join(j['nome'] for j in apostas)} {'é aposta' if len(apostas) == 1 else 'são apostas'}: pode render muito ou quase nada."])
    if sobra < 0:
        contra.append([0, f"Você precisa dispensar {-sobra} {'jogador' if sobra == -1 else 'jogadores'} para receber todos."])
    textos = lambda lista: [t for _, t in sorted(lista, key=lambda x: -x[0])]
    return {"nota": nota, "titulo": titulo, "ganho": ganho, "perda": perda, "impacto": impacto,
            "contra": textos(contra), "favor": textos(favor)}
