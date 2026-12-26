// CalcMetal - modelagem estilo CAD: linha de comando, snaps, plano de trabalho, selecao, desfazer.
import { estado, hooks, $, $$, fmt, num, esc, modal, normalizar, apoioVet, apoioNome, mapaNos, proxId, APOIOS } from './estado.js';
import { UN, vUN } from './unidades.js';
import { CAMADA_PADRAO, camadas, disciplinaBarra, barraVisivel, barraEditavel, nosPorEstado, infoCamada, criarCamada, moverParaCamada, aposMudarCamadas, ocultarTodasCamadas, renderCamadas } from './camadas.js';
import { criarPainel, renderPaineisLista } from './paineis.js';
import { snapCruzamento, snapBarraEixo, snapLinhaEixo, desenharEixos } from './eixos.js';
import { getTela, getCtx, desenhar, agendarDesenho, ajustar, proj, linha, texto, caixaModelo, objetoEm, renderNos, renderBarras, renderCargas, renderSelecao, renderTudo, alterado, atualizarContadores, abrirAba, painelDirAuto } from './app.js';

export const CAD = {
  selB: new Set(), selN: new Set(),
  orto: false, osnap: true, grade: true, passo: false, esp: 1.0,
  plano: {modo: 'auto', nivel: null},
  cmd: null, ultimoCmd: null, cursor: null, janela: null, mouse: null,
  pilhaDesf: [], pilhaRef: [], perfilAtual: null, materialAtual: null, disciplinaAtual: 'metalica',
  medidas: [],                 // cotas do comando DIST: [[p1, p2], ...] (ficam na tela até Esc ou novo DIST)
};
export const TOL = 1e-3;                                     // nó coincidente = 1 mm (igual ao MCP), única tolerância
const sub3 = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const dot3 = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cruz3 = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const norma3 = a => Math.hypot(a[0], a[1], a[2]);
const unit3 = a => { const n = norma3(a) || 1; return [a[0] / n, a[1] / n, a[2] / n]; };
const arred = v => Math.round(v * 1e6) / 1e6;
export const pNo = n => [n.x, n.y, n.z];
const EIXOS = [[1, 0, 0], [0, 1, 0], [0, 0, 1]];
const PLANOS = {YZ: {k: 0, u: 1, v: 2}, XZ: {k: 1, u: 0, v: 2}, XY: {k: 2, u: 0, v: 1}};

// ============================================================ linha de comando
export function hist(msg, cls) {
  const h = $('#cmd-hist'); if (!h) return;
  const d = document.createElement('div'); d.textContent = msg; if (cls) d.className = cls;
  h.appendChild(d); while (h.children.length > 60) h.removeChild(h.firstChild);
  h.scrollTop = h.scrollHeight;
}
export function prompt_(t) { const p = $('#cmd-prompt'); if (!p) return; p.textContent = t; p.classList.toggle('ativo', t !== 'Comando:'); p.title = t; }
function promptPadrao() { prompt_('Comando:'); if ($('#cmd-input')) delete $('#cmd-input').dataset.perfis; }

// ============================================================ geometria da vista / plano
function desproj(sx, sy, t) {
  const cam = estado.cam, tela = getTela();
  const r = estado.TELA_R || tela.getBoundingClientRect();   // mesmo tamanho usado por proj() (o do último desenho)
  const rx = (sx - r.width / 2 - cam.px) / cam.s, up = -(sy - r.height / 2 - cam.py) / cam.s;
  const cy = Math.cos(cam.yaw), sy_ = Math.sin(cam.yaw), cp = Math.cos(cam.pitch), sp = Math.sin(cam.pitch);
  const ry = up * sp + t * cp, Z = up * cp - t * sp;
  return [rx * cy - ry * sy_ + cam.c[0], rx * sy_ + ry * cy + cam.c[1], Z + cam.c[2]];
}
function dirVista() { const a = desproj(0, 0, 0), b = desproj(0, 0, 1); return sub3(b, a); }
function planoAtual() {
  const M = estado.M;
  let nome = CAD.plano.modo;
  if (nome === 'auto') {
    const D = dirVista().map(Math.abs); const k = D.indexOf(Math.max(...D));
    nome = ['YZ', 'XZ', 'XY'][k];
  }
  const pl = PLANOS[nome];
  let nivel = CAD.plano.nivel;
  if (nivel === null || CAD.plano.modo === 'auto') {
    const ult = CAD.cmd && CAD.cmd.ultimo;
    if (ult) nivel = ult[pl.k];
    else if (M && M.nos.length) {
      const vals = M.nos.map(n => pNo(n)[pl.k]);
      nivel = Math.max(...vals) - Math.min(...vals) < 1e-9 ? vals[0] : (CAD.plano.nivel ?? 0);
    } else nivel = 0;
  }
  return {nome, ...pl, nivel};
}
function pontoNoPlano(sx, sy) {
  const pl = planoAtual(), A = desproj(sx, sy, 0), D = sub3(desproj(sx, sy, 1), A);
  if (Math.abs(D[pl.k]) < 1e-9) return null;
  const t = (pl.nivel - A[pl.k]) / D[pl.k];
  return [A[0] + t * D[0], A[1] + t * D[1], A[2] + t * D[2]];
}

// ============================================================ snaps
function calcularCursor(sx, sy) {
  const M = estado.M;
  if (!M) return null;
  const nos = mapaNos(), ult = CAD.cmd && CAD.cmd.ultimo;
  const nosVis = nosPorEstado().vis;                 // snaps so no que esta visivel
  const ign = CAD.cmd && CAD.cmd.ignorarNo;          // no sendo arrastado: nao faz snap nele nem nas barras dele
  const usaIgn = b => ign != null && (b.ni === ign || b.nf === ign);
  // Plano fixo visto de frente: o que esta atras ou na frente dele fica sobreposto na tela e nao pode capturar o clique
  const plF = CAD.plano.modo !== 'auto' ? planoAtual() : null, frontal = plF && Math.abs(unit3(dirVista())[plF.k]) > 0.999;
  const fora = p => !!frontal && Math.abs(p[plF.k] - plF.nivel) > TOL;
  if (CAD.osnap) {
    let melhor = null, dmin = 11;
    for (const n of M.nos) { if (!nosVis.has(n.id) || n.id === ign || fora(pNo(n))) continue; const p = proj(pNo(n)); const d = Math.hypot(p[0] - sx, p[1] - sy); if (d < dmin) { dmin = d; melhor = {p: pNo(n), tipo: 'nó', id: n.id}; } }
    if (melhor) return melhor;
    const inter = snapIntersecao(sx, sy, nos, usaIgn);
    if (inter && !fora(inter.p)) return inter;
    const cruz = snapCruzamento(sx, sy, planoAtual(), CAD.plano.modo !== 'auto');
    if (cruz) return cruz;
    for (const b of M.barras) {
      if (!barraVisivel(b) || usaIgn(b)) continue;
      const a = nos[b.ni], f = nos[b.nf]; if (!a || !f) continue;
      const m = [(a.x + f.x) / 2, (a.y + f.y) / 2, (a.z + f.z) / 2]; if (fora(m)) continue; const p = proj(m);
      const d = Math.hypot(p[0] - sx, p[1] - sy); if (d < dmin) { dmin = d; melhor = {p: m, tipo: 'meio', id: b.id}; }
    }
    if (melhor) return melhor;
    dmin = 9;
    for (const b of M.barras) {                      // barra cortada por um eixo ou nível
      if (!barraVisivel(b) || usaIgn(b)) continue;
      const a = nos[b.ni], f = nos[b.nf]; if (!a || !f) continue;
      const c = snapBarraEixo(sx, sy, pNo(a), pNo(f), dmin);
      if (c && !fora(c.p)) { const q = proj(c.p); dmin = Math.hypot(q[0] - sx, q[1] - sy); melhor = c; }
    }
    if (melhor) return melhor;
  }
  let p = pontoNoPlano(sx, sy);
  let tipo = 'livre';
  if (CAD.osnap) {
    let dmin = 7, melhor = null;
    for (const b of M.barras) {
      if (!barraVisivel(b) || usaIgn(b)) continue;
      const a = nos[b.ni], f = nos[b.nf]; if (!a || !f) continue;
      const pa = proj(pNo(a)), pf = proj(pNo(f)), vx = pf[0] - pa[0], vy = pf[1] - pa[1], L2 = vx * vx + vy * vy || 1;
      const t = Math.max(0, Math.min(1, ((sx - pa[0]) * vx + (sy - pa[1]) * vy) / L2));
      const d = Math.hypot(pa[0] + t * vx - sx, pa[1] + t * vy - sy);
      const q = [a.x + (f.x - a.x) * t, a.y + (f.y - a.y) * t, a.z + (f.z - a.z) * t].map(arred);
      if (d < dmin && !fora(q)) { dmin = d; melhor = {p: q, tipo: 'sobre barra', id: b.id}; }
    }
    if (melhor && !(CAD.orto && ult)) return melhor;
  }
  if (!p) return null;
  const pl = planoAtual();
  if (CAD.passo) { p[pl.u] = Math.round(p[pl.u] / CAD.esp) * CAD.esp; p[pl.v] = Math.round(p[pl.v] / CAD.esp) * CAD.esp; tipo = 'grade'; }
  const comOrto = CAD.orto && ult;
  if (CAD.osnap && !comOrto) { const e = snapLinhaEixo(p, [pl.u, pl.v]); if (e) return e; }
  if (comOrto) {
    const d = sub3(p, ult);
    const ku = Math.abs(d[pl.u]) >= Math.abs(d[pl.v]) ? pl.u : pl.v;
    p = ult.slice(); p[ku] = ult[ku] + d[ku]; tipo = 'orto';
    if (CAD.passo) p[ku] = ult[ku] + Math.round(d[ku] / CAD.esp) * CAD.esp;
    if (CAD.osnap) { const e = snapLinhaEixo(p, [ku]); if (e) return e; }
  }
  return {p: p.map(arred), tipo};
}
// pontos mais proximos entre os segmentos p1-p2 e p3-p4 (s, t = parametros 0..1 em cada um; d = distancia entre eles)
function intersecaoSeg(p1, p2, p3, p4) {
  const d1 = sub3(p2, p1), d2 = sub3(p4, p3), r = sub3(p1, p3);
  const a = dot3(d1, d1), e = dot3(d2, d2), b = dot3(d1, d2), c = dot3(d1, r), f = dot3(d2, r), den = a * e - b * b;
  if (a < 1e-12 || e < 1e-12 || den < 1e-9 * a * e) return null;          // paralelas
  const s = (b * f - c * e) / den, t = (a * f - b * c) / den;
  const P = [0, 1, 2].map(i => p1[i] + s * d1[i]), Q = [0, 1, 2].map(i => p3[i] + t * d2[i]);
  return {s, t, p: P, d: norma3(sub3(P, Q))};
}
const TOL_INT = TOL;                                  // barras que passam a menos de 1 mm se cruzam
// snap INTERSEÇÃO: cruzamento real (3D) de duas barras visiveis perto do cursor
function snapIntersecao(sx, sy, nos, excluir) {
  const M = estado.M;
  const perto = [];
  for (const b of M.barras) {
    if (!barraVisivel(b) || excluir(b)) continue;
    const a = nos[b.ni], f = nos[b.nf]; if (!a || !f) continue;
    const pa = proj(pNo(a)), pf = proj(pNo(f)), vx = pf[0] - pa[0], vy = pf[1] - pa[1], L2 = vx * vx + vy * vy || 1;
    const t = Math.max(0, Math.min(1, ((sx - pa[0]) * vx + (sy - pa[1]) * vy) / L2));
    if (Math.hypot(pa[0] + t * vx - sx, pa[1] + t * vy - sy) < 12) perto.push([pNo(a), pNo(f)]);
  }
  let melhor = null, dmin = 11;
  for (let i = 0; i < perto.length; i++) for (let j = 0; j < i; j++) {
    const r = intersecaoSeg(perto[i][0], perto[i][1], perto[j][0], perto[j][1]);
    if (!r || r.d > TOL_INT || r.s < -1e-9 || r.s > 1 + 1e-9 || r.t < -1e-9 || r.t > 1 + 1e-9) continue;
    const ext = v => v < 1e-6 || v > 1 - 1e-6;
    if (ext(r.s) && ext(r.t)) continue;                                   // é um nó comum: o snap de nó já pega
    const p = proj(r.p), d = Math.hypot(p[0] - sx, p[1] - sy);
    if (d < dmin) { dmin = d; melhor = {p: r.p.map(arred), tipo: 'interseção'}; }
  }
  return melhor;
}

// ============================================================ entrada de coordenadas
function lerPonto(txt) {
  let s = txt.trim().replace(/\s+/g, ''); if (!s) return null;
  const pl = planoAtual(), ult = CAD.cmd && CAD.cmd.ultimo, base = ult || [0, 0, 0];
  const rel = s.startsWith('@'); if (rel) s = s.slice(1);
  const U = EIXOS[pl.u], V = EIXOS[pl.v];
  const cv = v => UN.iL(v);   // digitado na unidade da interface -> m
  if (s.includes('<')) {
    let [d, a] = s.split('<').map(Number); if (!isFinite(d) || !isFinite(a)) return null;
    d = cv(d);
    const r = Math.PI * a / 180, o = rel ? base : (() => { const z = [0, 0, 0]; z[pl.k] = pl.nivel; return z; })();
    return [0, 1, 2].map(i => arred(o[i] + d * (Math.cos(r) * U[i] + Math.sin(r) * V[i])));
  }
  const partes = s.split(/[,;]/).map(Number).map(cv);
  if (partes.some(v => !isFinite(v))) return null;
  if (partes.length === 1 && !rel) {               // distancia direta na direcao do mouse
    if (!ult || !CAD.cursor) return null;
    const dir = unit3(sub3(CAD.cursor.p, ult)); if (norma3(sub3(CAD.cursor.p, ult)) < 1e-9) return null;
    return [0, 1, 2].map(i => arred(ult[i] + partes[0] * dir[i]));
  }
  let vec;
  if (partes.length === 3) vec = partes;
  else if (partes.length === 2) { vec = [0, 0, 0]; vec[pl.u] = partes[0]; vec[pl.v] = partes[1]; if (!rel) vec[pl.k] = pl.nivel; }
  else return null;
  return (rel ? [0, 1, 2].map(i => base[i] + vec[i]) : vec).map(arred);
}

// ============================================================ operacoes no modelo
export function salvarEstado() {
  CAD.pilhaDesf.push(JSON.stringify(estado.M));
  if (CAD.pilhaDesf.length > 150) CAD.pilhaDesf.shift();
  CAD.pilhaRef = []; CAD.salvo = true;
}
// Rede de seguranca do Ctrl+Z: alterado() chama CAD.marcar(). Se o modelo mudou desde o ultimo
// estado conhecido e ninguem chamou salvarEstado() antes (tabelas, editor de combinacoes, campos da selecao),
// empilha o estado anterior. Assim toda edicao que avisa alterado() pode ser desfeita.
CAD.marcar = function () {
  const atual = JSON.stringify(estado.M);
  if (!CAD.salvo && CAD.ultimo && CAD.ultimo !== atual) {
    CAD.pilhaDesf.push(CAD.ultimo); if (CAD.pilhaDesf.length > 150) CAD.pilhaDesf.shift(); CAD.pilhaRef = [];
  }
  CAD.ultimo = atual; CAD.salvo = false;
};
function restaurar(json) {
  const m = normalizar(JSON.parse(json)); estado.M = m; CAD.ultimo = JSON.stringify(m); CAD.salvo = false;   // desfazer/refazer nao empilha de novo
  for (const s of [CAD.selB, CAD.selN]) s.clear(); estado.SEL = null;
  renderTudo(); alterado(); renderSelecao();
}
function desfazerOp() { if (!CAD.pilhaDesf.length) return hist('Nada para desfazer.'); CAD.pilhaRef.push(JSON.stringify(estado.M)); restaurar(CAD.pilhaDesf.pop()); hist('Desfeito.', 'ok'); }
function refazerOp() { if (!CAD.pilhaRef.length) return hist('Nada para refazer.'); CAD.pilhaDesf.push(JSON.stringify(estado.M)); restaurar(CAD.pilhaRef.pop()); hist('Refeito.', 'ok'); }
export function posAlteracao() { renderNos(); renderBarras(); renderCargas(); renderPaineisLista(); atualizarContadores(); alterado(); renderSelecao(); }

