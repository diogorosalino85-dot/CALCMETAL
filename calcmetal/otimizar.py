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
from .dimensionamento.comum import CONCRETO_TIPOS, MISTA_TIPOS, PILAR_MISTO_TIPOS, norma_da_secao

# Series comerciais padronizadas para otimizacao de concreto armado (NBR 6118) e pilares mistos (NBR 8800 Anexo M)
SERIES_CONC_VIGA = [
    (140, 300), (140, 350), (140, 400), (150, 350), (150, 400), (150, 450), (150, 500),
    (200, 350), (200, 400), (200, 450), (200, 500), (200, 550), (200, 600), (200, 700),
    (250, 450), (250, 500), (250, 600), (250, 700), (250, 800), (300, 600), (300, 700), (300, 800),
]
SERIES_CONC_PILAR = [
    (200, 200), (200, 250), (200, 300), (250, 250), (250, 300), (250, 350), (250, 400),
    (300, 300), (300, 350), (300, 400), (300, 500), (350, 350), (350, 450), (400, 400),
    (400, 500), (450, 450), (500, 500), (500, 600), (600, 600),
]
SERIES_CONC_CIRC = [250, 300, 350, 400, 450, 500, 550, 600, 700, 800]
SERIES_PMISTO_BOX = [
    '150x150x4.75', '150x150x6.3', '180x180x6.3', '200x200x6.3', '200x200x8',
    '220x220x8', '250x250x8', '250x250x9.5', '300x300x9.5', '300x300x12.5',
    '350x350x12.5', '400x400x12.5',
]
SERIES_PMISTO_TUBO = [
    '168.3x4.75', '168.3x6.3', '219.1x6.3', '219.1x8', '273x8',
    '273x9.5', '323.9x9.5', '323.9x12.5', '355.6x12.5', '406.4x12.5',
]
SERIES_PMISTO_REV = [
    ('W 150 x 18', '300x300'), ('W 200 x 26.6', '320x320'), ('W 200 x 35.9', '350x350'),
    ('W 250 x 44.8', '400x400'), ('W 250 x 62', '420x420'), ('W 310 x 79', '450x450'),
    ('W 310 x 97', '500x500'),
]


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


def razao_elu(r) -> float:
    """Taxa ELU de um resultado de verificar_barra (erro = infinito)."""
    if r.get('erro'):
        return float('inf')
    return float(r.get('razao', 0.0))


def razao_els(r) -> float:
    """Taxa ELS de um resultado de verificar_barra (0 quando nao aplicavel)."""
    if r.get('erro'):
        return float('inf')
    e = r.get('els')
    return float(e['razao']) if e else 0.0


def razao_total(r) -> float:
    """Maior taxa ELU/ELS de um resultado de verificar_barra (erro = infinito)."""
    return max(razao_elu(r), razao_els(r))


def familia(nome: str) -> str:
    return nome.split()[0]


_SEC: Dict[str, object] = {}


def _sec(nome):
    if nome not in _SEC:
        _SEC[nome] = S.por_nome(nome)
    return _SEC[nome]


def _eh_pilar(m, b) -> bool:
    if str(getattr(b, 'funcao', '') or '').startswith('pilar'):
        return True
    a, c = m.nos[b.ni], m.nos[b.nf]
    L = ((c.x - a.x) ** 2 + (c.y - a.y) ** 2 + (c.z - a.z) ** 2) ** 0.5
    return L > 1e-6 and abs(c.z - a.z) / L > 0.85


def _quantitativos_modelo(m) -> tuple[float, float]:
    """Retorna (peso_aco_kg, volume_concreto_m3) do modelo atual."""
    peso_aco = 0.0
    vol_conc = 0.0
    for b in m.barras.values():
        sec = m.secoes.get(b.secao)
        if not sec:
            continue
        L = _comprimento(m, b)
        if sec.tipo in CONCRETO_TIPOS:
            vol_conc += sec.A * L
        elif sec.tipo in MISTA_TIPOS:
            meta = sec.meta or {}
            peso_aco += float(meta.get('massa_aco', 0.0)) * L
            hf = float(meta.get('hf_mm', 120.0)) / 1000.0
            bf = float(b.mista.get('trib_m') or float(meta.get('bf_mm', 1000.0)) / 1000.0)
            hc = float(meta.get('hc_mm', 0.0)) / 1000.0
            vol_conc += bf * max(0.05, hf - 0.5 * hc) * L
        elif sec.tipo in PILAR_MISTO_TIPOS:
            meta = sec.meta or {}
            peso_aco += float(meta.get('Aa', 0.0)) * 7850.0 * L
            vol_conc += float(meta.get('Ac', 0.0)) * L
        else:
            ml = sec.massa if sec.massa else sec.A * 7850.0
            peso_aco += ml * L
    return peso_aco, vol_conc


