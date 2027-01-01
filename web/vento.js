// CalcMetal - assistente de vento (NBR 6123). Perguntas -> calculo automatico -> cargas no portico.
import { estado, $, $$, esc, fmt, num, api, modal, avisar, status } from './estado.js';
import { UN, fmtS, fmtP, vUN } from './unidades.js';
import { memoriaVentoHTML } from './memoria_vento.js';
import { instalarDicas } from './relatorio.js';
import { renderTudo, alterado } from './app.js';

const AV = {resp: null, ultimo: null, caso: 0, tm: null, seq: 0};

// Faixa APROXIMADA de V0 (m/s) em cada estado, lida das isopletas da Figura 1 da NBR 6123:2023
// (mapa igual ao da edicao de 1988, conforme o prefacio da norma; o mapa revisado vira por Emenda).
// As isopletas cortam os estados: o assistente adota o MAIOR valor da faixa (a favor da seguranca)
// e o usuario ajusta pela posicao exata da obra no mapa. CONFERIR com a norma.
const AV_UF = [
  ['AC', 'Acre', 30, 35], ['AL', 'Alagoas', 30, 30], ['AP', 'Amapá', 30, 30], ['AM', 'Amazonas', 30, 35],
  ['BA', 'Bahia', 30, 35], ['CE', 'Ceará', 30, 35], ['DF', 'Distrito Federal', 35, 35], ['ES', 'Espírito Santo', 30, 35],
  ['GO', 'Goiás', 30, 40], ['MA', 'Maranhão', 30, 35], ['MT', 'Mato Grosso', 30, 40], ['MS', 'Mato Grosso do Sul', 35, 50],
  ['MG', 'Minas Gerais', 30, 40], ['PA', 'Pará', 30, 35], ['PB', 'Paraíba', 30, 30], ['PR', 'Paraná', 40, 50],
  ['PE', 'Pernambuco', 30, 30], ['PI', 'Piauí', 30, 35], ['RJ', 'Rio de Janeiro', 35, 35], ['RN', 'Rio Grande do Norte', 30, 30],
  ['RS', 'Rio Grande do Sul', 40, 50], ['RO', 'Rondônia', 30, 35], ['RR', 'Roraima', 30, 35], ['SC', 'Santa Catarina', 40, 45],
  ['SP', 'São Paulo', 35, 45], ['SE', 'Sergipe', 30, 30], ['TO', 'Tocantins', 30, 35],
];
// memoria de calculo no assistente: ilustrada (figuras) + texto
function avMemoria(r) {
  const ilu = r.memoria_dados && r.memoria_dados.entrada;
  return `<details><summary class="dica" style="cursor:pointer">Memória de cálculo (passo a passo, para conferência)</summary>
    ${ilu ? memoriaVentoHTML(r.memoria_dados) : ''}
    <details${ilu ? '' : ' open'}><summary class="dica" style="cursor:pointer">em texto</summary><pre style="font-size:10.5px;white-space:pre;overflow-x:auto;max-height:50vh">${esc((r.memoria || []).join('\n'))}</pre></details></details>`;
}
function avNotaUF(uf) {
  const e = AV_UF.find(x => x[0] === uf); if (!e) return '';
  const [, nome, a, b] = e;
  return a === b
    ? `${esc(nome)}: V0 ≈ <b>${a} m/s</b> em todo o estado (aproximado). Confira no mapa de isopletas.`
    : `${esc(nome)}: V0 varia de <b>${a} a ${b} m/s</b> conforme a região. Adotado <b>${b} m/s</b> (o maior, a favor da segurança) — se a obra estiver numa região de valor menor, ajuste o V0 pela posição dela no mapa de isopletas.`;
}

