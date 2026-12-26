"""Testes de Fundacoes (Sapatas Isoladas e Blocos sobre Estacas — NBR 6118 / 6122)."""
import math
import pytest

from calcmetal.dimensionamento.fundacoes import (
    dimensionar_sapata,
    dimensionar_bloco_estacas,
    dimensionar_fundacoes_modelo,
    extrair_esforcos_barra_fundacao,
)
from calcmetal.pranchas.detalhar_fundacoes import gerar_prancha_fundacoes
from calcmetal.pranchas import exportar_dxf, exportar_svg, exportar_pdf
from calcmetal.arquivo import de_dict
from calcmetal import geradores
import calcular


def test_sapata_isolada_basica():
    r = dimensionar_sapata(N_kN=600.0, Mx_kNm=20.0, My_kNm=15.0, ap_mm=300, bp_mm=300, sigma_adm_kPa=200.0, fck_mpa=25.0)
    assert r['tipo'] == 'sapata'
    assert r['ok'] is True
    assert r['geometria']['A_mm'] >= 1500
    assert r['geometria']['B_mm'] >= 1500
    assert r['geometria']['h_mm'] >= 400
    assert r['verificacoes']['sigma_max_kPa'] <= 200.0
    assert r['verificacoes']['sigma_min_kPa'] >= 0.0
    assert r['verificacoes']['razao_puncao'] <= 1.0
    assert len(r['posicoes']) == 2
    assert r['volume_concreto_m3'] > 0
    assert r['peso_aco_kg'] > 0


def test_sapata_balancos_iguais_pilar_retangular():
    r = dimensionar_sapata(N_kN=500.0, ap_mm=200, bp_mm=500, sigma_adm_kPa=250.0)
    assert r['ok'] is True
    # Balancos em X e Y devem ser iguais ou diferir por no maximo 1 passo de arredondamento (25 mm)
    assert abs(r['geometria']['balanco_x_mm'] - r['geometria']['balanco_y_mm']) <= 30.0


def test_bloco_estacas_2_3_4():
    b2 = dimensionar_bloco_estacas(N_kN=500.0, ap_mm=300.0, bp_mm=300.0, cap_estaca_kN=350.0, phi_estaca_mm=300.0, fck_mpa=30.0)
    assert b2['geometria']['n_estacas'] == 2
    assert 45.0 <= b2['verificacoes']['theta_biela_graus'] <= 60.0
    assert b2['ok'] is True

    b3 = dimensionar_bloco_estacas(N_kN=850.0, ap_mm=350.0, bp_mm=350.0, cap_estaca_kN=350.0, phi_estaca_mm=300.0, fck_mpa=30.0)
    assert b3['geometria']['n_estacas'] == 3
    assert b3['ok'] is True

    b4 = dimensionar_bloco_estacas(N_kN=1200.0, ap_mm=400.0, bp_mm=400.0, cap_estaca_kN=350.0, phi_estaca_mm=300.0, fck_mpa=30.0)
    assert b4['geometria']['n_estacas'] == 4
    assert b4['ok'] is True


def test_fundacoes_modelo_e_prancha_dxf_svg_pdf():
    md = geradores.portico_concreto({'vao': 5.0, 'pe_direito': 3.5, 'pavimentos': 1})
    m = de_dict(md)
    res = calcular.executar(m, 'teste_fund')
    assert not res.get('erro')

    fr = dimensionar_fundacoes_modelo(m, res['ev']['reacoes'], {'tipo': 'sapata', 'sigma_adm_kPa': 200.0})
    assert fr['resumo']['total'] >= 2
    assert fr['resumo']['volume_concreto_m3'] > 0
    assert fr['resumo']['peso_aco_kg'] > 0

    pr = gerar_prancha_fundacoes(fr, formato='A3')
    assert pr is not None
    svg = exportar_svg(pr)
    assert '<svg' in svg and 'SAPATA' in svg or 'S1' in svg
    dxf = exportar_dxf([pr])
    assert 'SECTION' in dxf and 'FORMAS_CONC' in dxf
    pdf = exportar_pdf([pr])
    assert pdf.startswith(b'%PDF')


