/* Avaliação de troca. Faz a mesma conta do avaliacao.py (o teste em testes/ compara os dois).
   O valor de cada jogador e os motivos chegam prontos em dados.json (j.av). */
const Avaliacao = (() => {
  const BANCO = .35, VAGAS_BANCO = 4;
  const num = (v, casas = 1) => {
    const n = Math.floor(Math.abs(v) * 10 ** casas + .5 + 1e-9) / 10 ** casas;
    return ((v < 0 && n ? '-' : '') + n.toFixed(casas)).replace('.', ',');
  };
  // melhor time titular possível, respeitando as posições, mais uma parte do banco
  function forca(elenco, regras) {
    const vagas = regras.titulares;
    const fila = elenco.map(j => [j.av.v, j.eleg]).concat(Array(3).fill([regras.livre, vagas])).sort((a, b) => b[0] - a[0]);
    const dono = {}, banco = [];
    let total = 0;
    const encaixa = (i, vistas) => {
      for (let n = 0; n < vagas.length; n++) {
        if (!fila[i][1].includes(vagas[n]) || vistas.has(n)) continue;
        vistas.add(n);
        if (!(n in dono) || encaixa(dono[n], vistas)) { dono[n] = i; return true; }
      }
      return false;
    };
    fila.forEach(([v], i) => { if (encaixa(i, new Set())) total += v; else if (banco.length < VAGAS_BANCO) banco.push(v); });
    return total + BANCO * banco.reduce((a, b) => a + b, 0);
  }
  const TITULOS = [[8, 'Excelente para você'], [6.5, 'Boa para você'], [5.5, 'Leve vantagem para você'],
    [4.5, 'Troca equilibrada'], [3.5, 'Leve desvantagem para você'], [2, 'Ruim para você'], [-1, 'Péssima para você']];
  // nota de 0 a 10 (5 = neutra) para o dono do elenco, que recebe vem e entrega vai
  function avaliar(vem, vai, elenco, regras) {
    const livre = regras.livre, soma = (l, k) => l.reduce((a, j) => a + j.av[k], 0);
    const sobra = vai.length - vem.length;
    const ganho = soma(vem, 'v') + livre * Math.max(0, sobra), perda = soma(vai, 'v') + livre * Math.max(0, -sobra);
    const base = Math.max(ganho, perda, 20);
    const impacto = forca(elenco.filter(j => !vai.some(x => x.id === j.id)).concat(vem), regras) - forca(elenco, regras);
    let nota = Math.max(0, Math.min(10, 5 + 15 * (.7 * (ganho - perda) / base + .3 * impacto / base)));
    const apostas = vem.filter(j => j.av.risco && j.av.fp >= .3 * Math.max(soma(vem, 'fp'), 1));
    const arriscada = apostas.length > 0 && nota > 6;
    if (arriscada) nota = 6;
    nota = Math.floor(nota * 10 + .5 + 1e-9) / 10;
    const titulo = arriscada ? 'Arriscada para você' : TITULOS.find(([corte]) => nota >= corte)[1];

    const contra = [], favor = [];
    const diz = (x, peso, texto) => (x > 0 ? favor : contra).push([peso, texto]);
    if (Math.abs(ganho - perda) / base >= .03) diz(ganho - perda, Math.abs(ganho - perda) + 100,
      `Você recebe ${num(ganho)} e entrega ${num(perda)} de valor fantasy por jogo, já descontados os jogos perdidos${sobra ? `, contando ${num(livre)} por vaga ${sobra > 0 ? 'aberta' : 'ocupada'} (o que rende um jogador livre)` : ''}.`);
    if (Math.abs(impacto) >= .5) diz(impacto, Math.abs(impacto) + 50,
      `Seu time fica ${num(Math.abs(impacto))} pontos por jogo mais ${impacto > 0 ? 'forte' : 'fraco'}, contando as posições de titular e o banco.`);
    const media = soma(vem, 'fp') - soma(vai, 'fp');
    if (!sobra && Math.abs(media) >= 1 && media * (ganho - perda) < 0) diz(ganho - perda, 99,
      `Só pela média você ${media > 0 ? 'ganharia' : 'perderia'} ${num(Math.abs(media))} pontos por jogo, mas jogos perdidos e riscos viram a conta.`);
    for (const [lista, lado] of [[vem, 1], [vai, -1]]) for (const j of lista)
      for (const [sinal, peso, texto] of j.av.motivos.slice(0, 4)) diz(sinal * lado, peso, `${j.nome}${lado > 0 ? '' : ' (sai)'} ${texto}.`);
    if (arriscada) contra.push([200, `A nota para em 6,0 porque ${apostas.map(j => j.nome).join(' e ')} ${apostas.length === 1 ? 'é aposta' : 'são apostas'}: pode render muito ou quase nada.`]);
    if (sobra < 0) contra.push([0, `Você precisa dispensar ${-sobra} ${sobra === -1 ? 'jogador' : 'jogadores'} para receber todos.`]);
    const textos = l => l.sort((a, b) => b[0] - a[0]).map(x => x[1]);
    return {nota, titulo, ganho, perda, impacto, contra: textos(contra), favor: textos(favor)};
  }
  return {avaliar, num};
})();
if (typeof module !== 'undefined') module.exports = Avaliacao;
