"""Paineis de carga: distribuicao em uma direcao por faixa de influencia."""
import pytest
from calcmetal.arquivo import de_dict
from calcmetal import paineis as PN


def _modelo(paineis, inclinado=False):
    # 3 terças paralelas a x (y = 0, 1, 3), vao 4 m, apoiadas em 2 vigas em y (x = 0 e x = 4)
    z = (lambda y: 0.25 * y) if inclinado else (lambda y: 0.0)
    nos, barras, k = [], [], 1
    for j, y in enumerate((0.0, 1.0, 3.0)):
        for i, x in enumerate((0.0, 4.0)):
            nos.append({'id': 10 * j + i + 1, 'x': x, 'y': y, 'z': z(y), 'apoio': 'articulado'})
    for j in range(3):
        barras.append({'id': j + 1, 'ni': 10 * j + 1, 'nf': 10 * j + 2, 'secao': 'Ue 100x50x17x2'})
    for i in range(2):
        for j in range(2):
            barras.append({'id': 10 + 2 * i + j, 'ni': 10 * j + i + 1, 'nf': 10 * (j + 1) + i + 1, 'secao': 'Ue 100x50x17x2'})
    return {'nos': nos, 'barras': barras, 'paineis': paineis, 'acoes': {'G': {'natureza': 'permanente', 'categoria': 'metalica'}}}


def _q(m, caso, barra):
    return [c for c in m.cargas_dist if c.caso == caso and c.barra == barra]


def test_faixas_de_influencia_e_total():
    d = _modelo([{'id': 1, 'nos': [1, 2, 21, 22], 'cargas': [{'caso': 'G', 'valor': 2.0}]}])
    m = de_dict(d)
    info = m.info_paineis[0]
    assert info['area'] == pytest.approx(12.0)
    assert sorted(info['receptoras']) == [1, 2, 3]           # vigas em y (perpendiculares) nao recebem
    # faixas: y=0 -> 0,5 m; y=1 -> 0,5 + 1,0 = 1,5 m; y=3 -> 1,0 m
    for barra, w in ((1, 0.5), (2, 1.5), (3, 1.0)):
        (c,) = _q(m, 'G', barra)
        assert c.qi[2] == pytest.approx(-2.0 * w) and c.qf[2] == pytest.approx(-2.0 * w)
    assert info['cargas'][0]['total_distribuido'] == pytest.approx(24.0)


def test_area_projetada_e_normal():
    d = _modelo([{'id': 1, 'nos': [1, 2, 21, 22], 'cargas': [
        {'caso': 'G', 'valor': 1.0, 'area': 'projetada'}, {'caso': 'G', 'valor': -1.0, 'direcao': 'normal'}]}], inclinado=True)
    m = de_dict(d)
    info = m.info_paineis[0]
    assert info['area_projetada'] == pytest.approx(12.0)
    proj, normal = info['cargas']
    assert proj['total_distribuido'] == pytest.approx(12.0)            # 1 kN/m2 x 12 m2 de projecao
    assert normal['total_distribuido'] == pytest.approx(-info['area'])  # succao sobre a area inclinada
    (c,) = [c for c in _q(m, 'G', 2) if c.qi[1] != 0]                   # carga normal tem componente em y
    assert c.qi[2] > 0                                                   # succao: para cima


def test_nos_fora_do_plano():
    d = _modelo([{'id': 1, 'nos': [1, 2, 21, 22], 'cargas': [{'caso': 'G', 'valor': 1.0}]}])
    d['nos'][-1]['z'] = 0.5
    with pytest.raises(ValueError, match='mesmo plano'):
        de_dict(d)


def test_receptoras_por_camada():
    d = _modelo([{'id': 1, 'nos': [1, 2, 21, 22], 'receptoras': {'camada': 'tercas'}, 'cargas': [{'caso': 'G', 'valor': 1.0}]}])
    for b in d['barras'][:2]:
        b['camada'] = 'tercas'
    m = de_dict(d)
    info = m.info_paineis[0]
    assert sorted(info['receptoras']) == [1, 2]
    (c,) = _q(m, 'G', 2)
    assert c.qi[2] == pytest.approx(-(0.5 + 2.0))          # sem a terça de y=3: faixa vai ate a borda
    assert info['cargas'][0]['total_distribuido'] == pytest.approx(12.0)


def _caixa():
    """Galpao 20 x 10 m, beiral 5 m, cumeeira 6 m em y = 5: 4 paredes + 2 aguas como paineis."""
    nos, barras = [], []

    def no(x, y, z):
        nos.append({'id': len(nos) + 1, 'x': x, 'y': y, 'z': z, 'apoio': 'engaste' if z == 0 else 'livre'})
        return len(nos)

    def br(a, b):
        barras.append({'id': len(barras) + 1, 'ni': a, 'nf': b, 'secao': 'Ue 150x60x20x2'})
    cantos = [(0, 0), (20, 0), (20, 10), (0, 10)]
    A = [no(x, y, 0) for x, y in cantos]
    B = [no(x, y, 5) for x, y in cantos]
    C = [no(0, 5, 6), no(20, 5, 6)]
    M = [no(x, y, 2.5) for x, y in cantos]
    for i in range(4):
        br(A[i], B[i]); br(B[i], B[(i + 1) % 4]); br(M[i], M[(i + 1) % 4])
    br(C[0], C[1]); br(B[0], C[0]); br(B[3], C[0]); br(B[1], C[1]); br(B[2], C[1])
    pan = [{'id': 1, 'nos': [A[0], A[1], B[1], B[0]]}, {'id': 2, 'nos': [A[3], A[2], B[2], B[3]]},
           {'id': 3, 'nos': [A[0], A[3], B[3], B[0], C[0]]}, {'id': 4, 'nos': [A[1], A[2], B[2], B[1], C[1]]},
           {'id': 5, 'nos': [B[0], B[1], C[1], C[0]]}, {'id': 6, 'nos': [B[3], B[2], C[1], C[0]]}]
    return {'nos': nos, 'barras': barras, 'paineis': pan}


