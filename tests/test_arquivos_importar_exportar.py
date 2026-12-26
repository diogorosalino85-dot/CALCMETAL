"""Menu Arquivo: planilha Excel ida e volta, importacao de DXF e Salvar como fora de exemplos/."""
import base64
import copy
import io
import json
import os
import sys

import ezdxf
import pytest

import calcular
from calcmetal import dxf, dxf_importar, geradores, planilha
from calcmetal.arquivo import de_dict

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
import servidor  # noqa: E402


def _galpao():
    d = geradores.galpao({'vento': {'V0': 35}})
    d['barras'][0].update(beta=90.0, lib_i=[0, 0, 0, 0, 1, 1])
    d['nos'][2]['apoio'] = [0, 1, 0, 0, 0, 0]
    d['cargas_pontuais'] = [{'caso': 'SC', 'barra': 3, 'a': 1.25, 'F': [0, 0, -2.5]}]
    d['cargas_nodais'] = [{'caso': 'SC', 'no': 4, 'Fz': -3.0}]
    d['cargas_barras'].append({'caso': 'SC', 'barra': 4, 'q': [0, 0, -1], 'qf': [0, 0, -2], 'a': 0.5, 'b': 2.0, 'sistema': 'local'})
    d['eixos'] = {'x': [{'n': '1', 'p': 0}], 'y': [], 'z': []}
    return d


def _razoes(d):
    r = calcular.executar(de_dict(d), 't')
    assert not r.get('erro'), r.get('erro')
    return {k: round(float(v['razao']), 6) for k, v in r['dim'].items()}, r


def test_planilha_ida_e_volta_atualizando_o_modelo():
    d = _galpao()
    base, r = _razoes(d)
    x = planilha.importar(planilha.exportar(d, r), d)
    assert x['avisos'] == [] and _razoes(x['modelo'])[0] == base
    assert x['modelo']['vento'] == d['vento'] and x['modelo']['eixos'] == d['eixos']      # o que nao esta na planilha fica
    assert x['modelo']['cargas_barras'][-1] == d['cargas_barras'][-1]
    abas = planilha.ler_xlsx(planilha.exportar(d, r))
    assert {'Dimensionamento', 'Esforços', 'Reações', 'Material'} <= set(abas) and 'Dimensionamento' not in planilha.ler_xlsx(planilha.exportar(d))


def test_planilha_como_modelo_novo():
    d = _galpao()
    d.pop('vento')
    n = planilha.importar(planilha.exportar(d))['modelo']
    assert _razoes(n)[0] == _razoes({**d, 'material_padrao': n['material_padrao']})[0]


def _editar(d, aba, lin, col, valor):
    ab = planilha.ler_xlsx(planilha.exportar(d))
    ab[aba][lin][col] = valor
    return planilha.escrever_xlsx([(k, [str(c or '') for c in v[0]], v[1:], {}) for k, v in ab.items() if k != 'Leia-me'])


def test_planilha_editada_e_erros_com_a_linha():
    d = _galpao()
    x = planilha.importar(_editar(d, 'Nós', 3, 3, '6,5'), d)['modelo']                    # virgula decimal digitada como texto
    assert x['nos'][2]['z'] == 6.5
    for aba, lin, col, v, msg in (('Barras', 2, 3, 'XYZ 9', 'linha 3'), ('Barras', 1, 1, 99, 'nó 99 não existe'), ('Cargas barras', 1, 1, '3, 77', '77'), ('Nós', 1, 1, 'abc', 'nao e numero')):
        with pytest.raises(ValueError, match=msg):
            planilha.importar(_editar(d, aba, lin, col, v), d)
    with pytest.raises(ValueError, match='xlsx'):
        planilha.importar(b'nada', d)


def test_planilha_barra_removida_sai_do_vento():
    d = _galpao()
    d['cargas_pontuais'], d['cargas_barras'] = [], []
    ab = planilha.ler_xlsx(planilha.exportar(d))
    ab['Barras'] = [l for l in ab['Barras'] if l[0] != 2.0]
    x = planilha.importar(planilha.escrever_xlsx([(k, v[0], v[1:], {}) for k, v in ab.items() if k != 'Leia-me']), d)
    assert 2 not in x['modelo']['vento']['barras']['parede_dir'] and any('vento' in a for a in x['avisos'])


def _dxf(desenhar, un=4):
    doc = ezdxf.new('R2010')
    doc.header['$INSUNITS'] = un
    desenhar(doc, doc.modelspace())
    f = io.StringIO()
    doc.write(f)
    return f.getvalue().encode('utf-8')


def test_dxf_do_proprio_programa_volta_igual():
    d = _galpao()
    t = dxf.exportar(d, de_dict(d)).encode('utf-8')
    a = dxf_importar.analisar(t, [b['secao'] for b in d['barras']])
    assert a['unidade'] == 0.001 and a['plano'] and all(c['perfil'] for c in a['camadas'])
    x = dxf_importar.importar(t, {c['nome']: c['perfil'] for c in a['camadas']}, 0.001, 'xz', 'ZAR-250', 'engaste')['modelo']
    assert len(x['barras']) == len(d['barras']) and sum(1 for n in x['nos'] if n.get('apoio')) == 2
    # mesmos nos, em qualquer ordem: cada um tem exatamente um par a menos de 2 mm
    assert len(x['nos']) == len(d['nos'])
    for n in d['nos']:
        assert sum(abs(q['x'] - n['x']) <= 2e-3 and abs(q['z'] - n['z']) <= 2e-3 for q in x['nos']) == 1, n


