"""Testes unitarios - Vigas Mistas Aco-Concreto ABNT NBR 8800:2024 Anexo L."""
import pytest

from calcmetal import secoes as S, materiais
from calcmetal.dimensionamento import nbr8800_mistas as NM


def test_secao_viga_mista_homogeneizada():
    sec_a = S.por_nome('W 250 x 32.7')
    sec_m = S.por_nome('VMISTA W 250 x 32.7 + 120x1500 C25')
    assert sec_m.tipo == 'VMista'
    assert sec_m.Iy > sec_a.Iy * 2.0
    assert sec_m.massa > sec_a.massa
    assert sec_m.meta['hf_mm'] == 120.0
    assert sec_m.meta['bf_mm'] == 1500.0


def test_resistencia_stud_bolt():
    q25 = NM.resistencia_stud_kN(d_cs_mm=19.0, fck_mpa=25.0)
    q35 = NM.resistencia_stud_kN(d_cs_mm=19.0, fck_mpa=35.0)
    assert 50.0 < q25 < 110.0
    assert q35 >= q25


def test_momento_positivo_interacao_completa_vs_parcial():
    sec_a = S.por_nome('W 250 x 32.7')
    mat_a = materiais.material('ASTM A572 GR50')
    ms_comp = NM.dimensionar_viga_mista(
        L_m=8.0, sec_aco=sec_a, mat_aco=mat_a, hf_mm=120.0, bf_mm=1500.0,
        fck_mpa=25.0, M_pos_kNm=220.0, V_max_kN=110.0,
        flecha_elastica_m=0.012, I_tr_m4=sec_a.Iy * 3.2,
        overrides={'eta_i': 1.0},
    )
    ms_parc = NM.dimensionar_viga_mista(
        L_m=8.0, sec_aco=sec_a, mat_aco=mat_a, hf_mm=120.0, bf_mm=1500.0,
        fck_mpa=25.0, M_pos_kNm=220.0, V_max_kN=110.0,
        flecha_elastica_m=0.012, I_tr_m4=sec_a.Iy * 3.2,
        overrides={'eta_i': 0.6},
    )
    assert ms_parc['MRd_pos_kNm'] < ms_comp['MRd_pos_kNm']
    assert ms_parc['n_studs_total'] < ms_comp['n_studs_total']
    assert ms_parc['I_ef_m4'] < ms_comp['I_ef_m4']
    assert ms_parc['flecha_ef_m'] > ms_comp['flecha_ef_m']
    assert ms_comp['bf_eff_mm'] == pytest.approx(1500.0)
