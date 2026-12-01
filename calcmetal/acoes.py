"""
Acoes e combinacoes - NBR 8681:2003 / NBR 8800:2024 (Tabelas 1 e 2), combinacoes normais.

Cada caso de carga recebe uma classificacao:
  {"natureza": "permanente", "categoria": "metalica"}            -> gama_g (desfav, fav)
  {"natureza": "variavel",   "categoria": "cobertura", "grupo": "SC"}  -> gama_q e psi0, psi1, psi2
Casos variaveis do mesmo "grupo" sao mutuamente exclusivos (ex.: ventos em direcoes diferentes).

ELU  (ultimas normais):   Fd = sum(gg*G) + gq1*Q1 + sum(gqj*psi0j*Qj)
ELS raras:                Fd = sum(G) + Q1 + sum(psi1j*Qj)
ELS frequentes:           Fd = sum(G) + psi1*Q1 + sum(psi2j*Qj)
ELS quase permanentes:    Fd = sum(G) + sum(psi2j*Qj)
"""
from __future__ import annotations
import itertools
from typing import Dict, List

# NBR 8800:2024 Tabela 1 (= NBR 8681), combinacoes NORMAIS. (desfavoravel, favoravel)
# Conferido com a imagem da Tabela 1 em 2026-11-17.
GAMA_G = {
    'metalica': (1.25, 1.0),                  # peso proprio de estruturas de aco e de equipamentos (nota f)
    'pre_moldada': (1.30, 1.0),               # estruturas pre-moldadas, de madeira e elementos construtivos
    'industrializados': (1.30, 1.0),          #   industrializados (mesma coluna da Tabela 1)
    'moldada_local': (1.35, 1.0),             # estruturas moldadas in loco e empuxos permanentes
    'industrializados_adicoes': (1.40, 1.0),  # elementos construtivos industrializados com adicoes in loco
    'geral': (1.50, 1.0),                     # elementos construtivos em geral
    'agrupadas': (1.35, 1.0),                 # permanentes diretas agrupadas (nota b)
    'indireta': (1.20, 0.0),                  # recalques, retracao
}
# variaveis: temperatura atmosferica 1,20 | temperatura gerada por equipamentos 1,50 | vento 1,40 |
# truncadas 1,20 | demais 1,50 | agrupadas 1,50
GAMA_Q = {'vento': 1.4, 'temperatura': 1.2, 'temperatura_equipamentos': 1.5, 'truncada': 1.2}
PSI = {      # (psi0, psi1, psi2)
    'uso_residencial': (0.5, 0.4, 0.3),       # sem predominancia de equipamentos/pessoas
    'uso_comercial': (0.7, 0.6, 0.4),         # escritorios, lojas, concentracao de pessoas
    'deposito': (0.8, 0.7, 0.6),              # bibliotecas, arquivos, oficinas, garagens
    'cobertura': (0.8, 0.7, 0.6),             # sobrecargas em coberturas
    'vento': (0.6, 0.3, 0.0),
    'temperatura': (0.6, 0.5, 0.3),
    'temperatura_equipamentos': (0.6, 0.5, 0.3),
    'truncada': (0.8, 0.7, 0.6),              # psi conforme a acao de origem: CONFIRA e informe "psi" se preciso
    'passarela': (0.6, 0.4, 0.3),
    'viga_rolamento': (1.0, 0.8, 0.5),
    'ponte_rolante_pilares': (0.7, 0.6, 0.4),
}