function acharNo(p) { return estado.M.nos.find(n => Math.abs(n.x - p[0]) < TOL && Math.abs(n.y - p[1]) < TOL && Math.abs(n.z - p[2]) < TOL); }
function novoNo(p) { const M = estado.M; const n = {id: proxId(M.nos), x: arred(p[0]), y: arred(p[1]), z: arred(p[2])}; M.nos.push(n); return n.id; }
function noEm(p, dividir = true) {
  const ex = acharNo(p); if (ex) return ex.id;
  const id = novoNo(p);
  if (dividir) conectarNo(id);                       // divide todas as barras que passam pelo ponto (ex.: interseção de duas)
  return id;
}
// divide (e assim liga) toda barra cujo trecho interno passa pelo nó nid
function conectarNo(nid) {
  const M = estado.M;
  const nos = mapaNos(), p = pNo(nos[nid]); let n = 0;
  for (const b of [...M.barras]) {
    if (b.ni === nid || b.nf === nid) continue;
    const a = nos[b.ni], f = nos[b.nf]; if (!a || !f) continue;
    const AB = sub3(pNo(f), pNo(a)), L2 = dot3(AB, AB); if (L2 < 1e-12) continue;
    const t = dot3(sub3(p, pNo(a)), AB) / L2;
    if (t <= 1e-6 || t >= 1 - 1e-6) continue;
    const q = [a.x + AB[0] * t, a.y + AB[1] * t, a.z + AB[2] * t];
    if (norma3(sub3(q, p)) < TOL) { dividirBarraEm(b, nid); n++; }
  }
  return n;
}
function dividirBarraEm(b, nid) {
  const M = estado.M;
  const nos = mapaNos(), L1 = norma3(sub3(pNo(nos[nid]), pNo(nos[b.ni])));
  const b2 = JSON.parse(JSON.stringify(b)); b2.id = proxId(M.barras); b2.ni = nid; b2.nf = b.nf;
  b2.lib_i = 'nenhuma'; b2.lib_f = b.lib_f || 'nenhuma'; b.nf = nid; b.lib_f = 'nenhuma';
  M.barras.push(b2);
  const novas = [];
  for (const c of M.cargas_barras) {
    const l = Array.isArray(c.barra) ? c.barra : [c.barra];
    if (!l.includes(b.id)) continue;
    if (c.a === undefined && c.b === undefined) { c.barra = [...l, b2.id]; continue; }
    // carga em trecho (a..b medido do nó inicial): divide o trecho entre as duas barras
    const a = c.a || 0, bb = c.b === undefined ? Infinity : c.b;
    if (bb > L1 + 1e-9) novas.push({...c, barra: b2.id, a: Math.max(0, a - L1), ...(c.b === undefined ? {b: undefined} : {b: bb - L1})});
    if (a < L1 - 1e-9) {
      const resto = l.filter(i => i !== b.id); if (resto.length) novas.push({...c, barra: resto.length === 1 ? resto[0] : resto});
      c.barra = b.id; c.b = Math.min(bb, L1);
    } else c.barra = l.filter(i => i !== b.id).concat([]).length ? l.filter(i => i !== b.id) : null;
  }
  M.cargas_barras = M.cargas_barras.filter(c => c.barra !== null && !(Array.isArray(c.barra) && !c.barra.length)).concat(novas)
    .map(c => { if (c.b === undefined) delete c.b; return c; });
  for (const c of M.cargas_pontuais || []) if (c.barra === b.id && (c.a || 0) > L1 + 1e-9) { c.barra = b2.id; c.a = c.a - L1; }
  for (const c of M.cargas_moveis || []) { const i = (c.barras || []).indexOf(b.id); if (i >= 0) c.barras.splice(i + 1, 0, b2.id); }
  return b2.id;
}
function perfilPadrao() { const M = estado.M; return CAD.perfilAtual || (M && M.barras.length ? M.barras[M.barras.length - 1].secao : 'Ue 200 x 75 x 25 x 2.65'); }
export function limparResultadoBarra(ids) {
  for (const id of ids || []) {
    if (estado.RES && estado.RES.dim) delete estado.RES.dim[id];
    if (estado.DIAG && estado.DIAG.barras) delete estado.DIAG.barras[id];
  }
}
let CRIADAS = null;                                    // ids criados por novaBarra durante um lancamento em lote
function novaBarra(ni, nf, modelo) {
  const M = estado.M;
  if (ni === nf) return null;
  const ex = M.barras.find(b => (b.ni === ni && b.nf === nf) || (b.ni === nf && b.nf === ni)); if (ex) return ex.id;
  const b = modelo ? JSON.parse(JSON.stringify(modelo)) : {secao: perfilPadrao()};
  if (!modelo) {
    const disc = disciplinaBarra(b);
    if (disc === 'concreto') {
      b.material = (CAD.materialAtual && estado.CONCRETOS && estado.CONCRETOS[CAD.materialAtual])
        ? CAD.materialAtual : (M.concreto_padrao || 'C25');
    } else {
      if (CAD.materialAtual && estado.ACOS && estado.ACOS[CAD.materialAtual]) b.material = CAD.materialAtual;
      else if (!M.material_padrao || (estado.CONCRETOS && estado.CONCRETOS[M.material_padrao])) b.material = 'ASTM A572 GR50';
      else b.material = M.material_padrao;
    }
    if (estado.DISCIPLINAS) estado.DISCIPLINAS[disc] = true;
    if (M.camada_atual && M.camada_atual !== CAMADA_PADRAO) b.camada = M.camada_atual;   // barra nova vai para a camada atual
  }
  b.id = proxId(M.barras); b.ni = ni; b.nf = nf; M.barras.push(b); CRIADAS?.add(b.id);
  limparResultadoBarra([b.id]);
  return b.id;
}
function barraConectada(pa, pb, modelo) {
  // cria a barra pa->pb dividindo-a nos nos existentes que estejam sobre ela
  const M = estado.M;
  const ni = noEm(pa), nf = noEm(pb);
  const A = pa, AB = sub3(pb, pa), L2 = dot3(AB, AB);
  const meio = M.nos.filter(n => n.id !== ni && n.id !== nf).map(n => {
    const t = dot3(sub3(pNo(n), A), AB) / L2, q = [A[0] + AB[0] * t, A[1] + AB[1] * t, A[2] + AB[2] * t];
    return {id: n.id, t, d: norma3(sub3(q, pNo(n)))};
  }).filter(o => o.t > 1e-6 && o.t < 1 - 1e-6 && o.d < TOL).sort((a, b) => a.t - b.t);
  const seq = [ni, ...meio.map(o => o.id), nf];
  const ids = [];
  for (let i = 0; i < seq.length - 1; i++) { const id = novaBarra(seq[i], seq[i + 1], modelo); if (id) ids.push(id); }
  return ids;
}
export function nosDaSelecao() { const M = estado.M; const s = new Set(CAD.selN); const mb = new Set(CAD.selB); for (const b of M.barras) if (mb.has(b.id)) { s.add(b.ni); s.add(b.nf); } return s; }
function limparOrfaos(candidatos, m = estado.M) {
  const usados = new Set(); for (const b of m.barras) { usados.add(b.ni); usados.add(b.nf); }
  const comCarga = new Set((m.cargas_nodais || []).map(c => c.no));
  m.nos = m.nos.filter(n => usados.has(n.id) || !candidatos.has(n.id) || (apoioVet(n.apoio).some(v => v)) || comCarga.has(n.id));
}
function apagarSelecao() {
  const nb = CAD.selB.size, nn = CAD.selN.size; if (!nb && !nn) return hist('Nada selecionado.', 'er');
  salvarEstado();
  removerBarras(CAD.selB, CAD.selN);
  CAD.selB.clear(); CAD.selN.clear(); estado.SEL = null;
  posAlteracao(); hist(`${nb} barra(s) e ${nn} nó(s) apagados.`, 'ok');
}
// remove barras/nós e tudo o que dependia deles (nós soltos, cargas, painéis, vento, gussets). Não salva estado nem redesenha.
export function removerBarras(selB, selN = new Set(), m = estado.M) {
  const nosAntes = mapaNos(m);
  const remN = new Set(selN), cand = new Set(), removidas = new Set();
  m.barras = (m.barras || []).filter(b => {
    const del = selB.has(b.id) || remN.has(b.ni) || remN.has(b.nf);
    if (del) { cand.add(b.ni); cand.add(b.nf); removidas.add(b.id); }
    return !del;
  });
  m.nos = (m.nos || []).filter(n => !remN.has(n.id));
  limparOrfaos(cand, m);
  if (m === estado.M) {
    limparResultadoBarra(removidas);
    if (!m.barras.length) {
      estado.RES = null;
      estado.DIAG = null;
      estado.DESATUALIZADO = false;
      if (typeof document !== 'undefined') {
        const av = $('#desatualizado');
        if (av) av.hidden = true;
      }
    }
  }
  const ids = new Set(m.barras.map(b => b.id)), nids = new Set(m.nos.map(n => n.id));
  m.cargas_barras = (m.cargas_barras || []).map(c => { const l = (Array.isArray(c.barra) ? c.barra : [c.barra]).filter(i => ids.has(i)); return l.length ? {...c, barra: l.length === 1 ? l[0] : l} : null; }).filter(Boolean);
  m.cargas_nodais = (m.cargas_nodais || []).filter(c => nids.has(c.no));
  if (m.cargas_pontuais) m.cargas_pontuais = m.cargas_pontuais.filter(c => ids.has(c.barra));
  if (m.cargas_moveis) m.cargas_moveis = m.cargas_moveis.filter(c => (c.barras || []).every(i => ids.has(i)));
  if (m.vento && m.vento.barras) {
    for (const k of Object.keys(m.vento.barras)) {
      if (Array.isArray(m.vento.barras[k])) m.vento.barras[k] = m.vento.barras[k].filter(i => ids.has(i));
    }
  }
  if (m.detalhamento && Array.isArray(m.detalhamento.gussets)) {
    m.detalhamento.gussets = m.detalhamento.gussets.filter(i => nids.has(i));
  }
  if (m.paineis) {                                    // painéis: tira nós/barras apagados; painel com menos de 3 nós deixa de existir
    for (const p of m.paineis) {
      p.nos = (p.nos || []).filter(i => nids.has(i));
      if (p.receptoras && p.receptoras.barras) p.receptoras.barras = p.receptoras.barras.filter(i => ids.has(i));
    }
    m.paineis = m.paineis.filter(p => p.nos.length >= 3);
  }
  if (m.cotas && m.cotas.length) congelarCotas(nosAntes, m);
}
function fundirNos() {
  const M = estado.M;
  const mapa = {};
  for (let i = 0; i < M.nos.length; i++) for (let j = 0; j < i; j++) {
    const a = M.nos[i], b = M.nos[j];
    if (!mapa[a.id] && !mapa[b.id] && Math.abs(a.x - b.x) < TOL && Math.abs(a.y - b.y) < TOL && Math.abs(a.z - b.z) < TOL) mapa[a.id] = b.id;
  }
  if (!Object.keys(mapa).length) return;
  for (const b of M.barras) { if (mapa[b.ni]) b.ni = mapa[b.ni]; if (mapa[b.nf]) b.nf = mapa[b.nf]; }
  for (const c of M.cargas_nodais) if (mapa[c.no]) c.no = mapa[c.no];
  for (const c of M.cotas || []) for (const q of [c.a, c.b]) if (mapa[q.no]) q.no = mapa[q.no];
  M.nos = M.nos.filter(n => !mapa[n.id]);
  const vistos = new Set();
  M.barras = M.barras.filter(b => { const k = [Math.min(b.ni, b.nf), Math.max(b.ni, b.nf)].join('-'); if (b.ni === b.nf || vistos.has(k)) return false; vistos.add(k); return true; });
}
function transformarSelecao(f, copiar, vezes = 1) {
  const M = estado.M;
  const nos = mapaNos(), barras = M.barras.filter(b => CAD.selB.has(b.id)), soltos = [...CAD.selN];
  if (!copiar) {
    for (const id of nosDaSelecao()) { const n = nos[id], q = f(pNo(n), 1); n.x = arred(q[0]); n.y = arred(q[1]); n.z = arred(q[2]); }
    fundirNos(); return 0;
  }
  let criadas = 0; const novasSel = [];
  for (let k = 1; k <= vezes; k++) {
    const mapa = {};
    const novoId = id => mapa[id] ?? (mapa[id] = noEm(f(pNo(nos[id]), k), true));
    for (const b of barras) {
      const antes = M.barras.length;
      const nb = novaBarra(novoId(b.ni), novoId(b.nf), b);
      if (nb && M.barras.length > antes) {
        criadas++; novasSel.push(nb);
        for (const c of M.cargas_barras) { const l = Array.isArray(c.barra) ? c.barra : [c.barra]; if (l.includes(b.id) && !l.includes(nb)) c.barra = [...l, nb]; }
      }
    }
    for (const id of soltos) { const nid = novoId(id); const o = nos[id], n = M.nos.find(x => x.id === nid); if (o.apoio && n && !n.apoio) n.apoio = o.apoio; }
  }
  fundirNos(); return criadas;
}

