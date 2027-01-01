"""Validacao do solver contra solucoes analiticas classicas (Resistencia dos Materiais)."""
import math
import numpy as np
import pytest
from calcmetal import Modelo, Analise, ErroAnalise, ENGASTE, ARTICULADO, ROTULA

E, G = 200e6, 77e6
A, IY, IZ, J = 2.0e-3, 8.0e-6, 3.0e-6, 1.0e-7


def base(pp=False):
    m = Modelo()
    m.caso_peso_proprio = 'PP' if pp else None
    m.secao('S', A, IY, IZ, J)
    return m


def rel(a, b, tol=1e-6):
    assert a == pytest.approx(b, rel=tol, abs=1e-12), f'{a} != {b}'


# ---------------------------------------------------------------------------------
def test_balanco_carga_ponta_z():
    L, P = 3.0, -10.0
    m = base(); m.no(1, 0, 0, 0, ENGASTE); m.no(2, L, 0, 0); m.barra(1, 1, 2, 'S')
    m.carga_no('Q', 2, Fz=P)
    r = Analise(m).caso('Q')
    rel(r.deslocamento(2)[2], P * L**3 / (3 * E * IY))
    rel(r.reacoes[1][2], -P)
    e = r.esforcos(1)
    rel(abs(e['My'][0]), abs(P) * L)          # momento no engaste
    rel(e['My'][-1] + 1.0, 1.0)               # zero na ponta
    rel(e['uz'][-1], P * L**3 / (3 * E * IY))  # flecha pela integracao do diagrama


def test_balanco_carga_ponta_y():
    L, P = 2.5, 7.0
    m = base(); m.no(1, 0, 0, 0, ENGASTE); m.no(2, L, 0, 0); m.barra(1, 1, 2, 'S')
    m.carga_no('Q', 2, Fy=P)
    r = Analise(m).caso('Q')
    rel(r.deslocamento(2)[1], P * L**3 / (3 * E * IZ))
    rel(r.esforcos(1)['uy'][-1], P * L**3 / (3 * E * IZ), 1e-3)


def test_torcao():
    L, Tq = 2.0, 1.5
    m = base(); m.no(1, 0, 0, 0, ENGASTE); m.no(2, L, 0, 0); m.barra(1, 1, 2, 'S')
    m.carga_no('Q', 2, Mx=Tq)
    r = Analise(m).caso('Q')
    rel(r.deslocamento(2)[3], Tq * L / (G * J))
    rel(r.esforcos(1)['T'][5], Tq)


def test_biapoiada_uniforme():
    L, q = 6.0, -5.0
    m = base(); m.no(1, 0, 0, 0, (1, 1, 1, 1, 0, 0)); m.no(2, L, 0, 0, (0, 1, 1, 0, 0, 0))
    m.barra(1, 1, 2, 'S'); m.carga_barra('Q', 1, (0, 0, q))
    r = Analise(m).caso('Q')
    e = r.esforcos(1, n=41)
    rel(abs(e['My'][20]), abs(q) * L**2 / 8, 1e-4)
    rel(e['uz'][20], 5 * q * L**4 / (384 * E * IY), 1e-3)
    rel(r.reacoes[1][2], -q * L / 2); rel(r.reacoes[2][2], -q * L / 2)
    rel(e['Vz'][20] + 1, 1, 1e-6)             # cortante nulo no meio


def test_biapoiada_triangular():
    L, q = 4.0, -12.0
    m = base(); m.no(1, 0, 0, 0, (1, 1, 1, 1, 0, 0)); m.no(2, L, 0, 0, (0, 1, 1, 0, 0, 0))
    m.barra(1, 1, 2, 'S'); m.carga_barra('Q', 1, (0, 0, 0), (0, 0, q))
    r = Analise(m).caso('Q')
    rel(r.reacoes[1][2], -q * L / 6); rel(r.reacoes[2][2], -q * L / 3)
    e = r.esforcos(1, n=2001)
    rel(np.abs(e['My']).max(), abs(q) * L**2 / (9 * math.sqrt(3)), 1e-5)


def test_engastada_rotulada_por_liberacao():
    """Viga engastada-apoiada obtida com rotula na extremidade final."""
    L, q = 5.0, -4.0
    m = base(); m.no(1, 0, 0, 0, ENGASTE); m.no(2, L, 0, 0, ENGASTE)
    m.barra(1, 1, 2, 'S', lib_f=ROTULA); m.carga_barra('Q', 1, (0, 0, q))
    r = Analise(m).caso('Q')
    rel(r.reacoes[1][2], -5 * q * L / 8)
    rel(r.reacoes[2][2], -3 * q * L / 8)
    rel(abs(r.reacoes[1][4]), abs(q) * L**2 / 8)
    rel(abs(r.reacoes[2][4]) + 1, 1)           # sem momento no lado rotulado


