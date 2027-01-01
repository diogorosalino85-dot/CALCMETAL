import math
import pytest
from calcmetal import vento as V, acoes as AC
from calcmetal.arquivo import de_dict
from calcmetal import Analise


def test_s2_referencia_e_tabela():
    assert V.s2(10, 'II', 'A') == pytest.approx(1.0)
    assert V.s2(5.5, 'IV', 'B') == pytest.approx(0.85 * 0.98 * 0.55**0.125)
    assert V.s2(1000, 'I', 'A') == pytest.approx(1.10 * (25.0) ** 0.06)   # limitado a zg


def test_pressao_dinamica():
    q, Vk, S2, S3 = V.pressao_dinamica(35, 10, 'II', 'A', 1.0, 3)
    assert Vk == pytest.approx(35.0) and q == pytest.approx(0.613 * 35**2 / 1000)
    assert V.pressao_dinamica(35, 10, 'II', 'A', 1.0, 1)[2] == pytest.approx(1.0)
    # NBR 6123:2023 Tabela 4 (grupos renumerados)
    assert [V.pressao_dinamica(35, 10, 'II', 'A', 1.0, g)[3] for g in (1, 2, 3, 4, 5)] == \
        pytest.approx([1.11, 1.06, 1.00, 0.95, 0.83])
    assert V.pressao_dinamica(35, 10)[3] == pytest.approx(1.00)          # padrao = grupo 3


def test_s2_categoria_v_constante_ate_10m():
    """NBR 6123:2023 5.3.3: na categoria V, S2 constante ate 10 m."""
    assert V.s2(6, 'V', 'B') == pytest.approx(V.s2(10, 'V', 'B'))
    assert V.s2(6, 'V', 'B') == pytest.approx(0.73 * 0.98)
    assert V.s2(6, 'IV', 'B') < V.s2(10, 'IV', 'B')                      # demais categorias: nao


def test_cpe_paredes_linha_conhecida_e_interpolacao():
    c = V.cpe_paredes(h=6, a=10, b=10)                 # 1/2 < h/b <= 3/2, a/b <= 3/2
    assert (c['A1B1'], c['C'], c['D'], c['A'], c['B'], c['C1D1']) == (-0.9, 0.7, -0.5, 0.7, -0.5, -0.9)
    c1, c2 = V.cpe_paredes(4, 15, 10), V.cpe_paredes(4, 20, 10)
    cm = V.cpe_paredes(4, 17.5, 10)                    # a/b = 1,75 -> media
    for k in c1:
        assert cm[k] == pytest.approx((c1[k] + c2[k]) / 2)


def test_cpe_telhado_interpolacao():
    t = V.cpe_telhado(h=4, b=10, theta=7.5)
    assert t['EF'] == pytest.approx((-0.9 - 1.2) / 2)


def test_combinacoes_basicas():
    c = AC.gerar({'PP': {'natureza': 'permanente', 'categoria': 'metalica'},
                  'SC': {'natureza': 'variavel', 'categoria': 'cobertura'},
                  'V': {'natureza': 'variavel', 'categoria': 'vento'}})
    elu = [v['fatores'] for v in c.values() if v['tipo'] == 'ELU']
    assert {'PP': 1.25, 'SC': 1.5} in elu
    assert {'PP': 1.25, 'SC': 1.5, 'V': 0.84} in elu
    assert {'PP': 1.25, 'V': 1.4, 'SC': 1.2} in elu
    assert {'PP': 1.0, 'V': 1.4} in elu                       # permanente favoravel
    rara = [v['fatores'] for v in c.values() if v['tipo'] == 'ELS_rara']
    assert {'PP': 1.0, 'SC': 1.0, 'V': 0.3} in rara
    qp = [v['fatores'] for v in c.values() if v['tipo'] == 'ELS_qp']
    assert qp == [{'PP': 1.0, 'SC': 0.6}]


