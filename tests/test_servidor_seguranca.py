"""Protecoes do servidor local contra paginas de outros sites (Host, Origin, Content-Type),
pagina do relatorio isolada por CSP e restricao de caminho do .lsf.
Sobe um servidor proprio numa porta livre, sem gravar .servidor_url."""
import http.client, json, os, sys, threading

import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
import servidor  # noqa: E402


@pytest.fixture(scope='module')
def srv():
    s = servidor.Servidor(('127.0.0.1', 0), servidor.Manipulador)
    t = threading.Thread(target=s.serve_forever, daemon=True)
    t.start()
    yield s.server_address[1]
    s.shutdown()
    s.server_close()


def _req(porta, metodo, caminho, corpo=None, cabecalhos=None):
    c = http.client.HTTPConnection('127.0.0.1', porta, timeout=10)
    h = {'Host': f'127.0.0.1:{porta}'}
    if corpo is not None:
        h['Content-Type'] = 'application/json'
    h.update(cabecalhos or {})
    dados = None if corpo is None else json.dumps(corpo).encode('utf-8')
    c.putrequest(metodo, caminho, skip_host=True, skip_accept_encoding=True)
    for k, v in h.items():
        if v is not None:
            c.putheader(k, v)
    if dados is not None:
        c.putheader('Content-Length', str(len(dados)))
    c.endheaders(dados)
    r = c.getresponse()
    corpo_r = r.read()
    c.close()
    return r, corpo_r


def test_get_e_post_da_propria_interface(srv):
    r, b = _req(srv, 'GET', '/api/vivo?desde=-1')
    assert r.status == 200 and json.loads(b)['ok']
    r, b = _req(srv, 'POST', '/api/vivo', {'modelo': {'nos': []}, 'origem': 'ui'},
                {'Origin': f'http://127.0.0.1:{srv}', 'Sec-Fetch-Site': 'same-origin'})
    assert r.status == 200 and json.loads(b)['ok']


def test_post_sem_origin_como_o_mcp(srv):
    r, b = _req(srv, 'POST', '/api/vivo', {'modelo': None, 'origem': 'claude'})
    assert r.status == 200 and json.loads(b)['ok']


def test_localhost_aceito(srv):
    r, _ = _req(srv, 'GET', '/api/vivo?desde=-1', cabecalhos={'Host': f'localhost:{srv}'})
    assert r.status == 200


@pytest.mark.parametrize('host', ['evil.example.com', 'evil.example.com:80', '127.0.0.1:1', ''])
def test_host_estranho_recusado(srv, host):
    r, b = _req(srv, 'GET', '/api/vivo?desde=-1', cabecalhos={'Host': host})
    assert r.status == 403 and not json.loads(b)['ok']


@pytest.mark.parametrize('origem', ['http://evil.example.com', 'null', 'http://127.0.0.1:1'])
def test_origin_de_outro_site_recusado(srv, origem):
    r, b = _req(srv, 'POST', '/api/vivo', {'modelo': {'nos': []}, 'origem': 'x'}, {'Origin': origem})
    assert r.status == 403


def test_cross_site_recusado(srv):
    r, _ = _req(srv, 'POST', '/api/vivo', {'modelo': None}, {'Sec-Fetch-Site': 'cross-site'})
    assert r.status == 403


def test_post_sem_json_recusado(srv):
    # form/text-plain de outra pagina nao passa por preflight: precisa ser recusado
    r, _ = _req(srv, 'POST', '/api/vivo', {'modelo': None}, {'Content-Type': 'text/plain'})
    assert r.status == 403


def test_vivo_inalterado_apos_recusa(srv):
    _, b = _req(srv, 'GET', '/api/vivo?desde=-1')
    v0 = json.loads(b)['versao']
    _req(srv, 'POST', '/api/vivo', {'modelo': {'nos': [1]}}, {'Origin': 'http://evil.example.com'})
    _, b = _req(srv, 'GET', '/api/vivo?desde=-1')
    assert json.loads(b)['versao'] == v0


