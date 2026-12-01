import pytest
from calcmetal import geradores as G, Analise
from calcmetal.arquivo import de_dict


def test_galpao_gera_e_calcula():
    d = G.galpao({'vao': 12, 'pe_direito': 6, 'divisoes_viga': 3, 'vento': {'V0': 35}})
    m = de_dict(d)
    assert len(m.barras) == 2 + 6 and len(m.nos) == 2 + 7
    an = Analise(m)
    r = an.caso('SC')
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(0.25 * 5 * 12, rel=1e-3)   # SC em projecao


def test_sc_area_inclinada_e_trelica_projecao():
    d = G.galpao({'vao': 12, 'pe_direito': 6, 'divisoes_viga': 3, 'sc_area': 'inclinada'})
    r = Analise(de_dict(d)).caso('SC')
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(0.25 * 5 * 12 * (1 + (0.5 / 6) ** 2) ** 0.5, rel=1e-3)
    t = G.trelica({'forma': 'Duas aguas', 'vao': 12, 'altura': 0.5, 'altura_alta': 2, 'sobrecarga': 1.25})
    r = Analise(de_dict(t)).caso('SC')
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(1.25 * 12, rel=1e-3)


@pytest.mark.parametrize('tipo', ['Pratt', 'Howe', 'Warren'])
def test_trelica_equilibrio(tipo):
    d = G.trelica({'tipo': tipo, 'vao': 12, 'altura': 1.2, 'paineis': 8})
    m = de_dict(d)
    an = Analise(m)
    r = an.caso('SC')
    assert sum(v[2] for v in r.reacoes.values()) == pytest.approx(1.25 * 12, rel=1e-9)
    # banzo inferior tracionado no meio do vao sob gravidade
    assert r.esforcos(4, 5)['N'][2] > 0


def test_trelica_com_compostos_e_ligacoes():
    from calcmetal import geradores as G
    m = G.trelica({'vao': 10, 'altura': 1.0, 'paineis': 8, 'banzo_sup': '2LF 40x40x2 e20', 'banzo_inf': '2L 40x2 e8',
                   'diagonal': '2RED 12.5 e30', 'montante': '2RED 10 e30', 'lig_banzos': 0.6, 'lig_alma': 0.4})
    dg = [b for b in m['barras'] if b['funcao'] == 'diagonal']
    bz = [b for b in m['barras'] if b['funcao'] == 'viga']
    assert dg and all(b['flambagem']['a'] == 0.4 and b['lib_i'] == 'rotula' for b in dg)
    assert all(b['flambagem']['a'] == 0.6 for b in bz)
    dg[0]['flambagem']['a'] = 9                      # cada barra com seu proprio dict
    assert dg[1]['flambagem']['a'] == 0.4
    sem = G.trelica({'vao': 10, 'altura': 1.0, 'paineis': 8})
    assert all('a' not in b.get('flambagem', {}) for b in sem['barras'])


def test_trelica_banzo_inferior_travado_so_nos_apoios_por_padrao():
    m = G.trelica({'vao': 12, 'altura': 1.2, 'paineis': 8})
    bi = [b for b in m['barras'] if b['funcao'] == 'viga' and b['ni'] <= 9 and b['nf'] <= 9]
    assert len(bi) == 8 and all(b['flambagem']['Lz'] == pytest.approx(12) and b['flambagem']['Lb'] == pytest.approx(12)
                                for b in bi)
    bs = [b for b in m['barras'] if b['funcao'] == 'viga' and b not in bi]
    assert all(b['flambagem']['Lz'] == pytest.approx(1.5) for b in bs)     # banzo sup.: travado nos nos (tercas)
    assert 'so nos apoios' in m['descricao']


@pytest.mark.parametrize('trav', ['2 4 6', '2;4;6', [2, 4, 6], ['2', '4', '6']])
def test_trelica_banzo_inferior_nos_marcados(trav):
    m = G.trelica({'vao': 12, 'altura': 1.2, 'paineis': 8, 'trav_banzo_inf': trav})
    bi = [b for b in m['barras'] if b['funcao'] == 'viga' and b['ni'] <= 9 and b['nf'] <= 9]
    assert [b['flambagem']['Lz'] for b in bi] == pytest.approx([3.0] * 8)
    m2 = G.trelica({'vao': 12, 'altura': 1.2, 'paineis': 8, 'trav_banzo_inf': 3})
    bi2 = [b for b in m2['barras'] if b['funcao'] == 'viga' and b['ni'] <= 9 and b['nf'] <= 9]
    assert [b['flambagem']['Lt'] for b in bi2] == pytest.approx([4.5] * 3 + [7.5] * 5)
    de_dict(m)                                   # modelo valido


@pytest.mark.parametrize('trav', ['9', '2.5', 'x', '-1'])
def test_trelica_banzo_inferior_no_invalido(trav):
    with pytest.raises(ValueError):
        G.trelica({'vao': 12, 'altura': 1.2, 'paineis': 8, 'trav_banzo_inf': trav})
