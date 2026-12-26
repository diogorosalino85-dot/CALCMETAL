// CalcMetal - Estudio Interativo de Pranchas ABNT (SVG ao vivo, edicao por clique, exportacao DXF/PDF/CSV)
import { estado, $, $$, esc, fmt, num, api, status, baixar } from './estado.js';
import { camposConectores, ligarConectores, lerConectores } from './laje_mista.js';

const PR = {
  lista: [],
  ativaId: null,
  formato: 'A3',
  zoom: 1.0,
  panX: 0,
  panY: 0,
  barraEdit: null,
  mono: false,
  carimbo: {},
  carimboArq: null,
  resumoGlobal: null,
  arrastando: false,
  inicioX: 0,
  inicioY: 0,
};

const BITOLAS_LONG = [8, 10, 12.5, 16, 20, 25, 32];
const BITOLAS_EST = [5, 6.3, 8, 10];
const CAAS = ['I', 'II', 'III', 'IV'];

function _baseNome() {
  return (estado.ARQ || 'modelo').replace(/\.json$/i, '').split('/').pop();
}

// Campos do carimbo: [chave, rotulo, do escritorio?]. Os do escritorio valem para todos os arquivos.
const CAMPOS_CARIMBO = [
  ['projeto', 'Projeto', false], ['cliente', 'Cliente / proprietário', false], ['obra', 'Obra / endereço', false],
  ['art', 'ART / RRT', false], ['fase', 'Fase', false], ['prefixo', 'Prefixo do código', false],
  ['empresa', 'Empresa', true], ['responsavel', 'Responsável técnico', true], ['crea', 'CREA / CAU', true],
  ['desenhista', 'Desenho', true], ['verificador', 'Verificação', true],
];

function _lerCarimbo() {
  if (PR.carimboArq === _baseNome()) return;
  PR.carimboArq = _baseNome();
  PR.carimbo = {};
  try {
    PR.carimbo = {...JSON.parse(localStorage.getItem('cm_carimbo_escritorio') || '{}'),
                  ...JSON.parse(localStorage.getItem('cm_carimbo_' + PR.carimboArq) || '{}')};
  } catch (e) { /* sem armazenamento */ }
}

function _gravarCarimbo() {
  const esc_ = {}, arq = {revisoes: PR.carimbo.revisoes || []};
  CAMPOS_CARIMBO.forEach(([k, , geral]) => { (geral ? esc_ : arq)[k] = PR.carimbo[k] || ''; });
  try {
    localStorage.setItem('cm_carimbo_escritorio', JSON.stringify(esc_));
    localStorage.setItem('cm_carimbo_' + _baseNome(), JSON.stringify(arq));
  } catch (e) { /* sem armazenamento */ }
}

function _opcoes() {
  _lerCarimbo();
  return {
    formato: PR.formato,
    mono: PR.mono,
    carimbo: {...PR.carimbo, projeto: PR.carimbo.projeto || estado.M?.descricao || 'CalcMetal'},
  };
}

// Barras com o mesmo detalhamento (desenhadas uma vez so, ex.: V4=V5=V9)
function _iguais(bid) {
  for (const p of PR.lista) {
    for (const mt of p.svg.matchAll(/data-barras="([\d,]+)"/g)) {
      const ids = mt[1].split(',').map(Number);
      if (ids.length > 1 && ids.includes(bid)) return ids;
    }
  }
  return [bid];
}

function _pendencias(p) {
  return (p?.resumo?.pendencias || []).filter(t => !t.includes('Obs.: '));
}

function _atualizarTransform() {
  const wrap = $('#sp-canvas-inner');
  if (wrap) {
    wrap.style.transform = `translate(${PR.panX}px, ${PR.panY}px) scale(${PR.zoom})`;
  }
  const zl = $('#sp-zoom-lbl');
  if (zl) zl.textContent = `${Math.round(PR.zoom * 100)}%`;
}

