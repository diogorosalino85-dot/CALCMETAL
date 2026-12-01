"""Regressao: estruturas simples com resultado conferido a mao (ZAR-250, kN, m)."""
import math
import pytest
from calcmetal.arquivo import de_dict
from calcmetal import secoes as S
from calcmetal.materiais import material
from calcmetal.dimensionamento import nbr14762 as N1, fsm
from calcmetal.dimensionamento.verificar import dimensionar, cb_trechos
from calcmetal.otimizar import analisar, otimizar

FIX = [1, 1, 1, 1, 0, 0]          # articulado com torcao impedida
SC = {'SC': {'natureza': 'variavel', 'categoria': 'cobertura'},
      'CP': {'natureza': 'permanente', 'categoria': 'geral'}}


def _modelo(nos, barras, cb=(), cn=(), acoes=None, **extra):
    d = dict(peso_proprio='PP', material_padrao='ZAR-250', nos=nos, barras=barras, cargas_barras=list(cb),
             cargas_nodais=list(cn), acoes=acoes if acoes is not None else SC, gerar_combinacoes=True)
    d.update(extra)
    return de_dict(d)


def _dim(m):
    an, elu, els = analisar(m)
    return an, dimensionar(an, elu, els)


def _terca(Lb):
    return _modelo([dict(id=1, x=0, y=0, z=0, apoio=FIX), dict(id=2, x=6, y=0, z=0, apoio=FIX)],
                   [dict(id=1, ni=1, nf=2, secao='Ue 200x75x20x2', flambagem=dict(Lz=Lb, Lt=Lb, Lb=Lb))],
                   [dict(caso='CP', barra=1, q=[0, 0, -0.30]), dict(caso='SC', barra=1, q=[0, 0, -0.75])])


def test_terca_sem_travamento():
    d = _dim(_terca(6.0))[1][1]
    # Msd = (1,5*0,30 + 1,5*0,75 + 1,25*PP) * 36/8 ~ 7,42 kN.m ; MRd = 3,26 (FLT, Cb = 1,136)
    assert d['razao'] == pytest.approx(2.28, abs=0.02)
    assert d['els']['desloc'] * 1000 == pytest.approx(20.1, abs=0.3)


def test_terca_cb_por_trecho():
    d = _dim(_terca(3.0))[1][1]
    # trechos 0-3 e 3-6: Cb ~ 1,30 cada (antes: Cb = 1,0 -> razao 0,88)
    assert min(d['MyRd']) == pytest.approx(1.30, abs=0.02)
    assert d['razao'] < 0.86


def test_cb_trechos_parabola():
    L = 6.0
    x = [L * i / 40 for i in range(41)]
    e = dict(x=x, My=[xi * (L - xi) / 2 for xi in x])
    cbs = cb_trechos(e, L, 3.0)
    assert cbs[0] == pytest.approx(1.30, abs=0.01) and cbs[-1] == pytest.approx(1.30, abs=0.01)


def test_pilar_birrotulado():
    m = _modelo([dict(id=1, x=0, y=0, z=0, apoio=FIX), dict(id=2, x=0, y=0, z=3, apoio=[1, 1, 0, 1, 0, 0])],
                [dict(id=1, ni=1, nf=2, secao='Ue 150x60x20x2')],
                cn=[dict(caso='CP', no=2, Fz=-15), dict(caso='SC', no=2, Fz=-25)])
    d = _dim(m)[1][1]
    assert d['R']['comp']['NcRd'] == pytest.approx(42.6, abs=0.2)
    assert d['razao'] == pytest.approx(1.41, abs=0.02)


def _balanco():
    return _modelo([dict(id=1, x=0, y=0, z=0, apoio='engaste'), dict(id=2, x=2, y=0, z=0)],
                   [dict(id=1, ni=1, nf=2, secao='Ue 150x60x20x2')],
                   cn=[dict(caso='CP', no=2, Fz=-1.0), dict(caso='SC', no=2, Fz=-2.0)])


