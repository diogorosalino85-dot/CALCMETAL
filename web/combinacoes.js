// Janela "Combinações" (feature 001-combinacoes-modo-aplicacao).
// Edita uma COPIA de trabalho de gerar_combinacoes / combinacoes / combinacoes_desativadas; só Aplicar grava no modelo.
import { estado, $, $$, esc, fmt, num, api, modal, fecharModal, confirmar, status, CAT_PERM, CAT_VAR } from './estado.js';
import { vUN } from './unidades.js';
import { salvarEstado } from './cad.js';
import { alterado, renderAcoes } from './app.js';
import { acaoPesoProprio } from './camadas.js';
import { ROTULOS_CAT, corDoCaso } from './cargas_ui.js';

// ------------------------------------------------------------------ helpers puros (T001)
export const TIPOS_COMB = ['ELU', 'ELS_rara', 'ELS_freq', 'ELS_qp'];
export const MODOS_COMB = [
  {v: true, rotulo: 'ELU e ELS automáticas', ajuda: 'O programa gera todas as combinações da NBR 8681. As suas somam-se a elas.'},
  {v: 'ELS', rotulo: 'Só ELS automática (ELU é minha)', ajuda: 'O programa gera só as combinações de serviço (ELS). As ELU são as suas.'},
  {v: false, rotulo: 'Nenhuma automática', ajuda: 'Só entram no cálculo as combinações que você criar ou aceitar das sugestões.'},
];

// mesma regra de calcmetal/acoes.py:chave (fatores nao nulos, sem chaves "_", casos em ordem alfabetica)
export function chaveComb(f) {
  const g = v => String(+Number(v).toPrecision(6));
  return Object.keys(f || {}).filter(k => !k.startsWith('_') && Number(f[k])).sort()
    .map(k => `${g(f[k])}*${k}`).join(' + ');
}
export const tipoComb = (nome, f) => (f && f._tipo) || (String(nome).toUpperCase().startsWith('ELS') ? 'ELS_rara' : 'ELU');
export const temFator = f => Object.keys(f || {}).some(k => !k.startsWith('_') && Number(f[k]));

// automaticas que o modo mantem no calculo
export const autoDoModo = (modo, auto) => modo === true ? auto : (modo === 'ELS' ? auto.filter(c => c.tipo !== 'ELU') : []);

// {elu, els}: automaticas ativas do modo, menos as desativadas, mais as minhas com algum fator
export function resumoComb(modo, auto, desat, minhas) {
  let elu = 0, els = 0;
  const conta = t => { if (t === 'ELU') elu++; else els++; };
  for (const c of autoDoModo(modo, auto)) if (!desat.has(c.chave)) conta(c.tipo);
  for (const [n, f] of Object.entries(minhas || {})) if (temFator(f)) conta(tipoComb(n, f));
  return {elu, els};
}

// sugestoes: automaticas da NBR que NAO estao no calculo (modo, desativadas) e ainda nao foram copiadas para as minhas
export function sugestoesComb(modo, auto, desat, minhas, ignoradas) {
  const ativas = new Set(autoDoModo(modo, auto).filter(c => !desat.has(c.chave)).map(c => c.chave));
  const minhasCh = new Set(Object.values(minhas || {}).map(chaveComb));
  return auto.filter(c => !ativas.has(c.chave) && !minhasCh.has(c.chave) && !(ignoradas && ignoradas.has(c.chave)));
}

// nome da copia: nunca igual ao da automatica (os nomes ELU01.. mudam quando um caso entra ou sai, e
// manual com o mesmo nome de uma automatica a sobrescreve em arquivo.de_dict)
export function nomeCopiaComb(nomeAuto, minhas) {
  let n = `MINHA_${nomeAuto}`, i = 2;
  while (minhas && minhas[n]) n = `MINHA_${nomeAuto}_${i++}`;
  return n;
}
export function nomeNovoComb(minhas) {
  let i = Object.keys(minhas || {}).length + 1, nome;
  do nome = `MINHA${String(i++).padStart(2, '0')}`; while (minhas && minhas[nome]);
  return nome;
}
export const exprComb = f => Object.entries(f || {}).filter(([k, v]) => !k.startsWith('_') && Number(v)).map(([k, v]) => `${fmt(v, 2)}·${esc(k)}`).join(' + ');

