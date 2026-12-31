const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const C = window.CONFIG || {};
const db = C.url && C.chave && window.supabase ? window.supabase.createClient(C.url, C.chave) : null;
let D, F, gm = null, aba = 'time', timeSel = 0, periodo = 'ano', busca = '', comparar = [], msgs = [];

const time = id => D.times.find(t => t.id === id);
const jogadores = () => D.times.flatMap(t => t.elenco.map(j => ({...j, dono: t.nome}))).concat(D.livres.map(j => ({...j, dono: 'Livre'})));
const cara = h => h >= 75 ? '😄' : h >= 45 ? '😐' : '😡';
const camisa = (nome, humor) => {
  const cor = [...nome].reduce((a, c) => a + c.charCodeAt(0), 0) * 37 % 360;
  const ini = nome.split(' ').slice(0, 2).map(p => p[0]).join('');
  return `<div class="camisa"><svg viewBox="0 0 46 46" width="46" height="46"><path d="M10 4h8q5 9 10 0h8l1 12 5 3v23H4V19l5-3z" fill="hsl(${cor} 55% 40%)"/><text x="23" y="33" text-anchor="middle" font-size="14" font-weight="700" fill="#fff">${esc(ini)}</text></svg>${humor == null ? '' : `<span>${cara(humor)}</span>`}</div>`;
};
const medidor = h => `<div class="bar"><i style="width:${h}%;background:hsl(${h * 1.2} 70% 50%)"></i></div><small>Satisfação ${h}%</small>`;

/* ---------- Vestiário ---------- */
function telaTime() {
  const t = D.times[timeSel];
  return `<select id="sel" aria-label="Time">${D.times.map((t, i) => `<option value="${i}" ${i == timeSel ? 'selected' : ''}>${i + 1}. ${esc(t.nome)} (${t.v}-${t.d}) · ${esc(t.gm)}</option>`).join('')}</select>
  <div class="r">Clima do vestiário${medidor(t.humor)}</div>
  <h2>Elenco</h2><small>Valeu e Banco: pontos dos últimos 14 dias</small>
  ${t.elenco.map(j => `<div class="r f">${camisa(j.nome, j.humor)}<div class="t">${esc(j.nome)}${j.lesao ? ' 🚑' : ''}<br><small>${esc(j.pos)} · ${esc(j.nba)} · média ${j.media} · valeu ${j.valeu} · banco ${j.banco}</small>${medidor(j.humor)}</div></div>`).join('')}
  <h2>Última rodada</h2>${t.ultima.map(j => `<div class="l${j.valeu ? '' : ' fora'}"><span>${esc(j.slot)} · ${esc(j.nome)}${j.valeu ? '' : ' (não contou)'}</span><b>${j.pts}</b></div>`).join('') || 'Sem jogos encerrados.'}`;
}

/* ---------- Prêmios ---------- */
const telaPremios = () => `<h2>Prêmios do último confronto</h2>` + (D.premios.map(p =>
  `<div class="r">${p.emoji} <small>${esc(p.titulo)}</small><br><b>${esc(p.quem)}</b><br>${esc(p.detalhe)}</div>`).join('') || 'Ainda não há confronto encerrado.');

/* ---------- Pesquisa e comparação ---------- */
const PER = {ult: 'Último jogo', d7: '7 dias', d15: '15 dias', d30: '30 dias', ano: 'Temporada'};
const ROT = {FP: 'Fantasy', J: 'Jogos', MIN: 'Minutos', PTS: 'Pontos', REB: 'Rebotes', AST: 'Assist.', STL: 'Roubos', BLK: 'Tocos', TO: 'Erros', '3PM': 'Bolas de 3', 'FG%': '% arremesso', 'FT%': '% lance livre'};
const fmt = (k, v) => v == null ? '–' : k.includes('%') ? (v * 100).toFixed(1) + '%' : v;

