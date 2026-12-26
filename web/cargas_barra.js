// CalcMetal - cargas de uma barra: cartao no painel Selecao (editar, excluir), selecao da carga no desenho
// (Delete apaga so daquela barra), copia para outras barras clicando nelas e remocao por caso em varias barras.
// Vento, peso proprio e paineis sao recalculados pelo programa: aparecem na lista, mas nao se apagam por barra.
import { estado, hooks, $, $$, esc, fmt, num, status, mapaNos, proxId } from './estado.js';
import { UN, vUN } from './unidades.js';
import { CAD, def, salvarEstado, finalizar, prompt_, atualizarSelecao } from './cad.js';
import { proj, linha, desenhar, alterado, renderCargas, renderSelecao, corCarga, VENTO_G } from './app.js';
import { PAIN, paineis } from './paineis.js';
import { abrirAssistenteCargas } from './cargas_ui.js';

// ============================================================ nucleo puro (sem DOM)
export const barrasDaCarga = c => Array.isArray(c.barra) ? c.barra : [c.barra];
const gravarBarras = (c, l) => { c.barra = l.length === 1 ? l[0] : l; };
const LISTAS = {dist: 'cargas_barras', pont: 'cargas_pontuais'};
const clone = o => JSON.parse(JSON.stringify(o));

export function cargasDaBarra(m, bid) {
  const out = [];
  for (const [tipo, k] of Object.entries(LISTAS)) for (const c of m[k] || []) { if (c.laje) continue; const l = barrasDaCarga(c);     // as da laje mista sao refeitas pelo programa
    if (l.includes(bid)) out.push({tipo, c, n: l.length}); }
  return out;
}
// tira a carga c das barras indicadas; as outras barras da mesma carga continuam com ela
export function tirarCarga(m, tipo, c, bids) {
  const s = new Set(bids), l = barrasDaCarga(c).filter(i => !s.has(i));
  if (l.length) gravarBarras(c, l); else m[LISTAS[tipo]] = m[LISTAS[tipo]].filter(x => x !== c);
}
// tira das barras todas as cargas (caso = null) ou so as do caso; devolve quantas ligacoes carga-barra sairam
export function tirarCargas(m, bids, caso = null) {
  const s = new Set(bids); let n = 0;
  for (const [tipo, k] of Object.entries(LISTAS)) for (const c of [...(m[k] || [])]) {
    if (c.laje || (caso !== null && c.caso !== caso)) continue;
    const q = barrasDaCarga(c).filter(i => s.has(i)).length; if (q) { n += q; tirarCarga(m, tipo, c, bids); }
  }
  return n;
}
// carga que vale so para a barra: se c e dividida com outras, separa uma copia para ela
export function separarCarga(m, tipo, c, bid) {
  const l = barrasDaCarga(c); if (l.length < 2) return c;
  const k = LISTAS[tipo], n = clone(c); n.barra = bid; if (n.id != null) n.id = proxId(m[k]);
  gravarBarras(c, l.filter(i => i !== bid)); m[k].splice(m[k].indexOf(c) + 1, 0, n);
  return n;
}
const semBarra = c => { const {barra, id, _obs, ...r} = c; return JSON.stringify(Object.entries(r).filter(([k, v]) => !(k === 'sistema' && v === 'global')).sort()); };
// copia as cargas dos casos escolhidos da barra `de` para `para` (distancias em metros a partir do no inicial).
// 'somar' acrescenta; 'substituir' troca as do mesmo caso no destino. Carga identica ja existente e ignorada.
export function copiarCargas(m, de, para, casos, modo = 'somar', comprimento = () => Infinity) {
  const r = {copiadas: 0, ignoradas: 0, naoCabem: 0}, cs = new Set(casos);
  if (de === para) return r;
  const fonte = cargasDaBarra(m, de).filter(x => cs.has(x.c.caso)), L = comprimento(para) + 1e-6;
  const cabe = x => x.tipo === 'pont' ? (x.c.a || 0) <= L : (x.c.a || 0) < L && (x.c.b == null || x.c.b <= L);
  const vao = fonte.filter(x => cabe(x) || (r.naoCabem++, false));
  if (modo === 'substituir') {
    const manter = new Set(vao.map(x => x.c));
    for (const caso of new Set(vao.map(x => x.c.caso))) for (const x of cargasDaBarra(m, para)) if (x.c.caso === caso && !manter.has(x.c)) tirarCarga(m, x.tipo, x.c, [para]);
  }
  for (const x of vao) {
    const ch = semBarra(x.c);
    if (cargasDaBarra(m, para).some(y => y.tipo === x.tipo && semBarra(y.c) === ch)) { r.ignoradas++; continue; }
    if (x.tipo === 'dist') gravarBarras(x.c, [...barrasDaCarga(x.c), para]);
    else { const n = clone(x.c); n.barra = para; if (n.id != null) n.id = proxId(m.cargas_pontuais); m.cargas_pontuais.push(n); }
    r.copiadas++;
  }
  return r;
}
// modelo gerado sem cargas: so a geometria (o peso proprio continua)
export function semCargas(m) {
  m.cargas_barras = []; m.cargas_nodais = []; m.cargas_pontuais = []; m.cargas_moveis = []; m.paineis = [];
  delete m.vento; delete m.combinacoes; m.gerar_combinacoes = true;
  for (const c of Object.keys(m.acoes || {})) if (c !== m.peso_proprio) delete m.acoes[c];
  return m;
}