def test_balanco_cb_e_flecha_da_ponta():
    m = _balanco()
    an, dim = _dim(m)
    d = dim[1]
    assert list(d['MyRd']) == [1.0]
    assert d['funcao'] == 'balanco' and d['els']['balanco']
    s, E = m.secoes['Ue 150x60x20x2'], m.materiais['ZAR-250'].E
    pp = s.peso
    ponta = 3.0 * 8 / (3 * E * s.Iy) + pp * 16 / (8 * E * s.Iy)       # PL3/3EI + qL4/8EI
    assert d['els']['desloc'] == pytest.approx(ponta, rel=0.02)          # antes: 3,7 mm (corda)
    assert d['els']['limite'] == pytest.approx(2 * 2.0 / 250)
    assert d['els']['razao'] > 1.0


def test_tirante_ct_manual_e_automatico():
    s, mat = S.por_nome('L 50x50x3'), material('ZAR-250')
    assert N1.tracao(s, mat, 0.75) == pytest.approx(0.75 * s.A * mat.fu / 1.65)
    x = N1.excentricidade_ligacao(s)
    assert x * 1000 == pytest.approx(13.9, abs=0.2)
    ct = N1.ct_ligacao(s, dict(tipo='parafusada', Lc=0.10, An_Ag=0.85))
    assert ct['Ct'] == pytest.approx(min(0.9, 1 - 1.2 * x / 0.10))
    assert ct['Ct_An'] == pytest.approx(ct['Ct'] * 0.85)
    # NBR 14762 9.6.2-c: U PARAFUSADO usa 1 - 1,2 x/L (0,4..0,9); 1 - 0,36 x/L so com soldas longitudinais
    u = N1.ct_ligacao(S.por_nome('U 100x50x2'), dict(Lc=0.05))          # tipo ausente = parafusada
    assert u['Ct'] == pytest.approx(min(0.9, max(0.4, 1 - 1.2 * u['x'] / 0.05)))
    us = N1.ct_ligacao(S.por_nome('U 100x50x2'), dict(tipo='soldada', Lc=0.05))
    assert us['Ct'] == pytest.approx(min(0.9, max(0.5, 1 - 0.36 * us['x'] / 0.05)))
    assert u['Ct'] < us['Ct']
    assert N1.ct_ligacao(s, dict(todos=True))['Ct'] == 1.0
    with pytest.raises(ValueError):
        N1.ct_ligacao(s, dict(tipo='parafusada'))


def test_terca_flecha_L250_e_carga_desestabilizante():
    """NBR 8800:2024 Tabela B.1: terca L/250. Funcao 'terca' -> carga na mesa superior: Cb / 1,4 (Helwig/AISC), Lb = L."""
    m = _terca(6.0)
    m.barras[1].funcao = 'terca'
    d = _dim(m)[1][1]
    assert d['els']['limite'] == pytest.approx(6.0 / 250)
    assert d['comp']['aplicacao'] == 'superior' and list(d['MyRd']) == [pytest.approx(1.136 / 1.4, abs=2e-3)]
    assert d['comp']['Lb'] == pytest.approx(6.0) and 'Lt_flt' not in d['comp']
    m.barras[1].dim['aplicacao'] = 'centro'                              # usuario informa carga no CT
    d2 = _dim(m)[1][1]
    assert list(d2['MyRd']) == [pytest.approx(1.136, abs=2e-3)] and d['razao'] > d2['razao']


def test_esbeltez_compressao_200():
    """NBR 14762 9.7.4: KL/r <= 200 reprova a barra comprimida mesmo com N pequeno."""
    m = _modelo([dict(id=1, x=0, y=0, z=0, apoio=FIX), dict(id=2, x=0, y=0, z=2.5, apoio=[1, 1, 0, 1, 0, 0])],
                [dict(id=1, ni=1, nf=2, secao='L 30x30x2')],
                cn=[dict(caso='CP', no=2, Fz=-0.05), dict(caso='SC', no=2, Fz=-0.05)])
    d = _dim(m)[1][1]
    s = m.secoes['L 30x30x2']
    lam = 2.5 / min(s.ry, s.rz)
    assert d['esbeltez'] == pytest.approx(lam)
    assert d['por_verif']['esbeltez KL/r <= 200 (compressao)'][0] == pytest.approx(lam / 200)
    assert d['razao'] >= lam / 200 > 1


