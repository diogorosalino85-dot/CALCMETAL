"""Validacao do CalcMetal contra referencias externas:
  1. esforcos gravados pelo mCalcLSF para um portico de galpao (vao 10 m, pe-direito 5 m, 10 %), 1a ordem;
  2. tensao critica local (faixas finitas) x coeficientes kl da NBR 14762:2010 (metodo da secao efetiva);
  3. caixa CA = 2 x Ue: area e modulo Wy sao exatamente o dobro dos de um Ue.
Forcas do mCalcLSF em kgf e kgf.m."""
import math
from types import SimpleNamespace
import numpy as np
import pytest

from calcmetal import secoes as S
from calcmetal.analise import Analise
from calcmetal.arquivo import de_dict
from calcmetal.dimensionamento import fsm, nbr14762 as N1

KGF = 9.80665e-3


@pytest.fixture(autouse=True)
def _sem_gravar_cache(monkeypatch):
    monkeypatch.setattr(fsm, '_gravar_disco', lambda d: None)


def _portico(pilar, apoio):
    viga = 'Ue 250 x 85 x 25 x 3'
    return {
        'peso_proprio': 'PP', 'material_padrao': 'ZAR-250',
        'nos': [dict(id=1, x=0, y=0, z=0, apoio=apoio), dict(id=2, x=10, y=0, z=0, apoio=apoio),
                dict(id=3, x=0, y=0, z=5), dict(id=4, x=5, y=0, z=5.5), dict(id=5, x=10, y=0, z=5)],
        'barras': [dict(id=1, ni=1, nf=3, secao=pilar), dict(id=2, ni=2, nf=5, secao=pilar),
                   dict(id=3, ni=3, nf=4, secao=viga), dict(id=4, ni=4, nf=5, secao=viga)],
        'cargas_barras': [dict(caso='TELHA', barra=[3, 4], q=[0, 0, -61.18 * KGF]),
                          dict(caso='SC', barra=[3, 4], q=[0, 0, -127.46 * KGF])],
        'acoes': {'TELHA': {'natureza': 'permanente', 'categoria': 'industrializados'},
                  'SC': {'natureza': 'variavel', 'categoria': 'cobertura'}},
        'combinacoes': {'C1': {'_tipo': 'ELU', 'PP': 1.25, 'TELHA': 1.3, 'SC': 1.5}},
        'gerar_combinacoes': False, 'analise': {'segunda_ordem': False, 'imperfeicoes': False}}


# (pilar, apoio, {barra: (Nmax, Vmax, Mmax)}) - valores do mCalcLSF
CASOS = [
    ('CA 125 x 85 x 25 x 3', [1, 1, 1, 0, 0, 0], {1: (1520.8, 261.5, 1307.3), 3: (None, 1393.3, 2127.9)}),
    ('CA 250 x 85 x 25 x 3', [1, 1, 1, 1, 1, 1], {1: (1557.6, 648.2, 2017.6), 3: (786.9, 1354.8, 2017.6)}),
]


@pytest.mark.parametrize('pilar,apoio,ref', CASOS, ids=['rotulado', 'engastado'])
def test_esforcos_do_portico_batem_com_mcalc(pilar, apoio, ref):
    r = Analise(de_dict(_portico(pilar, apoio))).resultado('C1')
    for barra, valores in ref.items():
        e = r.esforcos(barra, 41)
        for comp, esperado in zip(('N', 'Vz', 'My'), valores):
            if esperado is not None:
                assert np.abs(e[comp]).max() / KGF == pytest.approx(esperado, rel=0.02), (barra, comp)


def _kl(tipo, eta):
    """Coeficiente de flambagem local da secao completa em compressao centrada (NBR 14762:2010)."""
    if tipo == 'U':
        return 4 + 3.4*eta + 21.8*eta**2 - 174.3*eta**3 + 319.9*eta**4 - 237.6*eta**5 + 63.6*eta**6
    if tipo == 'Ue':
        return 6.8 - 5.8*eta + 9.2*eta**2 - 6*eta**3
    return 6.6 - 5.8*eta + 8.6*eta**2 - 5.4*eta**3


@pytest.mark.parametrize('nome', ['U 92 x 40 x 0.95', 'U 142 x 40 x 0.95', 'U 75 x 40 x 2', 'Ue 90 x 40 x 12 x 0.95',
                                  'Ue 140 x 40 x 12 x 0.95', 'Ue 250 x 85 x 25 x 3', 'BOX 100 x 100 x 2'])
