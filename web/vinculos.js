'use strict';
/* CalcMetal - atalhos de vinculacao: giro dos perfis (beta), rotulas por no e apoios.
   - paleta na barra da vista (apoios, rotula no no, girar perfil): com selecao aplica nela;
     sem selecao vira ferramenta (cada clique num no/barra aplica; Esc ou botao direito sai)
   - menu de contexto (botao direito sobre no ou barra, sem comando ativo)
   - cartao "Vinculação" no painel Seleção
   - teclas [ e ] giram as barras selecionadas -90/+90 graus; comandos GI (girar) e RN (rotula no no)
   - travamento lateral no no (terca, mao-francesa, escora): botao triangulo na paleta, menu de contexto,
     cartao Selecao e comando TL. JSON: no.travado = true. No calculo, Lz/Lt/Lb das barras continuas
     passam a ser medidos entre nos travados (valores explicitos na barra prevalecem). Desenho: triangulo laranja.
   - desenho: rotulas (circulo vazado na ponta da barra) e seção do perfil no meio da barra (modo Modelo)
   Depende de app.js e cad.js. */

import { estado, hooks, $, $$, esc, fmt, num, apoioNome, mapaNos } from './estado.js';
import { barraVisivel, barraEditavel, nosPorEstado, infoCamada, camadaDe } from './camadas.js';
import { CAD, salvarEstado, posAlteracao, nosDaSelecao, def, comSelecao, hist, prompt_, pNo } from './cad.js';
import { getTela, getCtx, desenhar, agendarDesenho, proj, linha, texto, eixosBarra, buscarGeometrias, corPerfil, corUso } from './app.js';

export const VINC = {};
const APOIO_ROT = {engaste: 'Engaste', articulado: 'Articulado', rolete_z: 'Rolete', livre: 'Livre'};

