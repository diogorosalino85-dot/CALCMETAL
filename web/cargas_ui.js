// CalcMetal - Assistente Visual de Cargas (inspirado em SkyCiv, Dlubal RFEM 6 e CYPE 3D)
// Fluxo intuitivo: escolha do caso (com auto-classificacao NBR 8681), magnitude sempre positiva
// com seletor de direcao, diagrama SVG ao vivo, presets NBR 6120 e aplicacao direta na selecao.
import { estado, $, $$, esc, fmt, num, modal, fecharModal, status, casos, proxId, CAT_PERM, CAT_VAR } from './estado.js';
import { UN, vUN } from './unidades.js';
import { CAD, salvarEstado } from './cad.js';
import { alterado, renderCargas, renderAcoes, atualizarContadores, atualizarCasosCargas, abrirAba, desenhar } from './app.js';
import { paineis, criarPainel } from './paineis.js';
import { abrirCombinacoes } from './combinacoes.js';
import { acaoPesoProprio } from './camadas.js';

export const ROTULOS_CAT = {
  // Permanentes (NBR 8681 Tab. 1)
  metalica: 'Estrutura metálica (γg=1,25)',
  pre_moldada: 'Pré-moldado (γg=1,30)',
  industrializados: 'Industrializados (γg=1,30)',
  moldada_local: 'Concreto moldado no local (γg=1,35)',
  industrializados_adicoes: 'Industr. c/ adições (γg=1,40)',
  geral: 'Permanente geral / alvenaria (γg=1,50)',
  agrupadas: 'Permanentes agrupadas (γg=1,35)',
  indireta: 'Ação permanente indireta (γg=1,20)',
  // Variaveis (NBR 8681 Tab. 2 / Tab. 5)
  uso_residencial: 'Sobrecarga residencial (γq=1,50 · ψ0=0,5)',
  uso_comercial: 'Sobrecarga comercial / escritório (γq=1,50 · ψ0=0,7)',
  deposito: 'Depósito / biblioteca (γq=1,50 · ψ0=0,8)',
  cobertura: 'Sobrecarga de cobertura (γq=1,50 · ψ0=0,8)',
  vento: 'Vento NBR 6123 (γq=1,40 · ψ0=0,6)',
  temperatura: 'Temperatura (γq=1,20 · ψ0=0,6)',
  temperatura_equipamentos: 'Temp. equipamentos (γq=1,50 · ψ0=0,6)',
  truncada: 'Truncada / especial (γq=1,20 · ψ0=0,8)',
  passarela: 'Passarela (γq=1,50 · ψ0=0,6)',
  viga_rolamento: 'Viga de rolamento (γq=1,50 · ψ0=1,0)',
  ponte_rolante_pilares: 'Ponte rolante em pilares (γq=1,50 · ψ0=0,7)',
};

export const CASOS_PRESET = [
  {nome: 'CP', rotulo: 'CP — Permanente (Alvenaria / Piso)', natureza: 'permanente', categoria: 'geral', cor: '#0f766e'},
  {nome: 'SC', rotulo: 'SC — Sobrecarga Comercial / Uso', natureza: 'variavel', categoria: 'uso_comercial', cor: '#2563eb'},
  {nome: 'RES', rotulo: 'RES — Sobrecarga Residencial', natureza: 'variavel', categoria: 'uso_residencial', cor: '#3b82f6'},
  {nome: 'COB', rotulo: 'COB — Cobertura / Telhado', natureza: 'variavel', categoria: 'cobertura', cor: '#d97706'},
  {nome: 'V', rotulo: 'V — Vento (NBR 6123)', natureza: 'variavel', categoria: 'vento', cor: '#0891b2'},
];

const DIRECOES = [
  {id: 'grav', rot: 'Gravidade (↓ −Z global)', vec: [0, 0, -1], sis: 'global'},
  {id: 'cima', rot: 'Para cima (↑ +Z global)', vec: [0, 0, 1], sis: 'global'},
  {id: 'px', rot: 'Horizontal (→ +X global)', vec: [1, 0, 0], sis: 'global'},
  {id: 'nx', rot: 'Horizontal (← −X global)', vec: [-1, 0, 0], sis: 'global'},
  {id: 'py', rot: 'Horizontal (+Y global)', vec: [0, 1, 0], sis: 'global'},
  {id: 'ny', rot: 'Horizontal (−Y global)', vec: [0, -1, 0], sis: 'global'},
  {id: 'loc_nz', rot: 'Normal local (−z barra)', vec: [0, 0, -1], sis: 'local'},
];

