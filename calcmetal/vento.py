"""
Vento - NBR 6123:2023 (edificacoes de planta retangular, telhado de uma ou duas aguas).

  Vk = V0 * S1 * S2 * S3          q = 0,613 * Vk^2  (N/m2)
  S2 = bm * Fr * (z/10)^p         (Tabelas 1 e 2 - categoria I..V, classe A/B/C; categoria V: S2
                                   constante ate z = 10 m, item 5.3.3)
  S3 = Tabela 4 (grupos 1..5, edicao 2023)
  Cpe paredes  : Tabela 6          Cpe telhado duas aguas : Tabela 7     uma agua : Tabela 8
  Cpi          : item 6.2.5 (informado pelo usuario; padrao [0, -0.3])

Nomenclatura da planta (como na norma): a = maior dimensao, b = menor dimensao, h = altura
(beiral). Faces A e B = paredes longas (comprimento a); C e D = oitoes (largura b).
  alfa = 90 graus : vento perpendicular as paredes longas (no plano do portico transversal)
  alfa = 0 grau   : vento paralelo as paredes longas (longitudinal)

Tabelas 6, 7 e 8 conferidas com o texto da NBR 6123:2023 (2026-11-17). Os coeficientes podem ser
substituidos no JSON ("cpe_paredes", "cpe_telhado").

cpe medio (zonas de alta succao junto as arestas, item 6.1.1): usado SO para vedacoes e seus elementos de
apoio (tercas, travessas). Modo paineis: casos "VLOC cpi..." com o cpe medio nas faixas de borda e a
envoltoria dos Ce no resto; entram apenas na verificacao das barras receptoras dos paineis de vento.
Larguras das faixas: paredes min(0,2b; h) junto as arestas verticais (NBR 6123:2023, Tabela 6,
Nota 4); telhado y = min(h; 0,15b) ao longo de todo o contorno de cada agua (envoltoria), das
figuras das Tabelas 7 e 8 (mesmas da 1988; tabelas da 2023 iguais as de 1988; decisao 2026-11-30).
"""
from __future__ import annotations
import math
from typing import Dict, List
import numpy as np

TAB1 = {  # categoria: {classe: (b, p)}, zg
    'I':   {'A': (1.10, 0.06), 'B': (1.11, 0.065), 'C': (1.12, 0.07), 'zg': 250},
    'II':  {'A': (1.00, 0.085), 'B': (1.00, 0.09), 'C': (1.00, 0.10), 'zg': 300},
    'III': {'A': (0.94, 0.10), 'B': (0.94, 0.105), 'C': (0.93, 0.115), 'zg': 350},
    'IV':  {'A': (0.86, 0.12), 'B': (0.85, 0.125), 'C': (0.84, 0.135), 'zg': 420},
    'V':   {'A': (0.74, 0.15), 'B': (0.73, 0.16), 'C': (0.71, 0.175), 'zg': 500},
}
FR = {'A': 1.00, 'B': 0.98, 'C': 0.95}
# NBR 6123:2023 Tabela 4 (valores minimos de S3). Os grupos foram renumerados em relacao a edicao de 1988:
#  1 = essenciais pos-tempestade (Tp 100 anos) | 2 = aglomeracao > 300 pessoas, escolas, creches (75 anos)
#  3 = residencias, hoteis, comercio, industrias (50 anos) | 4 = sem ocupacao humana: depositos, silos (37 anos)
#  5 = temporarias / durante a construcao (15 anos)
S3_GRUPOS = {1: 1.11, 2: 1.06, 3: 1.00, 4: 0.95, 5: 0.83}
GRUPO_S3_PADRAO = 3

# Tabela 6 (NBR 6123:2023; Tabela 4 na edicao de 1988) - paredes: (A1B1, A2B2, C, D, A, B, C1D1, C2D2, medio)
#                       |---- alfa 0 ----|   |---- alfa 90 ---|
TAB4 = {
    0: {1: (-0.8, -0.5, 0.7, -0.4, 0.7, -0.4, -0.8, -0.4, -0.9),
        2: (-0.8, -0.4, 0.7, -0.3, 0.7, -0.5, -0.9, -0.5, -1.0)},
    1: {1: (-0.9, -0.5, 0.7, -0.5, 0.7, -0.5, -0.9, -0.5, -1.1),
        2: (-0.9, -0.4, 0.7, -0.3, 0.7, -0.6, -0.9, -0.5, -1.1)},
    2: {1: (-1.0, -0.6, 0.8, -0.6, 0.8, -0.6, -1.0, -0.6, -1.2),
        2: (-1.0, -0.5, 0.8, -0.3, 0.8, -0.6, -1.0, -0.6, -1.2)},   # D = -0,3 (Tabela 6 da edicao 2023)
}
# Tabela 7 (NBR 6123:2023; Tabela 5 na edicao de 1988) - telhado duas aguas: theta -> (EF, GH, EG, FH)   [alfa 90: EF/GH ; alfa 0: EG/FH]
TAB5 = {
    0: {0: (-0.8, -0.4, -0.8, -0.4), 5: (-0.9, -0.4, -0.8, -0.4), 10: (-1.2, -0.4, -0.8, -0.6),
        15: (-1.0, -0.4, -0.8, -0.6), 20: (-0.4, -0.4, -0.7, -0.6), 30: (0.0, -0.4, -0.7, -0.6),
        45: (0.3, -0.5, -0.7, -0.6), 60: (0.7, -0.6, -0.7, -0.6)},
    1: {0: (-0.8, -0.6, -1.0, -0.6), 5: (-0.9, -0.6, -0.9, -0.6), 10: (-1.1, -0.6, -0.8, -0.6),
        15: (-1.0, -0.6, -0.8, -0.6), 20: (-0.7, -0.5, -0.8, -0.6), 30: (-0.2, -0.5, -0.8, -0.8),
        45: (0.2, -0.5, -0.8, -0.8), 60: (0.6, -0.5, -0.8, -0.8)},
    2: {0: (-0.8, -0.6, -0.9, -0.7), 5: (-0.8, -0.6, -0.8, -0.8), 10: (-0.8, -0.6, -0.8, -0.8),
        15: (-0.8, -0.6, -0.8, -0.8), 20: (-0.8, -0.6, -0.8, -0.8), 30: (-1.0, -0.5, -0.8, -0.7),
        40: (-0.2, -0.5, -0.8, -0.7), 50: (0.2, -0.5, -0.8, -0.7), 60: (0.5, -0.5, -0.8, -0.7)},
}


class ErroVento(Exception):
    pass


def s1_talude(z, d, theta):
    """S1 no topo de talude ou morro (NBR 6123 5.2-b, ponto B). z = altura medida a partir da
    superficie do terreno no ponto (m), d = diferenca de nivel entre a base e o topo (m),
    theta = inclinacao media do talude ou encosta (graus). Interpolacao linear entre as faixas."""
    z, d, theta = float(z), float(d), float(theta)
    if d <= 0 or theta <= 3:
        return 1.0
    f = max(0.0, 2.5 - z / d)
    def s(t):                      # formula da norma para 6 <= t <= 17 e t >= 45
        return 1.0 + f * (math.tan(math.radians(t - 3)) if t <= 17 else 0.31)
    if theta < 6:
        v = 1.0 + (s(6) - 1.0) * (theta - 3) / 3
    elif theta <= 17:
        v = s(theta)
    elif theta < 45:
        v = s(17) + (s(45) - s(17)) * (theta - 17) / 28
    else:
        v = s(45)
    return max(1.0, v)


def identificar_barras(m, tol=0.02):
    """Identifica paredes e telhado de um portico no plano XZ a partir da geometria.
    Paredes: barras (quase) verticais nas extremidades em x. Telhado: barras nao verticais que
    formam o contorno superior (nenhuma outra barra passa acima delas). Esquerda/direita pelo
    centro do vao. Retorna (barras, b, h, avisos)."""
    nos = m.nos
    if not nos or not m.barras:
        raise ErroVento('O modelo nao tem nos ou barras.')
    xs = [n.x for n in nos.values()]
    xmin, xmax = min(xs), max(xs)
    xc = (xmin + xmax) / 2
    avisos = []
    if any(abs(n.y) > tol for n in nos.values()):
        avisos.append('O modelo não está todo no plano XZ (y = 0): o vento automático vale só para pórtico plano.')
    vert, incl = [], []
    for b in m.barras.values():
        p1, p2 = nos[b.ni], nos[b.nf]
        dx, dz = abs(p2.x - p1.x), abs(p2.z - p1.z)
        (vert if dx <= tol * max(1.0, dz) else incl).append(b.id)
    br = {'parede_esq': [], 'parede_dir': [], 'telhado_esq': [], 'telhado_dir': []}
    zmin, zmax = min(n.z for n in nos.values()), max(n.z for n in nos.values())
    for lado, xl in (('parede_esq', xmin), ('parede_dir', xmax)):
        col = [bid for bid in vert if abs((nos[m.barras[bid].ni].x + nos[m.barras[bid].nf].x) / 2 - xl) <= tol * max(1.0, xmax - xmin)]
        if not col:
            continue
        pe = min(min(nos[m.barras[i].ni].z, nos[m.barras[i].nf].z) for i in col)
        topo = max(max(nos[m.barras[i].ni].z, nos[m.barras[i].nf].z) for i in col)
        # pilar/parede: nasce na base e tem altura relevante (montante de ponta de trelica nao conta)
        if pe <= zmin + tol and topo - zmin >= max(2.0, 0.5 * (zmax - zmin)):
            br[lado] = col

    def z_em(bid, x):
        b = m.barras[bid]; p1, p2 = nos[b.ni], nos[b.nf]
        lo, hi = sorted((p1.x, p2.x))
        if not (lo - 1e-9 <= x <= hi + 1e-9) or hi - lo < 1e-12:
            return None
        return p1.z + (p2.z - p1.z) * (x - p1.x) / (p2.x - p1.x)
    for bid in incl:
        b = m.barras[bid]; p1, p2 = nos[b.ni], nos[b.nf]
        x = (p1.x + p2.x) / 2; z = (p1.z + p2.z) / 2
        acima = any((zo := z_em(o, x)) is not None and zo > z + tol for o in incl if o != bid)
        if not acima:
            br['telhado_esq' if x < xc else 'telhado_dir'].append(bid)
    # altura do beiral: topo das paredes; sem paredes, a menor cota do telhado
    if br['parede_esq'] or br['parede_dir']:
        h = max(max(nos[m.barras[i].ni].z, nos[m.barras[i].nf].z) for i in br['parede_esq'] + br['parede_dir'])
    elif br['telhado_esq'] or br['telhado_dir']:
        h = min(min(nos[m.barras[i].ni].z, nos[m.barras[i].nf].z) for i in br['telhado_esq'] + br['telhado_dir'])
    else:
        h = max(n.z for n in nos.values())
    if not (br['telhado_esq'] or br['telhado_dir']):
        avisos.append('Nenhuma barra de telhado identificada.')
    if not (br['parede_esq'] or br['parede_dir']):
        avisos.append('Nenhum pilar identificado nas extremidades: só o telhado receberá vento. '
                      'Informe as alturas REAIS da edificação (beiral e topo), pois o modelo não as contém.')
    return br, xmax - xmin, h, avisos


