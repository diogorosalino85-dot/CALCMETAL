// ============================================================ calculadora de capacidade (aba "Calculadora")
// Perfil isolado: vão, vínculos, travamentos e tipo de carga -> carga característica máxima (ELU e ELS),
// critério determinante, curva carga × vão e comparação entre perfis. Cálculo no servidor: /api/capacidade
// (mesmas rotinas de resistência do dimensionamento).
import { estado, $, $$, esc, num, api, status } from './estado.js';
import { abrirEditorPerfil, perfilParaEditor, carregarPerfis } from './app.js';

export const CALC = {
  p: {perfil: 'Ue 150 x 60 x 20 x 2', aco: 'ASTM A36', L: 5, vinculo: 'biapoiada', tipo: 'q', eixo: 'forte', beta: 0, un: 'kgf', a: '',
      N_fixo: 10, q_fixo: 1, trav_lateral: '', trav_plano: '', lateral_torcao: true, aplicacao: 'centro',
      gama: 1.4, peso_proprio: true, lim_flecha: 250, Lmin: 0.5, Lmax: 12, passo: 0.5, comparar: []},
  r: null, seq: 0, tm: null, erro: null, ocupado: false,
};
try { Object.assign(CALC.p, JSON.parse(localStorage.getItem('cm_calc') || '{}')); } catch (e) {}
if (CALC.p.eixo === 'fraco' && !+CALC.p.beta) { CALC.p.beta = 90; CALC.p.eixo = 'forte'; }   // versao anterior

// unidades de força exibidas (o servidor calcula sempre em kN): kN ou kgf
const KGF = 1 / 0.00980665;
function calcUn() {
  const kgf = CALC.p.un === 'kgf';
  return {k: kgf ? KGF : 1, F: kgf ? 'kgf' : 'kN', q: kgf ? 'kgf/m' : 'kN/m', M: kgf ? 'kgf·m' : 'kN·m'};
}
const calcUR = r => r.unidade === 'kN/m' ? calcUn().q : calcUn().F;     // unidade do resultado principal

const CALC_TIPOS = [['q', 'carga distribuída q'], ['P', 'carga concentrada P'], ['compressao', 'compressão axial N'],
  ['tracao', 'tração axial N'], ['N+q', 'N fixo (compressão) + q máximo'], ['q+N', 'q fixo + N (compressão) máximo']];
const CALC_VINC = [['biapoiada', 'biapoiada'], ['biengastada', 'biengastada'], ['apoio_engaste', 'apoio + engaste'], ['balanco', 'balanço (engaste + livre)']];
const calcTransv = t => ['q', 'P', 'N+q', 'q+N'].includes(t);

// "1,5; 3" -> [1.5, 3] · "a cada 1,5" ou "@1,5" -> posições a cada 1,5 m · "2x" ou "2 trav" -> 2 igualmente espaçados
function calcTravs(txt, L) {
  txt = String(txt || '').trim().toLowerCase(); if (!txt || !(L > 0)) return [];
  let m = txt.match(/^(?:a\s*cada|@)\s*([\d.,]+)/);
  if (m) { const s = num(m[1]); const out = []; if (s > 0) for (let x = s; x < L - 1e-6 && out.length < 200; x += s) out.push(+x.toFixed(4)); return out; }
  m = txt.match(/^(\d+)\s*(x|trav)/);
  if (m) { const n = +m[1]; return Array.from({length: n}, (_, i) => +((i + 1) * L / (n + 1)).toFixed(4)); }
  return txt.split(/[;\s]+/).map(num).filter(v => v > 0 && v < L);
}

