const $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const C = window.CONFIG || {};
// "Manter conectado": marcado, a sessão fica no aparelho; desmarcado, some ao fechar o navegador. A senha nunca é guardada pelo site.
const lembrar = () => { try { return localStorage.getItem('lembrar') !== 'nao'; } catch { return true; } };
const memoria = {};
const cofre = {
  getItem: k => { try { return localStorage.getItem(k) ?? sessionStorage.getItem(k); } catch { return memoria[k] ?? null; } },
  setItem: (k, v) => { try { (lembrar() ? localStorage : sessionStorage).setItem(k, v); (lembrar() ? sessionStorage : localStorage).removeItem(k); } catch { memoria[k] = v; } },
  removeItem: k => { try { localStorage.removeItem(k); sessionStorage.removeItem(k); } catch { delete memoria[k]; } }
};
const db = C.url && C.chave && window.supabase ? window.supabase.createClient(C.url, C.chave, {auth: {storage: cofre}}) : null;
const aberto = {};
let D, F, H = {}, gm = null, aba = 'time', timeSel = 0, periodo = 'ano', busca = '', comparar = [], msgs = [], ordem = 'media', propostas = [], rodada = null;
const troca = {meu: null, outro: null, envio: [], recebo: []};

const time = id => D.times.find(t => t.id === id);
const jogadores = () => D.times.flatMap(t => t.elenco.map(j => ({...j, dono: t.nome}))).concat(D.livres.map(j => ({...j, dono: 'Livre'})));
const faixaHumor = h => h >= 75 ? 'alto' : h >= 45 ? '' : 'baixo';
const camisa = (nome, humor) => `<div class="camisa">${esc(nome.split(' ').slice(0, 2).map(p => p[0]).join(''))}${humor == null ? '' : `<i class="${faixaHumor(humor)}"></i>`}</div>`;
const medidor = h => `<div class="bar"><i class="${faixaHumor(h)}" style="width:${h}%"></i></div><small>Satisfação ${h}%</small>`;
const machucado = j => j?.lesao ? ' <span class="tag neg">Lesão</span>' : '';

/* ---------- Vestiário ---------- */
const AGRADOS = {folga: 'Folga', festa: 'Festa do elenco', elogio: 'Elogio em público', conversa: 'Conversa', presente: 'Presente'};
// logo escolhido pelo GM; se não abrir (a ESPN bloqueia os enviados por lá), usa o da franquia da NBA, e por último as iniciais
const SIGLAS = {hawks: 'atl', celtics: 'bos', nets: 'bkn', hornets: 'cha', bulls: 'chi', cavaliers: 'cle', mavericks: 'dal', nuggets: 'den', pistons: 'det', warriors: 'gs', rockets: 'hou', pacers: 'ind', clippers: 'lac', lakers: 'lal', grizzlies: 'mem', heat: 'mia', bucks: 'mil', timberwolves: 'min', pelicans: 'no', knicks: 'ny', thunder: 'okc', magic: 'orl', '76ers': 'phi', suns: 'phx', blazers: 'por', kings: 'sac', spurs: 'sa', raptors: 'tor', jazz: 'utah', wizards: 'wsh'};
const daFranquia = (t, mapa) => t.nome.toLowerCase().split(/\s+/).map(p => Object.hasOwn(mapa, p) && mapa[p]).find(Boolean);
const escudo = t => {
  const sigla = daFranquia(t, SIGLAS), nba = sigla ? `https://a.espncdn.com/i/teamlogos/nba/500/${sigla}.png` : '';
  const fontes = [t.logo, nba].filter(Boolean);
  return `<span class="escudo">${esc(t.nome.trim().split(/\s+/).map(p => p[0]).join('').slice(0, 3))}${fontes.length ? `<img src="${esc(fontes[0])}" data-reserva="${esc(fontes[1])}" alt="" referrerpolicy="no-referrer" onerror="const r=this.dataset.reserva;this.dataset.reserva='';r?this.src=r:this.remove()">` : ''}</span>`;
};
const reacaoAgrado = (a, j) => {
  const estado = j?.lesao ? 'lesao' : j?.jb >= 2 ? 'banco' : j?.humor < 40 ? 'chateado' : 'ok';
  return sorteia(F.agrados[a.tipo][estado], a.id);
};
// camisa principal (Icon) de cada franquia da NBA: [tecido, escrito no peito, cor das letras, cor do número, contorno, faixas]
const UNIFORMES = {
  hawks: ['#c8102e', 'ATLANTA', '#fff', '#fff', '#fdb927', '#fdb927'],
  celtics: ['#007a33', 'BOSTON', '#fff', '#fff', '', '#fff'],
  nets: ['#111', 'NETS', '#fff', '#fff', '', '#fff'],
  hornets: ['#00788c', 'HORNETS', '#fff', '#fff', '#1d1160', '#1d1160'],
  bulls: ['#ce1141', 'BULLS', '#111', '#111', '#fff', '#111'],
  cavaliers: ['#6f263d', 'CLEVELAND', '#fff', '#fff', '#b9975b', '#b9975b'],
  mavericks: ['#0053bc', 'DALLAS', '#fff', '#fff', '#00285e', '#00285e'],
  nuggets: ['#0e2240', 'DENVER', '#fec524', '#fff', '#8b2131', '#fec524'],
  pistons: ['#1d42ba', 'DETROIT', '#fff', '#fff', '#c8102e', '#c8102e'],
  warriors: ['#1d428a', 'GOLDEN STATE', '#ffc72c', '#ffc72c', '', '#ffc72c'],
  rockets: ['#c8102e', 'ROCKETS', '#ffc72c', '#ffc72c', '', '#ffc72c'],
  pacers: ['#002d62', 'INDIANA', '#fdbb30', '#fdbb30', '', '#fdbb30'],
  clippers: ['#0c2340', 'CLIPPERS', '#fff', '#fff', '#c8102e', '#c8102e'],
  lakers: ['#fdb927', 'LAKERS', '#552583', '#552583', '#fff', '#552583'],
  grizzlies: ['#12173f', 'MEMPHIS', '#fff', '#fff', '#5d76a9', '#5d76a9'],
  heat: ['#111', 'MIAMI', '#fff', '#fff', '#98002e', '#98002e'],
  bucks: ['#00471b', 'MILWAUKEE', '#eee1c6', '#eee1c6', '', '#eee1c6'],
  timberwolves: ['#0c2340', 'MINNESOTA', '#fff', '#fff', '#236192', '#78be20'],
  pelicans: ['#0c2340', 'NEW ORLEANS', '#fff', '#fff', '#b4975a', '#b4975a'],
  knicks: ['#006bb6', 'NEW YORK', '#f58426', '#f58426', '#fff', '#f58426'],
  thunder: ['#007ac1', 'THUNDER', '#fff', '#fff', '#ef3b24', '#ef3b24'],
  magic: ['#0077c0', 'ORLANDO', '#fff', '#fff', '#111', '#111', 'riscas'],
  '76ers': ['#006bb6', 'PHILA', '#fff', '#fff', '#ed174c', '#ed174c'],
  suns: ['#1d1160', 'SUNS', '#fff', '#fff', '#e56020', '#e56020'],
  blazers: ['#111', 'PORTLAND', '#fff', '#fff', '#e03a3e', '#e03a3e'],
  kings: ['#111', 'SACRAMENTO', '#fff', '#fff', '#5a2d81', '#5a2d81'],
  spurs: ['#111', 'SPURS', '#fff', '#fff', '#8a8d8f', '#c4ced4'],
  raptors: ['#ce1141', 'RAPTORS', '#fff', '#fff', '#111', '#111'],
  jazz: ['#4b2e83', 'UTAH', '#fff', '#fff', '#79a3dc', '#79a3dc'],
  wizards: ['#e31837', 'WASHINGTON', '#fff', '#fff', '#002b5c', '#002b5c']
};
// time fora da NBA: cor própria e o nome dele no peito
const uniforme = t => daFranquia(t, UNIFORMES)
  || [`hsl(${(t.id * 47) % 360} 62% 38%)`, t.nome.trim().toUpperCase(), '#fff', '#fff', '', '#ffd36b'];