export function enquadrarPrancha() {
  const stage = $('#sp-stage');
  const svg = $('#sp-canvas-inner svg');
  if (!stage || !svg) return;
  const vb = (svg.getAttribute('viewBox') || '0 0 420 297').split(/\s+/).map(Number);
  const wSvg = vb[2] || 420, hSvg = vb[3] || 297;
  // svg natural width in px ~ mm * 3.78
  const rect = svg.getBoundingClientRect();
  const baseW = rect.width / (PR.zoom || 1) || wSvg * 2.5;
  const baseH = rect.height / (PR.zoom || 1) || hSvg * 2.5;
  const s = Math.min((stage.clientWidth - 40) / baseW, (stage.clientHeight - 40) / baseH);
  PR.zoom = Math.max(0.1, Math.min(2.5, s));
  PR.panX = 0;
  PR.panY = 0;
  _atualizarTransform();
}

function _renderAbas() {
  const tabs = $('#sp-tabs');
  if (!tabs) return;
  if (!PR.lista.length) {
    tabs.innerHTML = '<span class="dica">Nenhuma prancha gerada.</span>';
    return;
  }
  tabs.innerHTML = PR.lista.map(p =>
    `<button class="sp-tab ${p.id === PR.ativaId ? 'ativa' : ''}" data-pid="${esc(p.id)}">` +
    `<b>${esc(p.folha)}</b> ${esc(p.titulo.split('—')[0].trim())}${_pendencias(p).length ? ' <span class="sp-pend" title="Prancha com pendências">!</span>' : ''}</button>`
  ).join('');
  $$('.sp-tab', tabs).forEach(b => b.onclick = () => {
    PR.ativaId = b.dataset.pid;
    PR.barraEdit = null;
    _renderAtiva();
  });
}

function _renderResumoLateral() {
  const el = $('#pranchas-painel');
  if (!el) return;
  if (!PR.lista.length) {
    el.innerHTML = `<div class="cartao"><h3>Pranchas de Detalhamento</h3>
      <p class="dica">Gere pranchas ABNT (DXF, PDF e SVG interativo) de armaduras de concreto armado (NBR 6118), vigas mistas (stud bolts) e estruturas metálicas.</p>
      <button class="btn primario" id="btn-abrir-studio-dir" style="width:100%;margin-top:6px">Abrir Estúdio de Pranchas</button></div>`;
    const b = $('#btn-abrir-studio-dir', el);
    if (b) b.onclick = () => abrirStudioPranchas();
    return;
  }
  const rg = PR.resumoGlobal || {};
  el.innerHTML = `<div class="cartao"><h3>Pranchas (${PR.lista.length})</h3>
    <div class="kv">
      ${rg.volume_concreto_m3 ? `<span>Concreto</span><span><b>${fmt(rg.volume_concreto_m3, 2)} m³</b></span>` : ''}
      ${rg.peso_armadura_kg ? `<span>Armaduras</span><span><b>${fmt(rg.peso_armadura_kg, 1)} kg</b></span>` : ''}
      ${rg.peso_metalica_kg ? `<span>Metálica</span><span><b>${fmt(rg.peso_metalica_kg, 1)} kg</b></span>` : ''}
      ${rg.n_pendencias ? `<span>Pendências</span><span class="sp-pend-txt"><b>${rg.n_pendencias}</b></span>` : ''}
    </div>
    <div style="display:flex;flex-direction:column;gap:5px;margin-top:8px">
      ${PR.lista.map(p => `<button class="btn" data-open-pr="${esc(p.id)}" style="text-align:left"><b>${esc(p.folha)}</b> ${esc(p.titulo.split('—')[0].trim())}</button>`).join('')}
    </div>
    <button class="btn primario" id="btn-abrir-studio-dir" style="width:100%;margin-top:8px">Abrir Estúdio em Tela Cheia</button></div>`;
  $$('[data-open-pr]', el).forEach(b => b.onclick = () => abrirStudioPranchas(null, b.dataset.openPr));
  const bd = $('#btn-abrir-studio-dir', el);
  if (bd) bd.onclick = () => abrirStudioPranchas();
}

// Barras que recebem a edicao: so a clicada ou todas as iguais, conforme a caixa marcada
function _alvos(ins, bid) {
  const ids = $('#sp-ed-todas', ins)?.checked ? _iguais(bid) : [bid];
  return (estado.M?.barras || []).filter(x => ids.includes(x.id));
}