export function renderCalc() {
  const ACOS = estado.ACOS;
  const el = $('#calc'); if (!el) return;
  const p = CALC.p, t = p.tipo;
  const op = (lista, v) => lista.map(([k, r]) => `<option value="${k}" ${k === v ? 'selected' : ''}>${esc(r)}</option>`).join('');
  const acos = Object.keys(ACOS || {}); if (!acos.includes(p.aco)) acos.unshift(p.aco);
  const temPerfil = !!String(p.perfil || '').trim();
  el.innerHTML = `<div class="cartao calc"><h3>Calculadora de capacidade <span class="dica">perfil isolado</span></h3>
    <div class="form">
      <label class="larga">Perfil<span class="campo-linha" style="flex-wrap:wrap"><input data-c="perfil" list="lista-perfis" value="${esc(p.perfil)}" style="min-width:140px">
        <button class="btn mini" id="calc-dosel" title="Usar o perfil da barra selecionada no desenho ou do navegador de perfis">← seleção</button>
        <button class="btn mini" id="calc-editar-perfil" ${temPerfil ? '' : 'hidden'} title="Editar as dimensões deste perfil (se for do catálogo, cria uma cópia personalizada)">Editar</button>
        <button class="btn mini primario" id="calc-novo-perfil" title="Criar um perfil com nome, família e dimensões próprias">+ Meu perfil</button></span>
        <span class="dica" style="font-size:11px;margin-top:2px">Escolha da lista, digite dimensões direto (ex.: <code>Ue 200x75x20x2</code>), clique em <b>Editar</b> ou crie em <b>+ Meu perfil</b>.</span></label>
      <label>Aço<select data-c="aco">${acos.map(k => `<option ${k === p.aco ? 'selected' : ''}>${esc(k)}</option>`).join('')}</select></label>
      <label>Vão L (m)<input data-c="L" inputmode="decimal" value="${esc(p.L)}"></label>
      <label>Vínculos<select data-c="vinculo">${op(CALC_VINC, p.vinculo)}</select></label>
      <label>Carga<select data-c="tipo">${op(CALC_TIPOS, t)}</select></label>
      <label>Unidade<select data-c="un">${op([['kgf', 'kgf · kgf/m · kgf·m'], ['kN', 'kN · kN/m · kN·m']], p.un)}</select></label>
      ${calcTransv(t) ? `<label class="larga" title="Giro do perfil em torno do eixo da barra (como o β das barras do modelo). A carga é vertical: com β ≠ 0 ela se divide entre z' (My) e y' (Mz) — flexão oblíqua.">Giro do perfil β (graus)
        <span class="campo-linha"><input data-c="beta" inputmode="decimal" value="${esc(p.beta)}" style="width:70px">
        ${[0, 90, 180, 270].map(g => `<button class="btn mini ${+p.beta === g ? 'primario' : ''}" data-beta="${g}">${g}°</button>`).join('')}</span></label>
      <div class="larga calc-secao" id="calc-secao"></div>
      <label title="Carga na mesa superior é desestabilizante para a flambagem lateral com torção">Aplicação<select data-c="aplicacao">${op([['centro', 'no centro de gravidade'], ['superior', 'mesa superior (desestabiliza)'], ['inferior', 'mesa inferior']], p.aplicacao)}</select></label>` : ''}
      ${t === 'P' ? `<label>Posição de P, x (m)<input data-c="a" inputmode="decimal" value="${esc(p.a)}" placeholder="${p.vinculo === 'balanco' ? 'ponta' : 'meio do vão'}"></label>` : ''}
      ${t === 'N+q' ? `<label>N fixo, compressão (${calcUn().F})<input data-c="N_fixo" inputmode="decimal" value="${esc(p.N_fixo)}"></label>` : ''}
      ${t === 'q+N' ? `<label>q fixo (${calcUn().q})<input data-c="q_fixo" inputmode="decimal" value="${esc(p.q_fixo)}"></label>` : ''}
      <label class="larga" title="Posições em m a partir do apoio esquerdo (1,5; 3) · 'a cada 1,5' · '2x' = 2 travamentos igualmente espaçados">Travamentos laterais (Lz, Lb da FLT, Lt)<input data-c="trav_lateral" value="${esc(p.trav_lateral)}" placeholder="nenhum · ex.: 1,5; 3 · a cada 1,5 · 2x"></label>
      <label class="larga" title="Travamentos contra deslocamento no plano de flexão do eixo forte (reduzem Ly)">Travamentos no plano (Ly)<input data-c="trav_plano" value="${esc(p.trav_plano)}" placeholder="nenhum"></label>
      <label class="larga" style="flex-direction:row;align-items:center;gap:4px"><input type="checkbox" data-c="lateral_torcao" ${p.lateral_torcao ? 'checked' : ''}> travamentos laterais também impedem a torção (Lt = trecho)</label>
      <label>γ da carga<input data-c="gama" inputmode="decimal" value="${esc(p.gama)}"></label>
      ${calcTransv(t) ? `<label>Flecha limite L/<input data-c="lim_flecha" inputmode="decimal" value="${esc(p.lim_flecha)}" placeholder="0 = não verificar"></label>` : ''}
      <label class="larga" style="flex-direction:row;align-items:center;gap:4px"><input type="checkbox" data-c="peso_proprio" ${p.peso_proprio ? 'checked' : ''}> incluir peso próprio (barra horizontal, γ = 1,25)</label>
    </div>
    <div class="botoes"><button class="btn primario" id="calc-ir">Calcular</button><span class="dica" id="calc-st"></span></div></div>
    <div id="calc-perfil-editor" hidden></div>
    <div id="calc-res">${calcResultadoHTML()}</div>`;
  ligarCalc();
}