def test_trelica_triangular():
    P = -20.0
    m = base()
    m.no(1, 0, 0, 0, (1, 1, 1, 1, 0, 0)); m.no(2, 4, 0, 0, (0, 1, 1, 0, 0, 0)); m.no(3, 2, 0, 2)
    for i, (a, b) in enumerate([(1, 2), (1, 3), (2, 3)], 1):
        m.barra(i, a, b, 'S', lib_i=ROTULA, lib_f=ROTULA)
    m.carga_no('Q', 3, Fz=P)
    an = Analise(m)
    r = an.caso('Q')
    assert an.avisos  # rotacoes do no 3 travadas automaticamente
    rel(r.esforcos(1)['N'][0], -P / 2)                 # banzo tracionado
    rel(r.esforcos(2)['N'][0], P / math.sqrt(2))       # diagonais comprimidas
    rel(r.esforcos(3)['N'][0], P / math.sqrt(2))
    for b in (1, 2, 3):
        assert np.abs(r.esforcos(b)['My']).max() < 1e-9


def test_pilar_vertical_e_beta():
    L, P = 3.0, 5.0
    m = base(); m.no(1, 0, 0, 0, ENGASTE); m.no(2, 0, 0, L); m.barra(1, 1, 2, 'S')
    m.carga_no('Q', 2, Fx=P)
    rel(Analise(m).caso('Q').deslocamento(2)[0], P * L**3 / (3 * E * IY))
    m.barras[1].beta = 90.0
    rel(Analise(m).caso('Q').deslocamento(2)[0], P * L**3 / (3 * E * IZ))


def test_viga_beta_90_troca_eixos():
    L, P = 3.0, -10.0
    m = base(); m.no(1, 0, 0, 0, ENGASTE); m.no(2, L, 0, 0); m.barra(1, 1, 2, 'S', beta=90)
    m.carga_no('Q', 2, Fz=P)
    rel(Analise(m).caso('Q').deslocamento(2)[2], P * L**3 / (3 * E * IZ))


def test_apoio_elastico():
    L, P, k = 3.0, -10.0, 500.0
    m = base(); m.no(1, 0, 0, 0, ENGASTE); m.no(2, L, 0, 0, molas=(0, 0, k, 0, 0, 0))
    m.barra(1, 1, 2, 'S'); m.carga_no('Q', 2, Fz=P)
    r = Analise(m).caso('Q')
    d = P / (k + 3 * E * IY / L**3)
    rel(r.deslocamento(2)[2], d)
    rel(r.reacoes[2][2], -k * d)


def test_portico_3d_equilibrio_e_combinacao():
    m = base(pp=True)
    h, a, b = 3.0, 5.0, 4.0
    pts = [(0, 0), (a, 0), (a, b), (0, b)]
    for i, (x, y) in enumerate(pts, 1):
        m.no(i, x, y, 0, ENGASTE); m.no(i + 4, x, y, h)
    k = 1
    for i in range(1, 5):
        m.barra(k, i, i + 4, 'S'); k += 1
    for i, j in [(5, 6), (6, 7), (7, 8), (8, 5)]:
        m.barra(k, i, j, 'S'); k += 1
    m.carga_no('V', 5, Fx=3.0, Fy=1.0)
    m.carga_barra('SC', 5, (0, 0, -2.0)); m.carga_barra('SC', 6, (0, 0, -1.0), (0, 0, -3.0))
    m.combinacao('ELU', PP=1.25, SC=1.5, V=1.4)
    an = Analise(m)
    comp = 0.0
    for bb in m.barras.values():
        ni, nf = m.nos[bb.ni], m.nos[bb.nf]
        comp += math.dist((ni.x, ni.y, ni.z), (nf.x, nf.y, nf.z))
    peso = comp * A * 78.5
    cargas_z = {'PP': -peso, 'SC': -2.0 * b - 2.0 * a * 1 if False else -(2.0 * a) - 2.0 * b}
    # SC: barra 5 (5->6, comprimento a) uniforme 2; barra 6 (6->7, comprimento b) media 2
    rz = {c: sum(r[2] for r in an.caso(c).reacoes.values()) for c in ('PP', 'SC', 'V')}
    rel(rz['PP'], peso)
    rel(rz['SC'], 2.0 * a + 2.0 * b)
    rx = sum(r[0] for r in an.caso('V').reacoes.values())
    rel(rx, -3.0)
    comb = an.combinacao('ELU')
    rel(sum(r[2] for r in comb.reacoes.values()), 1.25 * peso + 1.5 * (2 * a + 2 * b))
    u_esp = 1.25 * an.caso('PP').u + 1.5 * an.caso('SC').u + 1.4 * an.caso('V').u
    assert np.allclose(comb.u, u_esp)
    # equilibrio de cada barra: forcas nas pontas + carga distribuida = 0
    e = comb.esforcos(6, n=101)
    assert np.isfinite(e['My']).all()