def candidatos_da_familia(nome: str, lista: Iterable[str], sec0=None, eh_pilar: bool = False) -> List[str]:
    """Perfis/secoes da mesma familia (aco, concreto armado, viga mista, pilar misto), do mais leve ao mais pesado."""
    sec_ref = sec0 or _sec(nome)
    tipo = sec_ref.tipo
    meta = getattr(sec_ref, 'meta', None) or {}
    lista = list(lista)

    if tipo == 'CRet':
        serie = SERIES_CONC_PILAR if eh_pilar else SERIES_CONC_VIGA
        cands = [f'CONC {b}x{h}' for b, h in serie]
    elif tipo == 'CCirc':
        cands = [f'CONC_CIRC {d}' for d in SERIES_CONC_CIRC]
    elif tipo == 'CT':
        bf = float(meta.get('bf_mm', 600.0))
        hf = float(meta.get('hf_mm', 120.0))
        cands = [f'CONC_T {bf:g}x{hf:g}x{bw}x{h}'
                 for bw in (150, 200, 250, 300) if bw <= bf
                 for h in (350, 400, 450, 500, 600, 700, 800) if h > hf + 100]
    elif tipo == 'VMista':
        hf = float(meta.get('hf_mm', 120.0))
        bf = float(meta.get('bf_mm', 1500.0))
        fck = float(meta.get('fck_mpa', 25.0))
        hc = float(meta.get('hc_mm', 0.0))
        suf = f' + {hf:g}x{bf:g} C{fck:g}' + ((f' hc{hc:g}' + (' par' if meta.get('nervura') == 'par' else '')) if hc > 0 else '')
        pref_aco = str(meta.get('perfil_aco', '')).split()[0].upper() if meta.get('perfil_aco') else ''
        fams_alvo = (pref_aco,) if pref_aco in ('W', 'IPE', 'HP', 'HE', 'CS', 'VS') else ('W', 'IPE')
        perfis_aco = [p for p in lista if familia(p).upper() in fams_alvo]
        if not perfis_aco:
            perfis_aco = [p for p in lista if familia(p).upper() in ('W', 'IPE')]
        cands = [f'VMISTA {p}{suf}' for p in perfis_aco[:30]]
    elif tipo == 'PMistoP':
        sub = str(meta.get('subtipo', 'box')).lower()
        fck = float(meta.get('fck_mpa', 30.0))
        if sub == 'tubo':
            cands = [f'PMISTA TUBO {dim} C{fck:g}' for dim in SERIES_PMISTO_TUBO]
        else:
            cands = [f'PMISTA BOX {dim} C{fck:g}' for dim in SERIES_PMISTO_BOX]
    elif tipo == 'PMistoR':
        fck = float(meta.get('fck_mpa', 30.0))
        cands = [f'PMISTA_REV {p} + {bh} C{fck:g}' for p, bh in SERIES_PMISTO_REV]
    else:
        cands = list(lista)
        if tipo == 'CA':          # caixa de 2 Ue: mesma serie de dimensoes dos Ue
            cands += ['CA ' + n.split(' ', 1)[1] for n in lista if familia(n) in ('Ue', 'UENR') and ' ' in n]

    cands.append(nome)            # o perfil/secao atual sempre concorre (nunca termina pior por falta de opcao)
    out, vistos = [], set()
    for n in cands:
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
    if norma_da_secao(s) in ('NBR 6118', 'NBR 8800 (Mista)', 'NBR 8800 (Pilar Misto)') or getattr(mat, 'fy', 0) <= 0:
        return True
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
             barras: Optional[Iterable[int]] = None, max_iter: int = 8,
             progresso: Optional[Callable[[str], None]] = None) -> dict:
    """Altera m (perfis das barras) e retorna o resumo:
    {'trocas': [{'grupo', 'barras', 'de', 'para', 'razao'}], 'sem_solucao': [...], 'iteracoes': n,
     'convergiu': bool, 'peso_antes', 'peso_depois'}."""
    _SEC.clear()                 # perfis do usuario podem ter sido editados (Revisor otimizacao Q-02)
    lista = list(lista)
    sel = set(barras) if barras is not None else set(m.barras)
    grupos: Dict[str, List[int]] = {}
    eh_pilar_g: Dict[str, bool] = {}
    for bid, b in m.barras.items():
        if bid in sel:
            ep = _eh_pilar(m, b)
            sec_t = m.secoes[b.secao].tipo
            if por_barra:
                gkey = str(bid)
            elif sec_t == 'CRet':
                gkey = f'{b.secao} ({"pilar" if ep else "viga"})'
            else:
                gkey = b.secao
            grupos.setdefault(gkey, []).append(bid)
            eh_pilar_g[gkey] = eh_pilar_g.get(gkey, False) or ep
    original = {bid: m.barras[bid].secao for bid in sel}
    cand = {g: candidatos_da_familia(m.barras[ids[0]].secao, lista, m.secoes[m.barras[ids[0]].secao], eh_pilar=eh_pilar_g[g])
            for g, ids in grupos.items()}
    peso = lambda: sum(m.secoes[b.secao].peso * _comprimento(m, b) for b in m.barras.values())
    peso_antes = peso()
    peso_aco_antes, vol_conc_antes = _quantitativos_modelo(m)
    def aplicar(sel_por_grupo):
        for g, nome in sel_por_grupo.items():
            if nome not in m.secoes:
                m.secoes[nome] = _sec(nome)
            for i in grupos[g]:
                m.barras[i].secao = nome

    def razoes(dim):
        return {g: max(razao_total(dim[i]) for i in ids) for g, ids in grupos.items()}

    def razoes_elu(dim):
        return {g: max(razao_elu(dim[i]) for i in ids) for g, ids in grupos.items()}

    def razoes_els(dim):
        return {g: max(razao_els(dim[i]) for i in ids) for g, ids in grupos.items()}

    def tipo_els_grupo(dim, g):
        melhor_r, melhor_t = -1.0, ''
        for i in grupos[g]:
            e = (dim[i] or {}).get('els')
            if e and float(e.get('razao', 0.0)) > melhor_r:
                melhor_r = float(e.get('razao', 0.0))
                melhor_t = str(e.get('tipo') or '')
        return melhor_t

    # situacao original (para nunca devolver algo pior que um modelo que ja passava)
    an, elu, els = analisar(m)
    dim0 = dimensionar(an, elu, els)
    rz0 = razoes(dim0)
    # Estrategia monotonica com suporte a ELS acoplado: 1a rodada escolhe o mais leve que passa ELU+ELS;
    # nas seguintes so troca quem nao passa, permitindo perfil de maior inercia Iy quando ELS governa.
    sem, it, mudou = {}, 0, True
    tentados = {g: set() for g in grupos}
    while mudou and it < max_iter:
        it += 1
        mudou = False
        if it > 1:
            an, elu, els = analisar(m)
        g_nos = grau_nos(m)
        dim = dimensionar(an, elu, els) if it > 1 else dim0
        rz = razoes(dim)
        rz_s = razoes_els(dim)
        for g, ids in grupos.items():
            atual = m.barras[ids[0]].secao
            if it > 1 and rz[g] <= limite:
                continue
            s_atual = _sec(atual)
            p_min = s_atual.peso if it > 1 else -1.0
            gov_els = it > 1 and rz_s[g] > limite
            mat = m.materiais[m.barras[ids[0]].material]
            escolha = None
            for n in cand[g] or [atual]:
                if it > 1 and n in tentados[g]:
                    continue
                s = _sec(n)
                mais_pesado = s.peso > p_min
                mais_rigido = gov_els and s.Iy > s_atual.Iy * 1.01
                if it > 1 and not (mais_pesado or mais_rigido):
                    continue
                if not _prefiltro(an, elu, ids, s, mat):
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
                tentados[g].add(atual)
                aplicar({g: escolha})
                mudou = True
                if progresso:
                    progresso(f'rodada {it}: {g} -> {escolha}')

    # Passagem acoplada de portico para ELS (deslocamento lateral de pilares controlado tambem pela rigidez das vigas)
    an, elu, els = analisar(m)
    dim = dimensionar(an, elu, els)
    rz_u, rz_s = razoes_elu(dim), razoes_els(dim)
    for _ in range(3):
        falhas_pilar_els = [g for g in grupos if eh_pilar_g[g] and rz_s[g] > limite and rz_u[g] <= limite]
        if not falhas_pilar_els:
            break
        nos_falha = {nd for g in falhas_pilar_els for i in grupos[g] for nd in (m.barras[i].ni, m.barras[i].nf)}
        vigas_adj = []
        for g_adj, ids_adj in grupos.items():
            if eh_pilar_g[g_adj]:
                continue
            if any(m.barras[i].ni in nos_falha or m.barras[i].nf in nos_falha for i in ids_adj):
                vigas_adj.append(g_adj)
        if not vigas_adj:
            break
        snap_vigas = {g: m.barras[grupos[g][0]].secao for g in vigas_adj}
        trocou_viga = False
        for g_adj in vigas_adj:
            s_cur = _sec(snap_vigas[g_adj])
            maiores = [(_sec(n).Iy, n) for n in (cand[g_adj] or []) if _sec(n).Iy > s_cur.Iy * 1.02]
            if not maiores:
                continue
            maiores.sort(key=lambda t: t[0])
            aplicar({g_adj: maiores[0][1]})
            trocou_viga = True
        if not trocou_viga:
            break
        pior_els_antes = max(rz_s[g] for g in falhas_pilar_els)
        an_t, elu_t, els_t = analisar(m)
        dim_t = dimensionar(an_t, elu_t, els_t)
        rz_st = razoes_els(dim_t)
        pior_els_depois = max(rz_st[g] for g in falhas_pilar_els)
        if pior_els_depois < pior_els_antes - 1e-3:
            an, elu, els, dim = an_t, elu_t, els_t, dim_t
            rz_u, rz_s = razoes_elu(dim), rz_st
            it += 1
        else:
            aplicar(snap_vigas)
            break

    # verificacao final
    rz = razoes(dim)
    rz_u = razoes_elu(dim)
    rz_s = razoes_els(dim)
    peso_novo = peso()
    mantido = False
    pesado = set(sem)                 # grupos que ficaram com o mais pesado da familia por falta de solucao
    if all(v <= limite for v in rz0.values()) and (peso_novo >= peso_antes or any(v > limite for v in rz.values())):
        # o original ja passava e o resultado nao e melhor: mantem o original
        aplicar({g: original[ids[0]] for g, ids in grupos.items()})
        dim, rz, mantido, pesado = dim0, rz0, True, set()
        rz_u, rz_s = razoes_elu(dim), razoes_els(dim)
        peso_novo = peso()
    # sem_solucao sai so da taxa final (Revisor otimizacao Q-01): um grupo que recebeu o mais pesado
    # numa rodada e passou depois da analise refeita fica aprovado, marcado em 'mais_pesado_da_familia'
    trocas, sem = [], []
    for g, ids in grupos.items():
        gov = 'ELS' if rz_s[g] > rz_u[g] else 'ELU'
        et = tipo_els_grupo(dim, g)
        trocas.append(dict(
            grupo=g, barras=ids, de=original[ids[0]], para=m.barras[ids[0]].secao,
            razao=rz[g], razao_elu=rz_u[g], razao_els=rz_s[g], governa=gov, els_tipo=et,
            mais_pesado_da_familia=g in pesado and rz[g] <= limite,
        ))
        if rz[g] > limite:
            sem.append(dict(grupo=g, barras=ids, razao=rz[g], razao_elu=rz_u[g], razao_els=rz_s[g], governa=gov, els_tipo=et))
    peso_aco_depois, vol_conc_depois = _quantitativos_modelo(m)
    return dict(trocas=trocas, sem_solucao=sem,
                iteracoes=it, convergiu=not mudou, mantido_original=mantido,
                peso_antes=peso_antes, peso_depois=peso_novo,
                peso_aco_antes=peso_aco_antes, peso_aco_depois=peso_aco_depois,
                vol_conc_antes=vol_conc_antes, vol_conc_depois=vol_conc_depois, dim=dim)


def _comprimento(m, b):
    a, c = m.nos[b.ni], m.nos[b.nf]
    return ((c.x - a.x) ** 2 + (c.y - a.y) ** 2 + (c.z - a.z) ** 2) ** 0.5
