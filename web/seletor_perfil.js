// CalcMetal - seletor de perfis: substitui a lista nativa do navegador em todo campo com list="lista-perfis*".
// Familias a esquerda, perfis com peso a direita; digitar filtra; setas e Enter escolhem. Texto livre continua valendo.
import { estado, $, $$, esc, normPerfil } from './estado.js';

const MODELO = 'No modelo', LIM = 300;
const RE_MISTA = /^(VMISTA|MISTA|PMISTA|PMISTA_REV)\b/i, RE_CONC = /^(CONC|CONC_T|CONC_CIRC|CT|CC)\b/i;
export const NOMES_FAMILIA = {'★': 'Meus perfis', Ue: 'Ue enrijecido', U: 'U simples', Ze: 'Z enrijecido', Z: 'Z simples', Cr: 'Cartola', L: 'Cantoneira', CA: 'Caixa (CA)', IE: 'I enrijecido', IENR: 'I enrijecido',
  '2L': '2 cantoneiras', '2LF': '2 cantoneiras (frente)', '2U': '2U', '2Ue': '2Ue', CU: 'Caixa de 2U', '2RED': '2 redondos', BOX: 'Tubo retangular', TR: 'Tubo retangular', TUBO: 'Tubo redondo', TC: 'Tubo circular',
  W: 'W', HP: 'HP', HP_EN: 'HP europeu', WT: 'T (WT)', IPE: 'IPE', HE: 'HE', HL: 'HL', HD: 'HD', CS: 'CS', CVS: 'CVS', VS: 'VS', I: 'I soldado', PS: 'PS', ULAM: 'U laminado', LLM: 'Cantoneira laminada',
  RET: 'Barra chata', RED: 'Barra redonda', CONC: 'Retangular', CONC_T: 'Seção T', CONC_CIRC: 'Circular', VMISTA: 'Viga mista', PMISTA: 'Pilar misto', PMISTA_REV: 'Pilar misto revestido'};
const P = {i: 'M3 2.5h10M3 13.5h10M8 2.5v11', u: 'M12.5 2.5h-8v11h8', ue: 'M12 5V2.5H4.5v11H12V11', z: 'M12.5 5V2.5H8v11H3.5V11', cr: 'M2 13.5h3v-11h6v11h3', l: 'M4 2.5v11h9', l2: 'M7 2.5v11H1.5M9 2.5v11h5.5',
  box: 'M4 2.5h8v11H4zM6 4.5h4v7H6z', tub: 'M8 2.5a5.5 5.5 0 1 0 .01 0M8 4.8a3.2 3.2 0 1 0 .01 0', t: 'M2.5 3.5h11M8 3.5v10', ret: 'M6 2.5h4v11H6z', red: 'M8 4a4 4 0 1 0 .01 0', conc: 'M4.5 2h7v12h-7zM6.5 4h.01M9.5 4h.01M6.5 12h.01M9.5 12h.01', mis: 'M2 2.5h12v3H2zM5 13.5h6M5 5.5h6M8 5.5v8', cir: 'M8 2.5a5.5 5.5 0 1 0 .01 0'};
const ICONE = {Ue: 'ue', U: 'u', ULAM: 'u', Ze: 'z', Z: 'z', Cr: 'cr', L: 'l', LLM: 'l', '2L': 'l2', '2LF': 'l2', CA: 'box', CU: 'box', BOX: 'box', TR: 'box', TUBO: 'tub', TC: 'tub', WT: 't', CONC_T: 't', RET: 'ret', RED: 'red', '2RED': 'red', CONC: 'conc', CONC_CIRC: 'cir', VMISTA: 'mis', PMISTA: 'mis', PMISTA_REV: 'mis'};
export const familiaDe = n => String(n).trim().split(/\s+/)[0];
const icone = n => `<svg viewBox="0 0 16 16" aria-hidden="true"><path d="${P[ICONE[familiaDe(n)] || 'i']}"/></svg>`;

// itens permitidos no campo (aco, misto ou todos)
export function itensDoCampo(itens, lista) {
  if (lista === 'lista-perfis-metalica') return itens.filter(i => !RE_CONC.test(i.nome) && !RE_MISTA.test(i.nome));
  if (lista === 'lista-perfis-mista') return itens.filter(i => RE_MISTA.test(i.nome));
  return itens;
}
// busca por pedacos em qualquer ordem ("200 15 w"); quem comeca com o texto vem antes
export function filtrarPerfis(itens, texto) {
  const inteiro = normPerfil(texto), partes = String(texto).trim().toLowerCase().replace(/\s*[x×]\s*/g, 'x').split(/\s+/).map(normPerfil).filter(Boolean);
  if (!partes.length) return itens;
  const pos = i => i.chave === inteiro ? 0 : i.chave.startsWith(inteiro) ? 1 : 2;
  return itens.filter(i => partes.every(p => i.chave.includes(p))).map((i, k) => [pos(i), k, i]).sort((a, b) => a[0] - b[0] || a[1] - b[1]).map(x => x[2]);
}

