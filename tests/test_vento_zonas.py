"""Vento: zonas de borda das Tabelas 6 e 7 dentro do painel e vento a 45 graus em telhado de uma agua (Tabela 8)."""
import pytest
from calcmetal.arquivo import de_dict
from calcmetal.vento import cpe_uma_agua, memoria, memoria_dados


def _predio(uma_agua=False, long_inteira=False, **vento):
    """20 x 10 m, beiral 5 m, pilares a cada 2,5 m; cobertura em duas aguas (cumeeira em y = 5) ou uma agua."""
    nos, barras = [], []

    def no(x, y, z):
        nos.append(dict(id=len(nos) + 1, x=x, y=y, z=z, apoio='engaste' if z == 0 else 'livre'))
        return len(nos)

    def br(a, b):
        barras.append(dict(id=len(barras) + 1, ni=a, nf=b, secao='Ue 150x60x20x2'))
        return len(barras)
    xs = [2.5 * i for i in range(9)]
    topo = (lambda y: 5 + 0.2679 * y) if uma_agua else (lambda y: 6 if y == 5 else 5)
    linha = {(x, y, t): no(x, y, topo(y) if t else 0) for x in xs for y in (0, 5, 10) for t in ((0, 1) if y != 5 else (1,))}
    for x in xs:
        for y in (0, 10):
            br(linha[x, y, 0], linha[x, y, 1])
        br(linha[x, 0, 1], linha[x, 5, 1]); br(linha[x, 5, 1], linha[x, 10, 1])
    lon = {}
    for y in (0, 5, 10):
        pares = [(0.0, 20.0)] if long_inteira else list(zip(xs, xs[1:]))
        lon[y] = [br(linha[a, y, 1], linha[b, y, 1]) for a, b in pares]
    c = lambda y, t: [linha[x, y, t] for x in (0.0, 20.0)]
    paineis = [dict(id=1, nos=c(0, 0) + c(0, 1)), dict(id=2, nos=c(10, 0) + c(10, 1))]
    if uma_agua:
        paineis.append(dict(id=3, nos=c(0, 1) + c(10, 1), receptoras={'barras': sum(lon.values(), [])}))
    else:
        paineis += [dict(id=3, nos=c(0, 1) + c(5, 1), receptoras={'barras': lon[0] + lon[5]}),
                    dict(id=4, nos=c(5, 1) + c(10, 1), receptoras={'barras': lon[5] + lon[10]})]
    d = dict(nos=nos, barras=barras, paineis=paineis, vento=dict(modo='paineis', V0=40, cpi=[0.0], **vento))
    return de_dict(d), lon


def _painel(m, caso, pid):
    c = next(c for c in m.info_vento['por_caso'] if c['nome'] == caso)
    return next(p for p in c['paineis'] if p['id'] == pid)


def _forca(m, caso, barras, k):
    tot = 0.0
    for c in m.cargas_dist:
        if c.caso == caso and c.barra in barras:
            p, q = m.nos[m.barras[c.barra].ni], m.nos[m.barras[c.barra].nf]
            comp = ((p.x - q.x) ** 2 + (p.y - q.y) ** 2 + (p.z - q.z) ** 2) ** 0.5
            tot += (c.qi[k] + c.qf[k]) / 2 * ((comp if c.b is None else c.b) - (c.a or 0.0))
    return tot


def test_parede_lateral_por_zona():
    # a/b = 2, h/b = 0,5: A1 = -0,8 ate max(b/3; a/4) = 5 m; A2 = -0,4 ate a/2 = 10 m; A3 = -0,2 (Nota 3)
    m, _ = _predio()
    i = m.info_vento
    assert i['zonas'] == dict(x_a=pytest.approx(5.0), x_c=pytest.approx(5.0))
    p = _painel(m, 'V+X cpi+0.0', 1)
    assert p['variavel'] and p['cpe'] == pytest.approx((-0.8 * 5 - 0.4 * 5 - 0.2 * 10) / 20, abs=0.01)
    # o pilar do canto de barlavento recebe a succao da borda; o do outro canto, a do fundo
    q, faixa = i['q'], 1.25
    canto = {x: next(b.id for b in m.barras.values() if (m.nos[b.ni].x, m.nos[b.ni].y, m.nos[b.ni].z) == (x, 0, 0)) for x in (0, 20)}
    assert _forca(m, 'V+X cpi+0.0', [canto[0]], 1) == pytest.approx(-0.8 * q * faixa * 5, rel=0.01)
    assert _forca(m, 'V+X cpi+0.0', [canto[20]], 1) == pytest.approx(-0.2 * q * faixa * 5, rel=0.01)
    assert _forca(m, 'V-X cpi+0.0', [canto[20]], 1) == pytest.approx(-0.8 * q * faixa * 5, rel=0.01)