function calcCorpo() {
  const p = CALC.p, L = num(p.L);
  const lat = calcTravs(p.trav_lateral, L), pla = calcTravs(p.trav_plano, L);
  return {perfil: String(p.perfil).trim(), aco: p.aco, L, vinculo: p.vinculo, tipo: p.tipo, eixo: 'forte', beta: calcTransv(p.tipo) ? num(p.beta) : 0, unidade: p.un,
    a: p.tipo === 'P' && String(p.a).trim() !== '' ? num(p.a) : null, N_fixo: num(p.N_fixo) / calcUn().k, q_fixo: num(p.q_fixo) / calcUn().k,
    trav_lateral: lat, trav_plano: pla, lateral_torcao: !!p.lateral_torcao, aplicacao: calcTransv(p.tipo) ? p.aplicacao : 'centro',
    gama: num(p.gama) || 1.4, peso_proprio: !!p.peso_proprio, lim_flecha: calcTransv(p.tipo) ? num(p.lim_flecha) : 0,
    comparar: p.comparar, curva: {ativa: true, Lmin: num(p.Lmin) || 0.5, Lmax: num(p.Lmax) || 12, passo: num(p.passo) || 0.5}};
}

async function calcular_capacidade() {
  const corpo = calcCorpo();
  if (!corpo.perfil || !(corpo.L > 0)) return;
  const seq = ++CALC.seq; CALC.ocupado = true;
  const st = $('#calc-st'); if (st) st.textContent = 'calculando… (perfil novo: ~2 s na 1ª vez)';
  try {
    const r = await api('/api/capacidade', corpo);
    if (seq !== CALC.seq) return;
    CALC.r = r; CALC.erro = null;
  } catch (e) { if (seq !== CALC.seq) return; CALC.erro = e.message; CALC.r = null; }
  CALC.ocupado = false;
  const el = $('#calc-res'); if (el) { el.innerHTML = calcResultadoHTML(); ligarResultadoCalc(); }
  if ($('#calc-st')) $('#calc-st').textContent = '';
}

function salvarCalc() { try { localStorage.setItem('cm_calc', JSON.stringify(CALC.p)); } catch (e) {} }
function agendarCalc() { clearTimeout(CALC.tm); CALC.tm = setTimeout(calcular_capacidade, 450); }

