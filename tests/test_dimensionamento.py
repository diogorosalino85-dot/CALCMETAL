import math
import pytest
from calcmetal import secoes as S
from calcmetal.materiais import material
from calcmetal.dimensionamento import comum, nbr14762 as N1, nbr8800 as N2


def test_curvas_basicas():
    assert comum.chi_compressao(1.0) == pytest.approx(0.658)
    assert comum.chi_compressao(2.0) == pytest.approx(0.877 / 4)
    assert N1._mrd_local(100.0, 1e9)[0] == pytest.approx(100.0)
    assert N1._mrd_local(100.0, 100.0)[0] == pytest.approx(85.0)       # lambda = 1 -> 0,85


def test_cb():
    assert comum.cb([1, 1, 1, 1, 1]) == pytest.approx(1.0)
    import numpy as np
    x = np.linspace(0, 1, 41)
    assert comum.cb(4 * x * (1 - x)) == pytest.approx(1.136, abs=2e-3)  # parabola biapoiada


def test_flexotorcao_igual_formula_fechada_nbr():
    """U monossimetrico: raiz da cubica = Nexz da NBR 14762 (9.7.2.2)."""
    s = S.u_enrijecido('Ue', 200, 75, 25, 2.65)
    E, G, L = 200e6, 77e6, 3.0
    g = comum.cargas_globais(s, E, G, L, L, L)
    Nex, Nez = g['Ny'], g['Nt']              # x da norma = eixo de simetria = nosso y'
    k = 1 - (s.y0 / s.r0)**2
    Nexz = (Nex + Nez) / (2 * k) * (1 - math.sqrt(1 - 4 * Nex * Nez * k / (Nex + Nez)**2))
    assert g['Ne'] == pytest.approx(min(Nexz, g['Nz']), rel=1e-9)


def test_cortante_14762_ue():
    s = S.u_enrijecido('Ue', 200, 75, 25, 2.65)
    mat = material('ASTM A36')
    t, h = 0.00265, 0.200 - 4 * 0.00265
    E, fy = 200e6, 250e3
    assert 1.08 * math.sqrt(E * 5 / fy) < h / t <= 1.4 * math.sqrt(E * 5 / fy)
    esperado = 0.65 * t**2 * math.sqrt(5 * fy * E) / 1.10        # ~65,6 kN
    assert N1.cortante(s, mat, 'z') == pytest.approx(esperado, rel=1e-9)
    assert esperado == pytest.approx(65.6, abs=0.1)


def test_tracao():
    s = S.u_enrijecido('Ue', 200, 75, 25, 2.65)
    mat = material('ZAR-230')
    assert N1.tracao(s, mat) == pytest.approx(s.A * 230e3 / 1.10)


@pytest.mark.skipif(not S.catalogo(), reason='catalogo nao importado')
def test_compressao_w150x13_a572():
    s = S.por_nome('W 150 x 13')
    mat = material('ASTM A572 GR50')
    c = N2.compressao(s, mat, 3.0, 3.0, 3.0)
    assert c['Q'] == pytest.approx(1.0)
    assert c['Ne'] == pytest.approx(math.pi**2 * 200e6 * 82e-8 / 9, rel=1e-6)   # eixo fraco governa
    assert c['NcRd'] == pytest.approx(143.3, abs=0.3)                            # calculo manual


@pytest.mark.skipif(not S.catalogo(), reason='catalogo nao importado')
def test_flexao_8800_coerencia():
    s = S.por_nome('W 150 x 13')
    mat = material('ASTM A572 GR50')
    m1 = N2.flexao(s, mat, 'y', 1.0, 1.0, 1.0)['MRd']
    m3 = N2.flexao(s, mat, 'y', 3.0, 3.0, 1.0)['MRd']
    m3cb = N2.flexao(s, mat, 'y', 3.0, 3.0, 2.0)['MRd']
    Zy, _ = comum.modulo_plastico(s)
    assert m3 < m1 <= Zy * 345e3 / 1.10 + 1e-9
    assert m3cb >= m3


