"""TT-02 (Reversa): solda de filete e placa de base contra calculo manual.

Cada caso traz a conta aberta no docstring. Os valores esperados sao numeros digitados a partir dessa conta,
nao recalculados pelo programa. Unidades: N e mm na conta, kN no resultado (MPa = N/mm2).

Normas: NBR 8800:2024 6.2.5 e Tabela 9 (metal da solda), 6.5.5 (metal-base), 6.2.6.2 e Tabela 11 (perna e comprimento
minimos), 6.6.5 e 6.7.2 (placa de base); NBR 14762:2010 10.2.3 (filete em chapa fina).
"""
import math

import pytest

from calcmetal import ligacoes

TOL = 1e-3      # 0,1 %: folga para o arredondamento da conta manual


def _solda(**p):
    r = ligacoes.calcular('solda', p)
    return r, {v['nome'].split(' por ')[0] if 'ruptura' in v['nome'] else v['nome'].split(' (')[0]: v for v in r['verificacoes']}


def _placa(**p):
    r = ligacoes.calcular('placa_base', p)
    return r, {v['nome'].split(' (')[0]: v for v in r['verificacoes']}


def _confere(v, Rd, razao):
    assert v['Rd'] == pytest.approx(Rd, rel=TOL)
    assert v['razao'] == pytest.approx(razao, rel=TOL)


# ------------------------------------------------------------------ solda, NBR 8800
def test_8800_governa_metal_da_solda():
    """w = 5, L = 200, t = 8 mm; E70XX (fw = 485); fy = 250, fu = 400 MPa; F = 120 kN.
    Garganta      0,7 x 5 = 3,5 mm;  Aw = 3,5 x 200 = 700 mm2
    Solda         0,6 x 700 x 485 / 1,35 = 203 700 / 1,35 = 150 889 N = 150,89 kN -> 120 / 150,89 = 0,795
    Metal-base    0,6 x 250 x 8 x 200 / 1,10 = 240 000 / 1,10 = 218 182 N = 218,18 kN -> 0,550
    Ruptura       0,6 x 400 x 8 x 200 / 1,35 = 384 000 / 1,35 = 284 444 N = 284,44 kN -> 0,422
    Governa a solda: 0,795."""
    r, v = _solda(norma='8800', w=5, L=200, t=8, eletrodo='E70XX', fy=250, fu=400, F=120)
    assert r['tef_mm'] == pytest.approx(3.5)
    _confere(v['metal da solda'], 150.889, 0.7953)
    _confere(v['metal-base'], 218.182, 0.5500)
    _confere(v['metal-base (ruptura'], 284.444, 0.4219)
    assert r['razao_max'] == pytest.approx(0.7953, rel=TOL)
    assert r['avisos'] == []


def test_8800_governa_metal_base():
    """w = 6, L = 150, t = 4,75 mm; E70XX; fy = 250, fu = 400 MPa; F = 80 kN.
    Garganta      0,7 x 6 = 4,2 mm;  Aw = 4,2 x 150 = 630 mm2
    Solda         0,6 x 630 x 485 / 1,35 = 183 330 / 1,35 = 135 800 N = 135,80 kN -> 80 / 135,80 = 0,589
    Metal-base    0,6 x 250 x 4,75 x 150 / 1,10 = 106 875 / 1,10 = 97 159 N = 97,16 kN -> 0,823
    Governa o metal-base: 0,823."""
    r, v = _solda(norma='8800', w=6, L=150, t=4.75, eletrodo='E70XX', fy=250, fu=400, F=80)
    _confere(v['metal da solda'], 135.800, 0.5891)
    _confere(v['metal-base'], 97.159, 0.8234)
    assert r['razao_max'] == pytest.approx(0.8234, rel=TOL)


def test_8800_eletrodo_e60():
    """Primeiro caso com E60XX (fw = 415): 0,6 x 700 x 415 / 1,35 = 174 300 / 1,35 = 129 111 N = 129,11 kN.
    120 / 129,11 = 0,929."""
    _, v = _solda(norma='8800', w=5, L=200, t=8, eletrodo='E60XX', fy=250, fu=400, F=120)
    _confere(v['metal da solda'], 129.111, 0.9294)


@pytest.mark.parametrize('t, wmin', [(6.3, 3), (6.35, 5), (12.5, 5), (12.6, 6), (19, 6), (19.1, 8)])
def test_8800_perna_minima(t, wmin):
    """Perna minima pela menor espessura: ate 6,3 -> 3; ate 12,5 -> 5; ate 19 -> 6; acima -> 8 mm."""
    avisos = lambda w: [a for a in _solda(norma='8800', w=w, L=200, t=t, F=10)[0]['avisos'] if 'perna' in a]
    assert avisos(wmin) == []
    assert len(avisos(wmin - 0.5)) == 1