def test_esbeltez_tracao_so_informa():
    m = _modelo([dict(id=1, x=0, y=0, z=0, apoio=FIX), dict(id=2, x=0, y=0, z=-6, apoio=[1, 1, 0, 1, 0, 0])],
                [dict(id=1, ni=1, nf=2, secao='L 30x30x2')],
                cn=[dict(caso='CP', no=2, Fz=-0.3), dict(caso='SC', no=2, Fz=-0.3)])
    d = _dim(m)[1][1]
    assert d['por_verif']['esbeltez L/r <= 300 (tracao, recomendacao)'][0] > 1
    assert d['verif'] != 'esbeltez L/r <= 300 (tracao, recomendacao)'


def test_pilar_de_edificio_h500():
    """2 niveis de vigas -> pilar automatico vira 'pilar_andar' (h/500); 1 nivel -> 'pilar' (H/300)."""
    nos = [dict(id=1, x=0, y=0, z=0, apoio='engaste'), dict(id=2, x=6, y=0, z=0, apoio='engaste'),
           dict(id=3, x=0, y=0, z=3), dict(id=4, x=6, y=0, z=3), dict(id=5, x=0, y=0, z=6), dict(id=6, x=6, y=0, z=6)]
    barras = [dict(id=1, ni=1, nf=3, secao='CA 250x85x25x3'), dict(id=2, ni=2, nf=4, secao='CA 250x85x25x3'),
              dict(id=3, ni=3, nf=4, secao='Ue 200x75x20x2'),
              dict(id=4, ni=3, nf=5, secao='CA 250x85x25x3'), dict(id=5, ni=4, nf=6, secao='CA 250x85x25x3'),
              dict(id=6, ni=5, nf=6, secao='Ue 200x75x20x2')]
    cn = [dict(caso='SC', no=5, Fx=1.0), dict(caso='CP', no=5, Fz=-1.0)]
    d = _dim(_modelo(nos, barras, cn=cn))[1]
    assert d[1]['funcao'] == 'pilar_andar' and d[1]['els']['andar']['limite'] == pytest.approx(3.0 / 500)
    # topo da prumada (nos 1-5, H = 6 m) em relacao a base: H/400 (NBR 8800:2024 Tabela B.1)
    g = d[1]['els']['global']
    assert g['limite'] == pytest.approx(6.0 / 400) and (g['no_base'], g['no_topo']) == (1, 5)
    assert d[1]['els']['razao'] == pytest.approx(max(g['razao'], d[1]['els']['andar']['razao']))
    d1 = _dim(_modelo(nos[:4], barras[:3], cn=[dict(caso='SC', no=3, Fx=1.0), dict(caso='CP', no=3, Fz=-1.0)]))[1]
    assert d1[1]['funcao'] == 'pilar' and d1[1]['els']['limite'] == pytest.approx(3.0 / 300)


def test_mz_sem_flt():
    s, mat = S.por_nome('Ue 150x60x20x2'), material('ZAR-250')
    crit = fsm.criticos(s, mat.E)
    curto = N1.flexao(s, mat, 'z', 0.5, 0.5, 1.0, crit)['MRd']
    longo = N1.flexao(s, mat, 'z', 10.0, 10.0, 1.0, crit)
    # correcao 20 (2026-11-30): U/Ue no eixo fraco tem FLT pelo Anexo E (antes: sem FLT, longo == curto)
    assert longo['modo'] == 'FLT' and longo['anexo_e']['Cs'] == -1 and longo['MRd'] < curto
    # perfil duplamente simetrico (tubo) no eixo de menor inercia continua sem FLT
    t = S.tubo_retangular('TR', 150, 60, 2.0)
    ct = fsm.criticos(t, mat.E)
    assert N1.flexao(t, mat, 'z', 10.0, 10.0, 1.0, ct)['MRd'] == pytest.approx(
        N1.flexao(t, mat, 'z', 0.5, 0.5, 1.0, ct)['MRd'])