// ============================================================ apoio
const comprimentoDe = nos => bid => { const b = estado.M.barras.find(x => x.id === bid), a = b && nos[b.ni], f = b && nos[b.nf]; return a && f ? Math.hypot(f.x - a.x, f.y - a.y, f.z - a.z) : 0; };
function mudar(fn, msg) {
  salvarEstado(); fn(); CAD.selC = null;
  renderCargas(); alterado(false); renderSelecao(); desenhar(); if (msg) status(msg + ' Ctrl+Z desfaz.');
}
const EIXO = ['x', 'y', 'z'];
const vals = x => x.tipo === 'dist' ? [x.c.q || [0, 0, 0], x.c.qf || null] : [x.c.F || [0, 0, 0], null];
const cv = (t, v) => t === 'dist' ? UN.Q(v) : UN.F(v), icv = (t, v) => t === 'dist' ? UN.iQ(v) : v / UN.F(1);
function resumo(x) {
  const [i, f] = vals(x), ks = [0, 1, 2].filter(k => i[k] || (f && f[k]));
  return (ks.length ? ks : [2]).map(k => `${fmt(cv(x.tipo, i[k]), 2)}${f && f[k] !== i[k] ? '→' + fmt(cv(x.tipo, f[k]), 2) : ''}`).join(' / ') + ' ' + (x.tipo === 'dist' ? UN.q : UN.f);
}

