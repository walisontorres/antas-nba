"""Caixa de mensagens: cria recados no Supabase, confere promessas e envia e-mails."""
import json, os, random, re, smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path
from urllib.request import Request, urlopen

import email_troca

PRIORIDADE = ["banco", "cobrado", "sozinho", "fase", "reforco", "lesao", "semana", "mal", "voando", "feliz"]
PEDE_REFORCO = {"sozinho", "fase", "quebrada_r"}  # aqui a promessa é contratar, não escalar
PRAZO_REFORCO = timedelta(days=10)
RESERVA = {"BE", "IR"}
INTERVALO_TIME = timedelta(hours=20)   # no máximo 1 recado novo por time nesse intervalo
INTERVALO_JOGADOR = timedelta(days=5)  # o mesmo jogador só volta depois disso
INTERVALO_ASSUNTO = timedelta(days=10)
EFEITO = {"apoio": 5, "duro": -10, "cumprida": 15, "quebrada": -25}


def config():
    txt = Path("config.js").read_text(encoding="utf-8")
    acha = lambda k: (re.search(k + r'\s*:\s*"([^"]*)"', txt) or [None, ""])[1]
    return acha("url").rstrip("/"), acha("site").rstrip("/")


def api(metodo, caminho, corpo=None):
    url, _ = config()
    req = Request(f"{url}/rest/v1/{caminho}", method=metodo,
                  data=json.dumps(corpo).encode() if corpo is not None else None,
                  headers={"apikey": os.environ["SUPABASE_SECRET"], "Content-Type": "application/json",
                           "Prefer": "return=representation"})
    with urlopen(req, timeout=30) as r:
        return json.loads(r.read() or "[]")


