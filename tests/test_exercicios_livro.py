"""Regressao contra exercicios resolvidos (exercicio 1.pdf e exercicio 2.pdf, pasta CALC).
Detalhes e comparacao completa: ferramentas/conferir_exercicios.py"""
import math
import pytest
from calcmetal import secoes as S, Modelo, Analise, ARTICULADO
from calcmetal.materiais import material
from calcmetal.dimensionamento import nbr8800 as N8, comum

pytestmark = pytest.mark.skipif(not S.catalogo(), reason='catalogo nao importado')


def _mat(nome, E=205e6):
    m = material(nome); m.E = E; m.G = 77e6
    return m


def _2l(b, t, e):
    b, t, e = b / 1000, t / 1000, e / 1000
    rets = []
    for sg in (-1, 1):
        a, c, d = sg * e / 2, sg * (e / 2 + t), sg * (e / 2 + b)
        rets += [(min(a, c), max(a, c), 0, b), (min(c, d), max(c, d), 0, t)]
    p = S.retangulos(rets, J=2 * (2 * b - t) * t**3 / 3, sc=(0.0, t / 2))
    return S._secao('2L', p, 'L lam', (b, b, t))


def test_ex1_01_tracao_l4():
    s, m = S.por_nome('LLM 101.6 X 6.35'), _mat('ASTM A36')
    Ct = 1 - 2.77 / 10.5
    assert min(s.A * m.fy / 1.1, Ct * s.A * m.fu / 1.35) == pytest.approx(272.81, rel=0.01)


def test_ex1_05_w150_flexotorcao():
    s, m = S.por_nome('W 150 X 22.5'), _mat('ASTM A572 GR50')
    c = N8.compressao(s, m, 0.7 * 2.696, 0.7 * 2.696, 2.696)
    assert c['Ne'] == pytest.approx(1678.45, rel=0.005)          # torcao governa
    assert c['NcRd'] == pytest.approx(708.72, rel=0.005)


@pytest.mark.parametrize('b,t,esperado', [(50.8, 3.2, 40.83), (76.2, 4.76, 174.6)])
def test_ex1_06_07_dupla_cantoneira_com_q(b, t, esperado):
    s, m = _2l(b, t, 7.94), _mat('ASTM A36')
    assert N8.compressao(s, m, 2.5, 2.5, 2.5)['NcRd'] == pytest.approx(esperado, rel=0.01)


def test_ex1_04_2l_sem_flexotorcao_igual_livro():
    s, m = _2l(76.2, 6.35, 15.9), _mat('ASTM A36')            # afastamento que reproduz ry = 3,73 cm do livro
    g = comum.cargas_globais(s, m.E, m.G, 1.3475, 2.695, 2.695)
    lam0 = math.sqrt(s.A * m.fy / min(g['Ny'], g['Nz']))
    assert comum.chi_compressao(lam0) * s.A * m.fy / 1.1 == pytest.approx(323.0, rel=0.01)
    assert g['Ne'] < min(g['Ny'], g['Nz'])                       # NBR 8800: flexo-torcao reduz (livro ignorou)


def test_ex2_cbca_portico_fd1_e_coluna_de():
    W = 'W 310 X 38.7'
    m = Modelo(); m.caso_peso_proprio = None
    m.materiais['A572'] = material('ASTM A572 GR50')
    m.secoes[W] = S.por_nome(W)
    m.no(1, 0, 0, 0, ARTICULADO); m.no(2, 0, 0, 6.0); m.no(3, 7.5, 0, 7.322); m.no(4, 15, 0, 6.0)
    m.no(5, 15, 0, 0, ARTICULADO)
    for i, (a, b) in enumerate([(1, 2), (2, 3), (3, 4), (4, 5)], 1):
        m.barra(i, a, b, W, 'A572')
    for bid in (2, 3):
        m.carga_barra('FD1', bid, (0, 0, -5.63))
    m.carga_no('FD1', 2, Fx=0.25)
    r = Analise(m).caso('FD1')
    assert r.reacoes[1][2] == pytest.approx(42.77, abs=0.05)
    assert r.reacoes[1][0] == pytest.approx(13.42, abs=0.05)
    e4 = r.esforcos(4)
    assert abs(e4['My'][0]) == pytest.approx(82.01, abs=0.05)
    assert abs(r.esforcos(1)['My'][-1]) == pytest.approx(80.51, abs=0.05)
    s, a = m.secoes[W], m.materiais['A572']
    c = N8.compressao(s, a, 6.0, 6.0, 6.0)
    assert c['NcRd'] == pytest.approx(317.8, rel=0.005)
    f = N8.flexao(s, a, 'y', 6.0, 6.0, comum.cb(abs(e4['My'])))
    assert f['modo'] == 'FLT' and f['MRd'] == pytest.approx(132.40, rel=0.005)
    assert N8.cortante(s, a, 'z') == pytest.approx(338.35, rel=0.001)
    assert abs(e4['N'][0]) / (2 * c['NcRd']) + abs(e4['My'][0]) / f['MRd'] == pytest.approx(0.69, abs=0.005)