// ============================================================ selecao
export function atualizarSelecao(manterCarga = false) {
  if (!manterCarga) CAD.selC = null;                    // carga selecionada no desenho (cargas_barra.js)
  const tot = CAD.selB.size + CAD.selN.size;
  estado.SEL = tot === 1 ? (CAD.selB.size ? {tipo: 'barra', id: [...CAD.selB][0]} : {tipo: 'no', id: [...CAD.selN][0]}) : null;
  $$('table.edit tr.sel').forEach(t => t.classList.remove('sel'));
  for (const id of CAD.selB) $(`#tab-barras tr[data-id="${id}"]`)?.classList.add('sel');
  for (const id of CAD.selN) $(`#tab-nos tr[data-id="${id}"]`)?.classList.add('sel');
  painelDirAuto(tot > 0);   // abre ao selecionar, fecha ao limpar a seleção
  renderSelecao(); desenhar();
}
function alternar(obj, modo) {    // modo: 'set' | 'add' | 'toggle' | 'remove'
  if (!obj) return;
  const s = obj.tipo === 'barra' ? CAD.selB : CAD.selN;
  if (modo === 'set') { CAD.selB.clear(); CAD.selN.clear(); s.add(obj.id); }
  else if (modo === 'remove') s.delete(obj.id);
  else if (modo === 'toggle' && s.has(obj.id)) s.delete(obj.id);
  else s.add(obj.id);
}
function selecionarJanela(x0, y0, x1, y1, cruzando, somar) {
  const M = estado.M;
  if (!somar) { CAD.selB.clear(); CAD.selN.clear(); }
  const xa = Math.min(x0, x1), xb = Math.max(x0, x1), ya = Math.min(y0, y1), yb = Math.max(y0, y1);
  const dentro = p => p[0] >= xa && p[0] <= xb && p[1] >= ya && p[1] <= yb;
  const nos = mapaNos(), pr = {};
  const nosEdi = nosPorEstado().edi;               // camadas ocultas/bloqueadas ficam fora da selecao
  for (const n of M.nos) { pr[n.id] = proj(pNo(n)); if (nosEdi.has(n.id) && dentro(pr[n.id])) CAD.selN.add(n.id); }
  for (const b of M.barras) {
    if (!barraEditavel(b)) continue;
    const p = pr[b.ni], q = pr[b.nf]; if (!p || !q) continue;
    const ok = cruzando ? (dentro(p) || dentro(q) || segCruzaRet(p, q, xa, ya, xb, yb)) : (dentro(p) && dentro(q));
    if (ok) CAD.selB.add(b.id);
  }
  if (CAD.selB.size) for (const id of [...CAD.selN]) if (M.barras.some(b => CAD.selB.has(b.id) && (b.ni === id || b.nf === id))) CAD.selN.delete(id);
}
function barrasNaJanela(x0, y0, x1, y1, cruzando) {   // ids das barras editáveis dentro da janela (tela)
  const M = estado.M;
  const xa = Math.min(x0, x1), xb = Math.max(x0, x1), ya = Math.min(y0, y1), yb = Math.max(y0, y1);
  const dentro = p => p[0] >= xa && p[0] <= xb && p[1] >= ya && p[1] <= yb;
  const nos = mapaNos(), ids = [];
  for (const b of M.barras) {
    if (!barraEditavel(b)) continue;
    const a = nos[b.ni], f = nos[b.nf]; if (!a || !f) continue;
    const p = proj(pNo(a)), q = proj(pNo(f));
    if (cruzando ? (dentro(p) || dentro(q) || segCruzaRet(p, q, xa, ya, xb, yb)) : (dentro(p) && dentro(q))) ids.push(b.id);
  }
  return ids;
}
function segCruzaRet(p, q, xa, ya, xb, yb) {
  const cruza = (a, b, c, d) => { const o = (p1, p2, p3) => Math.sign((p2[0] - p1[0]) * (p3[1] - p1[1]) - (p2[1] - p1[1]) * (p3[0] - p1[0]));
    return o(a, b, c) !== o(a, b, d) && o(c, d, a) !== o(c, d, b); };
  const c = [[xa, ya], [xb, ya], [xb, yb], [xa, yb]];
  return [0, 1, 2, 3].some(i => cruza(p, q, c[i], c[(i + 1) % 4]));
}

// ============================================================ comandos
const COMANDOS = {};
export function def(nomes, fabrica, desc) { const c = {fabrica, desc, nomes}; for (const n of nomes) COMANDOS[n] = c; }

function iniciarComando(nome) {
  const c = COMANDOS[nome.toUpperCase()];
  if (!c) return hist(`Comando desconhecido: "${nome}". Digite ? para a lista.`, 'er');
  cancelarComando(true);
  CAD.ultimoCmd = c.nomes[0];
  if (c.nomes[0] === 'BARRA' && typeof document !== 'undefined') {
    const md = $('#modo');
    if (md && ['aproveitamento', 'diagrama', 'deformada'].includes(md.value)) {
      md.value = 'modelo';
      md.dispatchEvent(new Event('change'));
    }
  }
  CAD.cmd = c.fabrica();
  CAD.cmd.nome = c.nomes[0];
  CAD.cmd.inicio && CAD.cmd.inicio();
  if (CAD.cmd && CAD.cmd.feito) finalizar();
  atualizarCursorTela(); desenhar();
}
function cancelarComando(silencioso) {
  if (CAD.cmd && !silencioso) hist('*Cancelado*');
  CAD.cmd = null; promptPadrao(); atualizarCursorTela(); desenhar();
}
export function finalizar() {
  const c = CAD.cmd;
  CAD.cmd = null; promptPadrao(); atualizarCursorTela();
  if (c && c.limparSel) { CAD.selB.clear(); CAD.selN.clear(); atualizarSelecao(); }   // como no AutoCAD
  desenhar();
}
function enviar(txt) {
  const t = txt.trim();
  hist($('#cmd-prompt').textContent + ' ' + t);
  if (!CAD.cmd) {
    if (!t) { if (CAD.ultimoCmd) iniciarComando(CAD.ultimoCmd); return; }
    return iniciarComando(t.split(/\s+/)[0]);
  }
  const c = CAD.cmd;
  if (!t) { c.enter ? c.enter() : finalizar(); }
  else if (c.texto && c.texto(t) !== false) { /* tratado */ }
  else if (c.requer === 'ponto' && c.ponto) { const p = lerPonto(t); if (p) c.ponto(p); else hist('Ponto inválido. Use x,y,z  @dx,dy,dz  @d<ângulo  ou um número (distância direta).', 'er'); }
  else hist('Entrada inválida.', 'er');
  if (CAD.cmd && CAD.cmd.feito) finalizar();
  desenhar();
}
// etapa generica de selecao de objetos
export function comSelecao(acao, oque = 'objetos', limparSel = true) {
  return {
    requer: 'selecao', limparSel,
    inicio() {
      if (CAD.selB.size + CAD.selN.size) { this.requer = null; acao.call(this); }
      else prompt_(`Selecione ${oque} (clique ou janela) e tecle Enter:`);
    },
    enter() {
      if (this.requer === 'selecao') {
        if (!(CAD.selB.size + CAD.selN.size)) { hist('Nada selecionado.', 'er'); return finalizar(); }
        this.requer = null; acao.call(this);
      } else (this.enterEtapa ? this.enterEtapa() : finalizar());
    },
  };
}
function pedirPontos(cmd, etapas, aoFim) {      // utilitario para comandos com N pontos
  cmd.requer = 'ponto'; cmd.pts = []; cmd.etapas = etapas; cmd.aoFim = aoFim;
  prompt_(etapas[0]);
  cmd.ponto = function (p) {
    this.pts.push(p); this.ultimo = p;
    if (this.pts.length < this.etapas.length) prompt_(this.etapas[this.pts.length]);
    else this.aoFim(this.pts);
  };
}

def(['BARRA', 'B', 'L', 'LINHA', 'LINE'], () => ({
  requer: 'ponto', ultimo: null, cadeia: [],
  inicio() { prompt_(`BARRA [perfil: ${perfilPadrao()}] — primeiro ponto:`); },
  // botao direito / Enter: com uma sequencia em andamento, so a interrompe (o proximo clique comeca
  // uma barra nova em outro lugar); sem sequencia em andamento, encerra o comando
  enter() {
    if (this.ultimo) {
      const n = this.cadeia.length - 1;
      this.ultimo = null; this.primeiro = null; this.cadeia = [];
      hist(n ? `Sequência encerrada (${n} barra${n > 1 ? 's' : ''}). Clique o início da próxima barra.` : 'Ponto inicial descartado.', 'ok');
      prompt_('BARRA — primeiro ponto da nova barra (botão direito/Enter termina o comando):');
      desenhar();
    } else finalizar();
  },
  ponto(p) {
    if (!this.ultimo) { this.ultimo = p; this.primeiro = p; this.cadeia = [p]; prompt_('Próximo ponto [Fechar/Desfazer] (botão direito: nova barra em outro lugar):'); return; }
    if (norma3(sub3(p, this.ultimo)) < TOL) return hist('Ponto coincide com o anterior.', 'er');
    salvarEstado();
    const ids = barraConectada(this.ultimo, p);
    this.ultimo = p; this.cadeia.push(p); posAlteracao();
    hist(`Barra criada: L = ${fmt(UN.L(norma3(sub3(p, this.cadeia[this.cadeia.length - 2]))), UN.dL(3))} ${UN.l}` +
      (ids.length > 1 ? ` (dividida em ${ids.length} nos nós existentes)` : ''), 'ok');
  },
  texto(t) {
    const o = t.toUpperCase();
    if ((o === 'F' || o === 'C') && this.cadeia.length > 2) { this.ponto(this.primeiro); this.feito = true; return true; }
    if ((o === 'D' || o === 'U') && this.cadeia.length > 1) { desfazerOp(); this.cadeia.pop(); this.ultimo = this.cadeia[this.cadeia.length - 1]; return true; }
    return false;
  },
}), 'desenha barras em sequência; botão direito recomeça em outro lugar, 2º botão direito termina');

def(['NO', 'N', 'NÓ', 'PONTO', 'PO'], () => ({
  requer: 'ponto', inicio() { prompt_('NÓ — clique ou digite o ponto (Enter termina):'); },
  ponto(p) { salvarEstado(); const id = noEm(p); posAlteracao(); hist(`Nó ${id} em (${p.map(v => fmt(UN.L(v), UN.dL(3))).join(', ')}) ${UN.l}`, 'ok'); },
}), 'cria nós (divide a barra se o ponto estiver sobre ela)');

def(['PAINEL', 'PN', 'PANEL'], () => ({
  requer: 'ponto', pts: [], ultimo: null,
  inicio() {
    const pre = CAD.selN.size >= 3 ? [...CAD.selN] : (nosDaSelecao().size >= 3 ? [...nosDaSelecao()] : []);
    if (pre.length >= 3) {
      criarPainel(pre);
      this.feito = true;
      return;
    }
    prompt_('PAINEL m² — clique o 1º vértice do polígono (Enter ou botão direito após 3+ pontos conclui):');
  },
  concluir() {
    if (this.pts.length < 3) {
      hist('Painel cancelado: informe pelo menos 3 vértices.', 'er');
      this.feito = true;
      return;
    }
    salvarEstado();
    const nosIds = [];
    for (const pt of this.pts) {
      const id = noEm(pt, false);
      if (!nosIds.includes(id)) nosIds.push(id);
    }
    if (nosIds.length < 3) {
      hist('Painel cancelado: vértices coincidentes (< 3 nós distintos).', 'er');
      this.feito = true;
      return;
    }
    criarPainel(nosIds);
    hist(`Painel de carga criado com ${nosIds.length} nós.`, 'ok');
    this.feito = true;
  },
  enter() { this.concluir(); },
  ponto(p) {
    if (this.pts.length >= 3 && norma3(sub3(p, this.pts[0])) < TOL) {
      this.concluir();
      return;
    }
    this.pts.push(p);
    this.ultimo = p;
    prompt_(`PAINEL m² — vértice ${this.pts.length + 1} (clique no 1º ponto ou Enter/botão direito para concluir):`);
    desenhar();
  },
  texto(t) {
    const o = t.toUpperCase();
    if ((o === 'F' || o === 'C') && this.pts.length >= 3) { this.concluir(); return true; }
    if ((o === 'D' || o === 'U') && this.pts.length > 0) {
      this.pts.pop();
      this.ultimo = this.pts.length ? this.pts[this.pts.length - 1] : null;
      desenhar();
      return true;
    }
    return false;
  },
}), 'cria painel de carga por área (m²) clicando os vértices no desenho');

def(['APAGAR', 'E', 'DEL', 'ERASE'], () => comSelecao(function () { apagarSelecao(); this.feito = true; }), 'apaga a seleção');

function cmdTransformar(copiar) {
  return () => comSelecao(function () {
    const self = this;
    pedirPontos(this, ['Ponto base (ou digite o deslocamento @dx,dy,dz):', copiar ? 'Segundo ponto (Enter termina):' : 'Segundo ponto:'], function (pts) {
      const d = sub3(pts[1], pts[0]);
      salvarEstado();
      const n = transformarSelecao(p => [p[0] + d[0], p[1] + d[1], p[2] + d[2]], copiar);
      posAlteracao(); hist(copiar ? `${n} barra(s) copiadas.` : `Movido de (${d.map(v => fmt(UN.L(v), UN.dL(3))).join(', ')}) ${UN.l}.`, 'ok');
      if (copiar) { self.pts = [pts[0]]; self.ultimo = pts[0]; prompt_('Segundo ponto (Enter termina):'); }
      else self.feito = true;
    });
    const base = this.ponto;
    this.texto = function (t) {
      if (this.pts.length === 0 && t.startsWith('@')) { const v = lerPonto(t); if (!v) return false; base.call(this, [0, 0, 0]); base.call(this, v); return true; }
      return false;
    };
    this.enterEtapa = () => finalizar();
  });
}
def(['MOVER', 'M', 'MOVE'], cmdTransformar(false), 'move a seleção (base → destino)');
def(['COPIAR', 'CO', 'CP', 'COPY'], cmdTransformar(true), 'copia a seleção (várias vezes)');

def(['ESPELHAR', 'MI', 'MIRROR'], () => comSelecao(function () {
  const self = this;
  pedirPontos(this, ['Primeiro ponto do eixo de espelho:', 'Segundo ponto do eixo:'], function (pts) {
    self.requer = 'texto'; self.eixo = pts; prompt_('Apagar os originais? [Sim/Não] <Não>:');
  });
  this.texto = function (t) {
    if (this.requer !== 'texto') return false;
    this.aplicar(t.toUpperCase().startsWith('S')); return true;
  };
  this.enterEtapa = function () { if (this.requer === 'texto') this.aplicar(false); else finalizar(); };
  this.aplicar = function (apagar) {
    const [p1, p2] = this.eixo, pl = planoAtual();
    const n = unit3(cruz3(sub3(p2, p1), EIXOS[pl.k]));
    const ref = p => { const d = dot3(sub3(p, p1), n); return [p[0] - 2 * d * n[0], p[1] - 2 * d * n[1], p[2] - 2 * d * n[2]]; };
    salvarEstado();
    if (apagar) transformarSelecao(ref, false); else transformarSelecao(ref, true);
    posAlteracao(); hist('Espelhado.', 'ok'); this.feito = true; finalizar();
  };
}), 'espelha a seleção em relação a um eixo no plano de trabalho');

def(['MATRIZ', 'MA', 'AR', 'ARRAY'], () => comSelecao(function () {
  this.requer = 'texto'; prompt_('Número de cópias:');
  this.texto = function (t) {
    if (this.n === undefined) { const n = parseInt(t); if (!(n > 0)) return false; this.n = n; prompt_('Deslocamento entre cópias (@dx,dy,dz ou dx,dy,dz):'); return true; }
    const v = lerPonto(t.startsWith('@') ? t : '@' + t); if (!v) return false;
    const d = this.ultimo ? sub3(v, this.ultimo) : v;
    salvarEstado();
    const c = transformarSelecao((p, k) => [p[0] + d[0] * k, p[1] + d[1] * k, p[2] + d[2] * k], true, this.n);
    posAlteracao(); hist(`${c} barra(s) criadas em ${this.n} cópia(s).`, 'ok'); this.feito = true; return true;
  };
}), 'cópias repetidas com deslocamento constante (ex.: pórticos a cada 5 m)');

def(['DIVIDIR', 'DIV', 'DIVIDE'], () => comSelecao(function () {
  this.requer = 'texto'; prompt_('Número de partes <2>:');
  this.enterEtapa = () => this.aplicar(2);
  this.texto = t => { const n = parseInt(t); if (!(n >= 2)) return false; this.aplicar(n); return true; };
  this.aplicar = function (n) {
    salvarEstado(); let tot = 0;
    const M = estado.M;
    for (const id of [...CAD.selB]) {
      let b = M.barras.find(x => x.id === id); if (!b) continue;
      const nos = mapaNos(), a = pNo(nos[b.ni]), f = pNo(nos[b.nf]);
      for (let i = 1; i < n; i++) {
        const t = i / n, p = [0, 1, 2].map(k => a[k] + (f[k] - a[k]) * t);
        const nid = novoNo(p); const novo = dividirBarraEm(b, nid); b = M.barras.find(x => x.id === novo); tot++;
      }
    }
    posAlteracao(); hist(`${tot} divisão(ões) feitas.`, 'ok'); this.feito = true; finalizar();
  };
}, 'barras'), 'divide barras em partes iguais');

