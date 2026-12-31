import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const RAIZ = path.resolve(__dirname, '..');
const WEB = path.join(RAIZ, 'web');

import { UN, fmtS, fmtP, vUN } from '../web/unidades.js';
import {
  TIPOS_COMB, MODOS_COMB, chaveComb, tipoComb, temFator, autoDoModo,
  resumoComb, sugestoesComb, nomeCopiaComb, nomeNovoComb, exprComb,
} from '../web/combinacoes.js';
import {
  estado, normalizar, apoioVet, apoioNome, libNome, casos,
  validaBarra, validaCargaBarra, validaCargaNo, validaMovel,
  dependenciasBarra, atualizarQf, mesclarModeloNoAtual, normPerfil,
} from '../web/estado.js';
import { memoriaVentoHTML } from '../web/memoria_vento.js';
import { removerBarras } from '../web/cad.js';
import { lerVaos, vaosTexto, nomePadrao, eixosDosNos, validarFamilia, cantosEixos, planejarLancamento } from '../web/eixos.js';
import { cargasDaBarra, tirarCarga, tirarCargas, separarCarga, copiarCargas, semCargas } from '../web/cargas_barra.js';
import { lerMista, montarMista, aceitaMista, gruposDirecao, cadeias, faixas, aplicarLajes, removerLaje, pesoLaje } from '../web/laje_mista.js';
import { lerNos, travarNos, cartaoMecanismo } from '../web/travamentos.js';
import { itensDoCampo, filtrarPerfis } from '../web/seletor_perfil.js';
import { corBarra } from '../web/camadas.js';
import { extrairEsforcosLigacao } from '../web/ferramentas.js';
import { extrairEsforcosFundacao } from '../web/engenharia_avancada.js';

function coletarExports(src) {
  const ex = new Set();
  for (const m of src.matchAll(/\bexport\s+(?:async\s+)?function\s+([A-Za-z0-9_$]+)/g)) ex.add(m[1]);
  for (const m of src.matchAll(/\bexport\s+(?:const|let|var|class)\s+([A-Za-z0-9_$]+)/g)) ex.add(m[1]);
  for (const m of src.matchAll(/\bexport\s*\{([^}]+)\}/g)) {
    for (const part of m[1].split(',')) {
      const p = part.trim();
      if (!p) continue;
      const as = p.split(/\s+as\s+/);
      ex.add((as[1] || as[0]).trim());
    }
  }
  return ex;
}

test('ES Modules: todos os imports relativos existem nos modulos exportadores', () => {
  const arquivos = fs.readdirSync(WEB).filter(f => f.endsWith('.js'));
  const expPorArq = {};
  for (const f of arquivos) {
    expPorArq[f] = coletarExports(fs.readFileSync(path.join(WEB, f), 'utf8'));
  }
  for (const f of arquivos) {
    const src = fs.readFileSync(path.join(WEB, f), 'utf8');
    for (const m of src.matchAll(/\bimport\s*\{([\s\S]*?)\}\s*from\s*'\.\/([^']+\.js)'/g)) {
      const alvo = m[2];
      assert.ok(expPorArq[alvo], `${f} importa modulo inexistente ${alvo}`);
      for (const part of m[1].split(',')) {
        const clean = part.replace(/\/\/.*$/gm, '').trim();
        if (!clean) continue;
        const nome = clean.split(/\s+as\s+/)[0].trim();
        assert.ok(expPorArq[alvo].has(nome), `${f} importa "${nome}" que nao existe em ${alvo}`);
      }
    }
  }
});

test('unidades.js: conversao de kN/m para kgf/cm e formatadores', () => {
  UN.definir('kN', 'm');
  assert.equal(UN.f, 'kN');
  assert.equal(UN.l, 'm');
  assert.equal(fmtS(0.005), '0.00500');
  assert.equal(fmtP(2.5), '2.50');
  assert.equal(vUN(1.23456789), '1.23456789');

  UN.definir('kgf', 'cm');
  assert.equal(UN.l, 'cm');
  assert.ok(Math.abs(UN.L(1) - 100) < 1e-9);
  assert.ok(Math.abs(UN.iL(100) - 1) < 1e-9);
  assert.ok(Math.abs(UN.iF(UN.F(10)) - 10) < 1e-9);
  assert.ok(Math.abs(UN.iQ(UN.Q(-3.5)) + 3.5) < 1e-9);
  UN.definir('kN', 'm');
});

test('combinacoes.js: helpers puros de chaves, modos e expressoes', () => {
  assert.equal(TIPOS_COMB.length, 4);
  assert.equal(MODOS_COMB.length, 3);
  assert.equal(chaveComb({ SC: 1.5, PP: 1.25, V: 0, _tipo: 'ELU' }), '1.25*PP + 1.5*SC');
  assert.equal(tipoComb('C1', { _tipo: 'ELS_rara' }), 'ELS_rara');
  assert.equal(tipoComb('ELS-1', { PP: 1 }), 'ELS_rara');
  assert.equal(tipoComb('ELU-1', { PP: 1.25 }), 'ELU');
  assert.equal(temFator({ PP: 1.0, SC: 0 }), true);
  assert.equal(temFator({ _tipo: 'ELU' }), false);
  const auto = [
    { nome: 'ELU01', tipo: 'ELU', chave: '1.4*PP', fatores: { PP: 1.4 } },
    { nome: 'ELS01', tipo: 'ELS_rara', chave: '1*PP', fatores: { PP: 1 } },
  ];
  assert.deepEqual(autoDoModo('ELS', auto), [auto[1]]);
  assert.deepEqual(resumoComb('ELS', auto, new Set(), { MINHA: { PP: 1.4, _tipo: 'ELU' } }), { elu: 1, els: 1 });
  assert.equal(nomeCopiaComb('ELU01', { MINHA_ELU01: {} }), 'MINHA_ELU01_2');
  assert.equal(nomeNovoComb({ MINHA01: {} }), 'MINHA02');
  assert.equal(exprComb({ PP: 1.25, SC: 1.5, _tipo: 'ELU' }), '1.25·PP + 1.50·SC');
  const sugs = sugestoesComb(true, auto, new Set(['1*PP']), {}, new Set());
  assert.equal(sugs.length, 1);
  assert.equal(sugs[0].nome, 'ELS01');
});

