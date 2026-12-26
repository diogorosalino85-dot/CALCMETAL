// CalcMetal - estrutura hipostática: lista os nós soltos, destaca no desenho e trava os que o projetista declarar.
// JSON: no.travamento = [X, Y, Z] (0/1). É restrição de deslocamento por elemento fora do modelo (terça,
// contraventamento), não é apoio: não gera base nem fundação. O motor registra a hipótese nos avisos do relatório.
// Difere de no.travado (vinculos.js), que só muda os comprimentos de flambagem.
import { estado, hooks, $, $$, esc, fmt, dialogo, status } from './estado.js';
import { nosPorEstado } from './camadas.js';
import { salvarEstado, posAlteracao, pNo } from './cad.js';
import { getCtx, proj, desenhar, localizar, calcular } from './app.js';

const EIXOS = ['X', 'Y', 'Z'];
let SOLTOS = null;                       // {M, nos: Map(id -> 'XY')}: nós soltos do último cálculo recusado

/** "2, 4, 6-8" -> [2, 4, 6, 7, 8]; ids que não estão em `validos` voltam em `fora`; texto inválido -> erro. */
export function lerNos(txt, validos) {
  const ok = new Set(validos), nos = new Set(), fora = new Set();
  for (const p of String(txt || '').split(/[,;\s]+/).filter(Boolean)) {
    const f = p.match(/^(\d+)(?:-(\d+))?$/);
    if (!f) return {erro: `"${p}" não é um número de nó.`};
    const a = +f[1], b = +(f[2] || f[1]);
    if (b < a || b - a > 5000) return {erro: `Faixa de nós inválida: ${p}.`};
    for (let i = a; i <= b; i++) (ok.has(i) ? nos : fora).add(i);
  }
  return {nos: [...nos], fora: [...fora]};
}

/** Trava (ou solta) a direção k (0 = X, 1 = Y, 2 = Z) dos nós `ids` no modelo m. */
export function travarNos(m, ids, k, ligar = true) {
  const alvo = new Set(ids);
  for (const n of m.nos) if (alvo.has(n.id)) {
    const t = [0, 1, 2].map(i => (n.travamento || [])[i] ? 1 : 0); t[k] = ligar ? 1 : 0;
    if (t.some(Boolean)) n.travamento = t; else delete n.travamento;
  }
}

export function cartaoMecanismo(mec) {
  const casos = mec.casos.map(c => `${esc(c.caso)} (${c.parcela < 0.001 ? '&lt; 0,1' : fmt(c.parcela * 100, 1).replace('.', ',')} %)`).join(', ');
  return `<div class="cartao" id="mecanismo"><h3>Estrutura hipostática — não calculada</h3>
    <div class="${mec.carregado ? 'erro' : 'aviso'}">${mec.carregado
      ? `<b>Grave: a carga empurra a estrutura numa direção sem resistência.</b> Parcela da carga sem equilíbrio por caso: ${casos}.`
      : 'As cargas atuais não empurram os nós soltos, mas sem travamento a estrutura pode tombar ou flambar nessa direção.'}</div>
    <p>O melhor é modelar as barras que faltam (terças, contraventamento) ou corrigir apoios e rótulas. Trave aqui só os nós que serão travados de verdade na obra.</p>
    ${mec.parcial ? '<div class="aviso">Modelo grande: a lista de nós pode estar incompleta.</div>' : ''}
    ${(mec.nos_giro || []).length ? `<h4>Rótulas em excesso</h4><div class="aviso">O movimento é quase todo giro de barra. Reveja rótulas e liberações nestes nós; travar o deslocamento não é a correção.</div>
      <div class="dica" style="overflow-wrap:anywhere">${mec.nos_giro.join(', ')}</div><button class="btn mini" data-mec-giro>Mostrar no desenho</button>` : ''}
    ${mec.direcoes.map(d => { const k = EIXOS.indexOf(d.eixo);
      return `<h4>Direção ${d.eixo}: ${d.nos.length} nó(s) solto(s)</h4>
      <div class="dica" style="overflow-wrap:anywhere;max-height:7em;overflow-y:auto">${d.nos.join(', ')}</div>
      ${d.eixo === 'Z' ? '<div class="aviso">Travar em Z cria um apoio vertical e muda os esforços. Só use se houver mesmo um apoio aí.</div>' : ''}
      <div class="form"><label class="larga">Nós a travar em ${d.eixo} (${d.sugestao.length ? 'sugestão mínima, edite conforme a obra' : 'travar as outras direções já deve bastar'})
        <input data-mec-nos="${k}" value="${d.sugestao.join(', ')}"></label></div>
      <button class="btn mini" data-mec-ver="${k}">Mostrar no desenho</button>
      <button class="btn mini" data-mec-travar="${k}">Travar em ${d.eixo}…</button>`; }).join('')}
  </div>`;
}

