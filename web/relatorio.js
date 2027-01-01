// CalcMetal - relatorio grafico (aba Relatorio + janela de impressao)
// Monta HTML autocontido a partir do resultado do calculo (RES) e do modelo (M).
import { estado, api, status, baixar } from './estado.js';
import { UN, unTxt } from './unidades.js';
import { memoriaVentoHTML } from './memoria_vento.js';

export const REL = {env: null, html: ''};

const REL_CSS = `
.rel{--sup:#fcfcfb;--t1:#0b0b0b;--t2:#52514e;--t3:#898781;--grade:#e1e0d9;--eixo:#c3c2b7;--borda:rgba(11,11,11,.10);
  --s1:#2a78d6;--s2:#eb6834;--s8:#e34948;--bom:#0ca30c;--alerta:#fab219;--critico:#d03b3b;--txtbom:#006300;
  font-family:system-ui,-apple-system,"Segoe UI",sans-serif;color:var(--t1);font-size:12.5px;line-height:1.4}
.rel *{box-sizing:border-box}
.rel h1{font-size:18px;margin:0 0 2px}.rel .sub{color:var(--t2);font-size:12px;margin-bottom:12px}
.rel section{background:var(--sup);border:1px solid var(--borda);border-radius:8px;padding:12px 14px;margin-bottom:12px;break-inside:avoid}
.rel h2{font-size:14px;margin:0 0 2px}.rel h2 small{font-weight:400;color:var(--t3);font-size:11.5px;margin-left:6px}
.rel .exp{color:var(--t2);font-size:11.5px;margin:0 0 10px}
.rel .tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px}
.rel .tile{border:1px solid var(--borda);border-radius:8px;padding:8px 10px;background:#fff}
.rel .tile .l{color:var(--t2);font-size:11.5px}.rel .tile .v{font-size:20px;font-weight:600;margin:2px 0}
.rel .tile .d{color:var(--t3);font-size:11px}
.rel .st{display:inline-flex;align-items:center;gap:4px;font-weight:600;white-space:nowrap}
.rel .st i{display:inline-grid;place-items:center;width:15px;height:15px;border-radius:50%;color:#fff;font-style:normal;font-size:10px}
.rel .st.ok i{background:var(--bom)}.rel .st.ok{color:var(--txtbom)}
.rel .st.at i{background:var(--alerta);color:#0b0b0b}.rel .st.at{color:#8a5a00}
.rel .st.no i{background:var(--critico)}.rel .st.no{color:var(--critico)}
.rel .avisos{margin:10px 0 0;padding:8px 10px 8px 26px;background:#fff8e6;border:1px solid #f3d58b;border-radius:6px;font-size:11.5px;color:#5b4300}
.rel .leg{display:flex;flex-wrap:wrap;gap:4px 14px;color:var(--t2);font-size:11.5px;margin:0 0 8px}
.rel .leg span{display:inline-flex;align-items:center;gap:5px}.rel .leg b{display:inline-block;width:12px;height:4px;border-radius:2px}
.rel .leg .ref{width:2px;height:12px;border-radius:0}
/* barras horizontais em HTML (o texto nao escala com o grafico) */
.rel .hb{display:grid;grid-template-columns:minmax(70px,max-content) 1fr max-content;gap:5px 8px;align-items:center}
.rel .vals{display:flex;flex-direction:column;gap:2px;padding:2px 0}
.rel .vals .val{height:10px;line-height:10px;font-size:10.5px}.rel .vals .val.g{height:14px;line-height:14px;font-size:11px}
.rel .refrot{position:absolute;bottom:0;transform:translateX(-50%);font-size:10.5px;color:var(--critico);white-space:nowrap}
.rel .hb .rot{color:var(--t2);font-size:11.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:190px;text-align:right}
.rel .hb .rot b{color:var(--t1);font-weight:600}
.rel .trilho{position:relative;display:flex;flex-direction:column;gap:2px;padding:2px 0;cursor:default}
.rel .lin{display:flex;align-items:center;gap:6px;height:10px}
.rel .bar{height:8px;border-radius:0 4px 4px 0;min-width:1px}
.rel .bar.g{height:12px}.rel .lin.g{height:14px}
.rel .val{font-size:11px;color:var(--t2);white-space:nowrap;font-variant-numeric:tabular-nums}
.rel .area{position:relative}
.rel .refl{position:absolute;top:0;bottom:0;width:0;border-left:1.5px solid var(--critico);pointer-events:none}
.rel .eixo-x{display:flex;justify-content:space-between;color:var(--t3);font-size:10.5px;margin-top:3px;font-variant-numeric:tabular-nums}
.rel table{width:100%;border-collapse:collapse;font-size:11.5px;font-variant-numeric:tabular-nums}
.rel th{text-align:left;color:var(--t2);font-weight:600;border-bottom:1px solid var(--eixo);padding:4px 5px;white-space:nowrap}
.rel td{padding:3px 5px;border-bottom:1px solid var(--grade);vertical-align:top}
.rel td.n,.rel th.n{text-align:right}
.rel .tab-wrap{overflow-x:auto}
.rel details{margin-top:8px}.rel summary{cursor:pointer;color:var(--s1);font-size:12px;font-weight:600}
.rel .cartoes{display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:10px}
.rel .cartao-b{border:1px solid var(--borda);border-radius:8px;padding:10px;background:#fff;break-inside:avoid}
.rel .cartao-b h3{font-size:13px;margin:0 0 2px;display:flex;justify-content:space-between;gap:8px}
.rel .kv2{display:grid;grid-template-columns:repeat(3,1fr);gap:2px 10px;font-size:11.5px;margin:6px 0}
.rel .kv2 div span{color:var(--t3);margin-right:4px}
.rel table.sdrd td,.rel table.sdrd th{padding:3px 4px}.rel table.sdrd .st{font-size:11px}
.rel table.verif-tab th.grp{text-align:center;border-bottom:1px solid var(--grade)}
.rel table.verif-tab th.sd,.rel table.verif-tab td.sd{border-left:1px solid var(--grade)}
.rel table.verif-tab td.sd{font-weight:600}.rel table.verif-tab td.rd{color:var(--t2)}
.rel .mini{font-size:10px;color:var(--t3)}
.rel .critico{background:#f4f8fe;border:1px solid #d5e4f7;border-radius:6px;padding:6px 8px;margin:6px 0;font-size:11.5px}
.rel .critico .kv2{margin:4px 0 2px}
.rel .diag{position:relative;margin:4px 0 2px}
.rel .diag .tit{display:flex;justify-content:space-between;font-size:11px;color:var(--t2)}
.rel .diag .tit b{color:var(--t1)}
.rel .diag svg{display:block;width:100%;height:70px;overflow:visible}
.rel .diag .cruz{position:absolute;top:16px;bottom:0;width:0;border-left:1px solid var(--t3);display:none;pointer-events:none}
.rel .grid2{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:12px}
.rel pre{font-family:Consolas,"Cascadia Mono",monospace;font-size:10.5px;white-space:pre;overflow:auto;background:#f6f6f4;padding:8px;border-radius:6px}
.rel-dica{position:fixed;z-index:9999;pointer-events:none;background:#0b0b0b;color:#fff;font:11.5px system-ui,"Segoe UI",sans-serif;
  padding:6px 8px;border-radius:6px;box-shadow:0 4px 14px rgba(0,0,0,.25);max-width:280px;white-space:pre-line;display:none}
.rel-sumario{display:flex;flex-wrap:wrap;gap:4px 14px;margin:6px 0 12px;font-size:12px}.rel-sumario a{color:inherit;text-decoration:none;border-bottom:1px dotted currentColor}
@media print{.rel section,.rel .cartao-b{break-inside:avoid}.rel details{display:block}.rel details>*{display:block}
  .rel-sem-print{display:none!important}body{background:#fff!important}}
`;