function _renderInspector() {
  const ins = $('#sp-inspector');
  if (!ins) return;
  const bid = PR.barraEdit;
  if (!bid) {
    _lerCarimbo();
    const pend = _pendencias(PR.lista.find(p => p.id === PR.ativaId));
    const linhaRev = r => `<div class="sp-rev">
        <input data-r="rev" placeholder="R1" value="${esc(r.rev || '')}" aria-label="Revisão">
        <input data-r="data" placeholder="dd/mm/aaaa" value="${esc(r.data || '')}" aria-label="Data">
        <input data-r="descricao" placeholder="Descrição" value="${esc(r.descricao || '')}" aria-label="Descrição">
        <input data-r="por" placeholder="Por" value="${esc(r.por || '')}" aria-label="Por">
        <button class="mini" data-rev-x title="Remover revisão">×</button></div>`;
    ins.innerHTML = `<div class="sp-ins-vazio">
      ${pend.length ? `<div class="sp-pend-caixa"><b>Não liberar para execução</b><ul>${pend.map(t => `<li>${esc(t)}</li>`).join('')}</ul></div>` : ''}
      <h4>Edição intuitiva</h4>
      <p class="dica">Clique em qualquer <b>viga</b>, <b>pilar</b> ou <b>viga mista</b> na prancha ao lado para ajustar bitola, cobrimento, estribos ou conectores stud bolt e atualizar o desenho na hora.</p>
      <hr>
      <h4>Carimbo</h4>
      ${CAMPOS_CARIMBO.map(([k, rot]) => `<label>${rot}<input data-cb="${k}" value="${esc(PR.carimbo[k] || (k === 'projeto' ? estado.M?.descricao || '' : ''))}"${k === 'fase' ? ' placeholder="Projeto Executivo"' : k === 'prefixo' ? ' placeholder="ex.: EX31-024"' : ''}></label>`).join('')}
      <h4 style="margin-top:10px">Revisões</h4>
      <div id="sp-revs">${(PR.carimbo.revisoes || []).map(linhaRev).join('')}</div>
      <button class="mini" id="sp-rev-mais">+ Revisão</button>
      <button class="btn primario" id="sp-cb-aplicar" style="margin-top:8px;width:100%">Atualizar carimbo</button>
    </div>`;
    const revs = $('#sp-revs', ins);
    const ligarX = () => $$('[data-rev-x]', revs).forEach(x => x.onclick = () => x.parentElement.remove());
    ligarX();
    $('#sp-rev-mais', ins).onclick = () => {
      const n = $$('.sp-rev', revs).length;
      revs.insertAdjacentHTML('beforeend', linhaRev({rev: `R${n}`, data: new Date().toLocaleDateString('pt-BR'), descricao: n ? '' : 'Emissão inicial', por: PR.carimbo.desenhista || ''}));
      ligarX();
    };
    $('#sp-cb-aplicar', ins).onclick = async () => {
      $$('[data-cb]', ins).forEach(i => { PR.carimbo[i.dataset.cb] = i.value.trim(); });
      PR.carimbo.revisoes = $$('.sp-rev', revs).map(l => Object.fromEntries($$('[data-r]', l).map(i => [i.dataset.r, i.value.trim()])))
        .filter(r => r.rev || r.descricao);
      _gravarCarimbo();
      await recarregarPranchas();
      status('Carimbo atualizado.');
    };
    return;
  }

  const b = (estado.M?.barras || []).find(x => x.id === bid);
  const d = estado.RES?.dim?.[bid];
  if (!b || !d) {
    ins.innerHTML = '<p class="dica">Elemento não encontrado.</p>';
    return;
  }
  const arm = b.armadura || {};
  let form = '';
  if (d.concreto) {
    const c = d.concreto;
    const isViga = c.tipo_elem === 'viga';
    form += `<div class="dica"><b>${isViga ? 'V' : 'P'}${bid}</b> · ${esc(b.secao)} · C${c.fck_mpa}</div>`;
    form += `<label>CAA (NBR 6118)<select id="sp-ed-caa">${CAAS.map(x => `<option ${x === (arm.caa || c.caa) ? 'selected' : ''}>${x}</option>`).join('')}</select></label>`;
    form += `<label>Cobrimento (mm)<input id="sp-ed-cob" type="number" step="5" value="${arm.cobrimento_mm || c.cobrimento_mm}"></label>`;
    if (isViga) {
      form += `<label>Bitola pos. inf. (mm)<select id="sp-ed-bpos"><option value="">automática (${c.long_pos.phi_mm})</option>${BITOLAS_LONG.map(x => `<option value="${x}" ${Number(arm.bitola_pos) === x ? 'selected' : ''}>Ø${x}</option>`).join('')}</select></label>`;
      form += `<label>Qtd pos. (inf.)<input id="sp-ed-npos" type="number" min="2" placeholder="auto (${c.long_pos.n})" value="${arm.n_pos || ''}"></label>`;
      form += `<label>Bitola neg. sup. (mm)<select id="sp-ed-bneg"><option value="">automática (${c.long_neg.phi_mm})</option>${BITOLAS_LONG.map(x => `<option value="${x}" ${Number(arm.bitola_neg) === x ? 'selected' : ''}>Ø${x}</option>`).join('')}</select></label>`;
      form += `<label>Qtd neg. (sup.)<input id="sp-ed-nneg" type="number" min="2" placeholder="auto (${c.long_neg.n})" value="${arm.n_neg || ''}"></label>`;
    } else {
      form += `<label>Bitola long. (mm)<select id="sp-ed-blong"><option value="">automática (${c.long.phi_mm})</option>${BITOLAS_LONG.slice(1).map(x => `<option value="${x}" ${Number(arm.bitola_long) === x ? 'selected' : ''}>Ø${x}</option>`).join('')}</select></label>`;
      form += `<label>Qtd barras<input id="sp-ed-nlong" type="number" min="4" step="2" placeholder="auto (${c.long.n})" value="${arm.n_long || ''}"></label>`;
    }
    form += `<label>Bitola estribo (mm)<select id="sp-ed-best"><option value="">automática (${c.estribos.phi_mm})</option>${BITOLAS_EST.map(x => `<option value="${x}" ${Number(arm.bitola_est) === x ? 'selected' : ''}>Ø${x}</option>`).join('')}</select></label>`;
    form += `<label>Espaçamento est. (mm)<input id="sp-ed-esp" type="number" step="10" min="60" max="300" placeholder="auto (${isViga ? c.estribos.meio.esp_mm : c.estribos.esp_mm})" value="${arm.esp_est_mm || ''}"></label>`;
  } else if (d.mista) {
    const ms = d.mista;
    form += `<div class="dica"><b>VM${bid}</b> · ${esc(ms.perfil_aco)} · Laje ${ms.hf_mm} mm</div>`;
    form += camposConectores(arm, {...ms, cfg: b.mista?.cfg});
  } else {
    form += `<div class="dica"><b>Barra ${bid}</b> · ${esc(b.secao)} (${esc(d.norma)})</div>`;
    form += `<p class="dica">Edite perfil, ligações e flambagem no painel Seleção ou na aba Ferramentas → Ligações.</p>`;
  }

  ins.innerHTML = `<div class="sp-ins-edit">
    <div style="display:flex;justify-content:space-between;align-items:center">
      <h4 style="margin:0">Editar Elemento</h4>
      <button class="mini" id="sp-ins-voltar">← Voltar</button>
    </div>
    ${form}
    ${(d.concreto || d.mista) && _iguais(bid).length > 1 ? `<label class="sp-iguais"><input id="sp-ed-todas" type="checkbox" checked> Aplicar às ${_iguais(bid).length} peças iguais (barras ${_iguais(bid).join(', ')})</label>` : ''}
    ${(d.concreto || d.mista) ? `<div style="display:flex;gap:6px;margin-top:10px">
      <button class="btn primario" id="sp-ed-aplicar" style="flex:1">Aplicar e atualizar</button>
      <button class="btn" id="sp-ed-reset" title="Voltar para dimensionamento automático">Auto</button>
    </div>` : ''}
  </div>`;

  if (d.mista) ligarConectores(ins);
  $('#sp-ins-voltar', ins).onclick = () => { PR.barraEdit = null; _renderInspector(); };
  const btnAp = $('#sp-ed-aplicar', ins);
  if (btnAp) {
    btnAp.onclick = async () => {
      b.armadura = b.armadura || {};
      if (d.concreto) {
        b.armadura.caa = $('#sp-ed-caa', ins).value;
        b.armadura.cobrimento_mm = num($('#sp-ed-cob', ins).value);
        if (d.concreto.tipo_elem === 'viga') {
          const bp = $('#sp-ed-bpos', ins).value; if (bp) b.armadura.bitola_pos = num(bp); else delete b.armadura.bitola_pos;
          const np = $('#sp-ed-npos', ins).value; if (np) b.armadura.n_pos = parseInt(np, 10); else delete b.armadura.n_pos;
          const bn = $('#sp-ed-bneg', ins).value; if (bn) b.armadura.bitola_neg = num(bn); else delete b.armadura.bitola_neg;
          const nn = $('#sp-ed-nneg', ins).value; if (nn) b.armadura.n_neg = parseInt(nn, 10); else delete b.armadura.n_neg;
        } else {
          const bl = $('#sp-ed-blong', ins).value; if (bl) b.armadura.bitola_long = num(bl); else delete b.armadura.bitola_long;
          const nl = $('#sp-ed-nlong', ins).value; if (nl) b.armadura.n_long = parseInt(nl, 10); else delete b.armadura.n_long;
        }
        const be = $('#sp-ed-best', ins).value; if (be) b.armadura.bitola_est = num(be); else delete b.armadura.bitola_est;
        const es = $('#sp-ed-esp', ins).value; if (es) b.armadura.esp_est_mm = num(es); else delete b.armadura.esp_est_mm;
      } else if (d.mista) {
        b.armadura = lerConectores(ins, b.armadura);
        estado.M.barras.filter(x => (d.mista.barras || []).includes(x.id)).forEach(x => { x.armadura = {...b.armadura}; });     // viga dividida em barras
      }
      _alvos(ins, bid).forEach(x => { if (x !== b) x.armadura = {...b.armadura}; });
      status('Recalculando e atualizando prancha...');
      const calcR = await api('/api/calcular', {modelo: estado.M});
      if (calcR.ok) {
        estado.RES = calcR;
        estado.DESATUALIZADO = false;
      }
      await recarregarPranchas();
      status(`Prancha atualizada (barra ${bid}).`);
    };
  }
  const btnRs = $('#sp-ed-reset', ins);
  if (btnRs) {
    btnRs.onclick = async () => {
      _alvos(ins, bid).forEach(x => { delete x.armadura; });
      if (d.mista) estado.M.barras.filter(x => (d.mista.barras || []).includes(x.id)).forEach(x => { delete x.armadura; });
      const calcR = await api('/api/calcular', {modelo: estado.M});
      if (calcR.ok) estado.RES = calcR;
      await recarregarPranchas();
      status(`Barra ${bid} voltou ao detalhamento automático.`);
    };
  }
}

