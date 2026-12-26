"""Correcoes: espera dos pilares (NBR 6118 9.5.2.3), orientacao do pilar na fundacao e armaduras de blocos."""
import math

import pytest

from calcmetal import geradores
from calcmetal.arquivo import de_dict
from calcmetal.dimensionamento.fundacoes import (
    GAMA_F, dimensionar_bloco_estacas, dimensionar_fundacoes_modelo, extrair_esforcos_barra_fundacao,
)
from calcmetal.dimensionamento.nbr6118 import dimensionar_pilar
import calcular


@pytest.mark.parametrize('fck,phi,l0', [(25, 10, 380), (25, 16, 610), (30, 12.5, 420)])
def test_espera_do_pilar_e_lb_nec(fck, phi, l0):
    """lb = phi/4 fyd/fbd, fbd = 2,25 x 0,7 x 0,3 fck^(2/3) / 1,4 (a mao), arredondado para cima ao cm."""
    lb = phi / 4 * (500 / 1.15) / (2.25 * 0.7 * 0.3 * fck ** (2 / 3) / 1.4)
    c = dimensionar_pilar(3.0, 250, 400, fck, [{'comb': 'C', 'N_kN': -200.0}], arm_override={'bitola_long': phi, 'n_long': 6})
    assert lb <= c['traspasse_mm'] < lb + 10.0
    assert c['traspasse_mm'] == l0
    assert next(p for p in c['posicoes'] if p['pos'] == 'N1')['comp_unit_mm'] == 3000 + l0


def _modelo(beta=0.0):
    d = geradores.portico_concreto({'vaos': 1, 'comprimento_vao': 5.0, 'pavimentos': 1})
    for b in d['barras']:
        if b.get('funcao') == 'pilar':
            b['beta'] = beta
    m = de_dict(d)
    return m, calcular.executar(m, 't')


@pytest.mark.parametrize('beta,esperado', [(0.0, (400.0, 250.0)), (90.0, (250.0, 400.0))])
def test_pilar_na_fundacao_segue_os_eixos_da_analise(beta, esperado):
    m, r = _modelo(beta)
    fr = dimensionar_fundacoes_modelo(m, r['ev']['reacoes'], {'tipo': 'sapata'})
    assert all((f['pilar']['ap_mm'], f['pilar']['bp_mm']) == esperado for f in fr['fundacoes'])
    ef = extrair_esforcos_barra_fundacao(m, r['ev']['reacoes'], r['ev']['barras'], 1)
    assert (ef['ap_mm'], ef['bp_mm']) == esperado


def _pos(b, nome):
    return next((p for p in b['posicoes'] if p['pos'] == nome), None)


def test_malha_superior_corre_no_lado_a():
    b = dimensionar_bloco_estacas(N_kN=120.0, ap_mm=400, bp_mm=250)
    g = b['geometria']
    assert _pos(b, 'N2')['comp_unit_mm'] == g['A_mm'] - 2 * g['cob_mm'] + 240


def _forca(b, i=0):
    return b['armaduras']['tirantes'][i]['T_faixa_kN']


def _d_ef(b, r):
    """Altura util usada nos tirantes: a real, limitada a biela a 55 graus."""
    return min(b['geometria']['d_mm'] / 1000, r * math.tan(math.radians(55)))


def test_tirante_duas_estacas_centrado_e_com_momento():
    """T = 1,4 x 1,15 x R x (s/2 - ap/4) / d; o momento carrega mais uma estaca e aumenta o tirante."""
    for M in (0.0, 30.0):
        b = dimensionar_bloco_estacas(N_kN=500.0, My_kNm=M, ap_mm=300, bp_mm=300, fck_mpa=30)
        s = b['geometria']['espac_estacas_mm'] / 1000
        r = s / 2 - 0.30 / 4
        assert b['geometria']['n_estacas'] == 2
        assert _forca(b) == pytest.approx(GAMA_F * 1.15 * (250.0 + M / s) * r / _d_ef(b, r), rel=2e-3)


def test_tirante_tres_estacas_nos_lados():
    b = dimensionar_bloco_estacas(N_kN=850.0, ap_mm=350, bp_mm=350, fck_mpa=30)
    g, t = b['geometria'], b['armaduras']['tirantes']
    s = g['espac_estacas_mm'] / 1000
    assert g['n_estacas'] == 3 and [x['direcao'] for x in t] == ['LADOS'] and t[0]['faixas'] == 3
    # Machado: Rsd = Pd/9 (e raiz(3) - 0,9 bp)/D x raiz(3)/3
    r = s / math.sqrt(3) - 0.3 * 0.35
    ref = GAMA_F * 1.15 * 850.0 / 9 * (s * math.sqrt(3) - 0.9 * 0.35) / _d_ef(b, r) * math.sqrt(3) / 3
    assert _forca(b) == pytest.approx(ref, rel=2e-3)


