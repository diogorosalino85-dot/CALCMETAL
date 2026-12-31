"""Barra auxiliar: transmite esforco na analise, mas nao e peca (sem peso, verificacao nem lista de material)."""
import copy
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import calcular
from calcmetal.arquivo import de_dict

MODELO = {
    'materiais': {'Rigido': {'E': 200e6, 'G': 77e6, 'gamma': 0, 'fy': 250e3, 'fu': 400e3}},
    'secoes': {'LIGACAO': {'A': 1e-2, 'Iy': 1e-4, 'Iz': 1e-4, 'J': 1e-4}},
    'nos': [{'id': 1, 'x': 0, 'y': 0, 'z': 0, 'apoio': 'engaste'}, {'id': 2, 'x': 3, 'y': 0, 'z': 0},
            {'id': 3, 'x': 3, 'y': 0, 'z': 0.2}],
    'barras': [{'id': 1, 'ni': 1, 'nf': 2, 'secao': 'Ue 200x75x25x3'},
               {'id': 2, 'ni': 2, 'nf': 3, 'secao': 'LIGACAO', 'material': 'Rigido', 'auxiliar': True}],
    'cargas_nodais': [{'caso': 'SC', 'no': 3, 'Fz': -1.0}],
    'acoes': {'SC': {'natureza': 'variavel', 'categoria': 'uso_comercial'}},
}


def calcula(auxiliar=True):
    d = copy.deepcopy(MODELO)
    d['barras'][1]['auxiliar'] = auxiliar
    m = de_dict(d)
    return m, calcular.executar(m)


def test_auxiliar_fica_fora_do_dimensionamento_e_do_peso():
    m, r = calcula()
    assert set(r['dim']) == {1} and [e['barras'] for e in r['elementos']] == [[1]]
    s = m.secoes['Ue 200x75x25x3']
    assert abs(r['peso_total'] - 3 * calcular.massa_linear(s)) < 1e-6
    assert set(calcula(False)[1]['dim']) == {1, 2}


def test_auxiliar_continua_transmitindo_a_carga():
    _, a = calcula()
    _, b = calcula(False)
    assert a['ev']['barras'][1]['My'] == b['ev']['barras'][1]['My']
    assert max(abs(a['ev']['barras'][1]['My'][0]), abs(a['ev']['barras'][1]['My'][2])) > 3


def test_malha_fina_nao_fica_na_memoria():
    _, r = calcula()
    an = r['an']
    res = an.resultado(r['elu'][0])
    e = res.esforcos(1, 21)
    assert len(e['x']) == 21 and not any(k[0] == 'e' and k[2] == 801 for k in res._cache)


def test_caso_sem_combinacao_aparece_no_que_falta():
    from calcmetal import falta
    d = copy.deepcopy(MODELO)
    titulos = lambda d: [i['titulo'] for i in falta.listar(calcular.executar(de_dict(copy.deepcopy(d))))]
    assert 'Carga fora do cálculo' not in titulos(d)
    d.update(gerar_combinacoes=False, combinacoes={'C1': {'PP': 1.25, '_tipo': 'ELU'}})
    assert 'Carga fora do cálculo' in titulos(d)
