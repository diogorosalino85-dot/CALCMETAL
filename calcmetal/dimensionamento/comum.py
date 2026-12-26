"""Funcoes comuns as duas normas: flambagem global elastica, Cb, modulo plastico, curvas chi."""
from __future__ import annotations
import math
import numpy as np

FORMADOS_A_FRIO = {'U', 'Ue', 'Cr', 'Z', 'Ze', 'L', 'TR', 'CA', 'IE', '2L', '2U', '2Ue', 'CU', '2LF'}
LAMINADOS = {'W', 'HP', 'IPE', 'HE', 'HL', 'HD'}
SOLDADOS = {'CS', 'CVS', 'VS', 'PS', 'I'}
CONCRETO_TIPOS = {'CRet', 'CT', 'CCirc'}
MISTA_TIPOS = {'VMista'}
PILAR_MISTO_TIPOS = {'PMistoP', 'PMistoR'}


def norma_da_secao(sec):
    if sec.tipo in CONCRETO_TIPOS:
        return 'NBR 6118'
    if sec.tipo in MISTA_TIPOS:
        return 'NBR 8800 (Mista)'
    if sec.tipo in PILAR_MISTO_TIPOS:
        return 'NBR 8800 (Pilar Misto)'
    return 'NBR 14762' if sec.tipo in FORMADOS_A_FRIO else 'NBR 8800'


def cargas_globais(sec, E, G, Ly, Lz, Lt):
    """Retorna dict Ny, Nz, Nt e Ne (menor raiz da equacao cubica geral, eixos principais).
    Ny = flambagem em torno de y' (comprimento Ly), Nz = em torno de z', Nt = torcao."""
    Ny = math.pi**2 * E * sec.Iy / Ly**2
    Nz = math.pi**2 * E * sec.Iz / Lz**2
    r0 = sec.r0
    Nt = (math.pi**2 * E * sec.Cw / Lt**2 + G * sec.J) / r0**2
    y0, z0 = sec.y0, sec.z0
    if abs(y0) < 1e-6 * r0 and abs(z0) < 1e-6 * r0:
        Ne = min(Ny, Nz, Nt)
    else:
        # r0^2 (Ny-N)(Nz-N)(Nt-N) - N^2 y0^2 (Nz-N) - N^2 z0^2 (Ny-N) = 0
        s = 1.0 / max(Ny, Nz, Nt)                      # adimensionaliza
        a, b, c = Ny * s, Nz * s, Nt * s
        p = r0**2 * np.polymul(np.polymul([-1, a], [-1, b]), [-1, c])
        p = np.polysub(p, np.polymul([y0**2, 0, 0], [-1, b]))
        p = np.polysub(p, np.polymul([z0**2, 0, 0], [-1, a]))
        raizes = [r.real for r in np.roots(p) if abs(r.imag) < 1e-9 and r.real > 1e-12]
        Ne = min(raizes) / s if raizes else min(Ny, Nz, Nt)
    return dict(Ny=Ny, Nz=Nz, Nt=Nt, Ne=Ne)


def momento_critico_flt(sec, E, G, Lz, Lt, Cb, eixo='y'):
    """Momento critico elastico de FLT (NBR 14762 9.8.2.2 / formula classica).
    Flexao em torno de y' (forte): Me = Cb r0 sqrt(Nz Nt); em torno de z': Me = Cb r0 sqrt(Ny Nt).
    Perfis Z: fator 0,5 (NBR 14762)."""
    r0 = sec.r0
    Nt = (math.pi**2 * E * sec.Cw / Lt**2 + G * sec.J) / r0**2
    I = sec.Iz if eixo == 'y' else sec.Iy
    N = math.pi**2 * E * I / Lz**2
    Me = Cb * r0 * math.sqrt(N * Nt)
    if sec.tipo in ('Z', 'Ze'):
        Me *= 0.5
    return Me


TIPOS_CANTONEIRA = ('L', 'L lam')


