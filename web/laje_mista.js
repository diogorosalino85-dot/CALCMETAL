// CalcMetal - laje mista: a laje e lancada uma vez sobre as vigas selecionadas e o programa monta cada viga mista
// (faixa, largura colaborante, peso da laje e cargas). Fica em M.lajes_mistas e e refeita a cada alteracao do modelo.
// Tambem tem o formulario da viga mista isolada e as opcoes dos conectores.
import { estado, hooks, $, $$, esc, fmt, num, status, modal, avisar, api, mapaNos, apoioVet } from './estado.js';
import { UN, vUN } from './unidades.js';
import { CAD, def, salvarEstado, atualizarSelecao } from './cad.js';
import { proj, getCtx, alterado, desenhar, renderBarras, renderCargas, renderSelecao, renderAcoes } from './app.js';

const G = 9.80665e-3, RHO = 2500, TOL = 1e-3;
const r3 = v => Math.round(v * 1e4) / 1e4;
const clone = o => JSON.parse(JSON.stringify(o));

// ============================================================ nucleo puro (sem DOM)
// 'VMISTA W 310 x 38.7 + 150x2000 C30 hc75' <-> {perfil, hf, bf, fck, hc}
export function lerMista(nome) {
  const m = String(nome || '').match(/^\s*(?:VMISTA|MISTA)\s+(.+?)\s*\+\s*(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)(.*)$/i);
  if (!m) return null;
  const c = m[4].match(/\bC\s*(\d{2,3})\b/i), h = m[4].match(/\bhc\s*=?\s*(\d+(?:\.\d+)?)/i);
  return {perfil: m[1].trim(), hf: +m[2], bf: +m[3], fck: c ? +c[1] : 25, hc: h ? +h[1] : 0, par: /\bpar\b/i.test(m[4])};
}
export const montarMista = o => `VMISTA ${o.perfil} + ${+o.hf}x${Math.round(o.bf)} C${+o.fck}${o.hc > 0 ? ` hc${+o.hc}${o.par || o.tipo === 'par' ? ' par' : ''}` : ''}`;
export const perfilAco = secao => lerMista(secao)?.perfil || String(secao || '');
export const aceitaMista = secao => !!perfilAco(secao) && !/^\s*(\[|2|U|Z|C[RAU]\b|L|BOX|TR|TQ|TUBO|TC|RET|RED|WT|T\b|CONC|PMISTA|C[CT]\b)/i.test(perfilAco(secao));

const vet = (a, f) => [f.x - a.x, f.y - a.y, f.z - a.z];
function geom(nos, b) {
  const a = nos[b.ni], f = nos[b.nf]; if (!a || !f) return null;
  const d = vet(a, f), L = Math.hypot(...d); if (L < TOL) return null;
  return {a, f, L, u: d.map(v => v / L), z: (a.z + f.z) / 2, horiz: Math.abs(d[2]) / L < 0.03};
}
const direcaoDe = u => Math.abs(u[0]) >= Math.abs(u[1]) ? 'x' : 'y';
// barras horizontais agrupadas por direcao: [{ids, u, n}], a de mais vigas primeiro
export function gruposDirecao(m, ids) {
  const nos = mapaNos(m), s = new Set(ids), out = [];
  for (const b of m.barras) if (s.has(b.id)) {
    const g = geom(nos, b); if (!g || !g.horiz) continue;
    const q = out.find(o => Math.abs(o.u[0] * g.u[1] - o.u[1] * g.u[0]) < 0.02);
    if (q) { q.ids.push(b.id); q.L += g.L; } else out.push({ids: [b.id], u: g.u, L: g.L, eixo: direcaoDe(g.u)});
  }
  for (const q of out) q.n = cadeias(m, q.ids).length;            // vigas inteiras, nao barras
  return out.sort((a, b) => b.n - a.n || b.L - a.L);
}
const lib = (b, n) => { const v = b.ni === n ? b.lib_i : b.lib_f; return v === 'rotula' || (Array.isArray(v) && !!v[4]); };
// vigas inteiras: barras seguidas, alinhadas, com o mesmo perfil, sem pilar embaixo, apoio ou rotula no no
export function cadeias(m, ids) {
  const nos = mapaNos(m), s = new Set(ids), bs = m.barras.filter(b => s.has(b.id)), g = new Map(bs.map(b => [b.id, geom(nos, b)])), pai = new Map(bs.map(b => [b.id, b.id]));
  const raiz = i => { while (pai.get(i) !== i) i = pai.get(i); return i; };
  const pilar = new Set();
  for (const b of m.barras) { const a = nos[b.ni], f = nos[b.nf]; if (!a || !f) continue; const d = vet(a, f), L = Math.hypot(...d); if (Math.abs(d[2]) > 0.9 * L) pilar.add(a.z > f.z ? b.ni : b.nf); }
  const porNo = {}; for (const b of bs) for (const n of [b.ni, b.nf]) (porNo[n] = porNo[n] || []).push(b);
  for (const [n, l] of Object.entries(porNo)) {
    const no = nos[n]; if (!no || pilar.has(+n) || apoioVet(no.apoio).some(Boolean)) continue;
    for (let i = 0; i < l.length; i++) for (let k = i + 1; k < l.length; k++) {
      const p = l[i], q = l[k], a = g.get(p.id), c = g.get(q.id); if (!a || !c) continue;
      if (Math.abs(a.u[0] * c.u[1] - a.u[1] * c.u[0]) < 0.02 && perfilAco(p.secao) === perfilAco(q.secao) && !lib(p, +n) && !lib(q, +n)) pai.set(raiz(p.id), raiz(q.id));
    }
  }
  const out = {}; for (const b of bs) (out[raiz(b.id)] = out[raiz(b.id)] || []).push(b.id);
  return Object.values(out);
}
// faixa de laje de cada viga. Devolve {erro} ou {vigas: Map(id -> {b1, b2, trib, borda}), avisos}
export function faixas(m, lj) {
  const nos = mapaNos(m), s = new Set(lj.barras), bs = m.barras.filter(b => s.has(b.id)), avisos = [];
  if (!bs.length) return {erro: 'Nenhuma viga na laje.'};
  const g = new Map(); for (const b of m.barras) { const x = geom(nos, b); if (x) g.set(b.id, x); }
  const g0 = g.get(bs[0].id);
  for (const b of bs) {
    const x = g.get(b.id);
    if (!x || !x.horiz) return {erro: `A barra ${b.id} não é horizontal.`};
    if (Math.abs(x.u[0] * g0.u[1] - x.u[1] * g0.u[0]) > 0.02) return {erro: 'As vigas da laje precisam ser paralelas.'};
    if (Math.abs(x.z - g0.z) > 0.05) return {erro: 'As vigas da laje estão em níveis diferentes: crie uma laje por nível.'};
    if (!aceitaMista(b.secao)) return {erro: `Barra ${b.id} (${b.secao}): viga mista exige perfil I ou W.`};
  }
  const u = g0.u, v = [-u[1], u[0]], cs = p => [p.x * u[0] + p.y * u[1], p.x * v[0] + p.y * v[1]];
  const lin = [];                                       // todas as vigas paralelas do mesmo nivel limitam a faixa
  for (const b of m.barras) {
    const x = g.get(b.id); if (!x || !x.horiz || Math.abs(x.z - g0.z) > 0.05 || Math.abs(x.u[0] * u[1] - x.u[1] * u[0]) > 0.02) continue;
    const [s0, t] = cs(x.a), [s1] = cs(x.f); lin.push({id: b.id, a: Math.min(s0, s1), b: Math.max(s0, s1), t, dentro: s.has(b.id)});
  }
  const balanco = Math.max(0, lj.borda ?? 0.15), vigas = new Map(), fora = new Set();
  for (const b of bs) {
    const l = lin.find(x => x.id === b.id), N = 8, lados = [[], []]; let borda = null;
    for (let i = 0; i < N; i++) {
      const p = l.a + (l.b - l.a) * (i + 0.5) / N;
      [1, -1].forEach((sg, k) => {
        let d = Infinity, quem = null;
        for (const o of lin) if (p > o.a - TOL && p < o.b + TOL) { const x = sg * (o.t - l.t); if (x > 0.05 && x < d) { d = x; quem = o; } }
        if (quem && !quem.dentro) fora.add(quem.id);
        if (!quem) borda = balanco;
        lados[k].push(quem ? d / 2 : balanco);
      });
    }
    const mx = lados.map(q => Math.max(...q)), mn = lados.map(q => Math.min(...q));
    vigas.set(b.id, {e1: mn[0], e2: mn[1], trib: mx[0] + mx[1], borda});
    if (mx[0] - mn[0] > 0.02 || mx[1] - mn[1] > 0.02) avisos.push(`Barra ${b.id}: a faixa varia ao longo da viga; foi usada a maior para as cargas e a menor para a resistência.`);
  }
  for (const c of cadeias(m, lj.barras)) {              // b de cada lado <= L/8 (NBR 8800 L.2.2.1.1); igual em toda a viga
    const L = c.reduce((q, i) => q + g.get(i).L, 0);
    const b1 = Math.min(L / 8, ...c.map(i => vigas.get(i).e1)), b2 = Math.min(L / 8, ...c.map(i => vigas.get(i).e2));
    for (const i of c) Object.assign(vigas.get(i), {b1, b2, L, viga: c[0]});
  }
  if (fora.size) avisos.push(`Vigas ${[...fora].join(', ')} ficam sob a laje mas não estão nela: não recebem a carga dela.`);
  return {vigas, avisos, v};
}
export const alturaMedia = lj => (lj.hf - 0.5 * (lj.hc || 0)) / 1000;
export const pesoLaje = lj => alturaMedia(lj) * RHO * G + (lj.hc > 0 ? (lj.forma ?? 0.1) : 0);        // kN/m2
const cfgDe = lj => {
  const c = {escorada: !!lj.escorada, stud_d_mm: lj.stud_d || 19, sc_constr_kNm2: lj.sc_constr ?? 1};
  if (lj.interacao === 'auto') c.eta_i = 'auto';
  if (lj.hc > 0) Object.assign(c, {passo_mm: lj.passo || 274, bF_mm: lj.bF || 137, ...(lj.pino_favoravel ? {pino_favoravel: true} : {})});
  return c;
};
// refaz secoes e cargas das lajes. Idempotente: sem mudanca, o JSON do modelo fica igual. Devolve {mudou, erros}
export function aplicarLajes(m) {
  const ls = m.lajes_mistas; if (!ls || !ls.length) return {mudou: false, erros: []};
  const antes = JSON.stringify([m.barras, m.cargas_barras, m.lajes_mistas, m.acoes]), nos = mapaNos(m), erros = [];
  const z = id => { const b = m.barras.find(x => x.id === id), x = b && geom(nos, b); return x ? x.z : null; };
  const ids = new Set(m.barras.map(b => b.id));
  for (const lj of ls) lj.barras = lj.barras.filter(i => ids.has(i));
  // copias e divisoes herdam a marca da laje: no mesmo nivel entram nela; em outro nivel ganham uma laje igual
  for (const b of m.barras) {
    const k = b.mista?.laje; if (!k) continue;
    const lj = ls.find(l => l.id === k); if (!lj) { delete b.mista; continue; }
    if (lj.barras.includes(b.id)) continue;
    const zb = z(b.id), irma = ls.find(l => l.origem === k && l.barras.length && Math.abs(z(l.barras[0]) - zb) < 0.05);
    if (!lj.barras.length || Math.abs(z(lj.barras[0]) - zb) < 0.05) lj.barras.push(b.id);
    else if (irma) irma.barras.push(b.id);
    else ls.push({...clone(lj), id: proxLaje(ls), origem: k, nome: '', barras: [b.id]});
  }
  m.lajes_mistas = ls.filter(l => l.barras.length);
  const novas = [], exist = new Set(m.lajes_mistas.map(l => l.id));
  for (const lj of m.lajes_mistas) {
    delete lj.origem;
    const r = faixas(m, lj);
    if (r.erro) { lj.erro = r.erro; erros.push(`Laje ${lj.nome || lj.id}: ${r.erro}`); novas.push(...m.cargas_barras.filter(c => c.laje === lj.id)); continue; }
    delete lj.erro;
    const porQ = {};
    const carga = (caso, q, id) => { if (!(q > 1e-6)) return; const k = caso + '|' + r3(q); (porQ[k] = porQ[k] || {caso, barra: [], q: [0, 0, -r3(q)], laje: lj.id}).barra.push(id); };
    for (const id of lj.barras) {
      const b = m.barras.find(x => x.id === id), v = r.vigas.get(id), bf = Math.max(1, Math.round((v.b1 + v.b2) * 1000));
      b.secao = montarMista({perfil: perfilAco(b.secao), hf: lj.hf, hc: lj.hc || 0, bf, fck: lj.fck, tipo: lj.tipo});
      b.mista = {laje: lj.id, b1_mm: Math.round(v.b1 * 1000), b2_mm: Math.round(v.b2 * 1000), trib_m: r3(v.trib), ...(v.borda != null ? {borda_mm: Math.round(v.borda * 1000)} : {}), cfg: cfgDe(lj)};
      if (/^C\d+$/i.test(b.material || '')) b.material = 'ASTM A572 GR50';
      if (m.peso_proprio) carga(m.peso_proprio, v.trib * pesoLaje(lj) - bf / 1000 * alturaMedia(lj) * RHO * G, id);     // o resto ja esta no peso da secao
      carga(lj.caso_cp || 'CP', v.trib * (lj.cp || 0), id); carga(lj.caso_sc || 'SC', v.trib * (lj.sc || 0), id);
    }
    m.acoes = m.acoes || {};
    if (lj.cp > 0 && !m.acoes[lj.caso_cp || 'CP']) m.acoes[lj.caso_cp || 'CP'] = {natureza: 'permanente', categoria: 'geral'};
    if (lj.sc > 0 && !m.acoes[lj.caso_sc || 'SC']) m.acoes[lj.caso_sc || 'SC'] = {natureza: 'variavel', categoria: lj.categoria || 'uso_comercial'};
    for (const c of Object.values(porQ)) { if (c.barra.length === 1) c.barra = c.barra[0]; novas.push(c); }
  }
  const livres = (m.cargas_barras || []).filter(c => !c.laje || !exist.has(c.laje) && delete c.laje);
  m.cargas_barras = [...novas, ...livres];
  return {mudou: JSON.stringify([m.barras, m.cargas_barras, m.lajes_mistas, m.acoes]) !== antes, erros};
}
export function proxLaje(ls) { let i = 1; while ((ls || []).some(l => l.id === 'L' + i)) i++; return 'L' + i; }
// tira a laje: as vigas voltam ao perfil de aco e as cargas dela somem
export function removerLaje(m, id) {
  const lj = (m.lajes_mistas || []).find(l => l.id === id); if (!lj) return;
  tirarDaLaje(m, lj.barras);
  m.lajes_mistas = m.lajes_mistas.filter(l => l.id !== id);
  m.cargas_barras = m.cargas_barras.filter(c => c.laje !== id);
}
function tirarDaLaje(m, ids) {
  const s = new Set(ids);
  for (const b of m.barras) if (s.has(b.id) && b.mista) { b.secao = perfilAco(b.secao); delete b.mista; }
  for (const l of m.lajes_mistas || []) l.barras = l.barras.filter(i => !s.has(i));
}
export const lajeDaBarra = (m, id) => (m.lajes_mistas || []).find(l => l.barras.includes(id));
// barras da mesma viga que b (resultado do calculo ou geometria)
export function vigaDe(m, b) {
  const ms = estado.RES?.ok && !estado.DESATUALIZADO && estado.RES.dim[b.id]?.mista;
  if (ms?.barras) return ms.barras;
  return cadeias(m, m.barras.filter(x => lerMista(x.secao)).map(x => x.id)).find(c => c.includes(b.id)) || [b.id];
}

// ============================================================ campos comuns
const op = (l, v) => l.map(([k, t]) => `<option value="${k}" ${String(k) === String(v) ? 'selected' : ''}>${t}</option>`).join('');
const FCKS = [20, 25, 30, 35, 40, 45, 50].map(f => [f, 'C' + f]);
export const camposConectores = (arm, ms = {}) => {
  const e = arm.eta_i, modo = e === 'auto' ? 'auto' : (e && +e < 1 ? 'manual' : 'completa'), eff = {...(ms.cfg || {}), ...arm};
  const mod = arm.eta_i === undefined && ms.cfg?.eta_i === 'auto' ? 'auto' : modo;
  return `<label title="Completa: pinos para a resistência total. Econômica: a menor quantidade que atende momento, flecha e o mínimo da norma.">Conectores<select data-cn="modo">${op([['completa', 'interação completa'], ['auto', 'econômica (mínimo que atende)'], ['manual', 'interação informada']], mod)}</select></label>
    <label data-cn-eta ${mod === 'manual' ? '' : 'hidden'}>Interação η (0,4 a 1)<input data-cn="eta" value="${mod === 'manual' ? vUN(+e) : '0.7'}"></label>
    <label>Pino Ø (mm)<select data-cn="d">${op([[16, '16'], [19, '19'], [22, '22']], eff.stud_d_mm || 19)}</select></label>
    <label>Altura do pino (mm)<input data-cn="h" value="${arm.stud_h_mm || ''}" placeholder="auto${ms.stud_h_mm ? ` (${ms.stud_h_mm})` : ''}"></label>
    <label>Pinos por linha<select data-cn="nf">${op([['', `auto${ms.stud_nf ? ` (${ms.stud_nf})` : ''}`], [1, '1'], [2, '2'], [3, '3']], arm.stud_nf || '')}</select></label>
    <label>Espaçamento (mm)<input data-cn="s" value="${arm.stud_esp_mm || ''}" placeholder="auto${ms.stud_esp_mm ? ` (${ms.stud_esp_mm})` : ''}"></label>
    <label title="Descontada da flecha até o valor da flecha das cargas permanentes">Contraflecha (mm)<input data-cn="cf" value="${arm.contraflecha_mm || ''}" placeholder="0"></label>
    <label class="lm-ck"><input type="checkbox" data-cn="esc" ${eff.escorada ? 'checked' : ''}> escorada na concretagem</label>`;
};
export function ligarConectores(el) { const s = $('[data-cn="modo"]', el); if (s) s.addEventListener('change', () => { $('[data-cn-eta]', el).hidden = s.value !== 'manual'; }); }
export function lerConectores(el, arm) {
  const v = k => $(`[data-cn="${k}"]`, el), a = {...arm}, modo = v('modo').value, n = (k, campo) => { const x = num(v(k).value); if (x > 0) a[campo] = x; else delete a[campo]; };
  if (modo === 'auto') a.eta_i = 'auto'; else a.eta_i = modo === 'manual' ? Math.min(1, Math.max(0.4, num(v('eta').value) || 0.7)) : 1;
  a.stud_d_mm = +v('d').value; n('h', 'stud_h_mm'); n('nf', 'stud_nf'); n('s', 'stud_esp_mm'); n('cf', 'contraflecha_mm'); a.escorada = v('esc').checked;
  return a;
}
export function memoriaHTML(ms) {
  return (ms.memoria || []).map(([t, l]) => `<h4>${esc(t)}</h4><table class="lm-mem">${l.map(([g, v, i]) => `<tr><td>${esc(g)}</td><td class="num">${esc(v)}</td><td class="dica">${esc(i)}</td></tr>`).join('')}</table>`).join('');
}
const abrirMemoria = (ms, tit) => { modal(`Memória de cálculo: ${tit}`, `<div class="dica">NBR 8800:2024, Anexo L (vigas mistas) e Anexo B (deslocamentos). Resultado para conferência do responsável técnico.</div>${memoriaHTML(ms)}
    ${ms.avisos?.length || ms.observacoes?.length ? `<h4>Avisos</h4><ul class="lm-av">${[...(ms.avisos || []), ...(ms.observacoes || [])].map(a => `<li>${esc(a)}</li>`).join('')}</ul>` : ''}`, null); $('#modal .caixa').classList.add('larga'); };

// secao transversal em escala (mm)
export function desenhoSecao(o) {
  const hf = o.hf || 120, hc = Math.min(o.hc || 0, hf - 20), par = o.tipo === 'par', d = o.d || 300, bfp = o.bfp || 150, W = 900, H = hf + d + 40, y = v => 20 + v;
  let laje = `<rect x="0" y="${y(0)}" width="${W}" height="${hf}" class="c"/>`;
  if (hc > 0 && par) {
    let p = `M0 ${y(0)}H${W}V${y(hf - hc)}`; const ps = o.passo || 274, bF = o.bF || 137;
    for (let k = 1; k >= -1; k--) { const c = W / 2 + k * ps; p += `H${c + bF / 2 + 15}L${c + bF / 2 - 15} ${y(hf)}H${c - bF / 2 + 15}L${c - bF / 2 - 15} ${y(hf - hc)}`; }
    laje = `<path d="${p}H0Z" class="c"/>`;
  } else if (hc > 0) laje += `<path d="M0 ${y(hf - hc)}H${W}" class="f"/>`;
  const m = W / 2, t = 12, yt = y(hf), ps = o.h || Math.max(80, hc + 45);
  return `<svg class="lm-sec" viewBox="-10 0 ${W + 20} ${H}" role="img" aria-label="seção da viga mista">${laje}
    <path class="a" d="M${m - bfp / 2} ${yt}h${bfp}v${t}h${-(bfp - 8) / 2}v${d - 2 * t}h${(bfp - 8) / 2}v${t}h${-bfp}v${-t}h${(bfp - 8) / 2}v${-(d - 2 * t)}h${-(bfp - 8) / 2}z"/>
    <path class="p" d="M${m - 9} ${yt}v${-ps + 10}h-7v-10h32v10h-7v${ps - 10}z"/>
    <text x="12" y="${y(hc ? Math.max(24, (hf - hc) / 2 + 8) : hf / 2 + 8)}">${hf} mm${hc ? ` (fôrma ${hc})` : ''}</text></svg>`;
}
const DIM = {};                                          // altura e mesa dos perfis, para o desenho
async function dims(p) { if (!DIM[p]) { try { const r = await api('/api/perfil?nome=' + encodeURIComponent(p)); DIM[p] = {d: r.dims_mm?.[0], bfp: r.dims_mm?.[1]}; } catch { DIM[p] = {}; } } return DIM[p]; }

// ============================================================ janela da laje
const CATS = [['uso_residencial', 'residencial'], ['uso_comercial', 'comercial, escritório, público'], ['deposito', 'depósito, garagem, oficina'], ['cobertura', 'cobertura']];
let ULT = null;
export function abrirLaje(id) {
  const M = estado.M; if (!M) return status('Abra ou crie um modelo primeiro.', 'erro');
  const sel = [...CAD.selB], edit = (M.lajes_mistas || []).find(l => l.id === (typeof id === 'string' ? id : null)) || (sel.length && sel.every(i => lajeDaBarra(M, i) && lajeDaBarra(M, i) === lajeDaBarra(M, sel[0])) ? lajeDaBarra(M, sel[0]) : null);
  const ids = edit ? edit.barras : sel, grupos = gruposDirecao(M, ids);
  if (!grupos.length) {
    const ls = M.lajes_mistas || [];
    if (!ls.length) return status('Selecione as vigas em que a laje se apoia (clique com Shift ou janela) e chame Laje mista de novo.', 'erro');
    modal('Lajes mistas', `<div class="dica">Para criar outra, selecione as vigas antes.</div>${ls.map(l => `<div class="cgb-auto"><span><b>${esc(l.nome || l.id)}</b> · ${l.hf} mm C${l.fck} · ${l.barras.length} barra(s)${l.erro ? ` · <span style="color:#c62828">${esc(l.erro)}</span>` : ''}</span><button type="button" class="btn mini" data-l="${esc(l.id)}">Editar</button></div>`).join('')}`, null);
    $$('#modal-corpo [data-l]').forEach(b => b.onclick = () => abrirLaje(b.dataset.l)); return;
  }
  const o = {tipo: 'macica', hf: 120, hc: 0, fck: 25, passo: 274, bF: 137, borda: 0.15, cp: 1.5, sc: 2, caso_cp: 'CP', caso_sc: 'SC', categoria: 'uso_comercial', escorada: false, sc_constr: 1, interacao: 'completa', stud_d: 19, forma: 0.1, ...(ULT || {}), ...(edit ? clone(edit) : {})};
  if (M.acoes?.[o.caso_sc]?.categoria && CATS.some(c => c[0] === M.acoes[o.caso_sc].categoria)) o.categoria = M.acoes[o.caso_sc].categoria;
  const Lu = v => vUN(UN.L(v)), eixo = g => ({x: 'X', y: 'Y'}[g.eixo]);
  modal(edit ? `Laje mista ${edit.nome || edit.id}` : 'Laje mista', `<div class="lm-topo"><div class="form">
      ${grupos.length > 1 ? `<label class="larga">Vigas que recebem a laje<select id="lm-dir">${grupos.map((g, i) => `<option value="${i}">direção ${eixo(g)}: ${g.n} viga${g.n > 1 ? 's' : ''}</option>`).join('')}</select></label>` : ''}
      <label class="larga">Tipo de laje<select id="lm-tipo">${op([['macica', 'maciça, moldada no local'], ['perp', 'steel deck, nervuras perpendiculares à viga'], ['par', 'steel deck, nervuras paralelas à viga']], o.tipo)}</select></label>
      <label>Espessura total (mm)<input id="lm-hf" value="${o.hf}"></label><label>Concreto<select id="lm-fck">${op(FCKS, o.fck)}</select></label>
      <label data-deck>Altura da nervura (mm)<input id="lm-hc" value="${o.hc || 75}"></label><label data-deck title="Distância entre nervuras: catálogo da fôrma">Passo das nervuras (mm)<input id="lm-passo" value="${o.passo}"></label>
      <label data-deck title="Largura média da nervura: catálogo da fôrma">Largura da nervura (mm)<input id="lm-bF" value="${o.bF}"></label><label data-deck class="lm-ck" title="Rp = 0,75 em vez de 0,60. Vale se o pino ficar a 50 mm ou mais da alma da nervura, no lado do meio do vão (NBR 8800 L.4.2.1.3)."><input type="checkbox" id="lm-fav" ${o.pino_favoravel ? 'checked' : ''}> pino em posição favorável</label>
      <label title="Do eixo da viga de borda até o fim da laje">Balanço na borda (${UN.l})<input id="lm-borda" value="${Lu(o.borda)}"></label>
    </div><div id="lm-des"></div></div>
    <h4>Cargas sobre a laje <span class="dica">kN/m², sem o peso da laje, que já é automático</span></h4><div class="form">
      <label>Permanente (revestimento, forro, paredes)<input id="lm-cp" value="${vUN(o.cp)}"></label><label>Sobrecarga de uso<input id="lm-sc" value="${vUN(o.sc)}"></label>
      <label>Caso da permanente<input id="lm-ccp" list="lista-casos" value="${esc(o.caso_cp)}"></label><label>Caso da sobrecarga<input id="lm-csc" list="lista-casos" value="${esc(o.caso_sc)}"></label>
      <label class="larga">Uso (combinações)<select id="lm-cat">${op(CATS, o.categoria)}</select></label></div>
    <h4>Execução e conectores</h4><div class="form">
      <label>Conectores<select id="lm-int">${op([['completa', 'interação completa'], ['auto', 'econômica (mínimo que atende)']], o.interacao)}</select></label><label>Pino Ø (mm)<select id="lm-d">${op([[16, '16'], [19, '19'], [22, '22']], o.stud_d)}</select></label>
      <label class="lm-ck"><input type="checkbox" id="lm-esc" ${o.escorada ? 'checked' : ''}> vigas escoradas na concretagem</label><label title="Usada na verificação do perfil sozinho, antes de o concreto curar">Sobrecarga de construção (kN/m²)<input id="lm-scc" value="${vUN(o.sc_constr)}"></label></div>
    <div id="lm-aviso" class="aviso" hidden></div><div id="lm-tab"></div>
    ${edit ? '<div class="botoes" style="margin-top:8px"><button type="button" class="btn perigo" id="lm-rem">Remover a laje</button></div>' : ''}`, async () => {
    const {lj, r} = ler(); if (r.erro) throw new Error(r.erro);
    if (!(lj.hf >= 50)) throw new Error('Informe a espessura da laje em mm.');
    if (lj.hc > 0 && lj.hf - lj.hc < 50) throw new Error('São precisos pelo menos 50 mm de concreto acima da fôrma (NBR 8800 L.2.6.1).');
    if (lj.hc > 75) throw new Error('Nervura maior que 75 mm: fora do Anexo L da NBR 8800.');
    if (lj.caso_cp === lj.caso_sc) throw new Error('Use casos diferentes para a permanente e a sobrecarga.');
    if ([lj.caso_cp, lj.caso_sc].includes(M.peso_proprio)) throw new Error(`"${M.peso_proprio}" é o peso próprio: use outro nome de caso.`);
    for (const s of new Set(lj.barras.map(i => perfilAco(M.barras.find(b => b.id === i).secao)))) try { await api('/api/perfil?nome=' + encodeURIComponent(`VMISTA ${s} + 120x1000`)); } catch (e) { throw new Error(`Perfil "${s}": ${e.message}`); }
    salvarEstado();
    M.lajes_mistas = M.lajes_mistas || [];
    if (edit) { tirarDaLaje(M, edit.barras.filter(i => !lj.barras.includes(i))); Object.assign(edit, lj); for (const k of ['hc', 'pino_favoravel']) if (!lj[k]) delete edit[k]; }
    else { tirarDaLaje(M, lj.barras.filter(i => lajeDaBarra(M, i))); M.lajes_mistas.push({id: proxLaje(M.lajes_mistas), nome: '', ...lj}); }
    if ($('#lm-tirar')?.checked) { const s = new Set(lj.barras); for (const k of ['cargas_barras', 'cargas_pontuais']) M[k] = (M[k] || []).map(c => c.laje ? c : ({...c, barra: (Array.isArray(c.barra) ? c.barra : [c.barra]).filter(i => !s.has(i))})).filter(c => !Array.isArray(c.barra) || c.barra.length).map(c => Array.isArray(c.barra) && c.barra.length === 1 ? {...c, barra: c.barra[0]} : c); }
    const {barras, erro, ...g} = lj; ULT = g;
    if (M.acoes?.[lj.caso_sc]) M.acoes[lj.caso_sc] = {...M.acoes[lj.caso_sc], natureza: 'variavel', categoria: lj.categoria};
    if (M.acoes?.[M.peso_proprio]?.categoria === 'metalica') { M.acoes[M.peso_proprio].categoria = 'moldada_local'; }     // o peso proprio passa a incluir concreto
    if (estado.DISCIPLINAS) estado.DISCIPLINAS.mista = true;
    depois(`Laje mista em ${lj.barras.length} barra(s). Calcule (F5) para dimensionar as vigas e os conectores. Ctrl+Z desfaz.`);
  }, edit ? 'Aplicar' : 'Criar laje');
  $('#modal .caixa').classList.add('larga');
  const v = k => $('#lm-' + k);
  function ler() {
    const tipo = v('tipo').value, deck = tipo !== 'macica', g = grupos[+(v('dir')?.value || 0)];
    const lj = {tipo, hf: num(v('hf').value), fck: +v('fck').value, passo: num(v('passo').value) || 274, bF: num(v('bF').value) || 137, borda: UN.iL(num(v('borda').value)), cp: num(v('cp').value), sc: num(v('sc').value),
      caso_cp: v('ccp').value.trim() || 'CP', caso_sc: v('csc').value.trim() || 'SC', categoria: v('cat').value, escorada: v('esc').checked, sc_constr: num(v('scc').value), interacao: v('int').value, stud_d: +v('d').value, forma: o.forma,
      ...(deck ? {hc: num(v('hc').value) || 75, ...(v('fav').checked ? {pino_favoravel: true} : {})} : {}), barras: [...g.ids]};
    return {lj, r: faixas(M, lj)};
  }
  async function previa() {
    const {lj, r} = ler(), av = v('aviso');
    $$('#modal-corpo [data-deck]').forEach(e => e.hidden = lj.tipo === 'macica');
    if (r.erro) { av.hidden = false; av.textContent = r.erro; v('tab').innerHTML = ''; }
    else {
      const vigas = cadeias(M, lj.barras).map(c => [c, r.vigas.get(c[0])]), rig = new Set(), s = new Set(lj.barras), tem = [...(M.cargas_barras || []), ...(M.cargas_pontuais || [])].filter(c => !c.laje && (Array.isArray(c.barra) ? c.barra : [c.barra]).some(i => s.has(i)));
      for (const [c] of vigas) { const cont = {}; for (const i of c) { const b = M.barras.find(x => x.id === i); for (const n of [b.ni, b.nf]) cont[n] = [...(cont[n] || []), b]; } if (Object.entries(cont).some(([n, l]) => l.length === 1 && !lib(l[0], +n) && M.barras.filter(x => x.ni === +n || x.nf === +n).length > 1)) rig.add(c[0]); }
      const msgs = [...r.avisos]; if (rig.size) msgs.push(`${rig.size} viga(s) com ponta rígida: aparece momento negativo no apoio, onde só o perfil resiste. Se a ligação for flexível, rotule as pontas.`);
      if (!M.peso_proprio) msgs.push('O peso próprio está desligado neste modelo: o peso da laje não entrará nas combinações.');
      av.hidden = !msgs.length && !tem.length;
      const marcado = v('tirar')?.checked;
      av.innerHTML = msgs.map(esc).join('<br>') + (tem.length ? `${msgs.length ? '<br>' : ''}<label><input type="checkbox" id="lm-tirar" ${marcado ? 'checked' : ''}> Estas vigas já têm ${tem.length} carga(s) (${[...new Set(tem.map(c => esc(c.caso)))].join(', ')}). Remover e usar só as da laje.</label>` : '');
      const pl = pesoLaje(lj);
      v('tab').innerHTML = `<table class="lm-mem"><tr><th>Viga (barras)</th><th>Perfil</th><th>Vão</th><th>Faixa</th><th>b colab.</th><th>Laje</th><th>Perm.</th><th>Sobrec.</th></tr>${vigas.slice(0, 40).map(([c, q]) => `<tr><td>${c.length > 3 ? `${c[0]}…${c[c.length - 1]}` : c.join(', ')}${q.borda != null ? ' <span class="dica">borda</span>' : ''}</td><td>${esc(perfilAco(M.barras.find(b => b.id === c[0]).secao))}</td><td class="num">${fmt(UN.L(q.L), 2)} ${UN.l}</td><td class="num">${fmt(UN.L(q.trib), 2)} ${UN.l}</td><td class="num">${fmt(UN.L(q.b1 + q.b2), 2)} ${UN.l}</td>${[pl, lj.cp, lj.sc].map(x => `<td class="num">${fmt(UN.Q(x * q.trib), 2)}</td>`).join('')}</tr>`).join('')}</table>
        <div class="dica">${vigas.length > 40 ? `Mais ${vigas.length - 40} vigas. ` : ''}Cargas em ${UN.q}. Peso da laje: ${fmt(pl, 2)} kN/m².</div>`;
    }
    const p = r.vigas ? perfilAco(M.barras.find(b => b.id === lj.barras[0]).secao) : '', q = p ? await dims(p) : {};
    if (v('des')) v('des').innerHTML = desenhoSecao({...lj, ...q});
  }
  $('#modal-corpo').oninput = previa; previa();
  if (edit && v('rem')) v('rem').onclick = () => { salvarEstado(); removerLaje(M, edit.id); $('#modal').hidden = true; depois('Laje removida: as vigas voltaram ao perfil de aço.'); };
}
function depois(msg) {
  const r = aplicarLajes(estado.M);
  renderBarras(); renderCargas(); renderAcoes(); alterado(false); atualizarSelecao(true); renderSelecao(); desenhar();
  status(r.erros[0] || msg, r.erros.length ? 'erro' : '');
}

// ============================================================ janela para lancar viga mista isolada
let ULTV = {perfil: 'W 250 x 32.7', tipo: 'macica', hf: 120, hc: 75, fck: 25, bf: 1500};
const camposSecao = (o, comPerfil = true) => `${comPerfil ? `<label class="larga">Perfil de aço<input data-vm="perfil" list="lista-perfis-metalica" value="${esc(o.perfil)}" autocomplete="off"></label>` : ''}
    <label class="larga">Tipo de laje<select data-vm="tipo">${op([['macica', 'maciça'], ['perp', 'steel deck, nervuras perpendiculares'], ['par', 'steel deck, nervuras paralelas']], o.tipo)}</select></label>
    <label>Espessura total (mm)<input data-vm="hf" value="${o.hf}"></label><label data-deck ${o.tipo === 'macica' ? 'hidden' : ''}>Nervura (mm)<input data-vm="hc" value="${o.hc || 75}"></label>
    <label title="Distância entre vigas. O cálculo limita a 1/4 do vão (NBR 8800 L.2.2.1.1).">Largura da laje (mm)<input data-vm="bf" value="${o.bf}"></label><label>Concreto<select data-vm="fck">${op(FCKS, o.fck)}</select></label>`;
function lerSecao(el, o) {
  const v = k => $(`[data-vm="${k}"]`, el), t = v('tipo').value;
  const s = {perfil: v('perfil') ? v('perfil').value.trim() : o.perfil, tipo: t, hf: num(v('hf').value), hc: t === 'macica' ? 0 : num(v('hc').value) || 75, bf: num(v('bf').value), fck: +v('fck').value};
  if (!aceitaMista(s.perfil)) throw new Error('Viga mista exige perfil I ou W.');
  if (!(s.hf >= 50) || !(s.bf >= 200)) throw new Error('Informe espessura (50 mm ou mais) e largura da laje (200 mm ou mais).');
  if (s.hc && s.hf - s.hc < 50) throw new Error('São precisos pelo menos 50 mm de concreto acima da fôrma.');
  return s;
}
export function abrirVigaMista() {
  if (!estado.M) return status('Abra ou crie um modelo primeiro.', 'erro');
  modal('Lançar viga mista', `<div class="dica">Para um piso inteiro é melhor lançar as vigas só com o perfil e usar <b>Laje mista</b>: a largura e as cargas saem do espaçamento real.</div>
    <div class="lm-topo"><div class="form">${camposSecao(ULTV)}</div><div id="lm-des"></div></div>`, async () => {
    const o = lerSecao($('#modal-corpo'), ULTV), nome = montarMista(o);
    try { await api('/api/perfil?nome=' + encodeURIComponent(nome)); } catch (e) { throw new Error(`Perfil "${o.perfil}": ${e.message}`); }
    ULTV = {...o, hc: o.hc || 75};
    CAD.iniciarBarraDisciplina('mista', nome, 'ASTM A572 GR50'); status(`Lançando ${nome}: clique o 1º ponto.`);
  }, 'Desenhar');
  $('#modal .caixa').classList.add('larga');
  const c = $('#modal-corpo'), pv = async () => {
    const t = $('[data-vm="tipo"]', c).value; $$('[data-deck]', c).forEach(e => e.hidden = t === 'macica');
    const g = k => num($(`[data-vm="${k}"]`, c).value), q = await dims($('[data-vm="perfil"]', c).value.trim());
    if ($('#lm-des')) $('#lm-des').innerHTML = desenhoSecao({tipo: t, hf: g('hf'), hc: t === 'macica' ? 0 : g('hc'), ...q});
  };
  c.oninput = pv; pv();
}

// ============================================================ cartao da viga mista no painel Selecao
function cartaoViga(b) {
  const o = lerMista(b.secao), lj = lajeDaBarra(estado.M, b.id), div = document.createElement('div'); div.className = 'cartao lm-cartao';
  const res = estado.RES?.ok && estado.RES.dim[b.id]?.mista, viga = vigaDe(estado.M, b), arm = b.armadura || {}, base = {...(res || {}), cfg: b.mista?.cfg};
  const tipo = o.hc > 0 ? (o.par ? 'par' : 'perp') : 'macica';
  div.innerHTML = `<h3>Viga mista ${viga.length > 1 ? `<span class="dica">barras ${viga.length > 4 ? `${viga[0]}…${viga[viga.length - 1]}` : viga.join(', ')}</span>` : ''}</h3>
    ${lj ? `<div class="cgb-auto"><span>Laje ${esc(lj.nome || lj.id)}: ${lj.hf} mm C${lj.fck}, faixa ${fmt(UN.L(b.mista?.trib_m || 0), 2)} ${UN.l}, b = ${fmt(UN.L(o.bf / 1000), 2)} ${UN.l}</span><button type="button" class="btn mini" data-ac="laje">Editar laje</button></div>` : ''}
    <div class="form">${lj ? `<label class="larga">Perfil de aço<input data-vm="perfil" list="lista-perfis-metalica" value="${esc(o.perfil)}" autocomplete="off"></label>` : camposSecao({...o, tipo})}</div>
    <details ${Object.keys(arm).length ? 'open' : ''}><summary>Conectores, escoramento e contraflecha</summary><div class="form" data-cns>${camposConectores(arm, base)}</div>
      ${Object.keys(arm).length ? '<button type="button" class="btn mini" data-ac="auto">Voltar ao automático</button>' : ''}</details>
    ${res ? '<button type="button" class="btn" data-ac="mem" style="width:100%;margin-top:6px">Memória de cálculo</button>' : ''}`;
  const todas = f => estado.M.barras.filter(x => viga.includes(x.id)).forEach(f);
  const mudar = (fn, msg) => { salvarEstado(); fn(); depois(msg); };
  $$('[data-vm]', div).forEach(e => e.onchange = async () => {
    try {
      if (lj) {
        const p = e.value.trim(); if (!aceitaMista(p)) throw new Error('Viga mista exige perfil I ou W.');
        await api('/api/perfil?nome=' + encodeURIComponent(p)); return mudar(() => todas(x => { x.secao = montarMista({...lerMista(x.secao), perfil: p}); }), `Perfil da viga: ${p}.`);
      }
      const s = lerSecao(div, o); await api('/api/perfil?nome=' + encodeURIComponent(montarMista(s)));
      mudar(() => todas(x => { x.secao = montarMista(s); }), 'Viga mista alterada.');
    } catch (er) { avisar(er.message); renderSelecao(); }
  });
  ligarConectores(div);
  $$('[data-cn]', div).forEach(e => e.addEventListener('change', () => { if (e.dataset.cn === 'modo' && e.value === 'manual') return; mudar(() => { const a = lerConectores($('[data-cns]', div), arm); todas(x => { x.armadura = {...(x.armadura || {}), ...a}; for (const k of Object.keys(x.armadura)) if (!(k in a)) delete x.armadura[k]; }); }, 'Conectores alterados. Calcule de novo (F5).'); }));
  const ac = k => $(`[data-ac="${k}"]`, div);
  if (ac('laje')) ac('laje').onclick = () => abrirLaje(lj.id);
  if (ac('auto')) ac('auto').onclick = () => mudar(() => todas(x => { delete x.armadura; }), 'Conectores no automático.');
  if (ac('mem')) ac('mem').onclick = () => abrirMemoria(res, `viga ${viga.join(', ')}`);
  return div;
}
function inserirCartoes() {
  const el = $('#selecao'), M = estado.M; if (!el || !M) return;
  if (CAD.selB.size > 1) {
    const ids = [...CAD.selB], g = gruposDirecao(M, ids); if (!g.length || !g[0].ids.every(i => aceitaMista(M.barras.find(b => b.id === i).secao))) return;
    const lj = lajeDaBarra(M, ids[0]), div = document.createElement('div'); div.className = 'cartao';
    div.innerHTML = `<h3>Laje mista</h3><div class="dica">${lj ? `Laje ${esc(lj.nome || lj.id)} em ${lj.barras.length} barra(s).` : 'Uma laje sobre estas vigas: largura colaborante e cargas pelo espaçamento.'}</div><button type="button" class="btn primario" style="width:100%;margin-top:6px">${lj ? 'Editar laje' : 'Criar laje mista'}</button>`;
    $('button', div).onclick = () => abrirLaje(lj?.id); el.appendChild(div); return;
  }
  if (estado.SEL?.tipo !== 'barra') return;
  const b = M.barras.find(x => x.id === estado.SEL.id); if (!b || !lerMista(b.secao)) return;
  const inp = $('#sb-secao', el); if (inp) inp.closest('label').hidden = true;                    // o formulario substitui o codigo
  const c = cartaoViga(b), prim = $('.cartao', el); if (prim) prim.after(c); else el.appendChild(c);
}
// faixa da laje no desenho, quando a viga dela esta selecionada
function desenharFaixas() {
  const M = estado.M, ls = new Set(); if (!M?.lajes_mistas?.length) return;
  for (const i of CAD.selB) { const l = lajeDaBarra(M, i); if (l) ls.add(l); }
  if (estado.SEL?.tipo === 'barra') { const l = lajeDaBarra(M, estado.SEL.id); if (l) ls.add(l); }
  const ctx = getCtx(), nos = mapaNos();
  for (const l of ls) {
    const r = faixas(M, l); if (r.erro) continue;
    for (const [id, v] of r.vigas) {
      const g = geom(nos, M.barras.find(b => b.id === id)), n = r.v;
      const p = [[g.a, v.e1], [g.f, v.e1], [g.f, -v.e2], [g.a, -v.e2]].map(([q, d]) => proj([q.x + n[0] * d, q.y + n[1] * d, q.z]));
      ctx.beginPath(); p.forEach((q, i) => i ? ctx.lineTo(q[0], q[1]) : ctx.moveTo(q[0], q[1])); ctx.closePath();
      ctx.fillStyle = 'rgba(15,118,110,.13)'; ctx.fill(); ctx.strokeStyle = 'rgba(15,118,110,.45)'; ctx.lineWidth = 1; ctx.setLineDash([]); ctx.stroke();
    }
  }
}
let ERRO_ANT = '';
export function initLajeMista() {
  estado.ACOES_EXTRA['laje-mista'] = abrirLaje; estado.ACOES_EXTRA['viga-mista'] = abrirVigaMista;
  def(['LAJEMISTA', 'LM'], () => ({inicio() { this.feito = true; setTimeout(abrirLaje, 0); }}), 'laje mista sobre as vigas selecionadas');
  def(['VIGAMISTA', 'VM'], () => ({inicio() { this.feito = true; setTimeout(abrirVigaMista, 0); }}), 'lança uma viga mista isolada');
  hooks.antesAlterado.push(() => {
    const r = aplicarLajes(estado.M), e = r.erros.join(' ');
    if (r.mudou) { renderBarras(); renderCargas(); }
    if (e && e !== ERRO_ANT) status(e, 'erro'); ERRO_ANT = e;
  });
  hooks.posRenderSelecao.push(inserirCartoes);
  hooks.preSobreposicao.push(desenharFaixas);
}
