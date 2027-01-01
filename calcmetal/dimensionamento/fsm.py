"""
Metodo das Faixas Finitas (semi-analitico, apoio simples, 1 meia-onda) - curva de assinatura.
Calcula tensoes criticas elasticas de flambagem local e distorcional de secoes de parede fina,
usadas no Metodo da Resistencia Direta (NBR 14762:2010, Anexo C).

Formulacao classica (Cheung; Schafer - CUFSM): por faixa, GDL locais [u1 v1 w1 th1 u2 v2 w2 th2]
  u = (N1 u1 + N2 u2) sin(ky),  v = (N1 v1 + N2 v2) cos(ky),  w = Hermite(w,th) sin(ky),  k = pi/a
Matrizes integradas numericamente (Gauss) na largura e analiticamente no comprimento (a/2).
Tensao longitudinal de referencia: compressao positiva.
"""
from __future__ import annotations
import json
import math
import os
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
from scipy.linalg import eigh

NU = 0.3
_GX, _GW = np.polynomial.legendre.leggauss(5)


def _rigidez_faixa(b, t, a, E, sig1, sig2):
    k = math.pi / a
    G = E / (2 * (1 + NU))
    Dm = t * E / (1 - NU**2) * np.array([[1, NU, 0], [NU, 1, 0], [0, 0, 0]], float)
    Dm[2, 2] = t * G
    Db = E * t**3 / (12 * (1 - NU**2)) * np.array([[1, NU, 0], [NU, 1, 0], [0, 0, (1 - NU) / 2]])
    km = np.zeros((4, 4)); kb = np.zeros((4, 4))
    gu = np.zeros((2, 2)); gw = np.zeros((4, 4))
    for xg, wg in zip(_GX, _GW):
        x = b * (xg + 1) / 2
        w = wg * b / 2
        x_ = x / b
        N = np.array([1 - x_, x_]); dN = np.array([-1 / b, 1 / b])
        # membrana: [u1 v1 u2 v2]
        Bm = np.array([[dN[0], 0, dN[1], 0],
                       [0, -k * N[0], 0, -k * N[1]],
                       [k * N[0], dN[0], k * N[1], dN[1]]])
        km += w * Bm.T @ Dm @ Bm
        # flexao: [w1 th1 w2 th2]
        Nw = np.array([1 - 3 * x_**2 + 2 * x_**3, x * (1 - 2 * x_ + x_**2), 3 * x_**2 - 2 * x_**3, x * (x_**2 - x_)])
        dNw = np.array([(-6 * x_ + 6 * x_**2) / b, 1 - 4 * x_ + 3 * x_**2, (6 * x_ - 6 * x_**2) / b, -2 * x_ + 3 * x_**2])
        d2Nw = np.array([(-6 + 12 * x_) / b**2, (-4 + 6 * x_) / b, (6 - 12 * x_) / b**2, (-2 + 6 * x_) / b])
        Bb = np.vstack([-d2Nw, k**2 * Nw, -2 * k * dNw])
        kb += w * Bb.T @ Db @ Bb
        s = sig1 * N[0] + sig2 * N[1]
        gu += w * s * np.outer(N, N)
        gw += w * s * np.outer(Nw, Nw)
    fa = a / 2
    K = np.zeros((8, 8)); Kg = np.zeros((8, 8))
    im = [0, 1, 4, 5]; ib = [2, 3, 6, 7]
    K[np.ix_(im, im)] = fa * km
    K[np.ix_(ib, ib)] = fa * kb
    c = fa * k**2 * t
    iu, iv, iw = [0, 4], [1, 5], ib
    Kg[np.ix_(iu, iu)] = c * gu
    Kg[np.ix_(iv, iv)] = c * gu
    Kg[np.ix_(iw, iw)] = c * gw
    return K, Kg


def _transf(alpha):
    c, s = math.cos(alpha), math.sin(alpha)
    r = np.array([[c, 0, s, 0], [0, 1, 0, 0], [-s, 0, c, 0], [0, 0, 0, 1]])
    T = np.zeros((8, 8)); T[:4, :4] = r; T[4:, 4:] = r
    return T


