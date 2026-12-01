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