// ============================================================ operacoes no modelo
const normBeta = v => { let b = ((Math.round(num(v) * 1e6) / 1e6) % 360 + 360) % 360; return b > 359.9999 ? 0 : b; };
VINC.girar = function (ids, delta, absoluto) {
  const M = estado.M;
  ids = [...ids]; if (!ids.length) return hist('Selecione barras para girar.', 'er');
  salvarEstado();
  for (const b of M.barras) if (ids.includes(b.id)) {
    const v = normBeta(absoluto ? delta : (+b.beta || 0) + delta);
    if (v) b.beta = v; else delete b.beta;
  }
  posAlteracao();
  hist(absoluto ? `β = ${normBeta(delta)}° em ${ids.length} barra(s).` : `Perfil girado ${delta > 0 ? '+' : ''}${delta}° em ${ids.length} barra(s).`, 'ok');
};
VINC.apoio = function (ids, tipo) {
  const M = estado.M;
  ids = [...ids]; if (!ids.length) return hist('Selecione nós para o apoio.', 'er');
  salvarEstado();
  for (const n of M.nos) if (ids.includes(n.id)) { if (tipo === 'livre') delete n.apoio; else n.apoio = tipo; }
  posAlteracao(); hist(`Apoio ${APOIO_ROT[tipo] || tipo} em ${ids.length} nó(s).`, 'ok');
};
// travamento lateral (fora do plano) no no: liga/desliga
VINC.travado = nid => !!(estado.M.nos.find(n => n.id === nid) || {}).travado;
VINC.travar = function (ids, forcar) {
  const M = estado.M;
  ids = [...ids]; if (!ids.length) return hist('Selecione nós para o travamento lateral.', 'er');
  const ligar = forcar !== undefined ? forcar : !ids.every(VINC.travado);
  salvarEstado();
  for (const n of M.nos) if (ids.includes(n.id)) { if (ligar) n.travado = true; else delete n.travado; }
  posAlteracao();
  hist(ligar ? `Travamento lateral em ${ids.length} nó(s) — Lz, Lt e Lb das barras contínuas passam a ser medidos entre nós travados.`
    : `Travamento lateral removido de ${ids.length} nó(s).`, 'ok');
};
// barras que chegam no no, com a ponta ('i' ou 'f') ligada a ele
function pontasNo(nid) {
  const M = estado.M;
  const r = [];
  for (const b of M.barras) { if (b.ni === nid) r.push({b, k: 'lib_i'}); if (b.nf === nid) r.push({b, k: 'lib_f'}); }
  return r;
}
const pontaRotulada = (b, k) => b[k] === 'rotula' || Array.isArray(b[k]);
VINC.noRotulado = nid => pontasNo(nid).some(({b, k}) => pontaRotulada(b, k));
// rotula todas as barras do no menos uma (a mais vertical; empate = menor id), que fica continua:
// com todas rotuladas o no ficaria sem rigidez a rotacao (mecanismo).
function rotularNo(nid) {
  const ps = pontasNo(nid); if (ps.length < 2) return false;
  const nos = mapaNos();
  const vert = b => { const a = nos[b.ni], f = nos[b.nf]; if (!a || !f) return 0; const L = Math.hypot(f.x - a.x, f.y - a.y, f.z - a.z) || 1; return Math.abs(f.z - a.z) / L; };
  const cont = ps.slice().sort((p, q) => (vert(q.b) - vert(p.b)) || (p.b.id - q.b.id))[0];
  for (const p of ps) p.b[p.k] = p === cont ? 'nenhuma' : 'rotula';
  return true;
}
function desrotularNo(nid) { for (const {b, k} of pontasNo(nid)) b[k] = 'nenhuma'; }
VINC.alternarRotula = function (ids, forcar) {
  ids = [...ids]; if (!ids.length) return hist('Selecione nós para a rótula.', 'er');
  const ligar = forcar !== undefined ? forcar : !ids.every(VINC.noRotulado);
  salvarEstado();
  let ok = 0, poucas = 0;
  for (const id of ids) { if (ligar) { if (rotularNo(id)) ok++; else poucas++; } else { desrotularNo(id); ok++; } }
  posAlteracao();
  if (ligar) hist(`Rótula em ${ok} nó(s) — uma barra de cada nó fica contínua.` + (poucas ? ` ${poucas} nó(s) com menos de 2 barras ignorado(s).` : ''), ok ? 'ok' : 'er');
  else hist(`Rótulas removidas de ${ok} nó(s).`, 'ok');
};

// ============================================================ alvo dos atalhos
function nosAlvo() { return CAD.selN.size ? [...CAD.selN] : []; }
function barrasAlvo() { return [...CAD.selB]; }
function noPerto(x, y, raio = 10) {
  const M = estado.M;
  let melhor = null, dmin = raio; const edi = nosPorEstado().edi;
  for (const n of M.nos) { if (!edi.has(n.id)) continue; const p = proj(pNo(n)), d = Math.hypot(p[0] - x, p[1] - y); if (d < dmin) { dmin = d; melhor = n.id; } }
  return melhor;
}
function barraPerto(x, y, raio = 9) {
  const M = estado.M;
  let melhor = null, dmin = raio; const nos = mapaNos();
  for (const b of M.barras) {
    if (!barraEditavel(b)) continue;
    const a = nos[b.ni], f = nos[b.nf]; if (!a || !f) continue;
    const p = proj(pNo(a)), q = proj(pNo(f)), vx = q[0] - p[0], vy = q[1] - p[1], L2 = vx * vx + vy * vy || 1;
    const t = Math.max(0, Math.min(1, ((x - p[0]) * vx + (y - p[1]) * vy) / L2));
    const d = Math.hypot(p[0] + t * vx - x, p[1] + t * vy - y);
    if (d < dmin) { dmin = d; melhor = b.id; }
  }
  return melhor;
}

