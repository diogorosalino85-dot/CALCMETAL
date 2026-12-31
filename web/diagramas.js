// Cores por sinal e destaque de máximos e mínimos nos resultados (diagramas, deformada, aproveitamento).
// Só cálculo e preferências; o desenho fica em app.js.

export const PADRAO_DIAG = {sinal: true, destacar: true, pos: '#2f6fd6', neg: '#d64545'};
const CHAVE = 'cm_diag', HEX = /^#[0-9a-f]{6}$/i;

export function lerPrefsDiag(txt) {
  const p = {...PADRAO_DIAG};
  try {
    const g = JSON.parse(txt || '{}') || {};
    for (const k of ['sinal', 'destacar']) if (typeof g[k] === 'boolean') p[k] = g[k];
    for (const k of ['pos', 'neg']) if (HEX.test(g[k])) p[k] = g[k];
  } catch (e) { /* preferência corrompida: fica o padrão */ }
  return p;
}
function guardada() { try { return localStorage.getItem(CHAVE); } catch (e) { return null; } }
export const DG = lerPrefsDiag(guardada());
export function gravarPrefsDiag(muda) {
  Object.assign(DG, muda);
  try { localStorage.setItem(CHAVE, JSON.stringify(DG)); } catch (e) { /* sem armazenamento: vale só na sessão */ }
}

export const corSinal = (v, prefs = DG) => v >= 0 ? prefs.pos : prefs.neg;
export function comAlfa(hex, a) {
  const n = parseInt(hex.slice(1), 16);
  return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`;
}

// parte o diagrama onde ele cruza o zero: [{sinal: 1 | -1, x: [...], v: [...]}], cada trecho com um só sinal
export function trechosPorSinal(x, v) {
  const out = [];
  let at = null;
  for (let i = 0; i < v.length; i++) {
    const s = Math.sign(v[i]);
    if (at && s && at.sinal && s !== at.sinal) {
      const t = v[i - 1] / (v[i - 1] - v[i]), x0 = x[i - 1] + (x[i] - x[i - 1]) * t;
      at.x.push(x0); at.v.push(0);
      at = {sinal: s, x: [x0], v: [0]}; out.push(at);
    } else if (!at) { at = {sinal: s, x: [], v: []}; out.push(at); }
    if (!at.sinal) at.sinal = s;
    at.x.push(x[i]); at.v.push(v[i]);
  }
  for (const t of out) t.sinal = t.sinal || 1;
  return out;
}

// maior e menor valor do esforço entre as barras `ids`: {max: {barra, i, x, v}, min: {...}} ou null
export function extremosDiagrama(diag, comp, ids) {
  let max = null, min = null;
  for (const id of ids) {
    const e = diag.barras[id];
    if (!e) continue;
    const cima = diag.envoltoria ? e[comp + '_max'] : e[comp], baixo = diag.envoltoria ? e[comp + '_min'] : e[comp];
    cima.forEach((v, i) => { if (!max || v > max.v) max = {barra: +id, i, x: e.x[i], v}; });
    baixo.forEach((v, i) => { if (!min || v < min.v) min = {barra: +id, i, x: e.x[i], v}; });
  }
  return max && min ? {max, min} : null;
}

// deslocamentos extremos dos nós (m): {total: {no, v}, X: {max, min}, Y: ..., Z: ...} ou null
export function extremosDesloc(nos, ids) {
  let r = null;
  for (const id of ids) {
    const u = nos[id];
    if (!u) continue;
    const tot = Math.hypot(u[0], u[1], u[2]);
    r = r || {total: {no: +id, v: tot}};
    if (tot > r.total.v) r.total = {no: +id, v: tot};
    ['X', 'Y', 'Z'].forEach((k, i) => {
      const o = r[k] = r[k] || {max: {no: +id, v: u[i]}, min: {no: +id, v: u[i]}};
      if (u[i] > o.max.v) o.max = {no: +id, v: u[i]};
      if (u[i] < o.min.v) o.min = {no: +id, v: u[i]};
    });
  }
  return r;
}

// pior barra em ELU e em ELS: {ELU: {barra, v}, ELS: {barra, v} | null}
export function extremosUso(dim, ids) {
  const r = {ELU: null, ELS: null};
  for (const id of ids) {
    const d = dim[id];
    if (!d || d.erro) continue;
    if (!r.ELU || d.razao > r.ELU.v) r.ELU = {barra: +id, v: d.razao};
    if (d.els && (!r.ELS || d.els.razao > r.ELS.v)) r.ELS = {barra: +id, v: d.els.razao};
  }
  return r;
}

export const usoBarra = d => !d ? 0 : (d.erro ? Infinity : Math.max(d.razao, d.els ? d.els.razao : 0));

// uma linha por viga/pilar, com a pior barra e os piores ELU e ELS: [{id, perfil, L, pilar, barras, pior, elu, els, uso}]
export function agruparResultados(elementos, dim) {
  const vistos = new Set(), out = [];
  const linha = e => {
    const ids = e.barras.filter(i => dim[i]);
    if (!ids.length) return;
    ids.forEach(i => vistos.add(+i));
    const bons = ids.map(i => dim[i]).filter(d => !d.erro), els = bons.filter(d => d.els).map(d => d.els.razao);
    const pior = ids.reduce((a, b) => usoBarra(dim[b]) > usoBarra(dim[a]) ? b : a);
    out.push({id: e.id, perfil: e.perfil, L: e.L, pilar: e.pilar, barras: ids, pior, uso: usoBarra(dim[pior]),
      elu: bons.length ? Math.max(...bons.map(d => d.razao)) : null, els: els.length ? Math.max(...els) : null});
  };
  (elementos || []).forEach(linha);
  for (const id of Object.keys(dim)) if (!vistos.has(+id)) linha({id: +id, perfil: dim[id].perfil, L: null, pilar: false, barras: [+id]});
  return out.sort((a, b) => b.uso - a.uso || a.id - b.id);
}
