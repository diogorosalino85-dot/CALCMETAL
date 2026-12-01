"""Ligacoes soldadas automaticas das trelicas (calcmetal.detalhamento), com envoltoria sintetica."""
import math
from calcmetal.arquivo import de_dict
from calcmetal import detalhamento as D

BANZO, DIAG = 'Ue 100 x 50 x 17 x 1.5', 'U 50 x 25 x 1.2'


def _modelo():
    nos = [{'id': 1, 'x': 0, 'y': 0, 'z': 0}, {'id': 2, 'x': 1, 'y': 0, 'z': 0}, {'id': 3, 'x': 2, 'y': 0, 'z': 0},
           {'id': 4, 'x': 1, 'y': 0, 'z': 1}, {'id': 5, 'x': 2, 'y': 0, 'z': 1}]
    barras = [{'id': 1, 'ni': 1, 'nf': 2, 'secao': BANZO}, {'id': 2, 'ni': 2, 'nf': 3, 'secao': BANZO},
              {'id': 3, 'ni': 2, 'nf': 4, 'secao': DIAG, 'lib_i': 'rotula', 'lib_f': 'rotula'},
              {'id': 4, 'ni': 2, 'nf': 5, 'secao': DIAG, 'lib_i': 'rotula', 'lib_f': 'rotula'}]
    return de_dict(dict(peso_proprio=None, material_padrao='ZAR-250', nos=nos, barras=barras,
                        cargas_barras=[], cargas_nodais=[]))


def _env(N):
    z = [0.0, '', 0.0, '']
    return {bid: {'N': [-n, 'C1', n, 'C1'], 'Vy': z, 'Vz': z, 'T': z, 'My': z, 'Mz': z} for bid, n in N.items()}


def test_banzo_continuo_e_comprimento_da_solda():
    m = _modelo()
    r = D.ligacoes_soldadas(m, _env({1: 20.0, 2: 20.0, 3: 4.0, 4: 10.0}))
    no2 = next(n for n in r['nos'] if n['no'] == 2)
    assert no2['tipo'] == 'banzo continuo' and sorted(no2['barras']) == [3, 4]
    g = {x['barra']: x for x in r['ligacoes'] if x['no'] == 2}
    assert math.isclose(g[3]['theta'], 90, abs_tol=1e-6) and math.isclose(g[4]['theta'], 45, abs_tol=1e-6)
    # NBR 14762 10.2.3, forca paralela, L/t >= 25: 0,75 t L fu / 2,00 por cordao (F/2), t = 1,2 mm
    fu, t = m.materiais['ZAR-250'].fu / 1000, 1.2
    l_req = 5000 * 2.0 / (0.75 * t * fu)
    assert g[4]['norma'] == '14762' and g[4]['t'] == t and g[4]['w'] == 1.5
    assert g[4]['l_nec'] == max(40.0, math.ceil(l_req / 5) * 5)
    assert g[4]['razao'] <= 1.0


def test_padronizacao_usa_o_maior_comprimento_do_grupo():
    m = _modelo()
    r = D.ligacoes_soldadas(m, _env({1: 20.0, 2: 20.0, 3: 4.0, 4: 30.0}))
    g = {x['barra']: x for x in r['ligacoes'] if x['no'] == 2}
    assert g[3]['l_nec'] < g[4]['l_nec']
    assert g[3]['l'] == g[4]['l'] == g[4]['l_nec'] and g[3]['tipo'] == g[4]['tipo']
    r2 = D.ligacoes_soldadas(m, _env({1: 20.0, 2: 20.0, 3: 4.0, 4: 30.0}), padronizar=False)
    g2 = {x['barra']: x for x in r2['ligacoes'] if x['no'] == 2}
    assert g2[3]['l'] == g2[3]['l_nec']


def test_selecao_mantem_o_banzo_do_modelo():
    m = _modelo()
    r = D.ligacoes_soldadas(m, _env({1: 20.0, 2: 20.0, 3: 4.0, 4: 10.0}), barras=[4])
    assert [x['barra'] for x in r['ligacoes']] == [4] and r['ligacoes'][0]['banzo_id'] in (1, 2)