const AV_TOPO = [
  ['plano', 'Terreno plano ou fracamente acidentado', 'S1 = 1,0 — a situação mais comum.'],
  ['talude', 'Topo de morro ou talude', 'S1 > 1,0 — o vento acelera ao subir a encosta (item 5.2-b). Informe a inclinação e o desnível.'],
  ['vale', 'Vale profundo, protegido de ventos de qualquer direção', 'S1 = 0,9.'],
];
const AV_CAT = [
  ['I', 'Superfícies lisas de grandes dimensões (mais de 5 km)', 'Mar calmo, lagos, rios, pântanos sem vegetação.'],
  ['II', 'Terreno aberto e plano, com poucos obstáculos isolados', 'Zonas costeiras planas, campos de aviação, pradarias, fazendas sem sebes ou muros. Obstáculos de até ~1 m.'],
  ['III', 'Terreno plano ou ondulado com obstáculos baixos e esparsos', 'Granjas, casas de campo, fazendas com sebes ou muros, subúrbios afastados com casas baixas. Obstáculos de ~3 m.'],
  ['IV', 'Terreno com muitos obstáculos pouco espaçados', 'Cidades pequenas, subúrbios densos, áreas industriais, parques e bosques. Obstáculos de ~10 m.'],
  ['V', 'Terreno com obstáculos grandes, altos e próximos', 'Centro de grandes cidades, complexos industriais desenvolvidos, florestas altas. Obstáculos de 25 m ou mais.'],
];
const AV_S3 = [   // NBR 6123:2023, Tabela 4 (grupos renumerados em relação à edição de 1988)
  [1, 'Essencial após uma tempestade (S3 = 1,11)', 'Hospitais, quartéis de bombeiros e de forças de segurança, centrais de controle; pontes; estruturas com substâncias inflamáveis, tóxicas ou explosivas.'],
  [2, 'Aglomeração de pessoas (S3 = 1,06)', 'Mais de 300 pessoas num mesmo ambiente (ginásios, estádios, centros de convenções); creches > 150 e escolas > 250 pessoas.'],
  [3, 'Ocupação normal (S3 = 1,00)', 'Residências, hotéis, comércio, indústrias; estruturas desmontáveis para reutilização.'],
  [4, 'Sem ocupação humana (S3 = 0,95)', 'Depósitos, silos — sem circulação de pessoas no entorno.'],
  [5, 'Temporária (S3 = 0,83)', 'Edificações temporárias não reutilizáveis; estruturas dos grupos 1 a 4 durante a construção (até 2 anos).'],
];
const AV_CPI = [
  ['duas_opostas', 'Duas faces opostas igualmente permeáveis; as outras impermeáveis', 'Cpi = +0,2 e −0,3 (item 6.3.2.1-a). Ex.: galpão com portões nos dois oitões.', [0.2, -0.3]],
  ['quatro', 'As quatro faces igualmente permeáveis', 'Cpi = −0,3 e 0 (item 6.3.2.1-b).', [-0.3, 0]],
  ['estanque', 'Edificação efetivamente estanque (sem aberturas)', 'Cpi = −0,2 e 0.', [-0.2, 0]],
  ['manual', 'Abertura dominante ou outro caso', 'Informe os Cpi conforme o item 6.3.2.1-c da norma (ex.: portão grande numa só face).', null],
];

function avPadrao() {
  const M = estado.M;
  const v = M.vento || {}, a = v.assistente || {};
  return {
    V0: v.V0 ?? 35, uf: a.uf || '', topografia: a.topografia || (v.S1 === 0.9 ? 'vale' : 'plano'), theta_talude: a.theta_talude ?? 15, d_talude: vUN(UN.L(a.d_talude ?? 30)), z_talude: a.z_talude === '' || a.z_talude === undefined ? '' : vUN(UN.L(a.z_talude)),
    categoria: v.categoria || 'IV', grupo_S3: v.grupo_S3 ?? 3,
    a: vUN(UN.L(v.a ?? 30)), b: a.b === '' || a.b === undefined ? '' : vUN(UN.L(a.b)), h: a.h === '' || a.h === undefined ? '' : vUN(UN.L(a.h)),
    z: a.z === '' || a.z === undefined ? '' : vUN(UN.L(a.z)), largura_influencia: vUN(UN.L(v.largura_influencia ?? 5)), zona: v.zona || 'intermediaria',
    aberturas: a.aberturas || 'duas_opostas', cpi_manual: (v.cpi || [0.2, -0.3]).join('; '),
    barras: a.barras_manuais ? v.barras : null,
    // vento pelos paineis de carga (3D): paredes e aguas do telhado como paineis
    modo: v.modo || ((M.paineis || []).length ? 'paineis' : 'barras'),
    papeis: Object.assign({}, v.papeis || {}),
    a_p: v.modo === 'paineis' && v.a ? vUN(UN.L(v.a)) : '',
  };
}