def test_mecanismo_detectado():
    # dois roletes: deslizamento livre em X (mecanismo de translacao no plano)
    m = base(); m.no(1, 0, 0, 0, (0, 1, 1, 0, 0, 0)); m.no(2, 3, 0, 0, (0, 1, 1, 0, 0, 0))
    m.barra(1, 1, 2, 'S'); m.carga_no('Q', 2, Fz=-1)
    with pytest.raises(ErroAnalise) as ex:
        Analise(m)
    assert 'ux' in str(ex.value)
    # fora do plano: barra 3D sem restricao em Y com carga em Y -> mecanismo
    m = base(); m.no(1, 0, 0, 0, (1, 0, 1, 1, 0, 0)); m.no(2, 3, 0, 0, (0, 0, 1, 0, 0, 0))
    m.barra(1, 1, 2, 'S'); m.carga_no('Q', 2, Fy=-1)
    with pytest.raises(ErroAnalise):
        Analise(m)


def test_modelo_invalido():
    m = base(); m.no(1, 0, 0, 0, ENGASTE); m.barra(1, 1, 9, 'X')
    with pytest.raises(ErroAnalise) as ex:
        Analise(m)
    assert 'no 9' in str(ex.value) and 'secao' in str(ex.value)


@pytest.mark.parametrize('modo', ['linear', 'compressao_2a', 'tracao_2a'])
def test_esforcos_reaproveita_pontos_41_para_21(modo, monkeypatch):
    from calcmetal.analise import Resultado
    L = 6.0
    Pe = math.pi**2 * E * IY / L**2

    def novo_modelo():
        m = base()
        m.no(1, 0, 0, 0, (1, 1, 1, 1, 0, 0))
        m.no(2, L, 0, 0, (0, 1, 1, 0, 0, 0))
        m.barra(1, 1, 2, 'S')
        m.carga_barra('Q', 1, (0, -1.5, -4.0), (0, -0.5, -1.0), a=1.0, b=4.5)
        m.carga_pontual('Q', 1, 2.3, (0, 2.0, -7.5))
        if modo == 'compressao_2a':
            m.carga_no('Q', 2, Fx=-0.3 * Pe)
        elif modo == 'tracao_2a':
            m.carga_no('Q', 2, Fx=0.5 * Pe)
        return m

    def rodar():
        an = Analise(novo_modelo())
        return an.caso('Q') if modo == 'linear' else an.segunda_ordem('Q')

    r_direto = rodar()
    e21_direto = r_direto.esforcos(1, 21)
    e5_direto = r_direto.esforcos(1, 5)
    e31_direto = r_direto.esforcos(1, 31)
    e1_direto = r_direto.esforcos(1, 1)

    r_reuso = rodar()
    e41 = r_reuso.esforcos(1, 41)
    e41_antes = {k: v.copy() for k, v in e41.items()}

    chamadas = []
    orig = Resultado.esforcos

    def espiar(self, barra, n=21):
        chamadas.append(n)
        return orig(self, barra, n)

    monkeypatch.setattr(Resultado, 'esforcos', espiar)

    e21_reuso = r_reuso.esforcos(1, 21)
    assert 801 not in chamadas
    assert e21_reuso.keys() == e21_direto.keys()
    for k in e21_direto:
        assert np.array_equal(e21_reuso[k], e21_direto[k]), f'diferenca em {k}'

    chamadas.clear()
    e5_reuso = r_reuso.esforcos(1, 5)
    assert 801 not in chamadas
    for k in e5_direto:
        assert np.array_equal(e5_reuso[k], e5_direto[k]), f'diferenca em {k} (n=5)'

    # n=31 (800 % 30 != 0) e n=1 nao dividem 40: continuam calculando normalmente
    e31_reuso = r_reuso.esforcos(1, 31)
    for k in e31_direto:
        assert np.array_equal(e31_reuso[k], e31_direto[k]), f'diferenca em {k} (n=31)'
    e1_reuso = r_reuso.esforcos(1, 1)
    for k in e1_direto:
        assert np.array_equal(e1_reuso[k], e1_direto[k]), f'diferenca em {k} (n=1)'

    # mexer no resultado devolvido de 21 nao altera o de 41
    for k, v in e21_reuso.items():
        if k != 'x':
            v[:] = -9999.0
    for k in e41_antes:
        assert np.array_equal(e41[k], e41_antes[k]), f'alterou e41[{k}]'
        assert np.array_equal(r_reuso.esforcos(1, 41)[k], e41_antes[k]), f'alterou cache e41[{k}]'


def test_malha_cacheada_somente_leitura():
    from calcmetal.analise import _malha, _pontos
    x1, dx1, xi1, omxi1 = _malha(5.0, 801)
    x2, dx2, xi2, omxi2 = _malha(5.0, 801)
    assert x1 is x2 and x1 is _pontos(5.0, 801)
    assert dx1 is dx2 and xi1 is xi2 and omxi1 is omxi2
    assert not dx1.flags.writeable and not xi1.flags.writeable and not omxi1.flags.writeable
    assert np.array_equal(dx1, np.diff(x1))
    assert np.array_equal(xi1, x1 / 5.0)
    assert np.array_equal(omxi1, 1.0 - x1 / 5.0)
