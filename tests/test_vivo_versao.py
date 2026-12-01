"""Correcao 10: controle de versao otimista em /api/vivo.
publicar com versao_base velha -> 409; o MCP rele (obter) e reaplica a ferramenta."""
import json, os, sys, threading

import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
import servidor  # noqa: E402
import mcp_calcmetal as MC  # noqa: E402
from test_servidor_seguranca import _req  # noqa: E402


@pytest.fixture()
def srv():
    servidor.VIVO.update({'versao': 0, 'modelo': None, 'origem': '', 'arq': None, 'calcular': False})
    s = servidor.Servidor(('127.0.0.1', 0), servidor.Manipulador)
    t = threading.Thread(target=s.serve_forever, daemon=True)
    t.start()
    yield s.server_address[1]
    s.shutdown()
    s.server_close()


def _vivo(porta):
    _, b = _req(porta, 'GET', '/api/vivo?desde=-1')
    return json.loads(b)


def test_base_atual_aceita(srv):
    r, b = _req(srv, 'POST', '/api/vivo', {'modelo': {'nos': [1]}, 'origem': 'ui', 'versao_base': 0})
    assert r.status == 200 and json.loads(b)['versao'] == 1


def test_base_velha_409_sem_alterar(srv):
    _req(srv, 'POST', '/api/vivo', {'modelo': {'nos': [1]}, 'origem': 'ui', 'versao_base': 0})
    r, b = _req(srv, 'POST', '/api/vivo', {'modelo': {'nos': [2]}, 'origem': 'claude', 'versao_base': 0})
    j = json.loads(b)
    assert r.status == 409 and j['conflito'] and j['versao'] == 1
    v = _vivo(srv)
    assert v['versao'] == 1 and v['modelo'] == {'nos': [1]}


def test_sem_base_e_so_calcular_continuam_aceitos(srv):
    _req(srv, 'POST', '/api/vivo', {'modelo': {'nos': [1]}, 'origem': 'ui'})
    r, _ = _req(srv, 'POST', '/api/vivo', {'modelo': {'nos': [3]}, 'origem': 'ui'})
    assert r.status == 200
    r, _ = _req(srv, 'POST', '/api/vivo', {'modelo': None, 'origem': 'claude', 'calcular': True, 'versao_base': 0})
    assert r.status == 200


def test_mcp_rele_e_reaplica(srv, monkeypatch, tmp_path):
    url = f'http://127.0.0.1:{srv}'
    monkeypatch.setattr(MC, '_url', lambda: url)
    monkeypatch.setattr(MC, 'ARQ_LOCAL', str(tmp_path / 'm.json'))
    monkeypatch.setattr(MC, 'PASTA', str(tmp_path))
    MC.ESTADO.update({'modelo': None, 'arq': None, 'versao': None})
    _req(srv, 'POST', '/api/vivo', {'modelo': {'nos': [], 'x': 'ui0'}, 'origem': 'ui'})   # versao 1

    chamadas = []

    def ferramenta(_a):
        m = dict(MC.obter())
        chamadas.append(m.get('x'))
        if len(chamadas) == 1:   # a interface publica entre a leitura e a escrita do Claude
            _req(srv, 'POST', '/api/vivo', {'modelo': {'nos': [], 'x': 'ui1'}, 'origem': 'ui'})
        m['y'] = 'claude'
        MC.publicar(m, validar=False)
        return {'ok': True}

    monkeypatch.setitem(MC.POR_NOME, 'teste_conflito', ('teste_conflito', '', {}, [], ferramenta))
    out = MC.tratar({'method': 'tools/call', 'id': 1, 'params': {'name': 'teste_conflito', 'arguments': {}}})
    assert out['isError'] is False
    assert chamadas == ['ui0', 'ui1']                 # releu a versao nova
    v = _vivo(srv)
    assert v['modelo'] == {'nos': [], 'x': 'ui1', 'y': 'claude'} and v['origem'] == 'claude'
