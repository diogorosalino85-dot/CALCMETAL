'use strict';
/* CalcMetal - interface grafica (sem dependencias externas) */

// ============================================================ estado
let M = null;                 // modelo (mesmo formato do JSON)
let ARQ = null;               // arquivo atual (relativo a exemplos/)
let RES = null;               // resultado do calculo
let DIAG = null;              // resultado da combinacao exibida
let DESATUALIZADO = false;
let SEL = null;               // {tipo:'barra'|'no', id}
let ACOS = {};
const cam = {yaw: -0.65, pitch: 0.42, s: 40, px: 0, py: 0, c: [0, 0, 0]};
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const num = v => { const x = parseFloat(String(v).replace(',', '.')); return isFinite(x) ? x : 0; };
const fmt = (v, d = 2) => (v === null || v === undefined || !isFinite(v)) ? '—' : Number(v).toFixed(d);
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));

const CAT_PERM = ['metalica', 'pre_moldada', 'industrializados', 'moldada_local', 'industrializados_adicoes', 'geral', 'agrupadas', 'indireta'];
const CAT_VAR = ['uso_residencial', 'uso_comercial', 'deposito', 'cobertura', 'vento', 'temperatura', 'temperatura_equipamentos', 'truncada', 'passarela',
  'viga_rolamento', 'ponte_rolante_pilares'];
const ROT_LIB = {nenhuma: '—', rotula: 'rótula', personalizado: 'pers.'};
const APOIOS = {livre: [0, 0, 0, 0, 0, 0], engaste: [1, 1, 1, 1, 1, 1], articulado: [1, 1, 1, 0, 0, 0], rolete_z: [0, 0, 1, 0, 0, 0]};

async function api(url, corpo) {
  const op = corpo === undefined ? {} : {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(corpo)};
  const r = await fetch(url, op);
  const j = await r.json();
  if (j.ok === false && !('texto' in j)) throw new Error(j.erro || 'erro');
  return j;
}
function status(msg, tipo) { const s = $('#status'); s.textContent = msg || ''; s.style.color = tipo === 'erro' ? '#ff9b9b' : ''; }
// confirm()/alert() nativos travam a janela do pywebview (Revisor interface-web Q-03): diálogo próprio.
// Promise<boolean>; fica acima do #modal (pode ser chamado de dentro dele). Enter = OK, Esc = Cancelar.
function dialogo(msg, comCancelar = true, txtOk = 'OK', txtCancelar = 'Cancelar') {
  return new Promise(res => {
    let d = document.getElementById('dialogo');
    if (!d) {
      d = document.createElement('div'); d.id = 'dialogo'; d.hidden = true;
      d.innerHTML = '<div class="caixa"><div class="msg"></div><div class="rodape"><button class="btn" data-r="0"></button><button class="btn primario" data-r="1"></button></div></div>';
      document.body.appendChild(d);
    }
    $('.msg', d).textContent = msg;
    const [bc, bo] = d.querySelectorAll('button');
    bc.textContent = txtCancelar; bc.style.display = comCancelar ? '' : 'none'; bo.textContent = txtOk;
    const tecla = e => {
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); fim(false); }
      else if (e.key === 'Enter') { e.preventDefault(); e.stopPropagation(); fim(true); }
    };
    const fim = r => { d.hidden = true; document.removeEventListener('keydown', tecla, true); res(comCancelar ? r : true); };
    bc.onclick = () => fim(false); bo.onclick = () => fim(true);
    document.addEventListener('keydown', tecla, true);
    d.hidden = false; bo.focus();
  });
}
const confirmar = msg => dialogo(msg, true);
const avisar = msg => dialogo(msg, false);

// ============================================================ modelo
function normalizar(m) {
  for (const k of ['nos', 'barras', 'cargas_barras', 'cargas_nodais']) m[k] = m[k] || [];
  m.acoes = m.acoes || {};
  if (!('peso_proprio' in m)) m.peso_proprio = 'PP';
  if (!('gerar_combinacoes' in m) && !m.combinacoes) m.gerar_combinacoes = true;
  m.analise = m.analise || {};
  return m;
}
function apoioVet(a) { if (Array.isArray(a)) return a.map(Number); return APOIOS[a || 'livre'] || APOIOS.livre; }
function apoioNome(a) {
  if (!Array.isArray(a)) return a || 'livre';
  const s = JSON.stringify(a.map(Number));
  for (const [k, v] of Object.entries(APOIOS)) if (JSON.stringify(v) === s) return k;
  return 'personalizado';
}
function libNome(l) { if (!l) return 'nenhuma'; if (Array.isArray(l)) return 'personalizado'; return l; }
function mapaNos() { const mp = {}; for (const n of M.nos) mp[n.id] = n; return mp; }
function proxId(lista) { return lista.reduce((a, x) => Math.max(a, +x.id || 0), 0) + 1; }
function casos() {
  const s = new Set(); if (M.peso_proprio) s.add(M.peso_proprio);
  for (const c of [...M.cargas_barras, ...M.cargas_nodais, ...(M.cargas_pontuais || [])]) if (c.caso) s.add(c.caso);
  for (const p of M.paineis || []) for (const c of p.cargas || []) if (c.caso && +c.valor) s.add(c.caso);   // painéis de carga
  return [...s];
}

// manterPilha: modelo vindo do Claude ou do editor JSON entra no Ctrl+Z (correcao 13); abrir/novo/importar/gerar zeram a pilha
function carregarModelo(m, arq, manterPilha = false) {
  M = normalizar(m); ARQ = arq || null; RES = null; DIAG = null; SEL = null; DESATUALIZADO = false;
  if (window.CAD) CAD.aoCarregar(manterPilha);
  if (typeof PAIN !== 'undefined') { PAIN.prev = {}; renderPaineisLista(); agendarPaineis(); }
  VENTO_G.casos = []; VENTO_G.cb = []; VENTO_G.cn = []; agendarVentoG();
  $('#arquivo-atual').textContent = ARQ || (M.descricao ? 'novo: ' + M.descricao : 'novo modelo');
  $('#arquivo-atual').title = M.descricao || '';
  $('#modo').value = 'modelo'; atualizarBarraVista();
  renderTudo();
  const ys = M.nos.map(n => n.y);
  if (!ys.length || Math.max(...ys) - Math.min(...ys) < 1e-9) { cam.yaw = 0; cam.pitch = 0; }   // plano ou vazio: vista XZ
  else { cam.yaw = -0.65; cam.pitch = 0.42; }
  ajustar(); desenhar();
  $('#resultados').innerHTML = '<span class="dica">Calcule o modelo para ver os resultados.</span>';
  if (typeof REL !== 'undefined') { REL.env = null; atualizarRelatorio(); }
  $('#desatualizado').hidden = true;
  preencherCombs();
  if (M.avisos_importacao) status('Importado com avisos — veja a aba Seleção', 'erro');
  publicarVivo();
}

// ============================================================ modelo ao vivo (Claude via MCP)
// A interface publica o modelo no servidor a cada alteracao; o Claude (mcp_calcmetal.py) le e publica
// as alteracoes dele; a interface consulta a versao a cada 1,2 s e recarrega quando a origem e o Claude.
let VIVO_V = -1, VIVO_T = null, VIVO_APLICANDO = false;
function publicarVivo() {
  if (VIVO_APLICANDO || !M) return;
  clearTimeout(VIVO_T);
  VIVO_T = setTimeout(async () => {
    VIVO_T = null;
    try { const r = await api('/api/vivo', {modelo: M, origem: 'ui', arq: ARQ, versao_base: VIVO_V}); VIVO_V = r.versao; }
    catch (e) {
      // conflito (409): o Claude publicou depois da ultima leitura. Aplica a versao dele;
      // o estado local fica na pilha (Ctrl+Z volta a edicao da tela).
      if (e.message === 'conflito') { await consultarVivo(true); status('O Claude alterou o modelo ao mesmo tempo: sua última edição foi substituída (Ctrl+Z volta)', 'erro'); }
    }
  }, 400);
}
function editandoCampo() {             // campo de texto/numero em edicao: nao trocar o modelo por baixo do usuario
  const a = document.activeElement;
  return !!a && (a.tagName === 'TEXTAREA' || (a.tagName === 'INPUT' && !['button', 'checkbox', 'radio', 'range', 'file', 'submit'].includes(a.type)) || a.isContentEditable);
}
async function consultarVivo(forcar = false) {
  if (!forcar && (VIVO_T || editandoCampo())) return;   // publicacao pendente ou campo em edicao: espera
  try {
    const r = await api('/api/vivo?desde=' + VIVO_V);
    if (r.versao <= VIVO_V || !('origem' in r)) return;
    VIVO_V = r.versao;
    if (r.origem === 'ui') return;
    if (r.modelo && JSON.stringify(r.modelo) !== JSON.stringify(M)) {
      const tinhaNos = M && M.nos && M.nos.length, camSalva = {...cam, c: [...cam.c]};
      if (window.CAD && M) salvarEstado();            // Ctrl+Z desfaz a alteracao do Claude
      VIVO_APLICANDO = true;
      try { carregarModelo(r.modelo, 'arq' in r ? r.arq : ARQ, true); } finally { VIVO_APLICANDO = false; }
      if (tinhaNos && r.modelo.nos && r.modelo.nos.length) { Object.assign(cam, camSalva); desenhar(); }
      status('Modelo atualizado pelo Claude' + (r.arq ? ' · ' + r.arq : ''));
    }
    if (r.calcular) await calcular();
    if (VIVO_ERRO) { VIVO_ERRO = false; status('Conexão com o servidor restabelecida (modelo ao vivo).'); }
  } catch (e) {
    // Revisor Q-04: antes o erro era engolido; agora vai para a barra de status (uma vez até voltar)
    if (!VIVO_ERRO) { VIVO_ERRO = true; status('Sem conexão com o servidor: as alterações do Claude não chegam (' + (e.message || e) + ')', 'erro'); }
  }
}
let VIVO_ERRO = false;
setInterval(consultarVivo, 1200);
function alterado(redesenhar = true) {
  if (RES) { DESATUALIZADO = true; $('#desatualizado').hidden = false; }
  if (window.CAD) CAD.marcar();          // correcao 15: alteracao sem salvarEstado() (tabelas, combinacoes) entra no Ctrl+Z
  publicarVivo();
  if (typeof agendarPaineis === 'function') agendarPaineis();
  agendarVentoG();
  atualizarContadores(); atualizarCasosCargas();
  if (redesenhar) desenhar();
}

// ============================================================ combinacoes: automaticas (ver/desativar) e editor das minhas
const TIPOS_COMB = ['ELU', 'ELS_rara', 'ELS_freq', 'ELS_qp'];
let COMBOS = null, COMBOS_SEQ = 0;
async function renderCombos() {
  const el = $('#ac-combos'); if (!el || !M) return;
  const seq = ++COMBOS_SEQ;
  try {
    const r = await api('/api/combinacoes', {modelo: M});
    if (seq !== COMBOS_SEQ) return;
    COMBOS = r;
  } catch (e) {
    if (seq !== COMBOS_SEQ) return;
    COMBOS = null;
    el.innerHTML = `<div class="erro">${esc(e.message)}</div><div class="dica">Classifique todos os casos acima para ver as combinações.</div>`;
    return;
  }
  const g = M.gerar_combinacoes, desat = new Set(M.combinacoes_desativadas || []);
  const expr = f => Object.entries(f).filter(([k, v]) => !k.startsWith('_') && v).map(([k, v]) => `${fmt(v, 2)}·${esc(k)}`).join(' + ');
  let h = '';
  // ---- automaticas
  if (g) {
    const lista = COMBOS.auto.filter(c => g === true || c.tipo !== 'ELU');
    const nAt = lista.filter(c => !desat.has(c.chave)).length;
    h += `<details class="combos" ${desat.size ? 'open' : ''}><summary>Combinações automáticas <span class="cont">(${nAt} ativas de ${lista.length})</span></summary>
      <div class="dica" style="margin:4px 6px">Desmarque as que não quer considerar. ${g === 'ELS' ? 'Só as de serviço (ELS) são automáticas neste modo.' : ''}</div>
      <div class="tab-combos"><table class="edit"><thead><tr><th style="width:24px"></th><th>nome</th><th>tipo</th><th>expressão</th></tr></thead><tbody>
      ${lista.map(c => `<tr class="${desat.has(c.chave) ? 'off' : ''}"><td><input type="checkbox" data-chave="${esc(c.chave)}" ${desat.has(c.chave) ? '' : 'checked'}></td>
        <td>${esc(c.nome)}</td><td>${esc(c.tipo)}</td><td class="expr">${expr(c.fatores)}</td></tr>`).join('')}
      </tbody></table></div>
      <div class="botoes-linha"><button class="btn" id="cb-todas">Ativar todas</button>${g === true ? '<button class="btn" id="cb-copiar-ed">Copiar para editar como minhas</button>' : ''}</div></details>`;
  }
  // ---- minhas (editor)
  if (g !== true) {
    const casosM = COMBOS.casos, minhas = Object.entries(M.combinacoes || {});
    const tiposOk = g === 'ELS' ? ['ELU'] : TIPOS_COMB;
    h += `<div class="combos-ed"><div class="dica" style="margin:6px 0">${g === 'ELS' ? 'Suas combinações <b>ELU</b> (as ELS são automáticas).' : 'Suas combinações (ELU e ELS).'}
      Fator em branco = caso não entra. Ex.: 1,25 no PP e 1,5 na SC.</div>
      <div class="tab-combos"><table class="edit"><thead><tr><th>nome</th><th>tipo</th>${casosM.map(c => `<th class="n" title="${esc(c)}">${esc(c)}</th>`).join('')}<th></th></tr></thead><tbody>
      ${minhas.map(([nome, f]) => {
        const tipo = f._tipo || (nome.toUpperCase().startsWith('ELS') ? 'ELS_rara' : 'ELU');
        return `<tr data-comb="${esc(nome)}"><td><input data-k="nome" value="${esc(nome)}" style="width:72px"></td>
          <td><select data-k="_tipo">${(tiposOk.includes(tipo) ? tiposOk : [tipo, ...tiposOk]).map(t => `<option ${t === tipo ? 'selected' : ''}>${t}</option>`).join('')}</select></td>
          ${casosM.map(c => `<td><input data-caso="${esc(c)}" value="${f[c] ? vUN(f[c]) : ''}" inputmode="decimal" style="width:46px"></td>`).join('')}
          <td><button class="del" title="Remover">×</button></td></tr>`; }).join('')}
      </tbody></table></div>
      <div class="botoes-linha"><button class="btn add" id="cb-nova">+ combinação</button><button class="btn" id="cb-copiar">Copiar as automáticas</button></div>
      ${minhas.length ? '' : '<div class="dica" style="color:var(--ruim)">Nenhuma combinação ainda: crie uma ou copie as automáticas, senão o cálculo não terá combinações ELU.</div>'}
      ${Object.values(M.combinacoes || {}).some(f => Object.keys(f).some(k => !k.startsWith('_') && !casosM.includes(k))) ? '<div class="dica" style="color:#8a5a00">Há fatores para casos que não existem mais no modelo (ignorados).</div>' : ''}</div>`;
  }
  // no modo "Sim" as combinações do usuário ficam escondidas mas continuam no modelo: mostrar e permitir apagar
  const nMinhas = Object.keys(M.combinacoes || {}).length;
  if (g === true && nMinhas) h += `<div class="aviso" style="margin-top:6px">O modelo também tem <b>${nMinhas} combinação(ões) suas</b>
    (${Object.keys(M.combinacoes).slice(0, 4).map(esc).join(', ')}${nMinhas > 4 ? '…' : ''}), que entram no cálculo junto com as automáticas.
    <button class="btn perigo" id="cb-apagar-minhas" style="margin-left:6px">Apagar as minhas combinações</button></div>`;
  el.innerHTML = h;
  if ($('#cb-apagar-minhas')) $('#cb-apagar-minhas').onclick = async () => {
    if (!await confirmar(`Apagar ${nMinhas} combinação(ões) suas? As automáticas continuam. (Ctrl+Z desfaz)`)) return;
    if (typeof salvarEstado === 'function') salvarEstado();
    M.combinacoes = {}; alterado(false); renderCombos(); status(`${nMinhas} combinação(ões) apagada(s).`);
  };
  // eventos - automaticas
  $$('[data-chave]', el).forEach(cb => cb.onchange = () => {
    const s = new Set(M.combinacoes_desativadas || []);
    if (cb.checked) s.delete(cb.dataset.chave); else s.add(cb.dataset.chave);
    M.combinacoes_desativadas = [...s]; if (!M.combinacoes_desativadas.length) delete M.combinacoes_desativadas;
    cb.closest('tr').classList.toggle('off', !cb.checked);
    const lista = $$('[data-chave]', el); $('.combos .cont', el).textContent = `(${lista.filter(x => x.checked).length} ativas de ${lista.length})`;
    alterado(false);
  });
  if ($('#cb-todas')) $('#cb-todas').onclick = () => { delete M.combinacoes_desativadas; alterado(false); renderCombos(); };
  const copiar = async (ativas, soELU) => {
    const novas = {};
    for (const c of COMBOS.auto) if ((!ativas || !desat.has(c.chave)) && (!soELU || c.tipo === 'ELU')) novas[c.nome] = {_tipo: c.tipo, ...c.fatores};
    if (Object.keys(M.combinacoes || {}).length && !await confirmar('Substituir as suas combinações atuais pelas automáticas?')) return false;
    M.combinacoes = novas; return true;
  };
  if ($('#cb-copiar-ed')) $('#cb-copiar-ed').onclick = async () => {
    if (!await copiar(true, false)) return;
    M.gerar_combinacoes = false; delete M.combinacoes_desativadas; renderAcoes(); alterado(false);
    status('Combinações copiadas — agora são suas e podem ser editadas');
  };
  // eventos - editor
  if ($('#cb-copiar')) $('#cb-copiar').onclick = async () => { if (await copiar(true, g === 'ELS')) { alterado(false); renderCombos(); } };
  if ($('#cb-nova')) $('#cb-nova').onclick = () => {
    M.combinacoes = M.combinacoes || {};
    let i = Object.keys(M.combinacoes).length + 1, nome; do nome = `MINHA${String(i++).padStart(2, '0')}`; while (M.combinacoes[nome]);
    M.combinacoes[nome] = {_tipo: 'ELU'}; alterado(false); renderCombos();
  };
  $$('tr[data-comb]', el).forEach(tr => {
    const nome = tr.dataset.comb;
    $('.del', tr).onclick = () => { delete M.combinacoes[nome]; alterado(false); renderCombos(); };
    $$('input,select', tr).forEach(inp => inp.onchange = () => {
      const f = M.combinacoes[nome];
      if (inp.dataset.k === 'nome') {
        const novo = inp.value.trim();
        if (!novo || (novo !== nome && M.combinacoes[novo])) { inp.value = nome; return status('Nome vazio ou repetido', 'erro'); }
        const ent = Object.entries(M.combinacoes).map(([k, v]) => k === nome ? [novo, v] : [k, v]);   // mantem a ordem
        M.combinacoes = Object.fromEntries(ent); tr.dataset.comb = novo;
        alterado(false); return renderCombos();
      }
      if (inp.dataset.k === '_tipo') f._tipo = inp.value;
      else if (inp.dataset.caso) { const v = inp.value.trim(); if (v === '' || num(v) === 0) delete f[inp.dataset.caso]; else f[inp.dataset.caso] = num(v); }
      alterado(false);
    });
  });
}

// ============================================================ tabelas
// correcao 14: valida(obj) -> texto do erro (ou null); a linha com erro fica marcada e é revalidada a cada edição
function tabela(cols, linhas, onChange, onDel, onSel, valida) {
  const linhasTr = [];
  const revalidar = () => { if (valida) for (const [tr, o] of linhasTr) { const e = valida(o); tr.classList.toggle('linha-erro', !!e); tr.title = e || ''; } };
  const t = document.createElement('table'); t.className = 'edit';
  t.innerHTML = '<thead><tr>' + cols.map(c => `<th style="width:${c.w || 'auto'}">${c.t}</th>`).join('') + '<th></th></tr></thead>';
  const tb = document.createElement('tbody');
  linhas.forEach((obj, i) => {
    const tr = document.createElement('tr');
    for (const c of cols) {
      const td = document.createElement('td');
      let el;
      if (c.opcoes) {
        el = document.createElement('select');
        for (const o of c.opcoes(obj)) { const op = document.createElement('option'); op.value = o; op.textContent = (c.rotulos && c.rotulos[o]) || o; el.appendChild(op); }
        el.value = c.get(obj);
      } else {
        el = document.createElement('input');
        if (c.lista) el.setAttribute('list', c.lista);
        el.value = c.get(obj);
      }
      if (c.ro) { el.readOnly = true; el.tabIndex = -1; el.classList.add('so-leitura'); el.title = 'Somente leitura'; }
      else if (c.escolha) {          // campo de barras: ao clicar, escolhe as barras no desenho (cad.js); Enter confirma
        el.classList.add('campo-escolha'); el.title = 'Clique aqui e depois clique/janela nas barras do desenho (ou digite 1,2,5). Enter confirma, Esc cancela.';
        el.addEventListener('focus', () => window.CAD && CAD.iniciarEscolha(el, obj, c.escolha));
      } else el.addEventListener('change', () => { c.set(obj, el.value); onChange(obj, c); revalidar(); });
      el.addEventListener('focus', () => onSel && onSel(obj));
      td.appendChild(el); tr.appendChild(td);
    }
    const td = document.createElement('td');
    const b = document.createElement('button'); b.className = 'del'; b.textContent = '✕'; b.title = 'Excluir';
    b.onclick = () => onDel(i); td.appendChild(b); tr.appendChild(td);
    tr.dataset.id = obj.id ?? '';
    linhasTr.push([tr, obj]);
    tb.appendChild(tr);
  });
  revalidar();
  t.appendChild(tb);
  const wrap = document.createElement('div'); wrap.className = 'tab-scroll'; wrap.appendChild(t);
  return wrap;
}
// validadores de referência (correcao 14)
const idsDe = l => new Set((l || []).map(o => o.id));
const refFalta = (ids, l, nome) => { const f = l.filter(i => !ids.has(i)); return f.length ? `${nome} inexistente: ${f.join(', ')}` : null; };
function validaBarra(o) {
  const ns = idsDe(M.nos);
  return refFalta(ns, [o.ni, o.nf], 'nó') || (o.ni === o.nf ? 'nó inicial igual ao final' : null) || (!o.secao ? 'sem perfil' : null);
}
const validaCargaBarra = o => refFalta(idsDe(M.barras), Array.isArray(o.barra) ? o.barra : [o.barra], 'barra');
const validaCargaNo = o => refFalta(idsDe(M.nos), [o.no], 'nó');
const validaMovel = o => (o.barras || []).length ? refFalta(idsDe(M.barras), o.barras, 'barra') : 'sem barras do caminho';
// excluir nó pela tabela: confirma e remove o que depende dele (barras, cargas, painéis) — mesma rotina do desenho
async function excluirNoTabela(nid) {
  const nb = M.barras.filter(b => b.ni === nid || b.nf === nid).length;
  const nc = M.cargas_nodais.filter(c => c.no === nid).length;
  const np = (M.paineis || []).filter(p => (p.nos || []).includes(nid)).length;
  const dep = [nb && `${nb} barra(s) ligada(s) e suas cargas`, nc && `${nc} carga(s) nodal(is)`, np && `referência em ${np} painel(is)`].filter(Boolean);
  if (!await confirmar(`Excluir o nó ${nid}?` + (dep.length ? `\nTambém serão removidos: ${dep.join('; ')}.` : '') + '\n(Ctrl+Z desfaz)')) return;
  if (window.CAD && CAD.excluirNos) CAD.excluirNos([nid]);
  else { M.nos = M.nos.filter(n => n.id !== nid); renderNos(); alterado(); }
}
function botaoAdd(txt, fn) { const b = document.createElement('button'); b.className = 'btn add'; b.textContent = txt; b.onclick = fn; return b; }

