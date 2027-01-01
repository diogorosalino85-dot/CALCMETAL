// CalcMetal - memoria de calculo do vento ILUSTRADA (NBR 6123:2023).
// Recebe os dados de vento.memoria_dados() (servidor) e devolve HTML estatico com figuras SVG:
// planta e corte da edificacao, perfil de S2, fluxo V0 -> q, tabelas de Cpe com a linha usada e a
// interpolacao, e um desenho por caso (portico: setas de pressao/succao; paineis: planta colorida).
// HTML sem JS proprio: funciona no modal, no relatorio e no relatorio exportado (PDF).

const MV_COR = {p: '#c4320a', s: '#2f6fd6', linha: '#5b6676', suave: '#8a94a3', fundo: '#f6f8fb', borda: '#d9dee6', ed: '#1c2430'};

export const MV_CSS = `
.mv{font-size:12.5px;color:#1c2430;line-height:1.45}
.mv h3{font-size:14px;margin:18px 0 8px;padding-bottom:4px;border-bottom:2px solid #2f6fd6;display:flex;gap:8px;align-items:baseline}
.mv h3 .nr{background:#2f6fd6;color:#fff;border-radius:50%;width:20px;height:20px;display:inline-flex;align-items:center;justify-content:center;font-size:11.5px;flex:none}
.mv h3 small{font-weight:400;color:#667085;font-size:11.5px}
.mv h4{font-size:12.5px;margin:12px 0 6px;color:#344054}
.mv .grade{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:10px;align-items:start}
.mv .fig{background:#fff;border:1px solid #d9dee6;border-radius:8px;padding:8px;break-inside:avoid}
.mv .fig .leg{font-size:11px;color:#667085;margin-top:4px}
.mv .fig svg{display:block;width:100%;max-width:400px;height:auto;margin:0 auto}
.mv .kv{display:grid;grid-template-columns:auto 1fr;gap:3px 12px;font-size:12px}
.mv .kv b{font-variant-numeric:tabular-nums}
.mv .kv span{color:#667085}
.mv .fluxo{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin:6px 0 10px}
.mv .chip{border:1px solid #d9dee6;border-radius:8px;padding:5px 9px;background:#fff;text-align:center;min-width:64px}
.mv .chip .l{font-size:10.5px;color:#667085}.mv .chip .v{font-size:14px;font-weight:600;font-variant-numeric:tabular-nums}
.mv .chip.fim{background:#2f6fd6;border-color:#2f6fd6;color:#fff}.mv .chip.fim .l{color:#dbe7fb}
.mv .op{color:#8a94a3;font-size:15px}
.mv .form{background:#f6f8fb;border-left:3px solid #2f6fd6;border-radius:0 6px 6px 0;padding:6px 10px;margin:6px 0;break-inside:avoid}
.mv .form .t{font-weight:600;font-size:12px}.mv .form .ref{float:right;font-size:10.5px;color:#667085}
.mv .form .eq{font-family:Consolas,"Cascadia Mono",monospace;font-size:12px;margin-top:2px;white-space:normal}
.mv .form .eq b{color:#1f56ad}
.mv .form .obs{font-size:11px;color:#667085;margin-top:2px}
.mv table{border-collapse:collapse;font-size:11.5px;font-variant-numeric:tabular-nums;width:100%}
.mv th{background:#f3f5f8;font-weight:600;text-align:center;padding:3px 5px;border:1px solid #e3e7ee;white-space:nowrap}
.mv td{padding:3px 5px;border:1px solid #e3e7ee;text-align:center;white-space:nowrap}
.mv td.e{text-align:left}
.mv tr.adot td{background:#e8f0fd;font-weight:600}
.mv td.usr{outline:2px solid #e0a100;outline-offset:-2px}
.mv .tw{overflow-x:auto}
.mv .pos{color:#c4320a}.mv .neg{color:#2f6fd6}
.mv .aviso{background:#fff8e6;border:1px solid #f1d38a;border-radius:6px;padding:5px 8px;font-size:11.5px;margin:6px 0}
.mv .casos{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:8px}
.mv .caso{border:1px solid #d9dee6;border-radius:8px;padding:6px;background:#fff;break-inside:avoid}
.mv .caso .tt{font-weight:600;font-size:12px;display:flex;justify-content:space-between}
.mv .caso .tt span{font-weight:400;color:#667085;font-size:11px}
.mv .caso table{font-size:10.5px}.mv .caso th,.mv .caso td{padding:2px 3px}
.mv details{margin-top:8px}.mv summary{cursor:pointer;color:#2f6fd6;font-weight:600;font-size:12px}
@media print{.mv details{display:block}.mv .fig,.mv .caso,.mv .form{break-inside:avoid}}
`;

const mvE = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
function mvN(v, d = 2, sinal = false) {
  if (v == null || !isFinite(v)) return '–';
  const t = Math.abs(v).toFixed(d).replace('.', ',');
  return (v < 0 && +t.replace(',', '.') !== 0 ? '−' : (sinal ? '+' : '')) + t;
}
const mvCor = v => v >= 0 ? MV_COR.p : MV_COR.s;
const mvCls = v => v >= 0 ? 'pos' : 'neg';

