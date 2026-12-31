// CalcMetal - Interface Desktop estilo Autodesk Revit
// Controla: Ribbon com abas e recolhimento, QAT (Undo/Redo), Abas de Vistas,
// Arvore do Projeto (Project Browser), Docking Panels e Barra de Status.
import { estado, hooks, $, $$, esc, num, corUso, casos, mapaNos, status, proxId, soAco } from './estado.js';
import { UN, vUN } from './unidades.js';
import { CAD, salvarEstado } from './cad.js';
import { VINC } from './vinculos.js';
import { abrirAba, localizar, ajustar, desenhar, selecionar, renderSelecao, renderCargas, alterado, objetoEm } from './app.js';
import { abrirStudioPranchas } from './pranchas.js';

const ICON = {
  chevron: '<svg viewBox="0 0 16 16" class="arv-chev"><path d="M6 4l4 4-4 4"/></svg>',
  pasta: '<svg viewBox="0 0 16 16" class="rv-ico-sm"><path d="M2 4h4l1.5 1.5H14v7H2z"/></svg>',
  vista: '<svg viewBox="0 0 16 16" class="rv-ico-sm"><path d="M2 5l6-3 6 3v6l-6 3-6-3z"/><path d="M2 5l6 3 6-3M8 8v6"/></svg>',
  viga: '<svg viewBox="0 0 16 16" class="rv-ico-sm"><rect x="1.5" y="5.5" width="13" height="5"/></svg>',
  pilar: '<svg viewBox="0 0 16 16" class="rv-ico-sm"><rect x="5.5" y="1.5" width="5" height="13"/></svg>',
  mista: '<svg viewBox="0 0 16 16" class="rv-ico-sm"><rect x="1.5" y="3" width="13" height="3.2"/><path d="M3.5 6.2h9M8 6.2v6.3M4 12.5h8"/></svg>',
  aco: '<svg viewBox="0 0 16 16" class="rv-ico-sm"><path d="M3.5 3h9M3.5 13h9M8 3v10"/></svg>',
  carga: '<svg viewBox="0 0 16 16" class="rv-ico-sm"><path d="M8 2v9M4.5 7.5L8 11l3.5-3.5M2.5 13.5h11"/></svg>',
  res: '<svg viewBox="0 0 16 16" class="rv-ico-sm"><path d="M2 12.5L5.5 8l3 2.5L14 4"/></svg>',
  prancha: '<svg viewBox="0 0 16 16" class="rv-ico-sm"><rect x="2" y="2.5" width="12" height="11"/><path d="M8.5 9.5H14v4H8.5z"/></svg>',
  tabela: '<svg viewBox="0 0 16 16" class="rv-ico-sm"><rect x="2" y="2.5" width="12" height="11"/><path d="M2 6h12M6.5 6v7.5"/></svg>',
};

let ribbonAtivo = 'estrutura';
let vistaAtiva = '3d';
const abertos = new Set(['vistas', 'elementos', 'cargas', 'pranchas']);

function _dispararVista(v) {
  const modo = $('#modo');
  if (modo && modo.value !== 'modelo') {
    modo.value = 'modelo';
    modo.dispatchEvent(new Event('change'));
  }
  const btn = $(`#barra-vista [data-vista="${v}"]`);
  if (btn) btn.click();
  else { ajustar(); desenhar(); }
  vistaAtiva = v;
  _marcarAbasVistas();
}

function _dispararModo(m) {
  const modo = $('#modo');
  if (!modo) return;
  modo.value = m;
  modo.dispatchEvent(new Event('change'));
  vistaAtiva = m;
  _marcarAbasVistas();
}

function _marcarAbasVistas() {
  const modoVal = $('#modo')?.value || 'modelo';
  const ativa = modoVal === 'modelo' ? vistaAtiva : modoVal;
  $$('#abas-vistas [data-view-tab]').forEach(b => {
    const on = b.dataset.viewTab === ativa;
    b.classList.toggle('ativa', on);
    b.setAttribute('aria-selected', on ? 'true' : 'false');
  });
}

function _ativarRibbon(nome, expandir = false) {
  ribbonAtivo = nome;
  $$('[data-ribbon-tab]').forEach(b => {
    const on = b.dataset.ribbonTab === nome;
    b.classList.toggle('ativa', on);
    b.setAttribute('aria-selected', on ? 'true' : 'false');
  });
  $$('[data-ribbon-pane]').forEach(p => {
    p.hidden = p.dataset.ribbonPane !== nome;
  });
  const topo = $('#topo');
  if (expandir && topo) {
    topo.classList.remove('ribbon-compacto');
  }
  // Options Bar de cargas fica destacada quando a aba Cargas esta ativa
  const bc = $('#barra-cargas');
  if (bc && !bc.dataset.userHidden) {
    bc.classList.toggle('ctx-ativa', nome === 'cargas');
  }
  setTimeout(() => desenhar(), 30);
}

function _ehVertical(b, nosMap) {
  const a = nosMap[b.ni], f = nosMap[b.nf];
  if (!a || !f) return false;
  const L = Math.hypot(f.x - a.x, f.y - a.y, f.z - a.z) || 1;
  return Math.abs(f.z - a.z) / L > 0.85;
}