function renderNos() {
  const cols = [
    {t: 'id', w: '38px', ro: true, get: o => o.id},
    ...['x', 'y', 'z'].map(k => ({t: `${k} <span class="un">${UN.l}</span>`, get: o => vUN(UN.L(o[k])), set: (o, v) => o[k] = UN.iL(num(v))})),
    {t: 'apoio', w: '96px', opcoes: o => apoioNome(o.apoio) === 'personalizado' ? ['personalizado', ...Object.keys(APOIOS)] : Object.keys(APOIOS),
      get: o => apoioNome(o.apoio), set: (o, v) => { if (v !== 'personalizado') o.apoio = v; }},
  ];
  const el = $('#tab-nos'); el.innerHTML = '';
  el.appendChild(tabela(cols, M.nos, () => alterado(), i => excluirNoTabela(M.nos[i].id),
    o => selecionar({tipo: 'no', id: o.id}, false)));
  el.appendChild(botaoAdd('+ nó', () => { const u = M.nos[M.nos.length - 1] || {x: 0, y: 0, z: 0};
    M.nos.push({id: proxId(M.nos), x: u.x + 1, y: u.y, z: u.z}); renderNos(); alterado(); }));
  filtrarTabelas();
}
function renderBarras() {
  const cols = [
    {t: 'id', w: '34px', ro: true, get: o => o.id},
    {t: 'ni', w: '34px', get: o => o.ni, set: (o, v) => o.ni = parseInt(v)},
    {t: 'nf', w: '34px', get: o => o.nf, set: (o, v) => o.nf = parseInt(v)},
    {t: 'perfil', w: '150px', lista: 'lista-perfis', get: o => o.secao, set: (o, v) => o.secao = v.trim()},
    {t: 'camada', w: '86px', opcoes: () => camadas().map(c => c.nome), get: o => camadaDe(o),
      set: (o, v) => { if (v === CAMADA_PADRAO) delete o.camada; else o.camada = v; renderCamadas(); }},
    {t: 'β°', w: '36px', get: o => o.beta || 0, set: (o, v) => o.beta = num(v)},
    {t: 'rót. i', w: '58px', rotulos: ROT_LIB, opcoes: o => libNome(o.lib_i) === 'personalizado' ? ['personalizado', 'nenhuma', 'rotula'] : ['nenhuma', 'rotula'],
      get: o => libNome(o.lib_i), set: (o, v) => { if (v !== 'personalizado') o.lib_i = v; }},
    {t: 'rót. f', w: '58px', rotulos: ROT_LIB, opcoes: o => libNome(o.lib_f) === 'personalizado' ? ['personalizado', 'nenhuma', 'rotula'] : ['nenhuma', 'rotula'],
      get: o => libNome(o.lib_f), set: (o, v) => { if (v !== 'personalizado') o.lib_f = v; }},
  ];
  const el = $('#tab-barras'); el.innerHTML = '';
  el.appendChild(tabela(cols, M.barras, () => alterado(), i => { M.barras.splice(i, 1); renderBarras(); alterado(); },
    o => selecionar({tipo: 'barra', id: o.id}, false), validaBarra));
  el.appendChild(botaoAdd('+ barra', () => { const u = M.barras[M.barras.length - 1];
    M.barras.push({id: proxId(M.barras), ni: M.nos[0]?.id || 1, nf: M.nos[1]?.id || 2, secao: u ? u.secao : 'Ue 200 x 75 x 25 x 2.65'});
    renderBarras(); alterado(); }));
  filtrarTabelas();
}
// caso das cargas novas: o "caso exibido", se for um caso comum; senão o primeiro caso que não é o PP
function casoNovo() {
  const v = $('#caso-cargas')?.value;
  if (v && v !== '__todos__' && v !== M.peso_proprio && !VENTO_G.casos.includes(v)) return v;
  return casos().find(c => c !== M.peso_proprio) || 'SC';
}
function abrirCargas(det) {             // mostra a sub-aba Cargas e abre a seção pedida
  abrirAba('esq', 'modelo'); abrirSubaba('cargas');
  const d = det && $(det); if (d) d.open = true;
}
function novaCargaBarra() {            // nova linha já entra escolhendo as barras no desenho
  abrirCargas('#det-cb');
  const pre = window.CAD ? [...CAD.selB] : [];
  M.cargas_barras.push({caso: casoNovo(), barra: pre.length === 1 ? pre[0] : pre, q: [0, 0, UN.iQ(-1)]});
  renderCargas(); alterado(); focarCampoBarra('#tab-cb', M.cargas_barras.length - 1);
}
function novaForca() {
  abrirCargas('#det-cp');
  const pre = window.CAD && CAD.selB.size === 1 ? [...CAD.selB][0] : null;
  (M.cargas_pontuais = M.cargas_pontuais || []).push({caso: casoNovo(), barra: pre, a: 0, F: [0, 0, UN.iF(-1)]});
  renderCargas(); alterado(); focarCampoBarra('#tab-cp', M.cargas_pontuais.length - 1);
}
function novaCargaNodal() {
  abrirCargas('#det-cn');
  const pre = window.CAD && CAD.selN.size === 1 ? [...CAD.selN][0] : (M.nos[0]?.id || 1);
  M.cargas_nodais.push({caso: casoNovo(), no: pre, Fz: -1}); renderCargas(); alterado();
  setTimeout(() => { const tr = $$('#tab-cn tbody tr').at(-1); if (tr) { tr.scrollIntoView({block: 'nearest'}); tr.querySelectorAll('input')[1]?.focus(); } }, 0);
}
// texto de ajuda recolhido atrás de um botão "? ajuda"
function ajudaRecolhida(el) {
  const w = document.createElement('div'); w.className = 'ajuda-rec';
  const b = document.createElement('button'); b.className = 'ajuda-btn'; b.type = 'button'; b.textContent = '? ajuda'; b.title = 'Mostrar/ocultar a explicação';
  el.hidden = true; b.onclick = () => { el.hidden = !el.hidden; b.classList.toggle('on', !el.hidden); };
  w.append(b, el); return w;
}
// ---------------------------------------------------------------- sub-abas do painel Modelo
function abrirSubaba(nome) {
  if (!$(`.sub[data-sub="${nome}"]`)) nome = 'barras';
  $$('.sub[data-sub]').forEach(s => s.hidden = s.dataset.sub !== nome);
  $$('.subabas [data-sub]').forEach(b => { const on = b.dataset.sub === nome; b.classList.toggle('ativa', on); b.setAttribute('aria-selected', on); });
  try { localStorage.setItem('cm_subaba', nome); } catch (e) {}
  marcarEtapa();
}
// ---------------------------------------------------------------- resumo das cargas e cargas automáticas
function barrasDoVento() {
  const b = (M.vento && M.vento.barras) || {}; const s = new Set();
  for (const v of Object.values(b)) for (const i of (Array.isArray(v) ? v : [v])) if (i != null) s.add(i);
  return [...s].sort((a, c) => a - c);
}
function renderResumoCargas() {
  const el = $('#cargas-resumo'); if (!el || !M) return;
  const por = {};
  const soma = c => { if (c) por[c] = (por[c] || 0) + 1; };
  for (const c of [...M.cargas_barras, ...M.cargas_nodais, ...(M.cargas_pontuais || [])]) soma(c.caso);
  for (const c of M.cargas_moveis || []) soma(c.nome || 'móvel');
  const pain = M.paineis || [];
  for (const p of pain) for (const c of p.cargas || []) if (+c.valor) soma(c.caso);
  const cor = c => /^V/.test(c) ? 'vento' : (c === 'SC' ? 'sc' : 'outro');
  const vb = barrasDoVento();
  let h = '<div class="por-caso"><span class="dica">Por caso:</span>' +
    (Object.keys(por).length ? Object.entries(por).map(([c, n]) => `<button class="chip ${cor(c)}" data-caso="${esc(c)}" title="Mostrar só o caso ${esc(c)}">${esc(c)} · ${n}</button>`).join('') : '<span class="dica">nenhuma carga lançada</span>') +
    (M.vento ? '<span class="chip vento">Vento · auto</span>' : '') + (M.peso_proprio ? `<span class="chip pp">${esc(M.peso_proprio)} · auto</span>` : '') + '</div>';
  const autos = [];
  if (M.vento) autos.push(`<div class="auto-linha"><span class="bola" style="background:#0e9384"></span><span class="flex1"><b>Vento NBR 6123</b> — ligado${vb.length ? ', barras ' + vb.join(', ') : ''}</span>
    <button class="mini" data-auto="vento-ver">ver setas</button><button class="mini perigo-txt" data-auto="vento-off">desligar</button></div>`);
  if (M.peso_proprio) autos.push(`<div class="auto-linha"><span class="bola" style="background:#667085"></span><span class="flex1"><b>Peso próprio (${esc(M.peso_proprio)})</b> — pelo perfil de cada barra</span>
    <button class="mini perigo-txt" data-auto="pp-off">desligar</button></div>`);
  if (pain.length) autos.push(`<div class="auto-linha"><span class="bola" style="background:#7a5af8"></span><span class="flex1"><b>Painéis de carga</b> — ${pain.length} painel(is), carga por m²</span>
    <button class="mini" data-auto="pain-ver">ver</button></div>`);
  h += autos.length ? `<div class="autos"><div class="tit">Também entram no cálculo (automáticas)</div>${autos.join('')}</div>`
    : `<div class="autos nenhuma"><div class="tit">Cargas automáticas</div><div class="auto-linha"><span class="flex1 dica">Nenhuma: só entram no cálculo as cargas das tabelas abaixo.</span>
       <button class="mini" data-auto="pp-on">ligar peso próprio</button></div></div>`;
  el.innerHTML = h;
  $$('[data-caso]', el).forEach(b => b.onclick = () => { const s = $('#caso-cargas'); if ([...s.options].some(o => o.value === b.dataset.caso)) { s.value = b.dataset.caso; $('#ver-cargas').checked = true; desenhar(); } });
  $$('[data-auto]', el).forEach(b => b.onclick = () => acaoAuto(b.dataset.auto));
}
async function acaoAuto(a) {
  if (a === 'vento-ver') { abrirCargas(); return verSetasVento(); }
  if (a === 'pain-ver') { abrirAba('esq', 'modelo'); return abrirSubaba('paineis'); }
  if (a === 'vento-off') {
    if (!await confirmar('Desligar o vento NBR 6123? Os dados do vento deste modelo saem do cálculo (Ctrl+Z desfaz; pode religar na aba Ações).')) return;
    if (typeof salvarEstado === 'function') salvarEstado();
    delete M.vento; renderAcoes(); alterado(); status('Vento desligado — não entra mais no cálculo.'); return;
  }
  if (a === 'pp-off' || a === 'pp-on') {
    if (typeof salvarEstado === 'function') salvarEstado();
    M.peso_proprio = a === 'pp-on' ? 'PP' : null; renderAcoes(); alterado();
    status(a === 'pp-on' ? 'Peso próprio ligado (caso PP).' : 'Peso próprio desligado — não entra mais no cálculo.');
  }
}
function atualizarSelos() {
  if (!M) return;
  const sv = $('#selo-vento'), sp = $('#selo-pp'), sn = $('#selo-pain');
  if (sv) sv.hidden = !M.vento;
  if (sp) { sp.hidden = !M.peso_proprio; sp.textContent = `${M.peso_proprio || 'PP'} ON`; }
  if (sn) { const n = (M.paineis || []).length; sn.hidden = !n; sn.textContent = `PAINÉIS ${n}`; }
}
// ---------------------------------------------------------------- etapas no topo
function marcarEtapa(ativa) {
  if (!M || !$('#etapas')) return;
  const sub = $('.subabas .ativa')?.dataset.sub, dirAberto = !$('#direita').classList.contains('recolhido');
  const abaDir = $('#direita .painel.ativo')?.dataset.painel, abaEsq = $('#esquerda .painel.ativo')?.dataset.painel;
  if (!ativa) {
    if (dirAberto && abaDir === 'relatorio') ativa = 'relatorio';
    else if (dirAberto && abaDir === 'resultados') ativa = 'resultados';
    else if (abaEsq === 'acoes' || sub === 'cargas' || sub === 'paineis') ativa = 'cargas';
    else ativa = 'geometria';
  }
  const temCarga = M.cargas_barras.length + M.cargas_nodais.length + (M.cargas_pontuais || []).length + (M.paineis || []).length > 0 || !!M.vento;
  const feito = {geometria: M.barras.length > 0, cargas: temCarga, calcular: !!RES && !DESATUALIZADO};
  $$('#etapas [data-etapa]').forEach(b => { b.classList.toggle('ativa', b.dataset.etapa === ativa); b.classList.toggle('feito', !!feito[b.dataset.etapa] && b.dataset.etapa !== ativa); });
}
async function irEtapa(e) {
  const modoModelo = () => { if ($('#modo').value !== 'modelo') { $('#modo').value = 'modelo'; atualizarBarraVista(); } };
  if (e === 'geometria') { abrirAba('esq', 'modelo'); abrirSubaba('barras'); modoModelo(); desenhar(); }
  else if (e === 'cargas') { abrirCargas(); $('#ver-cargas').checked = true; modoModelo(); desenhar(); }
  else if (e === 'calcular') { await calcular(); }
  else if (e === 'resultados') { if (!RES || DESATUALIZADO) await calcular(); abrirAba('dir', 'resultados'); }
  else if (e === 'relatorio') { if (!RES || DESATUALIZADO) await calcular(); abrirAba('dir', 'relatorio'); }
  marcarEtapa(e === 'calcular' ? undefined : e);
}
function focarCampoBarra(tab, i) {     // foca o campo barra(s) da linha i (inicia a escolha no desenho)
  setTimeout(() => { const el = $$(`${tab} tbody tr`)[i]?.querySelector('input.campo-escolha'); if (el) { el.scrollIntoView({block: 'nearest'}); el.focus(); } }, 0);
}
function renderCargas() {
  const cb = [
    {t: 'caso', w: '74px', lista: 'lista-casos', get: o => o.caso, set: (o, v) => o.caso = v.trim()},
    {t: 'barra(s)', w: '60px', get: o => Array.isArray(o.barra) ? o.barra.join(',') : (o.barra ?? ''), escolha: {multi: true, lista: 'cargas_barras'},
      set: (o, v) => { const l = v.split(/[,; ]+/).filter(Boolean).map(Number); o.barra = l.length === 1 ? l[0] : l; }},
    ...[0, 1, 2].map(i => ({t: `q${'xyz'[i]} <span class="un">${UN.q}</span>`, get: o => vUN(UN.Q(o.q[i])), set: (o, v) => o.q[i] = UN.iQ(num(v))})),
    {t: 'sist.', w: '62px', opcoes: () => ['global', 'local'], get: o => o.sistema || 'global', set: (o, v) => o.sistema = v},
    {t: `de a <span class="un">${UN.l}</span>`, w: '48px', get: o => o.a === undefined ? '' : vUN(UN.L(o.a)),
      set: (o, v) => { if (String(v).trim() === '') delete o.a; else o.a = UN.iL(num(v)); }},
    {t: `até b <span class="un">${UN.l}</span>`, w: '48px', get: o => o.b === undefined ? '' : vUN(UN.L(o.b)),
      set: (o, v) => { if (String(v).trim() === '') delete o.b; else o.b = UN.iL(num(v)); }},
  ];
  let el = $('#tab-cb'); el.innerHTML = '';
  el.appendChild(tabela(cb, M.cargas_barras, () => alterado(), i => { M.cargas_barras.splice(i, 1); renderCargas(); alterado(); }, null, validaCargaBarra));
  el.appendChild(botaoAdd('+ carga distribuída', novaCargaBarra));
  if (M.cargas_barras.length) {    // apagar em lote (todas ou de um caso); Ctrl+Z desfaz
    const cs = [...new Set(M.cargas_barras.map(c => c.caso))];
    const d = document.createElement('div'); d.className = 'campo-linha'; d.style.margin = '0 6px 6px';
    d.innerHTML = `<select id="cb-apagar-caso"><option value="__todos__">todas as cargas em barras (${M.cargas_barras.length})</option>` +
      cs.map(c => `<option value="${esc(c)}">caso ${esc(c)} (${M.cargas_barras.filter(x => x.caso === c).length})</option>`).join('') +
      `</select><button class="btn perigo" id="cb-apagar">Apagar</button>`;
    el.appendChild(d);
    $('#cb-apagar', d).onclick = async () => {
      const caso = $('#cb-apagar-caso', d).value, alvo = M.cargas_barras.filter(c => caso === '__todos__' || c.caso === caso);
      if (!alvo.length || !await confirmar(`Apagar ${alvo.length} carga(s) em barras${caso === '__todos__' ? '' : ' do caso ' + caso}? (Ctrl+Z desfaz)`)) return;
      if (typeof salvarEstado === 'function') salvarEstado();
      M.cargas_barras = M.cargas_barras.filter(c => !(caso === '__todos__' || c.caso === caso));
      renderCargas(); atualizarContadores(); atualizarCasosCargas(); alterado();
      status(`${alvo.length} carga(s) em barras apagada(s).`);
    };
  }
  const p = document.createElement('div'); p.className = 'dica'; p.style.margin = '0 6px 6px';
  p.textContent = `Campo "barra(s)": clique nele e depois clique (ou faça janela) nas barras do desenho — Shift remove, Enter confirma, Esc cancela; também aceita digitar 1,2,5. ${UN.q} por comprimento real. Global: z para cima (gravidade = qz negativo). "de a / até b": trecho carregado medido do nó inicial (vazio = barra inteira). Carga variável (qi→qf): editar no JSON (em kN/m).`;
  el.appendChild(ajudaRecolhida(p));
  const cn = [
    {t: 'caso', w: '74px', lista: 'lista-casos', get: o => o.caso, set: (o, v) => o.caso = v.trim()},
    {t: 'nó', w: '36px', get: o => o.no, set: (o, v) => o.no = parseInt(v)},
    ...['Fx', 'Fy', 'Fz', 'Mx', 'My', 'Mz'].map(k => ({t: `${k} <span class="un">${UN.rE(k)}</span>`,
      get: o => vUN(UN.E(k, o[k] || 0)), set: (o, v) => o[k] = num(v) / UN.E(k, 1)})),
  ];
  el = $('#tab-cn'); el.innerHTML = '';
  el.appendChild(tabela(cn, M.cargas_nodais, () => alterado(), i => { M.cargas_nodais.splice(i, 1); renderCargas(); alterado(); }, null, validaCargaNo));
  el.appendChild(botaoAdd('+ carga nodal', novaCargaNodal));
  // forças concentradas no interior das barras
  M.cargas_pontuais = M.cargas_pontuais || [];
  const cp = [
    {t: 'caso', w: '74px', lista: 'lista-casos', get: o => o.caso, set: (o, v) => o.caso = v.trim()},
    {t: 'barra', w: '44px', get: o => o.barra ?? '', escolha: {multi: false, lista: 'cargas_pontuais'}, set: (o, v) => o.barra = parseInt(v)},
    {t: `a <span class="un">${UN.l}</span>`, w: '48px', get: o => vUN(UN.L(o.a || 0)), set: (o, v) => o.a = UN.iL(num(v))},
    ...[0, 1, 2].map(i => ({t: `F${'xyz'[i]} <span class="un">${UN.f}</span>`, get: o => vUN(UN.F(o.F[i])), set: (o, v) => o.F[i] = UN.iF(num(v))})),
    {t: 'sist.', w: '62px', opcoes: () => ['global', 'local'], get: o => o.sistema || 'global', set: (o, v) => o.sistema = v},
  ];
  el = $('#tab-cp');
  if (el) {
    el.innerHTML = '';
    el.appendChild(tabela(cp, M.cargas_pontuais, () => alterado(), i => { M.cargas_pontuais.splice(i, 1); renderCargas(); alterado(); }, null, o => refFalta(idsDe(M.barras), [o.barra], 'barra')));
    el.appendChild(botaoAdd('+ força concentrada', novaForca));
    const d = document.createElement('div'); d.className = 'dica'; d.style.margin = '0 6px 6px';
    d.textContent = 'a = distância do nó inicial da barra até a força. Campo "barra": clique nele e depois clique a barra no desenho.'; el.appendChild(ajudaRecolhida(d));
  }
  renderMoveis();
}
// ---------------------------------------------------------------- cargas móveis (trem-tipo)
function renderMoveis() {
  const el = $('#tab-cm'); if (!el) return;
  M.cargas_moveis = M.cargas_moveis || [];
  const txtRodas = o => (o.cargas || []).map(r => `${vUN(UN.L(r.d || 0))}:${vUN(UN.F(-(r.F || [0, 0, 0])[2]))}`).join('; ');
  const lerRodas = v => String(v).split(/;/).map(t => t.trim()).filter(Boolean).map(t => {
    const [d, f] = t.split(':').map(x => num(x)); return {d: UN.iL(d), F: [0, 0, -UN.iF(f)]}; });
  const cols = [
    {t: 'nome', w: '50px', get: o => o.nome || '', set: (o, v) => o.nome = v.trim()},
    {t: 'barras do caminho', w: '110px', get: o => (o.barras || []).join(','), set: (o, v) => o.barras = v.split(/[,; ]+/).filter(Boolean).map(Number)},
    {t: `rodas d:F <span class="un">${UN.l}:${UN.f}↓</span>`, w: '130px', get: txtRodas, set: (o, v) => o.cargas = lerRodas(v)},
    {t: `passo <span class="un">${UN.l}</span>`, w: '44px', get: o => o.passo ? vUN(UN.L(o.passo)) : '', set: (o, v) => { if (String(v).trim()) o.passo = UN.iL(num(v)); else delete o.passo; }},
    {t: 'categoria', w: '110px', opcoes: () => CAT_VAR, get: o => (o.acao || {}).categoria || 'viga_rolamento',
      set: (o, v) => o.acao = {natureza: 'variavel', categoria: v}},
  ];
  el.innerHTML = '';
  el.appendChild(tabela(cols, M.cargas_moveis, () => alterado(), i => { M.cargas_moveis.splice(i, 1); renderMoveis(); alterado(); }, null, validaMovel));
  el.appendChild(botaoAdd('+ carga móvel', () => {
    M.cargas_moveis.push({nome: 'PR' + (M.cargas_moveis.length + 1), barras: SEL && SEL.tipo === 'barra' ? [SEL.id] : [M.barras[0]?.id || 1],
      cargas: [{d: 0, F: [0, 0, -50]}, {d: 3, F: [0, 0, -50]}], acao: {natureza: 'variavel', categoria: 'viga_rolamento'}});
    renderMoveis(); alterado(); }));
  const d = document.createElement('div'); d.className = 'dica'; d.style.margin = '0 6px 6px';
  d.textContent = 'Rodas: "distância à 1ª roda : força para baixo", separadas por ";" (ex.: 0:50; 3,2:50). O trem percorre as barras ' +
    'na ordem (caminho contínuo); cada posição vira um caso "nome@posição" do mesmo grupo (as combinações pegam uma posição por vez). ' +
    'Trem não simétrico percorre também no sentido contrário.';
  el.appendChild(d);
}
function atualizarContadores() {
  $('#cont-nos').textContent = `(${M.nos.length})`; $('#cont-barras').textContent = `(${M.barras.length})`;
  $('#cont-cb').textContent = `(${M.cargas_barras.length})`; $('#cont-cn').textContent = `(${M.cargas_nodais.length})`;
  if ($('#cont-cp')) $('#cont-cp').textContent = `(${(M.cargas_pontuais || []).length})`;
  if ($('#cont-cm')) $('#cont-cm').textContent = `(${(M.cargas_moveis || []).length})`;
  $('#lista-casos').innerHTML = casos().map(c => `<option value="${esc(c)}">`).join('');
  const nCarg = M.cargas_barras.length + M.cargas_nodais.length + (M.cargas_pontuais || []).length + (M.cargas_moveis || []).length;
  const sc = (id, n) => { const e = $(id); if (e) e.textContent = n; };
  sc('#sub-cont-nos', M.nos.length); sc('#sub-cont-barras', M.barras.length); sc('#sub-cont-cargas', nCarg); sc('#sub-cont-paineis', (M.paineis || []).length);
  renderResumoCargas(); atualizarSelos(); marcarEtapa();
}
function atualizarCasosCargas() {
  const s = $('#caso-cargas'), atual = s.value;
  s.innerHTML = '<option value="__todos__">todos os casos</option>' + casos().filter(c => c !== M.peso_proprio)
    .map(c => `<option>${esc(c)}</option>`).join('') +
    (VENTO_G.casos.length ? `<optgroup label="Vento NBR 6123 (gerados no cálculo)">` +
      VENTO_G.casos.map(c => `<option value="${esc(c)}">${esc(c)}</option>`).join('') + '</optgroup>' : '');
  if ([...s.options].some(o => o.value === atual)) s.value = atual;
}

