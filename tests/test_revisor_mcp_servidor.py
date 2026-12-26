"""Decisoes do Revisor (2026-11-30) para mcp, servidor-http, saidas e geradores.
mcp Q-01/Q-02/Q-03/Q-06 · servidor-http Q-01/Q-02/Q-03/Q-06 · saidas Q-01..Q-05 · geradores Q-01..Q-05."""
import json, os, sys, threading

import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
import servidor  # noqa: E402
import mcp_calcmetal as MCP  # noqa: E402
from calcmetal import geradores as G  # noqa: E402
from test_servidor_seguranca import _req  # noqa: E402


# ------------------------------------------------------------------ apoio
@pytest.fixture()
def isolado(tmp_path, monkeypatch):
    monkeypatch.setattr(MCP, '_url', lambda: None)
    monkeypatch.setattr(MCP, 'PASTA', str(tmp_path))
    monkeypatch.setattr(MCP, 'ARQ_LOCAL', str(tmp_path / '_claude_atual.json'))
    MCP.ESTADO.update(modelo=None, arq=None, versao=None, avisos_modelo=[])


@pytest.fixture()
def srv():
    servidor.VIVO.update({'versao': 0, 'modelo': None, 'origem': '', 'arq': None, 'calcular': False})
    s = servidor.Servidor(('127.0.0.1', 0), servidor.Manipulador)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield s.server_address[1]
    s.shutdown()
    s.server_close()