// ============================================================ ferramentas (paleta sem selecao)
const FERR = {
  engaste: {alvo: 'no', txt: 'Clique nos nós para engastar', f: id => VINC.apoio([id], 'engaste')},
  articulado: {alvo: 'no', txt: 'Clique nos nós para apoio articulado', f: id => VINC.apoio([id], 'articulado')},
  rolete_z: {alvo: 'no', txt: 'Clique nos nós para apoio de rolete', f: id => VINC.apoio([id], 'rolete_z')},
  livre: {alvo: 'no', txt: 'Clique nos nós para remover o apoio', f: id => VINC.apoio([id], 'livre')},
  rotula: {alvo: 'no', txt: 'Clique nos nós para pôr/tirar rótula', f: id => VINC.alternarRotula([id])},
  travamento: {alvo: 'no', txt: 'Clique nos nós para pôr/tirar travamento lateral', f: id => VINC.travar([id])},
  'girar+': {alvo: 'barra', txt: 'Clique nas barras para girar o perfil +90°', f: id => VINC.girar([id], 90)},
  'girar-': {alvo: 'barra', txt: 'Clique nas barras para girar o perfil −90°', f: id => VINC.girar([id], -90)},
};
let mouseTela = null;
VINC.usarFerramenta = function (nome) {
  if (CAD.cmd) cancelarComando(true);
  CAD.ferramenta = CAD.ferramenta === nome ? null : nome;
  if (CAD.ferramenta) hist(`${FERR[nome].txt}. Esc ou botão direito para sair.`);
  atualizarPaleta(); desenhar();
};
VINC.sairFerramenta = function () { if (!CAD.ferramenta) return; CAD.ferramenta = null; atualizarPaleta(); hist('Ferramenta encerrada.'); desenhar(); };
// chamado pelo mouseup do cad.js num clique simples com o botao esquerdo; true = tratado
CAD.cliqueFerramenta = function (x, y) {
  const F = FERR[CAD.ferramenta]; if (!F || CAD.cmd) return false;
  const id = F.alvo === 'no' ? noPerto(x, y) : barraPerto(x, y);
  if (id === null) { hist(F.alvo === 'no' ? 'Nenhum nó aqui.' : 'Nenhuma barra aqui.', 'er'); return true; }
  F.f(id); return true;
};
// acao de um botao da paleta: com selecao do tipo certo aplica nela; senao liga a ferramenta
function acaoPaleta(nome) {
  const F = FERR[nome];
  const alvo = F.alvo === 'no' ? nosAlvo() : barrasAlvo();
  if (alvo.length && CAD.ferramenta !== nome) {
    if (nome === 'rotula') VINC.alternarRotula(alvo);
    else if (nome === 'travamento') VINC.travar(alvo);
    else if (nome.startsWith('girar')) VINC.girar(alvo, nome === 'girar+' ? 90 : -90);
    else VINC.apoio(alvo, nome);
  } else VINC.usarFerramenta(nome);
}