class ModeloFSM:
    def __init__(self, nos, faixas, E):
        """nos: (n,2) coordenadas (m); faixas: lista (i, j, t)."""
        self.nos = np.asarray(nos, float)
        self.faixas = faixas
        self.E = E

    def lambda_critico(self, a, sigma):
        """Menor fator de carga para comprimento de meia-onda a e tensoes nodais sigma."""
        n = 4 * len(self.nos)
        rows, cols, vk, vg = [], [], [], []
        for i, j, t in self.faixas:
            pi, pj = self.nos[i], self.nos[j]
            d = pj - pi
            b = float(np.hypot(*d))
            k, kg = _rigidez_faixa(b, t, a, self.E, sigma[i], sigma[j])
            T = _transf(math.atan2(d[1], d[0]))
            idx = np.r_[4 * i:4 * i + 4, 4 * j:4 * j + 4]
            rr, cc = np.meshgrid(idx, idx, indexing='ij')
            rows.append(rr.ravel()); cols.append(cc.ravel())
            vk.append((T.T @ k @ T).ravel()); vg.append((T.T @ kg @ T).ravel())
        r, c = np.concatenate(rows), np.concatenate(cols)
        K = sp.coo_matrix((np.concatenate(vk), (r, c)), shape=(n, n)).toarray()
        Kg = sp.coo_matrix((np.concatenate(vg), (r, c)), shape=(n, n)).toarray()
        # (Kg - mu K) x = 0 ; maior mu -> menor lambda = 1/mu   (K positiva definida)
        mu = float(eigh(Kg, K, eigvals_only=True, subset_by_index=[n - 1, n - 1])[0])
        return 1.0 / mu if mu > 1e-15 else float('inf')

    def curva(self, sigma, comprimentos):
        return np.array([self.lambda_critico(a, sigma) for a in comprimentos])


def modelo_da_secao(sec, E, nsub_max=6):
    """Monta o modelo FSM a partir da geometria de parede fina da secao.
    Usa a primeira cadeia (secoes compostas por cadeias desconexas: a primeira representa o perfil)."""
    g = [c for c in sec.geometria if not c.get('solido')]
    if not g:
        return None
    cad = g[0]
    P0 = np.array(cad['pts'], float)
    ts0 = list(cad['t'])
    fechada = cad.get('fechada', False)
    perim = sum(np.linalg.norm(P0[(i + 1) % len(P0)] - P0[i]) for i in range(len(P0) - (0 if fechada else 1)))
    hmin = perim / 60
    # simplifica arcos: descarta pontos a menos de 0,5*hmin do ultimo mantido (exceto extremidades)
    keep = [0]
    for i in range(1, len(P0)):
        if i == len(P0) - 1 or np.linalg.norm(P0[i] - P0[keep[-1]]) >= 0.5 * hmin:
            keep.append(i)
    if fechada and len(keep) > 2 and np.linalg.norm(P0[keep[-1]] - P0[0]) < 0.5 * hmin:
        keep.pop()
    P = P0[keep]
    ts = [ts0[min(k, len(ts0) - 1)] for k in keep]
    nos, faixas = [P[0]], []
    nseg = len(P) if fechada else len(P) - 1
    for i in range(nseg):
        p1, p2 = P[i], P[(i + 1) % len(P)]
        L = np.linalg.norm(p2 - p1)
        nsub = int(min(nsub_max, max(1, round(L / hmin))))
        i0 = len(nos) - 1
        for k in range(1, nsub + 1):
            if fechada and i == nseg - 1 and k == nsub:
                faixas.append((len(nos) - 1, 0, ts[min(i, len(ts) - 1)]))
            else:
                nos.append(p1 + (p2 - p1) * k / nsub)
                faixas.append((len(nos) - 2, len(nos) - 1, ts[min(i, len(ts) - 1)]))
    return ModeloFSM(np.array(nos), faixas, E)