def classe_por_dimensao(maior):
    return 'A' if maior <= 20 else ('B' if maior <= 50 else 'C')


def _validar(categoria, classe, grupo=None):
    """Entradas de S2/S3 com mensagem clara (Revisor vento Q-04)."""
    cat = str(categoria).upper()
    if cat not in TAB1:
        raise ErroVento(f'Categoria de rugosidade "{categoria}" invalida. Opcoes: {", ".join(TAB1)}')
    cl = str(classe).upper()
    if cl not in FR:
        raise ErroVento(f'Classe "{classe}" invalida. Opcoes: auto, {", ".join(FR)}')
    if grupo is not None:
        try:
            g = int(grupo)
        except (TypeError, ValueError):
            g = None
        if g not in S3_GRUPOS:
            raise ErroVento(f'Grupo S3 "{grupo}" invalido. Opcoes: {", ".join(str(k) for k in S3_GRUPOS)}')


def _cpis(cfg, avisos):
    """Lista de Cpi sem repeticao (Cpi repetido gravava a carga duas vezes no mesmo caso)."""
    lst = []
    for c in cfg.get('cpi', [0.0, -0.3]):
        try:
            c = float(c)
        except (TypeError, ValueError):
            raise ErroVento(f'Cpi "{c}" invalido: informe numeros, ex. [0, -0.3]')
        if any(f'{c:+.1f}' == f'{x:+.1f}' for x in lst):
            avisos.append(f'Cpi {c:+.2f} repetido (mesmo caso que outro Cpi da lista): ignorado.')
            continue
        lst.append(c)
    if not lst:
        raise ErroVento('Nenhum Cpi informado.')
    return lst


def s2(z, categoria, classe):
    _validar(categoria, classe)
    c = TAB1[categoria.upper()]
    b, p = c[classe.upper()]
    z = min(max(z, 0.0), c['zg'])
    if categoria.upper() == 'V':
        z = max(z, 10.0)              # NBR 6123:2023 5.3.3: na categoria V, S2 constante ate 10 m
    return b * FR[classe.upper()] * (z / 10.0) ** p


def pressao_dinamica(V0, z, categoria='IV', classe='B', S1=1.0, grupo=GRUPO_S3_PADRAO):
    """Retorna (q kN/m2, Vk m/s, S2, S3)."""
    _validar(categoria, classe, grupo)
    S2 = s2(z, categoria, classe)
    S3 = S3_GRUPOS[int(grupo)]
    Vk = V0 * S1 * S2 * S3
    return 0.613 * Vk**2 / 1000.0, Vk, S2, S3


def _faixa_hb(hb):
    if hb <= 0.5: return 0
    if hb <= 1.5: return 1
    if hb <= 6: return 2
    raise ErroVento(f'h/b = {hb:.2f} > 6: fora das Tabelas 6/7')


def cpe_paredes(h, a, b):
    """Interpola a/b entre 3/2 e 2 conforme a norma."""
    i = _faixa_hb(h / b)
    ab = a / b
    t1, t2 = np.array(TAB4[i][1]), np.array(TAB4[i][2])
    if ab <= 1.5:
        v = t1
    elif ab >= 2:
        v = t2
    else:
        v = t1 + (t2 - t1) * (ab - 1.5) / 0.5
    k = ('A1B1', 'A2B2', 'C', 'D', 'A', 'B', 'C1D1', 'C2D2', 'medio')
    return dict(zip(k, map(float, v)))


def cpe_telhado(h, b, theta):
    i = _faixa_hb(h / b)
    tab = TAB5[i]
    ths = sorted(tab)
    theta = min(max(theta, ths[0]), ths[-1])
    for t0, t1 in zip(ths, ths[1:]):
        if t0 <= theta <= t1:
            v0, v1 = np.array(tab[t0]), np.array(tab[t1])
            v = v0 + (v1 - v0) * (theta - t0) / (t1 - t0)
            break
    return dict(zip(('EF', 'GH', 'EG', 'FH'), map(float, v)))


# =====================================================================================
def aplicar_portico(m, cfg: Dict) -> Dict:
    """Gera casos de vento num portico transversal contido no plano X-Z.

    cfg = {"V0": 35, "S1": 1.0, "categoria": "IV", "classe": "auto"|"A"|"B"|"C", "grupo_S3": 3,
           "a": 30, "b": 10, "h": 5, "largura_influencia": 5, "zona": "intermediaria"|"extremidade",
           "cpi": [0, -0.3],
           "barras": {"parede_esq": [...], "parede_dir": [...], "telhado_esq": [...], "telhado_dir": [...]},
           "cpe_paredes": {...opcional}, "cpe_telhado": {...opcional}}
    Cria cargas distribuidas e retorna {nome_caso: classificacao} + memoria de calculo."""
    a, b, h = float(cfg['a']), float(cfg['b']), float(cfg['h'])
    if a < b:
        a, b = b, a
    br = cfg.get('barras', {})
    nos = m.nos
    todas = [i for lst in br.values() for i in lst]
    if not todas:
        raise ErroVento('Nenhuma barra de parede ou telhado indicada para o vento.')
    falta = [i for i in todas if i not in m.barras]
    if falta:
        raise ErroVento(f'Barras indicadas para o vento nao existem no modelo: {falta}')
    # cota de referencia para S2: topo da edificacao (informado) ou a maior cota das barras com vento
    # medida a partir da base z0 = menor cota dos nos (como no modo paineis; Revisor vento Q-01)
    avisos = []
    cpis = _cpis(cfg, avisos)
    z0 = min(n.z for n in nos.values())
    zmax = float(cfg.get('z') or 0) or (max(max(nos[m.barras[i].ni].z, nos[m.barras[i].nf].z) for i in todas) - z0)
    if zmax <= 0:
        raise ErroVento('Altura z para S2 invalida (<= 0): confira as cotas das barras ou informe "z".')
    classe = cfg.get('classe', 'auto')
    if classe == 'auto':
        classe = classe_por_dimensao(max(a, b, zmax))
    q, Vk, S2, S3 = pressao_dinamica(float(cfg['V0']), zmax, cfg.get('categoria', 'IV'), classe,
                                     float(cfg.get('S1', 1.0)), cfg.get('grupo_S3', GRUPO_S3_PADRAO))
    Linf = float(cfg['largura_influencia'])
    cp = cpe_paredes(h, a, b); cp.update(cfg.get('cpe_paredes', {}))
    # inclinacao media do telhado a partir das barras
    tel = br.get('telhado_esq', []) + br.get('telhado_dir', [])
    if tel:
        angs = []
        for i in tel:
            p1, p2 = nos[m.barras[i].ni], nos[m.barras[i].nf]
            angs.append(math.degrees(math.atan2(abs(p2.z - p1.z), math.hypot(p2.x - p1.x, p2.y - p1.y))))
        theta = float(np.mean(angs))
    else:
        theta = 0.0
    ct = cpe_telhado(h, b, theta); ct.update(cfg.get('cpe_telhado', {}))
    ext = cfg.get('zona', 'intermediaria').startswith('ext')
    lateral = cp['A1B1'] if ext else cp['A2B2']
    tel_long = ct['EG'] if ext else ct['FH']
    # coeficientes externos por situacao: (parede_esq, parede_dir, telhado_esq, telhado_dir)
    situacoes = {
        'V90E': (cp['A'], cp['B'], ct['EF'], ct['GH']),     # vento vindo da esquerda (-X para +X)
        'V90D': (cp['B'], cp['A'], ct['GH'], ct['EF']),     # vento vindo da direita
        'V0':   (lateral, lateral, tel_long, tel_long),     # longitudinal
    }
    # telhado de uma agua: Tabela 8, com o vento obliquo (+-45 graus). As paredes do vento obliquo ficam com os
    # Ce do vento a 90 graus do mesmo lado (a Tabela 6 nao traz 45 graus). Cpe de telhado informado pelo usuario prevalece.
    sobe = [(nos[m.barras[i].nf].z - nos[m.barras[i].ni].z) * (nos[m.barras[i].nf].x - nos[m.barras[i].ni].x) for i in tel]
    uma_agua = theta > 0.5 and not cfg.get('cpe_telhado') and (all(v > 0 for v in sobe) or all(v < 0 for v in sobe))
    t8 = cpe_uma_agua(theta) if uma_agua else None
    if uma_agua:
        if h / b >= 2:
            avisos.append(f'Telhado de uma agua com h/b = {h / b:.2f} >= 2: a Tabela 8 vale para h/b < 2. Confira os Cpe.')
        if not 5 <= theta <= 30:
            avisos.append(f'Telhado de uma agua com theta = {theta:.1f} graus fora de 5 a 30: '
                          'Tabela 8 com a linha extrema. Confira os Cpe.')
        alto_dir = sobe[0] > 0
        agua = lambda alfa: (t8[alfa + 'L'], t8[alfa + 'H']) if alto_dir else (t8[alfa + 'H'], t8[alfa + 'L'])   # (esq, dir)
        do_alto, do_baixo = ('V90D', 'V90E') if alto_dir else ('V90E', 'V90D')
        k0 = t8['0a'] if ext else t8['0b']
        pe = {sit: c[:2] for sit, c in situacoes.items()}
        situacoes = {do_alto: (*pe[do_alto], *agua('90')), do_baixo: (*pe[do_baixo], *agua('-90')),
                     do_alto + ' 45': (*pe[do_alto], *agua('45')), do_baixo + ' 45': (*pe[do_baixo], *agua('-45')),
                     'V0': (*pe['V0'], k0, k0)}
    xs = [nos[n].x for n in nos]
    xcentro = (min(xs) + max(xs)) / 2
    casos, memoria, cargas_mem = {}, [], []
    for cpi in cpis:
        for sit, cpes in situacoes.items():
            nome = f'{sit} cpi{cpi:+.1f}'
            for (chave, cpe) in zip(('parede_esq', 'parede_dir', 'telhado_esq', 'telhado_dir'), cpes):
                c = cpe - cpi
                for bid in br.get(chave, []):
                    n = _normal_interna(m, bid, chave.startswith('parede'), xcentro)
                    qv = c * q * Linf * n
                    m.carga_barra(nome, bid, tuple(qv), sistema='global')
                    cargas_mem.append((nome, chave, bid, float(cpe), float(cpi), [float(v) for v in qv]))
            casos[nome] = {'natureza': 'variavel', 'categoria': 'vento', 'grupo': 'vento'}
            memoria.append((nome, cpi, cpes))
    info = dict(q=q, Vk=Vk, S2=S2, S3=S3, classe=classe, z=zmax, theta=theta, a=a, b=b, h=h,
                cpe_paredes=cp, cpe_telhado=ct, uma_agua=uma_agua, tab8=t8,
                alto_dir=uma_agua and alto_dir, Linf=Linf, memoria=memoria, cargas_barras=cargas_mem,
                ext=ext, entrada=_entrada(cfg, cpis), z_auto=not cfg.get('z'), z0=float(z0), avisos=avisos)
    return casos, info


