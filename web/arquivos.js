// CalcMetal - menu Arquivo: abrir, salvar, salvar como, importar (Excel, DXF, IFC, LSF, JSON) e exportar.
// Na janela propria usa as caixas do Windows (servidor: /api/arquivo/*); no navegador, o dialogo da interface.
import { estado, $, $$, esc, fmt, modal, fecharModal, status, api, confirmar, avisar, baixar, marcarSujo, mesclarModeloNoAtual, normPerfil } from './estado.js';
import { carregarModelo, renderTudo, renderSelecao, alterado, ajustar, desenhar, calcular } from './app.js';
import { CAD, salvarEstado, atualizarSelecao } from './cad.js';
import { abrirStudioPranchas } from './pranchas.js';
import { abrirRelatorioJanela, baixarRelatorioHTML } from './relatorio.js';

let sugestao = '';                                       // nome sugerido ao salvar um modelo importado
const base = () => ((estado.ARQ || sugestao || 'meu_modelo').split('/').pop().replace(/\.json$/i, '') || 'meu_modelo');
export async function podeDescartar() {
  return !estado.SUJO || !estado.M || !(estado.M.nos.length + estado.M.barras.length) || await confirmar('O modelo atual tem alterações não salvas.\nContinuar sem salvar?');
}
function aberto(m, arq, msg, marca) { carregarModelo(m, arq, false, marca); marcarSujo(!arq); if (arq) sugestao = ''; status(msg); }
export const paraB64 = buf => { const b = new Uint8Array(buf); let s = ''; for (let i = 0; i < b.length; i += 32768) s += String.fromCharCode(...b.subarray(i, i + 32768)); return btoa(s); };
function baixarB64(nome, b64, tipo) {
  const bin = atob(b64), a = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) a[i] = bin.charCodeAt(i);
  baixar(nome, a, tipo);
}
const extensao = n => (String(n).toLowerCase().match(/\.([a-z0-9]+)$/) || [])[1] || '';
function escolherArquivo(aceita) {
  return new Promise(res => { const i = document.createElement('input'); i.type = 'file'; i.accept = aceita; i.onchange = () => res(i.files[0] || null); i.oncancel = () => res(null); i.click(); });
}

// ============================================================ abrir
export async function acaoAbrir() {
  const r = await api('/api/arquivos'), d = r.datas || {};
  const l = [...r.arquivos].sort((a, b) => (d[b] || 0) - (d[a] || 0));
  modal('Abrir modelo', `<div class="campo-linha" style="margin-bottom:6px"><input id="abrir-filtro" placeholder="procurar na pasta exemplos" autocomplete="off"><button type="button" class="btn" id="abrir-pc">Procurar no computador…</button></div>
    <div class="lista-arq">${l.map(a => `<button data-a="${esc(a)}">${esc(a)}<span class="dt">${d[a] ? new Date(d[a] * 1000).toLocaleString('pt-BR', {dateStyle: 'short', timeStyle: 'short'}) : ''}</span></button>`).join('') || '<div class="dica" style="padding:8px">Nenhum modelo em exemplos/</div>'}</div>`);
  $('#abrir-filtro').oninput = e => { const q = e.target.value.toLowerCase(); $$('#modal-corpo [data-a]').forEach(b => { b.style.display = b.dataset.a.toLowerCase().includes(q) ? '' : 'none'; }); };
  $$('#modal-corpo [data-a]').forEach(b => b.onclick = () => rodar(async () => {
    if (!await podeDescartar()) return;
    const m = await api('/api/modelo?arq=' + encodeURIComponent(b.dataset.a)); fecharModal(); aberto(m.modelo, b.dataset.a, 'Aberto: ' + b.dataset.a, m.marca);
  }));
  $('#abrir-pc').onclick = () => rodar(async () => {
    if (!await podeDescartar()) return;
    const w = r.janela ? await api('/api/arquivo/abrir', {}) : {sem_janela: true};
    if (w.cancelado) return;
    if (w.modelo) { fecharModal(); return aberto(w.modelo, w.arq, 'Aberto: ' + w.arq, w.marca); }
    const f = await escolherArquivo('.json'); if (f) { fecharModal(); await abrirJsonDe(f); }
  });
}
async function abrirJsonDe(f) {
  let m; try { m = JSON.parse((await f.text()).replace(/^\uFEFF/, '')); } catch { throw new Error('O arquivo não é um JSON válido.'); }
  if (!m || !Array.isArray(m.nos) || !Array.isArray(m.barras)) throw new Error('O arquivo não é um modelo do CalcMetal.');
  sugestao = f.name; aberto(m, null, `Aberto: ${f.name}. Use Salvar para escolher onde gravar.`);
}
const rodar = fn => fn().catch(e => { status(e.message.split('\n')[0], 'erro'); avisar(e.message); });

