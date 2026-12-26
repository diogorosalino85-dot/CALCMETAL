"""Estrutura hipostatica: diagnostico dos nos soltos e travamentos declarados pelo projetista."""
import numpy as np
import pytest

import calcular
from calcmetal import ErroAnalise
from calcmetal.analise import Analise
from calcmetal.arquivo import de_dict


def _trelica(carga_lateral=False, travar=None, apoio_y=True):
    """Trelica plana em X-Z com um no fora do plano (y != 0), para o modelo nao ser tratado como plano."""
    nos = [dict(id=1, x=0, y=0, z=0, apoio='articulado'), dict(id=2, x=1, y=0, z=0), dict(id=3, x=2, y=0, z=0, apoio='articulado'),
           dict(id=4, x=1, y=0, z=1), dict(id=5, x=0, y=3, z=0, apoio='engaste'), dict(id=6, x=0, y=3, z=1)]
    for n in nos:
        if travar and n['id'] in travar:
            n['travamento'] = travar[n['id']]
    r = dict(lib_i='rotula', lib_f='rotula')
    barras = [dict(id=i + 1, ni=a, nf=b, secao='U 100 x 50 x 2', **r) for i, (a, b) in
              enumerate([(1, 2), (2, 3), (1, 4), (4, 3), (2, 4)])]
    barras.append(dict(id=6, ni=5, nf=6, secao='U 100 x 50 x 2'))
    c = [dict(caso='SC', no=4, Fz=-10)]
    if carga_lateral:
        c.append(dict(caso='VENTO', no=4, Fy=1))
    acoes = {'SC': dict(natureza='variavel', categoria='cobertura'), 'VENTO': dict(natureza='variavel', categoria='vento')}
    return dict(nos=nos, barras=barras, cargas_nodais=c, acoes=acoes, material_padrao='ZAR-250', gerar_combinacoes=True,
                analise=dict(segunda_ordem=False))


def _mecanismo(d):
    with pytest.raises(ErroAnalise) as ex:
        Analise(de_dict(d))
    return ex.value.mecanismo, str(ex.value)


def test_erro_lista_nos_soltos_e_direcao():
    mec, txt = _mecanismo(_trelica())
    assert mec['n'] == 2 and not mec['carregado'] and mec['casos'] == []
    assert mec['direcoes'] == [{'eixo': 'Y', 'nos': [2, 4], 'sugestao': [2, 4]}]
    assert 'Direcao Y' in txt and '2, 4' in txt and 'GRAVE' not in txt


def test_carga_que_empurra_o_mecanismo_e_grave():
    mec, txt = _mecanismo(_trelica(carga_lateral=True))
    assert mec['carregado'] and mec['casos'][0]['caso'] == 'VENTO' and mec['casos'][0]['parcela'] == pytest.approx(1)
    assert 'GRAVE' in txt and 'VENTO' in txt and 'SC' not in txt.split('GRAVE')[1].split('\n')[0]


def test_travamento_parcial_continua_recusado():
    mec, _ = _mecanismo(_trelica(travar={2: [0, 1, 0]}))
    assert mec['direcoes'] == [{'eixo': 'Y', 'nos': [4], 'sugestao': [4]}]


def test_travamento_declarado_resolve_e_aparece_como_hipotese():
    d = _trelica(carga_lateral=True, travar={2: [0, 1, 0], 4: [0, 1, 0]})
    an = Analise(de_dict(d))
    # o travamento recebe a carga lateral e nao altera a trelica no plano: N das diagonais = P / (2 sen 45)
    r = an.caso('VENTO')
    assert r.reacoes[4][1] == pytest.approx(-1)
    assert np.abs(an.caso('SC').esforcos(3)['N']).max() == pytest.approx(10 / (2 * np.sin(np.pi / 4)), rel=1e-6)
    aviso = [a for a in an.avisos if 'HIPOTESE DO PROJETISTA' in a]
    assert len(aviso) == 1 and 'Y: nos 2, 4' in aviso[0]
    assert 'HIPOTESE DO PROJETISTA' in calcular.executar(de_dict(d))['texto']


def test_travamento_nao_vira_apoio():
    m = de_dict(_trelica(travar={4: [0, 1, 0]}))
    assert not any(m.nos[4].apoio)                       # fundacoes e bases usam so o apoio
    assert m.nos[4].restricoes == (False, True, False, False, False, False)


def test_executar_devolve_o_diagnostico():
    r = calcular.executar(de_dict(_trelica()))
    assert r['mecanismo']['direcoes'][0]['nos'] == [2, 4] and 'hipostatica' in r['erro']


def test_mecanismo_de_giro_aponta_rotulas_sem_sugerir_trava():
    """Barra que so gira: a translacao do modo e minuscula; travar deslocamento distorceria os esforcos."""
    an = Analise(de_dict(_trelica(travar={2: [0, 1, 0], 4: [0, 1, 0]})))
    transl = np.array([g % 6 < 3 for g in an.livres])
    modo = np.zeros((len(an.livres), 1))
    modo[np.where(~transl)[0][0]] = 1.0
    modo[np.where(transl)[0][0]] = 1e-5
    with pytest.raises(ErroAnalise) as ex:
        an._diagnosticar(modo, transl)
    mec = ex.value.mecanismo
    assert mec['direcoes'] == [] and mec['nos_giro'] == [1] and 'rotulas' in str(ex.value)