def test_modulo_plastico_retangulo_e_i():
    s = S.chapa('RET', 50, 100)
    Zy, Zz = comum.modulo_plastico(s)
    assert Zy == pytest.approx(0.05 * 0.1**2 / 4, rel=1e-6)
    s = S.perfil_i('I', 300, 150, 9.5, 6.3)
    Zy, _ = comum.modulo_plastico(s)
    assert Zy == pytest.approx(0.15 * 0.0095 * (0.3 - 0.0095) + 0.0063 * (0.3 - 0.019)**2 / 4, rel=2e-3)


def test_14762_compressao_fim_a_fim():
    s = S.u_enrijecido('Ue', 90, 40, 12, 0.95)
    mat = material('ZAR-230')
    from calcmetal.dimensionamento import fsm
    c = N1.compressao(s, mat, 2.8, 2.8, 2.8, fsm.criticos(s, mat.E))
    assert 0 < c['NcRd'] <= s.A * 230e3 / 1.2
    assert c['modo'] in ('global', 'local', 'distorcional')


def test_ligacoes_barra_composta():
    mat = material('ASTM A36')
    s = S.por_nome('2L 50x3')
    comp = dict(Ly=2.0, Lz=2.0, Lt=2.0, Lb=2.0, Ct_An=1.0, a=0.6)
    lig = N1.ligacoes_composta(s, comp)
    lam_max = max(2.0 / s.ry, 2.0 / s.rz)
    assert lig['razao'] == pytest.approx((0.6 / s.r_comp) / (0.5 * lam_max))
    assert N1.ligacoes_composta(s, dict(comp, a=None))['razao'] is None
    assert N1.ligacoes_composta(S.por_nome('L 50x3'), comp) is None
    R = N1.resistencias(s, mat, comp)
    nomes = [n for n, _ in N1.verificar_ponto(R, -10.0, 0, 0, 0, 0, R['_flex_y'](1.0))]
    assert 'ligacoes barra composta (a/ri)' in nomes
    nomes_t = [n for n, _ in N1.verificar_ponto(R, 10.0, 0, 0, 0, 0, R['_flex_y'](1.0))]
    assert 'ligacoes barra composta (a/ri)' not in nomes_t        # so em compressao


def test_compostos_resistem_mais_que_o_perfil_isolado():
    mat = material('ASTM A36')
    comp = dict(Ly=2.0, Lz=2.0, Lt=2.0, Lb=2.0, Ct_An=1.0)
    for um, dois in (('L 50x3', '2L 50x3'), ('U 150x50x2', '2U 150x50x2'), ('U 150x50x2', 'CU 150x50x2')):
        r1 = N1.resistencias(S.por_nome(um), mat, comp)['comp']['NcRd']
        r2 = N1.resistencias(S.por_nome(dois), mat, comp)['comp']['NcRd']
        assert r2 > 2 * r1 * 0.99, (um, dois)


def test_espacados_sem_a_trabalham_como_barras_isoladas():
    mat = material('ASTM A36')
    comp = dict(Ly=1.0, Lz=1.0, Lt=1.0, Lb=1.0, Ct_An=1.0)
    s, um = S.por_nome('2RED 10 e30'), S.por_nome('RED 10')
    sem = N2.resistencias(s, mat, dict(comp, a=None))['comp']['NcRd']
    assert sem == pytest.approx(2 * N2.resistencias(um, mat, comp)['comp']['NcRd'])
    f = S.por_nome('2LF 30x30x2 e20')
    n_sem = N1.resistencias(f, mat, dict(comp, a=None))['comp']['NcRd']
    n_com = N1.resistencias(f, mat, dict(comp, a=0.3))['comp']['NcRd']
    assert n_sem == pytest.approx(2 * N1.resistencias(S.por_nome('L 30x2'), mat, comp)['comp']['NcRd'])
    assert n_com >= n_sem
    R = N2.resistencias(s, mat, dict(comp, a=0.3))
    assert any(n.startswith('ligacoes') for n, _ in N2.verificar_ponto(R, -1.0, 0, 0, 0, 0, R['_flex_y'](1.0)))