function avCfg(r) {
  const cpiOp = AV_CPI.find(o => o[0] === r.aberturas);
  const cpi = cpiOp && cpiOp[3] ? cpiOp[3] : String(r.cpi_manual).split(/[;\s]+/).filter(Boolean).map(num);
  if (r.modo === 'paineis') {
    const cfg = {modo: 'paineis', V0: num(r.V0), categoria: r.categoria, classe: 'auto', grupo_S3: +r.grupo_S3, zona: r.zona, cpi,
      papeis: r.papeis,
      assistente: {uf: r.uf, topografia: r.topografia, theta_talude: num(r.theta_talude), d_talude: UN.iL(num(r.d_talude)), z_talude: r.z_talude === '' ? '' : UN.iL(num(r.z_talude)),
        aberturas: r.aberturas, b: r.b === '' ? '' : UN.iL(num(r.b)), h: r.h === '' ? '' : UN.iL(num(r.h)), z: r.z === '' ? '' : UN.iL(num(r.z))}};
    if (r.a_p !== '') cfg.a = UN.iL(num(r.a_p));
    if (r.b !== '') cfg.b = UN.iL(num(r.b));
    if (r.h !== '') cfg.h = UN.iL(num(r.h));
    if (r.z !== '') cfg.z = UN.iL(num(r.z));
    return cfg;
  }
  const cfg = {V0: num(r.V0), categoria: r.categoria, classe: 'auto', grupo_S3: +r.grupo_S3, a: UN.iL(num(r.a)),
    largura_influencia: UN.iL(num(r.largura_influencia)), zona: r.zona, cpi,
    assistente: {uf: r.uf, topografia: r.topografia, theta_talude: num(r.theta_talude), d_talude: UN.iL(num(r.d_talude)), z_talude: r.z_talude === '' ? '' : UN.iL(num(r.z_talude)),
      aberturas: r.aberturas, b: r.b === '' ? '' : UN.iL(num(r.b)), h: r.h === '' ? '' : UN.iL(num(r.h)), z: r.z === '' ? '' : UN.iL(num(r.z)), barras_manuais: !!r.barras}};
  if (r.b !== '') cfg.b = UN.iL(num(r.b));
  if (r.h !== '') cfg.h = UN.iL(num(r.h));
  if (r.z !== '') cfg.z = UN.iL(num(r.z));
  if (r.barras) cfg.barras = r.barras;
  return cfg;
}

function avOpcoes(nome, lista, atual) {
  return lista.map(([v, t, d]) => `<label class="opc${String(v) === String(atual) ? ' sel' : ''}"><input type="radio" name="${nome}" value="${v}" ${String(v) === String(atual) ? 'checked' : ''}><div><b>${esc(t)}</b><span>${esc(d)}</span></div></label>`).join('');
}