// ------------------------------------------------------------------ resumo na aba Ações (T010)
let RESUMO_SEQ = 0;
export async function renderResumoCombos() {
  const M = estado.M;
  const el = $('#ac-combos'); if (!el || !M) return;
  const seq = ++RESUMO_SEQ, modo = M.gerar_combinacoes === 'ELS' ? 'ELS' : !!M.gerar_combinacoes;
  const texto = (MODOS_COMB.find(m => m.v === modo) || MODOS_COMB[2]).rotulo;
  let auto = [];
  try {
    if (modo) auto = (await api('/api/combinacoes', {modelo: M})).auto;
  } catch (e) {
    if (seq !== RESUMO_SEQ) return;
    el.innerHTML = `<div class="erro">${esc(e.message)}</div><div class="dica">Classifique todos os casos acima para ver as combinações.</div>
      <button class="btn" id="cb-abrir">Combinações…</button>`;
    $('#cb-abrir').onclick = abrirCombinacoes;
    return;
  }
  if (seq !== RESUMO_SEQ) return;
  const r = resumoComb(modo, auto, new Set(M.combinacoes_desativadas || []), M.combinacoes);
  el.innerHTML = `<div class="cb-resumo"><div><b>${r.elu} ELU</b> e <b>${r.els} ELS</b> no cálculo <span class="dica">· ${esc(texto)}</span></div>
    <button class="btn primario" id="cb-abrir" title="Ver, escolher e editar as combinações">Combinações…</button></div>
    ${r.elu ? '' : '<div class="erro">Nenhuma combinação ELU: o cálculo não roda. Abra Combinações para criar ou aceitar uma.</div>'}`;
  $('#cb-abrir').onclick = abrirCombinacoes;
}

// ------------------------------------------------------------------ janela (T005 a T009)
let CBW = null;   // estado da janela aberta
export async function abrirCombinacoes() {
  const M = estado.M;
  if (!M) return;
  const copia = {
    modo: M.gerar_combinacoes === 'ELS' ? 'ELS' : !!M.gerar_combinacoes,
    minhas: JSON.parse(JSON.stringify(M.combinacoes || {})),
    desat: new Set(M.combinacoes_desativadas || []),
    ignoradas: new Set(), sel: null, alterou: false, auto: [], casos: [], erro: null,
  };
  CBW = copia;
  const corpo = '<div id="cb-corpo"><div class="dica">carregando combinações…</div></div>';
  modal('Combinações', corpo, aplicarCombinacoes, 'Aplicar');
  $('#modal .caixa').classList.add('larga', 'cb');
  $('#modal-cancelar').onclick = async () => {
    if (copia.alterou && !await confirmar('Descartar as alterações nas combinações?')) return;
    CBW = null; fecharModal();
  };
  try {
    const r = await api('/api/combinacoes', {modelo: M});
    copia.auto = r.auto; copia.casos = r.casos;
  } catch (e) { copia.erro = e.message; copia.casos = Object.keys(M.acoes || {}); }
  desenharCombinacoes();
}

function aplicarCombinacoes() {
  const M = estado.M;
  const w = CBW; if (!w) return;
  const r = resumoComb(w.modo, w.auto, w.desat, w.minhas);
  if (!w.erro && !r.elu) { status('Nenhuma combinação ELU: crie ou aceite uma antes de aplicar.', 'erro'); return false; }
  salvarEstado();                      // Ctrl+Z desfaz tudo o que foi feito na janela
  const minhas = {};
  for (const [n, f] of Object.entries(w.minhas)) if (temFator(f)) minhas[n] = f;
  M.gerar_combinacoes = w.modo;
  M.combinacoes = minhas;
  if (w.desat.size) M.combinacoes_desativadas = [...w.desat]; else delete M.combinacoes_desativadas;
  CBW = null;
  alterado(false); renderAcoes();
  status(`Combinações aplicadas: ${r.elu} ELU e ${r.els} ELS.`);
}

