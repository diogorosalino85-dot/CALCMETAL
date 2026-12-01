"""
Secoes transversais: motor de propriedades geometricas + construtores por tipo de perfil.

Sistema da secao (plano y-z, mesmo do eixo local da barra com beta=0):
  z = vertical (altura do perfil, alma na direcao z),  y = horizontal.
Entradas em mm; saidas em m (A m2, I/J m4, Cw m6, W m3).

Formados a frio (NBR 6355): modelo de parede fina pela linha media, cantos arredondados
com raio interno ri (padrao ri = t), discretizados em arcos.
Laminados/soldados: composicao de retangulos (sem raios de concordancia), ou valores de
catalogo quando importados (ver ferramentas/importar_catalogo_mcalc.py).

Propriedades devolvidas nos EIXOS PRINCIPAIS (y', z'); alpha = rotacao (graus) dos eixos
principais em relacao aos geometricos. A analise usa beta_total = beta + alpha.
"""
from __future__ import annotations
import json, math, os, re
from typing import List, Optional, Sequence, Tuple
import numpy as np

from .modelo import Secao

RHO_ACO = 7850.0          # kg/m3
FATOR_RI = 1.0            # raio interno = FATOR_RI * t  (NBR 6355)
NSEG_ARCO = 8
_CATALOGO = None
_DIR_DADOS = os.path.join(os.path.dirname(__file__), 'dados')


# =====================================================================================
# Geometria: arredondamento de cantos
# =====================================================================================
def arredondar(pts, rm, fechado=False, nseg=NSEG_ARCO):
    """Substitui cada canto interno da poligonal por um arco de raio rm (linha media)."""
    pts = [np.asarray(p, float) for p in pts]
    n = len(pts)
    if rm <= 0:
        return np.array(pts)
    out = []
    for i in range(n):
        p = pts[i]
        if not fechado and (i == 0 or i == n - 1):
            out.append(p); continue
        a, c = pts[i - 1], pts[(i + 1) % n]
        d1 = (p - a) / np.linalg.norm(p - a)
        d2 = (c - p) / np.linalg.norm(c - p)
        giro = math.acos(max(-1.0, min(1.0, float(d1 @ d2))))
        if giro < 1e-6:
            out.append(p); continue
        tl = rm * math.tan(giro / 2)
        lim = 0.5 * min(np.linalg.norm(p - a), np.linalg.norm(c - p))
        r = rm if tl <= lim else lim / math.tan(giro / 2)
        tl = min(tl, lim)
        sgn = 1.0 if (d1[0] * d2[1] - d1[1] * d2[0]) > 0 else -1.0
        t1 = p - d1 * tl
        centro = t1 + sgn * np.array([-d1[1], d1[0]]) * r
        a0 = math.atan2(*(t1 - centro)[::-1])
        for k in range(nseg + 1):
            ang = a0 + sgn * giro * k / nseg
            out.append(centro + r * np.array([math.cos(ang), math.sin(ang)]))
    return np.array(out)


# =====================================================================================
# Motor de parede fina
# =====================================================================================
class Cadeia:
    """Poligonal de linha media com espessura (escalar ou por segmento)."""
    def __init__(self, pts, t, fechada=False):
        self.pts = np.asarray(pts, float)
        nseg = len(self.pts) if fechada else len(self.pts) - 1
        self.t = np.full(nseg, t, float) if np.isscalar(t) else np.asarray(t, float)
        self.fechada = fechada

    def segmentos(self):
        P = self.pts
        idx = list(range(len(P) - 1)) + ([len(P) - 1] if self.fechada else [])
        for k, i in enumerate(idx):
            p1, p2 = P[i], P[(i + 1) % len(P)]
            L = float(np.linalg.norm(p2 - p1))
            if L > 1e-12:
                yield p1, p2, self.t[k], L


def _int2(f1, f2, g1, g2, tL):
    """Integral exata de f*g (lineares) num segmento: tL/6 (2f1g1 + f1g2 + f2g1 + 2f2g2)."""
    return tL / 6 * (2 * f1 * g1 + f1 * g2 + f2 * g1 + 2 * f2 * g2)


def parede_fina(cadeias: Sequence[Cadeia], setorial=True):
    segs = [s for c in cadeias for s in c.segmentos()]
    A = sum(t * L for _, _, t, L in segs)
    yc = sum(t * L * (p1[0] + p2[0]) / 2 for p1, p2, t, L in segs) / A
    zc = sum(t * L * (p1[1] + p2[1]) / 2 for p1, p2, t, L in segs) / A
    Iyy = Izz = Iyz = 0.0                    # Iyy = int z2 ; Izz = int y2 ; Iyz = int yz
    for p1, p2, t, L in segs:
        y1, z1, y2, z2 = p1[0] - yc, p1[1] - zc, p2[0] - yc, p2[1] - zc
        tL = t * L
        Iyy += _int2(z1, z2, z1, z2, tL)
        Izz += _int2(y1, y2, y1, y2, tL)
        Iyz += _int2(y1, y2, z1, z2, tL)
    # torcao
    J = 0.0
    for c in cadeias:
        if c.fechada:
            P = c.pts
            Am = 0.5 * abs(np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1]))
            J += 4 * Am**2 / sum(L / t for _, _, t, L in c.segmentos())
        else:
            J += sum(L * t**3 / 3 for _, _, t, L in c.segmentos())
    # centro de cisalhamento e Cw (uma cadeia aberta)
    ysc, zsc, Cw = yc, zc, 0.0
    abertas = [c for c in cadeias if not c.fechada]
    if setorial and len(cadeias) == 1 and abertas:
        c = abertas[0]
        P = c.pts - [yc, zc]
        w = np.zeros(len(P))
        for i in range(len(P) - 1):
            w[i + 1] = w[i] + P[i, 0] * P[i + 1, 1] - P[i + 1, 0] * P[i, 1]
        Iwy = Iwz = 0.0
        tl = list(c.segmentos())
        for i, (p1, p2, t, L) in enumerate(tl):
            Iwy += _int2(w[i], w[i + 1], P[i, 0], P[i + 1, 0], t * L)
            Iwz += _int2(w[i], w[i + 1], P[i, 1], P[i + 1, 1], t * L)
        M = np.array([[-Iyz, Izz], [-Iyy, Iyz]])
        ys, zs = np.linalg.solve(M, [-Iwy, -Iwz]) if abs(np.linalg.det(M)) > 1e-30 else (0.0, 0.0)
        ws = w - ys * P[:, 1] + zs * P[:, 0]
        wm = sum(t * L * (ws[i] + ws[i + 1]) / 2 for i, (_, _, t, L) in enumerate(tl)) / A
        ws -= wm
        Cw = sum(_int2(ws[i], ws[i + 1], ws[i], ws[i + 1], t * L) for i, (_, _, t, L) in enumerate(tl))
        ysc, zsc = yc + ys, zc + zs
    # fibras extremas (pontos da linha media +- t/2 na normal)
    fibras = []
    for p1, p2, t, L in segs:
        d = (p2 - p1) / L
        nrm = np.array([-d[1], d[0]]) * t / 2
        fibras += [p1 + nrm, p1 - nrm, p2 + nrm, p2 - nrm]
    return _finalizar(A, yc, zc, Iyy, Izz, Iyz, J, Cw, ysc, zsc, np.array(fibras))


