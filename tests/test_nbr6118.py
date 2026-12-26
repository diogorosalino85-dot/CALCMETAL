"""Testes unitarios e normativos - ABNT NBR 6118:2023 (vigas e pilares)."""
import math
import pytest

from calcmetal.dimensionamento import nbr6118
from calcmetal.dimensionamento.secao_integracao import disponiveis, propriedades_retangulo_fem


def test_flexao_simples_retangular_analitica():
    # Viga b=200 mm, h=500 mm, d=450 mm, C25, CA-50, Md = 100 kN.m
    # Calculo manual:
    # fcd = 25/1.4/10 = 1.7857 kN/cm2, fyd = 500/1.15/10 = 43.4783 kN/cm2
    # kmd = 10000 / (20 * 45^2 * 0.85 * 1.7857) = 0.16266
    # kx = (1 - sqrt(1 - 2*0.16266)) / 0.8 = 0.2242
    # z = 45 * (1 - 0.4*0.2242) = 40.96 cm
    # As = 10000 / (40.96 * 43.4783) = 5.615 cm2
    r = nbr6118.flexao_simples_retangular(100.0, 200.0, 500.0, 450.0, fck_mpa=25.0, fyk_mpa=500.0)
    assert not r['dupla']
    assert r['xi'] <= 0.45
    assert r['As_cm2'] == pytest.approx(5.615, rel=0.02)
    assert r['As_linha_cm2'] == 0.0


def test_flexao_armadura_dupla():
    # Momento elevado para forcar x/d > 0.45 (armadura dupla)
    r = nbr6118.flexao_simples_retangular(260.0, 200.0, 500.0, 450.0, fck_mpa=25.0, fyk_mpa=500.0, d_linha_mm=40.0)
    assert r['dupla'] is True
    assert r['As_linha_cm2'] > 0.5
    assert r['As_cm2'] > r['As_linha_cm2']


def test_flexao_armadura_minima():
    # Momento pequeno -> rege As_min = 0.15% * 20 * 50 = 1.50 cm2 (C25, Tabela 17.3)
    r = nbr6118.flexao_simples_retangular(5.0, 200.0, 500.0, 450.0, fck_mpa=25.0, fyk_mpa=500.0)
    assert r['As_min_cm2'] == pytest.approx(1.50, rel=0.01)
    assert r['As_cm2'] == pytest.approx(1.50, rel=0.01)


def test_flexao_secao_t_mesa_comprimida():
    r_ret = nbr6118.flexao_simples_retangular(120.0, 200.0, 500.0, 450.0, fck_mpa=30.0)
    r_t = nbr6118.flexao_simples_t(120.0, bf_mm=600.0, hf_mm=120.0, bw_mm=200.0, h_mm=500.0, d_mm=450.0, fck_mpa=30.0)
    assert r_t['secao_T_mesa'] is True
    # Com mesa larga a linha neutra sobe -> braco z maior -> As ligeiramente menor
    assert r_t['As_cm2'] < r_ret['As_cm2']


def test_cisalhamento_modelo_i():
    c = nbr6118.cisalhamento_modelo_i(120.0, bw_mm=200.0, d_mm=450.0, fck_mpa=25.0, fyk_est_mpa=500.0)
    assert c['VRd2_kN'] > 300.0
    assert c['razao_biela'] < 1.0
    assert c['Asw_s_cm2_m'] > c['Asw_s_min_cm2_m']
    assert 70.0 <= c['s_max_mm'] <= 300.0