export function mostrarMecanismo(el, mec) {
  el.innerHTML = cartaoMecanismo(mec);
  const nos = new Map();
  for (const d of mec.direcoes) for (const id of d.nos) nos.set(id, (nos.get(id) || '') + d.eixo);
  for (const id of mec.nos_giro || []) nos.set(id, 'giro');
  SOLTOS = {M: estado.M, nos}; desenhar();
  $$('[data-mec-giro]', el).forEach(b => b.onclick = () => localizar('n' + mec.nos_giro.join(',')));
  $$('[data-mec-ver]', el).forEach(b => b.onclick = () => {
    const d = mec.direcoes.find(x => x.eixo === EIXOS[+b.dataset.mecVer]); localizar('n' + d.nos.join(','));
  });
  $$('[data-mec-travar]', el).forEach(b => b.onclick = async () => {
    const k = +b.dataset.mecTravar, r = lerNos($(`[data-mec-nos="${k}"]`, el).value, estado.M.nos.map(n => n.id));
    if (r.erro) return status(r.erro, 'erro');
    if (r.fora.length) return status(`Nó(s) inexistente(s): ${r.fora.slice(0, 10).join(', ')}`, 'erro');
    if (!r.nos.length) return status('Informe os nós a travar.', 'erro');
    if (!await dialogo(`Declarar ${r.nos.length} nó(s) travado(s) na direção ${EIXOS[k]}?\n\nNós: ${r.nos.join(', ')}\n\n` +
      'Você afirma que existe terça, contraventamento ou outro elemento que segura esses nós na obra. ' +
      'A hipótese fica gravada no modelo e aparece no relatório. Confira também os comprimentos de flambagem das barras.', true, 'Travar e calcular')) return;
    salvarEstado(); travarNos(estado.M, r.nos, k); posAlteracao();
    el.innerHTML = '<div class="dica">Calculando com os travamentos declarados…</div>';
    await calcular();
  });
}
export function limparMecanismo() { SOLTOS = null; }

// nós soltos: anel vermelho com as direções; nós travados: losango laranja com as direções
function desenharNos() {
  if (!estado.M) return;
  const ctx = getCtx(), vis = nosPorEstado().vis, soltos = SOLTOS && SOLTOS.M === estado.M ? SOLTOS.nos : null;
  ctx.save(); ctx.font = '10px sans-serif'; ctx.textAlign = 'left';
  for (const n of estado.M.nos) {
    if (!vis.has(n.id)) continue;
    const trav = (n.travamento || []).some(Boolean), livre = soltos && soltos.get(n.id);
    if (!trav && !livre) continue;
    const p = proj(pNo(n));
    if (livre) {
      ctx.beginPath(); ctx.arc(p[0], p[1], 8, 0, 7); ctx.strokeStyle = '#d64545'; ctx.lineWidth = 2.5; ctx.stroke();
      ctx.fillStyle = '#d64545'; ctx.fillText(livre, p[0] + 11, p[1] - 5);
    }
    if (trav) {
      ctx.beginPath(); ctx.moveTo(p[0], p[1] - 6); ctx.lineTo(p[0] + 6, p[1]); ctx.lineTo(p[0], p[1] + 6); ctx.lineTo(p[0] - 6, p[1]); ctx.closePath();
      ctx.strokeStyle = '#c2410c'; ctx.lineWidth = 2; ctx.stroke();
      ctx.fillStyle = '#c2410c'; ctx.fillText(EIXOS.filter((_, k) => n.travamento[k]).join(''), p[0] + 9, p[1] + 10);
    }
  }
  ctx.restore();
}

export function initTravamentos() {
  hooks.antesAlterado.push(limparMecanismo);
  hooks.preSobreposicao.push(desenharNos);
}