function avHTML(r) {
  const campo = (k, t, v, extra = '') => `<label>${t}<input data-av="${k}" value="${esc(v)}" inputmode="decimal" ${extra}></label>`;
  const pn = r.modo === 'paineis';
  return `<div class="av"><div class="perguntas">
  <div class="perg"><h4><span class="n">0</span>Onde aplicar o vento?</h4>
    ${avOpcoes('modo', [['paineis', 'Nos painéis de carga (modelo 3D)', 'Cada parede e cada água do telhado é um painel. O programa acha barlavento, sotavento e laterais em 4 direções (±X, ±Y) e distribui nas terças e longarinas.'],
      ['barras', 'Nas barras de um pórtico plano (2D)', 'Pórtico no plano XZ: pilares e barras do telhado recebem (Cpe − Cpi)·q·L, com L = distância entre pórticos.']], r.modo)}</div>
  <div class="perg"><h4><span class="n">1</span>Onde fica a obra? — velocidade básica V0</h4>
    <p class="ajuda">Rajada de 3 s, 50 anos de recorrência, a 10 m de altura em campo aberto. Leia no <b>mapa de isopletas</b> da NBR 6123 (Figura 1): no Brasil vai de cerca de <b>30 m/s</b> (Norte e Nordeste) a <b>50 m/s</b> (extremo Sul).</p>
    <div class="linha-campos">
      <label>Estado<select data-av="uf"><option value="">— escolha o estado —</option>${AV_UF.map(([uf, nome]) => `<option value="${uf}" ${uf === r.uf ? 'selected' : ''}>${uf} — ${esc(nome)}</option>`).join('')}</select></label>
      ${campo('V0', 'V0 (m/s)', r.V0, 'id="av-v0"')}</div>
    <div class="ajuda" id="av-uf-nota" style="margin:6px 0 0">${r.uf ? avNotaUF(r.uf) : 'Escolha o estado para preencher o V0, ou digite o valor lido no mapa.'}</div></div>

  <div class="perg"><h4><span class="n">2</span>Como é o relevo do local? — fator S1</h4>
    ${avOpcoes('topografia', AV_TOPO, r.topografia)}
    <div class="linha-campos" id="av-talude" style="${r.topografia === 'talude' ? '' : 'display:none'}">
      ${campo('theta_talude', 'Inclinação θ da encosta (°)', r.theta_talude)}${campo('d_talude', `Desnível d base→topo (${UN.l})`, r.d_talude)}
      ${campo('z_talude', `Altura z no topo (${UN.l})`, r.z_talude, 'placeholder="= topo da edificação"')}</div></div>

  <div class="perg"><h4><span class="n">3</span>Como é o entorno? — rugosidade, fator S2</h4>
    <p class="ajuda">Escolha a categoria que melhor descreve o terreno ao redor, na direção de onde vem o vento. Na dúvida entre duas, a de número menor é a mais conservadora.</p>
    ${avOpcoes('categoria', AV_CAT, r.categoria)}</div>

  <div class="perg"><h4><span class="n">4</span>Qual o uso da edificação? — fator estatístico S3</h4>
    ${avOpcoes('grupo_S3', AV_S3, r.grupo_S3)}</div>

  <div class="perg"><h4><span class="n">5</span>Dimensões da edificação</h4>
    ${pn ? `<p class="ajuda">Os campos em branco são lidos dos painéis (planta, beiral e topo). Informe se a edificação real for maior que o modelo.</p>
    <div class="linha-campos">
      ${campo('a_p', `Maior dimensão a (${UN.l})`, r.a_p, 'id="av-a" placeholder="dos painéis"')}
      ${campo('b', `Menor dimensão b (${UN.l})`, r.b, 'id="av-b"')}${campo('h', `Altura do beiral h (${UN.l})`, r.h, 'id="av-h"')}
      ${campo('z', `Altura do topo (${UN.l})`, r.z, 'id="av-z"')}
      <label title="Paredes laterais e telhado com vento paralelo à cumeeira: zona de extremidade (A1/B1, C1/D1, EG) é mais severa">Coeficientes das laterais<select data-av="zona"><option value="intermediaria" ${r.zona !== 'extremidade' ? 'selected' : ''}>por zona da norma (automático)</option><option value="extremidade" ${r.zona === 'extremidade' ? 'selected' : ''}>valor da borda no painel inteiro (mais severo)</option></select></label>
    </div></div>` : `<p class="ajuda">Os campos em branco são lidos do modelo. O <b>comprimento</b> é a dimensão na direção perpendicular ao pórtico (ao longo da cumeeira).</p>
    <div class="linha-campos">
      ${campo('a', `Comprimento do galpão (${UN.l})`, r.a)}${campo('largura_influencia', `Distância entre pórticos (${UN.l})`, r.largura_influencia)}
      ${campo('b', `Largura / vão (${UN.l})`, r.b, 'id="av-b"')}${campo('h', `Altura do beiral h (${UN.l})`, r.h, 'id="av-h"')}
      ${campo('z', `Altura do topo (${UN.l})`, r.z, 'id="av-z"')}
      <label>Posição do pórtico<select data-av="zona"><option value="intermediaria" ${r.zona !== 'extremidade' ? 'selected' : ''}>intermediário</option><option value="extremidade" ${r.zona === 'extremidade' ? 'selected' : ''}>de extremidade (perto do oitão)</option></select></label>
    </div></div>`}

  <div class="perg"><h4><span class="n">6</span>Como são as aberturas? — pressão interna Cpi</h4>
    ${avOpcoes('aberturas', AV_CPI.map(o => o.slice(0, 3)), r.aberturas)}
    <div class="linha-campos" id="av-cpi" style="${r.aberturas === 'manual' ? '' : 'display:none'}">${campo('cpi_manual', 'Cpi (separar com ;)', r.cpi_manual)}</div></div>

  ${pn ? `<div class="perg"><h4><span class="n">7</span>Quais painéis recebem vento?</h4>
    <p class="ajuda">Automático: painel quase vertical = parede; inclinado ou horizontal = telhado. As cargas de vento vão para as barras receptoras de cada painel (as mesmas das cargas por m²).</p>
    <div id="av-paineis" class="dica">…</div></div>` : `<div class="perg"><h4><span class="n">7</span>Quais barras recebem vento?</h4>
    <p class="ajuda">Identificadas automaticamente pela geometria (pilares nas extremidades e contorno superior do telhado). Corrija se precisar — números separados por vírgula.</p>
    <div class="linha-campos" id="av-barras"></div>
    <button class="btn" id="av-redetectar" style="margin-top:6px">Identificar de novo</button></div>`}
  </div>
  <div class="res" id="av-res"><div class="dica">Calculando…</div></div></div>`;
}

function avBarrasHTML(br, auto) {
  const nomes = {parede_esq: 'Pilar / parede esquerda', parede_dir: 'Pilar / parede direita', telhado_esq: 'Telhado esquerdo', telhado_dir: 'Telhado direito'};
  return Object.entries(nomes).map(([k, t]) => `<label>${t}${auto ? '<span class="auto">automático</span>' : ''}<input data-avb="${k}" value="${(br && br[k] || []).join(', ')}"></label>`).join('');
}

