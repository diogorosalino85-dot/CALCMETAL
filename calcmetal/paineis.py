"""
Paineis de carga (diafragmas de carregamento): carga por area (kN/m2) num poligono plano definido por
nos do modelo, distribuida nas barras do painel em UMA direcao (telha/painel vencendo o vao entre as
barras receptoras, ex.: terças).

Formato no JSON do modelo:
  "paineis": [{"id": 1, "nome": "agua 1", "nos": [1, 5, 9, 13],
               "receptoras": null | {"camada": "terças"} | {"barras": [86, 102, ...]},
               "cargas": [{"caso": "TELHA", "valor": 0.15, "direcao": "Z" | "normal", "area": "real" | "projetada"}]}]

  - nos: 3 ou mais nos coplanares; o contorno e o poligono convexo que os envolve (pode selecionar
    todos os nos da agua do telhado).
  - receptoras: barras que recebem a carga. null = automatico: barras do plano, dentro do painel,
    paralelas a direcao predominante (maior comprimento total) -> no telhado, as terças (os banzos,
    perpendiculares, ficam de fora: a telha nao apoia neles).
  - direcao "Z": vertical para baixo (valor > 0 = para baixo; peso, sobrecarga).
    direcao "normal": perpendicular ao painel (valor > 0 = pressao, empurrando o painel para baixo;
    valor < 0 = succao). Uso: vento.
  - area "real": valor por m2 da superficie inclinada; "projetada": por m2 de projecao horizontal
    (sobrecarga de cobertura).
  - "distribuicao": 1 (padrao) = uma direcao (telha sobre tercas); 2 = duas direcoes (laje apoiada no
    contorno): cada ponto do painel vai para a barra receptora mais proxima (areas de influencia por
    bissetrizes, como o metodo das charneiras: trapezios e triangulos num painel retangular). Em 2 direcoes
    as receptoras automaticas sao TODAS as barras do plano dentro do painel (vigas do contorno e internas).

Distribuicao: em cada ponto de uma barra receptora, faixa de influencia perpendicular a barra, no plano:
metade da distancia ate a barra receptora vizinha de cada lado; se nao houver barra antes da borda do
painel, a faixa vai ate a borda (beiral / balanco da telha). A carga ao longo da barra e convertida em
carga linear (qi -> qf) com a mesma resultante e o mesmo ponto de aplicacao.
"""
from __future__ import annotations
import math
import numpy as np

TOL_PLANO = 0.02          # m - afastamento maximo de um no ao plano do painel
ANG_PARALELO = 10.0       # graus - barras receptoras "paralelas" a direcao predominante


def _plano(P):
    """Plano medio (centro, normal com nz >= 0, base e1/e2 no plano) e maior afastamento."""
    c = P.mean(axis=0)
    _, sv, vt = np.linalg.svd(P - c)
    n = vt[2]
    if n[2] < 0 or (abs(n[2]) < 1e-12 and (n[1] < 0 or (abs(n[1]) < 1e-12 and n[0] < 0))):
        n = -n
    e1 = vt[0]
    e2 = np.cross(n, e1)
    desvio = float(np.abs((P - c) @ n).max())
    return c, n, e1, e2, desvio


def _casco(p2):
    """Casco convexo 2D (Andrew), anti-horario. p2: lista de (x, y)."""
    pts = sorted(set((round(x, 9), round(y, 9)) for x, y in p2))
    if len(pts) < 3:
        return pts

    def cr(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, hi = [], []
    for p in pts:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 1e-12:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi) >= 2 and cr(hi[-2], hi[-1], p) <= 1e-12:
            hi.pop()
        hi.append(p)
    return lo[:-1] + hi[:-1]


def _dentro(p, poli, tol=1e-6):
    """Ponto dentro (ou na borda) do poligono convexo anti-horario."""
    n = len(poli)
    for i in range(n):
        a, b = poli[i], poli[(i + 1) % n]
        if (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) < -tol * max(1.0, math.dist(a, b)):
            return False
    return True


def _cruza(p, d, a, b):
    """Parametro t (p + t d) onde a reta cruza o segmento ab; None se nao cruza (ou paralelo)."""
    e = (b[0] - a[0], b[1] - a[1])
    den = d[0] * e[1] - d[1] * e[0]
    if abs(den) < 1e-12:
        return None
    w = (a[0] - p[0], a[1] - p[1])
    t = (w[0] * e[1] - w[1] * e[0]) / den
    u = (w[0] * d[1] - w[1] * d[0]) / den
    if -1e-9 <= u <= 1 + 1e-9:
        return t
    return None