def _finalizar(A, yc, zc, Iyy, Izz, Iyz, J, Cw, ysc, zsc, fibras):
    if abs(Iyz) <= 1e-9 * (Iyy + Izz):
        th = 0.0
    elif abs(Izz - Iyy) < 1e-14:
        th = math.copysign(math.pi / 4, Iyz)
    else:
        th = 0.5 * math.atan(2 * Iyz / (Izz - Iyy))
    c, s = math.cos(th), math.sin(th)
    I1 = Iyy * c * c + Izz * s * s - 2 * Iyz * s * c        # em torno de y'
    I2 = Iyy * s * s + Izz * c * c + 2 * Iyz * s * c        # em torno de z'
    if th != 0.0 and I1 < I2:                               # eixos inclinados: y' = eixo forte
        th += -math.pi / 2 if th > 0 else math.pi / 2
        c, s = math.cos(th), math.sin(th)
        I1, I2 = I2, I1
    rot = lambda y, z: (y * c + z * s, -y * s + z * c)
    fy, fz = rot(fibras[:, 0] - yc, fibras[:, 1] - zc)
    y0, z0 = rot(ysc - yc, zsc - zc)
    ry, rz = math.sqrt(I1 / A), math.sqrt(I2 / A)
    return dict(A=A, Iy=I1, Iz=I2, J=J, Cw=Cw, alpha=math.degrees(th),
                Wy=I1 / np.abs(fz).max(), Wz=I2 / np.abs(fy).max(), ry=ry, rz=rz,
                y0=y0, z0=z0, r0=math.sqrt(ry**2 + rz**2 + y0**2 + z0**2),
                yc=yc, zc=zc, Iyy_geo=Iyy, Izz_geo=Izz, Iyz_geo=Iyz)


def retangulos(rets, J=None, Cw=0.0, sc=None):
    """Composicao de retangulos (ymin, ymax, zmin, zmax) - perfis laminados/soldados/macicos."""
    A = sum((r[1] - r[0]) * (r[3] - r[2]) for r in rets)
    yc = sum((r[1] - r[0]) * (r[3] - r[2]) * (r[0] + r[1]) / 2 for r in rets) / A
    zc = sum((r[1] - r[0]) * (r[3] - r[2]) * (r[2] + r[3]) / 2 for r in rets) / A
    Iyy = Izz = Iyz = 0.0
    for y0, y1, z0, z1 in rets:
        b, h = y1 - y0, z1 - z0
        a = b * h
        dy, dz = (y0 + y1) / 2 - yc, (z0 + z1) / 2 - zc
        Iyy += b * h**3 / 12 + a * dz**2
        Izz += h * b**3 / 12 + a * dy**2
        Iyz += a * dy * dz
    if J is None:
        J = 0.0
        for y0, y1, z0, z1 in rets:
            lo, cu = max(y1 - y0, z1 - z0), min(y1 - y0, z1 - z0)
            J += lo * cu**3 * (1 / 3 - 0.21 * cu / lo * (1 - cu**4 / (12 * lo**4)))
    ysc, zsc = sc if sc else (yc, zc)
    fib = np.array([[r[i], r[j]] for r in rets for i in (0, 1) for j in (2, 3)])
    return _finalizar(A, yc, zc, Iyy, Izz, Iyz, J, Cw, ysc, zsc, fib)


def _secao(nome, p, tipo, dims, cadeias=None, fonte='calculado (parede fina)', contorno=None):
    keys = ('A', 'Iy', 'Iz', 'J', 'Cw', 'alpha', 'Wy', 'Wz', 'ry', 'rz', 'y0', 'z0', 'r0', 'yc', 'zc')
    p.setdefault('yc', 0.0); p.setdefault('zc', 0.0)
    s = Secao(nome, **{k: float(p[k]) for k in keys})
    s.massa = s.A * RHO_ACO
    s.tipo, s.dims, s.fonte = tipo, list(dims), fonte
    if cadeias is not None:
        s.geometria = [{'pts': c.pts.tolist(), 't': c.t.tolist(), 'fechada': c.fechada} for c in cadeias]
    if contorno is not None:
        s.geometria = contorno
    return s


# =====================================================================================
# Construtores - formados a frio (dimensoes externas em mm, como na NBR 6355)
# =====================================================================================
def _mm(*v):
    return [x / 1000.0 for x in v]


def _rm(t, ri):
    return (FATOR_RI * t if ri is None else ri) + t / 2


def u_simples(nome, bw, bf, t, ri=None):
    bw, bf, t = _mm(bw, bf, t); ri = None if ri is None else ri / 1000
    h, b = bw - t, bf - t / 2
    pts = arredondar([(b, h / 2), (0, h / 2), (0, -h / 2), (b, -h / 2)], _rm(t, ri))
    c = [Cadeia(pts, t)]
    return _secao(nome, parede_fina(c), 'U', (bw, bf, t), c)