// seta de (x1,y1) a (x2,y2) com ponta em (x2,y2)
function mvSeta(x1, y1, x2, y2, cor, w = 1.6, pt = 6) {
  const a = Math.atan2(y2 - y1, x2 - x1), c = Math.cos(a), s = Math.sin(a);
  const p1 = [x2 - pt * c + pt * 0.5 * s, y2 - pt * s - pt * 0.5 * c], p2 = [x2 - pt * c - pt * 0.5 * s, y2 - pt * s + pt * 0.5 * c];
  return `<line x1="${x1.toFixed(1)}" y1="${y1.toFixed(1)}" x2="${(x2 - pt * 0.7 * c).toFixed(1)}" y2="${(y2 - pt * 0.7 * s).toFixed(1)}" stroke="${cor}" stroke-width="${w}"/>` +
    `<polygon points="${x2.toFixed(1)},${y2.toFixed(1)} ${p1[0].toFixed(1)},${p1[1].toFixed(1)} ${p2[0].toFixed(1)},${p2[1].toFixed(1)}" fill="${cor}"/>`;
}
const mvTxt = (x, y, t, o = {}) => `<text x="${x.toFixed(1)}" y="${y.toFixed(1)}" font-size="${o.fs || 11}" text-anchor="${o.a || 'middle'}" fill="${o.cor || MV_COR.ed}"${o.b ? ' font-weight="600"' : ''}${o.it ? ' font-style="italic"' : ''}>${mvE(t)}</text>`;
// cota horizontal/vertical
function mvCota(x1, y1, x2, y2, t, lado = 1) {
  const vert = Math.abs(x1 - x2) < 1e-6;
  let h = `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="${MV_COR.suave}" stroke-width="0.8" marker-start="url(#mvq)" marker-end="url(#mvq)"/>`;
  if (vert) h += mvTxt(x1 + 5 * lado, (y1 + y2) / 2 + 4, t, {a: lado > 0 ? 'start' : 'end', fs: 10.5, cor: '#344054'});
  else h += mvTxt((x1 + x2) / 2, y1 - 4 * lado, t, {fs: 10.5, cor: '#344054'});
  return h;
}
const MV_DEFS = `<defs><marker id="mvq" viewBox="0 0 8 8" refX="4" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M1 7 L7 1" stroke="${MV_COR.suave}" stroke-width="1.2"/></marker></defs>`;

// ---------------------------------------------------------------- figuras da geometria
function mvFigPlanta(d) {
  const g = d.geo, W = 320, H = 190, k = Math.min(170 / g.a, 100 / g.b), w = g.a * k, h = g.b * k;
  const x0 = (W - w) / 2 - 4, y0 = (H - h) / 2 + 4;
  let s = `<svg viewBox="0 0 ${W} ${H}">${MV_DEFS}<rect x="${x0}" y="${y0}" width="${w}" height="${h}" fill="#eef3fb" stroke="${MV_COR.ed}" stroke-width="1.5"/>`;
  s += mvTxt(x0 + w / 2, y0 + h + 13, 'A', {b: 1}) + mvTxt(x0 + w / 2, y0 - 5, 'B', {b: 1}) +
    mvTxt(x0 - 7, y0 + h / 2 + 4, 'C', {b: 1, a: 'end'}) + mvTxt(x0 + w + 7, y0 + h / 2 + 4, 'D', {b: 1, a: 'start'});
  s += mvCota(x0, y0 - 18, x0 + w, y0 - 18, `a = ${mvN(g.a)} m` + (g.eixo_a ? ` (eixo ${g.eixo_a})` : ''));
  s += mvCota(x0 + w + 22, y0, x0 + w + 22, y0 + h, `b = ${mvN(g.b)}`, 1);
  s += mvSeta(x0 + w * 0.3, H - 2, x0 + w * 0.3, y0 + h + 18, MV_COR.ed, 2.2, 8) + mvTxt(x0 + w * 0.3 + 6, H - 6, 'vento α = 90°', {a: 'start', fs: 10.5});
  s += mvSeta(6, y0 + h * 0.7, x0 - 16, y0 + h * 0.7, MV_COR.ed, 2.2, 8) + mvTxt(6, y0 + h * 0.7 + 14, 'α = 0°', {a: 'start', fs: 10.5});
  if (d.modo === 'portico') {
    const xp = x0 + w * (g.zona === 'extremidade' ? 0.06 : 0.55);
    s += `<line x1="${xp}" y1="${y0 - 3}" x2="${xp}" y2="${y0 + h + 3}" stroke="#c4320a" stroke-width="2.2" stroke-dasharray="5 3"/>` +
      mvTxt(xp + 4, y0 + h / 2, 'pórtico', {a: 'start', fs: 10, cor: '#c4320a'});
  }
  return s + '</svg>';
}
function mvGeoCorte(g, W, H, mg = 34) {
  const th = Math.max(g.theta, 5) * Math.PI / 180, um = g.uma_agua;
  const hc = um ? g.b * Math.tan(th) : g.b / 2 * Math.tan(th);
  const k = Math.min((W - 2 * mg) / g.b, (H - 2 * mg) / (g.h + hc)), x0 = (W - g.b * k) / 2, y0 = H - mg + 6;
  const P = (x, z) => [x0 + x * k, y0 - z * k];
  return {k, P, hc, um, x0, y0, th};
}
function mvFigCorte(d) {
  const g = d.geo, W = 320, H = 190, G = mvGeoCorte(g, W, H, 58), {P} = G;
  const pts = G.um ? [P(0, 0), P(0, g.h), P(g.b, g.h + G.hc), P(g.b, 0)] : [P(0, 0), P(0, g.h), P(g.b / 2, g.h + G.hc), P(g.b, g.h), P(g.b, 0)];
  let s = `<svg viewBox="0 0 ${W} ${H}">${MV_DEFS}<line x1="10" y1="${G.y0}" x2="${W - 10}" y2="${G.y0}" stroke="${MV_COR.suave}" stroke-dasharray="2 3"/>`;
  s += `<polyline points="${pts.map(p => p.join(',')).join(' ')}" fill="#eef3fb" stroke="${MV_COR.ed}" stroke-width="1.6"/>`;
  s += mvCota(P(0, 0)[0] - 14, P(0, 0)[1], P(0, g.h)[0] - 14, P(0, g.h)[1], `h = ${mvN(g.h)}`, -1);
  const xt = G.um ? g.b : g.b / 2;
  s += mvCota(P(g.b, 0)[0] + 16, G.y0, P(g.b, 0)[0] + 16, G.y0 - g.z * G.k, `z = ${mvN(g.z)}`, 1);
  s += `<line x1="${P(xt, g.h + G.hc)[0]}" y1="${G.y0 - g.z * G.k}" x2="${P(g.b, 0)[0] + 20}" y2="${G.y0 - g.z * G.k}" stroke="${MV_COR.suave}" stroke-width="0.6" stroke-dasharray="2 2"/>`;
  s += mvCota(P(0, 0)[0], G.y0 + 14, P(g.b, 0)[0], G.y0 + 14, `b = ${mvN(g.b)} m`, -1);
  const [ax, ay] = P(G.um ? 0 : 0, g.h);
  s += `<path d="M${ax + 30} ${ay} A30 30 0 0 0 ${ax + 30 * Math.cos(G.th)} ${ay - 30 * Math.sin(G.th)}" fill="none" stroke="${MV_COR.suave}"/>` +
    mvTxt(ax + 34, ay - 4, `θ = ${mvN(g.theta, 1)}°`, {a: 'start', fs: 10.5});
  return s + '</svg>';
}

