"""
Dimensionamento automatico: troca o perfil de cada grupo de barras pelo mais leve da mesma familia
(Ue, U, L, W, ...) que atende ELU e ELS, refazendo a analise ate os perfis nao mudarem.

Grupos: barras com o mesmo perfil no modelo original (pratico para fabricacao) ou cada barra
isolada (por_barra=True). A troca usa a previa de verificar_barra(sec=...): mesmos esforcos e flechas
corrigidas pela inercia; por isso a analise e refeita e o laco repete ate convergir.
"""
from __future__ import annotations
from typing import Callable, Dict, Iterable, List, Optional

from . import secoes as S
from .analise import Analise
from .dimensionamento.verificar import verificar_barra, grau_nos, dimensionar


def analisar(m):
    """Analise com as mesmas opcoes do relatorio (2a ordem, imperfeicoes). Retorna (an, elu, els)."""
    an = Analise(m)
    elu = [c for c in m.combinacoes if m.tipo_combinacao.get(c, 'ELU') == 'ELU'] or m.casos
    els = [c for c in m.combinacoes if m.tipo_combinacao.get(c, '').startswith('ELS')]
    op = m.opcoes_analise
    if op.get('segunda_ordem', True):
        elu = an.preparar_segunda_ordem(elu, [c for c in els if c not in elu],
                                        op.get('imperfeicoes', True), op.get('reducao_rigidez', 'auto'))
    return an, elu, els


def razao_total(r) -> float:
    """Maior taxa ELU/ELS de um resultado de verificar_barra (erro = infinito)."""
    if r.get('erro'):
        return float('inf')
    e = r.get('els')
    return max(r['razao'], e['razao'] if e else 0.0)


def familia(nome: str) -> str:
    return nome.split()[0]


_SEC: Dict[str, object] = {}


def _sec(nome):
    if nome not in _SEC:
        _SEC[nome] = S.por_nome(nome)
    return _SEC[nome]


def candidatos_da_familia(nome: str, lista: Iterable[str], sec0=None) -> List[str]:
    """Perfis do mesmo tipo de secao (Ue, U, L, W...), do mais leve ao mais pesado."""
    tipo = (sec0 or _sec(nome)).tipo
    lista = list(lista)
    if tipo == 'CA':          # caixa de 2 Ue: mesma serie de dimensoes dos Ue
        lista += ['CA ' + n.split(' ', 1)[1] for n in lista if familia(n) in ('Ue', 'UENR') and ' ' in n]
    lista.append(nome)        # o perfil atual sempre concorre (nunca termina pior por falta de opcao)
    out, vistos = [], set()
    for n in lista:
        if n in vistos:
            continue
        vistos.add(n)
        try:
            s = _sec(n)
        except Exception:          # nome que o construtor nao reconhece: ignora
            continue
        if s.tipo == tipo:
            out.append((s.peso, n))
    return [n for _, n in sorted(out)]


def _prefiltro(an, elu, ids, s, mat):
    """Condicao necessaria barata: com a resistencia maxima (escoamento da secao bruta, 1,7 para o fator
    de forma dos laminados) a interacao N+M ja passa de 1 -> nem verifica."""
    import numpy as np
    from .dimensionamento.comum import norma_da_secao
    if not (s.Wy and s.Wz):
        return True
    fyd = mat.fy / 1.1
    k = 1.0 if norma_da_secao(s) == 'NBR 14762' else 1.7
    for i in ids:
        for c in elu:
            e = an.resultado(c).esforcos(i, 21)
            v = np.abs(e['N']) / (s.A * fyd) + np.abs(e['My']) / (k * s.Wy * fyd) + np.abs(e['Mz']) / (k * s.Wz * fyd)
            if float(v.max()) > 1.0:
                return False
    return True