def _normal_interna(m, bid, parede, xcentro):
    """Normal unitaria apontando para dentro da edificacao (pressao positiva = para dentro)."""
    br = m.barras[bid]
    p1, p2 = m.nos[br.ni], m.nos[br.nf]
    if parede:
        xm = (p1.x + p2.x) / 2
        return np.array([1.0 if xm < xcentro else -1.0, 0.0, 0.0])
    d = np.array([p2.x - p1.x, 0.0, p2.z - p1.z])
    d /= np.linalg.norm(d)
    n = np.array([d[2], 0.0, -d[0]])
    return n if n[2] < 0 else -n


# =====================================================================================
# Vento aplicado pelos PAINEIS de carga (modelo 3D: paredes e aguas do telhado como paineis)
# =====================================================================================
# Telhado de UMA agua - Tabela 8 da NBR 6123:2023 (h/b < 2). theta -> Ce por incidencia:
#   (90: HeI, LeJ | 45: H, L | 0: HeL ate b/2, HeL de b/2 a a/2 | -45: H, L | -90: HeI, LeJ)
# H = metade ALTA da agua, L = metade BAIXA. alfa = 90: vento vindo do lado ALTO (soprando no sentido da
# descida); alfa = -90: vento vindo do lado baixo; alfa = 0: vento paralelo a aresta de beiral.
TAB8 = {5: (-1.0, -0.5, -1.0, -0.9, -1.0, -0.5, -0.9, -1.0, -0.5, -1.0),
        10: (-1.0, -0.5, -1.0, -0.8, -1.0, -0.5, -0.8, -1.0, -0.4, -1.0),
        15: (-0.9, -0.5, -1.0, -0.7, -1.0, -0.5, -0.6, -1.0, -0.3, -1.0),
        20: (-0.8, -0.5, -1.0, -0.6, -0.9, -0.5, -0.5, -1.0, -0.2, -1.0),
        25: (-0.7, -0.5, -1.0, -0.6, -0.8, -0.5, -0.3, -0.9, -0.1, -0.9),
        30: (-0.5, -0.5, -1.0, -0.6, -0.8, -0.5, -0.1, -0.6, 0.0, -0.6)}
# cpe medio da Tabela 8 (H1 H2 L1 L2 He Le): a envoltoria e -2,0 em todas as inclinacoes
CPE_MEDIO_UMA_AGUA = -2.0
# cpe medio da Tabela 7 (duas aguas): envoltoria (mais negativo) das colunas por faixa de h/b e theta;
# None = a tabela nao da cpe medio (usa o Ce da agua)
CPE_MEDIO_TAB7 = {
    0: {0: -2.0, 5: -1.4, 10: -1.4, 15: -1.4, 20: -1.2, 30: -1.1, 45: -1.1, 60: -1.1},
    1: {0: -2.0, 5: -2.0, 10: -2.0, 15: -1.8, 20: -1.5, 30: -1.0, 45: None, 60: None},
    2: {0: -2.0, 5: -2.0, 10: -2.0, 15: -1.8, 20: -1.5, 30: -1.5, 40: -1.0, 50: None, 60: None},
}
CPE_UMA_AGUA = -1.0     # mantido por compatibilidade ("cpe_uma_agua" no JSON forca um valor uniforme)


def cpe_uma_agua(theta):
    """Linha da Tabela 8 interpolada em theta (5 a 30 graus; fora disso usa a linha extrema)."""
    ths = sorted(TAB8)
    t = min(max(theta, ths[0]), ths[-1])
    for t0, t1 in zip(ths, ths[1:]):
        if t0 <= t <= t1:
            v0, v1 = np.array(TAB8[t0]), np.array(TAB8[t1])
            v = v0 + (v1 - v0) * (t - t0) / (t1 - t0)
            break
    k = ('90H', '90L', '45H', '45L', '0a', '0b', '-45H', '-45L', '-90H', '-90L')
    return dict(zip(k, map(float, v)))


def cpe_medio_telhado(h, b, theta):
    """Envoltoria do cpe medio da Tabela 7 (None se a tabela nao fornece para esta inclinacao)."""
    tab = CPE_MEDIO_TAB7[_faixa_hb(h / b)]
    ths = sorted(tab)
    t = min(max(theta, ths[0]), ths[-1])
    for t0, t1 in zip(ths, ths[1:]):
        if t0 <= t <= t1:
            v0, v1 = tab[t0], tab[t1]
            if v0 is None or v1 is None:
                return v0 if t - t0 < t1 - t else v1
            return v0 + (v1 - v0) * (t - t0) / (t1 - t0)
    return tab[ths[-1]]


def _dist_contorno(P, cont):
    """Menor distancia (3D) do ponto P ao contorno poligonal fechado cont (n x 3)."""
    d = math.inf
    for i in range(len(cont)):
        a, b = cont[i], cont[(i + 1) % len(cont)]
        ab = b - a
        t = min(1.0, max(0.0, float((P - a) @ ab) / float(ab @ ab or 1.0)))
        d = min(d, float(np.linalg.norm(P - (a + t * ab))))
    return d


def _geo_painel(m, p):
    from .paineis import geometria
    g = geometria(m, p)
    cont = np.array([g['c'] + q[0] * g['e1'] + q[1] * g['e2'] for q in g['poli']])
    return g, cont


def papel_auto(n):
    """Parede se a normal e quase horizontal; telhado caso contrario."""
    return 'parede' if abs(n[2]) < 0.5 else 'telhado'