const PRESETS_DIST = [
  {lbl: 'Alvenaria 15cm', val: 5.0, caso: 'CP', dir: 'grav'},
  {lbl: 'Drywall', val: 1.5, caso: 'CP', dir: 'grav'},
  {lbl: 'Cobertura / Telha', val: 2.5, caso: 'COB', dir: 'grav'},
  {lbl: 'Viga piso', val: 12.0, caso: 'SC', dir: 'grav'},
];

const PRESETS_AREA = [
  {lbl: 'Residencial (2,0)', val: 2.0, caso: 'RES'},
  {lbl: 'Escritório (2,5)', val: 2.5, caso: 'SC'},
  {lbl: 'Telha met. (0,15)', val: 0.15, caso: 'CP'},
  {lbl: 'Cobertura (0,25)', val: 0.25, caso: 'COB'},
];

export function corDoCaso(nome) {
  const M = estado.M;
  if (M && nome === M.peso_proprio) return '#64748b';
  const ac = (M && M.acoes && M.acoes[nome]) || {};
  if (ac.categoria === 'vento' || /^V/i.test(nome)) return '#0891b2';
  if (ac.categoria === 'cobertura' || /^COB/i.test(nome)) return '#d97706';
  if (ac.natureza === 'permanente' || /^CP/i.test(nome)) return '#0f766e';
  return '#2563eb';
}

export function garantirCasoClassificado(nome, presetKey = null) {
  const M = estado.M;
  if (!M || !nome) return;
  M.acoes = M.acoes || {};
  if (M.acoes[nome]) return;
  if (nome === M.peso_proprio) {
    M.acoes[nome] = acaoPesoProprio(M);
    return;
  }
  const p = CASOS_PRESET.find(x => x.nome === (presetKey || nome));
  if (p) {
    M.acoes[nome] = {natureza: p.natureza, categoria: p.categoria};
  } else if (/^(CP|G|PP|ALV|TELHA)/i.test(nome)) {
    M.acoes[nome] = {natureza: 'permanente', categoria: 'geral'};
  } else if (/^V/i.test(nome)) {
    M.acoes[nome] = {natureza: 'variavel', categoria: 'vento'};
  } else if (/^COB/i.test(nome)) {
    M.acoes[nome] = {natureza: 'variavel', categoria: 'cobertura'};
  }
  // nome que não diz o que é: fica sem classificação, e a tela pede para o usuário escolher
}