def test_tracao_ruptura_na_ligacao_gama_165():
    """NBR 14762 9.6.2-c: Ct*An*fu/1,65 (antes usava 1,35 e superestimava 22%)."""
    s = S.por_nome('L 50x50x3')
    mat = material('ZAR-250')
    assert N1.tracao(s, mat, Ct_An=0.75) == pytest.approx(0.75 * s.A * mat.fu / 1.65)
    # sem ligacao informada: escoamento da secao bruta governa (item c nao verificado)
    assert N1.tracao(s, mat) == pytest.approx(s.A * mat.fy / 1.10)
    # secao liquida fora da ligacao (An0): gama 1,35
    assert N1.tracao(s, mat, An0_Ag=0.6) == pytest.approx(0.6 * s.A * mat.fu / 1.35)


def test_cb_igual_1_em_balanco():
    from calcmetal.arquivo import de_dict
    from calcmetal import Analise
    from calcmetal.dimensionamento.verificar import dimensionar
    m = de_dict(dict(material_padrao='ZAR-250',
                     nos=[dict(id=1, x=0, y=0, z=0, apoio='engaste'), dict(id=2, x=2, y=0, z=0)],
                     barras=[dict(id=1, ni=1, nf=2, secao='Ue 150x60x20x2')],
                     cargas_nodais=[dict(caso='Q', no=2, Fz=-3.0)],
                     combinacoes={'ELU1': {'Q': 1.5, 'PP': 1.25, '_tipo': 'ELU'}}))
    an = Analise(m)
    r = dimensionar(an, ['ELU1'], [])[1]
    assert list(r['MyRd']) == [1.0]


def test_flt_cantoneira_anexo_e():
    """Cantoneira de abas iguais: j = 0 no eixo de simetria (formula classica) e j != 0 no outro
    (NBR 14762 Anexo E) -> FLT tambem na flexao em torno do eixo de menor inercia."""
    from calcmetal.dimensionamento.comum import parametro_j, momento_critico_cantoneira
    s = S.por_nome('L 50x50x3')
    jy, jz = parametro_j(s)
    assert abs(jy) < 1e-6 and abs(jz) == pytest.approx(0.035, rel=0.05)
    Me4, j = momento_critico_cantoneira(s, 200e6, 77e6, 4.0, 4.0, 1.0, 'z')
    assert j > 0 and Me4 < s.Wz * 250e3 * 2
    from calcmetal.dimensionamento import nbr14762 as N1
    from calcmetal.materiais import material
    mat = material('ZAR-250')
    curto = N1.flexao(s, mat, 'z', 0.3, 0.3, 1.0, None)
    longo = N1.flexao(s, mat, 'z', 4.0, 4.0, 1.0, None)
    assert longo['MRd'] < curto['MRd']