function _grupoHTML(chave, titulo, contagem, bodyHTML) {
  const aberto = abertos.has(chave);
  return `<div class="arv-grupo ${aberto ? 'aberto' : ''}" data-arv-g="${chave}">
    <button type="button" class="arv-hdr" aria-expanded="${aberto}">
      ${ICON.chevron}${ICON.pasta}<span class="arv-tit">${esc(titulo)}</span>
      ${contagem !== '' ? `<span class="arv-cnt">${contagem}</span>` : ''}
    </button>
    <div class="arv-corpo" ${aberto ? '' : 'hidden'}>${bodyHTML}</div>
  </div>`;
}

function _usoBadge(bid) {
  const d = estado.RES && estado.RES.ok && estado.RES.dim && estado.RES.dim[bid];
  if (!d) return '';
  if (d.erro) return '<span class="arv-uso" style="color:var(--ruim)">erro</span>';
  const r = Math.max(d.razao || 0, d.els ? d.els.razao || 0 : 0);
  return `<span class="arv-uso" style="color:${corUso(r)}">${Math.round(r * 100)}%</span>`;
}

// modelo so de aco: concreto, laje e mista ficam recolhidos (o botao "Concreto e mista" mostra)
let outrosMat = false;
function _marcarMateriais() {
  const aco = soAco(estado.M), esconder = aco && !outrosMat;
  $$('[data-outro-mat]').forEach(b => { b.hidden = esconder; });
  const bt = $('#rb-outros-mat');
  bt.hidden = !aco;
  bt.setAttribute('aria-expanded', String(!esconder));
  $('span', bt).textContent = esconder ? 'Concreto e mista' : 'Só aço';
}

