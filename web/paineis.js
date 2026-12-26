// ============================================================ painéis de carga (diafragmas de carregamento)
// Carga por área (kN/m² internamente) num polígono plano de nós -> distribuída pelo servidor
// (calcmetal/paineis.py) nas barras receptoras em uma direção (faixas de influência).
// M.paineis = [{id, nome, nos: [...], receptoras: null | {camada} | {barras: [...]}, cargas: [{caso, valor, direcao, area}]}]
import { estado, $, $$, esc, fmt, num, api, confirmar, status, casos } from './estado.js';
import { UN, fmtP, vUN } from './unidades.js';
import { camadas, barraVisivel } from './camadas.js';
import { CAD, salvarEstado } from './cad.js';
import { alterado, atualizarContadores, atualizarCasosCargas, renderSelecao, renderCargas, abrirAba, desenhar, proj, texto, seta, add3, getCtx } from './app.js';

export const PAIN = {prev: {}, seq: 0, tm: null, erro: null};

export function paineis() { return (estado.M && estado.M.paineis) || []; }

export function agendarPaineis() {
  clearTimeout(PAIN.tm);
  if (!paineis().length) { PAIN.prev = {}; return; }
  PAIN.tm = setTimeout(atualizarPaineis, 300);
}
export async function atualizarPaineis() {
  const M = estado.M;
  if (!M || !paineis().length) { PAIN.prev = {}; return; }
  const seq = ++PAIN.seq;
  try {
    const r = await api('/api/paineis', {modelo: M});
    if (seq !== PAIN.seq) return;
    PAIN.prev = {}; for (const p of r.paineis) PAIN.prev[p.id] = p; PAIN.erro = null;
  } catch (e) { if (seq !== PAIN.seq) return; PAIN.erro = e.message; }
  renderPaineisLista();
  if (estado.SEL && estado.SEL.tipo === 'painel') renderSelecao();
  desenhar();
}

function novoIdPainel() { return paineis().reduce((m, p) => Math.max(m, +p.id || 0), 0) + 1; }

export function criarPainel(nosIds) {
  const M = estado.M;
  if (nosIds.length < 3) return status('Selecione 3 ou mais nós no plano do painel.', 'erro');
  salvarEstado();
  M.paineis = M.paineis || [];
  const caso0 = casos().find(c => c !== M.peso_proprio) || 'G';
  const p = {id: novoIdPainel(), nome: '', nos: [...nosIds].sort((a, b) => a - b), receptoras: null,
    cargas: [{caso: caso0, valor: 0, direcao: 'Z', area: 'real'}]};
  M.paineis.push(p);
  CAD.selB.clear(); CAD.selN.clear();
  estado.SEL = {tipo: 'painel', id: p.id};
  alterado(); atualizarContadores(); atualizarCasosCargas(); renderPaineisLista(); renderSelecao();
  abrirAba('dir', 'selecao');
  status(`Painel ${p.id} criado com ${p.nos.length} nós. Informe as cargas por m².`);
}

// ---------------------------------------------------------- lista (aba Modelo)
export function renderPaineisLista() {
  const M = estado.M;
  const el = $('#tab-paineis'); if (!el || !M) return;
  const cont = $('#cont-pain'); if (cont) cont.textContent = `(${paineis().length})`;
  const btnNovo = '<div class="botoes" style="margin-bottom:6px"><button type="button" class="btn primario mini" id="pn-novo-cmd">+ Novo painel m² (clicar vértices)</button></div>';
  if (!paineis().length) {
    el.innerHTML = btnNovo + '<div class="dica">Clique em <b>+ Novo painel m²</b> para clicar os vértices no desenho (Enter ou clique no 1º ponto fecha o polígono), ou selecione 3+ nós e use o comando <code>PAINEL</code>.</div>';
    const bn = $('#pn-novo-cmd', el); if (bn) bn.onclick = () => { CAD.iniciar?.('PAINEL'); $('#cmd-input')?.focus(); };
    return;
  }
  el.innerHTML = btnNovo + '<table class="edit"><thead><tr><th>id</th><th>nome</th><th>nós</th><th>área</th><th>cargas</th></tr></thead><tbody>' +
    paineis().map(p => {
      const pv = PAIN.prev[p.id], ar = pv && pv.ok ? fmt(UN.L(1) ** 2 * pv.info.area, 2) + ` ${UN.l}²` : (pv && !pv.ok ? '<span style="color:#d64545">erro</span>' : '…');
      const sel = estado.SEL && estado.SEL.tipo === 'painel' && estado.SEL.id === p.id;
      return `<tr data-pain="${p.id}" class="${sel ? 'sel' : ''}${pv && !pv.ok ? ' linha-erro' : ''}" title="${pv && !pv.ok ? esc(pv.erro) : ''}" style="cursor:pointer"><td>${p.id}</td><td>${esc(p.nome || '')}</td><td>${p.nos.length}</td><td>${ar}</td>
        <td>${(p.cargas || []).filter(c => +c.valor).map(c => esc(c.caso)).join(', ') || '—'}</td></tr>`;
    }).join('') + '</tbody></table>';
  const bn = $('#pn-novo-cmd', el); if (bn) bn.onclick = () => { CAD.iniciar?.('PAINEL'); $('#cmd-input')?.focus(); };
  $$('[data-pain]', el).forEach(tr => tr.onclick = () => {
    CAD.selB.clear(); CAD.selN.clear();
    estado.SEL = {tipo: 'painel', id: +tr.dataset.pain}; renderSelecao(); renderPaineisLista(); abrirAba('dir', 'selecao'); desenhar();
  });
  atualizarContadores();
}

