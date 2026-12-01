"""Flexao de cantoneira simples laminada e perfil T na NBR 8800 (lacuna Q-04, 2026-11-30).
A NBR 8800 nao trata esses perfis fletidos: adotado AISC 360-16 F9 (T) e F10 (cantoneira)."""
import math
import pytest
from calcmetal import secoes as S
from calcmetal.dimensionamento import nbr8800 as N8
from calcmetal.dimensionamento.comum import parametro_j, momento_critico_cantoneira


class _M:
    E, fy, fu, G = 200e6, 250e3, 400e3, 77e6


M = _M()


def _mcr_f10(a, L):
    rz = math.sqrt(min(a.Iy, a.Iz) / a.A)
    t = a.dims[2]
    k = 4.4 * (-2 * abs(parametro_j(a)[0])) * rz / (L * t)
    return 9 * M.E * a.A * rz * t / (8 * L) * (math.sqrt(1 + k**2) + k)


def test_beta_w_e_rz_l6x4x3_8_tabela_aisc():
    a = S.cantoneira_laminada('L6x4x3/8', 152.4, 9.525, 101.6)
    assert 2 * abs(parametro_j(a)[0]) == pytest.approx(3.14 * 0.0254, rel=0.02)   # beta_w = 3,14 in
    assert a.rz == pytest.approx(0.870 * 0.0254, rel=0.03)                         # rz = 0,870 in


@pytest.mark.parametrize('sec', [lambda: S.por_nome('LLM 101.6 X 6.35'),
                                 lambda: S.cantoneira_laminada('L6x4x3/8', 152.4, 9.525, 101.6)])
@pytest.mark.parametrize('L', [1.5, 3.0, 6.0])
def test_f10_mcr_igual_anexo_e(sec, L):
    a = sec()
    Me = momento_critico_cantoneira(a, M.E, M.G, L, L, 1.0, 'y')[0]
    assert _mcr_f10(a, L) == pytest.approx(Me, rel=0.01)


def test_cantoneira_eixo_maior_flt_f10():
    a = S.por_nome('LLM 101.6 X 6.35')
    L = 3.0
    My = M.fy * a.Wy
    Mcr = _mcr_f10(a, L)
    Mn = min(1.5 * My, (1.92 - 1.17 * math.sqrt(My / Mcr)) * My) if My / Mcr <= 1 else (0.92 - 0.17 * Mcr / My) * Mcr
    r = N8.flexao(a, M, 'y', L, L, 1.0)
    assert r['modo'] == 'FLT'
    assert r['MRd'] == pytest.approx(Mn / 1.10)
    assert N8.flexao(a, M, 'y', 6.0, 6.0, 1.0)['MRd'] < r['MRd']


def test_cantoneira_eixo_menor_sem_flt():
    a = S.por_nome('LLM 101.6 X 6.35')
    r1, r6 = N8.flexao(a, M, 'z', 1.0, 1.0, 1.0), N8.flexao(a, M, 'z', 6.0, 6.0, 1.0)
    assert 'FLT' not in r1['modo'] and r1['MRd'] == pytest.approx(r6['MRd'])
    bt = 101.6 / 6.35
    rq = math.sqrt(M.E / M.fy)
    assert r1['MRd'] == pytest.approx(M.fy * a.Wz * (2.43 - 1.72 * bt / rq) / 1.10)


def _t():
    return S.construir('T', 'T', [200, 150, 12.5, 8])


@pytest.mark.parametrize('L', [1.0, 3.0, 6.0])
def test_t_mcr_f9_proximo_do_anexo_e_e_a_favor_da_seguranca(L):
    t = _t()
    d = 0.200
    jy = abs(parametro_j(t)[0])
    Ne = math.pi**2 * M.E * t.Iz / L**2
    Nt = M.G * t.J / t.r0**2
    B = 2.3 * d / L * math.sqrt(t.Iz / t.J)
    f9 = lambda b: 1.95 * M.E / L * math.sqrt(t.Iz * t.J) * (b + math.sqrt(1 + b**2))
    for cs, b in ((1, B), (-1, -B)):
        Me = abs(cs * Ne * (jy + cs * math.sqrt(jy**2 + t.r0**2 * Nt / Ne)))
        assert f9(b) == pytest.approx(Me, rel=0.30)
    assert f9(-B) <= abs(-Ne * (jy - math.sqrt(jy**2 + t.r0**2 * Nt / Ne)))   # alma comprimida: F9 conservador


def test_t_eixo_y_menor_dos_sentidos():
    t = _t()
    Sxs = t.Iy / t.zc
    Sxc = t.Iy / (0.200 - t.zc)
    My = M.fy * min(Sxs, Sxc)
    for L in (1.0, 3.0, 8.0):
        r = N8.flexao(t, M, 'y', L, L, 1.0)
        assert r['MRd'] <= My / 1.10 + 1e-9
    assert '(alma' in N8.flexao(t, M, 'y', 3.0, 3.0, 1.0)['modo']
    assert N8.flexao(t, M, 'y', 8.0, 8.0, 1.0)['MRd'] <= N8.flexao(t, M, 'y', 1.0, 1.0, 1.0)['MRd']


def test_t_eixo_z_sem_flt():
    t = _t()
    r1, r6 = N8.flexao(t, M, 'z', 1.0, 1.0, 1.0), N8.flexao(t, M, 'z', 6.0, 6.0, 1.0)
    assert r1['MRd'] == pytest.approx(r6['MRd'])
    assert r1['MRd'] <= 1.6 * M.fy * t.Wz / 1.10 + 1e-9


def test_resistencias_mz_usa_ly():
    t = _t()
    comp = dict(Ly=2.0, Lz=5.0, Lt=5.0, Lb=5.0)
    r = N8.resistencias(t, M, comp)
    assert r['MzRd']['MRd'] == pytest.approx(N8.flexao(t, M, 'z', 2.0, 5.0, 1.0)['MRd'])
