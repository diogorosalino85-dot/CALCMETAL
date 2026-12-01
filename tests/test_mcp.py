"""Servidor MCP: ferramentas de modelagem sem a interface aberta (modelo local em pasta temporaria)."""
import json
import pytest
import mcp_calcmetal as MCP


@pytest.fixture(autouse=True)
def isolado(tmp_path, monkeypatch):
    monkeypatch.setattr(MCP, '_url', lambda: None)
    monkeypatch.setattr(MCP, 'PASTA', str(tmp_path))
    monkeypatch.setattr(MCP, 'ARQ_LOCAL', str(tmp_path / '_claude_atual.json'))
    MCP.ESTADO.update(modelo=None, arq=None)


def chamar(nome, **args):
    r = MCP.tratar({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': {'name': nome, 'arguments': args}})
    assert not r['isError'], r['content'][0]['text']
    return json.loads(r['content'][0]['text'])


def test_protocolo():
    r = MCP.tratar({'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2025-06-18'}})
    assert r['serverInfo']['name'] == 'calcmetal' and r['capabilities'] == {'tools': {}}
    nomes = [t['name'] for t in MCP.tratar({'id': 2, 'method': 'tools/list'})['tools']]
    assert {'adicionar_barras', 'calcular', 'otimizar_perfis'} <= set(nomes)
    assert MCP.tratar({'method': 'notifications/initialized'}) is None
    r = MCP.tratar({'id': 3, 'method': 'tools/call', 'params': {'name': 'editar_barras', 'arguments': {'ids': [99]}}})
    assert r['isError']


def test_fluxo_modelagem_e_calculo():
    chamar('novo_modelo', descricao='viga')
    r = chamar('adicionar_barras', padrao={'secao': 'Ue 200x75x20x2'},
               barras=[{'de': [0, 0, 0], 'para': [3, 0, 0]}, {'de': [3, 0, 0], 'para': [6, 0, 0]}])
    assert r['ids'] == [1, 2] and r['n_nos'] == 3                      # no do meio reaproveitado
    chamar('editar_nos', ids=[1, 3], apoio=[1, 1, 1, 1, 0, 0])
    chamar('definir_acoes', acoes={'SC': {'natureza': 'variavel', 'categoria': 'cobertura'}})
    chamar('adicionar_cargas', cargas=[{'caso': 'SC', 'barras': [1, 2], 'q': [0, 0, -1.0]}])
    c = chamar('calcular')
    assert c['ok'] and c['barras_ok'] + c['barras_que_falham'] == 2
    d = chamar('resultado_barra', id=1)
    assert d['resistencias_kN_kNm']['MyRd']
    # dividir leva a carga para os trechos; remover tira a barra das cargas
    chamar('dividir_barra', id=2, partes=2)
    m = chamar('ler_modelo', completo=True)
    assert sorted(m['cargas_barras'][0]['barra']) == [1, 2, 3]
    chamar('remover', barras=[3])
    m = chamar('ler_modelo', completo=True)
    assert sorted(m['cargas_barras'][0]['barra']) == [1, 2]
    assert len(m['nos']) == 4                    # no 4 (x = 4,5) segue na barra 2; no 3 tem apoio
    chamar('remover', barras=[2])
    assert len(chamar('ler_modelo', completo=True)['nos']) == 3        # no solto sem apoio sai junto


def test_salvar_nao_sobrescreve(tmp_path):
    chamar('novo_modelo')
    chamar('adicionar_barras', barras=[{'de': [0, 0, 0], 'para': [1, 0, 0], 'secao': 'U 100x50x2'}])
    assert chamar('salvar_modelo', arquivo='a')['arquivo'] == 'exemplos/a.json'
    MCP.ESTADO['arq'] = None
    r = MCP.tratar({'id': 1, 'method': 'tools/call', 'params': {'name': 'salvar_modelo', 'arguments': {'arquivo': 'a'}}})
    assert r['isError'] and 'sobrescrever' in r['content'][0]['text']
    with pytest.raises(ValueError):
        MCP._dentro('../fora')


def test_recarrega_motor_antes_de_cada_ferramenta(monkeypatch):
    """Correcao 9: o processo MCP confere o mtime do motor antes de cada ferramenta (mesma rotina da interface)."""
    import servidor as SV
    chamadas = []
    monkeypatch.setattr(SV, 'recarregar_motor', lambda forcar=False: chamadas.append(forcar) or True)
    chamar('novo_modelo')
    chamar('estado')
    assert chamadas == [False, False]
    MCP.tratar({'id': 1, 'method': 'tools/list'})
    assert len(chamadas) == 2          # listar ferramentas nao recarrega


def test_motor_com_erro_vira_erro_da_ferramenta(monkeypatch):
    import servidor as SV

    def falha(forcar=False):
        raise SyntaxError('erro no motor')
    monkeypatch.setattr(SV, 'recarregar_motor', falha)
    r = MCP.tratar({'id': 1, 'method': 'tools/call', 'params': {'name': 'estado', 'arguments': {}}})
    assert r['isError'] and 'erro no motor' in r['content'][0]['text']


def test_recarga_real_troca_o_modulo(monkeypatch):
    """Arquivo do motor mais novo que a carga: o MCP reimporta calcmetal e passa a usar o modulo novo."""
    import sys
    import servidor as SV
    SV.recarregar_motor()                              # referencia
    antigo = sys.modules['calcmetal.secoes']
    monkeypatch.setattr(SV, '_ARQS_MOTOR', SV._mtime_motor() - 10)
    assert MCP._motor_atual() is True
    assert sys.modules['calcmetal.secoes'] is not antigo
    assert MCP._motor_atual() is False                 # sem mudanca nova, nao recarrega de novo


def _erro(nome, **args):
    r = MCP.tratar({'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': {'name': nome, 'arguments': args}})
    assert r['isError']
    return r['content'][0]['text']


def test_dividir_barra_valida_entrada():
    chamar('novo_modelo')
    chamar('adicionar_barras', barras=[{'de': [0, 0, 0], 'para': [3, 0, 0], 'secao': 'U 100x50x2'}])
    assert 'fora do intervalo' in _erro('dividir_barra', id=1, posicoes=[1.5])
    assert 'fora do intervalo' in _erro('dividir_barra', id=1, posicoes=[0])
    assert 'repetidas' in _erro('dividir_barra', id=1, posicoes=[0.5, 0.5])
    assert 'inteiro' in _erro('dividir_barra', id=1, partes=1)
    assert 'inteiro' in _erro('dividir_barra', id=1, partes=2.5)
    assert len(chamar('ler_modelo', completo=True)['barras']) == 1        # modelo intacto
    chamar('dividir_barra', id=1, posicoes=[0.6, 0.3])
    assert len(chamar('ler_modelo', completo=True)['barras']) == 3


def test_editar_barras_remover_campos():
    chamar('novo_modelo')
    chamar('adicionar_barras', barras=[{'de': [0, 0, 0], 'para': [3, 0, 0], 'secao': 'U 100x50x2'}])
    chamar('editar_barras', ids=[1], camada='A', flambagem={'Lz': 1.5, 'Lt': 1.5})
    chamar('editar_barras', ids=[1], camada=None, remover=['flambagem.Lz'])   # null nao apaga
    b = chamar('ler_modelo', completo=True)['barras'][0]
    assert b['camada'] == 'A' and b['flambagem'] == {'Lt': 1.5}
    chamar('editar_barras', ids=[1], remover=['camada', 'flambagem'])
    b = chamar('ler_modelo', completo=True)['barras'][0]
    assert 'camada' not in b and 'flambagem' not in b
    assert 'nao removivel' in _erro('editar_barras', ids=[1], remover=['secao'])