// ---------------------------------------------------------- cargas de vento geradas (só para desenhar)
// Os casos de vento são refeitos pelo servidor a cada cálculo a partir de M.vento (não ficam em cargas_barras).
// Aqui pedimos as mesmas cargas ao servidor para desenhar as setas do caso escolhido em "caso exibido".
const VENTO_G = {casos: [], cb: [], cn: [], seq: 0, tm: null, erro: null};
function agendarVentoG() {
  clearTimeout(VENTO_G.tm);
  if (!M || !M.vento) { if (VENTO_G.casos.length) { VENTO_G.casos = []; VENTO_G.cb = []; VENTO_G.cn = []; atualizarCasosCargas(); } return; }
  VENTO_G.tm = setTimeout(atualizarVentoG, 400);
}
async function atualizarVentoG() {
  if (!M || !M.vento) return;
  const seq = ++VENTO_G.seq;
  try {
    const r = await api('/api/cargas_vento', {modelo: M});
    if (seq !== VENTO_G.seq) return;
    VENTO_G.casos = r.casos || []; VENTO_G.cb = r.cargas_barras || []; VENTO_G.cn = r.cargas_nodais || []; VENTO_G.erro = null;
  } catch (e) {
    if (seq !== VENTO_G.seq) return;
    VENTO_G.casos = []; VENTO_G.cb = []; VENTO_G.cn = [];
    VENTO_G.erro = /404|n[aã]o encontrad/i.test(e.message) ? 'Feche e abra o abrir_interface.bat para ver as setas de vento (servidor antigo).' : e.message;
  }
  atualizarCasosCargas(); desenhar();
}
// memoria de calculo do vento (texto gerado pelo servidor, mesmo do relatorio), para conferencia
async function abrirMemoriaVento() {
  if (!M || !M.vento) return status('Vento não configurado.', 'erro');
  let r;
  try { r = await api('/api/cargas_vento', {modelo: M}); }
  catch (e) { return status(e.message, 'erro'); }
  // servidor antigo (sem 'memoria' no /api/cargas_vento): usa a do ultimo calculo, se houver
  if ((!r.memoria || !r.memoria.length) && typeof RES !== 'undefined' && RES && RES.relatorio && RES.relatorio.vento_texto)
    r.memoria = RES.relatorio.vento_texto;
  if (!r.memoria || !r.memoria.length)
    return status('Memória indisponível: feche e abra o abrir_interface.bat (servidor antigo).', 'erro');
  const txt = r.memoria.join('\n');
  const dados = r.memoria_dados || (RES && RES.relatorio && RES.relatorio.vento_dados) || null;
  const ilustrada = dados && dados.entrada && typeof memoriaVentoHTML === 'function' ? memoriaVentoHTML(dados) : '';
  const nomeArq = ext => ((M.nome || (typeof ARQ !== 'undefined' && ARQ ? ARQ.replace(/\.json$/, '').split('/').pop() : 'modelo')) + '_memoria_vento.' + ext).replace(/[\\/:*?"<>|]/g, '_');
  const pagina = () => `<!doctype html><html lang="pt-br"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Memória de cálculo — vento</title>
<style>body{margin:0;padding:20px;background:#fff;font-family:"Segoe UI",system-ui,Arial,sans-serif}.pg{max-width:1100px;margin:0 auto}.ba{margin-bottom:10px}.ba button{font:inherit;padding:6px 12px;border:1px solid #c3c2b7;border-radius:6px;background:#fff;cursor:pointer}
h1{font-size:18px;margin:0 0 4px}@media print{.ba{display:none}body{padding:0}}</style></head><body><div class="pg"><div class="ba"><button onclick="print()">Imprimir / salvar PDF</button></div>
<h1>Memória de cálculo — vento (NBR 6123:2023)</h1>${ilustrada}</div></body></html>`;
  modal('Memória de cálculo — vento (NBR 6123:2023)', `<div style="display:flex;gap:6px;margin-bottom:8px;flex-wrap:wrap;align-items:center">
      ${ilustrada ? '<button class="btn mini primario" id="mv-v-ilu">Ilustrada</button><button class="btn mini" id="mv-v-txt">Texto</button><span style="width:10px"></span><button class="btn mini" id="mv-pdf">Abrir para imprimir / PDF</button><button class="btn mini" id="mv-html">Baixar .html</button>' : ''}
      <button class="btn mini" id="mv-copiar">Copiar texto</button><button class="btn mini" id="mv-baixar">Baixar .txt</button>
      <span class="dica">kN e m · (+) pressão, (−) sucção</span></div>
    ${ilustrada ? `<div id="mv-ilu" style="max-height:74vh;overflow:auto;padding-right:6px">${ilustrada}</div>` : ''}
    <pre id="mv-txt" class="calc-mem" style="max-height:74vh;font-size:11px;white-space:pre${ilustrada ? ';display:none' : ''}">${esc(txt)}</pre>`, null);
  $('#modal .caixa').classList.add('larga');
  if (ilustrada) {
    const ver = ilu => { $('#mv-ilu').style.display = ilu ? '' : 'none'; $('#mv-txt').style.display = ilu ? 'none' : ''; $('#mv-v-ilu').classList.toggle('primario', ilu); $('#mv-v-txt').classList.toggle('primario', !ilu); };
    $('#mv-v-ilu').onclick = () => ver(true); $('#mv-v-txt').onclick = () => ver(false);
    $('#mv-html').onclick = () => baixar(nomeArq('html'), pagina(), 'text/html');
    $('#mv-pdf').onclick = async () => {
      if (window.pywebview) { await api('/api/relatorio_temp', {html: pagina()}); window.open(location.origin + '/relatorio_temp', '_blank'); return status('Memória aberta no navegador padrão'); }
      const w = window.open('', '_blank'); if (!w) return status('O navegador bloqueou a janela — permita pop-ups para 127.0.0.1', 'erro');
      w.document.open(); w.document.write(pagina()); w.document.close();
    };
  }
  $('#mv-copiar').onclick = async () => { try { await navigator.clipboard.writeText(txt); status('Memória do vento copiada'); } catch (e) { status('Não foi possível copiar: ' + e.message, 'erro'); } };
  $('#mv-baixar').onclick = () => baixar(nomeArq('txt'), txt);
}
function verSetasVento() {
  if (VENTO_G.erro) return status(VENTO_G.erro, 'erro');
  if (!VENTO_G.casos.length) return status('Nenhum caso de vento gerado. Configure o vento (Assistente de vento…).', 'erro');
  const s = $('#caso-cargas');
  if (!VENTO_G.casos.includes(s.value)) s.value = VENTO_G.casos[0];
  $('#ver-cargas').checked = true;
  if ($('#modo').value !== 'modelo') { $('#modo').value = 'modelo'; if (typeof atualizarBarraVista === 'function') atualizarBarraVista(); }
  desenhar();
  status(`Cargas de vento do caso ${s.value} — troque o caso em "Caso exibido", acima do desenho (${VENTO_G.casos.length} casos de vento).`);
}

// ---------------------------------------------------------- acoes / vento / analise
function renderAcoes() {
  const el = $('#form-acoes');
  const cs = casos();
  let h = '<h4>Classificação dos casos (NBR 8681 / 8800)</h4>';
  h += '<table class="edit"><thead><tr><th>caso</th><th>natureza</th><th>categoria</th><th>grupo</th></tr></thead><tbody>';
  for (const c of cs) {
    const a = M.acoes[c] || (c === M.peso_proprio ? {natureza: 'permanente', categoria: 'metalica'} : {natureza: 'variavel', categoria: 'uso_comercial'});
    const cats = a.natureza === 'permanente' ? CAT_PERM : CAT_VAR;
    h += `<tr data-caso="${esc(c)}"><td>${esc(c)}</td>
      <td><select data-k="natureza"><option ${a.natureza === 'permanente' ? 'selected' : ''}>permanente</option><option ${a.natureza === 'variavel' ? 'selected' : ''}>variavel</option></select></td>
      <td><select data-k="categoria">${cats.map(k => `<option ${k === a.categoria ? 'selected' : ''}>${k}</option>`).join('')}</select></td>
      <td><input data-k="grupo" value="${esc(a.grupo || '')}" placeholder="—"></td></tr>`;
  }
  h += '</tbody></table>';
  if (M.vento) h += '<div class="dica" style="margin:4px 0">Casos de vento são gerados automaticamente a partir dos dados de vento abaixo.</div>';
  const g = M.gerar_combinacoes;
  h += `<h4>Combinações</h4><div class="form">
    <label class="larga">Gerar automaticamente<select id="ac-gerar">
      <option value="true" ${g === true ? 'selected' : ''}>Sim — ELU e ELS (NBR 8681)</option>
      <option value="ELS" ${g === 'ELS' ? 'selected' : ''}>ELU minhas + ELS automáticas</option>
      <option value="false" ${!g ? 'selected' : ''}>Não — só as minhas combinações</option></select></label></div>
    <div id="ac-combos"><div class="dica">carregando combinações…</div></div>`;
  h += `<h4>Material e peso próprio</h4><div class="form">
    <label>Aço padrão<select id="ac-aco">${Object.entries(ACOS).map(([k, v]) => `<option value="${esc(k)}" ${k === M.material_padrao ? 'selected' : ''}>${esc(k)} (fy ${v[0]})</option>`).join('')}</select></label>
    <label>Peso próprio automático<select id="ac-pp"><option value="PP" ${M.peso_proprio ? 'selected' : ''}>sim (caso PP)</option><option value="" ${!M.peso_proprio ? 'selected' : ''}>não</option></select></label></div>`;
  const an = M.analise || {};
  h += `<h4>Análise</h4><div class="form">
    <label>2ª ordem (P-Delta)<select id="ac-2a"><option value="1" ${an.segunda_ordem !== false ? 'selected' : ''}>sim</option><option value="0" ${an.segunda_ordem === false ? 'selected' : ''}>não</option></select></label>
    <label>Imperfeições (nocionais)<select id="ac-imp"><option value="1" ${an.imperfeicoes !== false ? 'selected' : ''}>sim</option><option value="0" ${an.imperfeicoes === false ? 'selected' : ''}>não</option></select></label>
    <label>Rigidez reduzida<select id="ac-red"><option value="auto" ${(an.reducao_rigidez ?? 'auto') === 'auto' ? 'selected' : ''}>automática (B2)</option><option value="0.8" ${an.reducao_rigidez == 0.8 ? 'selected' : ''}>80% sempre</option><option value="1" ${an.reducao_rigidez == 1 ? 'selected' : ''}>100% sempre</option></select></label></div>`;
  const v = M.vento;
  h += `<h4 style="display:flex;justify-content:space-between;align-items:center;gap:8px"><label style="display:flex;gap:6px;align-items:center"><input type="checkbox" id="vt-on" ${v ? 'checked' : ''}> Vento NBR 6123 (pórtico no plano XZ)</label>
    <span style="display:flex;gap:6px">${v ? '<button class="btn" id="vt-memoria" title="Memória de cálculo do vento passo a passo (S1, S2, S3, Vk, q, Cpe, Cpi e cargas), para conferência">Memória de cálculo</button>' : ''}${v ? '<button class="btn" id="vt-setas" title="Desenha as setas das cargas de vento geradas (escolha o caso em Exibir > caso exibido)">Ver setas</button>' : ''}
    <button class="btn primario" id="vt-assistente" title="Responda algumas perguntas e o vento é calculado e aplicado automaticamente">Assistente de vento…</button></span></h4>`;
  if (v && v.assistente) h += `<div class="dica" style="margin:-2px 0 6px">Configurado pelo assistente — use o botão para revisar as respostas, ou ajuste os campos abaixo.</div>`;
  if (v) {
    const b = v.barras || {};
    const campo = (k, t, val) => `<label>${t}<input data-v="${k}" value="${esc(val ?? '')}"></label>`;
    h += '<div class="form">' + campo('V0', 'V0 (m/s)', v.V0) + campo('S1', 'S1', v.S1 ?? 1) +
      `<label>Categoria<select data-v="categoria">${['I', 'II', 'III', 'IV', 'V'].map(c => `<option ${c === (v.categoria || 'IV') ? 'selected' : ''}>${c}</option>`).join('')}</select></label>` +
      `<label>Grupo S3<select data-v="grupo_S3">${[1, 2, 3, 4, 5].map(c => `<option ${c == (v.grupo_S3 ?? 3) ? 'selected' : ''}>${c}</option>`).join('')}</select></label>` +
      campo('a', `a — comprimento (${UN.l})`, vUN(UN.L(v.a))) + campo('b', `b — largura (${UN.l})`, vUN(UN.L(v.b))) + campo('h', `h — altura beiral (${UN.l})`, vUN(UN.L(v.h))) +
      campo('largura_influencia', `Largura de influência (${UN.l})`, vUN(UN.L(v.largura_influencia))) +
      `<label>Zona do pórtico<select data-v="zona"><option ${v.zona !== 'extremidade' ? 'selected' : ''}>intermediaria</option><option ${v.zona === 'extremidade' ? 'selected' : ''}>extremidade</option></select></label>` +
      campo('cpi', 'Cpi (lista)', (v.cpi || [0, -0.3]).join('; ')) +
      `<label>Parede esq. (barras)<input data-vb="parede_esq" value="${(b.parede_esq || []).join(',')}"></label>` +
      `<label>Parede dir. (barras)<input data-vb="parede_dir" value="${(b.parede_dir || []).join(',')}"></label>` +
      `<label>Telhado esq. (barras)<input data-vb="telhado_esq" value="${(b.telhado_esq || []).join(',')}"></label>` +
      `<label>Telhado dir. (barras)<input data-vb="telhado_dir" value="${(b.telhado_dir || []).join(',')}"></label></div>`;
  }
  el.innerHTML = h;
  $$('tr[data-caso]', el).forEach(tr => {
    const c = tr.dataset.caso;
    $$('[data-k]', tr).forEach(inp => inp.addEventListener('change', () => {
      const a = M.acoes[c] || (M.acoes[c] = {natureza: 'variavel', categoria: 'uso_comercial'});
      const k = inp.dataset.k;
      if (k === 'grupo') { if (inp.value) a.grupo = inp.value; else delete a.grupo; }
      else a[k] = inp.value;
      if (k === 'natureza') a.categoria = a.natureza === 'permanente' ? 'metalica' : 'uso_comercial';
      renderAcoes(); alterado(false);
    }));
  });
  $('#ac-gerar').onchange = e => { const v = e.target.value; M.gerar_combinacoes = v === 'true' ? true : (v === 'ELS' ? 'ELS' : false); alterado(false); renderCombos(); };
  renderCombos();
  // aço padrão: barras com aço próprio (ex.: importadas do .lsf) não seguem o padrão -> oferece aplicar a todas
  $('#ac-aco').onchange = async e => {
    const novo = e.target.value, proprias = M.barras.filter(b => b.material && b.material !== novo);
    if (window.CAD) salvarEstado();                     // Ctrl+Z desfaz a troca
    M.material_padrao = novo;
    if (proprias.length && await dialogo(`${proprias.length} de ${M.barras.length} barra(s) têm aço próprio definido (não seguem o padrão).

Aplicar ${novo} a TODAS as barras?

Todas = todas as barras · Só sem aço próprio = mantém o aço das outras`, true, 'Todas', 'Só sem aço próprio')) {
      for (const b of M.barras) delete b.material;      // passam a seguir o padrão
      status(`Aço ${novo} aplicado a todas as ${M.barras.length} barras`);
    } else status(`Aço padrão: ${novo}` + (proprias.length ? ` (${proprias.length} barra(s) mantêm aço próprio)` : ''));
    renderSelecao(); alterado(false);
  };
  $('#ac-pp').onchange = e => { M.peso_proprio = e.target.value || null; renderAcoes(); alterado(); };
  $('#ac-2a').onchange = e => { M.analise.segunda_ordem = e.target.value === '1'; alterado(false); };
  $('#ac-imp').onchange = e => { M.analise.imperfeicoes = e.target.value === '1'; alterado(false); };
  $('#ac-red').onchange = e => { const v = e.target.value; M.analise.reducao_rigidez = v === 'auto' ? 'auto' : num(v); alterado(false); };
  $('#vt-assistente').onclick = () => abrirAssistenteVento();
  if ($('#vt-setas')) $('#vt-setas').onclick = () => verSetasVento();
  if ($('#vt-memoria')) $('#vt-memoria').onclick = () => abrirMemoriaVento();
  $('#vt-on').onchange = e => {
    if (e.target.checked) {
      const xs = M.nos.map(n => n.x), zs = M.nos.map(n => n.z);
      M.vento = {V0: 35, S1: 1, categoria: 'IV', classe: 'auto', grupo_S3: 3, a: 30, b: Math.max(...xs) - Math.min(...xs) || 10,
        h: Math.max(...zs) || 5, largura_influencia: 5, zona: 'intermediaria', cpi: [0.2, -0.3],
        barras: {parede_esq: [], parede_dir: [], telhado_esq: [], telhado_dir: []}};
    } else delete M.vento;
    renderAcoes(); alterado(false);
  };
  $$('[data-v]', el).forEach(inp => inp.addEventListener('change', () => {
    const k = inp.dataset.v;
    if (k === 'cpi') M.vento.cpi = inp.value.split(/[;]+/).map(num);
    else if (['categoria', 'zona'].includes(k)) M.vento[k] = inp.value;
    else if (['a', 'b', 'h', 'largura_influencia', 'z'].includes(k)) M.vento[k] = UN.iL(num(inp.value));
    else M.vento[k] = num(inp.value);
    alterado(false);
  }));
  $$('[data-vb]', el).forEach(inp => inp.addEventListener('change', () => {
    M.vento.barras[inp.dataset.vb] = inp.value.split(/[,; ]+/).filter(Boolean).map(Number); alterado(false);
  }));
}
function renderTudo() { renderNos(); renderBarras(); renderCargas(); renderAcoes(); renderCamadas(); preencherCamadaAtual(); atualizarContadores(); atualizarCasosCargas(); }

// ============================================================ vista 3D
const tela = $('#tela'); const ctx = tela.getContext('2d');
function dimensionarTela() {
  const r = tela.getBoundingClientRect(), d = window.devicePixelRatio || 1;
  tela.width = r.width * d; tela.height = r.height * d; ctx.setTransform(d, 0, 0, d, 0, 0);
  TELA_R = {width: r.width, height: r.height};
}
let TELA_R = null;            // tamanho da tela em cache (proj e chamada milhares de vezes no modo solido)
function proj(p) {
  const X = p[0] - cam.c[0], Y = p[1] - cam.c[1], Z = p[2] - cam.c[2];
  const cy = Math.cos(cam.yaw), sy = Math.sin(cam.yaw), cp = Math.cos(cam.pitch), sp = Math.sin(cam.pitch);
  const rx = X * cy + Y * sy, ry = -X * sy + Y * cy;
  const up = Z * cp + ry * sp, prof = ry * cp - Z * sp;
  const r = TELA_R || tela.getBoundingClientRect();
  return [r.width / 2 + cam.px + rx * cam.s, r.height / 2 + cam.py - up * cam.s, prof];
}
function caixaModelo() {
  if (!M || !M.nos.length) return {min: [0, 0, 0], max: [1, 1, 1], tam: 1};
  const mn = [Infinity, Infinity, Infinity], mx = [-Infinity, -Infinity, -Infinity];
  for (const n of M.nos) [n.x, n.y, n.z].forEach((v, i) => { mn[i] = Math.min(mn[i], v); mx[i] = Math.max(mx[i], v); });
  return {min: mn, max: mx, tam: Math.max(mx[0] - mn[0], mx[1] - mn[1], mx[2] - mn[2], 1)};
}
function ajustar() {
  if (!M) return;
  if (!M.nos.length) { cam.c = [5, 0, 3]; cam.px = 0; cam.py = 0; cam.s = 45; return; }
  const cx = caixaModelo();
  cam.c = cx.min.map((v, i) => (v + cx.max[i]) / 2); cam.px = 0; cam.py = 0; cam.s = 1;
  const r = tela.getBoundingClientRect();
  let mx = 0, my = 0;
  for (const n of M.nos) { const p = proj([n.x, n.y, n.z]); mx = Math.max(mx, Math.abs(p[0] - r.width / 2)); my = Math.max(my, Math.abs(p[1] - r.height / 2)); }
  cam.s = Math.min((r.width * 0.40) / (mx || 1), (r.height * 0.36) / (my || 1));
  if (!isFinite(cam.s) || cam.s <= 0) cam.s = 40;
  cam.py = 18;
}
function vista(v) {
  if (v === '3d') { cam.yaw = -0.65; cam.pitch = 0.42; }
  if (v === 'xz') { cam.yaw = 0; cam.pitch = 0; }
  if (v === 'xy') { cam.yaw = 0; cam.pitch = Math.PI / 2; }
  if (v === 'yz') { cam.yaw = Math.PI / 2; cam.pitch = 0; }
  ajustar(); desenhar();
}
const corUso = r => r > 1 ? '#c62828' : `hsl(${Math.round(125 * (1 - Math.min(Math.max(r, 0), 1)))},70%,${r > 0.85 ? 45 : 40}%)`;
function corPerfil(nome) { let h = 0; for (const c of String(nome)) h = (h * 31 + c.charCodeAt(0)) % 360; return `hsl(${h},55%,40%)`; }
function linha(a, b, cor, w, tr) {
  ctx.strokeStyle = cor; ctx.lineWidth = w; ctx.setLineDash(tr || []);
  ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke(); ctx.setLineDash([]);
}
function seta(base, ponta, cor, w = 1.4) {
  linha(base, ponta, cor, w);
  const a = Math.atan2(ponta[1] - base[1], ponta[0] - base[0]), L = 7;
  ctx.fillStyle = cor; ctx.beginPath(); ctx.moveTo(ponta[0], ponta[1]);
  ctx.lineTo(ponta[0] - L * Math.cos(a - 0.4), ponta[1] - L * Math.sin(a - 0.4));
  ctx.lineTo(ponta[0] - L * Math.cos(a + 0.4), ponta[1] - L * Math.sin(a + 0.4)); ctx.fill();
}
function texto(t, p, cor = '#344054', al = 'left', tam = 11) {
  ctx.font = `${tam}px Segoe UI, Arial`; ctx.fillStyle = cor; ctx.textAlign = al;
  ctx.strokeStyle = 'rgba(255,255,255,.85)'; ctx.lineWidth = 3; ctx.strokeText(t, p[0], p[1]); ctx.fillText(t, p[0], p[1]);
}
const add3 = (a, b, s = 1) => [a[0] + b[0] * s, a[1] + b[1] * s, a[2] + b[2] * s];

function desenhar() {
  dimensionarTela();
  const r = tela.getBoundingClientRect();
  ctx.clearRect(0, 0, r.width, r.height);
  if (!M) return;
  if (window.CAD) CAD.desenharGrade();
  const nos = mapaNos(), cx = caixaModelo(), modo = $('#modo').value;
  const usarRes = RES && RES.ok;
  // eixos globais
  const o = [52, r.height - 40];
  for (const [v, c, t] of [[[1, 0, 0], '#d1495b', 'X'], [[0, 1, 0], '#2e933c', 'Y'], [[0, 0, 1], '#2f6fd6', 'Z']]) {
    const a = proj([0, 0, 0]), b = proj(v); const d = [b[0] - a[0], b[1] - a[1]]; const n = Math.hypot(...d) || 1;
    const p = [o[0] + d[0] / n * 28 * Math.min(1, n / cam.s * 1), o[1] + d[1] / n * 28 * Math.min(1, n / cam.s)];
    seta(o, p, c, 1.6); texto(t, [p[0] + 3, p[1] - 3], c, 'left', 11);
  }
  // barras
  const ordem = M.barras.filter(barraVisivel).map(b => { const a = nos[b.ni], c = nos[b.nf]; if (!a || !c) return null;   // camadas ocultas nao aparecem
    const pa = proj([a.x, a.y, a.z]), pc = proj([c.x, c.y, c.z]); return {b, pa, pc, prof: (pa[2] + pc[2]) / 2}; })
    .filter(Boolean).sort((u, v) => v.prof - u.prof);
  const deform = modo === 'deformada' && DIAG && !DIAG.envoltoria;
  if (modo === 'solido') desenharSolido(nos);
  else for (const {b, pa, pc} of ordem) {
    let cor = M.cor_por_camada ? infoCamada(camadaDe(b)).cor : corPerfil(b.secao), w = 2.6;
    if (modo === 'aproveitamento' && usarRes) { const d = RES.dim[b.id]; cor = d && !d.erro ? corUso(Math.max(d.razao, d.els ? d.els.razao : 0)) : '#999'; w = 4; }
    if (modo === 'diagrama' || deform) { cor = '#98a2b3'; w = 1.6; }
    const sel = (SEL && SEL.tipo === 'barra' && SEL.id === b.id) || (window.CAD && CAD.selB.has(b.id));
    if (sel) { linha(pa, pc, 'rgba(47,111,214,.30)', w + 8); }
    if (barraBloqueada(b)) ctx.globalAlpha = 0.35;              // camada bloqueada: aparece apagada
    linha(pa, pc, cor, w, deform ? [5, 4] : null);
    ctx.globalAlpha = 1;
    const dRes = modo === 'aproveitamento' && usarRes && RES.dim[b.id];
    if ($('#ver-ids-barras').checked || dRes) etiquetaBarra(pa, pc, $('#ver-ids-barras').checked ? b.id : null, dRes || null);
  }
  if (modo === 'diagrama' && DIAG) desenharDiagramas(nos, cx);
  if (deform) desenharDeformada(nos, cx);
  // cargas
  if ($('#ver-cargas').checked && modo === 'modelo') {
    if (typeof desenharPaineis === 'function') desenharPaineis(nos, cx);
    desenharCargas(nos, cx);
  }
  // nos e apoios (so os ligados a barras visiveis, ou soltos)
  const nosVis = nosPorEstado().vis;
  for (const n of M.nos) {
    if (!nosVis.has(n.id)) continue;
    const p = proj([n.x, n.y, n.z]); const ap = apoioVet(n.apoio);
    const sel = (SEL && SEL.tipo === 'no' && SEL.id === n.id) || (window.CAD && CAD.selN.has(n.id));
    if (ap.some(v => v)) desenharApoio(p, ap);
    if (modo === 'solido' && !sel && !$('#ver-ids-nos').checked) continue;
    ctx.fillStyle = sel ? '#2f6fd6' : '#1d2939'; ctx.beginPath(); ctx.arc(p[0], p[1], sel ? 5 : 2.8, 0, 7); ctx.fill();
    if ($('#ver-ids-nos').checked) texto(String(n.id), [p[0] + 5, p[1] + 13], '#2f6fd6', 'left', 10.5);
  }
  desenharEtiquetas();
  desenharLocalizado(nos);
  legenda(modo);
  if (window.CAD) CAD.desenharSobreposicao();
}
// ---------------------------------------------------------- localizar barra / nó pelo número
// "150" ou "b150" = barra · "n29" = nó · "b10,12,15" ou "b10-15" = várias. Centraliza, seleciona e pisca.
let LOCAL = null;      // {barras:Set, nos:Set, ate}
function localizar(txt) {
  if (!M) return;
  txt = String(txt || '').trim().toLowerCase(); if (!txt) return;
  const m = txt.match(/^(b|barra|n|no|nó)?\s*([\d\s,;\-]+)$/);
  if (!m) return status('Use: 150 ou b150 (barra), n29 (nó), b10,12 ou b10-15 (várias).', 'erro');
  const ehNo = m[1] && m[1].startsWith('n');
  const ids = [], LIM = 5000;
  let truncado = false;                                   // Revisor Q-02: avisa quando a faixa passa do limite
  for (const parte of m[2].split(/[,;\s]+/).filter(Boolean)) {
    const f = parte.match(/^(\d+)-(\d+)$/);
    if (f) { for (let i = +f[1]; i <= +f[2]; i++) { if (ids.length >= LIM) { truncado = true; break; } ids.push(i); } }
    else if (/^\d+$/.test(parte)) ids.push(+parte);
  }
  const lista = ehNo ? M.nos.filter(n => ids.includes(n.id)) : M.barras.filter(b => ids.includes(b.id));
  const faltam = ids.filter(i => !lista.some(o => o.id === i));
  if (!lista.length) return status(`${ehNo ? 'Nó' : 'Barra'} ${ids.join(', ')} não existe no modelo.`, 'erro');
  const nos = mapaNos(), pts = [];
  if (ehNo) for (const n of lista) pts.push([n.x, n.y, n.z]);
  else for (const b of lista) { const a = nos[b.ni], f = nos[b.nf]; if (a && f) pts.push([a.x, a.y, a.z], [f.x, f.y, f.z]); }
  const ocultas = ehNo ? [] : lista.filter(b => !barraVisivel(b));
  // seleção
  if (window.CAD) { CAD.selB.clear(); CAD.selN.clear(); for (const o of lista) (ehNo ? CAD.selN : CAD.selB).add(o.id); }
  SEL = lista.length === 1 ? {tipo: ehNo ? 'no' : 'barra', id: lista[0].id} : null;
  // câmera: centro no objeto; aproxima se estiver pequeno (nunca afasta)
  const mn = [0, 1, 2].map(k => Math.min(...pts.map(p => p[k]))), mx = [0, 1, 2].map(k => Math.max(...pts.map(p => p[k])));
  cam.c = mn.map((v, k) => (v + mx[k]) / 2); cam.px = 0; cam.py = 0;
  const r = tela.getBoundingClientRect(), tam = Math.max(mx[0] - mn[0], mx[1] - mn[1], mx[2] - mn[2], 0.5);
  cam.s = Math.min(Math.max(cam.s, Math.min(r.width, r.height) * 0.18 / tam), Math.min(r.width, r.height) * 0.6 / tam);
  LOCAL = {barras: new Set(ehNo ? [] : lista.map(b => b.id)), nos: new Set(ehNo ? lista.map(n => n.id) : []), ate: performance.now() + 2500};
  const anima = () => { desenhar(); if (LOCAL && performance.now() < LOCAL.ate) requestAnimationFrame(anima); else { LOCAL = null; desenhar(); } };
  requestAnimationFrame(anima);
  if (typeof atualizarSelecao === 'function') atualizarSelecao(); else renderSelecao();
  abrirAba('dir', 'selecao', false);
  status(`${lista.length === 1 ? (ehNo ? 'Nó ' : 'Barra ') + lista[0].id : lista.length + (ehNo ? ' nós' : ' barras')} localizado(s)` +
    (faltam.length ? ` · não existem: ${faltam.slice(0, 10).join(', ')}` : '') +
    (ocultas.length ? ` · ${ocultas.length} em camada oculta (ligue a camada para ver)` : '') +
    (truncado ? ` · busca limitada a ${LIM} ids: o resto da faixa NÃO foi procurado` : ''), truncado ? 'erro' : undefined);
}
function desenharLocalizado(nos) {
  if (!LOCAL) return;
  const t = (LOCAL.ate - performance.now()) / 2500, pulso = 0.5 + 0.5 * Math.sin(performance.now() / 110);
  ctx.save(); ctx.globalAlpha = Math.max(0, Math.min(1, t * 1.5));
  for (const id of LOCAL.barras) {
    const b = M.barras.find(x => x.id === id); if (!b) continue; const a = nos[b.ni], f = nos[b.nf]; if (!a || !f) continue;
    linha(proj([a.x, a.y, a.z]), proj([f.x, f.y, f.z]), `rgba(245,121,0,${0.35 + 0.45 * pulso})`, 10 + 6 * pulso);
  }
  for (const id of LOCAL.nos) {
    const n = nos[id]; if (!n) continue; const p = proj([n.x, n.y, n.z]);
    ctx.strokeStyle = '#f57900'; ctx.lineWidth = 3; ctx.beginPath(); ctx.arc(p[0], p[1], 9 + 9 * pulso, 0, 7); ctx.stroke();
  }
  ctx.restore();
}
// ---------------------------------------------------------- modo "Sólido 3D": extrusão da seção real de cada barra
const GEO = {};                 // nome do perfil -> {contornos:[{ext, furos}]} | {erro} | 'carregando'
function buscarGeometrias(nomes) {
  const faltam = nomes.filter(n => !(n in GEO)); if (!faltam.length) return;
  for (const n of faltam) GEO[n] = 'carregando';
  api('/api/geometrias', {nomes: faltam}).then(r => {
    for (const [n, g] of Object.entries(r.geometrias)) GEO[n] = g.erro ? g : prepararGeo(g);
    if (['solido', 'modelo'].includes($('#modo').value)) desenhar();   // modelo: seção desenhada no meio da barra (vinculos.js)
  }).catch(() => { for (const n of faltam) delete GEO[n]; });
}
const area2 = P => { let a = 0; for (let i = 0; i < P.length; i++) { const p = P[i], q = P[(i + 1) % P.length]; a += p[0] * q[1] - q[0] * p[1]; } return a / 2; };
const ccw = P => area2(P) < 0 ? P.slice().reverse() : P;
// desloca a linha media de +-t/2 (esquina em meia-esquadria) e devolve os contornos do aço
function offsetCadeia(P, t, fechada, lado) {
  const n = P.length, out = [];
  const nrm = (a, b) => { const dx = b[0] - a[0], dy = b[1] - a[1], L = Math.hypot(dx, dy) || 1; return [-dy / L, dx / L]; };
  const nseg = fechada ? n : n - 1;
  for (let i = 0; i < n; i++) {
    const kp = fechada ? (i - 1 + n) % n : i - 1, kn = fechada ? i % nseg : i;
    const n1 = kp >= 0 ? nrm(P[kp], P[(kp + 1) % n]) : null, n2 = kn < nseg ? nrm(P[kn], P[(kn + 1) % n]) : null;
    const h = lado * ((n1 && n2) ? (t[Math.max(kp, 0)] + t[Math.min(kn, nseg - 1)]) / 4 : t[n1 ? Math.max(kp, 0) : 0] / 2);
    let m = n1 && n2 ? [n1[0] + n2[0], n1[1] + n2[1]] : (n1 || n2);
    const Lm = Math.hypot(m[0], m[1]) || 1; m = [m[0] / Lm, m[1] / Lm];
    const cosa = n1 && n2 ? Math.max(0.35, m[0] * n1[0] + m[1] * n1[1]) : 1;
    out.push([P[i][0] + m[0] * h / cosa, P[i][1] + m[1] * h / cosa]);
  }
  return out;
}
function prepararGeo(g) {
  const contornos = [];
  for (const c of g.geo) {
    let P = c.pts.map(p => [p[0] - g.yc, p[1] - g.zc]);
    if (c.solido) { contornos.push({ext: ccw(P), furos: []}); continue; }
    const t = c.t.length ? c.t : [0.002];
    if (c.fechada) {
      const a = offsetCadeia(P, t, true, 1), b = offsetCadeia(P, t, true, -1);
      const [ext, int] = Math.abs(area2(a)) > Math.abs(area2(b)) ? [a, b] : [b, a];
      contornos.push({ext: ccw(ext), furos: [ccw(int).reverse()]});
    } else {
      const a = offsetCadeia(P, t, false, 1), b = offsetCadeia(P, t, false, -1);
      contornos.push({ext: ccw(a.concat(b.reverse())), furos: []});
    }
  }
  return {contornos};
}
function eixosBarra(a, f, beta) {
  const d = [f.x - a.x, f.y - a.y, f.z - a.z], L = Math.hypot(...d); if (L < 1e-9) return null;
  const x = d.map(v => v / L);
  let y = Math.abs(x[2]) > 0.9999 ? [0, 1, 0] : [-x[1], x[0], 0];
  const Ly = Math.hypot(...y); y = y.map(v => v / Ly);
  let z = [x[1] * y[2] - x[2] * y[1], x[2] * y[0] - x[0] * y[2], x[0] * y[1] - x[1] * y[0]];
  if (beta) { const b = beta * Math.PI / 180, c = Math.cos(b), s = Math.sin(b);
    [y, z] = [y.map((v, i) => c * v + s * z[i]), y.map((v, i) => -s * v + c * z[i])]; }
  return {x, y, z, L};
}
function corSolida(cor, luz) {   // cor 'hsl(h,s%,l%)' ou '#rrggbb' -> sombreada
  const m = /hsl\((\d+),(\d+)%,(\d+)%\)/.exec(cor);
  if (m) return `hsl(${m[1]},${m[2]}%,${Math.round(Math.min(85, +m[3] * (0.55 + 0.9 * luz)))}%)`;
  return cor;
}
function desenharSolido(nos) {
  const nomes = [...new Set(M.barras.map(b => b.secao))]; buscarGeometrias(nomes);
  const cy = Math.cos(cam.yaw), sy = Math.sin(cam.yaw), cp = Math.cos(cam.pitch), sp = Math.sin(cam.pitch);
  const vis = [-sy * cp, cy * cp, -sp];                       // direcao de observacao (para dentro da tela)
  const luzDir = [0.35, -0.45, 0.82].map(v => v / Math.hypot(0.35, 0.45, 0.82));
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const faces = [], tam = caixaModelo().tam, usarRes = RES && RES.ok && window._solidoUso;
  for (const b of M.barras) {
    if (!barraVisivel(b)) continue;
    const a = nos[b.ni], f = nos[b.nf]; if (!a || !f) continue;
    const ex = eixosBarra(a, f, +b.beta || 0); if (!ex) continue;
    const g = GEO[b.secao];
    let cor = M.cor_por_camada ? infoCamada(camadaDe(b)).cor : corPerfil(b.secao);
    if (usarRes) { const d = RES.dim[b.id]; cor = d && !d.erro ? corUso(Math.max(d.razao, d.els ? d.els.razao : 0)) : '#999999'; }
    const sel = (SEL && SEL.tipo === 'barra' && SEL.id === b.id) || (window.CAD && CAD.selB.has(b.id));
    if (sel) cor = 'hsl(215,80%,52%)';
    if (!g || g === 'carregando' || g.erro) {                 // sem geometria: linha simples
      const pa = proj([a.x, a.y, a.z]), pf = proj([f.x, f.y, f.z]);
      faces.push({prof: (pa[2] + pf[2]) / 2, linha: [pa, pf], cor: g && g.erro ? '#d64545' : '#98a2b3', b}); continue;
    }
    const nseg = Math.min(6, Math.max(1, Math.ceil(ex.L / (tam * 0.12))));
    const P0 = [a.x, a.y, a.z];
    const pt = (s, q) => [P0[0] + ex.x[0] * s + ex.y[0] * q[0] + ex.z[0] * q[1], P0[1] + ex.x[1] * s + ex.y[1] * q[0] + ex.z[1] * q[1],
      P0[2] + ex.x[2] * s + ex.y[2] * q[0] + ex.z[2] * q[1]];
    for (const c of g.contornos) {
      const lacos = [c.ext, ...c.furos];
      for (let k = 0; k < nseg; k++) {
        const s0 = ex.L * k / nseg, s1 = ex.L * (k + 1) / nseg;
        const A = lacos.map(l => l.map(q => proj(pt(s0, q)))), B = lacos.map(l => l.map(q => proj(pt(s1, q))));
        lacos.forEach((l, li) => {
          for (let i = 0; i < l.length; i++) {
            const j = (i + 1) % l.length, e = [l[j][0] - l[i][0], l[j][1] - l[i][1]];
            const Le = Math.hypot(e[0], e[1]); if (Le < 1e-7) continue;
            const n2 = [e[1] / Le, -e[0] / Le];                // normal para fora (contorno anti-horario)
            const N = [0, 1, 2].map(m => ex.y[m] * n2[0] + ex.z[m] * n2[1]);
            if (dot(N, vis) > 1e-6) continue;                  // face de costas
            const quad = [A[li][i], A[li][j], B[li][j], B[li][i]];
            faces.push({prof: (quad[0][2] + quad[1][2] + quad[2][2] + quad[3][2]) / 4, pts: quad, cor: corSolida(cor, Math.max(0, dot(N, luzDir)) * 0.7 + 0.3), b});
          }
        });
      }
      for (const [s, sinal] of [[0, -1], [ex.L, 1]]) {        // tampas
        const N = ex.x.map(v => v * sinal); if (dot(N, vis) > 1e-6) continue;
        const lac = lacos.map(l => l.map(q => proj(pt(s, q))));
        const prof = lac[0].reduce((u, p) => u + p[2], 0) / lac[0].length;
        faces.push({prof, lacos: lac, cor: corSolida(cor, Math.max(0, dot(N, luzDir)) * 0.7 + 0.3), b});
      }
    }
  }
  faces.sort((u, v) => v.prof - u.prof);
  ctx.lineJoin = 'round';
  const arestas = faces.length < 60000;
  for (const F of faces) {
    if (F.linha) { linha(F.linha[0], F.linha[1], F.cor, 2.4); continue; }
    ctx.beginPath();
    for (const l of (F.lacos || [F.pts])) { l.forEach((p, i) => i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])); ctx.closePath(); }
    ctx.fillStyle = F.cor; ctx.fill('evenodd');
    // faces laterais: contorno da propria cor (esconde as emendas); tampas: aresta escura
    if (F.lacos) { if (arestas) { ctx.strokeStyle = 'rgba(20,30,45,.45)'; ctx.lineWidth = 0.7; ctx.stroke(); } }
    else { ctx.strokeStyle = F.cor; ctx.lineWidth = 0.6; ctx.stroke(); }
  }
  for (const b of M.barras) {
    if (!barraVisivel(b)) continue;
    const a = nos[b.ni], f = nos[b.nf]; if (!a || !f) continue;
    const dRes = usarRes && RES.dim[b.id];
    if ($('#ver-ids-barras').checked || dRes) etiquetaBarra(proj([a.x, a.y, a.z]), proj([f.x, f.y, f.z]), $('#ver-ids-barras').checked ? b.id : null, dRes || null);
  }
}
function legendaSolido() {
  const cont = {}; for (const b of M.barras) cont[b.secao] = (cont[b.secao] || 0) + 1;
  const erros = Object.keys(cont).filter(n => GEO[n] && GEO[n].erro);
  const uso = `<label class="faixa" title="Colorir pelo aproveitamento (requer cálculo)"><input type="checkbox" id="solido-uso" ${window._solidoUso ? 'checked' : ''} ${RES && RES.ok ? '' : 'disabled'}> aproveitamento</label>`;
  const itens = window._solidoUso && RES && RES.ok
    ? [[0.3, '≤ 50%'], [0.75, '75%'], [0.95, '95%'], [1.2, '> 100%']].map(([r, t]) => `<span class="faixa"><i style="background:${corUso(r)}"></i>${t}</span>`).join('')
    : Object.entries(cont).sort((a, b) => b[1] - a[1]).slice(0, 12)
      .map(([n, c]) => `<span class="faixa"><i style="background:${corSolida(corPerfil(n), 0.8)}"></i>${esc(n)} (${c})</span>`).join('');
  return `Sólido 3D · ${uso} ${itens}` + (erros.length ? ` · <span style="color:#d64545">perfil não reconhecido: ${erros.map(esc).join(', ')}</span>` : '');
}
// etiqueta da barra: numero num selo neutro de um lado; aproveitamento numa pilula colorida do outro
function caixaArred(x, y, w, h, r) {
  ctx.beginPath(); ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath();
}
let ETIQ = [];                 // etiquetas pendentes do quadro atual
let ETIQ_RET = [];             // retangulos ja ocupados (evita sobreposicao)
function etiquetaBarra(pa, pc, id, d) { ETIQ.push({pa, pc, id, d}); }
function desenharEtiquetas() {
  const uso = d => !d ? -1 : (d.erro ? 9 : Math.max(d.razao, d.els ? d.els.razao : 0));
  ETIQ_RET = [];
  for (const e of ETIQ.sort((u, v) => uso(v.d) - uso(u.d))) etiquetaBarra1(e.pa, e.pc, e.id, e.d);
  ETIQ = [];
}
function etiquetaBarra1(pa, pc, id, d) {
  const mx = (pa[0] + pc[0]) / 2, my = (pa[1] + pc[1]) / 2;
  let dx = pc[0] - pa[0], dy = pc[1] - pa[1]; const L = Math.hypot(dx, dy) || 1; dx /= L; dy /= L;
  // normal na tela; o numero vai para o lado de cima (ou esquerda, se a barra for vertical)
  let nx = -dy, ny = dx;
  if (ny > 0.2 || (Math.abs(ny) <= 0.2 && nx > 0)) { nx = -nx; ny = -ny; }
  const desenhar1 = (txt, lado, fundo, borda, cor, negrito) => {
    ctx.font = `${negrito ? '600 ' : ''}11px Segoe UI, Arial`;
    const w = ctx.measureText(txt).width + 10, h = 17, base = 6 + (Math.abs(nx) * w + Math.abs(ny) * h) / 2;
    const livre = (cx, cy) => !ETIQ_RET.some(r => cx - w / 2 < r[2] + 2 && cx + w / 2 > r[0] - 2 && cy - h / 2 < r[3] + 2 && cy + h / 2 > r[1] - 2);
    let cx, cy, ok = false;
    for (const f of [1, 1.9]) {            // tenta junto da barra; depois um pouco mais afastado
      cx = mx + nx * base * f * lado; cy = my + ny * base * f * lado;
      if (livre(cx, cy)) { ok = true; break; }
    }
    if (!ok) return false;
    ETIQ_RET.push([cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2]);
    caixaArred(cx - w / 2, cy - h / 2, w, h, h / 2);
    ctx.fillStyle = fundo; ctx.fill();
    if (borda) { ctx.strokeStyle = borda; ctx.lineWidth = 1; ctx.stroke(); }
    ctx.fillStyle = cor; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText(txt, cx, cy + 0.5);
    ctx.textBaseline = 'alphabetic';
    return true;
  };
  if (d) {
    if (d.erro) desenhar1('erro', -1, '#98a2b3', null, '#fff', true);
    else {
      const els = d.els ? d.els.razao : 0, r = Math.max(d.razao, els);
      desenhar1(`${Math.round(r * 100)}%${els > d.razao && r >= 0.005 ? ' ELS' : ''}`, -1, corUso(r), null, '#fff', true);
    }
  }
  if (id !== null && id !== undefined) desenhar1(String(id), 1, 'rgba(255,255,255,.95)', '#98a2b3', '#344054', true);
}
function desenharApoio(p, ap) {
  ctx.strokeStyle = '#475467'; ctx.fillStyle = '#e4e7ec'; ctx.lineWidth = 1.3;
  const engaste = ap.every(v => v), transl = ap[0] && ap[1] && ap[2];
  if (engaste) { ctx.fillRect(p[0] - 9, p[1] + 3, 18, 7); ctx.strokeRect(p[0] - 9, p[1] + 3, 18, 7);
    for (let i = -8; i <= 8; i += 4) linha([p[0] + i, p[1] + 10], [p[0] + i - 3, p[1] + 14], '#475467', 1); return; }
  ctx.beginPath(); ctx.moveTo(p[0], p[1] + 2); ctx.lineTo(p[0] - 8, p[1] + 13); ctx.lineTo(p[0] + 8, p[1] + 13); ctx.closePath(); ctx.fill(); ctx.stroke();
  if (!transl) { ctx.beginPath(); ctx.arc(p[0] - 4, p[1] + 16, 2.5, 0, 7); ctx.arc(p[0] + 4, p[1] + 16, 2.5, 0, 7); ctx.stroke(); }
}
function desenharCargas(nos, cx) {
  const caso = $('#caso-cargas').value;
  const lista = M.cargas_barras.filter(c => caso === '__todos__' || c.caso === caso)
    .concat(caso === '__todos__' ? [] : VENTO_G.cb.filter(c => c.caso === caso));   // vento: só o caso escolhido
  const qmax = Math.max(1e-9, ...lista.map(c => Math.max(Math.hypot(...c.q), c.qf ? Math.hypot(...c.qf) : 0)));
  const Lr = cx.tam * 0.07;
  const bm = {}; for (const b of M.barras) if (barraVisivel(b)) bm[b.id] = b;   // cargas de camadas ocultas nao aparecem
  for (const c of lista) {
    for (const bid of (Array.isArray(c.barra) ? c.barra : [c.barra])) {
      const b = bm[bid]; if (!b) continue; const a = nos[b.ni], f = nos[b.nf]; if (!a || !f) continue;
      let R = null;
      if ((c.sistema || 'global') === 'local') { R = RES && RES.eixos && RES.eixos[bid]; if (!R) continue; }
      const glob = v => R ? [0, 1, 2].map(i => R[0][i] * v[0] + R[1][i] * v[1] + R[2][i] * v[2]) : v;
      const qi = glob(c.q), qf = c.qf ? glob(c.qf) : qi;
      if (Math.max(Math.hypot(...qi), Math.hypot(...qf)) < 1e-12) continue;
      const cor = c.caso.startsWith('V') ? '#0e9384' : (c.caso === 'SC' ? '#c4320a' : '#7a5af8');
      const pts = [];
      const Lb = Math.hypot(f.x - a.x, f.y - a.y, f.z - a.z) || 1;
      const t0 = c.a != null ? Math.max(0, Math.min(1, c.a / Lb)) : 0, t1 = c.b != null ? Math.max(0, Math.min(1, c.b / Lb)) : 1;
      for (let i = 0; i <= 4; i++) {
        const t = t0 + (t1 - t0) * i / 4, P = [a.x + (f.x - a.x) * t, a.y + (f.y - a.y) * t, a.z + (f.z - a.z) * t];
        const q = qi.map((v, k) => v + (qf[k] - v) * i / 4), mag = Math.hypot(...q);
        if (mag < 1e-12) { pts.push(proj(P)); continue; }
        const base = add3(P, q.map(v => v / mag), -Lr * (0.35 + 0.65 * mag / qmax)); pts.push(proj(base)); seta(proj(base), proj(P), cor, 1.1);
      }
      ctx.strokeStyle = cor; ctx.lineWidth = 1; ctx.beginPath(); pts.forEach((p, i) => i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])); ctx.stroke();
      const mi = Math.hypot(...qi), mf = Math.hypot(...qf), suf = caso === '__todos__' ? ' ' + c.caso : '';
      if (Math.abs(mi - mf) < 1e-6 * Math.max(1, mi)) texto(`${fmt(UN.Q(mi), UN.dF(2))} ${UN.q}${suf}`, [pts[2][0] + 3, pts[2][1] - 4], cor, 'left', 10);
      else { texto(`${fmt(UN.Q(mi), UN.dF(2))}`, [pts[0][0] + 3, pts[0][1] - 4], cor, 'left', 10);
        texto(`${fmt(UN.Q(mf), UN.dF(2))} ${UN.q}${suf}`, [pts[4][0] + 3, pts[4][1] - 4], cor, 'left', 10); }
    }
  }
  for (const c of (M.cargas_pontuais || []).filter(c => caso === '__todos__' || c.caso === caso)) {
    const b = bm[c.barra]; if (!b) continue; const a = nos[b.ni], f = nos[b.nf]; if (!a || !f) continue;
    const Lb = Math.hypot(f.x - a.x, f.y - a.y, f.z - a.z) || 1, t = Math.max(0, Math.min(1, (c.a || 0) / Lb));
    let F = c.F || [0, 0, 0];
    if ((c.sistema || 'global') === 'local') { const R = RES && RES.eixos && RES.eixos[c.barra]; if (!R) continue;
      F = [0, 1, 2].map(i => R[0][i] * c.F[0] + R[1][i] * c.F[1] + R[2][i] * c.F[2]); }
    const mag = Math.hypot(...F); if (!mag) continue;
    const P = [a.x + (f.x - a.x) * t, a.y + (f.y - a.y) * t, a.z + (f.z - a.z) * t];
    seta(proj(add3(P, F.map(v => v / mag), -cx.tam * 0.09)), proj(P), '#b54708', 1.8);
    texto(`${fmt(UN.F(mag), UN.dF(2))} ${UN.f}${caso === '__todos__' ? ' ' + c.caso : ''}`, proj(add3(P, F.map(v => v / mag), -cx.tam * 0.1)), '#b54708', 'left', 10);
  }
  for (const c of M.cargas_nodais.filter(c => caso === '__todos__' || c.caso === caso)
    .concat(caso === '__todos__' ? [] : VENTO_G.cn.filter(c => c.caso === caso))) {
    const n = nos[c.no]; if (!n) continue; const F = [c.Fx || 0, c.Fy || 0, c.Fz || 0]; const mag = Math.hypot(...F); if (!mag) continue;
    const P = [n.x, n.y, n.z]; seta(proj(add3(P, F.map(v => v / mag), -cx.tam * 0.09)), proj(P), '#b42318', 1.8);
    texto(`${fmt(UN.F(mag), UN.dF(2))} ${UN.f}`, proj(add3(P, F.map(v => v / mag), -cx.tam * 0.1)), '#b42318', 'left', 10);
  }
}
const DIR_COMP = {My: 2, N: 2, Vz: 2, T: 2, Mz: 1, Vy: 1};
function desenharDiagramas(nos, cx) {
  const comp = $('#comp').value, env = DIAG.envoltoria;
  let vmax = 1e-12;
  for (const e of Object.values(DIAG.barras)) {
    const arrs = env ? [e[comp + '_min'], e[comp + '_max']] : [e[comp]];
    for (const a of arrs) for (const v of a) vmax = Math.max(vmax, Math.abs(v));
  }
  const esc_ = cx.tam * 0.13 * Math.pow(10, num($('#escala').value)) / vmax;
  // valores escritos em todas as barras visiveis (opcao "valores nos diagramas" do menu Exibir);
  // desligada, so na barra selecionada
  const poucas = $('#ver-valores-diag').checked;
  if (comp === 'N') {            // normal: barra colorida (azul tracao / vermelho compressao) + valor no meio
    for (const b of M.barras) {
      const e = DIAG.barras[b.id]; if (!e || !barraVisivel(b)) continue;
      const a = nos[b.ni], f = nos[b.nf], pa = proj([a.x, a.y, a.z]), pf = proj([f.x, f.y, f.z]);
      const mid = [(pa[0] + pf[0]) / 2, (pa[1] + pf[1]) / 2];
      const k = Math.floor(e.x.length / 2);
      const vals = env ? [e.N_min[k], e.N_max[k]] : [e.N[k]];
      const dom = vals.reduce((p, v) => Math.abs(v) > Math.abs(p) ? v : p, 0);
      const w = 1.5 + 6 * Math.min(1, Math.abs(dom) / vmax * Math.pow(10, num($('#escala').value)));
      linha(pa, pf, dom >= 0 ? '#2f6fd6' : '#d64545', w);
      if (Math.abs(dom) > vmax * 0.02 && (poucas || (SEL && SEL.id === b.id))) {
        const t = env ? `${fmt(UN.F(vals[0]), UN.dF(1))} / ${fmt(UN.F(vals[1]), UN.dF(1))}` : fmt(UN.F(vals[0]), UN.dF(2));
        texto(t, [mid[0], mid[1] - 5], dom >= 0 ? '#1f56ad' : '#b42318', 'center', 10.5);
      }
    }
    return;
  }
  for (const b of M.barras) {
    const e = DIAG.barras[b.id], R = RES.eixos[b.id]; if (!e || !R || !barraVisivel(b)) continue;
    const a = nos[b.ni], f = nos[b.nf], L = e.x[e.x.length - 1], dir = R[DIR_COMP[comp]];
    const base = t => [a.x + (f.x - a.x) * t, a.y + (f.y - a.y) * t, a.z + (f.z - a.z) * t];
    const curvas = env ? [[e[comp + '_max'], 'rgba(47,111,214,.22)', '#2f6fd6'], [e[comp + '_min'], 'rgba(214,69,69,.20)', '#d64545']]
      : [[e[comp], 'rgba(47,111,214,.22)', '#2f6fd6']];
    for (const [vals, fill, cor] of curvas) {
      const pts = e.x.map((x, i) => proj(add3(base(x / L), dir, vals[i] * esc_)));
      ctx.fillStyle = fill; ctx.beginPath(); const p0 = proj(base(0)); ctx.moveTo(p0[0], p0[1]);
      pts.forEach(p => ctx.lineTo(p[0], p[1])); const p1 = proj(base(1)); ctx.lineTo(p1[0], p1[1]); ctx.closePath(); ctx.fill();
      ctx.strokeStyle = cor; ctx.lineWidth = 1.3; ctx.beginPath(); pts.forEach((p, i) => i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])); ctx.stroke();
      if (poucas || (SEL && SEL.id === b.id)) {
        let im = 0; vals.forEach((v, i) => { if (Math.abs(v) > Math.abs(vals[im])) im = i; });
        const dd = comp.startsWith('M') || comp === 'T' ? UN.dL(UN.dF(2)) : UN.dF(2);
        if (Math.abs(vals[im]) > vmax * 0.04) texto(fmt(UN.E(comp, vals[im]), dd), pts[im], cor, 'center', 10.5);
        for (const i of [0, vals.length - 1]) if (Math.abs(vals[i]) > vmax * 0.04 && i !== im) texto(fmt(UN.E(comp, vals[i]), dd), pts[i], cor, 'center', 10);
      }
    }
  }
}
function desenharDeformada(nos, cx) {
  let dmax = 1e-12;
  for (const u of Object.values(DIAG.nos)) dmax = Math.max(dmax, Math.hypot(u[0], u[1], u[2]));
  const esc_ = cx.tam * 0.08 * Math.pow(10, num($('#escala').value)) / dmax;
  for (const b of M.barras) {
    const e = DIAG.barras[b.id], R = RES.eixos[b.id]; if (!e || !R || !barraVisivel(b)) continue;
    const a = nos[b.ni], f = nos[b.nf], ua = DIAG.nos[b.ni], uf = DIAG.nos[b.nf], L = e.x[e.x.length - 1];
    const ux0 = R[0][0] * ua[0] + R[0][1] * ua[1] + R[0][2] * ua[2], ux1 = R[0][0] * uf[0] + R[0][1] * uf[1] + R[0][2] * uf[2];
    const pts = e.x.map((x, i) => {
      const t = x / L, P = [a.x + (f.x - a.x) * t, a.y + (f.y - a.y) * t, a.z + (f.z - a.z) * t];
      const ul = [ux0 + (ux1 - ux0) * t, e.uy[i], e.uz[i]];
      const g = [0, 1, 2].map(k => R[0][k] * ul[0] + R[1][k] * ul[1] + R[2][k] * ul[2]);
      return proj(add3(P, g, esc_));
    });
    ctx.strokeStyle = '#2f6fd6'; ctx.lineWidth = 2.2; ctx.beginPath(); pts.forEach((p, i) => i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])); ctx.stroke();
  }
  let nm = null, dm = 0; for (const [id, u] of Object.entries(DIAG.nos)) { const d = Math.hypot(u[0], u[1], u[2]); if (d > dm) { dm = d; nm = id; } }
  if (nm) { const n = nos[nm], u = DIAG.nos[nm]; texto(`${fmt(dm * 1000, 1)} mm`, proj([n.x + u[0] * esc_, n.y + u[1] * esc_, n.z + u[2] * esc_]), '#2f6fd6', 'left', 11.5); }
}
function legenda(modo) {
  const el = $('#legenda');
  if (modo === 'solido') {
    el.innerHTML = legendaSolido();
    const cb = $('#solido-uso'); if (cb) cb.onchange = () => { window._solidoUso = cb.checked; desenhar(); };
  } else if (modo === 'aproveitamento' && RES && RES.ok) {
    el.innerHTML = 'Aproveitamento (máx. ELU/ELS): ' + [[0.3, '≤ 50%'], [0.75, '75%'], [0.95, '95%'], [1.2, '> 100%']]
      .map(([r, t]) => `<span class="faixa"><i style="background:${corUso(r)}"></i>${t}</span>`).join('');
  } else if (modo === 'diagrama' && DIAG) {
    const c = $('#comp').value, u = UN.rE(c);
    el.innerHTML = `${c} (${u}) · ${esc($('#comb').selectedOptions[0]?.textContent || '')}` +
      (DIAG.envoltoria ? ' · <span style="color:#2f6fd6">máx</span> / <span style="color:#d64545">mín</span>' : '') +
      (c === 'N' ? ' · N &gt; 0 tração' : '');
  } else if (modo === 'deformada' && DIAG) {
    el.innerHTML = `Deformada (escala exagerada) · ${esc($('#comb').selectedOptions[0]?.textContent || '')}`;
  } else if ((modo !== 'modelo') && !RES) {
    el.innerHTML = 'Calcule o modelo para ver resultados.';
  } else el.innerHTML = '';
}