def(['PERFIL', 'P'], () => ({
  requer: 'texto',
  inicio() { $('#cmd-input').dataset.perfis = 'lista-perfis';
    prompt_(CAD.selB.size ? `Perfil para ${CAD.selB.size} barra(s) selecionada(s):` : `Perfil para as próximas barras <${perfilPadrao()}>:`); },
  texto(t) {
    CAD.perfilAtual = t.trim();
    if (CAD.selB.size) { salvarEstado(); for (const b of estado.M.barras) if (CAD.selB.has(b.id)) b.secao = CAD.perfilAtual; posAlteracao(); }
    hist(`Perfil: ${CAD.perfilAtual}`, 'ok'); atualizarStatus(); this.feito = true; return true;
  },
}), 'define o perfil (da seleção e das próximas barras)');

def(['APOIO', 'AP'], () => comSelecao(function () {
  this.requer = 'texto'; prompt_('Apoio [Engaste/Articulado/Rolete/Livre]:');
  this.texto = function (t) {
    const m = {E: 'engaste', A: 'articulado', R: 'rolete_z', L: 'livre'}[t[0].toUpperCase()]; if (!m) return false;
    salvarEstado();
    const M = estado.M;
    const alvo = CAD.selN.size ? CAD.selN : nosDaSelecao();
    for (const n of M.nos) if (alvo.has(n.id)) { if (m === 'livre') delete n.apoio; else n.apoio = m; }
    posAlteracao(); hist(`Apoio ${m} em ${alvo.size} nó(s).`, 'ok'); this.feito = true; return true;
  };
}, 'nós'), 'define apoios nos nós selecionados');

def(['ROTULA', 'RT', 'RÓTULA'], () => comSelecao(function () {
  this.requer = 'texto'; prompt_('Rótula em [Início/Fim/Ambas/Nenhuma] <Ambas>:');
  this.aplicar = function (o) {
    salvarEstado();
    for (const b of estado.M.barras) if (CAD.selB.has(b.id)) {
      b.lib_i = (o === 'I' || o === 'A') ? 'rotula' : 'nenhuma'; b.lib_f = (o === 'F' || o === 'A') ? 'rotula' : 'nenhuma';
    }
    posAlteracao(); hist('Rótulas atualizadas.', 'ok'); this.feito = true; finalizar();
  };
  this.enterEtapa = () => this.aplicar('A');
  this.texto = t => { const o = t[0].toUpperCase(); if (!'IFAN'.includes(o)) return false; this.aplicar(o); return true; };
}, 'barras'), 'rótulas nas extremidades das barras');

def(['CARGA', 'CA'], () => comSelecao(function () {
  this.requer = 'texto'; prompt_('Caso de carga <SC>:');
  const pq = () => `Carga distribuída global qx,qy,qz (${UN.q}) <0,0,-1>:`;
  this.enterEtapa = () => { if (!this.caso) { this.caso = 'SC'; prompt_(pq()); } else this.aplicar([0, 0, -1]); };
  this.texto = function (t) {
    if (!this.caso) { this.caso = t.trim(); prompt_(pq()); return true; }
    const q = t.split(/[,;]/).map(Number); if (q.length !== 3 || q.some(v => !isFinite(v))) return false;
    this.aplicar(q); return true;
  };
  this.aplicar = function (q) {                    // q digitado na unidade da interface -> kN/m
    salvarEstado(); const ids = [...CAD.selB];
    estado.M.cargas_barras.push({caso: this.caso, barra: ids.length === 1 ? ids[0] : ids, q: q.map(UN.iQ)});
    posAlteracao(); hist(`Carga ${q.join(', ')} ${UN.q} (${this.caso}) em ${ids.length} barra(s).`, 'ok'); this.feito = true; finalizar();
  };
}, 'barras'), 'aplica carga distribuída nas barras selecionadas');

// ============================================================ ESTICAR / APARAR (limites = barras, como no AutoCAD)
function segmentosLimite(sel) {                   // sel: Set de ids, ou null = todas as barras visíveis (geometria atual)
  const nos = mapaNos();
  return estado.M.barras.filter(b => barraVisivel(b) && (!sel || sel.has(b.id)) && nos[b.ni] && nos[b.nf]).map(b => [pNo(nos[b.ni]), pNo(nos[b.nf])]);
}
function cmdLimites(nome, acao) {
  return () => ({
    requer: 'selecao', limparSel: true,
    inicio() { if (CAD.selB.size) this.fixar(); else prompt_(`${nome} — selecione as barras LIMITE e tecle Enter (Enter direto = todas as barras):`); },
    enter() { if (this.requer === 'selecao') this.fixar(); else finalizar(); },
    fixar() {
      this.segs = CAD.selB.size ? segmentosLimite(new Set(CAD.selB)) : null;   // limites escolhidos: geometria guardada agora
      hist(this.segs ? `${this.segs.length} barra(s) limite.` : 'Limites: todas as barras.');
      CAD.selB.clear(); CAD.selN.clear(); atualizarSelecao();
      this.requer = 'objeto';
      prompt_(nome === 'ESTICAR' ? 'ESTICAR — clique a barra perto da ponta que vai esticar (Enter termina):'
        : 'APARAR — clique a barra no trecho que vai ser removido (Enter termina):');
    },
    objeto(obj, x, y) {
      if (!obj) return hist('Clique sobre uma barra.', 'er');
      acao(obj, x, y, this.segs || segmentosLimite(null));
    },
  });
}
function barraEm(x, y, dmax = 9) {               // barra editável mais perto do ponto da tela (ignora nós)
  const nos = mapaNos(); let melhor = null, dmin = dmax;
  for (const b of estado.M.barras) {
    if (!barraEditavel(b)) continue;
    const a = nos[b.ni], f = nos[b.nf]; if (!a || !f) continue;
    const p = proj(pNo(a)), q = proj(pNo(f)), vx = q[0] - p[0], vy = q[1] - p[1], L2 = vx * vx + vy * vy || 1;
    const t = Math.max(0, Math.min(1, ((x - p[0]) * vx + (y - p[1]) * vy) / L2));
    const d = Math.hypot(p[0] + t * vx - x, p[1] + t * vy - y);
    if (d < dmin) { dmin = d; melhor = {id: b.id, t}; }
  }
  return melhor;
}
function deslocarTrechos(bid, dL) {               // a ponta inicial andou dL: trechos medidos do nó inicial acompanham
  const M = estado.M;
  const so = c => c.barra === bid || (Array.isArray(c.barra) && c.barra.length === 1 && c.barra[0] === bid);
  for (const c of M.cargas_barras) if (so(c)) { if (c.a !== undefined) c.a = Math.max(0, c.a + dL); if (c.b !== undefined) c.b = Math.max(0, c.b + dL); }
  for (const c of M.cargas_pontuais || []) if (c.barra === bid) c.a = Math.max(0, (c.a || 0) + dL);
}
function esticarBarra(obj, x, y, segs) {
  const M = estado.M;
  const b = M.barras.find(v => v.id === obj.id), nos = mapaNos();
  const A = pNo(nos[b.ni]), F = pNo(nos[b.nf]), pa = proj(A), pf = proj(F);
  const fim = Math.hypot(pf[0] - x, pf[1] - y) <= Math.hypot(pa[0] - x, pa[1] - y) ? 'nf' : 'ni';
  const P0 = fim === 'nf' ? A : F, P1 = fim === 'nf' ? F : A, L0 = norma3(sub3(P1, P0));
  let alvo = null;
  for (const [s1, s2] of segs) {
    const r = intersecaoSeg(P0, P1, s1, s2);
    if (!r || r.d > TOL_INT || r.t < -1e-6 || r.t > 1 + 1e-6 || r.s <= 1 + 1e-6) continue;   // tem de cruzar o limite além da ponta
    if (!alvo || r.s < alvo.s) alvo = r;
  }
  if (!alvo) return hist(`Barra ${b.id}: nenhum limite à frente desta ponta (o limite precisa cruzar o prolongamento da barra).`, 'er');
  salvarEstado();
  const nid = b[fim], dest = alvo.p.map(arred), no = nos[nid], dL = L0 * (alvo.s - 1);
  const usos = M.barras.filter(v => v.ni === nid || v.nf === nid).length;
  const preso = usos > 1 || apoioVet(no.apoio).some(v => v) || M.cargas_nodais.some(c => c.no === nid);
  if (!preso) {                                    // ponta solta: a própria barra cresce
    const ex = acharNo(dest);
    if (ex) { b[fim] = ex.id; M.nos = M.nos.filter(n => n.id !== nid); congelarCotas(nos); }
    else { no.x = dest[0]; no.y = dest[1]; no.z = dest[2]; conectarNo(nid); }
    if (fim === 'ni') deslocarTrechos(b.id, dL);
    hist(`Barra ${b.id} esticada: L = ${fmt(UN.L(L0), UN.dL(3))} → ${fmt(UN.L(L0 + dL), UN.dL(3))} ${UN.l}`, 'ok');
  } else {                                         // ponta ligada a outras barras/apoio: cria o prolongamento
    const n2 = noEm(dest);
    const nb = fim === 'nf' ? novaBarra(nid, n2, b) : novaBarra(n2, nid, b);
    const nova = M.barras.find(v => v.id === nb);
    if (nova) {
      if (fim === 'nf') { nova.lib_i = 'nenhuma'; nova.lib_f = 'nenhuma'; } else { nova.lib_f = 'nenhuma'; nova.lib_i = 'nenhuma'; }
      for (const c of M.cargas_barras) {           // carga uniforme da barra inteira continua no prolongamento
        const l = Array.isArray(c.barra) ? c.barra : [c.barra];
        if (l.includes(b.id) && c.a === undefined && c.b === undefined && !l.includes(nb)) c.barra = [...l, nb];
      }
    }
    hist(`Barra ${b.id}: prolongamento criado (barra ${nb}, L = ${fmt(UN.L(dL), UN.dL(3))} ${UN.l}) — a ponta estava ligada a outras barras.`, 'ok');
  }
  posAlteracao();
}
function apararBarra(obj, x, y, segs) {
  const M = estado.M;
  const b = M.barras.find(v => v.id === obj.id), nos = mapaNos();
  const A = pNo(nos[b.ni]), F = pNo(nos[b.nf]);
  const tc = obj.t ?? 0.5;                         // onde foi o clique ao longo da barra (0 = nó inicial)
  const cortes = [];
  for (const [s1, s2] of segs) {
    const r = intersecaoSeg(A, F, s1, s2);
    if (!r || r.d > TOL_INT || r.t < -1e-6 || r.t > 1 + 1e-6 || r.s <= 1e-6 || r.s >= 1 - 1e-6) continue;
    cortes.push(r.s);
  }
  if (!cortes.length) return hist(`Barra ${b.id}: nenhum limite cruza esta barra.`, 'er');
  const antes = cortes.filter(s => s < tc), depois = cortes.filter(s => s > tc);
  const lo = antes.length ? Math.max(...antes) : null, hi = depois.length ? Math.min(...depois) : null;
  salvarEstado();
  const ponto = s => [0, 1, 2].map(i => arred(A[i] + s * (F[i] - A[i])));
  const noCorte = s => { const id = noEm(ponto(s)); conectarNo(id); return id; };
  const ni0 = b.ni, nf0 = b.nf;
  const nLo = lo === null ? ni0 : noCorte(lo), nHi = hi === null ? nf0 : noCorte(hi);
  const tr = M.barras.find(v => (v.ni === nLo && v.nf === nHi) || (v.ni === nHi && v.nf === nLo));
  if (!tr) { posAlteracao(); return hist('Não foi possível achar o trecho a remover.', 'er'); }
  removerBarras(new Set([tr.id]));
  posAlteracao();
  hist(`Barra ${b.id} aparada: trecho de ${fmt(UN.L(norma3(sub3(F, A)) * ((hi ?? 1) - (lo ?? 0))), UN.dL(3))} ${UN.l} removido.`, 'ok');
}
def(['ESTICAR', 'EX', 'ES', 'EXTEND'], cmdLimites('ESTICAR', esticarBarra), 'estica barras até as barras limite (Enter direto = todas são limite)');
def(['APARAR', 'TR', 'APA', 'TRIM'], cmdLimites('APARAR', apararBarra), 'apara barras nas barras limite (Enter direto = todas são limite)');

// ============================================================ COTA: cotas que ficam salvas no modelo (M.cotas)
// {a: {no?, p}, b: {no?, p}, d: [dx,dy,dz]} — se o ponto era um nó a cota acompanha o nó; d = afastamento da linha de cota
def(['COTA', 'CT', 'COT', 'DIM'], () => {
  const c = {};
  const ref = p => { const n = acharNo(p); return n ? {no: n.id, p: p.slice()} : {p: p.slice()}; };
  const novo = () => pedirPontos(c, ['COTA — primeiro ponto (D desfaz a última · L apaga todas · Enter termina):', 'Segundo ponto:', 'Posição da linha de cota:'], function (pts) {
    const M = estado.M;
    const [p1, p2, p3] = pts, v = sub3(p2, p1), L2 = dot3(v, v);
    this.ultimo = null;
    if (L2 < 1e-12) { hist('Pontos coincidentes.', 'er'); return novo(); }
    const w = sub3(p3, p1), k = dot3(w, v) / L2, d = [0, 1, 2].map(i => arred(w[i] - k * v[i]));
    salvarEstado(); (M.cotas = M.cotas || []).push({a: ref(p1), b: ref(p2), d});
    alterado(); hist(`Cota: ${fmt(UN.L(Math.sqrt(L2)), UN.dL(3))} ${UN.l}`, 'ok');
    novo();
  });
  c.inicio = () => { $('#ver-cotas').checked = true; novo(); };
  c.texto = t => {
    const M = estado.M;
    if (/^L$/i.test(t)) { if ((M.cotas || []).length) { salvarEstado(); M.cotas = []; alterado(); } c.pts = []; c.ultimo = null; prompt_(c.etapas[0]); hist('Cotas apagadas.'); return true; }
    if (/^D$/i.test(t)) { if ((M.cotas || []).length) { salvarEstado(); M.cotas.pop(); alterado(); hist('Última cota apagada.'); } c.pts = []; c.ultimo = null; prompt_(c.etapas[0]); return true; }
    return false;
  };
  return c;
}, 'cota alinhada entre 2 pontos (fica salva no modelo; D desfaz, L apaga todas)');
function posCota(r, nos) { const n = r.no != null && nos[r.no]; return n ? pNo(n) : r.p; }
function congelarCotas(nosAntes, m = estado.M) {                // nó da cota sumiu: a cota fica no último lugar dele
  const ids = new Set((m.nos || []).map(n => n.id));
  for (const c of m.cotas || []) for (const r of [c.a, c.b]) if (r.no != null && !ids.has(r.no)) { const n = nosAntes[r.no]; if (n) r.p = pNo(n); delete r.no; }
}