def u_enrijecido(nome, bw, bf, D, t, ri=None):
    bw, bf, D, t = _mm(bw, bf, D, t); ri = None if ri is None else ri / 1000
    h, b, d = bw - t, bf - t, D - t / 2
    pts = arredondar([(b, h / 2 - d), (b, h / 2), (0, h / 2), (0, -h / 2), (b, -h / 2), (b, -h / 2 + d)],
                     _rm(t, ri))
    c = [Cadeia(pts, t)]
    return _secao(nome, parede_fina(c), 'Ue', (bw, bf, D, t), c)


def cartola(nome, bw, bf, D, t, ri=None):
    """Cartola (Cr): bw = altura, bf = mesa superior, D = abas inferiores (para fora)."""
    bw, bf, D, t = _mm(bw, bf, D, t); ri = None if ri is None else ri / 1000
    h, a, d = bw - t, (bf - t) / 2, D - t / 2
    pts = arredondar([(-a - d, -h / 2), (-a, -h / 2), (-a, h / 2), (a, h / 2), (a, -h / 2), (a + d, -h / 2)],
                     _rm(t, ri))
    c = [Cadeia(pts, t)]
    return _secao(nome, parede_fina(c), 'Cr', (bw, bf, D, t), c)


def z_enrijecido(nome, bw, bf, D, t, ang_enrij=90.0, bf2=None, D2=None, ri=None):
    """Z enrijecido (Ze): mesa superior para +y, inferior para -y. ang_enrij = angulo
    entre enrijecedor e mesa (90 = perpendicular)."""
    bf2 = bf if bf2 is None else bf2
    D2 = D if D2 is None else D2
    bw, bf, bf2, D, D2, t = _mm(bw, bf, bf2, D, D2, t); ri = None if ri is None else ri / 1000
    h = bw - t
    b1 = bf - t / 2 - (t / 2 if D > 0 else 0)
    b2 = bf2 - t / 2 - (t / 2 if D2 > 0 else 0)
    a = math.radians(ang_enrij)
    d1, d2 = D - t / 2, D2 - t / 2
    pts = []
    if D > 0:
        pts.append((b1 - d1 * math.cos(a), h / 2 - d1 * math.sin(a)))
    pts += [(b1, h / 2), (0, h / 2), (0, -h / 2), (-b2, -h / 2)]
    if D2 > 0:
        pts.append((-b2 + d2 * math.cos(a), -h / 2 + d2 * math.sin(a)))
    c = [Cadeia(arredondar(pts, _rm(t, ri)), t)]
    return _secao(nome, parede_fina(c), 'Ze' if D > 0 else 'Z', (bw, bf, D, t, ang_enrij), c)


def cantoneira_ff(nome, b1, t, b2=None, ri=None):
    """Cantoneira formada a frio (abas iguais ou desiguais). Aba b1 vertical, b2 horizontal."""
    b2 = b1 if b2 is None else b2
    b1, b2, t = _mm(b1, b2, t); ri = None if ri is None else ri / 1000
    pts = arredondar([(0, b1 - t / 2), (0, 0), (b2 - t / 2, 0)], _rm(t, ri))
    c = [Cadeia(pts, t)]
    return _secao(nome, parede_fina(c), 'L', (b1, b2, t), c)


def tubo_retangular(nome, h, b, t, ri=None):
    """Tubo retangular / BOX formado a frio, h = altura (z), b = largura (y)."""
    h, b, t = _mm(h, b, t); ri = None if ri is None else ri / 1000
    a, c_ = (b - t) / 2, (h - t) / 2
    pts = arredondar([(a, c_), (-a, c_), (-a, -c_), (a, -c_)], _rm(t, ri), fechado=True)
    c = [Cadeia(pts, t, fechada=True)]
    p = parede_fina(c)
    p['Cw'] = 0.0
    return _secao(nome, p, 'TR', (h, b, t), c)


def tubo_circular(nome, d, t):
    d, t = _mm(d, t)
    di = d - 2 * t
    A = math.pi * (d**2 - di**2) / 4
    I = math.pi * (d**4 - di**4) / 64
    r = math.sqrt(I / A)
    p = dict(A=A, Iy=I, Iz=I, J=2 * I, Cw=0.0, alpha=0.0, Wy=2 * I / d, Wz=2 * I / d, ry=r, rz=r,
             y0=0.0, z0=0.0, r0=math.sqrt(2) * r)
    ang = np.linspace(0, 2 * np.pi, 49)[:-1]
    rm = (d - t) / 2
    geo = [{'pts': np.c_[rm * np.cos(ang), rm * np.sin(ang)].tolist(), 't': [t] * 48, 'fechada': True}]
    return _secao(nome, p, 'TC', (d, t), fonte='exato', contorno=geo)


def caixa_2ue(nome, bw, bf, D, t, ri=None):
    """Caixa formada por 2 Ue com as abas (bordas dos enrijecedores) encostadas:
    secao fechada bw x 2bf + 4 enrijecedores internos."""
    bw, bf, D, t = _mm(bw, bf, D, t); ri = None if ri is None else ri / 1000
    h, a, d = bw - t, bf - t / 2, D - t / 2
    caixa = Cadeia(arredondar([(a, h / 2), (-a, h / 2), (-a, -h / 2), (a, -h / 2)], _rm(t, ri), True), t, True)
    enr = [Cadeia([(s * t / 2, z), (s * t / 2, z - math.copysign(d, z))], t)
           for s in (1, -1) for z in (h / 2, -h / 2)]
    c = [caixa] + enr
    p = parede_fina(c, setorial=False)
    p['Cw'] = 0.0
    return _secao(nome, p, 'CA', (bw, bf, D, t), c)


def i_enrijecido(nome, bw, bf, D, t, ri=None):
    """I enrijecido: 2 Ue costa com costa (almas encostadas)."""
    u = u_enrijecido(nome, bw, bf, D, t, ri)
    bw_, bf_, D_, t_ = _mm(bw, bf, D, t)
    cad = []
    for s in (1, -1):
        for g in u.geometria:
            P = np.array(g['pts']); P[:, 0] = s * (P[:, 0] + t_ / 2)
            cad.append(Cadeia(P, g['t'][0]))
    p = parede_fina(cad, setorial=False)
    h0 = bw_ - t_
    p['Cw'] = p['Iz'] * h0**2 / 4          # duplamente simetrico (aprox. das mesas+enrijecedores)
    p['J'] = 2 * u.J
    return _secao(nome, p, 'IE', (bw, bf, D, t), cad)


