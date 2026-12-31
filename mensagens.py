"""Caixa de mensagens: cria recados no Supabase, confere promessas e envia e-mails."""
import json, os, random, re, smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path
from urllib.request import Request, urlopen

PRIORIDADE = ["banco", "sozinho", "reforco", "lesao", "mal", "voando", "feliz"]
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


def falar(frases, tipo, j, novo=""):
    tom = j["tom"]
    abre = random.choice(frases["aberturas"][tom])
    corpo = random.choice(frases["msgs"][tipo][tom]).format(novo=novo, **j)
    return f"{abre} {corpo}".strip()


def nova(frases, time, j, tipo, novo=""):
    linha = {"team_id": time, "player_id": j["id"], "jogador": j["nome"], "tipo": tipo,
             "emoji": frases["msgs"][tipo]["emoji"], "texto": falar(frases, tipo, j, novo)}
    return api("POST", "mensagens", linha)


def conferir(msg, jogos):
    """Primeiro jogo do atleta depois da resposta: foi titular ou não? None = ainda não jogou."""
    resposta = quando(msg["respondida"])
    for g in sorted(jogos, key=lambda g: g["data"]):
        if g["data"] > resposta:
            return "quebrada" if g["slot"] in RESERVA else "cumprida"
    return None


def processar(dados, jogos, frases, agora=None):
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
            fim = conferir(m, jogos.get((t["id"], m["player_id"]), [])) if j else "cancelada"
            if not fim:
                continue
            if j:
                nova(frases, t["id"], j, fim)
            api("PATCH", f"mensagens?id=eq.{m['id']}", {"promessa": fim, "resolvida": agora.isoformat()})
            m["promessa"] = fim

        # 2) respostas e promessas mexem no humor
        for m in antigas:
            j = elenco.get(m["player_id"])
            if j:
                efeito = EFEITO.get(m["promessa"], 0) + EFEITO.get(m["resposta_tipo"], 0)
                j["humor"] = max(0, min(100, j["humor"] + efeito))
        if elenco:
            t["humor"] = round(sum(j["humor"] for j in elenco.values()) / len(elenco))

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
            nova(frases, t["id"], elenco[r["id"]], r["tipo"], r.get("novo", ""))

    enviar_emails(gms, {t["id"]: t["nome"] for t in dados["times"]})


def enviar_emails(gms, nomes):
    usuario, senha = os.environ.get("GMAIL_USER"), os.environ.get("GMAIL_SENHA")
    if not (usuario and senha):
        print("E-mail não configurado; pulando.")
        return
    msgs = api("GET", "mensagens?email_enviado=is.false&order=criada")
    props = api("GET", "propostas?email_enviado=is.false&status=eq.aberta&order=criada")
    if not (msgs or props):
        return
    _, site = config()
    falhou = set()
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as smtp:
        smtp.login(usuario, senha.replace(" ", ""))
        for g in gms:
            linhas = [f"{m['emoji']} {m['jogador']}: {m['texto']}" for m in msgs if m["team_id"] == g["team_id"]]
            linhas += [f"🔁 Proposta de {nomes.get(p['de'], 'outro GM')}: oferece {p['oferece']}, pede {p['pede']}. {p['bilhete']}"
                       for p in props if p["para"] == g["team_id"]]
            if not linhas:
                continue
            e = EmailMessage()
            e["From"], e["To"] = f"Antas NBA <{usuario}>", g["email"]
            e["Subject"] = f"🏀 {nomes.get(g['team_id'], 'Seu time')}: recado no vestiário"
            e.set_content("\n\n".join(linhas) + f"\n\nResponda no site: {site}")
            try:
                smtp.send_message(e)
            except smtplib.SMTPException as erro:
                falhou.add(g["team_id"])
                print("Falha ao enviar e-mail do time", g["team_id"], type(erro).__name__)
    for tabela, linhas, campo in (("mensagens", msgs, "team_id"), ("propostas", props, "para")):
        ids = [str(x["id"]) for x in linhas if x[campo] not in falhou]
        if ids:
            api("PATCH", f"{tabela}?id=in.({','.join(ids)})", {"email_enviado": True})