// ============================================================ cartao "Cargas nesta barra"
function cartaoBarra(b) {
  const lista = cargasDaBarra(estado.M, b.id), div = document.createElement('div'); div.className = 'cartao cargas-barra';
  const linhas = lista.map((x, i) => {
    const [vi, vf] = vals(x), ks = [0, 1, 2].filter(k => vi[k] || (vf && vf[k])), let_ = x.tipo === 'dist' ? 'q' : 'F', loc = x.c.sistema === 'local';
    const campo = (k, fim) => `<input data-i="${i}" data-k="${k}" data-fim="${fim ? 1 : ''}" value="${vUN(cv(x.tipo, (fim ? vf : vi)[k]))}" aria-label="${let_}${EIXO[k]}${fim ? ' final' : ''} do caso ${esc(x.c.caso)}">`;
    const onde = x.tipo === 'pont' ? ` a ${fmt(UN.L(x.c.a || 0), 2)} ${UN.l}` : (x.c.a != null || x.c.b != null) ? ` de ${fmt(UN.L(x.c.a || 0), 2)} a ${x.c.b != null ? fmt(UN.L(x.c.b), 2) : 'fim'} ${UN.l}` : '';
    return `<div class="cgb-lin${CAD.selC && CAD.selC.c === x.c ? ' sel' : ''}"><span class="cgb-caso" style="--cor:${corCarga(x.c.caso)}">${esc(x.c.caso)}</span>
      <span class="cgb-val">${(ks.length ? ks : [2]).map(k => `<label>${let_}${EIXO[k]}${loc ? "'" : ''} ${campo(k)}${vf ? '→' + campo(k, true) : ''}</label>`).join('')}<span class="un">${x.tipo === 'dist' ? UN.q : UN.f}${onde}</span></span>
      <button type="button" class="del" data-del="${i}" title="Excluir esta carga" aria-label="Excluir carga ${esc(x.c.caso)}">✕</button>
      ${x.n > 1 ? `<label class="cgb-todas"><input type="checkbox" data-todas="${i}"> mudar ou excluir nas ${x.n} barras com esta carga</label>` : ''}</div>`;
  }).join('');
  const auto = [];
  const nv = new Set(VENTO_G.cb.filter(c => barrasDaCarga(c).includes(b.id)).map(c => c.caso)).size;
  if (nv) auto.push(['vento', `Vento NBR 6123: ${nv} caso(s)`, 'Configurar']);
  for (const p of paineis()) { const pv = PAIN.prev[p.id]; if (pv && pv.ok && (pv.cargas || []).some(c => barrasDaCarga(c).includes(b.id))) auto.push(['painel', `Painel ${esc(p.nome || p.id)} (carga por m²)`, 'Abrir']); }
  const lj = (estado.M.lajes_mistas || []).find(l => l.barras.includes(b.id));
  if (lj) auto.push(['laje', `Laje mista ${esc(lj.nome || lj.id)}: ${estado.M.cargas_barras.filter(c => c.laje && barrasDaCarga(c).includes(b.id)).map(c => `${esc(c.caso)} ${fmt(UN.Q(-c.q[2]), 2)}`).join(' · ')} ${UN.q}`, 'Editar']);
  if (estado.M.peso_proprio) auto.push(['', 'Peso próprio: automático', '']);
  div.innerHTML = `<h3>Cargas nesta barra <span class="dica">${lista.length || 'nenhuma'}</span></h3>${linhas}
    ${auto.map(([k, t, bt]) => `<div class="cgb-auto"><span>${t}</span>${bt ? `<button type="button" class="btn mini" data-auto="${k}">${bt}</button>` : ''}</div>`).join('')}
    <div class="botoes cgb-bts"><button type="button" class="btn" data-ac="nova">+ Carga</button>
      ${lista.length ? '<button type="button" class="btn primario" data-ac="copiar" title="Depois clique nas barras de destino">Copiar para outras barras</button><button type="button" class="btn perigo" data-ac="limpar">Remover todas</button>' : ''}</div>`;
  const todas = i => !!$(`[data-todas="${i}"]`, div)?.checked;
  $$('input[data-k]', div).forEach(inp => inp.onchange = () => {
    const x = lista[+inp.dataset.i], k = +inp.dataset.k, t = todas(inp.dataset.i), v = icv(x.tipo, num(inp.value));
    mudar(() => {
      const c = t ? x.c : separarCarga(estado.M, x.tipo, x.c, b.id);
      if (x.tipo === 'pont') c.F[k] = v; else if (inp.dataset.fim) c.qf[k] = v; else c.q[k] = v;
    }, `Carga ${x.c.caso} alterada ${t ? `nas ${x.n} barras` : `na barra ${b.id}`}.`);
  });
  $$('[data-del]', div).forEach(bt => bt.onclick = () => {
    const x = lista[+bt.dataset.del], t = todas(bt.dataset.del);
    mudar(() => tirarCarga(estado.M, x.tipo, x.c, t ? barrasDaCarga(x.c) : [b.id]), `Carga ${x.c.caso} excluída ${t ? `das ${x.n} barras` : `da barra ${b.id}`}.`);
  });
  $$('[data-auto]', div).forEach(bt => bt.onclick = () => bt.dataset.auto === 'laje' ? estado.ACOES_EXTRA['laje-mista'](lj.id) : $(bt.dataset.auto === 'vento' ? '#selo-vento' : '#selo-pain')?.click());
  $('[data-ac="nova"]', div).onclick = () => { CAD.selB.clear(); CAD.selB.add(b.id); abrirAssistenteCargas('distribuida'); };
  if (lista.length) {
    $('[data-ac="copiar"]', div).onclick = () => { PINCEL.de = b.id; PINCEL.casos = null; CAD.iniciar('COPIARCARGA'); };
    $('[data-ac="limpar"]', div).onclick = () => mudar(() => tirarCargas(estado.M, [b.id]), `Cargas da barra ${b.id} removidas.`);
  }
  return div;
}
// varias barras selecionadas: remover por caso
function cartaoVarias(ids) {
  const cont = {}, s = new Set(ids);
  for (const k of Object.values(LISTAS)) for (const c of (estado.M[k] || []).filter(x => !x.laje)) { const n = barrasDaCarga(c).filter(i => s.has(i)); if (n.length) (cont[c.caso] = cont[c.caso] || new Set()); n.forEach(i => cont[c.caso].add(i)); }
  const cs = Object.keys(cont), div = document.createElement('div'); div.className = 'cartao cargas-barra';
  div.innerHTML = `<h3>Cargas nas ${ids.length} barras</h3>` + (cs.length ? cs.map(c => `<div class="cgb-auto"><span><span class="cgb-caso" style="--cor:${corCarga(c)}">${esc(c)}</span> em ${cont[c].size} barra(s)</span>
      <button type="button" class="btn mini perigo" data-caso="${esc(c)}">Remover ${esc(c)}</button></div>`).join('') +
      '<div class="botoes cgb-bts"><button type="button" class="btn perigo" data-ac="limpar">Remover todas as cargas</button></div>' : '<div class="dica">Nenhuma carga lançada nestas barras.</div>');
  $$('[data-caso]', div).forEach(bt => bt.onclick = () => mudar(() => tirarCargas(estado.M, ids, bt.dataset.caso), `Carga ${bt.dataset.caso} removida de ${cont[bt.dataset.caso].size} barra(s).`));
  if (cs.length) $('[data-ac="limpar"]', div).onclick = () => mudar(() => tirarCargas(estado.M, ids), `Cargas removidas de ${ids.length} barras.`);
  return div;
}
function inserirCartao() {
  const el = $('#selecao'); if (!el || !estado.M) return;
  if (CAD.selB.size > 1) { el.appendChild(cartaoVarias([...CAD.selB])); return; }
  if (!estado.SEL || estado.SEL.tipo !== 'barra') return;
  const b = estado.M.barras.find(x => x.id === estado.SEL.id); if (!b) return;
  const c = cartaoBarra(b), prim = $('#sb-secao', el)?.closest('.cartao') || $('.cartao', el); if (prim) prim.after(c); else el.appendChild(c);
}

