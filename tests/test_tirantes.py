"""Tirantes (barras so a tracao): diagonal comprimida sai da analise nas combinacoes."""
import pytest
from calcmetal.arquivo import de_dict
from calcmetal import Analise


def _quadro(so_tracao=True, segunda=False):
    nos = [dict(id=1, x=0, y=0, z=0, apoio='articulado'), dict(id=2, x=4, y=0, z=0, apoio='articulado'),
           dict(id=3, x=0, y=0, z=3), dict(id=4, x=4, y=0, z=3)]
    rot = dict(lib_i='rotula', lib_f='rotula')
    barras = [dict(id=1, ni=1, nf=3, secao='TR 100x100x3', **rot), dict(id=2, ni=2, nf=4, secao='TR 100x100x3', **rot),
              dict(id=3, ni=3, nf=4, secao='TR 100x100x3', **rot),
              dict(id=4, ni=1, nf=4, secao='RED 12.5', so_tracao=so_tracao, **rot),
              dict(id=5, ni=2, nf=3, secao='RED 12.5', so_tracao=so_tracao, **rot)]
    return de_dict(dict(nos=nos, barras=barras, peso_proprio=None,
                        cargas_nodais=[dict(caso='V', no=3, Fx=10.0)],
                        acoes={'V': {'natureza': 'variavel', 'categoria': 'vento'}}, gerar_combinacoes=True,
                        analise={'segunda_ordem': segunda}))


def test_diagonal_comprimida_sai():
    m = _quadro()
    an = Analise(m)
    elu = [c for c in m.combinacoes if m.tipo_combinacao[c] == 'ELU'][0]
    r = an.resultado(elu)
    N4 = r.esforcos(4)['N'][0]
    N5 = r.esforcos(5)['N'][0]
    assert N4 > 0 and abs(N5) < 1e-3 * N4          # so a diagonal tracionada trabalha
    assert an.inativas[elu] == [5]
    assert N4 == pytest.approx(14.0 * 5 / 4, rel=1e-3)   # Fx = 1,4*10 kN; L/b = 5/4
    lin = Analise(_quadro(False)).resultado(elu)
    assert lin.esforcos(5)['N'][0] < -1                # sem a opcao: as duas trabalham


def test_tirante_segunda_ordem():
    m = _quadro(segunda=True)
    an = Analise(m)
    elu = [c for c in m.combinacoes if m.tipo_combinacao[c] == 'ELU'][0]
    r = an.segunda_ordem(elu)
    assert abs(r.esforcos(5)['N'][0]) < 1e-2 and r.esforcos(4)['N'][0] > 15