const rf = (v, d = 2) => (v === null || v === undefined || !isFinite(v)) ? '—' : Number(v).toLocaleString('pt-BR', {minimumFractionDigits: d, maximumFractionDigits: d});
const re = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const LIM_ALERTA = 0.85;
// numero na unidade da interface com casas decimais pelo tamanho (kgf/cm geram ordens de grandeza diferentes)
const rfS = v => (v === null || v === undefined || !isFinite(v)) ? '—'
  : rf(v, Math.abs(v) >= 1000 ? 0 : Math.abs(v) >= 100 ? 1 : Math.abs(v) >= 1 || v === 0 ? 2 : Math.abs(v) >= 0.01 ? 3 : 5);

function relStatus(r, rotulo) {
  if (r === null || r === undefined || !isFinite(r)) return '<span class="st no"><i>!</i>erro</span>';
  if (r > 1) return `<span class="st no"><i>✕</i>${rotulo || 'não passa'}</span>`;
  if (r > LIM_ALERTA) return `<span class="st at"><i>!</i>${rotulo || 'OK, no limite'}</span>`;
  return `<span class="st ok"><i>✓</i>${rotulo || 'OK'}</span>`;
}
function relPct(v) { return isFinite(v) ? Math.round(v * 100) + '%' : '—'; }

// grafico de barras horizontais (uma ou duas series) - HTML
function graficoHB(linhas, series, opc = {}) {
  // linhas: [{rot, vals:[...], dica}], series: [{nome, cor}]
  const vmax = Math.max(opc.min || 0, ...linhas.flatMap(l => l.vals.filter(isFinite)), 1e-12);
  const escala = opc.ref ? Math.max(vmax, opc.ref) * 1.08 : vmax * 1.12;
  const g = series.length === 1 ? ' g' : '';
  const refX = opc.ref ? opc.ref / escala * 100 : 0;
  let h = `<div class="hb">`;
  if (opc.ref && opc.refRot) h += `<div></div><div class="area" style="height:13px"><span class="refrot" style="left:${refX}%">${re(opc.refRot)}</span></div><div></div>`;
  for (const l of linhas) {
    h += `<div class="rot" title="${re(l.titulo || '')}">${l.rot}</div><div class="trilho area" data-tip="${re(l.dica || '')}">${opc.ref ? `<div class="refl" style="left:${refX}%"></div>` : ''}`;
    l.vals.forEach((v, i) => {
      const w = isFinite(v) ? Math.max(0, v) / escala * 100 : 0;
      h += `<div class="lin${g}"><div class="bar${g}" style="width:${Math.min(100, w)}%;background:${series[i].cor}"></div></div>`;
    });
    h += `</div><div class="vals" data-tip="${re(l.dica || '')}">${l.vals.map(v => `<span class="val${g}">${isFinite(v) ? (opc.fmt ? opc.fmt(v) : rf(v)) : '—'}</span>`).join('')}</div>`;
  }
  return h + '</div>';
}
function relLegenda(series, extra = '') {
  return `<div class="leg">${series.map(s => `<span><b style="background:${s.cor}"></b>${re(s.nome)}</span>`).join('')}${extra}</div>`;
}

// diagrama de esforco ao longo da barra (envoltoria max/min) - SVG + crosshair
function diagramaEnv(x, mx, mn, nome, un) {
  x = x.map(UN.L); mx = mx.map(v => UN.E(nome, v)); mn = mn.map(v => UN.E(nome, v)); un = UN.rE(nome);
  const L = x[x.length - 1] || 1, W = 300, H = 70, vm = Math.max(1e-9, ...mx.map(Math.abs), ...mn.map(Math.abs));
  const X = v => v / L * W, Y = v => H / 2 - v / vm * (H / 2 - 4);
  const caminho = s => s.map((v, i) => `${i ? 'L' : 'M'}${X(x[i]).toFixed(1)},${Y(v).toFixed(1)}`).join('');
  const area = s => `M0,${H / 2}` + s.map((v, i) => `L${X(x[i]).toFixed(1)},${Y(v).toFixed(1)}`).join('') + `L${W},${H / 2}Z`;
  const ext = s => s.reduce((a, v) => Math.abs(v) > Math.abs(a) ? v : a, 0);
  const iguais = mx.every((v, i) => Math.abs(v - mn[i]) < 1e-9);
  return `<div class="diag" data-ul="${UN.l}" data-x="${x.map(v => +v.toFixed(3)).join(',')}" data-max="${mx.map(v => +v.toFixed(3)).join(',')}" data-min="${mn.map(v => +v.toFixed(3)).join(',')}" data-nome="${re(nome)}" data-un="${re(un)}">
    <div class="tit"><span><b>${re(nome)}</b> (${re(un)})</span><span>máx ${rfS(ext(mx))} · mín ${rfS(ext(mn))}</span></div>
    <svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">
      <line x1="0" y1="${H / 2}" x2="${W}" y2="${H / 2}" stroke="var(--eixo)" stroke-width="1" vector-effect="non-scaling-stroke"/>
      <path d="${area(mx)}" fill="var(--s1)" fill-opacity=".10"/>${iguais ? '' : `<path d="${area(mn)}" fill="var(--s8)" fill-opacity=".10"/>`}
      <path d="${caminho(mx)}" fill="none" stroke="var(--s1)" stroke-width="2" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>
      ${iguais ? '' : `<path d="${caminho(mn)}" fill="none" stroke="var(--s8)" stroke-width="2" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>`}
    </svg><div class="cruz"></div></div>`;
}