def aplicar_paineis(m, cfg: Dict, paineis: List[dict], camadas=None):
    """Gera os casos de vento (4 direcoes x Cpi) como cargas de painel normais ('para dentro').
    cfg: V0, S1, categoria, classe, grupo_S3, cpi, zona, a/b/h/z opcionais,
         papeis: {id_painel: 'parede' | 'telhado' | 'nenhum'} (ausente = automatico pela inclinacao),
         zona: 'extremidade' = Ce da borda (A1B1, C1D1, EG) no painel inteiro; senao (padrao) o Ce varia
         no painel pelas zonas das figuras das Tabelas 6 a 8,
         cpe_uma_agua (opcional). Retorna (casos {nome: classificacao}, info)."""
    papeis_cfg = {str(k): v for k, v in (cfg.get('papeis') or {}).items()}
    usados = []
    for p in paineis:
        g, cont = _geo_painel(m, p)
        papel = papeis_cfg.get(str(p.get('id'))) or papel_auto(g['n'])
        if papel in ('parede', 'telhado'):
            usados.append((p, g, cont, papel))
    if not usados:
        raise ErroVento('Nenhum painel marcado como parede ou telhado para receber vento.')
    avisos = []
    cpis = _cpis(cfg, avisos)
    todos = np.vstack([u[2] for u in usados])
    z0 = min(n.z for n in m.nos.values())
    xmin, ymin = todos[:, 0].min(), todos[:, 1].min()
    xmax, ymax = todos[:, 0].max(), todos[:, 1].max()
    Lx, Ly = xmax - xmin, ymax - ymin
    tel = [u for u in usados if u[3] == 'telhado']
    h_aut = (min(u[2][:, 2].min() for u in tel) - z0) if tel else (todos[:, 2].max() - z0)
    z_aut = todos[:, 2].max() - z0
    a = float(cfg.get('a') or max(Lx, Ly))
    b = float(cfg.get('b') or min(Lx, Ly))
    if a < b:
        a, b = b, a
    h = float(cfg.get('h') or h_aut)
    z = float(cfg.get('z') or z_aut)
    if b <= 0 or h <= 0:
        raise ErroVento('Dimensoes da edificacao invalidas: confira os paineis (paredes e telhado) e as alturas.')
    eixo_a = 0 if Lx >= Ly else 1                 # eixo global (0 = X, 1 = Y) da maior dimensao
    classe = cfg.get('classe', 'auto')
    if classe == 'auto':
        classe = classe_por_dimensao(max(a, b, z))
    q, Vk, S2, S3 = pressao_dinamica(float(cfg['V0']), z, cfg.get('categoria', 'IV'), classe,
                                     float(cfg.get('S1', 1.0)), cfg.get('grupo_S3', GRUPO_S3_PADRAO))
    cp = cpe_paredes(h, a, b)
    cp.update(cfg.get('cpe_paredes', {}))
    ext = cfg.get('zona', 'intermediaria').startswith('ext')
    centro = np.array([(xmin + xmax) / 2, (ymin + ymax) / 2, z0 + h / 2])
    # telhado: direcao horizontal de descida de cada agua e inclinacao
    aguas = []
    for p, g, cont, papel in tel:
        n = g['n']
        nh = np.array([n[0], n[1], 0.0])
        th = math.degrees(math.acos(min(1.0, abs(n[2]))))
        aguas.append((p, nh / np.linalg.norm(nh) if np.linalg.norm(nh) > 1e-6 else None, th))
    # uma agua: todas as aguas inclinadas para o mesmo lado (ou telhado plano)
    descidas = [nh for _, nh, _ in aguas if nh is not None]
    uma_agua = bool(aguas) and all(d @ descidas[0] > 0.95 for d in descidas)
    theta = float(np.mean([t for *_, t in aguas])) if aguas else 0.0
    ct = cpe_telhado(h, b, theta)
    ct.update(cfg.get('cpe_telhado', {}))
    cpe1 = cfg.get('cpe_uma_agua')                 # valor uniforme forcado pelo usuario (versoes antigas)
    cpe1 = None if cpe1 in (None, '') else float(cpe1)
    t8 = cpe_uma_agua(theta)
    if uma_agua and cpe1 is None:              # Revisor vento Q-02: avisa, nao recusa
        if h / b >= 2:
            avisos.append(f'Telhado de uma agua com h/b = {h / b:.2f} >= 2: a Tabela 8 vale para h/b < 2. '
                          'Confira os Cpe (pode informar "cpe_uma_agua").')
        if not 5 <= theta <= 30:
            avisos.append(f'Telhado de uma agua com theta = {theta:.1f} graus fora de 5 a 30: '
                          'Tabela 8 com a linha extrema. Confira os Cpe.')
    zs_tel = np.vstack([u[2] for u in tel]) if tel else None
    z_meio = float((zs_tel[:, 2].min() + zs_tel[:, 2].max()) / 2) if tel else 0.0
    # direcoes do vento: sentido do escoamento
    direcoes = [('V+X', np.array([1.0, 0, 0])), ('V-X', np.array([-1.0, 0, 0])),
                ('V+Y', np.array([0, 1.0, 0])), ('V-Y', np.array([0, -1.0, 0]))]

    def f_uma_agua(kH, kL):
        return lambda P: t8[kH] if P[2] >= z_meio else t8[kL]

    # zonas das figuras das Tabelas 6, 7 e 8, medidas da face de barlavento no sentido do vento
    x_a = min(max(b / 3, a / 4), 2 * h)            # A1B1 (Tab. 6) e EG (Tab. 7), vento ao longo de a
    x_c = min(2 * h, b / 2)                        # C1D1 (Tab. 6), vento ao longo de b
    zonas = dict(x_a=x_a, x_c=x_c)

    def ce_fundo(ce):
        """Ce da metade de sotavento (A3B3, I, J) com vento a 0 grau: notas 3, 3 e 1 das Tabelas 6, 7 e 8."""
        return float(np.interp(a / b, [1.0, 2.0], [ce, -0.2]))

    def em_zonas(w, ini, *trechos):
        """Ce por distancia a partir de ini no sentido w. trechos: (limite, Ce), o ultimo sem limite."""
        def f(P):
            s = float(P @ w) - ini
            return next(ce for lim, ce in trechos if lim is None or s <= lim + 1e-9)
        return f
    casos, por_caso = {}, []
    env = {}                                           # painel -> lista de Ce (numero ou funcao) por direcao
    # uma agua: vento obliquo (Tab. 8, +-45 graus) no telhado; a Tab. 6 so da paredes a 0 e 90 graus, entao
    # as paredes ficam com os Ce do vento perpendicular ao beiral do mesmo lado
    if uma_agua and descidas and cpe1 is None:
        direcoes += [(n_d + ' 45', w) for n_d, w in direcoes if abs(float(descidas[0] @ w)) > 0.5]
    for nome_d, w in direcoes:
        obliquo = nome_d.endswith(' 45')
        ini = float((todos @ w).min())             # face de barlavento
        paralelo_a = abs(w[eixo_a]) > 0.5          # alfa = 0 (vento ao longo da maior dimensao)
        meio = max(float((todos @ w).max()) - ini, a if paralelo_a else b) / 2   # a, b informados: modelo parcial
        coefs = []
        for p, g, cont, papel in usados:
            if papel == 'parede':
                nh = np.array([g['n'][0], g['n'][1], 0.0])
                cpar = np.array([cont[:, 0].mean() - centro[0], cont[:, 1].mean() - centro[1], 0.0])
                if nh @ cpar < 0:
                    nh = -nh                              # normal para fora da edificacao
                nh = nh / (np.linalg.norm(nh) or 1.0)
                if nh @ w < -0.7:
                    sit, cpe = 'barlavento', (cp['C'] if paralelo_a else cp['A'])
                elif nh @ w > 0.7:
                    sit, cpe = 'sotavento', (cp['D'] if paralelo_a else cp['B'])
                else:
                    k1, k2 = ('A1B1', 'A2B2') if paralelo_a else ('C1D1', 'C2D2')
                    if ext:
                        sit, cpe = 'lateral', cp[k1]
                    elif paralelo_a:
                        fundo = ce_fundo(cp[k2])
                        sit = f'lateral ({cp[k1]:+.2f} ate {x_a:.2f} m; {cp[k2]:+.2f}; {fundo:+.2f} na metade final)'
                        cpe = em_zonas(w, ini, (min(x_a, meio), cp[k1]), (meio, cp[k2]), (None, fundo))
                    else:
                        sit = f'lateral ({cp[k1]:+.2f} ate {x_c:.2f} m; {cp[k2]:+.2f})'
                        cpe = em_zonas(w, ini, (x_c, cp[k1]), (None, cp[k2]))
            else:
                nh = next(x[1] for x in aguas if x[0] is p)
                if uma_agua and cpe1 is not None:
                    sit, cpe = 'uma agua (valor informado)', cpe1
                elif uma_agua:
                    dd = 0.0 if nh is None else float(nh @ w)
                    if obliquo:
                        kH, kL = ('45H', '45L') if dd > 0 else ('-45H', '-45L')
                        sit = f'uma agua Tab.8 a={kH[:-1]} (H {t8[kH]:+.2f} / L {t8[kL]:+.2f})'
                        cpe = f_uma_agua(kH, kL)
                    elif dd > 0.5:
                        sit, cpe = f'uma agua Tab.8 a=90 (H {t8["90H"]:+.2f} / L {t8["90L"]:+.2f})', f_uma_agua('90H', '90L')
                    elif dd < -0.5:
                        sit, cpe = f'uma agua Tab.8 a=-90 (H {t8["-90H"]:+.2f} / L {t8["-90L"]:+.2f})', f_uma_agua('-90H', '-90L')
                    else:
                        fundo = ce_fundo(t8['0b']) if paralelo_a else t8['0b']
                        sit = f'uma agua Tab.8 a=0 ({t8["0a"]:+.2f} ate b/2; {t8["0b"]:+.2f}; {fundo:+.2f} na metade final)'
                        cpe = em_zonas(w, ini, (b / 2, t8['0a']), (meio, t8['0b']), (None, fundo))
                elif nh is None or abs(nh @ w) < 0.5:        # vento paralelo a cumeeira
                    if ext:
                        sit, cpe = 'paralelo a cumeeira (EG)', ct['EG']
                    else:
                        fundo = ce_fundo(ct['FH']) if paralelo_a else ct['FH']
                        sit = f'paralelo a cumeeira (EG {ct["EG"]:+.2f} ate {x_a:.2f} m; FH {ct["FH"]:+.2f}; IJ {fundo:+.2f})'
                        cpe = em_zonas(w, ini, (min(x_a, meio), ct['EG']), (meio, ct['FH']), (None, fundo))
                elif nh @ w < 0:
                    sit, cpe = 'agua a barlavento (EF)', ct['EF']
                else:
                    sit, cpe = 'agua a sotavento (GH)', ct['GH']
            coefs.append((p, g, papel, sit, cpe))
            env.setdefault(id(p), []).append(cpe)
        for cpi in cpis:
            nome = f'{nome_d} cpi{cpi:+.1f}'
            linhas = _aplicar_coefs(m, coefs, nome, cpi, q, centro, camadas)
            casos[nome] = {'natureza': 'variavel', 'categoria': 'vento', 'grupo': 'vento'}
            por_caso.append(dict(nome=nome, cpi=cpi, paineis=linhas))
    # ---- casos locais (cpe medio nas faixas de borda) - so vedacoes e seus apoios (barras receptoras)
    barras_locais, info_local = set(), None
    if cfg.get('cpe_medio', True):
        q_loc = pressao_dinamica(float(cfg['V0']), z, cfg.get('categoria', 'IV'), 'A',
                                 float(cfg.get('S1', 1.0)), cfg.get('grupo_S3', GRUPO_S3_PADRAO))[0]
        y_tel = min(h, 0.15 * b)
        d_par = min(0.2 * b, h)
        cm_tel = CPE_MEDIO_UMA_AGUA if uma_agua else cpe_medio_telhado(h, b, theta)
        coefs = []
        for p, g, cont, papel in usados:
            ce_env = _envoltoria(env[id(p)])
            if papel == 'parede':
                nh = np.array([g['n'][0], g['n'][1], 0.0])
                tdir = np.cross(nh / (np.linalg.norm(nh) or 1.0), [0.0, 0.0, 1.0])
                us = cont @ tdir
                f = _f_parede(ce_env, tdir, float(us.min()), float(us.max()), d_par, cp['medio'])
                sit = f'cpe medio {cp["medio"]:+.2f} a {d_par:.2f} m das arestas'
            elif cm_tel is None:
                f, sit = ce_env, 'envoltoria dos Ce (Tab. 7 sem cpe medio)'
            else:
                f = _f_telhado(ce_env, cont, y_tel, cm_tel)
                sit = f'cpe medio {cm_tel:+.2f} na faixa y = {y_tel:.2f} m do contorno'
            coefs.append((p, g, papel, sit, f))
        for cpi in cpis:
            nome = f'VLOC cpi{cpi:+.1f}'
            linhas = _aplicar_coefs(m, coefs, nome, cpi, q_loc, centro, camadas, barras_locais)
            casos[nome] = {'natureza': 'variavel', 'categoria': 'vento', 'grupo': 'vento', 'local': True}
            por_caso.append(dict(nome=nome, cpi=cpi, paineis=linhas, local=True))
        info_local = dict(q=q_loc, y_telhado=y_tel, d_paredes=d_par, cpe_medio_telhado=cm_tel,
                          cpe_medio_paredes=cp['medio'])
    info = dict(modo='paineis', q=q, Vk=Vk, S2=S2, S3=S3, classe=classe, z=z, theta=theta, a=a, b=b, h=h,
                eixo_a='X' if eixo_a == 0 else 'Y', uma_agua=uma_agua, cpe_paredes=cp, cpe_telhado=ct,
                cpe_uma_agua=cpe1, tab8=t8 if uma_agua else None, Linf=0.0, memoria=[], por_caso=por_caso,
                centro=[float(v) for v in centro], local=info_local, barras_locais=sorted(barras_locais),
                zonas=zonas, ext=ext, entrada=_entrada(cfg, cpis), avisos=avisos, z0=float(z0), h_auto=not cfg.get('h'), z_auto=not cfg.get('z'),
                paineis_geo=[dict(id=p.get('id'), nome=p.get('nome', ''), papel=papel, area=float(g['area']),
                                  inclinacao=math.degrees(math.acos(min(1.0, abs(float(g['n'][2]))))),
                                  contorno=[[float(v) for v in pt] for pt in cont])
                             for p, g, cont, papel in usados])
    return casos, info


