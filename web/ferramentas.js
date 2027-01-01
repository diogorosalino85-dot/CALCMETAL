// CalcMetal - menu Ferramentas: calculadora de ligações, lista de material, exportar DXF, recarregar motor.
import { estado, $, $$, esc, fmt, num, api, modal, fecharModal, status, baixar, corUso, marcarSujo } from './estado.js';
import { UN, unTxt, vUN } from './unidades.js';
import { CAD } from './cad.js';
import { localizar, carregarPerfis, atualizarFalta } from './app.js';

const PARAF = ['ASTM A325 (d <= 24)', 'ASTM A325 (d > 24)', 'ASTM A307', 'ISO 4.6', 'ISO 8.8', 'ISO 10.9', 'ASTM A490', 'sem qualificacao (fub 300)'];
const LIG = {tipo: 'parafusos', p: {}, barras: [], origem: 'sugestao', modoF: 'corte_tracao'};

  // as tres janelas de ligacao sao abas da mesma janela "Ligações"
  const ABAS_LIG = [['apoios-emendas', 'Apoios e emendas'], ['ligacoes-soldadas', 'Soldas'], ['calculadora', 'Calculadora']];
  let abaLig = 'apoios-emendas';
  const abasLig = atual => { abaLig = atual; return `<div class="abas-lig" role="tablist">${ABAS_LIG.map(([k, t]) =>
    `<button type="button" role="tab" data-alig="${k}" aria-selected="${k === atual}">${t}</button>`).join('')}</div>`; };
  const abrirAbaLig = (k, o) => ({'apoios-emendas': apoiosEmendas, 'ligacoes-soldadas': ligacoesSoldadas, calculadora: abrirLigacoes})[k](o);
  function ligarAbasLig() {
    $('#modal .caixa').classList.add('larga');
    $$('#modal-corpo [data-alig]').forEach(b => b.onclick = () => Promise.resolve(abrirAbaLig(b.dataset.alig)).catch(e => status(e.message, 'erro')));
    $('#modal-corpo').scrollTop = 0;
  }
  // com barras indicadas abre a calculadora com as forcas delas; senao, a ultima aba usada
  const ligacoes = o => abrirAbaLig(o && Array.isArray(o.barras) ? 'calculadora' : abaLig, o);
  const F1 = (v, d = 2) => fmt(UN.F(v), UN.dF(d)), M1 = (v, d = 2) => fmt(UN.M(v), UN.dF(d));
  const FORCAS_CALC = ['Fv', 'Ft', 'F', 'N', 'V'];         // campos da calculadora em forca: guardados em kN

  // esforcos da(s) barra(s) selecionada(s) (envoltoria ELU) — funcao pura testavel em Node
  export function extrairEsforcosLigacao(selBarIds, M, RES) {
    if (!M || !RES || !RES.ok || !RES.relatorio || !RES.relatorio.envoltoria) return null;
    const raw = selBarIds ? [...selBarIds] : [];
    const ids = [];
    for (const x of raw) {
      const id = Number(x);
      if (!Number.isFinite(id) || ids.includes(id)) continue;
      if ((M.barras || []).some(b => b.id === id)) ids.push(id);
      if (ids.length === 2) break;
    }
    if (!ids.length) return null;

    const env = RES.relatorio.envoltoria;
    const nosMap = {};
    for (const n of M.nos || []) nosMap[n.id] = n;
    const barMap = {};
    for (const b of M.barras || []) barMap[b.id] = b;

    const dirSaindo = (b, nid) => {
      const outro = b.ni === nid ? b.nf : b.ni;
      const n0 = nosMap[nid], n1 = nosMap[outro];
      if (!n0 || !n1) return [1, 0, 0];
      const vx = n1.x - n0.x, vy = n1.y - n0.y, vz = n1.z - n0.z;
      const L = Math.hypot(vx, vy, vz) || 1;
      return [vx / L, vy / L, vz / L];
    };

    let no_comum = null, angulo_graus = null;
    if (ids.length === 2) {
      const b1 = barMap[ids[0]], b2 = barMap[ids[1]];
      if (b1 && b2) {
        const cand = [b1.ni, b1.nf].find(nid => nid === b2.ni || nid === b2.nf);
        if (cand !== undefined) {
          no_comum = cand;
          const u1 = dirSaindo(b1, cand), u2 = dirSaindo(b2, cand);
          const dot = Math.max(-1, Math.min(1, u1[0] * u2[0] + u1[1] * u2[1] + u1[2] * u2[2]));
          angulo_graus = Math.round(Math.acos(dot) * 180 / Math.PI * 10) / 10;
        }
      }
    }

    const itens = [];
    for (const id of ids) {
      const e = env[id] || env[String(id)];
      if (!e) continue;
      const b = barMap[id];
      const amax = c => (e[c] && e[c].length >= 3) ? Math.max(Math.abs(+e[c][0] || 0), Math.abs(+e[c][2] || 0)) : 0;
      const N_tracao = e.N ? Math.max(0, +e.N[2] || 0) : 0;
      const N_comp = e.N ? Math.max(0, -(+e.N[0] || 0)) : 0;
      const N_abs = amax('N');
      const Vy_max = amax('Vy');
      const Vz_max = amax('Vz');
      const V_res = Math.max(Vy_max, Vz_max);
      const F_res = Math.hypot(N_abs, V_res);
      const My_max = amax('My');
      const Mz_max = amax('Mz');
      itens.push({
        id,
        secao: b ? b.secao : '',
        fonte: 'envoltoria',
        N_tracao: +N_tracao.toFixed(2),
        N_comp: +N_comp.toFixed(2),
        N_abs: +N_abs.toFixed(2),
        Vy_max: +Vy_max.toFixed(2),
        Vz_max: +Vz_max.toFixed(2),
        V_res: +V_res.toFixed(2),
        F_res: +F_res.toFixed(2),
        My_max: +My_max.toFixed(2),
        Mz_max: +Mz_max.toFixed(2),
        M_max: +Math.max(My_max, Mz_max).toFixed(2),
      });
    }
    if (!itens.length) return null;

    const r2 = v => Math.round(v * 100) / 100;
    const sugestao = {
      origem: itens.length === 2 ? 'max_2_barras' : `barra_${itens[0].id}`,
      Fv_kN: r2(Math.max(...itens.map(i => i.V_res))),
      Ft_kN: r2(Math.max(...itens.map(i => i.N_tracao))),
      F_solda_kN: r2(Math.max(...itens.map(i => i.F_res))),
      N_comp_kN: r2(Math.max(...itens.map(i => i.N_comp))),
      V_kN: r2(Math.max(...itens.map(i => i.V_res))),
      M_kNm: r2(Math.max(...itens.map(i => i.M_max))),
    };
    return {no_comum, angulo_graus, barras: itens, sugestao};
  }

  function campos(tipo, p) {
    const c = (id, rot, v, dica = '') => `<label title="${esc(dica)}">${rot}<input data-lp="${id}" value="${esc(FORCAS_CALC.includes(id) ? vUN(UN.F(p[id] ?? v)) : p[id] ?? v)}"></label>`;
    const sel = (id, rot, ops, v) => `<label>${rot}<select data-lp="${id}">${ops.map(o => `<option ${String(p[id] ?? v) === o ? 'selected' : ''}>${esc(o)}</option>`).join('')}</select></label>`;
    if (tipo === 'parafusos') return sel('norma', 'Norma', ['8800', '14762'], '8800') +
      `<label title="NBR 8800 6.3.3.2: 2008 usa 0,4 / 0,5 Ab fub; 2024 usa 0,45 / 0,56. γa2 = 1,35 nas duas. Não vale para a 14762.">Edição NBR 8800<select data-lp="edicao">${['2024', '2008'].map(o => `<option ${String(p.edicao ?? '2024') === o ? 'selected' : ''}>${o}</option>`).join('')}</select></label>` +
      sel('parafuso', 'Parafuso', PARAF, PARAF[0]) +
      c('d', 'd (mm)', 16) + c('n', 'nº parafusos', 2) + c('planos', 'planos de corte', 1) +
      sel('rosca_no_plano', 'rosca no plano de corte', ['sim', 'não'], 'sim') + c('t', 't chapa (mm)', 6.3, 'menor espessura das partes ligadas') +
      c('fu', 'fu chapa (MPa)', 400) + c('e', 'borda e (mm)', 30, 'centro do furo à borda, na direção da força') + c('s', 'espaçamento s (mm)', 50) +
      c('Lg', 'comprimento do grupo Lg (mm)', '', 'entre os centros dos parafusos extremos, na direção da força; acima de 950 mm a Fv,Rd cai para 83,3 % (NBR 8800)') +
      c('Fv', `cortante total Fv (${UN.f})`, 0) + c('Ft', `tração total Ft (${UN.f})`, 0);
    if (tipo === 'solda') return sel('norma', 'Norma', ['8800', '14762'], '8800') + sel('eletrodo', 'Eletrodo', ['E70XX', 'E60XX'], 'E70XX') +
      c('w', 'perna w (mm)', 5) + c('L', 'comprimento total L (mm)', 100) + c('cordoes', 'nº de cordões iguais', 1, 'quantos cordões somam o comprimento total; o mínimo de 40 mm e a redução de filete longo (NBR 8800) valem para cada um') + c('t', 't chapa (mm)', 6.3) +
      c('fy', 'fy (MPa)', 250) + c('fu', 'fu (MPa)', 400) + sel('direcao', 'força × filete', ['paralela', 'normal'], 'paralela') + c('F', `força F (${UN.f})`, 0);
    return c('N', `compressão N (${UN.f})`, 0) + c('V', `cortante V (${UN.f})`, 0) + c('d', 'pilar: altura d (mm)', 200) + c('bf', 'pilar: largura bf (mm)', 150) +
      c('Lp', 'placa: lado Lp // d (mm)', 300) + c('B', 'placa: lado B // bf (mm)', 250) + c('fy', 'fy placa (MPa)', 250) + c('fck', 'fck (MPa)', 25) +
      c('A2_A1', 'A2/A1 (1 a 4)', 1, 'área do concreto / área da placa') + c('mu', 'atrito μ', 0.4);
  }

  function ler(el) {
    const p = {};
    el.querySelectorAll('[data-lp]').forEach(i => {
      const v = i.value.trim(); const k = i.dataset.lp;
      if (['norma', 'edicao', 'parafuso', 'eletrodo', 'direcao'].includes(k)) p[k] = v;
      else if (k === 'rosca_no_plano') p[k] = v === 'sim';
      else p[k] = FORCAS_CALC.includes(k) ? UN.iF(num(v)) : num(v);
    });
    return p;
  }

  function resultado(r) {
    const val = (v, x) => x === null ? '' : /MPa/.test(v.nome) ? fmt(x, 2) : F1(x);
    const linhas = r.verificacoes.map(v => `<tr><td>${esc(v.nome)}</td><td class="n">${val(v, v.Sd)}</td><td class="n">${val(v, v.Rd)}</td><td>${v.Sd === null || /MPa/.test(v.nome) ? '' : UN.f}</td>
      <td class="n" style="color:${corUso(v.razao)}"><b>${Math.round(v.razao * 100)}%</b></td><td class="dica">${esc(v.formula)}</td></tr>`).join('');
    let h = `<table class="tab"><thead><tr><th>verificação</th><th>Sd</th><th>Rd</th><th>un.</th><th>uso</th><th>expressão</th></tr></thead><tbody>${linhas}</tbody></table>`;
    if (r.tp_min_mm !== undefined) h += `<div style="margin-top:6px"><b>Espessura mínima da placa: ${fmt(r.tp_min_mm, 1)} mm</b> <span class="dica">(ℓmax = ${fmt(r.l_max_mm, 1)} mm: m = ${fmt(r.m, 1)}, n = ${fmt(r.n, 1)}, √(d·bf)/4 = ${fmt(r.n1, 1)})</span></div>`;
    if (r.avisos && r.avisos.length) h += r.avisos.map(a => `<div class="aviso">${esc(a)}</div>`).join('');
    return h;
  }

  function _aplicarForcasLigacao(dados, origem, modoF) {
    if (!dados || !dados.barras || !dados.barras.length) return;
    const b1 = dados.barras[0], b2 = dados.barras[1] || null;
    let Fv = 0, Ft = 0, F_solda = 0, N_comp = 0, V = 0;
    if (origem === 'b1') {
      Fv = b1.V_res; Ft = b1.N_tracao; F_solda = b1.F_res; N_comp = b1.N_comp; V = b1.V_res;
    } else if (origem === 'b2' && b2) {
      Fv = b2.V_res; Ft = b2.N_tracao; F_solda = b2.F_res; N_comp = b2.N_comp; V = b2.V_res;
    } else if (origem === 'max') {
      Fv = Math.max(...dados.barras.map(i => i.V_res));
      Ft = Math.max(...dados.barras.map(i => i.N_tracao));
      F_solda = Math.max(...dados.barras.map(i => i.F_res));
      N_comp = Math.max(...dados.barras.map(i => i.N_comp));
      V = Fv;
    } else {
      const s = dados.sugestao;
      Fv = s.Fv_kN; Ft = s.Ft_kN; F_solda = s.F_solda_kN; N_comp = s.N_comp_kN; V = s.V_kN;
    }
    if (modoF === 'resultante') {
      Fv = F_solda;
      Ft = 0;
    }
    const patch = {
      Fv: +Fv.toFixed(2),
      Ft: +Ft.toFixed(2),
      F: +F_solda.toFixed(2),
      N: +N_comp.toFixed(2),
      V: +V.toFixed(2),
    };
    const sg = dados.sugestao || {};
    if (sg.t_mm !== undefined) patch.t = +Number(sg.t_mm).toFixed(2);
    if (sg.fy_mpa !== undefined) patch.fy = +Number(sg.fy_mpa).toFixed(1);
    if (sg.fu_mpa !== undefined) patch.fu = +Number(sg.fu_mpa).toFixed(1);
    if (sg.d_mm !== undefined) patch.d = +Number(sg.d_mm).toFixed(1);
    if (sg.bf_mm !== undefined) patch.bf = +Number(sg.bf_mm).toFixed(1);
    if (sg.norma && LIG.tipo !== 'placa_base') patch.norma = sg.norma;

    LIG.p = {...LIG.p, ...patch};
    const form = $('#lig-form');
    if (form) {
      for (const [k, v] of Object.entries(patch)) {
        const inp = form.querySelector(`[data-lp="${k}"]`);
        if (inp) inp.value = FORCAS_CALC.includes(k) ? vUN(+UN.F(v).toFixed(2)) : String(v);
      }
    }
  }

  function _resumoEsforcosLigacao(dados) {
    if (!dados || !dados.barras || !dados.barras.length) {
      return 'Calcule a estrutura (F5) e selecione 1 ou 2 barras para importar as forças automaticamente.';
    }
    const cab = dados.no_comum != null
      ? `<b>Nó comum ${dados.no_comum}</b>${dados.angulo_graus != null ? ` · ângulo ${fmt(dados.angulo_graus, 1)}°` : ''} · `
      : (dados.barras.length === 2 ? '<b>Barras sem nó comum</b> (usando envoltória) · ' : '');
    const linhas = dados.barras.map(b =>
      `B${b.id} (${esc(b.secao)}): N+=${F1(b.N_tracao, 1)} · N-=${F1(b.N_comp, 1)} · V=${F1(b.V_res, 1)} ${UN.f} · M=${M1(b.M_max, 1)} ${UN.m} · F<sub>res</sub>=${F1(b.F_res, 1)} ${UN.f}`
    ).join('<br>');
    return `${cab}${dados.barras[0].fonte && dados.barras[0].fonte.startsWith('no_') ? 'esforços exatos no nó (ELU)' : 'envoltória ELU'}<br>${linhas}`;
  }

  function abrirLigacoes(opts) {
    const M = estado.M;
    const passadas = opts && Array.isArray(opts.barras) ? opts.barras : null;
    const selCanvas = CAD.selB && CAD.selB.size ? [...CAD.selB] : (estado.SEL && estado.SEL.tipo === 'barra' ? [estado.SEL.id] : []);
    const barrasIni = (passadas || selCanvas).map(Number).filter(n => Number.isFinite(n)).slice(0, 2);
    if (barrasIni.length || !LIG.barras.length) LIG.barras = barrasIni;

    const barrasOpts = (selId, permitirVazio) => {
      const lista = (M && M.barras) ? M.barras : [];
      return (permitirVazio ? '<option value="">— (nenhuma)</option>' : '') +
        lista.map(b => `<option value="${b.id}" ${b.id === selId ? 'selected' : ''}>B${b.id} — ${esc(b.secao)}</option>`).join('');
    };

    const dadosIni = extrairEsforcosLigacao(LIG.barras, M, estado.RES);
    if (dadosIni) _aplicarForcasLigacao(dadosIni, LIG.origem, LIG.modoF);

    const corpo = `${abasLig('calculadora')}<div class="campo-linha" style="gap:6px;margin-bottom:6px">${['parafusos', 'solda', 'placa_base'].map(t =>
      `<button class="btn ${LIG.tipo === t ? 'primario' : ''}" data-lt="${t}">${{parafusos: 'Parafusos', solda: 'Solda de filete', placa_base: 'Placa de base'}[t]}</button>`).join('')}</div>
      <div style="border:1px solid var(--borda);border-radius:6px;padding:7px 9px;margin-bottom:8px;background:var(--painel-alt,#f6f8fa)">
        <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:end">
          <label style="flex:1;min-width:120px;display:flex;flex-direction:column;gap:2px;font-size:11px">Barra 1<select id="lig-b1">${barrasOpts(LIG.barras[0] ?? null, true)}</select></label>
          <label style="flex:1;min-width:120px;display:flex;flex-direction:column;gap:2px;font-size:11px">Barra 2<select id="lig-b2">${barrasOpts(LIG.barras[1] ?? null, true)}</select></label>
          <label style="flex:1;min-width:140px;display:flex;flex-direction:column;gap:2px;font-size:11px">Origem das forças
            <select id="lig-origem">
              <option value="sugestao"${LIG.origem === 'sugestao' ? ' selected' : ''}>Automático (nó comum / env.)</option>
              <option value="b1"${LIG.origem === 'b1' ? ' selected' : ''}>Barra 1</option>
              <option value="b2"${LIG.origem === 'b2' ? ' selected' : ''}>Barra 2</option>
              <option value="max"${LIG.origem === 'max' ? ' selected' : ''}>Máx. entre as 2 barras</option>
            </select>
          </label>
          <label style="flex:1;min-width:145px;display:flex;flex-direction:column;gap:2px;font-size:11px">Esforço nos parafusos
            <select id="lig-modo-f">
              <option value="corte_tracao"${LIG.modoF === 'corte_tracao' ? ' selected' : ''}>Corte + Tração (V / N+)</option>
              <option value="resultante"${LIG.modoF === 'resultante' ? ' selected' : ''}>Cisalhamento total (Fres)</option>
            </select>
          </label>
          <button type="button" class="btn" id="lig-importar" title="Importar esforços ELU das barras selecionadas">↻ Importar forças</button>
        </div>
        <div id="lig-imp-msg" class="dica" style="margin-top:5px">${_resumoEsforcosLigacao(dadosIni)}</div>
      </div>
      <div class="form" id="lig-form">${campos(LIG.tipo, LIG.p)}</div><div id="lig-res" style="margin-top:8px"></div>
      <div class="dica" style="margin-top:6px">NBR 8800:2024 (6.2, 6.3, 6.6.5) e NBR 14762:2010 (10.2, 10.3). Placa de base: só compressão centrada (caso C1) — confira momento e chumbadores na NBR 8800 6.7.</div>`;
    modal('Ligações', corpo, async () => {
      LIG.p = {...LIG.p, ...ler($('#lig-form'))};
      const r = await api('/api/ligacao', {tipo: LIG.tipo, params: LIG.p});
      if (r.ok === false) throw new Error(r.erro);
      $('#lig-res').innerHTML = resultado(r);
      return false;                                   // mantém a janela aberta
    }, 'Calcular');
    ligarAbasLig();

    const importarAgora = async (chamarApi = true) => {
      const b1 = num($('#lig-b1')?.value), b2 = num($('#lig-b2')?.value);
      LIG.barras = [b1, b2].filter((v, i, arr) => v > 0 && arr.indexOf(v) === i);
      LIG.origem = $('#lig-origem')?.value || 'sugestao';
      LIG.modoF = $('#lig-modo-f')?.value || 'corte_tracao';
      const msg = $('#lig-imp-msg');
      if (!LIG.barras.length) {
        if (msg) msg.innerHTML = 'Selecione ao menos 1 barra para importar os esforços.';
        return;
      }
      if (!estado.RES || !estado.RES.ok) {
        if (msg) msg.innerHTML = '<span style="color:var(--alerta)">Calcule a estrutura (F5) primeiro para importar os esforços.</span>';
        return;
      }
      const local = extrairEsforcosLigacao(LIG.barras, estado.M, estado.RES);
      if (local) {
        _aplicarForcasLigacao(local, LIG.origem, LIG.modoF);
        if (msg) msg.innerHTML = _resumoEsforcosLigacao(local);
      }
      if (!chamarApi) return;
      try {
        const r = await api('/api/esforcos_ligacao', {barras: LIG.barras, modelo: estado.M});
        if (r && r.barras && r.barras.length) {
          _aplicarForcasLigacao(r, LIG.origem, LIG.modoF);
          if (msg) msg.innerHTML = _resumoEsforcosLigacao(r);
        }
      } catch (e) {
        if (!local && msg) msg.innerHTML = `<span style="color:var(--ruim)">${esc(e.message)}</span>`;
      }
    };

    if ($('#lig-importar')) $('#lig-importar').onclick = () => importarAgora(true);
    for (const id of ['#lig-b1', '#lig-b2', '#lig-origem', '#lig-modo-f']) {
      const el = $(id);
      if (el) el.onchange = () => importarAgora(true);
    }
    document.querySelectorAll('[data-lt]').forEach(b => b.onclick = () => {
      LIG.p = {...LIG.p, ...ler($('#lig-form'))};
      LIG.tipo = b.dataset.lt;
      abrirLigacoes({barras: LIG.barras});
    });
    if (LIG.barras.length && estado.RES && estado.RES.ok) importarAgora(true);
  }

  // ---------------------------------------------------------------- ligações soldadas automáticas (treliças)
  const LSA = {op: {eletrodo: 'E70XX', w: '', padronizar: true, escopo: 'todas'}, ult: null};
  const STATUS_COR = {ok: 'var(--ok)', verificar: 'var(--alerta)', 'nao cabe': 'var(--ruim)', 'nao atende': 'var(--ruim)', 'sem dados': 'var(--suave)'};

  // gussets: só nos nós que o usuário escolher (M.detalhamento.gussets); o programa apenas sugere
  const DET = () => (estado.M.detalhamento = estado.M.detalhamento || {});
  const lerNos = txt => [...new Set(String(txt || '').split(/[\s,;]+/).filter(x => /^\d+$/.test(x)).map(Number))];

  function htmlChapas(r) {
    if (!r.chapas || !r.chapas.length) return '';
    return `<details open style="margin-top:8px"><summary><b>Chapas de ligação (gusset)</b> — ${r.chapas.length} chapa(s) de ${fmt(r.t_gusset, 1)} mm,
      ${fmt(r.resumo.chapas_kg, 2)} kg</summary>
      <table class="tab" id="lsa-ch"><thead><tr><th>nó</th><th>envolvente (mm)</th><th>área (cm²)</th><th>kg</th><th>Whitmore (uso máx.)</th><th>barras</th></tr></thead><tbody>
      ${r.chapas.map(c => `<tr title="${esc(c.verificacoes.map(v => `barra ${v.barra}: Nt ${F1(v.Nt)} / Nc ${F1(v.Nc)} ${UN.f}, Rd ${F1(v.Rd)} ${UN.f} — ${v.formula}`).concat(c.avisos).join('\n'))}">
        <td class="n">${c.no}</td><td class="n">${fmt(c.dims_mm[0], 0)} × ${fmt(c.dims_mm[1], 0)}</td><td class="n">${fmt(c.area_mm2 / 100, 0)}</td><td class="n">${fmt(c.kg, 2)}</td>
        <td class="n" style="color:${corUso(c.razao || 0)}"><b>${Math.round((c.razao || 0) * 100)}%</b></td><td>${c.verificacoes.map(v => v.barra).join(', ')}</td></tr>`).join('')}</tbody></table>
      <div class="dica">Pré-dimensionamento: chapa = contorno convexo das soldas com ${10} mm de margem; Whitmore b<sub>w</sub> = h<sub>b</sub> + 2 l tan 30°,
      R<sub>d</sub> = b<sub>w</sub> t f<sub>y</sub> / 1,10 (sem flambagem — confira o trecho livre da chapa comprimida). Passe o mouse para ver as verificações.</div></details>`;
  }

  function htmlSoldas(r) {
    const s = r.resumo, porPerna = Object.entries(s.solda_m_por_perna || {}).map(([w, m]) => `w ${fmt(+w, 1)} mm: ${fmt(m, 2)} m`).join(' · ');
    let h = `<div class="dica" style="margin:6px 0">${s.n_ligacoes} ligações em ${s.n_nos} nós · <b>${s.n_tipos} tipos</b> padronizados
      (sem padronizar seriam ${s.n_detalhes_sem_padronizar}) · solda total <b>${fmt(s.solda_m, 2)} m</b> (${porPerna}) ·
      metal depositado ≈ ${fmt(s.metal_depositado_kg, 2)} kg · <b style="color:${s.n_problemas ? 'var(--ruim)' : 'var(--ok)'}">${s.n_problemas} com aviso</b></div>`;
    if (r.avisos && r.avisos.length) h += r.avisos.map(x => `<div class="aviso">${esc(x)}</div>`).join('');
    h += `<table class="tab"><thead><tr><th>tipo</th><th>barra</th><th>banzo</th><th>perna w</th><th>cordões</th><th>qtd</th><th>F máx (${UN.f})</th><th>uso</th><th>norma</th></tr></thead><tbody>
      ${r.tipos.map(t => `<tr title="${esc(t.verificacoes.map(v => v.nome + ': ' + v.formula).join('\n'))}"><td><b>${t.tipo}</b></td><td>${esc(t.perfil)}</td><td>${esc(t.banzo)}</td>
        <td class="n">${fmt(t.w, 1)} mm</td><td class="n">${t.cordoes} × ${fmt(t.l, 0)} mm</td><td class="n">${t.n}</td><td class="n">${F1(t.F_max)}</td>
        <td class="n" style="color:${corUso(t.razao)}"><b>${Math.round(t.razao * 100)}%</b></td><td>NBR ${t.norma}</td></tr>`).join('')}</tbody></table>`;
    const exc = r.excentricidades || [], bz = (r.banzos || []).filter(b => b.M >= 0.0005);
    if (exc.length) {
      const piora = bz.filter(b => b.razao_e !== undefined && b.razao_e > 1 && b.razao <= 1);
      h += `<details style="margin-top:8px" ${piora.length ? 'open' : ''}><summary><b>Excentricidade nos nós</b> — ${exc.length} par(es) de barras sem folga mínima
        (t₁ + t₂) no nó concêntrico${bz.length ? ` · acréscimo máx. no banzo +${fmt(Math.max(...bz.map(b => b.delta || 0)) * 100, 1)}%` : ''}
        ${piora.length ? ` · <b style="color:var(--ruim)">${piora.length} banzo(s) passam a não atender</b>` : ''}</summary>
        <div class="dica">Para soldar, as barras vizinhas precisam de folga ≥ t₁ + t₂. Afastá-las cria a excentricidade e e o momento M = e · ΔN₀ no banzo
        (ΔN₀ = desequilíbrio da força do banzo no nó, por combinação), dividido entre os dois lados. Acréscimo no aproveitamento pela interação linear da norma:
        η + M / M<sub>Rd</sub> (no plano da treliça) — conservador, somado ao pior ponto da barra.</div>
        <div style="max-height:26vh;overflow:auto"><table class="tab" id="lsa-exc"><thead><tr><th>nó</th><th>barras</th><th>folga concêntrica</th><th>folga mín.</th><th>e</th><th>ΔN₀ (${UN.f})</th><th>M (${UN.m})</th><th>combinação</th></tr></thead><tbody>
        ${exc.map(e => `<tr data-b="${e.barras.join(',')}" style="cursor:pointer"><td class="n">${e.no}</td><td>${e.barras.join(' / ')}</td>
          <td class="n" style="color:${e.folga_concentrica < 0 ? 'var(--ruim)' : ''}">${fmt(e.folga_concentrica, 1)} mm</td><td class="n">${fmt(e.g_min, 1)} mm</td>
          <td class="n"><b>${fmt(e.e, 1)} mm</b></td><td class="n">${F1(e.dN)}</td><td class="n">${M1(e.M, 3)}</td><td class="dica">${esc(e.comb)}</td></tr>`).join('')}</tbody></table></div>
        ${bz.length ? `<table class="tab" id="lsa-bz" style="margin-top:6px"><thead><tr><th>banzo (barra)</th><th>perfil</th><th>M (${UN.m})</th><th>M<sub>Rd</sub></th><th>η atual</th><th>η com excentricidade</th></tr></thead><tbody>
          ${bz.filter(b => b.delta !== undefined).sort((a, b) => b.razao_e - a.razao_e).map(b => `<tr data-b="${b.barra}" style="cursor:pointer"><td class="n">${b.barra}</td><td>${esc(b.perfil)}</td>
            <td class="n">${M1(b.M, 3)}</td><td class="n">${M1(b.MRd)}</td><td class="n" style="color:${corUso(b.razao)}">${Math.round(b.razao * 100)}%</td>
            <td class="n" style="color:${corUso(b.razao_e)}"><b>${Math.round(b.razao_e * 100)}%</b> <span class="dica">(+${fmt(b.delta * 100, 1)})</span></td></tr>`).join('')}</tbody></table>` : ''}
        </details>`;
    }
    h += htmlChapas(r);
    const av = r.nos.filter(n => n.avisos.length);
    h += `<div style="max-height:38vh;overflow:auto;margin-top:8px"><table class="tab" id="lsa-tab"><thead><tr><th>nó</th><th>barra</th><th>perfil → banzo</th><th>θ</th><th>tipo</th>
      <th>F (${UN.f})</th><th>solda</th><th>uso</th><th>situação</th></tr></thead><tbody>
      ${r.ligacoes.map(g => `<tr data-b="${g.barra}" style="cursor:pointer" title="${esc(unTxt((g.avisos || []).join('\n')) || 'clique para localizar a barra')}">
        <td class="n">${g.no}</td><td class="n">${g.barra}</td><td>${esc(g.perfil)}${g.passante ? ' (contínua)' : ''} → ${esc(g.banzo)}</td><td class="n">${fmt(g.theta, 0)}°</td>
        <td>${g.tipo || ''}</td><td class="n">${g.F !== undefined ? F1(g.F) : ''}</td>
        <td class="n">${g.l ? `${fmt(g.w, 1)} · 2 × ${fmt(g.l, 0)}` : ''}</td>
        <td class="n" style="color:${corUso(g.razao || 0)}">${g.razao !== undefined ? Math.round(g.razao * 100) + '%' : ''}</td>
        <td style="color:${STATUS_COR[g.status] || ''}">${esc(g.status)}${g.avisos && g.avisos.length ? ' ⚠' : ''}</td></tr>`).join('')}</tbody></table></div>`;
    if (av.length) h += `<details style="margin-top:6px"><summary>Avisos de nós (${av.reduce((a, n) => a + n.avisos.length, 0)})</summary>
      ${av.map(n => n.avisos.map(a => `<div class="aviso">nó ${n.no} (${esc(n.tipo)}): ${esc(unTxt(a))}</div>`).join('')).join('')}</details>`;
    h += `<div class="botoes" style="margin-top:6px"><button class="btn" id="lsa-csv">Baixar CSV</button><button class="btn" id="lsa-txt">Baixar texto</button></div>
      <div class="dica" style="margin-top:6px">Esforço por cordão, combinação a combinação (ELU): N/2 + M<sub>plano</sub>/h<sub>b</sub> (binário entre os dois cordões,
      braço = largura da barra no plano) combinado com V/2. Dois cordões de filete por barra, força paralela ao cordão. Comprimento disponível estimado por h₀ / sen θ e folga entre diagonais no nó concêntrico (CIDECT): são estimativas
      geométricas — confira o detalhe real. Momento nas barras não rotuladas não entra na solda.</div>`;
    return h;
  }

  function ligarSoldas(r) {
    const nome = (estado.ARQ || 'modelo').replace(/\.json$/, '').split('/').pop();
    $('#lsa-csv').onclick = () => baixar(nome + '_ligacoes_soldadas.csv', '\ufeff' + r.csv, 'text/csv');
    $('#lsa-txt').onclick = () => baixar(nome + '_ligacoes_soldadas.txt', r.texto);
    document.querySelectorAll('#lsa-tab tr[data-b], #lsa-exc tr[data-b], #lsa-bz tr[data-b]').forEach(tr => tr.onclick = () => { fecharModal(); localizar('b' + tr.dataset.b); });
  }

  function ligacoesSoldadas() {
    const M = estado.M, RES = estado.RES;
    if (!M || !M.barras.length) return status('Modelo vazio', 'erro');
    if (!RES || !RES.ok) {
      modal('Ligações', abasLig('ligacoes-soldadas') + '<div class="dica">Calcule o modelo (F5) primeiro: as soldas usam a envoltória ELU.</div>', null);
      return ligarAbasLig();
    }
    if (LSA.res !== RES) LSA.ult = null;          // modelo recalculado: resultado antigo não vale mais
    // opções salvas no modelo: as pranchas e a lista de material usam as mesmas
    const d0 = M.detalhamento || {};
    LSA.op = {...LSA.op, eletrodo: d0.eletrodo || 'E70XX', w: d0.w ? String(d0.w) : '', padronizar: d0.padronizar !== false};
    const nSel = CAD.selB ? CAD.selB.size : 0, o = LSA.op;
    const corpo = `${abasLig('ligacoes-soldadas')}<div class="form" id="lsa-form">
      <label>Eletrodo<select id="lsa-el">${['E70XX', 'E60XX'].map(e => `<option ${o.eletrodo === e ? 'selected' : ''}>${e}</option>`).join('')}</select></label>
      <label title="Vazio = automática: w = menor espessura ligada (arredondada a 0,5 mm; mínimo da Tab. 11 na NBR 8800:2024)">Perna w (mm)<input id="lsa-w" value="${esc(o.w)}" placeholder="auto"></label>
      <label>Barras<select id="lsa-esc"><option value="todas">todas</option><option value="sel" ${o.escopo === 'sel' ? 'selected' : ''} ${nSel ? '' : 'disabled'}>selecionadas (${nSel})</option></select></label>
      <label style="flex-direction:row;align-items:center;gap:4px" title="Mesmo par (perfil da barra, perfil do banzo) = mesmo detalhe, com o maior comprimento do grupo">
        <input type="checkbox" id="lsa-pad" ${o.padronizar ? 'checked' : ''}> padronizar detalhes</label>
      <label title="Opcional: nós onde as barras são soldadas numa chapa de ligação. Vazio = nenhum gusset. Fica salvo no modelo.">Gusset nos nós (opcional)
        <input id="lsa-gus" value="${esc((DET().gussets || []).join(', '))}" placeholder="nenhum — ex.: 8, 14"></label>
      <label>Espessura do gusset (mm)<input id="lsa-tg" value="${esc(DET().t_gusset || 3)}"></label>
      <label title="Aço da chapa de ligação. Padrão: o aço do banzo.">Aço do gusset<select id="lsa-mg"><option value="">aço do banzo</option>${Object.keys(M.materiais || {}).map(k => `<option ${DET().material_gusset === k ? 'selected' : ''}>${esc(k)}</option>`).join('')}</select></label>
      <div class="botoes" style="align-self:end"><button class="btn" id="lsa-sug" type="button" title="Preenche com os nós sem banzo contínuo (cumeeira, apoio da tesoura). Você decide se calcula.">sugerir nós</button></div></div>
      <div id="lsa-sug-txt" class="dica"></div>
      <div id="lsa-res">${LSA.ult ? htmlSoldas(LSA.ult) : '<div class="dica" style="margin-top:6px">Detecta o banzo contínuo em cada nó e dimensiona a solda de filete de cada diagonal / montante (NBR 14762 10.2.3 ou NBR 8800 6.2).</div>'}</div>`;
    const calc = async () => {
      LSA.op = {eletrodo: $('#lsa-el').value, w: $('#lsa-w').value.trim(), padronizar: $('#lsa-pad').checked, escopo: $('#lsa-esc').value};
      const antes = JSON.stringify(M.detalhamento || {});
      const gus = lerNos($('#lsa-gus').value), tg = num($('#lsa-tg').value) || 3;
      if (gus.length) { DET().gussets = gus; DET().t_gusset = tg; } else { delete DET().gussets; DET().t_gusset = tg; }
      if ($('#lsa-mg').value) DET().material_gusset = $('#lsa-mg').value; else delete DET().material_gusset;
      DET().eletrodo = LSA.op.eletrodo;
      if (LSA.op.w) DET().w = num(LSA.op.w); else delete DET().w;
      if (LSA.op.padronizar) delete DET().padronizar; else DET().padronizar = false;
      if (JSON.stringify(M.detalhamento) !== antes) marcarSujo(true);
      const barras = LSA.op.escopo === 'sel' && nSel ? [...CAD.selB] : null;
      const r = await api('/api/ligacoes_auto', {opcoes: {eletrodo: LSA.op.eletrodo, w: LSA.op.w ? num(LSA.op.w) : null, padronizar: LSA.op.padronizar, barras,
        gussets: DET().gussets || [], t_gusset: DET().t_gusset || 3, material_gusset: DET().material_gusset || null, apoios_cfg: DET().apoios || null}});
      if (r.ok === false) throw new Error(r.erro);
      atualizarFalta();
      LSA.ult = r; LSA.res = RES; $('#lsa-res').innerHTML = htmlSoldas(r); ligarSoldas(r);
      status(`Ligações soldadas: ${r.resumo.n_ligacoes} barras, ${r.resumo.n_tipos} tipos, ${fmt(r.resumo.solda_m, 2)} m de solda`);
      return false;
    };
    modal('Ligações', corpo, calc, LSA.ult ? 'Recalcular' : 'Calcular');
    ligarAbasLig();
    $('#lsa-sug').onclick = () => {
      const sug = LSA.ult ? LSA.ult.nos.filter(n => n.sugerir_gusset).map(n => n.no) : [];
      if (!LSA.ult) return ($('#lsa-sug-txt').textContent = 'Calcule primeiro: as sugestões saem do resultado (nós sem banzo contínuo).');
      $('#lsa-sug-txt').textContent = sug.length ? `Sugeridos (sem banzo contínuo): ${sug.join(', ')}. Ajuste a lista e clique em Recalcular — nada é aplicado sozinho.`
        : 'Nenhum nó sem banzo contínuo.';
      if (sug.length) $('#lsa-gus').value = lerNos($('#lsa-gus').value).concat(sug.filter(x => !lerNos($('#lsa-gus').value).includes(x))).join(', ');
    };
    if (LSA.ult) ligarSoldas(LSA.ult);
  }

  // ---------------------------------------------------------------- apoios e emendas (base, chapa de topo, chumbadores)
  const AE_NOME = {base: 'Base de pilar: placa e chumbadores', emenda: 'Emenda sobre pilar: chapa de topo', borda: 'Viga em pilar de concreto: chapa e chumbadores'};

  // Lê os campos digitados: vazio não é gravado (automático). Função pura, testável em Node.
  export function lerApoio(campos, valor) {
    const out = {};
    for (const c of campos) {
      const v = valor(c.id);
      if (c.sim_nao) { if (v !== c.padrao) out[c.id] = !!v; continue; }
      const t = String(v ?? '').trim();
      if (!t) continue;
      const x = Number(t.replace(',', '.'));
      if (!Number.isFinite(x)) throw new Error(`${c.rotulo}: valor inválido (${t})`);
      if (x !== c.padrao) out[c.id] = x;
    }
    return out;
  }

  // uma linha por detalhe (marca, medidas, uso, pendência); dados e cálculo ficam recolhidos
  function linhaApoio(g) {
    const cab = `<b>${esc(g.marca || g.perfil)}</b>`, qtd = `${g.n} ${g.n === 1 ? 'local' : 'locais'}`;
    if (!g.ativo) return `<tr><td>${cab}</td><td>${qtd}, até ${F1(g.F || g.F_ponta, 1)} ${UN.f}</td><td></td><td style="color:var(--alerta)">sem detalhe</td></tr>`;
    const pend = g.fora.concat(g.pendencias);
    return `<tr><td>${cab}</td><td>${g.dims ? `Chapa ${g.dims.map(x => fmt(x, x % 1 ? 1 : 0)).join(' × ')} mm, ${esc(g.fixacao)}<br>` : ''}<span class="dica">${qtd} · ${esc(g.perfil)}</span></td>
      <td class="n">${g.verificacoes.length ? `<b style="color:${corUso(g.razao)}">${Math.round(g.razao * 100)}%</b>` : ''}</td>
      <td>${g.fora.length ? '<b style="color:var(--ruim)">Fora do alcance do método.</b> ' : g.ok ? '' : '<b style="color:var(--ruim)">Não atende.</b> '}${pend.map(a => esc(unTxt(a))).join('; ') || (g.ok ? '<span class="dica">nenhuma</span>' : '')}</td></tr>`;
  }
  function calculoApoio(g) {
    const v1 = (v, x) => v.un === 'kN' ? F1(x) : v.un === 'kN.m' ? M1(x) : fmt(x, 2), un = v => v.un === 'kN' ? UN.f : v.un === 'kN.m' ? UN.m : v.un;
    return `<p style="margin:6px 0 2px"><b>${esc(g.marca)}</b> · ${esc(g.perfil)} · até ${F1(g.F || g.F_ponta, 1)} ${UN.f} · pior: nó ${g.no}, ${esc(g.comb)}${g.kg ? ` · ${fmt(g.kg, 1)} kg no total` : ''}</p>
      <table class="tab"><thead><tr><th>verificação</th><th>Sd</th><th>Rd</th><th>un.</th><th>uso</th><th>expressão</th></tr></thead><tbody>
      ${g.verificacoes.map(v => `<tr><td>${esc(v.nome)}</td><td class="n">${v1(v, v.Sd)}</td><td class="n">${v1(v, v.Rd)}</td><td>${esc(un(v))}</td>
        <td class="n" style="color:${corUso(v.razao)}"><b>${Math.round(v.razao * 100)}%</b></td><td class="dica">${esc(unTxt(v.formula))}</td></tr>`).join('')}</tbody></table>
      ${g.obs.length ? `<div class="dica">${g.obs.map(esc).join('. ')}.</div>` : ''}`;
  }
  function htmlApoio(tipo, campos, grupos, cfg, aberto) {
    const c = cfg[tipo] || {}, usado = (grupos.find(g => g.ativo) || {}).usado || {};
    const campo = f => {
      const id = `ae-${tipo}-${f.id}`, v = c[f.id] ?? f.padrao;
      if (f.sim_nao) return `<label style="flex-direction:row;align-items:center;gap:4px" title="${esc(f.dica)}"><input type="checkbox" style="width:auto;flex:none" id="${id}" ${v ? 'checked' : ''}> ${esc(f.rotulo)}</label>`;
      const auto = usado[f.id] !== undefined && usado[f.id] !== null ? `auto: ${String(usado[f.id]).replace('.', ',')}` : (tipo === 'borda' && /^pilar/.test(f.id) ? 'obrigatório' : 'auto');
      return `<label title="${esc(f.dica)}">${esc(f.rotulo)}<input id="${id}" value="${esc(v === null || v === undefined ? '' : String(v).replace('.', ','))}" placeholder="${esc(auto)}"></label>`;
    };
    const calc = grupos.filter(g => g.ativo && g.verificacoes.length);
    return `<section class="ae">
      <label class="ae-tit"><input type="checkbox" id="ae-${tipo}-ativo" ${c.ativo ? 'checked' : ''}> <b>${AE_NOME[tipo]}</b></label>
      <table class="tab ae-tab"><thead><tr><th>marca</th><th>detalhe</th><th>uso</th><th>pendência</th></tr></thead><tbody>${grupos.map(linhaApoio).join('')}</tbody></table>
      <details id="ae-${tipo}-campos" ${aberto.has(`ae-${tipo}-campos`) ? 'open' : ''} ${c.ativo ? '' : 'hidden'}><summary>Dados do detalhe</summary><div class="form">${campos.map(campo).join('')}</div></details>
      ${calc.length ? `<details id="ae-${tipo}-calc" ${aberto.has(`ae-${tipo}-calc`) ? 'open' : ''}><summary>Cálculo</summary>${calc.map(calculoApoio).join('')}</details>` : ''}</section>`;
  }

  // campo: id do campo a mostrar (vem da lista "Falta resolver")
  async function apoiosEmendas(op) {
    const M = estado.M, RES = estado.RES;
    if (!M || !M.barras.length) return status('Modelo vazio', 'erro');
    if (!RES || !RES.ok || estado.DESATUALIZADO) {
      modal('Ligações', abasLig('apoios-emendas') + '<div class="dica">Calcule o modelo (F5) primeiro: os apoios usam os esforços ELU.</div>', null);
      return ligarAbasLig();
    }
    const pedir = async cfg => {
      const d = M.detalhamento || {};
      const r = await api('/api/ligacoes_auto', {opcoes: {eletrodo: d.eletrodo || 'E70XX', w: d.w || null, padronizar: d.padronizar !== false,
        gussets: d.gussets || [], t_gusset: d.t_gusset || 3, material_gusset: d.material_gusset || null, apoios_cfg: cfg}});
      if (r.ok === false) throw new Error(r.erro);
      return r;
    };
    let r = await pedir((M.detalhamento || {}).apoios || {});
    const desenhar = () => {
      const cfg = (M.detalhamento || {}).apoios || {}, det = r.apoios_det || [];
      const aberto = new Set([...$('#ae-corpo').querySelectorAll('details[open]')].map(d => d.id));
      const tipos = Object.keys(AE_NOME).filter(t => det.some(g => g.tipo === t)), outros = det.filter(g => !g.tipo);
      $('#ae-corpo').innerHTML = (tipos.length ? '<div class="dica" style="margin-bottom:6px">Marque o detalhe, preencha os dados e clique em Calcular. Campo vazio: o programa escolhe.</div>' : '<div class="dica">Nenhuma base de pilar, emenda sobre pilar ou viga em apoio neste modelo.</div>')
        + tipos.map(t => htmlApoio(t, r.apoios_campos[t], det.filter(g => g.tipo === t), cfg, aberto)).join('')
        + outros.map(g => `<div class="aviso">${esc(g.local)} (${esc(g.perfil)}): ${g.n} sem detalhe no programa, até ${F1(g.F_ponta, 1)} ${UN.f}. Dimensione à parte.</div>`).join('');
      for (const t of tipos) $(`#ae-${t}-ativo`).onchange = e => { const d = $(`#ae-${t}-campos`); d.hidden = !e.target.checked; d.open = e.target.checked; };
      return tipos;
    };
    modal('Ligações', abasLig('apoios-emendas') + '<div id="ae-corpo"></div>', async () => {
      const cfg = {...((M.detalhamento || {}).apoios || {})};
      for (const t of tipos) {
        const lidos = lerApoio(r.apoios_campos[t], id => { const el = $(`#ae-${t}-${id}`); return el.type === 'checkbox' ? el.checked : el.value; });
        if ($(`#ae-${t}-ativo`).checked) cfg[t] = {...lidos, ativo: true};
        else if (Object.keys(lidos).length) cfg[t] = lidos; else delete cfg[t];
      }
      r = await pedir(cfg);
      if (JSON.stringify(cfg) !== JSON.stringify((M.detalhamento || {}).apoios || {})) marcarSujo(true);
      if (Object.keys(cfg).length) DET().apoios = cfg; else if (M.detalhamento) delete M.detalhamento.apoios;
      LSA.ult = null;
      desenhar();
      atualizarFalta();
      const falta = r.apoios_det.filter(g => !g.ok).reduce((a, g) => a + g.n, 0);
      status(falta ? `Apoios e emendas: ${falta} ainda sem detalhe que atenda` : 'Apoios e emendas: todos com detalhe que atende. Salve o modelo.');
      return false;
    }, 'Calcular');
    ligarAbasLig();
    const tipos = desenhar();
    const alvo = op && op.campo && $('#' + op.campo);
    if (alvo) {
      const d = alvo.closest('details'); if (d) { d.hidden = false; d.open = true; }
      setTimeout(() => { alvo.focus(); alvo.closest('label').classList.add('alvo'); alvo.scrollIntoView({block: 'center'}); }, 30);
    }
  }

  const LMO = {L: '6', c: '3', p: '0', sobra: '300', unir: true, solda: true, enc: 'eixo', folga: '2'};
  async function listaMaterial() {
    const M = estado.M, RES = estado.RES, DESATUALIZADO = estado.DESATUALIZADO;
    if (!M || !M.barras.length) return status('Modelo vazio', 'erro');
    const temRes = !!(RES && RES.ok && !DESATUALIZADO);
    const chk = (id, rot, v, dica, des) => `<label style="flex-direction:row;align-items:center;gap:4px" title="${esc(dica)}"><input type="checkbox" id="${id}" ${v ? 'checked' : ''} ${des ? 'disabled' : ''}> ${rot}</label>`;
    const corpo = `<div class="form"><label>Barra comercial (m)<input id="lm-L" value="${esc(LMO.L)}"></label><label>Corte / serra (mm)<input id="lm-c" value="${esc(LMO.c)}"></label>
      <label>Perda adicional (%)<input id="lm-p" value="${esc(LMO.p)}"></label><label title="Sobras a partir deste comprimento são listadas como aproveitáveis">Sobra aproveitável ≥ (mm)<input id="lm-s" value="${esc(LMO.sobra)}"></label>
      <label title="Comprimento das peças soldadas sobre o banzo: r = (h₀/2)/sen θ em cada ponta soldada">Encaixe nas pontas soldadas<select id="lm-enc">
        ${[['eixo', 'entre nós (eixos)'], ['topo', 'para na face do banzo (− r − folga)'], ['sobreposta', 'passa até a face oposta (+ r)']]
          .map(([v, t]) => `<option value="${v}" ${LMO.enc === v ? 'selected' : ''}>${t}</option>`).join('')}</select></label>
      <label title="Só no encaixe de topo: folga de montagem em cada ponta soldada">Folga por ponta (mm)<input id="lm-folga" value="${esc(LMO.folga)}"></label>
      ${chk('lm-unir', 'banzo contínuo = 1 peça', LMO.unir, 'Trechos colineares do mesmo perfil que formam o banzo contínuo viram uma peça só (com emenda se passar da barra comercial)')}
      ${chk('lm-solda', 'incluir ligações', LMO.solda && temRes, temRes ? 'Solda, chapas e chumbadores (envoltória ELU do último cálculo)' : 'Calcule o modelo para incluir solda, chapas e chumbadores', !temRes)}</div>
      <div id="lm-res" style="margin-top:8px"></div>`;
    let ult = null;
    const calc = async () => {
      Object.assign(LMO, {L: $('#lm-L').value, c: $('#lm-c').value, p: $('#lm-p').value, sobra: $('#lm-s').value, unir: $('#lm-unir').checked,
        enc: $('#lm-enc').value, folga: $('#lm-folga').value});
      if (temRes) LMO.solda = $('#lm-solda').checked;
      const op = {comprimento_barra: num(LMO.L), corte_mm: num(LMO.c), perda_pct: num(LMO.p), sobra_min_mm: num(LMO.sobra), unir_banzos: LMO.unir, encaixe: LMO.enc, folga_mm: num(LMO.folga) || 0};
      if (temRes && LMO.solda) op.solda = Object.assign({eletrodo: (M.detalhamento && M.detalhamento.eletrodo) || 'E70XX', w: (M.detalhamento && M.detalhamento.w) || null,
          padronizar: !(M.detalhamento && M.detalhamento.padronizar === false)},
        {gussets: (M.detalhamento && M.detalhamento.gussets) || [], t_gusset: (M.detalhamento && M.detalhamento.t_gusset) || 3,
         material_gusset: (M.detalhamento && M.detalhamento.material_gusset) || null, apoios_cfg: (M.detalhamento && M.detalhamento.apoios) || null});
      const r = await api('/api/lista_material', {modelo: M, opcoes: op});
      if (r.ok === false) throw new Error(r.erro);
      ult = r;
      const ang = k => k.corte_graus.map(a => a === 90 ? 'reto' : a + '°').join(' / ');
      let h = `<table class="tab"><thead><tr><th>perfil</th><th>peças</th><th>compr. (m)</th><th>peso (kg)</th><th>barras comerciais</th><th>compra (kg)</th><th>aprov.</th></tr></thead><tbody>
        ${r.perfis.map(p => `<tr><td>${esc(p.perfil)}${p.emendas ? ` <span class="dica">(${p.emendas} c/ emenda)</span>` : ''}</td><td class="n">${p.n_pecas}</td><td class="n">${fmt(p.comprimento, 2)}</td><td class="n">${fmt(p.kg, 1)}</td>
          <td class="n" title="${p.otimo ? 'plano ótimo: atinge o limite inferior' : 'limite inferior: ' + p.limite_inferior}">${p.barras_comerciais} ${p.otimo ? '<span style="color:var(--ok)">✓ ótimo</span>' : `<span class="dica">(mín. ${p.limite_inferior})</span>`}</td>
          <td class="n">${fmt(p.kg_compra, 1)}</td><td class="n">${fmt(p.aproveitamento * 100, 1)}%</td></tr>`).join('')}
        <tr><td><b>Total</b>${r.encaixe && r.encaixe !== 'eixo' ? ' <span class="dica" title="o relatório de cálculo usa o comprimento entre nós">(peso de corte)</span>' : ''}</td><td></td><td></td><td class="n"><b>${fmt(r.total_kg, 1)}</b></td><td></td><td class="n"><b>${fmt(r.total_compra_kg, 1)}</b></td><td></td></tr></tbody></table>`;
      if (r.solda) {
        const s = r.solda;
        h += `<div class="dica" style="margin-top:6px"><b>Solda (${esc(s.eletrodo)}):</b> ${fmt(s.total_m, 2)} m de filete (${Object.entries(s.por_perna_m).map(([w, m]) => `perna ${fmt(+w, 1)} mm: ${fmt(m, 2)} m`).join(' · ')}) ·
          metal depositado ≈ ${fmt(s.metal_depositado_kg, 2)} kg · ${s.n_ligacoes} ligações em ${s.n_tipos} tipos${s.n_problemas ? ` · <span style="color:var(--ruim)">${s.n_problemas} com aviso (veja Ligações, aba Soldas)</span>` : ''}</div>`;
      } else if (r.aviso_solda) h += `<div class="aviso">${esc(r.aviso_solda)}</div>`;
      if (r.chapas && r.chapas.length) h += `<div style="margin-top:6px"><b>Chapas:</b>
        ${r.chapas.map(c => `<span title="nós ${c.nos.join(', ')}">${c.qtd} × <b>${c.marca}</b> ${fmt(c.dims_mm[0], 0)} × ${fmt(c.dims_mm[1], 0)} × ${fmt(c.t, 1)} mm (${fmt(c.kg, 1)} kg)</span>`).join(' · ')}</div>`;
      if (r.fixadores && r.fixadores.length) h += `<div style="margin-top:4px"><b>Chumbadores:</b> ${r.fixadores.map(f => `${f.qtd} × ${esc(f.item)} (${f.marcas.join(', ')})`).join(' · ')}</div>`;
      if (r.n_sem_detalhe) h += `<div class="aviso">${r.n_sem_detalhe} apoio(s) ou emenda(s) sem detalhe que atenda: chapas e chumbadores deles não estão na lista. Veja Ligações.</div>`;
      if (r.total_chapas_kg || r.total_solda_kg) h += `<div style="margin-top:4px"><b>Peso total:</b> perfis ${fmt(r.total_kg, 1)} + chapas ${fmt(r.total_chapas_kg, 1)} + solda ${fmt(r.total_solda_kg, 2)} = <b>${fmt(r.total_geral_kg, 1)} kg</b></div>`;
      if (r.total_chapas_kg) h += `<div style="margin-top:4px"><b>Compra:</b> perfis ${fmt(r.total_compra_kg, 1)} + chapas ${fmt(r.total_chapas_kg, 1)} = <b>${fmt(r.total_compra_geral_kg, 1)} kg</b> <span class="dica">(chapas pelo peso cortado, sem perda)</span></div>`;
      if (r.conjuntos && r.conjuntos.length) h += `<details open style="margin-top:8px"><summary><b>Conjuntos</b> (treliças iguais têm o mesmo nome; peso de içamento com chapas e solda)</summary>
        <table class="tab" id="lm-conj"><thead><tr><th>conjunto</th><th>qtd</th><th>dimensões (mm)</th><th>kg / conjunto</th><th>kg total</th><th>peças</th></tr></thead><tbody>
        ${r.conjuntos.map(c => `<tr data-b="${c.instancias.flat().join(',')}" style="cursor:pointer" title="clique para localizar no desenho"><td><b>${c.conjunto}</b></td><td class="n">${c.qtd}</td>
          <td class="n">${fmt(c.dims_mm[0], 0)} × ${fmt(c.dims_mm[1], 0)}</td><td class="n"><b>${fmt(c.kg_un, 1)}</b></td><td class="n">${fmt(c.kg, 1)}</td>
          <td class="dica">${c.pecas.map(x => `${x.qtd} ${x.marca}`).join(', ')}${c.n_chapas ? ` + ${c.n_chapas} chapa(s)` : ''}${c.solda_m ? ` · solda ${fmt(c.solda_m, 2)} m` : ''}</td></tr>`).join('')}</tbody></table>
        ${r.avulsas && r.avulsas.length ? `<div class="dica">Peças avulsas (fora de conjunto: pilares, terças…): ${r.avulsas.map(x => `${x.qtd} ${x.marca}`).join(', ')}</div>` : ''}</details>`;
      h += `<details open style="margin-top:8px"><summary><b>Peças por marca</b> (${r.marcas.length} marcas, ${r.marcas.reduce((a, k) => a + k.qtd, 0)} peças)</summary>
        <div style="max-height:32vh;overflow:auto"><table class="tab" id="lm-marcas"><thead><tr><th>marca</th><th>perfil</th><th>qtd</th><th>compr. (mm)</th><th>corte das pontas</th><th>kg/peça</th><th>kg</th><th>barras do modelo</th></tr></thead><tbody>
        ${r.marcas.map(k => `<tr data-b="${k.barras.join(',')}" style="cursor:pointer" title="clique para localizar no desenho"><td><b>${k.marca}</b></td><td>${esc(k.perfil)}</td><td class="n">${k.qtd}</td>
          <td class="n" title="${r.encaixe !== 'eixo' ? 'entre nós: ' + fmt(k.L_eixo * 1000, 0) + ' mm; recuo das pontas ' + k.recuo_mm.map(x => fmt(x, 0)).join(' / ') + ' mm' : ''}">${fmt(k.L * 1000, 0)}${r.encaixe !== 'eixo' && Math.abs(k.L - k.L_eixo) > 5e-4 ? ` <span class="dica">(eixo ${fmt(k.L_eixo * 1000, 0)})</span>` : ''}${k.emenda ? ' <span style="color:var(--alerta)">emenda</span>' : ''}</td><td>${ang(k)}</td><td class="n">${fmt(k.kg_un, 2)}</td><td class="n">${fmt(k.kg, 1)}</td>
          <td class="dica">${k.pecas_modelo.map(c => c.length > 3 ? c[0] + '…' + c[c.length - 1] : c.join('+')).join(', ')}</td></tr>`).join('')}</tbody></table></div></details>`;
      h += `<details style="margin-top:6px"><summary><b>Plano de corte</b> (barras de ${fmt(r.comprimento_barra, 2)} m)</summary>${r.perfis.map(p => `
        <div style="margin-top:6px"><b>${esc(p.perfil)}</b>: ${p.barras_comerciais} barra(s)${p.otimo ? ' — ótimo' : ` — limite inferior ${p.limite_inferior}`}</div>
        <table class="tab"><tbody>${p.plano.map(pl => `<tr><td class="n">${pl.n} ×</td><td>${pl.pecas.map(c => `<b>${esc(c.marca)}</b> ${fmt(c.L * 1000, 0)}`).join(' + ')}</td>
          <td class="n" style="color:${pl.sobra * 1000 >= num(LMO.sobra) ? 'var(--ok)' : 'var(--suave)'}">sobra ${fmt(pl.sobra * 1000, 0)}</td></tr>`).join('')}</tbody></table>`).join('')}
        <div class="dica">Corte de ${fmt(r.corte_mm, 1)} mm por peça. Em verde, sobras aproveitáveis (≥ ${esc(LMO.sobra)} mm).</div></details>`;
      h += `<div class="botoes" style="margin-top:6px"><button class="btn" id="lm-csv">CSV das marcas</button><button class="btn" id="lm-csvp">CSV do plano de corte</button><button class="btn" id="lm-txt">Baixar texto</button></div>
        <div class="dica" style="margin-top:4px">Comprimento ${({eixo: 'entre nós (eixos)', topo: 'até a face do banzo, com a folga', sobreposta: 'até a face oposta do banzo'})[r.encaixe || 'eixo']}. Corte das pontas em graus com o eixo da peça (ponta soldada sobre o banzo: paralela a ele). Peças espelhadas têm a mesma marca.</div>`;
      $('#lm-res').innerHTML = h;
      const nome = (estado.ARQ || 'modelo').replace(/\.json$/, '').split('/').pop();
      $('#lm-csv').onclick = () => baixar(nome + '_lista_material.csv', '\ufeff' + ult.csv, 'text/csv');
      $('#lm-csvp').onclick = () => baixar(nome + '_plano_de_corte.csv', '\ufeff' + ult.csv_plano, 'text/csv');
      $('#lm-txt').onclick = () => baixar(nome + '_lista_material.txt', ult.texto);
      document.querySelectorAll('#lm-marcas tr[data-b], #lm-conj tr[data-b]').forEach(tr => tr.onclick = () => { fecharModal(); localizar('b' + tr.dataset.b); });
      return false;
    };
    modal('Lista de material', corpo, calc, 'Calcular');
    $('#modal .caixa').classList.add('larga');
    await calc();
  }

  async function exportarDxf() {
    const M = estado.M, RES = estado.RES;
    if (!M || !M.barras.length) return status('Modelo vazio', 'erro');
    const corpo = `<div class="form"><label>Unidade<select id="dx-esc"><option value="1000">mm</option><option value="1">m</option></select></label>
      <label>Camadas<select id="dx-por"><option value="perfil">uma por perfil</option><option value="camada">camadas do CalcMetal</option></select></label>
      <label>Vista<select id="dx-vista"><option value="auto">automática (plano XZ → 2D)</option><option value="3d">3D</option><option value="xz">frontal XZ</option></select></label>
      <label style="flex-direction:row;align-items:center;gap:4px"><input type="checkbox" id="dx-txt" checked> textos dos perfis</label>
      <label style="flex-direction:row;align-items:center;gap:4px"><input type="checkbox" id="dx-nos"> números dos nós</label>
      <label style="flex-direction:row;align-items:center;gap:4px"><input type="checkbox" id="dx-tx" ${RES && RES.ok ? 'checked' : 'disabled'}> cor pela taxa (último cálculo)</label></div>`;
    modal('Exportar DXF', corpo, async () => {
      const r = await api('/api/dxf', {modelo: M, opcoes: {escala: num($('#dx-esc').value), por: $('#dx-por').value, vista: $('#dx-vista').value,
        textos: $('#dx-txt').checked, nos: $('#dx-nos').checked, taxas: $('#dx-tx').checked}});
      if (r.ok === false) throw new Error(r.erro);
      const nome = (estado.ARQ || 'modelo').replace(/\.json$/, '').split('/').pop();
      baixar(nome + '.dxf', r.dxf, 'application/dxf');
      status(r.aviso ? 'DXF exportado. ' + r.aviso : 'DXF exportado.');
    }, 'Exportar');
  }

  async function recarregarMotor() {
    const r = await api('/api/recarregar', {});
    if (r.ok === false) throw new Error(r.erro);
    status('Motor de cálculo recarregado (arquivos .py). Recalcule o modelo.');
    carregarPerfis();
  }

  export function initFerramentas() {
    Object.assign(estado.ACOES_EXTRA, {
      'ligacoes': ligacoes, 'ligacoes-soldadas': ligacoesSoldadas, 'apoios-emendas': apoiosEmendas, 'lista-material': listaMaterial, 'dxf': exportarDxf, 'recarregar': recarregarMotor});
  }