// esforcos solicitantes (Sd) x resistentes (Rd) de uma barra - Sd = maximos da envoltoria ELU
export function tabelaSdRd(e, t) {
  if (!e || !t || t.NcRd === undefined) return '';
  const abs = c => Math.abs(e[c][0]) >= Math.abs(e[c][2]) ? [Math.abs(e[c][0]), e[c][1]] : [Math.abs(e[c][2]), e[c][3]];
  const comp = e.N[0] < 0 ? [-e.N[0], e.N[1]] : [0, ''], trac = e.N[2] > 0 ? [e.N[2], e.N[3]] : [0, ''];
  const linhas = [
    ['Compressão', 'Nc', comp, t.NcRd, 'F', true], ['Tração', 'Nt', trac, t.NtRd, 'F', true],
    ['Flexão em y (forte)', 'My', abs('My'), t.MyRd, 'M', true], ['Flexão em z (fraco)', 'Mz', abs('Mz'), t.MzRd, 'M', false],
    ['Cortante em z', 'Vz', abs('Vz'), t.VzRd, 'F', true], ['Cortante em y', 'Vy', abs('Vy'), t.VyRd, 'F', false],
    ['Torção', 'T', abs('T'), null, 'M', false]];
  const soN = t.tirante && !t.tirante.carregado;          // tirante: so a tracao se aplica
  const corpo = linhas.filter(([, s, sd, , , sempre]) => soN ? s === 'Nt' : t.tirante && s === 'Nc' ? false : sempre || sd[0] > 1e-6).map(([nome, s, sd0, rd0, tu]) => {
    const cvt = v => tu === 'M' ? UN.M(v) : UN.F(v), un = tu === 'M' ? UN.m : UN.f;
    const sd = [cvt(sd0[0]), sd0[1]], rd = rd0 ? cvt(rd0) : rd0;
    const r = rd ? sd[0] / rd : NaN;
    const dica = `${nome} ${s}\nSd = ${rfS(sd[0])} ${un}` + (rd ? `\nRd = ${rfS(rd)} ${un}\nSd/Rd = ${relPct(r)}` : '') + (sd[1] ? `\ncombinação: ${sd[1]}` : '');
    return `<tr data-tip="${re(dica)}"><td>${nome} <span style="color:var(--t3)">(${un})</span></td><td class="n"><b>${rfS(sd[0])}</b></td><td class="n">${rd ? rfS(rd) : '—'}</td>
      <td class="n">${rd ? (sd[0] > 1e-6 ? relStatus(r, relPct(r)) : '—') : '—'}</td></tr>`;
  }).join('');
  return `<div class="tab-wrap"><table class="sdrd"><thead><tr><th>esforço</th><th class="n">solicitante S<sub>d</sub></th><th class="n">resistente R<sub>d</sub></th><th class="n">S<sub>d</sub>/R<sub>d</sub></th></tr></thead>
    <tbody>${corpo}</tbody></table></div>`;
}
// observacao do tirante (barra so a tracao): L/r e recomendacao, nao reprova
export function textoTirante(t) {
  return `Tirante: verificada só a tração. L/r = ${Math.round(t.tirante.L_r)}` +
    (t.tirante.L_r > 300 ? ' — a NBR 8800 (5.2.8.1) recomenda até 300, exceto em tirante montado com pré-tensão (esticador).' : '.');
}
export function textoSd(s) {
  if (!s || s.N === undefined) return '';
  const p = ['N', 'My', 'Mz', 'Vz', 'Vy', 'T'].map(k => [k, UN.E(k, s[k]), UN.rE(k)])
    .filter(([k, v]) => Math.abs(v) > 1e-6 || k === 'N' || k === 'My');
  if (s.FRd) return `${s.comb} · nó ${s.no}\nFSd = ${rfS(UN.F(s.F))} ${UN.f}\nFRd = ${rfS(UN.F(s.FRd))} ${UN.f}\napoio = ${rfS(s.c * 1000)} mm`;
  return `${s.comb} · x = ${rfS(UN.L(s.x))} ${UN.l}\n` + p.map(([k, v, u]) => `${k}Sd = ${rfS(v)} ${u}`).join('\n');
}
export function pontoCritico(d) {
  const s = (d.sd_verif || {})[d.verif]; if (!s || s.N === undefined) return '';
  const it = [['N<sub>Sd</sub>', UN.F(s.N), UN.f], ['M<sub>y,Sd</sub>', UN.M(s.My), UN.m], ['M<sub>z,Sd</sub>', UN.M(s.Mz), UN.m], ['V<sub>z,Sd</sub>', UN.F(s.Vz), UN.f],
    ['V<sub>y,Sd</sub>', UN.F(s.Vy), UN.f], ['T<sub>Sd</sub>', UN.M(s.T), UN.m]].filter(([k, v], i) => i < 2 || Math.abs(v) > 1e-6);
  return `<div class="critico"><div><b>Ponto crítico</b> — ${re(d.verif)} = ${relPct(d.razao)} · ${re(s.comb)} · x = ${rfS(UN.L(s.x))} ${UN.l}${s.Cb ? ` · Cb = ${rf(s.Cb, 2)}` : ''}</div>
    <div class="kv2">${it.map(([k, v, u]) => `<div><span>${k}</span>${rfS(v)} ${u}</div>`).join('')}</div>
    <div class="exp" style="margin:0">N &gt; 0 tração</div></div>`;
}

// tabela de verificacao: Sd e Rd lado a lado no ponto critico de cada barra
function tabelaVerificacao(ids, D, bInfo, util) {
  const temMz = ids.some(id => { const s = D[id] && (D[id].sd_verif || {})[D[id].verif]; return s && Math.abs(s.Mz || 0) > 1e-6; });
  const temVy = ids.some(id => { const s = D[id] && (D[id].sd_verif || {})[D[id].verif]; return s && Math.abs(s.Vy || 0) > 1e-6; });
  const grupos = [['N', s => UN.F(s.N), t => null], ['M<sub>y</sub>', s => UN.M(s.My), t => UN.M(t.MyRd)], ...(temMz ? [['M<sub>z</sub>', s => UN.M(s.Mz), t => UN.M(t.MzRd)]] : []),
    ['V<sub>z</sub>', s => UN.F(s.Vz), t => UN.F(t.VzRd)], ...(temVy ? [['V<sub>y</sub>', s => UN.F(s.Vy), t => UN.F(t.VyRd)]] : [])];
  const nCols = 8 + grupos.length * 2;
  let h = `<div class="tab-wrap"><table class="verif-tab"><thead>
    <tr><th rowspan="2">barra</th><th rowspan="2">perfil</th><th rowspan="2">verificação determinante</th><th rowspan="2">combinação</th><th rowspan="2" class="n">x (${UN.l})</th>
      ${grupos.map(([g]) => `<th colspan="2" class="grp">${g}</th>`).join('')}<th rowspan="2" class="n">ELU</th><th rowspan="2" class="n">ELS</th><th rowspan="2">situação</th></tr>
    <tr>${grupos.map(() => '<th class="n sd">S<sub>d</sub></th><th class="n rd">R<sub>d</sub></th>').join('')}</tr></thead><tbody>`;
  for (const id of ids) {
    const d = D[id];
    if (!d || d.erro) { h += `<tr><td>${id}</td><td>${re(bInfo[id].perfil)}</td><td colspan="${nCols - 3}">${re(d ? d.erro : 'sem resultado')}</td><td>${relStatus(NaN)}</td></tr>`; continue; }
    const s = (d.sd_verif || {})[d.verif] || {}, t = d.det || {}, dica = re(textoSd(s));
    h += `<tr><td>${id}</td><td>${re(d.perfil)}<div class="mini">${re(d.norma)}</div></td><td>${re(d.verif)}</td><td>${re(d.comb)}</td><td class="n">${rfS(UN.L(d.x))}</td>`;
    for (const [g, fs, fr] of grupos) {
      const sd = fs(s); let rd = fr(t);
      if (g === 'N') rd = UN.F(sd < 0 ? t.NcRd : t.NtRd);
      const vazio = sd === undefined || Math.abs(sd) < 1e-6;
      h += `<td class="n sd" title="${dica}">${vazio ? '—' : rfS(sd)}</td><td class="n rd" title="${g === 'N' ? (sd < 0 ? 'Nc,Rd (compressão)' : 'Nt,Rd (tração)') : ''}">${rfS(rd)}${g === 'N' && !vazio ? `<span class="mini"> ${sd < 0 ? 'c' : 't'}</span>` : ''}</td>`;
    }
    h += `<td class="n"><b>${relPct(d.razao)}</b></td><td class="n">${d.els ? relPct(d.els.razao) : '—'}</td><td>${relStatus(util(id), util(id) > 1 ? 'não passa' : undefined)}</td></tr>`;
  }
  return h + '</tbody></table></div>';
}