function ligarCalc() {
  const el = $('#calc');
  $$('[data-c]', el).forEach(inp => {
    const k = inp.dataset.c;
    const ev = inp.tagName === 'SELECT' || inp.type === 'checkbox' ? 'change' : 'input';
    inp.addEventListener(ev, () => {
      CALC.p[k] = inp.type === 'checkbox' ? inp.checked : inp.value;
      if (k === 'un') {      // converte as cargas fixas digitadas para a nova unidade
        const f = inp.value === 'kgf' ? KGF : 1 / KGF;
        for (const c of ['N_fixo', 'q_fixo']) CALC.p[c] = +(num(CALC.p[c]) * f).toPrecision(6);
        salvarCalc(); renderCalc(); return calcular_capacidade();     // memória vem do servidor na unidade escolhida
      }
      if (k === 'beta' || k === 'perfil') desenharSecaoCalc();
      if (k === 'perfil') {
        const btnEd = $('#calc-editar-perfil');
        if (btnEd) btnEd.hidden = !String(CALC.p.perfil || '').trim();
      }
      if (k === 'tipo') {    // peso próprio: padrão ligado para cargas transversais, desligado para axiais (pilar/diagonal)
        CALC.p.peso_proprio = calcTransv(inp.value);
        salvarCalc(); renderCalc(); return calcular_capacidade();
      }
      salvarCalc();
      if (inp.tagName === 'SELECT' || inp.type === 'checkbox') { if (k === 'vinculo') renderCalc(); calcular_capacidade(); }
      else agendarCalc();
    });
  });
  $('#calc-ir').onclick = calcular_capacidade;
  $$('[data-beta]', el).forEach(b => b.onclick = () => { CALC.p.beta = +b.dataset.beta; salvarCalc(); renderCalc(); calcular_capacidade(); });
  desenharSecaoCalc();
  $('#calc-dosel').onclick = () => {
    const M = estado.M, SEL = estado.SEL, PERFIS = estado.PERFIS;
    let n = null;
    if (SEL && SEL.tipo === 'barra' && M) { const b = M.barras.find(x => x.id === SEL.id); if (b) n = b.secao; }
    if (!n && PERFIS) n = PERFIS.sel;
    if (!n) return status('Selecione uma barra no desenho ou um perfil na aba Perfis.', 'erro');
    CALC.p.perfil = n; salvarCalc(); renderCalc(); calcular_capacidade();
  };
  const abrirEditorCalc = async (dados, editando, modo, titulo) => {
    const ed = $('#calc-perfil-editor'); if (!ed) return;
    if (!ed.hidden && ed.dataset.modo === modo) { ed.hidden = true; ed.innerHTML = ''; delete ed.dataset.modo; return; }
    if (!estado.PERFIS.familias.length) await carregarPerfis();
    ed.dataset.modo = modo;
    abrirEditorPerfil(dados, editando, {
      container: ed,
      titulo: titulo || (editando ? 'Editar meu perfil' : 'Novo perfil personalizado'),
      textoSalvar: 'Salvar e calcular',
      copiarDe: !editando && !dados ? String(CALC.p.perfil || '').trim() : null,
      aoCancelar: () => { delete ed.dataset.modo; },
      aoSalvar: (nome) => {
        delete ed.dataset.modo;
        CALC.p.perfil = nome;
        salvarCalc();
        renderCalc();
        calcular_capacidade();
      },
    });
  };
  if ($('#calc-novo-perfil')) $('#calc-novo-perfil').onclick = () => abrirEditorCalc(null, false, 'novo');
  if ($('#calc-editar-perfil')) $('#calc-editar-perfil').onclick = async () => {
    const nome = String(CALC.p.perfil || '').trim();
    if (!nome) return;
    if (!estado.PERFIS.familias.length) await carregarPerfis();
    const meu = estado.PERFIS.meus && estado.PERFIS.meus[nome];
    if (meu) return abrirEditorCalc({nome, ...meu}, true, 'editar', 'Editar meu perfil');
    const ed = $('#calc-perfil-editor');
    if (ed && !ed.hidden && ed.dataset.modo === 'editar') { ed.hidden = true; ed.innerHTML = ''; delete ed.dataset.modo; return; }
    try {
      const r = await api('/api/perfil?nome=' + encodeURIComponent(nome));
      abrirEditorCalc(perfilParaEditor(r), false, 'editar', `Editar "${r.nome}" como meu perfil`);
    } catch (e) { status(e.message, 'erro'); }
  };
  ligarResultadoCalc();
  if (!CALC.r && !CALC.erro && !CALC.ocupado) calcular_capacidade();
}