function desenharCombinacoes() {
  const w = CBW, el = $('#cb-corpo'); if (!w || !el) return;
  const M = estado.M;
  w.filtro = w.filtro || 'todas';
  const r = resumoComb(w.modo, w.auto, w.desat, w.minhas);
  const ativas = autoDoModo(w.modo, w.auto);
  const sug = sugestoesComb(w.modo, w.auto, w.desat, w.minhas, w.ignoradas);
  const nMinhas = Object.keys(w.minhas).length;

  // Passo 1 — Cartoes de Situacao de Projeto (estilo RFEM 6 / SkyCiv)
  let h = `<div class="cb-cards" role="radiogroup" aria-label="Modo de geração de combinações">
    ${MODOS_COMB.map(m => `<button type="button" class="cb-card ${m.v === w.modo ? 'ativo' : ''}" data-cb-modo="${m.v}">
      <b>${esc(m.rotulo)}</b><small>${esc(m.ajuda)}</small></button>`).join('')}
  </div>`;

  // Passo 2 — Casos de carga e classificacao inline NBR 8681
  const casosAll = [...new Set([...(w.casos || []), ...Object.keys(M.acoes || {})])];
  if (casosAll.length) {
    h += `<div class="cb-casos-bar"><span class="cb-step-lbl">Casos (NBR 8681):</span>` +
      casosAll.map(c => {
        const a = (M.acoes && M.acoes[c]) || (c === M.peso_proprio ? acaoPesoProprio(M) : {natureza: '', categoria: ''});
        const falta = !a.natureza || !(a.categoria || a.psi);
        const cor = falta ? '#d64545' : corDoCaso(c);
        return `<span class="cb-caso-pill" style="border-color:${cor}"><i style="background:${cor}"></i><b>${esc(c)}</b>
          <select data-cb-cat="${esc(c)}" title="Classificação NBR 8681 deste caso">
            ${falta ? '<option value="" selected>não classificado: escolha</option>' : ''}
            <optgroup label="Permanentes (γg)">${CAT_PERM.map(k => `<option value="perm:${k}" ${a.natureza === 'permanente' && a.categoria === k ? 'selected' : ''}>${esc(ROTULOS_CAT[k] || k)}</option>`).join('')}</optgroup>
            <optgroup label="Variáveis (γq / ψ0)">${CAT_VAR.map(k => `<option value="var:${k}" ${a.natureza === 'variavel' && a.categoria === k ? 'selected' : ''}>${esc(ROTULOS_CAT[k] || k)}</option>`).join('')}</optgroup>
          </select></span>`;
      }).join('') + `</div>`;
  }

  h += `<div class="cb-topo" style="margin:6px 0">
    <div class="cb-filtros">
      ${[['todas', 'Todas'], ['ELU', 'ELU (Resistência)'], ['ELS', 'ELS (Serviço/Flecha)'], ['minhas', `Personalizadas (${nMinhas})`]].map(([k, rot]) =>
        `<button type="button" class="mini ${w.filtro === k ? 'primario' : ''}" data-cb-filt="${k}">${rot}</button>`).join('')}
    </div>
    <div class="cb-total ${r.elu ? '' : 'sem'}"><b>${r.elu} ELU</b> · <b>${r.els} ELS</b> ativas</div>
  </div>`;

  if (w.erro) h += `<div class="erro">${esc(w.erro)}</div><div class="dica">Classifique todos os casos acima para gerar as combinações automáticas.</div>`;
  else if (!r.elu) h += '<div class="erro">Nenhuma combinação ELU ativa: o cálculo precisa de ao menos uma combinação ELU.</div>';

  // Passo 3 — Matriz de Fatores (estilo RFEM 6 / CYPE 3D)
  const colsCasos = casosAll.slice(0, 8);
  const passaFiltro = (tipo, ehMinha) => {
    if (w.filtro === 'todas') return true;
    if (w.filtro === 'minhas') return ehMinha;
    if (w.filtro === 'ELU') return tipo === 'ELU';
    return tipo !== 'ELU';
  };
  const linhasMat = [];
  for (const c of ativas) {
    if (!passaFiltro(c.tipo, false)) continue;
    const off = w.desat.has(c.chave);
    const badge = c.tipo === 'ELU' ? '<span class="cb-badge-elu">ELU</span>' : `<span class="cb-badge-els">${esc(c.tipo.replace('_', ' '))}</span>`;
    linhasMat.push(`<tr class="${off ? 'off' : ''}">
      <td><input type="checkbox" data-chave="${esc(c.chave)}" ${off ? '' : 'checked'} title="Ativar/desativar combinação"></td>
      <td><b>${esc(c.nome)}</b></td><td>${badge}</td>
      ${colsCasos.map(k => `<td class="num">${c.fatores[k] ? fmt(c.fatores[k], 2) : '—'}</td>`).join('')}
      <td><button type="button" class="btn mini" data-copiar="${esc(c.chave)}" title="Duplicar e editar">Duplicar</button></td></tr>`);
  }
  for (const [n, f] of Object.entries(w.minhas)) {
    const tp = tipoComb(n, f);
    if (!passaFiltro(tp, true)) continue;
    const badge = tp === 'ELU' ? '<span class="cb-badge-elu">ELU</span>' : `<span class="cb-badge-els">${esc(tp.replace('_', ' '))}</span>`;
    linhasMat.push(`<tr class="minha ${w.sel === n ? 'sel' : ''}" data-minha="${esc(n)}">
      <td>★</td><td><b>${esc(n)}</b></td><td>${badge}</td>
      ${colsCasos.map(k => `<td class="num">${f[k] ? fmt(f[k], 2) : '—'}</td>`).join('')}
      <td><button type="button" class="btn mini" data-editar="${esc(n)}">Editar</button></td></tr>`);
  }

  h += '<div class="cb-grid"><div class="cb-esq">';
  h += `<div class="cb-lista cb-mat-wrap"><table class="cb-matriz"><thead><tr><th></th><th>Nome</th><th>Tipo</th>${colsCasos.map(k => `<th class="num">${esc(k)}</th>`).join('')}<th></th></tr></thead><tbody>` +
    (linhasMat.join('') || `<tr><td colspan="${colsCasos.length + 4}" class="dica" style="padding:10px;text-align:center">Nenhuma combinação neste filtro.</td></tr>`) +
    `</tbody></table></div>`;
  h += `<div class="botoes-linha"><button class="btn add" id="cb-nova">+ Nova combinação manual</button>
    ${w.desat.size ? '<button class="btn" id="cb-todas">Ativar todas</button>' : ''}
    ${nMinhas ? '<button class="btn perigo" id="cb-apagar-minhas">Apagar minhas</button>' : ''}</div>`;

  // Sugestoes recolhiveis quando houver
  if (!w.erro && sug.length) {
    h += `<details style="margin-top:6px"><summary style="cursor:pointer;font-size:11.5px"><b>Sugestões da NBR 8681 não incluídas (${sug.length})</b></summary><div class="cb-lista" style="margin-top:4px">`;
    h += sug.map(c => `<div class="cb-linha sug"><span class="nome">${esc(c.nome)}</span><span class="tipo">${esc(c.tipo)}</span>
      <span class="expr">${exprComb(c.fatores)}</span>
      <button class="btn mini primario" data-aceitar="${esc(c.chave)}">Aceitar</button>
      <button class="btn mini" data-aceitar-ed="${esc(c.chave)}">Editar</button>
      <button class="btn mini" data-ignorar="${esc(c.chave)}">Ignorar</button></div>`).join('');
    h += `</div><div class="botoes-linha"><button class="btn" id="cb-aceitar-elu">Aceitar ELU</button><button class="btn" id="cb-aceitar-todas">Aceitar todas</button></div></details>`;
  }
  h += '</div><div class="cb-dir">' + editorCombinacao(w) + '</div></div>';
  el.innerHTML = h;
  ligarCombinacoes(el);
}

