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
    # A, I e W exatos = 2 Ue: a geometria acima tem canto vivo no encontro mesa/enrijecedor e superestimava
    # A (ate 4,7 %) e Wy (ate 7,9 %). Ela segue valendo para J (celula fechada), desenho e faixas finitas.
    um = parede_fina([Cadeia(arredondar([(bf - t, h / 2 - d), (bf - t, h / 2), (0, h / 2), (0, -h / 2),
                                         (bf - t, -h / 2), (bf - t, -h / 2 + d)], _rm(t, ri)), t)])
    A, Iy = 2 * um['A'], 2 * um['Iy']
    Iz = 2 * (um['Iz'] + um['A'] * (bf - t / 2 - um['yc'])**2)
    p.update(A=A, Iy=Iy, Iz=Iz, Wy=Iy / (bw / 2), Wz=Iz / bf, ry=math.sqrt(Iy / A), rz=math.sqrt(Iz / A),
             r0=math.sqrt((Iy + Iz) / A), Cw=0.0)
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
    return _secao(nome, p, 'IE', (bw_, bf_, D_, t_), cad)      # dims em m, como nas demais secoes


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


def duplo_ue(nome, bw, bf, D, t, e=0.0, ri=None):
    """2Ue: perfil I formado por 2 Ue costa com costa (almas encostadas ou afastadas de e)."""
    u = u_enrijecido(nome + ' (1 Ue)', bw, bf, D, t, ri)
    bw_, bf_, D_, t_, e_ = _mm(bw, bf, D, t, e)
    cad = _espelhar_par(u.geometria, e_ / 2 + t_ / 2)
    p = parede_fina(cad, setorial=False)
    h0 = bw_ - t_
    p['Cw'] = p['Iz'] * h0**2 / 4          # duplamente simetrico (aprox. das mesas+enrijecedores, como IE)
    p['J'] = 2 * u.J
    return _composto(_secao(nome, p, '2Ue', (bw_, bf_, D_, t_, e_), cad), u)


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
        s.dims_editor = [float(v) for v in d]
    elif t == 'U lam':
        s = u_laminado(nome, *d)
        s.dims_editor = [float(v) for v in d]
    elif t == 'L lam':
        s = cantoneira_laminada(nome, *d)
        s.dims_editor = [float(d[0]), float(d[2] if len(d) >= 3 else d[0]), float(d[1])]
    elif t == 'WT':
        s = perfil_t(nome, *d)
        s.dims_editor = [float(v) for v in d]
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
    '2Ue':  ('I formado por 2 Ue costa com costa (formado a frio)', ['bw altura', 'bf mesa', 'D enrijecedor', 't espessura', 'E largura total (0 = encostados)'], True,
             lambda n, d, ri: duplo_ue(n, d[0], d[1], d[2], d[3], _livre(d[4], 2 * d[1]), ri=ri)),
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
    'CONC': ('Concreto retangular (NBR 6118)', ['b largura', 'h altura'], False,
             lambda n, d, ri: concreto_retangular(n, d[0], d[1])),
    'CONC_T': ('Concreto seção T (NBR 6118)', ['bf mesa', 'hf esp. mesa', 'bw alma', 'h altura total'], False,
               lambda n, d, ri: concreto_t(n, d[0], d[1], d[2], d[3])),
    'CONC_CIRC': ('Concreto circular (NBR 6118)', ['D diâmetro'], False,
                  lambda n, d, ri: concreto_circular(n, d[0])),
}


# =====================================================================================
# Concreto armado (NBR 6118) e vigas mistas aco-concreto (NBR 8800 Anexo L)
# =====================================================================================
def _j_retangulo(b, h):
    """Constante de torcao de Saint-Venant para retangulo solido b x h (m4)."""
    a, c = (b, h) if b >= h else (h, b)
    r = c / a
    k = 1.0 / 3.0 - 0.21 * r * (1.0 - (r ** 4) / 12.0)
    return k * a * (c ** 3)