def test_tensao_critica_local_bate_com_a_norma(nome):
    s = S.por_nome(nome)
    bw, bf, t = s.dims[0], s.dims[1], s.dims[-1]
    norma = _kl(s.tipo, bf / bw) * math.pi**2 * 2e11 / (12 * (1 - 0.3**2)) * (t / bw)**2
    assert fsm.criticos(s, 2e11)['N']['local'][0] == pytest.approx(norma, rel=0.06)


@pytest.mark.parametrize('dims', ['250 x 85 x 25 x 3', '125 x 85 x 25 x 3', '127 x 50 x 17 x 4.75'])
def test_caixa_ca_igual_a_dois_ue(dims):
    ca, ue = S.por_nome('CA ' + dims), S.por_nome('Ue ' + dims)
    assert ca.A == pytest.approx(2 * ue.A, rel=0.005)
    assert ca.Wy == pytest.approx(2 * ue.Wy, rel=0.005)


ACO = SimpleNamespace(fy=250e6, fu=400e6, E=2e11, G=77e9)


# MRd do mCalcLSF em kN.m (1 kgf = 10 N), sem flambagem lateral: U simples de mesa esbelta
@pytest.mark.parametrize('nome,mcalc', [('U 100 x 100 x 4.75', 8.632), ('U 75 x 40 x 2', 1.366), ('U 100 x 40 x 2', 2.036),
                                        ('U 100 x 50 x 2', 2.165), ('U 125 x 50 x 3', 5.015)])
def test_flexao_do_u_de_mesa_esbelta_bate_com_mcalc(nome, mcalc):
    s = S.por_nome(nome)
    r = N1.flexao(s, ACO, 'y', 1, 1, 1, fsm.criticos(s, ACO.E), com_flt=False)
    assert r['modo'] == N1.MODO_LARG_EF
    assert r['MRd'] / 1e3 == pytest.approx(mcalc, rel=0.03)


def test_u_de_mesa_espessa_nao_perde_resistencia():
    s = S.por_nome('U 100 x 40 x 3.35')
    assert N1.modulo_efetivo_u(s, ACO.E, ACO.fy) == pytest.approx(s.Wy, rel=1e-9)
    assert N1.area_efetiva_u(s, ACO.E, ACO.fy) == pytest.approx(s.A, rel=1e-9)


def test_u_adota_o_menor_dos_dois_metodos():
    s = S.por_nome('U 90 x 40 x 0.8')
    crit = fsm.criticos(s, ACO.E)
    c = N1.compressao(s, ACO, 0.1, 0.1, 0.1, crit)
    assert c['NcRd'] == pytest.approx(min(c['NcRe'], c['NcRl'], c['NcRdist'], c['NcRef']))
    ef = N1.modulo_efetivo_u(s, ACO.E, ACO.fy) * ACO.fy / N1.G_FLEX
    m = N1.flexao(s, ACO, 'y', 1, 1, 1, crit, com_flt=False)
    assert m['modo'] == 'local' and m['MRd'] < ef           # aqui a resistencia direta e a menor
    ue = S.por_nome('Ue 90 x 40 x 12 x 0.95')
    assert N1.compressao(ue, ACO, 1, 1, 1, fsm.criticos(ue, ACO.E))['NcRef'] is None


@pytest.mark.parametrize('e', [0, 10])
def test_2u_usa_larguras_efetivas_de_dois_u(e):
    u, dois = S.por_nome('U 100 x 100 x 4.75'), S.duplo_u('2U teste', 100, 100, 4.75, e)
    assert dois.Wy == pytest.approx(2 * u.Wy, rel=1e-6)
    m = [N1.flexao(s, ACO, 'y', 1, 1, 1, fsm.criticos(s, ACO.E), com_flt=False) for s in (u, dois)]
    assert m[1]['modo'] == N1.MODO_LARG_EF
    assert m[1]['MRd'] == pytest.approx(2 * m[0]['MRd'], rel=1e-6)
    c = N1.compressao(dois, ACO, 0.1, 0.1, 0.1, fsm.criticos(dois, ACO.E))
    assert c['NcRd'] == pytest.approx(min(c['NcRe'], c['NcRl'], c['NcRdist'], c['NcRef']))