def _envoltoria(lst):
    """Menor Ce (mais succao) entre as direcoes, ponto a ponto."""
    return lambda P: min(c(P) if callable(c) else c for c in lst)


def _f_parede(ce_env, tdir, umin, umax, d, cmed):
    def f(P):
        u = float(P @ tdir)
        return min(cmed, ce_env(P)) if min(u - umin, umax - u) <= d else ce_env(P)
    return f


def _f_telhado(ce_env, cont, y, cmed):
    return lambda P: min(cmed, ce_env(P)) if _dist_contorno(P, cont) <= y else ce_env(P)


def _aplicar_coefs(m, coefs, nome, cpi, q, centro, camadas, receptoras=None):
    """Aplica (Cpe - cpi) q em cada painel (Cpe numero ou funcao do ponto). Devolve as linhas da memoria."""
    from .paineis import distribuir
    linhas = []
    for p, g, papel, sit, cpe in coefs:
        if callable(cpe):
            c = {'caso': nome, 'valor': 1.0, 'direcao': 'dentro', 'centro': [float(v) for v in centro],
                 'funcao': (lambda cpe: lambda P: (cpe(P) - cpi) * q)(cpe)}
            val = None
        else:
            val = (cpe - cpi) * q                       # kN/m2, > 0 = pressao (para dentro)
            c = {'caso': nome, 'valor': val, 'direcao': 'dentro', 'centro': [float(v) for v in centro]}
        pv = dict(p, cargas=[c])
        cargas, info_p, _ = distribuir(m, pv, camadas)
        for cc in cargas:
            m.carga_barra(cc['caso'], cc['barra'], cc['qi'], cc['qf'], 'global', cc.get('a'), cc.get('b'))
        if receptoras is not None:
            receptoras.update(info_p['receptoras'])
        tot = info_p['cargas'][0]['total_distribuido'] if info_p['cargas'] else 0.0
        if val is None:
            val = tot / info_p['area'] if info_p['area'] else 0.0       # valor medio no painel
        linhas.append(dict(id=p.get('id'), nome=p.get('nome', ''), papel=papel, situacao=sit,
                           cpe=val / q + cpi if q else 0.0, p=val, area=info_p['area'], total=tot,
                           variavel=callable(cpe)))
    return linhas


# =====================================================================================
# MEMORIA DE CALCULO (texto para conferencia): cada valor com a formula, os numeros substituidos e a
# tabela/item da NBR 6123:2023 de onde saiu. Usada no relatorio, no assistente e no _resultado.txt.
# =====================================================================================
GRUPOS_S3_TXT = {1: 'edificacoes essenciais pos-tempestade (Tp = 100 anos)',
                 2: 'aglomeracao > 300 pessoas, escolas, creches (Tp = 75 anos)',
                 3: 'residencias, hoteis, comercio, industrias (Tp = 50 anos)',
                 4: 'sem ocupacao humana: depositos, silos (Tp = 37 anos)',
                 5: 'temporarias / durante a construcao (Tp = 15 anos)'}
FAIXA_HB_TXT = ('h/b <= 1/2', '1/2 < h/b <= 3/2', '3/2 < h/b <= 6')
REGIOES_TXT = {'parede_esq': 'parede esquerda', 'parede_dir': 'parede direita',
               'telhado_esq': 'agua esquerda', 'telhado_dir': 'agua direita'}


def _entrada(cfg, cpis=None):
    """Dados informados pelo usuario, guardados para a memoria de calculo."""
    return dict(V0=float(cfg['V0']), S1=float(cfg.get('S1', 1.0)), categoria=str(cfg.get('categoria', 'IV')).upper(),
                classe=cfg.get('classe', 'auto'), grupo=int(cfg.get('grupo_S3', GRUPO_S3_PADRAO)),
                cpi=list(cpis) if cpis is not None else [float(c) for c in cfg.get('cpi', [0.0, -0.3])], zona=cfg.get('zona', 'intermediaria'),
                assistente=dict(cfg.get('assistente') or {}),
                cpe_paredes_usr=dict(cfg.get('cpe_paredes') or {}), cpe_telhado_usr=dict(cfg.get('cpe_telhado') or {}))


def _n(v, d=2, sinal=False):
    """Numero com virgula decimal (padrao brasileiro)."""
    if v is None:
        return '-'
    t = f'{v:+.{d}f}' if sinal else f'{v:.{d}f}'
    return t.replace('.', ',')


def _linha_tab(chaves, vals, d=2):
    return '  '.join(f'{k}={_n(v, d, True)}' for k, v in zip(chaves, vals))


def _interp_theta(tab, theta):
    """(t0, t1, fator) da interpolacao linear em theta numa tabela {theta: linha}."""
    ths = sorted(tab)
    t = min(max(theta, ths[0]), ths[-1])
    for t0, t1 in zip(ths, ths[1:]):
        if t0 <= t <= t1:
            return t0, t1, (t - t0) / (t1 - t0), t
    return ths[-1], ths[-1], 0.0, t


def _mem_s1(e, L):
    a = e.get('assistente') or {}
    topo = a.get('topografia')
    L.append(f'  2.1 Fator topografico S1 (item 5.2) = {_n(e["S1"], 3)}')
    if topo == 'plano':
        L.append('      terreno plano ou fracamente acidentado (5.2-a): S1 = 1,0')
    elif topo == 'vale':
        L.append('      vale profundo protegido de ventos de qualquer direcao (5.2-c): S1 = 0,9')
    elif topo == 'talude':
        z = a.get('z_talude'); d = a.get('d_talude'); th = a.get('theta_talude')
        L.append(f'      topo de talude/morro (5.2-b, ponto B): z = {_n(float(z or 0))} m, d = {_n(float(d or 0))} m, '
                 f'theta = {_n(float(th or 0), 1)} graus')
        L.append('      S1(z) = 1,0 + (2,5 - z/d) x tg(theta - 3 graus) para 6 <= theta <= 17 graus;'
                 ' 1,0 + (2,5 - z/d) x 0,31 para theta >= 45 graus;')
        L.append('      theta <= 3 graus: S1 = 1,0; interpolacao linear entre as faixas')
    else:
        L.append('      valor informado pelo usuario')


def _mem_s2(e, z, classe, L, rotulo='2.2', z_auto=True):
    cat = e['categoria']
    c = TAB1[cat]
    bm, p = c[classe]
    fr = FR[classe]
    zc = min(max(z, 0.0), c['zg'])
    if cat == 'V':
        zc = max(zc, 10.0)
    S2 = bm * fr * (zc / 10.0) ** p
    L.append(f'  {rotulo} Fator S2 (item 5.3, Tabelas 1 e 2): categoria {cat}, classe {classe}')
    L.append(f'      parametros: b = {_n(bm, 2)}   p = {_n(p, 3)}   Fr = {_n(fr, 2)}   zg = {c["zg"]} m')
    L.append(f'      z = {_n(z)} m ' + ('(maior cota das superficies com vento)' if z_auto else '(informado)')
             + (f' -> usado {_n(zc)} m (categoria V: S2 constante ate 10 m, 5.3.3)' if zc != z else ''))
    L.append(f'      S2 = b x Fr x (z/10)^p = {_n(bm, 2)} x {_n(fr, 2)} x ({_n(zc)}/10)^{_n(p, 3)} = {_n(S2, 3)}')
    return S2