// ---------------------------------------------------------- interacao com o mouse (cliques/arrastes: cad.js)
tela.addEventListener('contextmenu', e => e.preventDefault());
tela.addEventListener('wheel', e => {
  e.preventDefault();
  const r = tela.getBoundingClientRect(), f = Math.exp(-e.deltaY * 0.0012);
  const mx = e.clientX - r.left - r.width / 2 - cam.px, my = e.clientY - r.top - r.height / 2 - cam.py;
  cam.px -= mx * (f - 1); cam.py -= my * (f - 1); cam.s *= f; desenhar();
}, {passive: false});
function objetoEm(x, y) {
  if (!M) return null;
  let melhor = null, dmin = 9;
  const nosEdi = nosPorEstado().edi;               // camadas ocultas/bloqueadas nao sao clicaveis
  for (const n of M.nos) { if (!nosEdi.has(n.id)) continue; const p = proj([n.x, n.y, n.z]); const d = Math.hypot(p[0] - x, p[1] - y); if (d < Math.min(dmin, 7)) { dmin = d; melhor = {tipo: 'no', id: n.id}; } }
  if (!melhor) {
    const nos = mapaNos();
    for (const b of M.barras) {
      if (!barraEditavel(b)) continue;
      const a = nos[b.ni], f = nos[b.nf]; if (!a || !f) continue;
      const p = proj([a.x, a.y, a.z]), q = proj([f.x, f.y, f.z]);
      const vx = q[0] - p[0], vy = q[1] - p[1], L2 = vx * vx + vy * vy || 1;
      const t = Math.max(0, Math.min(1, ((x - p[0]) * vx + (y - p[1]) * vy) / L2));
      const d = Math.hypot(p[0] + t * vx - x, p[1] + t * vy - y);
      if (d < dmin) { dmin = d; melhor = {tipo: 'barra', id: b.id}; }
    }
  }
  return melhor;
}
function selecionar(s, rolar) {
  SEL = s;
  if (window.CAD) { CAD.selB.clear(); CAD.selN.clear(); if (s) (s.tipo === 'barra' ? CAD.selB : CAD.selN).add(s.id); }
  $$('table.edit tr.sel').forEach(t => t.classList.remove('sel'));
  if (s) {
    const tab = s.tipo === 'barra' ? '#tab-barras' : '#tab-nos';
    const tr = $(`${tab} tr[data-id="${s.id}"]`);
    if (tr) { tr.classList.add('sel'); if (rolar) tr.scrollIntoView({block: 'nearest'}); }
    abrirAba('dir', 'selecao', false);   // não reabre o painel direito se o usuário o fechou
  }
  renderSelecao(); desenhar();
}