def parametro_j(sec):
    """Parametro de monossimetria j = (1/2I) int c (c2 + d2) dA - c_cc (NBR 14762 Anexo E, E.2.1; AISI
    C3.1.2.1; Trahair: j = beta/2), nos eixos principais, para flexao em torno de y' (c = z') e de z'
    (c = y'). Integrado na geometria da secao (linha media com espessura ou retangulos solidos).
    Retorna (j_y, j_z) em m; (0, 0) sem geometria. O sinal depende da orientacao do eixo: so |j| e usado."""
    if getattr(sec, '_j', None) is not None:
        return sec._j
    th = math.radians(sec.alpha)
    c, s_ = math.cos(th), math.sin(th)

    def rot(y, z):
        y, z = y - sec.yc, z - sec.zc
        return y * c + z * s_, -y * s_ + z * c
    Iy = Iz = 0.0
    Sy = Sz = 0.0                     # int z'(z'2+y'2) dA ; int y'(y'2+z'2) dA
    ok = False
    for g in sec.geometria or []:
        pts = g.get('pts') or []
        if g.get('solido') and len(pts) == 4:
            (y0, z0), (y1, _), (_, z1) = pts[0], pts[1], pts[2]
            a = 1 / math.sqrt(3)
            for gy in (-a, a):
                for gz in (-a, a):
                    yy, zz = rot((y0 + y1) / 2 + gy * (y1 - y0) / 2, (z0 + z1) / 2 + gz * (z1 - z0) / 2)
                    dA = abs((y1 - y0) * (z1 - z0)) / 4
                    Sy += zz * (zz**2 + yy**2) * dA; Sz += yy * (yy**2 + zz**2) * dA
                    Iy += zz**2 * dA; Iz += yy**2 * dA
            ok = True
        elif 'pts' in g and 't' in g and not g.get('solido'):
            P = [rot(*p) for p in pts]
            ts = g['t'] if isinstance(g['t'], list) else [g['t']] * len(P)
            idx = list(range(len(P) - 1)) + ([len(P) - 1] if g.get('fechada') else [])
            for k, i in enumerate(idx):
                (ya, za), (yb, zb) = P[i], P[(i + 1) % len(P)]
                L = math.hypot(yb - ya, zb - za)
                tL = (ts[k] if k < len(ts) else ts[-1]) * L
                for w, u in ((1 / 6, 0.0), (4 / 6, 0.5), (1 / 6, 1.0)):        # Simpson: exato para cubicas
                    yy, zz = ya + (yb - ya) * u, za + (zb - za) * u
                    Sy += w * tL * zz * (zz**2 + yy**2); Sz += w * tL * yy * (yy**2 + zz**2)
                    Iy += w * tL * zz**2; Iz += w * tL * yy**2
            ok = True
    if not ok or Iy <= 0 or Iz <= 0:
        sec._j = (0.0, 0.0)
    else:
        sec._j = (Sy / (2 * Iy) - sec.z0, Sz / (2 * Iz) - sec.y0)
    return sec._j


def momento_critico_cantoneira(sec, E, G, Lz, Lt, Cb, eixo='y'):
    """Me de cantoneira simples (abas iguais: monossimetrica; desiguais: assimetrica).
    Me = Cs Ne [j + Cs (j2 + r0^2 Nt/Ne)^0,5] / Cm  (NBR 14762 Anexo E). O sentido do momento nao e
    conhecido aqui: adota-se o desfavoravel (Cs = -1 para j > 0), Me = Ne [(j2 + r0^2 Nt/Ne)^0,5 - |j|].
    Flexao em torno do eixo de simetria (j ~ 0) recai na formula classica com Cb; nos demais casos
    Cm = 1,0 (a favor da seguranca, momento uniforme). Ne = flambagem por flexao em torno do outro eixo."""
    jy, jz = parametro_j(sec)
    j = abs(jy if eixo == 'y' else jz)
    r0 = sec.r0
    Nt = (math.pi**2 * E * sec.Cw / Lt**2 + G * sec.J) / r0**2
    I = sec.Iz if eixo == 'y' else sec.Iy
    N = math.pi**2 * E * I / Lz**2
    if j < 1e-3 * r0:
        return Cb * r0 * math.sqrt(N * Nt), 0.0
    return N * (math.sqrt(j**2 + r0**2 * Nt / N) - j), j


TIPOS_U_ANEXO_E = ('U', 'Ue')


def momento_critico_u_eixo_fraco(sec, E, G, L, Lt, sentido):
    """Me de U/Ue fletido em torno do eixo perpendicular ao de simetria (eixo fraco z'), NBR 14762
    9.8.2.2 + Anexo E (correcao 20, 2026-11-30): Me = Cs Ne [j + Cs (j2 + r0^2 Nt/Ne)^0,5] / Cm.
    Ne = flambagem por flexao em torno do eixo de simetria (y', forte), comprimento L (= Ly).
    j orientado como no AISI (eixo apontando do centro de cisalhamento para o centroide).
    sentido '+' comprime a fibra com y' > 0 (mesma convencao do fsm.tensoes_referencia).
    Cs = +1 se a compressao fica do lado do centro de cisalhamento (alma comprimida), -1 se do lado
    das extremidades das mesas. Cm = 1,0 (a favor da seguranca). Retorna (Me, Cs, j)."""
    _, jz = parametro_j(sec)
    y0 = sec.y0
    j = -jz if y0 > 0 else jz
    Cs = (1.0 if y0 > 0 else -1.0) * (1.0 if sentido == '+' else -1.0)
    r0 = sec.r0
    Nt = (math.pi**2 * E * sec.Cw / Lt**2 + G * sec.J) / r0**2
    Ne = math.pi**2 * E * sec.Iy / L**2
    Me = Cs * Ne * (j + Cs * math.sqrt(j**2 + r0**2 * Nt / Ne))
    return Me, Cs, j