function quadro() {
  if (comparar.length < 2) return comparar.length ? '<div class="r">Escolha mais um jogador para comparar.</div>' : '';
  const [a, b] = comparar.map(id => jogadores().find(j => j.id === id));
  const x = a.st[periodo] || {}, y = b.st[periodo] || {};
  const cab = j => `<div>${esc(j.nome)}<br><small>${esc(j.pos)} · ${esc(j.nba)} · ${esc(j.dono)}</small></div>`;
  return `<div class="r cmp">${cab(a)}<div></div>${cab(b)}` + Object.keys(ROT).map(k => {
    const melhor = (p, q) => p != null && q != null && p !== q && (k === 'TO' ? p < q : p > q) ? 'win' : '';
    return `<div class="${melhor(x[k], y[k])}">${fmt(k, x[k])}</div><small>${ROT[k]}</small><div class="${melhor(y[k], x[k])}">${fmt(k, y[k])}</div>`;
  }).join('') + `</div><button data-limpar>Limpar comparação</button>`;
}
function lista() {
  const q = busca.toLowerCase();
  const v = j => (j.st[periodo] || {}).FP ?? -999;
  return jogadores().filter(j => `${j.nome} ${j.pos} ${j.nba} ${j.dono}`.toLowerCase().includes(q))
    .sort((a, b) => v(b) - v(a)).slice(0, 60).map(j => {
      const s = j.st[periodo] || {};
      return `<div class="r f">${camisa(j.nome, j.humor)}<div class="t">${esc(j.nome)}${j.lesao ? ' 🚑' : ''} <b>${fmt('FP', s.FP)}</b><br><small>${esc(j.pos)} · ${esc(j.nba)} · ${esc(j.dono)}<br>${['PTS', 'REB', 'AST', 'STL', 'BLK'].map(k => `${fmt(k, s[k])} ${k}`).join(' · ')}</small></div>
      <button data-cmp="${j.id}" class="${comparar.includes(j.id) ? 'on' : ''}" aria-label="Comparar">⚖️</button></div>`;
    }).join('') || 'Ninguém encontrado.';
}
const telaPesquisa = () => `<input id="busca" placeholder="Nome, time da NBA, posição ou GM" value="${esc(busca)}">
  <select id="per" aria-label="Período">${Object.entries(PER).map(([k, n]) => `<option value="${k}" ${k === periodo ? 'selected' : ''}>${n}</option>`).join('')}</select>
  <small>Médias por jogo. Toque em ⚖️ em dois jogadores para comparar.</small><div id="quadro">${quadro()}</div><div id="lista">${lista()}</div>`;

/* ---------- Login ---------- */
const telaLogin = () => db ? `<h2>Entrar</h2><form id="login"><input type="email" id="email" placeholder="E-mail" autocomplete="username" required>
  <input type="password" id="senha" placeholder="Senha" autocomplete="current-password" required><button>Entrar</button></form><div id="erro"></div>`
  : '<div class="r">O login ainda não foi configurado.</div>';
const semTime = () => `<div class="r">Sua conta ainda não está ligada a um time. Fale com o comissário.</div><button data-sair>Sair</button>`;