def _mem_classe(e, a, b, z, classe, L):
    if str(e.get('classe', 'auto')).lower() == 'auto':
        mx = max(a, b, z)
        L.append(f'      classe pela maior dimensao da superficie frontal = max(a; b; z) = {_n(mx)} m -> classe {classe} '
                 '(A <= 20 m; B <= 50 m; C > 50 m)')


def _mem_pressao(info, L):
    e = info['entrada']
    L.append('2. VELOCIDADE CARACTERISTICA E PRESSAO DINAMICA (itens 4 e 5)')
    _mem_s1(e, L)
    S2 = _mem_s2(e, info['z'], info['classe'], L, z_auto=info.get('z_auto', True))
    _mem_classe(e, info['a'], info['b'], info['z'], info['classe'], L)
    L.append(f'  2.3 Fator estatistico S3 (Tabela 4): grupo {e["grupo"]} - {GRUPOS_S3_TXT.get(e["grupo"], "")}'
             f' -> S3 = {_n(info["S3"], 2)}')
    Vk = e['V0'] * e['S1'] * S2 * info['S3']
    L.append(f'  2.4 Vk = V0 x S1 x S2 x S3 = {_n(e["V0"], 1)} x {_n(e["S1"], 3)} x {_n(S2, 3)} x {_n(info["S3"], 2)}'
             f' = {_n(Vk, 2)} m/s')
    L.append(f'  2.5 q = 0,613 x Vk^2 = 0,613 x {_n(Vk, 2)}^2 = {_n(0.613 * Vk ** 2, 1)} N/m2 = {_n(info["q"], 3)} kN/m2')


def _mem_tab6(info, L):
    h, a, b = info['h'], info['a'], info['b']
    i = _faixa_hb(h / b)
    ab = a / b
    k = ('A1B1', 'A2B2', 'C', 'D', 'A', 'B', 'C1D1', 'C2D2', 'medio')
    L.append(f'  3.1 Paredes - Tabela 6: h/b = {_n(h)}/{_n(b)} = {_n(h / b, 3)} -> linha "{FAIXA_HB_TXT[i]}";'
             f' a/b = {_n(a)}/{_n(b)} = {_n(ab, 3)}')
    L.append('      alfa = 0 (vento paralelo a "a"): A1B1, A2B2 (laterais), C (barlavento), D (sotavento)')
    L.append('      alfa = 90 (vento perpendicular a "a"): A (barlavento), B (sotavento), C1D1, C2D2 (laterais);'
             ' medio = cpe medio junto as arestas')
    if ab <= 1.5:
        L.append(f'      a/b <= 3/2: {_linha_tab(k, TAB4[i][1])}')
    elif ab >= 2:
        L.append(f'      a/b >= 2:   {_linha_tab(k, TAB4[i][2])}')
    else:
        t = (ab - 1.5) / 0.5
        L.append(f'      a/b = 3/2:  {_linha_tab(k, TAB4[i][1])}')
        L.append(f'      a/b = 2:    {_linha_tab(k, TAB4[i][2])}')
        L.append(f'      interpolacao linear em a/b: fator = ({_n(ab, 3)} - 1,5)/0,5 = {_n(t, 3)}')
    _mem_adotado(info['cpe_paredes'], info['entrada'].get('cpe_paredes_usr') or {}, L)


def _mem_adotado(vals, usr, L, rot='adotado'):
    txt = '  '.join(f'{kk}={_n(v, 2, True)}' + ('*' if kk in usr else '') for kk, v in vals.items())
    L.append(f'      {rot}:   {txt}')
    if usr:
        L.append('      * valor substituido no JSON pelo usuario (nao veio da tabela)')


def _mem_tab7(info, L):
    h, b, th = info['h'], info['b'], info['theta']
    i = _faixa_hb(h / b)
    t0, t1, f, t = _interp_theta(TAB5[i], th)
    k = ('EF', 'GH', 'EG', 'FH')
    L.append(f'  3.2 Telhado duas aguas - Tabela 7: h/b = {_n(h / b, 3)} -> linha "{FAIXA_HB_TXT[i]}";'
             f' theta = {_n(th, 2)} graus (media das aguas)')
    L.append('      alfa = 90: EF = agua a barlavento, GH = agua a sotavento;'
             ' alfa = 0: EG = faixa junto ao oitao de barlavento, FH = demais')
    if t != th:
        L.append(f'      theta fora da tabela: usada a linha extrema theta = {_n(t, 1)}')
    if t0 == t1 or f == 0:
        L.append(f'      theta = {t0}: {_linha_tab(k, TAB5[i][t0])}')
    else:
        L.append(f'      theta = {t0}: {_linha_tab(k, TAB5[i][t0])}')
        L.append(f'      theta = {t1}: {_linha_tab(k, TAB5[i][t1])}')
        L.append(f'      interpolacao linear: fator = ({_n(t, 2)} - {t0})/({t1} - {t0}) = {_n(f, 3)}')
    _mem_adotado(info['cpe_telhado'], info['entrada'].get('cpe_telhado_usr') or {}, L)


def _mem_tab8(info, L):
    th = info['theta']
    t0, t1, f, t = _interp_theta(TAB8, th)
    k = ('90H', '90L', '45H', '45L', '0a', '0b', '-45H', '-45L', '-90H', '-90L')
    L.append(f'  3.2 Telhado uma agua - Tabela 8: theta = {_n(th, 2)} graus')
    L.append('      H = metade alta da agua, L = metade baixa; alfa = 90: vento vindo do lado alto;'
             ' alfa = -90: vindo do lado baixo;')
    L.append('      alfa = 0: vento paralelo ao beiral (0a ate b/2 do oitao de barlavento, 0b no restante)')
    if t != th:
        L.append(f'      theta fora da tabela (5 a 30 graus): usada a linha extrema theta = {_n(t, 0)}')
    if f == 0 or t0 == t1:
        L.append(f'      theta = {t0}: {_linha_tab(k, TAB8[t0])}')
    else:
        L.append(f'      theta = {t0}: {_linha_tab(k, TAB8[t0])}')
        L.append(f'      theta = {t1}: {_linha_tab(k, TAB8[t1])}')
        L.append(f'      interpolacao linear: fator = ({_n(t, 2)} - {t0})/({t1} - {t0}) = {_n(f, 3)}')
    if info.get('cpe_uma_agua') is not None:
        L.append(f'      VALOR INFORMADO NO JSON ("cpe_uma_agua"): Cpe = {_n(info["cpe_uma_agua"], 2, True)}'
                 ' em todas as direcoes (a Tabela 8 NAO foi usada)')
    elif info.get('tab8'):
        L.append('      adotado:   ' + _linha_tab(list(info['tab8']), list(info['tab8'].values())))


def _mem_cpi(e, L, n):
    L.append(f'{n}. COEFICIENTE DE PRESSAO INTERNA Cpi (item 6.2.5): ' + '; '.join(_n(c, 2, True) for c in e['cpi'])
             + ' (informado; cada valor gera um caso)')
    L.append('   Coeficiente resultante em cada superficie: Ce = Cpe - Cpi.'
             ' p = Ce x q. Sinal: (+) pressao, para dentro; (-) succao, para fora.')


def _cab(info, modo_txt):
    e = info['entrada']
    L = ['=' * 100, f'MEMORIA DE CALCULO - VENTO (NBR 6123:2023) - {modo_txt}', '=' * 100,
         '1. DADOS DE ENTRADA',
         f'  V0 = {_n(e["V0"], 1)} m/s (velocidade basica, isopletas da Figura 1 da NBR 6123:2023 = mapa de 1988)',
         '  ATENCAO: conferir V0 no mapa de isopletas pela posicao exata da obra'
         ' (o assistente adota o maior valor da faixa do estado).',
         f'  categoria de rugosidade {e["categoria"]}; classe ' +
         (f'automatica -> {info["classe"]}' if str(e.get('classe', 'auto')).lower() == 'auto' else info['classe'])
         + f'; grupo S3 = {e["grupo"]}',
         f'  edificacao: a = {_n(info["a"])} m (maior dimensao em planta)' +
         (f', ao longo do eixo {info["eixo_a"]}' if info.get('eixo_a') else '') +
         f';  b = {_n(info["b"])} m (menor);  h = {_n(info["h"])} m (altura do beiral);  z = {_n(info["z"])} m (topo)',
         f'  inclinacao do telhado theta = {_n(info["theta"], 2)} graus' + ('  (telhado de UMA agua)' if info.get('uma_agua') else ''),
         f'  zona: {e["zona"]}']
    for a in info.get('avisos') or []:
        L.append(f'  ATENCAO: {a}')
    return L


def memoria(info) -> List[str]:
    """Memoria de calculo completa do vento, passo a passo, para conferencia."""
    if not info.get('entrada'):            # info antigo, sem os dados de entrada
        return ['VENTO - NBR 6123:2023', f'  q = {_n(info.get("q", 0), 3)} kN/m2  (refaca o vento para ver a memoria completa)']
    return _memoria_paineis(info) if info.get('modo') == 'paineis' else _memoria_portico(info)


relatorio = memoria          # nome antigo (calcular.py, servidor.py)