def cb(m_abs):
    """Cb a partir de |M| ao longo do trecho (vetor de valores igualmente espacados)."""
    m = np.abs(np.asarray(m_abs, float))
    n = len(m) - 1
    Mmax = m.max()
    if Mmax < 1e-12:
        return 1.0
    MA, MB, MC = (np.interp(f * n, np.arange(n + 1), m) for f in (0.25, 0.5, 0.75))
    return min(3.0, 12.5 * Mmax / (2.5 * Mmax + 3 * MA + 4 * MB + 3 * MC))


def chi_compressao(lam0):
    return 0.658 ** (lam0**2) if lam0 <= 1.5 else 0.877 / lam0**2


def modulo_plastico(sec):
    """(Zy, Zz) em m3 - por discretizacao da geometria (solidos ou parede fina)."""
    if sec.tipo in ('TC',):
        d, t = sec.dims
        Z = (d**3 - (d - 2 * t)**3) / 6
        return Z, Z
    if sec.tipo == 'RED':
        d = sec.dims[0]
        return d**3 / 6, d**3 / 6
    if sec.tipo == '2RED':                   # 2 barras redondas afastadas (cada uma inteira de um lado do eixo z')
        d, e = sec.dims
        return 2 * d**3 / 6, 2 * (math.pi * d**2 / 4) * (d / 2 + e / 2)
    pts, areas = [], []
    for g in sec.geometria:
        P = np.array(g['pts'])
        if g.get('solido') and len(P) == 4:
            y0, y1 = P[:, 0].min(), P[:, 0].max()
            z0, z1 = P[:, 1].min(), P[:, 1].max()
            ny = nz = 40
            ys = y0 + (np.arange(ny) + 0.5) * (y1 - y0) / ny
            zs = z0 + (np.arange(nz) + 0.5) * (z1 - z0) / nz
            Y, Zg = np.meshgrid(ys, zs)
            pts.append(np.c_[Y.ravel(), Zg.ravel()])
            areas.append(np.full(Y.size, (y1 - y0) * (z1 - z0) / (ny * nz)))
        elif not g.get('solido'):
            fech = g.get('fechada', False)
            idx = list(range(len(P) - 1)) + ([len(P) - 1] if fech else [])
            for k, i in enumerate(idx):
                p1, p2 = P[i], P[(i + 1) % len(P)]
                L = np.linalg.norm(p2 - p1)
                n = max(2, int(L / 0.001))
                s = (np.arange(n) + 0.5) / n
                pts.append(p1 + np.outer(s, p2 - p1))
                areas.append(np.full(n, L * g['t'][min(k, len(g['t']) - 1)] / n))
    P = np.vstack(pts); A = np.concatenate(areas)
    a = math.radians(sec.alpha)
    y, z = P[:, 0] - sec.yc, P[:, 1] - sec.zc
    yp, zp = y * math.cos(a) + z * math.sin(a), -y * math.sin(a) + z * math.cos(a)

    def Z(coord):
        o = np.argsort(coord)
        c, w = coord[o], A[o]
        acc = np.cumsum(w)
        pna = c[np.searchsorted(acc, acc[-1] / 2)]
        return float(np.sum(w * np.abs(c - pna)))
    return Z(zp), Z(yp)


# ------------------------------------------------------------- barras compostas de 2 perfis
def ligacoes_composta(sec, comp):
    """Barra composta comprimida (2 perfis ligados por chapas espacadoras / parafusos / solda a cada a):
    o indice de esbeltez de cada perfil entre ligacoes, a / r_i (r_i = menor raio de giracao do perfil
    isolado), nao deve passar de 1/2 do indice de esbeltez maximo da barra composta.
    Retorna None se a secao nao for composta; dict com razao = None se 'a' nao foi informado."""
    ri = getattr(sec, 'r_comp', None)
    if not ri:
        return None
    lam_max = max(comp['Ly'] / sec.ry, comp['Lz'] / sec.rz)
    a = comp.get('a')
    if not a:
        return dict(a=None, r_i=ri, lam_max=lam_max, lam_i=None, razao=None)
    lam_i = a / ri
    return dict(a=a, r_i=ri, lam_max=lam_max, lam_i=lam_i, razao=lam_i / (0.5 * lam_max))


def barras_isoladas(sec, comp):
    """Perfis afastados (2LF, 2RED) sem o espacamento 'a' das ligacoes: nao ha garantia de trabalho
    conjunto -> a compressao e a de 2 barras isoladas, cada uma com os mesmos comprimentos de flambagem."""
    return bool(getattr(sec, 'espacado', False)) and not comp.get('a')