// ============================================================ painel de selecao
function renderSelecao() {
  const el = $('#selecao');
  filtrarTabelas();   // "só seleção" acompanha a seleção do desenho
  if ($('#lista-camadas') && $('[data-painel="camadas"]').classList.contains('ativo')) renderCamadas();   // habilita "← seleção"
  // seleção múltipla antes dos avisos de importação (senão um modelo importado nunca mostra o painel
  // de seleção múltipla: SEL fica null com 2+ itens selecionados)
  if (window.CAD && CAD.selB.size + CAD.selN.size > 1) return CAD.renderSelecaoMultipla(el);
  if (M && M.avisos_importacao && !SEL) {
    el.innerHTML = '<div class="cartao"><h3>Avisos da importação</h3>' + M.avisos_importacao.map(a => `<div class="aviso">${esc(a)}</div>`).join('') + '</div>';
    return;
  }
  if (!SEL) { el.innerHTML = '<span class="dica">Clique numa barra ou nó no desenho.</span>'; return; }
  if (SEL.tipo === 'no') return renderSelNo(el);
  if (SEL.tipo === 'painel') return renderSelPainel(el);
  const b = M.barras.find(x => x.id === SEL.id); if (!b) { el.innerHTML = ''; return; }
  const fl = b.flambagem || {};
  const nos = mapaNos(), a = nos[b.ni], f = nos[b.nf];
  const L = a && f ? Math.hypot(f.x - a.x, f.y - a.y, f.z - a.z) : 0;
  let h = `<div class="cartao"><h3>Barra ${b.id} <span class="dica">nós ${b.ni} → ${b.nf} · L = ${fmt(UN.L(L), UN.dL(3))} ${UN.l}</span></h3>
    <div class="form">
      <label class="larga">Perfil<input id="sb-secao" list="lista-perfis" value="${esc(b.secao)}"></label>
      <label>Camada<select id="sb-camada">${opcoesCamada(camadaDe(b))}</select></label><label>&nbsp;</label>
      <label>Aço<select id="sb-mat"><option value="">padrão (${esc(M.material_padrao || 'Aco')})</option>${Object.keys(ACOS).map(k => `<option ${k === b.material ? 'selected' : ''}>${esc(k)}</option>`).join('')}</select></label>
      <label>Função (ELS)<select id="sb-func">${[['', 'automática'], ['viga', 'viga (L/250)'], ['terca', 'terça (L/250)'], ['travessa', 'travessa de fechamento (L/250)'], ['viga_piso', 'viga de piso (L/350)'], ['viga_apoia_pilar', 'viga que apoia pilar (L/500)'], ['balanco', 'balanço (2L/250)'], ['pilar', 'pilar de galpão (H/300)'], ['pilar_andar', 'pilar de edifício, entre pisos (h/500)'], ['pilar_fechamento', 'pilar de fechamento (H/250)'], ['diagonal', 'diagonal / treliça (sem ELS)']].map(([k, t]) => `<option value="${k}" ${k === (b.funcao || '') ? 'selected' : ''}>${t}</option>`).join('')}</select></label>
      <label>Ly (${UN.l}) — flamb. em y'<input data-fl="Ly" value="${vUN(fl.Ly === undefined ? '' : UN.L(fl.Ly))}" placeholder="${fmt(UN.L(L), UN.dL(2))}"></label>
      <label>Lz (${UN.l}) — flamb. em z'<input data-fl="Lz" value="${vUN(fl.Lz === undefined ? '' : UN.L(fl.Lz))}" placeholder="${fmt(UN.L(L), UN.dL(2))}"></label>
      <label>Lt (${UN.l}) — torção<input data-fl="Lt" value="${vUN(fl.Lt === undefined ? '' : UN.L(fl.Lt))}" placeholder="${fmt(UN.L(L), UN.dL(2))}"></label>
      <label>Lb (${UN.l}) — FLT<input data-fl="Lb" value="${vUN(fl.Lb === undefined ? '' : UN.L(fl.Lb))}" placeholder="= Lz"></label>
      <label>Cb<input data-fl="Cb" value="${fl.Cb ?? ''}" placeholder="automático"></label>
      <label>Limite flecha L/<input id="sb-lim" value="${b.limite_flecha ?? ''}" placeholder="padrão" title="0 = não verificar a flecha desta barra"></label>
      <label title="Altura de aplicação da carga transversal, para a FLT. Superior (desestabilizante, ex.: telha sobre a terça): Cb / 1,4 (Helwig/AISC); em balanço Cb = 1,0 e Lb, Lt × 2,0 (AS 4100). Critério fora da NBR. Automático: superior em terças, centro nas demais.">Carga (FLT)<select id="sb-aplic">${[['', 'automático'], ['centro', 'no centro de torção'], ['superior', 'na mesa superior (desestab.)'], ['inferior', 'na mesa inferior']].map(([k, t]) => `<option value="${k}" ${k === (fl.aplicacao || '') ? 'selected' : ''}>${t}</option>`).join('')}</select></label>
      <label style="flex-direction:row;align-items:center;gap:4px" title="Tirante: nas combinações, se ficar comprimido sai da análise (rigidez axial nula). Ex.: contraventamento em X de barras redondas."><input type="checkbox" id="sb-trac" ${b.so_tracao ? 'checked' : ''}> só tração (tirante)</label>
      <label id="sb-lig" hidden title="Perfil composto (2L, 2LF, 2U, 2RED): distância entre chapas espaçadoras / ligações dos 2 perfis ao longo da barra. Verifica a/ri ≤ ½ da esbeltez máxima. Em 2LF e 2RED, sem a = 2 barras isoladas na compressão.">a (${UN.l}) — ligações<input data-fl="a" value="${vUN(fl.a === undefined ? '' : UN.L(fl.a))}" placeholder="não verificar"></label>
    </div><div id="sb-perfil" class="dica" style="margin-top:6px"></div></div>`;
  const d = RES && RES.ok && RES.dim[b.id];
  if (d && d.erro) h += `<div class="erro">${esc(d.erro)}</div>`;
  else if (d) {
    const razao = Math.max(d.razao, d.els ? d.els.razao : 0);
    const pill = razao > 1 ? '<span class="pill ruim">NÃO PASSA</span>' : (razao > 0.9 ? '<span class="pill al">OK (justo)</span>' : '<span class="pill ok">OK</span>');
    h += `<div class="cartao"><h3>Dimensionamento ${pill} <span class="dica">${esc(d.norma)}</span></h3>
      <div class="dica">ELU determinante: <b>${esc(d.verif)}</b> — ${esc(d.comb)} (x = ${fmt(UN.L(d.x), UN.dL(2))} ${UN.l})</div>
      <div class="barra-uso"><i style="width:${Math.min(100, d.razao * 100)}%;background:${corUso(d.razao)}"></i></div>
      <div class="verif">` + Object.entries(d.por_verif).sort((p, q) => q[1] - p[1]).map(([k, v]) => {
        const s = (d.sd_verif || {})[k], tip = s && typeof textoSd === 'function' ? ` title="${esc(textoSd(s))}"` : '';
        return `<span${tip}>${esc(k)}</span><b${tip} style="color:${corUso(v)}">${Math.round(v * 100)}%</b>`; }).join('') + `</div>`;
    if (d.els) h += `<div style="margin-top:6px" class="dica">ELS ${esc(d.els.tipo)}: <b>${fmt(d.els.desloc * 1000, 2)} mm</b> / limite L/${d.els.L_lim} → <b style="color:${corUso(d.els.razao)}">${Math.round(d.els.razao * 100)}%</b> (${esc(d.els.comb)})</div>`;
    const t = d.det;
    const envB = RES.relatorio && RES.relatorio.envoltoria && RES.relatorio.envoltoria[b.id];
    if (envB && typeof tabelaSdRd === 'function') {
      h += `<h4>Solicitante × resistente <span class="dica">(envoltória ELU)</span></h4><div class="rel">${tabelaSdRd(envB, t)}${pontoCritico(d)}</div>`;
    }
    h += `<h4>Detalhes da resistência</h4><div class="kv">
      <span>NcRd</span><span>${fmt(UN.F(t.NcRd), UN.dF(2))} ${UN.f} (${esc(t.modo_c)}; χ=${fmt(t.chi, 3)}; λ0=${fmt(t.lam0, 3)})</span>
      <span>NtRd</span><span>${fmt(UN.F(t.NtRd), UN.dF(2))} ${UN.f}</span>
      <span>MyRd</span><span>${fmt(UN.M(t.MyRd), UN.dL(UN.dF(3)))} ${UN.m} (${esc(t.modo_My)})</span>
      <span>MzRd</span><span>${fmt(UN.M(t.MzRd), UN.dL(UN.dF(3)))} ${UN.m}</span>
      <span>VzRd / VyRd</span><span>${fmt(UN.F(t.VzRd), UN.dF(2))} / ${fmt(UN.F(t.VyRd), UN.dF(2))} ${UN.f}</span>
      <span>Ne</span><span>${fmt(UN.F(t.Ne), UN.dF(1))} ${UN.f}</span>` +
      (t.Nl !== undefined && t.Nl !== null ? `<span>Nl / Ndist</span><span>${fmt(UN.F(t.Nl), UN.dF(1))} / ${t.Ndist === null ? '—' : fmt(UN.F(t.Ndist), UN.dF(1))} ${UN.f}</span>` : '') +
      `<span>Ly / Lz / Lt / Lb</span><span>${[t.comp.Ly, t.comp.Lz, t.comp.Lt, t.comp.Lb].map(v => fmt(UN.L(v), UN.dL(2))).join(' / ')} ${UN.l}${t.comp.L_trav ? ' <span class="dica" title="Lz, Lt e Lb medidos entre nós com travamento lateral (triângulos laranja)">▲ nós travados</span>' : ''}</span></div></div>`;  }
  if (d && !d.erro) h += cartaoTroca(b, d);
  if (DIAG && DIAG.barras[b.id]) {
    h += `<div class="cartao"><h3>Esforços <span class="dica">${esc($('#comb').selectedOptions[0]?.textContent || '')}</span></h3><div id="graficos"></div></div>`;
  }
  el.innerHTML = h;
  ligarTroca(b);
  // eventos
  $('#sb-secao').onchange = e => { b.secao = e.target.value.trim(); renderBarras(); alterado(); verPerfilMini(b.secao); };
  $('#sb-camada').onchange = e => { if (typeof salvarEstado === 'function') salvarEstado(); moverParaCamada(new Set([b.id]), e.target.value); aposMudarCamadas(); };
  $('#sb-mat').onchange = e => { if (e.target.value) b.material = e.target.value; else delete b.material; alterado(false); };
  $('#sb-func').onchange = e => { if (e.target.value) b.funcao = e.target.value; else delete b.funcao; alterado(false); };
  $('#sb-aplic').onchange = e => { b.flambagem = b.flambagem || {}; if (e.target.value) b.flambagem.aplicacao = e.target.value; else delete b.flambagem.aplicacao; alterado(false); };
  $('#sb-trac').onchange = e => { if (e.target.checked) b.so_tracao = true; else delete b.so_tracao; alterado(false); desenhar(); };
  $('#sb-lim').onchange = e => { const v = e.target.value.trim(); if (v) b.limite_flecha = num(v); else delete b.limite_flecha; alterado(false); };
  $$('[data-fl]', el).forEach(inp => inp.onchange = () => {
    b.flambagem = b.flambagem || {}; const v = inp.value.trim();
    if (v === '') delete b.flambagem[inp.dataset.fl];
    else b.flambagem[inp.dataset.fl] = inp.dataset.fl === 'Cb' ? num(v) : UN.iL(num(v));   // Cb e adimensional
    alterado(false);
  });
  verPerfilMini(b.secao);
  if (DIAG && DIAG.barras[b.id]) graficosBarra(DIAG.barras[b.id]);
}
// ------------------------------------------------ troca de perfil com prévia (painel Seleção)
// A prévia verifica os candidatos com os esforços ATUAIS da barra (servidor: /api/trocar_perfil).
// Aplicar troca o perfil e recalcula; o cartão mostra prévia × resultado real e as barras vizinhas que mudaram.
let TROCA = {aberta: null, lista: null, filtros: {filtro: 'mesmo_tipo', so_meus: false, h_max: '', b_max: '', so_ok: true}, feita: null};
const usoMax = d => d && !d.erro ? Math.max(d.razao, d.els ? d.els.razao : 0) : 0;
function cartaoTroca(b, d) {
  const F = TROCA.filtros, ft = TROCA.feita && TROCA.feita.barra === b.id ? TROCA.feita : null;
  let h = '';
  if (ft && RES && !DESATUALIZADO) {               // resultado da troca recém aplicada
    const real = usoMax(RES.dim[b.id]);
    const viz = Object.entries(RES.dim).filter(([id, x]) => +id !== b.id && ft.antes[id] !== undefined && Math.abs(usoMax(x) - ft.antes[id]) >= 0.05)
      .sort((p, q) => Math.abs(usoMax(q[1]) - ft.antes[q[0]]) - Math.abs(usoMax(p[1]) - ft.antes[p[0]]));
    h += `<div class="cartao"><h3>Troca aplicada <span class="dica">${esc(ft.de)} → ${esc(ft.para)}</span></h3>
      <div class="kv"><span>antes</span><span>${Math.round(ft.uso0 * 100)}%</span><span>prévia</span><span>${Math.round(ft.previa * 100)}%</span>
      <span>recalculado</span><span><b style="color:${corUso(real)}">${Math.round(real * 100)}%</b>${Math.abs(real - ft.previa) >= 0.05 ? ' <span class="dica">(diferiu da prévia: esforços redistribuídos)</span>' : ''}</span></div>` +
      (viz.length ? `<h4>Barras que mudaram ≥ 5%</h4><div class="kv">${viz.slice(0, 12).map(([id, x]) => `<span><a href="#" data-ir="${id}">barra ${id}</a></span><span>${Math.round(ft.antes[id] * 100)}% → <b style="color:${corUso(usoMax(x))}">${Math.round(usoMax(x) * 100)}%</b></span>`).join('')}</div>`
        : '<div class="dica">Nenhuma outra barra mudou 5% ou mais.</div>') +
      `<div class="dica" style="margin-top:4px">Ctrl+Z desfaz a troca (depois recalcule).</div></div>`;
  }
  const aberta = TROCA.aberta === b.id;
  h += `<div class="cartao"><h3>Trocar perfil ${aberta ? '' : `<button class="btn mini" id="tp-abrir">${usoMax(d) > 1 ? 'Sugerir perfil que passa…' : 'Trocar perfil…'}</button>`}</h3>`;
  if (!aberta) return h + '</div>';
  if (DESATUALIZADO) return h + '<div class="aviso">O modelo mudou depois do cálculo. Recalcule para a prévia usar os esforços atuais.</div></div>';
  h += `<div class="form">
      <label>Candidatos<select id="tp-filtro">${[['mesmo_tipo', 'mesmo tipo de perfil'], ['mesmo_grupo', 'mesmo grupo'], ['todos', 'todos os perfis']].map(([v, t]) => `<option value="${v}" ${F.filtro === v ? 'selected' : ''}>${t}</option>`).join('')}</select></label>
      <label>Altura máx. (mm)<input id="tp-h" inputmode="decimal" value="${esc(F.h_max)}" placeholder="livre"></label>
      <label>Largura máx. (mm)<input id="tp-b" inputmode="decimal" value="${esc(F.b_max)}" placeholder="livre"></label>
      <label style="flex-direction:row;align-items:center;gap:4px"><input type="checkbox" id="tp-meus" ${F.so_meus ? 'checked' : ''}> só meus perfis</label>
      <label style="flex-direction:row;align-items:center;gap:4px"><input type="checkbox" id="tp-ok" ${F.so_ok ? 'checked' : ''}> só os que passam</label>
    </div><div class="botoes"><button class="btn primario" id="tp-buscar">Buscar</button><button class="btn" id="tp-fechar">Fechar</button></div><div id="tp-lista">`;
  const L = TROCA.lista && TROCA.lista.barra === b.id ? TROCA.lista : null;
  if (L === 'buscando' || (TROCA.lista && TROCA.lista.buscando === b.id)) h += '<div class="dica">verificando candidatos… (perfis novos calculam a flambagem local/distorcional na 1ª vez)</div>';
  else if (L) {
    h += `<div class="${L.confiavel ? 'dica' : 'aviso'}" style="margin:6px 0">${L.confiavel
      ? 'Barra rotulada nas duas pontas: o esforço quase não muda com o perfil, a prévia é confiável.'
      : 'Barra contínua: um perfil mais rígido pode atrair mais esforço. Prévia aproximada, confirme pelo recálculo depois de aplicar.'}</div>`;
    const cs = L.candidatos.filter(c => !F.so_ok || c.ok);
    h += cs.length ? `<table class="tab tp"><thead><tr><th>perfil</th><th>kg/m</th><th>h×b mm</th><th>ELU</th><th>ELS</th><th></th></tr></thead><tbody>` +
      `<tr class="dica"><td>${esc(L.atual.nome)} (atual)</td><td>${fmt(L.atual.kg_m, 2)}</td><td></td><td style="color:${corUso(L.atual.razao)}">${Math.round(L.atual.razao * 100)}%</td><td>${Math.round((L.atual.els || 0) * 100)}%</td><td></td></tr>` +
      cs.map(c => `<tr title="${esc(c.verif + ' · ' + c.comb + ' · ' + c.norma)}"><td>${esc(c.nome)}</td><td>${fmt(c.kg_m, 2)}</td><td>${c.h ? Math.round(c.h) + '×' + Math.round(c.b) : ''}</td>
        <td style="color:${corUso(c.razao)}"><b>${Math.round(c.razao * 100)}%</b></td><td style="color:${corUso(c.els)}">${Math.round(c.els * 100)}%</td>
        <td><button class="btn mini" data-tp="${esc(c.nome)}">Aplicar</button></td></tr>`).join('') + '</tbody></table>'
      : '<div class="dica">Nenhum candidato com esses filtros.</div>';
    h += `<div class="dica" style="margin-top:4px">${L.candidatos.length} verificado(s) de ${L.total}, do mais leve ao mais pesado` +
      (L.nao_avaliados ? ` · ${L.nao_avaliados} mais pesado(s) não verificado(s)` : '') + (L.tempo_esgotado ? ' (tempo esgotado: refine os filtros)' : '') +
      '. Flechas da prévia corrigidas pela razão das inércias; peso próprio do perfil novo entra no recálculo.</div>';
  } else if (TROCA.lista && TROCA.lista.erro) h += `<div class="erro">${esc(TROCA.lista.erro)}</div>`;
  return h + '</div></div>';
}
function ligarTroca(b) {
  const el = $('#selecao');
  $$('[data-ir]', el).forEach(a => a.onclick = e => { e.preventDefault(); SEL = {tipo: 'barra', id: +a.dataset.ir}; if (window.CAD) { CAD.selB.clear(); CAD.selB.add(SEL.id); } renderSelecao(); desenhar(); });
  if ($('#tp-abrir')) $('#tp-abrir').onclick = () => { TROCA.aberta = b.id; renderSelecao(); if (!DESATUALIZADO) buscarTroca(b); };
  if (!$('#tp-buscar')) return;
  const F = TROCA.filtros;
  const lerF = () => { F.filtro = $('#tp-filtro').value; F.h_max = $('#tp-h').value.trim(); F.b_max = $('#tp-b').value.trim(); F.so_meus = $('#tp-meus').checked; F.so_ok = $('#tp-ok').checked; };
  $('#tp-buscar').onclick = () => { lerF(); buscarTroca(b); };
  $('#tp-fechar').onclick = () => { TROCA.aberta = null; renderSelecao(); };
  $('#tp-ok').onchange = () => { lerF(); renderSelecao(); };
  $$('[data-tp]', el).forEach(bt => bt.onclick = () => aplicarTroca(b, bt.dataset.tp));
}
async function buscarTroca(b) {
  const F = TROCA.filtros;
  TROCA.lista = {buscando: b.id}; renderSelecao();
  try {
    const r = await api('/api/trocar_perfil', {barra: b.id, filtro: F.filtro, so_meus: F.so_meus, h_max: num(F.h_max) || null, b_max: num(F.b_max) || null});
    TROCA.lista = r.ok === false ? {erro: r.erro} : r;
  } catch (e) { TROCA.lista = {erro: e.message}; }
  if (TROCA.aberta === b.id && SEL && SEL.id === b.id) renderSelecao();
}
async function aplicarTroca(b, nome) {
  const c = TROCA.lista && TROCA.lista.candidatos.find(x => x.nome === nome);
  const antes = {}; for (const [id, x] of Object.entries(RES.dim)) antes[id] = usoMax(x);
  TROCA.feita = {barra: b.id, de: b.secao, para: nome, uso0: usoMax(RES.dim[b.id]), previa: c ? Math.max(c.razao, c.els) : NaN, antes};
  if (typeof salvarEstado === 'function') salvarEstado();
  b.secao = nome; TROCA.aberta = null; TROCA.lista = null;
  renderBarras(); alterado(false);
  await calcular();
}
async function verPerfilMini(nome) {
  const el = $('#sb-perfil'); if (!el) return;
  try {
    const r = await api('/api/perfil?nome=' + encodeURIComponent(nome));
    const lig = $('#sb-lig'); if (lig) lig.hidden = !['2L', '2LF', '2U', '2RED'].includes(r.tipo);
    el.innerHTML = `${esc(r.tipo)} · A = ${fmt(r.props.A * 1e4)} cm² · Iy = ${fmt(r.props.Iy * 1e8, 1)} cm⁴ · Iz = ${fmt(r.props.Iz * 1e8, 1)} cm⁴ · ${fmt(r.props.massa)} kg/m`;
  } catch (e) { el.innerHTML = `<span style="color:#d64545">${esc(e.message)}</span>`; }
}
function renderSelNo(el) {
  const n = M.nos.find(x => x.id === SEL.id); if (!n) { el.innerHTML = ''; return; }
  const ap = apoioVet(n.apoio), nomes = ['ux', 'uy', 'uz', 'rx', 'ry', 'rz'];
  let h = `<div class="cartao"><h3>Nó ${n.id}</h3><div class="form">
    ${['x', 'y', 'z'].map(k => `<label>${k} (${UN.l})<input data-c="${k}" value="${vUN(UN.L(n[k]))}"></label>`).join('')}<label>&nbsp;</label>
    <div class="larga dica">Restrições (apoio):</div>
    <div class="larga" style="display:flex;gap:10px">${nomes.map((k, i) => `<label style="flex-direction:row;gap:3px;align-items:center"><input type="checkbox" data-r="${i}" ${ap[i] ? 'checked' : ''}>${k}</label>`).join('')}</div>
  </div></div>`;
  if (DIAG && DIAG.nos && DIAG.nos[n.id]) {
    const u = DIAG.nos[n.id];
    h += `<div class="cartao"><h3>Deslocamentos <span class="dica">${esc($('#comb').selectedOptions[0]?.textContent || '')}</span></h3><div class="kv">` +
      ['ux', 'uy', 'uz'].map((k, i) => `<span>${k}</span><span>${fmt(u[i] * 1000, 3)} mm</span>`).join('') +
      ['rx', 'ry', 'rz'].map((k, i) => `<span>${k}</span><span>${fmt(u[i + 3] * 1000, 3)} mrad</span>`).join('') + '</div>';
    const rr = DIAG.reacoes && DIAG.reacoes[n.id];
    if (rr) h += '<h4>Reações</h4><div class="kv">' + ['Fx', 'Fy', 'Fz', 'Mx', 'My', 'Mz'].map((k, i) =>
      `<span>${k}</span><span>${fmt(UN.E(k, rr[i]), UN.dF(3))} ${UN.rE(k)}</span>`).join('') + '</div>';
    h += '</div>';
  }
  if (RES && RES.ok && RES.reacoes_env && RES.reacoes_env[n.id]) {
    h += '<div class="cartao"><h3>Reações — envoltória ELU</h3><div class="kv">' + ['Fx', 'Fy', 'Fz', 'Mx', 'My', 'Mz'].map((k, i) => {
      const v = RES.reacoes_env[n.id][i]; return `<span>${k} (${UN.rE(k)})</span><span>${fmt(UN.E(k, v[0]), UN.dF(2))} / ${fmt(UN.E(k, v[2]), UN.dF(2))}</span>`; }).join('') + '</div></div>';
  }
  el.innerHTML = h;
  $$('[data-c]', el).forEach(inp => inp.onchange = () => { n[inp.dataset.c] = UN.iL(num(inp.value)); renderNos(); alterado(); });
  $$('[data-r]', el).forEach(inp => inp.onchange = () => {
    const v = apoioVet(n.apoio).slice(); v[+inp.dataset.r] = inp.checked ? 1 : 0;
    const nome = apoioNome(v); n.apoio = nome === 'personalizado' ? v : nome; renderNos(); alterado();
  });
}
function graficosBarra(e) {
  const el = $('#graficos'); if (!el) return;
  const env = DIAG.envoltoria;
  const comps = ['N', 'Vz', 'My', 'Vy', 'Mz', 'T'].filter(c => {
    const arrs = env ? [e[c + '_min'], e[c + '_max']] : [e[c]];
    return arrs.some(a => a.some(v => Math.abs(v) > 1e-6)) || ['N', 'Vz', 'My'].includes(c);
  });
  el.innerHTML = comps.map(c => `<canvas class="grafico" data-c="${c}"></canvas>`).join('');
  for (const cv of $$('canvas', el)) {
    const c = cv.dataset.c, r = cv.getBoundingClientRect(), d = window.devicePixelRatio || 1;
    cv.width = r.width * d; cv.height = r.height * d; const g = cv.getContext('2d'); g.setTransform(d, 0, 0, d, 0, 0);
    const W = r.width, H = r.height, x = e.x, L = x[x.length - 1];
    const series = env ? [[e[c + '_max'], '#2f6fd6'], [e[c + '_min'], '#d64545']] : [[e[c], '#2f6fd6']];
    let vm = 1e-9; for (const [s] of series) for (const v of s) vm = Math.max(vm, Math.abs(v));
    const X = v => 34 + (W - 44) * v / L, Y = v => H / 2 - (H / 2 - 14) * v / vm;
    g.strokeStyle = '#d0d5dd'; g.beginPath(); g.moveTo(34, H / 2); g.lineTo(W - 10, H / 2); g.stroke();
    for (const [s, cor] of series) {
      g.fillStyle = cor === '#2f6fd6' ? 'rgba(47,111,214,.15)' : 'rgba(214,69,69,.15)';
      g.beginPath(); g.moveTo(X(0), H / 2); x.forEach((xx, i) => g.lineTo(X(xx), Y(s[i]))); g.lineTo(X(L), H / 2); g.fill();
      g.strokeStyle = cor; g.lineWidth = 1.4; g.beginPath(); x.forEach((xx, i) => i ? g.lineTo(X(xx), Y(s[i])) : g.moveTo(X(xx), Y(s[i]))); g.stroke();
      let im = 0; s.forEach((v, i) => { if (Math.abs(v) > Math.abs(s[im])) im = i; });
      g.font = '10.5px Segoe UI'; g.fillStyle = cor; g.textAlign = 'center';
      g.fillText(fmt(UN.E(c, s[im]), UN.dF(2)), Math.min(W - 26, Math.max(50, X(x[im]))), Y(s[im]) + (s[im] >= 0 ? -3 : 11));
    }
    g.font = 'bold 11px Segoe UI'; g.fillStyle = '#344054'; g.textAlign = 'left';
    g.fillText(c, 6, 14); g.font = '10px Segoe UI'; g.fillStyle = '#98a2b3';
    g.fillText(UN.rE(c), 4, 27);
  }
}

