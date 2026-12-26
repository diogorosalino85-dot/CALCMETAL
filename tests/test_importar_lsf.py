"""Importador .lsf: carga trapezoidal (q2), molas kgf->kN e aviso dos codigos 7/8 em barra inclinada."""
import os
import sys

import pytest

RAIZ = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, os.path.join(RAIZ, 'ferramentas'))
sys.path.insert(0, os.path.join(RAIZ, '..'))
importar_lsf = pytest.importorskip('importar_lsf')

KGF = 9.80665e-3


def _bloco(nome, itens):
    filhos = []
    for v in itens:
        filhos.append({'ent': 'Entidade', 'valores': []})
        filhos.append({'ent': nome, 'valores': v})
    return {'filhos': filhos, 'valores': []}


def _no(x, y, z, rest):
    return [0, x, y, z, 0] + rest


def _fake(cargas):
    fixo = [1, 0] * 6
    mola = [0, 1000.0, 1, 0, 1, 0, 1, 0, 1, 0, 0, 50.0]   # ux mola 1000 kgf/m, rz mola 50 kgf.m/rad
    livre = [0, 0] * 6
    return {
        'LSF2Pontos': _bloco('Ponto', [_no(0, 0, 0, fixo), _no(4, 0, 0, mola), _no(8, 0, 2, livre)]),
        'LSF2Linhas': _bloco('Linha', [[0, 0, 1, 0, 1], [0, 1, 2, 0, 1]]),
        'Dados': {'valores': [256]},
        'LSF2Estados': {'valores': ['SC', 'PP']},
        'LSF2PesoProprio': {'valores': ['PP']},
        'LSF2Combinacoes': {'valores': [0, 0, 0, 2]},
        'LSF2Dimensionamento': {'valores': [0, 0, 0]},
        'Distribuida': _bloco('CDistribuida', cargas),
    }


def _importar(monkeypatch, cargas):
    monkeypatch.setattr(importar_lsf, 'parse', lambda caminho: _fake(cargas))
    return importar_lsf.importar('x.lsf')


def test_trapezoidal_vira_q_e_qf(monkeypatch):
    d, _ = _importar(monkeypatch, [[0, 0, 0, 0, 0, -100.0, -300.0, 7]])
    c = d['cargas_barras'][0]
    assert c['q'] == [0, 0, round(-100 * KGF, 6)]
    assert c['qf'] == [0, 0, round(-300 * KGF, 6)]


def test_uniforme_sem_qf(monkeypatch):
    d, _ = _importar(monkeypatch, [[0, 0, 0, 0, 0, -100.0, 0, 8], [0, 0, 0, 0, 0, -50.0, -50.0, 8]])
    assert all('qf' not in c for c in d['cargas_barras'])


def test_molas_convertidas_para_kn(monkeypatch):
    d, avisos = _importar(monkeypatch, [])
    molas = d['nos'][1]['molas']
    assert molas[0] == pytest.approx(1000 * KGF)
    assert molas[5] == pytest.approx(50 * KGF)
    assert molas[1:5] == [0.0] * 4
    assert any('kN/m' in a for a in avisos)


def test_aviso_codigo_7_8_so_em_barra_inclinada(monkeypatch):
    _, avisos = _importar(monkeypatch, [[0, 0, 0, 0, 0, -100.0, 0, 7]])     # barra 1 horizontal
    assert not any('inclinada' in a for a in avisos)
    d, avisos = _importar(monkeypatch, [[0, 1, 0, 0, 0, -100.0, 0, 7]])     # barra 2 inclinada
    assert any('inclinadas 2:' in a for a in avisos)
    assert len(d['cargas_barras']) == 1                                      # importa mesmo assim


def test_codigo_8_confirmado_sem_aviso_em_barra_inclinada(monkeypatch):
    # TELHADO.lsf: peso proprio (codigo 8) com a mesma intensidade em barra horizontal, inclinada e
    # vertical -> comprimento real, como o CalcMetal
    d, avisos = _importar(monkeypatch, [[0, 1, 0, 0, 0, -100.0, 0, 8]])
    assert not any('inclinada' in a for a in avisos)
    assert d['cargas_barras'][0]['q'][2] < 0


def test_avisos_agrupados(monkeypatch):
    # duas cargas na mesma barra inclinada: um aviso so; molas: um aviso so
    _, avisos = _importar(monkeypatch, [[0, 1, 0, 0, 0, -100.0, 0, 7], [0, 1, 0, 0, 0, -50.0, 0, 7]])
    assert sum('inclinadas' in a for a in avisos) == 1
    assert sum('Molas' in a for a in avisos) == 1
    assert any('nos 2' in a for a in avisos if 'Molas' in a)


def test_aviso_contagem_perfis_diferente(monkeypatch):
    fake = _fake([])
    fake['LSF2Dimensionamento'] = {'valores': [0, 0, 0, 'Ue 100x50x17x2']}   # 1 perfil, 2 barras
    monkeypatch.setattr(importar_lsf, 'parse', lambda caminho: fake)
    _, avisos = importar_lsf.importar('x.lsf')
    assert any('1 perfis para 2 barras' in a for a in avisos)
    _, avisos = _importar(monkeypatch, [])                                   # sem perfis: sem aviso
    assert not any('perfis para' in a for a in avisos)


def _linha(ni, nf, tipo=4, lib=0):
    v = [0] * 20
    v[1], v[2], v[4], v[13] = ni, nf, tipo, lib
    return v


def test_rotacao_e_liberacoes_importadas(monkeypatch):
    fake = _fake([])
    fake['LSF2Linhas'] = _bloco('Linha', [_linha(0, 1, lib=3120), _linha(1, 2, lib=16)])
    perfil = lambda ang: ['Ue 100x50x17x2', ang] + [0.0] * 12
    fake['LSF2Dimensionamento'] = {'valores': [0, 0, 2] + perfil(450.0) + perfil(0.0)}
    monkeypatch.setattr(importar_lsf, 'parse', lambda caminho: fake)
    d, avisos = importar_lsf.importar('x.lsf')
    b1, b2 = d['barras']
    assert b1['beta'] == 90 and 'beta' not in b2
    assert b1['lib_i'] == b1['lib_f'] == [0, 0, 0, 0, 1, 1]
    assert b2['lib_i'] == [0, 0, 0, 0, 1, 0] and 'lib_f' not in b2
    assert not any('Rotacao' in a or 'Liberacoes' in a for a in avisos)


def test_cargas_horizontais_codigos_5_e_6(monkeypatch):
    d, avisos = _importar(monkeypatch, [[0, 0, 0, 0, 0, -100.0, -300.0, 5], [0, 1, 0, 0, 0, 50.0, 0, 6]])
    cx, cy = d['cargas_barras']
    assert cx['q'] == [round(-100 * KGF, 6), 0, 0] and cx['qf'] == [round(-300 * KGF, 6), 0, 0]
    assert cy['q'] == [0, round(50 * KGF, 6), 0]
    assert any('codigo 6' in a for a in avisos)


def test_codigo_desconhecido_continua_avisando(monkeypatch):
    d, avisos = _importar(monkeypatch, [[0, 0, 0, 0, 0, -100.0, 0, 3]])
    assert not d['cargas_barras'] and any('desconhecido' in a for a in avisos)