def test_8800_comprimento_minimo_4w():
    """w = 12 mm: 4 w = 48 mm. L = 48 passa, L = 47 avisa."""
    avisos = lambda L: [a for a in _solda(norma='8800', w=12, L=L, t=8, F=10)[0]['avisos'] if 'comprimento' in a]
    assert avisos(48) == []
    assert len(avisos(47)) == 1


def test_8800_comprimento_minimo_40_mm_por_cordao():
    """w = 5 mm: 4 w = 20 mm, entao valem os 40 mm. Dois cordoes em L = 79 mm dao 39,5 mm cada: avisa."""
    avisos = lambda L, n: [a for a in _solda(norma='8800', w=5, L=L, t=8, F=10, cordoes=n)[0]['avisos'] if 'comprimento' in a]
    assert avisos(40, 1) == [] and avisos(80, 2) == []
    assert len(avisos(39, 1)) == 1 and len(avisos(79, 2)) == 1


def test_8800_governa_ruptura_do_metal_base():
    """w = 8, L = 100, t = 6 mm; E70XX; fy = 345, fu = 400 MPa (fu < 1,227 fy); F = 100 kN.
    Solda         0,6 x (5,6 x 100) x 485 / 1,35 = 162 960 / 1,35 = 120 711 N = 120,71 kN -> 0,828
    Escoamento    0,6 x 345 x 6 x 100 / 1,10 = 124 200 / 1,10 = 112 909 N = 112,91 kN -> 0,886
    Ruptura       0,6 x 400 x 6 x 100 / 1,35 = 144 000 / 1,35 = 106 667 N = 106,67 kN -> 0,938 (governa)"""
    r, v = _solda(norma='8800', w=8, L=100, t=6, eletrodo='E70XX', fy=345, fu=400, F=100)
    _confere(v['metal da solda'], 120.711, 0.8284)
    _confere(v['metal-base'], 112.909, 0.8857)
    _confere(v['metal-base (ruptura'], 106.667, 0.9375)
    assert r['razao_max'] == pytest.approx(0.9375, rel=TOL)


def test_8800_filete_longo():
    """w = 5, L = 900 mm, t = 8 mm; E70XX; um cordao paralelo a forca: L/w = 180 > 100.
    beta          1,2 - 0,002 x 180 = 0,84
    Solda         0,6 x (3,5 x 900 x 0,84) x 485 / 1,35 = 0,6 x 2 646 x 485 / 1,35 = 769 986 / 1,35 = 570 360 N
                  = 570,36 kN; F = 400 kN -> 0,701"""
    r, v = _solda(norma='8800', w=5, L=900, t=8, eletrodo='E70XX', fy=250, fu=400, F=400)
    _confere(v['metal da solda'], 570.360, 0.7013)
    assert any('filete longo' in a for a in r['avisos'])


@pytest.mark.parametrize('extra, L, rd', [
    ({}, 500, 377.222),                         # L/w = 100: sem reducao; 0,6 x 1 750 x 485 / 1,35
    ({}, 1500, 679.000),                        # L/w = 300: beta = 0,6, efetivo 900 mm; 0,6 x 3 150 x 485 / 1,35
    ({}, 2000, 679.000),                        # L/w = 400 > 300: efetivo 180 w = 900 mm, igual ao anterior
    ({'cordoes': 2}, 900, 679.000),             # 2 x 450 mm, L/w = 90: sem reducao; 0,6 x 3 150 x 485 / 1,35
    ({'direcao': 'normal'}, 900, 679.000),      # filete transversal: sem reducao
])
def test_8800_filete_longo_limites(extra, L, rd):
    """w = 5 mm, garganta 3,5 mm, E70XX. Contas ao lado de cada caso."""
    _, v = _solda(norma='8800', w=5, L=L, t=8, F=100, **extra)
    assert v['metal da solda']['Rd'] == pytest.approx(rd, rel=TOL)


