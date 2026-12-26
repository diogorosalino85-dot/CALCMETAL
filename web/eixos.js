// CalcMetal - eixos de referencia nas 3 dimensoes: X (1, 2, 3...), Y (A, B, C...) e niveis Z (N1, N2...).
// Ficam em M.eixos = {x: [{n: '1', p: 0}, ...], y: [...], z: [...]} (posicoes em m). Nao entram no calculo:
// servem para desenhar, prender o cursor (snap) e escolher o plano de trabalho.
import { estado, $, $$, fmt, esc, modal, status, api, apoioVet } from './estado.js';
import { UN, vUN } from './unidades.js';
import { disciplinaBarra, CAMADA_PADRAO } from './camadas.js';
import { getCtx, proj, linha, texto, alterado, ajustar, desenhar, vista } from './app.js';
import { CAD, def, hist, salvarEstado } from './cad.js';

export const FAMILIAS = ['x', 'y', 'z'];
const LETRAS = 'ABCDEFGHJKLMNPQRSTUVWXYZ';             // sem I e O, como nas pranchas
const MAX_EIXOS = 100, TOL = 1e-3;
const arred = v => Math.round(v * 1e6) / 1e6 || 0;

// ============================================================ nucleo puro (sem DOM)
export function nomePadrao(fam, i) {
  if (fam === 'x') return String(i + 1);
  if (fam === 'y') return LETRAS[i % 24].repeat(1 + Math.floor(i / 24));
  return `N${i + 1}`;
}
// "4x5 3,5" -> [5, 5, 5, 5, 3.5]; separa por espaco ou ponto e virgula, virgula = decimal. Erro -> lanca.
export function lerVaos(txt) {
  const out = [];
  for (const t of String(txt || '').trim().replace(/\s*[x×*]\s*/gi, 'x').split(/[\s;]+/).filter(Boolean)) {
    const m = t.replace(/,$/, '').match(/^(?:(\d+)x)?(\d+(?:[.,]\d+)?)$/);
    const v = m ? parseFloat(m[2].replace(',', '.')) : NaN, q = m && m[1] ? +m[1] : 1;
    if (!(v > 0) || q < 1) throw new Error(`Vão inválido: "${t}". Exemplo: 4x5 3,5 = quatro vãos de 5 e um de 3,5`);
    if (out.length + q >= MAX_EIXOS) throw new Error(`Máximo de ${MAX_EIXOS} eixos por direção.`);
    for (let i = 0; i < q; i++) out.push(v);
  }
  return out;
}
export function vaosTexto(ps) {                          // [0, 5, 10, 13.5] -> "2x5 3,5"
  const v = ps.slice(1).map((p, i) => arred(p - ps[i])), out = [];
  for (let i = 0; i < v.length;) {
    let k = i; while (k < v.length && Math.abs(v[k] - v[i]) < 1e-6) k++;
    const s = String(v[i]).replace('.', ','); out.push(k - i > 1 ? `${k - i}x${s}` : s); i = k;
  }
  return out.join(' ');
}
export function eixosDe(m = estado.M) {
  const e = (m && m.eixos) || {};
  return {x: e.x || [], y: e.y || [], z: e.z || []};
}
export const temEixos = m => FAMILIAS.some(f => eixosDe(m)[f].length);
// eixos a partir das coordenadas dos nos (cada posicao distinta vira um eixo)
export function eixosDosNos(nos) {
  const out = {};
  FAMILIAS.forEach(f => {
    const v = [];
    for (const p of nos.map(n => +n[f] || 0).sort((a, b) => a - b)) if (!v.length || p - v[v.length - 1] > TOL) v.push(arred(p));
    out[f] = v.map((p, i) => ({n: nomePadrao(f, i), p}));
  });
  return out;
}
// ordena e confere: posicao numerica, nome preenchido, sem nome nem posicao repetidos
export function validarFamilia(lista, rotulo) {
  const l = lista.map(e => ({n: String(e.n ?? '').trim(), p: e.p})).sort((a, b) => a.p - b.p);
  if (l.some(e => !Number.isFinite(e.p))) throw new Error(`${rotulo}: há posição vazia ou inválida.`);
  if (l.some(e => !e.n)) throw new Error(`${rotulo}: há eixo sem nome.`);
  if (l.length > MAX_EIXOS) throw new Error(`${rotulo}: máximo de ${MAX_EIXOS} eixos.`);
  if (new Set(l.map(e => e.n.toUpperCase())).size < l.length) throw new Error(`${rotulo}: há nomes repetidos.`);
  for (let i = 1; i < l.length; i++) if (l[i].p - l[i - 1].p < TOL) throw new Error(`${rotulo}: os eixos ${l[i - 1].n} e ${l[i].n} estão na mesma posição.`);
  return l.map(e => ({n: e.n, p: arred(e.p)}));
}
// cantos da caixa dos eixos (para o enquadramento)
export function cantosEixos(m = estado.M) {
  if (!temEixos(m)) return [];
  const e = eixosDe(m), lim = f => e[f].length ? [e[f][0].p, e[f][e[f].length - 1].p] : [0, 0], out = [];
  for (const x of lim('x')) for (const y of lim('y')) for (const z of lim('z')) out.push([x, y, z]);
  return out;
}
// barras do lancamento pelos eixos. eixos = {x, y, z: posicoes escolhidas}; op = {pilares, vigasX, vigasY, base}
// pilares entre niveis seguidos; vigas entre eixos seguidos, em cada nivel (o mais baixo so com op.base)
export function planejarLancamento(eixos, op) {
  const ord = l => [...l].sort((a, b) => a - b), X = ord(eixos.x.length ? eixos.x : [0]), Y = ord(eixos.y.length ? eixos.y : [0]), Z = ord(eixos.z), out = [];
  if (op.pilares) for (const x of X) for (const y of Y) for (let i = 1; i < Z.length; i++) out.push({tipo: 'pilar', pa: [x, y, Z[i - 1]], pb: [x, y, Z[i]]});
  for (const z of op.base ? Z : Z.slice(1)) {
    if (op.vigasX) for (const y of Y) for (let i = 1; i < X.length; i++) out.push({tipo: 'vigaX', pa: [X[i - 1], y, z], pb: [X[i], y, z]});
    if (op.vigasY) for (const x of X) for (let i = 1; i < Y.length; i++) out.push({tipo: 'vigaY', pa: [x, Y[i - 1], z], pb: [x, Y[i], z]});
  }
  return out;
}
export const eixosVisiveis = () => temEixos() && $('#ver-eixos')?.checked !== false;