function _svgCargaDiagrama(aba, val, valF, dirId, posA) {
  const W = 320, H = 96;
  const cor = dirId === 'cima' ? '#0891b2' : '#dc2626';
  const v = Math.max(0.01, Math.abs(num(val) || 5));
  const vf = valF === '' ? v : Math.max(0, Math.abs(num(valF)));
  const mMax = Math.max(v, vf, 0.01);

  // Barra horizontal de referencia
  let corpo = `<line x1="40" y1="68" x2="280" y2="68" stroke="#334155" stroke-width="4" stroke-linecap="round"/>
    <polygon points="40,70 33,82 47,82" fill="#cbd5e1" stroke="#475569" stroke-width="1"/>
    <polygon points="280,70 273,82 287,82" fill="#cbd5e1" stroke="#475569" stroke-width="1"/>`;

  if (aba === 'distribuida') {
    const cima = dirId === 'cima';
    const yBase = cima ? 66 : 64;
    const h1 = 12 + (v / mMax) * 32;
    const h2 = 12 + (vf / mMax) * 32;
    const y1 = cima ? yBase + h1 * 0.45 : yBase - h1;
    const y2 = cima ? yBase + h2 * 0.45 : yBase - h2;
    if (dirId === 'px' || dirId === 'nx' || dirId === 'py' || dirId === 'ny') {
      const sgn = (dirId === 'nx' || dirId === 'ny') ? -1 : 1;
      for (const x of [70, 125, 180, 235]) {
        corpo += `<line x1="${x}" y1="42" x2="${x + sgn * 28}" y2="42" stroke="${cor}" stroke-width="2"/>
          <polygon points="${x + sgn * 32},42 ${x + sgn * 23},37 ${x + sgn * 23},47" fill="${cor}"/>`;
      }
      corpo += `<text x="160" y="24" text-anchor="middle" font-size="11" font-weight="600" fill="${cor}">q = ${fmt(v, 2)} ${UN.q} (${dirId.toUpperCase()})</text>`;
    } else {
      corpo += `<polygon points="40,${yBase} 40,${y1.toFixed(1)} 280,${y2.toFixed(1)} 280,${yBase}" fill="${cor}" fill-opacity="0.12" stroke="${cor}" stroke-width="1.3"/>`;
      for (let i = 0; i <= 6; i++) {
        const t = i / 6, x = 40 + 240 * t, yt = y1 + (y2 - y1) * t;
        const tip = cima ? yt - 10 : yBase;
        corpo += `<line x1="${x.toFixed(1)}" y1="${yt.toFixed(1)}" x2="${x.toFixed(1)}" y2="${tip.toFixed(1)}" stroke="${cor}" stroke-width="1.4"/>
          <polygon points="${x.toFixed(1)},${tip.toFixed(1)} ${(x - 3).toFixed(1)},${(tip + (cima ? 6 : -6)).toFixed(1)} ${(x + 3).toFixed(1)},${(tip + (cima ? 6 : -6)).toFixed(1)}" fill="${cor}"/>`;
      }
      const rot = Math.abs(v - vf) < 1e-6 ? `${fmt(v, 2)} ${UN.q}` : `${fmt(v, 2)} → ${fmt(vf, 2)} ${UN.q}`;
      corpo += `<text x="160" y="${cima ? 18 : 16}" text-anchor="middle" font-size="11" font-weight="600" fill="${cor}">q = ${rot}</text>`;
    }
  } else if (aba === 'pontual') {
    const a = Math.max(0.05, Math.min(0.95, Number(posA) || 0.5));
    const x = 40 + 240 * a;
    corpo += `<line x1="${x.toFixed(1)}" y1="22" x2="${x.toFixed(1)}" y2="62" stroke="${cor}" stroke-width="2.6"/>
      <polygon points="${x.toFixed(1)},66 ${(x - 5).toFixed(1)},54 ${(x + 5).toFixed(1)},54" fill="${cor}"/>
      <text x="${x.toFixed(1)}" y="15" text-anchor="middle" font-size="11" font-weight="600" fill="${cor}">F = ${fmt(v, 2)} ${UN.f}</text>`;
  } else {
    corpo = `<circle cx="160" cy="60" r="6" fill="#0f172a"/>
      <line x1="160" y1="18" x2="160" y2="51" stroke="${cor}" stroke-width="2.6"/>
      <polygon points="160,55 154,43 166,43" fill="${cor}"/>
      <text x="160" y="13" text-anchor="middle" font-size="11" font-weight="600" fill="${cor}">Nó — ${fmt(v, 2)} ${UN.f}</text>`;
  }
  return `<svg viewBox="0 0 ${W} ${H}" class="cg-svg" xmlns="http://www.w3.org/2000/svg">${corpo}</svg>`;
}