// ============================================================ icones
const ICO = {
  engaste: '<rect x="3" y="9" width="14" height="4" fill="currentColor" opacity=".25" stroke="currentColor"/><path d="M5 13l-2 3M9 13l-2 3M13 13l-2 3M17 13l-2 3" stroke="currentColor"/><path d="M10 2v7" stroke="currentColor" stroke-width="2"/>',
  articulado: '<path d="M10 4L4 13h12z" fill="currentColor" fill-opacity=".25" stroke="currentColor"/><path d="M3 15.5h14" stroke="currentColor"/>',
  rolete_z: '<path d="M10 3L5 11h10z" fill="currentColor" fill-opacity=".25" stroke="currentColor"/><circle cx="7" cy="13.5" r="1.8" fill="none" stroke="currentColor"/><circle cx="13" cy="13.5" r="1.8" fill="none" stroke="currentColor"/><path d="M3 16.5h14" stroke="currentColor"/>',
  livre: '<circle cx="10" cy="9" r="3" fill="currentColor"/><path d="M4 15L16 3" stroke="currentColor" opacity=".55"/>',
  rotula: '<path d="M1 9h5.5M13.5 9H19" stroke="currentColor" stroke-width="2"/><circle cx="10" cy="9" r="3.3" fill="#fff" stroke="currentColor" stroke-width="1.6"/>',
  travamento: '<path d="M10 3.5L4.5 13h11z" fill="#f08c00" stroke="#c2410c" stroke-width="1.2"/><path d="M2 16h16" stroke="currentColor" stroke-dasharray="2 1.6"/>',
  'girar-': '<path d="M14.5 6.5A6 6 0 1 0 15.5 12" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M15.5 2.5v4.5h-4.5" fill="none" stroke="currentColor" stroke-width="1.6"/>',
  'girar+': '<path d="M5.5 6.5A6 6 0 1 1 4.5 12" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M4.5 2.5v4.5h4.5" fill="none" stroke="currentColor" stroke-width="1.6"/>',
};
const icone = k => `<svg viewBox="0 0 20 18" width="20" height="18" aria-hidden="true">${ICO[k]}</svg>`;
const DICA = {
  engaste: 'Engaste', articulado: 'Apoio articulado (fixo)', rolete_z: 'Rolete (só restringe Z)', livre: 'Remover apoio',
  rotula: 'Rótula no nó (liga/desliga) — uma barra fica contínua',
  travamento: 'Travamento lateral no nó (liga/desliga) — terça, mão-francesa ou escora: Lz, Lt e Lb das barras contínuas passam a ser medidos entre nós travados',
  'girar-': 'Girar perfil −90°  (tecla [ )', 'girar+': 'Girar perfil +90°  (tecla ] )',
};

// ============================================================ paleta na barra da vista
function criarPaleta() {
  const g = document.createElement('div');
  g.className = 'grupo paleta-vinc'; g.id = 'paleta-vinc';
  g.title = 'Com nós/barras selecionados aplica na seleção; sem seleção vira ferramenta (clique nos nós/barras, Esc sai)';
  const ks = ['engaste', 'articulado', 'rolete_z', 'livre', '|', 'rotula', 'travamento', '|', 'girar-', 'girar+'];
  const ROT = {engaste: 'Engaste', articulado: 'Articulado', rolete_z: 'Rolete', livre: 'Sem apoio', rotula: 'Rótula', travamento: 'Travar', 'girar-': '−90°', 'girar+': '+90°'};
  g.innerHTML = ks.map(k => k === '|' ? '<span class="sep"></span>' : `<button class="mini ico rot" data-ferr="${k}" title="${DICA[k]}" aria-pressed="false">${icone(k)}<span>${ROT[k]}</span></button>`).join('');
  $('#barra-vista').appendChild(g);
  $$('[data-ferr]', g).forEach(b => b.onclick = () => acaoPaleta(b.dataset.ferr));
}
function atualizarPaleta() {
  $$('#paleta-vinc [data-ferr]').forEach(b => {
    const ativo = b.dataset.ferr === CAD.ferramenta;
    b.classList.toggle('on', ativo);
    b.setAttribute('aria-pressed', String(ativo));
  });
  getTela().classList.toggle('ferramenta', !!CAD.ferramenta);
}