function _renderAtiva() {
  _renderAbas();
  _renderResumoLateral();
  _renderInspector();
  const inner = $('#sp-canvas-inner');
  if (!inner) return;
  const pr = PR.lista.find(p => p.id === PR.ativaId) || PR.lista[0];
  if (!pr) {
    inner.innerHTML = '<div class="dica" style="padding:24px">Calcule o modelo para gerar as pranchas.</div>';
    return;
  }
  PR.ativaId = pr.id;
  inner.innerHTML = pr.svg;
  $$('g.elem-interativo', inner).forEach(g => {
    g.onclick = ev => {
      ev.stopPropagation();
      const bid = parseInt(g.dataset.barra, 10);
      if (bid) {
        PR.barraEdit = bid;
        $$('g.elem-interativo.sel', inner).forEach(x => x.classList.remove('sel'));
        g.classList.add('sel');
        _renderInspector();
      }
    };
  });
  setTimeout(enquadrarPrancha, 20);
}

export async function recarregarPranchas() {
  if (!estado.M || !estado.M.barras.length) return status('Modelo vazio.', 'erro');
  try {
    const r = await api('/api/pranchas', {modelo: estado.M, opcoes: _opcoes()});
    if (r.ok === false) throw new Error(r.erro);
    PR.lista = r.pranchas || [];
    PR.resumoGlobal = r.resumo_global || null;
    if (!PR.lista.some(p => p.id === PR.ativaId)) {
      PR.ativaId = PR.lista[0]?.id || null;
    }
    _renderAtiva();
  } catch (e) {
    status('Erro ao gerar pranchas: ' + e.message, 'erro');
  }
}

