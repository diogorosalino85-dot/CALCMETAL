"""Vigas mistas pela NBR 8800:2024 Anexo L: valores conferidos a mao e casos no modelo."""
import math
import pytest
import calcular
import servidor
from calcmetal import secoes as S
from calcmetal.arquivo import de_dict
from calcmetal.analise import Analise
from calcmetal.dimensionamento import nbr8800_mistas as NM


def modelo(L=8.0, sec='VMISTA W 310 x 38.7 + 120x2000 C25', g=2.0, q=6.0, arm=None, mista=None, nseg=1, pont=None):
    nos = [{'id': i + 1, 'x': L * i / nseg, 'y': 0, 'z': 3} for i in range(nseg + 1)]
    nos[0]['apoio'], nos[-1]['apoio'] = 'articulado', [0, 1, 1, 1, 0, 0]
    barras = [{'id': i + 1, 'ni': i + 1, 'nf': i + 2, 'secao': sec, 'material': 'ASTM A572 GR50', 'funcao': 'viga_piso',
               'armadura': arm or {}, 'mista': mista or {}} for i in range(nseg)]
    ids = [b['id'] for b in barras]
    return {'nos': nos, 'barras': barras, 'peso_proprio': 'PP', 'cargas_pontuais': pont or [], 'gerar_combinacoes': True,
            'cargas_barras': [{'caso': 'CP', 'barra': ids, 'q': [0, 0, -g]}, {'caso': 'SC', 'barra': ids, 'q': [0, 0, -q]}],
            'acoes': {'PP': {'natureza': 'permanente', 'categoria': 'moldada_local'}, 'CP': {'natureza': 'permanente', 'categoria': 'geral'},
                      'SC': {'natureza': 'variavel', 'categoria': 'uso_comercial'}}, 'analise': {'segunda_ordem': False}}


def calc(d, bid=1):
    m = de_dict(d)
    assert m.validar() == []
    r = calcular.executar(m, 't')['dim'][bid]
    assert not r['erro']
    return r


@pytest.mark.parametrize('sec', ['VMISTA W 250 x 32.7 + 120x1500', 'PMISTA BOX 200x200x6.3 C30', 'PMISTA_REV W 200 x 35.9 + 350x350 C30'])
def test_peso_proprio_inclui_o_concreto(sec):
    m = de_dict(modelo(sec=sec))
    r = Analise(m).caso('PP')
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(8.0 * m.secoes[sec].peso, rel=1e-6)


def test_stud_laje_macica_usa_rp_075():
    """L.4.2.1.3-a: Acs = 283,5 mm2; 0,75 x 283,5 x 415 / 1,25 = 70,6 kN."""
    assert NM.resistencia_stud_kN(19, 25) == pytest.approx(70.6, abs=0.1)
    assert NM._rg_rp('steel_deck', 'perp', 2, 137, 75, False) == (0.85, 0.60)
    assert NM._rg_rp('steel_deck', 'par', 1, 137, 75, False) == (1.0, 0.75)


def test_viga_biapoiada_conferida_a_mao():
    ms = calc(modelo())['mista']
    A = S.por_nome('W 310 x 38.7')
    T = A.A * 345e3 / 1.1
    a = T / (0.85 * 25e3 / 1.4 * 2.0)
    assert ms['MRd_pos_kNm'] == pytest.approx(T * (A.dims[0] / 2 + 0.12 - a / 2), rel=1e-6)
    assert ms['Fhd_kN'] == pytest.approx(T, rel=1e-9)
    assert ms['n_studs_meia'] >= math.ceil(T / 70.6)
    pp = (38.7 + 2.0 * 0.12 * 2500) * 9.80665e-3
    assert ms['M_pos_kNm'] == pytest.approx((1.35 * pp + 1.5 * 8) * 8, rel=1e-3)
    assert ms['M_const_kNm'] == pytest.approx((1.25 * pp + 1.3 * 2) * 8, rel=1e-3)
    f = ms['flechas']
    assert f['g1'] == pytest.approx(5 * pp * 8 ** 4 / 384 / 2e8 / A.Iy * 1e3, rel=5e-3)
    assert f['total'] == pytest.approx(f['g1'] + f['g2'] + f['longa'] + f['var'], rel=1e-6)
    assert 0 < f['longa'] < f['var']


def test_viga_dividida_em_barras_da_o_mesmo_resultado():
    a, b = calc(modelo())['mista'], calc(modelo(nseg=4), 3)['mista']
    assert b['barras'] == [1, 2, 3, 4] and b['L_m'] == pytest.approx(8.0) and not b['lider']
    for k in ('M_pos_kNm', 'MRd_pos_kNm', 'n_studs_total', 'flecha_ef_m', 'M_const_kNm', 'bf_eff_mm'):
        assert b[k] == pytest.approx(a[k], rel=2e-3), k


def test_apoio_intermediario_separa_os_vaos():
    d = modelo(L=12, nseg=2)
    d['nos'].append({'id': 9, 'x': 6, 'y': 0, 'z': 0, 'apoio': 'engaste'})
    d['barras'].append({'id': 9, 'ni': 9, 'nf': 2, 'secao': 'W 200 x 46.1', 'material': 'ASTM A572 GR50'})
    r = calc(d)
    ms = r['mista']
    assert ms['barras'] == [1] and ms['M_neg_kNm'] > ms['M_pos_kNm']
    assert ms['bf_eff_mm'] < 1500                                       # L.2.2.2: distancia entre momentos nulos
    assert any('negativa' in k for k in r['por_verif'])