def geometria(m, painel):
    """Plano, contorno e barras do painel. Levanta ValueError com mensagem para o usuario."""
    ids = [int(i) for i in painel.get('nos', [])]
    falta = [i for i in ids if i not in m.nos]
    if falta:
        raise ValueError(f'painel {painel.get("id")}: nó(s) {falta} não existem')
    if len(set(ids)) < 3:
        raise ValueError(f'painel {painel.get("id")}: precisa de 3 ou mais nós')
    P = np.array([[m.nos[i].x, m.nos[i].y, m.nos[i].z] for i in ids], float)
    c, n, e1, e2, desvio = _plano(P)
    tam = float(np.ptp(P, axis=0).max())
    if desvio > max(TOL_PLANO, 0.005 * tam):
        raise ValueError(f'painel {painel.get("id")}: os nós não estão num mesmo plano (afastamento de '
                         f'{desvio * 100:.1f} cm). Num telhado de duas águas, crie um painel por água.')
    loc = lambda X: ((X - c) @ e1, (X - c) @ e2)
    poli = _casco([loc(p) for p in P])
    if len(poli) < 3:
        raise ValueError(f'painel {painel.get("id")}: os nós estão alinhados (área nula)')
    area = 0.5 * abs(sum(poli[i][0] * poli[(i + 1) % len(poli)][1] - poli[(i + 1) % len(poli)][0] * poli[i][1]
                         for i in range(len(poli))))
    # no no interior do casco: o usuario provavelmente quis um poligono concavo (Revisor cargas Q-02)
    avisos = []
    internos = [i for i, p in zip(ids, P)
                if min(_seg_dist(loc(p), poli[k], poli[(k + 1) % len(poli)])[0] for k in range(len(poli))) > TOL_BORDA]
    if internos:
        avisos.append(f'painel {painel.get("id")}: nó(s) {internos} ficam no interior do contorno. O painel usa '
                      'sempre o contorno convexo dos nós (um painel côncavo recebe carga também no "vazio"); '
                      'divida-o em painéis convexos (um por retângulo).')
    return dict(c=c, n=n, e1=e1, e2=e2, poli=poli, area=area, loc=loc, avisos=avisos)


def receptoras(m, painel, g, camadas=None, avisos=None):
    """Barras que recebem a carga: no plano, com o ponto medio dentro do painel, e (automatico)
    paralelas a direcao predominante. camadas: {id_barra: nome_camada}.
    avisos (lista): recebe as barras pedidas por id/camada que ficaram de fora, com o motivo."""
    c, n, loc, poli = g['c'], g['n'], g['loc'], g['poli']
    tol = max(TOL_PLANO, 1e-3)
    cand, motivo = [], {}
    for b in m.barras.values():
        A = np.array([m.nos[b.ni].x, m.nos[b.ni].y, m.nos[b.ni].z])
        B = np.array([m.nos[b.nf].x, m.nos[b.nf].y, m.nos[b.nf].z])
        if abs((A - c) @ n) > tol or abs((B - c) @ n) > tol:
            dz = max(abs((A - c) @ n), abs((B - c) @ n))
            motivo[b.id] = f'fora do plano ({dz * 100:.1f} cm)'
            continue
        a2, b2 = loc(A), loc(B)
        if not _dentro(((a2[0] + b2[0]) / 2, (a2[1] + b2[1]) / 2), poli, 1e-4):
            motivo[b.id] = 'fora do contorno'
            continue
        cand.append((b, a2, b2))
    rec = painel.get('receptoras') or {}

    def _avisar(pedidas, origem):           # Revisor cargas Q-01
        if avisos is None:
            return
        fora = [f'{i} ({motivo.get(i, "inexistente")})' for i in sorted(pedidas) if i not in {x[0].id for x in cand}]
        if fora:
            avisos.append(f'painel {painel.get("id")}: barra(s) {origem} não usada(s): {", ".join(fora)}')
    if rec.get('barras'):
        quer = {int(i) for i in rec['barras']}
        _avisar(quer, 'escolhida(s)')
        return [x for x in cand if x[0].id in quer], []
    if rec.get('camada'):
        cm = rec['camada']
        _avisar({i for i, v in (camadas or {}).items() if v == cm}, f'da camada "{cm}"')
        return [x for x in cand if (camadas or {}).get(x[0].id) == cm], []
    if duas_direcoes(painel):
        return cand, []
    # automatico: direcao com maior comprimento total
    if not cand:
        return [], []
    def ang(x):
        return math.degrees(math.atan2(x[2][1] - x[1][1], x[2][0] - x[1][0])) % 180.0
    pesos = {}
    for x in cand:
        a = ang(x)
        Lx = math.dist(x[1], x[2])
        for y in cand:
            dd = abs(ang(y) - a) % 180.0
            if min(dd, 180 - dd) <= ANG_PARALELO:
                pesos[x[0].id] = pesos.get(x[0].id, 0.0) + math.dist(y[1], y[2])
    ref = max(cand, key=lambda x: pesos[x[0].id])
    a0 = ang(ref)
    sim, nao = [], []
    for x in cand:
        dd = abs(ang(x) - a0) % 180.0
        (sim if min(dd, 180 - dd) <= ANG_PARALELO else nao).append(x)
    return sim, [x[0].id for x in nao]


