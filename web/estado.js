// CalcMetal - estado compartilhado, utilitarios DOM, dialogo/modal acessivel e validadores puros.

export const estado = {
  M: null,                      // modelo (mesmo formato do JSON)
  ARQ: null,                    // arquivo atual (relativo a exemplos/)
  RES: null,                    // resultado do calculo
  DIAG: null,                   // resultado da combinacao exibida
  DESATUALIZADO: false,
  SUJO: false,                  // alteracoes locais ainda nao salvas em arquivo
  SEL: null,                    // {tipo:'barra'|'no'|'painel', id}
  ACOS: {},
  CONCRETOS: {},
  ARMADURAS: {},
  cam: {yaw: -0.65, pitch: 0.42, s: 40, px: 0, py: 0, c: [0, 0, 0]},
  GEO: {},
  TELA_R: null,
  VIVO_V: -1,
  VIVO_APLICANDO: false,
  PAINEL_DIR_AUTO: false,
  ACOES_EXTRA: {},
  PERFIS: {itens: [], grupos: [], familias: [], meus: {}, sel: null},
  DISCIPLINAS: {concreto: true, mista: true, metalica: true},
  CARGA_DIRETA: {ativo: false, qz: -5.0, barraHover: null},
};

// Pontos de extensao entre modulos (evita monkey-patching de globais)
export const hooks = {
  antesAlterado: [],            // refaz o que depende da geometria (lajes mistas) antes de avisar a alteracao
  posRenderSelecao: [],
  preSobreposicao: [],
  posAtualizarModelo: [],
};

export const $ = (s, r = document) => r.querySelector(s);
export const $$ = (s, r = document) => [...r.querySelectorAll(s)];
export const num = v => { const x = parseFloat(String(v).replace(',', '.')); return isFinite(x) ? x : 0; };
export const fmt = (v, d = 2) => (v === null || v === undefined || !isFinite(v)) ? '—' : Number(v).toFixed(d);
export const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));

export const CAT_PERM = ['metalica', 'pre_moldada', 'industrializados', 'moldada_local', 'industrializados_adicoes', 'geral', 'agrupadas', 'indireta'];
export const CAT_VAR = ['uso_residencial', 'uso_comercial', 'deposito', 'cobertura', 'vento', 'temperatura', 'temperatura_equipamentos', 'truncada', 'passarela',
  'viga_rolamento', 'ponte_rolante_pilares'];
export const ROT_LIB = {nenhuma: '—', rotula: 'rótula', personalizado: 'pers.'};
export const APOIOS = {livre: [0, 0, 0, 0, 0, 0], engaste: [1, 1, 1, 1, 1, 1], articulado: [1, 1, 1, 0, 0, 0], rolete_z: [0, 0, 1, 0, 0, 0]};

export const corUso = r => r > 1 ? '#c62828' : `hsl(${Math.round(125 * (1 - Math.min(Math.max(r, 0), 1)))},70%,${r > 0.85 ? 45 : 40}%)`;
export function corPerfil(nome) { let h = 0; for (const c of String(nome)) h = (h * 31 + c.charCodeAt(0)) % 360; return `hsl(${h},55%,40%)`; }
export const normPerfil = s => String(s).toLowerCase().replace(/,/g, '.').replace(/\s*[x×]\s*/g, 'x').replace(/\s+/g, '');

export async function api(url, corpo) {
  const op = corpo === undefined ? {} : {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(corpo)};
  const r = await fetch(url, op);
  const j = await r.json();
  if (j.ok === false && !('texto' in j)) throw new Error(j.erro || 'erro');
  return j;
}

export function status(msg, tipo) {
  const s = $('#status');
  if (!s) return;
  s.textContent = msg || '';
  s.style.color = tipo === 'erro' ? '#ff9b9b' : '';
}