def concreto_retangular(nome: str, b_mm: float, h_mm: float) -> Secao:
    """Secao retangular de concreto armado (entradas em mm, saidas em m)."""
    b, h = float(b_mm) / 1000.0, float(h_mm) / 1000.0
    if b <= 0 or h <= 0:
        raise ValueError('Largura b e altura h devem ser maiores que zero')
    A = b * h
    Iy = b * h ** 3 / 12.0
    Iz = h * b ** 3 / 12.0
    J = _j_retangulo(b, h)
    ry, rz = math.sqrt(Iy / A), math.sqrt(Iz / A)
    pts = [[-b / 2, -h / 2], [b / 2, -h / 2], [b / 2, h / 2], [-b / 2, h / 2]]
    return Secao(
        nome=nome, A=A, Iy=Iy, Iz=Iz, J=J, Cw=0.0, alpha=0.0,
        Wy=b * h ** 2 / 6.0, Wz=h * b ** 2 / 6.0, ry=ry, rz=rz,
        y0=0.0, z0=0.0, r0=math.sqrt(ry ** 2 + rz ** 2), yc=0.0, zc=0.0,
        massa=A * 2500.0, tipo='CRet', dims=[b, h], fonte='concreto armado (NBR 6118)',
        geometria=[{'solido': True, 'material': 'concreto', 'pts': pts}],
        meta={'b_mm': float(b_mm), 'h_mm': float(h_mm)},
    )


def concreto_t(nome: str, bf_mm: float, hf_mm: float, bw_mm: float, h_mm: float) -> Secao:
    """Secao T de concreto armado (entradas em mm, saidas em m). Origem no centroide."""
    bf, hf, bw, h = float(bf_mm) / 1000.0, float(hf_mm) / 1000.0, float(bw_mm) / 1000.0, float(h_mm) / 1000.0
    if bf < bw or hf <= 0 or hf >= h or bw <= 0:
        raise ValueError('Dimensoes invalidas para secao T (exige bf >= bw > 0 e 0 < hf < h)')
    hw = h - hf
    Af = bf * hf
    Aw = bw * hw
    A = Af + Aw
    # distancia a partir da base (z = 0 na face inferior da alma)
    zf = hw + hf / 2.0
    zw = hw / 2.0
    zc_base = (Af * zf + Aw * zw) / A
    Iy = (bf * hf ** 3 / 12.0 + Af * (zf - zc_base) ** 2) + (bw * hw ** 3 / 12.0 + Aw * (zw - zc_base) ** 2)
    Iz = (hf * bf ** 3 / 12.0) + (hw * bw ** 3 / 12.0)
    J = _j_retangulo(bf, hf) + _j_retangulo(bw, hw)
    y_sup = h - zc_base
    y_inf = zc_base
    Wy = Iy / max(y_sup, y_inf)
    Wz = Iz / (bf / 2.0)
    ry, rz = math.sqrt(Iy / A), math.sqrt(Iz / A)
    pts_alma = [[-bw / 2, -zc_base], [bw / 2, -zc_base], [bw / 2, hw - zc_base], [-bw / 2, hw - zc_base]]
    pts_mesa = [[-bf / 2, hw - zc_base], [bf / 2, hw - zc_base], [bf / 2, h - zc_base], [-bf / 2, h - zc_base]]
    return Secao(
        nome=nome, A=A, Iy=Iy, Iz=Iz, J=J, Cw=0.0, alpha=0.0,
        Wy=Wy, Wz=Wz, ry=ry, rz=rz,
        y0=0.0, z0=0.0, r0=math.sqrt(ry ** 2 + rz ** 2), yc=0.0, zc=0.0,
        massa=A * 2500.0, tipo='CT', dims=[bf, hf, bw, h], fonte='concreto armado T (NBR 6118)',
        geometria=[
            {'solido': True, 'material': 'concreto', 'pts': pts_alma},
            {'solido': True, 'material': 'concreto', 'pts': pts_mesa},
        ],
        meta={'bf_mm': float(bf_mm), 'hf_mm': float(hf_mm), 'bw_mm': float(bw_mm), 'h_mm': float(h_mm),
              'z_cg_base': zc_base, 'y_sup': y_sup, 'y_inf': y_inf},
    )