// ============================================================ salvar
export async function acaoSalvar() {
  if (!estado.M) return;
  if (!estado.ARQ) return acaoSalvarComo();
  const r = await gravar(estado.ARQ).catch(e => {
    if (/nao liberada/i.test(e.message)) return null; throw e;     // programa reaberto: escolhe o arquivo de novo
  });
  if (!r) return acaoSalvarComo();
  if (r.arq) salvo(r);
}
// grava em arq; se outro programa alterou o arquivo desde que foi aberto, pergunta antes. {} = o usuario desistiu
async function gravar(arq) {
  const c = {arq, modelo: estado.M, marca: arq === estado.ARQ ? estado.MARCA : null};
  const r = await api('/api/salvar', c);
  if (!r.mudou) return r;
  const em = new Date(r.em * 1000).toLocaleString('pt-BR', {dateStyle: 'short', timeStyle: 'short'});
  if (!await confirmar(`O arquivo foi alterado fora desta janela em ${em}:\n${arq}\n\nSalvar por cima apaga essas alterações. Para manter as duas versões, cancele e use Salvar como.\n\nSalvar por cima?`)) {
    status('Não salvo: o arquivo foi alterado fora desta janela.', 'erro'); return {};
  }
  return api('/api/salvar', {...c, forcar: true});
}
function salvo({arq, marca}) { estado.ARQ = arq; estado.MARCA = marca || null; sugestao = ''; marcarSujo(false); status('Salvo: ' + arq); }
export async function acaoSalvarComo() {
  if (!estado.M) return;
  const w = await api('/api/arquivo/salvar_como', {nome: base() + '.json', modelo: estado.M});
  if (w.arq) return salvo(w);
  if (w.cancelado) return status('Salvar como: cancelado.');
  const existe = new Set((await api('/api/arquivos')).arquivos.map(a => a.toLowerCase()));
  const sug = estado.ARQ && !/^([a-z]:|\/)/i.test(estado.ARQ) ? estado.ARQ : base() + '.json';
  modal('Salvar como', `<label class="dica" for="salvar-nome">Nome do arquivo na pasta exemplos (use / para criar subpasta)</label>
    <div class="campo-linha" style="margin:4px 0 10px"><input id="salvar-nome" value="${esc(sug)}" autocomplete="off"></div>
    <button type="button" class="btn" id="salvar-baixar">Baixar uma cópia para outra pasta</button>`, async () => {
    let n = $('#salvar-nome').value.trim().replace(/\\/g, '/'); if (!n) return false; if (!/\.json$/i.test(n)) n += '.json';
    if (existe.has(n.toLowerCase()) && n !== estado.ARQ && !await confirmar(`${n} já existe. Substituir?`)) return false;
    const r = await gravar(n); if (!r.arq) return false;
    salvo(r);
  }, 'Salvar');
  $('#salvar-baixar').onclick = () => { baixar($('#salvar-nome').value.trim().split('/').pop().replace(/(\.json)?$/i, '.json'), JSON.stringify(estado.M, null, 1), 'application/json'); status('Cópia baixada. O modelo aberto continua o mesmo.'); };
}

