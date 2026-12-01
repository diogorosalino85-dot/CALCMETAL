// CalcMetal - camadas (layers) de barras, como no AutoCAD.
// Camada so afeta EDICAO e VISUALIZACAO: barras ocultas ou bloqueadas continuam no calculo.
// Modelo: M.camadas = [{nome, cor, visivel, bloqueada}], M.camada_atual, barra.camada (ausente = 'Geral').
'use strict';

const CAMADA_PADRAO = 'Geral';
const CORES_CAMADA = ['#2f6fd6', '#d64545', '#2e9e5b', '#e0a100', '#7a5af8', '#0e9384', '#c4320a', '#475467', '#db2777', '#65a30d'];

function camadas() {
  if (!M) return [];
  if (!Array.isArray(M.camadas)) M.camadas = [];
  if (!M.camadas.some(c => c.nome === CAMADA_PADRAO)) M.camadas.unshift({nome: CAMADA_PADRAO, cor: '#475467', visivel: true, bloqueada: false});
  // camadas citadas nas barras mas sem cadastro (ex.: modelo editado no JSON)
  for (const b of M.barras) if (b.camada && !M.camadas.some(c => c.nome === b.camada)) M.camadas.push(novaCamadaObj(b.camada));
  if (!M.camada_atual || !M.camadas.some(c => c.nome === M.camada_atual)) M.camada_atual = CAMADA_PADRAO;
  return M.camadas;
}
function novaCamadaObj(nome) {
  const usadas = new Set((M.camadas || []).map(c => c.cor));
  return {nome, cor: CORES_CAMADA.find(c => !usadas.has(c)) || CORES_CAMADA[(M.camadas || []).length % CORES_CAMADA.length], visivel: true, bloqueada: false};
}
const camadaDe = b => b.camada || CAMADA_PADRAO;
function infoCamada(nome) { return camadas().find(c => c.nome === nome) || {nome, cor: '#475467', visivel: true, bloqueada: false}; }
function barraVisivel(b) { return infoCamada(camadaDe(b)).visivel !== false; }
function barraEditavel(b) { const c = infoCamada(camadaDe(b)); return c.visivel !== false && !c.bloqueada; }
function barraBloqueada(b) { return !!infoCamada(camadaDe(b)).bloqueada; }

// nos: visivel/editavel se nao tiver barras, ou se alguma barra visivel/editavel o usar
function nosPorEstado() {
  const vis = new Set(), edi = new Set(), comBarra = new Set();
  for (const b of M.barras) {
    comBarra.add(b.ni); comBarra.add(b.nf);
    if (barraVisivel(b)) { vis.add(b.ni); vis.add(b.nf); }
    if (barraEditavel(b)) { edi.add(b.ni); edi.add(b.nf); }
  }
  for (const n of M.nos) if (!comBarra.has(n.id)) { vis.add(n.id); edi.add(n.id); }
  return {vis, edi};
}
const haCamadaOcultaOuBloqueada = () => camadas().some(c => c.visivel === false || c.bloqueada);

function criarCamada(nome) {
  nome = String(nome || '').trim(); if (!nome) return null;
  const ex = camadas().find(c => c.nome.toLowerCase() === nome.toLowerCase()); if (ex) return ex;
  const c = novaCamadaObj(nome); M.camadas.push(c); return c;
}
function moverParaCamada(ids, nome) {
  const c = criarCamada(nome); if (!c) return 0;
  let n = 0;
  for (const b of M.barras) if (ids.has(b.id)) { if (c.nome === CAMADA_PADRAO) delete b.camada; else b.camada = c.nome; n++; }
  return n;
}
function selecionarCamada(nome, somar = false) {
  if (!window.CAD) return 0;
  if (!somar) { CAD.selB.clear(); CAD.selN.clear(); }
  let n = 0; for (const b of M.barras) if (camadaDe(b) === nome && barraEditavel(b)) { CAD.selB.add(b.id); n++; }
  return n;
}
function aposMudarCamadas(redesenhar = true) {
  // tira da selecao o que ficou oculto/bloqueado
  if (window.CAD) {
    for (const b of M.barras) if (!barraEditavel(b)) CAD.selB.delete(b.id);
    const {edi} = nosPorEstado(); for (const id of [...CAD.selN]) if (!edi.has(id)) CAD.selN.delete(id);
  }
  if (SEL && SEL.tipo === 'barra') { const b = M.barras.find(x => x.id === SEL.id); if (b && !barraEditavel(b)) SEL = null; }
  renderCamadas(); preencherCamadaAtual(); renderBarras(); renderSelecao();
  if (redesenhar) desenhar();
}

