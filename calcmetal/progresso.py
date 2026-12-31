"""
Andamento do calculo em curso, lido pela interface (/api/progresso), e tempo gasto em cada etapa.
Um calculo por vez: o ultimo a comecar manda. Quem chama fora da interface (testes, MCP, linha de comando) nao precisa ligar nada.
"""
from __future__ import annotations
import time

_E = {'ativo': False, 'etapa': '', 'feito': 0, 'total': 0, 't0': 0.0, 'te': 0.0, 'tempos': {}}


def iniciar():
    agora = time.perf_counter()
    _E.update(ativo=True, etapa='', feito=0, total=0, t0=agora, te=agora, tempos={})


def _fechar_etapa():
    agora = time.perf_counter()
    if _E['etapa']:
        _E['tempos'][_E['etapa']] = _E['tempos'].get(_E['etapa'], 0.0) + agora - _E['te']
    _E['te'] = agora


def etapa(nome, total=0):
    _fechar_etapa()
    _E.update(etapa=nome, feito=0, total=total)


def passo():
    _E['feito'] += 1


def terminar():
    """Fecha a ultima etapa e devolve {etapa: segundos}."""
    _fechar_etapa()
    _E.update(ativo=False, etapa='')
    return {k: round(v, 2) for k, v in _E['tempos'].items()}


def estado():
    return {'ativo': _E['ativo'], 'etapa': _E['etapa'], 'feito': _E['feito'], 'total': _E['total'],
            'segundos': round(time.perf_counter() - _E['t0'], 1) if _E['ativo'] else 0.0}