// ============================================================ menu de contexto
let menuEl = null;
function fecharMenu() { if (menuEl) { menuEl.remove(); menuEl = null; } }
function abrirMenu(cx, cy, titulo, itens) {
  fecharMenu();
  menuEl = document.createElement('div'); menuEl.className = 'menu-ctx'; menuEl.setAttribute('role', 'menu');
  menuEl.innerHTML = `<div class="tit">${esc(titulo)}</div>` + itens.map((it, i) => it === '-' ? '<hr>' :
    `<button role="menuitem" data-i="${i}">${it.ico ? icone(it.ico) : '<i></i>'}<span>${esc(it.t)}</span>${it.marca ? '<b>✓</b>' : ''}</button>`).join('');
  document.body.appendChild(menuEl);
  const r = menuEl.getBoundingClientRect();
  menuEl.style.left = Math.min(cx, innerWidth - r.width - 6) + 'px';
  menuEl.style.top = Math.min(cy, innerHeight - r.height - 6) + 'px';
  $$('button[data-i]', menuEl).forEach(b => b.onclick = () => { const it = itens[+b.dataset.i]; fecharMenu(); it.f(); });
}
// chamado pelo pointerup do cad.js num clique simples com o botao direito; true = tratado (nao vira Enter)
CAD.menuContexto = function (x, y, e) {
  const M = estado.M;
  if (CAD.ferramenta) { VINC.sairFerramenta(); return true; }
  if (CAD.cmd || !M) return false;
  const nid = noPerto(x, y, 8), bid = nid === null ? barraPerto(x, y) : null;
  if (nid === null && bid === null) return false;
  if (nid !== null) {
    const ids = CAD.selN.has(nid) ? [...CAD.selN] : [nid];
    const n = M.nos.find(o => o.id === nid), atual = apoioNome(n.apoio), rot = ids.every(VINC.noRotulado), tv = ids.every(VINC.travado);
    abrirMenu(e.clientX, e.clientY, ids.length > 1 ? `${ids.length} nós` : `Nó ${nid}`, [
      ...Object.keys(APOIO_ROT).map(k => ({t: APOIO_ROT[k], ico: k, marca: ids.length === 1 && atual === k, f: () => VINC.apoio(ids, k)})),
      '-',
      {t: rot ? 'Remover rótula do nó' : 'Rotular nó', ico: 'rotula', marca: rot, f: () => VINC.alternarRotula(ids, !rot)},
      {t: tv ? 'Remover travamento lateral' : 'Travamento lateral', ico: 'travamento', marca: tv, f: () => VINC.travar(ids, !tv)},
    ]);
  } else {
    const ids = CAD.selB.has(bid) ? [...CAD.selB] : [bid];
    const b = M.barras.find(o => o.id === bid), beta = +b.beta || 0;
    const rot = o => () => {
      salvarEstado();
      for (const x of M.barras) if (ids.includes(x.id)) { x.lib_i = 'IA'.includes(o) ? 'rotula' : 'nenhuma'; x.lib_f = 'FA'.includes(o) ? 'rotula' : 'nenhuma'; }
      posAlteracao(); hist(`Rótulas atualizadas em ${ids.length} barra(s).`, 'ok');
    };
    abrirMenu(e.clientX, e.clientY, ids.length > 1 ? `${ids.length} barras` : `Barra ${bid} · β = ${fmt(beta, 0)}°`, [
      {t: 'Girar perfil +90°', ico: 'girar+', f: () => VINC.girar(ids, 90)},
      {t: 'Girar perfil −90°', ico: 'girar-', f: () => VINC.girar(ids, -90)},
      {t: 'Girar perfil 180°', f: () => VINC.girar(ids, 180)},
      {t: 'β = 0°', marca: ids.length === 1 && !beta, f: () => VINC.girar(ids, 0, true)},
      '-',
      {t: 'Rótula no início', ico: 'rotula', f: rot('I')},
      {t: 'Rótula no fim', ico: 'rotula', f: rot('F')},
      {t: 'Rótula nas duas pontas', ico: 'rotula', f: rot('A')},
      {t: 'Sem rótulas', f: rot('N')},
    ]);
  }
  return true;
};
// ============================================================ cartao no painel Selecao e desenho
function renderCartaoVinculacao() {
  const M = estado.M;
  if (!M) return;
  const el = $('#selecao'), nb = CAD.selB.size, nn = CAD.selN.size;
  if (!nb && !nn) return;
  let h = '<div class="cartao vinc"><h3>Vinculação</h3>';
  if (nb) {
    const bs = M.barras.filter(b => CAD.selB.has(b.id)), betas = new Set(bs.map(b => normBeta(+b.beta || 0)));
    const bt = betas.size === 1 ? [...betas][0] : null;
    h += `<div class="linha-vinc"><span class="rot">Giro β</span>
      <button class="mini ico" data-g="-90" title="−90° (tecla [ )" aria-label="Girar perfil −90°">${icone('girar-')}</button>
      <button class="mini ico" data-g="90" title="+90° (tecla ] )" aria-label="Girar perfil +90°">${icone('girar+')}</button>
      <button class="mini" data-g="180">180°</button>
      <input id="vx-beta" value="${bt === null ? '' : fmt(bt, bt % 1 ? 2 : 0)}" placeholder="vários" title="β em graus (Enter aplica)" aria-label="Ângulo β em graus"><span class="dica">°</span></div>
      <div class="dica">Gira a seção em torno do eixo da barra. Pilar vertical com β = 0: altura do perfil em X.</div>`;
  }
  if (nn) {
    const ids = [...CAD.selN], nomes = new Set(ids.map(id => apoioNome(M.nos.find(n => n.id === id)?.apoio)));
    const atual = nomes.size === 1 ? [...nomes][0] : null, rot = ids.every(VINC.noRotulado);
    h += `<div class="linha-vinc"><span class="rot">Apoio</span>${Object.keys(APOIO_ROT).map(k =>
      `<button class="mini ico ${atual === k ? 'on' : ''}" data-ap="${k}" title="${APOIO_ROT[k]}" aria-label="${APOIO_ROT[k]}" aria-pressed="${atual === k}">${icone(k)}</button>`).join('')}</div>
      <div class="linha-vinc"><span class="rot">Rótula</span><button class="mini ico ${rot ? 'on' : ''}" id="vx-rot" title="${rot ? 'Remover rótula' : 'Rotular nó'}" aria-label="${rot ? 'Remover rótula' : 'Rotular nó'}" aria-pressed="${rot}">${icone('rotula')}</button>
      <span class="dica">${rot ? 'nó rotulado' : 'nó contínuo'} · uma barra fica contínua</span></div>
      <div class="linha-vinc"><span class="rot">Travam.</span><button class="mini ico ${ids.every(VINC.travado) ? 'on' : ''}" id="vx-trav" title="Travamento lateral (liga/desliga)" aria-label="Travamento lateral" aria-pressed="${ids.every(VINC.travado)}">${icone('travamento')}</button>
      <span class="dica">${ids.every(VINC.travado) ? 'travado lateralmente' : 'sem travamento lateral'} · terça, mão-francesa, escora</span></div>`;
  }
  h += '</div>';
  el.insertAdjacentHTML('afterbegin', h);
  $$('[data-g]', el).forEach(b => b.onclick = () => VINC.girar(barrasAlvo(), +b.dataset.g));
  const ib = $('#vx-beta');
  if (ib) ib.onkeydown = e => { if (e.key === 'Enter' && ib.value.trim()) VINC.girar(barrasAlvo(), num(ib.value), true); };
  if (ib) ib.onchange = () => { if (ib.value.trim()) VINC.girar(barrasAlvo(), num(ib.value), true); };
  $$('[data-ap]', el).forEach(b => b.onclick = () => VINC.apoio(nosAlvo(), b.dataset.ap));
  const ir = $('#vx-rot'); if (ir) ir.onclick = () => VINC.alternarRotula(nosAlvo());
  const it = $('#vx-trav'); if (it) it.onclick = () => VINC.travar(nosAlvo());
}

