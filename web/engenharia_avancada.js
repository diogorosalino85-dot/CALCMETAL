// CalcMetal - Modais de Engenharia Avancada:
//   - Fundacoes (Sapatas Isoladas / Blocos sobre Estacas — NBR 6118/6122)
//   - Lajes Bidirecionais (MEF de placa DKMQ / MITC4)
//   - Interoperabilidade BIM IFC 4 (IfcOpenShell)
//   - Comparativo de Revisoes (R0, R1, R2...) e otimizacao multi-material
//   - Nesting 2D de chapas metalicas (plasma/laser SVG + DXF)
import { estado, $, $$, esc, fmt, num, api, modal, baixar, status } from './estado.js';
import { carregarModelo, calcular, parseSecaoConcreto } from './app.js';
import { CAD } from './cad.js';

const REV_STORAGE = 'cm_revisoes_v1';

function _baixarB64(nome, b64, mime) {
  const bin = atob(b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  const url = URL.createObjectURL(new Blob([bytes], {type: mime}));
  const a = document.createElement('a');
  a.href = url; a.download = nome; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// ============================================================ 1. Fundacoes
function _noTemApoio(no) {
  if (!no || !no.apoio) return false;
  if (Array.isArray(no.apoio)) return no.apoio.some(Boolean);
  return no.apoio !== 'livre';
}

export function extrairEsforcosFundacao(barraId, M, RES) {
  if (!M || !RES || !RES.ok) return null;
  const bid = Number(barraId);
  const b = (M.barras || []).find(x => x.id === bid);
  if (!b) return null;

  let ap_mm = 250, bp_mm = 250;
  const secTxt = String(b.secao || '');
  if (/^(CONC|CT|CC)\b/i.test(secTxt)) {
    const pc = parseSecaoConcreto(secTxt);
    if (pc.tipo === 'circ') { ap_mm = pc.d; bp_mm = pc.d; }
    else if (pc.tipo === 't') { ap_mm = pc.bw; bp_mm = pc.ht; }
    else { ap_mm = pc.b; bp_mm = pc.h; }
  } else {
    const nums = (secTxt.replace(',', '.').match(/\d+(?:\.\d+)?/g) || []).map(Number);
    if (nums.length >= 2) { ap_mm = Math.max(150, Math.round(nums[1])); bp_mm = Math.max(150, Math.round(nums[0])); }
    else if (nums.length === 1) { ap_mm = bp_mm = Math.max(150, Math.round(nums[0])); }
  }

  const nosMap = {};
  for (const n of M.nos || []) nosMap[n.id] = n;
  // Pilar vertical: ap = medida em X global, bp = em Y. Sem giro, h fica em X (eixo local z) e b em Y (eixo local y).
  const nA = nosMap[b.ni], nB = nosMap[b.nf];
  if (nA && nB && Math.hypot(+nA.x - +nB.x, (+nA.y || 0) - (+nB.y || 0)) < 0.05 * Math.abs((+nA.z || 0) - (+nB.z || 0))) {
    const beta = (+b.beta || 0) * Math.PI / 180;
    if (Math.abs(Math.sin(beta)) <= Math.abs(Math.cos(beta))) [ap_mm, bp_mm] = [bp_mm, ap_mm];
  }
  const apoiosB = [b.ni, b.nf].filter(id => _noTemApoio(nosMap[id]));
  apoiosB.sort((a, c) => (+nosMap[a].z || 0) - (+nosMap[c].z || 0));

  const extRecSigned = (rec, idx, chave) => {
    if (Array.isArray(rec) && rec[idx] && rec[idx].length >= 3) {
      return [+rec[idx][0] || 0, +rec[idx][2] || 0];
    }
    if (rec && typeof rec === 'object' && rec[chave] !== undefined) {
      const v = rec[chave];
      if (Array.isArray(v) && v.length >= 3) return [+v[0] || 0, +v[2] || 0];
      return [+v || 0, +v || 0];
    }
    return [0, 0];
  };
  const extRec = (rec, idx, chave) => extRecSigned(rec, idx, chave).map(Math.abs);

  const reacoesMapa = RES.reacoes_els_env || RES.reacoes_env;
  const tipoEsforco = RES.reacoes_els_env ? 'ELS' : 'ELU';
  if (apoiosB.length && reacoesMapa) {
    const nid = apoiosB[0];
    const rec = reacoesMapa[nid] || reacoesMapa[String(nid)];
    if (rec) {
      const fx = Math.max(...extRec(rec, 0, 'Rx'));
      const fy = Math.max(...extRec(rec, 1, 'Ry'));
      const [rzMin, rzMax] = extRecSigned(rec, 2, 'Rz');
      const rz = Math.max(Math.abs(rzMin), Math.abs(rzMax));
      const mx = Math.max(...extRec(rec, 3, 'Mx'));
      const my = Math.max(...extRec(rec, 4, 'My'));
      return {
        fonte: 'apoio', tipo_esforco: tipoEsforco, no: nid, barra: bid, secao: b.secao,
        N_kN: +Math.max(rz, 1).toFixed(2),
        N_arranc_kN: rzMin < 0 ? +Math.abs(rzMin).toFixed(2) : 0,
        Mx_kNm: +mx.toFixed(2), My_kNm: +my.toFixed(2),
        Fx_kN: +fx.toFixed(2), Fy_kN: +fy.toFixed(2),
        ap_mm, bp_mm,
      };
    }
  }

  const env = RES.relatorio && RES.relatorio.envoltoria;
  const eb = env && (env[bid] || env[String(bid)]);
  if (!eb) return null;
  const amax = k => (eb[k] && eb[k].length >= 3) ? Math.max(Math.abs(+eb[k][0] || 0), Math.abs(+eb[k][2] || 0)) : 0;
  const nidRef = (+((nosMap[b.ni] || {}).z || 0)) <= (+((nosMap[b.nf] || {}).z || 0)) ? b.ni : b.nf;
  return {
    fonte: 'barra', no: nidRef, barra: bid, secao: b.secao,
    N_kN: +Math.max(amax('N'), 1).toFixed(2),
    Mx_kNm: +amax('Mz').toFixed(2), My_kNm: +amax('My').toFixed(2),
    Fx_kN: +amax('Vz').toFixed(2), Fy_kN: +amax('Vy').toFixed(2),
    ap_mm, bp_mm,
  };
}

export function abrirFundacoes(opts) {
  if (!estado.M) return status('Abra ou crie um modelo primeiro.', 'erro');
  const nosMap = {};
  for (const n of estado.M.nos || []) nosMap[n.id] = n;
  const barraIni = (opts && opts.barraId != null)
    ? Number(opts.barraId)
    : (CAD.selB && CAD.selB.size === 1 ? [...CAD.selB][0] : (estado.SEL && estado.SEL.tipo === 'barra' ? estado.SEL.id : null));
  const modoIni = barraIni != null ? 'barra' : 'modelo';
  const barrasOpts = (estado.M.barras || []).map(b => {
    const aps = [b.ni, b.nf].filter(id => _noTemApoio(nosMap[id]));
    const tag = aps.length ? ` (apoio Nó ${aps[0]})` : '';
    return `<option value="${b.id}" ${b.id === barraIni ? 'selected' : ''}>B${b.id} — ${esc(b.secao)}${tag}</option>`;
  }).join('');

  modal('Fundações — Sapatas e Blocos (NBR 6118 / 6122)', `
    <div style="margin-bottom:8px">
      <label style="display:flex;flex-direction:column;gap:2px;font-size:11.5px;font-weight:600">Origem dos esforços
        <select id="fd-modo">
          <option value="modelo"${modoIni === 'modelo' ? ' selected' : ''}>Todos os apoios do modelo (envoltória geral)</option>
          <option value="barra"${modoIni === 'barra' ? ' selected' : ''}>Pilar / Barra selecionada (importar forças)</option>
        </select>
      </label>
    </div>
    <div id="fd-barra-box" style="border:1px solid var(--borda);border-radius:6px;padding:7px 9px;margin-bottom:8px;background:var(--painel-alt,#f6f8fa);${modoIni === 'barra' ? '' : 'display:none'}">
      <div style="display:flex;gap:6px;align-items:end;flex-wrap:wrap">
        <label style="flex:1;min-width:200px;display:flex;flex-direction:column;gap:2px;font-size:11px">Pilar / Barra
          <select id="fd-barra">${barrasOpts || '<option value="">(sem barras)</option>'}</select>
        </label>
        <button type="button" class="btn" id="fd-importar">← Pegar forças da barra</button>
      </div>
      <div id="fd-imp-msg" class="dica" style="margin:5px 0"></div>
      <label style="display:flex;align-items:center;gap:5px;font-size:11.5px;margin:4px 0 6px"><input type="checkbox" id="fd-usar-comb" checked> Usar combinações simultâneas ELS/ELU do apoio (NBR 6122)</label>
      <div class="ea-grid">
        <label>N (kN)<input id="fd-N" type="number" value="100" step="10"></label>
        <label>Mx (kN·m)<input id="fd-Mx" type="number" value="0" step="1"></label>
        <label>My (kN·m)<input id="fd-My" type="number" value="0" step="1"></label>
        <label>Fx (kN)<input id="fd-Fx" type="number" value="0" step="1"></label>
        <label>Fy (kN)<input id="fd-Fy" type="number" value="0" step="1"></label>
        <label>Pilar ap, em X (mm)<input id="fd-ap" type="number" value="250" step="10"></label>
        <label>Pilar bp, em Y (mm)<input id="fd-bp" type="number" value="250" step="10"></label>
      </div>
    </div>
    <div class="ea-grid">
      <label>Tipo de fundação
        <select id="fd-tipo">
          <option value="sapata">Sapata isolada rígida</option>
          <option value="bloco">Bloco sobre estacas</option>
        </select>
      </label>
      <label>σ adm. solo (kPa)<input id="fd-sig" type="number" value="200" step="10"></label>
      <label>Assentamento Df (m)<input id="fd-df" type="number" value="1.2" step="0.1" min="0"></label>
      <label>γ solo reaterro (kN/m³)<input id="fd-gsolo" type="number" value="18" step="1" min="0"></label>
      <label>Cap. estaca (kN)<input id="fd-cap" type="number" value="350" step="10"></label>
      <label>Ø estaca (mm)<input id="fd-phi" type="number" value="300" step="50"></label>
      <label>fck (MPa)<input id="fd-fck" type="number" value="25" step="5"></label>
      <label>Cobrimento (mm)<input id="fd-cob" type="number" value="40" step="5"></label>
    </div>
    <label style="display:flex;align-items:center;gap:5px;font-size:11.5px;margin:6px 0"><input type="checkbox" id="fd-desc" checked> Permitir descolamento parcial até 1/3 sob momento/vento (≥ 67% comprimida — NBR 6122 §7.7.1)</label>
    <div class="botoes">
      <button type="button" class="btn primario" id="fd-calc">Dimensionar</button>
      <button type="button" class="btn" id="fd-dxf" disabled>Baixar DXF da prancha</button>
    </div>
    <div id="fd-out" class="dica" style="margin-top:8px">Clique em "Dimensionar" para calcular a(s) fundação(ões).</div>
  `, null);
  $('#modal .caixa').classList.add('larga');

  let ultEf = null;
  const importarDaBarra = () => {
    const bid = num($('#fd-barra')?.value);
    const msg = $('#fd-imp-msg');
    if (!bid) {
      if (msg) msg.textContent = 'Selecione uma barra.';
      return;
    }
    if (!estado.RES || !estado.RES.ok) {
      if (msg) msg.innerHTML = '<span style="color:var(--alerta)">Calcule a estrutura (F5) primeiro para importar as forças desta barra.</span>';
      return;
    }
    const ef = extrairEsforcosFundacao(bid, estado.M, estado.RES);
    if (!ef) {
      if (msg) msg.innerHTML = '<span style="color:var(--ruim)">Sem esforços calculados para esta barra.</span>';
      return;
    }
    ultEf = ef;
    $('#fd-N').value = ef.N_kN;
    $('#fd-Mx').value = ef.Mx_kNm;
    $('#fd-My').value = ef.My_kNm;
    $('#fd-Fx').value = ef.Fx_kN;
    $('#fd-Fy').value = ef.Fy_kN;
    $('#fd-ap').value = ef.ap_mm;
    $('#fd-bp').value = ef.bp_mm;
    if (msg) {
      msg.innerHTML = ef.fonte === 'apoio'
        ? `Importado da <b>reação de apoio (${ef.tipo_esforco || 'ELS'}) do Nó ${ef.no}</b> (Barra ${ef.barra} · ${esc(ef.secao)})${ef.N_arranc_kN > 0 ? ` · arranc. ${fmt(ef.N_arranc_kN, 1)} kN` : ''}.`
        : `Barra sem apoio direto: importado da <b>envoltória ELU da Barra ${ef.barra}</b> (${esc(ef.secao)}).`;
    }
    if ($('#fd-usar-comb')) $('#fd-usar-comb').checked = ef.fonte === 'apoio';
  };

  const syncModo = () => {
    const modo = $('#fd-modo').value;
    $('#fd-barra-box').style.display = modo === 'barra' ? '' : 'none';
    if (modo === 'barra') importarDaBarra();
  };
  $('#fd-modo').onchange = syncModo;
  if ($('#fd-barra')) $('#fd-barra').onchange = importarDaBarra;
  if ($('#fd-importar')) $('#fd-importar').onclick = importarDaBarra;
  if (modoIni === 'barra') importarDaBarra();

  let ultOp = null;
  $('#fd-calc').onclick = async () => {
    const out = $('#fd-out');
    out.innerHTML = 'Dimensionando fundações…';
    ultOp = {
      tipo: $('#fd-tipo').value,
      sigma_adm_kPa: num($('#fd-sig').value) || 200,
      Df_m: Math.max(0, num($('#fd-df')?.value)),
      gamma_solo_kN_m3: Math.max(0, num($('#fd-gsolo')?.value) || 18),
      permitir_descolamento: $('#fd-desc') ? !!$('#fd-desc').checked : true,
      cap_estaca_kN: num($('#fd-cap').value) || 350,
      phi_estaca_mm: num($('#fd-phi').value) || 300,
      fck_mpa: num($('#fd-fck').value) || 25,
      cob_mm: num($('#fd-cob').value) || 40,
      incluir_fundacoes: true,
    };
    if ($('#fd-modo').value === 'barra') {
      const bid = num($('#fd-barra')?.value);
      const tipo = $('#fd-tipo').value;
      if (bid) {
        ultOp.barra_id = bid;
        ultOp.esforcos_manuais = {
          N_kN: num($('#fd-N').value) || 1,
          Mx_kNm: num($('#fd-Mx').value) || 0,
          My_kNm: num($('#fd-My').value) || 0,
          Fx_kN: num($('#fd-Fx').value) || 0,
          Fy_kN: num($('#fd-Fy').value) || 0,
          ap_mm: num($('#fd-ap').value) || 250,
          bp_mm: num($('#fd-bp').value) || 250,
          barra_id: bid,
          no: (ultEf && ultEf.barra === bid) ? ultEf.no : undefined,
          fonte: (ultEf && ultEf.barra === bid) ? ultEf.fonte : 'manual',
          usar_combinacoes_simultaneas: !!($('#fd-usar-comb')?.checked && ultEf && ultEf.barra === bid && ultEf.fonte === 'apoio'),
          nome: (tipo === 'bloco' ? 'BL-B' : 'S-B') + bid,
        };
      }
    }
    try {
      const r = await api('/api/fundacoes', {modelo: estado.M, opcoes: ultOp});
      const rs = r.resumo || {};
      const avisosHtml = [];
      const linhas = (r.fundacoes || []).map(f => {
        const g = f.geometria || {};
        const v = f.verificacoes || {};
        const det = f.tipo === 'bloco'
          ? `${g.n_estacas} estacas Ø${g.phi_estaca_mm} · θ=${v.theta_biela_graus}°`
          : `σ=${fmt(v.sigma_max_kPa, 0)}/${fmt(v.sigma_adm_kPa, 0)} kPa · A<sub>c</sub>=${fmt(v.area_comprimida_pct ?? 100, 0)}%${v.FS_arrancamento != null ? ` · FS=${fmt(v.FS_arrancamento, 2)}` : ''}`;
        const crit = v.criterio_governante ? esc(v.criterio_governante) : '—';
        for (const av of f.avisos || []) avisosHtml.push(`<div class="aviso"><b>${esc(f.nome)}:</b> ${esc(av)}</div>`);
        return `<tr><td><b>${esc(f.nome)}</b></td><td>Nó ${f.no}${f.barra ? ` / B${f.barra}` : ''}</td><td>${fmt(f.esforcos.N_kN, 1)} kN${f.esforcos.N_arranc_kN > 0 ? `<br><small>arr. −${fmt(f.esforcos.N_arranc_kN, 1)}</small>` : ''}</td>
          <td>${g.A_mm}×${g.B_mm}×${g.h_mm} mm</td><td>${det}</td><td>${crit}</td>
          <td>${fmt(f.volume_concreto_m3, 2)} m³</td><td>${fmt(f.peso_aco_kg, 1)} kg</td>
          <td style="color:${f.ok ? 'var(--ok)' : 'var(--ruim)'};font-weight:600">${f.ok ? 'OK' : 'VERIF.'}</td></tr>`;
      }).join('');
      out.innerHTML = `
        <div class="ea-kpis">
          <div class="ea-kpi"><div class="l">Fundações</div><div class="v">${rs.n_ok || 0}/${rs.total || 0} OK</div></div>
          <div class="ea-kpi"><div class="l">Concreto total</div><div class="v">${fmt(rs.volume_concreto_m3, 2)} m³</div></div>
          <div class="ea-kpi"><div class="l">Armadura total</div><div class="v">${fmt(rs.peso_aco_kg, 1)} kg</div></div>
          <div class="ea-kpi"><div class="l">Taxa média</div><div class="v">${fmt(rs.taxa_media_kg_m3, 0)} kg/m³</div></div>
        </div>
        <table class="ea-tab"><thead><tr><th>Elem.</th><th>Apoio</th><th>N máx</th><th>Dimensões</th><th>Verificação</th><th>Critério</th><th>Conc.</th><th>Aço</th><th>Status</th></tr></thead>
          <tbody>${linhas || '<tr><td colspan="9">Nenhum apoio encontrado.</td></tr>'}</tbody></table>
        ${avisosHtml.length ? `<div style="margin-top:6px">${avisosHtml.join('')}</div>` : ''}
        ${(r.svg_pranchas || (r.svg_prancha ? [r.svg_prancha] : [])).map(x => `<div class="ea-svg-wrap">${x}</div>`).join('')}`;
      $('#fd-dxf').disabled = !(r.fundacoes && r.fundacoes.length);
    } catch (e) {
      out.innerHTML = `<div class="erro">${esc(e.message)}</div>`;
    }
  };
  $('#fd-dxf').onclick = async () => {
    if (!ultOp) return;
    try {
      const r = await api('/api/pranchas/dxf', {modelo: estado.M, opcoes: {...ultOp, fundacoes_opcoes: ultOp, prancha_id: 'F-01'}});
      baixar(r.nome_arquivo || 'prancha_fundacoes.dxf', r.dxf, 'application/dxf');
    } catch (e) { status(e.message, 'erro'); }
  };
}

// ============================================================ 2. Lajes DKMQ
export function abrirLajesDKMQ() {
  modal('Lajes Bidirecionais — MEF de Placa (DKMQ / MITC4)', `
    <div class="ea-grid">
      <label>Vão Lx (m)<input id="lj-lx" type="number" value="4.0" step="0.2"></label>
      <label>Vão Ly (m)<input id="lj-ly" type="number" value="5.0" step="0.2"></label>
      <label>Espessura h (mm)<input id="lj-h" type="number" value="120" step="10"></label>
      <label>Carga total q (kN/m²)<input id="lj-q" type="number" value="8.0" step="0.5"></label>
      <label>fck (MPa)<input id="lj-fck" type="number" value="25" step="5"></label>
      <label>Malha (nx × ny)<input id="lj-nx" type="number" value="8" min="4" max="16"></label>
      <label>Borda Esq (x=0)<select id="lj-ae"><option value="art">Apoiada</option><option value="eng">Engastada</option><option value="livre">Livre</option></select></label>
      <label>Borda Dir (x=Lx)<select id="lj-ad"><option value="art">Apoiada</option><option value="eng">Engastada</option><option value="livre">Livre</option></select></label>
      <label>Borda Inf (y=0)<select id="lj-ai"><option value="art">Apoiada</option><option value="eng">Engastada</option><option value="livre">Livre</option></select></label>
      <label>Borda Sup (y=Ly)<select id="lj-as"><option value="art">Apoiada</option><option value="eng">Engastada</option><option value="livre">Livre</option></select></label>
    </div>
    <button type="button" class="btn primario" id="lj-calc">Analisar e dimensionar laje (NBR 6118)</button>
    <div id="lj-out" class="dica" style="margin-top:8px">Configure os vãos, condições de contorno e clique em Analisar.</div>
  `, null);
  $('#modal .caixa').classList.add('larga');

  $('#lj-calc').onclick = async () => {
    const out = $('#lj-out');
    out.innerHTML = 'Resolvendo malha de placa MITC4/DKMQ…';
    const nx = Math.max(4, Math.min(16, Math.round(num($('#lj-nx').value)) || 8));
    try {
      const r = await api('/api/laje_dkmq', {
        lx_m: num($('#lj-lx').value) || 4,
        ly_m: num($('#lj-ly').value) || 5,
        h_mm: num($('#lj-h').value) || 120,
        q_kNm2: num($('#lj-q').value) || 8,
        fck_mpa: num($('#lj-fck').value) || 25,
        apoios: [$('#lj-ae').value, $('#lj-ad').value, $('#lj-ai').value, $('#lj-as').value],
        nx, ny: nx,
      });
      const ef = r.esforcos, arm = r.armaduras, q = r.quantitativo, els = r.els;
      out.innerHTML = `
        <div class="ea-kpis">
          <div class="ea-kpi"><div class="l">w elást. máx</div><div class="v">${fmt(ef.w_max_mm, 2)} mm</div></div>
          <div class="ea-kpi"><div class="l">ELS total (Branson+flu.)</div><div class="v" style="color:${els.ok ? 'var(--ok)' : 'var(--ruim)'}">${fmt(els.w_total_mm, 1)} / ${fmt(els.limite_mm, 1)} mm</div></div>
          <div class="ea-kpi"><div class="l">Mx+ / My+</div><div class="v">${fmt(ef.mx_pos_kNm_m, 2)} / ${fmt(ef.my_pos_kNm_m, 2)}</div></div>
          <div class="ea-kpi"><div class="l">Concreto / Aço</div><div class="v">${fmt(q.volume_concreto_m3, 2)} m³ · ${fmt(q.peso_aco_kg, 0)} kg</div></div>
        </div>
        <table class="ea-tab"><thead><tr><th>Direção</th><th>M (kN·m/m)</th><th>As req (cm²/m)</th><th>Detalhamento</th></tr></thead><tbody>
          <tr><td>Positiva X</td><td>${fmt(ef.mx_pos_kNm_m, 2)}</td><td>${fmt(arm.As_x_pos_cm2_m, 2)}</td><td><b>${esc(arm.x_pos.texto)}</b></td></tr>
          <tr><td>Positiva Y</td><td>${fmt(ef.my_pos_kNm_m, 2)}</td><td>${fmt(arm.As_y_pos_cm2_m, 2)}</td><td><b>${esc(arm.y_pos.texto)}</b></td></tr>
          ${arm.x_neg ? `<tr><td>Negativa X</td><td>${fmt(ef.mx_neg_kNm_m, 2)}</td><td>${fmt(arm.As_x_neg_cm2_m, 2)}</td><td><b>${esc(arm.x_neg.texto)}</b></td></tr>` : ''}
          ${arm.y_neg ? `<tr><td>Negativa Y</td><td>${fmt(ef.my_neg_kNm_m, 2)}</td><td>${fmt(arm.As_y_neg_cm2_m, 2)}</td><td><b>${esc(arm.y_neg.texto)}</b></td></tr>` : ''}
        </tbody></table>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:8px">
          <div class="ea-svg-wrap">${r.svg_w}</div>
          <div class="ea-svg-wrap">${r.svg_mx}</div>
        </div>`;
    } catch (e) {
      out.innerHTML = `<div class="erro">${esc(e.message)}</div>`;
    }
  };
}

// ============================================================ 3. BIM IFC 4
export function abrirBIM() {
  modal('Interoperabilidade BIM — IFC 4 (IfcOpenShell)', `
    <div class="dica" style="margin-bottom:8px">Exporte ou importe modelos estruturais compatíveis com Autodesk Revit, Eberick, TQS e Tekla (inclui <code>IfcColumn</code>, <code>IfcBeam</code>, <code>IfcMember</code>, <code>Pset_CalcMetal</code> e <code>IfcReinforcingBar</code>).</div>
    <div class="botoes" style="margin-bottom:10px">
      <button type="button" class="btn primario" id="bim-exp">⬇ Exportar modelo atual (.ifc)</button>
    </div>
    <hr style="border:0;border-top:1px solid var(--borda-suave);margin:10px 0">
    <div style="display:flex;flex-direction:column;gap:6px">
      <label style="font-size:11.5px;font-weight:600">Importar arquivo IFC:</label>
      <input type="file" id="bim-file" accept=".ifc">
      <button type="button" class="btn" id="bim-imp">⬆ Importar .ifc para o canvas</button>
    </div>
    <div id="bim-out" class="dica" style="margin-top:8px"></div>
  `, null);

  $('#bim-exp').onclick = async () => {
    const out = $('#bim-out');
    if (!estado.M) { out.innerHTML = '<div class="erro">Nenhum modelo aberto.</div>'; return; }
    out.textContent = 'Gerando arquivo IFC 4…';
    try {
      const r = await api('/api/bim/exportar_ifc', {modelo: estado.M});
      _baixarB64(r.nome_arquivo || 'calcmetal_modelo.ifc', r.ifc_b64, 'application/x-step');
      out.innerHTML = `<div class="aviso">IFC 4 exportado com sucesso (${Math.round((r.tamanho_bytes || 0) / 1024)} KB).</div>`;
    } catch (e) { out.innerHTML = `<div class="erro">${esc(e.message)}</div>`; }
  };

  $('#bim-imp').onclick = async () => {
    const inp = $('#bim-file'), out = $('#bim-out');
    if (!inp.files || !inp.files[0]) { out.innerHTML = '<div class="erro">Selecione um arquivo .ifc primeiro.</div>'; return; }
    out.textContent = 'Lendo IFC…';
    try {
      const buf = await inp.files[0].arrayBuffer();
      const bytes = new Uint8Array(buf);
      let bin = '';
      for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
      const r = await api('/api/bim/importar_ifc', {ifc_b64: btoa(bin)});
      if (!r.modelo) { out.innerHTML = `<div class="erro">${(r.avisos || ['Falha ao ler IFC']).map(esc).join('<br>')}</div>`; return; }
      carregarModelo(r.modelo, null);
      out.innerHTML = `<div class="aviso">Importado: ${r.resumo.nos} nó(s) e ${r.resumo.barras} barra(s). ${(r.avisos || []).map(esc).join(' · ')}</div>`;
      status(`IFC importado: ${r.resumo.barras} barras.`);
    } catch (e) { out.innerHTML = `<div class="erro">${esc(e.message)}</div>`; }
  };
}

// ============================================================ 4. Comparativo de Revisoes
function _lerRevs() {
  try { return JSON.parse(localStorage.getItem(REV_STORAGE) || '[]'); } catch { return []; }
}
function _salvarRevs(l) {
  try { localStorage.setItem(REV_STORAGE, JSON.stringify(l)); } catch {}
}

export function abrirRevisoes() {
  let revs = _lerRevs();
  modal('Comparativo de Revisões (R0, R1, R2) & Otimização', `
    <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;margin-bottom:8px">
      <input id="rv-nome" placeholder="R0, R1…" value="R${revs.length}" style="width:90px;padding:3px 6px;border:1px solid var(--borda);border-radius:2px">
      <button type="button" class="btn primario" id="rv-snap">Salvar snapshot do modelo atual</button>
      <button type="button" class="btn" id="rv-limpar">Limpar revisões</button>
    </div>
    <div id="rv-out" class="dica">Salve snapshots ao alterar perfis/seções para comparar peso de aço, volume de concreto, taxa de armadura e custo.</div>
  `, null);
  $('#modal .caixa').classList.add('larga');

  const _render = async () => {
    const out = $('#rv-out');
    if (!revs.length) {
      out.innerHTML = 'Nenhum snapshot salvo ainda. Salve a versão atual como <b>R0</b>.';
      return;
    }
    const r = await api('/api/revisoes/comparar', {revisoes: revs});
    const linhas = (r.comparacoes || []).map(c => {
      const m = c.metricas, d = c.deltas;
      const dTxt = (obj, un) => obj.abs === 0 ? '—' : `<span class="${obj.abs < 0 ? 'ea-delta-neg' : 'ea-delta-pos'}">${obj.abs > 0 ? '+' : ''}${fmt(obj.abs, 1)} ${un} (${obj.pct > 0 ? '+' : ''}${fmt(obj.pct, 1)}%)</span>`;
      return `<tr><td><b>${esc(c.nome)}</b>${r.melhor_revisao === c.nome ? ' ★' : ''}</td>
        <td>${fmt(m.peso_aco_kg, 1)} kg</td>
        <td>${fmt(m.volume_concreto_m3, 2)} m³</td>
        <td>${fmt(m.taxa_armadura_kg_m3, 1)} kg/m³</td>
        <td>${m.n_studs}</td>
        <td>${fmt(m.utilizacao_max * 100, 0)}% (${m.n_reprovadas} rep.)</td>
        <td>R$ ${fmt(m.custo_estimado_rs, 0)}</td>
        <td>${dTxt(d.custo_estimado_rs, 'R$')}</td></tr>`;
    }).join('');
    out.innerHTML = `
      <table class="ea-tab"><thead><tr><th>Revisão</th><th>Aço</th><th>Concreto</th><th>Taxa arm.</th><th>Studs</th><th>ELU máx</th><th>Custo est.</th><th>Δ vs ${esc(r.base)}</th></tr></thead>
        <tbody>${linhas}</tbody></table>
      <div style="margin-top:8px">${(r.recomendacoes || []).map(x => `<div class="aviso">💡 ${esc(x)}</div>`).join('')}</div>`;
  };

  $('#rv-snap').onclick = async () => {
    if (!estado.M) return;
    const nome = ($('#rv-nome').value || `R${revs.length}`).trim();
    try {
      const r = await api('/api/revisoes/comparar', {revisoes: revs, modelo: estado.M, nome_atual: nome});
      revs = r.revisoes || revs;
      _salvarRevs(revs);
      $('#rv-nome').value = `R${revs.length}`;
      await _render();
    } catch (e) { $('#rv-out').innerHTML = `<div class="erro">${esc(e.message)}</div>`; }
  };
  $('#rv-limpar').onclick = () => { revs = []; _salvarRevs(revs); _render(); };
  _render();
}

// ============================================================ 5. Nesting 2D de Chapas
export function abrirNesting() {
  modal('Nesting 2D — Plano de Corte de Chapas (Plasma / Laser)', `
    <div class="ea-grid">
      <label>Largura chapa (mm)<input id="ns-w" type="number" value="1200" step="50"></label>
      <label>Comprimento chapa (mm)<input id="ns-h" type="number" value="3000" step="100"></label>
      <label>Kerf / folga (mm)<input id="ns-k" type="number" value="4" step="1"></label>
      <label>Margem borda (mm)<input id="ns-m" type="number" value="10" step="5"></label>
    </div>
    <label style="display:block;font-size:11px;color:var(--suave);margin-bottom:4px">Lista de chapas (formato: <code>Nome, Lx, Ly, espessura_mm, qtd</code> — uma por linha):</label>
    <textarea id="ns-lista" rows="5" style="width:100%;font-family:var(--mono);font-size:11.5px;border:1px solid var(--borda);border-radius:2px;padding:6px">CH-BASE, 350, 350, 12.7, 6
CH-GUSSET, 280, 220, 9.5, 10
ENRIJ, 180, 90, 9.5, 16
CH-EMENDA, 420, 200, 12.7, 4</textarea>
    <div class="botoes" style="margin-top:6px">
      <button type="button" class="btn primario" id="ns-calc">Gerar plano de corte</button>
      <button type="button" class="btn" id="ns-dxf" disabled>Baixar DXF Plasma/Laser</button>
    </div>
    <div id="ns-out" class="dica" style="margin-top:8px">Clique em "Gerar plano de corte" para otimizar o aproveitamento das chapas comerciais.</div>
  `, null);
  $('#modal .caixa').classList.add('larga');

  let ultDxf = null;
  $('#ns-calc').onclick = async () => {
    const out = $('#ns-out');
    const pecas = ($('#ns-lista').value || '').split('\n').map(l => l.trim()).filter(Boolean).map((l, i) => {
      const p = l.split(/[,;\t]+/).map(s => s.trim());
      return {nome: p[0] || `P${i + 1}`, w_mm: num(p[1]) || 200, h_mm: num(p[2]) || 200, t_mm: num(p[3]) || 12.7, qtd: Math.max(1, Math.round(num(p[4]) || 1))};
    });
    try {
      const r = await api('/api/nesting', {
        pecas,
        largura_chapa_mm: num($('#ns-w').value) || 1200,
        altura_chapa_mm: num($('#ns-h').value) || 3000,
        kerf_mm: num($('#ns-k').value) || 4,
        margem_mm: num($('#ns-m').value) || 10,
      });
      ultDxf = r.dxf;
      $('#ns-dxf').disabled = !ultDxf;
      const rs = r.resumo || {};
      out.innerHTML = `
        <div class="ea-kpis">
          <div class="ea-kpi"><div class="l">Chapas brutas</div><div class="v">${rs.n_chapas_total}</div></div>
          <div class="ea-kpi"><div class="l">Aproveitamento</div><div class="v" style="color:var(--ok)">${fmt(rs.aproveitamento_pct, 1)}%</div></div>
          <div class="ea-kpi"><div class="l">Retalho / sucata</div><div class="v">${fmt(rs.retalho_pct, 1)}% (${fmt(rs.peso_sucata_kg, 1)} kg)</div></div>
          <div class="ea-kpi"><div class="l">Peso peças / bruto</div><div class="v">${fmt(rs.peso_pecas_kg, 1)} / ${fmt(rs.peso_bruto_kg, 1)} kg</div></div>
        </div>
        <div class="ea-svg-wrap">${r.svg}</div>`;
    } catch (e) { out.innerHTML = `<div class="erro">${esc(e.message)}</div>`; }
  };
  $('#ns-dxf').onclick = () => { if (ultDxf) baixar('nesting_chapas.dxf', ultDxf, 'application/dxf'); };
}

export function initEngenhariaAvancada() {
  const bFund = $('#rb-fundacoes'); if (bFund) bFund.onclick = abrirFundacoes;
  const bLaje = $('#rb-lajes'); if (bLaje) bLaje.onclick = abrirLajesDKMQ;
  const bIfc = $('#rb-ifc'); if (bIfc) bIfc.onclick = abrirBIM;
  const bRev = $('#rb-revisoes'); if (bRev) bRev.onclick = abrirRevisoes;
  const bNest = $('#rb-nesting'); if (bNest) bNest.onclick = abrirNesting;

  estado.ACOES_EXTRA.fundacoes = abrirFundacoes;
  estado.ACOES_EXTRA.lajes = abrirLajesDKMQ;
  estado.ACOES_EXTRA.ifc = abrirBIM;
  estado.ACOES_EXTRA.revisoes = abrirRevisoes;
  estado.ACOES_EXTRA.nesting = abrirNesting;
  // Mantem helper disponivel
  void calcular;
}
