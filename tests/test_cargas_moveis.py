"""Forca concentrada no vao, carga parcial (trecho a..b) e cargas moveis (trem-tipo)."""
import pytest
import numpy as np
from calcmetal.arquivo import de_dict
from calcmetal import Analise


def _viga(**extra):
    nos = [dict(id=1, x=0, y=0, z=0, apoio='articulado'), dict(id=2, x=3, y=0, z=0, apoio=[0, 1, 1, 1, 0, 0]),
           dict(id=3, x=6, y=0, z=0, apoio=[0, 1, 1, 1, 0, 0])]
    barras = [dict(id=1, ni=1, nf=2, secao='W 200 X 26.6'), dict(id=2, ni=2, nf=3, secao='W 200 X 26.6')]
    d = dict(nos=nos[:2] + [dict(id=3, x=6, y=0, z=0, apoio=[0, 1, 1, 1, 0, 0])], barras=barras[:1], peso_proprio=None)
    d['nos'] = [nos[0], dict(id=2, x=6, y=0, z=0, apoio=[0, 1, 1, 1, 0, 0])]
    d['barras'] = [dict(id=1, ni=1, nf=2, secao='W 200 X 26.6')]
    d.update(extra)
    return de_dict(d)


def test_forca_concentrada_no_vao():
    m = _viga(cargas_pontuais=[dict(caso='P', barra=1, a=2.0, F=[0, 0, -10.0])])
    r = Analise(m).caso('P')
    assert r.reacoes[1][2] == pytest.approx(10 * 4 / 6) and r.reacoes[2][2] == pytest.approx(10 * 2 / 6)
    e = r.esforcos(1, 601)
    assert np.abs(e['My']).max() == pytest.approx(10 * 2 * 4 / 6, rel=2e-3)
    i = int(np.argmax(np.abs(e['My'])))
    assert e['x'][i] == pytest.approx(2.0, abs=0.02)


def test_carga_parcial():
    m = _viga(cargas_barras=[dict(caso='Q', barra=1, q=[0, 0, -1.0], a=0.0, b=3.0)])
    r = Analise(m).caso('Q')
    assert r.reacoes[1][2] == pytest.approx(3 * 4.5 / 6) and r.reacoes[2][2] == pytest.approx(3 * 1.5 / 6)
    e = r.esforcos(1, 601)
    assert e['Vz'][-1] == pytest.approx(e['Vz'][-2], abs=1e-6)           # sem carga no trecho final


def test_trem_tipo():
    d = dict(nos=[dict(id=1, x=0, y=0, z=0, apoio='articulado'), dict(id=2, x=4, y=0, z=0),
                  dict(id=3, x=8, y=0, z=0, apoio=[0, 1, 1, 1, 0, 0])],
             barras=[dict(id=1, ni=1, nf=2, secao='W 200 X 26.6'), dict(id=2, ni=3, nf=2, secao='W 200 X 26.6')],
             peso_proprio=None,
             cargas_moveis=[dict(nome='PR', barras=[1, 2], passo=0.5,
                                 cargas=[dict(F=[0, 0, -20], d=0), dict(F=[0, 0, -20], d=2.0)])],
             gerar_combinacoes=True)
    m = de_dict(d)
    casos = [c for c in m.casos if c.startswith('PR@')]
    assert len(casos) >= 15 and all(m.acoes[c]['grupo'] == 'PR' for c in casos)
    an = Analise(m)
    # viga biapoiada 8 m, 2 x 20 kN a 2 m: Mmax = P/(2L) (L - d/2)^2 = 20/16 * 7^2 = 61,25 kN.m (posicao exata);
    # com passo de 0,5 m o maximo das posicoes fica proximo
    Mmax = max(np.abs(an.caso(c).esforcos(b, 201)['My']).max() for c in casos for b in (1, 2))
    assert 58.0 < Mmax <= 61.25 + 1e-6
    # barra 2 invertida no caminho (3 -> 2): reacoes somam 40 kN em toda posicao com as 2 rodas
    r = an.caso('PR@+2.00')
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(40.0)
    # categoria viga_rolamento sem bloco "ponte" -> aviso
    assert any('sem bloco "ponte"' in a for a in an.avisos)


def _ponte(**ponte):
    return dict(nos=[dict(id=1, x=0, y=0, z=0, apoio='engaste'), dict(id=2, x=6, y=0, z=0, apoio='engaste')],
                barras=[dict(id=1, ni=1, nf=2, secao='W 200 X 26.6')], peso_proprio=None,
                cargas_moveis=[dict(nome='PR', barras=[1], passo=1.0,
                                    cargas=[dict(F=[0, 0, -40], d=0), dict(F=[0, 0, -40], d=2.0)],
                                    ponte=ponte)])


def test_ponte_rolante_variantes():
    m = de_dict(_ponte(comando='cabine', carga_icada=100, peso_trole=20, peso_ponte=60))
    base = [c for c in m.casos if c.startswith('PR@') and not c.endswith(('T+', 'T-', 'L+', 'L-'))]
    assert base and all(f'{c} {v}' in m.casos for c in base for v in ('T+', 'T-', 'L+', 'L-'))
    assert all(m.acoes[c]['grupo'] == 'PR' for c in m.casos if c.startswith('PR@'))
    info = m.info_moveis[0]['ponte']
    # HT = max(0,10*120; 0,05*180; 0,15*100) = 15 kN -> 2 trilhos, 2 rodas = 3,75 kN por roda
    assert info['HT_total'] == pytest.approx(15.0) and info['HT_roda'] == pytest.approx(3.75)
    an = Analise(m)
    assert not any('sem bloco "ponte"' in a for a in an.avisos)
    r = an.caso('PR@+2.00')                                   # as 2 rodas no vao (s = 2 e 4 m)
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(80 * 1.25)
    assert sum(v[1] for v in r.reacoes.values()) == pytest.approx(0.0, abs=1e-9)
    rt = an.caso('PR@+2.00 T+')
    assert sum(v[1] for v in rt.reacoes.values()) == pytest.approx(-7.5)   # reacao equilibra +7,5 kN em y
    assert sum(v[2] for v in rt.reacoes.values()) == pytest.approx(100.0)
    rl = an.caso('PR@+2.00 L-')
    assert sum(v[0] for v in rl.reacoes.values()) == pytest.approx(8.0)    # 10 % de 80 kN, sentido -x


def test_ponte_botoeira_e_validacao():
    m = de_dict(_ponte(comando='botoeira', carga_icada=100, peso_trole=20, peso_ponte=60))
    pr = m.info_moveis[0]['ponte']
    assert pr['impacto'] == pytest.approx(0.10) and pr['HT_total'] == pytest.approx(12.0)
    with pytest.raises(ValueError):
        de_dict(_ponte(comando='helicoptero', carga_icada=100))
    with pytest.raises(ValueError):
        de_dict(_ponte(comando='cabine', carga_icada=0))
