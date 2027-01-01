"""Elemento de portico espacial (Euler-Bernoulli, 12 GDL)."""
from __future__ import annotations
import numpy as np


def eixos_locais(pi, pj, beta_graus=0.0):
    """Retorna (R, L): R 3x3 com os eixos locais (linhas) em coordenadas globais."""
    pi, pj = np.asarray(pi, float), np.asarray(pj, float)
    d = pj - pi
    L = float(np.linalg.norm(d))
    if L < 1e-9:
        raise ValueError('Barra com comprimento nulo')
    x = d / L
    Zg = np.array([0.0, 0.0, 1.0])
    if abs(x @ Zg) > 0.9999:           # barra vertical
        y = np.array([0.0, 1.0, 0.0])
    else:
        y = np.cross(Zg, x)
        y /= np.linalg.norm(y)
    z = np.cross(x, y)
    if beta_graus:
        b = np.radians(beta_graus)
        c, s = np.cos(b), np.sin(b)
        y, z = c * y + s * z, -s * y + c * z
    return np.vstack([x, y, z]), L


def matriz_transformacao(R):
    T = np.zeros((12, 12))
    for k in range(4):
        T[3 * k:3 * k + 3, 3 * k:3 * k + 3] = R
    return T


def rigidez_local(E, G, A, Iy, Iz, J, L):
    k = np.zeros((12, 12))
    a = E * A / L
    t = G * J / L
    k[0, 0] = k[6, 6] = a; k[0, 6] = -a
    k[3, 3] = k[9, 9] = t; k[3, 9] = -t
    # flexao no plano x-y (em torno de z): uy (1,7), rz (5,11)
    c1, c2, c3, c4 = 12 * E * Iz / L**3, 6 * E * Iz / L**2, 4 * E * Iz / L, 2 * E * Iz / L
    k[1, 1] = k[7, 7] = c1; k[1, 7] = -c1
    k[1, 5] = k[1, 11] = c2; k[5, 7] = k[7, 11] = -c2
    k[5, 5] = k[11, 11] = c3; k[5, 11] = c4
    # flexao no plano x-z (em torno de y): uz (2,8), ry (4,10)
    c1, c2, c3, c4 = 12 * E * Iy / L**3, 6 * E * Iy / L**2, 4 * E * Iy / L, 2 * E * Iy / L
    k[2, 2] = k[8, 8] = c1; k[2, 8] = -c1
    k[2, 4] = k[2, 10] = -c2; k[4, 8] = k[8, 10] = c2
    k[4, 4] = k[10, 10] = c3; k[4, 10] = c4
    return np.triu(k) + np.triu(k, 1).T


def geometrica_local(N, L, A, Iy, Iz):
    """Matriz de rigidez geometrica (consistente) do portico espacial. N > 0 = tracao."""
    g = np.zeros((12, 12))
    g[1, 1] = g[7, 7] = 6 / 5; g[1, 7] = -6 / 5
    g[1, 5] = g[1, 11] = L / 10; g[5, 7] = g[7, 11] = -L / 10
    g[5, 5] = g[11, 11] = 2 * L**2 / 15; g[5, 11] = -L**2 / 30
    g[2, 2] = g[8, 8] = 6 / 5; g[2, 8] = -6 / 5
    g[2, 4] = g[2, 10] = -L / 10; g[4, 8] = g[8, 10] = L / 10
    g[4, 4] = g[10, 10] = 2 * L**2 / 15; g[4, 10] = -L**2 / 30
    # Sem o termo de torcao N*(Iy+Iz)/A: o elemento nao tem grau de empenamento (Cw), entao esse termo
    # gerava "flambagem por torcao pura" espuria com N = G*J*A/(Iy+Iz) - poucos kN em perfis formados a
    # frio abertos (ex.: banzo [ 75x40x1.2 continuo: ~6 kN) - e a 2a ordem global acusava instabilidade.
    # Flambagem por torcao/flexo-torcao de cada barra e verificada no dimensionamento (NBR 14762, com Cw).
    # A, Iy, Iz ficam na assinatura por compatibilidade.
    g = np.triu(g) + np.triu(g, 1).T
    return N / L * g


def carga_equivalente_local(qa, qb, L):
    """Forcas nodais equivalentes (12) para carga linear qa->qb (vetores locais 3)."""
    qa, qb = np.asarray(qa, float), np.asarray(qb, float)
    dq = qb - qa
    p = np.zeros(12)
    # axial
    p[0] = L * (2 * qa[0] + qb[0]) / 6
    p[6] = L * (qa[0] + 2 * qb[0]) / 6
    # transversal y  (uniforme qa + triangular dq crescendo para o fim)
    p[1] = qa[1] * L / 2 + dq[1] * 3 * L / 20
    p[7] = qa[1] * L / 2 + dq[1] * 7 * L / 20
    p[5] = qa[1] * L**2 / 12 + dq[1] * L**2 / 30
    p[11] = -qa[1] * L**2 / 12 - dq[1] * L**2 / 20
    # transversal z  (momentos com sinal oposto)
    p[2] = qa[2] * L / 2 + dq[2] * 3 * L / 20
    p[8] = qa[2] * L / 2 + dq[2] * 7 * L / 20
    p[4] = -qa[2] * L**2 / 12 - dq[2] * L**2 / 30
    p[10] = qa[2] * L**2 / 12 + dq[2] * L**2 / 20
    return p


