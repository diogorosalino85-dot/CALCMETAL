"""Pilar com menos de 19 cm (NBR 6118 13.2.3), peso proprio de barra de concreto e sua classificacao."""
import pytest

import calcular
from calcmetal.arquivo import de_dict
from calcmetal.dimensionamento.nbr6118 import dimensionar_pilar, gama_n_pilar

ACO = 'ASTM A572 GR50'


@pytest.mark.parametrize('b, gn', [(300, 1.0), (190, 1.0), (180, 1.05), (170, 1.10), (160, 1.15), (150, 1.20), (140, 1.25)])
def test_gama_n_da_tabela_13_1(b, gn):
    assert gama_n_pilar(b) == pytest.approx(gn)


def _pilar(b, h, N=-200.0):
    return dimensionar_pilar(2.8, b, h, 25, [{'comb': 'C', 'N_kN': N, 'My_kNm': 5.0, 'Mz_kNm': 2.0}])


@pytest.mark.parametrize('b, h', [(140, 300), (300, 140)])
def test_pilar_de_14_majora_os_esforcos_finais_e_avisa(b, h):
    c = _pilar(b, h)
    assert c['gama_n'] == pytest.approx(1.25)
    assert c['pior']['Nd_kN'] == pytest.approx(250.0)
    # 1a ordem (com o momento minimo) + 2a ordem calculada com o Nd sem gama_n
    z = min(b, h) / 1000
    m1, nu = max(2.0 if b < h else 5.0, 200 * (0.015 + 0.03 * z)), 200 / (420 * 25 / 14)
    m2 = 200 * 2.8 ** 2 / 10 * min(0.005 / (z * (nu + 0.5)), 0.005 / z)
    assert c['pior']['Mz_tot_kNm' if b < h else 'My_tot_kNm'] == pytest.approx(1.25 * (m1 + m2), rel=1e-6)
    assert any('aumentados em 25%' in a and 'γn = 1,25' in a for a in c['avisos'])
    assert not any('13.2.3' in k for k in c['razoes'])


def test_pilar_de_19_nao_muda_nem_avisa():
    c = _pilar(190, 300)
    assert c['pior']['Nd_kN'] == pytest.approx(200.0) and c['avisos'] == []


@pytest.mark.parametrize('b, h, chave', [(120, 400, 'dimensao minima'), (150, 200, 'area minima')])
def test_secao_que_a_norma_nao_permite_reprova(b, h, chave):
    c = _pilar(b, h, -20.0)
    assert any(chave in k and v > 1 for k, v in c['razoes'].items())
    assert any('não permitida' in a for a in c['avisos'])


def _portico(mat=None, pilar='CONC 140x300', acoes=None):
    m = {'material': mat} if mat else {}
    return {'material_padrao': ACO, 'nos': [
        {'id': 1, 'x': 0, 'y': 0, 'z': 0, 'apoio': 'engaste'}, {'id': 2, 'x': 0, 'y': 0, 'z': 3},
        {'id': 3, 'x': 4, 'y': 0, 'z': 3}, {'id': 4, 'x': 4, 'y': 0, 'z': 0, 'apoio': 'engaste'}],
        'barras': [{'id': 1, 'ni': 1, 'nf': 2, 'secao': pilar, **m}, {'id': 2, 'ni': 2, 'nf': 3, 'secao': 'CONC 150x300', **m},
                   {'id': 3, 'ni': 4, 'nf': 3, 'secao': pilar, **m}],
        'acoes': acoes or {}, 'gerar_combinacoes': True}


@pytest.mark.parametrize('mat', [None, ACO, 'C25'])
def test_barra_de_concreto_com_material_de_aco_pesa_como_concreto(mat):
    m = de_dict(_portico(mat))
    assert {b.material for b in m.barras.values()} == {'C25'}
    r = calcular.executar(m, 't')
    assert sum(v[2] for v in r['an'].resultado('PP').reacoes.values()) == pytest.approx(25 * (2 * 3 * .042 + 4 * .045))


def test_resultado_diz_que_o_aumento_foi_aplicado():
    r = calcular.executar(de_dict(_portico()), 't')
    p = next(p for p in r['pendencias'] if 'esforços aumentados em 25%' in p['titulo'])
    assert p['barras'] == [1, 3]
    assert r['texto'].count('AVISO: Seção fora da dimensão mínima da norma') == 2
    assert not any('13.2.3' in p['texto'] for p in calcular.executar(de_dict(_portico(pilar='CONC 200x300')), 't')['pendencias'])


@pytest.mark.parametrize('secao, gama', [('CONC 150x300', 1.35), ('W 200 x 15', 1.25)])
def test_coeficiente_do_peso_proprio_sem_classificacao(secao, gama):
    d = _portico(pilar=secao)
    d['barras'][1]['secao'] = secao
    m = de_dict(d)
    assert {f['PP'] for n, f in m.combinacoes.items() if m.tipo_combinacao[n] == 'ELU'} == {gama}


def test_classificacao_escolhida_e_mantida_mas_avisada():
    m = de_dict(_portico(acoes={'PP': {'natureza': 'permanente', 'categoria': 'metalica'}}))
    r = calcular.executar(m, 't')
    assert m.combinacoes['ELU01']['PP'] == 1.25
    assert any('classificado como estrutura metálica' in p['titulo'] for p in r['pendencias'])