// cores do placar: a da franquia, com texto claro ou escuro conforme o contraste
const coresTime = t => {
  const [pano, , , , , faixa] = uniforme(t), hex = pano.length === 4 ? pano.replace(/[^#]/g, '$&$&') : pano;
  const [r, g, b] = /^#/.test(hex) ? [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16)) : [0, 0, 0];
  return `--time:${pano};--sobre:${r * .299 + g * .587 + b * .114 > 150 ? '#141414' : '#fff'};--faixa:${faixa}`;
};
// camisa aposentada, frente e costas, com o uniforme da franquia e o número do jogador
function manto(nome, t, num) {
  const [pano, peito, letra, cor, borda, faixa, riscas] = uniforme(t);
  const fim = nome.replace(/\s+(Jr\.?|Sr\.?|II|III|IV)$/i, '').split(' ').pop().toUpperCase();
  const texto = (s, y, max, fill, larg) => {
    const livre = larg / (s.length * .64), n = Math.min(max, Math.max(livre, 8.5)); // nome comprido: aperta as letras em vez de sumir
    return `<text x="50" y="${y}" text-anchor="middle" font-size="${n.toFixed(1)}" fill="${fill}"${borda ? ` stroke="${borda}" stroke-width="${(n * .1).toFixed(1)}" paint-order="stroke" stroke-linejoin="round"` : ''}${livre < 8.5 ? ` textLength="${larg}" lengthAdjust="spacingAndGlyphs"` : ''}>${esc(s)}</text>`;
  };
  const lado = (gola, dentro) => `<svg class="manto" viewBox="0 0 100 124" aria-hidden="true">
    <path d="M26 5 ${gola} L74 5 Q72 36 90 47 V119 H10 V47 Q28 36 26 5 Z" fill="${pano}" stroke="#fff5" stroke-width="2"/>
    ${riscas ? `<path d="${[22, 29, 36, 43, 50, 57, 64, 71, 78].map(x => `M${x} 48 V119`).join(' ')}" stroke="#fff" stroke-width=".5" opacity=".55"/>` : ''}
    <path d="M10 47 H15 V119 H10 Z M85 47 H90 V119 H85 Z" fill="${faixa}"/>
    <path d="M37 5 ${gola.replace(/^L37 5 /, '')} M26 5 Q28 36 10 47 M74 5 Q72 36 90 47" fill="none" stroke="${faixa}" stroke-width="3"/>
    ${dentro}</svg>`;
  const n = num ?? '★';
  return `<div class="par">${lado('L37 5 Q40 24 50 27 Q60 24 63 5', texto(peito, 55, 15, letra, 64) + texto(n, 97, 40, cor, 60))}${lado('L37 5 Q50 15 63 5', texto(fim, 40, 11, letra, 46) + texto(n, 94, 50, cor, 64))}</div>`;
}
const temp = a => `${a - 1}/${String(a).slice(2)}`;
function recordes(lista) {
  if (!lista.some(j => j.pts)) return '<small>Os recordes aparecem depois da primeira leitura do histórico.</small>';
  const tabela = (titulo, cab, linhas) => `<section><h4>${titulo}</h4><table class="rec"><tr><th>#</th><th>Jogador</th>${cab.map(c => `<th>${c}</th>`).join('')}</tr>${linhas.map((l, i) => `<tr><td>${i + 1}</td><td>${esc(l[0])}</td>${l.slice(1).map(v => `<td>${v}</td>`).join('')}</tr>`).join('')}</table></section>`;
  const top = (campo, n) => [...lista].filter(j => j[campo][0]).sort((a, b) => b[campo][0] - a[campo][0]).slice(0, n);
  return tabela('Maiores pontuadores', ['Pts', 'Jogos', 'Média'], lista.filter(j => j.pts).slice(0, 10).map(j => [j.nome, j.pts, j.j, j.j ? (j.pts / j.j).toFixed(1) : '–']))
    + tabela('Recorde em um jogo', ['Pts', 'Temp.'], top('max', 5).map(j => [j.nome, j.max[0], temp(j.max[1])]))
    + tabela('Melhor temporada', ['Pts', 'Temp.'], top('temp', 5).map(j => [j.nome, j.temp[0], temp(j.temp[1])]));
}
async function doBanco() {
  if (!db || !gm) return {caps: [], apos: [], agr: [], pronto: false};
  const [c, a, g] = await Promise.all([db.from('capitaes').select('*'), db.from('aposentadas').select('*'),
    db.from('agrados').select('*').order('criado', {ascending: false}).limit(5)]);
  return {caps: c.data || [], apos: a.data || [], agr: g.data || [], pronto: !(c.error || a.error || g.error)};
}
async function telaTime() {
  const t = D.times[timeSel], h = H[t.id] || {titulos: [], idolos: [], sugeridos: [], temporadas: []};
  const x = await doBanco(), meu = gm?.team_id === t.id && x.pronto;
  const cap = x.caps.find(c => c.team_id === t.id), jc = t.elenco.find(j => j.id === cap?.player_id);
  const apos = x.apos.filter(a => a.team_id === t.id);
  const semana = x.agr.find(a => a.team_id === t.id && Date.now() - new Date(a.criado) < 7 * 864e5);
  const jaTem = id => apos.some(a => a.player_id === id);
  const resumoIdolo = j => `${j.pts} pts · ${j.j} jogos · ${j.anos.length > 1 ? j.anos.length + ' temporadas' : j.anos[0]}`;

  let html = `<select id="sel" aria-label="Time">${D.times.map((t, i) => `<option value="${i}" ${i == timeSel ? 'selected' : ''}>${i + 1}. ${esc(t.nome)} (${t.v}-${t.d}) · ${esc(t.gm)}</option>`).join('')}</select>
  <section class="placar" style="${coresTime(t)}"><div class="f">${escudo(t)}<div class="t"><b class="nome">${esc(t.nome)}</b><small>GM ${esc(t.gm)}</small></div></div>
  <dl class="dados"><div><dt>Campanha</dt><dd>${t.v}-${t.d}</dd></div><div><dt>Na liga</dt><dd>${timeSel + 1}º</dd></div><div><dt>Clima</dt><dd>${t.humor}%</dd></div><div><dt>Títulos</dt><dd>${h.titulos.length}</dd></div></dl>
  ${h.titulos.length ? `<div class="anos">Campeão em ${h.titulos.map(temp).join(', ')}</div>` : ''}</section>
  <h2>Camisas aposentadas</h2><div class="parede">${apos.map(a => `<figure>${manto(a.jogador, t, h.idolos.find(j => j.id === a.player_id)?.num)}<figcaption><b>${esc(a.jogador)}</b><br><small>${esc(a.detalhe)}</small></figcaption>${meu ? `<button data-tirar="${a.player_id}" aria-label="Retirar homenagem">Retirar</button>` : ''}</figure>`).join('')}</div>${apos.length ? '' : '<small>Nenhuma camisa aposentada.</small>'}
  ${meu ? `<details data-d="apo" ${aberto.apo ? 'open' : ''}><summary>Escolher quem homenagear</summary>${h.idolos.filter(j => !jaTem(j.id)).map(j => `<div class="l"><span>${esc(j.nome)}${h.sugeridos.includes(j.id) ? ' <span class="tag">Sugestão</span>' : ''}<br><small>${resumoIdolo(j)}</small></span><button data-aposentar="${j.id}">Aposentar</button></div>`).join('') || (h.idolos.length ? 'Todos já homenageados.' : 'Sem histórico ainda.')}</details>` : ''}
  <div class="duas"><div><h2>Capitão</h2>${cap ? `<div class="r"><div class="f">${camisa(cap.jogador, jc?.humor)}<div class="t"><b>${esc(cap.jogador)}</b><br><small>${jc ? esc(sorteia(F.capitao[jc.humor < 40 ? 'novo_chateado' : 'novo'], cap.player_id + t.id)) : 'Não está mais no elenco.'}</small></div></div>${meu && cap.anterior && Date.now() - new Date(cap.escolhido) < 14 * 864e5 ? `<p><small>${esc(cap.anterior)}: “${esc(sorteia(F.capitao.saiu, cap.player_id))}”</small></p>` : ''}</div>` : '<small>Sem capitão.</small>'}
  ${meu ? `<select id="capitao" aria-label="Nomear capitão"><option value="">Nomear capitão…</option>${t.elenco.map(j => `<option value="${j.id}">${esc(j.nome)}</option>`).join('')}</select>` : ''}`;
  if (meu) {
    const j = t.elenco.find(j => j.id === semana?.player_id);
    html += `<h2>Agrado da semana</h2>${semana ? `<div class="r">${AGRADOS[semana.tipo]} para ${esc(semana.jogador)}<p>“${esc(reacaoAgrado(semana, j))}”</p><small>Próximo liberado em ${new Date(+new Date(semana.criado) + 7 * 864e5).toLocaleDateString('pt-BR')}.</small></div>`
      : `<select id="agradado" aria-label="Jogador que recebe o agrado">${t.elenco.map(j => `<option value="${j.id}">${esc(j.nome)}</option>`).join('')}</select><div class="opcoes">${Object.entries(AGRADOS).map(([k, n]) => `<button data-agrado="${k}">${n}</button>`).join('')}</div><small>Um por semana. Cada jogador reage de um jeito.</small>`}`;
  }
  html += `<h2>Última rodada</h2>${t.ultima.map(j => `<div class="l${j.valeu ? '' : ' fora'}"><span>${esc(j.nome)} <small>${esc(j.slot)}${j.valeu ? '' : ' · não contou'}</small></span><b>${j.pts}</b></div>`).join('') || 'Sem jogos encerrados.'}</div>
  <div><h2>Elenco</h2><small>Valeu e banco são os pontos dos últimos 14 dias.</small><div class="linhas">
  ${t.elenco.map(j => `<div class="r f">${camisa(j.nome, j.humor)}<div class="t"><b>${esc(j.nome)}</b>${cap?.player_id === j.id ? ' <span class="tag">Capitão</span>' : ''}${machucado(j)}<br><small>${esc(j.pos)} · ${esc(j.nba)} · total ${j.st.ano?.tot.FP ?? '–'}${j.pick ? ` · draft ${j.pick}º` : ''}<br>${j.pres?.ano ? presenca(j) + '<br>' : ''}valeu ${j.valeu} · banco ${j.banco}</small>${medidor(j.humor)}<small class="m">${(j.motivos || []).map(([t, v]) => `<span class="${v > 0 ? 'win' : 'neg'}">${v > 0 ? '+' : '−'} ${esc(t)}</span>`).join('')}</small></div><div class="num">${j.media}<small>média</small></div></div>`).join('')}</div></div></div>
  <details data-d="rec" ${aberto.rec !== false ? 'open' : ''}><summary><h2 style="display:inline">Recordes da franquia</h2></summary><div class="recs">${recordes(h.idolos)}</div></details>`;
  if (h.temporadas.length) html += `<details data-d="hist" ${aberto.hist ? 'open' : ''}><summary><h2 style="display:inline">História da franquia</h2></summary>${h.temporadas.map(s => `<div class="r"><b>${s.ano - 1}/${String(s.ano).slice(2)}</b> · ${esc(s.nome)} <small>${s.pos ? s.pos + 'º lugar' : ''}</small><br><small>${s.elenco.map(([n, p]) => `${esc(n)}${p ? ` (${p})` : ''}`).join(' · ')}</small></div>`).join('')}</details>`;
  return html;
}

/* ---------- Prêmios ---------- */
const telaPremios = () => `<h2>Prêmios do último confronto</h2><div class="premios">` + (D.premios.map(p =>
  `<div class="r"><small>${esc(p.titulo)}</small><b>${esc(p.quem)}</b>${esc(p.detalhe)}</div>`).join('') || 'Ainda não há confronto encerrado.') + '</div>';

/* ---------- Pesquisa e comparação ---------- */
const PER = {ult: 'Último jogo', d7: '7 dias', d15: '15 dias', d30: '30 dias', ano: 'Temporada'};
const ROT = {FP: 'Fantasy', J: 'Jogos', JP: 'Jogos perdidos', MIN: 'Minutos', PTS: 'Pontos', REB: 'Rebotes', AST: 'Assist.', STL: 'Roubos', BLK: 'Tocos', TO: 'Erros', '3PM': 'Bolas de 3', 'FG%': '% arremesso', 'FT%': '% lance livre'};
const fmt = (k, v) => v == null ? '–' : k.includes('%') ? (v * 100).toFixed(1) + '%' : Math.round(v * 10) / 10;
const temTotal = k => k !== 'J' && k !== 'JP' && !k.includes('%');
const melhor = (k, p, q) => p != null && q != null && p !== q && (k === 'TO' || k === 'JP' ? p < q : p > q) ? 'win' : '';
// jogos que o atleta fez e perdeu; sem o período, mostra a temporada
function presenca(j, per = 'ano') {
  const [jogou, perdeu] = j.pres?.[per] || j.pres?.ano || [];
  if (jogou == null) return '';
  const total = jogou + perdeu, taxa = total ? perdeu / total : 0;
  return `<span class="${taxa >= .2 ? 'neg' : ''}">jogou ${jogou} · perdeu ${perdeu}${perdeu ? ` (${Math.round(taxa * 100)}%)` : ''}</span>`;
}
function linhas(x, y) {
  return Object.keys(ROT).map(k => {
    const cel = (a, b) => `<div><span class="${melhor(k, a[k], b[k])}">${fmt(k, a[k])}</span>${temTotal(k) ? `<br><small class="${melhor(k, a.tot?.[k], b.tot?.[k])}">total ${fmt(k, a.tot?.[k])}</small>` : ''}</div>`;
    return `${cel(x, y)}<small>${ROT[k]}</small>${cel(y, x)}`;
  }).join('');
}

function quadro() {
  if (comparar.length < 2) return comparar.length ? '<div class="r">Escolha mais um jogador para comparar.</div>' : '';
  const [a, b] = comparar.map(id => jogadores().find(j => j.id === id));
  const x = a.st[periodo] || {}, y = b.st[periodo] || {};
  const cab = j => `<div>${esc(j.nome)}<br><small>${esc(j.pos)} · ${esc(j.nba)} · ${esc(j.dono)}</small></div>`;
  return `<div class="r cmp">${cab(a)}<div></div>${cab(b)}${linhas(x, y)}</div><button data-limpar>Limpar comparação</button>`;
}
function lista() {
  const q = busca.toLowerCase();
  const v = j => (ordem === 'total' ? j.st[periodo]?.tot.FP : j.st[periodo]?.FP) ?? -999;
  return jogadores().filter(j => `${j.nome} ${j.pos} ${j.nba} ${j.dono}`.toLowerCase().includes(q))
    .sort((a, b) => v(b) - v(a)).slice(0, 60).map(j => {
      const s = j.st[periodo] || {};
      return `<div class="r f">${camisa(j.nome, j.humor)}<div class="t"><b>${esc(j.nome)}</b>${machucado(j)}<br><small>${esc(j.pos)} · ${esc(j.nba)} · ${esc(j.dono)}<br>${['PTS', 'REB', 'AST', 'STL', 'BLK'].map(k => `${fmt(k, s[k])} ${k} (${fmt(k, s.tot?.[k])})`).join(' · ')}<br>${presenca(j, periodo)}</small></div><div class="num">${fmt('FP', s.FP)}<small>total ${fmt('FP', s.tot?.FP)}</small></div>
      <button data-cmp="${j.id}" class="${comparar.includes(j.id) ? 'on' : ''}" aria-pressed="${comparar.includes(j.id)}">Comparar</button></div>`;
    }).join('') || 'Ninguém encontrado.';
}
const telaPesquisa = () => `<h2>Pesquisa</h2><div class="filtros"><input id="busca" aria-label="Buscar" placeholder="Nome, time da NBA, posição ou GM" value="${esc(busca)}">
  <select id="per" aria-label="Período">${Object.entries(PER).map(([k, n]) => `<option value="${k}" ${k === periodo ? 'selected' : ''}>${n}</option>`).join('')}</select>
  <select id="ord" aria-label="Ordenar"><option value="media" ${ordem === 'media' ? 'selected' : ''}>Ordenar pela média</option><option value="total" ${ordem === 'total' ? 'selected' : ''}>Ordenar pelo total</option></select></div>
  <small>Média por jogo e, entre parênteses, o total. Toque em Comparar em dois jogadores.</small><div id="quadro">${quadro()}</div><div id="lista" class="linhas">${lista()}</div>`;

/* ---------- Login ---------- */
const telaLogin = () => db ? `<div class="entrar"><h2>Entrar</h2><form id="login"><input type="email" id="email" aria-label="E-mail" placeholder="E-mail" autocomplete="username" required>
  <input type="password" id="senha" aria-label="Senha" placeholder="Senha" autocomplete="current-password" required>
  <label class="lembrar"><input type="checkbox" id="lembrar" ${lembrar() ? 'checked' : ''}> Manter conectado neste aparelho</label>
  <button class="pri">Entrar</button></form><div id="erro" role="alert"></div></div>`
  : '<div class="r">O login ainda não foi configurado.</div>';
const semTime = () => `<div class="r">Sua conta ainda não está ligada a um time. Fale com o comissário.</div><button data-sair>Sair</button>`;

/* ---------- Caixa de mensagens ---------- */
function sorteia(lista, semente) { return lista[Math.abs(semente) % lista.length]; }
const giro = {};
function cartao(m) {
  const j = time(m.team_id)?.elenco.find(j => j.id === m.player_id);
  let corpo;
  if (m.resposta) {
    const bom = ['reforco', 'voando', 'semana', 'feliz', 'cumprida', 'cumprida_r'].includes(m.tipo);
    const grupo = m.resposta_tipo === 'promessa' ? (PEDE_REFORCO.includes(m.tipo) ? 'reforco' : 'titular') : m.resposta_tipo + (bom ? '_bom' : '');
    corpo = `<div class="eu">Você: ${esc(m.resposta)}</div><div class="r">${esc(sorteia(F.reacoes[grupo], m.id))}</div>`;
    if (m.promessa) corpo += `<small>Promessa: ${{pendente: PEDE_REFORCO.includes(m.tipo) ? 'contrate alguém em até 10 dias' : 'aguardando o próximo jogo dele', cumprida: 'cumprida', quebrada: 'quebrada', cancelada: 'cancelada'}[m.promessa]}</small>`;
  } else {
    const n = giro[m.id] || 0;
    corpo = `<div class="resp">${[['promessa', 'Prometer'], ['apoio', 'Apoiar'], ['duro', 'Cobrar']].map(([tipo, e], i) => {
      const todas = (F.respostas[m.tipo] || F.respostas.feliz)[tipo];
      const novas = todas.filter(t => !msgs.some(o => o.resposta === t)); // não repete o que você já mandou
      const txt = sorteia(novas.length ? novas : todas, m.id * 7 + i * 3 + n);
      return `<button data-resp="${m.id}" data-tipo="${tipo}" data-txt="${esc(txt)}"><small>${e}</small>${esc(txt)}</button>`;
    }).join('')}<small>Prometer, aqui, é ${PEDE_REFORCO.includes(m.tipo) ? 'contratar alguém em 10 dias' : 'escalar no próximo jogo dele'}.</small><button data-mais="${m.id}">Outras respostas</button></div>`;
  }
  return `<div class="r"><div class="f">${camisa(m.jogador, j?.humor)}<div class="t"><b>${esc(m.jogador)}</b><br><small>${new Date(m.criada).toLocaleString('pt-BR')}</small></div></div><p>${esc(m.texto)}</p>${corpo}</div>`;
}
async function telaCaixa() {
  if (!gm) return gm === false ? semTime() : telaLogin();
  const {data, error} = await db.from('mensagens').select('*').eq('team_id', gm.team_id).order('criada', {ascending: false}).limit(50);
  if (error) return `<div class="r">Erro: ${esc(error.message)}</div>`;
  msgs = data;
  return `<div class="estreito"><h2>Recados do ${esc(time(gm.team_id)?.nome)}</h2><small>Toda promessa é cobrada depois.</small>
    ${msgs.map(cartao).join('') || '<div class="r">Vestiário em paz por enquanto.</div>'}</div>`;
}

/* ---------- Mercado ---------- */
async function telaMercado() {
  if (!gm) return gm === false ? semTime() : telaLogin();
  const [d, p] = await Promise.all([db.from('disponiveis').select('*'), db.from('propostas').select('*').order('criada', {ascending: false}).limit(30)]);
  if (d.error || p.error) return `<div class="r">Erro: ${esc((d.error || p.error).message)}</div>`;
  const meu = time(gm.team_id), nome = id => esc(time(id)?.nome);
  if (troca.meu !== gm.team_id) Object.assign(troca, {meu: gm.team_id, envio: []});
  if (troca.outro === gm.team_id) Object.assign(troca, {outro: null, recebo: []});
  const marcado = id => d.data.some(x => x.team_id === gm.team_id && x.player_id === id);
  propostas = p.data;
  return `<h2>Na vitrine</h2>${d.data.filter(x => time(x.team_id)?.elenco.some(j => j.id === x.player_id)).map(x => `<div class="l"><span>${esc(x.jogador)}</span><small>${nome(x.team_id)}</small></div>`).join('') || 'Ninguém à disposição.'}
  <h2>Meus jogadores</h2><small>Toque para pôr ou tirar da vitrine.</small><div class="chips">${meu.elenco.map(j => `<button data-vitrine="${j.id}" data-nome="${esc(j.nome)}" class="${marcado(j.id) ? 'on' : ''}">${esc(j.nome)}</button> `).join('')}</div>
  <h2>Nova proposta</h2><select id="toutro"><option value="">Com qual time?</option>${D.times.filter(t => t.id !== gm.team_id).map(t => `<option value="${t.id}" ${t.id === troca.outro ? 'selected' : ''}>${esc(t.nome)} · ${esc(t.gm)}</option>`).join('')}</select>
  ${troca.outro ? `<h3>Quero receber</h3><div class="chips">${chips(troca.outro, troca.recebo, 'recebo')}</div>
  <h3>Vou enviar</h3><div class="chips">${chips(gm.team_id, troca.envio, 'envio')}</div>
  <textarea id="nota" placeholder="Bilhete para o outro GM (opcional)" maxlength="500"></textarea>
  <button data-propor class="pri">Enviar proposta</button>` : ''}
  <small>Aceitou aqui? A troca oficial ainda precisa ser feita na ESPN.</small>
  <h2>Propostas</h2>${p.data.map(x => {
    const acoes = x.status !== 'aberta' ? '' : x.para === gm.team_id ? `<button data-dec="${x.id}" data-st="aceita" class="pri">Aceitar</button> <button data-dec="${x.id}" data-st="recusada">Recusar</button>` : `<button data-dec="${x.id}" data-st="cancelada">Cancelar</button>`;
    return `<div class="r"><b>${nome(x.de)} → ${nome(x.para)}</b> <span class="tag">${esc(x.status)}</span><p><small>Oferece</small> ${esc(x.oferece)}<br><small>Pede</small> ${esc(x.pede)}</p>${x.bilhete ? `<p>“${esc(x.bilhete)}”</p>` : ''}<div class="opcoes"><button data-ver="${x.id}">Ver stats</button> ${acoes}</div></div>`;
  }).join('') || 'Nenhuma proposta.'}`;
}

/* ---------- Classificação ---------- */
// confrontos da rodada, com botões para ir e voltar; ao entrar na aba, abre na atual
function telaRodada() {
  const todas = Object.keys(D.rodadas || {}).map(Number), {semana: atual, semanas} = D.classificacao;
  if (!todas.length) return '';
  const n = todas.includes(rodada) ? rodada : todas.includes(atual) ? atual : todas.at(-1), i = todas.indexOf(n);
  const meu = j => j.a === gm?.team_id || j.b === gm?.team_id;
  const lado = (id, pts, outro) => `<div class="lado${n <= atual && pts < outro ? ' atras' : ''}">${escudo(time(id))}<span>${esc(time(id)?.nome)}</span><b>${n > atual ? '–' : pts.toFixed(1)}</b></div>`;
  const passo = (alvo, rotulo, seta) => `<button data-rodada="${alvo ?? ''}" aria-label="${rotulo}" ${alvo == null ? 'disabled' : ''}>${seta}</button>`;
  return `<div class="rodada">${passo(todas[i - 1], 'Rodada anterior', '‹')}<div><h2>${n > semanas ? `Playoffs, semana ${n - semanas}` : `Rodada ${n}`}</h2><small>${n === atual ? 'Acontecendo agora' : n < atual ? 'Encerrada' : 'Ainda não começou'}</small></div>${passo(todas[i + 1], 'Próxima rodada', '›')}${n !== atual && todas.includes(atual) ? `<button data-rodada="${atual}" class="atual">Rodada atual</button>` : ''}</div>
  <div class="jogos">${[...D.rodadas[n]].sort((x, y) => meu(y) - meu(x)).map(j => `<div class="r${meu(j) ? ' meu' : ''}">${lado(j.a, j.pa, j.pb)}${lado(j.b, j.pb, j.pa)}</div>`).join('')}</div>`;
}
function telaTabela() {
  const c = D.classificacao, nome = id => esc(time(id)?.nome), regular = c.semana <= c.semanas;
  const confs = [...new Set(c.tabela.map(t => t.conf))].sort();
  const tabelas = confs.map(conf => `<section><h3>${esc(conf)}</h3><div class="rola"><table><tr><th>Time</th><th>V-D</th><th>Projeção</th><th>Playoffs</th><th>Pts pró</th><th>Contra</th></tr>${c.tabela.filter(t => t.conf === conf).map((t, i) =>
    `<tr><td>${i + 1}. ${escudo(time(t.id))}${nome(t.id)}</td><td>${t.v}-${t.d}${t.e ? '-' + t.e : ''}</td><td>${t.projv}-${t.projd}</td><td>${t.chance}%</td><td>${t.pf}</td><td>${t.pc}</td></tr>`).join('')}</table></div></section>`).join('');
  let chave;
  if (c.playoffs.length) {
    chave = [...new Set(c.playoffs.map(j => j.semana))].map(s => `<h3>Semana ${s} dos playoffs</h3>${c.playoffs.filter(j => j.semana === s).map(j =>
      `<div class="r"><div class="l"><span>${nome(j.a)}</span><b>${j.pa}</b></div><div class="l"><span>${nome(j.b)}</span><b>${j.pb}</b></div></div>`).join('')}`).join('');
  } else {
    const seeds = c.tabela.filter(t => t.seed).sort((a, b) => a.seed - b.seed).slice(0, c.vagas);
    const chaveCheia = 2 ** Math.ceil(Math.log2(Math.max(seeds.length, 2))), folgas = chaveCheia - seeds.length;
    const jogam = seeds.slice(folgas), pares = [];
    for (let i = 0; i < jogam.length / 2; i++) pares.push([jogam[i], jogam[jogam.length - 1 - i]]);
    const linha = t => `<div class="l"><span>${t.seed}º ${nome(t.id)}</span></div>`;
    chave = `<h3>Se a temporada regular acabasse hoje (classificam ${c.vagas})</h3>` +
      seeds.slice(0, folgas).map(t => `<div class="r">${linha(t)}<small>Folga na primeira rodada</small></div>`).join('') +
      pares.map(([a, b]) => `<div class="r">${linha(a)}${linha(b)}</div>`).join('');
  }
  return `${telaRodada()}<h2>Classificação</h2><small>${regular ? `Semana ${c.semana} de ${c.semanas}` : 'Temporada regular encerrada'}. Projeção e chance de playoffs são estimativas do site, simulando os jogos que faltam.</small><div class="meias">${tabelas}</div><h2>Playoffs</h2><div class="chave">${chave}</div>`;
}

/* ---------- Simulador de troca ---------- */
const PEDE_REFORCO = ['sozinho', 'fase', 'quebrada_r'];
const escolhidos = (timeId, ids) => ids.map(id => time(timeId)?.elenco.find(j => j.id === id)).filter(Boolean);
function soma(lista) {
  const r = {tot: {}};
  for (const k of Object.keys(ROT)) {
    const v = lista.map(j => j.st[periodo]?.[k]).filter(x => x != null);
    if (v.length) r[k] = k.includes('%') ? v.reduce((a, b) => a + b, 0) / v.length : v.reduce((a, b) => a + b, 0);
    const t = lista.map(j => j.st[periodo]?.tot?.[k]).filter(x => x != null);
    if (t.length && temTotal(k)) r.tot[k] = t.reduce((a, b) => a + b, 0);
  }
  return r;
}
const linkTroca = () => `${location.origin}${location.pathname}#troca=${troca.meu}.${troca.envio.join('-')}.${troca.outro}.${troca.recebo.join('-')}`;
// avaliação para um dos lados: 'meu' (quem monta a troca) ou 'outro'
function avaliacao(lado = 'meu') {
  if (!D.regras) return null; // dados publicados antes da avaliação nova
  const meu = lado === 'meu', envio = escolhidos(troca.meu, troca.envio), recebo = escolhidos(troca.outro, troca.recebo);
  return Avaliacao.avaliar(meu ? recebo : envio, meu ? envio : recebo, time(troca[lado]).elenco, D.regras);
}
function veredito() {
  const r = avaliacao();
  return r ? `${time(troca.meu).nome}: nota ${Avaliacao.num(r.nota)} de 10. ${r.titulo}` : 'A avaliação sai na próxima atualização do site.';
}
function parecer() {
  const r = avaliacao(), s = avaliacao('outro');
  if (!r) return `<div class="r">${esc(veredito())}</div>`;
  const lista = (titulo, classe, l) => l.length ? `<h3 class="${classe}">${titulo}</h3>${l.map(t => `<div class="l"><span>${esc(t)}</span></div>`).join('')}` : '';
  const raiox = j => {
    const a = j.av;
    return `<div class="l"><span>${esc(j.nome)}<br><small>${presenca(j)}${a.faixa ? ` · costuma fazer de ${a.faixa[0]} a ${a.faixa[1]}` : ''}${a.prox != null ? ` · ${a.prox} jogos em 14 dias` : ''}</small></span><div class="num">${Avaliacao.num(a.v)}<small>${Avaliacao.num(a.fp)} quando joga</small></div></div>`;
  };
  return `<div class="r"><b class="nome">${esc(r.titulo)}</b><br>Nota ${Avaliacao.num(r.nota)} de 10 para ${esc(time(troca.meu).nome)}<div class="bar"><i class="${r.nota >= 5.5 ? 'alto' : r.nota < 4.5 ? 'baixo' : ''}" style="width:${r.nota * 10}%"></i></div>
    <small>5 é uma troca neutra. Para ${esc(time(troca.outro).nome)}, a nota é ${Avaliacao.num(s.nota)}${s.nota < 4.5 ? ': proposta difícil de ser aceita' : ''}.</small>
    ${lista('Contra', 'neg', r.contra)}${lista('A favor', 'win', r.favor)}</div>
    <div class="r"><b>Valor fantasy de cada um</b>${escolhidos(troca.outro, troca.recebo).concat(escolhidos(troca.meu, troca.envio)).map(raiox).join('')}
    <small>Valor é a pontuação esperada por jogo do time da NBA: jogo perdido conta zero. Usa temporada, 30 e 15 dias, lesões, minutos, regularidade e projeção da ESPN, e não muda com o período escolhido acima. Lesão sem data de volta: a conta supõe de 14 a 45 dias fora.</small></div>`;
}
const chips = (timeId, ids, lado) => time(timeId).elenco.map(j => `<button data-troca="${lado}" data-id="${j.id}" class="${ids.includes(j.id) ? 'on' : ''}">${esc(j.nome)} <small>${j.st[periodo]?.FP ?? '–'}</small></button>`).join(' ');
function telaTroca() {
  troca.meu ??= gm?.team_id ?? D.times[timeSel].id;
  const opcoes = (atual, fora) => D.times.filter(t => t.id !== fora).map(t => `<option value="${t.id}" ${t.id === atual ? 'selected' : ''}>${esc(t.nome)} · ${esc(t.gm)}</option>`).join('');
  let h = `<select id="per" aria-label="Período">${Object.entries(PER).map(([k, n]) => `<option value="${k}" ${k === periodo ? 'selected' : ''}>${n}</option>`).join('')}</select>
    <h2>1. Trocar com quem?</h2><select id="toutro"><option value="">Escolha o time…</option>${opcoes(troca.outro, troca.meu)}</select>
    ${troca.outro ? `<div class="chips">${chips(troca.outro, troca.recebo, 'recebo')}</div>` : ''}
    <h2>2. O que você oferece?</h2><select id="tmeu" aria-label="Seu time">${opcoes(troca.meu)}</select><div class="chips">${chips(troca.meu, troca.envio, 'envio')}</div>`;
  if (!troca.outro || !troca.recebo.length || !troca.envio.length) return h + '<div class="r">Escolha pelo menos um jogador de cada lado.</div>';
  const vem = escolhidos(troca.outro, troca.recebo), vai = escolhidos(troca.meu, troca.envio);
  const cab = j => j ? `<div><b>${esc(j.nome)}</b>${machucado(j)}<br><small>${esc(j.pos)} · ${esc(j.nba)}</small></div>` : '<div>—</div>';
  const topo = `<div><b>Você recebe</b></div><div></div><div><b>Você envia</b></div>`;
  h += `<h2 id="resultado">3. A troca</h2>${parecer()}
    <div class="r cmp">${topo}<div>${vem.map(j => esc(j.nome)).join('<br>')}</div><small>Soma</small><div>${vai.map(j => esc(j.nome)).join('<br>')}</div>${linhas(soma(vem), soma(vai))}</div>
    <small>Na soma, as porcentagens são a média dos jogadores.</small><h2>Jogador a jogador</h2>`;
  for (let i = 0; i < Math.max(vem.length, vai.length); i++)
    h += `<div class="r cmp">${cab(vem[i])}<div></div>${cab(vai[i])}${linhas(vem[i]?.st[periodo] || {}, vai[i]?.st[periodo] || {})}</div>`;
  h += `<button data-share="imagem">Compartilhar imagem</button> <button data-share="link">Compartilhar link</button>`;
  if (gm && gm.team_id === troca.meu) h += `<textarea id="nota" placeholder="Bilhete para o outro GM (opcional)" maxlength="500"></textarea><button data-propor class="pri">Enviar como proposta</button>`;
  return h;
}
function desenhar() {
  const vem = escolhidos(troca.outro, troca.recebo), vai = escolhidos(troca.meu, troca.envio);
  const a = soma(vem), b = soma(vai), stats = ['FP', 'PTS', 'REB', 'AST', 'STL', 'BLK', 'TO', '3PM'];
  const n = Math.max(vem.length, vai.length), c = document.createElement('canvas');
  c.width = 1080; c.height = 520 + n * 80 + stats.length * 70;
  const x = c.getContext('2d');
  const txt = (t, px, py, tam = 34, cor = '#141414', peso = 400, max = 480) => { x.font = `${peso} ${tam}px Archivo,system-ui,sans-serif`; x.fillStyle = cor; x.textAlign = 'center'; x.fillText(t, px, py, max); };
  x.fillStyle = '#faf7ee'; x.fillRect(0, 0, c.width, c.height);
  txt('Antas NBA · Simulador de troca', 540, 80, 46, '#141414', 700, 1020);
  txt(PER[periodo], 540, 130, 30, '#63635f');
  txt(`${time(troca.meu).nome} recebe`, 270, 210, 36, '#141414', 700);
  txt(`${time(troca.outro).nome} recebe`, 810, 210, 36, '#141414', 700);
  vem.forEach((j, i) => txt(j.nome, 270, 280 + i * 80, 38));
  vai.forEach((j, i) => txt(j.nome, 810, 280 + i * 80, 38));
  let y = 300 + n * 80;
  stats.forEach(k => {
    txt(ROT[k], 540, y, 28, '#63635f');
    for (const [p, q, px] of [[a, b, 200], [b, a, 880]]) txt(`${fmt(k, p[k])}  (${fmt(k, p.tot[k])})`, px, y, 34, melhor(k, p[k], q[k]) ? '#0b7a3e' : '#141414', 700);
    y += 70;
  });
  txt('média (total)', 540, y, 26, '#63635f');
  x.font = '700 36px Archivo,system-ui'; x.fillStyle = '#141414'; x.fillText(veredito(), 540, y + 80, 1020);
  const bytes = atob(c.toDataURL('image/png').split(',')[1]);
  return new File([Uint8Array.from(bytes, ch => ch.charCodeAt(0))], 'troca-antas.png', {type: 'image/png'});
}
async function compartilhar(tipo) {
  const texto = `Simulei uma troca: eu recebo ${escolhidos(troca.outro, troca.recebo).map(j => j.nome).join(', ')} e envio ${escolhidos(troca.meu, troca.envio).map(j => j.nome).join(', ')}.`;
  try {
    if (tipo === 'imagem') {
      const arquivo = desenhar();
      if (navigator.canShare?.({files: [arquivo]})) return await navigator.share({files: [arquivo]});
      const a = document.createElement('a'); a.href = URL.createObjectURL(arquivo); a.download = arquivo.name; a.click();
    } else if (navigator.share) await navigator.share({text: texto, url: linkTroca()});
    else { await navigator.clipboard.writeText(`${texto} ${linkTroca()}`); alert('Link copiado.'); }
  } catch (e) { if (e.name !== 'AbortError') alert('Não consegui compartilhar.'); }
}
function abrirLink() {
  const m = location.hash.match(/^#troca=(\d+)\.([\d-]+)\.(\d+)\.([\d-]+)$/);
  if (!m || !time(+m[1]) || !time(+m[3])) return;
  Object.assign(troca, {meu: +m[1], envio: m[2].split('-').map(Number), outro: +m[3], recebo: m[4].split('-').map(Number)});
  aba = 'troca';
}

/* ---------- Navegação e ações ---------- */
const ABAS = {time: ['Vestiário', telaTime], tabela: ['Tabela', telaTabela], troca: ['Simulador', telaTroca], caixa: ['Caixa', telaCaixa], premios: ['Prêmios', telaPremios], pesquisa: ['Pesquisa', telaPesquisa], mercado: ['Mercado', telaMercado]};
let pedido = 0;
async function mostrar() {
  const este = ++pedido;
  if (db && !gm) { // sem login não entra
    $('abas').innerHTML = '';
    $('tela').innerHTML = gm === false ? semTime() : telaLogin();
    return;
  }
  $('abas').innerHTML = Object.entries(ABAS).map(([k, [n]]) => `<button data-aba="${k}" class="${k === aba ? 'on' : ''}">${n}</button>`).join('') + (gm ? '<button data-sair>Sair</button>' : '');
  const on = $('abas').querySelector('.on'); // no celular, traz a aba atual para a vista
  if (on) $('abas').scrollLeft = on.offsetLeft - ($('abas').clientWidth - on.offsetWidth) / 2;
  const html = await ABAS[aba][1]();
  if (este === pedido) $('tela').innerHTML = html;
}
function manter(promessa) { // grava e redesenha sem pular a página
  const y = scrollY;
  promessa.then(async ({error}) => { if (error) alert(error.message); await mostrar(); scrollTo(0, y); });
}
document.addEventListener('toggle', e => { if (e.target.dataset?.d) aberto[e.target.dataset.d] = e.target.open; }, true);
async function acao(promessa) {
  const {error} = await promessa;
  if (error) alert(error.message);
  mostrar();
}
document.addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return;
  const d = b.dataset;
  if (d.aba) { aba = d.aba; rodada = null; mostrar(); }
  else if (d.rodada) { rodada = +d.rodada; const y = scrollY; mostrar().then(() => scrollTo(0, y)); }
  else if (d.cmp) {
    const id = +d.cmp;
    comparar = comparar.includes(id) ? comparar.filter(x => x !== id) : [...comparar.slice(-1), id];
    $('quadro').innerHTML = quadro(); $('lista').innerHTML = lista();
    if (comparar.length === 2) $('quadro').scrollIntoView({behavior: 'smooth'});
  }
  else if ('limpar' in d) { comparar = []; $('quadro').innerHTML = ''; $('lista').innerHTML = lista(); }
  else if (d.troca) {
    const l = troca[d.troca], id = +d.id;
    troca[d.troca] = l.includes(id) ? l.filter(x => x !== id) : [...l, id];
    const y = scrollY; mostrar().then(() => scrollTo(0, y));
  }
  else if (d.share) compartilhar(d.share);
  else if (d.aposentar) {
    const j = H[gm.team_id].idolos.find(j => j.id == d.aposentar);
    manter(db.from('aposentadas').insert({team_id: gm.team_id, player_id: j.id, jogador: j.nome, detalhe: `${j.pts} pts em ${j.j} jogos (${j.anos.join(', ')})`}));
  }
  else if (d.tirar) { if (confirm('Retirar esta homenagem?')) manter(db.from('aposentadas').delete().match({team_id: gm.team_id, player_id: +d.tirar})); }
  else if (d.agrado) {
    const id = +$('agradado').value, j = time(gm.team_id).elenco.find(j => j.id === id);
    b.disabled = true;
    manter(db.rpc('agradar', {p_player: id, p_nome: j.nome, p_tipo: d.agrado}));
  }
  else if (d.ver) {
    const x = propostas.find(p => p.id == d.ver), enviei = x.de === gm.team_id, outro = enviei ? x.para : x.de;
    const ids = (t, texto) => texto.split(',').map(n => time(t)?.elenco.find(j => j.nome === n.trim())?.id).filter(Boolean);
    Object.assign(troca, {meu: gm.team_id, outro, envio: ids(gm.team_id, enviei ? x.oferece : x.pede), recebo: ids(outro, enviei ? x.pede : x.oferece)});
    aba = 'troca'; mostrar(); scrollTo(0, 0);
  }
  else if ('propor' in d) {
    if (!troca.envio.length || !troca.recebo.length) return alert('Escolha pelo menos um jogador de cada lado.');
    b.disabled = true;
    const nomes = (t, ids) => escolhidos(t, ids).map(j => j.nome).join(', ').slice(0, 300);
    db.from('propostas').insert({de: gm.team_id, para: troca.outro, oferece: nomes(troca.meu, troca.envio), pede: nomes(troca.outro, troca.recebo), bilhete: $('nota').value})
      .then(({error}) => { alert(error ? error.message : 'Proposta enviada! O outro GM recebe o e-mail em alguns minutos.');
        b.disabled = false;
        if (!error) { Object.assign(troca, {envio: [], recebo: []}); aba = 'mercado'; mostrar(); }
      });
  }
  else if (d.mais) { giro[d.mais] = (giro[d.mais] || 0) + 1; b.closest('.r').outerHTML = cartao(msgs.find(m => m.id == d.mais)); }
  else if (d.resp) {
    b.disabled = true;
    const m = msgs.find(m => m.id == d.resp);
    acao(db.rpc('responder', {p_id: +d.resp, p_tipo: d.tipo, p_texto: d.txt}).then(async r => {
      // "vai pra vitrine" também coloca o jogador no mercado
      if (!r.error && /vitrine/i.test(d.txt)) await db.from('disponiveis').insert({team_id: gm.team_id, player_id: m.player_id, jogador: m.jogador});
      return r;
    }));
  }
  else if (d.dec) acao(db.rpc('decidir', {p_id: +d.dec, p_status: d.st}));
  else if (d.vitrine) acao(b.classList.contains('on')
    ? db.from('disponiveis').delete().match({team_id: gm.team_id, player_id: +d.vitrine})
    : db.from('disponiveis').insert({team_id: gm.team_id, player_id: +d.vitrine, jogador: d.nome}));
  else if ('sair' in d) db.auth.signOut().then(() => {
    gm = null; msgs = []; aba = 'time';
    Object.assign(troca, {meu: null, outro: null, envio: [], recebo: []});
    mostrar();
  });
});
document.addEventListener('submit', async e => {
  e.preventDefault();
  if (e.target.id === 'login') {
    try { localStorage.setItem('lembrar', $('lembrar').checked ? 'sim' : 'nao'); } catch {}
    const {error} = await db.auth.signInWithPassword({email: $('email').value, password: $('senha').value});
    if (error) $('erro').textContent = 'E-mail ou senha incorretos.';
    else { await quemSou(); inicio(); mostrar(); }
  }
});
document.addEventListener('input', e => {
  if (e.target.id === 'capitao' && e.target.value) {
    const j = time(gm.team_id).elenco.find(j => j.id === +e.target.value);
    manter(db.rpc('nomear_capitao', {p_player: j.id, p_nome: j.nome}));
  }
  if (e.target.id === 'sel') { timeSel = +e.target.value; mostrar(); }
  if (e.target.id === 'ord') { ordem = e.target.value; $('lista').innerHTML = lista(); }
  if (e.target.id === 'per') { periodo = e.target.value; if (aba === 'troca') mostrar(); else { $('quadro').innerHTML = quadro(); $('lista').innerHTML = lista(); } }
  if (e.target.id === 'tmeu') { troca.meu = +e.target.value; troca.envio = []; if (troca.outro === troca.meu) { troca.outro = null; troca.recebo = []; } mostrar(); }
  if (e.target.id === 'toutro') { troca.outro = +e.target.value || null; troca.recebo = []; mostrar(); }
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
function inicio() { // quem entrou cai na própria caixa; link de troca abre o simulador
  if (gm) aba = 'caixa';
  abrirLink();
}
const ler = url => fetch(url, {cache: 'no-store'}).then(r => r.json());
Promise.all([ler('dados.json'), ler('frases.json'), ler('historia.json').catch(() => ({}))]).then(async ([d, f, h]) => {
  D = d; F = f; H = h;
  $('info').textContent = D.liga + ' · atualizado em ' + new Date(D.atualizado).toLocaleString('pt-BR');
  await quemSou(); inicio(); mostrar();
}).catch(() => $('info').textContent = 'Não consegui carregar os dados.');