def _singular(krr):
    """True se os GDL liberados formam um mecanismo. Escala cada GDL pela propria rigidez: comparar o determinante
    com o maior termo reprovava barras validas de parede fina (GJ/L milhares de vezes menor que EI/L)."""
    d = np.abs(np.diag(krr))
    if not d.all():
        return True
    e = 1 / np.sqrt(d)
    return np.abs(np.linalg.eigvalsh(krr * np.outer(e, e))).min() < 1e-9


def _singular_lote(krr):
    """Versao em bloco de _singular para krr de forma (m, nr, nr)."""
    d = np.abs(np.diagonal(krr, axis1=1, axis2=2))
    if not d.all():
        return True
    e = 1.0 / np.sqrt(d)
    return bool(np.abs(np.linalg.eigvalsh(krr * (e[:, :, None] * e[:, None, :]))).min() < 1e-9)


def condensar(k, p, liberados):
    """Condensacao estatica dos GDL liberados (rotulas). Retorna (k, p) 12x12 / 12."""
    r = [i for i in range(12) if liberados[i]]
    if not r:
        return k, p
    c = [i for i in range(12) if not liberados[i]]
    krr = k[np.ix_(r, r)]
    if _singular(krr):
        raise ValueError('Liberacoes tornam a barra instavel')
    kcr = k[np.ix_(c, r)]
    X = np.linalg.solve(krr, kcr.T)        # krr^-1 krc
    kk = np.zeros((12, 12)); pp = np.zeros(12)
    kk[np.ix_(c, c)] = k[np.ix_(c, c)] - kcr @ X
    pp[c] = p[c] - X.T @ p[r]
    return kk, pp


def condensar_lote(K, P, liberados):
    """Condensacao estatica em bloco para m barras com as mesmas liberacoes.
    K: (m, 12, 12), P: (m, 12). Retorna (K, P) com as mesmas formas."""
    r = [i for i in range(12) if liberados[i]]
    if not r or len(K) == 0:
        return K, P
    c = [i for i in range(12) if not liberados[i]]
    ri = np.asarray(r, int)
    ci = np.asarray(c, int)
    krr = K[:, ri[:, None], ri[None, :]]
    if _singular_lote(krr):
        raise ValueError('Liberacoes tornam a barra instavel')
    kk = np.zeros_like(K)
    pp = np.zeros_like(P)
    if not c:
        return kk, pp
    kcr = K[:, ci[:, None], ri[None, :]]
    X = np.linalg.solve(krr, np.swapaxes(kcr, 1, 2))
    kk[:, ci[:, None], ci[None, :]] = K[:, ci[:, None], ci[None, :]] - kcr @ X
    pp[:, ci] = P[:, ci] - (np.swapaxes(X, 1, 2) @ P[:, ri, None])[..., 0]
    return kk, pp


def _hermite(xi, L):
    """Funcoes de forma: axial (1-xi, xi) e flexao N1, N2 (giro i), N3, N4 (giro f)."""
    N1 = 1 - 3 * xi**2 + 2 * xi**3
    N2 = L * xi * (1 - xi)**2
    N3 = 3 * xi**2 - 2 * xi**3
    N4 = L * xi**2 * (xi - 1)
    return 1 - xi, xi, N1, N2, N3, N4


def forca_pontual_local(P, a, L):
    """Forcas nodais equivalentes (12) de uma forca concentrada P (local 3) a distancia a do no inicial."""
    P = np.asarray(P, float)
    xi = min(1.0, max(0.0, a / L))
    a0, a1, N1, N2, N3, N4 = _hermite(xi, L)
    p = np.zeros(12)
    p[0], p[6] = P[0] * a0, P[0] * a1
    p[1], p[7], p[5], p[11] = P[1] * N1, P[1] * N3, P[1] * N2, P[1] * N4
    p[2], p[8], p[4], p[10] = P[2] * N1, P[2] * N3, -P[2] * N2, -P[2] * N4
    return p


_GX, _GW = np.polynomial.legendre.leggauss(5)


def carga_parcial_local(qa, qb, L, a, b):
    """Forcas nodais equivalentes (12) de carga linear qa (em x = a) -> qb (em x = b), local 3.
    Gauss de 5 pontos: exato (carga linear x funcao de forma cubica)."""
    qa, qb = np.asarray(qa, float), np.asarray(qb, float)
    a, b = max(0.0, a), min(L, b)
    if b - a <= 1e-12:
        return np.zeros(12)
    p = np.zeros(12)
    for g, w in zip(_GX, _GW):
        s = 0.5 * (g + 1)
        x = a + s * (b - a)
        p += forca_pontual_local(qa + (qb - qa) * s, x, L) * w * 0.5 * (b - a)
    return p