export function abrirAssistenteVento() {
  const M = estado.M;
  if (!M || !M.barras.length) return status('Crie ou abra um modelo primeiro', 'erro');
  AV.resp = avPadrao(); AV.ultimo = null; AV.caso = 0;
  modal('Assistente de vento — NBR 6123', avHTML(AV.resp), async () => {
    if (!AV.ultimo || !AV.ultimo.info) { await avisar(AV.ultimo && AV.ultimo.pendente ? AV.ultimo.pendente : 'Complete as respostas para calcular o vento.'); return false; }
    const cfg = AV.ultimo.cfg;
    M.vento = cfg;
    renderTudo(); alterado();
    status(`Vento aplicado${cfg.modo === 'paineis' ? ' pelos painéis' : ''}: q = ${fmtP(AV.ultimo.info.q)} ${UN.p} · ${AV.ultimo.casos.length} casos — clique em Calcular`);
  }, 'Aplicar ao modelo');
  $('#modal .caixa').classList.add('larga');
  const corpo = $('#modal-corpo');
  corpo.addEventListener('input', avMudou); corpo.addEventListener('change', avMudou);
  avLigarPerguntas();
  instalarDicasSeHouver(corpo);
  avCalcular();
}
function avLigarPerguntas() {
  if ($('#av-redetectar')) $('#av-redetectar').onclick = () => { AV.resp.barras = null; avCalcular(); };
}
function instalarDicasSeHouver(el) { instalarDicas(el); }

function avMudou(e) {
  const t = e.target;
  if (t.name === 'modo') {          // troca de modo: redesenha as perguntas
    AV.resp.modo = t.value; AV.ultimo = null;
    $('#modal-corpo').innerHTML = avHTML(AV.resp); avLigarPerguntas(); instalarDicasSeHouver($('#modal-corpo'));
  } else if (t.dataset.avp) {      // papel de um painel
    if (t.value) AV.resp.papeis[t.dataset.avp] = t.value; else delete AV.resp.papeis[t.dataset.avp];
  } else if (t.name && ['topografia', 'categoria', 'grupo_S3', 'aberturas'].includes(t.name)) {
    AV.resp[t.name] = t.value;
    $$(`#modal-corpo input[name="${t.name}"]`).forEach(i => i.closest('.opc').classList.toggle('sel', i.checked));
    $('#av-talude').style.display = AV.resp.topografia === 'talude' ? '' : 'none';   // (CSS .linha-campos anula o atributo hidden)
    $('#av-cpi').style.display = AV.resp.aberturas === 'manual' ? '' : 'none';
  } else if (t.dataset.av === 'uf') {
    AV.resp.uf = t.value;
    const e = AV_UF.find(x => x[0] === t.value);
    if (e) { AV.resp.V0 = e[3]; $('#av-v0').value = e[3]; }
    $('#av-uf-nota').innerHTML = e ? avNotaUF(e[0]) : 'Escolha o estado para preencher o V0, ou digite o valor lido no mapa.';
  } else if (t.dataset.av) AV.resp[t.dataset.av] = t.value.trim();
  else if (t.dataset.avb) {
    const br = {}; $$('#modal-corpo [data-avb]').forEach(i => { br[i.dataset.avb] = i.value.split(/[,;\s]+/).filter(Boolean).map(Number).filter(Number.isFinite); });
    AV.resp.barras = br;
    if (e.type === 'change') $$('#av-barras .auto').forEach(s => s.remove());
  } else return;
  clearTimeout(AV.tm); AV.tm = setTimeout(avCalcular, 350);
}

async function avCalcular() {
  const M = estado.M;
  const seq = ++AV.seq, el = $('#av-res'); if (!el) return;
  const base = JSON.parse(JSON.stringify(M)); delete base.vento;
  try {
    const r = await api('/api/vento_assistente', {modelo: base, cfg: avCfg(AV.resp)});
    if (seq !== AV.seq) return;              // resposta antiga
    AV.ultimo = r;
    const d = r.deteccao || {};
    for (const [k, v] of [['a', d.a], ['b', d.b], ['h', d.h], ['z', d.z]]) { const i = $('#av-' + k); if (i && v !== undefined) i.placeholder = `do modelo: ${fmt(UN.L(v), UN.dL(2))}`; }
    if (AV.resp.modo === 'paineis') {
      const lp = $('#av-paineis');
      if (lp) lp.innerHTML = (r.paineis || []).length ? '<table><thead><tr><th>painel</th><th>inclinação</th><th>recebe vento como</th></tr></thead><tbody>' +
        r.paineis.map(p => `<tr><td>P${p.id} ${esc(p.nome || '')}</td><td class="n">${fmt(p.inclinacao, 1)}°</td><td><select data-avp="${p.id}">
          <option value="" ${!AV.resp.papeis[p.id] ? 'selected' : ''}>automático (${p.auto})</option>
          ${['parede', 'telhado', 'nenhum'].map(k => `<option value="${k}" ${AV.resp.papeis[p.id] === k ? 'selected' : ''}>${k === 'nenhum' ? 'não recebe' : k}</option>`).join('')}</select></td></tr>`).join('') + '</tbody></table>'
        : '<div class="pend">Nenhum painel no modelo.</div>';
      el.innerHTML = avResultadoPaineisHTML(r);
      return;
    }
    if (!$('#av-barras').dataset.pronto || !AV.resp.barras) {
      $('#av-barras').innerHTML = avBarrasHTML(r.cfg.barras || d.barras, !AV.resp.barras); $('#av-barras').dataset.pronto = '1';
    }
    el.innerHTML = avResultadoHTML(r);
    $$('#av-res tr.caso').forEach(tr => tr.onclick = () => { AV.caso = +tr.dataset.i; el.innerHTML = avResultadoHTML(AV.ultimo); avLigarRes(); });
    avLigarRes();
  } catch (e) {
    if (seq !== AV.seq) return;
    AV.ultimo = null; el.innerHTML = `<div class="pend">${esc(e.message)}</div>`;
  }
}
function avLigarRes() { $$('#av-res tr.caso').forEach(tr => tr.onclick = () => { AV.caso = +tr.dataset.i; $('#av-res').innerHTML = avResultadoHTML(AV.ultimo); avLigarRes(); }); }