export async function abrirStudioPranchas(barraId = null, pranchaId = null) {
  if (!estado.M || !estado.M.barras.length) return status('Modelo vazio.', 'erro');
  const el = $('#studio-pranchas');
  if (!el) return;
  el.hidden = false;
  PR.barraEdit = barraId ? Number(barraId) : null;
  if (pranchaId) PR.ativaId = pranchaId;
  await recarregarPranchas();
  if (barraId && !pranchaId) {
    const alvo = PR.lista.find(p => (p.barras || []).includes(Number(barraId)));
    if (alvo) {
      PR.ativaId = alvo.id;
      _renderAtiva();
    }
  }
}

export function fecharStudioPranchas() {
  const el = $('#studio-pranchas');
  if (el) el.hidden = true;
}

function _exportarCsvFerros() {
  const rows = [['elemento', 'posicao', 'descricao', 'aco', 'bitola_mm', 'qtd', 'comp_unit_mm', 'peso_kg']];
  Object.values(estado.RES?.dim || {}).forEach(d => {
    (d.concreto?.posicoes || []).forEach(p => {
      rows.push([p.elem, p.pos, p.descricao, p.aco, p.bitola_mm, p.qtd, p.comp_unit_mm, p.peso_kg]);
    });
  });
  if (rows.length === 1) return status('Não há armaduras de concreto no modelo atual.', 'erro');
  baixar(_baseNome() + '_quadro_ferros.csv', '\ufeff' + rows.map(r => r.join(';')).join('\n'), 'text/csv');
}