// ---------------------------------------------------------- editor (painel Seleção)
export function renderSelPainel(el) {
  const M = estado.M;
  const p = paineis().find(x => x.id === estado.SEL.id); if (!p) { el.innerHTML = ''; return; }
  const pv = PAIN.prev[p.id];
  const rec = p.receptoras || {};
  const modoRec = rec.barras ? 'barras' : (rec.camada ? 'camada' : 'auto');
  const cams = camadas();
  const listaCasos = casos();
  let h = `<div class="cartao"><h3>Painel de carga ${p.id} <span class="dica">${p.nos.length} nós</span></h3>
    <div class="form">
      <label class="larga">Nome<input id="pn-nome" value="${esc(p.nome || '')}" placeholder="ex.: água 1"></label>
      <label class="larga" title="Barras que recebem a carga. Automático: barras do plano, dentro do painel, paralelas à direção predominante (no telhado, as terças).">Barras receptoras
        <select id="pn-rec"><option value="auto" ${modoRec === 'auto' ? 'selected' : ''}>automático (direção predominante)</option>
        ${cams.map(c => `<option value="cam:${esc(c.nome)}" ${modoRec === 'camada' && rec.camada === c.nome ? 'selected' : ''}>camada: ${esc(c.nome)}</option>`).join('')}
        <option value="barras" ${modoRec === 'barras' ? 'selected' : ''}>barras escolhidas (${rec.barras ? rec.barras.length : 0})</option></select></label>
      ${modoRec === 'barras' ? '<div class="larga dica">Para trocar as barras: selecione-as no desenho e clique em <b>usar barras selecionadas</b>.</div>' : ''}
    </div>
    <div class="botoes" style="margin-top:4px"><button class="btn mini" id="pn-usar-sel" title="Selecione as barras no desenho (sem perder este painel: Ctrl+clique nas barras) e clique aqui">usar barras selecionadas</button>
      <button class="btn mini" id="pn-ver-rec">mostrar receptoras</button><button class="btn mini" id="pn-nos-sel">editar nós (seleção atual)</button></div>
    <h4>Cargas por área</h4>
    <table class="edit pn-cargas"><thead><tr><th>caso</th><th>${UN.p}</th><th>direção</th><th>área</th><th></th></tr></thead><tbody>` +
    (p.cargas || []).map((c, i) => `<tr>
      <td><input data-pc="caso" data-i="${i}" list="lista-casos" value="${esc(c.caso)}"></td>
      <td><input data-pc="valor" data-i="${i}" inputmode="decimal" value="${vUN(UN.P(+c.valor || 0))}" title="positivo = para baixo (vertical) ou pressão (normal); negativo = sucção"></td>
      <td><select data-pc="direcao" data-i="${i}"><option value="Z" ${c.direcao !== 'normal' ? 'selected' : ''}>vertical (−Z)</option><option value="normal" ${c.direcao === 'normal' ? 'selected' : ''}>normal ao painel</option></select></td>
      <td><select data-pc="area" data-i="${i}"><option value="real" ${c.area !== 'projetada' ? 'selected' : ''}>real (inclinada)</option><option value="projetada" ${c.area === 'projetada' ? 'selected' : ''}>projeção horizontal</option></select></td>
      <td><button class="btn mini" data-pc-rm="${i}" aria-label="Remover carga">✕</button></td></tr>`).join('') +
    `</tbody></table>
    <div class="botoes"><button class="btn mini" id="pn-add">+ carga</button></div>
    <div class="dica" style="margin-top:4px">Peso da telha: vertical, área real · Sobrecarga de cobertura: vertical, projeção horizontal · Vento: normal ao painel (negativo = sucção).
      A carga vai para as barras receptoras pela faixa de influência (metade da distância até a vizinha; na borda sem barra, até a borda).</div>`;
  // conferência
  if (!pv) h += '<div class="dica">calculando distribuição…</div>';
  else if (!pv.ok) h += `<div class="erro">${esc(pv.erro)}</div>`;
  else {
    const i = pv.info;
    h += `<h4>Conferência</h4><div class="kv">
      <span>área do painel</span><span>${fmt(i.area * UN.L(1) ** 2, 2)} ${UN.l}² <span class="dica">(projeção horizontal ${fmt(i.area_projetada * UN.L(1) ** 2, 2)} ${UN.l}²; inclinação ${fmt(i.inclinacao, 1)}°)</span></span>
      <span>barras receptoras</span><span>${i.receptoras.length}${i.ignoradas.length ? ` <span class="dica">(${i.ignoradas.length} barra(s) do plano em outra direção não recebem)</span>` : ''}</span></div>` +
      (i.cargas.length ? `<table class="tp"><thead><tr><th>caso</th><th>total esperado</th><th>distribuído</th></tr></thead><tbody>` +
        i.cargas.map(c => `<tr><td>${esc(c.caso)}</td><td>${fmt(UN.F(c.total_esperado), UN.dF(2))} ${UN.f}</td>
          <td style="color:${Math.abs(c.total_distribuido - c.total_esperado) > 0.01 * Math.abs(c.total_esperado) + 1e-9 ? '#d64545' : '#2e933c'}">${fmt(UN.F(c.total_distribuido), UN.dF(2))} ${UN.f}</td></tr>`).join('') + '</tbody></table>' : '') +
      (pv.avisos || []).map(a => `<div class="aviso">${esc(a)}</div>`).join('');
  }
  h += `<div class="botoes" style="margin-top:8px"><button class="btn" id="pn-explodir" title="Troca o painel pelas cargas lineares equivalentes nas barras (editáveis na tabela Cargas em barras)">Explodir em cargas de barra</button>
    <button class="btn perigo" id="pn-excluir">Excluir painel</button></div></div>`;
  el.innerHTML = h;
  // eventos
  const mudou = (redesenhar = true) => { alterado(redesenhar); atualizarContadores(); atualizarCasosCargas(); agendarPaineis(); renderPaineisLista(); };
  $('#pn-nome').onchange = e => { p.nome = e.target.value.trim(); mudou(false); };
  $('#pn-rec').onchange = e => {
    const v = e.target.value;
    if (v === 'auto') p.receptoras = null;
    else if (v.startsWith('cam:')) p.receptoras = {camada: v.slice(4)};
    else { const sel = [...CAD.selB]; p.receptoras = {barras: sel.length ? sel : (pv && pv.ok ? pv.info.receptoras : [])}; }
    mudou(); renderSelecao();
  };
  $('#pn-usar-sel').onclick = () => {
    const sel = [...CAD.selB];
    if (!sel.length) return status('Selecione as barras receptoras no desenho (Ctrl+clique) e clique de novo.', 'erro');
    p.receptoras = {barras: sel}; mudou(); renderSelecao();
  };
  $('#pn-nos-sel').onclick = () => {
    const sel = [...CAD.selN];
    if (sel.length < 3) return status('Selecione 3 ou mais nós no desenho (Ctrl+clique) e clique de novo.', 'erro');
    salvarEstado();
    p.nos = sel.sort((a, b) => a - b); mudou(); renderSelecao();
  };
  $('#pn-ver-rec').onclick = () => {
    if (!pv || !pv.ok) return;
    CAD.selB.clear(); for (const b of pv.info.receptoras) CAD.selB.add(b); desenhar();
    status(`${pv.info.receptoras.length} barra(s) receptora(s) destacadas no desenho.`);
  };
  $$('[data-pc]', el).forEach(inp => inp.onchange = () => {
    const c = p.cargas[+inp.dataset.i], k = inp.dataset.pc;
    c[k] = k === 'valor' ? UN.iP(num(inp.value)) : inp.value.trim();
    mudou();
  });
  $$('[data-pc-rm]', el).forEach(b => b.onclick = () => { p.cargas.splice(+b.dataset.pcRm, 1); mudou(); renderSelecao(); });
  $('#pn-add').onclick = () => { p.cargas.push({caso: (p.cargas.at(-1) || {}).caso || 'G', valor: 0, direcao: 'Z', area: 'real'}); mudou(false); renderSelecao(); };
  $('#pn-excluir').onclick = async () => {
    if (!await confirmar(`Excluir o painel ${p.id}? As cargas que ele gera deixam de existir.`)) return;
    salvarEstado();
    M.paineis = paineis().filter(x => x !== p); estado.SEL = null; delete PAIN.prev[p.id];
    mudou(); renderSelecao();
  };
  $('#pn-explodir').onclick = async () => {
    if (!pv || !pv.ok) return status('A distribuição ainda não foi calculada (ou tem erro).', 'erro');
    if (!await confirmar(`Trocar o painel ${p.id} por ${pv.cargas.length} cargas lineares nas barras? O painel será removido.`)) return;
    salvarEstado();
    for (const c of pv.cargas) {
      const r6 = v => +Number(v).toPrecision(6);
      const ci = c.qi.map(r6), cf = c.qf.map(r6), unif = ci.every((v, k) => Math.abs(v - cf[k]) < 1e-9);
      const nova = unif ? {caso: c.caso, barra: c.barra, q: ci} : {caso: c.caso, barra: c.barra, q: ci, qf: cf};
      if (c.a !== undefined && c.a !== null) { nova.a = r6(c.a); nova.b = r6(c.b); }   // trecho (painel em 2 direções)
      M.cargas_barras.push(nova);
    }
    M.paineis = paineis().filter(x => x !== p); estado.SEL = null; delete PAIN.prev[p.id];
    renderCargas();
    mudou(); renderSelecao(); status(`Painel ${p.id} convertido em ${pv.cargas.length} cargas de barra.`);
  };
}