let S = null;                                            // {campo, lista, grupo, digitou, ativo, el}
const doModelo = base => {
  const n = {}; for (const b of (estado.M && estado.M.barras) || []) if (b.secao) n[b.secao] = (n[b.secao] || 0) + 1;
  return Object.entries(n).sort((a, b) => b[1] - a[1]).map(([nome, q]) => ({...(base.find(i => i.nome === nome) || {nome, chave: normPerfil(nome)}), usos: q, grupo: MODELO}));
};
function dados() {
  const base = itensDoCampo(estado.PERFIS.itens, S.lista), mod = itensDoCampo(doModelo(estado.PERFIS.itens), S.lista);
  const fams = []; const vis = new Set();
  for (const i of base) if (!vis.has(i.familia)) { vis.add(i.familia); fams.push({f: i.familia, g: i.grupo}); }
  return {base, mod, fams};
}
function desenharLista() {
  const {base, mod, fams} = dados(), q = S.digitou ? S.campo.value : '', cont = {};
  let it;
  if (q.trim()) {
    const ach = filtrarPerfis(base, q); for (const i of ach) cont[i.familia] = (cont[i.familia] || 0) + 1;
    it = S.filtro ? ach.filter(i => i.familia === S.filtro) : ach;
  } else it = S.grupo === MODELO ? mod : base.filter(i => i.familia === S.grupo);
  S.itens = it.slice(0, LIM);
  let g = '';
  $('.sp-fam', S.el).innerHTML = (mod.length && !q.trim() ? `<button type="button" data-f="${MODELO}" class="${S.grupo === MODELO ? 'on' : ''}">${MODELO}<i>${mod.length}</i></button>` : '') +
    (q.trim() ? `<button type="button" data-f="" class="${S.filtro ? '' : 'on'}">Todas<i>${Object.values(cont).reduce((a, b) => a + b, 0)}</i></button>` : '') +
    fams.filter(x => !q.trim() || cont[x.f]).map(x => { const cab = x.g !== g && x.f !== '★' ? `<div class="sp-g">${esc(x.g)}</div>` : ''; g = x.g;
      return `${cab}<button type="button" data-f="${esc(x.f)}" class="${(q.trim() ? S.filtro : S.grupo) === x.f ? 'on' : ''}" title="${esc(x.f)}">${esc(NOMES_FAMILIA[x.f] || x.f)}${q.trim() ? `<i>${cont[x.f]}</i>` : ''}</button>`; }).join('');
  const atual = normPerfil(S.campo.value);
  if (S.ativo >= S.itens.length) S.ativo = -1;
  if (q.trim() && S.ativo < 0 && (it.length === 1 || (it[0] && it[0].chave === atual))) S.ativo = 0;
  $('.sp-it', S.el).innerHTML = S.itens.map((i, k) => `<div class="sp-l${k === S.ativo ? ' ativo' : ''}${i.chave === atual ? ' atual' : ''}" role="option" id="sp-op-${k}" aria-selected="${k === S.ativo}" data-k="${k}">${icone(i.nome)}<span>${esc(i.nome)}</span><small>${[i.usos && `${i.usos} barra${i.usos > 1 ? 's' : ''}`, i.kg && i.kg.toFixed(1).replace('.', ',') + ' kg/m'].filter(Boolean).join(' · ')}</small></div>`).join('') +
    (it.length > LIM ? `<div class="sp-n">Mais ${it.length - LIM} perfis. Digite para filtrar.</div>` : '') +
    (!it.length ? `<div class="sp-n">${q.trim() ? `Nenhum perfil da lista com “${esc(q)}”. Enter usa o texto digitado.` : 'Nenhum perfil.'}</div>` : '');
  S.campo.setAttribute('aria-activedescendant', S.ativo >= 0 ? `sp-op-${S.ativo}` : '');
}
function mostrarAtivo(centro) { $('.sp-l.ativo, .sp-l.atual', S.el)?.scrollIntoView({block: centro ? 'center' : 'nearest'}); $('.sp-fam .on', S.el)?.scrollIntoView({block: 'nearest'}); }
function posicionar() {
  const r = S.campo.getBoundingClientRect(), W = Math.min(Math.max(430, r.width), innerWidth - 16), abaixo = innerHeight - r.bottom - 10, acima = r.top - 10;
  const H = Math.min(360, Math.max(abaixo, acima)), cima = abaixo < Math.min(H, 240) && acima > abaixo;
  Object.assign(S.el.style, {width: W + 'px', height: Math.min(H, cima ? acima : abaixo) + 'px', left: Math.max(8, Math.min(r.left, innerWidth - W - 8)) + 'px', top: cima ? '' : r.bottom + 3 + 'px', bottom: cima ? innerHeight - r.top + 3 + 'px' : ''});
}
function abrir(campo) {
  if (S && S.campo === campo) return; fechar();
  if (!estado.PERFIS.itens.length || campo.disabled || campo.readOnly) return;
  const el = document.createElement('div'); el.id = 'sel-perfil'; el.innerHTML = '<div class="sp-fam"></div><div class="sp-it" role="listbox" id="sp-lista"></div><div class="sp-pe">Digite para filtrar · ↑ ↓ escolhe · Enter confirma · Esc fecha</div>';
  document.body.appendChild(el);
  S = {campo, lista: campo.dataset.perfis, el, digitou: false, ativo: -1, filtro: '', grupo: ''};
  const {base, mod} = dados(), a = base.find(i => i.chave === normPerfil(campo.value));
  S.grupo = a ? a.familia : mod.length ? MODELO : (base[0] || {}).familia;
  campo.setAttribute('role', 'combobox'); campo.setAttribute('aria-expanded', 'true'); campo.setAttribute('aria-controls', 'sp-lista'); campo.autocomplete = 'off';
  el.addEventListener('mousedown', e => {                // mousedown: age antes de o campo perder o foco
    e.preventDefault();
    const l = e.target.closest('.sp-l'), f = e.target.closest('[data-f]');
    if (l) escolher(S.itens[+l.dataset.k].nome);
    else if (f) { if (S.digitou && S.campo.value.trim()) S.filtro = f.dataset.f; else S.grupo = f.dataset.f; S.ativo = -1; desenharLista(); $('.sp-it', S.el).scrollTop = 0; }
  });
  posicionar(); desenharLista(); mostrarAtivo(true);
}
function fechar() { if (!S) return; S.campo.setAttribute('aria-expanded', 'false'); S.campo.removeAttribute('aria-activedescendant'); S.el.remove(); S = null; }
function escolher(nome) {
  const c = S.campo; fechar(); c.value = nome;
  c.dispatchEvent(new Event('input', {bubbles: true})); fechar(); c.dispatchEvent(new Event('change', {bubbles: true}));
}
const ehCampo = t => {
  if (!t || t.tagName !== 'INPUT') return false;
  const l = t.getAttribute('list'); if (l && l.startsWith('lista-perfis')) { t.dataset.perfis = l; t.removeAttribute('list'); }
  return !!t.dataset.perfis;
};
export function initSeletorPerfil() {
  document.addEventListener('focusin', e => { if (ehCampo(e.target)) { const t = e.target; if (t.id !== 'cmd-input') setTimeout(() => document.activeElement === t && t.select(), 0); abrir(t); } else if (S && !S.el.contains(e.target)) fechar(); });
  document.addEventListener('pointerdown', e => {
    if (ehCampo(e.target)) { if (document.activeElement === e.target) abrir(e.target); }   // clique de novo reabre
    else if (S && !S.el.contains(e.target)) fechar();
  }, true);
  document.addEventListener('focusout', e => { if (S && e.target === S.campo) fechar(); });
  document.addEventListener('input', e => {
    if (!e.isTrusted || !ehCampo(e.target)) return;
    if (!S) abrir(e.target); if (!S) return;
    S.digitou = true; S.filtro = ''; S.ativo = -1; desenharLista(); $('.sp-it', S.el).scrollTop = 0;
  });
  addEventListener('keydown', e => {                     // window, na captura: antes do Esc das janelas e do canvas
    if (!ehCampo(e.target)) return;
    if (!S) { if (e.key === 'ArrowDown') { e.preventDefault(); e.stopPropagation(); abrir(e.target); } return; }
    const n = S.itens.length, ir = k => { e.preventDefault(); e.stopPropagation(); S.ativo = Math.max(0, Math.min(n - 1, k)); desenharLista(); mostrarAtivo(); };
    const at = S.ativo >= 0 ? S.ativo : S.itens.findIndex(i => i.chave === normPerfil(S.campo.value));
    if (e.key === 'ArrowDown' && n) ir(at + 1); else if (e.key === 'ArrowUp' && n) ir(at - 1);
    else if (e.key === 'PageDown' && n) ir(at + 10); else if (e.key === 'PageUp' && n) ir(at - 10);
    else if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); fechar(); }
    else if (e.key === 'Enter') {
      if (S.ativo < 0) { fechar(); return; }             // texto livre: segue o caminho normal do campo
      const cmd = S.campo.id === 'cmd-input', nome = S.itens[S.ativo].nome;
      if (cmd) { S.campo.value = nome; fechar(); return; }
      e.preventDefault(); e.stopPropagation(); escolher(nome);
    }
  }, true);
  addEventListener('resize', fechar);
  document.addEventListener('scroll', e => { if (S && !S.el.contains(e.target) && e.target !== S.campo) posicionar(); }, true);
}