// ============================================================ dimensionamento automatico
async function otimizarPerfis() {
  if (!M || !M.barras.length) return;
  if (!await confirmar('Dimensionamento automático: cada grupo de barras com o mesmo perfil passa para o perfil mais leve ' +
    'do mesmo tipo que atende ELU e ELS (a análise é refeita até os perfis não mudarem).\n\nContinuar?')) return;
  const porBarra = false;
  const btn = $('#btn-otimizar'); btn.disabled = true; status('Otimizando perfis… (refaz a análise a cada rodada)');
  try {
    const r = await api('/api/otimizar', {modelo: M, por_barra: porBarra});
    if (!r.ok) throw new Error(r.erro || 'falha na otimização');
    if (window.CAD) salvarEstado();                     // Ctrl+Z desfaz as trocas
    const sec = {}; for (const b of r.modelo.barras) sec[b.id] = b.secao;
    for (const b of M.barras) if (sec[b.id]) b.secao = sec[b.id];
    const tr = r.trocas.filter(t => t.de !== t.para);
    const linhas = tr.map(t => `${t.de} → ${t.para}  (barras ${t.barras.slice(0, 8).join(', ')}${t.barras.length > 8 ? '…' : ''}; taxa ${fmt(t.razao, 2)})`);
    const sem = r.sem_solucao.map(s => `sem perfil que atenda: ${s.grupo} (barras ${s.barras.slice(0, 8).join(', ')})`);
    alterado();
    await avisar(`${tr.length} troca(s) · ${r.iteracoes} rodada(s)${r.convergiu ? '' : ' (não convergiu — confira)'}\n` +
      `peso ${fmt(r.peso_antes, 1)} kg → ${fmt(r.peso_depois, 1)} kg\n\n` + [...linhas, ...sem].join('\n') +
      '\n\nDesfaça com Ctrl+Z se não quiser as trocas. Confira travamentos e ligações.');
    await calcular();
  } catch (e) { status(e.message, 'erro'); }
  finally { btn.disabled = false; }
}

// ============================================================ calculo e resultados
let CALC_SEQ = 0;                       // numero do ultimo pedido de calculo: resposta mais antiga e descartada
async function calcular() {
  if (!M) return;
  const seq = ++CALC_SEQ;
  const btn = $('#btn-calcular'); btn.disabled = true; status('Calculando… (perfis novos levam ~2 s na 1ª vez)');
  try {
    const r = await api('/api/calcular', {modelo: M});
    if (seq !== CALC_SEQ) return;
    if (!r.ok) {
      RES = null; status('Erro no cálculo', 'erro'); atualizarBarraVista();
      $('#resultados').innerHTML = `<div class="erro">${esc(r.erro)}</div>` + (r.texto ? `<pre class="dica">${esc(r.texto)}</pre>` : '');
      abrirAba('dir', 'resultados'); return;
    }
    RES = r; DESATUALIZADO = false; $('#desatualizado').hidden = true;
    preencherCombs(); renderResultados();
    REL.env = null; atualizarRelatorio();
    status(`${r.n_ok} barra(s) OK, ${r.n_falha} não passa(m) · peso ${fmt(r.peso_total, 1)} kg`);
    if ($('#modo').value === 'modelo') $('#modo').value = 'aproveitamento';
    await carregarDiag();
    if (seq !== CALC_SEQ) return;
    atualizarBarraVista();
    if ($('#recolher-ao-calcular').checked) { mostrarPainel('esquerda', false); mostrarPainel('direita', true); }
    abrirAba('dir', SEL ? 'selecao' : 'resultados');
    renderSelecao(); desenhar();
  } catch (e) { if (seq === CALC_SEQ) status(e.message, 'erro'); }
  finally { if (seq === CALC_SEQ) btn.disabled = false; }
}
function preencherCombs() {
  const s = $('#comb'), atual = s.value;
  if (!RES || !RES.ok) { s.innerHTML = '<option value="">— calcule —</option>'; return; }
  const grupos = {ELU: [], ELS: [], caso: []};
  for (const c of RES.combinacoes) grupos[c.tipo === 'ELU' ? 'ELU' : (c.tipo === 'caso' ? 'caso' : 'ELS')].push(c.nome);
  s.innerHTML = '<option value="__ENV_ELU__">Envoltória ELU</option>' +
    `<optgroup label="ELU (${grupos.ELU.length})">${grupos.ELU.map(n => `<option>${esc(n)}</option>`).join('')}</optgroup>` +
    `<optgroup label="ELS (${grupos.ELS.length})">${grupos.ELS.map(n => `<option>${esc(n)}</option>`).join('')}</optgroup>` +
    `<optgroup label="Casos de carga">${grupos.caso.map(n => `<option>${esc(n)}</option>`).join('')}</optgroup>`;
  if ([...s.options].some(o => o.value === atual)) s.value = atual;
}
async function carregarDiag() {
  if (!RES || !RES.ok) { DIAG = null; return; }
  const modo = $('#modo').value;
  let nome = $('#comb').value || '__ENV_ELU__';
  if (modo === 'deformada' && nome === '__ENV_ELU__') {
    const els = RES.combinacoes.find(c => c.tipo !== 'ELU' && c.tipo !== 'caso') || RES.combinacoes[0];
    nome = els.nome; $('#comb').value = nome;
  }
  try { DIAG = await api('/api/resultado', {nome, n: 21}); } catch (e) { DIAG = null; status(e.message, 'erro'); }
}
function renderResultados() {
  const el = $('#resultados');
  if (!RES || !RES.ok) return;
  const i2 = RES.info2;
  let h = `<div class="cartao"><h3>Resumo</h3><div class="kv">
    <span>Barras</span><span><b style="color:var(--ok)">${RES.n_ok} OK</b> · <b style="color:${RES.n_falha ? 'var(--ruim)' : 'inherit'}">${RES.n_falha} não passam</b></span>
    <span>Peso total</span><span>${fmt(RES.peso_total, 1)} kg (${fmt(UN.F(RES.peso_total * 0.00980665), UN.dF(2))} ${UN.f})</span>` +
    (i2 ? `<span>Deslocabilidade</span><span>${esc(i2.classe)} (B2 = ${fmt(i2.B2max, 3)})${i2.reducao < 1 ? ' · rigidez 80%' : ''}</span>` : '<span>Análise</span><span>1ª ordem</span>') +
    (RES.vento ? `<span>Vento</span><span>q = ${fmtP(RES.vento.q)} ${UN.p} · Vk = ${fmt(RES.vento.Vk, 1)} m/s</span>` : '') +
    `</div>${(RES.avisos || []).map(a => `<div class="aviso">${esc(a)}</div>`).join('')}</div>`;
  const linhas = Object.entries(RES.dim).map(([id, d]) => ({id: +id, d, r: d.erro ? 9 : Math.max(d.razao, d.els ? d.els.razao : 0)}))
    .sort((a, b) => b.r - a.r);
  h += '<table class="res"><thead><tr><th>barra</th><th>perfil</th><th>ELU</th><th>ELS</th><th></th></tr></thead><tbody>' +
    linhas.map(({id, d, r}) => d.erro ? `<tr data-b="${id}"><td>${id}</td><td>${esc(d.perfil)}</td><td colspan="3" style="color:var(--ruim)">erro</td></tr>` :
      `<tr data-b="${id}"><td>${id}</td><td>${esc(d.perfil)}</td><td style="color:${corUso(d.razao)};font-weight:600">${Math.round(d.razao * 100)}%</td>
      <td style="color:${d.els ? corUso(d.els.razao) : ''}">${d.els ? Math.round(d.els.razao * 100) + '%' : '—'}</td>
      <td>${r > 1 ? '<span class="pill ruim">✕</span>' : '<span class="pill ok">✓</span>'}</td></tr>`).join('') + '</tbody></table>';
  el.innerHTML = h;
  $$('tr[data-b]', el).forEach(tr => tr.onclick = () => selecionar({tipo: 'barra', id: +tr.dataset.b}, true));
}