// perfil de S2 (velocidade cresce com a altura)
function mvFigS2(s2) {
  const W = 300, H = 190, ml = 34, mb = 26, mt = 10, mr = 12, c = s2.curva;
  const zM = c[c.length - 1][0], sM = Math.max(...c.map(p => p[1]), s2.S2) * 1.08, sm = Math.min(...c.map(p => p[1])) * 0.92;
  const X = v => ml + (v - sm) / (sM - sm) * (W - ml - mr), Y = z => H - mb - z / zM * (H - mb - mt);
  let s = `<svg viewBox="0 0 ${W} ${H}"><line x1="${ml}" y1="${H - mb}" x2="${W - mr}" y2="${H - mb}" stroke="${MV_COR.linha}"/><line x1="${ml}" y1="${H - mb}" x2="${ml}" y2="${mt}" stroke="${MV_COR.linha}"/>`;
  for (let i = 0; i <= 4; i++) {
    const z = zM * i / 4, v = sm + (sM - sm) * i / 4;
    s += mvTxt(ml - 4, Y(z) + 3, mvN(z, 0), {a: 'end', fs: 9.5, cor: MV_COR.suave}) + mvTxt(X(v), H - mb + 12, mvN(v, 2), {fs: 9.5, cor: MV_COR.suave});
  }
  for (let i = 1; i <= 5; i++) {                 // setas do perfil de vento
    const z = zM * i / 5.4, k = c.reduce((a, p) => Math.abs(p[0] - z) < Math.abs(a[0] - z) ? p : a);
    s += mvSeta(ml + 1, Y(z), X(k[1]), Y(z), '#b9c7dc', 1, 5);
  }
  s += `<polyline points="${c.map(p => X(p[1]).toFixed(1) + ',' + Y(p[0]).toFixed(1)).join(' ')}" fill="none" stroke="#2f6fd6" stroke-width="2"/>`;
  s += `<line x1="${ml}" y1="${Y(s2.zc)}" x2="${X(s2.S2)}" y2="${Y(s2.zc)}" stroke="#c4320a" stroke-dasharray="3 2"/><line x1="${X(s2.S2)}" y1="${Y(s2.zc)}" x2="${X(s2.S2)}" y2="${H - mb}" stroke="#c4320a" stroke-dasharray="3 2"/>`;
  s += `<circle cx="${X(s2.S2)}" cy="${Y(s2.zc)}" r="4" fill="#c4320a"/>` + mvTxt(X(s2.S2) + 6, Y(s2.zc) - 6, `S2 = ${mvN(s2.S2, 3)} (z = ${mvN(s2.zc, 1)} m)`, {a: X(s2.S2) > W * 0.55 ? 'end' : 'start', fs: 10.5, b: 1, cor: '#c4320a'});
  s += mvTxt(ml + 2, mt + 2, 'z (m)', {a: 'start', fs: 9.5, cor: MV_COR.suave}) + mvTxt(W - mr, H - 2, 'S2', {a: 'end', fs: 9.5, cor: MV_COR.suave});
  return s + '</svg>';
}

// escala da interpolacao (onde o valor cai entre as linhas da tabela)
function mvFigInterp(it) {
  if (!it) return '';
  const W = 300, H = 44, a = it.x0, b = it.x1, X = v => 30 + (v - a) / (b - a) * (W - 60);
  let s = `<svg viewBox="0 0 ${W} ${H}" style="max-width:340px"><line x1="30" y1="22" x2="${W - 30}" y2="22" stroke="${MV_COR.linha}" stroke-width="2"/>`;
  for (const v of [a, b]) s += `<line x1="${X(v)}" y1="16" x2="${X(v)}" y2="28" stroke="${MV_COR.linha}" stroke-width="2"/>` + mvTxt(X(v), 41, `${it.var} = ${mvN(v, v % 1 ? 1 : 0)}`, {fs: 10});
  s += `<circle cx="${X(it.x)}" cy="22" r="5" fill="#c4320a"/>` + mvTxt(X(it.x), 11, `${mvN(it.x, 2)}  (fator ${mvN(it.fator, 3)})`, {fs: 10.5, b: 1, cor: '#c4320a'});
  return `<div>${s}</svg></div>`;
}