function avResultadoHTML(r) {
  let h = (r.avisos || []).map(a => `<div class="aviso">⚠ ${esc(a)}</div>`).join('');
  if (r.pendente || !r.info) return h + `<div class="pend">${esc(r.pendente || 'Complete as respostas.')}</div>`;
  const i = r.info, cp = i.cpe_paredes, ct = i.cpe_telhado;
  h += `<div class="kpis">
    <div class="kpi"><div class="l">Pressão dinâmica q</div><div class="v">${fmtP(i.q)}</div><div class="d">${UN.p}</div></div>
    <div class="kpi"><div class="l">Velocidade Vk</div><div class="v">${fmt(i.Vk, 1)}</div><div class="d">m/s = V0·S1·S2·S3</div></div>
    <div class="kpi"><div class="l">Carga de referência q·L</div><div class="v">${fmtS(UN.Q(i.q * i.Linf))}</div><div class="d">${UN.q} (L = ${fmt(UN.L(i.Linf), UN.dL(2))} ${UN.l})</div></div>
  </div>
  <table><tbody>
    <tr><td>S1 topografia</td><td class="n">${fmt(i.S1, 3)}</td><td>S3 estatístico</td><td class="n">${fmt(i.S3, 2)}</td></tr>
    <tr><td>S2 rugosidade</td><td class="n">${fmt(i.S2, 3)}</td><td colspan="2" class="dica">categoria ${esc(AV.resp.categoria)}, classe ${esc(i.classe)}, z = ${fmt(UN.L(i.z), UN.dL(2))} ${UN.l}</td></tr>
    <tr><td>a × b × h</td><td colspan="3">${[i.a, i.b, i.h].map(v => fmt(UN.L(v), UN.dL(2))).join(' × ')} ${UN.l} · h/b = ${fmt(i.h / i.b, 2)} · a/b = ${fmt(i.a / i.b, 2)} · telhado ${fmt(i.theta, 1)}°</td></tr>
    <tr><td>Cpe paredes</td><td colspan="3">A ${fmt(cp.A, 2)} · B ${fmt(cp.B, 2)} · laterais ${fmt(cp.A1B1, 2)} / ${fmt(cp.A2B2, 2)}</td></tr>
    <tr><td>Cpe telhado</td><td colspan="3">${i.uma_agua ? 'uma água: Tabela 8 (veja a memória)' : `EF ${fmt(ct.EF, 2)} · GH ${fmt(ct.GH, 2)} · EG ${fmt(ct.EG, 2)} · FH ${fmt(ct.FH, 2)}`}</td></tr>
  </tbody></table>
  <h4 style="margin:10px 0 4px">Casos de vento gerados <span class="dica">(${UN.q} · + pressão, − sucção · clique para ver)</span></h4>
  <table><thead><tr><th>caso</th><th class="n">par. esq</th><th class="n">par. dir</th><th class="n">tel. esq</th><th class="n">tel. dir</th></tr></thead><tbody>
  ${r.casos.map((c, k) => `<tr class="caso${k === AV.caso ? ' sel' : ''}" data-i="${k}"><td>${esc(c.nome)}</td>${c.regiao.map(v => `<td class="n" style="color:${v >= 0 ? '#c4320a' : '#2f6fd6'}">${v >= 0 ? '+' : ''}${fmtS(UN.Q(v))}</td>`).join('')}</tr>`).join('')}
  </tbody></table>
  <div class="esquema">${avEsquema(r, r.casos[Math.min(AV.caso, r.casos.length - 1)])}</div>
  ${avMemoria(r)}
  <p class="dica" style="margin-top:6px">Coeficientes das Tabelas 6 a 8 (NBR 6123:2023), transcritos no programa — confira com a norma.</p>`;
  return h;
}