def test_lista_material_marcas_banzo_unido_e_cortes():
    from calcmetal import lista_material as LM
    r = LM.lista(_modelo())
    mk = {k['marca']: k for k in r['marcas']}
    assert mk['B1']['L'] == 2.0 and mk['B1']['qtd'] == 1 and mk['B1']['barras'] == [1, 2]    # banzo continuo = 1 peca
    assert mk['M1']['L'] == 1.0 and mk['M1']['corte_graus'] == [90, 90]
    assert math.isclose(mk['D1']['L'], 1.414) and mk['D1']['corte_graus'] == [45, 90]
    sep = LM.lista(_modelo(), unir_banzos=False)
    assert sum(k['qtd'] for k in sep['marcas'] if k['papel'] == 'B') == 2


def test_limite_inferior_do_plano_de_corte():
    from calcmetal.lista_material import _limite_inferior
    # 5 pecas > meia barra (cada uma numa barra) e as de 2105 nao cabem na sobra de nenhuma delas
    assert _limite_inferior([4.2, 4.2, 4.2, 4.211, 4.211, 2.105, 2.105], 6.0, 0.003) == 6
    assert _limite_inferior([1.0] * 12, 6.0, 0.003) == 3


def _modelo_k(theta=60.0):
    """No K: banzo 1-2-3 e duas diagonais saindo do no 2 a theta graus, lados opostos."""
    dx = 1 / math.tan(math.radians(theta))
    nos = [{'id': 1, 'x': 0, 'y': 0, 'z': 0}, {'id': 2, 'x': 1, 'y': 0, 'z': 0}, {'id': 3, 'x': 2, 'y': 0, 'z': 0},
           {'id': 4, 'x': 1 + dx, 'y': 0, 'z': 1}, {'id': 5, 'x': 1 - dx, 'y': 0, 'z': 1}]
    barras = [{'id': 1, 'ni': 1, 'nf': 2, 'secao': BANZO}, {'id': 2, 'ni': 2, 'nf': 3, 'secao': BANZO},
              {'id': 3, 'ni': 2, 'nf': 4, 'secao': DIAG, 'lib_i': 'rotula', 'lib_f': 'rotula'},
              {'id': 4, 'ni': 2, 'nf': 5, 'secao': DIAG, 'lib_i': 'rotula', 'lib_f': 'rotula'}]
    return de_dict(dict(peso_proprio=None, material_padrao='ZAR-250', nos=nos, barras=barras,
                        cargas_barras=[], cargas_nodais=[]))


def test_excentricidade_no_k_cidect():
    # theta = 60: folga concentrica (h0/2) sen120 / sen^2 60 - 2 hb / (2 sen60) = 0 (h0 = 100, hb = 50)
    m = _modelo_k(60.0)
    r = D.ligacoes_soldadas(m, _env({1: 20.0, 2: 20.0, 3: 10.0, 4: 10.0}))
    e = r['excentricidades'][0]
    g = {x['barra']: x for x in r['ligacoes']}
    h0, hb, s = g[3]['h0'], g[3]['hb'], math.sin(math.radians(60))
    assert math.isclose(e['folga_concentrica'], (h0 / 2) * math.sin(math.radians(120)) / s**2 - hb / s, abs_tol=1e-6)
    g_min = 2 * 1.2
    e_esp = (hb / s + g_min) * s * s / math.sin(math.radians(120)) - h0 / 2
    assert e['g_min'] == g_min and math.isclose(e['e'], e_esp, abs_tol=1e-6)
    # sem analise: dN0 conservador = |N3 cos| + |N4 cos| = 2 x 10 x 0,5
    assert math.isclose(e['dN'], 10.0, rel_tol=1e-9) and math.isclose(e['M'], e_esp / 1000 * 10.0, rel_tol=1e-9)
    assert sorted(b['barra'] for b in r['banzos']) == [1, 2]


def test_sem_excentricidade_com_folga_suficiente():
    r = D.ligacoes_soldadas(_modelo_k(45.0), _env({1: 20.0, 2: 20.0, 3: 10.0, 4: 10.0}))
    assert r['excentricidades'] == []


class _Res:
    def __init__(self, esf):
        self.esf = esf

    def esforcos(self, bid, n):
        N, My = self.esf.get(bid, (0.0, 0.0))
        z = [0.0] * n
        return {'N': [N] * n, 'Vy': z, 'Vz': z, 'T': z, 'My': [My] * n, 'Mz': z}


