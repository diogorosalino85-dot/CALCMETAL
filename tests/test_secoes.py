"""Validacao das propriedades de secao contra formulas fechadas e tabelas."""
import math
import pytest
from calcmetal import secoes as S


def ap(a, b, tol):
    assert a == pytest.approx(b, rel=tol), f'{a} != {b}'


def test_u_cantos_vivos_formulas_fechadas():
    bw, bf, t = 200.0, 75.0, 2.0
    s = S.u_simples('U', bw, bf, t, ri=-t / 2)        # rm = 0 -> cantos vivos
    h, b, tt = (bw - t) / 1e3, (bf - t / 2) / 1e3, t / 1e3
    ap(s.A, tt * (h + 2 * b), 1e-9)
    ap(s.Iy, tt * h**3 / 12 + 2 * b * tt * (h / 2)**2, 1e-9)
    ap(s.Cw, tt * b**3 * h**2 / 12 * (3 * b + 2 * h) / (6 * b + h), 1e-9)
    e = 3 * b**2 / (6 * b + h)                          # centro de cisalhamento a partir da alma
    xc = b**2 / (h + 2 * b)                             # centroide a partir da alma
    ap(abs(s.y0), e + xc, 1e-9)
    ap(s.J, tt**3 * (h + 2 * b) / 3, 1e-9)
    assert s.alpha == 0


def test_ue_cantos_vivos_aisi():
    """Formulas do AISI (Cold-Formed Steel Design Manual) para U enrijecido, linha media."""
    bw, bf, D, t = 200.0, 75.0, 25.0, 2.0
    s = S.u_enrijecido('Ue', bw, bf, D, t, ri=-t / 2)
    a, b, c, tt = (bw - t) / 1e3, (bf - t) / 1e3, (D - t / 2) / 1e3, t / 1e3
    Ix = tt * a**3 / 12 + 2 * b * tt * (a / 2)**2 + 2 * (tt * c**3 / 12 + c * tt * (a / 2 - c / 2)**2)
    ap(s.Iy, Ix, 1e-9)
    m = b * tt / (12 * Ix) * (6 * c * a**2 + 3 * b * a**2 - 8 * c**3)
    xc = (2 * b * tt * b / 2 + 2 * c * tt * b) / s.A
    ap(abs(s.y0), m + xc, 1e-9)
    num = 2 * a**3 * b + 3 * a**2 * b**2 + 48 * c**4 + 112 * b * c**3 + 8 * a * c**3 + 48 * a * b * c**2 \
        + 12 * a**2 * c**2 + 12 * a**2 * b * c + 6 * a**3 * c
    den = 6 * a**2 * b + (a + 2 * c)**3 - 24 * a * c**2
    ap(s.Cw, a**2 * b**2 * tt / 12 * num / den, 1e-9)


def test_cantos_arredondados_area():
    bw, bf, t = 100.0, 50.0, 2.0
    s = S.u_simples('U', bw, bf, t)                     # ri = t
    rm = 1.5 * t
    retos = (bw - t - 2 * rm) + 2 * (bf - t / 2 - rm)
    A = t * (retos + 2 * math.pi / 2 * rm) / 1e6
    ap(s.A, A, 2e-3)                                    # arcos discretizados em cordas


def test_tubo_retangular_bredt():
    h, b, t = 150.0, 60.0, 3.0
    s = S.tubo_retangular('BOX', h, b, t, ri=-t / 2)
    Am = (b - t) * (h - t) / 1e6
    p = 2 * ((b - t) + (h - t)) / 1e3
    ap(s.J, 4 * Am**2 * (t / 1e3) / p, 1e-9)
    assert s.Cw == 0 and s.alpha == 0 and abs(s.y0) < 1e-12


def test_tubo_circular():
    s = S.tubo_circular('T', 100.0, 5.0)
    ap(s.A, math.pi * (0.1**2 - 0.09**2) / 4, 1e-12)
    ap(s.J, 2 * s.Iy, 1e-12)


def test_cantoneira_eixos_principais():
    s = S.cantoneira_ff('L', 50.0, 3.0, ri=-1.5)
    assert abs(abs(s.alpha) - 45) < 1e-6               # abas iguais: eixos principais a 45 graus
    b, t = (50 - 1.5) / 1e3, 3e-3                        # aba pela linha media
    ap(s.Iy, t * b**3 / 3, 1e-9)                         # eixo forte (perpendicular a simetria)
    ap(s.Iz, t * b**3 / 12, 1e-9)                        # eixo fraco (de simetria)
    ap(s.A, 2 * b * t, 1e-9)