const calcFmt = (v, d = 2) => v === null || v === undefined || !isFinite(v) ? '—' : Number(v).toFixed(d).replace('.', ',');
function calcResultadoHTML() {
  if (CALC.erro) return `<div class="erro">${esc(CALC.erro)}</div>`;
  const R = CALC.r; if (!R) return '<div class="dica">…</div>';
  const r = R.resultados[0], p = CALC.p, U = calcUn(), u = calcUR(r), k = U.k;
  const corG = r.governa === 'ELS' ? '#7a5af8' : '#2f6fd6';
  let h = `<div class="cartao calc-res"><h3>Carga característica máxima</h3>
    <div class="calc-grande">${calcFmt(r.max * k, k > 1 ? 1 : 3)} <small>${esc(u)}</small></div>
    <div class="dica">governa <b style="color:${corG}">${r.governa}</b> — ${r.governa === 'ELS' ? `flecha ≤ ${calcFmt(r.flecha_lim * 1000, 1)} mm` : esc(r.crit_elu) + ` (x = ${calcFmt(r.x_elu)} m)`}
      ${r.max <= 0 ? '<br><b style="color:#d64545">Não suporta nem as cargas fixas / peso próprio.</b>' : ''}</div>
    <div class="kv" style="margin-top:6px">
      <span>pelo ELU</span><span><b>${calcFmt(r.elu * k, 3)}</b> ${esc(u)} <span class="dica">(cálculo ${calcFmt(r.elu_calculo * k, 3)}; ${esc(r.crit_elu)})</span></span>
      <span>pelo ELS</span><span>${r.els === null || r.els === undefined ? '<span class="dica">não se aplica</span>' : `<b>${calcFmt(r.els * k, 3)}</b> ${esc(u)} <span class="dica">(L${p.vinculo === 'balanco' ? '×2' : ''}/${esc(p.lim_flecha)})</span>`}</span>
      <span>Ly / Lz / Lt</span><span>${calcFmt(r.Ly)} / ${calcFmt(r.Lz)} / ${calcFmt(r.Lt)} m</span>
      <span>Cb (trechos)</span><span>${r.Cb.map(c => calcFmt(c, 2)).join(' · ')}</span>
      <span>giro β</span><span>${calcFmt(r.beta, 1)}°${r.beta % 180 ? ' <span class="dica">(flexão oblíqua: My e Mz)</span>' : ''}</span>
      <span>NcRd</span><span>${calcFmt(r.NcRd * k)} ${U.F} <span class="dica">(${esc(r.modo_c)})</span></span>
      <span>NtRd</span><span>${calcFmt(r.NtRd * k)} ${U.F}</span>
      <span>MyRd</span><span>${r.MyRd.map((m, i) => `${calcFmt(m * k, 3)} <span class="dica">(${esc(r.modo_My[i])})</span>`).join(' · ')} ${U.M}</span>
      <span>MzRd</span><span>${calcFmt(r.MzRd * k, 3)} ${U.M}</span>
      <span>VzRd / VyRd</span><span>${calcFmt(r.VzRd * k)} / ${calcFmt(r.VyRd * k)} ${U.F}</span>
      <span>peso</span><span>${calcFmt(r.kg_m)} kg/m · ${esc(r.norma)}</span>
    </div></div>`;
  // curva carga × vão
  h += `<div class="cartao"><h3>Carga máxima × vão <span class="dica">travamentos nas mesmas frações do vão</span></h3>
    <div class="form" style="margin-bottom:4px">
      <label>de (m)<input data-cv="Lmin" inputmode="decimal" value="${esc(p.Lmin)}"></label>
      <label>até (m)<input data-cv="Lmax" inputmode="decimal" value="${esc(p.Lmax)}"></label>
      <label>passo (m)<input data-cv="passo" inputmode="decimal" value="${esc(p.passo)}"></label></div>
    ${calcGrafico(R)}</div>`;
  // comparação
  const comps = R.resultados.slice(1);
  h += `<div class="cartao"><h3>Comparar perfis <span class="dica">mesma situação</span></h3>
    <div class="campo-linha"><input id="calc-add" list="lista-perfis" placeholder="adicionar ou digitar (ex.: Ue 200x75x20x2)…"><button class="btn" id="calc-add-ok">+</button></div>
    <table class="tp"><thead><tr><th>perfil</th><th>kg/m</th><th>máx (${esc(u)})</th><th>governa</th><th>${esc(u)} por kg/m</th><th></th></tr></thead><tbody>` +
    R.resultados.map((x, i) => x.erro ? `<tr><td>${esc(x.perfil)}</td><td colspan="4" class="erro">${esc(x.erro)}</td><td><button class="btn mini" data-rm="${esc(x.perfil)}" aria-label="Remover perfil ${esc(x.perfil)}">✕</button></td></tr>`
      : `<tr ${i === 0 ? 'style="font-weight:600"' : ''} title="${esc(x.crit_elu)}"><td>${esc(x.perfil)}${i === 0 ? ' <span class="dica">(principal)</span>' : ''}</td><td>${calcFmt(x.kg_m)}</td>
        <td style="color:${x.max >= r.max ? '#2e933c' : '#d64545'}"><b>${calcFmt(x.max * k, 3)}</b></td><td>${x.governa}</td><td>${calcFmt(x.max * k / x.kg_m, 3)}</td>
        <td>${i === 0 ? '' : `<button class="btn mini" data-pr="${esc(x.perfil)}" title="Tornar principal" aria-label="Tornar ${esc(x.perfil)} principal">↑</button><button class="btn mini" data-rm="${esc(x.perfil)}" aria-label="Remover ${esc(x.perfil)}">✕</button>`}</td></tr>`).join('') +
    `</tbody></table>${comps.length ? '' : '<div class="dica">Adicione até 5 perfis para comparar carga máxima e peso.</div>'}</div>`;
  h += `<div class="cartao"><h3>Memória de cálculo <button class="btn mini" id="calc-copiar">Copiar</button></h3><pre class="calc-mem">${esc(r.memoria || '')}</pre>
    <div class="dica">Esforços por viga de Euler-Bernoulli; N+M com B1 = 1/(1 − N/Ne) do plano de flexão (Cm = 1). Carga na mesa superior: Lb × 1,2 (balanço 1,4), aproximação.</div></div>`;
  return h;
}