def test_dxf_bloco_polilinha_divisao_e_repetida():
    def des(doc, ms):
        bl = doc.blocks.new('P')
        bl.add_line((0, 0), (0, 3000))
        ms.add_blockref('P', (100000, 50000), dxfattribs={'layer': 'PILAR'})
        ms.add_lwpolyline([(100000, 53000), (106000, 53000), (106000, 50000)], dxfattribs={'layer': 'VIGA'})
        ms.add_line((103000, 53000), (103000, 50000), dxfattribs={'layer': 'PILAR'})       # termina no meio da viga
        ms.add_line((103000, 50000), (103000, 53000), dxfattribs={'layer': 'PILAR'})       # repetida
        ms.add_arc((0, 0), 5, 0, 90)
    t = _dxf(des)
    a = dxf_importar.analisar(t)
    assert {c['nome']: c['n'] for c in a['camadas']} == {'PILAR': 3, 'VIGA': 2} and a['ignorados'] == {'ARC': 1}
    x = dxf_importar.importar(t, {'PILAR': 'W 150 x 13', 'VIGA': 'W 200 x 15'}, 0.001, 'xz')
    m = x['modelo']
    assert len(m['barras']) == 5 and len(m['nos']) == 6                                   # viga dividida em 2
    assert min(n['x'] for n in m['nos']) == 0 and min(n['z'] for n in m['nos']) == 0      # trazido para a origem
    assert len(dxf_importar.importar(t, {'VIGA': 'W 200 x 15'}, 0.001, 'xy')['modelo']['barras']) == 2
    with pytest.raises(ValueError, match='DWG'):
        dxf_importar.analisar(b'AC1032' + b'0' * 50)


class _Janela:
    def __init__(self, caminho):
        self.caminho = caminho

    def create_file_dialog(self, *a, **k):
        import time
        time.sleep(0.35)
        return self.caminho


@pytest.fixture
def cliente(monkeypatch, tmp_path):
    import threading
    from test_servidor_seguranca import _req
    fake = type(sys)('webview')
    fake.FileDialog = type('F', (), {'SAVE': 30, 'OPEN': 10})
    monkeypatch.setitem(sys.modules, 'webview', fake)
    monkeypatch.setattr(servidor, 'LIBERADOS', set())
    s = servidor.Servidor(('127.0.0.1', 0), servidor.Manipulador)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield lambda cam, corpo: json.loads(_req(s.server_address[1], 'POST', cam, corpo)[1])
    s.shutdown()
    s.server_close()


def test_salvar_como_pela_janela_do_windows(cliente, monkeypatch, tmp_path):
    m = _galpao()
    alvo = str(tmp_path / 'Obra Ação')
    assert not cliente('/api/salvar', {'arq': alvo + '.json', 'modelo': m})['ok']         # pasta nao escolhida: recusa
    assert cliente('/api/arquivo/salvar_como', {'nome': 'x.json', 'modelo': m})['sem_janela']       # navegador
    monkeypatch.setattr(servidor, 'JANELA', _Janela((alvo,)))
    r = cliente('/api/arquivo/salvar_como', {'nome': 'x.json', 'modelo': m})
    assert r['arq'].endswith('Obra Ação.json') and json.load(open(alvo + '.json', encoding='utf-8')) == json.loads(json.dumps(m))
    m2 = copy.deepcopy(m)
    m2['descricao'] = 'rev 1'
    assert cliente('/api/salvar', {'arq': r['arq'], 'modelo': m2})['ok']                  # Ctrl+S seguinte vai direto
    monkeypatch.setattr(servidor, 'JANELA', _Janela((alvo + '.json',)))
    assert cliente('/api/arquivo/abrir', {})['modelo']['descricao'] == 'rev 1'
    monkeypatch.setattr(servidor, 'JANELA', _Janela(None))
    assert cliente('/api/arquivo/salvar_como', {'nome': 'x.json', 'modelo': m})['cancelado']


def test_rotas_de_importacao(cliente):
    d = _galpao()
    x = cliente('/api/exportar/planilha', {'modelo': d})
    assert x['ok'] and not x['com_resultados']
    r = cliente('/api/importar/planilha', {'arquivo_b64': x['xlsx_b64'], 'base': d})
    assert r['ok'] and r['resumo']['barras'] == len(d['barras'])
    t = base64.b64encode(dxf.exportar(d, de_dict(d)).encode()).decode()
    assert cliente('/api/importar/dxf_camadas', {'arquivo_b64': t})['camadas']
    assert not cliente('/api/importar/dxf', {'arquivo_b64': t, 'opcoes': {'camadas': {}, 'escala': 0.001}})['ok']