// esquema do portico com as cargas do caso escolhido (setas para dentro = pressao, para fora = succao)
function avEsquema(r, caso) {
  const M = estado.M;
  if (!caso) return '';
  const nos = {}; for (const n of M.nos) nos[n.id] = n;
  const xs = M.nos.map(n => n.x), zs = M.nos.map(n => n.z);
  const W = 460, H = 250, mg = 62;
  const x0 = Math.min(...xs), x1 = Math.max(...xs), z0 = Math.min(...zs), z1 = Math.max(...zs);
  const e = Math.min((W - 2 * mg) / Math.max(x1 - x0, 1e-6), (H - 2 * mg) / Math.max(z1 - z0, 1e-6));
  const ox = (W - (x1 - x0) * e) / 2, oz = (H + (z1 - z0) * e) / 2;
  const P = (x, z) => [ox + (x - x0) * e, oz - (z - z0) * e];
  const reg = {}; for (const [k, l] of Object.entries(r.cfg.barras || {})) for (const b of l) reg[b] = k;
  const idx = {parede_esq: 0, parede_dir: 1, telhado_esq: 2, telhado_dir: 3};
  const qmax = Math.max(1e-9, ...Object.values(caso.cargas).map(q => Math.hypot(q[0], q[2])));
  let s = `<svg viewBox="0 0 ${W} ${H}" width="100%" style="display:block"><defs>
    <marker id="avp" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#c4320a"/></marker>
    <marker id="avs" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#2f6fd6"/></marker></defs>`;
  for (const b of M.barras) {
    const a = nos[b.ni], f = nos[b.nf]; if (!a || !f) continue;
    const [ax, ay] = P(a.x, a.z), [fx, fy] = P(f.x, f.z);
    s += `<line x1="${ax}" y1="${ay}" x2="${fx}" y2="${fy}" stroke="${reg[b.id] ? '#344054' : '#c3c8d0'}" stroke-width="${reg[b.id] ? 2.4 : 1.2}"/>`;
  }
  for (const [bid, q] of Object.entries(caso.cargas)) {
    const b = M.barras.find(x => x.id === +bid); if (!b) continue;
    const a = nos[b.ni], f = nos[b.nf], mag = Math.hypot(q[0], q[2]); if (mag < 1e-9) continue;
    const pres = caso.regiao[idx[reg[b.id]]] >= 0, cor = pres ? '#c4320a' : '#2f6fd6';
    const d = [q[0] / mag, -q[2] / mag], L = 10 + 26 * mag / qmax;
    const [pax, pay] = P(a.x, a.z), [pfx, pfy] = P(f.x, f.z), nSet = Math.max(1, Math.min(3, Math.round(Math.hypot(pfx - pax, pfy - pay) / 45)));
    for (const t of nSet === 1 ? [0.5] : nSet === 2 ? [0.3, 0.7] : [0.2, 0.5, 0.8]) {
      const [px, py] = P(a.x + (f.x - a.x) * t, a.z + (f.z - a.z) * t);
      const [tx, ty, hx, hy] = pres ? [px - d[0] * L, py - d[1] * L, px, py] : [px, py, px + d[0] * L, py + d[1] * L];
      s += `<line x1="${tx.toFixed(1)}" y1="${ty.toFixed(1)}" x2="${hx.toFixed(1)}" y2="${hy.toFixed(1)}" stroke="${cor}" stroke-width="1.5" marker-end="url(#${pres ? 'avp' : 'avs'})"/>`;
    }
    const lista = (r.cfg.barras || {})[reg[b.id]] || [];
    if (lista[Math.floor((lista.length - 1) / 2)] !== b.id) continue;   // valor uma vez por regiao (barra do meio)
    const [mx, my] = P((a.x + f.x) / 2, (a.z + f.z) / 2), off = pres ? -1 : 1;
    s += `<text x="${(mx + d[0] * (L + 14) * off).toFixed(1)}" y="${(my + d[1] * (L + 14) * off + 4).toFixed(1)}" font-size="10" text-anchor="middle" fill="#344054">${fmtS(UN.Q(Math.abs(mag)))}</text>`;
  }
  const dir = caso.nome.startsWith('V90E') ? 'vento →  (da esquerda)' : caso.nome.startsWith('V90D') ? '(da direita)  ← vento' : 'vento longitudinal (perpendicular ao pórtico)';
  s += `<text x="8" y="${H - 8}" font-size="10" fill="#c4320a">→ pressão</text><text x="70" y="${H - 8}" font-size="10" fill="#2f6fd6">→ sucção</text>
    <text x="${W - 8}" y="${H - 8}" font-size="10" text-anchor="end" fill="#667085">valores em ${UN.q}</text></svg>`;
  return `<div style="font-size:12px;font-weight:600;color:#344054;text-align:center;padding:6px 0 0">${esc(caso.nome)} · ${dir}</div>` + s;
}