def test_espacamento_informado_define_o_grau_de_interacao():
    cheio, pouco = calc(modelo())['mista'], calc(modelo(arm={'stud_esp_mm': 600, 'stud_nf': 1}))['mista']
    assert pouco['stud_esp_mm'] == 600
    assert pouco['eta_i'] == pytest.approx(pouco['n_studs_meia'] * pouco['Q_Rd_stud_kN'] / pouco['Fhd_kN'])
    assert pouco['MRd_pos_kNm'] < cheio['MRd_pos_kNm'] and pouco['flecha_ef_m'] > cheio['flecha_ef_m']
    assert pouco['razoes']['grau de interacao minimo (eta min/eta)'] > 1.0


def test_automatico_usa_menos_conectores_e_atende():
    a = {'escorada': True}
    cheio, auto = calc(modelo(q=10, arm=a)), calc(modelo(q=10, arm={**a, 'eta_i': 'auto'}))
    assert auto['mista']['n_studs_total'] < cheio['mista']['n_studs_total']
    assert auto['mista']['eta_i'] >= auto['mista']['eta_min']
    assert auto['razao'] <= 1.0 and auto['els']['razao'] <= 1.0


def test_viga_rotulada_nas_pontas_tem_flecha_verificada():
    d = modelo()
    d['barras'][0].update(lib_i='rotula', lib_f='rotula', funcao=None)
    for n in d['nos']:
        n['apoio'] = 'engaste'
    r = calc(d)
    assert r['els']['L_lim'] == 350 and r['els']['razao'] > 0


def test_arranjo_evita_esmagar_a_laje_junto_aos_pinos():
    m = {'b1_mm': 875, 'b2_mm': 150, 'trib_m': 1.65, 'borda_mm': 150}
    ms = calc(modelo(L=7, mista=m, arm={'escorada': True}))['mista']
    assert ms['stud_nf'] == 2 and ms['costura']['razao'] <= 1.0           # 1 por linha esmagaria (h maximo com 25 mm de cobrimento)
    alto = calc(modelo(L=7, sec='VMISTA W 310 x 38.7 + 140x1025 C25', mista=m, arm={'escorada': True}))['mista']
    assert alto['costura']['razao'] <= 1.0


def test_steel_deck_pinos_nas_nervuras_e_perfil_contido():
    s = 'VMISTA W 310 x 38.7 + 150x2000 C25 hc75'
    perp = calc(modelo(sec=s))['mista']
    assert perp['stud_h_mm'] >= 115 and perp['stud_esp_mm'] % 274 == 0
    assert perp['Rp'] == 0.60 and perp['Lb_const_m'] < 0.05
    d = [b - a for a, b in zip(perp['pos_studs_mm'], perp['pos_studs_mm'][1:])]
    assert all(abs(x - perp['stud_esp_mm']) <= 1 for x in d)
    par = calc(modelo(sec=s, arm={'nervura': 'par'}))['mista']
    assert par['Rp'] == 0.75 and par['Lb_const_m'] == pytest.approx(8.0)
    ruim = calc(modelo(sec=s, arm={'stud_h_mm': 90}))
    assert ruim['razao'] > 1.0 and any('40 mm' in a for a in ruim['mista']['avisos'])


def test_contraflecha_limitada_as_permanentes():
    ms = calc(modelo(arm={'contraflecha_mm': 100}))['mista']
    assert ms['contraflecha_mm'] == pytest.approx(ms['flechas']['g1'] + ms['flechas']['g2'])


def test_carga_concentrada_pede_mais_pinos():
    p = [{'caso': 'SC', 'barra': 1, 'a': a, 'F': [0, 0, -260]} for a in (1.0, 7.0)]
    s = 'VMISTA W 410 x 60 + 120x2000'
    ms = calc(modelo(sec=s, q=0.1, g=0, pont=p, arm={'escorada': True, 'eta_i': 0.45}))['mista']
    livre = calc(modelo(sec=s, q=0.1, g=0, arm={'escorada': True, 'eta_i': 0.45}))['mista']
    assert ms['n_studs_total'] > livre['n_studs_total']
    assert ms['razoes']['conectores junto a carga concentrada'] <= 1.0


def test_costura_minima_e_laco_na_borda():
    ms = calc(modelo(arm={'escorada': True}, mista={'b1_mm': 1000, 'b2_mm': 150, 'trib_m': 1.15, 'borda_mm': 150}))['mista']
    c = ms['costura']
    assert ms['bf_eff_mm'] == 1150 and c['As_inf_cm2_m'] >= c['As_min_cm2_m'] == pytest.approx(2.4)
    assert c['inferior']['As_cm2_m'] >= c['As_inf_cm2_m']
    assert ms['laco']['F_kN'] == pytest.approx(0.5 * ms['Q_Rd_stud_kN'])


def test_perfil_que_nao_e_i_da_erro_claro():
    m = de_dict(modelo(sec='VMISTA Ue 200 x 75 x 20 x 2.65 + 100x1000'))
    assert 'perfil I ou W' in calcular.executar(m, 't')['dim'][1]['erro']


def test_api_devolve_memoria_e_quantitativo_sem_repetir_a_viga():
    from calcmetal.revisoes import extrair_metricas
    r = servidor.api_calcular(modelo(nseg=4))
    assert r['ok'] and r['dim']['1']['mista']['memoria'][1][0] == 'Conectores'
    m = de_dict(modelo(nseg=4))
    res = calcular.executar(m, 't')
    assert extrair_metricas(modelo(nseg=4), m, res)['n_studs'] == res['dim'][1]['mista']['n_studs_total']