def _memoria_portico(info):
    e, q = info['entrada'], info['q']
    L = _cab(info, 'PORTICO PLANO (XZ)')
    L.append(f'  largura de influencia do portico L = {_n(info["Linf"])} m')
    L.append(f'  base z0 = {_n(info.get("z0", 0))} m (menor cota dos nos);'
             + (' z = maior cota das barras com vento - z0' if info.get('z_auto') else ' z informado'))
    L.append('')
    _mem_pressao(info, L)
    L.append('')
    L.append('3. COEFICIENTES DE PRESSAO EXTERNA Cpe (item 6.1)')
    _mem_tab6(info, L)
    (_mem_tab8 if info.get('uma_agua') else _mem_tab7)(info, L)
    cp, ct = info['cpe_paredes'], info['cpe_telhado']
    ext = info.get('ext', False)
    L.append(f'  3.3 Cpe por situacao (zona {e["zona"]}):')
    if info.get('uma_agua'):
        L.append('      paredes: V90E e V90D = A/B no lado de onde vem o vento e no oposto; V0 = A1B1 ou A2B2, conforme a zona.')
        L.append('      telhado (Tabela 8): vento vindo do lado alto = 90; do lado baixo = -90; V0 = 0a ou 0b, conforme a zona.')
        L.append('      "45" = vento obliquo: telhado pelas colunas de +45 e -45 graus; paredes como no vento a 90 graus'
                 ' (a Tabela 6 nao traz 45 graus).')
    else:
        L.append(f'      V90E (vento vindo da esquerda): parede esq. = A {_n(cp["A"], 2, True)}; parede dir. = B {_n(cp["B"], 2, True)};'
                 f' agua esq. = EF {_n(ct["EF"], 2, True)}; agua dir. = GH {_n(ct["GH"], 2, True)}')
        L.append(f'      V90D (vento vindo da direita):  parede esq. = B {_n(cp["B"], 2, True)}; parede dir. = A {_n(cp["A"], 2, True)};'
                 f' agua esq. = GH {_n(ct["GH"], 2, True)}; agua dir. = EF {_n(ct["EF"], 2, True)}')
        lat, kl = (cp['A1B1'], 'A1B1') if ext else (cp['A2B2'], 'A2B2')
        tl, kt = (ct['EG'], 'EG') if ext else (ct['FH'], 'FH')
        L.append(f'      V0 (longitudinal): paredes = {kl} {_n(lat, 2, True)}; aguas = {kt} {_n(tl, 2, True)}')
    L.append('')
    _mem_cpi(e, L, 4)
    L.append('')
    L.append('5. CARGAS POR REGIAO: w = Ce x q x L  (kN/m, normal a superficie)')
    L.append(f'  {"caso":16s} {"regiao":16s} {"Cpe":>6s} {"Cpi":>6s} {"Ce":>6s} {"p kN/m2":>9s} {"w kN/m":>9s}')
    regs = ('parede_esq', 'parede_dir', 'telhado_esq', 'telhado_dir')
    for nome, cpi, cpes in info['memoria']:
        for reg, cpe in zip(regs, cpes):
            ce = cpe - cpi
            L.append(f'  {nome:16s} {REGIOES_TXT[reg]:16s} {_n(cpe, 2, True):>6s} {_n(cpi, 2, True):>6s} {_n(ce, 2, True):>6s}'
                     f' {_n(ce * q, 4, True):>9s} {_n(ce * q * info["Linf"], 3, True):>9s}')
    L.append(f'  conta: w = Ce x {_n(q, 3)} x {_n(info["Linf"])}')
    cb = info.get('cargas_barras') or []
    if cb:
        L.append('')
        L.append('6. CARGAS APLICADAS NAS BARRAS (sistema global, kN/m; normal para dentro x w)')
        L.append(f'  {"caso":16s} {"regiao":16s} {"qx":>9s} {"qz":>9s}  barras')
        grupos = {}
        for nome, reg, bid, cpe, cpi, qv in cb:
            ch = (nome, reg, round(qv[0], 4) + 0.0, round(qv[2], 4) + 0.0)
            grupos.setdefault(ch, []).append(bid)
        for (nome, reg, qx, qz), bids in grupos.items():
            L += _quebrar(f'  {nome:16s} {REGIOES_TXT[reg]:16s} {_n(qx + 0.0, 3, True):>9s} {_n(qz + 0.0, 3, True):>9s}  ', bids)
    L.append('')
    L.append('CONFERIR os coeficientes com as Tabelas 6 a 8 da NBR 6123:2023 (transcritos no programa).')
    return L


def _memoria_paineis(info):
    e, q = info['entrada'], info['q']
    L = _cab(info, 'PAINEIS DE CARGA (3D)')
    L.append(f'  base da edificacao z0 = {_n(info.get("z0", 0))} m;'
             + (' h = menor cota do telhado - z0' if info.get('h_auto') else ' h informado')
             + ';' + (' z = maior cota dos paineis - z0' if info.get('z_auto') else ' z informado'))
    pg = info.get('paineis_geo') or []
    if pg:
        L.append('  paineis com vento:')
        for p in pg:
            L.append(f'    P{p["id"]} {p["nome"][:24]:24s} {p["papel"]:8s} inclinacao {_n(p["inclinacao"], 1):>5s} graus'
                     f'   area {_n(p["area"], 3)} m2')
    L.append('')
    _mem_pressao(info, L)
    L.append('')
    L.append('3. COEFICIENTES DE PRESSAO EXTERNA Cpe (item 6.1)')
    _mem_tab6(info, L)
    if info.get('uma_agua'):
        _mem_tab8(info, L)
    else:
        _mem_tab7(info, L)
    L.append(f'  3.3 Regra por painel e direcao: parede com normal contra o vento = barlavento'
             ' (A ou C), a favor = sotavento (B ou D), demais = laterais;')
    L.append('      agua com descida contra o vento = EF, a favor = GH, paralela = EG/FH (Tab. 7) ou linhas da Tab. 8.')
    zn = info.get('zonas')
    if info.get('ext'):
        L.append('      zona de extremidade escolhida: Ce de A1B1, C1D1 e EG no painel inteiro.')
    elif zn:
        L.append(f'      zonas a partir da face de barlavento: A1B1 e EG ate max(b/3; a/4) <= 2h = {_n(zn["x_a"])} m;'
                 f' C1D1 ate min(2h; b/2) = {_n(zn["x_c"])} m (figuras das Tabelas 6 e 7);')
        L.append('      vento ao longo de "a": na metade de sotavento (A3B3, I, J), Ce entre o da zona central (a/b = 1) e -0,2 (a/b >= 2).')
    L.append('      V+X = vento soprando no sentido +X (vindo de -X); idem -X, +Y, -Y.')
    if info.get('uma_agua') and any(' 45 ' in c['nome'] for c in info['por_caso']):
        L.append('      "45" = vento obliquo: telhado pelas colunas de +45 e -45 graus da Tabela 8; paredes como no vento a 90 graus'
                 ' (a Tabela 6 nao traz 45 graus).')
    L.append('')
    _mem_cpi(e, L, 4)
    L.append('')
    L.append('5. PRESSAO EM CADA PAINEL: p = (Cpe - Cpi) x q;  total = p x area   (normal ao painel)')
    L.append(f'  q = {_n(q, 3)} kN/m2')
    L.append(f'  {"caso":13s} {"painel":20s} {"situacao":48s} {"Cpe":>6s} {"Cpi":>6s} {"Ce":>6s} {"p kN/m2":>9s}'
             f' {"area m2":>8s} {"total kN":>9s}')
    var = False
    for c in info['por_caso']:
        if c.get('local'):
            continue
        for p in c['paineis']:
            var |= bool(p.get('variavel'))
            L.append(_lin_painel(c, p))
    if var:
        L.append('  ~ = valor medio no painel (Cpe varia por zona das Tabelas 6, 7 e 8)')
    lc = info.get('local')
    if lc:
        L.append('')
        L.append('6. CASOS LOCAIS VLOC - cpe medio junto as arestas (item 6.1.1; so vedacoes e seus apoios)')
        S2a = _mem_s2(e, info['z'], 'A', L, '6.1', info.get('z_auto', True))
        Vka = e['V0'] * e['S1'] * S2a * info['S3']
        L.append(f'      (classe A: elementos de vedacao e suas fixacoes)  Vk = {_n(e["V0"], 1)} x {_n(e["S1"], 3)} x'
                 f' {_n(S2a, 3)} x {_n(info["S3"], 2)} = {_n(Vka, 2)} m/s;  q = 0,613 x {_n(Vka, 2)}^2 = {_n(lc["q"], 3)} kN/m2')
        b, h = info['b'], info['h']
        L.append(f'  6.2 paredes: cpe medio = {_n(lc["cpe_medio_paredes"], 2, True)} (Tabela 6) numa faixa'
                 f' d = min(0,2b; h) = min({_n(0.2 * b)}; {_n(h)}) = {_n(lc["d_paredes"])} m junto as arestas verticais')
        cmt = lc['cpe_medio_telhado']
        if info.get('uma_agua'):
            ori = 'Tabela 8 (envoltoria de H1, H2, L1, L2, He, Le)'
        else:
            i = _faixa_hb(h / b)
            t0, t1, f, t = _interp_theta(CPE_MEDIO_TAB7[i], info['theta'])
            ori = (f'Tabela 7 (envoltoria das colunas de cpe medio, linha "{FAIXA_HB_TXT[i]}", theta {t0}..{t1},'
                   f' fator {_n(f, 3)})')
        L.append(f'  6.3 telhado: cpe medio = {_n(cmt, 2, True) if cmt is not None else "nao tabelado (usa Ce da agua)"}'
                 f' - {ori}')
        L.append(f'      faixa y = min(h; 0,15b) = min({_n(h)}; {_n(0.15 * b)}) = {_n(lc["y_telhado"])} m ao longo do contorno'
                 ' de cada agua')
        L.append('  6.4 fora das faixas: envoltoria (menor Ce) das direcoes. Valores medios por painel:')
        L.append(f'  {"caso":13s} {"painel":20s} {"situacao":48s} {"Cpe":>6s} {"Cpi":>6s} {"Ce":>6s} {"p kN/m2":>9s}'
                 f' {"area m2":>8s} {"total kN":>9s}')
        for c in info['por_caso']:
            if c.get('local'):
                for p in c['paineis']:
                    L.append(_lin_painel(c, p))
        bl = info.get('barras_locais') or []
        if bl:
            L += _quebrar('  barras verificadas com VLOC (receptoras dos paineis): ', bl)
    L.append('')
    L.append('7. DISTRIBUICAO: a pressao de cada painel vai para as barras receptoras por faixa de influencia'
             ' (ver Paineis de carga);')
    L.append('   a soma das cargas nas barras confere com o "total" acima (conferencia de totais do painel).')
    L.append('')
    L.append('Faixas: paredes min(0,2b; h) (Tabela 6, Nota 4); telhado min(h; 0,15b) (figuras das Tabelas 7 e 8).')
    L.append('CONFERIR os coeficientes com as Tabelas 6 a 8 da NBR 6123:2023 (transcritos no programa).')
    return L


