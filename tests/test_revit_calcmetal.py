"""Testes do conversor Revit -> CalcMetal (ferramentas/revit_calcmetal.py), sem Revit."""
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'ferramentas'))
import revit_calcmetal as RC
from calcmetal import arquivo, secoes as S
from calcmetal.analise import Analise


def _trelica(dy=0.0):
    """Trelica plana simples (mm): banzo inferior inteiro, superior inteiro, 2 diagonais em par de L."""
    L, H = 4000.0, 600.0
    U = {'familia': 'U', 'dims': [75, 40, 2], 'nome': 'U 75 x 40 x 2'}
    Lp = {'familia': 'L', 'dims': [30, 2], 'nome': 'L 30 x 2'}
    sl_u = {'y': [-37.5, 37.5], 'z': [-20, 20], 'cy': 0.0, 'cz': -8.5}
    pecas = [
        {'id': 1, 'tipo': 'viga', 'p1': [0, dy, 0], 'p2': [L, dy, 0], 'perfil': U, 'secao_local': sl_u},
        {'id': 2, 'tipo': 'viga', 'p1': [0, dy, H], 'p2': [L, dy, H], 'perfil': U, 'secao_local': sl_u},
    ]
    nid = 3
    for a, b in (([0, dy, H], [L / 2, dy, 0]), ([L / 2, dy, 0], [L, dy, H]), ([L / 2, dy, 0], [L / 2, dy, H]),
                 ([0, dy, 0], [0, dy, H]), ([L, dy, 0], [L, dy, H])):
        for s in (1, -1):        # 2 cantoneiras de frente: cantos para fora, larguras 5,5..35,5
            sl = {'y': sorted([s * 5.5, s * 35.5]), 'z': [-15, 15], 'cy': s * 27.6, 'cz': -7.1}
            pecas.append({'id': nid, 'tipo': 'contraventamento', 'p1': a, 'p2': b, 'perfil': Lp, 'secao_local': sl})
            nid += 1
    apoios = [{'id': 90, 'x': [-100, 100], 'y': [dy - 75, dy + 75], 'ztopo': -20.0},
              {'id': 91, 'x': [L - 100, L + 100], 'y': [dy - 75, dy + 75], 'ztopo': -20.0}]
    return pecas, apoios


def test_nomes_de_perfil():
    assert RC.nome_perfil({'familia': 'U', 'dims': [75, 40, 2]}) == 'U 75x40x2'
    assert RC.nome_perfil({'familia': 'Ue', 'dims': [75, 40, 12, 2]}) == 'Ue 75x40x12x2'
    assert RC.nome_perfil({'familia': 'L', 'dims': [30, 2]}) == 'L 30x2'
    assert RC.nome_perfil({'familia': None, 'nome': 'W200X26.6'}) == 'W 200 X 26.6'
    for n in ('U 75x40x2', 'Ue 75x40x12x2', 'L 30x2', '2LF 30x30x2 e11'):
        S.por_nome(n)


def test_trelica_nos_partir_e_pares():
    pecas, apoios = _trelica()
    m = RC.converter(pecas, apoios)
    assert len(m['nos']) == 6                       # 3 no banzo inferior, 3 no superior
    # banzo inferior partido no no do meio; superior partido no topo do montante
    assert len(m['barras']) == 2 + 2 + 5
    pares = [b for b in m['barras'] if b['secao'].startswith('2L')]
    assert len(pares) == 5 and all(b['secao'] == '2LF 30x30x2 e11' for b in pares)
    assert all(b.get('lib_i') == 'rotula' and b.get('lib_f') == 'rotula' for b in pares)
    assert all(b['flambagem'] == {'Kz': 1.0, 'Kt': 1.0} for b in pares)
    banzos = [b for b in m['barras'] if b['secao'] == 'U 75x40x2']
    assert all(b.get('beta') == 90.0 for b in banzos)   # alma na horizontal
    ap = [n for n in m['nos'] if 'apoio' in n]
    assert len(ap) == 2 and ap[0]['apoio'] == 'articulado' and ap[1]['apoio'] == [0, 1, 1, 0, 0, 0]


def test_modelo_exportado_calcula():
    pecas, apoios = _trelica()
    m = RC.converter(pecas, apoios)
    m['acoes'] = {'SC': {'natureza': 'variavel', 'categoria': 'cobertura'}}
    m['cargas_nodais'] = [{'caso': 'SC', 'no': [n['id'] for n in m['nos'] if n['z'] > 0.5 and 1.5 < n['x'] < 2.5][0], 'Fz': -5.0}]
    mod = arquivo.de_dict(m)
    an = Analise(mod)
    r = an.combinacao(sorted(mod.combinacoes)[0])
    reac = sum(v[2] for v in r.reacoes.values())
    assert reac > 0


def test_travamento_por_terca():
    pecas, apoios = _trelica()
    tercas = [{'id': 99, 'p1': [L, -3000, 600 + 60], 'p2': [L, 3000, 600 + 60]} for L in (2000.0,)]
    m = RC.converter(pecas, apoios, tercas)
    trav = [n for n in m['nos'] if n.get('travado')]
    assert len(trav) == 1 and abs(trav[0]['x'] - 2.0) < 1e-6 and trav[0]['z'] > 0.5


def test_grupo_sem_apoio_avisa():
    pecas, apoios = _trelica()
    pecas.append({'id': 50, 'tipo': 'viga', 'p1': [0, 5000, 0], 'p2': [1000, 5000, 0],
                  'perfil': {'familia': 'U', 'dims': [75, 40, 2]}, 'secao_local': None})
    m = RC.converter(pecas, apoios)
    assert any('sem apoio' in a for a in m['avisos_importacao'])