/* ---------- Caixa de mensagens ---------- */
function sorteia(lista, semente) { return lista[Math.abs(semente) % lista.length]; }
const giro = {};
function cartao(m) {
  const j = time(m.team_id)?.elenco.find(j => j.id === m.player_id);
  let corpo;
  if (m.resposta) {
    corpo = `<div class="eu">Você: ${esc(m.resposta)}</div><div class="r">${esc(sorteia(F.reacoes[m.resposta_tipo], m.id))}</div>`;
    if (m.promessa) corpo += `<small>Promessa: ${{pendente: '⏳ aguardando o próximo jogo dele', cumprida: '✅ cumprida', quebrada: '💢 quebrada', cancelada: 'cancelada'}[m.promessa]}</small>`;
  } else {
    const n = giro[m.id] || 0;
    corpo = `<div class="resp">${[['promessa', '🤞'], ['apoio', '👍'], ['duro', '😠']].map(([tipo, e], i) => {
      const txt = sorteia(F.respostas[tipo], m.id * 7 + i * 3 + n);
      return `<button data-resp="${m.id}" data-tipo="${tipo}" data-txt="${esc(txt)}">${e} ${esc(txt)}</button>`;
    }).join('')}<button data-mais="${m.id}">🔄 Outras respostas</button></div>`;
  }
  return `<div class="r"><div class="f">${camisa(m.jogador, j?.humor)}<div class="t"><b>${esc(m.jogador)}</b> ${m.emoji}<br><small>${new Date(m.criada).toLocaleString('pt-BR')}</small></div></div><p>${esc(m.texto)}</p>${corpo}</div>`;
}
async function telaCaixa() {
  if (!gm) return gm === false ? semTime() : telaLogin();
  const {data, error} = await db.from('mensagens').select('*').eq('team_id', gm.team_id).order('criada', {ascending: false}).limit(50);
  if (error) return `<div class="r">Erro: ${esc(error.message)}</div>`;
  msgs = data;
  return `<h2>${esc(time(gm.team_id)?.nome)}</h2><small>🤞 é promessa: ele tem que ser titular no próximo jogo.</small>
    ${msgs.map(cartao).join('') || '<div class="r">Vestiário em paz por enquanto.</div>'}<button data-sair>Sair</button>`;
}

/* ---------- Mercado ---------- */
async function telaMercado() {
  if (!gm) return gm === false ? semTime() : telaLogin();
  const [d, p] = await Promise.all([db.from('disponiveis').select('*'), db.from('propostas').select('*').order('criada', {ascending: false}).limit(30)]);
  if (d.error || p.error) return `<div class="r">Erro: ${esc((d.error || p.error).message)}</div>`;
  const meu = time(gm.team_id), nome = id => esc(time(id)?.nome);
  const marcado = id => d.data.some(x => x.team_id === gm.team_id && x.player_id === id);
  return `<h2>Na vitrine</h2>${d.data.filter(x => time(x.team_id)?.elenco.some(j => j.id === x.player_id)).map(x => `<div class="l"><span>${esc(x.jogador)}</span><small>${nome(x.team_id)}</small></div>`).join('') || 'Ninguém à disposição.'}
  <h2>Meus jogadores</h2><small>Toque para pôr ou tirar da vitrine.</small><div>${meu.elenco.map(j => `<button data-vitrine="${j.id}" data-nome="${esc(j.nome)}" class="${marcado(j.id) ? 'on' : ''}">${esc(j.nome)}</button> `).join('')}</div>
  <h2>Nova proposta</h2><form id="proposta"><select id="para">${D.times.filter(t => t.id !== gm.team_id).map(t => `<option value="${t.id}">${esc(t.nome)} · ${esc(t.gm)}</option>`).join('')}</select>
  <input id="oferece" placeholder="Ofereço…" maxlength="300" required><input id="pede" placeholder="Quero em troca…" maxlength="300" required>
  <textarea id="bilhete" placeholder="Bilhete para o GM" maxlength="500"></textarea><button>Enviar proposta</button></form>
  <small>Aceitou aqui? A troca oficial ainda precisa ser feita na ESPN.</small>
  <h2>Propostas</h2>${p.data.map(x => {
    const acoes = x.status !== 'aberta' ? '' : x.para === gm.team_id ? `<button data-dec="${x.id}" data-st="aceita">Aceitar</button> <button data-dec="${x.id}" data-st="recusada">Recusar</button>` : `<button data-dec="${x.id}" data-st="cancelada">Cancelar</button>`;
    return `<div class="r"><b>${nome(x.de)} → ${nome(x.para)}</b> <small>${esc(x.status)}</small><br>Oferece: ${esc(x.oferece)}<br>Pede: ${esc(x.pede)}<br><i>${esc(x.bilhete)}</i><br>${acoes}</div>`;
  }).join('') || 'Nenhuma proposta.'}`;
}