# -------------------------------------------------------------------------------------
# Perfis compostos de 2 perfis formados a frio iguais
# -------------------------------------------------------------------------------------
def _espelhar_par(geometria, desloc):
    """Duas copias da cadeia (aberta) do perfil: uma deslocada +desloc em y e a outra espelhada em y."""
    cad = []
    for s in (1, -1):
        for g in geometria:
            P = np.array(g['pts']); P[:, 0] = s * (P[:, 0] + desloc)
            cad.append(Cadeia(P, g['t'][0]))
    return cad


def _centro_cisalhamento(p, ysc, zsc):
    """Substitui o centro de cisalhamento (coordenadas da geometria) numa secao com alpha = 0."""
    p['y0'], p['z0'] = ysc - p['yc'], zsc - p['zc']
    p['r0'] = math.sqrt(p['ry']**2 + p['rz']**2 + p['y0']**2 + p['z0']**2)
    return p


def _composto(s, comp):
    """Marca a secao como barra composta de 2 perfis ligados entre si (verificacao das ligacoes).
    s.espacado = True (2LF, 2RED): perfis afastados, sem 'a' trabalham como 2 barras isoladas."""
    s.r_comp = min(comp.ry, comp.rz)       # menor raio de giracao de um perfil isolado (m)
    s.componente = comp.nome
    s.secao_componente = comp
    s.espacado = False
    return s


def dupla_cantoneira(nome, b1, b2, t, e=0.0, ri=None):
    """2L: duas cantoneiras formadas a frio costa com costa (abas verticais b1 encostadas ou
    afastadas de e por chapas espacadoras), abas horizontais b2 para fora, em baixo (forma de T invertido).
    Centro de cisalhamento no encontro das abas (z = linha media das abas horizontais)."""
    L = cantoneira_ff(nome + ' (1 L)', b1, t, b2, ri)
    b1_, b2_, t_, e_ = _mm(b1, b2, t, e)
    cad = _espelhar_par(L.geometria, e_ / 2 + t_ / 2)
    p = parede_fina(cad, setorial=False)
    p['J'] = 2 * L.J
    p['Cw'] = 0.0                          # cantoneiras: empenamento desprezivel
    p = _centro_cisalhamento(p, 0.0, 0.0)
    return _composto(_secao(nome, p, '2L', (b1_, b2_, t_, e_), cad), L)


def duplo_u(nome, bw, bf, t, e=0.0, ri=None):
    """2U: perfil I formado por 2 U simples costa com costa (almas encostadas ou afastadas de e)."""
    u = u_simples(nome + ' (1 U)', bw, bf, t, ri)
    bw_, bf_, t_, e_ = _mm(bw, bf, t, e)
    cad = _espelhar_par(u.geometria, e_ / 2 + t_ / 2)
    p = parede_fina(cad, setorial=False)
    h0 = bw_ - t_
    p['Cw'] = p['Iz'] * h0**2 / 4          # duplamente simetrico (aprox. pelas mesas, como o I enrijecido)
    p['J'] = 2 * u.J
    return _composto(_secao(nome, p, '2U', (bw_, bf_, t_, e_), cad), u)


def cantoneiras_frente(nome, b1, b2, t, e=0.0, ri=None):
    """2LF: duas cantoneiras formadas a frio DE FRENTE (forma de U aberto em baixo): abas verticais b1
    nos lados de fora, abas horizontais b2 em baixo apontando uma para a outra, com afastamento e
    entre as pontas. Secao aberta, ligada so por chapas/travessas a cada 'a' (barras de trelica).
    Centro de cisalhamento aproximado na linha media das abas horizontais (z = 0).
    Empenamento do par ligado por chapas: Cw = 2 * Iyy_1 * c^2 (cada cantoneira fletindo em torno do seu
    eixo horizontal com o giro da secao; c = distancia do CG de cada uma ao eixo de simetria)."""
    L = cantoneira_ff(nome + ' (1 L)', b1, t, b2, ri)
    b1_, b2_, t_, e_ = _mm(b1, b2, t, e)
    cad = _espelhar_par(L.geometria, -(b2_ - t_ / 2 + e_ / 2))
    p = parede_fina(cad, setorial=False)
    p1 = parede_fina([cad[0]], setorial=False)
    p['J'] = 2 * L.J
    p['Cw'] = 2 * p1['Iyy_geo'] * p1['yc']**2
    p = _centro_cisalhamento(p, 0.0, 0.0)
    s = _composto(_secao(nome, p, '2LF', (b1_, b2_, t_, e_), cad), L)
    s.espacado = True
    return s


def barras_redondas_duplas(nome, D, e=0.0):
    """2RED: duas barras redondas macicas paralelas (lado a lado em y), afastamento livre e entre elas.
    Uso: montantes / diagonais / banzos de trelica ligados por chapas a cada 'a'."""
    um = barra_redonda(nome + ' (1 barra)', D)
    D_, e_ = _mm(D, e)
    A1, I1 = um.A, um.Iy
    c = D_ / 2 + e_ / 2                         # distancia do centro de cada barra ao eixo de simetria
    A, Iy, Iz = 2 * A1, 2 * I1, 2 * (I1 + A1 * c**2)
    ry, rz = math.sqrt(Iy / A), math.sqrt(Iz / A)
    # Cw do par ligado por chapas: cada barra fletindo com o giro da secao (2 * I1 * c^2)
    p = dict(A=A, Iy=Iy, Iz=Iz, J=4 * I1, Cw=2 * I1 * c**2, alpha=0.0, Wy=Iy / (D_ / 2), Wz=Iz / (c + D_ / 2),
             ry=ry, rz=rz, y0=0.0, z0=0.0, r0=math.sqrt(ry**2 + rz**2))
    ang = np.linspace(0, 2 * np.pi, 33)[:-1]
    geo = [{'pts': np.c_[s * c + D_ / 2 * np.cos(ang), D_ / 2 * np.sin(ang)].tolist(), 'solido': True} for s in (-1, 1)]
    s = _composto(_secao(nome, p, '2RED', (D_, e_), fonte='exato', contorno=geo), um)
    s.espacado = True
    return s