# ------------------------------------------------------------------ solda, NBR 14762
def test_14762_paralela_curta():
    """t = 3, w = 3, L = 60 mm; fu = 400 MPa; E70XX; F = 20 kN paralela ao filete.
    L/t = 60 / 3 = 20 < 25
    Metal-base    (1 - 0,01 x 20) x 3 x 60 x 400 / 1,65 = 0,80 x 72 000 / 1,65 = 34 909 N = 34,91 kN -> 0,573
    Solda         tef = 0,7 x 3 = 2,1 mm;  0,75 x 2,1 x 60 x 485 / 1,65 = 45 832,5 / 1,65 = 27 777 N = 27,78 kN
                  -> 20 / 27,78 = 0,720 (governa)"""
    r, v = _solda(norma='14762', w=3, L=60, t=3, eletrodo='E70XX', fu=400, F=20, direcao='paralela')
    _confere(v['metal-base'], 34.909, 0.5729)
    _confere(v['metal da solda'], 27.777, 0.7200)
    assert r['razao_max'] == pytest.approx(0.7200, rel=TOL)


def test_14762_paralela_longa():
    """t = 3, w = 3, L = 90 mm; fu = 400 MPa; E70XX; F = 30 kN paralela.
    L/t = 90 / 3 = 30 >= 25
    Metal-base    0,75 x 3 x 90 x 400 / 2,00 = 81 000 / 2,00 = 40 500 N = 40,50 kN -> 0,741 (governa)
    Solda         0,75 x 2,1 x 90 x 485 / 1,65 = 68 748,75 / 1,65 = 41 666 N = 41,67 kN -> 0,720"""
    r, v = _solda(norma='14762', w=3, L=90, t=3, eletrodo='E70XX', fu=400, F=30, direcao='paralela')
    _confere(v['metal-base'], 40.500, 0.7407)
    _confere(v['metal da solda'], 41.666, 0.7200)
    assert r['razao_max'] == pytest.approx(0.7407, rel=TOL)


def test_14762_limite_25_usa_formula_longa():
    """t = 2, L = 50 mm: L/t = 25 exato -> 0,75 x 2 x 50 x 400 / 2,00 = 15 000 N = 15,00 kN.
    (A formula curta daria 0,75 x 40 000 / 1,65 = 18,18 kN.)"""
    _, v = _solda(norma='14762', w=2, L=50, t=2, fu=400, F=10)
    _confere(v['metal-base'], 15.000, 0.6667)


def test_14762_forca_normal():
    """Dados do caso curto, F = 20 kN normal ao filete.
    Metal-base    3 x 60 x 400 / 1,55 = 72 000 / 1,55 = 46 452 N = 46,45 kN -> 0,431
    Solda         27,78 kN (igual ao caso paralelo) -> 0,720"""
    _, v = _solda(norma='14762', w=3, L=60, t=3, eletrodo='E70XX', fu=400, F=20, direcao='normal')
    _confere(v['metal-base'], 46.452, 0.4306)
    _confere(v['metal da solda'], 27.777, 0.7200)


def test_14762_chapa_ate_2_5_so_metal_base():
    """t = 2,5, L = 50 mm (L/t = 20): so o metal-base entra.
    (1 - 0,20) x 2,5 x 50 x 400 / 1,65 = 40 000 / 1,65 = 24 242 N = 24,24 kN; F = 12 kN -> 0,495.
    Com t = 2,65 mm o metal da solda passa a ser verificado."""
    _, v = _solda(norma='14762', w=2.5, L=50, t=2.5, fu=400, F=12)
    assert list(v) == ['metal-base']
    _confere(v['metal-base'], 24.242, 0.4950)
    assert 'metal da solda' in _solda(norma='14762', w=2.5, L=50, t=2.65, fu=400, F=12)[1]


# ------------------------------------------------------------------ placa de base, caso C1
def test_placa_governa_n():
    """Pilar d = bf = 200; placa 300 x 300 mm, fy = 250; fck = 25 MPa; A2/A1 = 1; N = 500 kN; V = 100 kN; mu = 0,4.
    Pressao       500 000 / (300 x 300) = 5,556 MPa
    Resistente    0,85 x 25 / (1,4 x 1,4) = 21,25 / 1,96 = 10,842 MPa -> 5,556 / 10,842 = 0,512
    Balancos      m = (300 - 0,95 x 200) / 2 = 55;  n = (300 - 0,80 x 200) / 2 = 70;  n' = raiz(200 x 200) / 4 = 50 mm
    Espessura     70 x raiz(2 x 5,556 x 1,10 / 250) = 70 x raiz(0,048889) = 70 x 0,22111 = 15,48 mm
    Atrito        0,4 x 500 / 1,4 = 142,86 kN -> 100 / 142,86 = 0,700"""
    r, v = _placa(N=500, V=100, d=200, bf=200, B=300, Lp=300, fy=250, fck=25, A2_A1=1, mu=0.4)
    assert v['pressao no concreto']['Sd'] == pytest.approx(5.5556, rel=TOL)
    _confere(v['pressao no concreto'], 10.842, 0.5124)
    _confere(v['cisalhamento por atrito na base'], 142.857, 0.7000)
    assert (r['m'], r['n'], r['n1'], r['l_max_mm']) == pytest.approx((55, 70, 50, 70))
    assert r['tp_min_mm'] == pytest.approx(15.478, rel=TOL)
    assert r['razao_max'] == pytest.approx(0.7000, rel=TOL)
    assert any('C1' in a for a in r['avisos'])