def test_fundacao_por_barra_e_esforcos_manuais():
    md = geradores.portico_concreto({'vaos': 1, 'comprimento_vao': 5.0, 'pe_direito': 3.5, 'pavimentos': 1})
    m = de_dict(md)
    res = calcular.executar(m, 'teste_fund_barra')
    assert not res.get('erro')

    # Barra 1 e um pilar que toca o no apoiado de menor Z
    pilar_id = next(b.id for b in m.barras.values() if any(m.nos[b.ni].apoio) or any(m.nos[b.nf].apoio))
    viga_id = next(b.id for b in m.barras.values() if not any(m.nos[b.ni].apoio) and not any(m.nos[b.nf].apoio))

    ef_pilar = extrair_esforcos_barra_fundacao(m, res['ev']['reacoes'], res['ev']['barras'], pilar_id)
    assert ef_pilar['fonte'] == 'apoio'
    assert ef_pilar['N_kN'] > 1.0
    assert ef_pilar['ap_mm'] >= 200.0 and ef_pilar['bp_mm'] >= 200.0

    ef_viga = extrair_esforcos_barra_fundacao(m, res['ev']['reacoes'], res['ev']['barras'], viga_id)
    assert ef_viga['fonte'] == 'barra'
    assert ef_viga['barra'] == viga_id

    fr_b = dimensionar_fundacoes_modelo(
        m, res['ev']['reacoes'], {'tipo': 'sapata', 'barra_id': pilar_id, 'sigma_adm_kPa': 200.0},
        ev_barras=res['ev']['barras'],
    )
    assert fr_b['resumo']['total'] == 1
    assert fr_b['fundacoes'][0]['barra'] == pilar_id
    assert fr_b['fundacoes'][0]['fonte'] == 'apoio'

    fr_m = dimensionar_fundacoes_modelo(
        m, res['ev']['reacoes'],
        {'tipo': 'bloco', 'esforcos_manuais': {'N_kN': 450.0, 'ap_mm': 300, 'bp_mm': 300, 'barra_id': pilar_id, 'nome': 'BL-IMP'}},
    )
    assert fr_m['resumo']['total'] == 1
    assert fr_m['fundacoes'][0]['nome'] == 'BL-IMP'


def test_api_esforcos_ligacao_duas_barras():
    import servidor
    md = geradores.galpao({'vao': 12.0, 'pe_direito': 5.0, 'altura_cumeeira': 1.0, 'divisoes_viga': 1})
    calc = servidor.api_calcular(md)
    assert calc['ok'] is True

    # Barra 1 (pilar esq: 1->3) e Barra 3 (viga esq: 3->4) compartilham o no 3
    r = servidor.api_esforcos_ligacao({'modelo': md, 'barras': [1, 3]})
    assert r['no_comum'] == 3
    assert r['angulo_graus'] is not None and 70.0 <= r['angulo_graus'] <= 115.0
    assert len(r['barras']) == 2
    assert r['sugestao']['F_solda_kN'] > 0
    assert r['sugestao']['t_mm'] > 0
    assert r['sugestao']['fy_mpa'] > 0


def test_sapata_galpao_els_retangular_nbr6122():
    md = geradores.galpao({
        'vao': 10.0, 'pe_direito': 5.0, 'altura_cumeeira': 0.5,
        'espacamento': 5.0, 'comprimento': 30.0, 'base': 'engaste',
        'divisoes_viga': 1,
        'vento': {'V0': 35, 'S1': 1.0, 'categoria': 'IV', 'grupo_S3': 2},
    })
    m = de_dict(md)
    res = calcular.executar(m, 'galpao_engaste')
    assert not res.get('erro')

    fr = dimensionar_fundacoes_modelo(
        m, res['ev']['reacoes'],
        {'tipo': 'sapata', 'sigma_adm_kPa': 200.0, 'Df_m': 1.2, 'permitir_descolamento': True},
        ev_barras=res['ev']['barras'],
        an=res['an'], combs_els=res['els'], combs_elu=res['elu'],
        ev_reacoes_els=res['es']['reacoes'],
    )
    assert fr['resumo']['total'] == 2
    s1 = fr['fundacoes'][0]
    assert s1['ok'] is True
    assert s1['geometria']['A_mm'] > s1['geometria']['B_mm']
    assert s1['volume_concreto_m3'] < 1.8
    assert s1['verificacoes']['area_comprimida_pct'] >= 66.6
    assert s1['verificacoes']['FS_arrancamento'] is not None
    assert s1['verificacoes']['FS_arrancamento'] >= 1.5
    assert s1['verificacoes']['criterio_governante']


def test_sapata_galpao_articulado_vs_engastado():
    def _rodar(base):
        md = geradores.galpao({
            'vao': 10.0, 'pe_direito': 5.0, 'altura_cumeeira': 0.5,
            'espacamento': 5.0, 'comprimento': 30.0, 'base': base,
            'divisoes_viga': 1,
            'vento': {'V0': 35, 'S1': 1.0, 'categoria': 'IV', 'grupo_S3': 2},
        })
        m = de_dict(md)
        res = calcular.executar(m, f'galpao_{base}')
        assert not res.get('erro')
        fr = dimensionar_fundacoes_modelo(
            m, res['ev']['reacoes'],
            {'tipo': 'sapata', 'sigma_adm_kPa': 200.0, 'Df_m': 1.2, 'permitir_descolamento': True},
            ev_barras=res['ev']['barras'],
            an=res['an'], combs_els=res['els'], combs_elu=res['elu'],
            ev_reacoes_els=res['es']['reacoes'],
        )
        return fr['fundacoes'][0]

    eng = _rodar('engaste')
    art = _rodar('articulado')
    assert art['ok'] is True and eng['ok'] is True
    area_art = art['geometria']['A_mm'] * art['geometria']['B_mm']
    area_eng = eng['geometria']['A_mm'] * eng['geometria']['B_mm']
    assert area_art < area_eng
    assert art['volume_concreto_m3'] <= eng['volume_concreto_m3']