def concreto_circular(nome: str, d_mm: float) -> Secao:
    """Secao circular de concreto armado (diametro em mm, saidas em m)."""
    d = float(d_mm) / 1000.0
    if d <= 0:
        raise ValueError('Diametro D deve ser maior que zero')
    A = math.pi * d ** 2 / 4.0
    I = math.pi * d ** 4 / 64.0
    J = math.pi * d ** 4 / 32.0
    W = I / (d / 2.0)
    r = d / 4.0
    nseg = 24
    pts = [[(d / 2.0) * math.cos(2 * math.pi * k / nseg), (d / 2.0) * math.sin(2 * math.pi * k / nseg)] for k in range(nseg)]
    return Secao(
        nome=nome, A=A, Iy=I, Iz=I, J=J, Cw=0.0, alpha=0.0,
        Wy=W, Wz=W, ry=r, rz=r,
        y0=0.0, z0=0.0, r0=math.sqrt(2.0) * r, yc=0.0, zc=0.0,
        massa=A * 2500.0, tipo='CCirc', dims=[d], fonte='concreto armado circular (NBR 6118)',
        geometria=[{'solido': True, 'material': 'concreto', 'pts': pts}],
        meta={'d_mm': float(d_mm)},
    )


def viga_mista(nome: str, perfil_aco_nome: str, hf_mm: float, bf_mm: float,
               fck_mpa: float = 25.0, hc_mm: float = 0.0, tipo_laje: str = 'macica') -> Secao:
    """Viga mista aco-concreto (NBR 8800:2024 Anexo L).
    Calcula a secao homogeneizada para a analise elastica com n = Ea / Ecs.
    """
    from .materiais import propriedades_concreto_mpa
    sec_aco = por_nome(perfil_aco_nome)
    hf, bf, hc = float(hf_mm) / 1000.0, float(bf_mm) / 1000.0, float(hc_mm or 0.0) / 1000.0
    if hf <= 0 or bf <= 0 or hc < 0 or hc >= hf:
        raise ValueError('Dimensoes invalidas para laje da viga mista (hf > hc >= 0 e bf > 0)')
    tc = hf - hc                      # espessura efetiva comprimida acima da forma
    prop_c = propriedades_concreto_mpa(float(fck_mpa))
    Ea_mpa = 200000.0
    n_mod = Ea_mpa / prop_c['Ecs']    # relacao modular Ea / Ecs
    # altura do perfil de aco
    if sec_aco.dims:
        d_aco = float(sec_aco.dims[0])
    else:
        zs = [p[1] for g in (sec_aco.geometria or []) for p in g.get('pts', [])]
        d_aco = (max(zs) - min(zs)) if zs else 0.25
    # sistema com z = 0 na base do perfil de aco
    za = d_aco / 2.0
    zc_laje = d_aco + hc + tc / 2.0
    Aa = sec_aco.A
    Ac_tr = (bf / n_mod) * tc
    A_tr = Aa + Ac_tr
    z_tr = (Aa * za + Ac_tr * zc_laje) / A_tr
    Ia = sec_aco.Iy
    Ic_tr = (bf / n_mod) * tc ** 3 / 12.0
    I_tr = (Ia + Aa * (z_tr - za) ** 2) + (Ic_tr + Ac_tr * (zc_laje - z_tr) ** 2)
    Iz_tr = sec_aco.Iz + (tc * (bf / n_mod) ** 3 / 12.0)
    J_tr = sec_aco.J
    y_inf = z_tr
    y_sup = (d_aco + hf) - z_tr
    Wy = I_tr / max(y_inf, y_sup)
    Wz = Iz_tr / max(bf / 2.0, 0.05)
    ry = math.sqrt(I_tr / A_tr)
    rz = math.sqrt(Iz_tr / A_tr)
    # massa linear real (perfil de aco + laje de concreto com altura media)
    h_media = hf - 0.5 * hc
    massa_aco = sec_aco.massa if sec_aco.massa else Aa * RHO_ACO
    massa_total = massa_aco + (bf * h_media) * 2500.0
    # geometria para desenho 2D/3D (centrada em z_tr)
    geo = []
    for g in (sec_aco.geometria or []):
        gc = dict(g)
        if 'pts' in g:
            gc['pts'] = [[p[0], p[1] + za - z_tr] for p in g['pts']]
        geo.append(gc)
    z0_laje = d_aco - z_tr
    z1_laje = d_aco + hf - z_tr
    geo.append({'solido': True, 'material': 'concreto',
                'pts': [[-bf / 2, z0_laje], [bf / 2, z0_laje], [bf / 2, z1_laje], [-bf / 2, z1_laje]]})
    return Secao(
        nome=nome, A=A_tr, Iy=I_tr, Iz=Iz_tr, J=J_tr, Cw=sec_aco.Cw, alpha=0.0,
        Wy=Wy, Wz=Wz, ry=ry, rz=rz, y0=0.0, z0=0.0, r0=math.sqrt(ry ** 2 + rz ** 2),
        yc=0.0, zc=0.0, massa=massa_total, tipo='VMista',
        dims=[d_aco + hf, bf, hf, hc], fonte=f'viga mista (NBR 8800 Anexo L, n={n_mod:.2f})',
        geometria=geo,
        meta={
            'perfil_aco': perfil_aco_nome,
            'd_aco': d_aco,
            'Aa': Aa,
            'Ia': Ia,
            'Iz_aco': sec_aco.Iz,
            'massa_aco': massa_aco,
            'sec_aco_tipo': sec_aco.tipo,
            'sec_aco_dims': list(sec_aco.dims),
            'hf_mm': float(hf_mm),
            'bf_mm': float(bf_mm),
            'hc_mm': float(hc_mm or 0.0),
            'fck_mpa': float(fck_mpa),
            'tipo_laje': tipo_laje,
            'n': n_mod,
            'z_tr_base': z_tr,
            'I_tr': I_tr,
            'A_tr': A_tr,
        },
    )