// ------------------------------------------------------------------ relatorio
export function gerarRelatorio() {
  const M = estado.M, RES = estado.RES, ARQ = estado.ARQ;
  if (!RES || !RES.ok || !RES.relatorio) return '<div class="rel"><p class="exp">Calcule o modelo (F5) para gerar o relatório.</p></div>';
  const R = RES.relatorio, D = RES.dim, env = REL.env;
  const bInfo = {}; for (const b of R.barras) bInfo[b.id] = b;
  const ids = R.barras.map(b => b.id);
  const comErro = ids.filter(id => !D[id] || D[id].erro);
  const util = id => { const d = D[id]; return d && !d.erro ? Math.max(d.razao, d.els ? d.els.razao : 0) : Infinity; };
  const pior = ids.filter(id => D[id] && !D[id].erro).sort((a, b) => D[b].razao - D[a].razao)[0];
  const piorEls = ids.filter(id => D[id] && D[id].els).sort((a, b) => D[b].els.razao - D[a].els.razao)[0];
  const nAlerta = ids.filter(id => util(id) > LIM_ALERTA && util(id) <= 1).length;
  const agora = new Date().toLocaleString('pt-BR');
  const nomeModelo = ARQ || (M && M.descricao) || 'modelo sem nome';
  let h = `<div class="rel">
  <h1>Relatório de análise e dimensionamento</h1>
  <div class="sub">${re(nomeModelo)} · ${agora} · ${R.barras.length} barras · ${Object.keys(R.secoes).length} perfis ·
    ${R.casos.length} casos · ${R.combinacoes.length} combinações · unidades ${UN.f}, ${UN.l} (flechas em mm)</div><!--SUMARIO-->`;

  // 1. resumo
  const i2 = RES.info2 || {};
  h += `<section><h2>1. Resumo</h2><p class="exp">Situação geral da estrutura. Uma barra passa quando o aproveitamento ELU (resistência) e o ELS (deslocamento) ficam até 100%.</p>
  <div class="tiles">
    <div class="tile"><div class="l">Situação</div><div class="v">${RES.n_falha ? `${RES.n_falha} não passa${RES.n_falha > 1 ? 'm' : ''}` : 'Barras OK'}</div>
      <div class="d">${RES.n_falha ? relStatus(2, `${RES.n_ok} OK · ${RES.n_falha} falha${RES.n_falha > 1 ? 's' : ''}`) : relStatus(0, `${RES.n_ok} barras OK`)}${nAlerta ? ` · ${nAlerta} acima de ${Math.round(LIM_ALERTA * 100)}%` : ''}</div></div>
    <div class="tile"><div class="l">Peso total de aço</div><div class="v">${rf(RES.peso_total, 1)} kg</div><div class="d">${rfS(UN.F(RES.peso_total * 9.80665 / 1000))} ${UN.f}</div></div>
    <div class="tile"><div class="l">Maior aproveitamento ELU</div><div class="v">${pior ? relPct(D[pior].razao) : '—'}</div>
      <div class="d">${pior ? `barra ${pior} · ${re(D[pior].verif)}` : ''}</div></div>
    <div class="tile"><div class="l">Maior aproveitamento ELS</div><div class="v">${piorEls ? relPct(D[piorEls].els.razao) : '—'}</div>
      <div class="d">${piorEls ? `barra ${piorEls} · ${rf(D[piorEls].els.desloc * 1000, 1)} mm (limite L/${D[piorEls].els.L_lim})` : 'sem verificação ELS'}</div></div>
    <div class="tile"><div class="l">Deslocabilidade</div><div class="v">${i2.classe ? re(i2.classe) : (R.segunda_ordem ? '—' : '1ª ordem')}</div>
      <div class="d">${i2.B2max ? `B2 máx = ${rf(i2.B2max, 3)} (pequena ≤ 1,10)` : ''}</div></div>
    ${R.desloc_max ? `<div class="tile"><div class="l">Maior deslocamento nodal</div><div class="v">${rf(R.desloc_max.d * 1000, 1)} mm</div><div class="d">nó ${R.desloc_max.no} · ${re(R.desloc_max.comb)}</div></div>` : ''}
  </div>`;
  const avisos = (RES.avisos || []).concat(comErro.map(id => `Barra ${id}: ${D[id] ? D[id].erro : 'sem resultado'}`));
  if (avisos.length) h += `<ul class="avisos">${avisos.map(a => `<li>${re(a)}</li>`).join('')}</ul>`;
  const pend = RES.falta || RES.pendencias || [];
  if (pend.length) h += `<h3 style="margin:12px 0 4px">Não verificado ou com valor suposto</h3><p class="exp">O OK das barras não cobre estes itens.</p><ul class="avisos">` +
    pend.map(p => `<li><b>${re(p.titulo)}.</b> ${re(unTxt(p.texto))}${p.barras.length ? ` <span class="exp">Barras ${p.barras.slice(0, 20).join(', ')}${p.barras.length > 20 ? '…' : ''}.</span>` : (p.nos || []).length ? ` <span class="exp">Nós ${p.nos.slice(0, 20).join(', ')}${p.nos.length > 20 ? '…' : ''}.</span>` : ''}</li>`).join('') + '</ul>';
  h += `<h3 style="margin:12px 0 4px">Barras mais solicitadas</h3>${tabelaCriticas(ids, D, R, util)}`;
  h += '</section>';

  // 2. aproveitamento
  const S_ELU = {nome: 'ELU (resistência)', cor: 'var(--s1)'}, S_ELS = {nome: 'ELS (deslocamento)', cor: 'var(--s2)'};
  const ordem = ids.filter(id => D[id] && !D[id].erro).sort((a, b) => util(b) - util(a));
  const linhasAp = ordem.map(id => { const d = D[id];
    return {rot: `<b>${id}</b> ${re(d.perfil)}`, titulo: d.perfil, vals: [d.razao * 100, d.els ? d.els.razao * 100 : NaN],
      dica: `Barra ${id} · ${d.perfil}\nELU ${relPct(d.razao)} — ${d.verif} (${d.comb})` + (d.els ? `\nELS ${relPct(d.els.razao)} — ${d.els.tipo} ${rf(d.els.desloc * 1000, 1)} mm, limite L/${d.els.L_lim}` : '')}; });
  h += `<section><h2>2. Aproveitamento por barra <small>ordenado do mais solicitado</small></h2>
    <p class="exp">Quanto da capacidade de cada barra está sendo usada. A linha vermelha marca 100%: passou dela, a barra não atende. Passe o mouse para ver a verificação e a combinação determinantes.</p>
    ${relLegenda([S_ELU, S_ELS], '<span><b class="ref" style="background:var(--critico)"></b>limite 100%</span>')}
    ${graficoHB(linhasAp, [S_ELU, S_ELS], {ref: 100, refRot: '100%', fmt: v => Math.round(v) + '%'})}
    <details${ids.length <= 40 ? ' open' : ''}><summary>Tabela de verificação (${ids.length} barras)</summary>
    <p class="exp" style="margin:6px 0">Esforços no <b>ponto crítico</b> (mesma combinação e seção da verificação determinante): solicitante S<sub>d</sub> / resistente R<sub>d</sub>.
      Para N, R<sub>d</sub> é N<sub>c,Rd</sub> quando S<sub>d</sub> comprime (N &lt; 0) e N<sub>t,Rd</sub> quando traciona. Unidades: ${UN.f} e ${UN.m}.</p>
    ${tabelaVerificacao(ids, D, bInfo, util)}</details></section>`;

  // 3. o que governa + materiais
  const gov = {}; for (const id of ordem) { const k = D[id].verif.split(' (')[0]; gov[k] = (gov[k] || 0) + 1; }
  const govL = Object.entries(gov).sort((a, b) => b[1] - a[1]).map(([k, n]) => ({rot: re(k), titulo: k, vals: [n], dica: `${k}\n${n} barra(s) governada(s) por esta verificação`}));
  const mat = {}; for (const b of R.barras) { const k = b.perfil; const m = mat[k] || (mat[k] = {q: 0, L: 0, kg: 0, kgm: R.secoes[k] ? R.secoes[k].kg_m : 0}); m.q++; m.L += b.L; m.kg += b.kg; }
  const matL = Object.entries(mat).sort((a, b) => b[1].kg - a[1].kg);
  const S1 = [{nome: '', cor: 'var(--s1)'}];
  h += `<div class="grid2"><section><h2>3. O que governa o dimensionamento</h2>
    <p class="exp">Quantas barras têm cada verificação como a mais crítica. Ajuda a decidir se é melhor aumentar o perfil, travar a barra ou reduzir o vão.</p>
    ${graficoHB(govL, S1, {fmt: v => `${v} barra${v > 1 ? 's' : ''}`})}</section>
    <section><h2>4. Consumo de aço por perfil</h2><p class="exp">Peso total de cada perfil na estrutura (kg).</p>
    ${graficoHB(matL.map(([k, m]) => ({rot: re(k), titulo: k, vals: [m.kg], dica: `${k}\n${m.q} barra(s) · ${rfS(UN.L(m.L))} ${UN.l} · ${rf(m.kgm, 2)} kg/m\n${rf(m.kg, 1)} kg (${rf(m.kg / RES.peso_total * 100, 1)}% do total)`})), S1, {fmt: v => rf(v, 1) + ' kg'})}
    <details><summary>Tabela de materiais</summary><div class="tab-wrap"><table><thead><tr><th>perfil</th><th class="n">qtd</th><th class="n">compr. (${UN.l})</th><th class="n">kg/m</th><th class="n">peso (kg)</th><th class="n">%</th></tr></thead><tbody>
    ${matL.map(([k, m]) => `<tr><td>${re(k)}</td><td class="n">${m.q}</td><td class="n">${rfS(UN.L(m.L))}</td><td class="n">${rf(m.kgm, 2)}</td><td class="n">${rf(m.kg, 1)}</td><td class="n">${rf(m.kg / RES.peso_total * 100, 1)}</td></tr>`).join('')}
    <tr><td><b>Total</b></td><td class="n"><b>${R.barras.length}</b></td><td class="n"><b>${rfS(UN.L(matL.reduce((a, [, m]) => a + m.L, 0)))}</b></td><td></td><td class="n"><b>${rf(RES.peso_total, 1)}</b></td><td class="n">100</td></tr>
    </tbody></table></div></details></section></div>`;

  // 5. perfis
  h += `<section><h2>5. Propriedades dos perfis</h2><div class="tab-wrap"><table><thead><tr><th>perfil</th><th>tipo</th><th class="n">A (cm²)</th><th class="n">Iy (cm⁴)</th><th class="n">Iz (cm⁴)</th>
    <th class="n">Wy (cm³)</th><th class="n">Wz (cm³)</th><th class="n">J (cm⁴)</th><th class="n">Cw (cm⁶)</th><th class="n">kg/m</th><th>origem</th></tr></thead><tbody>
    ${Object.entries(R.secoes).map(([n, s]) => `<tr><td>${re(n)}</td><td>${re(s.tipo)}</td><td class="n">${rf(s.A * 1e4, 2)}</td><td class="n">${rf(s.Iy * 1e8, 1)}</td><td class="n">${rf(s.Iz * 1e8, 1)}</td>
      <td class="n">${rf(s.Wy * 1e6, 2)}</td><td class="n">${rf(s.Wz * 1e6, 2)}</td><td class="n">${rf(s.J * 1e8, 3)}</td><td class="n">${rf(s.Cw * 1e12, 0)}</td><td class="n">${rf(s.kg_m, 2)}</td><td>${re(s.fonte)}</td></tr>`).join('')}
    </tbody></table></div></section>`;

  // 6. acoes e analise
  const nat = {permanente: 'permanente', variavel: 'variável', excepcional: 'excepcional'};
  h += `<section><h2>6. Ações, combinações e análise</h2>
    <p class="exp">${R.segunda_ordem ? `Análise de 2ª ordem (P-Δ e P-δ, NBR 8800 4.9) em ${R.n_elu} combinações ELU${i2.imperfeicoes ? `, com imperfeições geométricas${i2.direcoes && i2.direcoes.length ? ' em ' + i2.direcoes.join(', ') : ''}` : ''}${i2.reducao < 1 ? ' e rigidez reduzida a 80%' : ''}.` : 'Análise de 1ª ordem.'}
    ${R.n_els} combinações de serviço (ELS).</p>
    <div class="grid2"><div class="tab-wrap"><table><thead><tr><th>caso de carga</th><th>natureza</th><th>categoria</th></tr></thead><tbody>
    ${R.casos.map(c => `<tr><td>${re(c.nome)}</td><td>${re(nat[c.natureza] || c.natureza)}</td><td>${re(String(c.categoria).replace(/_/g, ' '))}</td></tr>`).join('')}</tbody></table></div>
    ${RES.vento ? `<div><table><tbody><tr><th colspan="2">Vento (NBR 6123)</th></tr><tr><td>pressão dinâmica q</td><td class="n">${rfS(UN.P(RES.vento.q))} ${UN.p}</td></tr>
      <tr><td>velocidade característica Vk</td><td class="n">${rf(RES.vento.Vk, 2)} m/s</td></tr><tr><td>S2 · S3</td><td class="n">${rf(RES.vento.S2, 3)} · ${rf(RES.vento.S3, 2)}</td></tr></tbody></table></div>` : ''}</div>
    <details><summary>Combinações (${R.combinacoes.length})</summary><div class="tab-wrap"><table><thead><tr><th>nome</th><th>tipo</th><th>expressão</th></tr></thead><tbody>
    ${R.combinacoes.map(c => `<tr><td>${re(c.nome)}</td><td>${re(c.tipo)}</td><td>${Object.entries(c.fatores).map(([k, v]) => `${rf(v, 2)}·${re(k)}`).join(' + ')}</td></tr>`).join('')}
    </tbody></table></div></details>
    ${R.vento_dados && R.vento_dados.entrada
      ? `<details open><summary>Memória de cálculo do vento (NBR 6123:2023)</summary>${memoriaVentoHTML(R.vento_dados)}</details>
         ${R.vento_texto ? `<details class="rel-sem-print"><summary>Memória do vento em texto</summary><pre style="font-size:10px">${re(R.vento_texto.join('\n'))}</pre></details>` : ''}`
      : (R.vento_texto ? `<details open><summary>Memória de cálculo do vento (NBR 6123:2023)</summary><pre style="font-size:10px;white-space:pre;overflow-x:auto">${re(R.vento_texto.join('\n'))}</pre></details>` : '')}</section>`;

  // 7. esforcos e reacoes
  const C6 = ['N', 'Vy', 'Vz', 'T', 'My', 'Mz'];
  const usados = C6.filter(c => Object.values(R.envoltoria).some(e => Math.abs(e[c][0]) > 1e-6 || Math.abs(e[c][2]) > 1e-6));
  h += `<section><h2>7. Envoltória de esforços ELU <small>N &gt; 0 tração · ${UN.f} e ${UN.m}</small></h2>
    <p class="exp">Valores mínimo e máximo de cada esforço na barra, considerando todas as combinações ELU. Passe o mouse sobre o número para ver a combinação.</p>
    <div class="tab-wrap"><table><thead><tr><th>barra</th><th>perfil</th>${usados.map(c => `<th class="n">${c} mín</th><th class="n">${c} máx</th>`).join('')}</tr></thead><tbody>
    ${ids.map(id => { const e = R.envoltoria[id]; if (!e) return ''; return `<tr><td>${id}</td><td>${re(bInfo[id].perfil)}</td>${usados.map(c =>
      `<td class="n" title="${re(e[c][1])}">${rfS(UN.E(c, e[c][0]))}</td><td class="n" title="${re(e[c][3])}">${rfS(UN.E(c, e[c][2]))}</td>`).join('')}</tr>`; }).join('')}
    </tbody></table></div>
    <h2 style="margin-top:14px">Reações de apoio <small>envoltória ELU, mín / máx</small></h2>
    ${M.nos.some(n => (n.travamento || []).some(Boolean)) ? '<p class="exp">Nós com “(trav.)” não são bases: a reação vem só das cargas do modelo e não inclui a força de contenção da flambagem. Dimensione a terça ou o contraventamento à parte.</p>' : ''}
    <div class="tab-wrap"><table><thead><tr><th>nó</th>${['Fx', 'Fy', 'Fz'].map(k => `<th class="n">${k} (${UN.f})</th>`).join('')}${['Mx', 'My', 'Mz'].map(k => `<th class="n">${k} (${UN.m})</th>`).join('')}</tr></thead><tbody>
    ${Object.entries(R.reacoes).map(([no, l]) => `<tr><td>${no}${((M.nos.find(n => String(n.id) === no) || {}).travamento || []).some(Boolean) ? ' (trav.)' : ''}</td>${l.map((v, iv) => `<td class="n" title="mín: ${re(v[1])}\nmáx: ${re(v[3])}">${Math.abs(v[0]) < 1e-9 && Math.abs(v[2]) < 1e-9 ? '—' : `${rfS(UN.E(iv < 3 ? 'F' : 'M', v[0]))} / ${rfS(UN.E(iv < 3 ? 'F' : 'M', v[2]))}`}</td>`).join('')}</tr>`).join('')}
    </tbody></table></div></section>`;

  // 8. deslocamentos
  const fl = ids.filter(id => R.flechas[id]);
  if (fl.length) h += `<section><h2>8. Deslocamentos (ELS)</h2><div class="tab-wrap"><table><thead><tr><th>barra</th><th>perfil</th><th class="n">L (${UN.l})</th><th class="n">flecha (mm)</th><th class="n">L/f</th><th>combinação</th><th>verificação</th><th class="n">limite</th><th class="n">ELS</th></tr></thead><tbody>
    ${fl.map(id => { const f = R.flechas[id], d = D[id], L = bInfo[id].L, e = d && d.els;
      return `<tr><td>${id}</td><td>${re(bInfo[id].perfil)}</td><td class="n">${rfS(UN.L(L))}</td><td class="n">${rf(f.f * 1000, 2)}</td><td class="n">${f.f > 1e-9 ? 'L/' + Math.round(L / f.f) : '—'}</td><td>${re(f.comb)}</td>
      <td>${e ? re(e.tipo) : '—'}</td><td class="n">${e ? `L/${e.L_lim} = ${rf((e.limite || 0) * 1000, 1)} mm` : '—'}</td><td class="n">${e ? relPct(e.razao) : '—'}</td></tr>`; }).join('')}
    </tbody></table></div></section>`;

  // 9. detalhamento por barra
  const S_MAX = {nome: 'máximo', cor: 'var(--s1)'}, S_MIN = {nome: 'mínimo', cor: 'var(--s8)'};
  h += `<section><h2>9. Detalhamento por barra</h2>
    <p class="exp"><b>Solicitante × resistente:</b> S<sub>d</sub> é o maior valor do esforço na envoltória ELU (em qualquer ponto da barra), comparado isoladamente com a resistência de cálculo R<sub>d</sub>; passe o mouse na linha para ver a combinação.
    <b>Ponto crítico:</b> esforços que atuam juntos (mesma combinação e mesma seção) onde a verificação determinante é mais desfavorável.
    <b>Verificações:</b> aproveitamento de cada verificação da norma, incluindo a interação entre esforços (N+M, M+V). Abaixo, os diagramas de esforço ao longo da barra.</p>
    ${relLegenda([S_MAX, S_MIN])}<div class="cartoes">`;
  for (const id of ordem) {
    const d = D[id], t = d.det, b = bInfo[id], e = env && env.barras && env.barras[id];
    const pv = Object.entries(d.por_verif || {}).sort((a, c) => c[1] - a[1]);
    h += `<div class="cartao-b"><h3><span>Barra ${id} · ${re(d.perfil)}</span>${relStatus(util(id), util(id) > 1 ? 'não passa' : relPct(util(id)))}</h3>
      <div class="exp" style="margin:0">${re(d.norma)} · nós ${b.ni}→${b.nf} · L = ${rfS(UN.L(b.L))} ${UN.l} · ${rf(b.kg, 1)} kg</div>
      ${d.concreto?.avisos?.length ? `<ul class="avisos">${d.concreto.avisos.map(a => `<li>${re(a)}</li>`).join('')}</ul>` : ''}
      <div class="kv2"><div><span>Ly</span>${rfS(UN.L(t.Ly))} ${UN.l}</div><div><span>Lz</span>${rfS(UN.L(t.Lz))} ${UN.l}</div><div><span>Lt / Lb</span>${rfS(UN.L(t.Lt))} / ${rfS(UN.L(t.Lb))}</div></div>
      ${tabelaSdRd(R.envoltoria[id], t)}
      ${t.tirante && !t.tirante.carregado ? `<div class="exp" style="margin:4px 0">${textoTirante(t)}</div>` : `<div class="exp" style="margin:4px 0">compressão: modo ${re(t.modo_c)}, χ = ${rf(t.chi, 3)} · flexão My: modo ${re(t.modo_My)}${t.Nl ? ` · Nl = ${rfS(UN.F(t.Nl))} ${UN.f}` : ''}${t.Ndist ? ` · Ndist = ${rfS(UN.F(t.Ndist))} ${UN.f}` : ''}</div>`}
      ${pontoCritico(d)}
      <div class="exp" style="margin:8px 0 4px"><b>Verificações</b> <span style="color:var(--t3)">(mouse: solicitantes de cada uma)</span></div>
      ${graficoHB(pv.map(([k, v]) => ({rot: re(k), titulo: k, vals: [v * 100], dica: `${k}: ${relPct(v)}\n` + textoSd((d.sd_verif || {})[k])})), S1, {ref: 100, refRot: '', fmt: v => Math.round(v) + '%'})}
      ${e ? ['My', 'N', 'Vz', 'Mz', 'Vy', 'T'].filter(c => ['My', 'N', 'Vz'].includes(c) || e[c + '_max'].some(v => Math.abs(v) > 1e-6) || e[c + '_min'].some(v => Math.abs(v) > 1e-6))
        .map(c => diagramaEnv(e.x, e[c + '_max'], e[c + '_min'], c)).join('') : '<div class="exp">carregando diagramas…</div>'}
    </div>`;
  }
  h += '</div></section>';
  // 10. lista de material (plano de corte em barras comerciais)
  const LMt = RES.lista_material;
  if (LMt && LMt.perfis) {
    h += `<section><h2>10. Lista de material <small>barras comerciais de ${rf(LMt.comprimento_barra, 0)} m</small></h2>
      <p class="exp">Peças agrupadas pelo comprimento de corte e número de barras comerciais pelo plano de corte (maior peça primeiro, 3 mm de serra). Peça maior que a barra comercial precisa de emenda.</p>
      <div class="tab-wrap"><table><thead><tr><th>perfil</th><th class="n">peças</th><th class="n">compr. (${UN.l})</th><th class="n">peso (kg)</th><th class="n">barras comerciais</th><th class="n">compra (kg)</th><th class="n">aproveit.</th><th>cortes (mm × qtd)</th></tr></thead><tbody>
      ${LMt.perfis.map(p => `<tr><td>${re(p.perfil)}</td><td class="n">${p.n_pecas}</td><td class="n">${rfS(UN.L(p.comprimento))}</td><td class="n">${rf(p.kg, 1)}</td><td class="n">${p.barras_comerciais}</td><td class="n">${rf(p.kg_compra, 1)}</td><td class="n">${rf(p.aproveitamento * 100, 1)}%</td>
        <td>${p.pecas.map(c => `${Math.round(c.L * 1000)}×${c.qtd}${c.emenda ? ' (emenda)' : ''}`).join(', ')}</td></tr>`).join('')}
      <tr><td><b>Total</b></td><td></td><td></td><td class="n"><b>${rf(LMt.total_kg, 1)}</b></td><td></td><td class="n"><b>${rf(LMt.total_compra_kg, 1)}</b></td><td></td><td></td></tr></tbody></table></div>`;
    const mt = RES.material;
    if (mt && mt.chapas.length) h += `<p class="exp">Chapas das ligações. Peso das peças cortadas, sem perda de chapa.</p>
      <div class="tab-wrap"><table><thead><tr><th>marca</th><th class="n">chapa (mm)</th><th class="n">qtd</th><th class="n">kg/peça</th><th class="n">kg</th></tr></thead><tbody>
      ${mt.chapas.map(c => `<tr><td><b>${re(c.marca)}</b></td><td class="n">${Math.round(c.dims_mm[0])} × ${Math.round(c.dims_mm[1])} × ${rf(c.t, 1)}</td><td class="n">${c.qtd}</td><td class="n">${rf(c.kg_un, 2)}</td><td class="n">${rf(c.kg, 1)}</td></tr>`).join('')}
      <tr><td><b>Total</b></td><td></td><td></td><td></td><td class="n"><b>${rf(mt.total_chapas_kg, 1)}</b></td></tr></tbody></table></div>
      <p class="exp">${mt.fixadores.map(f => `${f.qtd} × ${re(f.item)} (${f.marcas.join(', ')})`).join('. ')}${mt.fixadores.length ? '. ' : ''}<b>Compra com as chapas: ${rf(mt.total_compra_geral_kg, 1)} kg.</b></p>`;
    if (mt && mt.n_sem_detalhe) h += `<p class="exp">${mt.n_sem_detalhe} apoio(s) ou emenda(s) sem detalhe que atenda: chapas e chumbadores deles não estão na lista.</p>`;
    if (LMt.marcas && LMt.marcas.length) h += `<p class="exp">Peças de fabricação por marca (B banzo, D diagonal, M montante, P pilar). Trechos colineares do banzo com o mesmo perfil formam uma peça só. Comprimento entre nós; corte das pontas em graus com o eixo da peça (90 = reto).</p>
      <div class="tab-wrap"><table><thead><tr><th>marca</th><th>perfil</th><th class="n">qtd</th><th class="n">compr. (mm)</th><th>corte das pontas</th><th class="n">kg/peça</th><th class="n">kg</th></tr></thead><tbody>
      ${LMt.marcas.map(k => `<tr><td><b>${re(k.marca)}</b></td><td>${re(k.perfil)}</td><td class="n">${k.qtd}</td><td class="n">${Math.round(k.L * 1000)}${k.emenda ? ' (emenda)' : ''}</td>
        <td>${k.corte_graus.map(a => a === 90 ? 'reto' : a + '°').join(' / ')}</td><td class="n">${rf(k.kg_un, 2)}</td><td class="n">${rf(k.kg, 1)}</td></tr>`).join('')}</tbody></table></div>`;
    if (LMt.conjuntos && LMt.conjuntos.length) h += `<p class="exp">Conjuntos de fabricação e montagem: treliças iguais recebem o mesmo nome. Peso só dos perfis (chapas e solda: Ferramentas → Lista de material).</p>
      <div class="tab-wrap"><table><thead><tr><th>conjunto</th><th class="n">qtd</th><th class="n">dimensões (mm)</th><th class="n">kg / conjunto</th><th>peças</th></tr></thead><tbody>
      ${LMt.conjuntos.map(c => `<tr><td><b>${re(c.conjunto)}</b></td><td class="n">${c.qtd}</td><td class="n">${Math.round(c.dims_mm[0])} × ${Math.round(c.dims_mm[1])}</td>
        <td class="n">${rf(c.kg_un, 1)}</td><td>${c.pecas.map(x => `${x.qtd} ${re(x.marca)}`).join(', ')}</td></tr>`).join('')}</tbody></table></div>`;
    h += '</section>';
  }
  const TI = RES.tirantes_inativos || {}, MV = RES.moveis || [];
  if (Object.keys(TI).length || MV.length) {
    h += `<section><h2>11. Tirantes e cargas móveis</h2>`;
    if (MV.length) h += `<p class="exp">Cargas móveis: cada posição do trem-tipo é um caso do mesmo grupo (uma posição por combinação).</p><ul class="avisos">${MV.map(v => `<li>${re(v.nome)}: caminho de ${rf(v.comprimento, 2)} m (barras ${v.barras.join(', ')}), passo ${rf(v.passo, 3)} m, ${v.n_casos} casos${v.ponte ? ` — ponte rolante (${re(v.ponte.comando)}): impacto ${rf(v.ponte.impacto * 100, 0)} %, transversal ${rf(v.ponte.HT_total, 2)} kN / ${v.ponte.trilhos} trilho(s) = ±${rf(v.ponte.HT_roda, 2)} kN por roda, longitudinal ±10 % da carga vertical de cada roda (variantes T+/T−/L+/L− em cada posição)` : ''}</li>`).join('')}</ul>`;
    if (Object.keys(TI).length) h += `<p class="exp">Tirantes (só tração) que ficaram comprimidos e saíram da análise:</p><div class="tab-wrap"><table><thead><tr><th>combinação</th><th>barras desligadas</th></tr></thead><tbody>${Object.entries(TI).map(([c, l]) => `<tr><td>${re(c)}</td><td>${l.join(', ')}</td></tr>`).join('')}</tbody></table></div>`;
    h += '</section>';
  }
  h += `<details class="rel-sem-print"><summary>Relatório completo em texto (formato original)</summary><pre>${re(RES.texto)}</pre></details></div>`;
  // ids nas secoes + sumario com links (vale na tela e no PDF)
  h = h.replace(/<section><h2>(\d+)\./g, '<section id="rel-s$1"><h2>$1.');
  const toc = [...h.matchAll(/<section id="rel-s(\d+)"><h2>\d+\. ([^<]+)/g)].map(m => `<a href="#rel-s${m[1]}">${m[1]}. ${m[2].trim()}</a>`);
  h = h.replace('<!--SUMARIO-->', `<nav class="rel-sumario">${toc.join('')}</nav>`);
  return h;
}
// barras criticas: as mais solicitadas com a combinacao determinante escrita por extenso (memoria)
function tabelaCriticas(ids, D, R, util, n = 10) {
  const comb = {}; for (const c of R.combinacoes) comb[c.nome] = c;
  const expr = nome => { const base = String(nome || '').replace(/ N[XY][+-]$/, ''); const c = comb[base];
    return c ? Object.entries(c.fatores).map(([k, v]) => `${rf(v, 2)}·${re(k)}`).join(' + ') + (base !== nome ? ' + forças nocionais' : '') : '—'; };
  const lst = ids.filter(id => D[id] && !D[id].erro).sort((a, b) => util(b) - util(a)).slice(0, n);
  if (!lst.length) return '';
  return `<div class="tab-wrap"><table><thead><tr><th>barra</th><th>perfil</th><th class="n">ELU</th><th>verificação</th><th>combinação (memória)</th><th class="n">ELS</th></tr></thead><tbody>
    ${lst.map(id => { const d = D[id]; return `<tr><td>${id}</td><td>${re(d.perfil)}</td><td class="n">${relStatus(d.razao, relPct(d.razao))}</td><td>${re(d.verif)}<br><span class="exp">x = ${rfS(UN.L(d.x))} ${UN.l}</span></td>
      <td><b>${re(d.comb)}</b> = ${expr(d.comb)}</td><td class="n">${d.els ? `${relPct(d.els.razao)}<br><span class="exp">${re(d.els.comb)}</span>` : '—'}</td></tr>`; }).join('')}
    </tbody></table></div>`;
}