def _aisi_u(tipo, h, bf, D, t):
    """Propriedades de canal (U/Ue) por linha media e cantos vivos, formulas fechadas do AISI
    (Cold-Formed Steel Design Manual): A, Ix (forte), Iy (fraco), x0 (centro de cisalhamento) e j."""
    a, b, c = h - t, bf - t, ((D - t / 2) if tipo == 'Ue' else 0.0)
    A = t * (a + 2 * b + 2 * c)
    xb = (b * b * t + 2 * c * t * b) / A
    Iy = t * a * xb**2 + 2 * (t * b**3 / 12 + t * b * (b / 2 - xb)**2) + 2 * c * t * (b - xb)**2
    Ix = t * a**3 / 12 + 2 * b * t * (a / 2)**2 + 2 * (t * c**3 / 12 + c * t * (a / 2 - c / 2)**2)
    m = b * (3 * a * a * b + c * (6 * a * a - 8 * c * c)) / (a**3 + 6 * a * a * b + c * (8 * c * c - 12 * a * c + 6 * a * a))
    x0 = -(xb + m)
    bw = -(t * xb * a**3 / 12 + t * xb**3 * a)
    bfl = t / 2 * ((b - xb)**4 - xb**4) + t * a * a / 4 * ((b - xb)**2 - xb**2)
    bl = 2 * c * t * (b - xb)**3 + 2 / 3 * t * (b - xb) * ((a / 2)**3 - (a / 2 - c)**3)
    return dict(A=A, Ix=Ix, Iy=Iy, x0=x0, j=(bw + bfl + bl) / (2 * Iy) - x0)


@pytest.mark.parametrize('tipo,h,bf,D,t,L,Lt', [('Ue', 200, 75, 25, 2.65, 6.0, 3.0),
                                                ('Ue', 150, 60, 20, 2.0, 5.0, 2.5),
                                                ('U', 150, 50, 0, 2.65, 5.0, 5.0)])
def test_anexo_e_u_eixo_fraco_confere_calculo_manual(tipo, h, bf, D, t, L, Lt):
    """Correcao 20: U/Ue fletido no eixo fraco -> NBR 14762 9.8.2.2 + Anexo E. j e Me conferidos com
    formulas fechadas do AISI (cantos vivos; diferenca dos cantos arredondados < 3 %)."""
    s = S.u_enrijecido('Ue', h, bf, D, t) if tipo == 'Ue' else S.u_simples('U', h, bf, t)
    mat = material('ZAR-345')
    E, G = mat.E, mat.G
    mn = _aisi_u(tipo, h, bf, D, t)
    r0 = math.sqrt((mn['Ix'] + mn['Iy']) / mn['A'] + mn['x0']**2) / 1e3
    Nt = (math.pi**2 * E * s.Cw / Lt**2 + G * s.J) / r0**2
    Ne = math.pi**2 * E * mn['Ix'] * 1e-12 / L**2
    j = mn['j'] / 1e3
    for sentido in '+-':
        Me, Cs, jc = comum.momento_critico_u_eixo_fraco(s, E, G, L, Lt, sentido)
        assert jc == pytest.approx(j, rel=0.015)
        assert Me == pytest.approx(Cs * Ne * (j + Cs * math.sqrt(j * j + r0 * r0 * Nt / Ne)), rel=0.03)
    # '+' comprime y' > 0 = extremidades das mesas (centro de cisalhamento em y' < 0): Cs = -1, Me menor
    assert s.y0 < 0
    assert comum.momento_critico_u_eixo_fraco(s, E, G, L, Lt, '+')[1] == -1
    R = N1.flexao(s, mat, 'z', L, Lt, 1.0, None)
    assert R['sentido'] == '+' and R['anexo_e']['Cs'] == -1 and R['chi_flt'] < 1


def test_anexo_e_u_simples_reduz_mzrd():
    """U 150x50x2,65 sem travamento (L = Lt = 5 m): FLT no eixo fraco governa (antes: so local)."""
    s = S.u_simples('U', 150, 50, 2.65)
    mat = material('ZAR-345')
    crit = N1.fsm.criticos(s, mat.E)
    antes = N1.flexao(s, mat, 'z', 5.0, 5.0, 1.0, crit, com_flt=False)
    depois = N1.flexao(s, mat, 'z', 5.0, 5.0, 1.0, crit)
    assert depois['modo'] == 'FLT' and depois['MRd'] < 0.85 * antes['MRd']
    # eixo forte do U continua pela formula classica (sem Anexo E)
    assert 'anexo_e' not in N1.flexao(s, mat, 'y', 5.0, 5.0, 1.0, crit)