// ============================================================ arrastar nó (quadradinhos azuis = nós da seleção)
function gripEm(x, y) {
  if (!estado.M || !(CAD.selB.size + CAD.selN.size)) return null;
  const nos = mapaNos(); let melhor = null, dmin = 7;
  for (const id of nosDaSelecao()) { const n = nos[id]; if (!n) continue; const p = proj(pNo(n)), d = Math.hypot(p[0] - x, p[1] - y); if (d < dmin) { dmin = d; melhor = id; } }
  return melhor;
}
function moverNo(nid, p) {
  const M = estado.M;
  const n = M.nos.find(v => v.id === nid); n.x = arred(p[0]); n.y = arred(p[1]); n.z = arred(p[2]);
  const outro = M.nos.find(v => v.id !== nid && Math.abs(v.x - n.x) < TOL && Math.abs(v.y - n.y) < TOL && Math.abs(v.z - n.z) < TOL);
  if (outro) {                                     // caiu sobre outro nó: funde (mantém o apoio de qualquer um dos dois)
    if (n.apoio && !outro.apoio) outro.apoio = n.apoio; else if (outro.apoio && !n.apoio) n.apoio = outro.apoio;
    fundirNos(); return 'fundido';
  }
  return conectarNo(nid) ? 'ligado' : '';
}
function iniciarArrasto(nid) {
  cancelarComando(true);
  const orig = pNo(mapaNos()[nid]);
  CAD.cmd = {
    nome: 'ARRASTAR', requer: 'ponto', ultimo: orig, ignorarNo: nid, arrasto: true, soltarPendente: true,
    ponto(p) {
      this.feito = true;
      if (norma3(sub3(p, orig)) < TOL) return;
      salvarEstado(); const r = moverNo(nid, p);
      const vivos = new Set(estado.M.nos.map(n => n.id)); for (const id of [...CAD.selN]) if (!vivos.has(id)) CAD.selN.delete(id);
      posAlteracao();
      hist(`Nó ${nid} movido para (${p.map(v => fmt(UN.L(v), UN.dL(3))).join(', ')}) ${UN.l}` + (r === 'fundido' ? ' — fundido com o nó existente' : r === 'ligado' ? ' — ligado à barra' : ''), 'ok');
    },
  };
  prompt_(`Nó ${nid}: arraste e solte, ou clique o novo ponto / digite @dx,dy,dz (Esc cancela):`);
  atualizarCursorTela();
}

// ============================================================ escolher barras para o campo "barra(s)" das cargas
CAD.escolha = null;                               // {el, obj, cfg: {multi, lista}, ids: Set, orig}
const fmtBarras = v => v == null ? '' : (Array.isArray(v) ? v.join(',') : String(v));
CAD.iniciarEscolha = function (el, obj, cfg) {
  if (CAD.escolha && CAD.escolha.el === el) return;
  if (CAD.escolha) confirmarEscolha();
  cancelarComando(true);
  const atual = obj.barra == null ? [] : (Array.isArray(obj.barra) ? obj.barra : [obj.barra]);
  const E = CAD.escolha = {el, obj, cfg, ids: new Set(atual), orig: JSON.stringify(obj.barra ?? null)};
  el.classList.add('escolhendo');
  el.onkeydown = ev => {
    if (ev.key === 'Enter') { ev.preventDefault(); confirmarEscolha(); el.blur(); }
    else if (ev.key === 'Escape') { ev.preventDefault(); ev.stopPropagation(); cancelarEscolha(); el.blur(); }
  };
  el.oninput = () => {
    const ids = el.value.split(/[,; ]+/).filter(Boolean).map(Number), existe = new Set(estado.M.barras.map(b => b.id));
    E.ids = new Set(ids.filter(i => existe.has(i))); desenhar();
  };
  el.onblur = () => { if (CAD.escolha === E) confirmarEscolha(); };
  prompt_(cfg.multi ? 'Barras da carga: clique ou janela no desenho (clicar de novo / Shift tira) — Enter confirma, Esc cancela:'
    : 'Barra da força: clique a barra no desenho — Enter confirma, Esc cancela:');
  desenhar();
};
function escolherBarras(ids, modo) {
  const E = CAD.escolha; if (!E || !ids.length) return;
  if (!E.cfg.multi) { E.ids = new Set([ids[0]]); E.el.value = ids[0]; confirmarEscolha(); E.el.blur(); return; }
  for (const id of ids) {
    if (modo === 'remove') E.ids.delete(id);
    else if (modo === 'toggle' && E.ids.has(id)) E.ids.delete(id);
    else E.ids.add(id);
  }
  E.el.value = [...E.ids].join(','); desenhar();
}
function confirmarEscolha() {
  const M = estado.M;
  const E = CAD.escolha; if (!E) return; CAD.escolha = null;
  E.el.classList.remove('escolhendo'); promptPadrao();
  const ids = [...E.ids], lista = M[E.cfg.lista] || [];
  if (!ids.length) {
    if (E.orig === 'null' || E.orig === '[]') {      // linha nova sem barra: some
      const i = lista.indexOf(E.obj); if (i >= 0) lista.splice(i, 1);
      hist('Nenhuma barra escolhida — linha de carga removida.', 'er');
      setTimeout(() => { renderCargas(); alterado(); }, 0);
    } else { E.el.value = fmtBarras(E.obj.barra); hist('Nenhuma barra escolhida — mantidas as anteriores.', 'er'); }
    desenhar(); return;
  }
  const novo = E.cfg.multi ? (ids.length === 1 ? ids[0] : ids) : ids[0];
  E.el.value = ids.join(',');
  if (JSON.stringify(novo) !== E.orig) { salvarEstado(); E.obj.barra = novo; }
  $('#ver-cargas').checked = true;
  alterado(false);
  const sc = $('#caso-cargas');                    // mostra o caso desta carga (se não estiver em "todos")
  if (sc.value !== '__todos__' && sc.value !== E.obj.caso && [...sc.options].some(o => o.value === E.obj.caso)) sc.value = E.obj.caso;
  desenhar();
  hist(`Carga (${E.obj.caso}) em ${ids.length} barra(s): ${ids.join(', ')}`, 'ok');
}
function cancelarEscolha() {
  const M = estado.M;
  const E = CAD.escolha; if (!E) return; CAD.escolha = null;
  E.el.classList.remove('escolhendo'); promptPadrao(); E.el.value = fmtBarras(E.obj.barra);
  if (E.orig === 'null' || E.orig === '[]') { const l = M[E.cfg.lista] || [], i = l.indexOf(E.obj); if (i >= 0) l.splice(i, 1); setTimeout(() => { renderCargas(); alterado(); }, 0); }
  hist('*Cancelado*'); desenhar();
}

def(['CAMADA', 'CM', 'LAYER', 'LA'], () => ({
  requer: 'texto',
  inicio() {
    $('#cmd-input').setAttribute('list', 'lista-camadas-cmd');
    let dl = document.getElementById('lista-camadas-cmd');
    if (!dl) { dl = document.createElement('datalist'); dl.id = 'lista-camadas-cmd'; document.body.appendChild(dl); }
    dl.innerHTML = camadas().map(c => `<option value="${esc(c.nome)}">`).join('');
    prompt_(CAD.selB.size ? `Mover ${CAD.selB.size} barra(s) para a camada (nome; nova é criada):`
      : `Camada atual <${estado.M.camada_atual}> (nome; nova é criada) [Ocultar/Mostrar nome | O * / M * = todas]:`);
  },
  texto(t) {
    const M = estado.M;
    const s = t.trim(); if (!s) return false;
    const m = /^(ocultar|o|mostrar|m)\s+(.+)$/i.exec(s);
    if (m && !CAD.selB.size) {
      if (/^(\*|todas)$/i.test(m[2].trim())) {               // O * / M * : todas as camadas
        const vis = /^m/i.test(m[1]);
        if (vis) { camadas().forEach(c => c.visivel = true); aposMudarCamadas(); } else ocultarTodasCamadas();
        hist(`Todas as camadas ${vis ? 'visíveis' : 'ocultas'}.`, 'ok'); this.feito = true; return true;
      }
      const c = camadas().find(x => x.nome.toLowerCase() === m[2].trim().toLowerCase()); if (!c) { hist(`Camada "${m[2]}" não existe.`, 'er'); return true; }
      c.visivel = /^m/i.test(m[1]); aposMudarCamadas(); hist(`Camada ${c.nome} ${c.visivel ? 'visível' : 'oculta'}.`, 'ok'); this.feito = true; return true;
    }
    if (CAD.selB.size) {
      salvarEstado(); const n = moverParaCamada(new Set(CAD.selB), s);
      aposMudarCamadas(); hist(`${n} barra(s) movida(s) para a camada ${infoCamada(s).nome}.`, 'ok');
    } else {
      const c = criarCamada(s); M.camada_atual = c.nome; aposMudarCamadas(false);
      hist(`Camada atual: ${c.nome} — as barras novas entram nela.`, 'ok');
    }
    this.feito = true; return true;
  },
  enter() { finalizar(); },
}), 'camadas: com seleção move as barras; sem seleção define a camada atual (O/M nome oculta/mostra; O * / M * = todas)');

def(['PLANO', 'PL', 'UCS'], () => ({
  requer: 'texto',
  inicio() { prompt_(`Plano de trabalho [XZ/XY/YZ/Auto] <${CAD.plano.modo}>:`); },
  enter() { finalizar(); },
  texto(t) {
    const o = t.toUpperCase();
    if (this.etapa === 'nivel') {
      const v = lerPonto(t); const n = v ? v[PLANOS[CAD.plano.modo].k] : UN.iL(parseFloat(t));
      if (!isFinite(n)) return false; CAD.plano.nivel = n; hist(`Plano ${CAD.plano.modo} no nível ${n}.`, 'ok'); atualizarStatus(); this.feito = true; return true;
    }
    if (o === 'AUTO' || o === 'A') { CAD.plano = {modo: 'auto', nivel: null}; atualizarStatus(); this.feito = true; return true; }
    if (!PLANOS[o]) return false;
    CAD.plano.modo = o; this.etapa = 'nivel'; this.requer = 'ponto';
    prompt_(`Nível do plano ${o} (coordenada ${'XYZ'[PLANOS[o].k]}) ou clique um ponto <${CAD.plano.nivel ?? 0}>:`);
    this.ponto = p => { CAD.plano.nivel = p[PLANOS[o].k]; atualizarStatus(); this.feito = true; };
    this.enter = () => { if (CAD.plano.nivel === null) CAD.plano.nivel = 0; atualizarStatus(); finalizar(); };
    atualizarStatus(); return true;
  },
}), 'define o plano de trabalho (onde os cliques caem)');

def(['GRADE', 'GR', 'GRID'], () => ({
  requer: 'texto', inicio() { prompt_(`Espaçamento da grade (${UN.l}) [Lig/Desl] <${vUN(UN.L(CAD.esp))}>:`); },
  texto(t) {
    const o = t.toUpperCase();
    if (o.startsWith('L')) CAD.grade = true; else if (o.startsWith('D')) CAD.grade = false;
    else { const v = parseFloat(t); if (!(v > 0)) return false; CAD.esp = UN.iL(v); CAD.grade = true; }
    atualizarStatus(); this.feito = true; return true;
  },
}), 'grade de referência no plano de trabalho');
for (const [nomes, chave, d] of [[['ORTO', 'OR', 'ORTHO'], 'orto', 'F8'], [['OSNAP', 'OS'], 'osnap', 'F3'], [['PASSO', 'SN', 'SNAP'], 'passo', 'F9']])
  def(nomes, () => ({inicio() { alternarModo(chave); this.feito = true; }}), `liga/desliga (${d})`);
def(['ZOOM', 'Z'], () => ({requer: 'texto', inicio() { prompt_('ZOOM [Extensão] <Extensão>:'); }, enter() { ajustar(); finalizar(); }, texto() { ajustar(); this.feito = true; return true; }}), 'Z + Enter enquadra o modelo');
def(['DESFAZER', 'U', 'UNDO'], () => ({inicio() { desfazerOp(); this.feito = true; }}), 'desfaz (Ctrl+Z)');
def(['REFAZER', 'RE', 'REDO'], () => ({inicio() { refazerOp(); this.feito = true; }}), 'refaz (Ctrl+Y)');
// DIST: mede várias distâncias seguidas; cada medida fica desenhada como cota até Esc (sem comando) ou novo DIST
def(['DIST', 'DI', 'MEDIR', 'ME'], () => {
  const c = {};
  const novo = () => pedirPontos(c, ['DIST — primeiro ponto (L limpa as cotas · Enter termina):', 'Segundo ponto:'], function (pts) {
    const d = sub3(pts[1], pts[0]);
    const l = v => fmt(UN.L(v), UN.dL(4));
    CAD.medidas.push([pts[0], pts[1]]);
    hist(`Distância = ${l(norma3(d))} ${UN.l}   ΔX = ${l(d[0])}  ΔY = ${l(d[1])}  ΔZ = ${l(d[2])}   (horizontal XY = ${l(Math.hypot(d[0], d[1]))})`, 'ok');
    this.ultimo = null; novo();
  });
  c.inicio = () => { CAD.medidas = []; novo(); };
  c.texto = t => { if (/^L(IMPAR)?$/i.test(t)) { CAD.medidas = []; c.pts = []; c.ultimo = null; prompt_(c.etapas[0]); hist('Cotas apagadas.'); return true; } return false; };
  return c;
}, 'mede distâncias (cotas ficam na tela; Esc apaga)');
def(['LISTA', 'LI', 'LIST'], () => comSelecao(function () {
  const M = estado.M, nos = mapaNos();
  for (const b of M.barras) if (CAD.selB.has(b.id)) {
    const a = nos[b.ni], f = nos[b.nf]; hist(`Barra ${b.id}: nós ${b.ni}→${b.nf}  L=${fmt(UN.L(norma3(sub3(pNo(f), pNo(a)))), UN.dL(3))} ${UN.l}  ${b.secao}`);
  }
  for (const id of CAD.selN) { const n = nos[id]; hist(`Nó ${id}: (${[n.x, n.y, n.z].map(v => fmt(UN.L(v), UN.dL(3))).join(', ')}) ${UN.l}  apoio: ${apoioNome(n.apoio)}`); }
  this.feito = true;
}, 'objetos', false), 'informações da seleção');
def(['TODOS', 'ALL'], () => ({inicio() { estado.M.barras.filter(barraEditavel).forEach(b => CAD.selB.add(b.id)); atualizarSelecao(); this.feito = true; }}), 'seleciona tudo (Ctrl+A)');
def(['AJUDA', '?', 'HELP'], () => ({inicio() {
  const vistos = new Set();
  const linhas = Object.values(COMANDOS).filter(c => !vistos.has(c) && vistos.add(c)).map(c => `${c.nomes.slice(0, 3).join('/').padEnd(22)} ${c.desc}`);
  modal('Comandos e entrada de coordenadas', `<pre style="font-size:12px;white-space:pre-wrap">${esc(linhas.join('\n'))}

PONTOS (digite quando pedir um ponto):
  x,y,z          absoluto (decimal com PONTO: 2.5,0,3)
  u,v            no plano de trabalho (XZ: x,z · XY: x,y · YZ: y,z)
  @dx,dy,dz      relativo ao último ponto       @du,dv  relativo no plano
  @d&lt;ângulo      polar no plano (graus, anti-horário a partir do 1º eixo)
  d              distância direta na direção do mouse (use com ORTO)

MOUSE: esquerdo = pontos / seleção · arrastar esquerdo = janela (→ dentro, ← cruzando)
       Shift+clique = remove da seleção · botão direito = Enter (sobre nó/barra = menu rápido) · arrastar direito = girar
       quadradinho azul (nós da seleção): arrastar = move o nó (snap, ORTO; solto sobre nó funde, sobre barra liga)
       CARGAS: clique no campo barra(s) da tabela e depois clique/janela nas barras; Enter confirma, Esc cancela
       SNAPS: □ nó · △ meio · ⊗ interseção · ✕ sobre barra
       [ e ] = girar perfil das barras selecionadas −90°/+90°
       arrastar meio = mover vista · roda = zoom
TECLAS: Enter/Espaço = confirmar ou repetir último comando · Esc = cancelar
        F3 OSNAP · F7 GRADE · F8 ORTO · F9 PASSO · Del apaga · Ctrl+Z/Y · F5 calcula</pre>`, null);
  this.feito = true;
}}), 'esta ajuda');