const CALC_CORES = ['#2f6fd6', '#e8590c', '#2e933c', '#9c36b5', '#c2255c', '#0c8599'];
function calcGrafico(R) {
  const W = 340, H = 210, ml = 46, mr = 8, mt = 8, mb = 28;
  const series = [], k = calcUn().k;
  R.resultados.forEach((r, i) => {
    if (r.erro || !r.curva || !r.curva.length) return;
    if (i === 0) {
      series.push({nome: r.perfil + ' ELU', cor: CALC_CORES[0], pts: r.curva.map(c => [c.L, c.elu * k]), tr: '4 3', w: 1.2});
      if (r.curva.some(c => c.els !== null)) series.push({nome: r.perfil + ' ELS', cor: '#7a5af8', pts: r.curva.map(c => [c.L, c.els === null ? null : c.els * k]), tr: '2 3', w: 1.2});
      series.push({nome: r.perfil, cor: CALC_CORES[0], pts: r.curva.map(c => [c.L, c.max * k]), w: 2.4});
    } else series.push({nome: r.perfil, cor: CALC_CORES[i % CALC_CORES.length], pts: r.curva.map(c => [c.L, c.max * k]), w: 1.8});
  });
  const todos = series.flatMap(s => s.pts).filter(([, v]) => v > 0 && isFinite(v));
  if (!todos.length) return '<div class="dica">sem curva</div>';
  const xs = todos.map(p => p[0]), x0 = Math.min(...xs), x1 = Math.max(...xs);
  let y0 = Math.min(...todos.map(p => p[1])), y1 = Math.max(...todos.map(p => p[1]));
  y0 = Math.pow(10, Math.floor(Math.log10(y0))); y1 = Math.pow(10, Math.ceil(Math.log10(y1))); if (y1 <= y0) y1 = y0 * 10;
  const X = x => ml + (x - x0) / ((x1 - x0) || 1) * (W - ml - mr), Y = v => mt + (1 - (Math.log10(v) - Math.log10(y0)) / (Math.log10(y1) - Math.log10(y0))) * (H - mt - mb);
  let g = '';
  for (let e = Math.log10(y0); e <= Math.log10(y1) + 1e-9; e++) for (const k of [1, 2, 5]) {
    const v = k * Math.pow(10, e); if (v < y0 * 0.999 || v > y1 * 1.001) continue;
    g += `<line x1="${ml}" x2="${W - mr}" y1="${Y(v)}" y2="${Y(v)}" class="cg${k === 1 ? ' f' : ''}"/>` + (k === 1 || (Math.log10(y1) - Math.log10(y0) <= 2) ? `<text x="${ml - 4}" y="${Y(v) + 3}" text-anchor="end">${v >= 1 ? v : v.toPrecision(1)}</text>` : '');
  }
  const passoX = (x1 - x0) > 8 ? 2 : 1;
  for (let x = Math.ceil(x0 / passoX) * passoX; x <= x1 + 1e-9; x += passoX) g += `<line x1="${X(x)}" x2="${X(x)}" y1="${mt}" y2="${H - mb}" class="cg"/><text x="${X(x)}" y="${H - mb + 12}" text-anchor="middle">${x}</text>`;
  g += `<text x="${(ml + W - mr) / 2}" y="${H - 3}" text-anchor="middle">vão L (m)</text><text x="10" y="${(mt + H - mb) / 2}" text-anchor="middle" transform="rotate(-90 10 ${(mt + H - mb) / 2})">${esc(calcUR(R.resultados[0]))} (log)</text>`;
  for (const s of series) {
    const d = s.pts.filter(([, v]) => v > 0 && isFinite(v)).map(([x, v], i) => `${i ? 'L' : 'M'}${X(x).toFixed(1)},${Y(Math.max(v, y0)).toFixed(1)}`).join('');
    g += `<path d="${d}" fill="none" stroke="${s.cor}" stroke-width="${s.w}" ${s.tr ? `stroke-dasharray="${s.tr}"` : ''}/>`;
  }
  const Lp = num(CALC.p.L);
  if (Lp >= x0 && Lp <= x1) g += `<line x1="${X(Lp)}" x2="${X(Lp)}" y1="${mt}" y2="${H - mb}" stroke="#d64545" stroke-dasharray="3 3"/>`;
  const leg = series.map(s => `<span><i style="background:${s.cor};${s.tr ? 'opacity:.6' : ''}"></i>${esc(s.nome)}</span>`).join('');
  return `<div class="calc-graf" data-x0="${x0}" data-x1="${x1}" data-ml="${ml}" data-mr="${mr}" data-w="${W}"><svg viewBox="0 0 ${W} ${H}">${g}<line class="calc-cursor" y1="${mt}" y2="${H - mb}" x1="-10" x2="-10"/></svg>
    <div class="calc-tip" hidden></div></div><div class="calc-leg">${leg}</div>`;
}

