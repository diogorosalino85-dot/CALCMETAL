"""Testes de BIM IFC 4, Comparativo de Revisoes e Nesting 2D de Chapas."""
import base64
import pytest

from calcmetal.bim_ifc import exportar_ifc, importar_ifc
from calcmetal.revisoes import extrair_metricas, comparar_revisoes
from calcmetal.nesting import gerar_nesting
from calcmetal.arquivo import de_dict
from calcmetal import geradores
import calcular
import servidor


def test_ifc4_exportar_e_reimportar():
    md = geradores.portico_concreto({'vao': 5.0, 'pe_direito': 3.2, 'pavimentos': 1})
    m = de_dict(md)
    r = calcular.executar(m, 'teste_ifc')
    assert not r.get('erro')

    ifc_bytes = exportar_ifc(md, m, r)
    assert b'ISO-10303-21' in ifc_bytes
    assert b'IFC4' in ifc_bytes
    assert b'IFCCOLUMN' in ifc_bytes or b'IfcColumn' in ifc_bytes
    assert b'IFCBEAM' in ifc_bytes or b'IfcBeam' in ifc_bytes

    imp = importar_ifc(ifc_bytes)
    assert imp['modelo'] is not None
    assert imp['resumo']['barras'] == len(m.barras)
    assert imp['resumo']['nos'] == len(m.nos)


def test_revisoes_comparar_deltas():
    md0 = geradores.portico_concreto({'vao': 5.0, 'pe_direito': 3.0, 'pavimentos': 1})
    m0 = de_dict(md0)
    r0 = calcular.executar(m0, 'R0')
    met0 = extrair_metricas(md0, m0, r0, nome='R0')

    # Revisao R1 com concreto mais esbelto (menor volume)
    md1 = {**md0, 'barras': [{**b, 'secao': 'CONC 200x350'} for b in md0['barras']]}
    m1 = de_dict(md1)
    r1 = calcular.executar(m1, 'R1')
    met1 = extrair_metricas(md1, m1, r1, nome='R1')

    comp = comparar_revisoes([met0, met1])
    assert comp['base'] == 'R0'
    assert len(comp['comparacoes']) == 2
    assert comp['comparacoes'][1]['deltas']['volume_concreto_m3']['abs'] < 0
    assert len(comp['recomendacoes']) >= 1


def test_nesting_2d_nao_sobreposicao_svg_dxf():
    pecas = [
        {'nome': 'CH-BASE', 'w_mm': 350, 'h_mm': 350, 't_mm': 12.7, 'qtd': 6},
        {'nome': 'CH-GUSSET', 'w_mm': 280, 'h_mm': 220, 't_mm': 9.5, 'qtd': 10},
        {'nome': 'ENRIJ', 'w_mm': 180, 'h_mm': 90, 't_mm': 9.5, 'qtd': 12},
    ]
    res = gerar_nesting(pecas, largura_chapa_mm=1200, altura_chapa_mm=3000, kerf_mm=4.0, margem_mm=10.0)
    assert res['resumo']['n_chapas_total'] >= 2
    assert 0 < res['resumo']['aproveitamento_pct'] <= 100.0
    assert not res['nao_couberam']
    assert '<svg' in res['svg']
    assert 'SECTION' in res['dxf'] and 'CORTE_PECA' in res['dxf']

    # Confere nao-sobreposicao em cada chapa
    for g in res['grupos']:
        for ch in g['chapas']:
            ps = ch['pecas']
            for i in range(len(ps)):
                a = ps[i]
                assert a['x'] >= 0 and a['y'] >= 0
                assert a['x'] + a['w'] <= ch['largura_mm'] + 1e-6
                assert a['y'] + a['h'] <= ch['altura_mm'] + 1e-6
                for j in range(i + 1, len(ps)):
                    b = ps[j]
                    sep_x = (a['x'] + a['w'] <= b['x'] + 1e-6) or (b['x'] + b['w'] <= a['x'] + 1e-6)
                    sep_y = (a['y'] + a['h'] <= b['y'] + 1e-6) or (b['y'] + b['h'] <= a['y'] + 1e-6)
                    assert sep_x or sep_y, f'Sobreposicao entre {a} e {b}'


def test_endpoints_servidor_helpers():
    laje = servidor.api_laje_dkmq({'lx_m': 4.0, 'ly_m': 4.0, 'h_mm': 120, 'q_kNm2': 8.0})
    assert laje['esforcos']['w_max_mm'] > 0

    ns = servidor.api_nesting({'pecas': [{'nome': 'P1', 'w_mm': 300, 'h_mm': 300, 't_mm': 12.7, 'qtd': 4}]})
    assert ns['resumo']['n_chapas_total'] == 1

    md = geradores.portico_concreto({'vao': 4.0, 'pe_direito': 3.0, 'pavimentos': 1})
    exp = servidor.api_bim_exportar_ifc(md)
    assert exp['tamanho_bytes'] > 500
    imp = servidor.api_bim_importar_ifc(exp['ifc_b64'])
    assert imp['resumo']['barras'] >= 3