// ============================================================ importar
const cartoes = l => `<div class="fmt-lista">${l.map(([k, ext, t, d]) => `<button type="button" data-fmt="${k}"><span class="ext">${ext}</span><b>${t}</b><span class="dica">${d}</span></button>`).join('')}</div>`;
export function acaoImportar() {
  modal('Importar', cartoes([
    ['xlsx', 'XLSX', 'Planilha Excel', 'Nós, barras e cargas. Atualiza o modelo atual ou cria um novo.'],
    ['dxf', 'DXF', 'Desenho do AutoCAD', 'Cada linha vira uma barra; você escolhe o perfil por camada.'],
    ['ifc', 'IFC', 'Modelo BIM (Revit e outros)', 'Vigas, pilares e barras do arquivo IFC.'],
    ['lsf', 'LSF', 'Projeto do mCalcLSF', 'Pelos recentes do mCalcLSF ou pelo caminho do arquivo.'],
    ['json', 'JSON', 'Modelo do CalcMetal', 'Arquivo .json de outra pasta ou de outro computador.']]) +
    '<p class="dica" style="margin:8px 0 0">Também dá para arrastar o arquivo para dentro da janela.</p>', null);
  $$('#modal-corpo [data-fmt]').forEach(b => b.onclick = () => rodar(async () => {
    const k = b.dataset.fmt;
    if (k === 'lsf') return importarLsf();
    if (k === 'ifc') { fecharModal(); return estado.ACOES_EXTRA.ifc?.(); }
    const f = await escolherArquivo('.' + k); if (f) await importarArquivo(f);
  }));
}
export async function importarArquivo(f) {
  const k = extensao(f.name);
  if (k === 'json') { if (!await podeDescartar()) return; fecharModal(); return abrirJsonDe(f); }
  if (k === 'xlsx') return importarPlanilha(f);
  if (k === 'dxf') return importarDxf(f);
  if (k === 'ifc') {
    if (!await podeDescartar()) return; status('Lendo IFC…');
    const r = await api('/api/bim/importar_ifc', {ifc_b64: paraB64(await f.arrayBuffer())});
    if (!r.modelo) throw new Error((r.avisos || ['Falha ao ler o IFC']).join('\n'));
    fecharModal(); sugestao = f.name.replace(/\.ifc$/i, ''); return aberto(r.modelo, null, `IFC importado: ${r.resumo.barras} barras. ${(r.avisos || []).join(' ')}`);
  }
  if (k === 'dwg') throw new Error('O CalcMetal não lê DWG. No AutoCAD, use Salvar como e escolha DXF.');
  if (k === 'xls') throw new Error('Formato .xls antigo. No Excel, salve como .xlsx.');
  if (k === 'lsf') throw new Error('Para .lsf, use Arquivo > Importar > Projeto do mCalcLSF.');
  throw new Error(`Não sei importar o arquivo ${f.name}. Use .json, .xlsx, .dxf ou .ifc.`);
}
async function importarPlanilha(f) {
  const b64 = paraB64(await f.arrayBuffer()), tem = !!(estado.M && estado.M.nos.length);
  modal('Importar planilha Excel', `<p style="margin:0 0 8px"><b>${esc(f.name)}</b></p>
    <label style="display:block;margin-bottom:6px"><input type="radio" name="pl-modo" value="atualizar" ${tem ? 'checked' : 'disabled'}> Atualizar o modelo atual <span class="dica">(mantém vento, painéis, eixos e combinações; Ctrl+Z desfaz)</span></label>
    <label style="display:block"><input type="radio" name="pl-modo" value="novo" ${tem ? '' : 'checked'}> Abrir como modelo novo</label>
    <p class="dica">Barra ou nó que não estiver na planilha sai do modelo. Os resultados da planilha não são lidos.</p>`, async () => {
    const novo = $('[name=pl-modo]:checked').value === 'novo';
    if (novo && !await podeDescartar()) return false;
    const r = await api('/api/importar/planilha', {arquivo_b64: b64, base: novo ? null : estado.M});
    const msg = `Planilha importada: ${r.resumo.nos} nós, ${r.resumo.barras} barras e ${r.resumo.cargas} cargas. ${r.avisos.join(' ')}`;
    if (novo) { sugestao = f.name.replace(/\.xlsx$/i, ''); aberto(r.modelo, null, msg); }
    else { const arq = estado.ARQ; salvarEstado(); carregarModelo(r.modelo, arq, true); if (r.modelo.lajes_mistas) alterado(); marcarSujo(true); status(msg); }
    if (r.avisos.length) avisar(r.avisos.join('\n'));
  }, 'Importar');
}
async function importarDxf(f) {
  status('Lendo DXF…');
  const b64 = paraB64(await f.arrayBuffer()), perfisM = [...new Set((estado.M?.barras || []).map(b => b.secao))];
  const r = await api('/api/importar/dxf_camadas', {arquivo_b64: b64, perfis: perfisM}); status('');
  const pf = CAD.perfilPadrao(), tem = !!(estado.M && estado.M.nos.length), ig = Object.entries(r.ignorados);
  const UNS = [[0.001, 'mm'], [0.01, 'cm'], [1, 'm'], [0.0254, 'polegada'], [0.3048, 'pé']];
  modal('Importar DXF', `<p style="margin:0 0 8px"><b>${esc(f.name)}</b> <span class="dica" id="dxf-tam"></span></p>
    <div class="form"><label>Unidade do desenho<select id="dxf-un">${UNS.map(([v, n]) => `<option value="${v}" ${Math.abs(v - r.unidade) < 1e-9 ? 'selected' : ''}>${n}</option>`).join('')}</select></label>
      <label>O desenho é<select id="dxf-vista">${r.plano ? '<option value="xz">vista frontal (Y do desenho = altura)</option><option value="xy">planta</option>' : '<option value="3d">3D (como está)</option>'}</select></label>
      <label>Apoio nos nós mais baixos<select id="dxf-apoio"><option value="">nenhum</option><option value="articulado">articulado</option><option value="engaste">engaste</option></select></label>
      <label>Destino<select id="dxf-dest">${tem ? '<option value="atual">inserir no modelo atual</option>' : ''}<option value="novo">modelo novo</option></select></label></div>
    <h4 style="margin:10px 0 0">Camadas</h4>
    <div class="dxf-cam">${r.camadas.map((c, i) => `<input type="checkbox" data-c="${i}" checked aria-label="usar a camada ${esc(c.nome)}"><span>${esc(c.nome)}</span><span class="n">${c.n} linha${c.n > 1 ? 's' : ''}</span><input data-p="${i}" list="lista-perfis" value="${esc(c.perfil || pf)}" aria-label="perfil da camada ${esc(c.nome)}">`).join('')}</div>
    <label class="dica" style="display:flex;gap:5px;align-items:center"><input type="checkbox" id="dxf-div" checked> dividir a barra onde outra termina nela</label>
    ${ig.length ? `<p class="dica">Não importados: ${ig.map(([k, n]) => `${n} ${esc({ARC: 'arco', CIRCLE: 'círculo', SPLINE: 'spline', HATCH: 'hachura', SOLID: 'sólido', ELLIPSE: 'elipse'}[k] || k)}${n > 1 && ['ARC', 'CIRCLE', 'SPLINE', 'HATCH', 'SOLID', 'ELLIPSE'].includes(k) ? '(s)' : ''}`).join(', ')}.</p>` : ''}`, async () => {
    const cam = {}; r.camadas.forEach((c, i) => { if ($(`[data-c="${i}"]`).checked) cam[c.nome] = $(`[data-p="${i}"]`).value.trim(); });
    if (Object.values(cam).some(p => !p)) throw new Error('Escolha o perfil de cada camada marcada.');
    const novo = $('#dxf-dest').value === 'novo'; if (novo && !await podeDescartar()) return false;
    const mp = estado.M?.material_padrao, mat = mp && !(estado.CONCRETOS || {})[mp] ? mp : null;
    const x = await api('/api/importar/dxf', {arquivo_b64: b64, opcoes: {camadas: cam, escala: +$('#dxf-un').value, vista: $('#dxf-vista').value, apoio: $('#dxf-apoio').value, dividir: $('#dxf-div').checked, material: mat}});
    const msg = `DXF importado: ${x.resumo.barras} barras e ${x.resumo.nos} nós. ${x.avisos.join(' ')}`;
    if (novo) { sugestao = f.name.replace(/\.dxf$/i, ''); aberto(x.modelo, null, msg); return; }
    salvarEstado();
    const res = mesclarModeloNoAtual(estado.M, x.modelo, {incluirApoios: true, incluirCargas: false});
    CAD.selN.clear(); CAD.selB = new Set(res.barrasIds); $('#modo').value = 'modelo'; atualizarSelecao(); renderTudo(); alterado(false); ajustar(); desenhar(); status(msg + ' Ctrl+Z desfaz.');
  }, 'Importar');
  $('#modal .caixa').classList.add('larga');
  const tam = () => { const k = +$('#dxf-un').value; $('#dxf-tam').textContent = r.tamanho.filter((v, i) => i < 2 || !r.plano).map(v => fmt(v * k, 2)).join(' × ') + ' m'; };
  $('#dxf-un').onchange = tam; tam();
}
async function importarLsf() {
  const r = await api('/api/lsf_recentes');
  modal('Importar projeto do mCalcLSF (.lsf)', `<div class="dica">Recentes do mCalcLSF:</div>
    <div class="lista-arq">${r.arquivos.map(a => `<button data-a="${esc(a)}">${esc(a)}</button>`).join('') || '<div class="dica" style="padding:8px">nenhum</div>'}</div>
    <div class="campo-linha" style="margin-top:8px"><input id="imp-caminho" placeholder="ou cole o caminho completo do .lsf"></div>`, async () => {
    const c = $('#imp-caminho').value.trim(); if (!c || !await podeDescartar()) return false;
    const m = await api('/api/importar_lsf', {caminho: c});
    sugestao = c.split(/[\\/]/).pop().replace(/\.lsf$/i, ''); aberto(m.modelo, null, 'Projeto LSF importado.'); renderSelecao();
  }, 'Importar');
  $$('#modal-corpo [data-a]').forEach(b => b.onclick = () => { $('#imp-caminho').value = b.dataset.a; $('#modal-ok').click(); });
}