// ============================================================ arquivos, modais, geradores
// paineis laterais = orelhas verticais na borda da tela. Uma aba por lado; clicar na orelha ativa fecha o painel.
const LADO = {esq: 'esquerda', dir: 'direita'};
function marcarOrelhas(grupo) {
  const a = $('#' + LADO[grupo]), vis = !a.classList.contains('recolhido');
  const ativo = $('.painel.ativo', a)?.dataset.painel;
  $$(`.orelhas[data-grupo="${grupo}"] .orelha`).forEach(b => b.classList.toggle('ativa', vis && b.dataset.aba === ativo));
}
// mostrar=false só troca a aba do painel, sem abri-lo se estiver fechado (ex.: clicar numa barra com o painel direito fechado)
function abrirAba(grupo, nome, mostrar = true) {
  if (nome === 'json') return abrirJson();               // o JSON agora é uma janela (links antigos #aba_esq=json)
  const a = $('#' + LADO[grupo]);
  if (!a || !$(`.painel[data-painel="${nome}"]`, a)) return;
  $$('.painel', a).forEach(p => p.classList.toggle('ativo', p.dataset.painel === nome));
  try { localStorage.setItem('cm_aba_' + grupo, nome); } catch (e) {}
  if (mostrar) mostrarPainel(LADO[grupo], true); else { marcarOrelhas(grupo); marcarEtapa(); }
  if (nome === 'acoes' && M) renderAcoes();
  if (nome === 'camadas' && M) renderCamadas();
  if (nome === 'calc' && typeof renderCalc === 'function') renderCalc();
}
function modal(titulo, corpo, onOk, txtOk = 'OK') {
  $('#modal .caixa').classList.remove('larga', 'json');
  $('#modal-titulo').textContent = titulo; $('#modal-corpo').innerHTML = corpo; $('#modal').hidden = false;
  $('#modal-ok').textContent = txtOk; $('#modal-ok').style.display = onOk ? '' : 'none';
  const fechar = () => { $('#modal').hidden = true; };
  $('#modal-cancelar').onclick = fechar;
  $('#modal-ok').onclick = async () => { try { if (await onOk() !== false) fechar(); } catch (e) { status(e.message, 'erro'); avisar(e.message); } };
  return fechar;
}
// janela JSON: edita uma cópia do modelo; só altera o modelo ao clicar Aplicar (Cancelar descarta).
// JSON com erro mostra a linha/coluna e a janela continua aberta.
function abrirJson() {
  if (!M) return;
  modal('Modelo em JSON', `<div class="dica" style="margin-bottom:6px">Edição avançada: vento, combinações manuais, opções, cargas variáveis (sempre em kN e m). Ctrl+Enter aplica.</div>
    <textarea id="json-texto" spellcheck="false"></textarea><div id="json-erro" class="erro"></div>`, () => {
    const ta = $('#json-texto'), txt = ta.value;
    let m;
    try { m = JSON.parse(txt); }
    catch (e) {
      const p = /position (\d+)/.exec(e.message), lc = /line (\d+) column (\d+)/.exec(e.message);
      let onde = '';
      if (lc) onde = ` (linha ${lc[1]}, coluna ${lc[2]})`;
      else if (p) { const ant = txt.slice(0, +p[1]).split('\n'); onde = ` (linha ${ant.length}, coluna ${ant[ant.length - 1].length + 1})`; }
      $('#json-erro').textContent = 'JSON inválido' + onde + ': ' + e.message;
      if (p) { ta.focus(); ta.setSelectionRange(+p[1], +p[1] + 1); }
      return false;
    }
    if (!m || typeof m !== 'object' || !Array.isArray(m.nos) || !Array.isArray(m.barras)) {
      $('#json-erro').textContent = 'O JSON precisa ser um objeto com as listas "nos" e "barras".'; return false;
    }
    if (window.CAD) salvarEstado();                     // Ctrl+Z desfaz o JSON aplicado
    carregarModelo(m, ARQ, true); status('JSON aplicado');
  }, 'Aplicar');
  $('#modal .caixa').classList.add('json');
  const ta = $('#json-texto');
  ta.value = JSON.stringify(M, null, 1);
  ta.addEventListener('input', () => { $('#json-erro').textContent = ''; });
  ta.addEventListener('keydown', e => {
    if (e.ctrlKey && e.key === 'Enter') { e.preventDefault(); $('#modal-ok').click(); }
    if (e.key === 'Tab') { e.preventDefault(); ta.setRangeText(' ', ta.selectionStart, ta.selectionEnd, 'end'); }
  });
  ta.focus(); ta.setSelectionRange(0, 0); ta.scrollTop = 0;
}
// painel lateral inteiro: mostrar/ocultar (Ctrl+B esquerdo, Ctrl+Shift+B direito)
function mostrarPainel(lado, mostrar, lembrar = true) {
  const a = $('#' + lado), dv = $(`.divisor[data-painel="${lado}"]`);
  const vis = mostrar ?? a.classList.contains('recolhido');
  const w0 = tela.clientWidth;
  a.classList.toggle('recolhido', !vis); dv.hidden = !vis;
  // painel direito: o desenho fica parado na tela (a tela só ganha/perde espaço à direita)
  if (lado === 'direita') { const w1 = tela.clientWidth; cam.px += (w0 - w1) / 2; }
  if (lado === 'direita' && lembrar) PAINEL_DIR_AUTO = false;      // aberto/fechado pelo usuário
  marcarOrelhas(lado === 'esquerda' ? 'esq' : 'dir');
  if (lembrar) try { localStorage.setItem('cm_oculto_' + lado, vis ? '' : '1'); } catch (e) {}
  desenhar(); marcarEtapa();
  return vis;
}
// painel direito automático: abre ao selecionar algo e fecha quando a seleção acaba
// (só fecha sozinho se foi aberto sozinho; se o usuário abriu pela orelha, fica aberto)
let PAINEL_DIR_AUTO = false;
function painelDirAuto(temSelecao) {
  const a = $('#direita'), fechado = a.classList.contains('recolhido');
  if (temSelecao && fechado) { abrirAba('dir', 'selecao', false); mostrarPainel('direita', true, false); PAINEL_DIR_AUTO = true; }
  else if (temSelecao && !fechado) abrirAba('dir', 'selecao', false);
  else if (!temSelecao && !fechado && PAINEL_DIR_AUTO && $('.painel.ativo', a)?.dataset.painel === 'selecao') { mostrarPainel('direita', false, false); PAINEL_DIR_AUTO = true; }
}
// controles da barra de vista que só fazem sentido em alguns modos
function atualizarBarraVista() {
  const modo = $('#modo').value;
  $('#comp').hidden = modo !== 'diagrama';
  $('.escala').hidden = !['diagrama', 'deformada'].includes(modo);
  $('#comb').hidden = !(RES && RES.ok);
}
// filtro das tabelas Nós/Barras: "3, 10-20" filtra ids; outro texto procura nas colunas; "só seleção" mostra o selecionado
function filtrarTabelas() {
  for (const inp of $$('[data-filtro]')) {
    const alvo = inp.dataset.filtro, q = inp.value.trim().toLowerCase();
    const soSel = $(`[data-so-sel="${alvo}"]`).checked;
    const ids = /^[\d\s,;-]+$/.test(q) ? q.split(/[\s,;]+/).filter(Boolean).map(t => {
      const [a, b] = t.split('-').map(Number); return [a, isNaN(b) ? a : b]; }) : null;
    const termos = ids ? [] : q.split(/\s+/).filter(Boolean).map(normPerfil);
    const n0 = inp.parentElement.querySelector('.n');
    if (!q && !soSel) { $$(`#${alvo} tr.filtrada`).forEach(tr => tr.classList.remove('filtrada')); if (n0) n0.textContent = ''; continue; }   // sem filtro: rápido
    let vis = 0, tot = 0;
    for (const tr of $$(`#${alvo} tbody tr`)) {
      tot++;
      const id = +tr.dataset.id;
      let ok = !soSel || tr.classList.contains('sel');
      if (ok && ids) ok = ids.some(([a, b]) => id >= Math.min(a, b) && id <= Math.max(a, b));
      if (ok && termos.length) {
        const txt = normPerfil($$('input,select', tr).map(e => e.tagName === 'SELECT' ? e.selectedOptions[0]?.textContent || '' : e.value).join(' | '));
        ok = termos.every(t => txt.includes(t));
      }
      tr.classList.toggle('filtrada', !ok); if (ok) vis++;
    }
    let n = n0;
    if (!n) { n = document.createElement('span'); n.className = 'n'; inp.parentElement.appendChild(n); }
    n.textContent = `${vis}/${tot}`;
  }
}
async function acaoAbrir() {
  const r = await api('/api/arquivos');
  const fechar = modal('Abrir modelo', `<div class="lista-arq">${r.arquivos.map(a => `<button data-a="${esc(a)}">${esc(a)}</button>`).join('') || '<div class="dica" style="padding:8px">Nenhum .json em exemplos/</div>'}</div>`);
  $$('#modal-corpo [data-a]').forEach(b => b.onclick = async () => {
    const m = await api('/api/modelo?arq=' + encodeURIComponent(b.dataset.a)); fechar(); carregarModelo(m.modelo, b.dataset.a);
    status('Aberto: ' + b.dataset.a);
  });
}
async function acaoImportar() {
  const r = await api('/api/lsf_recentes');
  modal('Importar projeto do mCalcLSF (.lsf)', `<div class="dica">Recentes do mCalcLSF:</div>
    <div class="lista-arq">${r.arquivos.map(a => `<button data-a="${esc(a)}">${esc(a)}</button>`).join('') || '<div class="dica" style="padding:8px">nenhum</div>'}</div>
    <div class="campo-linha" style="margin-top:8px"><input id="imp-caminho" placeholder="ou cole o caminho completo do .lsf"></div>`,
    async () => {
      const c = $('#imp-caminho').value.trim(); if (!c) return false;
      const m = await api('/api/importar_lsf', {caminho: c});
      carregarModelo(m.modelo, null); ARQ = 'importados/' + c.split(/[\\/]/).pop().replace(/\.lsf$/i, '') + '.json';
      $('#arquivo-atual').textContent = ARQ + ' (não salvo)'; renderSelecao();
    }, 'Importar');
  $$('#modal-corpo [data-a]').forEach(b => b.onclick = () => { $('#imp-caminho').value = b.dataset.a; $('#modal-ok').click(); });
}
function acaoSalvar() {
  if (!M) return;
  modal('Salvar modelo', `<div class="campo-linha"><span class="dica">exemplos/</span><input id="salvar-nome" value="${esc(ARQ || 'meu_modelo.json')}"></div>`,
    async () => {
      const nome = $('#salvar-nome').value.trim(); if (!nome) return false;
      const r = await api('/api/salvar', {arq: nome, modelo: M}); ARQ = r.arq;
      $('#arquivo-atual').textContent = ARQ; status('Salvo: exemplos/' + ARQ);
    }, 'Salvar');
}
// un: {campo: 'L' | 'Q' | 'P'} -> o campo e mostrado/lido na unidade escolhida (o gerador recebe kN e m)
function rotuloUN(t) { return t.replace(/\(m\)/g, `(${UN.l})`).replace(/kN\/m²/g, UN.p).replace(/kN\/m/g, UN.q); }
function formGerador(campos, un = {}) {
  return '<div class="form">' + campos.map(([k, t, v, op]) => op
    ? `<label>${t}<select data-g="${k}">${op.map(o => `<option ${o == v ? 'selected' : ''}>${o}</option>`).join('')}</select></label>`
    : `<label>${rotuloUN(t)}<input data-g="${k}" value="${esc(un[k] ? vUN(UN[un[k]](v)) : v)}" ${typeof v === 'string' && isNaN(+v) ? 'list="lista-perfis"' : ''}></label>`).join('') + '</div>';
}
function lerGerador(un = {}) {
  const p = {}; $$('#modal-corpo [data-g]').forEach(i => {
    const v = i.value, k = i.dataset.g, numerico = v !== '' && !isNaN(+String(v).replace(',', '.'));
    p[k] = numerico ? (un[k] ? UN['i' + un[k]](num(v)) : num(v)) : v;
  }); return p;
}
const UN_GALPAO = {vao: 'L', pe_direito: 'L', altura_cumeeira: 'L', espacamento: 'L', comprimento: 'L', telha: 'P', sobrecarga: 'P', trav_pilar: 'L', trav_viga: 'L'};
const UN_TRELICA = {vao: 'L', altura: 'L', altura_alta: 'L', carga_perm: 'Q', sobrecarga: 'Q', succao_vento: 'Q', lig_banzos: 'L', lig_alma: 'L'};
function acaoGalpao() {
  modal('Novo pórtico de galpão', formGerador([
    ['vao', 'Vão (m)', 12], ['pe_direito', 'Pé-direito (m)', 6], ['altura_cumeeira', 'Altura da cumeeira acima do beiral (m)', 0.6],
    ['espacamento', 'Espaçamento entre pórticos (m)', 5], ['comprimento', 'Comprimento do galpão (m)', 30],
    ['base', 'Base dos pilares', 'engaste', ['engaste', 'articulado']], ['divisoes_viga', 'Barras por água', 2],
    ['perfil_pilar', 'Perfil dos pilares', 'CA 250 x 85 x 25 x 3'], ['perfil_viga', 'Perfil das vigas', 'Ue 250 x 85 x 25 x 3'],
    ['aco', 'Aço', 'ZAR-250', Object.keys(ACOS)], ['telha', 'Telha + terças (kN/m²)', 0.12], ['sobrecarga', 'Sobrecarga (kN/m²)', 0.25],
    ['sc_area', 'Sobrecarga por m² de', 'projecao', ['projecao', 'inclinada']],
    ['trav_pilar', 'Travamento pilares — longarinas (m)', 2.5], ['trav_viga', 'Travamento vigas — terças (m)', 1.25],
    ['V0', 'Vento V0 (m/s) — 0 = sem vento', 35], ['categoria', 'Categoria (S2)', 'IV', ['I', 'II', 'III', 'IV', 'V']],
    ['grupo_S3', 'Grupo S3', 3, [1, 2, 3, 4, 5]], ['S1', 'S1', 1.0]], UN_GALPAO),
    async () => {
      const p = lerGerador(UN_GALPAO);
      if (p.V0 > 0) p.vento = {V0: p.V0, S1: p.S1, categoria: p.categoria, grupo_S3: p.grupo_S3};
      const r = await api('/api/gerar', {tipo: 'galpao', params: p}); carregarModelo(r.modelo, null); status('Galpão gerado — confira e clique em Calcular');
    }, 'Gerar');
}
// esquema da trelica (mesma geometria de calcmetal/geradores.py: trelica) - so para identificacao visual
function svgTrelica(p) {
  const uma = p.forma === 'Uma água', duas = p.forma === 'Duas águas';
  let n = Math.max(2, Math.min(40, Math.round(p.paineis) || 8)); n += n % 2;
  const v = p.vao > 0 ? p.vao : 12, h = Math.max(0, p.altura || 0);
  const h2 = (uma || duas) ? Math.max(h + 1e-6, p.altura_alta || h) : Math.max(h, 1e-3), altoDir = p.lado_alto !== 'esquerda';
  const zs = i => h + (h2 - h) * (duas ? 1 - Math.abs(i - n / 2) / (n / 2) : uma ? (altoDir ? i / n : 1 - i / n) : 0);
  // escala: o vao ocupa a largura; altura exagerada se a trelica for muito baixa (so ilustracao)
  const W = 220, H = 96, mx = 12, hmax = Math.max(...Array.from({length: n + 1}, (_, i) => zs(i)));
  const ex = (W - 2 * mx) / v, ez = Math.min(ex * Math.max(1, v / hmax / 5), (H - 30) / hmax);
  const X = i => mx + i * v / n * ex, Zi = 0, Y = z => H - 16 - z * ez;
  const inf = i => [X(i), Y(Zi)], sup = i => [X(i), Y(zs(i))], nula = i => zs(i) < 1e-6;
  const L = [], linha = (a, b, cls) => L.push(`<line x1="${a[0].toFixed(1)}" y1="${a[1].toFixed(1)}" x2="${b[0].toFixed(1)}" y2="${b[1].toFixed(1)}" class="${cls}"/>`);
  for (let i = 0; i < n; i++) { linha(inf(i), inf(i + 1), 'tr-bz'); linha(sup(i), sup(i + 1), 'tr-bz'); }
  const wmt = new Set([0, n, ...(nula(0) ? [1] : []), ...(nula(n) ? [n - 1] : [])]);
  for (let i = 0; i <= n; i++) if (!nula(i) && (p.tipo !== 'Warren' || wmt.has(i))) linha(inf(i), sup(i), 'tr-mt');
  for (let i = 0; i < n; i++) {
    if (nula(i) || nula(i + 1)) continue;
    const esq = i < n / 2;
    let a, b;
    if (p.tipo === 'Pratt') [a, b] = esq ? [sup(i), inf(i + 1)] : [inf(i), sup(i + 1)];
    else if (p.tipo === 'Howe') [a, b] = esq ? [inf(i), sup(i + 1)] : [sup(i), inf(i + 1)];
    else [a, b] = i % 2 === 0 ? [inf(i), sup(i + 1)] : [sup(i), inf(i + 1)];
    linha(a, b, 'tr-dg');
  }
  const apoio = (x, movel) => `<path d="M${x},${Y(0) + 1} l-6,9 h12 z" class="tr-ap"/>` + (movel ? `<line x1="${x - 7}" y1="${Y(0) + 13}" x2="${x + 7}" y2="${Y(0) + 13}" class="tr-ap"/>` : '');
  const leg = p.tipo === 'Pratt' ? 'diagonais descem para o centro' : p.tipo === 'Howe' ? 'diagonais sobem para o centro' : 'diagonais alternadas, montantes só nas pontas';
  return `<svg viewBox="0 0 ${W} ${H + 12}" width="100%" style="display:block" role="img" aria-label="Treliça ${esc(p.tipo)} ${esc(p.forma)}">
    <style>.tr-bz{stroke:#1d2939;stroke-width:2.2;stroke-linecap:round}.tr-dg{stroke:#2f6fd6;stroke-width:1.4;stroke-linecap:round}
    .tr-mt{stroke:#667085;stroke-width:1.2;stroke-linecap:round}.tr-ap{fill:#e4e7ec;stroke:#475467;stroke-width:1}.tr-lg{font:10px Segoe UI,Arial;fill:#667085}</style>
    ${L.join('')}${apoio(X(0), false)}${apoio(X(n), true)}
    <text x="${W / 2}" y="${H + 9}" text-anchor="middle" class="tr-lg">${esc(p.tipo)} · ${esc(leg)}</text></svg>`;
}
function acaoTrelica() {
  modal('Nova treliça plana', formGerador([
    ['forma', 'Forma', 'Banzos paralelos', ['Banzos paralelos', 'Uma água', 'Duas águas']], ['tipo', 'Tipo', 'Pratt', ['Pratt', 'Howe', 'Warren']],
    ['vao', 'Vão (m)', 12], ['paineis', 'Nº de painéis (par)', 8],
    ['altura', 'Altura (m)', 1.2], ['altura_alta', 'Altura no lado alto (m)', 2.0], ['lado_alto', 'Lado alto', 'direita', ['direita', 'esquerda']],
    ['banzo_sup', 'Banzo superior', 'Ue 100 x 50 x 17 x 2'], ['banzo_inf', 'Banzo inferior', 'Ue 100 x 50 x 17 x 2'],
    ['diagonal', 'Diagonais', 'U 75 x 40 x 2'], ['montante', 'Montantes', 'U 75 x 40 x 2'],
    ['lig_banzos', 'Compostos: ligações nos banzos a cada (m) — 0 = não informar', 0], ['lig_alma', 'Compostos: ligações em diagonais/montantes a cada (m)', 0],
    ['trav_banzo_inf', 'Banzo inferior: nós travados fora do plano (nº do painel, ex. "2 4 6"; vazio = só apoios)', ''],
    ['aco', 'Aço', 'ZAR-250', Object.keys(ACOS)],
    ['carga_perm', 'Carga permanente no banzo sup. (kN/m)', 0.6], ['sobrecarga', 'Sobrecarga (kN/m)', 1.25], ['sc_area', 'Sobrecarga por metro de', 'projecao', ['projecao', 'inclinada']], ['succao_vento', 'Sucção de vento (kN/m, p/ cima)', 0]], UN_TRELICA) +
    '<div class="dica" id="tr-dica" style="margin-top:8px"></div>' +
    '<div class="dica" style="margin-top:6px">Perfis compostos para banzos, diagonais e montantes: <b>2L 50x3 e8</b> (costas), <b>2LF 30x30x2 e20</b> (de frente), <b>2RED 10 e30</b> (2 barras redondas D10 a 30 mm), <b>2U 100x40x2</b>. No nome, e = afastamento livre entre os perfis (mm); no editor de perfis, informe a largura total E (pontos mais distantes). Sem ligações informadas, 2LF e 2RED comprimidos contam como 2 barras isoladas.</div>',
    async () => { const r = await api('/api/gerar', {tipo: 'trelica', params: lerGerador(UN_TRELICA)}); carregarModelo(r.modelo, null); status('Treliça gerada — confira e clique em Calcular'); }, 'Gerar');
  // campos e rotulos conforme a forma escolhida
  const campo = k => $(`#modal-corpo [data-g="${k}"]`), rotulo = (k, t) => { campo(k).parentNode.firstChild.textContent = t; };
  // ilustracao ao lado de "Tipo": ocupa a 2a coluna das duas primeiras linhas
  campo('tipo').parentNode.style.cssText = 'grid-column:1;grid-row:2';
  const ilu = document.createElement('div');
  ilu.id = 'tr-ilustracao'; ilu.style.cssText = 'grid-column:2;grid-row:1 / span 2;border:1px solid var(--borda);border-radius:6px;background:#fafbfc;padding:4px;display:flex;align-items:center';
  campo('forma').parentNode.parentNode.insertBefore(ilu, campo('tipo').parentNode.nextSibling);
  const atualizar = () => {
    const f = campo('forma').value, uma = f === 'Uma água', duas = f === 'Duas águas';
    campo('altura_alta').parentNode.style.display = (uma || duas) ? '' : 'none';   // (o CSS .form label anula o atributo hidden)
    campo('lado_alto').parentNode.style.display = uma ? '' : 'none';
    rotulo('altura', rotuloUN(uma ? 'Altura no lado baixo (m) — 0 = ponta triangular' : duas ? 'Altura nos apoios (m) — 0 = tesoura triangular' : 'Altura (m)'));
    rotulo('altura_alta', rotuloUN(duas ? 'Altura na cumeeira (m)' : 'Altura no lado alto (m)'));
    const v = num(campo('vao').value), h = num(campo('altura').value), h2 = num(campo('altura_alta').value);
    const L = duas ? v / 2 : v, inc = (uma || duas) && L > 0 ? (h2 - h) / L : 0;
    $('#tr-dica').textContent = (uma || duas) ? `Inclinação do banzo superior: ${fmt(inc * 100, 1)}% (${fmt(Math.atan(inc) * 180 / Math.PI, 1)}°)` +
      (duas ? ' · cumeeira no meio do vão' : '') : 'Banzos paralelos (horizontais).';
    ilu.innerHTML = svgTrelica({forma: f, tipo: campo('tipo').value, vao: v, altura: h, altura_alta: h2,
      lado_alto: campo('lado_alto').value, paineis: num(campo('paineis').value)});
  };
  ['forma', 'tipo', 'vao', 'altura', 'altura_alta', 'lado_alto', 'paineis'].forEach(k => {
    campo(k).addEventListener('input', atualizar); campo(k).addEventListener('change', atualizar); });
  atualizar();
}
function baixar(nome, txt, tipo = 'text/plain') {
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([txt], {type: tipo + ';charset=utf-8'})); a.download = nome; a.click();
}

// ============================================================ ligacoes
function ligar() {
  // orelhas: clicar abre o painel naquela aba; clicar de novo na aba já aberta fecha o painel
  $$('.orelhas').forEach(nav => $$('.orelha', nav).forEach(b => b.onclick = () => {
    const grupo = nav.dataset.grupo, a = $('#' + LADO[grupo]);
    const aberta = !a.classList.contains('recolhido') && $('.painel.ativo', a)?.dataset.painel === b.dataset.aba;
    if (aberta) mostrarPainel(LADO[grupo], false); else abrirAba(grupo, b.dataset.aba);
  }));
  try {   // restaura a aba e o estado (aberto/fechado) da última sessão
    for (const g of ['esq', 'dir']) { const n = localStorage.getItem('cm_aba_' + g); if (n) abrirAba(g, n, false); }
    for (const lado of ['esquerda', 'direita']) mostrarPainel(lado, !localStorage.getItem('cm_oculto_' + lado));
    $('#recolher-ao-calcular').checked = localStorage.getItem('cm_recolher_ao_calcular') === '1';
  } catch (e) {}
  marcarOrelhas('esq'); marcarOrelhas('dir');
  // sem seleção ao abrir: o painel Seleção começa fechado e passa a abrir/fechar sozinho
  if ($('#direita .painel.ativo')?.dataset.painel === 'selecao') { mostrarPainel('direita', false, false); PAINEL_DIR_AUTO = true; }
  $('#recolher-ao-calcular').onchange = e => { try { localStorage.setItem('cm_recolher_ao_calcular', e.target.checked ? '1' : ''); } catch (er) {} };
  // sub-abas do painel Modelo, faixa de cargas, etapas
  $$('.subabas [data-sub]').forEach(b => b.onclick = () => abrirSubaba(b.dataset.sub));
  let sub0 = 'barras'; try { sub0 = localStorage.getItem('cm_subaba') || 'barras'; } catch (e) {}
  abrirSubaba(sub0);
  $('#bc-dist').onclick = novaCargaBarra; $('#bc-forca').onclick = novaForca; $('#bc-nodal').onclick = novaCargaNodal;
  for (const id of ['#selo-vento', '#selo-pp', '#selo-pain']) $(id).onclick = () => { abrirCargas(); if (id === '#selo-pain') abrirSubaba('paineis'); };
  $$('#etapas [data-etapa]').forEach(b => b.onclick = () => irEtapa(b.dataset.etapa));
  // menu Exibir: abre/fecha no botão, fecha ao clicar fora
  $('#exibir-btn').onclick = () => { $('#exibir-menu').hidden = !$('#exibir-menu').hidden; };
  document.addEventListener('mousedown', e => { if (!e.target.closest('.exibir')) $('#exibir-menu').hidden = true; });
  // filtros das tabelas
  $$('[data-filtro]').forEach(i => i.addEventListener('input', filtrarTabelas));
  $$('[data-so-sel]').forEach(c => c.addEventListener('change', filtrarTabelas));
  $$('[data-filtro]').forEach(i => i.addEventListener('keydown', e => { if (e.key === 'Escape') { i.value = ''; filtrarTabelas(); } }));
  if ($('#localizar')) $('#localizar').addEventListener('keydown', e => {
    e.stopPropagation();                       // não dispara atalhos do desenho (B, L, Esc…) enquanto digita
    if (e.key === 'Enter') { e.preventDefault(); localizar(e.target.value); }
    else if (e.key === 'Escape') { e.target.value = ''; e.target.blur(); }
  });
  $('#btn-medir').onclick = () => { if (window.CAD) { CAD.iniciar('DIST'); $('#cmd-input').focus(); } };
  $$('[data-vista]').forEach(b => b.onclick = () => b.dataset.vista === 'ajustar' ? (ajustar(), desenhar()) : vista(b.dataset.vista));
  const acoes = {abrir: acaoAbrir, importar: acaoImportar, salvar: acaoSalvar, calcular, otimizar: otimizarPerfis, 'novo-galpao': acaoGalpao, 'novo-trelica': acaoTrelica,
    'novo-vazio': () => carregarModelo({nos: [], barras: [], cargas_barras: [], cargas_nodais: []}, null), json: abrirJson};
  $$('[data-acao]').forEach(b => b.onclick = () => Promise.resolve().then(() => (acoes[b.dataset.acao] || (window.ACOES_EXTRA || {})[b.dataset.acao])()).catch(e => status(e.message, 'erro')));
  // Menus (ex.: Novo): abrem/fecham com clique; fecham ao escolher um item, ao clicar fora ou com Esc.
  const fecharMenus = () => $$('.menu.aberto').forEach(mn => mn.classList.remove('aberto'));
  $$('.menu').forEach(mn => mn.querySelector(':scope > .btn').onclick = e => {
    e.stopPropagation(); const abrir = !mn.classList.contains('aberto'); fecharMenus(); mn.classList.toggle('aberto', abrir); });
  document.addEventListener('click', fecharMenus);
  // Esc fecha o menu aberto; se houver janela de dialogo aberta, Esc = Cancelar.
  document.addEventListener('keydown', e => {
    if (e.key !== 'Escape') return;
    if ($('.menu.aberto')) { e.preventDefault(); e.stopPropagation(); fecharMenus(); return; }
    if (!$('#modal').hidden) { e.preventDefault(); e.stopPropagation(); $('#modal-cancelar').click(); }
  }, true);
  $('#modo').onchange = async () => { atualizarBarraVista(); if (!['modelo', 'aproveitamento', 'solido'].includes($('#modo').value)) await carregarDiag(); renderSelecao(); desenhar(); };
  $('#comb').onchange = async () => { await carregarDiag(); renderSelecao(); desenhar(); };
  for (const id of ['#comp', '#escala', '#ver-ids-nos', '#ver-ids-barras', '#ver-cargas', '#ver-cotas', '#caso-cargas', '#ver-valores-diag', '#ver-secoes']) $(id).addEventListener('input', desenhar);
  ligarPerfis();
  ligarDivisores();
  $('#camada-atual').onchange = e => { M.camada_atual = e.target.value; preencherCamadaAtual(); renderCamadas(); status(`Camada atual: ${M.camada_atual} — as barras novas entram nela`); };
  // unidades da interface: ao trocar, redesenha tudo (o modelo continua em kN e m)
  $('#un-forca').value = UN.forca; $('#un-comp').value = UN.comp;
  $('#un-forca').onchange = $('#un-comp').onchange = () => UN.definir($('#un-forca').value, $('#un-comp').value);
  UN.aoMudar(() => {
    if (!M) return;
    renderTudo(); renderSelecao();
    if (RES && RES.ok) { renderResultados(); if (typeof atualizarRelatorio === 'function') atualizarRelatorio(); }
    if (typeof atualizarStatus === 'function') atualizarStatus();
    desenhar(); status(`Unidades: ${UN.f} e ${UN.l} (derivadas: ${UN.q}, ${UN.m}, ${UN.p})`);
  });
  $('#rel-janela').onclick = () => abrirRelatorioJanela();
  $('#rel-html').onclick = () => baixarRelatorioHTML();
  if ($('#rel-pdf')) $('#rel-pdf').onclick = () => abrirRelatorioJanela(true);
  $('#baixar-rel').onclick = () => RES && baixar((ARQ || 'modelo').replace(/\.json$/, '').split('/').pop() + '_relatorio.txt', RES.texto);
  window.addEventListener('resize', desenhar);
  window.addEventListener('keydown', e => {
    if (e.ctrlKey && e.key.toLowerCase() === 's') { e.preventDefault(); acaoSalvar(); }
    if (e.key === 'F5') { e.preventDefault(); calcular(); }
    if (e.ctrlKey && !e.shiftKey && e.key.toLowerCase() === 'f') { e.preventDefault(); const i = $('#localizar'); if (i) { i.focus(); i.select(); } }
    if (e.ctrlKey && !e.altKey && e.key.toLowerCase() === 'b') { e.preventDefault(); mostrarPainel(e.shiftKey ? 'direita' : 'esquerda'); }
  });
}
// ============================================================ perfis: navegador + perfis do usuario
const PERFIS = {itens: [], grupos: [], familias: [], meus: {}, sel: null};
const normPerfil = s => String(s).toLowerCase().replace(/,/g, '.').replace(/\s*[x×]\s*/g, 'x').replace(/\s+/g, '');