def caixa_2u(nome, bw, bf, t, ri=None):
    """CU: caixa formada por 2 U simples com as pontas das mesas encostadas (soldadas):
    secao fechada bw x 2bf."""
    bw, bf, t = _mm(bw, bf, t); ri = None if ri is None else ri / 1000
    h, a = bw - t, bf - t / 2
    c = [Cadeia(arredondar([(a, h / 2), (-a, h / 2), (-a, -h / 2), (a, -h / 2)], _rm(t, ri), True), t, True)]
    p = parede_fina(c, setorial=False)
    p['Cw'] = 0.0
    return _secao(nome, p, 'CU', (bw, bf, t), c)


# =====================================================================================
# Construtores - laminados, soldados, macicos (sem raios de concordancia)
# =====================================================================================
def perfil_i(nome, d, bf, tf, tw, tipo='I', fonte='calculado (sem raios)'):
    d, bf, tf, tw = _mm(d, bf, tf, tw)
    hw = d - 2 * tf
    rets = [(-bf / 2, bf / 2, d / 2 - tf, d / 2), (-bf / 2, bf / 2, -d / 2, -d / 2 + tf),
            (-tw / 2, tw / 2, -hw / 2, hw / 2)]
    J = (2 * bf * tf**3 + (d - tf) * tw**3) / 3
    Cw = tf * bf**3 * (d - tf)**2 / 24
    p = retangulos(rets, J=J, Cw=Cw)
    geo = [{'pts': [[r[0], r[2]], [r[1], r[2]], [r[1], r[3]], [r[0], r[3]]], 'solido': True} for r in rets]
    return _secao(nome, p, tipo, (d, bf, tf, tw), fonte=fonte, contorno=geo)


def u_laminado(nome, d, bf, tf, tw):
    d, bf, tf, tw = _mm(d, bf, tf, tw)
    hw = d - 2 * tf
    rets = [(0, bf, d / 2 - tf, d / 2), (0, bf, -d / 2, -d / 2 + tf), (0, tw, -hw / 2, hw / 2)]
    # Cw e centro de cisalhamento pela linha media com espessuras distintas
    h, b = d - tf, bf - tw / 2
    c = Cadeia([(b + tw / 2, h / 2), (tw / 2, h / 2), (tw / 2, -h / 2), (b + tw / 2, -h / 2)], [tf, tw, tf])
    pf = parede_fina([c])
    J = (2 * bf * tf**3 + (d - tf) * tw**3) / 3
    p = retangulos(rets, J=J, Cw=pf['Cw'], sc=(pf['yc'] + pf['y0'], pf['zc'] + pf['z0']))
    geo = [{'pts': [[r[0], r[2]], [r[1], r[2]], [r[1], r[3]], [r[0], r[3]]], 'solido': True} for r in rets]
    return _secao(nome, p, 'U lam', (d, bf, tf, tw), fonte='calculado (sem raios)', contorno=geo)


def cantoneira_laminada(nome, b, t, b2=None):
    b2 = b if b2 is None else b2
    b, b2, t = _mm(b, b2, t)
    rets = [(0, t, 0, b), (t, b2, 0, t)]
    p = retangulos(rets, J=(b + b2 - t) * t**3 / 3, sc=(t / 2, t / 2))
    geo = [{'pts': [[r[0], r[2]], [r[1], r[2]], [r[1], r[3]], [r[0], r[3]]], 'solido': True} for r in rets]
    return _secao(nome, p, 'L lam', (b, b2, t), fonte='calculado (sem raios)', contorno=geo)


def perfil_t(nome, d, bf, tf, tw):
    d, bf, tf, tw = _mm(d, bf, tf, tw)
    rets = [(-bf / 2, bf / 2, d - tf, d), (-tw / 2, tw / 2, 0, d - tf)]
    p = retangulos(rets, J=(bf * tf**3 + (d - tf / 2) * tw**3) / 3, sc=(0, d - tf / 2))
    geo = [{'pts': [[r[0], r[2]], [r[1], r[2]], [r[1], r[3]], [r[0], r[3]]], 'solido': True} for r in rets]
    return _secao(nome, p, 'T', (d, bf, tf, tw), fonte='calculado (sem raios)', contorno=geo)


def chapa(nome, b, h):
    """Barra chata / chapa: b = largura (y), h = altura (z)."""
    b, h = _mm(b, h)
    p = retangulos([(-b / 2, b / 2, -h / 2, h / 2)])
    return _secao(nome, p, 'RET', (b, h), fonte='exato',
                  contorno=[{'pts': [[-b / 2, -h / 2], [b / 2, -h / 2], [b / 2, h / 2], [-b / 2, h / 2]], 'solido': True}])


def barra_redonda(nome, d):
    d = d / 1000
    A, I = math.pi * d**2 / 4, math.pi * d**4 / 64
    r = d / 4
    p = dict(A=A, Iy=I, Iz=I, J=2 * I, Cw=0.0, alpha=0.0, Wy=2 * I / d, Wz=2 * I / d, ry=r, rz=r,
             y0=0.0, z0=0.0, r0=math.sqrt(2) * r)
    ang = np.linspace(0, 2 * np.pi, 49)[:-1]
    return _secao(nome, p, 'RED', (d,), fonte='exato',
                  contorno=[{'pts': np.c_[d / 2 * np.cos(ang), d / 2 * np.sin(ang)].tolist(), 'solido': True}])


# =====================================================================================
# Catalogo e interpretacao de nomes
# =====================================================================================
def catalogo():
    """Catalogo de perfis laminados/soldados (gerado por ferramentas/importar_catalogo_mcalc.py)."""
    global _CATALOGO
    if _CATALOGO is None:
        arq = os.path.join(_DIR_DADOS, 'catalogo.json')
        _CATALOGO = json.load(open(arq, encoding='utf-8')) if os.path.exists(arq) else {}
    return _CATALOGO


def _chave(nome):
    return re.sub(r'\s+', ' ', nome.upper().replace(',', '.').replace('X', ' X ')).strip()