@pytest.mark.parametrize('N,n', [(1200, 4), (1500, 5), (1900, 6), (2500, 8)])
def test_blocos_grandes_tem_tirante_nas_duas_direcoes(N, n):
    b = dimensionar_bloco_estacas(N_kN=N, ap_mm=400, bp_mm=400, fck_mpa=30)
    g, t, v = b['geometria'], b['armaduras']['tirantes'], b['verificacoes']
    assert b['ok'] and g['n_estacas'] == n and [x['direcao'] for x in t] == ['X', 'Y']
    r = max(math.hypot(*(max(0, abs(c) / 1000 - 0.1) for c in q)) for q in g['estacas_xy_mm'])
    for eixo, x in enumerate(t):
        braco = sum(max(0, q[eixo] / 1000 - 0.1) for q in g['estacas_xy_mm'] if q[eixo] > 0)
        assert x['T_faixa_kN'] * x['faixas'] == pytest.approx(GAMA_F * 1.15 * N / n * braco / _d_ef(b, r), rel=3e-3)
        assert x['As_ef_cm2'] >= x['As_cm2'] - 0.02
        assert x['lb_nec_mm'] <= x['lb_disp_mm']
        assert x['gancho_mm'] >= 11.5 * x['bitola_mm']
    assert _pos(b, 'N1')['comp_unit_mm'] == g['A_mm'] - 2 * g['cob_mm'] + 2 * t[0]['gancho_mm']
    assert _pos(b, 'N4')['comp_unit_mm'] == g['B_mm'] - 2 * g['cob_mm'] + 2 * t[1]['gancho_mm']
    assert b['peso_aco_kg'] == pytest.approx(sum(p['peso_kg'] for p in b['posicoes']), abs=0.03)
    assert 45 <= v['theta_biela_graus'] <= 60


@pytest.mark.parametrize('N,n,alfa,no', [(500, 2, 1.40, 0.72), (850, 3, 1.75, 0.60), (1200, 4, 2.10, 0.60)])
def test_bielas_limites_e_tensoes(N, n, alfa, no):
    """Pilar: alfa KR fcd (Blevot). Estaca: 0,72 ou 0,60 alfa_v2 fcd (NBR 6118 22.3.2)."""
    b = dimensionar_bloco_estacas(N_kN=N, ap_mm=400, bp_mm=300, fck_mpa=30)
    v, g, fcd = b['verificacoes'], b['geometria'], 30 / 1.4
    assert b['ok'] and g['n_estacas'] == n
    assert v['sigma_lim_MPa'] == pytest.approx(alfa * 0.90 * fcd, abs=0.01)
    assert v['sigma_lim_estaca_MPa'] == pytest.approx(no * (1 - 30 / 250) * fcd, abs=0.01)
    sen2 = math.sin(math.radians(min(55.0, v['theta_biela_graus']))) ** 2
    assert v['sigma_pilar_MPa'] == pytest.approx(1.4 * N / 0.12 / sen2 / 1000, rel=5e-3)
    assert v['sigma_estaca_MPa'] == pytest.approx(1.4 * v['N_est_max_kN'] / (math.pi * 0.09 / 4) / sen2 / 1000, rel=5e-3)


def test_bloco_quatro_estacas_nao_exagera_a_altura():
    """N = 1200 kN, pilar 40x30, C30: antes 105 cm e reprovado (eta 1,30)."""
    b = dimensionar_bloco_estacas(N_kN=1200.0, ap_mm=400, bp_mm=300, fck_mpa=30)
    assert b['ok'] and b['geometria']['h_mm'] == 700


def test_pilar_esmagado_continua_reprovando():
    b = dimensionar_bloco_estacas(N_kN=2500.0, ap_mm=400, bp_mm=300, fck_mpa=30)
    assert not b['ok'] and b['verificacoes']['criterio_governante'] == 'Biela junto ao pilar'


@pytest.mark.parametrize('N', [500, 850, 1200, 1900])
def test_malha_inferior_20_por_cento_em_cada_direcao(N):
    """NBR 6118 22.7.4.1.2: 20 % da tracao em cada direcao, alem dos tirantes."""
    b = dimensionar_bloco_estacas(N_kN=N, ap_mm=400, bp_mm=300, fck_mpa=30)
    g, t = b['geometria'], b['armaduras']['tirantes']
    if t[0]['direcao'] == 'LADOS':
        As1 = t[0]['As_cm2'] / 3
        ax, ay = As1 * (1 + 2 * math.cos(math.radians(60)) / 2), As1 * 2 * math.sin(math.radians(60))
    else:
        ax, ay = t[0]['As_cm2'], t[1]['As_cm2'] if len(t) > 1 else 0.0
    for nome, As, lado in (('N5', ax, 'A_mm'), ('N6', ay, 'B_mm')):
        p = _pos(b, nome)
        assert p['qtd'] * math.pi * (p['bitola_mm'] / 10) ** 2 / 4 >= 0.20 * As - 0.02
        assert p['comp_unit_mm'] == g[lado] - 2 * g['cob_mm'] + 240 and p['espac_cm'] <= 20


def test_duas_estacas_com_momento_transversal_avisa():
    assert dimensionar_bloco_estacas(N_kN=400.0, Mx_kNm=40.0)['avisos']
    assert not dimensionar_bloco_estacas(N_kN=400.0, My_kNm=20.0)['avisos']


def test_pranchas_sem_as_pendencias_corrigidas():
    from calcmetal import pranchas as PR
    m, r = _modelo()
    d = {'descricao': 't'}
    for tipo in ('sapata', 'bloco'):
        prs = PR.gerar_pranchas(d, m, r, {'formato': 'A3', 'incluir_fundacoes': True, 'fundacoes_opcoes': {'tipo': tipo}})
        txt = ' '.join(t for p in prs for t in p.resumo.get('pendencias', []))
        assert 'girado' not in txt and 'traspasse' not in txt and 'N2 distribuída' not in txt and 'uma só direção' not in txt


@pytest.mark.parametrize('N', [500, 850, 1200, 1600, 1900, 2500, 2900])
def test_estacas_guardam_a_distancia_ate_a_face(N):
    g = dimensionar_bloco_estacas(N_kN=N, ap_mm=400, bp_mm=400, fck_mpa=30)['geometria']
    eb = max(g['phi_estaca_mm'], 250.0)
    for x, y in g['estacas_xy_mm']:
        assert g['A_mm'] / 2 - abs(x) >= eb - 1 and g['B_mm'] / 2 - abs(y) >= eb - 1