// ============================================================ snap
const posicoes = l => l.length ? l : [{n: '', p: 0}];
const rotuloPonto = es => es.map(e => e.n).filter(Boolean).join('-');
// cruzamento de eixos perto do cursor. Com o plano de trabalho fixo, so valem os do plano.
export function snapCruzamento(sx, sy, pl, fixo, dmax = 11) {
  if (!eixosVisiveis()) return null;
  const e = eixosDe(), F = FAMILIAS.map(f => posicoes(e[f]));
  if (FAMILIAS.filter(f => e[f].length).length < 2) return null;
  if (fixo) F[pl.k] = [F[pl.k].find(a => Math.abs(a.p - pl.nivel) < TOL) || {n: '', p: pl.nivel}];
  let melhor = null, dm = dmax, cm = Infinity;
  for (const a of F[0]) for (const b of F[1]) for (const c of F[2]) {
    const p = [a.p, b.p, c.p], q = proj(p), d = Math.hypot(q[0] - sx, q[1] - sy);
    if (d > dmax) continue;
    const fora = Math.abs(p[pl.k] - pl.nivel);           // eixos sobrepostos na vista: vale o mais perto do plano atual
    if (d < dm - 0.5 || (d < dm + 0.5 && fora < cm - 1e-9)) { dm = Math.min(d, dm); cm = fora; melhor = {p, tipo: 'eixos ' + rotuloPonto([a, b, c])}; }
  }
  return melhor;
}
// barra (a -> f) cortada por um eixo perto do cursor
export function snapBarraEixo(sx, sy, a, f, dmax = 9) {
  if (!eixosVisiveis()) return null;
  const e = eixosDe(); let melhor = null, dm = dmax;
  FAMILIAS.forEach((fam, k) => {
    const d = f[k] - a[k]; if (Math.abs(d) < TOL) return;
    for (const ex of e[fam]) {
      const t = (ex.p - a[k]) / d; if (t <= 1e-6 || t >= 1 - 1e-6) continue;
      const p = [0, 1, 2].map(i => i === k ? ex.p : arred(a[i] + t * (f[i] - a[i]))), q = proj(p), dist = Math.hypot(q[0] - sx, q[1] - sy);
      if (dist < dm) { dm = dist; melhor = {p, tipo: `barra × eixo ${ex.n}`}; }
    }
  });
  return melhor;
}
// prende ao eixo mais perto as coordenadas `dirs` (indices 0..2) do ponto p
export function snapLinhaEixo(p, dirs, dmax = 8) {
  if (!eixosVisiveis()) return null;
  const e = eixosDe(), s0 = proj(p), q = p.slice(), nomes = [];
  for (const k of dirs) {
    let dm = dmax, m = null;
    for (const ex of e[FAMILIAS[k]]) {
      const t = p.slice(); t[k] = ex.p; const s = proj(t), d = Math.hypot(s[0] - s0[0], s[1] - s0[1]);
      if (d < dm) { dm = d; m = ex; }
    }
    if (m) { q[k] = m.p; nomes.push(m.n); }
  }
  return nomes.length ? {p: q.map(arred), tipo: nomes.length > 1 ? 'eixos ' + nomes.join('-') : `sobre eixo ${nomes[0]}`} : null;
}