def quando(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def falar(frases, tipo, j, extra=None, usados=()):
    """Junta o jeito do atleta (formal ou solto) com o estado de espírito e evita frase repetida."""
    banco = frases["msgs"][tipo]
    humor = j.get("humor", 50)
    ideal = "bravo" if humor < 35 else "carinhoso" if humor > 70 else "calmo"
    if "bravo" not in banco:  # assunto alegre
        ideal = "empolgado" if humor > 70 else "carinhoso" if humor > 45 else "calmo"
    outros = [t for t in ("bravo", "calmo", "carinhoso", "empolgado") if t in banco and t != ideal]
    clima = ideal if ideal in banco and (not outros or random.random() < 0.6) else random.choice(outros)
    valores = {"novo": "", "semana": j.get("media"), "posicao": "", **j, **(extra or {})}
    def ineditas(tons):
        frases_prontas = [(t, f.format(**valores)) for t in tons for f in banco.get(t, [])]
        return [(t, f) for t, f in frases_prontas if not any(f in u for u in usados)]
    todos = [t for t in ("formal", "informal", "bravo", "calmo", "carinhoso", "empolgado") if t in banco]
    opcoes = ineditas([clima]) if random.random() < 0.7 else ineditas([j["tom"]])
    opcoes = opcoes or ineditas([clima, j["tom"]]) or ineditas(todos) or [(clima, banco[clima][0].format(**valores))]
    tom, corpo = random.choice(opcoes)
    abre = random.choice(frases["aberturas"][tom])
    return f"{abre} {corpo}".strip()


def nova(frases, time, j, tipo, extra=None):
    usados = [m["texto"] for m in api("GET", f"mensagens?team_id=eq.{time}&select=texto&order=criada.desc&limit=150")]
    linha = {"team_id": time, "player_id": j["id"], "jogador": j["nome"], "tipo": tipo,
             "emoji": frases["msgs"][tipo]["emoji"], "texto": falar(frases, tipo, j, extra, usados)}
    return api("POST", "mensagens", linha)


def conferir(msg, jogos):
    """Primeiro jogo do atleta depois da resposta: foi titular ou não? None = ainda não jogou."""
    resposta = quando(msg["respondida"])
    for g in sorted(jogos, key=lambda g: g["data"]):
        if g["data"] > resposta:
            return "quebrada" if g["slot"] in RESERVA else "cumprida"
    return None


def processar(dados, jogos, frases, chegadas=None, agora=None):
    agora = agora or datetime.now(timezone.utc)
    gms = api("GET", "gms?select=team_id,email")
    com_gm = {g["team_id"] for g in gms}
    desde = (agora - timedelta(days=14)).strftime("%Y-%m-%dT%H:%M:%SZ")
    for t in dados["times"]:
        if t["id"] not in com_gm:
            continue
        elenco = {j["id"]: j for j in t["elenco"]}
        antigas = api("GET", f"mensagens?team_id=eq.{t['id']}&or=(criada.gte.{desde},promessa.eq.pendente)")

        # 1) promessas
        for m in antigas:
            if m["promessa"] != "pendente":
                continue
            j = elenco.get(m["player_id"])
            sufixo = ""
            if not j:
                fim = "cancelada"
            elif m["tipo"] in PEDE_REFORCO:
                sufixo = "_r"
                resposta = quando(m["respondida"])
                if any(d > resposta for d in (chegadas or {}).get(t["id"], [])):
                    fim = "cumprida"
                else:
                    fim = "quebrada" if agora - resposta > PRAZO_REFORCO else None
            else:
                fim = conferir(m, jogos.get((t["id"], m["player_id"]), []))
            if not fim:
                continue
            if j:
                nova(frases, t["id"], j, fim + sufixo)
            api("PATCH", f"mensagens?id=eq.{m['id']}", {"promessa": fim, "resolvida": agora.isoformat()})
            m["promessa"] = fim

        # 2) respostas e promessas mexem no humor
        for m in antigas:
            j = elenco.get(m["player_id"])
            if j:
                efeito = EFEITO.get(m["promessa"], 0) + EFEITO.get(m["resposta_tipo"], 0)
                j["humor"] = max(0, min(100, j["humor"] + efeito))
        if elenco:
            t["humor"] = round(sum(j["humor"] * (j["media"] + 5) for j in elenco.values()) /
                               sum(j["media"] + 5 for j in elenco.values()))

        aplicar_extras(t, elenco, agora)

        # 3) no máximo um recado novo, de vez em quando
        espontaneas = [m for m in antigas if m["tipo"] in PRIORIDADE]
        if any(agora - quando(m["criada"]) < INTERVALO_TIME for m in espontaneas):
            continue
        def pode(r):
            minhas = [m for m in antigas if m["player_id"] == r["id"]]
            return not any(agora - quando(m["criada"]) < INTERVALO_JOGADOR or
                           (m["tipo"] == r["tipo"] and agora - quando(m["criada"]) < INTERVALO_ASSUNTO) or
                           m["promessa"] == "pendente" for m in minhas)
        candidatos = [r for r in t["recados"] if r["id"] in elenco and pode(r)]
        if candidatos:
            melhor = min(PRIORIDADE.index(r["tipo"]) for r in candidatos)
            r = random.choice([r for r in candidatos if PRIORIDADE.index(r["tipo"]) == melhor])
            nova(frases, t["id"], elenco[r["id"]], r["tipo"],
                 {k: r[k] for k in ("novo", "semana", "posicao") if k in r})

    enviar_emails(gms, dados, "mensagens")


def aplicar_extras(t, elenco, agora):
    """Capitão e agrado da semana também mexem na satisfação."""
    try:
        capitao = api("GET", f"capitaes?team_id=eq.{t['id']}")
        desde = (agora - timedelta(days=14)).strftime("%Y-%m-%dT%H:%M:%SZ")
        agrados = api("GET", f"agrados?team_id=eq.{t['id']}&criado=gte.{desde}")
    except Exception as erro:  # tabelas ainda não criadas
        print("::warning::Capitão/agrados indisponíveis:", type(erro).__name__)
        return
    def soma(j, valor, motivo):
        if valor:
            j["humor"] = max(8, min(100, j["humor"] + valor))
            j.setdefault("motivos", []).insert(0, [motivo, valor])
    for c in capitao[:1]:
        lider = elenco.get(c["player_id"])
        if lider:
            soma(lider, 8, "é o capitão")
            efeito = 5 if lider["humor"] >= 70 else -8 if lider["humor"] <= 35 else 0
            for j in elenco.values():
                if j is not lider:
                    soma(j, efeito, "capitão animado" if efeito > 0 else "capitão insatisfeito")
        antigo = elenco.get(c.get("anterior_id"))
        if antigo and agora - quando(c["escolhido"]) < timedelta(days=14):
            soma(antigo, -15, "perdeu a braçadeira")
    for a in agrados:
        j = elenco.get(a["player_id"])
        if not j:
            continue
        no_banco = j["jb"] >= 2
        if a["tipo"] == "festa":
            for outro in elenco.values():
                soma(outro, 1 if outro["jb"] >= 2 else 4, "festa do elenco")
        elif a["tipo"] == "conversa":
            soma(j, 12 if j["humor"] < 40 else 6, "conversa com o GM")
        else:
            valor = {"folga": -4 if no_banco else 12 if j["lesao"] else 8,
                     "elogio": 2 if no_banco else 9, "presente": 3 if no_banco else 9}[a["tipo"]]
            soma(j, valor, f"agrado: {a['tipo']}")
    if elenco:
        t["humor"] = round(sum(j["humor"] * (j["media"] + 5) for j in elenco.values()) /
                           sum(j["media"] + 5 for j in elenco.values()))


def enviar_emails(gms, dados, tabela):
    """tabela = "mensagens" (recados dos jogadores) ou "propostas" (trocas entre GMs)."""
    usuario, senha = os.environ.get("GMAIL_USER"), os.environ.get("GMAIL_SENHA")
    if not (usuario and senha):
        print("E-mail não configurado; pulando.")
        return
    filtro = "&status=eq.aberta" if tabela == "propostas" else ""
    pendentes = api("GET", f"{tabela}?email_enviado=is.false{filtro}&order=criada")
    campo = "para" if tabela == "propostas" else "team_id"
    times = {t["id"]: t for t in dados["times"]}
    _, site = config()
    enviados, falhou = set(), set()
    if not any(g["team_id"] == x[campo] for g in gms for x in pendentes):
        return
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as smtp:
        smtp.login(usuario, senha.replace(" ", ""))
        for g in gms:
            minhas = [x for x in pendentes if x[campo] == g["team_id"]]
            if not minhas:
                continue
            nome = times.get(g["team_id"], {}).get("nome", "Seu time")
            if tabela == "propostas":
                envios = [(f"🔁 {nome}: proposta de troca de {times.get(x['de'], {}).get('nome', 'outro GM')}",
                           *email_troca.montar(x, times, site, dados.get("regras")), [x["id"]]) for x in minhas]
            else:
                corpo = "\n\n".join(f"{m['emoji']} {m['jogador']}: {m['texto']}" for m in minhas)
                envios = [(f"🏀 {nome}: recado no vestiário", f"{corpo}\n\nResponda no site: {site}", None,
                           [m["id"] for m in minhas])]
            for assunto, texto, html, ids in envios:
                e = EmailMessage()
                e["From"], e["To"], e["Subject"] = f"Antas NBA <{usuario}>", g["email"], assunto
                e.set_content(texto)
                if html:
                    e.add_alternative(f"<html><head><meta charset='utf-8'></head><body style='font-family:sans-serif'>{html}</body></html>", subtype="html")
                try:
                    smtp.send_message(e)
                    enviados.update(ids)
                except smtplib.SMTPException as erro:
                    falhou.update(ids)
                    print("Falha ao enviar e-mail do time", g["team_id"], type(erro).__name__)
    # só marca o que saiu; quem ainda não tem conta recebe quando for cadastrado
    ids = [str(i) for i in enviados - falhou]
    if ids:
        api("PATCH", f"{tabela}?id=in.({','.join(ids)})", {"email_enviado": True})


if __name__ == "__main__":  # rodada curta, só para as propostas de troca
    url, site = config()
    if url and os.environ.get("SUPABASE_SECRET") and api("GET", "propostas?email_enviado=is.false&status=eq.aberta&limit=1"):
        with urlopen(f"{site}/dados.json", timeout=30) as r:
            dados = json.load(r)
        enviar_emails(api("GET", "gms?select=team_id,email"), dados, "propostas")
    else:
        print("Nenhuma proposta nova.")