def test_cantoneira_flexao_obliqua_na_analise():
    from calcmetal import Modelo, Analise, ENGASTE
    s = S.cantoneira_ff('L 50x3', 50.0, 3.0)
    m = Modelo(); m.caso_peso_proprio = None; m.secoes[s.nome] = s
    L, P, E = 2.0, -1.0, 200e6
    m.no(1, 0, 0, 0, ENGASTE); m.no(2, L, 0, 0); m.barra(1, 1, 2, s.nome)
    m.carga_no('Q', 2, Fz=P)
    d = Analise(m).caso('Q').deslocamento(2)
    a = math.radians(s.alpha)
    k = P * L**3 / (3 * E)
    ap(d[2], k * (math.cos(a)**2 / s.Iy + math.sin(a)**2 / s.Iz), 1e-9)
    ap(abs(d[1]), abs(k * math.sin(a) * math.cos(a) * (1 / s.Iy - 1 / s.Iz)), 1e-9)


def test_z_ponto_simetrico():
    s = S.z_enrijecido('Ze', 200.0, 75.0, 20.0, 2.0)
    assert abs(s.y0) < 1e-9 and abs(s.z0) < 1e-9        # centro de cisalhamento = centroide
    assert s.alpha != 0 and s.Iy > s.Iz


def test_perfil_i_soldado():
    s = S.perfil_i('I', 300.0, 150.0, 9.5, 6.3)
    d, bf, tf, tw = 0.3, 0.15, 0.0095, 0.0063
    ap(s.Iy, (bf * d**3 - (bf - tw) * (d - 2 * tf)**3) / 12, 1e-12)
    ap(s.Cw, tf * bf**3 * (d - tf)**2 / 24, 1e-12)


@pytest.mark.skipif(not S.catalogo(), reason='catalogo nao importado')
def test_catalogo_w150x13():
    s = S.por_nome('W 150 x 13')
    ap(s.A, 16.6e-4, 1e-6); ap(s.Iy, 635e-8, 1e-6); ap(s.Cw, 4181e-12, 1e-6)
    calc = S.perfil_i('x', *[v * 1000 for v in s.dims])
    ap(calc.Iy, s.Iy, 0.07)                              # sem raios de concordancia: ~6% menor


@pytest.mark.parametrize('nome', [
    'Ue 200x75x25x2,65', 'UENR 90 x 40 x 12 x 0.95', 'U 90 x 40 x 1.2', '[ 92 x 40 x 0.95',
    'CART 30 x 40 x 12 x 0.8', 'Cr 50x100x20x2', 'Ze 200x75x20x2', 'Z 200x75x2', 'L 50x2', 'L 60x40x2',
    'BOX 150 x 60 x 3', 'TUBO 48.3 x 3', 'CA 142 x 40 x 12 x 0.95', 'IENR 90x40x12x0.95',
    'I 300x150x9.5x6.3', 'LLM 50.8 x 6.35', 'RET 50 x 6.35', 'RED 12.7', 'ULAM 76.2 x 35.8 x 6.9 x 4.32',
    'WT 150 x 50 x 8 x 6'])
def test_nomes(nome):
    s = S.por_nome(nome)
    assert s.A > 0 and s.Iy > 0 and s.Iz > 0 and s.J > 0 and s.Wy > 0
    assert s.Iy >= s.Iz * 0.999 or s.tipo in ('Cr', 'L', 'RET', 'CA', 'IE', 'L lam', 'T', 'TR', 'U lam')


def test_nome_invalido():
    with pytest.raises(ValueError):
        S.por_nome('XYZ 10')


# ------------------------------------------------------------- perfis compostos (2L, 2U, CU)
def test_dupla_cantoneira_encostada():
    L, d = S.por_nome('L 50x3'), S.por_nome('2L 50x3')
    assert d.tipo == '2L' and d.alpha == pytest.approx(0.0)
    assert d.A == pytest.approx(2 * L.A, rel=1e-9)
    assert d.Iy == pytest.approx(2 * (L.Iy + L.Iz) / 2, rel=1e-6)   # eixo horizontal: 2 x Iyy geometrico
    assert d.J == pytest.approx(2 * L.J, rel=1e-9)
    assert d.y0 == pytest.approx(0.0, abs=1e-9) and d.z0 < 0         # CC no encontro das abas, abaixo do CG
    assert d.r_comp == pytest.approx(min(L.ry, L.rz))
    assert S.por_nome('2L 50x50x3').A == pytest.approx(d.A)


def test_dupla_cantoneira_afastada_aumenta_iz():
    a, b = S.por_nome('2L 60x40x2'), S.por_nome('2L 60x40x2 e8')
    assert b.A == pytest.approx(a.A) and b.Iy == pytest.approx(a.Iy) and b.Iz > a.Iz


