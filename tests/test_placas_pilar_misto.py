"""Testes de Lajes Bidirecionais (DKMQ/MITC4) e Pilares Mistos (NBR 8800:2024 Anexo M)."""
import math
import pytest

from calcmetal.placas import analisar_laje_dkmq
from calcmetal import secoes as S
from calcmetal.dimensionamento.nbr8800_pilares_mistos import resistencias_pilar_misto
from calcmetal.arquivo import de_dict
import calcular
import servidor


def _navier_w_max(lx, ly, h, q, E_kPa, nu=0.20, n_terms=15):
    """Solucao analitica de Navier para placa retangular simplesmente apoiada."""
    D = E_kPa * h ** 3 / (12.0 * (1.0 - nu ** 2))
    w = 0.0
    for m in range(1, n_terms, 2):
        for n in range(1, n_terms, 2):
            a_mn = 16.0 * q / (math.pi ** 6 * D * m * n * ((m / lx) ** 2 + (n / ly) ** 2) ** 2)
            w += a_mn * math.sin(m * math.pi / 2.0) * math.sin(n * math.pi / 2.0)
    return w * 1000.0  # mm


def test_laje_dkmq_vs_navier():
    res = analisar_laje_dkmq(lx_m=4.0, ly_m=4.0, h_mm=120.0, q_kNm2=10.0, fck_mpa=25.0,
                             apoios=('art', 'art', 'art', 'art'), nx=10, ny=10)
    E_kPa = res['materiais']['Ecs_mpa'] * 1000.0
    w_nav = _navier_w_max(4.0, 4.0, 0.12, 10.0, E_kPa, nu=0.20)
    w_fem = res['esforcos']['w_max_mm']
    erro_rel = abs(w_fem - w_nav) / w_nav
    assert erro_rel < 0.08, f'FEM={w_fem:.3f} vs Navier={w_nav:.3f} (erro={erro_rel:.2%})'
    assert res['esforcos']['mx_pos_kNm_m'] > 0
    assert res['esforcos']['my_pos_kNm_m'] > 0
    assert '<svg' in res['svg_w'] and '<svg' in res['svg_mx']


def test_laje_dkmq_engastada_menor_flecha():
    art = analisar_laje_dkmq(4.0, 5.0, 120.0, 8.0, apoios=('art', 'art', 'art', 'art'), nx=8, ny=8)
    eng = analisar_laje_dkmq(4.0, 5.0, 120.0, 8.0, apoios=('eng', 'eng', 'eng', 'eng'), nx=8, ny=8)
    assert eng['esforcos']['w_max_mm'] < art['esforcos']['w_max_mm'] * 0.55
    assert eng['esforcos']['mx_neg_kNm_m'] > 0


def test_pilar_misto_preenchido_box_e_tubo():
    s_box = S.por_nome('PMISTA BOX 200x200x6.3 C30')
    assert s_box.tipo == 'PMistoP'
    pm_box = resistencias_pilar_misto(s_box, fy_mpa=345.0, Ly=3.5, Lz=3.5)
    assert 0.2 <= pm_box['delta'] <= 0.9
    assert pm_box['NRd_kN'] > 800.0
    assert len(pm_box['curva_NM_y']) >= 10

    s_tubo = S.por_nome('PMISTA TUBO 219x6.3 C30')
    assert s_tubo.tipo == 'PMistoP'
    pm_tubo = resistencias_pilar_misto(s_tubo, fy_mpa=345.0, Ly=3.5, Lz=3.5)
    assert pm_tubo['alpha_c'] == 0.95
    assert pm_tubo['NRd_kN'] > 700.0


def test_pilar_misto_revestido_e_integracao_api_calcular():
    modelo = {
        'descricao': 'Pilar misto teste',
        'nos': [
            {'id': 1, 'x': 0, 'y': 0, 'z': 0, 'apoio': 'engaste'},
            {'id': 2, 'x': 0, 'y': 0, 'z': 3.5, 'apoio': 'livre'},
        ],
        'barras': [
            {'id': 1, 'ni': 1, 'nf': 2, 'secao': 'PMISTA_REV W 200 x 35.9 + 350x350 C30', 'material': 'A572-50'},
        ],
        'materiais': {
            'A572-50': {'E': 200000000.0, 'G': 77000000.0, 'fy': 345000.0, 'fu': 450000.0, 'gamma': 78.5},
        },
        'casos': ['PP', 'CP'],
        'peso_proprio': 'PP',
        'acoes': {
            'PP': {'natureza': 'permanente', 'categoria': 'metalica'},
            'CP': {'natureza': 'permanente', 'categoria': 'geral'},
        },
        'cargas_nodais': [{'caso': 'CP', 'no': 2, 'F': [5.0, 0.0, -400.0]}],
        'cargas_barras': [],
        'gerar_combinacoes': True,
    }
    m = de_dict(modelo)
    r = calcular.executar(m, 'teste_pm')
    assert not r.get('erro')
    d1 = r['dim'][1]
    assert d1['norma'] == 'NBR 8800 (Pilar Misto)'
    assert d1['pilar_misto']['NRd_kN'] > 1000.0
    assert d1['razao'] > 0 and d1['razao'] < 1.0

    api_r = servidor.api_calcular(modelo)
    assert api_r['ok'] is True
    assert 'pilar_misto' in api_r['dim']['1'] or 'pilar_misto' in api_r['dim'][1]