def otimizar(m, lista: Iterable[str], limite: float = 1.0, por_barra: bool = False,
             barras: Optional[Iterable[int]] = None, max_iter: int = 5,
             progresso: Optional[Callable[[str], None]] = None) -> dict:
    """Altera m (perfis das barras) e retorna o resumo:
    {'trocas': [{'grupo', 'barras', 'de', 'para', 'razao'}], 'sem_solucao': [...], 'iteracoes': n,
     'convergiu': bool, 'peso_antes', 'peso_depois'}."""
    _SEC.clear()                 # perfis do usuario podem ter sido editados (Revisor otimizacao Q-02)
    lista = list(lista)
    sel = set(barras) if barras is not None else set(m.barras)
    grupos: Dict[str, List[int]] = {}
    for bid, b in m.barras.items():
        if bid in sel:
            grupos.setdefault(str(bid) if por_barra else b.secao, []).append(bid)
    original = {bid: m.barras[bid].secao for bid in sel}
    cand = {g: candidatos_da_familia(m.barras[ids[0]].secao, lista, m.secoes[m.barras[ids[0]].secao])
            for g, ids in grupos.items()}
    peso = lambda: sum(m.secoes[b.secao].peso * _comprimento(m, b) for b in m.barras.values())
    peso_antes = peso()
    def aplicar(sel_por_grupo):
        for g, nome in sel_por_grupo.items():
            if nome not in m.secoes:
                m.secoes[nome] = _sec(nome)
            for i in grupos[g]:
                m.barras[i].secao = nome

    def razoes(dim):
        return {g: max(razao_total(dim[i]) for i in ids) for g, ids in grupos.items()}

    # situacao original (para nunca devolver algo pior que um modelo que ja passava)
    an, elu, els = analisar(m)
    dim0 = dimensionar(an, elu, els)
    rz0 = razoes(dim0)
    # Estrategia monotonica (converge): 1a rodada escolhe o mais leve que passa com os esforcos atuais;
    # nas seguintes so troca quem nao passa, sempre por um perfil MAIS PESADO que o atual.
    sem, it, mudou = {}, 0, True
    while mudou and it < max_iter:
        it += 1
        mudou = False
        if it > 1:
            an, elu, els = analisar(m)
        g_nos = grau_nos(m)
        dim = dimensionar(an, elu, els) if it > 1 else dim0
        rz = razoes(dim)
        for g, ids in grupos.items():
            atual = m.barras[ids[0]].secao
            if it > 1 and rz[g] <= limite:
                continue
            p_min = _sec(atual).peso if it > 1 else -1.0
            mat = m.materiais[m.barras[ids[0]].material]
            escolha = None
            for n in cand[g] or [atual]:
                s = _sec(n)
                if s.peso <= p_min or not _prefiltro(an, elu, ids, s, mat):
                    continue
                pior = max(razao_total(verificar_barra(an, m.barras[i], elu, els, sec=s, grau=g_nos)) for i in ids)
                if pior <= limite:
                    escolha = n
                    break
            if escolha is None:
                sem[g] = ids
                escolha = (cand[g] or [atual])[-1]       # o mais pesado da familia
            else:
                sem.pop(g, None)
            if escolha != atual:
                aplicar({g: escolha})
                mudou = True
                if progresso:
                    progresso(f'rodada {it}: {g} -> {escolha}')
    # verificacao final com a analise refeita
    an, elu, els = analisar(m)
    dim = dimensionar(an, elu, els)
    rz = razoes(dim)
    peso_novo = peso()
    mantido = False
    pesado = set(sem)                 # grupos que ficaram com o mais pesado da familia por falta de solucao
    if all(v <= limite for v in rz0.values()) and (peso_novo >= peso_antes or any(v > limite for v in rz.values())):
        # o original ja passava e o resultado nao e melhor: mantem o original
        aplicar({g: original[ids[0]] for g, ids in grupos.items()})
        dim, rz, mantido, pesado = dim0, rz0, True, set()
        peso_novo = peso()
    # sem_solucao sai so da taxa final (Revisor otimizacao Q-01): um grupo que recebeu o mais pesado
    # numa rodada e passou depois da analise refeita fica aprovado, marcado em 'mais_pesado_da_familia'
    trocas, sem = [], {}
    for g, ids in grupos.items():
        trocas.append(dict(grupo=g, barras=ids, de=original[ids[0]], para=m.barras[ids[0]].secao, razao=rz[g],
                           mais_pesado_da_familia=g in pesado and rz[g] <= limite))
        if rz[g] > limite:
            sem[g] = ids
    return dict(trocas=trocas, sem_solucao=[dict(grupo=g, barras=ids) for g, ids in sem.items()],
                iteracoes=it, convergiu=not mudou, mantido_original=mantido,
                peso_antes=peso_antes, peso_depois=peso_novo, dim=dim)


def _comprimento(m, b):
    a, c = m.nos[b.ni], m.nos[b.nf]
    return ((c.x - a.x) ** 2 + (c.y - a.y) ** 2 + (c.z - a.z) ** 2) ** 0.5