class _An:
    barras_locais = set()

    def __init__(self, esf):
        self.r = _Res(esf)

    def combos_locais(self, nomes):
        return set()

    def resultado(self, c):
        return self.r


def test_momento_no_plano_entra_na_solda():
    m = _modelo()                                   # barra 3 vertical sobre o banzo horizontal
    an = _An({3: (10.0, 0.1), 4: (5.0, 0.0)})
    r = D.ligacoes_soldadas(m, _env({1: 20.0, 2: 20.0, 3: 10.0, 4: 5.0}), an=an, combos=['C1'])
    g = next(x for x in r['ligacoes'] if x['barra'] == 3)
    assert math.isclose(g['M_plano'], 0.1, rel_tol=1e-9)
    assert math.isclose(g['F'], 2 * (10.0 / 2 + 0.1 / (g['hb'] / 1000)), rel_tol=1e-9)


def test_encaixe_de_topo_desconta_meia_altura_do_banzo():
    from calcmetal import lista_material as LM
    r = LM.lista(_modelo(), encaixe='topo', folga_mm=2)
    mk = {k['marca']: k for k in r['marcas']}
    assert math.isclose(mk['M1']['L'] * 1000, 1000 - 50 - 2, abs_tol=0.6)                 # h0/2 / sen 90
    assert math.isclose(mk['D1']['L'] * 1000, 1414.2 - 50 / math.sin(math.radians(45)) - 2, abs_tol=0.6)
    r2 = LM.lista(_modelo(), encaixe='sobreposta')
    assert math.isclose({k['marca']: k for k in r2['marcas']}['M1']['L'] * 1000, 1050, abs_tol=0.6)


def test_gusset_so_quando_pedido_e_whitmore():
    m, env = _modelo_k(60.0), _env({1: 20.0, 2: 20.0, 3: 10.0, 4: 10.0})
    assert D.ligacoes_soldadas(m, env)['chapas'] == []                      # nunca automatico
    r = D.ligacoes_soldadas(m, env, gussets=[2], t_gusset=4.0)
    c = r['chapas'][0]
    assert c['no'] == 2 and c['t'] == 4.0 and c['kg'] > 0
    assert sorted(v['barra'] for v in c['verificacoes']) == [1, 2, 3, 4]    # todas as barras do no na chapa
    v = next(v for v in c['verificacoes'] if v['barra'] == 3)
    fy = m.materiais['ZAR-250'].fy / 1000
    assert math.isclose(v['b_w'], v['l'] * 2 * math.tan(math.radians(30)) + next(
        g['hb'] for g in r['ligacoes'] if g['barra'] == 3), rel_tol=1e-9)
    assert math.isclose(v['Rd'], v['b_w'] * 4.0 * fy / 1.10 / 1000, rel_tol=1e-9)
    assert r['excentricidades'] == []                                       # no com gusset: sem folga no banzo


def test_conjuntos_iguais_e_pecas_avulsas():
    from calcmetal import lista_material as LM
    nos, barras = [], []
    for k, y in enumerate((0.0, 4.0)):
        b = 10 * k
        nos += [{'id': b + 1, 'x': 0, 'y': y, 'z': 0}, {'id': b + 2, 'x': 2, 'y': y, 'z': 0}, {'id': b + 3, 'x': 1, 'y': y, 'z': 1}]
        barras += [{'id': b + 1, 'ni': b + 1, 'nf': b + 2, 'secao': BANZO}, {'id': b + 2, 'ni': b + 1, 'nf': b + 3, 'secao': BANZO},
                   {'id': b + 3, 'ni': b + 3, 'nf': b + 2, 'secao': BANZO}]
    barras.append({'id': 99, 'ni': 3, 'nf': 13, 'secao': DIAG})               # terca ligando as cumeeiras
    m = de_dict(dict(peso_proprio=None, material_padrao='ZAR-250', nos=nos, barras=barras, cargas_barras=[], cargas_nodais=[]))
    r = LM.lista(m)
    assert len(r['conjuntos']) == 1 and r['conjuntos'][0]['qtd'] == 2
    assert math.isclose(r['conjuntos'][0]['dims_mm'][0], 2000, abs_tol=1) and math.isclose(r['conjuntos'][0]['dims_mm'][1], 1000, abs_tol=1)
    assert sum(x['qtd'] for x in r['avulsas']) == 1