def test_dimensionar_viga_completo_e_detalhamento():
    v = nbr6118.dimensionar_viga(
        L_m=5.0, b_mm=200.0, h_mm=500.0, fck_mpa=25.0,
        M_pos_kNm=95.0, M_neg_esq_kNm=35.0, M_neg_dir_kNm=35.0,
        V_esq_kN=75.0, V_meio_kN=25.0, V_dir_kN=75.0,
        cob_mm=30.0, caa='II',
        flecha_elastica_m=0.004, Ma_els_kNm=60.0, barra_id=3,
    )
    assert v['long_pos']['As_ef_cm2'] >= v['flexao_pos']['As_cm2'] - 1e-6
    assert v['long_neg']['As_ef_cm2'] >= v['flexao_neg']['As_cm2'] - 1e-6
    assert v['estribos']['n_total'] > 10
    assert v['volume_concreto_m3'] == pytest.approx(0.50, rel=1e-3)
    assert v['peso_aco_kg'] > 20.0
    assert len(v['posicoes']) >= 3
    assert v['els_concreto']['flecha_total_m'] > v['els_concreto']['flecha_imediata_m']
    assert v['razoes']['biela comprimida (VSd/VRd2)'] < 1.0


def test_dimensionar_viga_pele_acima_600mm():
    v = nbr6118.dimensionar_viga(
        L_m=6.0, b_mm=250.0, h_mm=700.0, fck_mpa=30.0,
        M_pos_kNm=180.0, M_neg_esq_kNm=0.0, M_neg_dir_kNm=0.0,
        V_esq_kN=120.0, V_meio_kN=40.0, V_dir_kN=120.0,
    )
    assert v['pele'] is not None
    assert any(p['pos'] == 'N4' for p in v['posicoes'])


def test_dimensionar_pilar_retangular_e_circular():
    # Pilar retangular moderado
    p_low = nbr6118.dimensionar_pilar(
        L_m=3.0, b_mm=250.0, h_mm=400.0, fck_mpa=30.0,
        esforcos_comb=[{'comb': 'ELU01', 'N_kN': -400.0, 'My_kNm': 15.0, 'Mz_kNm': 8.0}],
        barra_id=1,
    )
    # Pilar retangular fortemente solicitado -> exige mais armadura
    p_high = nbr6118.dimensionar_pilar(
        L_m=3.0, b_mm=250.0, h_mm=400.0, fck_mpa=30.0,
        esforcos_comb=[{'comb': 'ELU01', 'N_kN': -1200.0, 'My_kNm': 95.0, 'Mz_kNm': 35.0}],
        barra_id=2,
    )
    assert p_low['razoes']['flexo-compressao obliqua'] <= 1.0
    assert p_low['lambda_max'] <= 90.0
    assert p_low['long']['As_ef_cm2'] >= p_low['As_min_cm2'] - 1e-6
    assert p_high['long']['As_ef_cm2'] > p_low['long']['As_ef_cm2']
    assert p_high['peso_aco_kg'] > p_low['peso_aco_kg']

    # Pilar circular
    p_circ = nbr6118.dimensionar_pilar(
        L_m=3.0, b_mm=400.0, h_mm=400.0, fck_mpa=30.0,
        esforcos_comb=[{'comb': 'ELU01', 'N_kN': -600.0, 'My_kNm': 25.0, 'Mz_kNm': 15.0}],
        tipo_secao='CCirc', d_mm=400.0, barra_id=5,
    )
    assert p_circ['razoes']['flexo-compressao obliqua'] <= 1.0
    assert len(p_circ['long']['barras_yz']) == p_circ['long']['n']


def test_pilar_esbelto_acima_90_avisa():
    p = nbr6118.dimensionar_pilar(
        L_m=6.0, b_mm=150.0, h_mm=300.0, fck_mpa=25.0,
        esforcos_comb=[{'comb': 'ELU01', 'N_kN': -200.0, 'My_kNm': 5.0, 'Mz_kNm': 5.0}],
    )
    assert p['lambda_max'] > 90.0
    assert p['razoes']['esbeltez lambda <= 90'] > 1.0
    assert any('90' in a for a in p['avisos'])


def test_integracao_opcional_sectionproperties():
    disp = disponiveis()
    if not disp['sectionproperties']:
        pytest.skip('sectionproperties nao instalado')
    props = propriedades_retangulo_fem(200.0, 500.0, mesh_size=50.0)
    assert props['A_m2'] == pytest.approx(0.10, rel=0.01)
    assert props['Iy_m4'] == pytest.approx(0.2 * 0.5 ** 3 / 12.0, rel=0.02)