// ============================================================ desenho
export function desenharEixos(pl, fixo) {
  sincronizarSelecao();
  if (!eixosVisiveis() || !['modelo', 'solido'].includes($('#modo').value)) return;
  const e = eixosDe(), ctx = getCtx(), s = estado.cam.s || 1, escuro = document.documentElement.dataset.theme === 'dark';
  const cor = escuro ? '#7dd3fc' : '#0e7490', ext = 34 / s;
  const o = proj([0, 0, 0]), comp = k => { const v = [0, 0, 0]; v[k] = 1; const q = proj(v); return Math.hypot(q[0] - o[0], q[1] - o[1]) / s; };
  const vis = [0, 1, 2].map(k => comp(k) > 0.12);        // direcao que aparece na vista (nao esta de topo)
  const L = FAMILIAS.map(f => { const v = e[f].map(a => a.p); return v.length ? [v[0], v[v.length - 1]] : [0, 0]; });
  const V = FAMILIAS.map(f => posicoes(e[f]).map(a => a.p));
  ctx.save();
  // malha: linhas em cada direcao que tem extensao, passando pelos cruzamentos das outras duas
  const naTela = new Set(), linhas = [];                 // linhas sobrepostas na vista: desenha uma vez so, a do plano primeiro
  for (let k = 0; k < 3; k++) {
    if (!vis[k] || (L[k][1] - L[k][0] < TOL && FAMILIAS.every((f, i) => i === k || !e[f].length))) continue;
    const [i, j] = [0, 1, 2].filter(q => q !== k);
    for (const a of V[i]) for (const b of V[j]) {
      const p = [0, 0, 0], q = [0, 0, 0]; p[i] = q[i] = a; p[j] = q[j] = b; p[k] = L[k][0] - ext * 0.5; q[k] = L[k][1] + ext * 0.5;
      const noPlano = !fixo || (pl.k === i ? Math.abs(a - pl.nivel) < TOL : pl.k === j ? Math.abs(b - pl.nivel) < TOL : false);
      linhas.push([proj(p), proj(q), noPlano]);
    }
  }
  linhas.sort((a, b) => b[2] - a[2]);
  for (const [P, Q, noPlano] of linhas) {
    const ch = [P[0], P[1], Q[0], Q[1]].map(Math.round).join();
    if (naTela.has(ch)) continue; naTela.add(ch);
    ctx.globalAlpha = noPlano ? (fixo ? 0.85 : 0.5) : 0.16;
    linha(P, Q, cor, fixo && noPlano ? 1.2 : 0.9, [12, 3, 2, 3]);
  }
  // identificacao: bolha na ponta do eixo, no nivel mais baixo. A ponta corre na direcao que aparece na vista.
  const base = L.map(l => l[0]), pontas = [];
  FAMILIAS.forEach((f, k) => {
    if (!e[f].length || !vis[k]) return;
    const pref = {0: [1, 2], 1: [0, 2], 2: [0, 1]}[k].find(d => vis[d]);
    for (const a of e[f]) {
      const canto = f === 'z' && vis.every(Boolean);     // em 3D o nivel vai no canto oposto ao das bolhas
      const p = (canto ? L.map(l => l[1]) : base).slice(); p[k] = a.p;
      const A = proj(p); p[pref] += canto ? ext : -ext; const B = proj(p);
      const n = Math.hypot(B[0] - A[0], B[1] - A[1]) || 1, u = [(B[0] - A[0]) / n, (B[1] - A[1]) / n];
      pontas.push({f, k, a, A, B: [A[0] + u[0] * 40, A[1] + u[1] * 40]});
    }
  });
  ctx.setLineDash([]);
  for (const t of pontas) {
    ctx.globalAlpha = 0.7; linha(t.A, t.B, cor, 0.9, [12, 3, 2, 3]); ctx.globalAlpha = 1; ctx.setLineDash([]);
    if (t.f === 'z') {
      const lado = t.B[0] < t.A[0] - 1 ? 'right' : 'left';
      texto(`${t.a.n}  ${t.a.p >= 0 ? '+' : ''}${fmt(UN.L(t.a.p), UN.dL(2))}`, [t.B[0] + (lado === 'right' ? -4 : 4), t.B[1] + 4], cor, lado, 11.5);
      continue;
    }
    const r = Math.max(10, 4 + String(t.a.n).length * 3.6);
    ctx.beginPath(); ctx.arc(t.B[0], t.B[1], r, 0, 7); ctx.fillStyle = escuro ? '#0f172a' : '#fff'; ctx.fill();
    ctx.strokeStyle = cor; ctx.lineWidth = 1.3; ctx.stroke();
    texto(String(t.a.n), [t.B[0], t.B[1] + 4], cor, 'center', 11.5);
  }
  // vao entre eixos vizinhos, se couber
  for (let i = 1; i < pontas.length; i++) {
    const a = pontas[i - 1], b = pontas[i];
    if (a.f !== b.f || Math.hypot(b.B[0] - a.B[0], b.B[1] - a.B[1]) < (a.f === 'z' ? 40 : 62)) continue;
    texto(fmt(UN.L(b.a.p - a.a.p), UN.dL(2)), [(a.B[0] + b.B[0]) / 2, (a.B[1] + b.B[1]) / 2 + 4], cor, a.f === 'z' ? 'right' : 'center', 10.5);
  }
  ctx.restore();
}