// ============================================================ exportar
export function acaoExportar() {
  if (!estado.M || !estado.M.barras.length) return status('O modelo ainda não tem barras para exportar.', 'erro');
  const calc = estado.RES && estado.RES.ok && !estado.DESATUALIZADO, falta = calc ? '' : ' Calcula o modelo antes.';
  modal('Exportar', cartoes([
    ['xlsx', 'XLSX', 'Planilha Excel', `Modelo editável${calc ? ', dimensionamento, esforços, reações e lista de material.' : '. Calcule antes para incluir os resultados.'}`],
    ['dxf', 'DXF', 'Desenho das barras', 'Linhas por perfil ou por camada, para AutoCAD e Revit.'],
    ['pranchas', 'PDF', 'Pranchas ABNT (PDF ou DXF)', 'Abre o estúdio de pranchas, com carimbo e escalas.'],
    ['rel-pdf', 'PDF', 'Relatório de cálculo', 'Abre a memória pronta para imprimir ou salvar em PDF.' + falta],
    ['rel-html', 'HTML', 'Relatório para enviar', 'Arquivo único, abre em qualquer navegador.' + falta],
    ['ifc', 'IFC', 'Modelo BIM', 'Vigas e pilares em 3D para Revit e outros.'],
    ['json', 'JSON', 'Cópia do modelo', 'Para backup ou para abrir em outro computador com CalcMetal.']]), null);
  $$('#modal-corpo [data-fmt]').forEach(b => b.onclick = () => rodar(() => exportar(b.dataset.fmt)));
}
async function exportar(k) {
  fecharModal();
  if (k === 'dxf') return estado.ACOES_EXTRA.dxf();
  if (k === 'pranchas') return abrirStudioPranchas();
  if (k === 'json') { baixar(base() + '.json', JSON.stringify(estado.M, null, 1), 'application/json'); return status('Cópia exportada: ' + base() + '.json'); }
  if (k.startsWith('rel')) {
    if (!(estado.RES && estado.RES.ok) || estado.DESATUALIZADO) await calcular();
    if (!(estado.RES && estado.RES.ok)) throw new Error('O cálculo não terminou. Corrija o modelo e tente de novo.');
    return k === 'rel-pdf' ? abrirRelatorioJanela(true) : baixarRelatorioHTML();
  }
  if (k === 'xlsx') {
    const r = await api('/api/exportar/planilha', {modelo: estado.M});
    baixarB64(base() + '.xlsx', r.xlsx_b64, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet');
    return status(`Planilha exportada${r.com_resultados ? ' com os resultados' : ' sem resultados: calcule e exporte de novo para incluí-los'}.`);
  }
  if (k === 'ifc') {
    status('Gerando IFC…'); const r = await api('/api/bim/exportar_ifc', {modelo: estado.M});
    baixarB64(base() + '.ifc', r.ifc_b64, 'application/x-step'); return status('IFC exportado.');
  }
}

export function initArquivos() {                         // arrastar arquivo para a janela
  const tem = e => [...(e.dataTransfer?.types || [])].includes('Files');
  addEventListener('dragover', e => { if (tem(e)) { e.preventDefault(); document.body.classList.add('soltando'); } });
  addEventListener('dragleave', e => { if (!e.relatedTarget) document.body.classList.remove('soltando'); });
  addEventListener('drop', e => { if (!tem(e)) return; e.preventDefault(); document.body.classList.remove('soltando'); const f = e.dataTransfer.files[0]; if (f) rodar(() => importarArquivo(f)); });
}
