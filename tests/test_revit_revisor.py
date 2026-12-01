"""Decisoes do Revisor no exportador Revit (Q-01 a Q-04), sem Revit."""
import copy
import math
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'ferramentas'))
import revit_calcmetal as RC
from test_revit_calcmetal import _trelica


def _avisos(m, txt):
    return [a for a in m['avisos_importacao'] if txt in a]


def test_q01_dimensao_ausente_cai_para_nome_do_tipo():
    assert RC.nome_perfil({'familia': 'U', 'dims': [75, None, 2], 'nome': 'U 75x40x2'}) == 'U 75x40x2'
    pecas, apoios = _trelica()
    pecas[0]['perfil'] = {'familia': 'U', 'dims': [75, None, 2], 'nome': 'U 75x40x2'}
    m = RC.converter(pecas, apoios)                       # nao quebra
    assert _avisos(m, 'sem parametro de dimensao') and '1' in _avisos(m, 'sem parametro')[0]


def test_q01_perfil_fora_do_catalogo_avisa_com_id():
    pecas, apoios = _trelica()
    pecas[1]['perfil'] = {'familia': None, 'dims': [], 'nome': 'PERFIL INVENTADO'}
    m = RC.converter(pecas, apoios)
    av = _avisos(m, 'fora do catalogo')
    assert len(av) == 1 and 'PERFIL INVENTADO' in av[0] and 'Revit 2' in av[0]
    assert not _avisos(RC.converter(*_trelica()), 'fora do catalogo')


def test_q02_apoio_pela_barra_mais_horizontal_e_aviso_girado():
    pecas, apoios = _trelica()
    m = RC.converter(pecas, apoios)
    ap = [n for n in m['nos'] if isinstance(n.get('apoio'), list)]
    assert ap[0]['apoio'] == [0, 1, 1, 0, 0, 0]           # banzo em X, mesmo com montante/diagonal no no
    assert not _avisos(m, 'apoio deslizante')
    # trelica girada 45 graus na planta
    c, s = math.cos(math.radians(45)), math.sin(math.radians(45))
    rot = lambda p: [p[0] * c - p[1] * s, p[0] * s + p[1] * c, p[2]]
    g = copy.deepcopy(pecas)
    for p in g:
        p['p1'], p['p2'] = rot(p['p1']), rot(p['p2'])
    ap2 = []
    for a in apoios:
        cx, cy = rot([(a['x'][0] + a['x'][1]) / 2, 0, 0])[:2]
        ap2.append({'id': a['id'], 'x': [cx - 100, cx + 100], 'y': [cy - 100, cy + 100], 'ztopo': a['ztopo']})
    m = RC.converter(g, ap2)
    assert _avisos(m, 'apoio deslizante') and '45 graus' in _avisos(m, 'apoio deslizante')[0]


def test_q03_terca_fora_de_no_nao_trava_e_avisa():
    pecas, apoios = _trelica()
    terca = [{'id': 98, 'p1': [1000.0, -3000, 660], 'p2': [1000.0, 3000, 660]}]   # meio do trecho 0-2000
    m = RC.converter(pecas, apoios, terca)
    assert not [n for n in m['nos'] if n.get('travado')]
    assert _avisos(m, 'fora de no') and '98' in _avisos(m, 'fora de no')[0]


def test_q04_par_so_com_dims_iguais():
    pecas, apoios = _trelica()
    k = [i for i, p in enumerate(pecas) if p['id'] == 4][0]          # 2a cantoneira da 1a diagonal
    pecas[k]['perfil'] = {'familia': 'L', 'dims': [40, 3], 'nome': 'L 40 x 3'}
    m = RC.converter(pecas, apoios)
    pares = [b for b in m['barras'] if b['secao'].startswith('2L')]
    assert len(pares) == 4
    av = _avisos(m, 'sobrepostas')
    assert len(av) == 1 and '3' in av[0] and '4' in av[0]