def _do_catalogo(nome):
    cat = catalogo()
    item = cat.get(_chave(nome))
    if not item:                         # ex.: 'W 150 24' (formato do mCalcLSF) -> 'W 150 X 24'
        m = re.match(r'^\s*([A-Za-z]+)\s+(.*)$', nome.replace(',', '.'))
        if m:
            nums = re.findall(r'\d+(?:\.\d+)?', m.group(2))
            resto = re.sub(r'[\d.\sxX]+', ' ', m.group(2)).strip()
            item = cat.get(_chave(m.group(1) + ' ' + ' x '.join(nums) + (' ' + resto if resto else '')))
    if not item:
        return None
    t, d = item['tipo'], item['dims']
    if t in ('W', 'HP', 'IPE', 'HE', 'HL', 'HD', 'CS', 'CVS', 'VS', 'I lam'):
        s = perfil_i(nome, *d, tipo=t)
    elif t == 'U lam':
        s = u_laminado(nome, *d)
    elif t == 'L lam':
        s = cantoneira_laminada(nome, *d)
    elif t == 'WT':
        s = perfil_t(nome, *d)
    else:
        return None
    # valores de catalogo (quando existirem) prevalecem sobre o calculo sem raios
    for k, v in item.get('props', {}).items():
        setattr(s, k, v)
    if item.get('props'):
        s.fonte = 'catalogo (' + item.get('origem', '') + ')'
        s.ry, s.rz = math.sqrt(s.Iy / s.A), math.sqrt(s.Iz / s.A)
        s.r0 = math.sqrt(s.ry**2 + s.rz**2 + s.y0**2 + s.z0**2)
    return s


# =====================================================================================
# Perfis do usuario (dados/perfis_usuario.json): nome livre -> familia + dimensoes (mm)
# =====================================================================================
_ARQ_USUARIO = os.path.join(_DIR_DADOS, 'perfis_usuario.json')

# familia: (rotulo, [nomes das dimensoes], aceita raio interno, construtor(nome, dims, ri))
FAMILIAS = {
    'Ue':   ('U enrijecido (formado a frio)', ['bw altura', 'bf mesa', 'D enrijecedor', 't espessura'], True,
             lambda n, d, ri: u_enrijecido(n, *d, ri=ri)),
    'U':    ('U simples (formado a frio)', ['bw altura', 'bf mesa', 't espessura'], True,
             lambda n, d, ri: u_simples(n, *d, ri=ri)),
    'Ze':   ('Z enrijecido 90° (formado a frio)', ['bw altura', 'bf mesa', 'D enrijecedor', 't espessura'], True,
             lambda n, d, ri: z_enrijecido(n, *d, ri=ri)),
    'Z':    ('Z simples (formado a frio)', ['bw altura', 'bf mesa', 't espessura'], True,
             lambda n, d, ri: z_enrijecido(n, d[0], d[1], 0, d[2], ri=ri)),
    'Cr':   ('Cartola (formado a frio)', ['bw altura', 'bf mesa', 'D abas', 't espessura'], True,
             lambda n, d, ri: cartola(n, *d, ri=ri)),
    'L':    ('Cantoneira (formado a frio)', ['b1 aba vertical', 'b2 aba horizontal', 't espessura'], True,
             lambda n, d, ri: cantoneira_ff(n, d[0], d[2], d[1], ri=ri)),
    'TR':   ('Tubo retangular / BOX', ['h altura', 'b largura', 't espessura'], True,
             lambda n, d, ri: tubo_retangular(n, *d, ri=ri)),
    'CA':   ('Caixa 2 Ue (formado a frio)', ['bw altura', 'bf mesa', 'D enrijecedor', 't espessura'], True,
             lambda n, d, ri: caixa_2ue(n, *d, ri=ri)),
    'IE':   ('I enrijecido 2 Ue (formado a frio)', ['bw altura', 'bf mesa', 'D enrijecedor', 't espessura'], True,
             lambda n, d, ri: i_enrijecido(n, *d, ri=ri)),
    # compostos no editor de perfis: o ultimo campo e a LARGURA TOTAL E do conjunto (entre os pontos mais
    # distantes, ex.: 2LF 30x30 com E = 70 -> 10 mm livres entre as pontas); 0 = encostados.
    # Nos nomes ('2L 60x40x2 e8') o 'e' continua sendo o afastamento livre entre os perfis.
    '2L':   ('Dupla cantoneira 2L costa com costa (formado a frio)', ['b1 aba vertical', 'b2 aba horizontal', 't espessura', 'E largura total (0 = encostadas)'], True,
             lambda n, d, ri: dupla_cantoneira(n, d[0], d[1], d[2], _livre(d[3], 2 * d[1]), ri=ri)),
    '2U':   ('I formado por 2 U costa com costa (formado a frio)', ['bw altura', 'bf mesa', 't espessura', 'E largura total (0 = encostados)'], True,
             lambda n, d, ri: duplo_u(n, d[0], d[1], d[2], _livre(d[3], 2 * d[1]), ri=ri)),
    '2LF':  ('Dupla cantoneira 2LF de frente, afastada (trelica)', ['b1 aba vertical', 'b2 aba horizontal', 't espessura', 'E largura total (0 = encostadas)'], True,
             lambda n, d, ri: cantoneiras_frente(n, d[0], d[1], d[2], _livre(d[3], 2 * d[1]), ri=ri)),
    '2RED': ('2 barras redondas paralelas afastadas (trelica)', ['D diâmetro', 'E largura total (0 = encostadas)'], False,
             lambda n, d, ri: barras_redondas_duplas(n, d[0], _livre(d[1], 2 * d[0]))),
    'CU':   ('Caixa 2 U (formado a frio)', ['bw altura', 'bf mesa', 't espessura'], True,
             lambda n, d, ri: caixa_2u(n, *d, ri=ri)),
    'I':    ('I soldado', ['d altura', 'bf mesa', 'tf esp. mesa', 'tw esp. alma'], False,
             lambda n, d, ri: perfil_i(n, *d, tipo='I', fonte='calculado (soldado, exato)')),
    'ULAM': ('U laminado', ['d altura', 'bf mesa', 'tf esp. mesa', 'tw esp. alma'], False,
             lambda n, d, ri: u_laminado(n, *d)),
    'T':    ('T', ['d altura', 'bf mesa', 'tf esp. mesa', 'tw esp. alma'], False,
             lambda n, d, ri: perfil_t(n, *d)),
    'LLM':  ('Cantoneira laminada', ['b1 aba', 'b2 aba', 't espessura'], False,
             lambda n, d, ri: cantoneira_laminada(n, d[0], d[2], d[1])),
    'TUBO': ('Tubo circular', ['D diâmetro externo', 't espessura'], False,
             lambda n, d, ri: tubo_circular(n, *d)),
    'RET':  ('Barra chata / chapa', ['b largura', 'h altura'], False,
             lambda n, d, ri: chapa(n, *d)),
    'RED':  ('Barra redonda', ['D diâmetro'], False,
             lambda n, d, ri: barra_redonda(n, *d)),
}