// ---------------------------------------------------------- desenho
export function desenharPaineis(nos, cx) {
  const ctx = getCtx();
  if (!paineis().length) return;
  const caso = $('#caso-cargas') ? $('#caso-cargas').value : '__todos__';
  for (const p of paineis()) {
    const pv = PAIN.prev[p.id];
    const sel = estado.SEL && estado.SEL.tipo === 'painel' && estado.SEL.id === p.id;
    const contorno = pv && pv.ok ? pv.info.contorno : p.nos.map(i => nos[i]).filter(Boolean).map(n => [n.x, n.y, n.z]);
    if (contorno.length < 3) continue;
    const pts = contorno.map(P => proj(P));
    ctx.save();
    ctx.beginPath(); pts.forEach((q, i) => i ? ctx.lineTo(q[0], q[1]) : ctx.moveTo(q[0], q[1])); ctx.closePath();
    ctx.fillStyle = sel ? 'rgba(122,90,248,.16)' : 'rgba(122,90,248,.07)'; ctx.fill();
    ctx.setLineDash([6, 4]); ctx.strokeStyle = pv && !pv.ok ? '#d64545' : '#7a5af8'; ctx.lineWidth = sel ? 2 : 1.2; ctx.stroke();
    ctx.restore();
    const c = pts.reduce((a, q) => [a[0] + q[0] / pts.length, a[1] + q[1] / pts.length], [0, 0]);
    const cs = (p.cargas || []).filter(k => +k.valor && (caso === '__todos__' || k.caso === caso));
    texto(`P${p.id}${p.nome ? ' ' + p.nome : ''}` + (cs.length ? ' · ' + cs.map(k => `${k.caso} ${fmtP(+k.valor)} ${UN.p}`).join(' · ') : ''), c, '#5b3fd6', 'center', 10.5);
    // cargas geradas nas barras (setas finas) do caso exibido
    if (!pv || !pv.ok || caso === '__todos__') continue;
    const lista = pv.cargas.filter(k => k.caso === caso); if (!lista.length) continue;
    const qmax = Math.max(1e-9, ...lista.map(k => Math.max(Math.hypot(...k.qi), Math.hypot(...k.qf))));
    const Lr = cx.tam * 0.05;
    const bm = {}; for (const b of estado.M.barras) bm[b.id] = b;
    for (const k of lista) {
      const b = bm[k.barra]; if (!b || !barraVisivel(b)) continue; const a = nos[b.ni], f = nos[b.nf]; if (!a || !f) continue;
      const base = [];
      for (let i = 0; i <= 2; i++) {
        const t = i / 2, q = k.qi.map((v, j) => v + (k.qf[j] - v) * t), mag = Math.hypot(...q); if (mag < 1e-12) continue;
        const P = [a.x + (f.x - a.x) * t, a.y + (f.y - a.y) * t, a.z + (f.z - a.z) * t];
        const B = add3(P, q.map(v => v / mag), -Lr * (0.3 + 0.7 * mag / qmax)); base.push(proj(B)); seta(proj(B), proj(P), '#7a5af8', 0.9);
      }
      if (base.length > 1) { ctx.strokeStyle = '#7a5af8'; ctx.lineWidth = 0.8; ctx.beginPath(); base.forEach((q, i) => i ? ctx.lineTo(q[0], q[1]) : ctx.moveTo(q[0], q[1])); ctx.stroke(); }
    }
  }
}