// modelo com barras e nenhuma delas de concreto ou mista
export const soAco = m => !!(m && m.barras && m.barras.length) && !(m.lajes_mistas || []).length
  && !m.barras.some(b => /^(CONC|CT|CC|VMISTA|MISTA|PMISTA_REV|PMISTA)/i.test(b.secao || ''));

export function atualizarTituloArquivo() {
  const el = $('#arquivo-atual');
  if (!el || !estado.M) return;
  const base = estado.ARQ || (estado.M.descricao ? 'novo: ' + estado.M.descricao : 'novo modelo');
  el.textContent = estado.SUJO ? `${base} •` : base;
  el.classList.toggle('nao-salvo', !!estado.SUJO);
  el.title = (estado.M.descricao || base) + (estado.SUJO ? ' (alterações não salvas)' : '');
  if (typeof document !== 'undefined') {
    document.title = (estado.SUJO ? '* ' : '') + (estado.ARQ ? `${estado.ARQ} — CalcMetal` : 'CalcMetal');
  }
}

export function marcarSujo(v = true) {
  estado.SUJO = !!v;
  atualizarTituloArquivo();
}

function focaveis(container) {
  return $$('a[href], button:not(:disabled), input:not(:disabled):not([type="hidden"]), select:not(:disabled), textarea:not(:disabled), [tabindex]:not([tabindex="-1"])', container)
    .filter(el => el.offsetParent !== null || el === document.activeElement);
}

function prenderFoco(container, e) {
  if (e.key !== 'Tab') return;
  const lista = focaveis(container);
  if (!lista.length) return;
  const primeiro = lista[0], ultimo = lista[lista.length - 1];
  if (e.shiftKey && (document.activeElement === primeiro || !container.contains(document.activeElement))) {
    e.preventDefault(); ultimo.focus();
  } else if (!e.shiftKey && (document.activeElement === ultimo || !container.contains(document.activeElement))) {
    e.preventDefault(); primeiro.focus();
  }
}

// confirm()/alert() nativos travam a janela do pywebview: dialogo proprio acessivel.
export function dialogo(msg, comCancelar = true, txtOk = 'OK', txtCancelar = 'Cancelar') {
  return new Promise(res => {
    const focoAnterior = document.activeElement;
    let d = document.getElementById('dialogo');
    if (!d) {
      d = document.createElement('div'); d.id = 'dialogo'; d.hidden = true;
      d.setAttribute('role', 'dialog'); d.setAttribute('aria-modal', 'true'); d.setAttribute('aria-labelledby', 'dialogo-msg');
      d.innerHTML = '<div class="caixa"><div class="msg" id="dialogo-msg"></div><div class="rodape"><button class="btn" data-r="0"></button><button class="btn primario" data-r="1"></button></div></div>';
      document.body.appendChild(d);
    }
    $('.msg', d).textContent = msg;
    const [bc, bo] = d.querySelectorAll('button');
    bc.textContent = txtCancelar; bc.style.display = comCancelar ? '' : 'none'; bo.textContent = txtOk;
    const tecla = e => {
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); fim(false); }
      else if (e.key === 'Enter' && document.activeElement !== bc) { e.preventDefault(); e.stopPropagation(); fim(true); }
      else prenderFoco($('.caixa', d), e);
    };
    const fim = r => {
      d.hidden = true;
      document.removeEventListener('keydown', tecla, true);
      if (focoAnterior && typeof focoAnterior.focus === 'function' && focoAnterior.isConnected) focoAnterior.focus();
      res(comCancelar ? r : true);
    };
    bc.onclick = () => fim(false); bo.onclick = () => fim(true);
    document.addEventListener('keydown', tecla, true);
    d.hidden = false; bo.focus();
  });
}
export const confirmar = msg => dialogo(msg, true);
export const avisar = msg => dialogo(msg, false);

let focoAntesModal = null;
export function fecharModal() {
  const m = $('#modal');
  if (!m || m.hidden) return;
  m.hidden = true;
  document.removeEventListener('keydown', tratarFocoModal, true);
  if (focoAntesModal && typeof focoAntesModal.focus === 'function' && focoAntesModal.isConnected) focoAntesModal.focus();
  focoAntesModal = null;
}