def _livre(E, ocupado):
    """Afastamento livre entre os 2 perfis a partir da largura total E (mm); E = 0 -> encostados."""
    if E == 0:
        return 0.0
    if E < ocupado - 1e-9:
        raise ValueError(f'largura total E = {E:g} mm menor que a soma dos 2 perfis ({ocupado:g} mm)')
    return E - ocupado


def _ler_json(caminho):
    with open(caminho, encoding='utf-8') as f:
        d = json.load(f)
    if not isinstance(d, dict):
        raise ValueError('conteudo nao e um objeto JSON')
    return d


def perfis_usuario():
    """Perfis salvos pelo usuario. Arquivo ausente -> {}. Arquivo existente mas ilegivel (JSON truncado):
    usa a copia .bak, se houver, e avisa (warnings). Sem copia valida, avisa e devolve {}."""
    if not os.path.exists(_ARQ_USUARIO):
        return {}
    try:
        return _ler_json(_ARQ_USUARIO)
    except (OSError, ValueError) as e:
        erro = e
    import warnings
    try:
        d = _ler_json(_ARQ_USUARIO + '.bak')
        warnings.warn(f'{_ARQ_USUARIO} ilegivel ({erro}); usando a copia {_ARQ_USUARIO}.bak')
        return d
    except (OSError, ValueError):
        warnings.warn(f'{_ARQ_USUARIO} ilegivel ({erro}) e sem copia .bak valida: "Meus perfis" vazio')
        return {}


def _perfis_usuario_para_gravar():
    """Como perfis_usuario(), mas recusa gravar por cima de um arquivo ilegivel sem copia valida
    (gravar ali apagaria de vez os perfis que ainda podem ser recuperados a mao)."""
    if not os.path.exists(_ARQ_USUARIO):
        return {}
    for arq in (_ARQ_USUARIO, _ARQ_USUARIO + '.bak'):
        try:
            return _ler_json(arq)
        except (OSError, ValueError):
            pass
    raise ValueError(f'{_ARQ_USUARIO} esta ilegivel e sem copia .bak valida - corrija ou renomeie o arquivo '
                     'antes de salvar perfis (nada foi gravado)')


def _gravar_perfis_usuario(d):
    from .gravacao import gravar_json
    gravar_json(_ARQ_USUARIO, d, backup=True, ensure_ascii=False, indent=1)


def construir(nome, familia, dims, ri=None):
    """Cria a secao de uma familia com dimensoes em mm (ri = raio interno em mm, opcional)."""
    if familia not in FAMILIAS:
        raise ValueError(f'Familia de perfil desconhecida: {familia}')
    _, campos, aceita_ri, f = FAMILIAS[familia]
    dims = [float(v) for v in dims]
    if len(dims) != len(campos):
        raise ValueError(f'{familia} precisa de {len(campos)} dimensoes')
    # o afastamento 'e' dos perfis compostos pode ser zero (perfis encostados)
    if any(not math.isfinite(v) or v < 0 or (v == 0 and not c.startswith(('e ', 'E '))) for v, c in zip(dims, campos)):
        raise ValueError('Todas as dimensoes devem ser maiores que zero')
    ri = float(ri) if (aceita_ri and ri not in (None, '')) else None
    try:
        return f(nome, dims, ri)
    except (ValueError, np.linalg.LinAlgError, ZeroDivisionError) as e:
        raise ValueError(f'Perfil "{nome}": dimensoes invalidas ({e})')


def salvar_perfil_usuario(nome, familia, dims, ri=None):
    nome = re.sub(r'\s+', ' ', str(nome)).strip()
    if not nome:
        raise ValueError('Informe um nome para o perfil')
    s = construir(nome, familia, dims, ri)          # valida antes de gravar
    d = _perfis_usuario_para_gravar()
    d[nome] = {'familia': familia, 'dims': [float(v) for v in dims]}
    if ri not in (None, '') and FAMILIAS[familia][2]:
        d[nome]['ri'] = float(ri)
    _gravar_perfis_usuario(d)
    return s


def excluir_perfil_usuario(nome):
    d = _perfis_usuario_para_gravar()
    if d.pop(nome, None) is None:
        raise ValueError(f'Perfil "{nome}" nao encontrado')
    _gravar_perfis_usuario(d)


def _do_usuario(nome):
    d = perfis_usuario()
    item = d.get(nome) or d.get(re.sub(r'\s+', ' ', nome).strip())
    if not item:
        return None
    s = construir(nome, item['familia'], item['dims'], item.get('ri'))
    s.fonte = 'perfil do usuario · ' + s.fonte
    return s


def nome_suspeito(nome: str) -> bool:
    """True se o nome NAO e de 'Meus perfis' nem do catalogo e tem texto alem do tipo e das dimensoes
    (ex.: '2L 30 x 2.25 (meu)' depois que o perfil do usuario foi renomeado): o programa ainda o
    interpreta pelo nome, mas pode nao ser o perfil que o usuario quis."""
    if _do_usuario(nome) or catalogo().get(_chave(nome)):
        return False
    txt = nome.replace(',', '.').strip()
    m = re.match(r'^\s*(2\s*(?:LF|RED|L|U)|\[|[A-Za-z]+)\s*(.*)$', txt, re.I)
    if not m:
        return True
    resto = re.sub(r'(?i)(?<![a-z])e\s*=?\s*\d+(?:\.\d+)?', ' ', m.group(2))
    resto = re.sub(r'[-+]?\d+(?:\.\d+)?', ' ', resto)
    return bool(re.sub(r'[\sxX*]+', '', resto))