def pilar_misto_preenchido(nome: str, subtipo: str, dims_mm: list[float], fck_mpa: float = 30.0) -> Secao:
    """Pilar misto preenchido (NBR 8800:2024 Anexo M): 'box' (H, B, t) ou 'tubo' (D, t)."""
    from .materiais import propriedades_concreto_mpa
    prop_c = propriedades_concreto_mpa(float(fck_mpa))
    n_mod = 200000.0 / prop_c['Ecs']
    if subtipo == 'tubo':
        D_mm, t_mm = float(dims_mm[0]), float(dims_mm[1])
        D, t = D_mm / 1000.0, t_mm / 1000.0
        Di = D - 2.0 * t
        if Di <= 0.02 or t <= 0:
            raise ValueError('Dimensoes invalidas para tubo preenchido')
        Aa = math.pi * (D ** 2 - Di ** 2) / 4.0
        Ac = math.pi * (Di ** 2) / 4.0
        Ia = math.pi * (D ** 4 - Di ** 4) / 64.0
        Ic = math.pi * (Di ** 4) / 64.0
        A_tr = Aa + Ac / n_mod
        I_tr = Ia + Ic / n_mod
        r = math.sqrt(I_tr / A_tr)
        nseg = 24
        pts_e = [[(D / 2) * math.cos(2 * math.pi * k / nseg), (D / 2) * math.sin(2 * math.pi * k / nseg)] for k in range(nseg)]
        pts_i = [[(Di / 2) * math.cos(2 * math.pi * k / nseg), (Di / 2) * math.sin(2 * math.pi * k / nseg)] for k in range(nseg)]
        return Secao(
            nome=nome, A=A_tr, Iy=I_tr, Iz=I_tr, J=2 * Ia + 2 * Ic / n_mod, Cw=0.0, alpha=0.0,
            Wy=I_tr / (D / 2), Wz=I_tr / (D / 2), ry=r, rz=r, y0=0.0, z0=0.0, r0=math.sqrt(2) * r,
            yc=0.0, zc=0.0, massa=Aa * RHO_ACO + Ac * 2500.0, tipo='PMistoP', dims=[D, D, t],
            fonte=f'pilar misto tubo C{fck_mpa:g} (NBR 8800 Anexo M)',
            geometria=[
                {'solido': True, 'material': 'aco', 'pts': pts_e},
                {'solido': True, 'material': 'concreto', 'pts': pts_i},
            ],
            meta={'subtipo': 'tubo', 'D_mm': D_mm, 't_mm': t_mm, 'fck_mpa': float(fck_mpa),
                  'Aa': Aa, 'Ac': Ac, 'Ia_y': Ia, 'Ia_z': Ia, 'Ic_y': Ic, 'Ic_z': Ic},
        )
    H_mm, B_mm, t_mm = float(dims_mm[0]), float(dims_mm[1]), float(dims_mm[2])
    H, B, t = H_mm / 1000.0, B_mm / 1000.0, t_mm / 1000.0
    Hi, Bi = H - 2.0 * t, B - 2.0 * t
    if Hi <= 0.02 or Bi <= 0.02 or t <= 0:
        raise ValueError('Dimensoes invalidas para box preenchido')
    Aa = B * H - Bi * Hi
    Ac = Bi * Hi
    Ia_y = (B * H ** 3 - Bi * Hi ** 3) / 12.0
    Ia_z = (H * B ** 3 - Hi * Bi ** 3) / 12.0
    Ic_y = Bi * Hi ** 3 / 12.0
    Ic_z = Hi * Bi ** 3 / 12.0
    A_tr = Aa + Ac / n_mod
    Iy_tr = Ia_y + Ic_y / n_mod
    Iz_tr = Ia_z + Ic_z / n_mod
    ry, rz = math.sqrt(Iy_tr / A_tr), math.sqrt(Iz_tr / A_tr)
    return Secao(
        nome=nome, A=A_tr, Iy=Iy_tr, Iz=Iz_tr, J=_j_retangulo(B, H) * 0.5, Cw=0.0, alpha=0.0,
        Wy=Iy_tr / (H / 2), Wz=Iz_tr / (B / 2), ry=ry, rz=rz, y0=0.0, z0=0.0, r0=math.sqrt(ry ** 2 + rz ** 2),
        yc=0.0, zc=0.0, massa=Aa * RHO_ACO + Ac * 2500.0, tipo='PMistoP', dims=[H, B, t],
        fonte=f'pilar misto box C{fck_mpa:g} (NBR 8800 Anexo M)',
        geometria=[
            {'solido': True, 'material': 'aco', 'pts': [[-B / 2, -H / 2], [B / 2, -H / 2], [B / 2, H / 2], [-B / 2, H / 2]]},
            {'solido': True, 'material': 'concreto', 'pts': [[-Bi / 2, -Hi / 2], [Bi / 2, -Hi / 2], [Bi / 2, Hi / 2], [-Bi / 2, Hi / 2]]},
        ],
        meta={'subtipo': 'box', 'H_mm': H_mm, 'B_mm': B_mm, 't_mm': t_mm, 'fck_mpa': float(fck_mpa),
              'Aa': Aa, 'Ac': Ac, 'Ia_y': Ia_y, 'Ia_z': Ia_z, 'Ic_y': Ic_y, 'Ic_z': Ic_z},
    )