// ------------------------------------------------------------ seletor "camada atual" (barra acima do desenho)
function preencherCamadaAtual() {
  const s = document.getElementById('camada-atual'); if (!s || !M) return;
  s.innerHTML = camadas().map(c => `<option value="${esc(c.nome)}" ${c.nome === M.camada_atual ? 'selected' : ''}>${c.visivel === false ? '◌ ' : c.bloqueada ? '🔒 ' : ''}${esc(c.nome)}</option>`).join('');
  s.style.borderLeft = `6px solid ${infoCamada(M.camada_atual).cor}`;
}

// ------------------------------------------------------------ gerenciador (aba Camadas)
function renderCamadas() {
  const el = document.getElementById('lista-camadas'); if (!el || !M) return;
  const cont = {}; for (const b of M.barras) cont[camadaDe(b)] = (cont[camadaDe(b)] || 0) + 1;
  const nSel = window.CAD ? CAD.selB.size : 0;
  el.innerHTML = `<table class="edit camadas"><thead><tr><th title="Camada atual: as barras novas entram nela">atual</th><th>cor</th><th>nome</th>
      <th title="Mostrar / ocultar">vis.</th><th title="Bloquear: aparece, mas não pode ser selecionada nem editada">bloq.</th><th class="n">barras</th><th></th></tr></thead><tbody>
    ${camadas().map(c => `<tr data-camada="${esc(c.nome)}" class="${c.visivel === false ? 'oculta' : ''}">
      <td><input type="radio" name="cam-atual" ${c.nome === M.camada_atual ? 'checked' : ''} title="Tornar atual"></td>
      <td><input type="color" value="${esc(c.cor)}" title="Cor da camada"></td>
      <td>${c.nome === CAMADA_PADRAO ? `<b>${esc(c.nome)}</b>` : `<input data-k="nome" value="${esc(c.nome)}">`}</td>
      <td><button class="ico" data-acao="vis" title="${c.visivel === false ? 'Mostrar' : 'Ocultar'}">${c.visivel === false ? '◌' : '👁'}</button></td>
      <td><button class="ico" data-acao="bloq" title="${c.bloqueada ? 'Desbloquear' : 'Bloquear'}">${c.bloqueada ? '🔒' : '🔓'}</button></td>
      <td class="n">${cont[c.nome] || 0}</td>
      <td class="acoes-cam"><button class="mini-btn" data-acao="sel" title="Selecionar as barras desta camada">selecionar</button>
        <button class="mini-btn" data-acao="mover" ${nSel ? '' : 'disabled'} title="Mover as barras selecionadas para esta camada">← seleção</button>
        ${c.nome === CAMADA_PADRAO ? '' : '<button class="del" data-acao="del" title="Excluir camada (as barras vão para Geral)">×</button>'}</td></tr>`).join('')}
    </tbody></table>
    <div class="botoes-linha"><input id="cam-nova-nome" placeholder="nome da nova camada (ex.: Terças)"><button class="btn add" id="cam-nova">+ camada</button></div>
    <div class="botoes-linha"><button class="btn" id="cam-ocultar-todas" title="Oculta todas as camadas (inclusive a atual); as barras continuam no cálculo">Ocultar todas</button><button class="btn" id="cam-mostrar-todas">Mostrar todas</button><button class="btn" id="cam-desbloq-todas">Desbloquear todas</button>
      <label class="dica" style="display:flex;align-items:center;gap:4px"><input type="checkbox" id="cam-cor" ${M.cor_por_camada ? 'checked' : ''}> colorir o desenho pela camada</label></div>
    <div class="dica" style="margin-top:6px">${nSel ? `${nSel} barra(s) selecionada(s): use <b>← seleção</b> na camada de destino.` : 'Selecione barras no desenho para movê-las de camada.'}
      Camadas ocultas ou bloqueadas <b>continuam no cálculo</b> — servem só para organizar a edição. Atalho: comando <b>CM</b>.</div>`;
  // eventos
  $$('tr[data-camada]', el).forEach(tr => {
    const nome = tr.dataset.camada, c = infoCamada(nome);
    $('input[type=radio]', tr).onchange = () => { M.camada_atual = nome; aposMudarCamadas(false); status(`Camada atual: ${nome}`); };
    $('input[type=color]', tr).onchange = e => { c.cor = e.target.value; aposMudarCamadas(); };
    const inpNome = $('input[data-k=nome]', tr);
    if (inpNome) inpNome.onchange = () => {
      const novo = inpNome.value.trim();
      if (!novo || camadas().some(x => x !== c && x.nome.toLowerCase() === novo.toLowerCase())) { inpNome.value = nome; return status('Nome vazio ou já usado', 'erro'); }
      for (const b of M.barras) if (b.camada === nome) b.camada = novo;
      if (M.camada_atual === nome) M.camada_atual = novo;
      c.nome = novo; aposMudarCamadas(false);
    };
    $$('[data-acao]', tr).forEach(bt => bt.onclick = async () => {
      const a = bt.dataset.acao;
      if (a === 'vis') { c.visivel = c.visivel === false; }
      else if (a === 'bloq') { c.bloqueada = !c.bloqueada; }
      else if (a === 'sel') {
        if (c.visivel === false || c.bloqueada) return status('Camada oculta ou bloqueada: mostre/desbloqueie para selecionar', 'erro');
        const n = selecionarCamada(nome); if (typeof atualizarSelecao === 'function') atualizarSelecao(); status(`${n} barra(s) da camada ${nome} selecionada(s)`);
      } else if (a === 'mover') {
        if (typeof salvarEstado === 'function') salvarEstado();
        const n = moverParaCamada(new Set(CAD.selB), nome); status(`${n} barra(s) movida(s) para ${nome}`);
      } else if (a === 'del') {
        const n = M.barras.filter(b => b.camada === nome).length;
        if (n && !await confirmar(`Excluir a camada "${nome}"? As ${n} barra(s) dela vão para "${CAMADA_PADRAO}" (não são apagadas).`)) return;
        for (const b of M.barras) if (b.camada === nome) delete b.camada;
        M.camadas = M.camadas.filter(x => x.nome !== nome);
      }
      aposMudarCamadas();
    });
  });
  const criar = () => {
    const nome = $('#cam-nova-nome').value.trim(); if (!nome) return $('#cam-nova-nome').focus();
    const c = criarCamada(nome); M.camada_atual = c.nome; aposMudarCamadas(false); status(`Camada "${c.nome}" criada e definida como atual`);
  };
  $('#cam-nova').onclick = criar;
  $('#cam-nova-nome').onkeydown = e => { if (e.key === 'Enter') criar(); };
  $('#cam-ocultar-todas').onclick = () => { ocultarTodasCamadas(); status('Todas as camadas ocultas — use "Mostrar todas" para voltar (continuam no cálculo)'); };
  $('#cam-mostrar-todas').onclick = () => { camadas().forEach(c => c.visivel = true); aposMudarCamadas(); };
  $('#cam-desbloq-todas').onclick = () => { camadas().forEach(c => c.bloqueada = false); aposMudarCamadas(); };
  $('#cam-cor').onchange = e => { M.cor_por_camada = e.target.checked; desenhar(); };
}

// oculta todas as camadas (inclusive a atual); usado pelo botao da aba Camadas e pelo comando CM -> O *
function ocultarTodasCamadas() { camadas().forEach(c => c.visivel = false); aposMudarCamadas(); }

// lista de opcoes de camada para selects (tabela de barras, painel Selecao)
function opcoesCamada(atual) {
  return camadas().map(c => `<option value="${esc(c.nome)}" ${c.nome === atual ? 'selected' : ''}>${esc(c.nome)}</option>`).join('');
}