export function renderArvoreProjeto() {
  const el = $('#arvore-projeto');
  if (!el) return;
  const M = estado.M;
  if (!M) {
    el.innerHTML = '<div class="dica" style="padding:8px">Abra ou crie um modelo.</div>';
    return;
  }

  // 0. Filtros rapidos de disciplina (Concreto / Mistas / Metalica)
  const D = estado.DISCIPLINAS || {concreto: true, mista: true, metalica: true};
  const discHTML = soAco(M) ? '' : `<div class="arv-disc" aria-label="Filtro por disciplina">
    <label title="Mostrar/ocultar barras de concreto armado"><input type="checkbox" data-disc="concreto" ${D.concreto ? 'checked' : ''}><span class="dot" style="background:#94a3b8"></span>Concreto</label>
    <label title="Mostrar/ocultar vigas e pilares mistos"><input type="checkbox" data-disc="mista" ${D.mista ? 'checked' : ''}><span class="dot" style="background:#0f766e"></span>Mistas</label>
    <label title="Mostrar/ocultar estrutura metálica"><input type="checkbox" data-disc="metalica" ${D.metalica ? 'checked' : ''}><span class="dot" style="background:#2f6fd6"></span>Metálica</label>
    <span class="arv-disc-btns"><button type="button" class="mini-btn" id="arv-disc-all" title="Exibir todas as disciplinas">Todas</button></span>
  </div>`;

  // 1. Vistas
  const vistasHTML = [
    ['3d', 'Vista 3D (Analítica)'],
    ['xz', 'Elevação Frontal (XZ)'],
    ['xy', 'Planta (XY)'],
    ['yz', 'Elevação Lateral (YZ)'],
    ['modo:solido', 'Sólido 3D (Perfis)'],
    ['modo:aproveitamento', 'Mapa de Aproveitamento'],
    ['modo:diagrama', 'Diagramas de Esforços'],
    ['modo:deformada', 'Deformada'],
  ].map(([k, rot]) => `<button type="button" class="arv-item" data-arv-vista="${k}">${ICON.vista}<span>${rot}</span></button>`).join('');

  // 2. Elementos Estruturais agrupados por disciplina/tipo
  const nosMap = mapaNos();
  const vigasConc = [], pilaresConc = [], mistas = [], metalicas = {};
  for (const b of M.barras) {
    const sec = String(b.secao || '');
    if (/^(CONC|CT|CC)\b/i.test(sec)) {
      if (_ehVertical(b, nosMap) || String(b.funcao || '').startsWith('pilar')) pilaresConc.push(b);
      else vigasConc.push(b);
    } else if (/^(VMISTA|MISTA|PMISTA_REV|PMISTA)\b/i.test(sec)) {
      mistas.push(b);
    } else {
      (metalicas[sec] = metalicas[sec] || []).push(b);
    }
  }
  const limLista = 40;
  const renderBarrasLista = (arr, ico, pref) => arr.slice(0, limLista).map(b => {
    const sel = estado.SEL && estado.SEL.tipo === 'barra' && estado.SEL.id === b.id;
    return `<button type="button" class="arv-item sub ${sel ? 'sel' : ''}" data-arv-b="${b.id}">
      ${ico}<span><b>${pref}${b.id}</b> ${esc(b.secao)}</span>${_usoBadge(b.id)}</button>`;
  }).join('') + (arr.length > limLista ? `<div class="arv-mais">+ ${arr.length - limLista} elemento(s)…</div>` : '');

  let elemHTML = '';
  if (vigasConc.length) {
    elemHTML += `<div class="arv-subtit">Concreto — Vigas (${vigasConc.length})</div>` + renderBarrasLista(vigasConc, ICON.viga, 'V');
  }
  if (pilaresConc.length) {
    elemHTML += `<div class="arv-subtit">Concreto — Pilares (${pilaresConc.length})</div>` + renderBarrasLista(pilaresConc, ICON.pilar, 'P');
  }
  if (mistas.length) {
    elemHTML += `<div class="arv-subtit">Vigas Mistas (${mistas.length})</div>` + renderBarrasLista(mistas, ICON.mista, 'VM');
  }
  for (const [sec, bs] of Object.entries(metalicas)) {
    elemHTML += `<div class="arv-subtit">${esc(sec)} (${bs.length})</div>` + renderBarrasLista(bs, ICON.aco, 'B');
  }
  if (!elemHTML) elemHTML = '<div class="arv-mais">Nenhuma barra no modelo.</div>';

  // 3. Cargas e Acoes
  const cs = casos(M);
  const cargasHTML = cs.map(c => `<button type="button" class="arv-item" data-arv-caso="${esc(c)}">${ICON.carga}<span>Caso ${esc(c)}</span></button>`).join('') +
    `<button type="button" class="arv-item" data-arv-aba-esq="acoes">${ICON.tabela}<span>Combinações / Vento NBR 6123</span></button>`;

  // 4. Pranchas ABNT aplicaveis
  const prItems = [];
  if (vigasConc.length) prItems.push(['conc_vigas', 'PR — Vigas de Concreto (NBR 6118)']);
  if (pilaresConc.length) prItems.push(['conc_pilares', 'PR — Pilares de Concreto (NBR 6118)']);
  if (mistas.length) prItems.push(['vigas_mistas', 'PR — Vigas Mistas (Stud Bolts)']);
  if (Object.keys(metalicas).length || mistas.length) prItems.push(['metalica', 'PR — Estrutura Metálica e Corte']);
  const pranchasHTML = prItems.length
    ? prItems.map(([id, rot]) => `<button type="button" class="arv-item" data-arv-pr="${id}">${ICON.prancha}<span>${rot}</span></button>`).join('')
    : '<div class="arv-mais">Adicione barras para gerar pranchas.</div>';

  // 5. Tabelas e Relatorios
  const tabHTML = [
    ['resultados', 'Verificação ELU / ELS (Tabela)', ICON.res],
    ['lista-material', 'Lista de Material e Corte', ICON.tabela],
    ['ligacoes', 'Ligações', ICON.tabela],
    ['relatorio', 'Relatório / Memória de Cálculo', ICON.tabela],
  ].map(([k, rot, ico]) => `<button type="button" class="arv-item" data-arv-acao="${k}">${ico}<span>${rot}</span></button>`).join('');

  el.innerHTML =
    discHTML +
    _grupoHTML('vistas', 'Vistas e Projeções', 8, vistasHTML) +
    _grupoHTML('elementos', 'Elementos Estruturais', M.barras.length, elemHTML) +
    _grupoHTML('cargas', 'Cargas e Combinações', cs.length, cargasHTML) +
    _grupoHTML('pranchas', 'Pranchas (Folhas ABNT)', prItems.length, pranchasHTML) +
    _grupoHTML('tabelas', 'Tabelas e Relatórios', 4, tabHTML);

  // Bind filtros de disciplina
  $$('[data-disc]', el).forEach(cb => cb.onchange = () => {
    estado.DISCIPLINAS[cb.dataset.disc] = cb.checked;
    desenhar();
  });
  const bAllDisc = $('#arv-disc-all', el);
  if (bAllDisc) bAllDisc.onclick = () => {
    estado.DISCIPLINAS = {concreto: true, mista: true, metalica: true};
    renderArvoreProjeto();
    desenhar();
  };

  // Bind expandir/recolher grupos
  $$('.arv-hdr', el).forEach(btn => btn.onclick = () => {
    const g = btn.closest('.arv-grupo');
    const k = g.dataset.arvG;
    const aberto = g.classList.toggle('aberto');
    btn.setAttribute('aria-expanded', String(aberto));
    const corpo = $('.arv-corpo', g);
    if (corpo) corpo.hidden = !aberto;
    if (aberto) abertos.add(k); else abertos.delete(k);
  });

  // Bind vistas
  $$('[data-arv-vista]', el).forEach(b => b.onclick = () => {
    const v = b.dataset.arvVista;
    if (v.startsWith('modo:')) _dispararModo(v.slice(5));
    else _dispararVista(v);
  });

  // Bind barras
  $$('[data-arv-b]', el).forEach(b => b.onclick = () => {
    const id = Number(b.dataset.arvB);
    selecionar({tipo: 'barra', id}, true);
    localizar('b' + id);
    abrirAba('dir', 'selecao');
  });

  // Bind casos de carga
  $$('[data-arv-caso]', el).forEach(b => b.onclick = () => {
    const sel = $('#caso-cargas');
    if (sel) {
      sel.value = b.dataset.arvCaso;
      sel.dispatchEvent(new Event('change'));
    }
    const vc = $('#ver-cargas');
    if (vc && !vc.checked) { vc.checked = true; vc.dispatchEvent(new Event('change')); }
    _ativarRibbon('cargas', false);
  });
  $$('[data-arv-aba-esq]', el).forEach(b => b.onclick = () => abrirAba('esq', b.dataset.arvAbaEsq));

  // Bind pranchas
  $$('[data-arv-pr]', el).forEach(b => b.onclick = async () => {
    if (!estado.RES || estado.DESATUALIZADO) {
      const calcBtn = $('#btn-calcular');
      if (calcBtn) calcBtn.click();
      return;
    }
    await abrirStudioPranchas(null, b.dataset.arvPr);
  });

  // Bind tabelas/relatorios
  $$('[data-arv-acao]', el).forEach(b => b.onclick = () => {
    const k = b.dataset.arvAcao;
    if (k === 'resultados') abrirAba('dir', 'resultados');
    else if (k === 'relatorio') abrirAba('dir', 'relatorio');
    else if (estado.ACOES_EXTRA[k]) estado.ACOES_EXTRA[k]();
  });

  _atualizarContadorSelecao();
}

