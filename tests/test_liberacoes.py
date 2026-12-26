"""Liberacoes de extremidade: barra valida de parede fina nao pode ser reprovada; a instavel e identificada."""
import itertools

import numpy as np
import pytest

from calcmetal import Analise, ErroAnalise, Modelo, ENGASTE, ROTULA
from calcmetal import secoes as S
from calcmetal.elemento import condensar, rigidez_local
from calcmetal.materiais import material


def _modelo(lib_i, lib_f, L=1.0, secao='Ue 90 x 40 x 12 x 0.8'):
    m = Modelo()
    m.secoes[secao] = S.por_nome(secao); m.materiais['Aco'] = material('ZAR-250')
    m.no(1, 0, 0, 0, ENGASTE); m.no(2, L, 0, 0, ENGASTE)
    m.barra(7, 1, 2, secao, lib_i=lib_i, lib_f=lib_f)
    m.carga_no('Q', 2, Fx=1)
    return m


@pytest.mark.parametrize('L', [0.05, 0.3, 1, 3, 12])
@pytest.mark.parametrize('secao', ['Ue 90 x 40 x 12 x 0.8', 'U 90 x 40 x 0.8', 'U 200 x 50 x 4.75'])
def test_barra_de_trelica_fina_e_valida(secao, L):
    Analise(_modelo(ROTULA, ROTULA, L, secao))


def test_erro_diz_qual_barra_e_o_que_esta_liberado():
    # My nas duas pontas e Vz no fim: a barra gira livre no plano x-z
    with pytest.raises(ErroAnalise) as ex:
        Analise(_modelo((0, 0, 0, 0, 1, 0), (0, 0, 1, 0, 1, 0)))
    txt = str(ex.value)
    assert 'Barra 7 (nos 1-2)' in txt and 'inicio: My' in txt and 'fim: Vz, My' in txt


def test_criterio_nao_depende_da_escala_da_barra():
    """Todas as 4096 combinacoes: o resultado tem de ser o posto exato, qualquer que seja a secao."""
    robusta = rigidez_local(1, 1, 1, 1, 1, 1, 1)
    fina = rigidez_local(2e8, 7.7e7, 1.5e-4, 2e-7, 3e-8, 3e-11, 2.7)
    for lib in itertools.product([False, True], repeat=12):
        r = [i for i in range(12) if lib[i]]
        if not r:
            continue
        instavel = np.linalg.matrix_rank(robusta[np.ix_(r, r)], tol=1e-9) < len(r)
        try:
            condensar(fina, np.zeros(12), lib); reprovou = False
        except ValueError:
            reprovou = True
        assert reprovou == instavel, r