def test_duplo_u_e_caixa_2u():
    u, i, c = S.por_nome('U 150x50x2'), S.por_nome('2U 150x50x2'), S.por_nome('CU 150x50x2')
    assert i.tipo == '2U' and c.tipo == 'CU'
    assert i.A == pytest.approx(2 * u.A) and c.A == pytest.approx(2 * u.A, rel=1e-3)
    assert i.Iy == pytest.approx(2 * u.Iy, rel=1e-9)
    assert i.y0 == pytest.approx(0.0, abs=1e-9) and i.z0 == pytest.approx(0.0, abs=1e-9)
    assert c.J > 1000 * i.J                                           # caixa fechada
    assert S.por_nome('2U 150x50x2 e10').Iz > i.Iz


def test_familias_compostas_aceitam_afastamento_zero():
    assert S.construir('x', '2L', [50, 50, 3, 0]).A == pytest.approx(S.por_nome('2L 50x3').A)
    assert S.construir('x', '2U', [150, 50, 2, 110]).Iz == pytest.approx(S.por_nome('2U 150x50x2 e10').Iz)
    with pytest.raises(ValueError):
        S.construir('x', '2L', [50, 50, 0, 0])


def test_cantoneiras_de_frente_e_barras_redondas_duplas():
    a, f = S.por_nome('2L 30x2'), S.por_nome('2LF 30x30x2 e20')
    assert f.tipo == '2LF' and f.espacado and not a.espacado
    assert f.A == pytest.approx(a.A) and f.Iy == pytest.approx(a.Iy, rel=1e-6)
    assert f.Iz > S.por_nome('2LF 30x2').Iz > a.Iz                    # pernas por fora, mais afastadas
    r1, r2 = S.por_nome('RED 10'), S.por_nome('2RED 10 e30')
    c = 0.005 + 0.015
    assert r2.A == pytest.approx(2 * r1.A) and r2.Iy == pytest.approx(2 * r1.Iy)
    assert r2.Iz == pytest.approx(2 * (r1.Iz + r1.A * c**2))
    assert S.construir('x', '2RED', [10, 50]).Iz == pytest.approx(r2.Iz)


def test_aviso_perfil_inexistente():
    from calcmetal.arquivo import de_dict
    from calcmetal import Analise
    assert S.nome_suspeito('2L 30 x 2.25 (meu)') and not S.nome_suspeito('2L 30x30x2.25 e8')
    d = dict(nos=[dict(id=1, x=0, y=0, z=0, apoio='engaste'), dict(id=2, x=0, y=0, z=2)],
             barras=[dict(id=7, ni=1, nf=2, secao='2L 30 x 2.25 (meu)')], peso_proprio='PP')
    an = Analise(de_dict(d))
    assert any('2L 30 x 2.25 (meu)' in a and 'barras 7' in a for a in an.avisos)


def test_catalogo_dims_editor_e_api_perfil():
    import servidor
    for nome, familia in [('W 150 x 13', 'I'), ('ULAM 25.4 x 1.2', 'ULAM'), ('LLM 15.9 x 3.2', 'LLM'), ('WT 150 x 13', 'T')]:
        r = servidor.api_perfil(nome)
        assert 'dims' in r and len(r['dims']) == len(S.FAMILIAS[familia][1])
        s2 = S.construir('copia', familia, r['dims'])
        assert s2.A > 0
    assert 'dims' not in servidor.api_perfil('Ue 150 x 60 x 20 x 2')


def test_duplo_ue():
    from calcmetal.materiais import material
    from calcmetal import capacidade as CAP
    from calcmetal.dimensionamento import nbr14762
    ie = S.por_nome('IE 150x60x20x2')
    s0 = S.por_nome('2Ue 150x60x20x2')
    s10 = S.por_nome('2Ue 150x60x20x2 e10')
    assert s0.tipo == '2Ue' and s0.componente == '2Ue 150x60x20x2 (1 Ue)'
    assert s0.A == pytest.approx(ie.A) and s0.Iy == pytest.approx(ie.Iy) and s0.Iz == pytest.approx(ie.Iz)
    assert s10.A == pytest.approx(s0.A) and s10.Iy == pytest.approx(s0.Iy) and s10.Iz > s0.Iz
    assert S.construir('x', '2Ue', [150, 60, 20, 2, 130]).Iz == pytest.approx(s10.Iz)
    assert S.construir('x', '2Ue', [150, 60, 20, 2, 0]).Iz == pytest.approx(s0.Iz)
    assert not S.nome_suspeito('2Ue 150x60x20x2 e10')
    mat = material('ASTM A36')
    u1 = S.por_nome('Ue 150x60x20x2')
    assert nbr14762.cortante(s0, mat, 'z') == pytest.approx(2 * nbr14762.cortante(u1, mat, 'z'))
    assert nbr14762.cortante(s0, mat, 'y') == pytest.approx(2 * nbr14762.cortante(u1, mat, 'y'))
    r = CAP.capacidade(s10, mat, 5.0, memoria=False)
    assert r['max'] > 0 and r['norma'] == 'NBR 14762'