// ============================================================ status / modos
function alternarModo(chave) { CAD[chave] = !CAD[chave]; hist(`${chave.toUpperCase()} ${CAD[chave] ? 'ligado' : 'desligado'}`); atualizarStatus(); desenhar(); }
function atualizarStatus() {
  $$('#cad-status [data-t]').forEach(b => {
    const on = !!CAD[b.dataset.t];
    b.classList.toggle('on', on);
    b.setAttribute('aria-pressed', String(on));
  });
  if (!estado.M) return;
  const pl = planoAtual();
  const matLbl = CAD.materialAtual ? ` · ${CAD.materialAtual}` : '';
  $('#cad-plano').textContent = `plano ${pl.nome}${CAD.plano.modo === 'auto' ? ' (auto)' : ''} · ${'XYZ'[pl.k]} = ${fmt(UN.L(pl.nivel), UN.dL(3))} ${UN.l} · grade ${vUN(UN.L(CAD.esp))} ${UN.l} · ${perfilPadrao()}${matLbl}`;
}
CAD.atualizarStatus = atualizarStatus;
CAD.desenharEixos = () => { if (estado.M) desenharEixos(planoAtual(), CAD.plano.modo !== 'auto'); };
function atualizarCursorTela() { getTela()?.classList.toggle('ponto', !!(CAD.cmd && CAD.cmd.requer === 'ponto')); }

// ============================================================ desenho (chamado por desenhar())
CAD.desenharGrade = function () {
  const M = estado.M, ctx = getCtx();
  if (!CAD.grade || !M) return;
  const pl = planoAtual(), D = unit3(dirVista());
  if (Math.abs(D[pl.k]) < 0.15) return;                         // plano quase de perfil
  const cx = caixaModelo(), e = CAD.esp;
  let u0 = Math.floor((cx.min[pl.u] - 3 * e) / e) * e, u1 = Math.ceil((cx.max[pl.u] + 3 * e) / e) * e;
  let v0 = Math.floor((cx.min[pl.v] - 3 * e) / e) * e, v1 = Math.ceil((cx.max[pl.v] + 3 * e) / e) * e;
  if (!M.nos.length) { u0 = v0 = -10 * e; u1 = v1 = 10 * e; }
  const nu = Math.round((u1 - u0) / e), nv = Math.round((v1 - v0) / e);
  const passo = Math.max(1, Math.ceil(Math.max(nu, nv) / 120));
  const P = (u, v) => { const p = [0, 0, 0]; p[pl.u] = u; p[pl.v] = v; p[pl.k] = pl.nivel; return proj(p); };
  ctx.lineWidth = 1;
  for (let i = 0; i <= nu; i += passo) {
    const u = u0 + i * e; ctx.strokeStyle = Math.abs(u) < 1e-9 ? 'rgba(209,73,91,.35)' : (Math.round(u / e) % 5 === 0 ? 'rgba(16,24,40,.10)' : 'rgba(16,24,40,.05)');
    const a = P(u, v0), b = P(u, v1); ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke();
  }
  for (let j = 0; j <= nv; j += passo) {
    const v = v0 + j * e; ctx.strokeStyle = Math.abs(v) < 1e-9 ? 'rgba(47,111,214,.35)' : (Math.round(v / e) % 5 === 0 ? 'rgba(16,24,40,.10)' : 'rgba(16,24,40,.05)');
    const a = P(u0, v), b = P(u1, v); ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke();
  }
};
CAD.desenharSobreposicao = function () {
  for (const fn of hooks.preSobreposicao) fn();
  const M = estado.M, ctx = getCtx();
  const c = CAD.cmd, cur = CAD.cursor, nosM = mapaNos();
  // cotas salvas no modelo (comando COTA)
  if ($('#ver-cotas')?.checked) for (const ct of M.cotas || []) {
    const A = posCota(ct.a, nosM), B = posCota(ct.b, nosM); if (!A || !B) continue;
    const d = ct.d || [0, 0, 0], A2 = [0, 1, 2].map(i => A[i] + d[i]), B2 = [0, 1, 2].map(i => B[i] + d[i]);
    const pa = proj(A), pb = proj(B), qa = proj(A2), qb = proj(B2), cor = '#6941c6';
    let ox = qa[0] - pa[0], oy = qa[1] - pa[1], on = Math.hypot(ox, oy);
    if (on < 1) { const dx = qb[0] - qa[0], dy = qb[1] - qa[1], n = Math.hypot(dx, dy) || 1; ox = -dy / n; oy = dx / n; on = 0; } else { ox /= on; oy /= on; }
    if (on >= 1) for (const [p, q] of [[pa, qa], [pb, qb]]) linha([p[0] + ox * 3, p[1] + oy * 3], [q[0] + ox * 5, q[1] + oy * 5], cor, 1);
    linha(qa, qb, cor, 1.3);
    for (const q of [qa, qb]) linha([q[0] - 5, q[1] + 5], [q[0] + 5, q[1] - 5], cor, 1.6);   // traço de cota (45°)
    texto(`${fmt(UN.L(norma3(sub3(B, A))), UN.dL(2))}`, [(qa[0] + qb[0]) / 2 + ox * 9, (qa[1] + qb[1]) / 2 + oy * 9 + 4], cor, 'center', 12);
  }
  // barras escolhidas para o campo "barra(s)" de uma carga
  if (CAD.escolha) {
    for (const b of M.barras) if (CAD.escolha.ids.has(b.id)) { const a = nosM[b.ni], f = nosM[b.nf]; if (a && f) linha(proj(pNo(a)), proj(pNo(f)), 'rgba(247,144,9,.75)', 6); }
    const h = CAD.xy && barraEm(CAD.xy[0], CAD.xy[1]);
    if (h) { const b = M.barras.find(v => v.id === h.id), a = nosM[b.ni], f = nosM[b.nf]; linha(proj(pNo(a)), proj(pNo(f)), 'rgba(247,144,9,.35)', 9); }
  }
  // barra sob o cursor nos comandos ESTICAR/APARAR
  if (c && c.requer === 'objeto' && CAD.xy) {
    const h = barraEm(CAD.xy[0], CAD.xy[1]);
    if (h) { const b = M.barras.find(v => v.id === h.id), a = nosM[b.ni], f = nosM[b.nf]; linha(proj(pNo(a)), proj(pNo(f)), 'rgba(209,73,91,.45)', 7); }
  }
  // quadradinhos (grips) nos nós da seleção: arrastar = mover o nó
  if ((!c || c.arrasto) && !CAD.escolha && (CAD.selB.size + CAD.selN.size)) {
    ctx.setLineDash([]); ctx.fillStyle = '#2f6fd6'; ctx.strokeStyle = '#fff'; ctx.lineWidth = 1;
    for (const id of nosDaSelecao()) { const n = nosM[id]; if (!n || (c && c.ignorarNo === id)) continue; const p = proj(pNo(n)); ctx.fillRect(p[0] - 4, p[1] - 4, 8, 8); ctx.strokeRect(p[0] - 4, p[1] - 4, 8, 8); }
  }
  // prévia do nó arrastado
  if (c && c.arrasto && cur) {
    for (const b of M.barras) {
      const o = b.ni === c.ignorarNo ? b.nf : b.nf === c.ignorarNo ? b.ni : null; if (o == null || !nosM[o]) continue;
      linha(proj(pNo(nosM[o])), proj(cur.p), 'rgba(47,111,214,.8)', 2, [6, 4]);
    }
    const p = proj(cur.p); ctx.fillStyle = '#d1495b'; ctx.fillRect(p[0] - 4, p[1] - 4, 8, 8);
  }
  // cotas do DIST
  for (const [a, b] of CAD.medidas) {
    const pa = proj(a), pb = proj(b), cor = '#0e7490';
    const dx = pb[0] - pa[0], dy = pb[1] - pa[1], n = Math.hypot(dx, dy) || 1, px = -dy / n * 6, py = dx / n * 6;
    linha(pa, pb, cor, 1.6);
    for (const p of [pa, pb]) linha([p[0] - px, p[1] - py], [p[0] + px, p[1] + py], cor, 1.6);
    texto(`${fmt(UN.L(norma3(sub3(b, a))), UN.dL(3))} ${UN.l}`, [(pa[0] + pb[0]) / 2 + px * 2, (pa[1] + pb[1]) / 2 + py * 2 + 4], cor, 'center', 12);
  }
  $('#btn-medir')?.classList.toggle('on', !!(c && c.nome === 'DIST'));
  // previa de mover/copiar/espelhar
  if (c && cur && c.pts && c.pts.length && ['MOVER', 'COPIAR', 'ESPELHAR'].includes(c.nome) && c.requer === 'ponto') {
    const nos = mapaNos();
    let f;
    if (c.nome === 'ESPELHAR') {
      const n = unit3(cruz3(sub3(cur.p, c.pts[0]), EIXOS[planoAtual().k]));
      if (norma3(sub3(cur.p, c.pts[0])) > 1e-9) f = p => { const d = dot3(sub3(p, c.pts[0]), n); return [p[0] - 2 * d * n[0], p[1] - 2 * d * n[1], p[2] - 2 * d * n[2]]; };
    } else { const d = sub3(cur.p, c.pts[0]); f = p => [p[0] + d[0], p[1] + d[1], p[2] + d[2]]; }
    if (f) for (const b of M.barras) if (CAD.selB.has(b.id)) linha(proj(f(pNo(nos[b.ni]))), proj(f(pNo(nos[b.nf]))), 'rgba(47,111,214,.6)', 2, [6, 4]);
  }
  if (c && c.nome === 'PAINEL' && c.pts && c.pts.length) {
    const poly = c.pts.map(pt => proj(pt));
    if (cur) poly.push(proj(cur.p));
    ctx.save();
    ctx.beginPath();
    poly.forEach((q, i) => i ? ctx.lineTo(q[0], q[1]) : ctx.moveTo(q[0], q[1]));
    if (poly.length >= 3) ctx.closePath();
    ctx.fillStyle = 'rgba(122,90,248,.14)';
    if (poly.length >= 3) ctx.fill();
    ctx.setLineDash([6, 4]);
    ctx.strokeStyle = '#7a5af8';
    ctx.lineWidth = 1.8;
    ctx.stroke();
    ctx.restore();
    for (const q of c.pts.map(pt => proj(pt))) {
      ctx.fillStyle = '#7a5af8';
      ctx.beginPath(); ctx.arc(q[0], q[1], 3.5, 0, 7); ctx.fill();
    }
  }
  if (c && cur && c.ultimo && !c.arrasto && c.nome !== 'PAINEL') linha(proj(c.ultimo), proj(cur.p), '#2f6fd6', 1.6, c.nome === 'BARRA' ? null : [5, 4]);
  if (cur) {
    const p = proj(cur.p);
    ctx.strokeStyle = '#e8590c'; ctx.lineWidth = 1.8; ctx.setLineDash([]);
    if (cur.tipo === 'nó') ctx.strokeRect(p[0] - 6, p[1] - 6, 12, 12);
    else if (cur.tipo === 'meio') { ctx.beginPath(); ctx.moveTo(p[0], p[1] - 7); ctx.lineTo(p[0] - 7, p[1] + 6); ctx.lineTo(p[0] + 7, p[1] + 6); ctx.closePath(); ctx.stroke(); }
    else if (cur.tipo === 'interseção' || cur.tipo.startsWith('eixos')) { ctx.beginPath(); ctx.moveTo(p[0] - 7, p[1] - 7); ctx.lineTo(p[0] + 7, p[1] + 7); ctx.moveTo(p[0] + 7, p[1] - 7); ctx.lineTo(p[0] - 7, p[1] + 7); ctx.stroke(); ctx.beginPath(); ctx.arc(p[0], p[1], 8, 0, 7); ctx.stroke(); }
    else if (cur.tipo === 'sobre barra' || /eixo /.test(cur.tipo)) { ctx.beginPath(); ctx.moveTo(p[0] - 6, p[1] - 6); ctx.lineTo(p[0] + 6, p[1] + 6); ctx.moveTo(p[0] + 6, p[1] - 6); ctx.lineTo(p[0] - 6, p[1] + 6); ctx.stroke(); }
    if (c && c.requer === 'ponto') {
      ctx.strokeStyle = '#1d2939'; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(p[0] - 14, p[1]); ctx.lineTo(p[0] + 14, p[1]); ctx.moveTo(p[0], p[1] - 14); ctx.lineTo(p[0], p[1] + 14); ctx.stroke();
    }
  }
  if (CAD.janela) {
    const j = CAD.janela, cruz = j.x1 < j.x0;
    ctx.fillStyle = cruz ? 'rgba(46,147,60,.10)' : 'rgba(47,111,214,.10)'; ctx.strokeStyle = cruz ? '#2e933c' : '#2f6fd6';
    ctx.lineWidth = 1; ctx.setLineDash(cruz ? [5, 4] : []);
    ctx.fillRect(j.x0, j.y0, j.x1 - j.x0, j.y1 - j.y0); ctx.strokeRect(j.x0, j.y0, j.x1 - j.x0, j.y1 - j.y0); ctx.setLineDash([]);
  }
};
function atualizarDica(sx, sy) {
  const d = $('#cad-dica'), cur = CAD.cursor, c = CAD.cmd;
  if (!cur || !(c && c.requer === 'ponto')) { d.style.display = 'none'; }
  else {
    let t = `${cur.tipo}`;
    if (c.ultimo) { const v = sub3(cur.p, c.ultimo); t = `L = ${fmt(UN.L(norma3(v)), UN.dL(3))} ${UN.l}   Δ ${v.map(x => fmt(UN.L(x), UN.dL(2))).join(', ')}\n${cur.tipo}`; }
    else t = `(${cur.p.map(x => fmt(UN.L(x), UN.dL(3))).join(', ')}) ${UN.l}  ${cur.tipo}`;
    d.textContent = t; d.style.display = 'block';
    const r = getTela().getBoundingClientRect(), rc = $('#centro').getBoundingClientRect();
    d.style.left = (sx + r.left - rc.left + 18) + 'px'; d.style.top = (sy + r.top - rc.top + 18) + 'px';
  }
  $('#cad-coord').textContent = cur ? `X ${fmt(UN.L(cur.p[0]), UN.dL(3))}  Y ${fmt(UN.L(cur.p[1]), UN.dL(3))}  Z ${fmt(UN.L(cur.p[2]), UN.dL(3))} ${UN.l}` : '';
}