// ============================================================ plano de trabalho pelo eixo
const PLANO_DE = {x: ['YZ', 'yz'], y: ['XZ', 'xz'], z: ['XY', 'xy']};
export function irParaEixo(fam, i) {
  const a = eixosDe()[fam][i]; if (!a) return;
  CAD.plano = {modo: PLANO_DE[fam][0], nivel: a.p};
  vista(PLANO_DE[fam][1]);
  CAD.atualizarStatus();
  hist(`Plano de trabalho no eixo ${a.n}: ${PLANO_DE[fam][0]}, ${fam.toUpperCase()} = ${fmt(UN.L(a.p), UN.dL(3))} ${UN.l}. Os pontos clicados caem neste plano.`, 'ok');
}
let assinatura = null;
function sincronizarSelecao() {                          // lista "plano" da barra de vistas acompanha eixos e comando PLANO
  const s = $('#eixo-plano'); if (!s) return;
  const e = eixosDe(), ass = JSON.stringify(e) + UN.l;
  if (ass !== assinatura) {
    assinatura = ass; s.closest('.grupo').hidden = !temEixos();
    const rot = {x: 'Eixos X (vista lateral)', y: 'Eixos Y (vista frontal)', z: 'Níveis (planta)'};
    s.innerHTML = '<option value="">automático</option>' + FAMILIAS.map(f => e[f].length ? `<optgroup label="${rot[f]}">${e[f].map((a, i) =>
      `<option value="${f}:${i}">${esc(a.n)} (${f.toUpperCase()} = ${fmt(UN.L(a.p), UN.dL(2))})</option>`).join('')}</optgroup>` : '').join('');
  }
  let v = '';
  if (CAD.plano.modo !== 'auto') for (const f of FAMILIAS) if (PLANO_DE[f][0] === CAD.plano.modo) {
    const i = e[f].findIndex(a => Math.abs(a.p - (CAD.plano.nivel ?? 0)) < TOL); if (i >= 0) v = `${f}:${i}`;
  }
  if (s.value !== v) s.value = v;
}

