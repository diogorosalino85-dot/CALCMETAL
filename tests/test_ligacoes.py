"""Correcao 1 (Reversa RN-LIG-08): ligacao longa reduz Fv,Rd para 83,3 % (NBR 8800)."""
import math

import pytest

from calcmetal import ligacoes

BASE = {'norma': '8800', 'd': 16, 'n': 4, 'planos': 1, 'rosca_no_plano': True,
        'parafuso': 'ASTM A325 (d <= 24)', 't': 8, 'fu': 400, 'Fv': 100}


def _fv(r):
    return next(v for v in r['verificacoes'] if v['nome'].startswith('cisalhamento'))


def _fvrd_base(r):
    return 0.45 * math.pi * 16**2 / 4 * r['fub'] / 1.35 / 1000


def test_grupo_curto_sem_reducao():
    r = ligacoes.parafusos({**BASE, 'Lg': 950})
    assert _fv(r)['Rd'] == pytest.approx(_fvrd_base(r))
    assert not any('Lg' in a for a in r['avisos'])


def test_grupo_longo_reduz_833():
    r = ligacoes.parafusos({**BASE, 'Lg': 1200})
    assert _fv(r)['Rd'] == pytest.approx(0.833 * _fvrd_base(r))
    assert '0,833' in _fv(r)['formula']
    assert any('ligacao longa' in a for a in r['avisos'])


def test_interacao_usa_fvrd_reduzida():
    r = ligacoes.parafusos({**BASE, 'Lg': 1200, 'Ft': 40})
    inter = next(v for v in r['verificacoes'] if v['nome'] == 'tracao + cisalhamento')
    fv, ft = _fv(r), next(v for v in r['verificacoes'] if v['nome'] == 'tracao do parafuso')
    assert inter['razao'] == pytest.approx((ft['Sd'] / ft['Rd'])**2 + (fv['Sd'] / fv['Rd'])**2)


@pytest.mark.parametrize('lg', [None, 0, '', float('nan')])
def test_sem_lg_avisa(lg):
    p = dict(BASE)
    if lg is not None:
        p['Lg'] = lg
    r = ligacoes.parafusos(p)
    assert _fv(r)['Rd'] == pytest.approx(_fvrd_base(r))
    assert any('informe Lg' in a for a in r['avisos'])


def test_parafuso_unico_nao_avisa():
    r = ligacoes.parafusos({**BASE, 'n': 1})
    assert not any('Lg' in a for a in r['avisos'])


def test_nbr14762_inalterada():
    r = ligacoes.parafusos({**BASE, 'norma': '14762', 't': 4, 'Lg': 1200})
    assert '0,833' not in _fv(r)['formula']


# Correcao 2 (Reversa RN-LIG-07): escolha da edicao da NBR 8800 para a Fv,Rd dos parafusos
def _fvrd(cf, fub):
    return cf * math.pi * 16**2 / 4 * fub / 1.35 / 1000


@pytest.mark.parametrize('edicao, rosca, cf', [
    ('2024', True, 0.45), ('2024', False, 0.56),
    ('2008', True, 0.4), ('2008', False, 0.5),
])
def test_edicao_coeficiente_alta_resistencia(edicao, rosca, cf):
    r = ligacoes.parafusos({**BASE, 'edicao': edicao, 'rosca_no_plano': rosca})
    assert _fv(r)['Rd'] == pytest.approx(_fvrd(cf, r['fub']))
    assert f'NBR 8800:{edicao}' in _fv(r)['formula']
    assert r['edicao'] == edicao


@pytest.mark.parametrize('edicao, cf', [('2024', 0.45), ('2008', 0.4)])
def test_edicao_parafuso_comum_sempre_coef_menor(edicao, cf):
    r = ligacoes.parafusos({**BASE, 'edicao': edicao, 'rosca_no_plano': False, 'parafuso': 'ASTM A307'})
    assert _fv(r)['Rd'] == pytest.approx(_fvrd(cf, 415))


def test_edicao_padrao_2024():
    r = ligacoes.parafusos(dict(BASE))
    assert r['edicao'] == '2024'
    assert _fv(r)['Rd'] == pytest.approx(_fvrd(0.45, r['fub']))


def test_edicao_2008_com_ligacao_longa():
    r = ligacoes.parafusos({**BASE, 'edicao': '2008', 'Lg': 1200})
    assert _fv(r)['Rd'] == pytest.approx(0.833 * _fvrd(0.4, r['fub']))


def test_edicao_invalida():
    with pytest.raises(ValueError, match='edicao'):
        ligacoes.parafusos({**BASE, 'edicao': '1986'})


def test_edicao_ignorada_na_14762():
    r = ligacoes.parafusos({**BASE, 'norma': '14762', 't': 4, 'edicao': '2008'})
    assert 'edicao' not in r
    assert _fv(r)['Rd'] == pytest.approx(_fvrd(0.4, r['fub']))