function ligarResultadoCalc() {
  const el = $('#calc-res'); if (!el) return;
  $$('[data-cv]', el).forEach(inp => inp.addEventListener('input', () => { CALC.p[inp.dataset.cv] = inp.value; salvarCalc(); agendarCalc(); }));
  const add = () => {
    const n = $('#calc-add').value.trim(); if (!n) return;
    if (CALC.p.comparar.length >= 5) return status('Compare no máximo 5 perfis.', 'erro');
    if (n !== CALC.p.perfil && !CALC.p.comparar.includes(n)) CALC.p.comparar.push(n);
    salvarCalc(); calcular_capacidade();
  };
  if ($('#calc-add-ok')) { $('#calc-add-ok').onclick = add; $('#calc-add').onkeydown = e => { if (e.key === 'Enter') add(); }; }
  $$('[data-rm]', el).forEach(b => b.onclick = () => { CALC.p.comparar = CALC.p.comparar.filter(x => x !== b.dataset.rm); salvarCalc(); calcular_capacidade(); });
  $$('[data-pr]', el).forEach(b => b.onclick = () => {
    const n = b.dataset.pr; CALC.p.comparar = [CALC.p.perfil, ...CALC.p.comparar.filter(x => x !== n)]; CALC.p.perfil = n;
    salvarCalc(); renderCalc(); calcular_capacidade();
  });
  if ($('#calc-copiar')) $('#calc-copiar').onclick = () => {
    const t = CALC.r && CALC.r.resultados[0].memoria || '';
    navigator.clipboard.writeText(t).then(() => status('Memória copiada.'), () => status('Não foi possível copiar.', 'erro'));
  };
  // leitura do gráfico: valores no vão sob o cursor
  const gf = $('.calc-graf', el); if (!gf || !CALC.r) return;
  const svg = $('svg', gf), tip = $('.calc-tip', gf), cur = $('.calc-cursor', gf);
  const x0 = +gf.dataset.x0, x1 = +gf.dataset.x1, ml = +gf.dataset.ml, mr = +gf.dataset.mr, W = +gf.dataset.w;
  svg.onmousemove = e => {
    const rc = svg.getBoundingClientRect(), sx = (e.clientX - rc.left) / rc.width * W;
    const L = x0 + (sx - ml) / (W - ml - mr) * (x1 - x0); if (L < x0 || L > x1) { tip.hidden = true; return; }
    const r0 = CALC.r.resultados[0], c = r0.curva.reduce((p, q) => Math.abs(q.L - L) < Math.abs(p.L - L) ? q : p);
    cur.setAttribute('x1', ml + (c.L - x0) / ((x1 - x0) || 1) * (W - ml - mr)); cur.setAttribute('x2', cur.getAttribute('x1'));
    tip.hidden = false;
    tip.innerHTML = `<b>L = ${calcFmt(c.L)} m</b> <span class="dica">${esc(calcUR(r0))}</span><br>` + CALC.r.resultados.filter(r => !r.erro && r.curva && r.curva.length).map((r, i) => {
      const k = r.curva.reduce((p, q) => Math.abs(q.L - c.L) < Math.abs(p.L - c.L) ? q : p);
      const f = calcUn().k;
      return `${esc(r.perfil)}: <b>${calcFmt(k.max * f, 3)}</b>` + (i === 0 ? ` <span class="dica">(ELU ${calcFmt(k.elu * f, 2)}${k.els !== null ? ' · ELS ' + calcFmt(k.els * f, 2) : ''})</span>` : '');
    }).join('<br>');
    const px = (e.clientX - rc.left); tip.style.left = Math.min(px + 12, rc.width - 170) + 'px'; tip.style.top = '6px';
  };
  svg.onmouseleave = () => { tip.hidden = true; cur.setAttribute('x1', -10); cur.setAttribute('x2', -10); };
}