// ============================================================ carga selecionada no desenho
const distSeg = (x, y, p, q) => { const vx = q[0] - p[0], vy = q[1] - p[1], t = Math.max(0, Math.min(1, ((x - p[0]) * vx + (y - p[1]) * vy) / (vx * vx + vy * vy || 1))); return Math.hypot(p[0] + t * vx - x, p[1] + t * vy - y); };
// alvos desenhados por desenharCargas(): {tipo, c, bid, topo: [[x, y]...], hastes: [[p, q]...], txt: [x0, y0, x1, y1]}
export function cargaEm(x, y, temObjeto) {
  let m = null, dm = 6;
  for (const a of estado.HITS_CARGA || []) {
    if (a.txt && x >= a.txt[0] && x <= a.txt[2] && y >= a.txt[1] && y <= a.txt[3]) return a;
    for (let i = 1; i < a.topo.length; i++) { const d = distSeg(x, y, a.topo[i - 1], a.topo[i]); if (d < dm) { dm = d; m = a; } }
  }
  if (m || temObjeto) return m;
  dm = 4;
  for (const a of estado.HITS_CARGA || []) for (const [p, q] of a.hastes) { const d = distSeg(x, y, p, q); if (d < dm) { dm = d; m = a; } }
  return m;
}
function clicarCarga(x, y, temObjeto) {
  const a = cargaEm(x, y, temObjeto); if (!a) return false;
  CAD.selB.clear(); CAD.selN.clear(); CAD.selB.add(a.bid); CAD.selC = {tipo: a.tipo, c: a.c, bid: a.bid};
  atualizarSelecao(true);
  status(`Carga ${a.c.caso} da barra ${a.bid} selecionada: Delete exclui só desta barra.`);
  return true;
}
function apagarCarga() {                          // tecla Delete com uma carga selecionada; nunca apaga a barra
  const s = CAD.selC; if (!s) return false;
  if (s.c.laje) { status('Esta carga vem da laje mista: altere ou remova em Editar laje.', 'erro'); return true; }
  CAD.selB.clear(); CAD.selN.clear();                    // um segundo Delete nao pode levar a barra junto
  mudar(() => tirarCarga(estado.M, s.tipo, s.c, [s.bid]), `Carga ${s.c.caso} excluída da barra ${s.bid}.`);
  return true;
}