// ------------------------------------------------------------------ interacao (dicas e crosshair)
export function instalarDicas(raiz, doc = document) {
  let dica = doc.querySelector('.rel-dica');
  if (!dica) { dica = doc.createElement('div'); dica.className = 'rel-dica'; doc.body.appendChild(dica); }
  const mostrar = (txt, e) => { dica.textContent = txt; dica.style.display = 'block';
    const w = dica.offsetWidth, h = dica.offsetHeight, vw = doc.defaultView.innerWidth;
    dica.style.left = Math.min(vw - w - 8, e.clientX + 14) + 'px'; dica.style.top = Math.max(4, e.clientY - h - 10) + 'px'; };
  raiz.addEventListener('mousemove', e => {
    const dg = e.target.closest('.diag');
    raiz.querySelectorAll('.diag .cruz').forEach(c => { if (!dg || c.parentNode !== dg) c.style.display = 'none'; });
    if (dg) {
      const x = dg.dataset.x.split(',').map(Number), mx = dg.dataset.max.split(',').map(Number), mn = dg.dataset.min.split(',').map(Number);
      const sv = dg.querySelector('svg').getBoundingClientRect(), fr = Math.min(1, Math.max(0, (e.clientX - sv.left) / sv.width));
      const L = x[x.length - 1]; let i = 0; for (let k = 1; k < x.length; k++) if (Math.abs(x[k] - fr * L) < Math.abs(x[i] - fr * L)) i = k;
      const cz = dg.querySelector('.cruz'); cz.style.display = 'block'; cz.style.left = (x[i] / L * sv.width) + 'px';
      return mostrar(`${dg.dataset.nome} em x = ${rf(x[i], 2)} ${dg.dataset.ul || 'm'}\nmáximo: ${rf(mx[i])} ${dg.dataset.un}\nmínimo: ${rf(mn[i])} ${dg.dataset.un}`, e);
    }
    const t = e.target.closest('[data-tip]');
    if (t && t.dataset.tip) mostrar(t.dataset.tip, e); else dica.style.display = 'none';
  });
  raiz.addEventListener('mouseleave', () => { dica.style.display = 'none'; raiz.querySelectorAll('.diag .cruz').forEach(c => c.style.display = 'none'); });
}

