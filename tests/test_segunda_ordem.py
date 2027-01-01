"""Validacao da analise de 2a ordem contra solucoes exatas (Timoshenko & Gere)."""
import math
import numpy as np
import pytest
from calcmetal import Modelo, Analise, ErroAnalise, ENGASTE, ARTICULADO

E = 200e6
A, IY, IZ, J = 2.0e-3, 8.0e-6, 3.0e-6, 1.0e-7


def base():
    m = Modelo(); m.caso_peso_proprio = None
    m.secao('S', A, IY, IZ, J)
    return m


def pilar_balanco(nel, P, H, L=3.0):
    m = base()
    for i in range(nel + 1):
        m.no(i + 1, 0, 0, L * i / nel, ENGASTE if i == 0 else (False,) * 6)
    for i in range(nel):
        m.barra(i + 1, i + 1, i + 2, 'S')
    m.carga_no('Q', nel + 1, Fx=H, Fz=-P)
    return m


def test_pilar_balanco_varios_elementos():
    L, H = 3.0, 1.0
    Pcr = math.pi**2 * E * IY / (4 * L**2)
    P = 0.4 * Pcr
    k = math.sqrt(P / (E * IY))
    exato = H / (P * k) * (math.tan(k * L) - k * L)
    m = pilar_balanco(4, P, H, L)
    r = Analise(m).segunda_ordem('Q')
    d = r.deslocamento(5)[0]
    assert d == pytest.approx(exato, rel=2e-3)
    # equilibrio na configuracao deformada: M base = H L + P delta
    assert abs(r.reacoes[1][4]) == pytest.approx(H * L + P * d, rel=1e-3)


def test_pilar_balanco_um_elemento_com_pdelta_interno():
    L, H = 3.0, 1.0
    Pcr = math.pi**2 * E * IY / (4 * L**2)
    P = 0.3 * Pcr
    k = math.sqrt(P / (E * IY))
    exato = H / (P * k) * (math.tan(k * L) - k * L)
    r = Analise(pilar_balanco(1, P, H, L)).segunda_ordem('Q')
    assert r.deslocamento(2)[0] == pytest.approx(exato, rel=1e-2)
    e = r.esforcos(1, 41)
    assert abs(e['My'][0]) == pytest.approx(H * L + P * r.deslocamento(2)[0], rel=1e-2)


def test_viga_coluna_biapoiada_carga_uniforme():
    """M meio = q/k^2 (sec(kL/2) - 1)  - uma unica barra (P-delta interno)."""
    L, q = 4.0, -2.0
    Pe = math.pi**2 * E * IY / L**2
    P = 0.5 * Pe
    k = math.sqrt(P / (E * IY))
    m = base()
    m.no(1, 0, 0, 0, (1, 1, 1, 1, 0, 0)); m.no(2, L, 0, 0, (0, 1, 1, 0, 0, 0))
    m.barra(1, 1, 2, 'S'); m.carga_barra('Q', 1, (0, 0, q)); m.carga_no('Q', 2, Fx=-P)
    r = Analise(m).segunda_ordem('Q')
    e = r.esforcos(1, 41)
    exato = abs(q) / k**2 * (1 / math.cos(k * L / 2) - 1)
    assert abs(e['My'][20]) == pytest.approx(exato, rel=5e-3)
    assert abs(e['My'][20]) > abs(q) * L**2 / 8 * 1.8           # amplificacao ~ 1/(1-0,5)


def test_tracao_reduz_momento():
    L, q = 4.0, -2.0
    m = base()
    m.no(1, 0, 0, 0, (1, 1, 1, 1, 0, 0)); m.no(2, L, 0, 0, (0, 1, 1, 0, 0, 0))
    m.barra(1, 1, 2, 'S'); m.carga_barra('Q', 1, (0, 0, q)); m.carga_no('Q', 2, Fx=+100.0)
    r = Analise(m).segunda_ordem('Q')
    assert abs(r.esforcos(1, 41)['My'][20]) < abs(q) * L**2 / 8


def test_instabilidade_detectada():
    L = 3.0
    Pcr = math.pi**2 * E * IY / (4 * L**2)
    m = pilar_balanco(4, 1.2 * Pcr, 0.1, L)
    with pytest.raises(ErroAnalise):
        Analise(m).segunda_ordem('Q')


def _portico(H=0.0):
    m = base()
    m.no(1, 0, 0, 0, ENGASTE); m.no(2, 6, 0, 0, ENGASTE); m.no(3, 0, 0, 4); m.no(4, 6, 0, 4)
    m.barra(1, 1, 3, 'S'); m.barra(2, 2, 4, 'S'); m.barra(3, 3, 4, 'S')
    m.carga_barra('G', 3, (0, 0, -20.0))
    if H:
        m.carga_no('W', 3, Fx=H)
    m.acoes = {'G': {'natureza': 'permanente', 'categoria': 'geral'}}
    if H:
        m.acoes['W'] = {'natureza': 'variavel', 'categoria': 'vento'}
    m.combinacao('C1', 'ELU', G=1.5)
    return m