// ============================================================ janela de edicao
const TIT = {x: ['Eixos em X', '1, 2, 3…'], y: ['Eixos em Y', 'A, B, C…'], z: ['Níveis (Z)', 'N1, N2…']};
export function abrirEixos() {
  if (!estado.M) return status('Abra ou crie um modelo primeiro.', 'erro');
  const T = JSON.parse(JSON.stringify(eixosDe())); // copia de trabalho em unidade da interface
  for (const f of FAMILIAS) T[f].forEach(a => { a.p = arred(UN.L(a.p)); });
  const br = v => Number.isFinite(v) ? String(v).replace('.', ',') : '';
  modal('Eixos de referência', `<div class="dica">Vãos separados por espaço: <b>4x5 3,5</b> = quatro vãos de 5 e um de 3,5. Um eixo só: preencha apenas o início.
      Os eixos não entram no cálculo; servem para lançar as barras.</div>
    <div class="eixos-cols">${FAMILIAS.map(f => `<div class="eixos-col" data-f="${f}"><h4>${TIT[f][0]} <span class="dica">${TIT[f][1]}</span></h4>
      <label>Início (${UN.l})<input data-e="ini" placeholder="0" autocomplete="off"></label>
      <label>Vãos (${UN.l})<input data-e="vaos" placeholder="${f === 'x' ? 'ex.: 4x5 3,5' : f === 'y' ? 'ex.: 2x6' : 'ex.: 2x3'}" autocomplete="off"></label>
      <div class="erro" data-e="erro" hidden></div>
      <div class="eixos-lista" data-e="lista"></div><button type="button" class="btn mini" data-e="mais">+ eixo</button></div>`).join('')}</div>
    <div class="botoes" style="margin-top:8px"><button type="button" class="btn" id="eixos-nos">Criar a partir dos nós do modelo</button>
      <button type="button" class="btn" id="eixos-limpar">Limpar tudo</button></div>`, () => {
    const novo = {};
    for (const f of FAMILIAS) {
      const er = $(`.eixos-col[data-f="${f}"] [data-e="erro"]`); if (!er.hidden) throw new Error(er.textContent);
      novo[f] = validarFamilia(T[f], TIT[f][0]).map(a => ({n: a.n, p: arred(UN.iL(a.p))}));
    }
    const tinha = temEixos(), vazio = !estado.M.nos.length;
    salvarEstado();
    if (FAMILIAS.some(f => novo[f].length)) estado.M.eixos = novo; else delete estado.M.eixos;
    if (CAD.plano.modo !== 'auto') { CAD.plano = {modo: 'auto', nivel: null}; CAD.atualizarStatus(); }
    if ($('#ver-eixos')) $('#ver-eixos').checked = true;
    const des = estado.DESATUALIZADO;                    // eixos nao mudam o calculo: resultado continua valendo
    alterado(false);
    estado.DESATUALIZADO = des; $('#desatualizado').hidden = !des;
    if (vazio && novo.x.length > 1 && novo.y.length > 1) vista('3d'); else if (!tinha) ajustar();
    desenhar();
    hist(`Eixos: ${novo.x.length} em X, ${novo.y.length} em Y, ${novo.z.length} níveis.`, 'ok');
  }, 'Aplicar');
  $('#modal .caixa').classList.add('larga');
  const col = f => $(`.eixos-col[data-f="${f}"]`);
  const lista = f => {
    $('[data-e="lista"]', col(f)).innerHTML = T[f].map((a, i) => `<div class="eixos-lin"><input data-i="${i}" data-k="n" value="${esc(a.n)}" aria-label="nome do eixo" title="nome">
      <input data-i="${i}" data-k="p" value="${br(a.p)}" aria-label="posição do eixo" title="posição (${UN.l})"><button type="button" class="btn mini" data-del="${i}" title="Remover">×</button></div>`).join('')
      || '<div class="dica">nenhum</div>';
    $$('input', $('[data-e="lista"]', col(f))).forEach(inp => inp.oninput = () => {
      T[f][+inp.dataset.i][inp.dataset.k] = inp.dataset.k === 'n' ? inp.value : (inp.value.trim() === '' ? NaN : Number(inp.value.trim().replace(',', '.')));
      if (inp.dataset.k === 'p') campos(f);
    });
    $$('[data-del]', col(f)).forEach(bt => bt.onclick = () => { T[f].splice(+bt.dataset.del, 1); lista(f); campos(f); });
  };
  const campos = f => {                                  // lista -> inicio e vaos
    const ps = T[f].map(a => a.p).filter(Number.isFinite).sort((a, b) => a - b);
    $('[data-e="ini"]', col(f)).value = ps.length ? br(ps[0]) : ''; $('[data-e="vaos"]', col(f)).value = vaosTexto(ps); $('[data-e="erro"]', col(f)).hidden = true;
  };
  for (const f of FAMILIAS) {
    const c = col(f), ini = $('[data-e="ini"]', c), va = $('[data-e="vaos"]', c), er = $('[data-e="erro"]', c);
    const gerar = () => {
      try {
        const v = lerVaos(va.value), ti = ini.value.trim(), i0 = ti === '' ? 0 : Number(ti.replace(',', '.'));
        if (!Number.isFinite(i0)) throw new Error('Início inválido.');
        const ps = ti === '' && !v.length ? [] : v.reduce((l, d) => [...l, arred(l[l.length - 1] + d)], [i0]);
        T[f] = ps.map((p, i) => ({n: T[f][i]?.n || nomePadrao(f, i), p})); er.hidden = true; lista(f);
      } catch (e) { er.textContent = e.message; er.hidden = false; }
    };
    ini.oninput = va.oninput = gerar;
    $('[data-e="mais"]', c).onclick = () => {
      const u = T[f][T[f].length - 1], usados = new Set(T[f].map(a => a.n)); let i = T[f].length; while (usados.has(nomePadrao(f, i))) i++;
      T[f].push({n: nomePadrao(f, i), p: u && Number.isFinite(u.p) ? arred(u.p + UN.L(f === 'z' ? 3 : 5)) : 0}); lista(f); campos(f);
    };
    lista(f); campos(f);
  }
  $('#eixos-nos').onclick = () => {
    if (!estado.M.nos.length) return status('O modelo ainda não tem nós.', 'erro');
    const e = eixosDosNos(estado.M.nos), muitos = FAMILIAS.filter(f => e[f].length > MAX_EIXOS);
    for (const f of FAMILIAS) if (!muitos.includes(f)) { T[f] = e[f].map(a => ({n: a.n, p: arred(UN.L(a.p))})); lista(f); campos(f); }
    if (muitos.length) status(`Mais de ${MAX_EIXOS} posições em ${muitos.join(', ').toUpperCase()}: direção não alterada.`, 'erro');
  };
  $('#eixos-limpar').onclick = () => { for (const f of FAMILIAS) { T[f] = []; lista(f); campos(f); } };
}