function editorCombinacao(w) {
  const n = w.sel, f = n && w.minhas[n];
  if (!f) return `<h4>Editor / Atalhos rápidos</h4>
    <div class="cb-cartao"><div class="dica" style="margin-bottom:6px">Clique em <b>Editar</b> ou <b>Duplicar</b> na matriz ao lado, ou crie uma combinação rápida:</div>
    <div style="display:flex;flex-direction:column;gap:4px">
      <button type="button" class="btn mini" data-cb-pre="elu14">ELU 1,4·Perm + 1,4·Var</button>
      <button type="button" class="btn mini" data-cb-pre="els10">ELS 1,0·Perm + 1,0·Var</button>
      <button type="button" class="btn mini" data-cb-pre="vento">ELU 0,9·PP + 1,4·Vento</button>
    </div></div>`;
  const casos = w.casos, tipo = tipoComb(n, f);
  const itens = Object.entries(f).filter(([k]) => !k.startsWith('_'));
  const livres = casos.filter(c => !(c in f));
  const caso = (cur) => `<select data-k="caso" data-caso="${esc(cur)}">${[cur, ...livres].map(c => `<option ${c === cur ? 'selected' : ''}>${esc(c)}</option>`).join('')}</select>`;
  return `<h4>Editar combinação</h4><div class="cb-cartao">
    <div class="cb-cab"><label>Nome<input data-k="nome" value="${esc(n)}"></label>
      <label>Tipo<select data-k="_tipo">${TIPOS_COMB.map(t => `<option ${t === tipo ? 'selected' : ''}>${t}</option>`).join('')}</select></label></div>
    <div class="dica">Cada linha soma <b>fator × caso</b>. Fator 0 ou em branco remove o caso.</div>
    ${itens.map(([k, v]) => `<div class="cb-fator">${caso(k)}<span>×</span>
      <input data-k="fator" data-caso="${esc(k)}" value="${vUN(v)}" inputmode="decimal"><button class="del" data-rm="${esc(k)}" title="Remover o caso" aria-label="Remover caso ${esc(k)}">×</button></div>`).join('')
      || '<div class="dica" style="color:#8a5a00">Combinação vazia: não entra no cálculo.</div>'}
    ${Object.keys(f).some(k => !k.startsWith('_') && !casos.includes(k)) ? '<div class="dica" style="color:#8a5a00">Há casos que não existem mais no modelo (serão ignorados).</div>' : ''}
    <div class="botoes-linha"><button class="btn add" id="cb-add-caso" ${livres.length ? '' : 'disabled'}>+ caso</button>
      <button class="btn perigo" id="cb-del-comb">Remover esta combinação</button></div>
    <div class="expr cb-previa">${temFator(f) ? exprComb(f) : ''}</div></div>`;
}