def _minimos(L, lam):
    idx = [i for i in range(1, len(lam) - 1) if lam[i] < lam[i - 1] and lam[i] <= lam[i + 1]]
    return [(float(L[i]), float(lam[i])) for i in idx]


def tensoes_referencia(sec, modelo, caso):
    """caso: 'N' (compressao uniforme), '+My', '-My', '+Mz', '-Mz' (tensao 1 na fibra mais comprimida)."""
    if caso == 'N':
        return np.ones(len(modelo.nos))
    a = math.radians(sec.alpha)
    y = modelo.nos[:, 0] - sec.yc
    z = modelo.nos[:, 1] - sec.zc
    yp, zp = y * math.cos(a) + z * math.sin(a), -y * math.sin(a) + z * math.cos(a)
    eixo = zp if caso[1:] == 'My' else yp
    s = eixo if caso[0] == '+' else -eixo          # compressao positiva onde eixo > 0
    smax = s.max()
    return s / smax if smax > 0 else s


_CACHE = {}


def criticos(sec, E, distorcional=True):
    """Retorna dict com tensoes criticas (kN/m2) e comprimentos de meia-onda:
    {'N': {'local': (sig, L), 'dist': (sig, L)}, '+My': ..., '-My', '+Mz', '-Mz'}"""
    # mesma chave em memoria e em disco: inclui A e Iy, para que um perfil editado com o mesmo nome
    # (Meus perfis) nao reaproveite as tensoes criticas antigas
    ck = f'{sec.nome}|{E:.0f}|{sec.A:.6e}|{sec.Iy:.6e}|v1'
    chave = ck
    if chave in _CACHE:
        return _CACHE[chave]
    disco = _ler_disco(_ARQ)                       # gravado nesta maquina
    if ck not in disco:
        disco_base = _ler_disco(_ARQ_BASE)         # distribuido com o programa (so leitura)
        if ck in disco_base:
            disco = disco_base
    if ck in disco:
        out = {k: {'local': tuple(v['local']), 'dist': tuple(v['dist'])} for k, v in disco[ck].items()}
        _CACHE[chave] = out
        return out
    mod = modelo_da_secao(sec, E)
    if mod is None:
        return None
    dmax = float(np.ptp(mod.nos, axis=0).max())
    L = np.logspace(math.log10(0.05 * dmax), math.log10(30 * dmax), 40)
    out = {}
    for caso in ('N', '+My', '-My', '+Mz', '-Mz'):
        sig = tensoes_referencia(sec, mod, caso)
        lam = mod.curva(sig, L)
        mins = _minimos(L, lam)
        loc = mins[0] if mins else (float('nan'), float('inf'))
        dis = mins[1] if (len(mins) > 1 and distorcional) else (float('nan'), float('inf'))
        out[caso] = {'local': (loc[1], loc[0]), 'dist': (dis[1], dis[0]), 'curva': (L, lam)}
    _CACHE[chave] = out
    disco[ck] = {k: {'local': v['local'], 'dist': v['dist']} for k, v in out.items()}
    _gravar_disco(disco)
    return out


_DIR_DADOS = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'dados')
# O cache versionado no Git nunca e regravado pelo calculo; perfis novos vao para o arquivo local (.gitignore)
_ARQ_BASE = os.path.join(_DIR_DADOS, 'fsm_cache.json')
_ARQ = os.path.join(_DIR_DADOS, 'fsm_cache_local.json')


def _ler_disco(arq):
    try:
        with open(arq, encoding='utf-8') as f:
            d = json.load(f)
        return {k: {c: {'local': [float(x) for x in v['local']], 'dist': [float(x) for x in v['dist']]}
                    for c, v in casos.items()} for k, casos in d.items()}
    except (OSError, ValueError):
        return {}


def _gravar_disco(d):
    from ..gravacao import gravar_json
    try:
        gravar_json(_ARQ, {k: {c: {'local': [str(x) for x in v['local']], 'dist': [str(x) for x in v['dist']]}
                               for c, v in casos.items()} for k, casos in d.items()})
    except OSError:
        pass
