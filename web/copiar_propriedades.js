// CalcMetal - copiar propriedades (perfil e material) de uma barra para outras clicando ou arrastando janela.
// Mantem id, nos, beta, rotulas, flambagem, funcao, so_tracao, camada, bim, mista e cargas intactos.
import { estado, hooks, $, esc, status, mapaNos } from './estado.js';
import { CAD, def, finalizar, prompt_ } from './cad.js';
import { proj, linha, desenhar, alterado, renderBarras, renderSelecao } from './app.js';

// ============================================================ nucleo puro (sem DOM)
export const ehAuxiliar = b => !!(b && (b.auxiliar || /^\s*LIGACAO\b/i.test(String(b.secao || ''))));
export const ehMista = (b, m) => !!(b && (b.mista || (m?.lajes_mistas || []).some(l => (l.barras || []).includes(b.id))));

// copia secao e material da barra `de` para as barras em `ids`, sem tocar em tela nem em outros campos
export function copiarPropriedades(m, de, ids) {
  const r = {alteradas: 0, iguais: 0, auxiliares: 0, mistas: 0};
  const barras = m?.barras || [];
  const orig = barras.find(b => b.id === de);
  if (!orig || ehAuxiliar(orig)) return r;
  const matDe = orig.material || null;
  const porId = new Map(barras.map(b => [b.id, b]));
  for (const id of new Set(ids || [])) {
    if (id === de) continue;
    const b = porId.get(id);
    if (!b) continue;
    if (ehAuxiliar(b)) { r.auxiliares++; continue; }
    if (ehMista(b, m)) { r.mistas++; continue; }
    const matB = b.material || null;
    if (b.secao === orig.secao && matB === matDe) { r.iguais++; continue; }
    b.secao = orig.secao;
    if (matDe != null) b.material = matDe; else delete b.material;
    r.alteradas++;
  }
  return r;
}

export function mensagemCopia(secao, r, alvo) {
  const partes = [];
  if (r.alteradas) {
    partes.push(r.alteradas === 1 && alvo.length === 1
      ? `${secao} aplicado à barra ${alvo[0]}.`
      : `${secao} aplicado a ${r.alteradas} ${r.alteradas === 1 ? 'barra' : 'barras'}.`);
  }
  if (r.iguais) {
    partes.push(r.alteradas
      ? (r.iguais === 1 ? '1 já era igual.' : `${r.iguais} já eram iguais.`)
      : (alvo.length === 1 ? `Barra ${alvo[0]} já era igual.` : (r.iguais === 1 ? '1 barra já era igual.' : `${r.iguais} barras já eram iguais.`)));
  }
  if (r.auxiliares) {
    partes.push(r.auxiliares === 1 && alvo.length === 1
      ? `Barra ${alvo[0]} ignorada: é auxiliar (LIGACAO).`
      : (r.auxiliares === 1 ? '1 barra auxiliar (LIGACAO) ignorada.' : `${r.auxiliares} barras auxiliares (LIGACAO) ignoradas.`));
  }
  if (r.mistas) {
    partes.push(r.mistas === 1 && alvo.length === 1
      ? `Barra ${alvo[0]} ignorada: é de laje mista.`
      : (r.mistas === 1 ? '1 barra de laje mista ignorada.' : `${r.mistas} barras de laje mista ignoradas.`));
  }
  return partes.join(' ') || 'Nada para copiar.';
}

// ============================================================ botao no painel Propriedades
function inserirBotao() {
  const el = $('#selecao'); if (!el || !estado.M) return;
  if (CAD.selB.size > 1 || CAD.selN.size > 0) return;
  if (!estado.SEL || estado.SEL.tipo !== 'barra') return;
  const b = estado.M.barras.find(x => x.id === estado.SEL.id);
  if (!b || ehAuxiliar(b)) return;
  const cartao = $('#sb-secao', el)?.closest('.cartao'); if (!cartao) return;
  const div = document.createElement('div'); div.className = 'botoes';
  div.innerHTML = '<button type="button" class="btn" id="sb-copiar-prop" title="Depois clique nas barras de destino">Copiar propriedades</button>';
  $('button', div).onclick = () => { PINCEL.de = b.id; CAD.iniciar('COPIARPROP'); };
  cartao.appendChild(div);
}

// ============================================================ pincel no desenho (comando COPIARPROP / CPR)
const PINCEL = {de: null};