def test_telhado_duas_aguas_por_zona():
    m, _ = _predio()
    ct = m.info_vento['cpe_telhado']
    p = _painel(m, 'V+X cpi+0.0', 3)
    assert p['cpe'] == pytest.approx((ct['EG'] * 5 + ct['FH'] * 5 - 0.2 * 10) / 20, abs=0.02)
    assert _painel(m, 'V+Y cpi+0.0', 3)['cpe'] == pytest.approx(ct['EF'])      # vento na agua: um valor so


def test_extremidade_continua_uniforme():
    m, _ = _predio(zona='extremidade')
    p = _painel(m, 'V+X cpi+0.0', 1)
    assert not p['variavel'] and p['cpe'] == pytest.approx(-0.8)


def test_degrau_em_barra_longa_nao_e_alisado():
    # longarina unica de 20 m: a carga junto a borda tem de ser a da zona EG, nao a media linear da barra
    m, lon = _predio(long_inteira=True)
    (b,) = lon[5]
    cs = sorted((c for c in m.cargas_dist if c.caso == 'V+X cpi+0.0' and c.barra == b), key=lambda c: c.a or 0)
    ini = [c for c in cs if (c.a or 0) < 0.01]
    fim = [c for c in cs if c.b is not None and c.b > 19.99]
    ct = m.info_vento['cpe_telhado']
    assert sum(c.qi[2] for c in ini) / sum(c.qf[2] for c in fim) == pytest.approx(ct['EG'] / -0.2, rel=0.02)


def test_uma_agua_vento_a_45_nos_paineis():
    m, _ = _predio(uma_agua=True)
    t8 = cpe_uma_agua(m.info_vento['theta'])
    nomes = {c['nome'] for c in m.info_vento['por_caso'] if not c.get('local')}
    # a agua sobe em +y: vento -Y vem do lado alto (+45), vento +Y do lado baixo (-45)
    assert nomes == {f'V{d} cpi+0.0' for d in ('+X', '-X', '+Y', '-Y', '+Y 45', '-Y 45')}
    alto, baixo = _painel(m, 'V-Y 45 cpi+0.0', 3), _painel(m, 'V+Y 45 cpi+0.0', 3)
    assert alto['cpe'] == pytest.approx((t8['45H'] + t8['45L']) / 2, abs=0.03)
    assert baixo['cpe'] == pytest.approx((t8['-45H'] + t8['-45L']) / 2, abs=0.03)
    assert _painel(m, 'V-Y 45 cpi+0.0', 2)['situacao'] == 'barlavento'
    assert any('+45 e -45' in linha for linha in memoria(m.info_vento))


def _portico(alto_dir):
    zs = (4, 5, 6) if alto_dir else (6, 5, 4)
    nos = [dict(id=1, x=0, y=0, z=0, apoio='engaste'), dict(id=5, x=10, y=0, z=0, apoio='engaste')] + \
          [dict(id=k + 2, x=5 * k, y=0, z=z) for k, z in enumerate(zs)]
    barras = [dict(id=i, ni=a, nf=b, secao='Ue 150x60x20x2') for i, (a, b) in enumerate([(1, 2), (2, 3), (3, 4), (4, 5)], 1)]
    return de_dict(dict(nos=nos, barras=barras, vento=dict(V0=40, a=20, b=10, h=4, largura_influencia=5, cpi=[0.0], barras=dict(
        parede_esq=[1], parede_dir=[4], telhado_esq=[2], telhado_dir=[3]))))


@pytest.mark.parametrize('alto_dir', [True, False])
def test_uma_agua_vento_a_45_no_portico(alto_dir):
    m = _portico(alto_dir)
    i = m.info_vento
    t8, cp = cpe_uma_agua(i['theta']), i['cpe_paredes']
    casos = {nome: cpes for nome, _, cpes in i['memoria']}
    do_alto, do_baixo = ('V90D', 'V90E') if alto_dir else ('V90E', 'V90D')
    ordem = (lambda H, L: (L, H)) if alto_dir else (lambda H, L: (H, L))
    assert len(casos) == 5
    assert casos[f'{do_alto} 45 cpi+0.0'][2:] == ordem(t8['45H'], t8['45L'])
    assert casos[f'{do_baixo} 45 cpi+0.0'][2:] == ordem(t8['-45H'], t8['-45L'])
    assert casos[f'{do_alto} cpi+0.0'][2:] == ordem(t8['90H'], t8['90L'])
    assert casos['V90E 45 cpi+0.0'][:2] == (cp['A'], cp['B'])
    assert memoria(i) and memoria_dados(i)['tel']['tabela'] == 8
    # cada valor da memoria ilustrada confere com a coluna da tabela que ela cita
    for c in memoria_dados(i)['casos']:
        for r in c['regioes']:
            assert r['cpe'] == pytest.approx({**t8, **cp}[r['ref']])