class ErroAcoes(Exception):
    pass


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _info(nome, d):
    nat = d.get('natureza', '').lower()
    cat = d.get('categoria', '').lower()
    if nat == 'permanente':
        if cat not in GAMA_G:
            raise ErroAcoes(f'Caso {nome}: categoria permanente "{cat}" invalida. Opcoes: {", ".join(GAMA_G)}')
        g = d.get('gama', GAMA_G[cat])
        if not (isinstance(g, (list, tuple)) and len(g) == 2 and all(_num(v) for v in g)):
            raise ErroAcoes(f'Caso {nome}: "gama" da permanente deve ser lista de 2 numeros '
                            f'[desfavoravel, favoravel], recebido {g!r}')
        return dict(nome=nome, perm=True, gd=g[0], gf=g[1])
    if nat == 'variavel':
        if cat not in PSI and 'psi' not in d:
            raise ErroAcoes(f'Caso {nome}: categoria variavel "{cat}" invalida. Opcoes: {", ".join(PSI)}')
        psi = d.get('psi', PSI.get(cat))
        gq = d.get('gama', GAMA_Q.get(cat, 1.5))
        if not _num(gq):
            raise ErroAcoes(f'Caso {nome}: "gama" da variavel deve ser um numero, recebido {gq!r}')
        if not (isinstance(psi, (list, tuple)) and len(psi) == 3
                and all(_num(v) and 0 <= v <= 1 for v in psi)):
            raise ErroAcoes(f'Caso {nome}: "psi" deve ser lista de 3 numeros entre 0 e 1 '
                            f'[psi0, psi1, psi2], recebido {psi!r}')
        return dict(nome=nome, perm=False, gq=gq, psi=tuple(psi), grupo=d.get('grupo', nome), cat=cat)
    raise ErroAcoes(f'Caso {nome}: natureza deve ser "permanente" ou "variavel"')


def _fmt(f):
    return ' + '.join(f'{v:g}*{k}' for k, v in f.items() if v)


def chave(f):
    """Identificador estavel de uma combinacao (independe do nome ELU01, ELU02... e da ordem)."""
    return ' + '.join(f'{float(v):g}*{k}' for k, v in sorted(f.items()) if not str(k).startswith('_') and v)


def gerar(casos: Dict[str, dict]) -> Dict[str, Dict]:
    """Retorna {nome_combinacao: {'tipo': 'ELU'|'ELS_rara'|..., 'fatores': {caso: fator}}}."""
    info = [_info(n, d) for n, d in casos.items()]
    G = [i for i in info if i['perm']]
    Q = [i for i in info if not i['perm']]
    grupos: Dict[str, List[dict]] = {}
    for q in Q:
        grupos.setdefault(q['grupo'], []).append(q)
    combos, vistos = [], set()

    def add(tipo, fat):
        fat = {k: round(v, 6) for k, v in fat.items() if abs(v) > 1e-12}
        chave = (tipo, tuple(sorted(fat.items())))
        if fat and chave not in vistos:
            vistos.add(chave); combos.append((tipo, fat))

    def secundarios(principal):
        outros = [g for nome, g in grupos.items() if nome != principal['grupo']]
        return [()] + list(itertools.product(*outros)) if outros else [()]

    # ---------------- ELU ----------------
    if not Q:
        add('ELU', {g['nome']: g['gd'] for g in G})
    for q1 in Q:
        for sec in secundarios(q1):
            f = {g['nome']: g['gd'] for g in G}
            f[q1['nome']] = q1['gq']
            for qj in sec:
                f[qj['nome']] = qj['gq'] * qj['psi'][0]
            add('ELU', f)
        if q1['cat'] == 'vento':
            f = {g['nome']: g['gf'] for g in G}             # permanentes favoraveis (succao)
            f[q1['nome']] = q1['gq']
            add('ELU', f)
    # ---------------- ELS ----------------
    base = {g['nome']: 1.0 for g in G}
    if not Q:
        add('ELS_rara', dict(base))
    for q1 in Q:
        for sec in secundarios(q1):
            f = dict(base); f[q1['nome']] = 1.0
            for qj in sec:
                f[qj['nome']] = qj['psi'][1]
            add('ELS_rara', f)
            f = dict(base); f[q1['nome']] = q1['psi'][1]
            for qj in sec:
                f[qj['nome']] = qj['psi'][2]
            add('ELS_freq', f)
    for sel in (itertools.product(*grupos.values()) if grupos else [()]):
        f = dict(base)
        for q in sel:
            f[q['nome']] = q['psi'][2]
        add('ELS_qp', f)

    out, cont = {}, {}
    for tipo, fat in combos:
        cont[tipo] = cont.get(tipo, 0) + 1
        out[f'{tipo}{cont[tipo]:02d}'] = {'tipo': tipo, 'fatores': fat, 'descricao': _fmt(fat)}
    return out