function _atualizarContadorSelecao() {
  const el = $('#rv-sel-count');
  if (!el) return;
  const nb = CAD.selB ? CAD.selB.size : 0;
  const nn = CAD.selN ? CAD.selN.size : 0;
  if (!nb && !nn) el.textContent = '0 selecionados';
  else el.textContent = [nb ? `${nb} barra(s)` : '', nn ? `${nn} nó(s)` : ''].filter(Boolean).join(' · ');
}

function _toggleDock(lado) {
  const a = $('#' + lado);
  if (!a) return;
  const abrir = a.classList.contains('recolhido');
  if (abrir) {
    const grp = lado === 'esquerda' ? 'esq' : 'dir';
    const ativa = $('.painel.ativo', a)?.dataset.painel || (lado === 'esquerda' ? 'arvore' : 'selecao');
    abrirAba(grp, ativa, true);
  } else {
    const btnClose = $(`[data-dock-close="${lado}"]`);
    if (btnClose) btnClose.click();
    else a.classList.add('recolhido');
  }
  setTimeout(() => desenhar(), 30);
}

export function initRevitUI() {
  // 1. Abas do Ribbon
  $$('[data-ribbon-tab]').forEach(b => {
    b.onclick = () => _ativarRibbon(b.dataset.ribbonTab, true);
    b.ondblclick = () => {
      $('#topo')?.classList.toggle('ribbon-compacto');
      setTimeout(() => desenhar(), 30);
    };
  });
  const rt = $('#ribbon-toggle');
  if (rt) rt.onclick = () => {
    const compact = $('#topo')?.classList.toggle('ribbon-compacto');
    rt.setAttribute('aria-expanded', String(!compact));
    setTimeout(() => desenhar(), 30);
  };

  // 2. Comandos CAD no Ribbon
  $$('[data-cad-cmd]').forEach(b => b.onclick = () => {
    const cmd = b.dataset.cadCmd;
    if (CAD.iniciar) {
      CAD.iniciar(cmd);
      $('#cmd-input')?.focus();
    }
  });

  // 2b. Lancamento rapido multi-material no mesmo projeto (aco, concreto, mistas)
  const DEF_DISC = {
    'metalica': ['metalica', 'W 200 x 35.9', 'ASTM A572 GR50'],
    'concreto-viga': ['concreto', 'CONC 200x500', null],
    'concreto-pilar': ['concreto', 'CONC 300x300', null],
    'concreto-circ': ['concreto', 'CONC_CIRC 350', null],
    'mista-viga': ['mista', 'VMISTA W 250 x 32.7 + 120x1500', 'ASTM A572 GR50'],
    'mista-pilar': ['mista', 'PMISTA BOX 200x200x6.3 C30', 'ASTM A572 GR50'],
  };
  $$('[data-lancar-disc]').forEach(b => b.onclick = () => {
    if (b.dataset.lancarDisc === 'mista-viga' && estado.ACOES_EXTRA['viga-mista']) return estado.ACOES_EXTRA['viga-mista']();
    const cfg = DEF_DISC[b.dataset.lancarDisc];
    if (!cfg || !CAD.iniciarBarraDisciplina) return;
    const mat = cfg[2] || (estado.M?.concreto_padrao || 'C25');
    CAD.iniciarBarraDisciplina(cfg[0], cfg[1], mat);
    status(`Lançando ${cfg[1]} (${mat}) — clique o 1º ponto.`);
    $('#cmd-input')?.focus();
  });

  // 3. Ferramentas de vinculacao no Ribbon
  $$('[data-vinc-cmd]').forEach(b => b.onclick = () => {
    const fn = b.dataset.vincCmd;
    if (fn === 'girar-' && CAD.selB.size) VINC.girar([...CAD.selB], -90);
    else if (fn === 'girar+' && CAD.selB.size) VINC.girar([...CAD.selB], 90);
    else if (VINC.usarFerramenta) VINC.usarFerramenta(fn);
  });

  // 4. Undo / Redo na Barra de Acesso Rapido (QAT)
  const u = $('#qat-undo'), rd = $('#qat-redo');
  if (u) u.onclick = () => CAD.desfazer && CAD.desfazer();
  if (rd) rd.onclick = () => CAD.refazer && CAD.refazer();

  // 5. Atalhos de abrir aba no Ribbon
  $$('[data-open-esq]').forEach(b => b.onclick = () => abrirAba('esq', b.dataset.openEsq));
  $$('[data-open-dir]').forEach(b => b.onclick = () => abrirAba('dir', b.dataset.openDir));

  // 6. Toggle paineis dockaveis / barra de cargas / historico comando
  $$('[data-dock-toggle]').forEach(b => b.onclick = () => _toggleDock(b.dataset.dockToggle));
  const tbCargas = $('#rb-toggle-cargas');
  if (tbCargas) tbCargas.onclick = () => {
    const bc = $('#barra-cargas');
    if (!bc) return;
    const hide = !bc.hidden;
    bc.hidden = hide;
    bc.dataset.userHidden = hide ? '1' : '';
    setTimeout(() => desenhar(), 30);
  };
  const cmdTog = $('#cmd-toggle');
  if (cmdTog) cmdTog.onclick = () => {
    const ch = $('#cmd-hist');
    if (!ch) return;
    const aberto = ch.classList.toggle('aberto');
    cmdTog.setAttribute('aria-pressed', String(aberto));
    setTimeout(() => desenhar(), 30);
  };

  // 7. Abas de vistas no canvas central
  $$('#abas-vistas [data-view-tab]').forEach(b => b.onclick = async () => {
    const k = b.dataset.viewTab;
    if (k === 'pranchas') {
      if (!estado.RES || estado.DESATUALIZADO) {
        status('Calcule o modelo antes de abrir as pranchas.', 'erro');
        $('#btn-calcular')?.click();
        return;
      }
      await abrirStudioPranchas();
      return;
    }
    if (['3d', 'xz', 'xy', 'yz'].includes(k)) _dispararVista(k);
    else _dispararModo(k);
  });

  // Sincroniza aba ativa ao trocar #modo
  const modo = $('#modo');
  if (modo) modo.addEventListener('change', _marcarAbasVistas);

  // 8. Exportacoes diretas de Pranchas no Ribbon
  const rbDxfPr = $('#rb-pr-dxf'), rbPdfPr = $('#rb-pr-pdf');
  if (rbDxfPr) rbDxfPr.onclick = async () => {
    await abrirStudioPranchas();
    setTimeout(() => $('#sp-exp-dxf')?.click(), 350);
  };
  if (rbPdfPr) rbPdfPr.onclick = async () => {
    await abrirStudioPranchas();
    setTimeout(() => $('#sp-exp-pdf')?.click(), 350);
  };

  // 9. Registra hooks e faz render inicial
  hooks.posAtualizarModelo.push(renderArvoreProjeto, _marcarMateriais);
  $('#rb-outros-mat').onclick = () => { outrosMat = !outrosMat; _marcarMateriais(); };
  _marcarMateriais();
  hooks.posRenderSelecao.push(_atualizarContadorSelecao);

  // 10. Tema escuro (Dark CAD) persistido em localStorage
  _initTema();

  // 11. ViewCube / Gizmo 3D
  _initViewCube();

  // 12. Docking avancado (flutuante + pop-out 2o monitor via BroadcastChannel)
  _initDockingAvancado();

  // 13. Paleta de comandos (Ctrl+K)
  _initCommandPalette();

  // 14. Edicao direta de cargas no canvas (Options Bar)
  _initCargaDireta();

  // Abre a Arvore do Projeto como painel inicial se nada estiver salvo
  try {
    if (!localStorage.getItem('cm_aba_esq')) abrirAba('esq', 'arvore', true);
  } catch {}
  _ativarRibbon(ribbonAtivo, false);
  _marcarAbasVistas();
  renderArvoreProjeto();
  renderSelecao();
}