// ------------------------------------------------------------------ aba e janela
export async function atualizarRelatorio() {
  const RES = estado.RES;
  const el = document.getElementById('relatorio'); if (!el) return;
  if (!RES || !RES.ok) { el.innerHTML = '<div class="rel"><p class="exp">Calcule o modelo (F5) para gerar o relatório.</p></div>'; REL.env = null; return; }
  el.innerHTML = gerarRelatorio();
  if (!REL.env) {
    try { REL.env = await api('/api/resultado', {nome: '__ENV_ELU__', n: 21}); el.innerHTML = gerarRelatorio(); } catch { /* sem diagramas */ }
  }
}
export function paginaRelatorio(auto) {
  return `<!doctype html><html lang="pt-br"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Relatório CalcMetal</title><style>body{margin:0;padding:20px;background:#f9f9f7}.rel{max-width:1200px;margin:0 auto}
.barra-acoes{max-width:1200px;margin:0 auto 12px;display:flex;gap:8px}.barra-acoes button{font:inherit;padding:6px 12px;border:1px solid #c3c2b7;border-radius:6px;background:#fff;cursor:pointer}
@media print{.barra-acoes{display:none}body{padding:0}}${REL_CSS}</style></head><body>
<div class="barra-acoes"><button onclick="print()">Imprimir / salvar PDF</button></div>${gerarRelatorio()}
<script>${[['rf', rf], ['re', re]].map(([n, fn]) => `const ${n} = ${fn.toString()};`).join('\n')}
${instalarDicas.toString()}
instalarDicas(document.querySelector('.rel'));${auto ? 'setTimeout(()=>print(),400);' : ''}<\/script></body></html>`;
}
export async function abrirRelatorioJanela(pdf = false) {
  const RES = estado.RES;
  if (!RES || !RES.ok) return status('Calcule o modelo primeiro', 'erro');
  if (!REL.env) { try { REL.env = await api('/api/resultado', {nome: '__ENV_ELU__', n: 21}); } catch { /* sem diagramas */ } }
  // Na janela propria do CalcMetal (pywebview) nao ha pop-ups: o servidor guarda a pagina e ela abre no navegador padrao.
  if (window.pywebview) {
    await api('/api/relatorio_temp', {html: paginaRelatorio(pdf)});
    window.open(location.origin + '/relatorio_temp', '_blank');
    return status('Relatório aberto no navegador padrão');
  }
  const w = window.open('', '_blank'); if (!w) return status('O navegador bloqueou a janela — permita pop-ups para 127.0.0.1', 'erro');
  w.document.open(); w.document.write(paginaRelatorio(pdf)); w.document.close();
}
export function baixarRelatorioHTML() {
  const RES = estado.RES, ARQ = estado.ARQ;
  if (!RES || !RES.ok) return status('Calcule o modelo primeiro', 'erro');
  baixar((ARQ || 'modelo').replace(/\.json$/, '').split('/').pop() + '_relatorio.html', paginaRelatorio(false), 'text/html');
}
export function initRelatorio() {
  const st = document.createElement('style'); st.textContent = REL_CSS; document.head.appendChild(st);
  for (const id of ['relatorio', 'selecao']) { const el = document.getElementById(id); if (el) instalarDicas(el); }
}
