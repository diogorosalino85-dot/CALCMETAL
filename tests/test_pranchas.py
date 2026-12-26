"""Testes do motor unificado de pranchas ABNT (DXF, SVG, PDF) e endpoints HTTP."""
import base64
import io
import json
import threading
import urllib.request
import xml.etree.ElementTree as ET

import ezdxf
import pymupdf as fitz
import pytest

from calcmetal import geradores, pranchas as PR
from calcmetal.arquivo import de_dict
import calcular
import servidor


def _rodar(modelo_dict):
    m = de_dict(modelo_dict)
    r = calcular.executar(m, modelo_dict.get('descricao', 'teste'))
    assert 'erro' not in r
    return m, r


def test_pranchas_concreto_dxf_svg_pdf():
    d = geradores.portico_concreto({'vaos': 2, 'comprimento_vao': 5.0, 'pavimentos': 1, 'concreto': 'C25'})
    m, r = _rodar(d)
    prs = PR.gerar_pranchas(d, m, r, {'formato': 'A3', 'carimbo': {'projeto': 'Ed. Teste', 'crea': 'CREA-SP 12345'}})
    tipos = {p.tipo for p in prs}
    assert 'concreto_vigas' in tipos
    assert 'concreto_pilares' in tipos

    # DXF valido lido pelo ezdxf
    dxf_txt = PR.exportar_dxf(prs)
    doc = ezdxf.read(io.StringIO(dxf_txt))
    layers = {l.dxf.name for l in doc.layers}
    assert {'FORMAS_CONC', 'ARM_LONG', 'ARM_ESTRIBO', 'CARIMBO', 'COTAS', 'TABELAS'}.issubset(layers)
    msp = doc.modelspace()
    assert len(msp) > 50
    textos = ' '.join(e.dxf.text for e in msp.query('TEXT'))
    assert 'QUADRO DE FERROS' in textos
    assert 'Ed. Teste' in textos

    # SVG XML bem formado com grupos interativos
    for p in prs:
        svg = PR.exportar_svg(p)
        root = ET.fromstring(svg)
        assert root.tag.endswith('svg')
        assert 'data-barra="' in svg

    # PDF vetorial multipagina
    pdf_bytes = PR.exportar_pdf(prs)
    pdf_doc = fitz.open(stream=pdf_bytes, filetype='pdf')
    assert pdf_doc.page_count == len(prs)
    # A3 paisagem = 420 x 297 mm -> ~1190.5 x 841.9 pt
    assert abs(pdf_doc[0].rect.width - 420.0 * 72.0 / 25.4) < 1.0
    assert abs(pdf_doc[0].rect.height - 297.0 * 72.0 / 25.4) < 1.0
    pdf_doc.close()


def test_pranchas_estrutura_mista_e_metalica():
    d = geradores.estrutura_mista({'vao': 8.0, 'concreto': 'C30'})
    m, r = _rodar(d)
    prs = PR.gerar_pranchas(d, m, r, {'formato': 'A2'})
    tipos = {p.tipo for p in prs}
    assert 'concreto_pilares' in tipos
    assert 'vigas_mistas' in tipos
    assert 'metalica' in tipos

    dxf_txt = PR.exportar_dxf(prs)
    doc = ezdxf.read(io.StringIO(dxf_txt))
    layers = {l.dxf.name for l in doc.layers}
    assert {'ACO_PERFIL', 'STUD_BOLT', 'ARM_LONG', 'CARIMBO'}.issubset(layers)

    for p in prs:
        ET.fromstring(PR.exportar_svg(p))

    pdf_bytes = PR.exportar_pdf(prs)
    pdf_doc = fitz.open(stream=pdf_bytes, filetype='pdf')
    assert pdf_doc.page_count == len(prs)
    pdf_doc.close()


def test_pranchas_galpao_metalico():
    d = geradores.galpao({'vao': 12.0, 'pe_direito': 5.0})
    m, r = _rodar(d)
    prs = PR.gerar_pranchas(d, m, r, {'formato': 'A3'})
    assert len(prs) == 1
    assert prs[0].tipo == 'metalica'
    dxf_txt = PR.exportar_dxf(prs)
    doc = ezdxf.read(io.StringIO(dxf_txt))
    textos = ' '.join(e.dxf.text for e in doc.modelspace().query('TEXT'))
    assert 'LISTA DE MATERIAL' in textos


def test_endpoints_http_pranchas_e_materiais():
    srv = servidor.Servidor(('127.0.0.1', 0), servidor.Manipulador)
    porta = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    try:
        base = f'http://127.0.0.1:{porta}'

        def get(path):
            with urllib.request.urlopen(base + path, timeout=10) as resp:
                return json.loads(resp.read().decode('utf-8'))

        def post(path, payload):
            req = urllib.request.Request(
                base + path,
                data=json.dumps(payload).encode('utf-8'),
                headers={'Content-Type': 'application/json'},
                method='POST',
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                return json.loads(resp.read().decode('utf-8'))

        mats = get('/api/materiais')
        assert mats['ok'] is True
        assert 'C25' in mats['concretos']
        assert 'CA-50' in mats['armaduras']

        gen = post('/api/gerar', {'tipo': 'estrutura_mista', 'params': {'vao': 8.0}})
        assert gen['ok'] is True
        modelo = gen['modelo']

        calc = post('/api/calcular', {'modelo': modelo})
        assert calc['ok'] is True

        pr_r = post('/api/pranchas', {'modelo': modelo, 'opcoes': {'formato': 'A3'}})
        assert pr_r['ok'] is True
        assert pr_r['resumo_global']['n_pranchas'] >= 3
        for p in pr_r['pranchas']:
            ET.fromstring(p['svg'])

        dxf_r = post('/api/pranchas/dxf', {'modelo': modelo, 'opcoes': {'formato': 'A3'}})
        assert dxf_r['ok'] is True
        ezdxf.read(io.StringIO(dxf_r['dxf']))

        pdf_r = post('/api/pranchas/pdf', {'modelo': modelo, 'opcoes': {'formato': 'A3'}})
        assert pdf_r['ok'] is True
        raw = base64.b64decode(pdf_r['pdf_b64'])
        assert raw[:4] == b'%PDF'
    finally:
        srv.shutdown()
        srv.server_close()