def pilar_misto_revestido(nome: str, perfil_aco_nome: str, b_mm: float, h_mm: float,
                          fck_mpa: float = 30.0, As_mm2: float = 452.0) -> Secao:
    """Pilar misto totalmente revestido (perfil I/W em concreto b x h + 4 barras de canto)."""
    from .materiais import propriedades_concreto_mpa
    sec_aco = por_nome(perfil_aco_nome)
    b, h = float(b_mm) / 1000.0, float(h_mm) / 1000.0
    if len(sec_aco.dims) >= 4:
        d_a, bf_a, tf_a, tw_a = [float(x) for x in sec_aco.dims[:4]]
    else:
        d_a, bf_a, tf_a, tw_a = 0.20, 0.15, 0.01, 0.006
    if b < bf_a + 0.04 or h < d_a + 0.04:
        raise ValueError('Concreto deve envolver totalmente o perfil de aco (min 20 mm por lado)')
    prop_c = propriedades_concreto_mpa(float(fck_mpa))
    n_mod = 200000.0 / prop_c['Ecs']
    Aa = sec_aco.A
    Ac = max(0.01, b * h - Aa)
    As = max(0.0, float(As_mm2) * 1e-6)
    Ic_y = max(1e-6, b * h ** 3 / 12.0 - sec_aco.Iy)
    Ic_z = max(1e-6, h * b ** 3 / 12.0 - sec_aco.Iz)
    zc = max(0.02, h / 2.0 - 0.045)
    yc = max(0.02, b / 2.0 - 0.045)
    Is_y = As * zc ** 2
    Is_z = As * yc ** 2
    A_tr = Aa + Ac / n_mod + As
    Iy_tr = sec_aco.Iy + Ic_y / n_mod + Is_y
    Iz_tr = sec_aco.Iz + Ic_z / n_mod + Is_z
    ry, rz = math.sqrt(Iy_tr / A_tr), math.sqrt(Iz_tr / A_tr)
    geo = [{'solido': True, 'material': 'concreto', 'pts': [[-b / 2, -h / 2], [b / 2, -h / 2], [b / 2, h / 2], [-b / 2, h / 2]]}]
    geo.extend(sec_aco.geometria or [])
    return Secao(
        nome=nome, A=A_tr, Iy=Iy_tr, Iz=Iz_tr, J=_j_retangulo(b, h) / max(n_mod, 1.0), Cw=0.0, alpha=0.0,
        Wy=Iy_tr / (h / 2), Wz=Iz_tr / (b / 2), ry=ry, rz=rz, y0=0.0, z0=0.0, r0=math.sqrt(ry ** 2 + rz ** 2),
        yc=0.0, zc=0.0, massa=Aa * RHO_ACO + Ac * 2500.0, tipo='PMistoR', dims=[h, b],
        fonte=f'pilar misto revestido C{fck_mpa:g} (NBR 8800 Anexo M)',
        geometria=geo,
        meta={
            'perfil_aco': perfil_aco_nome, 'b_mm': float(b_mm), 'h_mm': float(h_mm),
            'd_a_mm': d_a * 1000.0, 'bf_a_mm': bf_a * 1000.0, 'tf_a_mm': tf_a * 1000.0, 'tw_a_mm': tw_a * 1000.0,
            'fck_mpa': float(fck_mpa), 'As_mm2': float(As_mm2),
            'Aa': Aa, 'Ac': Ac, 'Ia_y': sec_aco.Iy, 'Ia_z': sec_aco.Iz,
            'Ic_y': Ic_y, 'Ic_z': Ic_z, 'Is_y': Is_y, 'Is_z': Is_z,
        },
    )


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
    if re.match(r'^\s*(?:VMISTA|MISTA)\s+.+\+\s*\d', txt, re.I):
        return False
    if re.match(r'^\s*(?:PMISTA_REV|PMISTA)\s+', txt, re.I):
        return False
    if re.match(r'^\s*(?:CONC_T|CONC_CIRC|CONC|CR_C|CC|CT|CR)\s*[\d.\sxX*]+$', txt, re.I):
        return False
    m = re.match(r'^\s*(2\s*(?:LF|RED|L|Ue|UENR|U)|\[|[A-Za-z]+)\s*(.*)$', txt, re.I)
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
    '2L 50x50x3', '2L 60x40x2 e8', '2U 150x50x2', '2U 150x50x2 e10', '2Ue 150x60x20x2', '2Ue 150x60x20x2 e10', 'CU 150x50x2',
    '2LF 30x30x2 e20' (cantoneiras de frente), '2RED 10 e30' (2 barras redondas D10 afastadas 30 mm),
    'W 150 x 13', 'IPE 200', 'CS 250 x 52', 'I 300x150x9.5x6.3', 'LLM 50.8 x 6.35', 'RET 50 x 6.35', 'RED 12.7'"""
    s = _do_usuario(nome) or _do_catalogo(nome)
    if s:
        return s
    txt = nome.replace(',', '.').strip()
    # pilares mistos: 'PMISTA BOX 200x200x6.3 C30', 'PMISTA TUBO 219x6.3 C30', 'PMISTA_REV W 200 x 35.9 + 350x350 C30'
    mpm = re.match(r'^\s*(PMISTA_REV|PMISTA)\s+(.+)$', txt, re.I)
    if mpm:
        tp_pm = mpm.group(1).upper()
        resto_pm = mpm.group(2).strip()
        fck_pm = 30.0
        mf = re.search(r'\bC\s*(\d{2})\b', resto_pm, re.I)
        if mf:
            fck_pm = float(mf.group(1))
            resto_pm = resto_pm[:mf.start()] + resto_pm[mf.end():]
        if tp_pm == 'PMISTA_REV' or '+' in resto_pm:
            partes = resto_pm.split('+')
            if len(partes) == 2:
                nums_c = [float(v) for v in re.findall(r'\d+(?:\.\d+)?', partes[1])]
                if len(nums_c) >= 2:
                    return pilar_misto_revestido(nome, partes[0].strip(), nums_c[0], nums_c[1], fck_mpa=fck_pm)
            raise ValueError(f'Pilar misto revestido "{nome}": use "PMISTA_REV <perfil> + <b>x<h> [C30]"')
        sub = 'tubo' if re.search(r'\bTUBO\b', resto_pm, re.I) else 'box'
        nums_p = [float(v) for v in re.findall(r'\d+(?:\.\d+)?', resto_pm)]
        if sub == 'tubo' and len(nums_p) >= 2:
            return pilar_misto_preenchido(nome, 'tubo', nums_p[:2], fck_mpa=fck_pm)
        if sub == 'box' and len(nums_p) >= 3:
            return pilar_misto_preenchido(nome, 'box', nums_p[:3], fck_mpa=fck_pm)
        if sub == 'box' and len(nums_p) == 2:
            return pilar_misto_preenchido(nome, 'box', [nums_p[0], nums_p[0], nums_p[1]], fck_mpa=fck_pm)
        raise ValueError(f'Pilar misto preenchido "{nome}": use "PMISTA BOX HxBxt [C30]" ou "PMISTA TUBO Dxt [C30]"')
    # vigas mistas: 'VMISTA W 250x32.7 + 120x1500' ou 'VMISTA I 300x150x9.5x6.3 + 120x1500 C30 hc75'
    mm = re.match(r'^\s*(?:VMISTA|MISTA)\s+(.+?)\s*\+\s*(.+)$', txt, re.I)
    if mm:
        perfil_aco = mm.group(1).strip()
        resto_laje = mm.group(2).strip()
        fck_m = 25.0
        mfck = re.search(r'\bC\s*(\d{2})\b', resto_laje, re.I)
        if mfck:
            fck_m = float(mfck.group(1))
            resto_laje = resto_laje[:mfck.start()] + resto_laje[mfck.end():]
        hc_m = 0.0
        tipo_laje = 'macica'
        nerv_par = bool(re.search(r'\bpar\b', resto_laje, re.I))      # 'hc75 par': nervuras paralelas a viga
        mhc = re.search(r'\bhc\s*=?\s*(\d+(?:\.\d+)?)\b', resto_laje, re.I)
        if mhc:
            hc_m = float(mhc.group(1))
            tipo_laje = 'steel_deck'
            resto_laje = resto_laje[:mhc.start()] + resto_laje[mhc.end():]
        nums_l = [float(v) for v in re.findall(r'\d+(?:\.\d+)?', resto_laje)]
        if len(nums_l) >= 2:
            try:
                sv = viga_mista(nome, perfil_aco, nums_l[0], nums_l[1], fck_mpa=fck_m, hc_mm=hc_m, tipo_laje=tipo_laje)
                sv.meta['nervura'] = 'par' if nerv_par and hc_m > 0 else 'perp'
                return sv
            except (ValueError, np.linalg.LinAlgError, ZeroDivisionError) as ex:
                raise ValueError(f'Viga mista "{nome}": dimensoes invalidas ({ex})')
        raise ValueError(f'Viga mista "{nome}": use "VMISTA <perfil> + <hf>x<bf> [C25] [hc75]"')
    # concreto armado: 'CONC 200x500', 'CONC_T 600x120x200x500', 'CONC_CIRC 400'
    mc = re.match(r'^\s*(CONC_T|CONC_CIRC|CONC|CT|CC)\s*(.*)$', txt, re.I)
    if mc:
        tc = mc.group(1).upper()
        nums_c = [float(v) for v in re.findall(r'\d+(?:\.\d+)?', mc.group(2))]
        try:
            if tc == 'CONC' and len(nums_c) == 2:
                return concreto_retangular(nome, nums_c[0], nums_c[1])
            if tc in ('CONC_T', 'CT') and len(nums_c) == 4:
                return concreto_t(nome, *nums_c)
            if tc in ('CONC_CIRC', 'CC') and len(nums_c) == 1:
                return concreto_circular(nome, nums_c[0])
        except (ValueError, np.linalg.LinAlgError, ZeroDivisionError) as ex:
            raise ValueError(f'Secao de concreto "{nome}": dimensoes invalidas ({ex})')
        raise ValueError(f'Secao de concreto "{nome}" nao reconhecida (use CONC bxh, CONC_T bfxhfx bwx h ou CONC_CIRC D)')
    # compostos: '2L 50x50x3', '2L 50x3', '2L 60x40x2 e8', '2U 150x50x2', '2Ue 150x60x20x2 e10'
    # (e = afastamento entre os perfis em mm, chapas espacadoras; omitido = encostados)
    m = re.match(r'^\s*2\s*(LF|RED|L|Ue|UENR|U)(?![A-Za-z])\s*(.*)$', txt, re.I)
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
            if tp in ('UE', 'UENR') and len(nums) == 4:
                return duplo_ue(nome, *nums, e=e)
            if tp == 'RED' and len(nums) == 1:
                return barras_redondas_duplas(nome, nums[0], e)
        except (ValueError, np.linalg.LinAlgError, ZeroDivisionError) as ex:
            raise ValueError(f'Perfil "{nome}": dimensoes invalidas ({ex})')
        raise ValueError(f'Perfil "{nome}" nao reconhecido (use 2L/2LF b1 x b2 x t [e afastamento], '
                         f'2U bw x bf x t [e afastamento], 2Ue bw x bf x D x t [e afastamento] ou 2RED D e afastamento)')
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