// ============================================================ desenho
function desenharRotulas() {
  const M = estado.M, ctx = getCtx();
  const modo = $('#modo').value; if (modo !== 'modelo' && modo !== 'solido') return;
  const nos = mapaNos();
  for (const b of M.barras) {
    if (!barraVisivel(b)) continue;
    const a = nos[b.ni], f = nos[b.nf]; if (!a || !f) continue;
    const pa = proj(pNo(a)), pf = proj(pNo(f)), L = Math.hypot(pf[0] - pa[0], pf[1] - pa[1]); if (L < 22) continue;
    const ux = (pf[0] - pa[0]) / L, uy = (pf[1] - pa[1]) / L;
    for (const [k, p, s] of [['lib_i', pa, 1], ['lib_f', pf, -1]]) {
      if (!pontaRotulada(b, k)) continue;
      const c = [p[0] + ux * 9 * s, p[1] + uy * 9 * s];
      ctx.beginPath(); ctx.arc(c[0], c[1], 4, 0, 7); ctx.fillStyle = '#fff'; ctx.fill();
      ctx.strokeStyle = '#1d2939'; ctx.lineWidth = 1.5; ctx.stroke();
    }
  }
}
// travamento lateral: triangulo laranja pequeno sobre o no (em todos os modos de exibicao)
function desenharTravamentos() {
  const M = estado.M, ctx = getCtx();
  const vis = nosPorEstado().vis;
  for (const n of M.nos) {
    if (!n.travado || !vis.has(n.id)) continue;
    const p = proj(pNo(n)), h = 7, c = [p[0], p[1] - 9];
    ctx.beginPath(); ctx.moveTo(c[0], c[1] - h * 0.6); ctx.lineTo(c[0] - h * 0.6, c[1] + h * 0.45); ctx.lineTo(c[0] + h * 0.6, c[1] + h * 0.45); ctx.closePath();
    ctx.fillStyle = '#f08c00'; ctx.fill(); ctx.strokeStyle = '#c2410c'; ctx.lineWidth = 1; ctx.stroke();
  }
}
// seção do perfil (desenho real, pequeno) no meio de cada barra + β quando ≠ 0
function desenharSecoes() {
  const M = estado.M, ctx = getCtx(), cam = estado.cam, GEO = estado.GEO;
  if ($('#modo').value !== 'modelo') return;
  const nos = mapaNos(), lista = M.barras.filter(barraVisivel);
  if (lista.length > 800) return;
  // desenho do perfil e rotulo β ligam/desligam juntos no menu Exibir ("seção dos perfis e β")
  const cb = $('#ver-secoes'), verSec = !cb || cb.checked;
  if (verSec) buscarGeometrias([...new Set(lista.map(b => b.secao))]);
  for (const b of lista) {
    const a = nos[b.ni], f = nos[b.nf]; if (!a || !f) continue;
    const pa = proj(pNo(a)), pf = proj(pNo(f)); if (Math.hypot(pf[0] - pa[0], pf[1] - pa[1]) < 55) continue;
    const ex = eixosBarra(a, f, +b.beta || 0), g = GEO[b.secao]; if (!ex) continue;
    const m = [(a.x + f.x) / 2, (a.y + f.y) / 2, (a.z + f.z) / 2];
    if (verSec && g && g !== 'carregando' && !g.erro) {
      let dim = 0; for (const c of g.contornos) for (const q of c.ext) dim = Math.max(dim, Math.abs(q[0]), Math.abs(q[1]));
      const k = 9 / ((dim || 0.1) * cam.s);                  // ~18 px de altura na tela
      const P = q => proj([m[0] + (ex.y[0] * q[0] + ex.z[0] * q[1]) * k, m[1] + (ex.y[1] * q[0] + ex.z[1] * q[1]) * k, m[2] + (ex.y[2] * q[0] + ex.z[2] * q[1]) * k]);
      ctx.beginPath();
      for (const c of g.contornos) for (const l of [c.ext, ...c.furos]) { l.forEach((q, i) => { const p = P(q); i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1]); }); ctx.closePath(); }
      ctx.fillStyle = 'rgba(255,255,255,.9)'; ctx.fill('evenodd');
      ctx.strokeStyle = M.cor_por_camada ? infoCamada(camadaDe(b)).cor : corPerfil(b.secao); ctx.lineWidth = 1.4; ctx.stroke();
    }
    if (verSec && +b.beta) { const p = proj(m); texto(`β${fmt(+b.beta, 0)}°`, [p[0] + 12, p[1] + 14], '#7a5af8', 'left', 10); }
  }
}
function desenharAlvoFerramenta() {
  const M = estado.M, ctx = getCtx();
  const F = FERR[CAD.ferramenta]; if (!F || !mouseTela) return;
  const [x, y] = mouseTela;
  ctx.strokeStyle = '#e8590c'; ctx.lineWidth = 2;
  if (F.alvo === 'no') { const id = noPerto(x, y); if (id === null) return; const p = proj(pNo(M.nos.find(n => n.id === id))); ctx.beginPath(); ctx.arc(p[0], p[1], 9, 0, 7); ctx.stroke(); }
  else {
    const id = barraPerto(x, y); if (id === null) return;
    const nos = mapaNos(), b = M.barras.find(o => o.id === id); linha(proj(pNo(nos[b.ni])), proj(pNo(nos[b.nf])), 'rgba(232,89,12,.55)', 7);
  }
}