def _largura2(p, d, segs, proprio, poli):
    """Faixa de influencia no ponto p (2D) na direcao d (unitario, perpendicular a barra):
    (largura para o lado +d, largura para o lado -d)."""
    if not _dentro(p, poli, 1e-6):
        return 0.0, 0.0
    w = []
    for s in (1.0, -1.0):
        dd = (d[0] * s, d[1] * s)
        borda = min((t for i in range(len(poli)) if (t := _cruza(p, dd, poli[i], poli[(i + 1) % len(poli)])) is not None
                     and t > 1e-9), default=0.0)
        viz = min((t for k, (a, b) in enumerate(segs) if k != proprio and (t := _cruza(p, dd, a, b)) is not None
                   and t > 1e-6), default=math.inf)
        w.append(viz / 2 if viz <= borda + 1e-6 else borda)  # barra vizinha antes da borda (ou sobre ela)
    return w[0], w[1]


def _largura(p, d, segs, proprio, poli):
    """Faixa de influencia total no ponto p (2D) na direcao d."""
    return sum(_largura2(p, d, segs, proprio, poli))


TOL_BORDA = 0.01         # m: no ou barra sobre o lado do contorno
NSUB_FAIXA = 24          # subdivisoes da faixa de influencia quando o valor varia no painel
NGRADE_2D = 80           # pontos por lado da grade na distribuicao em 2 direcoes
TRECHOS_2D = 8           # trechos de carga linear por barra (2 direcoes)


def duas_direcoes(painel):
    return str(painel.get('distribuicao', 1)).strip().lower() in ('2', 'duas', 'bidirecional', '2d')