// aba aberta ao carregar a página (restaurada da última sessão)
export function initCalc() {
  if ($('.painel[data-painel="calc"]')?.classList.contains('ativo')) renderCalc();
}

// desenho da seção girada de β com a carga vertical (só ilustração; usa a mesma geometria do desenho do modelo)
const CALC_GEO = {};
export function limparGeoCalc() { for (const k of Object.keys(CALC_GEO)) delete CALC_GEO[k]; }
async function desenharSecaoCalc() {
  const el = $('#calc-secao'); if (!el) return;
  const nome = String(CALC.p.perfil).trim(); if (!nome) { el.innerHTML = ''; return; }
  if (!(nome in CALC_GEO)) {
    CALC_GEO[nome] = null;
    try { const r = await api('/api/geometrias', {nomes: [nome]}); CALC_GEO[nome] = r.geometrias[nome] || {erro: 1}; } catch (e) { CALC_GEO[nome] = {erro: 1}; }
  }
  const g = CALC_GEO[nome]; if (!g || g.erro || !g.geo) { el.innerHTML = ''; return; }
  const b = num(CALC.p.beta) * Math.PI / 180, c = Math.cos(b), s = Math.sin(b);
  // (y', z') locais -> tela: com β = 0, z' vertical para cima e y' horizontal; o perfil gira de β
  const yc = g.yc || 0, zc = g.zc || 0;
  const T = ([y, z]) => { const yy = y - yc, zz = z - zc; return [yy * c - zz * s, yy * s + zz * c]; };
  const pts = g.geo.flatMap(o => o.pts.map(T)); if (!pts.length) { el.innerHTML = ''; return; }
  const R = Math.max(...pts.map(([x, y]) => Math.hypot(x, y))) || 1, S = 46 / R;
  let svg = '';
  for (const o of g.geo) {
    const d = o.pts.map(T).map(([x, y], i) => `${i ? 'L' : 'M'}${(x * S).toFixed(1)},${(-y * S).toFixed(1)}`).join('') + (o.solido || o.fechada ? 'Z' : '');
    const t = o.t ? Math.max(1.2, (Array.isArray(o.t) ? o.t[0] : o.t) * S) : 1.2;
    svg += o.solido ? `<path d="${d}" fill="#c8d3e6" stroke="#2f6fd6" stroke-width="1"/>` : `<path d="${d}" fill="none" stroke="#2f6fd6" stroke-width="${t.toFixed(1)}" stroke-linejoin="round"/>`;
  }
  const ax = (vx, vy, cor, t) => `<line x1="0" y1="0" x2="${vx * 58}" y2="${-vy * 58}" stroke="${cor}" stroke-width=".8" stroke-dasharray="3 2"/><text x="${vx * 64}" y="${-vy * 64 + 3}" fill="${cor}" font-size="9" text-anchor="middle">${t}</text>`;
  svg += ax(c, s, '#d1495b', "y'") + ax(-s, c, '#2e933c', "z'");
  svg += `<line x1="70" y1="-50" x2="70" y2="-12" stroke="#b42318" stroke-width="1.6" marker-end="url(#cs-seta)"/><text x="74" y="-30" fill="#b42318" font-size="9">carga</text>`;
  el.innerHTML = `<svg viewBox="-80 -72 190 144" width="190" height="144"><defs><marker id="cs-seta" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,0L10,5L0,10z" fill="#b42318"/></marker></defs>${svg}</svg>
    <span class="dica">β = ${calcFmt(num(CALC.p.beta), 0)}° · carga em z' × ${calcFmt(c, 2)} e em y' × ${calcFmt(s, 2)}</span>`;
}