function barraPincel() {
  let el = $('#pincel-prop');
  if (!el) {
    const wrap = $('#canvas-wrap'); if (!wrap) return;
    el = document.createElement('div'); el.id = 'pincel-prop'; wrap.appendChild(el);
  }
  const ativo = !!(CAD.cmd && CAD.cmd.nome === 'COPIARPROP');
  const b = ativo && PINCEL.de != null ? estado.M?.barras.find(x => x.id === PINCEL.de) : null;
  if (PINCEL.de != null && (!b || ehAuxiliar(b))) PINCEL.de = null;
  el.hidden = !ativo;
  if (!ativo) { el.dataset.k = ''; return; }
  const k = b ? `${b.id}|${b.secao}|${b.material || ''}` : 'origem';
  if (el.dataset.k === k) return;
  el.dataset.k = k;
  if (!b) {
    el.innerHTML = '<b>Copiar propriedades</b><span class="dica">Clique na barra de origem</span><button type="button" class="btn mini">Concluir</button>';
  } else {
    const padrao = /^(CONC|CT|CC)\b/i.test(b.secao || '') ? (estado.M.concreto_padrao || 'C25') : (estado.M.material_padrao || 'Aco');
    const mat = b.material || `padrão (${padrao})`;
    el.innerHTML = `<b>Copiar da barra ${b.id}</b><span>${esc(b.secao)} · ${esc(mat)}</span>` +
      '<span class="dica">Clique nas barras de destino ou arraste uma janela</span><button type="button" class="btn primario mini">Concluir</button>';
  }
  $('button', el).onclick = () => { finalizar(); desenhar(); };
}

function aplicarPincel(ids) {
  const unicos = [...new Set(ids || [])];
  const alvo = unicos.filter(i => i !== PINCEL.de);
  if (!alvo.length) return status(unicos.length ? 'Esta é a barra de origem. Clique em outra.' : 'Nenhuma barra aqui.');
  const orig = estado.M?.barras.find(x => x.id === PINCEL.de);
  if (!orig || ehAuxiliar(orig)) { PINCEL.de = null; return status('Barra de origem indisponível. Clique em outra.', 'erro'); }
  const antes = JSON.stringify(estado.M);
  const r = copiarPropriedades(estado.M, PINCEL.de, alvo);
  if (r.alteradas && JSON.stringify(estado.M) !== antes) {
    CAD.pilhaDesf.push(antes);
    if (CAD.pilhaDesf.length > 150) CAD.pilhaDesf.shift();
    CAD.pilhaRef = []; CAD.salvo = true;
    renderBarras(); alterado(false); renderSelecao();
  }
  status(mensagemCopia(orig.secao, r, alvo), (r.auxiliares || r.mistas) ? 'erro' : '');
  desenhar();
}

export function initCopiarPropriedades() {
  def(['COPIARPROP', 'CPR'], () => ({
    requer: 'objeto',
    inicio() {
      if (PINCEL.de == null && CAD.selB.size === 1 && !CAD.selN.size) PINCEL.de = [...CAD.selB][0];
      else if (PINCEL.de == null && !CAD.selB.size && !CAD.selN.size && estado.SEL?.tipo === 'barra') PINCEL.de = estado.SEL.id;
      if (PINCEL.de != null) {
        const orig = estado.M?.barras.find(x => x.id === PINCEL.de);
        if (!orig) PINCEL.de = null;
        else if (ehAuxiliar(orig)) {
          PINCEL.de = null;
          status(`A barra ${orig.id} é auxiliar (LIGACAO) e não serve de origem. Clique em outra.`, 'erro');
        }
      }
      this.guia();
    },
    guia() {
      prompt_(PINCEL.de == null
        ? 'Clique na barra de onde copiar perfil e material (Enter ou Esc termina):'
        : `Clique nas barras que recebem perfil e material da barra ${PINCEL.de} (Enter ou Esc termina):`);
    },
    objeto(o) {
      if (PINCEL.de == null) {
        if (!o) return;
        const b = estado.M?.barras.find(x => x.id === o.id); if (!b) return;
        if (ehAuxiliar(b)) return status(`A barra ${b.id} é auxiliar (LIGACAO) e não serve de origem.`, 'erro');
        PINCEL.de = b.id; this.guia(); return;
      }
      aplicarPincel(o ? [o.id] : []);
    },
    janela(ids) {
      if (PINCEL.de != null) aplicarPincel(ids);
      else status('Clique primeiro na barra de origem.');
    },
    enter() { finalizar(); },
  }), 'copia perfil e material de uma barra para outras, clicando nelas');

  hooks.posRenderSelecao.push(inserirBotao);
  hooks.preSobreposicao.push(() => {
    const ativo = !!(CAD.cmd && CAD.cmd.nome === 'COPIARPROP');
    if (!ativo) PINCEL.de = null;
    barraPincel();
    if (ativo && PINCEL.de != null) {
      const b = estado.M?.barras.find(x => x.id === PINCEL.de), n = mapaNos(), a = b && n[b.ni], f = b && n[b.nf];
      if (a && f) linha(proj([a.x, a.y, a.z]), proj([f.x, f.y, f.z]), 'rgba(247,144,9,.75)', 7);
    }
  });
}