export function atualizarPainelPranchas() {
  _renderResumoLateral();
}

export function initPranchas() {
  const el = $('#studio-pranchas');
  if (!el) return;
  $('#sp-fechar').onclick = fecharStudioPranchas;
  $('#sp-formato').onchange = async e => { PR.formato = e.target.value; await recarregarPranchas(); };
  $('#sp-penas').onchange = async e => { PR.mono = e.target.value === 'mono'; await recarregarPranchas(); };
  $('#sp-zoom-mais').onclick = () => { PR.zoom = Math.min(8.0, PR.zoom * 1.2); _atualizarTransform(); };
  $('#sp-zoom-menos').onclick = () => { PR.zoom = Math.max(0.1, PR.zoom / 1.2); _atualizarTransform(); };
  $('#sp-zoom-fit').onclick = enquadrarPrancha;
  $('#sp-exp-svg').onclick = () => {
    const pr = PR.lista.find(p => p.id === PR.ativaId);
    if (!pr) return;
    baixar(`${_baseNome()}_${pr.id}.svg`, pr.svg, 'image/svg+xml');
    status('SVG exportado.');
  };
  $('#sp-exp-dxf').onclick = async () => {
    const r = await api('/api/pranchas/dxf', {modelo: estado.M, opcoes: _opcoes()});
    if (r.ok === false) return status(r.erro, 'erro');
    baixar(`${_baseNome()}_pranchas.dxf`, r.dxf, 'application/dxf');
    status('DXF completo das pranchas exportado.');
  };
  $('#sp-exp-pdf').onclick = async () => {
    const r = await api('/api/pranchas/pdf', {modelo: estado.M, opcoes: _opcoes()});
    if (r.ok === false) return status(r.erro, 'erro');
    const bin = atob(r.pdf_b64);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    const blob = new Blob([bytes], {type: 'application/pdf'});
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `${_baseNome()}_pranchas.pdf`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1500);
    status('PDF vetorial das pranchas exportado.');
  };
  $('#sp-exp-csv').onclick = _exportarCsvFerros;

  // Pan e Zoom com o mouse no palco
  const stage = $('#sp-stage');
  stage.onwheel = e => {
    e.preventDefault();
    const fator = e.deltaY < 0 ? 1.12 : 1 / 1.12;
    PR.zoom = Math.max(0.1, Math.min(8.0, PR.zoom * fator));
    _atualizarTransform();
  };
  stage.onmousedown = e => {
    if (e.target.closest('g.elem-interativo')) return;
    PR.arrastando = true;
    PR.inicioX = e.clientX - PR.panX;
    PR.inicioY = e.clientY - PR.panY;
  };
  window.addEventListener('mousemove', e => {
    if (!PR.arrastando) return;
    PR.panX = e.clientX - PR.inicioX;
    PR.panY = e.clientY - PR.inicioY;
    _atualizarTransform();
  });
  window.addEventListener('mouseup', () => { PR.arrastando = false; });

  window.CalcMetalPranchas = {abrir: abrirStudioPranchas, fechar: fecharStudioPranchas, recarregar: recarregarPranchas};
  Object.assign(estado.ACOES_EXTRA, {'pranchas': () => abrirStudioPranchas()});
  _renderResumoLateral();
}