def _virg(t):
    import re
    return re.sub(r'(\d)\.(\d)', r'\1,\2', str(t))


def _quebrar(prefixo, itens, largura=100):
    L, lin = [], prefixo
    for k, it in enumerate(itens):
        s = str(it) + (', ' if k < len(itens) - 1 else '')
        if len(lin) + len(s) > largura:
            L.append(lin.rstrip()); lin = ' ' * 4
        lin += s
    L.append(lin)
    return L


def _lin_painel(c, p):
    nm = f'P{p["id"]} {p.get("nome", "")}'[:20]
    med = '~' if p.get('variavel') else ' '
    ce = p['cpe'] - c['cpi']
    return (f'  {c["nome"]:13s} {nm:20s} {_virg(p["situacao"])[:48]:48s} {med}{_n(p["cpe"], 2, True):>5s} {_n(c["cpi"], 2, True):>6s}'
            f' {_n(ce, 2, True):>6s} {_n(p["p"], 4, True):>9s} {_n(p["area"], 3):>8s} {_n(p["total"], 3, True):>9s}')


# =====================================================================================
# MEMORIA ESTRUTURADA (para a memoria ilustrada da interface: web/memoria_vento.js)
# =====================================================================================
def _tab_linhas(tab, theta):
    t0, t1, f, t = _interp_theta(tab, theta)
    if f == 0 or t0 == t1:
        return [[f'theta = {t0}', list(tab[t0])]], None, t
    return [[f'theta = {t0}', list(tab[t0])], [f'theta = {t1}', list(tab[t1])]], \
        dict(var='theta', x=t, x0=t0, x1=t1, fator=f, chaves=sorted(tab)), t


def memoria_dados(info) -> dict:
    """Mesmos passos de memoria(), em dados, para as figuras e tabelas da interface."""
    if not info or not info.get('entrada'):
        return {}
    e = info['entrada']
    a, b, h, z, th = info['a'], info['b'], info['h'], info['z'], info['theta']
    cat, classe = e['categoria'], info['classe']
    c1 = TAB1[cat]
    bm, p = c1[classe]
    fr = FR[classe]
    zc = min(max(z, 0.0), c1['zg'])
    if cat == 'V':
        zc = max(zc, 10.0)
    zmax = max(2 * z, 15.0)
    curva = [[zz, s2(zz, cat, classe)] for zz in np.linspace(0.5, zmax, 40)]
    S2 = bm * fr * (zc / 10.0) ** p
    Vk = e['V0'] * e['S1'] * S2 * info['S3']
    asst = e.get('assistente') or {}
    d = dict(modo=info.get('modo', 'portico'), entrada=e,
             geo=dict(a=a, b=b, h=h, z=z, theta=th, eixo_a=info.get('eixo_a'), uma_agua=bool(info.get('uma_agua')),
                      alto_dir=bool(info.get('alto_dir')),
                      Linf=info.get('Linf', 0.0), zona=e['zona']),
             s1=dict(valor=e['S1'], topo=asst.get('topografia'), z=asst.get('z_talude'), d=asst.get('d_talude'),
                     theta=asst.get('theta_talude')),
             s2=dict(cat=cat, classe=classe, auto=str(e.get('classe', 'auto')).lower() == 'auto', max_dim=max(a, b, z),
                     b=bm, p=p, Fr=fr, zg=c1['zg'], z=z, zc=zc, S2=S2, curva=curva, z_auto=info.get('z_auto', True)),
             s3=dict(grupo=e['grupo'], txt=GRUPOS_S3_TXT.get(e['grupo'], ''), S3=info['S3']),
             Vk=Vk, q=info['q'])
    # Tabela 6
    i = _faixa_hb(h / b)
    ab = a / b
    k6 = ['A1B1', 'A2B2', 'C', 'D', 'A', 'B', 'C1D1', 'C2D2', 'medio']
    if ab <= 1.5:
        lin, itp = [['a/b <= 3/2', list(TAB4[i][1])]], None
    elif ab >= 2:
        lin, itp = [['a/b >= 2', list(TAB4[i][2])]], None
    else:
        lin = [['a/b = 3/2', list(TAB4[i][1])], ['a/b = 2', list(TAB4[i][2])]]
        itp = dict(var='a/b', x=ab, x0=1.5, x1=2.0, fator=(ab - 1.5) / 0.5, chaves=[1.5, 2.0])
    d['tab6'] = dict(faixa=FAIXA_HB_TXT[i], hb=h / b, ab=ab, cols=k6, linhas=lin, interp=itp,
                     adotado=[info['cpe_paredes'][kk] for kk in k6], usr=list((e.get('cpe_paredes_usr') or {}).keys()))
    # Telhado
    if info.get('uma_agua'):
        k8 = ['90H', '90L', '45H', '45L', '0a', '0b', '-45H', '-45L', '-90H', '-90L']
        lin, itp, tu = _tab_linhas(TAB8, th)
        t8 = info.get('tab8') or cpe_uma_agua(th)
        d['tel'] = dict(tabela=8, faixa=None, theta=th, theta_usado=tu, cols=k8, linhas=lin, interp=itp,
                        adotado=[t8[kk] for kk in k8], usr=[], cpe_uma_agua=info.get('cpe_uma_agua'))
    else:
        k7 = ['EF', 'GH', 'EG', 'FH']
        lin, itp, tu = _tab_linhas(TAB5[i], th)
        d['tel'] = dict(tabela=7, faixa=FAIXA_HB_TXT[i], theta=th, theta_usado=tu, cols=k7, linhas=lin, interp=itp,
                        adotado=[info['cpe_telhado'][kk] for kk in k7], usr=list((e.get('cpe_telhado_usr') or {}).keys()))
    q = info['q']
    if d['modo'] == 'portico':
        cp, ct, ext = info['cpe_paredes'], info['cpe_telhado'], info.get('ext', False)
        refs = {'V90E': ('A', 'B', 'EF', 'GH'), 'V90D': ('B', 'A', 'GH', 'EF'),
                'V0': (('A1B1', 'A1B1', 'EG', 'EG') if ext else ('A2B2', 'A2B2', 'FH', 'FH'))}
        if info.get('uma_agua'):                   # colunas da Tabela 8 (H = metade alta)
            lado = lambda k: (k + 'L', k + 'H') if info['alto_dir'] else (k + 'H', k + 'L')
            do_alto, do_baixo = ('V90D', 'V90E') if info['alto_dir'] else ('V90E', 'V90D')
            k0 = '0a' if ext else '0b'
            pr = {sit: r[:2] for sit, r in refs.items()}
            refs = {do_alto: pr[do_alto] + lado('90'), do_baixo: pr[do_baixo] + lado('-90'),
                    do_alto + ' 45': pr[do_alto] + lado('45'), do_baixo + ' 45': pr[do_baixo] + lado('-45'),
                    'V0': pr['V0'] + (k0, k0)}
        regs = ('parede_esq', 'parede_dir', 'telhado_esq', 'telhado_dir')
        casos = []
        for nome, cpi, cpes in info['memoria']:
            sit = nome.rsplit(' cpi', 1)[0]
            casos.append(dict(nome=nome, sit=sit, cpi=cpi, regioes=[
                dict(reg=r, ref=refs.get(sit, ('',) * 4)[k], cpe=c, ce=c - cpi, p=(c - cpi) * q, w=(c - cpi) * q * info['Linf'])
                for k, (r, c) in enumerate(zip(regs, cpes))]))
        d['casos'] = casos
        grupos = {}
        for nome, reg, bid, cpe, cpi, qv in info.get('cargas_barras') or []:
            grupos.setdefault((nome, reg, round(qv[0], 4) + 0.0, round(qv[2], 4) + 0.0), []).append(bid)
        d['cargas_barras'] = [dict(caso=k[0], reg=k[1], qx=k[2], qz=k[3], barras=v) for k, v in grupos.items()]
    else:
        d['paineis'] = info.get('paineis_geo') or []
        d['casos'] = [dict(nome=c['nome'], cpi=c['cpi'], local=bool(c.get('local')),
                           paineis=[dict(id=pp['id'], nome=pp.get('nome', ''), papel=pp['papel'], situacao=_virg(pp['situacao']),
                                         cpe=pp['cpe'], ce=pp['cpe'] - c['cpi'], p=pp['p'], area=pp['area'],
                                         total=pp['total'], variavel=bool(pp.get('variavel')))
                                    for pp in c['paineis']])
                      for c in info['por_caso']]
        lc = info.get('local')
        if lc:
            S2a = s2(z, cat, 'A')
            ta = TAB1[cat]['A']
            zca = max(zc, 10.0) if cat == 'V' else zc
            d['local'] = dict(lc, S2=S2a, b2=ta[0], p2=ta[1], zc=zca, Vk=e['V0'] * e['S1'] * S2a * info['S3'],
                              barras=info.get('barras_locais') or [])
    return d