def test_vento_pelos_paineis():
    d = _caixa()
    d['vento'] = {'modo': 'paineis', 'V0': 40, 'cpi': [0.0]}
    m = de_dict(d)
    i = m.info_vento
    assert i['a'] == pytest.approx(20) and i['b'] == pytest.approx(10) and i['h'] == pytest.approx(5)
    assert not i['uma_agua']
    assert set(m.acoes) >= {'V+X cpi+0.0', 'V-X cpi+0.0', 'V+Y cpi+0.0', 'V-Y cpi+0.0'}
    caso = {c['nome']: {p['id']: p for p in c['paineis']} for c in i['por_caso']}
    vx, vy = caso['V+X cpi+0.0'], caso['V+Y cpi+0.0']
    assert vx[3]['situacao'] == 'barlavento' and vx[3]['cpe'] == pytest.approx(i['cpe_paredes']['C'])   # oitao x=0
    assert vx[4]['situacao'] == 'sotavento' and vx[1]['situacao'].startswith('lateral')
    assert vy[1]['situacao'] == 'barlavento' and vy[1]['cpe'] == pytest.approx(i['cpe_paredes']['A'])   # fachada y=0
    assert 'EF' in vy[5]['situacao'] and 'GH' in vy[6]['situacao']           # agua y=0 a barlavento
    # pressao no oitao de barlavento empurra para dentro (+X); total = Cpe*q*area
    q = i['q']
    assert vx[3]['total'] == pytest.approx(i['cpe_paredes']['C'] * q * 55.0, rel=1e-3)
    fx = sum(c.qi[0] for c in m.cargas_dist if c.caso == 'V+X cpi+0.0' and c.barra in {11, 12})   # viga e longarina do oitao x=0
    assert fx > 0


def test_vento_cpe_medio_local():
    """Casos VLOC: cpe medio nas faixas de borda, so para as barras receptoras (vedacao e apoios)."""
    d = _caixa()
    d['vento'] = {'modo': 'paineis', 'V0': 40, 'cpi': [0.0]}
    m = de_dict(d)
    i = m.info_vento
    assert m.acoes['VLOC cpi+0.0'].get('local') is True
    assert i['local']['y_telhado'] == pytest.approx(min(5, 0.15 * 10))
    assert set(i['barras_locais'])
    loc = {p['id']: p for c in i['por_caso'] if c['nome'] == 'VLOC cpi+0.0' for p in c['paineis']}
    # telhado: valor medio no painel mais negativo que o pior Ce da agua (cpe medio nas bordas)
    piores = min(min(p['cpe'] for p in c['paineis'] if p['id'] == 5) for c in i['por_caso'] if not c.get('local'))
    assert loc[5]['cpe'] < piores
    sem = de_dict(dict(_caixa(), vento={'modo': 'paineis', 'V0': 40, 'cpi': [0.0], 'cpe_medio': False}))
    assert 'VLOC cpi+0.0' not in sem.acoes


def test_vento_uma_agua_tabela8():
    from calcmetal.vento import cpe_uma_agua
    t = cpe_uma_agua(10)
    assert t['90H'] == -1.0 and t['90L'] == -0.5 and t['-90H'] == -0.4 and t['-90L'] == -1.0
    t = cpe_uma_agua(17.5)
    assert t['-90H'] == pytest.approx(-0.25)


def test_laje_duas_direcoes():
    """Painel 6 x 4 m apoiado nas 4 vigas: triangulos (4 m2) nas vigas curtas, trapezios (8 m2) nas longas."""
    nos = [dict(id=1, x=0, y=0, z=3, apoio='articulado'), dict(id=2, x=6, y=0, z=3, apoio='articulado'),
           dict(id=3, x=6, y=4, z=3, apoio='articulado'), dict(id=4, x=0, y=4, z=3, apoio='articulado')]
    barras = [dict(id=i + 1, ni=i + 1, nf=(i + 1) % 4 + 1, secao='Ue 150x60x20x2') for i in range(4)]
    d = dict(nos=nos, barras=barras, paineis=[{'id': 1, 'nos': [1, 2, 3, 4], 'distribuicao': 2,
                                                'cargas': [{'caso': 'G', 'valor': 1.0}]}])
    m = de_dict(d)
    F = {}
    for c in m.cargas_dist:
        F[c.barra] = F.get(c.barra, 0.0) - (c.qi[2] + c.qf[2]) / 2 * (c.b - c.a)
    assert F[1] == pytest.approx(8.0, rel=0.02) and F[3] == pytest.approx(8.0, rel=0.02)
    assert F[2] == pytest.approx(4.0, rel=0.03) and F[4] == pytest.approx(4.0, rel=0.03)
    assert sum(F.values()) == pytest.approx(24.0, rel=1e-6)
    # viga curta (4 m): triangulo de pico 2 kN/m -> M = F L / 6 = 4*4/6 = 2,67 kN.m (uniforme daria 2,0)
    from calcmetal import Analise
    r = Analise(m).caso('G')
    import numpy as np
    assert np.abs(r.esforcos(2, 401)['My']).max() == pytest.approx(4 * 4 / 6, rel=0.03)
    # viga longa (6 m): trapezio -> M = q (3 L^2 - 4 a^2)/24, q = 2, a = 2: 2*(108-16)/24 = 7,67
    assert np.abs(r.esforcos(1, 401)['My']).max() == pytest.approx(2 * (3 * 36 - 4 * 4) / 24, rel=0.03)