def test_grupo_exclusivo():
    c = AC.gerar({'PP': {'natureza': 'permanente', 'categoria': 'metalica'},
                  'V1': {'natureza': 'variavel', 'categoria': 'vento', 'grupo': 'vento'},
                  'V2': {'natureza': 'variavel', 'categoria': 'vento', 'grupo': 'vento'}})
    for v in c.values():
        assert not ('V1' in v['fatores'] and 'V2' in v['fatores'])


def test_classificacao_obrigatoria():
    with pytest.raises(AC.ErroAcoes):
        AC.gerar({'X': {'natureza': 'variavel', 'categoria': 'inexistente'}})


def _portico(cpi):
    return de_dict({
        'peso_proprio': None,
        'nos': [{'id': 1, 'x': 0, 'y': 0, 'z': 0, 'apoio': 'engaste'}, {'id': 2, 'x': 10, 'y': 0, 'z': 0, 'apoio': 'engaste'},
                {'id': 3, 'x': 0, 'y': 0, 'z': 5}, {'id': 4, 'x': 5, 'y': 0, 'z': 5.5}, {'id': 5, 'x': 10, 'y': 0, 'z': 5}],
        'barras': [{'id': 1, 'ni': 1, 'nf': 3, 'secao': 'BOX 150x60x3'}, {'id': 2, 'ni': 2, 'nf': 5, 'secao': 'BOX 150x60x3'},
                   {'id': 3, 'ni': 3, 'nf': 4, 'secao': 'Ue 200x75x25x2.65'}, {'id': 4, 'ni': 4, 'nf': 5, 'secao': 'Ue 200x75x25x2.65'}],
        'vento': {'V0': 35, 'categoria': 'IV', 'a': 30, 'b': 10, 'h': 5, 'largura_influencia': 5, 'cpi': [cpi],
                  'barras': {'parede_esq': [1], 'parede_dir': [2], 'telhado_esq': [3], 'telhado_dir': [4]}}})


def test_vento_direcoes_e_equilibrio():
    m = _portico(0.0)
    info = m.info_vento
    cargas = {(c.caso, c.barra): c.qi for c in m.cargas_dist}
    q, Lf = info['q'], info['Linf']
    # vento da esquerda: parede esquerda pressionada (+X), direita succionada (+X tambem: puxa para fora)
    assert cargas[('V90E cpi+0.0', 1)][0] == pytest.approx(0.7 * q * Lf)
    assert cargas[('V90E cpi+0.0', 2)][0] == pytest.approx(0.5 * q * Lf)
    assert cargas[('V90E cpi+0.0', 3)][2] > 0 and cargas[('V90E cpi+0.0', 4)][2] > 0   # succao levanta
    # simetria: V90D espelha V90E
    assert cargas[('V90D cpi+0.0', 2)][0] == pytest.approx(-cargas[('V90E cpi+0.0', 1)][0])
    # equilibrio global: soma das reacoes horizontais = - resultante aplicada
    r = Analise(m).caso('V90E cpi+0.0')
    Fx = sum(v[0] for v in r.reacoes.values())
    tel = info['cpe_telhado']
    th = math.atan2(0.5, 5)
    Lt = math.hypot(5, 0.5)
    # succao na agua de barlavento puxa para -X; na de sotavento para +X
    aplicada = (0.7 + 0.5) * q * Lf * 5 + (tel['EF'] - tel['GH']) * q * Lf * Lt * math.sin(th)
    assert Fx == pytest.approx(-aplicada, rel=1e-9)