test('estado.js: validadores, dependencias e carga trapezoidal (qf)', () => {
  const m = normalizar({
    nos: [{ id: 1, x: 0, y: 0, z: 0, apoio: 'engaste' }, { id: 2, x: 5, y: 0, z: 0 }],
    barras: [{ id: 10, ni: 1, nf: 2, secao: 'Ue 150 x 60 x 20 x 2' }],
    cargas_barras: [{ caso: 'SC', barra: [10], q: [0, 0, -2] }],
    cargas_nodais: [{ caso: 'SC', no: 2, Fz: -5 }],
    cargas_pontuais: [{ caso: 'SC', barra: 10, a: 2.5, F: [0, 0, -3] }],
    cargas_moveis: [{ nome: 'PR1', barras: [10], cargas: [{ d: 0, F: [0, 0, -10] }] }],
    vento: { barras: { parede_esq: [10], parede_dir: [] } },
    paineis: [{ id: 1, nome: 'T', nos: [1, 2, 3], receptoras: { barras: [10] }, cargas: [{ caso: 'V', valor: -1 }] }],
  });
  assert.equal(apoioNome([1, 1, 1, 1, 1, 1]), 'engaste');
  assert.deepEqual(apoioVet('articulado'), [1, 1, 1, 0, 0, 0]);
  assert.equal(libNome(null), 'nenhuma');
  assert.deepEqual(casos(m), ['PP', 'SC', 'V']);
  assert.equal(validaBarra({ ni: 1, nf: 2, secao: 'W 150x13' }, m), null);
  assert.match(validaBarra({ ni: 1, nf: 1, secao: 'W 150x13' }, m), /igual/);
  assert.match(validaBarra({ ni: 1, nf: 99, secao: 'W 150x13' }, m), /inexistente/);
  assert.equal(validaCargaBarra(m.cargas_barras[0], m), null);
  assert.equal(validaCargaNo(m.cargas_nodais[0], m), null);
  assert.equal(validaMovel(m.cargas_moveis[0], m), null);
  assert.deepEqual(dependenciasBarra(10, m), { cb: 1, cp: 1, cm: 1, vt: 1, pn: 1, total: 5 });

  // carga trapezoidal qf
  const cb = { caso: 'SC', barra: 10, q: [0, 0, -2] };
  atualizarQf(cb, 2, '-5');
  assert.deepEqual(cb.qf, [0, 0, -5]);
  atualizarQf(cb, 2, '-2');   // igual a q -> remove qf
  assert.equal('qf' in cb, false);
  atualizarQf(cb, 2, '-6');
  assert.deepEqual(cb.qf, [0, 0, -6]);
  atualizarQf(cb, 2, '');     // limpo -> volta para q -> remove qf
  assert.equal('qf' in cb, false);
});

test('cad.js: removerBarras limpa cargas, vento, gussets e paineis sem orfaos perdidos', () => {
  const m = normalizar({
    nos: [
      { id: 1, x: 0, y: 0, z: 0, apoio: 'engaste' },
      { id: 2, x: 4, y: 0, z: 0 },
      { id: 3, x: 8, y: 0, z: 0 },
    ],
    barras: [
      { id: 10, ni: 1, nf: 2, secao: 'W 150x13' },
      { id: 11, ni: 2, nf: 3, secao: 'W 150x13' },
    ],
    cargas_barras: [{ caso: 'SC', barra: [10, 11], q: [0, 0, -2] }],
    cargas_pontuais: [{ caso: 'SC', barra: 11, a: 1, F: [0, 0, -4] }],
    cargas_moveis: [{ nome: 'PR1', barras: [10, 11], cargas: [{ d: 0, F: [0, 0, -5] }] }],
    vento: { barras: { parede_esq: [10], telhado_esq: [11] } },
    detalhamento: { gussets: [1, 2, 3] },
    paineis: [{ id: 1, nos: [1, 2, 3], receptoras: { barras: [10, 11] }, cargas: [] }],
  });
  removerBarras(new Set([11]), new Set(), m);
  assert.deepEqual(m.barras.map(b => b.id), [10]);
  assert.deepEqual(m.nos.map(n => n.id), [1, 2]);          // no 3 era orfao sem apoio/carga
  assert.equal(m.cargas_barras[0].barra, 10);
  assert.equal(m.cargas_pontuais.length, 0);
  assert.equal(m.cargas_moveis.length, 0);
  assert.deepEqual(m.vento.barras.telhado_esq, []);
  assert.deepEqual(m.detalhamento.gussets, [1, 2]);
  assert.equal(m.paineis.length, 0);                        // painel ficou com < 3 nos
});

test('memoria_vento.js: trata fallback quando entrada ausente', () => {
  const html = memoriaVentoHTML({});
  assert.match(html, /class="mv"/);
  assert.match(html, /Memória ilustrada indisponível/);
});

test('index.html e app.css: contratos de ES Module, acessibilidade e responsividade', () => {
  const html = fs.readFileSync(path.join(WEB, 'index.html'), 'utf8');
  const css = fs.readFileSync(path.join(WEB, 'app.css'), 'utf8');
  assert.match(html, /<script type="module" src="main\.js"><\/script>/);
  assert.doesNotMatch(html, /<script src="app\.js">/);
  assert.match(html, /id="modal" role="dialog" aria-modal="true" aria-labelledby="modal-titulo"/);
  assert.match(html, /id="sub-erro-barras"/);
  assert.match(html, /class="lbl-setas"/);
  assert.match(css, /touch-action:\s*none/);
  assert.doesNotMatch(css, /label\[title\^="Desenhar"\]/);
  assert.match(css, /@media\s*\(max-width:\s*1180px\)/);
  assert.match(css, /\.nao-salvo/);
  assert.match(css, /\.erro-sub/);
  assert.match(css, /\.tab-mais/);
});