/* ---------- Navegação e ações ---------- */
const ABAS = {time: ['Vestiário', telaTime], caixa: ['📬 Caixa', telaCaixa], premios: ['🏆 Prêmios', telaPremios], pesquisa: ['🔎 Pesquisa', telaPesquisa], mercado: ['🔁 Mercado', telaMercado]};
let pedido = 0;
async function mostrar() {
  const este = ++pedido;
  $('abas').innerHTML = Object.entries(ABAS).map(([k, [n]]) => `<button data-aba="${k}" class="${k === aba ? 'on' : ''}">${n}</button>`).join('');
  const html = await ABAS[aba][1]();
  if (este === pedido) $('tela').innerHTML = html;
}
async function acao(promessa) {
  const {error} = await promessa;
  if (error) alert(error.message);
  mostrar();
}
document.addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return;
  const d = b.dataset;
  if (d.aba) { aba = d.aba; mostrar(); }
  else if (d.cmp) {
    const id = +d.cmp;
    comparar = comparar.includes(id) ? comparar.filter(x => x !== id) : [...comparar.slice(-1), id];
    $('quadro').innerHTML = quadro(); $('lista').innerHTML = lista();
    if (comparar.length === 2) $('quadro').scrollIntoView({behavior: 'smooth'});
  }
  else if ('limpar' in d) { comparar = []; $('quadro').innerHTML = ''; $('lista').innerHTML = lista(); }
  else if (d.mais) { giro[d.mais] = (giro[d.mais] || 0) + 1; b.closest('.r').outerHTML = cartao(msgs.find(m => m.id == d.mais)); }
  else if (d.resp) { b.disabled = true; acao(db.rpc('responder', {p_id: +d.resp, p_tipo: d.tipo, p_texto: d.txt})); }
  else if (d.dec) acao(db.rpc('decidir', {p_id: +d.dec, p_status: d.st}));
  else if (d.vitrine) acao(b.classList.contains('on')
    ? db.from('disponiveis').delete().match({team_id: gm.team_id, player_id: +d.vitrine})
    : db.from('disponiveis').insert({team_id: gm.team_id, player_id: +d.vitrine, jogador: d.nome}));
  else if ('sair' in d) db.auth.signOut().then(() => { gm = null; mostrar(); });
});
document.addEventListener('submit', async e => {
  e.preventDefault();
  if (e.target.id === 'login') {
    const {error} = await db.auth.signInWithPassword({email: $('email').value, password: $('senha').value});
    if (error) $('erro').textContent = 'E-mail ou senha incorretos.';
    else { await quemSou(); mostrar(); }
  } else if (e.target.id === 'proposta') {
    e.target.querySelector('button').disabled = true;
    acao(db.from('propostas').insert({de: gm.team_id, para: +$('para').value, oferece: $('oferece').value, pede: $('pede').value, bilhete: $('bilhete').value}));
  }
});
document.addEventListener('input', e => {
  if (e.target.id === 'sel') { timeSel = +e.target.value; mostrar(); }
  if (e.target.id === 'per') { periodo = e.target.value; $('quadro').innerHTML = quadro(); $('lista').innerHTML = lista(); }
  if (e.target.id === 'busca') { busca = e.target.value; $('lista').innerHTML = lista(); }
});
async function quemSou() {
  if (!db) return;
  const {data: {session}} = await db.auth.getSession();
  if (!session) return gm = null;
  const {data} = await db.from('gms').select('team_id').maybeSingle();
  gm = data || false;
  const i = D.times.findIndex(t => t.id === gm?.team_id);
  if (i >= 0) timeSel = i;
}
const ler = url => fetch(url, {cache: 'no-store'}).then(r => r.json());
Promise.all([ler('dados.json'), ler('frases.json')]).then(async ([d, f]) => {
  D = d; F = f;
  $('info').textContent = D.liga + ' · atualizado em ' + new Date(D.atualizado).toLocaleString('pt-BR');
  await quemSou(); mostrar();
}).catch(() => $('info').textContent = 'Não consegui carregar os dados.');