export function abrirAssistenteCargas(abaInicial = 'distribuida') {
  if (!estado.M) return status('Abra ou crie um modelo primeiro.', 'erro');
  let aba = abaInicial;
  const selB = [...CAD.selB];
  const selN = [...CAD.selN];
  const todosCasos = () => {
    const set = new Set([...casos(estado.M).filter(c => c !== estado.M.peso_proprio), 'CP', 'SC', 'COB', 'V']);
    return [...set];
  };

  modal('Assistente de Cargas (estilo SkyCiv / RFEM 6)', `<div id="cg-root"></div>`, null);
  $('#modal .caixa').classList.add('larga');

  const render = () => {
    const root = $('#cg-root'); if (!root) return;
    const cs = todosCasos();
    const casoDef = ($('#caso-cargas')?.value && $('#caso-cargas').value !== '__todos__' && $('#caso-cargas').value !== estado.M.peso_proprio)
      ? $('#caso-cargas').value : (cs[0] || 'CP');

    const tabsHTML = [
      ['distribuida', 'Distribuída em barra'],
      ['pontual', 'Pontual em barra'],
      ['nodal', 'Nodal (força / momento)'],
      ['painel', 'Painel por área (m²)'],
    ].map(([k, rot]) => `<button type="button" class="cg-tab ${aba === k ? 'ativa' : ''}" data-cg-tab="${k}">${rot}</button>`).join('');

    const casoSelHTML = `
      <div class="cg-row">
        <label style="flex:1">Caso de carga (com classificação NBR 8681 automática)
          <div style="display:flex;gap:4px">
            <select id="cg-caso" style="flex:1">
              ${cs.map(c => `<option value="${esc(c)}" ${c === casoDef ? 'selected' : ''}>${esc(c)}${estado.M.acoes?.[c] ? ' — ' + (ROTULOS_CAT[estado.M.acoes[c].categoria] || estado.M.acoes[c].natureza) : ''}</option>`).join('')}
            </select>
            <input id="cg-caso-novo" placeholder="ou novo (ex.: SC2)" style="width:125px">
          </div>
        </label>
        <div class="cg-badges" style="align-self:flex-end;display:flex;gap:4px">
          <button type="button" class="mini" id="cg-ir-comb" title="Abrir Wizard de Combinações NBR 8681">Combinações…</button>
        </div>
      </div>`;

    let corpoHTML = '';
    if (aba === 'distribuida') {
      corpoHTML = `
        <div class="cg-presets"><span>Presets NBR 6120:</span>${PRESETS_DIST.map((p, i) => `<button type="button" class="cg-chip" data-cg-pre="${i}">${esc(p.lbl)} (${p.val})</button>`).join('')}</div>
        <div class="ea-grid">
          <label>Magnitude q (${UN.q}, sempre positiva)<input id="cg-val" type="number" step="0.5" min="0" value="5.0"></label>
          <label>Fim qf (vazio = uniforme)<input id="cg-valf" type="number" step="0.5" min="0" placeholder="= q"></label>
          <label>Direção e sentido<select id="cg-dir">${DIRECOES.map(d => `<option value="${d.id}">${d.rot}</option>`).join('')}</select></label>
          <label>Barras alvo (ex.: 1,2,3)<input id="cg-barras" value="${selB.join(', ')}" placeholder="${selB.length ? '' : 'selecione ou digite IDs'}"></label>
        </div>
        <div id="cg-preview">${_svgCargaDiagrama('distribuida', 5.0, '', 'grav', 0.5)}</div>
        <div class="botoes" style="margin-top:8px">
          <button type="button" class="btn primario" id="cg-aplicar">Aplicar carga distribuída</button>
          <button type="button" class="btn" id="cg-sel-todas">Usar todas as barras</button>
        </div>`;
    } else if (aba === 'pontual') {
      corpoHTML = `
        <div class="ea-grid">
          <label>Força F (${UN.f}, sempre positiva)<input id="cg-val" type="number" step="1" min="0" value="10.0"></label>
          <label>Posição a partir de ni (${UN.l})<input id="cg-posa" type="number" step="0.25" min="0" value="2.0"></label>
          <label>Direção e sentido<select id="cg-dir">${DIRECOES.map(d => `<option value="${d.id}">${d.rot}</option>`).join('')}</select></label>
          <label>Barra alvo (ID)<input id="cg-barras" value="${selB[0] ?? (estado.M.barras[0]?.id ?? '')}"></label>
        </div>
        <div id="cg-preview">${_svgCargaDiagrama('pontual', 10.0, '', 'grav', 0.5)}</div>
        <div class="botoes" style="margin-top:8px">
          <button type="button" class="btn primario" id="cg-aplicar">Aplicar força concentrada</button>
        </div>`;
    } else if (aba === 'nodal') {
      corpoHTML = `
        <div class="ea-grid">
          <label>Força F (${UN.f}, sempre positiva)<input id="cg-val" type="number" step="1" min="0" value="15.0"></label>
          <label>Direção e sentido<select id="cg-dir">${DIRECOES.filter(d => d.sis === 'global').map(d => `<option value="${d.id}">${d.rot}</option>`).join('')}</select></label>
          <label>Momento My (${UN.m}, opcional)<input id="cg-my" type="number" step="1" value="0"></label>
          <label>Nós alvo (ex.: 2,4)<input id="cg-nos" value="${selN.join(', ')}" placeholder="${selN.length ? '' : 'selecione ou digite IDs'}"></label>
        </div>
        <div id="cg-preview">${_svgCargaDiagrama('nodal', 15.0, '', 'grav', 0.5)}</div>
        <div class="botoes" style="margin-top:8px">
          <button type="button" class="btn primario" id="cg-aplicar">Aplicar carga nodal</button>
        </div>`;
    } else {
      const pns = paineis();
      corpoHTML = `
        <div class="dica" style="margin-bottom:6px">Painéis distribuem automaticamente cargas por área (<b>kN/m²</b>) nas barras receptoras por faixa de influência (estilo SkyCiv / RFEM 6 Load Transfer Surface).</div>
        <div class="cg-presets"><span>Referência NBR 6120:</span>${PRESETS_AREA.map(p => `<span class="cg-chip static">${esc(p.lbl)} kN/m²</span>`).join('')}</div>
        <div class="botoes" style="margin:8px 0">
          <button type="button" class="btn primario" id="cg-desenhar-painel">Desenhar novo painel clicando vértices (PAINEL)</button>
          ${selN.length >= 3 ? `<button type="button" class="btn" id="cg-painel-sel">Criar com ${selN.length} nós selecionados</button>` : ''}
        </div>
        <div class="dica">${pns.length ? `Painéis existentes: <b>${pns.map(p => `P${p.id}${p.nome ? ' (' + esc(p.nome) + ')' : ''}`).join(', ')}</b>.` : 'Nenhum painel criado ainda.'}</div>`;
    }

    root.innerHTML = `<div class="cg-tabs">${tabsHTML}</div>${aba !== 'painel' ? casoSelHTML : ''}${corpoHTML}<div id="cg-msg" class="dica" style="margin-top:6px"></div>`;

    $$('[data-cg-tab]', root).forEach(b => b.onclick = () => { aba = b.dataset.cgTab; render(); });
    if ($('#cg-ir-comb')) $('#cg-ir-comb').onclick = () => { fecharModal(); abrirCombinacoes(); };

    if (aba === 'painel') {
      $('#cg-desenhar-painel').onclick = () => { fecharModal(); CAD.iniciar?.('PAINEL'); $('#cmd-input')?.focus(); };
      if ($('#cg-painel-sel')) $('#cg-painel-sel').onclick = () => { fecharModal(); criarPainel(selN); };
      return;
    }

    const atuPrev = () => {
      const pv = $('#cg-preview');
      if (pv) pv.innerHTML = _svgCargaDiagrama(aba, $('#cg-val')?.value, $('#cg-valf')?.value ?? '', $('#cg-dir')?.value || 'grav', 0.5);
    };
    ['#cg-val', '#cg-valf', '#cg-dir', '#cg-posa'].forEach(sel => { const el = $(sel, root); if (el) el.oninput = atuPrev; });

    $$('[data-cg-pre]', root).forEach(btn => btn.onclick = () => {
      const p = PRESETS_DIST[Number(btn.dataset.cgPre)];
      if ($('#cg-val')) $('#cg-val').value = p.val;
      if ($('#cg-dir')) $('#cg-dir').value = p.dir;
      if ($('#cg-caso') && [...$('#cg-caso').options].some(o => o.value === p.caso)) $('#cg-caso').value = p.caso;
      atuPrev();
    });

    if ($('#cg-sel-todas')) $('#cg-sel-todas').onclick = () => {
      $('#cg-barras').value = estado.M.barras.map(b => b.id).join(', ');
    };

    $('#cg-aplicar').onclick = () => {
      const msg = $('#cg-msg');
      const casoNome = ($('#cg-caso-novo')?.value || '').trim() || $('#cg-caso').value || 'CP';
      const dir = DIRECOES.find(d => d.id === $('#cg-dir').value) || DIRECOES[0];
      const mag = num($('#cg-val').value);
      if (!(mag > 0)) { msg.innerHTML = '<div class="erro">Informe uma magnitude maior que zero.</div>'; return; }

      salvarEstado();
      garantirCasoClassificado(casoNome);
      if (aba === 'distribuida') {
        const ids = ($('#cg-barras').value || '').split(/[,;\s]+/).filter(Boolean).map(Number).filter(n => estado.M.barras.some(b => b.id === n));
        if (!ids.length) { msg.innerHTML = '<div class="erro">Informe ao menos uma barra válida (ou clique em "Usar todas as barras").</div>'; return; }
        const q = dir.vec.map(v => UN.iQ(v * mag));
        const obj = {id: proxId(estado.M.cargas_barras), caso: casoNome, barra: ids.length === 1 ? ids[0] : ids, q, sistema: dir.sis};
        const vfTxt = ($('#cg-valf').value || '').trim();
        if (vfTxt !== '') obj.qf = dir.vec.map(v => UN.iQ(v * num(vfTxt)));
        estado.M.cargas_barras.push(obj);
        msg.innerHTML = `<div class="aviso">✓ Carga distribuída (${casoNome}) de ${fmt(mag, 2)} ${UN.q} aplicada em ${ids.length} barra(s).</div>`;
      } else if (aba === 'pontual') {
        const bid = parseInt($('#cg-barras').value, 10);
        if (!estado.M.barras.some(b => b.id === bid)) { msg.innerHTML = '<div class="erro">Informe um ID de barra válido.</div>'; return; }
        const a = Math.max(0, UN.iL(num($('#cg-posa').value)));
        const F = dir.vec.map(v => UN.iF(v * mag));
        estado.M.cargas_pontuais = estado.M.cargas_pontuais || [];
        estado.M.cargas_pontuais.push({caso: casoNome, barra: bid, a, F, sistema: dir.sis});
        msg.innerHTML = `<div class="aviso">✓ Força concentrada (${casoNome}) de ${fmt(mag, 2)} ${UN.f} aplicada na barra ${bid}.</div>`;
      } else if (aba === 'nodal') {
        const nids = ($('#cg-nos').value || '').split(/[,;\s]+/).filter(Boolean).map(Number).filter(n => estado.M.nos.some(x => x.id === n));
        if (!nids.length) { msg.innerHTML = '<div class="erro">Informe ao menos um nó válido.</div>'; return; }
        const F = dir.vec.map(v => UN.iF(v * mag));
        const my = UN.iM(num($('#cg-my').value));
        for (const nid of nids) {
          const obj = {caso: casoNome, no: nid, Fx: F[0], Fy: F[1], Fz: F[2]};
          if (Math.abs(my) > 1e-9) obj.My = my;
          estado.M.cargas_nodais.push(obj);
        }
        msg.innerHTML = `<div class="aviso">✓ Carga nodal (${casoNome}) de ${fmt(mag, 2)} ${UN.f} aplicada em ${nids.length} nó(s).</div>`;
      }
      renderCargas(); renderAcoes(); atualizarContadores(); atualizarCasosCargas();
      const sc = $('#caso-cargas');
      if (sc && [...sc.options].some(o => o.value === casoNome)) sc.value = casoNome;
      const vc = $('#ver-cargas'); if (vc) vc.checked = true;
      alterado(); desenhar();
    };
  };
  render();
}

export function initCargasUI() {
  const bind = (id, fn) => { const el = $('#' + id); if (el) el.onclick = fn; };
  bind('rb-carga-dist', () => abrirAssistenteCargas('distribuida'));
  bind('rb-carga-pont', () => abrirAssistenteCargas('pontual'));
  bind('rb-carga-nodal', () => abrirAssistenteCargas('nodal'));
  bind('bc-dist', () => abrirAssistenteCargas('distribuida'));
  bind('bc-forca', () => abrirAssistenteCargas('pontual'));
  bind('bc-nodal', () => abrirAssistenteCargas('nodal'));
  bind('rb-combinacoes', () => abrirCombinacoes());
  bind('rb-casos-carga', () => abrirAba('esq', 'acoes'));

  estado.ACOES_EXTRA.cargas = () => abrirAssistenteCargas('distribuida');
  estado.ACOES_EXTRA.combinacoes = () => abrirCombinacoes();
}
