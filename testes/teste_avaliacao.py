"""Confere a avaliação de troca. Rodar: python testes/teste_avaliacao.py (precisa do node instalado)."""
import json, random, subprocess, sys
from datetime import date, datetime, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
import avaliacao

AGORA, HOJE = datetime(2027, 1, 2, 9), 80
ELEG = {"PG": ["PG", "G"], "SG": ["SG", "G"], "SF": ["SF", "F/C"], "PF": ["PF", "F/C"], "C": ["C", "F/C"]}
VAGAS = ["PG", "SG", "SF", "PF", "C", "G", "F/C"]
AGENDA = {"BOS": {d: AGORA + timedelta(days=d - HOJE) for d in range(1, 150, 2)}}


def atleta(i, fp, jogos=40, pos="C", lesao="", slot="BE"):
    s = {"FP": fp, "J": jogos, "MIN": 30.0, "tot": {"FP": fp * jogos}}
    st = {"ano": dict(s)} if jogos else {}
    if jogos >= 30:
        st |= {"d30": {**s, "J": 15}, "d15": {**s, "J": 7}, "d7": {**s, "J": 3}}
    return {"id": i, "nome": f"Atleta {i}", "pos": pos, "nba": "BOS", "slot": slot, "lesao": lesao, "st": st}


def liga(sorte=None):
    ids = iter(range(1, 999))
    val = (lambda n: round(sorte.uniform(5, 45), 1)) if sorte else (lambda n: 40.0 - 2 * n)
    times = [{"id": t, "elenco": [atleta(next(ids), val(n), sorte.choice([0, 5, 22, 35, 40]) if sorte else 40, pos=list(ELEG)[n % 5],
                                         lesao=sorte.choice(["", "", "OUT"]) if sorte else "", slot=(VAGAS + ["BE"] * 7)[n]) for n in range(14)]} for t in (1, 2)]
    return times, [atleta(next(ids), 12.0) for _ in range(6)]


def pronta(times, livres, extras=None, registros=None):
    base = {j["id"]: {"elegivel": ELEG[j["pos"]] + ["UT", "BE", "IR"]} for t in times for j in t["elenco"]}
    for i, x in (extras or {}).items():
        base[i] |= x
    return avaliacao.preparar(times, livres, AGENDA, registros or {}, HOJE, AGORA, base)


def motivos(j):
    return " | ".join(m[2] for m in j["av"]["motivos"])


# 1) quem perde jogo vale menos que quem faz a mesma média e joga sempre
times, livres = liga()
a, b = times[0]["elenco"], times[1]["elenco"]
b[2] = atleta(b[2]["id"], 36.0, jogos=20, pos="SF")
regras = pronta(times, livres)
assert sorted(regras["titulares"]) == sorted(VAGAS), regras
assert b[2]["pres"]["ano"] == [20, 20] and b[2]["st"]["ano"]["JP"] == 20, b[2]
assert b[2]["av"]["v"] < a[2]["av"]["v"] * 0.85 and "perde muito jogo" in motivos(b[2])
r = avaliacao.avaliar([b[2]], [a[2]], a, regras)
assert r["nota"] < 4 and any("perde muito jogo" in t for t in r["contra"]), r

# 2) troca idêntica é neutra
r = avaliacao.avaliar([b[1]], [a[1]], a, regras)
assert r["nota"] == 5 and r["titulo"] == "Troca equilibrada", r

# 3) dois medianos não pagam um craque, mesmo somando mais pontos
r = avaliacao.avaliar([b[9], b[10]], [a[0]], a, regras)
assert r["nota"] < 3.5 and any("dispensar 1 jogador " in t for t in r["contra"]), r

# 4) machucado por muito tempo é aposta: vale pouco e a nota nunca passa de 6
times, livres = liga()
a, b = times[0]["elenco"], times[1]["elenco"]
b[0]["lesao"] = "OUT"
regras = pronta(times, livres, {b[0]["id"]: {"volta": date(2027, 2, 10)}})
assert b[0]["av"]["risco"] and b[0]["av"]["v"] < 20 and "volta prevista para 10/02" in motivos(b[0]), b[0]["av"]
r = avaliacao.avaliar([b[0]], [a[13]], a, regras)
assert r["nota"] <= 6, r

times, livres = liga()
b = times[1]["elenco"]
b[0]["lesao"] = "OUT"
pronta(times, livres, {b[0]["id"]: {"acabou": True}})
assert b[0]["av"]["v"] == 0 and "fora do resto da temporada" in motivos(b[0]), b[0]["av"]

# 5) Python e JavaScript chegam à mesma nota e aos mesmos motivos
sorte = random.Random(7)
casos = []
for _ in range(40):
    times, livres = liga(sorte)
    registros = {j["id"]: [sorte.uniform(0, 50) for _ in range(20)] for t in times for j in t["elenco"]}
    regras = pronta(times, livres, registros=registros)
    a, b = times[0]["elenco"], times[1]["elenco"]
    for _ in range(10):
        vem, vai = sorte.sample(b, sorte.randint(1, 3)), sorte.sample(a, sorte.randint(1, 3))
        casos.append({"args": [vem, vai, a, regras], "py": avaliacao.avaliar(vem, vai, a, regras)})
js = json.loads(subprocess.run(
    ["node", "-e", f"const A=require({json.dumps(str(RAIZ / 'avaliacao.js'))});const c=JSON.parse(require('fs').readFileSync(0));console.log(JSON.stringify(c.map(x=>A.avaliar(...x))))"],
    input=json.dumps([c["args"] for c in casos]), capture_output=True, text=True, check=True).stdout)
for c, outro in zip(casos, js):
    for k in ("nota", "titulo", "contra", "favor"):
        assert c["py"][k] == outro[k], (k, c["py"][k], outro[k])
print(f"Tudo certo: {len(casos)} trocas iguais em Python e JavaScript.")