def chamar(nome, **args):
    r = MCP.tratar({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': {'name': nome, 'arguments': args}})
    assert not r['isError'], r['content'][0]['text']
    return json.loads(r['content'][0]['text'])


def _post(porta, caminho, corpo):
    r, b = _req(porta, 'POST', caminho, corpo)
    return r.status, json.loads(b)


def _viga():
    return {'descricao': 'viga', 'peso_proprio': 'PP', 'material_padrao': 'ZAR-250',
            'nos': [{'id': 1, 'x': 0, 'y': 0, 'z': 0, 'apoio': [1, 1, 1, 1, 0, 0]},
                    {'id': 2, 'x': 4, 'y': 0, 'z': 0, 'apoio': [0, 1, 1, 0, 0, 0]}],
            'barras': [{'id': 1, 'ni': 1, 'nf': 2, 'secao': 'Ue 200x75x20x2'}],
            'cargas_barras': [{'caso': 'SC', 'barra': [1], 'q': [0, 0, -1.0]}], 'cargas_nodais': [],
            'acoes': {'SC': {'natureza': 'variavel', 'categoria': 'cobertura'}}, 'gerar_combinacoes': True}


# ------------------------------------------------------------------ mcp Q-01: ordem das piores barras
def test_chave_pior_taxa_zero_nao_vai_ao_topo():
    linhas = [{'barra': 1, 'taxa_ELU': 0.0, 'taxa_ELS': None}, {'barra': 2, 'taxa_ELU': 1.2, 'taxa_ELS': 0.5},
              {'barra': 3, 'erro': 'x'}, {'barra': 4, 'taxa_ELU': 0.3, 'taxa_ELS': 0.9}]
    assert [x['barra'] for x in sorted(linhas, key=MCP._chave_pior)] == [3, 2, 4, 1]


def test_calcular_trelica_barra_de_forca_nula_no_fim(isolado):
    chamar('gerar_trelica', parametros={'tipo': 'Pratt', 'vao': 12, 'altura': 1.2, 'paineis': 6})
    c = chamar('calcular', max_barras=200)
    taxas = [max(x.get('taxa_ELU') or 0, x.get('taxa_ELS') or 0) for x in c['piores_barras'] if 'erro' not in x]
    assert taxas == sorted(taxas, reverse=True)
    assert taxas[0] > 0


# ------------------------------------------------------------------ mcp Q-02: null nao apaga; remover apaga
def test_null_nao_apaga_flambagem_nem_campo(isolado):
    chamar('novo_modelo')
    chamar('adicionar_barras', barras=[{'de': [0, 0, 0], 'para': [2, 0, 0], 'secao': 'U 100x50x2',
                                        'flambagem': {'Lz': 1.0, 'Lb': 1.0}}])
    chamar('editar_barras', ids=[1], flambagem={'Lz': None, 'Lb': 0.5})
    b = chamar('ler_modelo', barras=[1])['barras'][0]
    assert b['flambagem'] == {'Lz': 1.0, 'Lb': 0.5}
    chamar('editar_barras', ids=[1], remover=['flambagem.Lz'])
    assert chamar('ler_modelo', barras=[1])['barras'][0]['flambagem'] == {'Lb': 0.5}
    chamar('atualizar_campos', campos={'descricao': None, 'analise': {'segunda_ordem': False}})
    m = chamar('ler_modelo', completo=True)
    assert m['descricao'] and m['analise'] == {'segunda_ordem': False}
    chamar('atualizar_campos', remover=['analise'])
    assert 'analise' not in chamar('ler_modelo', completo=True)


# ------------------------------------------------------------------ mcp Q-03: avisos de validar()
def test_avisos_de_validacao_no_resultado(isolado):
    chamar('novo_modelo')
    r = chamar('adicionar_barras', barras=[{'de': [0, 0, 0], 'para': [2, 0, 0], 'secao': 'U 100x50x2'}])
    assert any('apoio' in a.lower() for a in r.get('avisos_modelo', [])), r   # sem apoio: avisa, nao bloqueia
    chamar('editar_nos', ids=[1], apoio='engaste')
    assert 'avisos_modelo' not in chamar('estado')


# ------------------------------------------------------------------ mcp Q-06: lacunas de teste
def test_dividir_barra_carga_trapezoidal(isolado):
    m = _viga()
    m['cargas_barras'] = [{'caso': 'SC', 'barra': [1], 'q': [0, 0, -1.0], 'qf': [0, 0, -3.0]}]
    chamar('definir_modelo', modelo=m)
    chamar('dividir_barra', id=1, partes=2)
    cs = sorted(chamar('ler_modelo', completo=True)['cargas_barras'], key=lambda c: c['q'][2], reverse=True)
    assert len(cs) == 2
    assert cs[0]['q'][2] == pytest.approx(-1.0) and cs[0]['qf'][2] == pytest.approx(-2.0)
    assert cs[1]['q'][2] == pytest.approx(-2.0) and cs[1]['qf'][2] == pytest.approx(-3.0)


def test_remover_cargas(isolado):
    m = _viga()
    m['cargas_nodais'] = [{'caso': 'CP', 'no': 2, 'F': [0, 0, -1]}]
    m['acoes']['CP'] = {'natureza': 'permanente', 'categoria': 'geral'}
    chamar('definir_modelo', modelo=m)
    assert chamar('remover_cargas', caso='SC')['removidas'] == 1
    mm = chamar('ler_modelo', completo=True)
    assert not mm['cargas_barras'] and len(mm['cargas_nodais']) == 1
    assert chamar('remover_cargas')['removidas'] == 1


def test_otimizar_perfis(isolado):
    chamar('definir_modelo', modelo=_viga())
    r = chamar('otimizar_perfis')
    assert r['ok'] and r['peso_depois_kg'] <= r['peso_antes_kg'] + 1e-9


def test_mcp_com_interface_aberta(isolado, srv, monkeypatch):
    monkeypatch.setattr(MCP, '_url', lambda: f'http://127.0.0.1:{srv}')
    chamar('definir_modelo', modelo=_viga())
    assert chamar('estado')['interface_aberta'] is True
    assert servidor.VIVO['modelo']['barras'][0]['secao'] == 'Ue 200x75x20x2'
    assert servidor.VIVO['origem'] == 'claude'
    # a tela muda o modelo: o MCP le a versao nova antes de alterar
    _post(srv, '/api/vivo', {'modelo': {**_viga(), 'descricao': 'da tela'}, 'origem': 'ui'})
    chamar('editar_barras', ids=[1], secao='U 100x50x2')
    assert servidor.VIVO['modelo']['descricao'] == 'da tela'
    assert servidor.VIVO['modelo']['barras'][0]['secao'] == 'U 100x50x2'


# ------------------------------------------------------------------ geradores
def test_esquemas_mcp_citam_sc_area_e_zona():
    d = {f[0]: json.dumps(f[2]) for f in MCP.FERRAMENTAS}
    assert 'sc_area' in d['gerar_galpao'] and 'zona' in d['gerar_galpao'] and 'sc_area' in d['gerar_trelica']


@pytest.mark.parametrize('p', [{'vao': -5}, {'pe_direito': 0}, {'espacamento': 0}, {'altura_cumeeira': -1},
                               {'base': 'xyz'}])
def test_galpao_valida(p):
    with pytest.raises(ValueError):
        G.galpao(p)


def test_trelica_tipo_e_forma_invalidos():
    with pytest.raises(ValueError, match='Pratt'):
        G.trelica({'tipo': 'Xyz'})
    with pytest.raises(ValueError, match='Duas aguas'):
        G.trelica({'forma': 'curva'})


def test_succao_normal_ao_banzo_inclinado():
    d = G.trelica({'tipo': 'Pratt', 'forma': 'Duas aguas', 'vao': 12, 'altura': 0.5, 'altura_alta': 2.0,
                   'paineis': 6, 'succao_vento': 1.0})
    vs = [c for c in d['cargas_barras'] if c['caso'] == 'V']
    assert len(vs) == 2                          # uma agua de cada lado
    for c in vs:
        qx, _, qz = c['q']
        assert qz > 0 and abs(qx) > 0.05 and (qx ** 2 + qz ** 2) ** 0.5 == pytest.approx(1.0, abs=1e-3)
    assert sorted(round(c['q'][0], 3) for c in vs)[0] < 0 < sorted(round(c['q'][0], 3) for c in vs)[1]
    plano = G.trelica({'vao': 12, 'altura': 1.2, 'paineis': 6, 'succao_vento': 1.0})
    assert [c['q'] for c in plano['cargas_barras'] if c['caso'] == 'V'] == [[0.0, 0, 1.0]]


def test_galpao_h_do_vento_no_topo():
    d = G.galpao({'pe_direito': 6, 'altura_cumeeira': 1.5, 'vento': {'V0': 35}})
    assert d['vento']['h'] == pytest.approx(7.5)


# ------------------------------------------------------------------ servidor-http
def test_servidor_rotas_basicas(srv, tmp_path, monkeypatch):
    st, r = _post(srv, '/api/calcular', {'modelo': _viga()})
    assert st == 200 and r['ok']
    st, r = _post(srv, '/api/resultado', {'nome': '__ENV_ELU__'})
    assert st == 200 and r['ok'] and r['envoltoria']
    st, r = _post(srv, '/api/vivo', {'modelo': _viga(), 'origem': 'ui'})
    assert r['ok'] and r['versao'] == 1
    _, b = _req(srv, 'GET', '/api/vivo?desde=0')
    assert json.loads(b)['modelo']['descricao'] == 'viga'
    monkeypatch.setattr(servidor, '_dentro', lambda nome: str(tmp_path / nome))
    st, r = _post(srv, '/api/salvar', {'arq': 'teste', 'modelo': _viga()})
    assert r['ok'] and (tmp_path / 'teste.json').exists()
    st, r = _post(srv, '/api/relatorio_salvar', {'arq': 'rel.html'})
    assert r['ok'] and (tmp_path / 'rel.txt').exists() and not (tmp_path / 'rel.html').exists()


def test_relatorio_salvar_sem_calculo(srv, monkeypatch):
    monkeypatch.setitem(servidor.ESTADO, 'res', None)
    st, r = _post(srv, '/api/relatorio_salvar', {'arq': 'x'})
    assert not r.get('ok') and 'Calcule o modelo primeiro' in json.dumps(r, ensure_ascii=False)


def test_gerar_tipo_desconhecido(srv):
    st, r = _post(srv, '/api/gerar', {'tipo': 'xyz'})
    txt = json.dumps(r, ensure_ascii=False)
    assert not r.get('ok') and 'galpao' in txt and 'trelica' in txt


def test_recarga_mantem_ultimo_calculo():
    servidor.api_calcular(_viga())
    assert servidor.ESTADO['res'] is not None
    servidor.recarregar_motor(forcar=True)
    assert servidor.ESTADO['res'] is not None
    assert servidor.api_resultado('__ENV_ELU__')['envoltoria']


# ------------------------------------------------------------------ saidas
def test_taxas_e_solda_so_do_mesmo_modelo():
    m = _viga()
    servidor.api_calcular(m)
    ok = servidor.api_dxf(m, {'taxas': True})
    assert 'aviso' not in ok
    m2 = {**m, 'descricao': 'editado'}
    r = servidor.api_dxf(m2, {'taxas': True})
    assert 'recalcule' in r['aviso']
    lm = servidor.api_lista_material(m2, {'solda': True})
    assert 'recalcule' in lm['aviso_solda']


def test_corte_e_sobra_zero_aceitos():
    r = servidor.api_lista_material(_viga(), {'corte_mm': 0, 'sobra_min_mm': 0})
    assert r['corte_mm'] == 0 and r['sobra_min_mm'] == 0
    r = servidor.api_lista_material(_viga(), {})
    assert r['corte_mm'] == 3.0 and r['sobra_min_mm'] == 300.0


def test_rotulo_peso_de_corte():
    from calcmetal import lista_material as LM
    from calcmetal.arquivo import de_dict
    m = de_dict(G.trelica({'vao': 6, 'altura': 0.6, 'paineis': 4}))
    assert 'peso de corte' not in '\n'.join(LM.texto(LM.lista(m, 6.0, 3.0, 0.0)))
    assert 'peso de corte' in '\n'.join(LM.texto(LM.lista(m, 6.0, 3.0, 0.0, encaixe='topo')))


def test_executar_relatorio(tmp_path):
    import calcular
    from calcmetal.arquivo import de_dict
    d = G.galpao({'vao': 10, 'pe_direito': 5})
    base = str(tmp_path / 'g')
    r = calcular.executar(de_dict(d), 'galpao', base)
    assert not r.get('erro')
    for trecho in ('DESLOCAMENTOS', 'TOTAL'):
        assert trecho in r['texto']
    for suf in ('_resultado.txt', '_envoltoria.csv', '_materiais.csv', '_dimensionamento.csv', '_lista_material.csv'):
        assert os.path.exists(base + suf), suf


def test_dxf_exportar():
    from calcmetal import dxf
    from calcmetal.arquivo import de_dict
    d = G.galpao({'vao': 10, 'pe_direito': 5})
    txt = dxf.exportar(d, de_dict(d), {1: 0.5, 2: 1.2}, textos=True)
    assert 'AC1009' in txt and '$INSUNITS' not in txt
    assert txt.count('\nLINE\n') == len(d['barras'])
    assert 'TEXTO_PERFIS' in txt and txt.rstrip().endswith('EOF')