// esquema das regioes do telhado (Tab. 7: EF/GH; Tab. 8: H/L)
function mvFigTelhado(d) {
  const W = 300, H = 140, g = d.geo, G = mvGeoCorte({...g, h: g.b * 0.25}, W, H - 22, 24), {P} = G, hh = g.b * 0.25;
  let s = `<svg viewBox="0 0 ${W} ${H}">`;
  if (G.um) {
    s += `<polyline points="${[P(0, 0), P(0, hh), P(g.b, hh + G.hc), P(g.b, 0)].map(p => p.join(',')).join(' ')}" fill="none" stroke="${MV_COR.linha}"/>`;
    s += `<line x1="${P(0, hh)[0]}" y1="${P(0, hh)[1]}" x2="${P(g.b / 2, hh + G.hc / 2)[0]}" y2="${P(g.b / 2, hh + G.hc / 2)[1]}" stroke="#0f8a7a" stroke-width="4"/>` +
      `<line x1="${P(g.b / 2, hh + G.hc / 2)[0]}" y1="${P(g.b / 2, hh + G.hc / 2)[1]}" x2="${P(g.b, hh + G.hc)[0]}" y2="${P(g.b, hh + G.hc)[1]}" stroke="#7a4bd1" stroke-width="4"/>`;
    s += mvTxt(P(g.b / 4, hh + G.hc / 4)[0], P(g.b / 4, hh + G.hc / 4)[1] + 16, 'L (metade baixa)', {fs: 10.5, cor: '#0f8a7a', b: 1}) +
      mvTxt(P(3 * g.b / 4, hh + 3 * G.hc / 4)[0], P(3 * g.b / 4, hh + 3 * G.hc / 4)[1] + 16, 'H (metade alta)', {fs: 10.5, cor: '#7a4bd1', b: 1});
    s += mvSeta(W - 6, 10, W - 40, 10, MV_COR.ed, 2, 7) + mvTxt(W - 44, 14, 'α = 90° (vem do lado alto)', {a: 'end', fs: 10});
    s += mvSeta(6, H - 8, 40, H - 8, MV_COR.ed, 2, 7) + mvTxt(44, H - 4, 'α = −90°', {a: 'start', fs: 10});
  } else {
    s += `<polyline points="${[P(0, 0), P(0, hh)].map(p => p.join(',')).join(' ')}" fill="none" stroke="${MV_COR.linha}"/><polyline points="${[P(g.b, 0), P(g.b, hh)].map(p => p.join(',')).join(' ')}" fill="none" stroke="${MV_COR.linha}"/>`;
    s += `<line x1="${P(0, hh)[0]}" y1="${P(0, hh)[1]}" x2="${P(g.b / 2, hh + G.hc)[0]}" y2="${P(g.b / 2, hh + G.hc)[1]}" stroke="#7a4bd1" stroke-width="4"/>` +
      `<line x1="${P(g.b / 2, hh + G.hc)[0]}" y1="${P(g.b / 2, hh + G.hc)[1]}" x2="${P(g.b, hh)[0]}" y2="${P(g.b, hh)[1]}" stroke="#0f8a7a" stroke-width="4"/>`;
    s += mvTxt(P(g.b / 4, hh + G.hc / 2)[0] - 6, P(g.b / 4, hh + G.hc / 2)[1] - 10, 'EF (barlavento)', {fs: 10.5, cor: '#7a4bd1', b: 1}) +
      mvTxt(P(3 * g.b / 4, hh + G.hc / 2)[0] + 6, P(3 * g.b / 4, hh + G.hc / 2)[1] - 10, 'GH (sotavento)', {fs: 10.5, cor: '#0f8a7a', b: 1});
    s += mvSeta(4, P(0, hh)[1] - 4, P(0, hh)[0] - 8, P(0, hh)[1] - 4, MV_COR.ed, 2, 7) + mvTxt(6, P(0, hh)[1] - 12, 'α = 90°', {a: 'start', fs: 10});
    s += mvTxt(W / 2, H - 14, 'α = 0° (vento ao longo da cumeeira):', {fs: 9.5, cor: MV_COR.suave}) + mvTxt(W / 2, H - 3, 'EG junto ao oitão de barlavento, FH no restante', {fs: 9.5, cor: MV_COR.suave});
  }
  return s + '</svg>';
}

// ---------------------------------------------------------------- tabelas
function mvTabela(t, rotulo) {
  const usr = new Set(t.usr || []);
  let h = `<div class="tw"><table><thead><tr><th>${mvE(rotulo)}</th>${t.cols.map(c => `<th>${mvE(c)}</th>`).join('')}</tr></thead><tbody>`;
  for (const [r, v] of t.linhas) h += `<tr><td class="e">${mvE(r)}</td>${v.map(x => `<td class="${mvCls(x)}">${mvN(x, 2, true)}</td>`).join('')}</tr>`;
  h += `<tr class="adot"><td class="e">adotado</td>${t.adotado.map((x, i) => `<td class="${mvCls(x)}${usr.has(t.cols[i]) ? ' usr' : ''}">${mvN(x, 2, true)}</td>`).join('')}</tr></tbody></table></div>`;
  if (usr.size) h += `<div class="aviso">Células com contorno amarelo: valor substituído no JSON pelo usuário (não veio da tabela).</div>`;
  return h;
}
const mvForm = (t, ref, eq, obs) => `<div class="form"><span class="ref">${mvE(ref)}</span><div class="t">${t}</div><div class="eq">${eq}</div>${obs ? `<div class="obs">${obs}</div>` : ''}</div>`;