// ============================================================ painel de selecao multipla
CAD.renderSelecaoMultipla = function (el) {
  const M = estado.M, ACOS = estado.ACOS, CONCRETOS = estado.CONCRETOS || {};
  const nb = CAD.selB.size, nn = CAD.selN.size;
  const nos = mapaNos(); let L = 0;
  const discs = new Set();
  for (const b of M.barras) if (CAD.selB.has(b.id)) {
    const a = nos[b.ni], f = nos[b.nf]; if (a && f) L += norma3(sub3(pNo(f), pNo(a)));
    discs.add(disciplinaBarra(b));
  }
  const soConcreto = discs.size === 1 && discs.has('concreto');
  const soMista = discs.size === 1 && discs.has('mista');
  const soAco = discs.size === 1 && discs.has('metalica');
  const listAttr = soAco ? 'lista-perfis-metalica' : (soMista ? 'lista-perfis-mista' : 'lista-perfis');
  const matLabel = soConcreto ? 'Concreto' : (soAco || soMista ? 'Aço' : 'Material');
  const matOps = soConcreto
    ? Object.keys(CONCRETOS).map(k => `<option value="${esc(k)}">${esc(k)}</option>`).join('')
    : (soAco || soMista
      ? Object.entries(ACOS).map(([k, v]) => `<option value="${esc(k)}">${esc(k)} (fy ${v[0]})</option>`).join('')
      : `<optgroup label="Aços">${Object.entries(ACOS).map(([k, v]) => `<option value="${esc(k)}">${esc(k)} (fy ${v[0]})</option>`).join('')}</optgroup>` +
        `<optgroup label="Concretos">${Object.keys(CONCRETOS).map(k => `<option value="${esc(k)}">${esc(k)}</option>`).join('')}</optgroup>`);
  const concBuilder = soConcreto ? `<div class="larga conc-builder">
      <div class="dica" style="margin-bottom:4px"><b>Seção rápida de concreto (mm):</b></div>
      <div style="display:flex;gap:4px;flex-wrap:wrap;align-items:center">
        <select id="ms-conc-tipo"><option value="ret">Retangular (b×h)</option><option value="circ">Circular (Ø D)</option></select>
        <input id="ms-conc-b" type="number" value="200" step="10" style="width:62px" placeholder="b">
        <input id="ms-conc-h" type="number" value="500" step="10" style="width:62px" placeholder="h">
        <input id="ms-conc-d" type="number" value="350" step="10" style="width:62px" placeholder="Ø" hidden>
      </div></div>` : '';
  let h = `<div class="cartao"><h3>Seleção: ${nb} barra(s), ${nn} nó(s)</h3><div class="dica">Comprimento total das barras: ${fmt(UN.L(L), UN.dL(2))} ${UN.l}</div>`;
  if (nb) h += `<h4>Aplicar às barras selecionadas</h4><div class="form">
      <label class="larga">Perfil / Seção<input id="ms-secao" list="${listAttr}" placeholder="${soConcreto ? 'ex.: CONC 200x500 ou CONC_CIRC 350' : 'ex.: Ue 200 x 75 x 25 x 2.65'}"></label>
      ${concBuilder}
      <label>Lz (${UN.l})<input data-ms="Lz" placeholder="manter"></label><label>Lt (${UN.l})<input data-ms="Lt" placeholder="manter"></label>
      <label>Lb (${UN.l})<input data-ms="Lb" placeholder="manter"></label><label>Ly (${UN.l})<input data-ms="Ly" placeholder="manter"></label>
      <label>Rótulas<select id="ms-rot"><option value="">manter</option><option value="A">ambas</option><option value="I">início</option><option value="F">fim</option><option value="N">nenhuma</option></select></label>
      <label>Função<select id="ms-func"><option value="">manter</option><option>viga</option><option>pilar</option><option>diagonal</option></select></label>
      <label>Camada<select id="ms-camada"><option value="">manter</option>${camadas().map(c => `<option value="${esc(c.nome)}">${esc(c.nome)}</option>`).join('')}</select></label>
      <label>Carga (FLT)<select id="ms-aplic"><option value="">manter</option><option value="__auto">automático</option><option value="centro">centro de torção</option><option value="superior">mesa superior</option><option value="inferior">mesa inferior</option></select></label>
      <label>Tirante<select id="ms-trac"><option value="">manter</option><option value="s">só tração</option><option value="n">normal</option></select></label>
      <label>${matLabel}<select id="ms-mat"><option value="">manter</option><option value="__padrao">padrão (${esc(soConcreto ? (M.concreto_padrao || 'C25') : (M.material_padrao || 'Aco'))})</option>${matOps}</select></label>
    </div>`;
  if (nn >= 3) h += `<div class="botoes" style="margin:6px 0"><button class="btn" id="ms-painel" title="Painel de carga: carga por m² no polígono plano formado por estes nós (ex.: todos os nós de uma água do telhado), distribuída nas barras">Criar painel de carga com ${nn} nós</button></div>`;
  if (nn) h += `<h4>Aplicar aos nós selecionados</h4><div class="form"><label>Apoio<select id="ms-apoio"><option value="">manter</option>
      ${Object.keys(APOIOS).map(k => `<option>${k}</option>`).join('')}</select></label></div>`;
  h += `<div class="campo-linha" style="margin-top:10px"><button class="btn primario" id="ms-aplicar">Aplicar</button>
    <button class="btn" id="ms-apagar">Apagar seleção</button></div>${nb === 2 ? `<button class="btn primario" id="ms-calc-ligacao" style="width:100%;margin-top:8px" title="Importa as forças das 2 barras selecionadas na calculadora de ligações">🔩 Calcular ligação das 2 barras</button>` : ''}</div>`;
  el.innerHTML = h;
  if ($('#ms-conc-tipo')) {
    const syncConc = () => {
      const tp = $('#ms-conc-tipo').value;
      $('#ms-conc-b').hidden = tp !== 'ret';
      $('#ms-conc-h').hidden = tp !== 'ret';
      $('#ms-conc-d').hidden = tp !== 'circ';
      $('#ms-secao').value = tp === 'circ'
        ? `CONC_CIRC ${Math.max(100, Math.round(num($('#ms-conc-d').value) || 350))}`
        : `CONC ${Math.max(100, Math.round(num($('#ms-conc-b').value) || 200))}x${Math.max(100, Math.round(num($('#ms-conc-h').value) || 500))}`;
    };
    $('#ms-conc-tipo').onchange = syncConc;
    $('#ms-conc-b').oninput = syncConc;
    $('#ms-conc-h').oninput = syncConc;
    $('#ms-conc-d').oninput = syncConc;
  }
  $('#ms-apagar').onclick = () => apagarSelecao();
  if ($('#ms-painel')) $('#ms-painel').onclick = () => criarPainel([...CAD.selN]);
  if ($('#ms-calc-ligacao')) $('#ms-calc-ligacao').onclick = () => {
    if (!estado.RES || !estado.RES.ok) status('Calcule a estrutura (F5) primeiro para importar as forças da ligação.', 'erro');
    estado.ACOES_EXTRA.ligacoes?.({barras: [...CAD.selB]});
  };
  $('#ms-aplicar').onclick = () => {
    salvarEstado();
    const sec = $('#ms-secao')?.value.trim(), rot = $('#ms-rot')?.value, func = $('#ms-func')?.value, ap = $('#ms-apoio')?.value, mat = $('#ms-mat')?.value;
    for (const b of M.barras) if (CAD.selB.has(b.id)) {
      if (sec) b.secao = sec;
      if (rot) { b.lib_i = 'AI'.includes(rot) ? 'rotula' : 'nenhuma'; b.lib_f = 'AF'.includes(rot) ? 'rotula' : 'nenhuma'; }
      if (func) b.funcao = func;
      if (mat === '__padrao') delete b.material; else if (mat) b.material = mat;   // "padrão" = segue o aço padrão do modelo
      const apl = $('#ms-aplic')?.value, tr = $('#ms-trac')?.value;
      if (apl === '__auto') { if (b.flambagem) delete b.flambagem.aplicacao; }
      else if (apl) { b.flambagem = b.flambagem || {}; b.flambagem.aplicacao = apl; }
      if (tr === 's') b.so_tracao = true; else if (tr === 'n') delete b.so_tracao;
      $$('[data-ms]').forEach(i => { if (i.value.trim()) { b.flambagem = b.flambagem || {}; b.flambagem[i.dataset.ms] = UN.iL(num(i.value)); } });
    }
    if (ap) for (const n of M.nos) if (CAD.selN.has(n.id)) { if (ap === 'livre') delete n.apoio; else n.apoio = ap; }
    const cam = $('#ms-camada')?.value;
    if (cam) { moverParaCamada(new Set(CAD.selB), cam); renderCamadas(); }
    posAlteracao(); hist('Propriedades aplicadas à seleção.', 'ok');
  };
};
CAD.aoCarregar = function (manterPilha = false) { CAD.medidas = []; CAD.selB.clear(); CAD.selN.clear(); if (!manterPilha) { CAD.pilhaDesf = []; CAD.pilhaRef = []; } CAD.ultimo = JSON.stringify(estado.M); CAD.salvo = false; cancelarComando(true); setTimeout(atualizarStatus, 0); };

// ============================================================ eventos de ponteiro (mouse/touch/caneta) e teclado
const posTela = e => { const r = getTela().getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };

export function initCad() {
  const tela = getTela(), entrada = $('#cmd-input');
  tela.addEventListener('pointerdown', e => {
    if (e.pointerType === 'mouse' && e.button !== 0 && e.button !== 1 && e.button !== 2) return;
    e.preventDefault();
    if (tela.setPointerCapture && e.pointerId != null) try { tela.setPointerCapture(e.pointerId); } catch {}
    const [x, y] = posTela(e);
    const btn = e.pointerType !== 'mouse' ? 0 : e.button;
    if (btn === 1 && e.detail === 2) { ajustar(); desenhar(); return; }
    if (btn === 0 && !CAD.cmd && !CAD.escolha && !CAD.ferramenta && !e.shiftKey && !e.ctrlKey) {   // pegou um quadradinho azul: arrasta o nó
      const g = gripEm(x, y); if (g != null) iniciarArrasto(g);
    }
    CAD.mouse = {x0: x, y0: y, x, y, b: btn, shift: e.shiftKey, ctrl: e.ctrlKey, mov: 0, pointerId: e.pointerId};
    if (btn !== 0) tela.classList.add('arrastando');
  });
  window.addEventListener('pointermove', e => {
    const r = tela.getBoundingClientRect(); const [x, y] = posTela(e);
    const sobre = x >= 0 && y >= 0 && x <= r.width && y <= r.height;
    const m = CAD.mouse, cam = estado.cam;
    if (m && (m.pointerId == null || e.pointerId == null || m.pointerId === e.pointerId)) {
      const dx = x - m.x, dy = y - m.y; m.mov += Math.abs(dx) + Math.abs(dy); m.x = x; m.y = y;
      if (m.b === 2 || (m.b === 1 && m.shift)) { cam.yaw -= dx * 0.008; cam.pitch = Math.max(-1.55, Math.min(1.55, cam.pitch + dy * 0.008)); }
      else if (m.b === 1) { cam.px += dx; cam.py += dy; }
      else if (m.b === 0 && m.mov > 4 && !(CAD.cmd && ['ponto', 'objeto'].includes(CAD.cmd.requer) && !CAD.cmd.janela)) CAD.janela = {x0: m.x0, y0: m.y0, x1: x, y1: y};
    }
    if (sobre) CAD.xy = [x, y]; else if (!m) CAD.xy = null;
    if (sobre || m) { CAD.cursor = sobre ? calcularCursor(x, y) : null; atualizarDica(x, y); agendarDesenho(); }
  });
  const finalizarPonteiro = e => {
    const m = CAD.mouse; if (!m) return;
    if (m.pointerId != null && e.pointerId != null && m.pointerId !== e.pointerId) return;
    CAD.mouse = null; tela.classList.remove('arrastando');
    if (tela.releasePointerCapture && e.pointerId != null) try { tela.releasePointerCapture(e.pointerId); } catch {}
    const [x, y] = posTela(e);
    if (m.b === 2 && m.mov < 4) {                                            // clique direito = Enter
      if (CAD.escolha) { const el = CAD.escolha.el; confirmarEscolha(); el.blur(); return; }
      if (CAD.menuContexto && CAD.menuContexto(x, y, e)) return;             // ...ou menu sobre nó/barra (vinculos.js)
      enviar(''); return;
    }
    if (m.b !== 0) return;
    if (CAD.escolha) {                                                       // escolhendo barras do campo "barra(s)" de uma carga
      let ids = [], modo = m.shift ? 'remove' : 'toggle';
      if (CAD.janela) { const j = CAD.janela; CAD.janela = null; ids = barrasNaJanela(j.x0, j.y0, j.x1, j.y1, j.x1 < j.x0); if (!m.shift) modo = 'add'; }
      else if (m.mov < 4) { const o = barraEm(x, y); if (o) ids = [o.id]; }
      escolherBarras(ids, modo); desenhar(); return;
    }
    const c0 = CAD.cmd;
    if (c0 && c0.arrasto && c0.soltarPendente) {                             // fim do arrasto do nó
      c0.soltarPendente = false;
      if (m.mov < 4) { desenhar(); return; }                                 // só clicou: o próximo clique define o ponto
      const cur = calcularCursor(x, y); if (cur) c0.ponto(cur.p);
      if (CAD.cmd && CAD.cmd.feito) finalizar(); desenhar(); return;
    }
    if (c0 && c0.requer === 'objeto' && c0.objeto && m.mov < 4) { c0.objeto(barraEm(x, y), x, y); if (CAD.cmd && CAD.cmd.feito) finalizar(); desenhar(); return; }
    if (CAD.janela && c0 && c0.janela) { const j = CAD.janela; CAD.janela = null; c0.janela(barrasNaJanela(j.x0, j.y0, j.x1, j.y1, j.x1 < j.x0)); desenhar(); return; }
    if (CAD.janela) {
      const j = CAD.janela; CAD.janela = null;
      selecionarJanela(j.x0, j.y0, j.x1, j.y1, j.x1 < j.x0, m.shift || m.ctrl || (CAD.cmd && CAD.cmd.requer === 'selecao'));
      atualizarSelecao(); return;
    }
    if (m.mov >= 4) return;
    if (CAD.ferramenta && CAD.cliqueFerramenta && CAD.cliqueFerramenta(x, y)) return;   // paleta de vinculação
    const c = CAD.cmd;
    if (c && c.requer === 'ponto' && c.ponto) {
      const cur = calcularCursor(x, y); if (!cur) return hist('Plano de trabalho de perfil nesta vista — gire a vista ou use PLANO.', 'er');
      hist(`${$('#cmd-prompt').textContent} (${cur.p.map(v => fmt(UN.L(v), UN.dL(3))).join(', ')}) ${UN.l}`);
      c.ponto(cur.p); if (CAD.cmd && CAD.cmd.feito) finalizar(); desenhar(); return;
    }
    const obj = objetoEm(x, y);
    if (!c && !m.shift && !m.ctrl && CAD.clicarCarga?.(x, y, !!obj)) return;      // clicou na seta ou no valor de uma carga
    if (c && c.requer === 'selecao') { alternar(obj, m.shift ? 'remove' : 'add'); atualizarSelecao(); return; }
    if (!obj) { if (!m.shift && !m.ctrl) { CAD.selB.clear(); CAD.selN.clear(); } atualizarSelecao(); return; }
    alternar(obj, m.shift ? 'remove' : (m.ctrl ? 'toggle' : 'set'));
    atualizarSelecao();
  };
  window.addEventListener('pointerup', finalizarPonteiro);
  window.addEventListener('pointercancel', () => { CAD.mouse = null; CAD.janela = null; tela.classList.remove('arrastando'); agendarDesenho(); });
  tela.addEventListener('mouseleave', () => { if (!CAD.mouse) { CAD.cursor = null; atualizarDica(0, 0); agendarDesenho(); } });

  entrada.addEventListener('keydown', e => {
    const textoLivre = CAD.cmd && CAD.cmd.requer === 'texto' && ['PERFIL', 'CARGA', 'CAMADA'].includes(CAD.cmd.nome);
    if (e.key === 'Enter' || (e.key === ' ' && !textoLivre)) { e.preventDefault(); const v = entrada.value; entrada.value = ''; enviar(v); }
    else if (e.key === 'Escape') { e.preventDefault(); entrada.value = ''; if (CAD.cmd) cancelarComando(); else { CAD.medidas = []; CAD.selB.clear(); CAD.selN.clear(); atualizarSelecao(); } entrada.blur(); }
  });
  window.addEventListener('keydown', e => {
    const alvo = e.target, emCampo = alvo !== entrada && /^(INPUT|TEXTAREA|SELECT)$/.test(alvo.tagName);
    const teclas = {F3: 'osnap', F7: 'grade', F8: 'orto', F9: 'passo'};
    if (teclas[e.key]) { e.preventDefault(); alternarModo(teclas[e.key]); return; }
    if (emCampo || !$('#modal').hidden || (alvo.closest && alvo.closest('#perfil-lista'))) return;
    if (e.ctrlKey && e.key.toLowerCase() === 'z') { e.preventDefault(); desfazerOp(); return; }
    if (e.ctrlKey && e.key.toLowerCase() === 'y') { e.preventDefault(); refazerOp(); return; }
    if (e.ctrlKey && e.key.toLowerCase() === 'a') { e.preventDefault(); estado.M.barras.filter(barraEditavel).forEach(b => CAD.selB.add(b.id)); atualizarSelecao(); return; }
    if (alvo === entrada) return;
    if (e.key === 'Delete') { e.preventDefault(); if (!CAD.apagarCarga?.()) apagarSelecao(); return; }
    if (e.key === 'Escape') { if (CAD.cmd) cancelarComando(); else { CAD.medidas = []; CAD.selB.clear(); CAD.selN.clear(); atualizarSelecao(); } return; }
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); enviar(''); return; }
    if (e.key.length === 1 && !e.ctrlKey && !e.altKey && !e.metaKey) { e.preventDefault(); entrada.focus(); entrada.value += e.key; }
  });
  $$('#cad-status [data-t]').forEach(b => b.onclick = () => alternarModo(b.dataset.t));
  $('#cad-plano').onclick = () => iniciarComando('PLANO');
  $('#cmd-hist').title = 'Clique para ver o histórico (clique de novo recolhe)';
  $('#cmd-hist').onclick = () => { const h = $('#cmd-hist'); h.classList.toggle('aberto'); h.scrollTop = h.scrollHeight; desenhar(); };
  hist('Modo CAD: digite B (barra), M (mover), CO (copiar), AR (matriz), ? (ajuda). Botão direito arrasta = girar.');
  setTimeout(atualizarStatus, 300);
}
CAD.enviar = enviar;
// excluir nós pela tabela: mesma cascata do apagar do desenho, com Ctrl+Z
CAD.excluirNos = function (ids) {
  salvarEstado();
  removerBarras(new Set(), new Set(ids));
  for (const i of ids) CAD.selN.delete(i); estado.SEL = null;
  posAlteracao(); hist(`Nó(s) ${ids.join(', ')} excluído(s).`, 'ok');
};
// excluir barras pela tabela: limpa cargas, painéis e vento associados, com Ctrl+Z
CAD.excluirBarras = function (ids) {
  salvarEstado();
  removerBarras(new Set(ids));
  for (const i of ids) CAD.selB.delete(i);
  if (estado.SEL && estado.SEL.tipo === 'barra' && ids.includes(estado.SEL.id)) estado.SEL = null;
  posAlteracao(); hist(`Barra(s) ${ids.join(', ')} excluída(s).`, 'ok');
};
// Cria varias barras de uma vez (um so Ctrl+Z). lista: [{pa, pb, modelo}]. Trecho que ja tem barra e mantido como esta.
CAD.lancarBarras = function (lista, aposCriar) {
  const donos = new Map();                              // id criado -> item da lista (barra antiga so dividida nao entra)
  salvarEstado(); CRIADAS = new Set();
  try { for (const l of lista) for (const id of barraConectada(l.pa, l.pb, l.modelo)) if (CRIADAS.has(id) && !donos.has(id)) donos.set(id, l); }
  finally { CRIADAS = null; }
  if (aposCriar) aposCriar(donos);
  CAD.selB.clear(); CAD.selN.clear(); estado.SEL = null; for (const id of donos.keys()) CAD.selB.add(id);
  posAlteracao(); for (const fn of hooks.posAtualizarModelo) fn();
  return [...donos.keys()];
};
CAD.perfilPadrao = perfilPadrao;
CAD.cancelar = () => cancelarComando(true);
CAD.iniciar = iniciarComando;
CAD.atualizarStatus = atualizarStatus;
CAD.desfazer = desfazerOp;
CAD.refazer = refazerOp;
CAD.iniciarBarraDisciplina = function (disc, secao, mat) {
  CAD.disciplinaAtual = disc;
  CAD.perfilAtual = secao;
  CAD.materialAtual = mat || null;
  if (estado.DISCIPLINAS && disc) estado.DISCIPLINAS[disc] = true;
  atualizarStatus();
  iniciarComando('BARRA');
};