// ============================================================ Tema Escuro (Dark CAD)
function _aplicarTema(tema) {
  document.documentElement.dataset.theme = tema === 'dark' ? 'dark' : 'light';
  try { localStorage.setItem('cm_theme', document.documentElement.dataset.theme); } catch {}
  const btn = $('#qat-theme');
  if (btn) btn.title = tema === 'dark' ? 'Mudar para tema Claro' : 'Mudar para tema Dark CAD';
  desenhar();
}
function _initTema() {
  let salvo = 'light';
  try { salvo = localStorage.getItem('cm_theme') || 'light'; } catch {}
  if (salvo === 'dark') document.documentElement.dataset.theme = 'dark';
  const btn = $('#qat-theme');
  if (btn) btn.onclick = () => _aplicarTema(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark');
}

// ============================================================ ViewCube / Gizmo 3D
function _atualizarVCInfo() {
  const el = $('#vc-info');
  if (!el || !estado.cam) return;
  const y = Math.round(((estado.cam.yaw || 0) * 180 / Math.PI + 360) % 360);
  const p = Math.round((estado.cam.pitch || 0) * 180 / Math.PI);
  el.textContent = `${y}° / ${p}°`;
}
function _initViewCube() {
  const vc = $('#viewcube');
  if (!vc) return;
  const vistas = {
    topo: [0, Math.PI / 2 - 0.001, 'TOP'],
    frente: [0, 0, 'FRT'],
    tras: [Math.PI, 0, 'TRS'],
    dir: [Math.PI / 2, 0, 'DIR'],
    esq: [-Math.PI / 2, 0, 'ESQ'],
    iso: [-0.65, 0.42, 'ISO'],
  };
  $$('[data-vc]', vc).forEach(btn => btn.onclick = () => {
    const k = btn.dataset.vc;
    if (k === 'fit') { ajustar(); desenhar(); _atualizarVCInfo(); return; }
    const cfg = vistas[k];
    if (!cfg) return;
    estado.cam.yaw = cfg[0];
    estado.cam.pitch = cfg[1];
    ajustar();
    desenhar();
    const info = $('#vc-info');
    if (info) info.textContent = cfg[2];
    setTimeout(_atualizarVCInfo, 900);
  });
  const tela = $('#tela');
  if (tela) tela.addEventListener('pointermove', () => { if (tela.matches(':active')) _atualizarVCInfo(); });
  _atualizarVCInfo();
}

// ============================================================ Docking Avancado (Flutuante + 2o Monitor)
let _dockCanal = null;
const _popSync = new Set();
function _canalDock() {
  if (!_dockCanal && typeof BroadcastChannel !== 'undefined') {
    _dockCanal = new BroadcastChannel('calcmetal-dock');
    _dockCanal.onmessage = ev => {
      const msg = ev.data || {};
      if (msg.tipo === 'ping' && estado.M) {
        _dockCanal.postMessage({tipo: 'sync', lado: msg.lado, titulo: msg.lado === 'esquerda' ? 'Navegador de Projeto' : 'Propriedades',
          html: msg.lado === 'esquerda' ? ($('#arvore-projeto')?.innerHTML || '') : ($('#selecao')?.innerHTML || '')});
      }
      if (msg.tipo === 'selecionar_barra') {
        selecionar({tipo: 'barra', id: msg.id}, true);
        localizar('b' + msg.id);
      }
    };
  }
  return _dockCanal;
}
function _tornarArrastavel(aside) {
  const hdr = $('.dock-hdr', aside);
  if (!hdr || hdr.dataset.dragInit) return;
  hdr.dataset.dragInit = '1';
  hdr.addEventListener('pointerdown', e => {
    if (!aside.classList.contains('flutuante')) return;
    if (e.target.closest('button')) return;
    const rect = aside.getBoundingClientRect();
    const dx = e.clientX - rect.left, dy = e.clientY - rect.top;
    const mover = ev => {
      aside.style.left = Math.max(0, Math.min(window.innerWidth - 80, ev.clientX - dx)) + 'px';
      aside.style.top = Math.max(28, Math.min(window.innerHeight - 60, ev.clientY - dy)) + 'px';
    };
    const parar = () => {
      window.removeEventListener('pointermove', mover);
      window.removeEventListener('pointerup', parar);
    };
    window.addEventListener('pointermove', mover);
    window.addEventListener('pointerup', parar);
  });
}
function _abrirPopout(lado) {
  const tit = lado === 'esquerda' ? 'CalcMetal — Navegador de Projeto' : 'CalcMetal — Propriedades';
  const html = lado === 'esquerda' ? ($('#arvore-projeto')?.innerHTML || '') : ($('#selecao')?.innerHTML || '');
  const w = window.open('', `cm_dock_${lado}`, 'width=340,height=640,resizable=yes,scrollbars=yes');
  if (!w) return status('Bloqueador de pop-up impediu abrir a janela secundária.', 'erro');
  w.document.open();
  w.document.write(`<!doctype html><html lang="pt-br"><head><meta charset="utf-8"><title>${esc(tit)}</title>
    <link rel="stylesheet" href="app.css"></head><body style="overflow:auto;padding:8px;background:var(--painel)">
    <div style="font-weight:600;font-size:12px;border-bottom:1px solid var(--borda);padding-bottom:4px;margin-bottom:6px">${esc(tit)}</div>
    <div id="pop-body">${html}</div>
    <script>
      const bc = new BroadcastChannel('calcmetal-dock');
      document.documentElement.dataset.theme = localStorage.getItem('cm_theme') || 'light';
      bc.onmessage = e => { if (e.data && e.data.tipo === 'sync' && e.data.lado === '${lado}') { document.getElementById('pop-body').innerHTML = e.data.html; ligar(); } };
      function ligar(){ document.querySelectorAll('[data-arv-b]').forEach(b => b.onclick = () => bc.postMessage({tipo:'selecionar_barra', id:Number(b.dataset.arvB)})); }
      ligar();
      bc.postMessage({tipo:'ping', lado:'${lado}'});
    </script></body></html>`);
  w.document.close();
  _canalDock();
  if (!_popSync.has(lado)) {
    _popSync.add(lado);
    hooks.posAtualizarModelo.push(() => {
      const ch = _canalDock();
      if (ch) ch.postMessage({tipo: 'sync', lado, html: lado === 'esquerda' ? ($('#arvore-projeto')?.innerHTML || '') : ($('#selecao')?.innerHTML || '')});
    });
  }
  status(`Painel "${tit}" destacado para 2º monitor.`);
}
function _initDockingAvancado() {
  $$('[data-dock-float]').forEach(btn => btn.onclick = () => {
    const lado = btn.dataset.dockFloat;
    const aside = $('#' + lado);
    if (!aside) return;
    const fl = aside.classList.toggle('flutuante');
    aside.classList.remove('recolhido');
    if (fl) {
      aside.style.left = (lado === 'esquerda' ? 70 : Math.max(80, window.innerWidth - 360)) + 'px';
      aside.style.top = '112px';
      _tornarArrastavel(aside);
      btn.title = 'Reacoplar painel';
    } else {
      aside.style.left = ''; aside.style.top = ''; aside.style.width = ''; aside.style.height = '';
      btn.title = 'Desacoplar / acoplar painel flutuante';
    }
    setTimeout(() => desenhar(), 40);
  });
  $$('[data-dock-popout]').forEach(btn => btn.onclick = () => _abrirPopout(btn.dataset.dockPopout));
}

// ============================================================ Paleta de Comandos (Ctrl+K)
function _coletarItensPaleta() {
  const itens = [
    {cat: 'Ação', label: 'Calcular estrutura (F5)', fn: () => $('#btn-calcular')?.click()},
    {cat: 'Ação', label: 'Estúdio de Pranchas ABNT (DXF / PDF)', fn: () => abrirStudioPranchas()},
    {cat: 'Engenharia', label: 'Fundações — Sapatas e Blocos (NBR 6118/6122)', fn: () => estado.ACOES_EXTRA.fundacoes?.()},
    {cat: 'Engenharia', label: 'Lajes Bidirecionais — DKMQ / MITC4', fn: () => estado.ACOES_EXTRA.lajes?.()},
    {cat: 'BIM', label: 'Exportar / Importar BIM IFC 4 (IfcOpenShell)', fn: () => estado.ACOES_EXTRA.ifc?.()},
    {cat: 'Gestão', label: 'Comparativo de Revisões (R0, R1, R2)', fn: () => estado.ACOES_EXTRA.revisoes?.()},
    {cat: 'Fabricação', label: 'Nesting 2D — Plano de corte de chapas', fn: () => estado.ACOES_EXTRA.nesting?.()},
    {cat: 'Vista', label: 'Vista 3D Isométrica', fn: () => _dispararVista('3d')},
    {cat: 'Vista', label: 'Vista Frontal (XZ)', fn: () => _dispararVista('xz')},
    {cat: 'Vista', label: 'Planta (XY)', fn: () => _dispararVista('xy')},
    {cat: 'Vista', label: 'Vista Lateral (YZ)', fn: () => _dispararVista('yz')},
    {cat: 'Vista', label: 'Sólido 3D (Materiais)', fn: () => _dispararModo('solido')},
    {cat: 'Vista', label: 'Mapa de Aproveitamento ELU/ELS', fn: () => _dispararModo('aproveitamento')},
    {cat: 'Vista', label: 'Alternar tema Claro / Dark CAD', fn: () => _aplicarTema(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark')},
    {cat: 'Modelo', label: 'Desenhar barra (B)', fn: () => CAD.iniciar?.('B')},
    {cat: 'Modelo', label: 'Lançar Barra Metálica (Aço)', fn: () => CAD.iniciarBarraDisciplina?.('metalica', 'W 200 x 35.9', 'ASTM A572 GR50')},
    {cat: 'Modelo', label: 'Lançar Viga de Concreto (CONC 200x500)', fn: () => CAD.iniciarBarraDisciplina?.('concreto', 'CONC 200x500', estado.M?.concreto_padrao || 'C25')},
    {cat: 'Modelo', label: 'Lançar Pilar Circular de Concreto (CONC_CIRC 350)', fn: () => CAD.iniciarBarraDisciplina?.('concreto', 'CONC_CIRC 350', estado.M?.concreto_padrao || 'C25')},
    {cat: 'Modelo', label: 'Lançar Viga Mista (VMISTA)', fn: () => estado.ACOES_EXTRA['viga-mista']()},
    {cat: 'Modelo', label: 'Laje mista sobre as vigas selecionadas', fn: () => estado.ACOES_EXTRA['laje-mista']()},
    {cat: 'Modelo', label: 'Lançar Pilar Misto (PMISTA)', fn: () => CAD.iniciarBarraDisciplina?.('mista', 'PMISTA BOX 200x200x6.3 C30', 'ASTM A572 GR50')},
    {cat: 'Cargas', label: 'Assistente de Cargas (Distribuída / Pontual / Nodal)', fn: () => estado.ACOES_EXTRA.cargas?.()},
    {cat: 'Cargas', label: 'Criar Painel de Carga m² (clicar vértices)', fn: () => CAD.iniciar?.('PAINEL')},
    {cat: 'Cargas', label: 'Wizard de Combinações NBR 8681 (ELU / ELS)', fn: () => estado.ACOES_EXTRA.combinacoes?.()},
    {cat: 'Modelo', label: 'Criar nó (N)', fn: () => CAD.iniciar?.('N')},
    {cat: 'Modelo', label: 'Medir distância (DIST)', fn: () => CAD.iniciar?.('DIST')},
  ];
  if (estado.M && estado.M.barras) {
    for (const b of estado.M.barras.slice(0, 80)) {
      itens.push({cat: 'Barra', label: `Barra ${b.id} — ${b.secao}`, fn: () => { selecionar({tipo: 'barra', id: b.id}, true); localizar('b' + b.id); abrirAba('dir', 'selecao'); }});
    }
  }
  if (estado.PERFIS && estado.PERFIS.itens) {
    for (const p of estado.PERFIS.itens.slice(0, 100)) {
      itens.push({cat: 'Perfil', label: p.nome, fn: () => { abrirAba('esq', 'perfis'); const bi = $('#perfil-busca'); if (bi) { bi.value = p.nome; bi.dispatchEvent(new Event('input')); } }});
    }
  }
  return itens;
}
function _initCommandPalette() {
  const ov = $('#cmd-palette'), inp = $('#cp-input'), list = $('#cp-list');
  if (!ov || !inp || !list) return;
  let idxSel = 0, filtrados = [];

  const renderLista = () => {
    const q = (inp.value || '').trim().toLowerCase();
    const todos = _coletarItensPaleta();
    filtrados = q ? todos.filter(it => it.label.toLowerCase().includes(q) || it.cat.toLowerCase().includes(q)) : todos;
    filtrados = filtrados.slice(0, 30);
    if (idxSel >= filtrados.length) idxSel = 0;
    if (!filtrados.length) {
      list.innerHTML = '<div class="cp-vazio">Nenhum item encontrado.</div>';
      return;
    }
    list.innerHTML = filtrados.map((it, i) =>
      `<button type="button" class="cp-item ${i === idxSel ? 'sel' : ''}" data-cp-i="${i}"><span>${esc(it.label)}</span><span class="cp-cat">${esc(it.cat)}</span></button>`
    ).join('');
    $$('[data-cp-i]', list).forEach(b => b.onclick = () => executar(Number(b.dataset.cpI)));
  };
  const executar = i => {
    const it = filtrados[i];
    fechar();
    if (it && it.fn) it.fn();
  };
  const abrir = () => {
    ov.hidden = false;
    inp.value = '';
    idxSel = 0;
    renderLista();
    setTimeout(() => inp.focus(), 10);
  };
  const fechar = () => { ov.hidden = true; };

  inp.oninput = () => { idxSel = 0; renderLista(); };
  inp.onkeydown = e => {
    if (e.key === 'ArrowDown') { e.preventDefault(); idxSel = Math.min(filtrados.length - 1, idxSel + 1); renderLista(); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); idxSel = Math.max(0, idxSel - 1); renderLista(); }
    else if (e.key === 'Enter') { e.preventDefault(); executar(idxSel); }
    else if (e.key === 'Escape') { e.preventDefault(); fechar(); }
  };
  ov.addEventListener('click', e => { if (e.target === ov) fechar(); });
  const btn = $('#qat-cmdk');
  if (btn) btn.onclick = abrir;
  window.addEventListener('keydown', e => {
    if (e.ctrlKey && e.key.toLowerCase() === 'k') {
      e.preventDefault();
      if (ov.hidden) abrir(); else fechar();
    }
  });
}

// ============================================================ Edicao Direta de Cargas no Canvas
function _initCargaDireta() {
  const tog = $('#cd-toggle'), inpQ = $('#cd-qz'), tela = $('#tela');
  if (!tog || !inpQ || !tela) return;
  const cd = estado.CARGA_DIRETA;

  // o campo segue a unidade da tela; cd.qz fica em kN/m
  const rotQ = () => { inpQ.nextElementSibling.textContent = UN.q; inpQ.value = vUN(+UN.Q(cd.qz || -5).toPrecision(4)); };
  UN.aoMudar(rotQ); rotQ();
  const mostraQ = () => `${vUN(+UN.Q(cd.qz).toPrecision(4))} ${UN.q}`;
  inpQ.oninput = () => { cd.qz = UN.iQ(num(inpQ.value)); desenhar(); };
  tog.onclick = () => {
    cd.ativo = !cd.ativo;
    cd.qz = UN.iQ(num(inpQ.value)) || -5;
    cd.barraHover = null;
    tog.classList.toggle('ativo', cd.ativo);
    tog.textContent = cd.ativo ? 'Aplicando (Esc)' : 'Aplicar clicando';
    tela.style.cursor = cd.ativo ? 'crosshair' : '';
    status(cd.ativo ? `Modo Carga Direta: clique numa barra para aplicar qz = ${mostraQ()} (Esc sai).` : '');
    desenhar();
  };

  tela.addEventListener('pointermove', e => {
    if (!cd.ativo || !estado.M) return;
    const r = tela.getBoundingClientRect();
    const hit = objetoEm(e.clientX - r.left, e.clientY - r.top);
    const id = (hit && hit.tipo === 'barra') ? hit.id : null;
    if (id !== cd.barraHover) { cd.barraHover = id; desenhar(); }
  });
  tela.addEventListener('click', e => {
    if (!cd.ativo || !estado.M) return;
    const r = tela.getBoundingClientRect();
    const hit = objetoEm(e.clientX - r.left, e.clientY - r.top);
    if (!hit || hit.tipo !== 'barra') return;
    e.preventDefault(); e.stopPropagation();
    salvarEstado();
    const caso = ($('#caso-cargas')?.value && $('#caso-cargas').value !== '__todos__')
      ? $('#caso-cargas').value : ((casos(estado.M)[0]) || 'CP');
    estado.M.cargas_barras = estado.M.cargas_barras || [];
    estado.M.cargas_barras.push({
      id: proxId(estado.M.cargas_barras),
      caso, barra: hit.id, q: [0, 0, cd.qz], sistema: 'global',
    });
    renderCargas();
    alterado();
    status(`Carga qz = ${mostraQ()} aplicada na barra ${hit.id} (caso ${caso}). Ctrl+Z desfaz.`);
  }, true);
  window.addEventListener('keydown', e => {
    if (e.key === 'Escape' && cd.ativo) tog.click();
  });
}