def por_nome(nome: str) -> Secao:
    """Cria a secao a partir do nome. Aceita nomes do mCalcLSF e da NBR 6355, ex.:
    'Ue 200x75x25x2,65', 'UENR 90 x 40 x 12 x 0.95', 'U 90 x 40 x 1.2', '[ 92 x 40 x 0.95',
    'Cr 50x100x20x2', 'CART 30 x 40 x 12 x 0.8', 'Ze 200x75x20x2', 'Z 200x75x2', 'L 50x2', 'L 60x40x2',
    'BOX 150 x 60 x 3', 'TR 100x50x3', 'TUBO 48.3 x 3', 'CA 142 x 40 x 12 x 0.95', 'IENR 90x40x12x0.95',
    '2L 50x50x3', '2L 60x40x2 e8', '2U 150x50x2', '2U 150x50x2 e10', 'CU 150x50x2',
    '2LF 30x30x2 e20' (cantoneiras de frente), '2RED 10 e30' (2 barras redondas D10 afastadas 30 mm),
    'W 150 x 13', 'IPE 200', 'CS 250 x 52', 'I 300x150x9.5x6.3', 'LLM 50.8 x 6.35', 'RET 50 x 6.35', 'RED 12.7'"""
    s = _do_usuario(nome) or _do_catalogo(nome)
    if s:
        return s
    txt = nome.replace(',', '.').strip()
    # compostos: '2L 50x50x3', '2L 50x3', '2L 60x40x2 e8', '2U 150x50x2', '2U 150x50x2 e10'
    # (e = afastamento entre os perfis em mm, chapas espacadoras; omitido = encostados)
    m = re.match(r'^\s*2\s*(LF|RED|L|U)(?![A-Za-z])\s*(.*)$', txt, re.I)
    if m:
        tp = m.group(1).upper()
        resto = m.group(2)
        me = re.search(r'e\s*=?\s*(\d+(?:\.\d+)?)', resto, re.I)
        e = float(me.group(1)) if me else 0.0
        if me:
            resto = resto[:me.start()] + resto[me.end():]
        nums = [float(v) for v in re.findall(r'\d+(?:\.\d+)?', resto)]
        try:
            if tp in ('L', 'LF') and len(nums) in (2, 3):
                f = dupla_cantoneira if tp == 'L' else cantoneiras_frente
                return f(nome, nums[0], nums[-2] if len(nums) == 3 else nums[0], nums[-1], e)
            if tp == 'U' and len(nums) == 3:
                return duplo_u(nome, *nums, e=e)
            if tp == 'RED' and len(nums) == 1:
                return barras_redondas_duplas(nome, nums[0], e)
        except (ValueError, np.linalg.LinAlgError, ZeroDivisionError) as ex:
            raise ValueError(f'Perfil "{nome}": dimensoes invalidas ({ex})')
        raise ValueError(f'Perfil "{nome}" nao reconhecido (use 2L/2LF b1 x b2 x t [e afastamento], '
                         f'2U bw x bf x t [e afastamento] ou 2RED D e afastamento)')
    m = re.match(r'^\s*(\[|[A-Za-z]+)\s*(.*)$', txt)
    if not m:
        raise ValueError(f'Nome de perfil invalido: "{nome}"')
    tipo = m.group(1).upper()
    nums = [float(v) for v in re.findall(r'[-+]?\d+(?:\.\d+)?', m.group(2))]
    n = len(nums)
    try:
        if tipo in ('U', '[') and n == 3:
            return u_simples(nome, *nums)
        if tipo in ('UE', 'UENR') and n == 4:
            return u_enrijecido(nome, *nums)
        if tipo in ('CR', 'CART') and n == 4:
            return cartola(nome, *nums)
        if tipo in ('ZE', 'ZS', 'Z90') and n == 4:
            return z_enrijecido(nome, *nums)
        if tipo == 'Z' and n == 3:
            return z_enrijecido(nome, nums[0], nums[1], 0, nums[2])
        if tipo == 'Z' and n == 4:
            return z_enrijecido(nome, *nums)
        if tipo in ('L', 'LFF') and n == 2:
            return cantoneira_ff(nome, nums[0], nums[1])
        if tipo in ('L', 'LFF') and n == 3:
            return cantoneira_ff(nome, nums[0], nums[2], nums[1])
        if tipo in ('BOX', 'TR', 'TQ') and n == 3:
            return tubo_retangular(nome, *nums)
        if tipo in ('BOX', 'TQ') and n == 2:
            return tubo_retangular(nome, nums[0], nums[0], nums[1])
        if tipo in ('TUBO', 'TC') and n == 2:
            return tubo_circular(nome, *nums)
        if tipo == 'CA' and n == 4:
            return caixa_2ue(nome, *nums)
        if tipo == 'CU' and n == 3:
            return caixa_2u(nome, *nums)
        if tipo in ('IENR', 'IE') and n >= 4:
            return i_enrijecido(nome, *nums[:4])
        if tipo in ('I', 'VS', 'CS', 'CVS', 'PS') and n == 4:
            return perfil_i(nome, *nums, tipo=tipo, fonte='calculado (soldado, exato)')
        if tipo in ('LLM', 'LLAM') and n in (2, 3):
            return cantoneira_laminada(nome, nums[0], nums[-1], nums[1] if n == 3 else None)
        if tipo == 'ULAM' and n == 4:
            return u_laminado(nome, *nums)
        if tipo in ('T', 'WT') and n == 4:
            return perfil_t(nome, *nums)
        if tipo in ('RET', 'CH', 'FB') and n == 2:
            return chapa(nome, nums[1], nums[0])
        if tipo in ('RED', 'BR') and n == 1:
            return barra_redonda(nome, nums[0])
    except (ValueError, np.linalg.LinAlgError, ZeroDivisionError) as e:
        raise ValueError(f'Perfil "{nome}": dimensoes invalidas ({e})')
    raise ValueError(f'Perfil "{nome}" nao reconhecido (tipo {tipo} com {n} dimensoes)')