function tratarFocoModal(e) {
  const m = $('#modal');
  if (!m || m.hidden) return;
  const dlg = $('#dialogo');
  if (dlg && !dlg.hidden) return;
  prenderFoco($('.caixa', m), e);
}

export function modal(titulo, corpo, onOk, txtOk = 'OK') {
  const m = $('#modal'), caixa = $('#modal .caixa');
  if (m.hidden) focoAntesModal = document.activeElement;
  caixa.classList.remove('larga', 'json', 'cb');
  $('#modal-titulo').textContent = titulo;
  $('#modal-corpo').innerHTML = corpo;
  m.hidden = false;
  $('#modal-ok').textContent = txtOk;
  $('#modal-ok').style.display = onOk ? '' : 'none';
  $('#modal-cancelar').onclick = fecharModal;
  $('#modal-ok').onclick = async () => {
    try { if (await onOk() !== false) fecharModal(); }
    catch (e) { status(e.message, 'erro'); avisar(e.message); }
  };
  document.removeEventListener('keydown', tratarFocoModal, true);
  document.addEventListener('keydown', tratarFocoModal, true);
  const primeiro = focaveis($('#modal-corpo'))[0] || $('#modal-ok') || $('#modal-cancelar');
  if (primeiro) setTimeout(() => primeiro.focus(), 0);
  return fecharModal;
}