// resultado do modo "paineis": Cpe e pressao de cada painel em cada caso (4 direcoes x Cpi)
function avResultadoPaineisHTML(r) {
  let h = (r.avisos || []).map(a => `<div class="aviso">⚠ ${esc(a)}</div>`).join('');
  if (r.pendente || !r.info) return h + `<div class="pend">${esc(r.pendente || 'Complete as respostas.')}</div>`;
  const i = r.info, cp = i.cpe_paredes, ct = i.cpe_telhado;
  const k = Math.min(AV.caso, r.por_caso.length - 1), c = r.por_caso[k];
  h += `<div class="kpis">
    <div class="kpi"><div class="l">Pressão dinâmica q</div><div class="v">${fmtP(i.q)}</div><div class="d">${UN.p}</div></div>
    <div class="kpi"><div class="l">Velocidade Vk</div><div class="v">${fmt(i.Vk, 1)}</div><div class="d">m/s = V0·S1·S2·S3</div></div>
    <div class="kpi"><div class="l">Casos de vento</div><div class="v">${r.por_caso.length}</div><div class="d">${r.por_caso.some(c => c.nome.includes(' 45 ')) ? '4 direções + 2 a 45°' : '4 direções'} × ${new Set(r.por_caso.map(c => c.cpi)).size} Cpi</div></div>
  </div>
  <table><tbody>
    <tr><td>S1 · S2 · S3</td><td colspan="3">${fmt(i.S1, 3)} · ${fmt(i.S2, 3)} (cat. ${esc(AV.resp.categoria)}, classe ${esc(i.classe)}, z = ${fmt(UN.L(i.z), UN.dL(2))} ${UN.l}) · ${fmt(i.S3, 2)}</td></tr>
    <tr><td>a × b × h</td><td colspan="3">${[i.a, i.b, i.h].map(v => fmt(UN.L(v), UN.dL(2))).join(' × ')} ${UN.l} (a ao longo de ${i.eixo_a}) · h/b = ${fmt(i.h / i.b, 2)} · a/b = ${fmt(i.a / i.b, 2)} · telhado ${fmt(i.theta, 1)}°${i.uma_agua ? ' (uma água)' : ''}</td></tr>
    <tr><td>Cpe paredes</td><td colspan="3">A ${fmt(cp.A, 2)} · B ${fmt(cp.B, 2)} · C ${fmt(cp.C, 2)} · D ${fmt(cp.D, 2)} · laterais ${fmt(cp.A1B1, 2)} / ${fmt(cp.A2B2, 2)} · ${fmt(cp.C1D1, 2)} / ${fmt(cp.C2D2, 2)}</td></tr>
    <tr><td>Cpe telhado</td><td colspan="3">${i.uma_agua ? (i.cpe_uma_agua == null ? 'uma água: Tabela 8, por direção (veja os casos)' : `uma água: ${fmt(i.cpe_uma_agua, 2)} em todas as direções (informado)`) : `EF ${fmt(ct.EF, 2)} · GH ${fmt(ct.GH, 2)} · EG ${fmt(ct.EG, 2)} · FH ${fmt(ct.FH, 2)}`}</td></tr>
  </tbody></table>
  <h4 style="margin:10px 0 4px">Casos <span class="dica">(V+X = vento soprando no sentido +X · clique para ver)</span></h4>
  <div class="av-casos">${r.por_caso.map((x, j) => `<button class="btn mini${j === k ? ' primario' : ''}" data-avc="${j}">${esc(x.nome)}</button>`).join(' ')}</div>
  <table style="margin-top:6px"><thead><tr><th>painel</th><th>situação</th><th class="n">Cpe</th><th class="n">p (${UN.p})</th><th class="n">total (${UN.f})</th></tr></thead><tbody>
  ${c.paineis.map(p => `<tr><td>P${p.id} ${esc(p.nome || '')} <span class="dica">${p.papel}</span></td><td>${esc(p.situacao)}</td><td class="n">${p.cpe >= 0 ? '+' : ''}${fmt(p.cpe, 2)}</td>
    <td class="n" style="color:${p.p >= 0 ? '#c4320a' : '#2f6fd6'}">${p.p >= 0 ? '+' : ''}${fmtS(UN.P(p.p))}</td><td class="n">${fmtS(UN.F(p.total))}</td></tr>`).join('')}
  </tbody></table>
  <p class="dica">p = (Cpe − Cpi)·q · <span style="color:#c4320a">+ pressão (para dentro)</span> · <span style="color:#2f6fd6">− sucção (para fora)</span>.
    Ao aplicar, os casos ficam no modelo e são recalculados a cada cálculo (mudou um painel, o vento acompanha).</p>
  ${avMemoria(r)}
  <p class="dica" style="margin-top:6px">Coeficientes das Tabelas 6, 7 e 8 (NBR 6123:2023) transcritos no programa — confira com a norma.</p>`;
  setTimeout(() => $$('#av-res [data-avc]').forEach(b => b.onclick = () => { AV.caso = +b.dataset.avc; $('#av-res').innerHTML = avResultadoPaineisHTML(AV.ultimo); }), 0);
  return h;
}