test('Revit UI: menus possuem button filho e abas do Ribbon possuem paineis correspondentes', () => {
  const html = fs.readFileSync(path.join(WEB, 'index.html'), 'utf8');
  const appJs = fs.readFileSync(path.join(WEB, 'app.js'), 'utf8');
  const mainJs = fs.readFileSync(path.join(WEB, 'main.js'), 'utf8');

  // Nao deve exigir classe .btn dentro de .menu
  assert.doesNotMatch(appJs, /querySelector\(':scope > \.btn'\)/);
  // initRevitUI deve ser inicializado antes de await iniciar() para nao depender da carga assincrona
  assert.ok(mainJs.indexOf('initRevitUI()') < mainJs.indexOf('await iniciar()'));

  // Cada .menu deve conter um <button direto
  const menus = [...html.matchAll(/<div class="menu[^"]*">([\s\S]*?)<div class="menu-itens"/g)];
  assert.ok(menus.length >= 1);
  for (const m of menus) {
    assert.match(m[1], /<button\b/);
  }

  // Cada data-ribbon-tab deve ter um data-ribbon-pane correspondente
  const tabs = [...html.matchAll(/data-ribbon-tab="([^"]+)"/g)].map(m => m[1]);
  const panes = new Set([...html.matchAll(/data-ribbon-pane="([^"]+)"/g)].map(m => m[1]));
  assert.ok(tabs.length >= 4);
  for (const t of tabs) {
    assert.ok(panes.has(t), `Aba do Ribbon "${t}" sem painel data-ribbon-pane correspondente`);
  }

  // IDs obrigatorios usados por ligar() e revit_ui.js
  for (const id of ['ribbon-toggle', 'abas-vistas', 'arvore-projeto', 'qat-undo', 'qat-redo', 'rv-sel-count', 'cmd-toggle', 'barra-vista', 'barra-cargas', 'exibir-btn', 'exibir-menu', 'viewcube', 'cmd-palette', 'qat-theme', 'qat-cmdk', 'cd-toggle', 'cd-qz', 'rb-fundacoes', 'rb-lajes', 'rb-ifc', 'rb-revisoes', 'rb-nesting']) {
    assert.ok(html.includes(`id="${id}"`), `ID obrigatorio ausente no HTML: ${id}`);
  }
});

test('Suite desktop avancada: Dark CAD, ViewCube, Docking, Ctrl+K e Engenharia Avancada', () => {
  const html = fs.readFileSync(path.join(WEB, 'index.html'), 'utf8');
  const css = fs.readFileSync(path.join(WEB, 'app.css'), 'utf8');
  const mainJs = fs.readFileSync(path.join(WEB, 'main.js'), 'utf8');
  const rvJs = fs.readFileSync(path.join(WEB, 'revit_ui.js'), 'utf8');

  assert.match(css, /:root\[data-theme="dark"\]/);
  assert.match(css, /#viewcube/);
  assert.match(css, /\.flutuante/);
  assert.match(css, /#cmd-palette/);
  assert.match(html, /data-dock-float="esquerda"/);
  assert.match(html, /data-dock-popout="direita"/);
  assert.match(mainJs, /initEngenhariaAvancada/);
  assert.match(rvJs, /BroadcastChannel\('calcmetal-dock'\)/);
});

test('Multi-material, PAINEL, correcao de barra e Assistente de Cargas / Combinacoes', () => {
  const html = fs.readFileSync(path.join(WEB, 'index.html'), 'utf8');
  const cadJs = fs.readFileSync(path.join(WEB, 'cad.js'), 'utf8');
  const painJs = fs.readFileSync(path.join(WEB, 'paineis.js'), 'utf8');
  const appJs = fs.readFileSync(path.join(WEB, 'app.js'), 'utf8');
  const cgJs = fs.readFileSync(path.join(WEB, 'cargas_ui.js'), 'utf8');

  // barraConectada deve declarar const M = estado.M (corrige barras sem desenho)
  const bcMatch = /function barraConectada\([\s\S]*?\n\}/.exec(cadJs);
  assert.ok(bcMatch && /const M = estado\.M;/.test(bcMatch[0]), 'barraConectada sem const M = estado.M');
  assert.match(cadJs, /def\(\['PAINEL'/);
  assert.match(cadJs, /CAD\.iniciarBarraDisciplina/);

  // paineis.js deve importar seta e nao referenciar M global solto
  assert.match(painJs, /import\s*\{[^}]*\bseta\b[^}]*\}\s*from\s*'\.\/app\.js'/);
  assert.doesNotMatch(painJs, /for\s*\(const b of M\.barras\)/);

  // Datalists e ferramentas multi-material + Ribbon de cargas/combinacoes
  assert.ok(html.includes('id="lista-perfis-metalica"'));
  assert.ok(html.includes('id="lista-perfis-mista"'));
  assert.ok(html.includes('data-lancar-disc="concreto-viga"'));
  assert.ok(html.includes('id="rb-carga-dist"'));
  assert.ok(html.includes('id="rb-combinacoes"'));

  // Construtor de secao de concreto + isolamento de materiais no painel Propriedades
  assert.match(appJs, /export function parseSecaoConcreto/);
  assert.match(appJs, /id="sb-conc-tipo"/);
  assert.match(cgJs, /export const ROTULOS_CAT/);
  assert.match(cgJs, /export function abrirAssistenteCargas/);
});

test('cad.js: removerBarras limpa dimensionamento obsoleto para barra nova nao herdar taxa antiga', () => {
  const m = normalizar({
    nos: [{ id: 1, x: 0, y: 0, z: 0 }, { id: 2, x: 4, y: 0, z: 0 }, { id: 3, x: 8, y: 0, z: 0 }],
    barras: [{ id: 1, ni: 1, nf: 2, secao: 'CONC 200x500' }, { id: 2, ni: 2, nf: 3, secao: 'CONC 200x500' }],
  });
  estado.M = m;
  estado.RES = { ok: true, dim: { 1: { razao: 0.55 }, 2: { razao: 0.40 } } };
  estado.DIAG = { barras: { 1: { My: [1, 2] }, 2: { My: [3, 4] } } };
  removerBarras(new Set([1]), new Set(), m);
  assert.equal(estado.RES.dim[1], undefined);
  assert.equal(estado.DIAG.barras[1], undefined);
  assert.equal(estado.RES.dim[2].razao, 0.40);
  // Ao apagar a ultima barra, zera RES e DIAG completamente
  removerBarras(new Set([2]), new Set(), m);
  assert.equal(estado.RES, null);
  assert.equal(estado.DIAG, null);
});

test('estado.js: mesclarModeloNoAtual insere trelica no projeto atual sem duplicar nos nem trocar material', () => {
  const atual = normalizar({
    material_padrao: 'C25',
    nos: [
      { id: 1, x: 0, y: 0, z: 0, apoio: 'engaste' },
      { id: 2, x: 12, y: 0, z: 0, apoio: 'engaste' },
      { id: 3, x: 0, y: 0, z: 3.5 },
      { id: 4, x: 12, y: 0, z: 3.5 },
    ],
    barras: [
      { id: 1, ni: 1, nf: 3, secao: 'CONC 250x400', material: 'C25' },
      { id: 2, ni: 2, nf: 4, secao: 'CONC 250x400', material: 'C25' },
    ],
    acoes: { PP: { natureza: 'permanente', categoria: 'moldada_local' } },
  });
  const trelica = normalizar({
    material_padrao: 'ZAR-250',
    nos: [
      { id: 1, x: 0, y: 0, z: 0, apoio: [1, 1, 1, 1, 0, 0] },
      { id: 2, x: 12, y: 0, z: 0, apoio: [0, 1, 1, 0, 0, 0] },
      { id: 3, x: 6, y: 0, z: 1.5 },
    ],
    barras: [
      { id: 1, ni: 1, nf: 2, secao: 'Ue 100 x 50 x 17 x 2' },
      { id: 2, ni: 1, nf: 3, secao: 'Ue 100 x 50 x 17 x 2' },
      { id: 3, ni: 3, nf: 2, secao: 'Ue 100 x 50 x 17 x 2' },
    ],
    cargas_barras: [{ caso: 'SC', barra: [2, 3], q: [0, 0, -1.25] }],
    acoes: {
      PP: { natureza: 'permanente', categoria: 'metalica' },
      SC: { natureza: 'variavel', categoria: 'cobertura' },
    },
  });

  const res = mesclarModeloNoAtual(atual, trelica, {
    origem: [0, 0, 3.5],
    direcao: 'X',
    incluirApoios: false,
    incluirCargas: true,
  });

  assert.deepEqual(res.nosReusados, [3, 4]);
  assert.deepEqual(res.nosIds, [5]);
  assert.equal(atual.nos.length, 5);
  assert.equal(atual.nos.find(n => n.id === 3).apoio, undefined);
  assert.equal(atual.nos.find(n => n.id === 5).z, 5.0);
  assert.deepEqual(res.barrasIds, [3, 4, 5]);
  assert.equal(atual.barras.length, 5);
  assert.equal(atual.barras[0].material, 'C25');
  assert.equal(atual.barras[2].material, 'ZAR-250');
  assert.equal(atual.barras[2].ni, 3);
  assert.equal(atual.barras[2].nf, 4);
  assert.deepEqual(atual.cargas_barras[0].barra, [4, 5]);
  assert.equal(atual.acoes.PP.categoria, 'moldada_local'); // preserva acao existente
  assert.equal(atual.acoes.SC.categoria, 'cobertura');

  // Direcao Y rotaciona coordenadas, apoios e cargas horizontais
  const baseY = normalizar({ nos: [], barras: [] });
  const trelicaY = normalizar({
    material_padrao: 'ASTM A36',
    nos: [
      { id: 1, x: 0, y: 0, z: 0, apoio: [1, 1, 1, 1, 0, 0] },
      { id: 2, x: 6, y: 0, z: 0, apoio: [0, 1, 1, 0, 0, 0] },
    ],
    barras: [{ id: 1, ni: 1, nf: 2, secao: 'W 150x13' }],
    cargas_barras: [{ caso: 'V', barra: 1, q: [1, 0, 2] }],
  });
  mesclarModeloNoAtual(baseY, trelicaY, { origem: [2, 3, 4], direcao: 'Y', incluirApoios: true, incluirCargas: true });
  assert.deepEqual([baseY.nos[1].x, baseY.nos[1].y, baseY.nos[1].z], [2, 9, 4]);
  assert.deepEqual(baseY.nos[1].apoio, [1, 0, 1, 0, 0, 0]);
  assert.deepEqual(baseY.cargas_barras[0].q, [0, 1, 2]);

  // Contrato em web/app.js: acaoTrelica usa mesclarModeloNoAtual
  const appJs = fs.readFileSync(path.join(WEB, 'app.js'), 'utf8');
  assert.match(appJs, /mesclarModeloNoAtual\(estado\.M, r\.modelo/);
});

test('camadas.js: corBarra aplica imediatamente a cor da camada atribuida', () => {
  const m = normalizar({
    nos: [{ id: 1, x: 0, y: 0, z: 0 }, { id: 2, x: 4, y: 0, z: 0 }],
    barras: [
      { id: 1, ni: 1, nf: 2, secao: 'W 150x13', camada: 'Pilares' },
      { id: 2, ni: 1, nf: 2, secao: 'CONC 200x500' },
    ],
    camadas: [
      { nome: 'Geral', cor: '#475467', visivel: true, bloqueada: false },
      { nome: 'Pilares', cor: '#d64545', visivel: true, bloqueada: false },
    ],
    cor_por_camada: false,
  });
  estado.M = m;
  assert.equal(corBarra(m.barras[0], m, false), '#d64545');
  assert.equal(corBarra(m.barras[0], m, true), '#d64545');
  // Barra na camada Geral (cor padrao) mantem cor por perfil/disciplina quando cor_por_camada esta desligado
  assert.equal(corBarra(m.barras[1], m, true), 'hsl(214,14%,66%)');
  // Se o usuario alterar a cor da camada Geral, ela tambem passa a ser usada
  m.camadas[0].cor = '#0e9384';
  assert.equal(corBarra(m.barras[1], m, false), '#0e9384');
});

test('ferramentas.js e engenharia_avancada.js: importacao de esforcos para ligacao (2 barras) e fundacao (1 barra)', () => {
  const m = normalizar({
    nos: [
      { id: 1, x: 0, y: 0, z: 0, apoio: 'engaste' },
      { id: 2, x: 0, y: 0, z: 4 },
      { id: 3, x: 6, y: 0, z: 4 },
    ],
    barras: [
      { id: 1, ni: 1, nf: 2, secao: 'CONC 250x400' },
      { id: 2, ni: 2, nf: 3, secao: 'W 200x35.9' },
    ],
  });
  const res = {
    ok: true,
    reacoes_env: {
      1: [[-12, 'E1', 5, 'E2'], [0, '', 0, ''], [10, 'E1', 180, 'E2'], [-2, '', 4, ''], [-15, 'E1', 25, 'E2'], [0, '', 0, '']],
    },
    relatorio: {
      envoltoria: {
        1: { N: [-180, 'E1', 5, 'E2'], Vy: [0, '', 0, ''], Vz: [-12, 'E1', 5, 'E2'], My: [-15, '', 25, ''], Mz: [-2, '', 4, ''] },
        2: { N: [-8, 'E1', 35, 'E2'], Vy: [0, '', 0, ''], Vz: [-45, 'E1', 45, 'E2'], My: [-30, '', 30, ''], Mz: [0, '', 0, ''] },
      },
    },
  };

  // Ligacao: 2 barras ortogonais compartilhando o no 2 (90 graus)
  const lig = extrairEsforcosLigacao([1, 2], m, res);
  assert.equal(lig.no_comum, 2);
  assert.equal(lig.angulo_graus, 90);
  assert.equal(lig.barras.length, 2);
  assert.equal(lig.sugestao.Ft_kN, 35);
  assert.equal(lig.sugestao.Fv_kN, 45);
  assert.equal(lig.sugestao.N_comp_kN, 180);

  // Fundacao: pilar apoiado no no 1 usa reacao de apoio e dimensoes da secao de concreto
  const fp = extrairEsforcosFundacao(1, m, res);
  assert.equal(fp.fonte, 'apoio');
  assert.equal(fp.no, 1);
  assert.equal(fp.N_kN, 180);
  assert.equal(fp.ap_mm, 400);   // CONC 250x400 sem giro: h = 40 cm em X, como na analise
  assert.equal(fp.bp_mm, 250);

  // Fundacao: barra sem apoio direto usa envoltoria ELU da propria barra
  const fv = extrairEsforcosFundacao(2, m, res);
  assert.equal(fv.fonte, 'barra');
  assert.equal(fv.N_kN, 35);
});

test('servidor HTTP: serve ES modules com MIME correto e calcula modelo real', async () => {
  const py = fs.existsSync(path.resolve(RAIZ, '.venv', 'Scripts', 'python.exe'))
    ? path.resolve(RAIZ, '.venv', 'Scripts', 'python.exe')
    : 'python';
  const code = `
import sys
sys.path.insert(0, r'${RAIZ.replace(/\\/g, '\\\\')}')
import servidor
srv = servidor.Servidor(('127.0.0.1', 0), servidor.Manipulador)
print(srv.server_address[1], flush=True)
srv.serve_forever()
`;
  const proc = spawn(py, ['-c', code], { stdio: ['ignore', 'pipe', 'pipe'] });
  try {
    const porta = await new Promise((resolve, reject) => {
      let buf = '', err = '';
      const tm = setTimeout(() => reject(new Error('timeout servidor: ' + err)), 10000);
      proc.stdout.on('data', d => {
        buf += d.toString();
        const m = /(\d+)\r?\n/.exec(buf);
        if (m) { clearTimeout(tm); resolve(Number(m[1])); }
      });
      proc.stderr.on('data', d => { err += d.toString(); });
      proc.on('exit', c => { clearTimeout(tm); reject(new Error(`servidor saiu (${c}): ${err}`)); });
    });

    const base = `http://127.0.0.1:${porta}`;
    const rHtml = await fetch(base + '/');
    assert.equal(rHtml.status, 200);
    assert.match(await rHtml.text(), /src="main\.js"/);

    const rJs = await fetch(base + '/main.js');
    assert.equal(rJs.status, 200);
    assert.match(rJs.headers.get('content-type') || '', /javascript/);

    const rMod = await fetch(base + '/api/modelo?arq=portico_galpao.json');
    assert.equal(rMod.status, 200);
    const mod = await rMod.json();
    assert.ok(mod.modelo.barras.length > 0);

    const rCalc = await fetch(base + '/api/calcular', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ modelo: mod.modelo }),
    });
    const calc = await rCalc.json();
    assert.equal(calc.ok, true);
    assert.ok(calc.n_ok + calc.n_falha === mod.modelo.barras.length);
    if (calc.relatorio && calc.relatorio.vento_dados) {
      assert.match(memoriaVentoHTML(calc.relatorio.vento_dados), /NBR 6123/);
    }
  } finally {
    proc.kill();
  }
});

test('eixos.js: vaos, nomes, eixos pelos nos e validacao', () => {
  assert.deepEqual(lerVaos('4x5 3,5'), [5, 5, 5, 5, 3.5]);
  assert.deepEqual(lerVaos('2 x 6; 4.25'), [6, 6, 4.25]);
  assert.deepEqual(lerVaos('5, 5, 3'), [5, 5, 3]);
  assert.deepEqual(lerVaos(''), []);
  for (const ruim of ['abc', '0', '-3', '3x', '5,5,5', '500x1']) assert.throws(() => lerVaos(ruim), ruim);
  assert.equal(vaosTexto([0, 5, 10, 13.5]), '2x5 3,5');
  assert.deepEqual([0, 7, 8, 24].map(i => nomePadrao('y', i)), ['A', 'H', 'J', 'AA']);   // sem I e O, como nas pranchas
  assert.equal(nomePadrao('x', 9), '10');
  const e = eixosDosNos([{x: 5, y: 0, z: 0}, {x: 0, y: 0, z: 3}, {x: 5.0000001, y: 0, z: 3}]);
  assert.deepEqual(e.x, [{n: '1', p: 0}, {n: '2', p: 5}]);
  assert.equal(e.y.length, 1);
  assert.deepEqual(validarFamilia([{n: 'B', p: 6}, {n: 'A', p: 0}], 'Y').map(a => a.n), ['A', 'B']);
  assert.throws(() => validarFamilia([{n: 'A', p: 0}, {n: 'a', p: 3}], 'Y'), /repetidos/);
  assert.throws(() => validarFamilia([{n: 'A', p: 0}, {n: 'B', p: 0}], 'Y'), /mesma posição/);
  assert.throws(() => validarFamilia([{n: 'A', p: NaN}], 'Y'), /posição/);
  assert.equal(cantosEixos({eixos: e}).length, 8);
  assert.deepEqual(cantosEixos({}), []);
});

test('eixos.js: planejarLancamento conta pilares e vigas so do que foi escolhido', () => {
  const ex = {x: [0, 5, 10], y: [6, 0], z: [0, 3, 6]}, n = (l, t) => l.filter(p => p.tipo === t).length;
  const tudo = planejarLancamento(ex, {pilares: true, vigasX: true, vigasY: true});
  assert.deepEqual([n(tudo, 'pilar'), n(tudo, 'vigaX'), n(tudo, 'vigaY')], [12, 8, 6]);
  assert.ok(!tudo.some(p => p.tipo !== 'pilar' && p.pa[2] === 0));                 // sem viga no nivel mais baixo
  assert.equal(planejarLancamento(ex, {vigasX: true, base: true}).length, 12);
  assert.equal(planejarLancamento(ex, {}).length, 0);
  assert.equal(planejarLancamento({x: [0, 5], y: [], z: [0, 3]}, {pilares: true, vigasX: true, vigasY: true}).length, 3);   // portico plano
});

const _mCargas = () => ({peso_proprio: 'PP', acoes: {PP: {}, TELHA: {}, SC: {}}, cargas_nodais: [],
  cargas_barras: [{caso: 'TELHA', barra: [3, 4], q: [0, 0, -0.6]}, {caso: 'SC', barra: [3, 4], q: [0, 0, -1.25]}, {caso: 'SC', barra: 5, q: [0, 0, -9]}],
  cargas_pontuais: [{caso: 'SC', barra: 3, a: 4, F: [0, 0, -2]}]});
const _t = (m, b) => cargasDaBarra(m, b).map(x => `${x.c.caso}${(x.c.q || x.c.F)[2]}`).join(' ');

test('cargas_barra.js: excluir de uma barra mantem a carga nas outras', () => {
  const m = _mCargas();
  tirarCarga(m, 'dist', m.cargas_barras[0], [3]);
  assert.equal(_t(m, 3), 'SC-1.25 SC-2'); assert.equal(_t(m, 4), 'TELHA-0.6 SC-1.25');
  tirarCarga(m, 'dist', m.cargas_barras[0], [4]);
  assert.ok(!m.cargas_barras.some(c => c.caso === 'TELHA'));                     // sem barra nenhuma: a linha some
  assert.equal(tirarCargas(m, [3, 5], 'SC'), 3);
  assert.equal(_t(m, 3) + _t(m, 5), ''); assert.equal(_t(m, 4), 'SC-1.25');
});

test('cargas_barra.js: alterar o valor em uma barra nao muda as outras', () => {
  const m = _mCargas(), c = separarCarga(m, 'dist', m.cargas_barras[0], 3); c.q[2] = -1;
  assert.equal(_t(m, 3), 'TELHA-1 SC-1.25 SC-2'); assert.equal(_t(m, 4), 'TELHA-0.6 SC-1.25');
});

test('cargas_barra.js: copiar somando, substituindo, repetida e que nao cabe', () => {
  let m = _mCargas();
  assert.deepEqual(copiarCargas(m, 3, 5, ['TELHA']), {copiadas: 1, ignoradas: 0, naoCabem: 0});
  assert.equal(_t(m, 5), 'TELHA-0.6 SC-9');
  assert.equal(copiarCargas(m, 3, 5, ['TELHA']).ignoradas, 1);                    // clicar de novo nao duplica nem apaga
  assert.equal(_t(m, 5), 'TELHA-0.6 SC-9');
  m = _mCargas(); m.cargas_barras.push({caso: 'TELHA', barra: 5, q: [0, 0, -7]});
  copiarCargas(m, 3, 5, ['SC'], 'substituir');                                    // troca so o SC; TELHA do destino fica
  assert.equal(_t(m, 5), 'SC-1.25 TELHA-7 SC-2');
  m = _mCargas();
  const r = copiarCargas(m, 3, 5, ['TELHA', 'SC'], 'somar', () => 3);              // forca a 4 m numa barra de 3 m
  assert.deepEqual([r.copiadas, r.naoCabem], [2, 1]);
  assert.equal(copiarCargas(m, 3, 3, ['SC']).copiadas, 0);
  assert.equal(_t(m, 3), 'TELHA-0.6 SC-1.25 SC-2');                               // origem intacta
});

test('cargas_barra.js: exemplo so com a geometria', () => {
  const m = semCargas({..._mCargas(), vento: {V0: 35}});
  assert.equal(m.cargas_barras.length + m.cargas_pontuais.length, 0); assert.ok(!m.vento); assert.deepEqual(Object.keys(m.acoes), ['PP']);
});

test('seletor_perfil.js: filtro por pedacos e tipo de campo', () => {
  const it = ['W 150 x 13', 'W 200 x 15', 'WT 200 x 15', 'Ue 200 x 75 x 25 x 2.65', 'CONC 200x500', 'VMISTA W 250 x 32.7 + 120x1500'].map(nome => ({nome, chave: normPerfil(nome)}));
  assert.deepEqual(filtrarPerfis(it, 'w 200').map(i => i.nome), ['W 200 x 15', 'WT 200 x 15']);
  assert.equal(filtrarPerfis(it, '15 200 w').length, 2); assert.equal(filtrarPerfis(it, 'W 200 x 15')[0].nome, 'W 200 x 15');
  assert.equal(filtrarPerfis(it, 'ue 200x75 2,65').length, 1); assert.equal(filtrarPerfis(it, 'zzz').length, 0);
  assert.equal(itensDoCampo(it, 'lista-perfis-metalica').length, 4); assert.equal(itensDoCampo(it, 'lista-perfis-mista').length, 1);
});

// piso: vigas em X nos y = 0, 3, 6 e 10, vao 8 m; a de y = 3 dividida em duas barras
function piso() {
  const nos = [], barras = []; let n = 0, b = 0;
  const no = (x, y, z = 3) => { const e = nos.find(q => q.x === x && q.y === y && q.z === z); if (e) return e.id; nos.push({id: ++n, x, y, z}); return n; };
  const viga = (x0, y0, x1, y1, z = 3) => barras.push({id: ++b, ni: no(x0, y0, z), nf: no(x1, y1, z), secao: 'W 310 x 38.7'});
  viga(0, 0, 8, 0); viga(0, 3, 4, 3); viga(4, 3, 8, 3); viga(8, 6, 0, 6); viga(0, 10, 8, 10);
  return {nos, barras, cargas_barras: [{caso: 'CP', barra: 1, q: [0, 0, -1]}], peso_proprio: 'PP', acoes: {}};
}
const LJ = {id: 'L1', hf: 120, fck: 25, tipo: 'macica', borda: 0.2, cp: 1, sc: 3, barras: [1, 2, 3, 4, 5]};
const qDe = (m, id, caso) => m.cargas_barras.filter(c => c.laje && c.caso === caso && [].concat(c.barra).includes(id)).reduce((s, c) => s - c.q[2], 0);

test('laje mista: nome da secao ida e volta', () => {
  const o = lerMista('VMISTA W 310 x 38.7 + 150x2000 C30 hc75 par');
  assert.deepEqual(o, {perfil: 'W 310 x 38.7', hf: 150, bf: 2000, fck: 30, hc: 75, par: true});
  assert.equal(montarMista(o), 'VMISTA W 310 x 38.7 + 150x2000 C30 hc75 par');
  assert.ok(aceitaMista('W 250 x 32.7') && aceitaMista('IPE 240') && !aceitaMista('Ue 200 x 75 x 20 x 2.65') && !aceitaMista('CONC 200x500') && !aceitaMista('CA 200 x 75 x 20 x 2'));
});
test('laje mista: faixa, largura colaborante e borda', () => {
  const m = piso(), r = faixas(m, LJ);
  assert.equal(r.erro, undefined); const v = r.vigas;
  assert.ok(Math.abs(v.get(1).trib - 1.7) < 1e-9 && v.get(1).borda === 0.2);
  assert.ok(Math.abs(v.get(2).trib - 3) < 1e-9 && Math.abs(v.get(2).b1 + v.get(2).b2 - 2) < 1e-9);          // L/8 = 1 m por lado, viga inteira de 8 m
  assert.ok(Math.abs(v.get(4).trib - 3.5) < 1e-9 && v.get(4).borda === null);
  assert.deepEqual(cadeias(m, LJ.barras).filter(c => c.length > 1), [[2, 3]]);
});
test('laje mista: secoes, cargas e peso contado uma vez; idempotente', () => {
  const m = piso(); m.lajes_mistas = [JSON.parse(JSON.stringify(LJ))];
  assert.equal(aplicarLajes(m).mudou, true);
  const b2 = m.barras[1]; assert.equal(b2.secao, 'VMISTA W 310 x 38.7 + 120x2000 C25'); assert.equal(b2.mista.trib_m, 3);
  assert.ok(Math.abs(qDe(m, 2, 'CP') - 3) < 1e-6 && Math.abs(qDe(m, 2, 'SC') - 9) < 1e-6);
  const naSecao = 2 * 0.12 * 2500 * 9.80665e-3; assert.ok(Math.abs(naSecao + qDe(m, 2, 'PP') - 3 * pesoLaje(LJ)) < 1e-3);
  assert.equal(m.cargas_barras.filter(c => !c.laje).length, 1); assert.equal(m.acoes.SC.natureza, 'variavel');
  const j = JSON.stringify(m); assert.equal(aplicarLajes(m).mudou, false); assert.equal(JSON.stringify(m), j);
  m.nos.filter(n => n.y === 3).forEach(n => { n.y = 4; }); aplicarLajes(m);                                   // mover a viga refaz tudo
  assert.ok(Math.abs(qDe(m, 1, 'SC') - 3 * 2.2) < 1e-6 && Math.abs(qDe(m, 4, 'SC') - 3 * 3) < 1e-6);
  removerLaje(m, 'L1'); assert.ok(m.barras.every(b => b.secao === 'W 310 x 38.7' && !b.mista)); assert.equal(m.cargas_barras.length, 1);
});
test('laje mista: copia em outro nivel ganha laje igual; barra apagada sai; erros claros', () => {
  const m = piso(); m.lajes_mistas = [JSON.parse(JSON.stringify(LJ))]; aplicarLajes(m);
  const nn = m.nos.map(n => ({...n, id: n.id + 100, z: 6})), bb = m.barras.map(b => ({...JSON.parse(JSON.stringify(b)), id: b.id + 100, ni: b.ni + 100, nf: b.nf + 100}));
  m.nos.push(...nn); m.barras.push(...bb); aplicarLajes(m);
  assert.equal(m.lajes_mistas.length, 2); assert.deepEqual(m.lajes_mistas[1].barras, [101, 102, 103, 104, 105]); assert.equal(qDe(m, 102, 'SC'), 9);
  m.barras = m.barras.filter(b => b.id !== 105); aplicarLajes(m); assert.equal(m.lajes_mistas[1].barras.length, 4);
  assert.ok(m.cargas_barras.every(c => ![].concat(c.barra).includes(105)));
  const p = piso(); p.barras.push({id: 9, ni: 1, nf: p.barras[3].nf, secao: 'W 310 x 38.7'});
  assert.match(faixas(p, {...LJ, barras: [1, 9]}).erro, /paralelas/); assert.equal(gruposDirecao(p, [1, 2, 3, 4, 5, 9])[0].ids.length, 5);
  p.barras[0].secao = 'Ue 200 x 75 x 20 x 2.65'; assert.match(faixas(p, {...LJ, barras: [1]}).erro, /perfil I ou W/);
});
test('cargas da laje mista nao se apagam nem se copiam por barra', () => {
  const m = piso(); m.lajes_mistas = [JSON.parse(JSON.stringify(LJ))]; aplicarLajes(m); const n = m.cargas_barras.length;
  assert.equal(cargasDaBarra(m, 2).length, 0); assert.equal(tirarCargas(m, [2, 3]), 0); assert.equal(m.cargas_barras.length, n);
});

test('Travamentos: leitura dos nós, trava/solta e cartão da estrutura hipostática', () => {
  assert.deepEqual(lerNos('2, 4;6-8', [2, 4, 6, 7]), {nos: [2, 4, 6, 7], fora: [8]});
  assert.ok(lerNos('2, x', [2]).erro);
  const m = {nos: [{id: 1}, {id: 2, travamento: [1, 0, 0]}]};
  travarNos(m, [1, 2], 1);
  assert.deepEqual(m.nos.map(n => n.travamento), [[0, 1, 0], [1, 1, 0]]);
  travarNos(m, [1], 1, false);
  assert.ok(!('travamento' in m.nos[0]));
  const mec = {n: 2, parcial: false, carregado: true, casos: [{caso: '<b>', parcela: 0.57}], direcoes: [{eixo: 'Y', nos: [2, 4], sugestao: [4]}]};
  const h = cartaoMecanismo(mec);
  assert.match(h, /Grave/); assert.match(h, /&lt;b&gt; \(57,0 %\)/); assert.match(h, /value="4"/);
  assert.doesNotMatch(cartaoMecanismo({...mec, carregado: false, casos: []}), /Grave/);
});

// ---------------------------------------------------------- cores por sinal, extremos e agrupamento
import { trechosPorSinal, extremosDiagrama, extremosDesloc, extremosUso, agruparResultados, lerPrefsDiag, PADRAO_DIAG, comAlfa } from '../web/diagramas.js';
import { ROTULOS_CAT, garantirCasoClassificado } from '../web/cargas_ui.js';

test('diagramas: parte no zero e cada trecho tem um só sinal', () => {
  const t = trechosPorSinal([0, 1, 2, 3], [2, -2, -1, 0]);
  assert.deepEqual(t.map(s => s.sinal), [1, -1]);
  assert.deepEqual(t[0], {sinal: 1, x: [0, 0.5], v: [2, 0]});
  assert.deepEqual(t[1].x, [0.5, 1, 2, 3]);
  assert.deepEqual(trechosPorSinal([0, 1, 2], [1, 0, -1]).map(s => [s.sinal, s.x]), [[1, [0, 1, 1]], [-1, [1, 2]]]);
  assert.equal(trechosPorSinal([0, 1], [0, 0]).length, 1);
  assert.equal(trechosPorSinal([0, 1], [0, -3])[0].sinal, -1);
});
test('diagramas: máximo e mínimo só das barras pedidas, em caso e em envoltória', () => {
  const d = {barras: {1: {x: [0, 1], My: [1, -4]}, 2: {x: [0, 2], My: [3, 0]}, 3: {x: [0, 1], My: [99, -99]}}};
  assert.deepEqual(extremosDiagrama(d, 'My', [1, 2]), {max: {barra: 2, i: 0, x: 0, v: 3}, min: {barra: 1, i: 1, x: 1, v: -4}});
  const e = extremosDiagrama({envoltoria: true, barras: {1: {x: [0, 1], N_max: [5, 1], N_min: [-2, -7]}}}, 'N', [1]);
  assert.equal(e.max.v, 5); assert.equal(e.min.v, -7);
  assert.equal(extremosDiagrama(d, 'My', []), null);
  const u = extremosDesloc({1: [0, 0, -0.01], 2: [0.002, 0, 0.003]}, [1, 2]);
  assert.equal(u.total.no, 1); assert.equal(u.Z.max.no, 2); assert.equal(u.Z.min.v, -0.01);
});
test('resultado agrupado: uma linha por viga, com o pior trecho', () => {
  const dim = {1: {razao: 0.5, els: {razao: 0.2}, perfil: 'A'}, 2: {razao: 0.3, els: {razao: 1.1}, perfil: 'A'}, 5: {razao: 0.9, perfil: 'B'}, 6: {erro: 'x', perfil: 'C'}};
  const g = agruparResultados([{id: 1, perfil: 'A', L: 6, barras: [1, 2]}], dim);
  assert.deepEqual(g.map(x => x.id), [6, 1, 5]);
  assert.equal(g[1].pior, 2); assert.equal(g[1].elu, 0.5); assert.equal(g[1].els, 1.1);
  assert.deepEqual(extremosUso(dim, [1, 2, 5, 6]), {ELU: {barra: 5, v: 0.9}, ELS: {barra: 2, v: 1.1}});
});
test('preferências de cor: valor inválido volta ao padrão', () => {
  assert.deepEqual(lerPrefsDiag('lixo'), PADRAO_DIAG);
  assert.deepEqual(lerPrefsDiag('{"pos":"red","neg":"#112233","sinal":false}'), {...PADRAO_DIAG, neg: '#112233', sinal: false});
  assert.equal(comAlfa('#ff8000', 0.5), 'rgba(255,128,0,0.5)');
});
test('caso com nome desconhecido não é classificado em silêncio', () => {
  const antes = estado.M;
  estado.M = {acoes: {}, peso_proprio: 'PP'};
  garantirCasoClassificado('XYZ'); garantirCasoClassificado('SC');
  assert.equal(estado.M.acoes.XYZ, undefined); assert.equal(estado.M.acoes.SC.categoria, 'uso_comercial');
  estado.M = antes;
});
test('rótulos das categorias mostram os coeficientes que o motor usa', () => {
  const py = fs.readFileSync(path.join(RAIZ, 'calcmetal', 'acoes.py'), 'utf8');
  const bloco = n => py.slice(py.indexOf(n + ' = {'), py.indexOf('}', py.indexOf(n + ' = {')));
  const g = {}, q = {}, psi = {}, n = s => parseFloat(s.replace(',', '.'));
  for (const m of bloco('GAMA_G').matchAll(/'(\w+)': \(([\d.]+)/g)) g[m[1]] = +m[2];
  for (const m of bloco('GAMA_Q').matchAll(/'(\w+)': ([\d.]+)/g)) q[m[1]] = +m[2];
  for (const m of bloco('PSI').matchAll(/'(\w+)': \(([\d.]+)/g)) psi[m[1]] = +m[2];
  assert.ok(Object.keys(g).length >= 8 && Object.keys(psi).length >= 11);
  for (const k in g) assert.equal(n(/γg=([\d,]+)/.exec(ROTULOS_CAT[k])[1]), g[k], k);
  for (const k in psi) {
    assert.equal(n(/γq=([\d,]+)/.exec(ROTULOS_CAT[k])[1]), q[k] ?? 1.5, k);
    assert.equal(n(/ψ0=([\d,]+)/.exec(ROTULOS_CAT[k])[1]), psi[k], k);
  }
});

test('apoios e emendas: campo vazio fica automático, vírgula vale e texto dá erro', async () => {
  const {lerApoio} = await import('../web/ferramentas.js');
  const campos = [{id: 'fck', rotulo: 'fck', padrao: 20}, {id: 'tp', rotulo: 'espessura', padrao: null}, {id: 'fck_ok', rotulo: 'ok', padrao: false, sim_nao: true}];
  const ler = v => lerApoio(campos, id => v[id]);
  assert.deepEqual(ler({fck: '20', tp: '', fck_ok: false}), {});
  assert.deepEqual(ler({fck: '25', tp: '9,5', fck_ok: true}), {fck: 25, tp: 9.5, fck_ok: true});
  assert.throws(() => ler({fck: 'abc', tp: '', fck_ok: false}), /valor inválido/);
});

test('unidades.js: texto do motor segue a unidade da tela', async () => {
  const { unTxt } = await import('../web/unidades.js');
  UN.definir('kgf', 'm');
  assert.equal(unTxt('ate 1.04 kN.m aqui'), 'ate 106 kgf·m aqui');
  assert.equal(unTxt('V = 0.5 kN, 3 kN/m'), 'V = 50,99 kgf, 3 kN/m');
  UN.definir('kN', 'm');
  assert.equal(unTxt('V = 0.5 kN'), 'V = 0,50 kN');
});

test('estado.js: soAco reconhece modelo so de aco', async () => {
  const { soAco } = await import('../web/estado.js');
  const m = (...s) => ({ barras: s.map(secao => ({ secao })) });
  assert.equal(soAco(m('Ue 200x75x25x2.25', 'CU 200x50x3.35', 'TR 70x70x3')), true);
  assert.equal(soAco(m('Ue 200x75x25x2.25', 'CONC 200x500')), false);
  assert.equal(soAco(m('VMISTA W 250 x 32.7 + 120x1500')), false);
  assert.equal(soAco(m()), false);
  assert.equal(soAco({ ...m('W 200 x 35.9'), lajes_mistas: [{}] }), false);
});

test('copiar_propriedades.js: copia secao e material (inclusive origem sem material) mantendo demais campos e bim intactos', async () => {
  const { copiarPropriedades } = await import('../web/copiar_propriedades.js');
  const m = {
    nos: [{ id: 1, x: 0, y: 0, z: 0 }, { id: 2, x: 4, y: 0, z: 0 }, { id: 3, x: 8, y: 0, z: 0 }],
    barras: [
      {
        id: 1, ni: 1, nf: 2, secao: 'TR 70x70x3', material: 'ASTM A36',
        beta: 90, lib_i: 'rotula', lib_f: 'nenhuma', flambagem: { Lb: 1.5 },
        funcao: 'viga', so_tracao: true, camada: 'Vigas', bim: 'CC-ORIGEM',
      },
      {
        id: 2, ni: 2, nf: 3, secao: 'W 150x13', material: 'ZAR-250',
        beta: 45, lib_i: 'nenhuma', lib_f: 'rotula', flambagem: { Lz: 3.0 },
        funcao: 'pilar', so_tracao: false, camada: 'Pilares', bim: 'CC-DEST-2',
      },
      {
        id: 3, ni: 1, nf: 3, secao: 'Ue 150x60x20x2',
        beta: 0, lib_i: 'nenhuma', lib_f: 'nenhuma', bim: 'CC-ORIGEM-SEM-MAT',
      },
    ],
    cargas_barras: [{ caso: 'SC', barra: 2, q: [0, 0, -2.5] }],
    cargas_pontuais: [{ caso: 'SC', barra: 2, a: 1.5, F: [0, 0, -4] }],
  };
  const cargasAntes = JSON.stringify([m.cargas_barras, m.cargas_pontuais]);

  // Copia de barra com material explicito -> altera secao e material, preserva todo o resto (incluindo bim)
  const r1 = copiarPropriedades(m, 1, [2]);
  assert.deepEqual(r1, { alteradas: 1, iguais: 0, auxiliares: 0, mistas: 0 });
  const b2 = m.barras.find(b => b.id === 2);
  assert.equal(b2.secao, 'TR 70x70x3');
  assert.equal(b2.material, 'ASTM A36');
  assert.equal(b2.id, 2);
  assert.equal(b2.ni, 2);
  assert.equal(b2.nf, 3);
  assert.equal(b2.beta, 45);
  assert.equal(b2.lib_i, 'nenhuma');
  assert.equal(b2.lib_f, 'rotula');
  assert.deepEqual(b2.flambagem, { Lz: 3.0 });
  assert.equal(b2.funcao, 'pilar');
  assert.equal(b2.so_tracao, false);
  assert.equal(b2.camada, 'Pilares');
  assert.equal(b2.bim, 'CC-DEST-2');
  assert.equal(JSON.stringify([m.cargas_barras, m.cargas_pontuais]), cargasAntes);

  // Origem sem material (segue padrao do modelo) -> destino tambem deixa de ter material
  const r2 = copiarPropriedades(m, 3, [2]);
  assert.deepEqual(r2, { alteradas: 1, iguais: 0, auxiliares: 0, mistas: 0 });
  assert.equal(b2.secao, 'Ue 150x60x20x2');
  assert.equal('material' in b2, false);
  assert.equal(b2.bim, 'CC-DEST-2');
});

test('copiar_propriedades.js: ignora auxiliares (origem/destino), mistas (destino) e barras ja iguais', async () => {
  const { copiarPropriedades } = await import('../web/copiar_propriedades.js');
  const m = {
    nos: [{ id: 1, x: 0, y: 0, z: 0 }, { id: 2, x: 4, y: 0, z: 0 }],
    barras: [
      { id: 1, ni: 1, nf: 2, secao: 'TR 70x70x3', material: 'ASTM A36', bim: 'B1' },
      { id: 2, ni: 1, nf: 2, secao: 'TR 70x70x3', material: 'ASTM A36', bim: 'B2' },
      { id: 3, ni: 1, nf: 2, secao: 'W 150x13', bim: 'B3' },
      { id: 4, ni: 1, nf: 2, secao: 'LIGACAO', auxiliar: true, bim: 'B4' },
      { id: 5, ni: 1, nf: 2, secao: 'LIGACAO', bim: 'B5' },
      { id: 6, ni: 1, nf: 2, secao: 'VMISTA W 250 x 32.7 + 120x1500 C25', mista: { laje: 'L1', trib_m: 3 }, bim: 'B6' },
      { id: 7, ni: 1, nf: 2, secao: 'W 150x13', bim: 'B7' },
    ],
  };

  // Lote misto incluindo a propria origem, igual, alterada, auxiliares e mista
  const r = copiarPropriedades(m, 1, [1, 2, 3, 4, 5, 6]);
  assert.deepEqual(r, { alteradas: 1, iguais: 1, auxiliares: 2, mistas: 1 });
  assert.equal(m.barras.find(b => b.id === 3).secao, 'TR 70x70x3');
  assert.equal(m.barras.find(b => b.id === 3).material, 'ASTM A36');
  assert.equal(m.barras.find(b => b.id === 4).secao, 'LIGACAO');
  assert.equal(m.barras.find(b => b.id === 5).secao, 'LIGACAO');
  assert.equal(m.barras.find(b => b.id === 6).secao, 'VMISTA W 250 x 32.7 + 120x1500 C25');
  assert.deepEqual(m.barras.find(b => b.id === 6).mista, { laje: 'L1', trib_m: 3 });

  // Destino ja igual (inclusive ambos sem material): nao altera nem conta como alterado
  const antesIgual = JSON.stringify(m);
  const rIgual = copiarPropriedades(m, 1, [2, 3]);
  assert.deepEqual(rIgual, { alteradas: 0, iguais: 2, auxiliares: 0, mistas: 0 });
  assert.equal(JSON.stringify(m), antesIgual);

  // Origem sem material vs destino ja igual sem material
  m.barras.push({ id: 8, ni: 1, nf: 2, secao: 'W 150x13' });
  const rSemMat = copiarPropriedades(m, 7, [8]);
  assert.deepEqual(rSemMat, { alteradas: 0, iguais: 1, auxiliares: 0, mistas: 0 });

  // Barra auxiliar (por flag ou perfil LIGACAO) nao serve de origem
  const antesAux = JSON.stringify(m);
  assert.deepEqual(copiarPropriedades(m, 4, [7]), { alteradas: 0, iguais: 0, auxiliares: 0, mistas: 0 });
  assert.deepEqual(copiarPropriedades(m, 5, [7]), { alteradas: 0, iguais: 0, auxiliares: 0, mistas: 0 });
  assert.equal(JSON.stringify(m), antesAux);
});

test('copiar_propriedades.js: mensagem descreve aplicadas, iguais e motivo das ignoradas', async () => {
  const { mensagemCopia } = await import('../web/copiar_propriedades.js');
  assert.equal(
    mensagemCopia('TR 70x70x3', { alteradas: 1, iguais: 0, auxiliares: 0, mistas: 0 }, [12]),
    'TR 70x70x3 aplicado à barra 12.',
  );
  assert.equal(
    mensagemCopia('TR 70x70x3', { alteradas: 5, iguais: 2, auxiliares: 0, mistas: 0 }, [1, 2, 3, 4, 5, 6, 7]),
    'TR 70x70x3 aplicado a 5 barras. 2 já eram iguais.',
  );
  const msgIgn = mensagemCopia('TR 70x70x3', { alteradas: 2, iguais: 0, auxiliares: 1, mistas: 2 }, [1, 2, 3, 4, 5]);
  assert.match(msgIgn, /TR 70x70x3 aplicado a 2 barras\./);
  assert.match(msgIgn, /1 barra auxiliar \(LIGACAO\) ignorada\./);
  assert.match(msgIgn, /2 barras de laje mista ignoradas\./);
  assert.match(mensagemCopia('TR 70x70x3', { alteradas: 0, iguais: 0, auxiliares: 1, mistas: 0 }, [9]), /Barra 9 ignorada.*auxiliar/);
  assert.match(mensagemCopia('TR 70x70x3', { alteradas: 0, iguais: 0, auxiliares: 0, mistas: 1 }, [10]), /Barra 10 ignorada.*laje mista/);
});