export function baixar(nome, txt, tipo = 'text/plain') {
  const url = URL.createObjectURL(new Blob([txt], {type: tipo + ';charset=utf-8'}));
  const a = document.createElement('a');
  a.href = url; a.download = nome; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// ============================================================ utilitarios puros do modelo
export function normalizar(m) {
  for (const k of ['nos', 'barras', 'cargas_barras', 'cargas_nodais']) m[k] = m[k] || [];
  m.acoes = m.acoes || {};
  if (!('peso_proprio' in m)) m.peso_proprio = 'PP';
  if (!('gerar_combinacoes' in m) && !m.combinacoes) m.gerar_combinacoes = true;
  m.analise = m.analise || {};
  return m;
}

export function apoioVet(a) { if (Array.isArray(a)) return a.map(Number); return APOIOS[a || 'livre'] || APOIOS.livre; }
export function apoioNome(a) {
  if (!Array.isArray(a)) return a || 'livre';
  const s = JSON.stringify(a.map(Number));
  for (const [k, v] of Object.entries(APOIOS)) if (JSON.stringify(v) === s) return k;
  return 'personalizado';
}
export function libNome(l) { if (!l) return 'nenhuma'; if (Array.isArray(l)) return 'personalizado'; return l; }
export function mapaNos(m = estado.M) { const mp = {}; for (const n of (m?.nos || [])) mp[n.id] = n; return mp; }
export function proxId(lista) { return lista.reduce((a, x) => Math.max(a, +x.id || 0), 0) + 1; }
export function casos(m = estado.M) {
  const s = new Set();
  if (!m) return [];
  if (m.peso_proprio) s.add(m.peso_proprio);
  for (const c of [...(m.cargas_barras || []), ...(m.cargas_nodais || []), ...(m.cargas_pontuais || [])]) if (c.caso) s.add(c.caso);
  for (const p of m.paineis || []) for (const c of p.cargas || []) if (c.caso && +c.valor) s.add(c.caso);
  return [...s];
}

// validadores de referencia
export const idsDe = l => new Set((l || []).map(o => o.id));
export const refFalta = (ids, l, nome) => { const f = l.filter(i => !ids.has(i)); return f.length ? `${nome} inexistente: ${f.join(', ')}` : null; };
export function validaBarra(o, m = estado.M) {
  const ns = idsDe(m.nos);
  return refFalta(ns, [o.ni, o.nf], 'nó') || (o.ni === o.nf ? 'nó inicial igual ao final' : null) || (!o.secao ? 'sem perfil' : null);
}
export const validaCargaBarra = (o, m = estado.M) => refFalta(idsDe(m.barras), Array.isArray(o.barra) ? o.barra : [o.barra], 'barra');
export const validaCargaNo = (o, m = estado.M) => refFalta(idsDe(m.nos), [o.no], 'nó');
export const validaMovel = (o, m = estado.M) => (o.barras || []).length ? refFalta(idsDe(m.barras), o.barras, 'barra') : 'sem barras do caminho';

// Conta dependencias antes de excluir uma barra (para confirmacao e limpeza)
export function dependenciasBarra(bid, m = estado.M) {
  if (!m) return {cb: 0, cp: 0, cm: 0, vt: 0, pn: 0, total: 0};
  const cb = (m.cargas_barras || []).filter(c => (Array.isArray(c.barra) ? c.barra : [c.barra]).includes(bid)).length;
  const cp = (m.cargas_pontuais || []).filter(c => c.barra === bid).length;
  const cm = (m.cargas_moveis || []).filter(c => (c.barras || []).includes(bid)).length;
  const vt = m.vento && m.vento.barras ? Object.values(m.vento.barras).filter(l => Array.isArray(l) && l.includes(bid)).length : 0;
  const pn = (m.paineis || []).filter(p => p.receptoras && Array.isArray(p.receptoras.barras) && p.receptoras.barras.includes(bid)).length;
  return {cb, cp, cm, vt, pn, total: cb + cp + cm + vt + pn};
}

// Atualiza componente qfx/qfy/qfz de carga trapezoidal; remove o.qf quando igual a o.q.
export function atualizarQf(o, idx, valStr, iConv = x => x) {
  const txt = String(valStr ?? '').trim();
  if (txt === '') {
    if (!o.qf) return;
    o.qf[idx] = o.q[idx];
  } else {
    if (!o.qf) o.qf = [...o.q];
    o.qf[idx] = iConv(num(txt));
  }
  if (o.qf && o.qf.every((v, k) => Math.abs((+v || 0) - (+o.q[k] || 0)) < 1e-9)) delete o.qf;
}

// Mescla um modelo gerado (ex.: treliça) dentro do modelo atual preservando nós coincidentes,
// IDs sem colisão, material explícito das novas barras, apoios existentes e cargas remapeadas.
export function mesclarModeloNoAtual(atual, novo, opcoes = {}) {
  normalizar(atual);
  normalizar(novo);
  const {
    origem = [0, 0, 0],
    direcao = 'X',
    incluirApoios = false,
    incluirCargas = true,
    tol = 1e-3,
  } = opcoes;
  const [x0, y0, z0] = origem.map(v => +v || 0);
  const arred = v => Math.round(v * 1e6) / 1e6 || 0;
  const emY = String(direcao).toUpperCase() === 'Y';
  const rot2 = (x, y) => (emY ? [-y, x] : [x, y]);
  const rotApoio = ap => {
    if (Array.isArray(ap)) return emY ? [ap[1], ap[0], ap[2], ap[4], ap[3], ap[5]] : [...ap];
    return ap;
  };
  const rotVec3 = v => {
    if (!Array.isArray(v)) return v;
    const [rx, ry] = rot2(+v[0] || 0, +v[1] || 0);
    return [arred(rx), arred(ry), arred(+v[2] || 0)];
  };

  let proxNoId = proxId(atual.nos);
  const mapaNo = new Map();
  const nosIds = [];
  const nosReusados = [];
  for (const n of novo.nos) {
    const [rx, ry] = rot2(+n.x || 0, +n.y || 0);
    const nx = arred(x0 + rx);
    const ny = arred(y0 + ry);
    const nz = arred(z0 + (+n.z || 0));
    const ex = atual.nos.find(e => Math.hypot((+e.x || 0) - nx, (+e.y || 0) - ny, (+e.z || 0) - nz) <= tol);
    if (ex) {
      mapaNo.set(n.id, ex.id);
      nosReusados.push(ex.id);
      if (incluirApoios && n.apoio && n.apoio !== 'livre' && (!ex.apoio || ex.apoio === 'livre')) {
        ex.apoio = rotApoio(n.apoio);
      }
    } else {
      const novoNo = { ...JSON.parse(JSON.stringify(n)), id: proxNoId++, x: nx, y: ny, z: nz };
      if (!incluirApoios || !n.apoio || n.apoio === 'livre') delete novoNo.apoio;
      else novoNo.apoio = rotApoio(n.apoio);
      atual.nos.push(novoNo);
      mapaNo.set(n.id, novoNo.id);
      nosIds.push(novoNo.id);
    }
  }

  let proxBarraId = proxId(atual.barras);
  const mapaBarra = new Map();
  const barrasIds = [];
  const matPadraoNovo = novo.material_padrao || null;
  for (const b of novo.barras) {
    const nb = JSON.parse(JSON.stringify(b));
    nb.id = proxBarraId++;
    nb.ni = mapaNo.get(b.ni);
    nb.nf = mapaNo.get(b.nf);
    // Garante que barras metálicas não herdem um material_padrao de concreto do projeto atual
    if (!nb.material && matPadraoNovo) nb.material = matPadraoNovo;
    atual.barras.push(nb);
    mapaBarra.set(b.id, nb.id);
    barrasIds.push(nb.id);
  }

  if (incluirCargas) {
    for (const cb of novo.cargas_barras || []) {
      const nc = JSON.parse(JSON.stringify(cb));
      nc.barra = Array.isArray(cb.barra) ? cb.barra.map(id => mapaBarra.get(id)) : mapaBarra.get(cb.barra);
      if (!nc.local) {
        if (Array.isArray(nc.q)) nc.q = rotVec3(nc.q);
        if (Array.isArray(nc.qf)) nc.qf = rotVec3(nc.qf);
      }
      atual.cargas_barras.push(nc);
    }
    for (const cn of novo.cargas_nodais || []) {
      const nc = JSON.parse(JSON.stringify(cn));
      nc.no = mapaNo.get(cn.no);
      if ('Fx' in nc || 'Fy' in nc) {
        const [rx, ry] = rot2(+nc.Fx || 0, +nc.Fy || 0);
        if ('Fx' in nc || rx !== 0) nc.Fx = arred(rx);
        if ('Fy' in nc || ry !== 0) nc.Fy = arred(ry);
      }
      if ('Mx' in nc || 'My' in nc) {
        const [rx, ry] = rot2(+nc.Mx || 0, +nc.My || 0);
        if ('Mx' in nc || rx !== 0) nc.Mx = arred(rx);
        if ('My' in nc || ry !== 0) nc.My = arred(ry);
      }
      atual.cargas_nodais.push(nc);
    }
    if ((novo.cargas_pontuais || []).length) {
      atual.cargas_pontuais = atual.cargas_pontuais || [];
      for (const cp of novo.cargas_pontuais) {
        const nc = JSON.parse(JSON.stringify(cp));
        nc.barra = mapaBarra.get(cp.barra);
        if (!nc.local && Array.isArray(nc.F)) nc.F = rotVec3(nc.F);
        atual.cargas_pontuais.push(nc);
      }
    }
    for (const [k, v] of Object.entries(novo.acoes || {})) {
      if (!(k in atual.acoes)) atual.acoes[k] = JSON.parse(JSON.stringify(v));
    }
  }

  if (novo.materiais) {
    atual.materiais = atual.materiais || {};
    for (const [k, v] of Object.entries(novo.materiais)) {
      if (!(k in atual.materiais)) atual.materiais[k] = JSON.parse(JSON.stringify(v));
    }
  }
  if (!atual.material_padrao && novo.material_padrao) {
    atual.material_padrao = novo.material_padrao;
  }

  return { nosIds, nosReusados, barrasIds, mapaNo, mapaBarra };
}