def test_memoria_de_calculo_vento_portico():
    import json
    m = de_dict(json.load(open('exemplos/galpao_15m_V35.json', encoding='utf-8')))
    i = m.info_vento
    L = V.memoria(i)
    txt = '\n'.join(L)
    # cada etapa aparece com a formula e o numero final igual ao usado no calculo
    assert 'S2 = b x Fr x (z/10)^p' in txt and f'= {i["S2"]:.3f}'.replace('.', ',') in txt
    assert f'= {i["Vk"]:.2f} m/s'.replace('.', ',') in txt
    assert f'= {i["q"]:.3f} kN/m2'.replace('.', ',') in txt
    assert 'Tabela 6' in txt and 'Tabela 7' in txt and 'Ce = Cpe - Cpi' in txt
    assert 'CARGAS APLICADAS NAS BARRAS' in txt
    assert V.relatorio is V.memoria
    # correcoes 18/22: referencia das isopletas (2023 = mapa de 1988) e aviso para conferir V0
    assert 'Figura 1 da NBR 6123:2023' in txt and 'conferir V0 no mapa de isopletas' in txt


def _telhado_paineis():
    """Modelo ficticio: cobertura de uma agua 12 x 6 m (10 graus) sobre 6 pilares, tercas a cada 1,5 m,
    com a agua dividida em dois paineis de carga que recebem o vento."""
    xs, ys = (0.0, 6.0, 12.0), (0.0, 1.5, 3.0, 4.5, 6.0)
    nos, barras, topo, base = [], [], {}, {}

    def no(x, y, z, **kw):
        nos.append({'id': len(nos) + 1, 'x': x, 'y': y, 'z': z, **kw})
        return len(nos)

    def barra(ni, nf, secao):
        barras.append({'id': len(barras) + 1, 'ni': ni, 'nf': nf, 'secao': secao})
    for x in xs:
        for y in ys:
            topo[x, y] = no(x, y, 3.0 + y * math.tan(math.radians(10)))
        for y in (ys[0], ys[-1]):
            base[x, y] = no(x, y, 0.0, apoio='engaste')
            barra(base[x, y], topo[x, y], 'CA 150x60x20x2')
        for y1, y2 in zip(ys, ys[1:]):
            barra(topo[x, y1], topo[x, y2], 'Ue 150x60x20x2')
    for y in ys:
        for x1, x2 in zip(xs, xs[1:]):
            barra(topo[x1, y], topo[x2, y], 'Ue 150x60x20x2')
    paineis = [{'id': i + 1, 'nome': f'Agua {i + 1}', 'nos': [topo[x1, 0.0], topo[x2, 0.0], topo[x2, 6.0], topo[x1, 6.0]],
                'cargas': [{'caso': 'TELHA', 'valor': 0.1}]} for i, (x1, x2) in enumerate(zip(xs, xs[1:]))]
    return {'nos': nos, 'barras': barras, 'paineis': paineis,
            'acoes': {'TELHA': {'natureza': 'permanente', 'categoria': 'industrializados'}},
            'vento': {'modo': 'paineis', 'V0': 35, 'categoria': 'III', 'cpi': [0.2, -0.3]}}


def test_memoria_de_calculo_vento_paineis_total_confere():
    m = de_dict(_telhado_paineis())
    assert m.info_vento['uma_agua'] and m.info_vento['theta'] == pytest.approx(10)
    txt = '\n'.join(V.memoria(m.info_vento))
    assert 'PAINEIS DE CARGA' in txt and 'Tabela 8' in txt and 'VLOC' in txt
    for c in m.info_vento['por_caso']:
        assert len(c['paineis']) == 2
        for p in c['paineis']:
            assert p['p'] * p['area'] == pytest.approx(p['total'], rel=1e-6, abs=1e-6)


def test_memoria_dados_ilustrada_serializavel():
    import json
    with open('exemplos/galpao_15m_V35.json', encoding='utf-8') as f:
        galpao = json.load(f)
    for modelo in (galpao, _telhado_paineis()):
        i = de_dict(modelo).info_vento
        d = V.memoria_dados(i)
        json.dumps(d)
        assert d['q'] == pytest.approx(i['q']) and d['Vk'] == pytest.approx(i['Vk'])
        assert d['s2']['S2'] == pytest.approx(i['S2'])
        assert d['casos'] and d['tab6']['adotado']