function ligarCombinacoes(el) {
  const w = CBW, mudou = (redesenhar = true) => { w.alterou = true; if (redesenhar) desenharCombinacoes(); };
  $$('[data-cb-modo]', el).forEach(b => b.onclick = () => {
    const v = b.dataset.cbModo; w.modo = v === 'true' ? true : (v === 'ELS' ? 'ELS' : false); mudou();
  });
  $$('[data-cb-filt]', el).forEach(b => b.onclick = () => { w.filtro = b.dataset.cbFilt; desenharCombinacoes(); });
  $$('[data-cb-cat]', el).forEach(sel => sel.onchange = async () => {
    const c = sel.dataset.cbCat;
    if (!sel.value) return;
    const [natKey, cat] = sel.value.split(':');
    estado.M.acoes = estado.M.acoes || {};
    estado.M.acoes[c] = {natureza: natKey === 'perm' ? 'permanente' : 'variavel', categoria: cat};
    try {
      const r = await api('/api/combinacoes', {modelo: estado.M});
      w.auto = r.auto; w.casos = r.casos; w.erro = null;
    } catch (e) { w.erro = e.message; }
    alterado(false); desenharCombinacoes();
  });
  $$('[data-cb-pre]', el).forEach(b => b.onclick = () => {
    const M = estado.M;
    const n = nomeNovoComb(w.minhas);
    const acs = M.acoes || {};
    const perms = w.casos.filter(c => c === M.peso_proprio || (acs[c] && acs[c].natureza === 'permanente'));
    const vars = w.casos.filter(c => !perms.includes(c));
    const f = {};
    if (b.dataset.cbPre === 'elu14') { f._tipo = 'ELU'; for (const c of perms) f[c] = 1.4; for (const c of vars) f[c] = 1.4; }
    else if (b.dataset.cbPre === 'els10') { f._tipo = 'ELS_rara'; for (const c of perms) f[c] = 1.0; for (const c of vars) f[c] = 1.0; }
    else { f._tipo = 'ELU'; if (M.peso_proprio) f[M.peso_proprio] = 0.9; for (const c of vars) if (/vento|v/i.test(acs[c]?.categoria || c)) f[c] = 1.4; }
    w.minhas[n] = f; w.sel = n; w.filtro = 'todas'; mudou();
  });
  $$('[data-chave]', el).forEach(cb => cb.onchange = () => { if (cb.checked) w.desat.delete(cb.dataset.chave); else w.desat.add(cb.dataset.chave); mudou(); });
  if ($('#cb-todas')) $('#cb-todas').onclick = () => { w.desat.clear(); mudou(); };
  $('#cb-nova').onclick = () => { const n = nomeNovoComb(w.minhas); w.minhas[n] = {_tipo: 'ELU'}; w.sel = n; mudou(); };
  if ($('#cb-apagar-minhas')) $('#cb-apagar-minhas').onclick = async () => {
    const q = Object.keys(w.minhas).length;
    if (!await confirmar(`Apagar ${q} combinação(ões) sua(s)? As automáticas continuam. (Cancelar a janela desfaz)`)) return;
    w.minhas = {}; w.sel = null; mudou();
  };
  $$('[data-editar]', el).forEach(b => b.onclick = () => { w.sel = b.dataset.editar; desenharCombinacoes(); });
  $$('.cb-linha[data-minha]', el).forEach(l => l.ondblclick = () => { w.sel = l.dataset.minha; desenharCombinacoes(); });
  // copiar uma automatica ATIVA: vira minha e a automatica sai do calculo (senao entraria duas vezes)
  const copiar = (c, desativar) => {
    const n = nomeCopiaComb(c.nome, w.minhas);
    w.minhas[n] = {_tipo: c.tipo, ...c.fatores};
    if (desativar) w.desat.add(c.chave);
    return n;
  };
  const porChave = ch => w.auto.find(c => c.chave === ch);
  $$('[data-copiar]', el).forEach(b => b.onclick = () => { w.sel = copiar(porChave(b.dataset.copiar), true); mudou(); });
  $$('[data-aceitar]', el).forEach(b => b.onclick = () => { copiar(porChave(b.dataset.aceitar), false); mudou(); });
  $$('[data-aceitar-ed]', el).forEach(b => b.onclick = () => { w.sel = copiar(porChave(b.dataset.aceitarEd), false); mudou(); });
  $$('[data-ignorar]', el).forEach(b => b.onclick = () => { w.ignoradas.add(b.dataset.ignorar); desenharCombinacoes(); });
  const aceitarTodas = soELU => {
    for (const c of sugestoesComb(w.modo, w.auto, w.desat, w.minhas, w.ignoradas)) if (!soELU || c.tipo === 'ELU') copiar(c, false);
    mudou();
  };
  if ($('#cb-aceitar-elu')) $('#cb-aceitar-elu').onclick = () => aceitarTodas(true);
  if ($('#cb-aceitar-todas')) $('#cb-aceitar-todas').onclick = () => aceitarTodas(false);
  // ---- editor da combinacao selecionada
  const n = w.sel, f = n && w.minhas[n]; if (!f) return;
  $('#cb-add-caso') && ($('#cb-add-caso').onclick = () => {
    const livre = w.casos.find(c => !(c in f)); if (livre) { f[livre] = 1; mudou(); }
  });
  $('#cb-del-comb').onclick = () => { delete w.minhas[n]; w.sel = null; mudou(); };
  $$('[data-k]', $('.cb-cartao', el)).forEach(inp => inp.onchange = () => {
    const k = inp.dataset.k;
    if (k === 'nome') {
      const novo = inp.value.trim();
      if (!novo || (novo !== n && w.minhas[novo])) { inp.value = n; return status('Nome vazio ou repetido', 'erro'); }
      w.minhas = Object.fromEntries(Object.entries(w.minhas).map(([a, b]) => a === n ? [novo, b] : [a, b])); w.sel = novo; mudou();
    } else if (k === '_tipo') { f._tipo = inp.value; mudou(); }
    else if (k === 'caso') {      // troca o caso mantendo o fator e a ordem
      const velho = inp.dataset.caso, novo = inp.value;
      const par = Object.entries(f).map(([a, b]) => a === velho ? [novo, b] : [a, b]);
      for (const a of Object.keys(f)) delete f[a];
      for (const [a, b] of par) f[a] = b;
      mudou();
    } else if (k === 'fator') {
      const v = num(inp.value);
      if (!v) delete f[inp.dataset.caso]; else f[inp.dataset.caso] = v;
      mudou();
    }
  });
  $$('[data-rm]', el).forEach(b => b.onclick = () => { delete f[b.dataset.rm]; mudou(); });
}

// Esc cancela e Ctrl+Enter aplica (so com a janela de combinacoes aberta)
if (typeof document !== 'undefined') {
  document.addEventListener('keydown', e => {
    if (!CBW || $('#modal').hidden || $('#modal-titulo').textContent !== 'Combinações') return;
    if (e.key === 'Escape') { e.preventDefault(); $('#modal-cancelar').click(); }
    else if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); $('#modal-ok').click(); }
  });
}