async function carregarPerfis() {
  const [p, f] = await Promise.all([api('/api/perfis'), api('/api/familias')]);
  PERFIS.itens = p.itens.map(i => ({...i, chave: normPerfil(i.nome)}));
  PERFIS.grupos = p.grupos; PERFIS.familias = f.familias; PERFIS.meus = f.meus;
  for (const k of Object.keys(GEO)) delete GEO[k];          // perfis do usuario podem ter mudado
  $('#lista-perfis').innerHTML = p.nomes.map(n => `<option value="${esc(n)}">`).join('');
  const sg = $('#perfil-grupo'), atual = sg.value;
  const grupos = ['Meus perfis', ...p.grupos, 'Outros'].filter(g => PERFIS.itens.some(i => i.grupo === g));
  sg.innerHTML = '<option value="">Todas as famílias</option>' + grupos.map(g => {
    const fams = [...new Set(PERFIS.itens.filter(i => i.grupo === g).map(i => i.familia))].filter(x => x !== '★');
    return `<option value="g:${esc(g)}">${esc(g)}</option>` + (fams.length > 1 ? fams.map(x => `<option value="f:${esc(x)}">   · ${esc(x)}</option>`).join('') : '');
  }).join('');
  if ([...sg.options].some(o => o.value === atual)) sg.value = atual;
  listarPerfis();
}

function listarPerfis() {
  const q = $('#perfil-busca').value.trim().toLowerCase().split(/\s+/).map(normPerfil).filter(Boolean);
  const g = $('#perfil-grupo').value;
  const filtrados = PERFIS.itens.filter(i =>
    (!g || (g.startsWith('g:') ? i.grupo === g.slice(2) : i.familia === g.slice(2))) && q.every(t => i.chave.includes(t)));
  const LIM = 400, el = $('#perfil-lista');
  let h = '', grupo = null;
  for (const i of filtrados.slice(0, LIM)) {
    if (i.grupo !== grupo) { grupo = i.grupo; h += `<h5>${esc(grupo)}</h5>`; }
    h += `<div class="it${i.nome === PERFIS.sel ? ' sel' : ''}" data-nome="${esc(i.nome)}"><span class="fam">${esc(i.familia)}</span>${esc(i.nome)}</div>`;
  }
  if (filtrados.length > LIM) h += `<div class="mais">… mais ${filtrados.length - LIM} — refine a busca</div>`;
  if (!filtrados.length) h = `<div class="mais">Nenhum perfil da lista corresponde. Tecle <b>Enter</b> para calcular "${esc($('#perfil-busca').value.trim())}" mesmo assim (qualquer dimensão é aceita), ou crie um com <b>+ Meu perfil</b>.</div>`;
  el.innerHTML = h;
  $('#perfil-cont').textContent = `${filtrados.length} de ${PERFIS.itens.length}`;
}

function tabelaProps(r) {
  const p = r.props;
  const linhas = [['A', p.A * 1e4, 'cm²'], ['massa', p.massa, 'kg/m'], ['peso', r.peso, 'kN/m'], ['Iy', p.Iy * 1e8, 'cm⁴'], ['Iz', p.Iz * 1e8, 'cm⁴'],
    ['Wy', p.Wy * 1e6, 'cm³'], ['Wz', p.Wz * 1e6, 'cm³'], ['ry', p.ry * 100, 'cm'], ['rz', p.rz * 100, 'cm'], ['J', p.J * 1e8, 'cm⁴'],
    ['Cw', p.Cw * 1e12, 'cm⁶'], ['y0', p.y0 * 100, 'cm'], ['r0', p.r0 * 100, 'cm'], ['α', p.alpha, '°']];
  return `<div class="perfil-svg">${r.svg}</div><div class="kv">${linhas.map(([k, v, u]) => `<span>${k}</span><span>${fmt(v, 3)} ${u}</span>`).join('')}</div>
    <div class="dica" style="margin-top:6px">○ centroide · <span style="color:#f2a541">■</span> centro de cisalhamento · tracejado: eixos principais
    (<span style="color:#d1495b">y'</span>, <span style="color:#2e933c">z'</span>)</div>`;
}

async function verPerfil(nome) {
  nome = (nome || $('#perfil-busca').value).trim(); if (!nome) return;
  PERFIS.sel = nome; $$('#perfil-lista .it').forEach(d => d.classList.toggle('sel', d.dataset.nome === nome));
  const el = $('#perfil-resultado'); el.innerHTML = '<span class="dica">carregando…</span>';
  try {
    const r = await api('/api/perfil?nome=' + encodeURIComponent(nome));
    const meu = PERFIS.meus[nome];
    el.innerHTML = `<div class="cartao"><h3>${esc(r.nome)}</h3><div class="dica">${esc(r.tipo)} · ${esc(r.fonte)}</div>${tabelaProps(r)}
      <div class="botoes">${M && M.barras.length ? '<button class="btn" id="pf-aplicar">Usar nas barras selecionadas / próximas</button>' : ''}
      ${meu ? '<button class="btn" id="pf-editar">Editar</button><button class="btn perigo" id="pf-excluir">Excluir</button>'
            : '<button class="btn" id="pf-copiar">Criar meu perfil a partir deste</button>'}</div></div>`;
    if ($('#pf-aplicar')) $('#pf-aplicar').onclick = () => aplicarPerfilSelecao(r.nome);
    if ($('#pf-editar')) $('#pf-editar').onclick = () => abrirEditorPerfil({nome, ...meu}, true);
    if ($('#pf-excluir')) $('#pf-excluir').onclick = () => excluirPerfil(nome);
    if ($('#pf-copiar')) $('#pf-copiar').onclick = () => abrirEditorPerfil(perfilParaEditor(r), false);
  } catch (e) { el.innerHTML = `<div class="erro">${esc(e.message)}</div>`; }
}

function aplicarPerfilSelecao(nome) {
  if (window.CAD) {
    CAD.perfilAtual = nome;
    if (CAD.selB && CAD.selB.size) {
      if (typeof salvarEstado === 'function') salvarEstado();
      for (const b of M.barras) if (CAD.selB.has(b.id)) b.secao = nome;
      renderBarras(); alterado(); renderSelecao();
      return status(`Perfil ${nome} aplicado a ${CAD.selB.size} barra(s).`);
    }
    if (typeof atualizarStatus === 'function') atualizarStatus();
  }
  status(`Perfil ${nome} definido para as próximas barras (comando B).`);
}

// tenta preencher o editor a partir de um perfil existente (familia + dimensoes do nome)
function perfilParaEditor(r) {
  const mapa = {Ue: 'Ue', U: 'U', Ze: 'Ze', Z: 'Z', Cr: 'Cr', L: 'L', TR: 'TR', CA: 'CA', IE: 'IE', '2L': '2L', '2LF': '2LF', '2U': '2U', '2RED': '2RED', CU: 'CU', TC: 'TUBO', RET: 'RET', RED: 'RED', 'U lam': 'ULAM', 'L lam': 'LLM', T: 'T'};
  let familia = mapa[r.tipo] || (['W', 'HP', 'IPE', 'HE', 'HL', 'HD', 'CS', 'CVS', 'VS', 'I', 'I lam'].includes(r.tipo) ? 'I' : 'Ue');
  const nums = (r.nome.replace(/,/g, '.').replace(/^\s*2(?=\s*(LF|RED|L|U))/i, '').match(/\d+(\.\d+)?/g) || []).map(Number);
  const fam = PERFIS.familias.find(f => f.id === familia);
  if (['2L', '2LF'].includes(familia) && nums.length === 2) nums.splice(1, 0, nums[0]);   // b x t -> abas iguais
  if (['2L', '2LF', '2U'].includes(familia) && nums.length === 3) nums.push(0);          // sem afastamento
  if (familia === '2RED' && nums.length === 1) nums.push(0);
  // no nome o 'e' e o afastamento livre; no editor o campo e a largura total E (pontos mais distantes)
  if (['2L', '2LF', '2U'].includes(familia) && nums.length === 4 && nums[3] > 0) nums[3] = +(nums[3] + 2 * nums[1]).toFixed(3);
  if (familia === '2RED' && nums.length === 2 && nums[1] > 0) nums[1] = +(nums[1] + 2 * nums[0]).toFixed(3);
  let dims = nums.length === fam.campos.length ? nums : fam.campos.map(() => '');
  if (familia === 'TR' && nums.length === 2) dims = [nums[0], nums[0], nums[1]];
  return {nome: r.nome + ' (meu)', familia, dims};
}

function abrirEditorPerfil(dados, editando) {
  dados = dados || {nome: '', familia: 'Ue', dims: []};
  const ed = $('#perfil-editor'); ed.hidden = false;
  const opcoes = PERFIS.familias.map(f => `<option value="${f.id}" ${f.id === dados.familia ? 'selected' : ''}>${esc(f.id)} — ${esc(f.rotulo)}</option>`).join('');
  ed.innerHTML = `<div class="cartao"><h3>${editando ? 'Editar' : 'Novo'} perfil</h3>
    <div class="form"><label class="larga">Nome (como vai aparecer nas barras)<input id="pe-nome" value="${esc(dados.nome)}" placeholder="ex.: Ue 200x75x20x2 especial"></label>
    <label class="larga">Família<select id="pe-fam">${opcoes}</select></label><div class="larga form" id="pe-dims"></div></div>
    <div id="pe-previa" class="dica" style="margin-top:8px">preencha as dimensões…</div>
    <div class="botoes"><button class="btn primario" id="pe-salvar">Salvar perfil</button><button class="btn" id="pe-cancelar">Cancelar</button></div></div>`;
  const nomeOriginal = editando ? dados.nome : null;
  const campos = () => {
    const f = PERFIS.familias.find(x => x.id === $('#pe-fam').value);
    $('#pe-dims').innerHTML = f.campos.map((c, i) => `<label>${esc(c)} (mm)<input data-d="${i}" inputmode="decimal" value="${dados.familia === f.id && dados.dims[i] !== undefined ? dados.dims[i] : ''}"></label>`).join('') +
      (f.ri ? `<label>raio interno ri (mm)<input id="pe-ri" inputmode="decimal" placeholder="padrão = t" value="${dados.familia === f.id && dados.ri ? dados.ri : ''}"></label>` : '');
    $$('#pe-dims input').forEach(i => i.addEventListener('input', previa));
    previa();
  };
  const ler = () => ({nome: $('#pe-nome').value.trim(), familia: $('#pe-fam').value,
    dims: $$('#pe-dims [data-d]').map(i => num(i.value)), ri: $('#pe-ri') && $('#pe-ri').value.trim() ? num($('#pe-ri').value) : null});
  let tm = null;
  function previa() {
    clearTimeout(tm);
    tm = setTimeout(async () => {
      const d = ler(), el = $('#pe-previa');
      const fam = PERFIS.familias.find(x => x.id === d.familia);   // afastamento 'e' dos compostos pode ser 0
      if (d.dims.some((v, i) => !(v > 0) && !(v === 0 && /^[eE] /.test(fam.campos[i])))) { el.innerHTML = 'preencha as dimensões…'; return; }
      try { const r = await api('/api/perfil_previa', d); el.innerHTML = tabelaProps(r); }
      catch (e) { el.innerHTML = `<div class="erro">${esc(e.message)}</div>`; }
    }, 250);
  }
  $('#pe-fam').onchange = campos;
  $('#pe-cancelar').onclick = () => { ed.hidden = true; ed.innerHTML = ''; };
  $('#pe-salvar').onclick = async () => {
    const d = ler();
    if (!d.nome) return status('Dê um nome ao perfil', 'erro');
    if (!editando && PERFIS.meus[d.nome] && !await confirmar(`Já existe "${d.nome}". Substituir?`)) return;
    if (!PERFIS.meus[d.nome] && PERFIS.itens.some(i => i.nome === d.nome) &&
        !await confirmar(`"${d.nome}" é o nome de um perfil do catálogo. O seu perfil vai substituí-lo em todos os modelos. Continuar?`)) return;
    try {
      const r = await api('/api/perfil_salvar', d);
      let renomeadas = 0;
      if (nomeOriginal && nomeOriginal !== r.nome) {
        await api('/api/perfil_excluir', {nome: nomeOriginal});
        // perfil renomeado: as barras do modelo que usavam o nome antigo passam a usar o novo
        // (senao o nome antigo seria lido como perfil generico do catalogo, ex.: 2L encostadas)
        if (M) for (const b of M.barras) if (b.secao === nomeOriginal) { b.secao = r.nome; renomeadas++; }
        if (renomeadas) renderBarras();
      }
      ed.hidden = true; ed.innerHTML = '';
      await carregarPerfis(); $('#perfil-busca').value = ''; $('#perfil-grupo').value = 'g:Meus perfis'; listarPerfis();
      verPerfil(r.nome); status(`Perfil "${r.nome}" salvo.` + (renomeadas ? ` ${renomeadas} barra(s) passaram a usar o novo nome.` : ''));
      if (M && M.barras.some(b => b.secao === r.nome)) alterado();
    } catch (e) { status(e.message, 'erro'); }
  };
  campos();
  ed.scrollIntoView({block: 'nearest'}); $('#pe-nome').focus();
}

async function excluirPerfil(nome) {
  const usado = M && M.barras.filter(b => b.secao === nome).length;
  if (!await confirmar(`Excluir o perfil "${nome}"?` + (usado ? `\nAtenção: ${usado} barra(s) deste modelo usam esse perfil.` : ''))) return;
  try {
    await api('/api/perfil_excluir', {nome}); PERFIS.sel = null;
    await carregarPerfis(); $('#perfil-resultado').innerHTML = '<span class="dica">Perfil excluído.</span>'; status(`Perfil "${nome}" excluído.`);
  } catch (e) { status(e.message, 'erro'); }
}

// ---------------------------------------------------------- paineis laterais redimensionaveis (largura lembrada no navegador)
function ligarDivisores() {
  const PADRAO = {esquerda: 410, direita: 380}, MIN = 220;
  const aplicar = (lado, w) => {
    const max = Math.max(MIN, window.innerWidth - 320 - 60 - (lado === 'esquerda' ? $('#direita').offsetWidth : $('#esquerda').offsetWidth));
    w = Math.round(Math.min(max, Math.max(MIN, w)));
    $('#' + lado).style.width = w + 'px';
    return w;
  };
  for (const lado of ['esquerda', 'direita']) {
    try { const w = +localStorage.getItem('calcmetal.largura.' + lado); if (w) aplicar(lado, w); } catch (e) { /* sem armazenamento */ }
  }
  $$('.divisor').forEach(dv => {
    const lado = dv.dataset.painel;
    dv.addEventListener('mousedown', e => {
      if (e.button !== 0) return; e.preventDefault();
      const x0 = e.clientX, w0 = $('#' + lado).offsetWidth;
      dv.classList.add('ativo'); document.body.classList.add('redimensionando');
      let quadro = 0;
      const mover = ev => {
        const dx = ev.clientX - x0;
        aplicar(lado, lado === 'esquerda' ? w0 + dx : w0 - dx);
        if (!quadro) quadro = requestAnimationFrame(() => { quadro = 0; desenhar(); });
      };
      const soltar = () => {
        window.removeEventListener('mousemove', mover); window.removeEventListener('mouseup', soltar);
        dv.classList.remove('ativo'); document.body.classList.remove('redimensionando');
        try { localStorage.setItem('calcmetal.largura.' + lado, $('#' + lado).offsetWidth); } catch (e) { /* ignora */ }
        desenhar(); if (SEL) renderSelecao();          // graficos do painel se ajustam a nova largura
      };
      window.addEventListener('mousemove', mover); window.addEventListener('mouseup', soltar);
    });
    dv.addEventListener('dblclick', () => {
      aplicar(lado, PADRAO[lado]);
      try { localStorage.removeItem('calcmetal.largura.' + lado); } catch (e) { /* ignora */ }
      desenhar(); if (SEL) renderSelecao();
    });
  });
}

function ligarPerfis() {
  const busca = $('#perfil-busca');
  busca.addEventListener('input', listarPerfis);
  busca.addEventListener('keydown', e => {
    if (e.key === 'Enter') { const p = $('#perfil-lista .it'); const exato = PERFIS.itens.find(i => i.chave === normPerfil(busca.value));
      verPerfil(exato ? exato.nome : (p && $$('#perfil-lista .it').length === 1 ? p.dataset.nome : busca.value)); }
    if (e.key === 'Escape') { busca.value = ''; listarPerfis(); }
    if (e.key === 'ArrowDown') { e.preventDefault(); const p = $('#perfil-lista .it'); if (p) verPerfil(p.dataset.nome); $('#perfil-lista').focus(); }
  });
  $('#perfil-lista').addEventListener('click', e => { const it = e.target.closest('.it'); if (it) verPerfil(it.dataset.nome); });
  $('#perfil-lista').addEventListener('keydown', e => {
    if (!['ArrowDown', 'ArrowUp'].includes(e.key)) return; e.preventDefault();
    const its = $$('#perfil-lista .it'), i = its.findIndex(d => d.classList.contains('sel'));
    const n = its[Math.max(0, Math.min(its.length - 1, i + (e.key === 'ArrowDown' ? 1 : -1)))];
    if (n) { verPerfil(n.dataset.nome); n.scrollIntoView({block: 'nearest'}); }
  });
  $('#perfil-grupo').onchange = listarPerfis;
  $('#perfil-limpar').onclick = () => { busca.value = ''; $('#perfil-grupo').value = ''; listarPerfis(); busca.focus(); };
  $('#perfil-novo').onclick = () => abrirEditorPerfil(null, false);
  // campos de perfil com sugestoes (barras, selecao, geradores): ao entrar no campo seleciona o texto,
  // assim basta digitar para pesquisar outro perfil (antes a lista ficava filtrada pelo valor atual)
  document.addEventListener('focusin', e => { const t = e.target; if (t.matches && t.matches('input[list="lista-perfis"]')) setTimeout(() => t.select(), 0); });
}

async function iniciar() {
  ligar();
  try {
    const [, a] = await Promise.all([carregarPerfis(), api('/api/acos')]);
    ACOS = a.acos;
  } catch (e) { status('Falha ao carregar listas: ' + e.message, 'erro'); }
  try {
    const v = await api('/api/vivo?desde=-1');          // pagina recarregada: volta ao ultimo modelo (UI ou Claude)
    VIVO_V = v.versao;                                  // base do controle otimista (versao_base)
    if (v.modelo) { VIVO_APLICANDO = true; try { carregarModelo(v.modelo, v.arq); } finally { VIVO_APLICANDO = false; } }
    else { const m = await api('/api/modelo?arq=portico_galpao.json'); carregarModelo(m.modelo, 'portico_galpao.json'); }
    status('Pronto · botão direito arrasta = girar · meio = mover · roda = zoom · F5 calcula · digite B para desenhar barras');
  } catch (e) { carregarModelo({nos: [], barras: []}, null); }
  // automacao opcional via URL: #arq=...&calc&modo=diagrama&comp=My&sel=3&vista=xz
  const h = new URLSearchParams(location.hash.slice(1));
  if (h.get('arq')) { const m = await api('/api/modelo?arq=' + encodeURIComponent(h.get('arq'))); carregarModelo(m.modelo, h.get('arq')); }
  if (h.get('un')) { const [f, l] = h.get('un').split(','); UN.definir(f, l); $('#un-forca').value = UN.forca; $('#un-comp').value = UN.comp; }   // ex.: #un=kgf,cm
  if (h.get('aba_esq')) abrirAba('esq', h.get('aba_esq'));
  if (h.has('vento')) {                            // automacao: abre o assistente de vento (opcional &uf=RS)
    abrirAba('esq', 'acoes'); abrirAssistenteVento();
    if (h.get('uf')) { const s = $('#modal-corpo [data-av="uf"]'); s.value = h.get('uf'); s.dispatchEvent(new Event('change', {bubbles: true})); }
  }
  if (h.get('gerador') === 'trelica') {           // automacao: abre o gerador (ex.: #gerador=trelica&forma=Duas águas&tipo=Howe)
    acaoTrelica();
    for (const k of ['forma', 'tipo', 'altura', 'altura_alta', 'lado_alto', 'paineis']) if (h.get(k) !== null) {
      const c = $(`#modal-corpo [data-g="${k}"]`); c.value = h.get(k); c.dispatchEvent(new Event('change')); }
  }
  if (h.has('vazio')) carregarModelo({nos: [], barras: [], cargas_barras: [], cargas_nodais: []}, null);
  if (h.get('vista')) vista(h.get('vista'));
  if (h.get('cmds') && window.CAD) { for (const t of h.get('cmds').split('|')) CAD.enviar(t); ajustar(); desenhar(); }
  if (h.has('autoteste') && window.CAD) { const r = CAD.autoteste(); status(r.filter(l => l.startsWith('OK')).length + '/' + r.length + ' autotestes OK'); }
  if (h.has('calc')) {
    await calcular();
    if (h.get('comp')) $('#comp').value = h.get('comp');
    if (h.get('comb')) $('#comb').value = h.get('comb');
    if (h.get('modo')) { $('#modo').value = h.get('modo'); await carregarDiag(); }
    if (h.get('sel')) selecionar({tipo: 'barra', id: +h.get('sel')}, true);
    if (h.get('aba')) abrirAba('dir', h.get('aba'));
    desenhar();
    if (h.has('relatorio')) { await atualizarRelatorio(); document.open(); document.write(paginaRelatorio(false)); document.close(); }
  }
}
iniciar();