export function initVinculos() {
  const tela = getTela();
  window.addEventListener('pointerdown', e => { if (menuEl && !menuEl.contains(e.target)) fecharMenu(); }, true);
  window.addEventListener('wheel', fecharMenu, {passive: true});
  window.addEventListener('keydown', e => {
    if (e.key === 'Escape' && (menuEl || CAD.ferramenta)) { e.preventDefault(); e.stopImmediatePropagation(); if (menuEl) fecharMenu(); else VINC.sairFerramenta(); return; }
    const alvo = e.target, emCampo = /^(INPUT|TEXTAREA|SELECT)$/.test(alvo.tagName);
    if (emCampo || !$('#modal').hidden || e.ctrlKey || e.altKey) return;
    if ((e.key === '[' || e.key === ']') && CAD.selB.size) {
      e.preventDefault(); e.stopImmediatePropagation(); VINC.girar(barrasAlvo(), e.key === ']' ? 90 : -90);
    }
  }, true);

  def(['GIRAR', 'GI', 'BETA'], () => comSelecao(function () {
    this.requer = 'texto'; prompt_('Girar perfil — ângulo a somar em graus, ou =ângulo para valor absoluto <90>:');
    this.enterEtapa = () => { VINC.girar(barrasAlvo(), 90); this.feito = true; finalizar(); };
    this.texto = t => {
      const abs = t.trim().startsWith('='), v = parseFloat(t.replace('=', '').replace(',', '.'));
      if (!isFinite(v)) return false;
      VINC.girar(barrasAlvo(), v, abs); this.feito = true; return true;
    };
  }, 'barras', false), 'gira o perfil das barras selecionadas (β); teclas [ e ] = ∓90°');
  def(['ROTULANO', 'RN'], () => comSelecao(function () {
    VINC.alternarRotula(nosAlvo().length ? nosAlvo() : [...nosDaSelecao()]); this.feito = true;
  }, 'nós', false), 'rótula no nó (liga/desliga); uma barra do nó fica contínua');
  def(['TRAVAR', 'TL', 'TRAV'], () => comSelecao(function () {
    VINC.travar(nosAlvo().length ? nosAlvo() : [...nosDaSelecao()]); this.feito = true;
  }, 'nós', false), 'travamento lateral no nó (liga/desliga): Lz, Lt e Lb medidos entre nós travados');

  hooks.posRenderSelecao.push(renderCartaoVinculacao);
  hooks.preSobreposicao.push(() => { if (estado.M) { desenharSecoes(); desenharRotulas(); desenharTravamentos(); desenharAlvoFerramenta(); } });
  tela.addEventListener('pointermove', e => { const r = tela.getBoundingClientRect(); mouseTela = [e.clientX - r.left, e.clientY - r.top]; });
  tela.addEventListener('mouseleave', () => { mouseTela = null; });
  criarPaleta(); atualizarPaleta();
}