def test_placa_governa_m():
    """Pilar d = 200, bf = 100; placa B = 200 x Lp = 400 mm; N = 400 kN.
    Pressao       400 000 / 80 000 = 5,0 MPa
    Balancos      m = (400 - 190) / 2 = 105;  n = (200 - 80) / 2 = 60;  n' = raiz(20 000) / 4 = 35,36 mm
    Espessura     105 x raiz(2 x 5,0 x 1,10 / 250) = 105 x raiz(0,044) = 105 x 0,20976 = 22,03 mm"""
    r, _ = _placa(N=400, d=200, bf=100, B=200, Lp=400, fy=250, fck=25)
    assert (r['m'], r['n'], r['n1']) == pytest.approx((105, 60, 35.355), rel=TOL)
    assert r['tp_min_mm'] == pytest.approx(22.025, rel=TOL)


def test_placa_governa_n_linha():
    """Pilar d = bf = 400; placa 410 x 410 mm (justa no pilar); N = 1000 kN.
    Pressao       1 000 000 / 168 100 = 5,949 MPa
    Balancos      m = (410 - 380) / 2 = 15;  n = (410 - 320) / 2 = 45;  n' = raiz(160 000) / 4 = 100 mm
    Espessura     100 x raiz(2 x 5,949 x 1,10 / 250) = 100 x raiz(0,052350) = 22,88 mm"""
    r, _ = _placa(N=1000, d=400, bf=400, B=410, Lp=410, fy=250, fck=25)
    assert r['l_max_mm'] == pytest.approx(100)
    assert r['tp_min_mm'] == pytest.approx(22.880, rel=TOL)


@pytest.mark.parametrize('a2_a1, rd', [(0.5, 10.842), (1, 10.842), (2.25, 16.263), (4, 21.684), (9, 21.684)])
def test_placa_confinamento(a2_a1, rd):
    """fck = 25 MPa: 10,842 x raiz(A2/A1), limitado a 1,7 x 25 / 1,96 = 21,684 MPa.
    2,25 -> 10,842 x 1,5 = 16,263;  4 -> 10,842 x 2 = 21,684 (no limite);  9 -> fica em 21,684;
    menor que 1 -> usa 1."""
    _, v = _placa(N=500, d=200, bf=200, B=300, Lp=300, fck=25, A2_A1=a2_a1)
    assert v['pressao no concreto']['Rd'] == pytest.approx(rd, rel=TOL)


@pytest.mark.parametrize('N, fck, mu, rd', [(1800, 25, 0.4, 321.429), (1100, 25, 0.4, 314.286), (3000, 50, 0.4, 360.0)])
def test_placa_limite_do_atrito(N, fck, mu, rd):
    """Placa 300 x 300 mm (90 000 mm2), A2/A1 = 4. Atrito = menor entre mu N / 1,4 e tau A, tau = 0,2 fck / 1,4 <= 4 MPa.
    N = 1800, fck 25: 0,4 x 1800 / 1,4 = 514,3;  tau = 5 / 1,4 = 3,571;  3,571 x 90 000 = 321,4 kN (governa o limite)
    N = 1100, fck 25: 0,4 x 1100 / 1,4 = 314,3 kN (governa o atrito);  limite 321,4 kN
    N = 3000, fck 50: 0,4 x 3000 / 1,4 = 857,1;  tau = 10 / 1,4 = 7,14 -> 4 MPa;  4 x 90 000 = 360,0 kN (governa 4 MPa)"""
    _, v = _placa(N=N, V=100, d=200, bf=200, B=300, Lp=300, fck=fck, A2_A1=4, mu=mu)
    assert v['cisalhamento por atrito na base']['Rd'] == pytest.approx(rd, rel=TOL)


def test_placa_sem_compressao_nao_tem_atrito():
    """N = 0: atrito 0,4 x 0 / 1,4 = 0 kN. Com V = 10 kN a razao e infinita (nao atende)."""
    r, _ = _placa(N=0, V=10, d=200, bf=200, B=300, Lp=300)
    assert r['razao_max'] == math.inf