// ============================================================ copiar cargas clicando nas barras de destino
const PINCEL = {de: null, casos: null, modo: 'somar', feitas: 0};
function barraPincel() {
  let el = $('#pincel-cargas');
  if (!el) { el = document.createElement('div'); el.id = 'pincel-cargas'; $('#canvas-wrap').appendChild(el); }
  const on = !!(CAD.cmd && CAD.cmd.nome === 'COPIARCARGA' && PINCEL.de != null); el.hidden = !on;
  if (!on) { el.dataset.k = ''; return; }
  const cs = [...new Set(cargasDaBarra(estado.M, PINCEL.de).map(x => x.c.caso))], k = PINCEL.de + '|' + cs.join();
  if (el.dataset.k === k) return;
  el.dataset.k = k; if (!PINCEL.casos) PINCEL.casos = new Set(cs);
  const res = c => cargasDaBarra(estado.M, PINCEL.de).filter(x => x.c.caso === c).map(resumo).join(' + ');
  el.innerHTML = `<b>Copiar da barra ${PINCEL.de}</b>${cs.map(c => `<label title="${esc(res(c))}"><input type="checkbox" value="${esc(c)}" ${PINCEL.casos.has(c) ? 'checked' : ''}> ${esc(c)} <span class="dica">${esc(res(c))}</span></label>`).join('')}
    <span class="sep"></span><label title="Acrescenta às cargas que o destino já tem"><input type="radio" name="pcm" value="somar" ${PINCEL.modo === 'somar' ? 'checked' : ''}> somar</label>
    <label title="Troca as cargas do mesmo caso no destino"><input type="radio" name="pcm" value="substituir" ${PINCEL.modo === 'substituir' ? 'checked' : ''}> substituir o mesmo caso</label>
    <span class="dica">Clique nas barras de destino ou arraste uma janela</span><button type="button" class="btn primario mini">Concluir</button>`;
  $$('input[type=checkbox]', el).forEach(i => i.onchange = () => { PINCEL.casos[i.checked ? 'add' : 'delete'](i.value); i.blur(); });
  $$('input[type=radio]', el).forEach(i => i.onchange = () => { PINCEL.modo = i.value; i.blur(); });
  $('button', el).onclick = () => { finalizar(); desenhar(); };
}
function aplicarPincel(ids) {
  const alvo = ids.filter(i => i !== PINCEL.de); if (!alvo.length) return status(ids.length ? 'Esta é a barra de origem. Clique em outra.' : 'Nenhuma barra aqui.');
  if (!PINCEL.casos.size) return status('Marque pelo menos um caso para copiar.', 'erro');
  const L = comprimentoDe(mapaNos()), t = {copiadas: 0, ignoradas: 0, naoCabem: 0}, antes = JSON.stringify(estado.M);
  for (const i of alvo) { const r = copiarCargas(estado.M, PINCEL.de, i, PINCEL.casos, PINCEL.modo, L); for (const k in t) t[k] += r[k]; }
  if (JSON.stringify(estado.M) !== antes) { CAD.pilhaDesf.push(antes); CAD.pilhaRef = []; CAD.salvo = true; renderCargas(); alterado(false); renderSelecao(); }
  const onde = alvo.length > 1 ? `${alvo.length} barras` : `a barra ${alvo[0]}`;
  const n = (q, um, varios) => q && (q === 1 ? um : `${q} ${varios}`);
  status([n(t.copiadas, `Carga copiada para ${onde}.`, `cargas copiadas para ${onde}.`), n(t.ignoradas, 'Carga igual já existia e não foi repetida.', 'cargas iguais já existiam e não foram repetidas.'),
    n(t.naoCabem, 'Uma carga não cabe no comprimento do destino e não foi copiada.', 'cargas não cabem no comprimento do destino e não foram copiadas.')].filter(Boolean).join(' ') || 'Nada para copiar.', t.naoCabem ? 'erro' : '');
  desenhar();
}
export function initCargasBarra() {
  CAD.clicarCarga = clicarCarga; CAD.apagarCarga = apagarCarga;
  def(['COPIARCARGA', 'CCA'], () => ({
    requer: 'objeto',
    inicio() {
      $('#modo').value = 'modelo'; $('#ver-cargas').checked = true;
      if (PINCEL.de == null && CAD.selB.size === 1) PINCEL.de = [...CAD.selB][0];
      if (PINCEL.de != null && !cargasDaBarra(estado.M, PINCEL.de).length) PINCEL.de = null;
      this.guia();
    },
    guia() { prompt_(PINCEL.de == null ? 'Clique na barra de onde copiar as cargas:' : `Clique nas barras que recebem as cargas da barra ${PINCEL.de} (Enter ou Esc termina):`); },
    objeto(o) {
      if (PINCEL.de == null) {
        if (!o) return; if (!cargasDaBarra(estado.M, o.id).length) return status(`A barra ${o.id} não tem carga para copiar.`, 'erro');
        PINCEL.de = o.id; PINCEL.casos = null; this.guia(); return;
      }
      aplicarPincel(o ? [o.id] : []);
    },
    janela(ids) { if (PINCEL.de != null) aplicarPincel(ids); },
    enter() { finalizar(); },
  }), 'copia as cargas de uma barra para outras, clicando nelas');
  hooks.posRenderSelecao.push(inserirCartao);
  hooks.preSobreposicao.push(() => {
    const ativo = !!(CAD.cmd && CAD.cmd.nome === 'COPIARCARGA'); if (!ativo) { PINCEL.de = null; PINCEL.casos = null; }
    barraPincel();
    if (ativo && PINCEL.de != null) { const b = estado.M.barras.find(x => x.id === PINCEL.de), n = mapaNos(), a = b && n[b.ni], f = b && n[b.nf]; if (a && f) linha(proj([a.x, a.y, a.z]), proj([f.x, f.y, f.z]), 'rgba(247,144,9,.75)', 7); }
    const s = CAD.selC, h = s && (estado.HITS_CARGA || []).find(x => x.c === s.c && x.bid === s.bid);
    if (h) { for (let i = 1; i < h.topo.length; i++) linha(h.topo[i - 1], h.topo[i], 'rgba(47,111,214,.55)', 6); for (const [p, q] of h.hastes) linha(p, q, 'rgba(47,111,214,.35)', 5); }
  });
}