def test_relatorio_temp_isolado_por_csp(srv):
    html = '<html><body><script>fetch("/api/vivo")</script>ok</body></html>'
    r, _ = _req(srv, 'POST', '/api/relatorio_temp', {'html': html})
    assert r.status == 200
    r, b = _req(srv, 'GET', '/relatorio_temp')
    csp = r.getheader('Content-Security-Policy') or ''
    assert 'sandbox' in csp and 'allow-same-origin' not in csp and "connect-src 'none'" in csp
    assert b.decode('utf-8') == html          # o relatorio continua sendo servido como HTML


def test_relatorio_temp_tipo_invalido(srv):
    _, b = _req(srv, 'POST', '/api/relatorio_temp', {'html': 123})
    assert json.loads(b)['ok'] is False


def test_estatico_fora_de_web(srv):
    r, _ = _req(srv, 'GET', '/../servidor.py')
    assert r.status == 404
    r, _ = _req(srv, 'GET', '/index.html')
    assert r.status == 200


def test_caminho_lsf(tmp_path, monkeypatch):
    monkeypatch.setattr(servidor, 'LSF_MRU', str(tmp_path / 'nao_existe.mru'))
    with pytest.raises(ValueError, match='lsf'):
        servidor._caminho_lsf(os.path.join(RAIZ, 'servidor.py'))      # extensao errada
    with pytest.raises(ValueError, match='encontrado'):
        servidor._caminho_lsf(str(tmp_path / 'falta.lsf'))
    with pytest.raises(ValueError):
        servidor._caminho_lsf('')
    # pasta fora das permitidas
    fora = tmp_path / 'x.lsf'
    fora.write_text('TEXT4\n', encoding='cp1252')
    monkeypatch.setenv('USERPROFILE', str(tmp_path / 'outro_usuario'))
    monkeypatch.setattr(servidor, 'RAIZ', str(tmp_path / 'outro_projeto'))
    monkeypatch.delenv('CALCMETAL_PASTAS_LSF', raising=False)
    with pytest.raises(ValueError, match='Pasta nao permitida'):
        servidor._caminho_lsf(str(fora))
    # liberada pela variavel de ambiente
    monkeypatch.setenv('CALCMETAL_PASTAS_LSF', str(tmp_path))
    assert servidor._caminho_lsf(str(fora)) == os.path.realpath(str(fora))
    # liberada por estar nos recentes do mCalcLSF
    monkeypatch.delenv('CALCMETAL_PASTAS_LSF')
    mru = tmp_path / 'Lsf.mru'
    mru.write_text(str(fora) + '\n', encoding='cp1252')
    monkeypatch.setattr(servidor, 'LSF_MRU', str(mru))
    assert servidor._caminho_lsf(f'"{fora}"') == os.path.realpath(str(fora))


def test_post_recusado_com_corpo_grande_recebe_a_resposta(srv):
    """Sem ler o corpo, o Windows derrubava a conexao e o cliente nao via o 403."""
    for _ in range(10):
        r, b = _req(srv, 'POST', '/api/vivo', {'modelo': 'x' * 300000}, {'Origin': 'http://evil.example.com'})
        assert r.status == 403 and not json.loads(b)['ok']


def test_post_recusado_que_nao_envia_o_corpo_nao_prende_o_servidor(srv):
    import socket, time
    t0 = time.monotonic()
    with socket.create_connection(('127.0.0.1', srv), timeout=10) as s:
        s.sendall(f'POST /api/vivo HTTP/1.1\r\nHost: 127.0.0.1:{srv}\r\nOrigin: http://evil.example.com\r\n'
                  'Content-Type: application/json\r\nContent-Length: 999999999\r\n\r\n'.encode())
        assert b' 403 ' in s.recv(4096)
    assert time.monotonic() - t0 < 5