def test_forcas_nocionais_e_b2():
    m = _portico()
    an = Analise(m)
    nomes = an.preparar_segunda_ordem(['C1'], [])
    assert set(nomes) == {'C1 NX+', 'C1 NX-'}                   # sem carga horizontal: dois sentidos
    r = an.resultado('C1 NX+')
    Fx = sum(v[0] for v in r.reacoes.values())
    assert Fx == pytest.approx(-0.003 * 1.5 * 20.0 * 6, rel=1e-6)  # 0,3% da carga gravitacional
    assert an.info2['B2max'] > 1.0
    assert an.info2['classe'] in ('pequena', 'media', 'grande')


def test_nocional_acompanha_vento():
    m = _portico(H=5.0)
    m.combinacao('C2', 'ELU', G=1.0, W=1.4)
    an = Analise(m)
    assert an.preparar_segunda_ordem(['C2'], []) == ['C2 NX+']


def test_reducao_rigidez_aplicada_em_media_deslocabilidade():
    m = _portico()
    m.secoes['S'].Iy = 1.2e-6                                   # portico flexivel -> B2 > 1,1
    an = Analise(m)
    an.preparar_segunda_ordem(['C1'], [])
    assert an.info2['B2max'] > 1.1 and an.info2['reducao'] == 0.8


def test_condensar_lote_bate_com_condensar_e_detecta_singular():
    from calcmetal.elemento import condensar, condensar_lote, rigidez_local
    K = np.array([
        rigidez_local(200e6, 77e6, 2.0e-3, 8.0e-6, 3.0e-6, 1.0e-7, 3.0),
        rigidez_local(200e6, 77e6, 1.5e-4, 2.0e-7, 3.0e-8, 3.0e-11, 2.7),
        rigidez_local(200e6, 77e6, 4.0e-3, 1.5e-5, 5.0e-6, 4.0e-7, 5.2),
    ])
    P = np.array([
        [1.0, -2.0, -3.5, 0.2, 1.4, -0.8, -1.0, -2.0, -3.5, -0.2, -1.1, 0.9],
        [0.0, 0.5, -1.2, 0.0, 0.3, 0.4, 0.0, 0.5, -1.2, 0.0, -0.3, -0.4],
        [-5.0, 1.0, -4.0, 0.1, -2.0, 0.5, 5.0, 1.0, -4.0, -0.1, 2.0, -0.5],
    ])
    mascaras = [
        (False,) * 12,
        (False, False, False, False, True, True, False, False, False, False, False, False),
        (False, False, False, False, False, False, False, False, False, False, True, True),
        (False, False, False, False, True, True, False, False, False, True, True, True),
    ]
    for lib in mascaras:
        Kl, Pl = condensar_lote(K, P, lib)
        for i in range(len(K)):
            ki, pi = condensar(K[i], P[i], lib)
            assert np.allclose(Kl[i], ki, rtol=1e-13, atol=1e-13)
            assert np.allclose(Pl[i], pi, rtol=1e-13, atol=1e-13)

    # liberacao instavel: My nas duas pontas e Vz no fim
    lib_instavel = (False, False, False, False, True, False, False, False, True, False, True, False)
    with pytest.raises(ValueError, match='Liberacoes tornam a barra instavel'):
        condensar_lote(K, P, lib_instavel)

    # lote misto onde so uma barra fica singular na diagonal liberada
    K_sing = K.copy()
    K_sing[1, 4, :] = 0.0
    K_sing[1, :, 4] = 0.0
    with pytest.raises(ValueError, match='Liberacoes tornam a barra instavel'):
        condensar_lote(K_sing, P, mascaras[1])


def test_segunda_ordem_misto_com_rotulas_e_molas():
    from calcmetal import ROTULA
    m = base()
    m.no(1, 0, 0, 0, ENGASTE)
    m.no(2, 6, 0, 0, ENGASTE)
    m.no(3, 0, 0, 4)
    m.no(4, 6, 0, 4, molas=(500.0, 0, 0, 0, 0, 0))
    m.barra(1, 1, 3, 'S')                                       # sem liberacao
    m.barra(2, 2, 4, 'S', lib_f=ROTULA)                         # liberacao no fim
    m.barra(3, 3, 4, 'S', lib_i=ROTULA, lib_f=ROTULA)           # rotulada nas duas pontas
    m.carga_barra('Q', 3, (0, 0, -15.0))
    m.carga_no('Q', 3, Fx=4.0, Fz=-50.0)
    an = Analise(m)
    r1 = an.caso('Q')
    r2 = an.segunda_ordem('Q')
    # equilibrio global vertical e horizontal (reacoes incluem a mola em 4)
    assert sum(v[0] for v in r2.reacoes.values()) == pytest.approx(-4.0, rel=1e-6)
    assert sum(v[2] for v in r2.reacoes.values()) == pytest.approx(15.0 * 6.0 + 50.0, rel=1e-6)
    # 2a ordem aumenta deslocamento lateral sob compressao
    assert r2.deslocamento(3)[0] > r1.deslocamento(3)[0]
    # rotulas na barra 3 zeram momentos nas pontas
    e3 = r2.esforcos(3, 21)
    assert abs(e3['My'][0]) < 1e-6 and abs(e3['My'][-1]) < 1e-6