// ============================================================ lancamento opcional pelos eixos
const MAX_LANCAR = 2000;
let ULT = null;                                          // ultima escolha, para repetir
export function abrirLancar() {
  if (!estado.M) return status('Abra ou crie um modelo primeiro.', 'erro');
  const e = eixosDe();
  if (e.z.length < 2 || !(e.x.length + e.y.length)) {
    abrirEixos(); return status('Para lançar, crie antes eixos em X ou Y e pelo menos dois níveis.', 'erro');
  }
  const u = ULT || {}, pf = CAD.perfilPadrao();
  const lin = (k, rot, on) => `<div class="eixos-lanc"><label><input type="checkbox" data-l="${k}" ${on ? 'checked' : ''} ${on === null ? 'disabled' : ''}> ${rot}</label>
      <input data-s="${k}" list="lista-perfis" value="${esc(u['s_' + k] || pf)}" autocomplete="off" aria-label="perfil: ${rot}" ${on === null ? 'disabled' : ''}></div>`;
  const op = (k, tem) => tem ? (u[k] ?? true) : null;
  modal('Lançar pelos eixos', `<div class="dica">Cria pilares e vigas entre os eixos marcados. Onde já houver barra, ela é mantida. Desfaça tudo com um Ctrl+Z.</div>
    ${lin('pilares', 'Pilares', op('pilares', true))}
    ${lin('vigasX', 'Vigas na direção X', op('vigasX', e.x.length > 1))}
    ${lin('vigasY', 'Vigas na direção Y', op('vigasY', e.y.length > 1))}
    <div class="eixos-op"><label><input type="checkbox" data-l="base" ${u.base ? 'checked' : ''}> vigas também no nível mais baixo</label>
      <label><input type="checkbox" data-l="girar" ${u.girar ? 'checked' : ''}> girar os pilares 90°</label>
      <label>apoio na base dos pilares <select data-l="apoio"><option value="">não criar</option><option value="engaste">engaste</option><option value="articulado">articulado</option></select></label></div>
    ${FAMILIAS.map(f => e[f].length ? `<h4>${TIT[f][0]}</h4><div class="eixos-marca">${e[f].map((a, i) => `<label title="${f.toUpperCase()} = ${fmt(UN.L(a.p), UN.dL(2))} ${UN.l}"><input type="checkbox" data-m="${f}" value="${i}" checked> ${esc(a.n)}</label>`).join('')}</div>` : '').join('')}
    <div class="aviso" id="lanc-total" style="margin-top:8px"></div>`, async () => {
    const {o, plano} = ler();
    if (!plano.length) throw new Error('Nada a lançar: marque o que criar e pelo menos dois níveis.');
    if (plano.length > MAX_LANCAR) throw new Error(`São ${plano.length} barras; o máximo por vez é ${MAX_LANCAR}. Desmarque alguns eixos.`);
    const chave = {pilar: 'pilares', vigaX: 'vigasX', vigaY: 'vigasY'}, usados = [...new Set(plano.map(p => o['s_' + chave[p.tipo]]))];
    for (const s of usados) {
      if (!s) throw new Error('Escolha o perfil de tudo o que está marcado.');
      try { await api('/api/perfil?nome=' + encodeURIComponent(s)); } catch (er) { throw new Error(`Perfil "${s}": ${er.message}`); }
    }
    const M = estado.M, concPad = M.concreto_padrao || 'C25', acoPad = M.material_padrao && !(estado.CONCRETOS || {})[M.material_padrao] ? M.material_padrao : 'ASTM A572 GR50';
    const modelo = p => {
      const b = {secao: o['s_' + chave[p.tipo]]}, disc = disciplinaBarra(b);
      b.material = disc === 'concreto' ? concPad : acoPad;
      if (estado.DISCIPLINAS) estado.DISCIPLINAS[disc] = true;
      if (M.camada_atual && M.camada_atual !== CAMADA_PADRAO) b.camada = M.camada_atual;
      if (p.tipo === 'pilar' && o.girar) b.beta = 90;
      return b;
    };
    if (CAD.cmd) CAD.cancelar();
    ULT = o; $('#modo').value = 'modelo';
    const zb = Math.min(...plano.filter(p => p.tipo === 'pilar').map(p => p.pa[2]));
    const ids = CAD.lancarBarras(plano.map(p => ({...p, modelo: modelo(p)})), donos => {
      if (!o.apoio) return;
      const nos = new Map(M.nos.map(n => [n.id, n]));
      for (const b of M.barras) if (donos.get(b.id)?.tipo === 'pilar') for (const id of [b.ni, b.nf]) {
        const n = nos.get(id); if (Math.abs(n.z - zb) < TOL && !apoioVet(n.apoio).some(Boolean)) n.apoio = o.apoio;
      }
    });
    const msg = ids.length ? `${ids.length} barra(s) lançada(s) e selecionada(s).` : 'Nenhuma barra nova: todos os trechos já tinham barra.';
    hist(msg, 'ok'); status(msg); desenhar();
  }, 'Lançar');
  const corpo = $('#modal-corpo');
  if (u.apoio) $('[data-l="apoio"]', corpo).value = u.apoio;
  const ler = () => {
    const o = {}; for (const i of $$('[data-l]', corpo)) o[i.dataset.l] = i.type === 'checkbox' ? i.checked && !i.disabled : i.value;
    for (const i of $$('[data-s]', corpo)) o['s_' + i.dataset.s] = i.value.trim();
    const esc_ = {}; for (const f of FAMILIAS) esc_[f] = $$(`[data-m="${f}"]:checked`, corpo).map(i => e[f][+i.value].p);
    const sem = FAMILIAS.some(f => f !== 'z' && e[f].length && !esc_[f].length);
    return {o, plano: sem ? [] : planejarLancamento(esc_, o)};
  };
  const total = () => {
    const {plano} = ler(), np = plano.filter(p => p.tipo === 'pilar').length;
    $('#lanc-total').textContent = plano.length ? `${plano.length} trechos: ${np} de pilar e ${plano.length - np} de viga.` : 'Nada a lançar com esta escolha.';
  };
  corpo.oninput = total; total();
}

export function initEixos() {
  def(['LANCAR', 'LANÇAR', 'LC'], () => ({inicio() { this.feito = true; setTimeout(abrirLancar, 0); }}), 'opcional: lança pilares e vigas pelos eixos');
  estado.ACOES_EXTRA['lancar-eixos'] = abrirLancar;
  def(['EIXOS', 'EIXO', 'EI'], () => ({inicio() { this.feito = true; setTimeout(abrirEixos, 0); }}), 'eixos de referência em X, Y e níveis Z');
  estado.ACOES_EXTRA.eixos = abrirEixos;
  const s = $('#eixo-plano');
  if (s) s.onchange = () => {
    if (!s.value) { CAD.plano = {modo: 'auto', nivel: null}; CAD.atualizarStatus(); desenhar(); return; }
    const [f, i] = s.value.split(':'); irParaEixo(f, +i); s.blur();
  };
}