def _seg_dist(p, a, b):
    """(distancia, parametro 0..1) do ponto p ao segmento ab (2D)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 < 1e-18 else min(1.0, max(0.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy), t


def _grade_2d(g, rec):
    """Pontos da grade dentro do painel com peso (m2) e a barra receptora mais proxima.
    Retorna lista (ponto2d, peso, indice_barra, parametro_t)."""
    poli = g['poli']
    xs, ys = [q[0] for q in poli], [q[1] for q in poli]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    hx, hy = (x1 - x0) / NGRADE_2D, (y1 - y0) / NGRADE_2D
    pts = []
    for i in range(NGRADE_2D):
        for j in range(NGRADE_2D):
            p = (x0 + (i + 0.5) * hx, y0 + (j + 0.5) * hy)
            if _dentro(p, poli, 1e-9):
                best = min(((*_seg_dist(p, a2, b2), k) for k, (_, a2, b2) in enumerate(rec)), key=lambda v: v[0])
                pts.append((p, best[2], best[1]))
    if not pts:
        return []
    w = g['area'] / len(pts)             # peso igual; soma = area exata do poligono
    return [(p, w, k, t) for p, k, t in pts]


def _integra_faixa(f, g, p, d, wp, wm):
    """Integral de f (kN/m2, funcao do ponto 3D) na faixa perpendicular a barra: de -wm a +wp."""
    tot = wp + wm
    if tot <= 0:
        return 0.0
    h = tot / NSUB_FAIXA
    acc = 0.0
    for i in range(NSUB_FAIXA):
        t = -wm + (i + 0.5) * h
        x2, y2 = p[0] + d[0] * t, p[1] + d[1] * t
        acc += f(g['c'] + x2 * g['e1'] + y2 * g['e2']) * h
    return acc


def distribuir(m, painel, camadas=None, amostras=21):
    """Cargas lineares por barra para cada carga do painel.
    Retorna (lista de dict(caso, barra, qi, qf) em kN/m globais, resumo, avisos)."""
    g = geometria(m, painel)
    avisos = list(g.get('avisos') or [])
    rec, ignoradas = receptoras(m, painel, g, camadas, avisos)
    if not rec:
        raise ValueError(f'painel {painel.get("id")}: nenhuma barra receptora dentro do painel '
                         f'(confira a camada / as barras escolhidas)')
    segs = [(a2, b2) for _, a2, b2 in rec]
    n = g['n']
    if duas_direcoes(painel):
        return _distribuir_2d(m, painel, g, rec, avisos)
    # larguras de influencia em pontos ao longo de cada barra (geometria; independem da carga)
    larg = []
    for k, (b, a2, b2) in enumerate(rec):
        L2 = math.dist(a2, b2)
        u = ((b2[0] - a2[0]) / L2, (b2[1] - a2[1]) / L2)
        d = (-u[1], u[0])
        s = np.linspace(0.0, 1.0, amostras)
        pts = [(a2[0] + (b2[0] - a2[0]) * t, a2[1] + (b2[1] - a2[1]) * t) for t in s]
        w2 = np.array([_largura2(p, d, segs, k, g['poli']) for p in pts])
        larg.append((b, L2, s, w2.sum(axis=1), (pts, d, w2)))
    area_dist = sum(np.trapezoid(w, s * L2) for _, L2, s, w, _ in larg)
    if abs(area_dist - g['area']) > 0.02 * g['area']:
        avisos.append(f'painel {painel.get("id")}: área distribuída ({area_dist:.2f} m²) difere da área do painel '
                      f'({g["area"]:.2f} m²) — confira se as barras receptoras cobrem o painel')
    nz = abs(n[2])
    out, resumo = [], []
    for c in painel.get('cargas', []):
        v = float(c.get('valor') or 0.0)
        if not v or not c.get('caso'):
            continue
        dirc = c.get('direcao', 'Z')
        proj = c.get('area', 'real') == 'projetada'
        if dirc == 'normal':
            vet = -n                     # valor > 0 = pressao (empurra o painel contra a estrutura)
            fator = 1.0
        elif dirc == 'dentro':           # vento: valor > 0 = pressao para dentro da edificacao (centro)
            ct = np.array(c.get('centro') or g['c'], float)
            vet = n if (ct - g['c']) @ n > 0 else -n
            fator = 1.0
        else:
            vet = np.array([0.0, 0.0, -1.0])
            fator = 1.0
        if proj:
            fator *= nz                  # kN/m2 de projecao horizontal -> por m2 de superficie
        total = 0.0
        fz = c.get('funcao')             # uso interno (vento): valor variavel no painel, f(ponto 3D) -> kN/m2
        for b, L2, s, w, (pts, d, w2) in larg:
            x = s * L2
            if fz is None:
                q = v * fator * w        # kN/m ao longo da barra
            else:                        # integra f ao longo da faixa de influencia (perpendicular a barra)
                q = np.array([fator * _integra_faixa(fz, g, p, d, wp, wm) for p, (wp, wm) in zip(pts, w2)])
            F = float(np.trapezoid(q, x))
            Mo = float(np.trapezoid(q * x, x))
            total += F
            if np.abs(q).max() < 1e-12:
                continue
            qf = 6 * (Mo - F * L2 / 3) / L2**2
            qi = 2 * F / L2 - qf
            if fz is not None and np.abs(q - (qi + (qf - qi) * s)).max() > 0.05 * np.abs(q).max():
                # valor em degraus ao longo da barra (zonas do vento): um trecho linear a cada duas amostras
                for i in range(0, len(x) - 1, 2):
                    xx, qq = x[i:i + 3] - x[i], q[i:i + 3]
                    h = float(xx[-1])
                    Ft, Mt = float(np.trapezoid(qq, xx)), float(np.trapezoid(qq * xx, xx))
                    q2 = 6 * (Mt - Ft * h / 3) / h**2
                    q1 = 2 * Ft / h - q2
                    out.append(dict(caso=c['caso'], barra=b.id, qi=[float(t) for t in q1 * vet],
                                    qf=[float(t) for t in q2 * vet], painel=painel.get('id'),
                                    a=float(x[i]), b=float(x[i] + h)))
                continue
            out.append(dict(caso=c['caso'], barra=b.id, qi=[float(t) for t in qi * vet],
                            qf=[float(t) for t in qf * vet], painel=painel.get('id')))
        esperado = v * fator * g['area'] if fz is None else total
        resumo.append(dict(caso=c['caso'], valor=v, direcao=dirc, area_tipo='projetada' if proj else 'real',
                           total_esperado=esperado, total_distribuido=total))
    info = dict(id=painel.get('id'), nome=painel.get('nome', ''), area=g['area'], area_projetada=g['area'] * nz,
                inclinacao=math.degrees(math.acos(min(1.0, nz))), receptoras=[b.id for b, *_ in rec],
                ignoradas=ignoradas, contorno=[list(g['c'] + p[0] * g['e1'] + p[1] * g['e2']) for p in g['poli']],
                cargas=resumo)
    return out, info, avisos


def _vetor_e_fator(c, g):
    n = g['n']
    dirc = c.get('direcao', 'Z')
    if dirc == 'normal':
        vet = -n
    elif dirc == 'dentro':
        ct = np.array(c.get('centro') or g['c'], float)
        vet = n if (ct - g['c']) @ n > 0 else -n
    else:
        vet = np.array([0.0, 0.0, -1.0])
    fator = abs(n[2]) if c.get('area', 'real') == 'projetada' else 1.0
    return vet, fator


def _distribuir_2d(m, painel, g, rec, avisos):
    """Distribuicao em 2 direcoes: cada ponto vai para a barra mais proxima; a carga de cada barra vira
    um trapezio linear (qi -> qf) com a mesma resultante e o mesmo ponto de aplicacao."""
    poli = g['poli']
    sem = []                                  # Revisor cargas Q-03: lado do contorno sem barra receptora
    for k in range(len(poli)):
        a, b = poli[k], poli[(k + 1) % len(poli)]
        if not any(_seg_dist(a2, a, b)[0] <= TOL_BORDA and _seg_dist(b2, a, b)[0] <= TOL_BORDA for _, a2, b2 in rec):
            sem.append(k + 1)
    if sem:
        avisos.append(f'painel {painel.get("id")}: lado(s) {sem} do contorno sem barra receptora: a carga desse '
                      'lado vai para a barra mais próxima, mesmo longe. Confira as receptoras.')
    grade = _grade_2d(g, rec)
    Ls = [math.dist(a2, b2) for _, a2, b2 in rec]
    out, resumo = [], []
    for c in painel.get('cargas', []):
        v = float(c.get('valor') or 0.0)
        if not v or not c.get('caso'):
            continue
        vet, fator = _vetor_e_fator(c, g)
        fz = c.get('funcao')
        # por barra: TRECHOS_2D trechos, cada um com carga linear de mesma resultante e mesmo centro
        # (reproduz triangulos e trapezios: o momento no vao nao fica subestimado)
        nt = TRECHOS_2D
        F = np.zeros((len(rec), nt)); Mo = np.zeros((len(rec), nt))
        for p, w, k, t in grade:
            val = v if fz is None else fz(g['c'] + p[0] * g['e1'] + p[1] * g['e2'])
            dF = val * fator * w
            j = min(nt - 1, int(t * nt))
            F[k, j] += dF; Mo[k, j] += dF * (t * nt - j) * Ls[k] / nt
        total = 0.0
        for k, (b, a2, b2) in enumerate(rec):
            if abs(F[k]).sum() < 1e-12:
                continue
            h = Ls[k] / nt
            for j in range(nt):
                if abs(F[k, j]) < 1e-12:
                    continue
                qf = 6 * (Mo[k, j] - F[k, j] * h / 3) / h**2
                qi = 2 * F[k, j] / h - qf
                out.append(dict(caso=c['caso'], barra=b.id, qi=[float(x) for x in qi * vet],
                                qf=[float(x) for x in qf * vet], painel=painel.get('id'), a=j * h, b=(j + 1) * h))
            total += float(F[k].sum())
        esperado = v * fator * g['area'] if fz is None else total
        resumo.append(dict(caso=c['caso'], valor=v, direcao=c.get('direcao', 'Z'),
                           area_tipo='projetada' if c.get('area') == 'projetada' else 'real',
                           total_esperado=esperado, total_distribuido=total))
    nz = abs(g['n'][2])
    info = dict(id=painel.get('id'), nome=painel.get('nome', ''), area=g['area'], area_projetada=g['area'] * nz,
                inclinacao=math.degrees(math.acos(min(1.0, nz))), receptoras=[b.id for b, *_ in rec],
                ignoradas=[], contorno=[list(g['c'] + p[0] * g['e1'] + p[1] * g['e2']) for p in g['poli']],
                cargas=resumo, distribuicao=2)
    return out, info, avisos


def aplicar(m, d):
    """Gera as cargas distribuidas dos paineis do modelo (dict JSON d) em m.cargas_dist."""
    pans = d.get('paineis') or []
    m.info_paineis, m.avisos_paineis = [], []
    if not pans:
        return
    camadas = {int(b['id']): b.get('camada') for b in d.get('barras', [])}
    for p in pans:
        cargas, info, avisos = distribuir(m, p, camadas)
        for c in cargas:
            m.carga_barra(c['caso'], c['barra'], c['qi'], c['qf'], 'global', c.get('a'), c.get('b'))
        m.info_paineis.append(info)
        m.avisos_paineis.extend(avisos)