def test_trelica_pratt_esforcos():
    nos = [dict(id=i + 1, x=i * 1.0, y=0, z=0) for i in range(7)] + \
          [dict(id=i + 8, x=i * 1.0, y=0, z=0.8, apoio=[0, 1, 0, 0, 0, 0]) for i in range(7)]
    nos[0]['apoio'] = [1, 1, 1, 1, 0, 0]
    nos[6]['apoio'] = [0, 1, 1, 1, 0, 0]
    barras, k = [], 0
    def br(a, b, s, rot=True):
        nonlocal k
        k += 1
        barras.append(dict(id=k, ni=a, nf=b, secao=s, **({'lib_i': 'rotula', 'lib_f': 'rotula'} if rot else {})))
    for i in range(6):
        br(i + 1, i + 2, 'U 100x50x2', False)
    for i in range(6):
        br(i + 8, i + 9, 'U 100x50x2', False)
    for i in range(7):
        br(i + 1, i + 8, 'U 75x40x2')
    for i in range(3):
        br(i + 8, i + 2, 'U 75x40x2')
    for i in range(3, 6):
        br(i + 9, i + 1, 'U 75x40x2')
    cn = [dict(caso=c, no=n, Fz=-v) for n in range(9, 14) for c, v in (('CP', 1.5), ('SC', 3.0))]
    an, elu, els = analisar(_modelo(nos, barras, cn=cn))
    N = lambda b: float(an.resultado(elu[0]).esforcos(b, 3)['N'][1])
    # metodo das secoes (6,75 kN por no, R = 16,9 kN): banzo sup. meio -38, inf. 2-3 m +34, diagonal de apoio +27
    assert N(9) == pytest.approx(-38.2, abs=0.8)
    assert N(3) == pytest.approx(34.1, abs=0.8)
    assert N(20) == pytest.approx(27.1, abs=0.8)


def test_otimizar_terca():
    m = _terca(3.0)
    lista = ['Ue 100x50x17x2', 'Ue 150x60x20x2', 'Ue 200x75x20x2', 'Ue 200x75x25x2.65', 'Ue 250x85x25x2.65',
             'U 150x50x2']
    r = otimizar(m, lista)
    assert r['convergiu']
    novo = m.barras[1].secao
    assert S.por_nome(novo).tipo == 'Ue'                   # mesmo tipo (U simples ignorado)
    assert r['trocas'][0]['razao'] <= 1.0
    # o mais leve que passa: o anterior da lista (mais leve) nao passa
    leves = [n for n in lista if S.por_nome(n).tipo == 'Ue' and S.por_nome(n).peso < S.por_nome(novo).peso]
    for n in leves:
        m2 = _terca(3.0)
        m2.secoes[n] = S.por_nome(n)
        m2.barras[1].secao = n
        d = _dim(m2)[1][1]
        assert max(d['razao'], d['els']['razao']) > 1.0


def test_travamento_nos_define_lz():
    """Nos travados (travado: true): Lz/Lt/Lb = distancia entre nos travados ao longo da linha continua;
    valor explicito na barra prevalece; montante que chega no no nao interrompe a linha."""
    nos = [dict(id=i + 1, x=float(i), y=0, z=0) for i in range(7)]
    nos[0]['apoio'] = FIX; nos[6]['apoio'] = FIX
    nos[2]['travado'] = True; nos[4]['travado'] = True
    nos.append(dict(id=8, x=3.0, y=0, z=-0.5, apoio=FIX))
    barras = [dict(id=i + 1, ni=i + 1, nf=i + 2, secao='Ue 150x60x20x2') for i in range(6)]
    barras.append(dict(id=7, ni=4, nf=8, secao='U 50x25x2', lib_i='rotula', lib_f='rotula'))
    barras[5]['flambagem'] = dict(Lz=0.5)
    m = _modelo(nos, barras, cb=[dict(caso='CP', barra=[1, 2, 3, 4, 5, 6], q=[0, 0, -0.2])])
    d = _dim(m)[1]
    assert m.travados == {3, 5}
    assert d[1]['comp']['Lz'] == pytest.approx(2.0) and d[1]['comp']['Lt'] == pytest.approx(2.0)
    assert d[3]['comp']['Lz'] == pytest.approx(2.0) and d[4]['comp']['Lb'] == pytest.approx(2.0)
    assert d[5]['comp']['Lz'] == pytest.approx(2.0)
    assert d[6]['comp']['Lz'] == pytest.approx(0.5) and d[6]['comp']['L_trav'] is None
    assert d[1]['comp']['Ly'] == pytest.approx(1.0)