// ---------------------------------------------------------------- casos: portico
function mvFigCasoPortico(d, c) {
  const g = d.geo, W = 260, H = 170, G = mvGeoCorte(g, W, H, 54), {P} = G;
  const ce = Object.fromEntries(c.regioes.map(r => [r.reg, r]));
  const he = g.h + (G.um && !g.alto_dir ? G.hc : 0), hd = g.h + (G.um && g.alto_dir ? G.hc : 0), hm = g.h + (G.um ? G.hc / 2 : G.hc);   // topo esq., dir. e meio
  const pts = [P(0, 0), P(0, he), P(g.b / 2, hm), P(g.b, hd), P(g.b, 0)];
  let s = `<svg viewBox="0 0 ${W} ${H}"><polyline points="${pts.map(p => p.join(',')).join(' ')}" fill="#f3f6fb" stroke="${MV_COR.ed}" stroke-width="1.5"/>`;
  const cm = Math.max(...d.casos.flatMap(k => k.regioes.map(r => Math.abs(r.ce))), 0.3);
  // regiao: segmento (x1,z1)-(x2,z2) e normal externa (nx, nz)
  const sn = Math.sin(G.th), cs = Math.cos(G.th);
  const ne = G.um && !g.alto_dir ? sn : -sn, nd = G.um && g.alto_dir ? -sn : sn;   // agua que sobe para a direita: normal para a esquerda
  const regs = {parede_esq: [[0, 0], [0, he], [-1, 0]], parede_dir: [[g.b, 0], [g.b, hd], [1, 0]],
    telhado_esq: [[0, he], [g.b / 2, hm], [ne, cs]], telhado_dir: [[g.b / 2, hm], [g.b, hd], [nd, cs]]};
  for (const [reg, [a, b, n]] of Object.entries(regs)) {
    const r = ce[reg]; if (!r) continue;
    const L = 6 + 22 * Math.abs(r.ce) / cm, cor = mvCor(r.ce);
    for (const f of [0.2, 0.5, 0.8]) {
      const [px, py] = P(a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f), ox = px + n[0] * (L + 3), oy = py - n[1] * (L + 3);
      s += r.ce >= 0 ? mvSeta(ox, oy, px + n[0] * 2, py - n[1] * 2, cor) : mvSeta(px + n[0] * 3, py - n[1] * 3, ox, oy, cor);
    }
    const parede = Math.abs(n[1]) < 1e-9;
    if (parede) {                                   // paredes: valor junto a base, fora da edificacao
      const [bx, by] = P(a[0], 0);
      s += mvTxt(bx + n[0] * 4, by + 14, mvN(r.w, 2, true), {fs: 10.5, b: 1, cor, a: n[0] < 0 ? 'end' : 'start'});
    } else {
      const [mx, my] = P((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), tx = mx + n[0] * (L + 14), ty = my - n[1] * (L + 14);
      s += mvTxt(tx, ty + 4, mvN(r.w, 2, true), {fs: 10.5, b: 1, cor});
    }
  }
  if (c.sit.startsWith('V90E')) s += mvSeta(2, 18, 34, 18, MV_COR.ed, 2.4, 8) + mvTxt(2, 12, 'vento', {a: 'start', fs: 10});
  else if (c.sit.startsWith('V90D')) s += mvSeta(W - 2, 18, W - 34, 18, MV_COR.ed, 2.4, 8) + mvTxt(W - 2, 12, 'vento', {a: 'end', fs: 10});
  else s += `<circle cx="16" cy="18" r="8" fill="none" stroke="${MV_COR.ed}" stroke-width="1.6"/><circle cx="16" cy="18" r="2.4" fill="${MV_COR.ed}"/>` + mvTxt(28, 22, 'vento ⊥ ao pórtico', {a: 'start', fs: 10});
  return s + '</svg>';
}
function mvCasosPortico(d) {
  const nomes = {V90E: 'vento da esquerda (α = 90°)', V90D: 'vento da direita (α = 90°)', 'V90E 45': 'oblíquo, da esquerda (α = ±45°)', 'V90D 45': 'oblíquo, da direita (α = ±45°)', V0: 'vento longitudinal (α = 0°)'};
  const rot = {parede_esq: 'parede esq.', parede_dir: 'parede dir.', telhado_esq: 'água esq.', telhado_dir: 'água dir.'};
  let h = `<div class="casos">`;
  for (const c of d.casos) {
    h += `<div class="caso"><div class="tt">${mvE(c.nome)}<span>${mvE(nomes[c.sit] || '')}</span></div>${mvFigCasoPortico(d, c)}
      <table><thead><tr><th>região</th><th>Cpe</th><th>Ce</th><th>w (kN/m)</th></tr></thead><tbody>
      ${c.regioes.map(r => `<tr><td class="e">${rot[r.reg]} <span style="color:#8a94a3">${mvE(r.ref)}</span></td><td>${mvN(r.cpe, 2, true)}</td><td class="${mvCls(r.ce)}">${mvN(r.ce, 2, true)}</td><td class="${mvCls(r.w)}"><b>${mvN(r.w, 3, true)}</b></td></tr>`).join('')}
      </tbody></table></div>`;
  }
  return h + '</div>';
}

// ---------------------------------------------------------------- casos: paineis (planta)
function mvBBox(pans) {
  const xs = pans.flatMap(p => p.contorno.map(q => q[0])), ys = pans.flatMap(p => p.contorno.map(q => q[1]));
  return {x0: Math.min(...xs), x1: Math.max(...xs), y0: Math.min(...ys), y1: Math.max(...ys)};
}
function mvFigCasoPaineis(d, c, pm, faixa) {
  const pans = d.paineis.filter(p => p.contorno && p.contorno.length); if (!pans.length) return '';
  const W = 240, H = 170, m = 30, bb = mvBBox(pans), k = Math.min((W - 2 * m) / ((bb.x1 - bb.x0) || 1), (H - 2 * m) / ((bb.y1 - bb.y0) || 1));
  const ox = (W - (bb.x1 - bb.x0) * k) / 2, oy = (H + (bb.y1 - bb.y0) * k) / 2;
  const P = q => [ox + (q[0] - bb.x0) * k, oy - (q[1] - bb.y0) * k];
  const val = Object.fromEntries(c.paineis.map(p => [String(p.id), p]));
  let s = `<svg viewBox="0 0 ${W} ${H}">`;
  const ord = [...pans].sort((a, b) => (a.papel === 'parede') - (b.papel === 'parede'));
  pans.forEach((p, i) => { s += `<clipPath id="mvc${c.nome.replace(/\W/g, '')}${i}"><polygon points="${p.contorno.map(q => P(q).join(',')).join(' ')}"/></clipPath>`; });
  for (const p of ord) {
    const v = val[String(p.id)]; if (!v) continue;
    const a = Math.min(1, Math.abs(v.p) / pm), cor = mvCor(v.p), pts = p.contorno.map(q => P(q).join(',')).join(' ');
    if (p.papel === 'parede') {
      // parede vista em planta = linha: traço grosso colorido
      const q = p.contorno.map(P), xs = q.map(t => t[0]), ys = q.map(t => t[1]);
      const hor = Math.max(...xs) - Math.min(...xs) >= Math.max(...ys) - Math.min(...ys);
      const [x1, y1, x2, y2] = hor ? [Math.min(...xs), ys[0], Math.max(...xs), ys[0]] : [xs[0], Math.min(...ys), xs[0], Math.max(...ys)];
      s += `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="${cor}" stroke-opacity="${0.35 + 0.65 * a}" stroke-width="6" stroke-linecap="round"/>`;
      s += mvTxt((x1 + x2) / 2 + (hor ? 0 : (x1 < W / 2 ? -6 : 6)), (y1 + y2) / 2 + (hor ? (y1 > H / 2 ? 15 : -8) : 4), (v.variavel ? '~' : '') + mvN(v.p, 3, true), {fs: 9.5, cor, b: 1, a: hor ? 'middle' : (x1 < W / 2 ? 'end' : 'start')});
    } else {
      s += `<polygon points="${pts}" fill="${cor}" fill-opacity="${0.12 + 0.5 * a}" stroke="${MV_COR.ed}" stroke-width="1"/>`;
      if (faixa) {
        const i = pans.indexOf(p);
        s += `<polygon points="${pts}" fill="none" stroke="#2f6fd6" stroke-opacity="0.55" stroke-width="${2 * faixa * k}" clip-path="url(#mvc${c.nome.replace(/\W/g, '')}${i})"/>`;
      }
      const cx = p.contorno.reduce((t, q) => t + P(q)[0], 0) / p.contorno.length, cy = p.contorno.reduce((t, q) => t + P(q)[1], 0) / p.contorno.length;
      s += mvTxt(cx, cy - 2, `P${p.id}`, {fs: 9.5, cor: MV_COR.suave}) + mvTxt(cx, cy + 11, (v.variavel ? '~' : '') + mvN(v.p, 3, true), {fs: 10.5, b: 1, cor});
    }
  }
  const dir = (c.nome.match(/^V([+-])([XY])/) || []);
  if (dir.length) {
    const sg = dir[1] === '+' ? 1 : -1, cx = W / 2, cy = H / 2;
    const [x1, y1, x2, y2] = dir[2] === 'X' ? [cx - sg * (W / 2 - 4), 12, cx - sg * (W / 2 - 40), 12] : [12, cy + sg * (H / 2 - 4), 12, cy + sg * (H / 2 - 36)];
    s += mvSeta(x1, y1, x2, y2, MV_COR.ed, 2.4, 8);
  }
  s += mvSeta(W - 30, H - 8, W - 12, H - 8, MV_COR.suave, 1, 4) + mvTxt(W - 8, H - 5, 'X', {fs: 9, cor: MV_COR.suave, a: 'start'}) +
    mvSeta(W - 30, H - 8, W - 30, H - 26, MV_COR.suave, 1, 4) + mvTxt(W - 30, H - 29, 'Y', {fs: 9, cor: MV_COR.suave});
  return s + '</svg>';
}
function mvCasosPaineis(d, local) {
  const cs = d.casos.filter(c => !!c.local === local); if (!cs.length) return '';
  const pm = Math.max(...d.casos.flatMap(c => c.paineis.map(p => Math.abs(p.p))), 1e-6);
  const desc = n => local ? 'cpe médio nas bordas' : ({'+X': 'vento soprando para +X', '-X': 'vento soprando para −X', '+Y': 'vento soprando para +Y', '-Y': 'vento soprando para −Y'}[n.slice(1, 3)] || '');
  let h = `<div class="casos">`;
  for (const c of cs) {
    h += `<div class="caso"><div class="tt">${mvE(c.nome)}<span>${desc(c.nome)}</span></div>${mvFigCasoPaineis(d, c, pm, local && d.local ? d.local.y_telhado : 0)}
      <table><thead><tr><th>painel</th><th>Cpe</th><th>Ce</th><th>p (kN/m²)</th><th>total (kN)</th></tr></thead><tbody>
      ${c.paineis.map(p => `<tr title="${mvE(p.situacao)}"><td class="e">P${p.id} <span style="color:#8a94a3">${mvE(p.papel)}</span></td><td>${p.variavel ? '~' : ''}${mvN(p.cpe, 2, true)}</td><td class="${mvCls(p.ce)}">${mvN(p.ce, 2, true)}</td><td class="${mvCls(p.p)}"><b>${mvN(p.p, 3, true)}</b></td><td>${mvN(p.total, 2, true)}</td></tr>`).join('')}
      </tbody></table>
      <div style="font-size:10.5px;color:#667085;margin-top:3px">${c.paineis.map(p => `P${p.id}: ${mvE(p.situacao)}`).join(' · ')}</div></div>`;
  }
  return h + '</div>';
}

// ---------------------------------------------------------------- pagina completa
export function memoriaVentoHTML(d) {
  if (!d || !d.entrada) return '<div class="mv"><div class="aviso">Memória ilustrada indisponível: refaça o vento ou reinicie o servidor.</div></div>';
  const e = d.entrada, g = d.geo, s2 = d.s2, q = d.q;
  let h = `<style>${MV_CSS}</style><div class="mv">`;
  let n = 0;
  const sec = (t, sub) => `<h3><span class="nr">${++n}</span>${t}${sub ? ` <small>${sub}</small>` : ''}</h3>`;

  // 1. dados e geometria
  h += sec('Edificação e dados de entrada', d.modo === 'portico' ? 'pórtico plano (XZ)' : 'vento pelos painéis de carga (3D)');
  h += `<div class="grade"><div class="fig">${mvFigPlanta(d)}<div class="leg">Planta: faces A e B = paredes longas (comprimento a); C e D = oitões. α = 90°: vento perpendicular às paredes longas.</div></div>
    <div class="fig">${mvFigCorte(d)}<div class="leg">Corte transversal (esquema${g.theta < 5 ? '; inclinação exagerada para leitura' : ''}). z = cota de referência para S2 (topo).</div></div>
    <div class="fig"><div class="kv">
      <span>V0 (isopletas, Fig. 1 da NBR 6123:2023 = mapa de 1988)</span><b>${mvN(e.V0, 1)} m/s</b>
      <span>atenção</span><b>conferir V0 no mapa de isopletas pela posição exata da obra</b>
      <span>S1 topográfico</span><b>${mvN(e.S1, 3)}</b>
      <span>categoria de rugosidade</span><b>${mvE(e.categoria)}</b>
      <span>classe</span><b>${mvE(s2.classe)}${s2.auto ? ' (automática)' : ''}</b>
      <span>grupo S3</span><b>${e.grupo}</b>
      <span>a × b × h</span><b>${mvN(g.a)} × ${mvN(g.b)} × ${mvN(g.h)} m</b>
      <span>z (topo)</span><b>${mvN(g.z)} m</b>
      <span>telhado</span><b>θ = ${mvN(g.theta, 1)}° · ${g.uma_agua ? 'uma água' : 'duas águas'}</b>
      ${d.modo === 'portico' ? `<span>largura de influência L</span><b>${mvN(g.Linf)} m</b><span>zona do pórtico</span><b>${mvE(g.zona)}</b>` : ''}
      <span>Cpi</span><b>${e.cpi.map(c => mvN(c, 2, true)).join(' ; ')}</b></div></div></div>`;

  // 2. pressao dinamica
  h += sec('Velocidade característica e pressão dinâmica', 'NBR 6123 itens 4 e 5');
  h += `<div class="fluxo"><div class="chip"><div class="l">V0</div><div class="v">${mvN(e.V0, 1)}</div></div><span class="op">×</span>
    <div class="chip"><div class="l">S1 topografia</div><div class="v">${mvN(e.S1, 3)}</div></div><span class="op">×</span>
    <div class="chip"><div class="l">S2 rugosidade/altura</div><div class="v">${mvN(s2.S2, 3)}</div></div><span class="op">×</span>
    <div class="chip"><div class="l">S3 estatístico</div><div class="v">${mvN(d.s3.S3, 2)}</div></div><span class="op">=</span>
    <div class="chip"><div class="l">Vk (m/s)</div><div class="v">${mvN(d.Vk, 2)}</div></div><span class="op">→</span>
    <div class="chip fim"><div class="l">q = 0,613·Vk²</div><div class="v">${mvN(q, 3)} kN/m²</div></div></div>`;
  const t1 = d.s1;
  const s1txt = t1.topo === 'plano' ? 'Terreno plano ou fracamente acidentado (5.2-a): S1 = 1,0.'
    : t1.topo === 'vale' ? 'Vale profundo, protegido de ventos de qualquer direção (5.2-c): S1 = 0,9.'
    : t1.topo === 'talude' ? `Topo de talude/morro (5.2-b): z = ${mvN(+t1.z || 0)} m, d = ${mvN(+t1.d || 0)} m, θ = ${mvN(+t1.theta || 0, 1)}°. S1 = 1,0 + (2,5 − z/d)·tg(θ − 3°) para 6° ≤ θ ≤ 17°; 1,0 + (2,5 − z/d)·0,31 para θ ≥ 45°; interpolação linear entre as faixas.`
    : 'Valor informado pelo usuário.';
  h += `<div class="grade"><div>
    ${mvForm('Fator topográfico S1', 'item 5.2', `S1 = <b>${mvN(e.S1, 3)}</b>`, s1txt)}
    ${mvForm('Fator de rugosidade e altura S2', 'item 5.3 · Tabelas 1 e 2', `S2 = b · Fr · (z/10)<sup>p</sup> = ${mvN(s2.b, 2)} · ${mvN(s2.Fr, 2)} · (${mvN(s2.zc)}/10)<sup>${mvN(s2.p, 3)}</sup> = <b>${mvN(s2.S2, 3)}</b>`,
      `Categoria ${mvE(s2.cat)}, classe ${mvE(s2.classe)}: b = ${mvN(s2.b, 2)}, p = ${mvN(s2.p, 3)}, Fr = ${mvN(s2.Fr, 2)}, zg = ${s2.zg} m.` +
      (s2.auto ? ` Classe pela maior dimensão max(a; b; z) = ${mvN(s2.max_dim)} m (A ≤ 20 m; B ≤ 50 m; C > 50 m).` : '') +
      (s2.zc !== s2.z ? ` Categoria V: S2 constante até 10 m (5.3.3) → z usado = ${mvN(s2.zc)} m.` : ''))}
    ${mvForm('Fator estatístico S3', 'Tabela 4', `S3 = <b>${mvN(d.s3.S3, 2)}</b>`, `Grupo ${d.s3.grupo}: ${mvE(d.s3.txt)}.`)}
    ${mvForm('Velocidade característica', 'item 5', `Vk = V0 · S1 · S2 · S3 = ${mvN(e.V0, 1)} · ${mvN(e.S1, 3)} · ${mvN(s2.S2, 3)} · ${mvN(d.s3.S3, 2)} = <b>${mvN(d.Vk, 2)} m/s</b>`)}
    ${mvForm('Pressão dinâmica', 'item 4.2', `q = 0,613 · Vk² = 0,613 · ${mvN(d.Vk, 2)}² = ${mvN(0.613 * d.Vk * d.Vk, 1)} N/m² = <b>${mvN(q, 3)} kN/m²</b>`)}
    </div><div class="fig">${mvFigS2(s2)}<div class="leg">Perfil de S2 com a altura (categoria ${mvE(s2.cat)}, classe ${mvE(s2.classe)}). O ponto é o valor usado no cálculo.</div></div></div>`;

  // 3. Cpe
  const t6 = d.tab6, tl = d.tel;
  h += sec('Coeficientes de pressão externa Cpe', 'item 6.1');
  h += `<h4>Paredes — Tabela 6 · linha “${mvE(t6.faixa)}” (h/b = ${mvN(t6.hb, 3)}) · a/b = ${mvN(t6.ab, 3)}</h4>
    <div class="leg" style="font-size:11px;color:#667085;margin-bottom:4px">α = 0°: A1B1 e A2B2 (laterais), C (barlavento), D (sotavento) · α = 90°: A (barlavento), B (sotavento), C1D1 e C2D2 (laterais) · médio: junto às arestas.</div>
    ${mvTabela(t6, 'linha')}${mvFigInterp(t6.interp)}`;
  h += `<h4>Telhado — Tabela ${tl.tabela}${tl.faixa ? ` · linha “${mvE(tl.faixa)}”` : ''} · θ = ${mvN(tl.theta, 2)}°</h4>
    <div class="grade"><div>${mvTabela(tl, 'linha')}${mvFigInterp(tl.interp)}
    ${tl.theta_usado !== tl.theta ? `<div class="aviso">θ = ${mvN(tl.theta, 2)}° fora da tabela: usada a linha extrema θ = ${mvN(tl.theta_usado, 0)}°.</div>` : ''}
    ${tl.cpe_uma_agua != null ? `<div class="aviso">Valor informado no JSON (“cpe_uma_agua”): Cpe = ${mvN(tl.cpe_uma_agua, 2, true)} em todas as direções — a Tabela 8 não foi usada.</div>` : ''}</div>
    <div class="fig">${mvFigTelhado(d)}<div class="leg">${tl.tabela === 8 ? 'Tabela 8 (uma água): H = metade alta, L = metade baixa. Colunas 90/45/0/−45/−90 = ângulo α do vento.' : 'Tabela 7 (duas águas): regiões do telhado por direção do vento.'}</div></div></div>`;

  // 4. Cpi e convencao
  h += sec('Pressão interna e coeficiente resultante', 'item 6.3.2');
  h += `<div class="grade"><div>${mvForm('Coeficiente resultante', '', 'Ce = Cpe − Cpi &nbsp;&nbsp;→&nbsp;&nbsp; p = Ce · q' + (d.modo === 'portico' ? ' &nbsp;&nbsp;→&nbsp;&nbsp; w = p · L' : ' &nbsp;&nbsp;→&nbsp;&nbsp; total = p · área'),
      `Cpi = ${e.cpi.map(c => mvN(c, 2, true)).join(' e ')} (informado). Cada Cpi gera um conjunto de casos.`)}</div>
    <div class="fig"><svg viewBox="-40 0 340 80"><rect x="140" y="10" width="20" height="60" fill="#eef3fb" stroke="${MV_COR.ed}"/>
      ${mvSeta(90, 28, 136, 28, MV_COR.p, 2.2, 8)}${mvTxt(88, 24, 'Ce > 0: pressão', {a: 'end', cor: MV_COR.p, b: 1, fs: 10.5})}${mvTxt(88, 37, '(empurra para dentro)', {a: 'end', cor: MV_COR.p, fs: 9.5})}
      ${mvSeta(164, 52, 210, 52, MV_COR.s, 2.2, 8)}${mvTxt(214, 48, 'Ce < 0: sucção', {a: 'start', cor: MV_COR.s, b: 1, fs: 10.5})}${mvTxt(214, 61, '(puxa para fora)', {a: 'start', cor: MV_COR.s, fs: 9.5})}
      ${mvTxt(150, 79, 'superfície', {fs: 9, cor: MV_COR.suave})}</svg></div></div>`;

  // 5. casos
  if (d.modo === 'portico') {
    h += sec('Casos de vento no pórtico', `w = (Cpe − Cpi) · ${mvN(q, 3)} · ${mvN(g.Linf)} (kN/m, normal à superfície)`);
    h += mvCasosPortico(d);
    if (d.cargas_barras && d.cargas_barras.length) {
      const rot = {parede_esq: 'parede esq.', parede_dir: 'parede dir.', telhado_esq: 'água esq.', telhado_dir: 'água dir.'};
      h += `<details><summary>Cargas aplicadas nas barras (componentes globais qx, qz em kN/m)</summary><div class="tw"><table><thead><tr><th>caso</th><th>região</th><th>qx</th><th>qz</th><th>barras</th></tr></thead><tbody>
        ${d.cargas_barras.map(r => `<tr><td>${mvE(r.caso)}</td><td>${rot[r.reg]}</td><td class="${mvCls(r.qx)}">${mvN(r.qx, 3, true)}</td><td class="${mvCls(r.qz)}">${mvN(r.qz, 3, true)}</td><td class="e" style="white-space:normal">${r.barras.join(', ')}</td></tr>`).join('')}
        </tbody></table></div></details>`;
    }
  } else {
    h += sec('Casos de vento nos painéis', `p = (Cpe − Cpi) · ${mvN(q, 3)} kN/m² · cor = intensidade (vermelho pressão, azul sucção)`);
    h += mvCasosPaineis(d, false);
    h += `<div style="font-size:11px;color:#667085;margin-top:4px">~ = valor médio no painel (Cpe varia por zona das Tabelas 6, 7 e 8). A soma das cargas nas barras receptoras confere com o “total”.</div>`;
    const lc = d.local;
    if (lc) {
      h += sec('Casos locais VLOC', 'cpe médio junto às arestas (item 6.1.1) — só vedações e seus apoios');
      h += `<div class="grade"><div>
        ${mvForm('Pressão para vedações (classe A)', 'item 5.3', `S2 = ${mvN(lc.b2, 2)} · 1,00 · (${mvN(lc.zc)}/10)<sup>${mvN(lc.p2, 3)}</sup> = ${mvN(lc.S2, 3)} → Vk = ${mvN(lc.Vk, 2)} m/s → q = <b>${mvN(lc.q, 3)} kN/m²</b>`)}
        ${mvForm('Faixas de borda', 'Tabela 6, Nota 4; figuras das Tabelas 7 e 8', `paredes: d = min(0,2b; h) = min(${mvN(0.2 * g.b)}; ${mvN(g.h)}) = <b>${mvN(lc.d_paredes)} m</b><br>telhado: y = min(h; 0,15b) = min(${mvN(g.h)}; ${mvN(0.15 * g.b)}) = <b>${mvN(lc.y_telhado)} m</b>`,
          `cpe médio: paredes ${mvN(lc.cpe_medio_paredes, 2, true)}; telhado ${lc.cpe_medio_telhado != null ? mvN(lc.cpe_medio_telhado, 2, true) : 'não tabelado (usa o Ce da água)'}. Fora das faixas: envoltória (menor Ce) das 4 direções.`)}
        </div><div>${mvCasosPaineis(d, true)}</div></div>`;
      if (lc.barras && lc.barras.length) h += `<details><summary>Barras verificadas com VLOC (${lc.barras.length})</summary><div style="font-size:11.5px">${lc.barras.join(', ')}</div></details>`;
    }
  }
  h += `<div class="aviso" style="margin-top:12px">Coeficientes das Tabelas 6, 7 e 8 da NBR 6123:2023 transcritos no programa — confira com a norma.</div>`;
  return h + '</div>';
}
