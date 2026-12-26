"""Barra 'so tracao' (tirante): so as verificacoes que cabem, e B2 com o mesmo conjunto de tirantes ativos."""
import math

import pytest

import calcular
from calcmetal.arquivo import de_dict


T1, T2 = 101, 102


def _portico(tirante=True, **extra):
    """Portico 10 x 5 m com vento e X de barras redondas de 50,8 mm (modelo de uso real)."""
    ca, ue = 'CA 250 x 85 x 25 x 2', 'Ue 300 x 85 x 25 x 2.65'
    pil, vig = {'Lz': 2.5, 'Lt': 2.5, 'Lb': 2.5}, {'Lz': 1.25, 'Lt': 1.25, 'Lb': 1.25}
    tir = {'secao': 'RED 50.8', 'material': 'ZAR-250', **({'so_tracao': True} if tirante else {}), **extra}
    return {
        'peso_proprio': 'PP', 'material_padrao': 'ZAR-250',
        'nos': [{'id': 1, 'x': 0, 'y': 0, 'z': 0, 'apoio': 'engaste'}, {'id': 2, 'x': 10, 'y': 0, 'z': 0, 'apoio': 'engaste'},
                {'id': 3, 'x': 0, 'y': 0, 'z': 5}, {'id': 4, 'x': 5, 'y': 0, 'z': 5.5}, {'id': 5, 'x': 10, 'y': 0, 'z': 5}],
        'barras': [{'id': 1, 'ni': 1, 'nf': 3, 'secao': ca, 'funcao': 'pilar', 'flambagem': pil},
                   {'id': 2, 'ni': 2, 'nf': 5, 'secao': ca, 'funcao': 'pilar', 'flambagem': pil},
                   {'id': 3, 'ni': 3, 'nf': 4, 'secao': ue, 'funcao': 'viga', 'flambagem': vig},
                   {'id': 4, 'ni': 4, 'nf': 5, 'secao': ue, 'funcao': 'viga', 'flambagem': vig},
                   {'id': T1, 'ni': 3, 'nf': 2, **tir}, {'id': T2, 'ni': 5, 'nf': 1, **tir}],
        'cargas_barras': [{'caso': 'TELHA', 'barra': [3, 4], 'q': [0, 0, -0.6]}, {'caso': 'SC', 'barra': [3, 4], 'q': [0, 0, -1.25]}],
        'acoes': {'PP': {'natureza': 'permanente', 'categoria': 'metalica'},
                  'TELHA': {'natureza': 'permanente', 'categoria': 'industrializados'},
                  'SC': {'natureza': 'variavel', 'categoria': 'cobertura'}},
        'vento': {'V0': 35, 'S1': 1, 'categoria': 'IV', 'classe': 'auto', 'grupo_S3': 2, 'a': 30, 'b': 10, 'h': 5,
                  'largura_influencia': 5, 'zona': 'intermediaria', 'cpi': [0.2, -0.3],
                  'barras': {'parede_esq': [1], 'parede_dir': [2], 'telhado_esq': [3], 'telhado_dir': [4]}},
        'gerar_combinacoes': True,
    }


def _calc(d):
    m = de_dict(d)
    r = calcular.executar(m, 't')
    assert not r.get('erro'), r.get('erro')
    return m, r


def test_tirante_so_verifica_tracao():
    m, r = _calc(_portico())
    for bid in (T1, T2):
        d = r['dim'][bid]
        assert set(d['por_verif']) == {'tracao'} and d['els'] is None and d['funcao'] == 'tirante'
        nmax = max(float(max(r['an'].resultado(c).esforcos(bid, 21)['N'])) for c in r['elu'])
        A = math.pi * 0.0508 ** 2 / 4
        assert d['razao'] == pytest.approx(nmax / (A * 250e3 / 1.10), rel=1e-3)
        assert d['tirante']['L_r'] > 300 and not d['tirante']['carregado']
    assert 'TIRANTE (so tracao)' in r['texto']


def test_barra_comum_mantem_todas_as_verificacoes():
    _, r = _calc(_portico(tirante=False))
    d = r['dim'][T1]
    assert 'tirante' not in d and d['els'] is not None
    assert any(k.startswith('flexao') for k in d['por_verif']) and any(k.startswith('compressao') for k in d['por_verif'])


def test_tirante_com_carga_aplicada_mantem_flexao():
    d = _portico()
    d.setdefault('cargas_barras', []).append({'caso': 'SC', 'barra': T1, 'q': [0, 0, -0.5]})
    _, r = _calc(d)
    pv = r['dim'][T1]['por_verif']
    assert any(k.startswith('flexao') for k in pv) and any(k.startswith('N+M') for k in pv) and r['dim'][T1]['els']
    assert not any(k.startswith(('compressao', 'esbeltez')) for k in pv)
    assert set(r['dim'][T2]['por_verif']) == {'tracao'}


def test_limite_de_flecha_informado_vale_no_tirante():
    _, r = _calc(_portico(limite_flecha=100))
    assert r['dim'][T1]['els']['L_lim'] == 100


def test_b2_nao_explode_com_tirante_desligado():
    """1a e 2a ordem com os mesmos tirantes: antes B2 = 4,8 e 'grande deslocabilidade' num portico contraventado."""
    _, r = _calc(_portico())
    an = r['an']
    assert any(an.inativas.values())                 # algum tirante comprimido foi desligado e registrado
    assert 0.9 < an.info2['B2max'] < 1.1 and an.info2['reducao'] == 1.0
    assert not any('GRANDE' in a for a in an.avisos)
    assert 'DESLIGADOS POR COMPRESSAO' in r['texto']