// ============================================================ autoteste (#autoteste na URL)
const _evPtr = (tipo, o) => typeof PointerEvent === 'function' ? new PointerEvent(tipo, {pointerId: 1, pointerType: 'mouse', ...o}) : new MouseEvent(tipo, o);
CAD.autoteste = function () {
  const M = estado.M, cam = estado.cam, tela = getTela();
  const res = []; const ok = (c, m) => res.push((c ? 'OK   ' : 'FALHA') + ' ' + m);
  const r = tela.getBoundingClientRect();
  const clique = (sx, sy, b = 0, extra = {}) => {
    const o = {clientX: r.left + sx, clientY: r.top + sy, button: b, bubbles: true, detail: 1, ...extra};
    tela.dispatchEvent(_evPtr('pointermove', o)); tela.dispatchEvent(_evPtr('pointerdown', o)); tela.dispatchEvent(_evPtr('pointerup', o));
  };
  // 1) projecao inversa no plano
  const pl = planoAtual(); let erro = 0;
  for (const [u, v] of [[0, 0], [3.3, 1.7], [-2, 5], [10, 0.5]]) {
    const p = [0, 0, 0]; p[pl.u] = u; p[pl.v] = v; p[pl.k] = pl.nivel; const s = proj(p);
    const q = pontoNoPlano(s[0], s[1]); erro = Math.max(erro, norma3(sub3(p, q)));
  }
  ok(erro < 1e-6, `projeção inversa no plano ${pl.nome} (erro ${erro.toExponential(1)} m)`);
  // 2) desenhar barra com cliques: do no 1 ate um ponto livre, com snap no no
  const n1 = M.nos[0], s1 = proj(pNo(n1)), nb0 = M.barras.length;
  const alvo = [n1.x + 2, n1.y, n1.z + 7]; const s2 = proj(alvo);
  iniciarComando('B'); clique(s1[0] + 3, s1[1] - 2); clique(s2[0], s2[1]); enviar('');
  const nova = M.barras[M.barras.length - 1];
  ok(M.barras.length === nb0 + 1 && nova.ni === n1.id, `barra por cliques com snap no nó ${n1.id} (barra ${nova.id}: ${nova.ni}→${nova.nf})`);
  // 3) entrada relativa e polar
  iniciarComando('B'); enviar('0,0,0'); enviar('@2<90'); enviar('');
  ok(!!CAD.cmd && CAD.cmd.nome === 'BARRA' && !CAD.cmd.ultimo, '1º Enter/botão direito interrompe a sequência e mantém o comando BARRA');
  enviar(''); ok(!CAD.cmd, '2º Enter/botão direito encerra o comando BARRA');
  const nn = M.nos.find(n => Math.abs(n.x) < 1e-9 && Math.abs(n.z - 2) < 1e-9 && Math.abs(n.y - planoAtual().nivel) < 1e-9);
  ok(!!nn, 'entrada polar @2<90 no plano XZ cria nó em (0, y, 2)');
  // 4) desfazer
  const antes = M.barras.length; desfazerOp(); ok(M.barras.length === antes - 1, 'desfazer remove a última barra');
  // 5) selecao por janela (envolve tudo)
  const pts = M.nos.map(n => proj(pNo(n))); const xa = Math.min(...pts.map(p => p[0])) - 20, xb = Math.max(...pts.map(p => p[0])) + 20;
  const ya = Math.min(...pts.map(p => p[1])) - 20, yb = Math.max(...pts.map(p => p[1])) + 20;
  const o = (x, y) => ({clientX: r.left + x, clientY: r.top + y, button: 0, bubbles: true});
  tela.dispatchEvent(_evPtr('pointerdown', o(xa, ya))); window.dispatchEvent(_evPtr('pointermove', o((xa + xb) / 2, (ya + yb) / 2)));
  window.dispatchEvent(_evPtr('pointermove', o(xb, yb))); window.dispatchEvent(_evPtr('pointerup', o(xb, yb)));
  ok(CAD.selB.size === M.barras.length, `seleção por janela pegou ${CAD.selB.size}/${M.barras.length} barras`);
  // 6) copiar com deslocamento digitado
  const nb = M.barras.length; iniciarComando('CO'); enviar('0,0,0'); enviar('@0,0,10'); enviar('');
  ok(M.barras.length === 2 * nb, `copiar seleção (${nb} → ${M.barras.length} barras)`);
  ok(CAD.selB.size === 0, 'seleção limpa ao final do comando');
  desfazerOp();
  testesNovos(ok, clique);
  for (const l of res) hist(l, l.startsWith('OK') ? 'ok' : 'er');
  console.log(res.join('\n')); return res;
};
// testes de: snap de interseção, APARAR, ESTICAR, arrastar nó, campo barra(s) das cargas, COTA.
// Monta uma geometria longe do modelo (x >= 1000, y = -100), vista XZ, e no fim volta o modelo e a câmera.
function testesNovos(ok, clique) {
  const M = estado.M, cam = estado.cam, tela = getTela();
  const salvo = JSON.stringify(M), camSalva = JSON.stringify(cam), X = 1000, Y = -100;
  const osn = CAD.osnap, ort = CAD.orto, pas = CAD.passo, pilha = CAD.pilhaDesf.length;
  CAD.osnap = true; CAD.orto = false; CAD.passo = false;
  Object.assign(cam, {yaw: 0, pitch: 0, s: 40, px: 0, py: 0, c: [X + 30, Y, 0]});
  const P = (x, z) => [X + x, Y, z], S = p => proj(p), perto = (a, b, t = 1e-3) => norma3(sub3(a, b)) < t;
  const noEmP = p => estado.M.nos.find(n => perto(pNo(n), p));
  const barraEntre = (p, q) => { const a = noEmP(p), b = noEmP(q); return a && b && estado.M.barras.find(v => (v.ni === a.id && v.nf === b.id) || (v.ni === b.id && v.nf === a.id)); };
  const pt = p => p.join(',');
  const fazer = (pa, pb) => { iniciarComando('B'); enviar(pt(pa)); enviar(pt(pb)); enviar(''); enviar(''); };
  const r = tela.getBoundingClientRect();
  try {
    // 7) snap de interseção + nó na interseção liga as duas barras
    fazer(P(0, 0), P(4, 4)); fazer(P(0, 4), P(4, 0));
    const si = S(P(2, 2)), cur = calcularCursor(si[0] + 3, si[1] - 2);
    ok(cur && cur.tipo === 'interseção' && perto(cur.p, P(2, 2)), `snap de interseção em (2, 2) → ${cur ? cur.tipo : 'nada'}`);
    const nb0 = estado.M.barras.length; iniciarComando('N'); clique(si[0] + 3, si[1] - 2); enviar('');
    ok(estado.M.barras.length === nb0 + 2 && !!barraEntre(P(0, 0), P(2, 2)) && !!barraEntre(P(0, 4), P(2, 2)), 'nó na interseção divide as duas barras');
    // 8) APARAR: vertical cruzando horizontal; clicar no trecho de cima remove só ele
    fazer(P(10, 0), P(16, 0)); fazer(P(13, -2), P(13, 2));
    iniciarComando('TR'); enviar('');
    const sa = S(P(13, 1.5)); clique(sa[0], sa[1]); enviar('');
    ok(!noEmP(P(13, 2)) && !!barraEntre(P(13, -2), P(13, 0)) && !!barraEntre(P(10, 0), P(13, 0)), 'APARAR remove o trecho clicado e liga no limite');
    // 9) ESTICAR: barra solta até um limite vertical
    fazer(P(20, 0), P(22, 0)); fazer(P(25, -1), P(25, 1));
    iniciarComando('EX'); enviar('');
    const se = S(P(21.8, 0)); clique(se[0], se[1]); enviar('');
    ok(!!barraEntre(P(20, 0), P(25, 0)) && !noEmP(P(22, 0)), 'ESTICAR leva a ponta até o limite (barra 20→25)');
    ok(!!barraEntre(P(25, -1), P(25, 0)), 'ESTICAR liga a ponta na barra limite');
    // 10) arrastar nó pelo quadradinho azul
    fazer(P(30, 0), P(32, 0));
    const ba = barraEntre(P(30, 0), P(32, 0)); CAD.selB.clear(); CAD.selN.clear(); CAD.selB.add(ba.id); atualizarSelecao();
    const g0 = S(P(32, 0)), g1 = S(P(32, 3)), o = (x, y, b = 0) => ({clientX: r.left + x, clientY: r.top + y, button: b, bubbles: true, detail: 1});
    tela.dispatchEvent(_evPtr('pointerdown', o(g0[0], g0[1])));
    window.dispatchEvent(_evPtr('pointermove', o((g0[0] + g1[0]) / 2, (g0[1] + g1[1]) / 2)));
    window.dispatchEvent(_evPtr('pointermove', o(g1[0], g1[1])));
    window.dispatchEvent(_evPtr('pointerup', o(g1[0], g1[1])));
    const nArr = estado.M.barras.find(v => v.id === ba.id), pArr = nArr && pNo(mapaNos()[nArr.nf]);   // 1 px de tolerância
    ok(!!pArr && perto(pArr, P(32, 3), 1.01 / cam.s), `arrastar o nó leva a barra para (32, 3) → (${pArr ? (pArr[0] - X).toFixed(3) + ', ' + pArr[2].toFixed(3) : '?'})`);
    ok(!CAD.cmd, 'arrasto termina sozinho ao soltar o mouse');
    CAD.selB.clear(); CAD.selN.clear(); atualizarSelecao();
    // 11) campo barra(s) das cargas: clicar 2 barras no desenho e Enter
    fazer(P(40, 0), P(44, 0)); fazer(P(44, 0), P(48, 0));
    const b1 = barraEntre(P(40, 0), P(44, 0)), b2 = barraEntre(P(44, 0), P(48, 0));
    estado.M.cargas_barras.push({caso: 'TESTE', barra: [], q: [0, 0, -2]}); renderCargas();
    const el = $$('#tab-cb tbody tr').at(-1).querySelector('input.campo-escolha'), obj = estado.M.cargas_barras.at(-1);
    el.focus(); if (!CAD.escolha) CAD.iniciarEscolha(el, obj, {multi: true, lista: 'cargas_barras'});
    ok(!!CAD.escolha, 'clicar no campo barra(s) entra no modo de escolher barras');
    for (const p of [P(42, 0), P(46, 0)]) { const s = S(p); clique(s[0], s[1] + 1); }
    ok(el.value === `${b1.id},${b2.id}`, `campo mostra as barras clicadas (${el.value})`);
    el.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', bubbles: true}));
    ok(!CAD.escolha && Array.isArray(obj.barra) && obj.barra.join() === `${b1.id},${b2.id}`, `Enter aplica a carga nas barras ${obj.barra}`);
    estado.M.cargas_barras.push({caso: 'TESTE', barra: [], q: [0, 0, -2]}); renderCargas();
    const el2 = $$('#tab-cb tbody tr').at(-1).querySelector('input.campo-escolha'), obj2 = estado.M.cargas_barras.at(-1), n0 = estado.M.cargas_barras.length;
    CAD.iniciarEscolha(el2, obj2, {multi: true, lista: 'cargas_barras'});
    el2.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true}));
    ok(!CAD.escolha && estado.M.cargas_barras.length === n0 - 1, 'Esc numa linha nova sem barra cancela e remove a linha');
    // 12) COTA
    const nc = (estado.M.cotas || []).length;
    iniciarComando('COTA'); enviar(pt(P(50, 0))); enviar(pt(P(54, 0))); enviar(pt(P(52, 1))); enviar('');
    const ct = (estado.M.cotas || []).at(-1);
    ok(estado.M.cotas.length === nc + 1 && perto(ct.d, [0, 0, 1]), 'COTA grava a cota com afastamento de 1 m');
  } catch (e) { ok(false, 'erro nos testes novos: ' + e.message); console.error(e); }
  if (CAD.escolha) cancelarEscolha();
  cancelarComando(true);
  CAD.osnap = osn; CAD.orto = ort; CAD.passo = pas;
  restaurar(salvo); Object.assign(cam, JSON.parse(camSalva)); CAD.pilhaDesf.length = pilha; CAD.pilhaRef = []; desenhar();
}
