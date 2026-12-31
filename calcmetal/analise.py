"""Analise linear elastica de porticos espaciais (metodo da rigidez direta)."""
from __future__ import annotations
import warnings
from functools import lru_cache
from dataclasses import dataclass, field
from typing import Dict, List
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
from scipy.linalg import cholesky_banded, solve_banded
from scipy.sparse.csgraph import reverse_cuthill_mckee

from . import progresso
from .modelo import Modelo
from .elemento import (eixos_locais, matriz_transformacao, rigidez_local,
                       carga_equivalente_local, condensar, condensar_lote, geometrica_local, forca_pontual_local, carga_parcial_local)

COMPONENTES = ('N', 'Vy', 'Vz', 'T', 'My', 'Mz')


class ErroAnalise(Exception):
    mecanismo = None      # estrutura hipostatica: diagnostico dos nos soltos (ver Analise._diagnosticar)


@dataclass
class _BarraCalc:
    id: int
    gi: np.ndarray          # 12 indices globais
    R: np.ndarray
    T: np.ndarray
    L: float
    k_loc: np.ndarray       # ja condensada
    lib: np.ndarray
    E: float; Iy: float; Iz: float
    k_full: np.ndarray = None   # nao condensada (2a ordem)
    A: float = 0.0


@lru_cache(maxsize=4096)
def _pontos(L, n):
    x = np.linspace(0.0, L, n)
    x.setflags(write=False)
    return x


@lru_cache(maxsize=4096)
def _malha(L, n):
    """Malha x, passos dx e coordenadas normalizadas (x/L, 1 - x/L) para (L, n)."""
    x = _pontos(L, n)
    dx = np.diff(x)
    xi = x / L if L else np.zeros_like(x)
    omxi = 1.0 - xi
    dx.setflags(write=False)
    xi.setflags(write=False)
    omxi.setflags(write=False)
    return x, dx, xi, omxi


def _cholesky(K):
    """Fatora K so para saber se e positiva definida (LinAlgError se nao for). Renumerar os graus de liberdade nao muda
    a resposta e deixa a matriz em faixa estreita, bem mais rapida que a cheia."""
    p = reverse_cuthill_mckee(K.tocsr(), symmetric_mode=True)
    c = K.tocsr()[p][:, p].tocoo()
    n, faixa = K.shape[0], int(np.max(c.row - c.col, initial=0))
    if faixa > n // 3:
        return np.linalg.cholesky(K.toarray())
    b = c.row >= c.col
    ab = np.zeros((faixa + 1, n))
    ab[c.row[b] - c.col[b], c.col[b]] = c.data[b]
    return cholesky_banded(ab, lower=True, check_finite=False)


@dataclass
class Resultado:
    """Resultado de um caso ou combinacao."""
    nome: str
    analise: 'Analise'
    u: np.ndarray                                  # deslocamentos globais (n_gdl)
    reacoes: Dict[int, np.ndarray]                 # no -> 6 (apoios e molas)
    forcas_ext: Dict[int, np.ndarray]              # barra -> 12 forcas nas extremidades (locais)
    cargas_loc: Dict[int, List[tuple]] = field(default_factory=dict)  # barra -> [(fator, qa, qb, a, b)]
    # (a, b) = trecho carregado (None = barra inteira); forca concentrada: (fator, P, None, a, None)
    N2: Dict[int, float] = None        # esforco normal por barra (2a ordem: ativa P-delta interno)
    fator_E: float = 1.0               # reducao de rigidez usada na analise
    iteracoes: int = 0
    # cache (barra, n) -> esforcos / flecha: o resultado nao muda depois de criado, e a envoltoria,
    # o dimensionamento e o servidor consultam as mesmas barras varias vezes
    _cache: dict = field(default_factory=dict, repr=False, compare=False)
    _ns_e: dict = field(default_factory=dict, repr=False, compare=False)

    # ---- consultas -------------------------------------------------------------
    def deslocamento(self, no) -> np.ndarray:
        i = self.analise.idx_no[no]
        return self.u[6 * i:6 * i + 6].copy()

    def esforcos(self, barra, n=21) -> Dict[str, np.ndarray]:
        """Esforcos internos ao longo da barra (convencao vetorial, face positiva).
        N > 0 = tracao.  Retorna dict com 'x' e N, Vy, Vz, T, My, Mz, alem de
        deslocamentos locais 'uy', 'uz' (flecha)."""
        chave = ('e', barra, n)
        if chave in self._cache:
            return self._cache[chave]
        bc = self.analise.barras_calc[barra]
        L = bc.L
        xs = _pontos(L, n)
        if 1 < n < 801 and 800 % (n - 1) == 0:
            for n0 in self._ns_e.get(barra, ()):
                if (n0 - 1) % (n - 1) == 0 and 800 % (n0 - 1) == 0:
                    e0 = self._cache.get(('e', barra, n0))
                    if e0 is not None:
                        p = (n0 - 1) // (n - 1)
                        out = {k: (xs if k == 'x' else v[::p].copy()) for k, v in e0.items()}
                        self._cache[chave] = out
                        ns = self._ns_e.setdefault(barra, [])
                        if n not in ns:
                            ns.append(n)
                        return out
        if n < 801:      # integra numa malha fina e interpola nos pontos pedidos
            e = self.esforcos(barra, 801)
            if n > 1 and 800 % (n - 1) == 0:              # os pontos pedidos ja sao pontos da malha fina
                p = 800 // (n - 1)
                out = {k: (xs if k == 'x' else v[::p].copy()) for k, v in e.items()}
            else:
                out = {k: (xs if k == 'x' else np.interp(xs, e['x'], v)) for k, v in e.items()}
            # a malha fina (9 x 801 valores por barra e combinacao) passava de 1 GB com 500 barras: so ficam os
            # pontos pedidos; outra quantidade de pontos refaz a malha
            self._cache.pop(('e', barra, 801), None)
            self._cache[chave] = out
            if n > 1 and 800 % (n - 1) == 0:
                ns = self._ns_e.setdefault(barra, [])
                if n not in ns:
                    ns.append(n)
            return out
        x, dx, xi, omxi = _malha(L, n)
        n = len(x)
        f = self.forcas_ext[barra]
        # integrais acumuladas (trapezios) feitas em bloco nos 3 eixos / 2 planos de uma vez
        # (mesma aritmetica de _cumint/_flecha, so vetorizada: o calculo era o gargalo da envoltoria)

        def ci(Y):
            out = np.zeros_like(Y)
            out[..., 1:] = np.cumsum(0.5 * (Y[..., 1:] + Y[..., :-1]) * dx, axis=-1)
            return out

        cargas = self.cargas_loc.get(barra)
        if cargas:
            Q = np.zeros((3, n))
            degraus = []
            tem_q = False
            for fat, qa, qb, a, b in cargas:
                if qb is None:                        # forca concentrada em x = a
                    degraus.append((fat, qa, a))
                elif a is None:
                    tem_q = True
                    Q += fat * (np.outer(qa, omxi) + np.outer(qb, xi))
                else:                                 # trecho a..b
                    tem_q = True
                    s = np.clip((x - a) / max(b - a, 1e-12), 0.0, 1.0)
                    dentro = (x >= a - 1e-12) & (x <= b + 1e-12)
                    Q += fat * (np.outer(qa, (1 - s) * dentro) + np.outer(qb, s * dentro))
            if tem_q:
                Iqx, Iqy, Iqz = ci(Q)
            else:
                Iqx = np.zeros(n); Iqy = np.zeros(n); Iqz = np.zeros(n)
            for fat, Pl, a in degraus:                # integral acumulada de uma forca concentrada = degrau
                hv = (x >= a - 1e-12).astype(float)
                Iqx = Iqx + fat * Pl[0] * hv; Iqy = Iqy + fat * Pl[1] * hv; Iqz = Iqz + fat * Pl[2] * hv
            # integral (x - s) q(s) ds  =  integral acumulada da integral acumulada
            Mqy, Mqz = ci(np.vstack((Iqy, Iqz)))
            N = -(f[0] + Iqx)
            Vy = -(f[1] + Iqy)
            Vz = -(f[2] + Iqz)
            T = np.full(n, -f[3])
            My = -(f[4] + x * f[2] + Mqz)
            Mz = -(f[5] - x * f[1] - Mqy)
        else:
            N = np.full(n, -f[0])
            Vy = np.full(n, -f[1])
            Vz = np.full(n, -f[2])
            T = np.full(n, -f[3])
            My = -(f[4] + x * f[2])
            Mz = -(f[5] - x * f[1])
        # flechas: integra curvatura com condicoes de contorno nos deslocamentos das pontas
        ul = bc.T @ self.u[bc.gi]
        EIz, EIy = bc.E * self.fator_E * bc.Iz, bc.E * self.fator_E * bc.Iy
        v0, vL = np.array([ul[1], ul[2]]), np.array([ul[7], ul[8]])
        tmp = np.empty((2, n - 1))
        W1 = np.empty((2, n))
        W2 = np.empty((2, n))
        W2[:, 0] = 0.0

        def flechas(Mz, My):          # (uy, uz) = _flecha(Mz/EIz, ...), _flecha(-My/EIy, ...)
            np.divide(Mz, EIz, out=W1[0])
            np.negative(My, out=W1[1])
            W1[1] /= EIy
            np.add(W1[:, 1:], W1[:, :-1], out=tmp)
            np.multiply(tmp, 0.5, out=tmp)
            np.multiply(tmp, dx, out=tmp)
            np.cumsum(tmp, axis=1, out=W2[:, 1:])
            np.add(W2[:, 1:], W2[:, :-1], out=tmp)
            np.multiply(tmp, 0.5, out=tmp)
            np.multiply(tmp, dx, out=tmp)
            W1[:, 0] = 0.0
            np.cumsum(tmp, axis=1, out=W1[:, 1:])
            a = (vL - v0 - W1[:, -1]) / L
            res = np.empty((2, n))
            np.multiply(a[:, None], x, out=res)
            res += v0[:, None]
            res += W1
            return res
        uy, uz = flechas(Mz, My)
        if self.N2 is not None and abs(self.N2.get(barra, 0.0)) > 0:
            # P-delta interno: M(x) = M1(x) - N*w_rel(x) (plano xz) ; Mz + N*v_rel (plano xy)
            Nb = self.N2[barra]
            My1, Mz1 = My, Mz
            # equilibrio do trecho [0, x] na configuracao deformada: M(x) = M1(x) - N (u(x) - u(0)).
            # As forcas de extremidade (K + KG) u ja contem a parcela N*Delta/L da rotacao da corda;
            # descontar so N (u - corda) deixava um erro N*Delta na ponta final (ex.: topo de pilar em
            # balanco com M = P*Delta em vez de 0; tirante com 3,6 kN.m espurios).
            corda = lambda u: u[0]
            # tracao (Nb > 0): a iteracao simples oscila e diverge quando N > pi^2 EI/L^2 (ex.: tirante
            # esbelto), embora a solucao exista (a tracao enrijece). O problema e linear: resolve direto
            # por diferencas finitas (tridiagonal)  EIz uy'' - N uy = Mz1 - N uy0 ;
            # EIy uz'' - N uz = -My1 - N uz0, com os deslocamentos das pontas da analise global.
            # Compressao: iteracao simples, que diverge so acima da carga critica (aviso abaixo).
            if Nb > 0:
                h2 = (L / (n - 1))**2
                def resolve(EI, rhs, a, b):
                    ab = np.empty((3, n - 2))
                    ab[0, 0] = 0.0
                    ab[2, -1] = 0.0
                    c_ei = EI / h2
                    ab[0, 1:] = ab[2, :-1] = c_ei
                    ab[1, :] = -2 * c_ei - Nb
                    r = rhs[1:-1].copy()
                    r[0] -= c_ei * a
                    r[-1] -= c_ei * b
                    return np.concatenate(([a], solve_banded((1, 1), ab, r, overwrite_ab=True, overwrite_b=True, check_finite=False), [b]))
                uy = resolve(EIz, Mz1 - Nb * v0[0], v0[0], vL[0])
                uz = resolve(EIy, -My1 - Nb * v0[1], v0[1], vL[1])
            for _ in range(1 if Nb > 0 else 100):
                My = My1 - Nb * (uz - corda(uz))
                Mz = Mz1 + Nb * (uy - corda(uy))
                uy_n, uz_n = flechas(Mz, My)
                if Nb > 0:
                    uy, uz = uy_n, uz_n
                    break                     # tracao: solucao direta acima (exata)
                dif = max(np.abs(uy_n - uy).max(), np.abs(uz_n - uz).max())
                uy, uz = uy_n, uz_n
                if dif < 1e-12 + 1e-9 * max(np.abs(uy).max(), np.abs(uz).max()):
                    break
            else:
                # compressao acima da carga critica da propria barra: a barra flamba. Nao interrompe o
                # calculo inteiro: usa os momentos de 1a ordem e avisa; o dimensionamento reprova a
                # barra na compressao (NcRd < Ne) e aparece como NAO PASSA.
                uy, uz = flechas(Mz1, My1)
                My, Mz = My1, Mz1
                msg = (f'Barra {barra}: compressao N = {Nb:.2f} kN acima da carga critica da propria barra '
                       f'(flambagem) em "{self.nome}" - P-delta interno ignorado; a barra reprova na compressao')
                if msg not in self.analise.avisos:
                    self.analise.avisos.append(msg)
                self._cache[chave] = out = dict(x=x, N=N, Vy=Vy, Vz=Vz, T=T, My=My, Mz=Mz, uy=uy, uz=uz)
                return out
            My = My1 - Nb * (uz - corda(uz))
            Mz = Mz1 + Nb * (uy - corda(uy))
        out = dict(x=x, N=N, Vy=Vy, Vz=Vz, T=T, My=My, Mz=Mz, uy=uy, uz=uz)
        self._cache[chave] = out
        return out

    def flecha_relativa(self, barra, n=41) -> float:
        """Maior flecha (m) em relacao a corda entre as extremidades (planos y e z locais)."""
        chave = ('f', barra, n)
        if chave in self._cache:
            return self._cache[chave]
        e = self.esforcos(barra, n)
        x, L = e['x'], e['x'][-1]
        out = 0.0
        for k in ('uy', 'uz'):
            u = e[k]
            out = max(out, float(np.abs(u - (u[0] + (u[-1] - u[0]) * x / L)).max()))
        self._cache[chave] = out
        return out

    def extremos(self, barra, n=41) -> Dict[str, tuple]:
        e = self.esforcos(barra, n)
        return {c: (float(e[c].min()), float(e[c].max())) for c in (*COMPONENTES, 'uy', 'uz')}


def _cumint(y, x):
    out = np.zeros_like(y)
    out[1:] = np.cumsum(0.5 * (y[1:] + y[:-1]) * np.diff(x))
    return out


def _flecha(curv, x, v0, vL):
    w = _cumint(_cumint(curv, x), x)
    L = x[-1]
    a = (vL - v0 - w[-1]) / L
    return v0 + a * x + w


class Analise:
    def __init__(self, modelo: Modelo):
        erros = modelo.validar()
        if erros:
            raise ErroAnalise('Modelo invalido:\n  - ' + '\n  - '.join(erros))
        self.m = modelo
        self.idx_no = {nid: i for i, nid in enumerate(modelo.nos)}
        self.ngdl = 6 * len(modelo.nos)
        self.avisos: List[str] = (list(getattr(modelo, 'avisos_perfis', []) or []) +
                                  list(getattr(modelo, 'avisos_paineis', []) or []) +
                                  list(getattr(modelo, 'avisos_moveis', []) or []) +
                                  list(getattr(modelo, 'avisos_combinacoes', []) or []))
        self.barras_calc: Dict[int, _BarraCalc] = {}
        trav = [f'{e}: nos {", ".join(str(n.id) for n in modelo.nos.values() if n.travamento[k])}'
                for k, e in enumerate('XYZ') if any(n.travamento[k] for n in modelo.nos.values())]
        if trav:
            self.avisos.append('HIPOTESE DO PROJETISTA - travamentos declarados por elementos fora do modelo (tercas, '
                               'contraventamento), que precisam existir na obra. A reacao nesses nos nao inclui a forca de contencao da flambagem: '
                               'dimensione o elemento de travamento a parte. Direcao '
                               + '; direcao '.join(trav))
        self._K_extra = None
        self._Kff_extra = None
        self._montar()
        self._casos: Dict[str, Resultado] = {}
        self._combs: Dict[str, Resultado] = {}
        self._mapa2: Dict[str, tuple] = {}       # nome -> (combinacao base, nocional, reducao)
        self._res2: Dict[str, Resultado] = {}
        self.info2 = None
        # tirantes (so tracao): combinacoes resolvidas de forma nao linear (barra comprimida sai)
        self.so_tracao = [b.id for b in modelo.barras.values() if getattr(b, 'so_tracao', False)]
        self.inativas: Dict[str, list] = {}      # combinacao -> tirantes desligados (comprimidos)
        if self.so_tracao:
            self.avisos.append(f'{len(self.so_tracao)} barra(s) so a tracao (tirantes): nas combinacoes, '
                               'tirante comprimido sai da analise; os casos de carga isolados sao lineares')

    # ------------------------------------------------------------------------------
    def _montar(self):
        m = self.m
        rows, cols, vals, instaveis = [], [], [], []
        for b in m.barras.values():
            ni, nf = m.nos[b.ni], m.nos[b.nf]
            sec, mat = m.secoes[b.secao], m.materiais[b.material]
            R, L = eixos_locais((ni.x, ni.y, ni.z), (nf.x, nf.y, nf.z), b.beta + sec.alpha)
            T = matriz_transformacao(R)
            k_full = rigidez_local(mat.E, mat.G, sec.A, sec.Iy, sec.Iz, sec.J, L)
            lib = np.array([*b.lib_i, *b.lib_f], bool)
            if lib[[4, 5, 10, 11]].all() and not lib[3] and not lib[9]:
                lib[9] = True      # barra de trelica (rotulada nas 2 pontas): so esforco axial
            try:
                k, _ = condensar(k_full, np.zeros(12), lib)
            except ValueError:
                solto = lambda v: ', '.join(c for c, x in zip(COMPONENTES, v) if x) or 'nada'
                instaveis.append(f'  Barra {b.id} (nos {b.ni}-{b.nf}): liberado no inicio: {solto(b.lib_i)}; no fim: {solto(b.lib_f)}')
                continue
            gi = np.r_[6 * self.idx_no[b.ni] + np.arange(6), 6 * self.idx_no[b.nf] + np.arange(6)]
            self.barras_calc[b.id] = _BarraCalc(b.id, gi, R, T, L, k, lib, mat.E, sec.Iy, sec.Iz, k_full, sec.A)
            kg = T.T @ k @ T
            rr, cc = np.meshgrid(gi, gi, indexing='ij')
            rows.append(rr.ravel()); cols.append(cc.ravel()); vals.append(kg.ravel())
        if instaveis:
            raise ErroAnalise(f'Liberacoes tornam {len(instaveis)} barra(s) instavel(is): ela se move sem nenhuma resistencia. '
                              'Prenda parte dos esforcos liberados.\n' + '\n'.join(instaveis[:40])
                              + (f'\n  ... e mais {len(instaveis) - 40} barra(s)' if len(instaveis) > 40 else ''))
        # molas
        for n in m.nos.values():
            for d, kv in enumerate(n.molas):
                if kv:
                    g = 6 * self.idx_no[n.id] + d
                    rows.append([g]); cols.append([g]); vals.append([kv])
        K = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                          shape=(self.ngdl, self.ngdl))
        restr = np.zeros(self.ngdl, bool)
        for n in m.nos.values():
            restr[6 * self.idx_no[n.id]:6 * self.idx_no[n.id] + 6] = n.restricoes
        if self._eh_plano_xz():
            for i in self.idx_no.values():
                restr[[6 * i + 1, 6 * i + 3, 6 * i + 5]] = True
            self.avisos.append('Modelo plano XZ sem cargas fora do plano: GDL fora do plano (uy, rx, rz) travados '
                               '(flambagem fora do plano continua verificada no dimensionamento por Lz)')
        # Rotacoes de no sem rigidez (no so com barras rotuladas): estabiliza com rigidez
        # artificial desprezivel na direcao sem rigidez e avisa.
        diag = np.abs(K.diagonal())
        escala = diag.max() if diag.size else 1.0
        extra_r, extra_c, extra_v, avisados = [], [], [], []
        for nid, i in self.idx_no.items():
            g = [6 * i + d for d in (3, 4, 5) if not restr[6 * i + d]]
            if not g:
                continue
            blk = K[g][:, g].toarray()
            w, V = np.linalg.eigh(blk)
            for lam, v in zip(w, V.T):
                if lam < 1e-9 * escala:
                    kv = 1e-6 * escala * np.outer(v, v)
                    rr, cc = np.meshgrid(g, g, indexing='ij')
                    extra_r.append(rr.ravel()); extra_c.append(cc.ravel()); extra_v.append(kv.ravel())
                    avisados.append(nid)
        if extra_v:
            self._K_extra = sp.csr_matrix((np.concatenate(extra_v), (np.concatenate(extra_r), np.concatenate(extra_c))),
                                          shape=K.shape)
            K = K + self._K_extra
            self.avisos.append('Rotacoes sem rigidez estabilizadas nos nos: '
                               + ', '.join(str(n) for n in sorted(set(avisados))))
        self._molas = [(6 * self.idx_no[n.id] + d, kv) for n in m.nos.values() for d, kv in enumerate(n.molas) if kv]
        self.escala = escala
        self.K = K
        self.restr = restr
        self.livres = np.where(~restr)[0]
        Kff = K[self.livres][:, self.livres].tocsc()
        try:
            self._lu = self._fatorar(Kff)
        except ErroAnalise:
            self._Kff_extra = self._estabilizar_rotacoes(Kff, escala)
            Kff = Kff + self._Kff_extra
            self._lu = self._fatorar(Kff)
        self.Kff = Kff

    def _eh_plano_xz(self):
        m = self.m
        if not m.nos:
            return False
        ys = [n.y for n in m.nos.values()]
        if max(ys) - min(ys) > 1e-9:
            return False
        for b in m.barras.values():                      # secoes com eixos inclinados acoplam os planos
            if abs(m.secoes[b.secao].alpha) > 1e-6 or abs((b.beta % 90)) > 1e-6:
                return False
        for c in m.cargas_nodais:
            if abs(c.F[1]) + abs(c.F[3]) + abs(c.F[5]) > 0:
                return False
        for c in m.cargas_dist:
            q = list(c.qi) + list(c.qf or ())
            if c.sistema == 'global' and any(abs(q[k]) > 0 for k in range(1, len(q), 3)):
                return False
            if c.sistema == 'local' and any(abs(q[k]) > 0 for k in range(1, len(q), 3)):
                return False
        for c in m.cargas_pont:
            if abs(c.F[1]) > 0:
                return False
        return True

    @staticmethod
    def _fatorar(Kff):
        if Kff.shape[0] == 0:
            return None
        with warnings.catch_warnings():
            warnings.simplefilter('error')
            try:
                lu = spla.splu(Kff)
            except (RuntimeError, Warning) as e:
                raise ErroAnalise('Estrutura hipostatica (mecanismo) - verifique apoios e rotulas. ' + str(e))
        if not np.all(np.isfinite(lu.U.diagonal())) or np.abs(lu.U.diagonal()).min() < 1e-11 * np.abs(lu.U.diagonal()).max():
            raise ErroAnalise('Estrutura hipostatica (mecanismo) - verifique apoios e rotulas.')
        return lu

    def _estabilizar_rotacoes(self, Kff, escala):
        """Modos de energia nula so de rotacao (ex.: barra girando em torno do proprio eixo entre
        apoios rotulados) recebem rigidez artificial desprezivel. Mecanismos com translacao: erro."""
        n = Kff.shape[0]
        grande, parcial = n > 4000, False
        if grande:                               # matriz grande: so os modos de menor rigidez
            nm = 80
            try:
                w, V = spla.eigsh(Kff, k=nm, sigma=-1e-7 * escala)
            except Exception:
                raise ErroAnalise('Estrutura hipostatica (mecanismo) - verifique apoios e rotulas.')
            parcial = int((w < 1e-9 * escala).sum()) == nm
        else:
            w, V = np.linalg.eigh(Kff.toarray())
        nulos = V[:, w < 1e-9 * escala]
        transl = np.array([g % 6 < 3 for g in self.livres])
        if nulos.shape[1]:
            # separa os mecanismos com translacao dos que sao so giro de barra
            _, sv, Vt = np.linalg.svd(nulos[transl], full_matrices=False)
            modos = nulos @ Vt.T[:, sv > 1e-6]
            if modos.shape[1]:
                self._diagnosticar(modos, transl, parcial)
        if grande:
            raise ErroAnalise('Estrutura hipostatica (mecanismo) - verifique apoios e rotulas.')
        self.avisos.append(f'{nulos.shape[1]} mecanismo(s) so de rotacao (giro de barra em torno do eixo) '
                           'estabilizado(s) com rigidez desprezivel')
        return sp.csc_matrix(1e-6 * escala * nulos @ nulos.T)

    def _diagnosticar(self, modos, transl, parcial=False):
        """Levanta ErroAnalise com .mecanismo = {n, parcial, carregado, casos, direcoes}:
          direcoes: [{eixo, nos (todos os que se movem nessa direcao), sugestao (nos que bastam travar)}]
          nos_giro: so quando o mecanismo e quase todo giro de barra (excesso de rotulas): nos que mais giram;
            travar deslocamento ali distorce os esforcos, por isso nao ha sugestao;
          casos: [{caso, parcela}] - casos de carga que empurram o mecanismo (parcela da carga sem equilibrio).
        A sugestao da preferencia as direcoes horizontais: travar em Z equivale a criar um apoio vertical."""
        ids = list(self.m.nos)
        gdl = self.livres[transl]
        B = modos[transl]                                    # linhas = translacoes livres, colunas = mecanismos
        move = np.linalg.norm(B, axis=1)
        sug, R = {0: [], 1: [], 2: []}, B.copy()
        for grupo in ((0, 1), (2,)):                         # pivoteamento: um travamento elimina um mecanismo
            idx = np.where(np.isin(gdl % 6, grupo))[0]
            while idx.size and sum(map(len, sug.values())) < B.shape[1]:
                nr = np.linalg.norm(R[idx], axis=1)
                i = idx[int(nr.argmax())]
                if nr.max() < 1e-3:
                    break
                sug[int(gdl[i] % 6)].append(ids[gdl[i] // 6])
                q = R[i] / np.linalg.norm(R[i])
                R = R - np.outer(R @ q, q)
        # so os nos que se movem de forma relevante (1 % do modo), mais os da sugestao
        nos = {k: sorted({ids[g // 6] for g, x in zip(gdl, move) if g % 6 == k and x > 1e-2} | set(sug[k])) for k in range(3)}
        giro = []
        if not any(sug.values()):
            nos = {k: [] for k in range(3)}
            rot = {}
            for g, x in zip(self.livres[~transl], np.linalg.norm(modos[~transl], axis=1)):
                rot[ids[g // 6]] = max(rot.get(ids[g // 6], 0.0), float(x))
            giro = sorted(n for n, x in rot.items() if x > 0.1 * max(rot.values()))
        casos = []
        for caso in self.m.casos:
            P = self._vetor_cargas(caso)[0][self.livres]
            tot = np.linalg.norm(P)
            parcela = float(np.linalg.norm(modos.T @ P) / tot) if tot > 1e-9 else 0.0
            if parcela > 1e-6:
                casos.append({'caso': caso, 'parcela': parcela})
        casos.sort(key=lambda c: -c['parcela'])
        dirs = [{'eixo': 'XYZ'[k], 'nos': nos[k], 'sugestao': sorted(sug[k])} for k in range(3) if nos[k]]
        lista = lambda v: ', '.join(map(str, v[:40])) + (f'... (+{len(v) - 40})' if len(v) > 40 else '')
        txt = ['Estrutura hipostatica (mecanismo com translacao): ha nos que podem se deslocar sem nenhuma barra resistir.']
        txt += [f'  Direcao {d["eixo"]} (u{d["eixo"].lower()}): {len(d["nos"])} no(s) solto(s): {lista(d["nos"])}' for d in dirs]
        if giro:
            txt.append(f'  O movimento e quase todo giro de barra: reveja rotulas e liberacoes nos nos {lista(giro)}.')
        if parcial:
            txt.append('  Modelo grande: a lista de nos pode estar incompleta.')
        if casos:
            txt.append('GRAVE: a carga empurra o mecanismo (nao ha equilibrio) nos casos: '
                       + ', '.join(c['caso'] for c in casos) + '.')
        else:
            txt.append('As cargas atuais nao empurram o mecanismo, mas sem travamento a estrutura e instavel nessa direcao.')
        txt.append('Modele as barras que faltam (tercas, contraventamento), corrija apoios e rotulas ou declare o '
                   'travamento dos nos onde ele existir na obra.')
        erro = ErroAnalise('\n'.join(txt))
        erro.mecanismo = dict(n=int(B.shape[1]), parcial=parcial, carregado=bool(casos), casos=casos, direcoes=dirs, nos_giro=giro)
        raise erro

    # ------------------------------------------------------------------------------
    def _vetor_cargas(self, caso, bruto=False):
        """Retorna (P global, p_eq condensado por barra, cargas locais). bruto=True devolve
        (cargas nodais diretas, p_eq NAO condensado por barra, cargas locais) para a 2a ordem.
        Guardado por (caso, bruto): cada caso entra em varias combinacoes e variantes de 2a ordem.
        Quem chama nao altera os vetores devolvidos (so le / soma em vetores novos)."""
        cache = self.__dict__.setdefault('_cache_cargas', {})
        if (caso, bruto) not in cache:
            cache[(caso, bruto)] = self._montar_vetor_cargas(caso, bruto)
        return cache[(caso, bruto)]

    def _montar_vetor_cargas(self, caso, bruto=False):
        m = self.m
        P = np.zeros(self.ngdl)
        p_eq_loc: Dict[int, np.ndarray] = {}
        cargas_loc: Dict[int, list] = {}
        for c in m.cargas_nodais:
            if c.caso == caso:
                i = 6 * self.idx_no[c.no]
                P[i:i + 6] += c.F
        lista = [(c.barra, c.qi, c.qf or c.qi, c.sistema, c.a, c.b) for c in m.cargas_dist if c.caso == caso]
        if caso == m.caso_peso_proprio:
            for b in m.barras.values():
                s = m.secoes[b.secao]
                # secao mista: a area e homogeneizada em aco; o peso real (perfil + concreto) esta na massa
                w = s.peso if s.tipo in ('VMista', 'PMistoP', 'PMistoR') else s.A * m.materiais[b.material].gamma
                lista.append((b.id, (0, 0, -w), (0, 0, -w), 'global', None, None))
        for bid, qi, qf, sis, a, b in lista:
            bc = self.barras_calc[bid]
            qa, qb = np.asarray(qi, float), np.asarray(qf, float)
            if sis == 'global':
                qa, qb = bc.R @ qa, bc.R @ qb
            if a is None and b is None:
                p = carga_equivalente_local(qa, qb, bc.L)
                ab = (None, None)
            else:
                a_, b_ = max(0.0, a or 0.0), min(bc.L, bc.L if b is None else b)
                p = carga_parcial_local(qa, qb, bc.L, a_, b_)
                ab = (a_, b_)
            p_eq_loc[bid] = p_eq_loc.get(bid, 0) + p
            cargas_loc.setdefault(bid, []).append((1.0, qa, qb, *ab))
        for c in m.cargas_pont:
            if c.caso != caso:
                continue
            bc = self.barras_calc[c.barra]
            Pl = np.asarray(c.F, float)
            if c.sistema == 'global':
                Pl = bc.R @ Pl
            a_ = min(bc.L, max(0.0, c.a))
            p_eq_loc[c.barra] = p_eq_loc.get(c.barra, 0) + forca_pontual_local(Pl, a_, bc.L)
            cargas_loc.setdefault(c.barra, []).append((1.0, Pl, None, a_, None))
        if bruto:
            return P, p_eq_loc, cargas_loc
        for bid, p in p_eq_loc.items():
            bc = self.barras_calc[bid]
            _, pc = condensar(_k_original(self, bid), p, bc.lib)
            p_eq_loc[bid] = pc
            P[bc.gi] += bc.T.T @ pc
        return P, p_eq_loc, cargas_loc

    def caso(self, nome) -> Resultado:
        if nome in self._casos:
            return self._casos[nome]
        P, p_eq, cargas_loc = self._vetor_cargas(nome)
        u = np.zeros(self.ngdl)
        if self._lu is not None:
            u[self.livres] = self._lu.solve(P[self.livres])
        Ku = self.K @ u
        reac = {}
        for n in self.m.nos.values():
            i = 6 * self.idx_no[n.id]
            if any(n.restricoes) or any(n.molas):
                ap = np.array(n.restricoes, bool)
                r = np.where(ap, Ku[i:i + 6] - P[i:i + 6], 0.0)
                r = r - np.where(ap, 0.0, np.array(n.molas, float) * u[i:i + 6])
                reac[n.id] = r
        forcas = {}
        for bid, bc in self.barras_calc.items():
            f = bc.k_loc @ (bc.T @ u[bc.gi])
            if bid in p_eq:
                f = f - p_eq[bid]
            forcas[bid] = f
        res = Resultado(nome, self, u, reac, forcas, cargas_loc)
        self._casos[nome] = res
        return res

    # ------------------------------------------------------------------ tirantes (so tracao)
    def _k_axial(self, bid):
        """Parcela axial (local, 12x12) da rigidez da barra: EA/L nos GDL 0 e 6."""
        bc = self.barras_calc[bid]
        k = np.zeros((12, 12))
        a = bc.k_loc[0, 0]
        k[0, 0] = k[6, 6] = a; k[0, 6] = k[6, 0] = -a
        return k

    def _alongamento(self, bid, u):
        bc = self.barras_calc[bid]
        ul = bc.T @ u[bc.gi]
        return ul[6] - ul[0]

    def _rigidez_sem(self, fora):
        """(K, fatoracao) da estrutura com os tirantes de `fora` desligados (1e-6 da rigidez axial)."""
        if not fora:
            return self.K, self._lu
        rr, cc, vv = [], [], []
        for bid in fora:
            bc = self.barras_calc[bid]
            kg = bc.T.T @ (-(1 - 1e-6) * self._k_axial(bid)) @ bc.T
            r_, c_ = np.meshgrid(bc.gi, bc.gi, indexing='ij')
            rr.append(r_.ravel()); cc.append(c_.ravel()); vv.append(kg.ravel())
        dK = sp.csr_matrix((np.concatenate(vv), (np.concatenate(rr), np.concatenate(cc))), shape=self.K.shape)
        K = self.K + dK
        Kff = (K[self.livres][:, self.livres]).tocsc()
        if self._Kff_extra is not None:
            Kff = Kff + self._Kff_extra
        return K, self._fatorar(Kff)

    def _combinacao_so_tracao(self, nome, fat):
        """Combinacao com tirantes: resolve K(S) u = P iterando o conjunto S de tirantes desligados
        (alongamento < 0). Tirante desligado fica com 1e-6 da rigidez axial (evita mecanismo)."""
        P = np.zeros(self.ngdl); p_eq = {}; cargas = {}
        for caso, f in fat.items():
            Pc, pe, cl = self._vetor_cargas(caso)
            P += f * Pc
            for k, v in pe.items():
                p_eq[k] = p_eq.get(k, 0) + f * v
            for k, lst in cl.items():
                cargas.setdefault(k, []).extend((f * t[0], *t[1:]) for t in lst)
        fora, u = set(), np.zeros(self.ngdl)
        K = self.K
        for it in range(40):
            K, lu = self._rigidez_sem(fora)
            u = np.zeros(self.ngdl)
            if lu is not None:
                u[self.livres] = lu.solve(P[self.livres])
            novo = {b for b in self.so_tracao if self._alongamento(b, u) < -1e-12}
            if novo == fora:
                break
            fora = novo
        else:
            self.avisos.append(f'{nome}: o conjunto de tirantes ativos nao estabilizou (40 iteracoes)')
        Ku = K @ u
        reac = {}
        for n in self.m.nos.values():
            i = 6 * self.idx_no[n.id]
            if any(n.restricoes) or any(n.molas):
                ap = np.array(n.restricoes, bool)
                r = np.where(ap, Ku[i:i + 6] - P[i:i + 6], 0.0)
                r = r - np.where(ap, 0.0, np.array(n.molas, float) * u[i:i + 6])
                reac[n.id] = r
        forcas = {}
        for bid, bc in self.barras_calc.items():
            k = bc.k_loc - (1 - 1e-6) * self._k_axial(bid) if bid in fora else bc.k_loc
            f = k @ (bc.T @ u[bc.gi])
            if bid in p_eq:
                f = f - p_eq[bid]
            forcas[bid] = f
        self.inativas[nome] = sorted(fora)
        return Resultado(nome, self, u, reac, forcas, cargas)

    def combinacao(self, nome) -> Resultado:
        if nome in self._combs:
            return self._combs[nome]
        fat = self.m.combinacoes[nome]
        if self.so_tracao:
            res = self._combinacao_so_tracao(nome, fat)
            self._combs[nome] = res
            return res
        u = np.zeros(self.ngdl); reac = {}; forcas = {}; cargas = {}
        for caso, f in fat.items():
            r = self.caso(caso)
            u += f * r.u
            for k, v in r.reacoes.items():
                reac[k] = reac.get(k, 0) + f * v
            for k, v in r.forcas_ext.items():
                forcas[k] = forcas.get(k, 0) + f * v
            for k, lst in r.cargas_loc.items():
                cargas.setdefault(k, []).extend((f * t[0], *t[1:]) for t in lst)
        for bid in self.barras_calc:
            forcas.setdefault(bid, np.zeros(12))
        res = Resultado(nome, self, u, reac, forcas, cargas)
        self._combs[nome] = res
        return res

    def resultado(self, nome) -> Resultado:
        if nome in self._mapa2:
            if nome not in self._res2:
                base, noc, red = self._mapa2[nome]
                self._res2[nome] = self.segunda_ordem(base, red, noc, rotulo=nome)
            return self._res2[nome]
        return self.combinacao(nome) if nome in self.m.combinacoes else self.caso(nome)

    # ================================================================== 2a ORDEM
    def _fatores(self, nome):
        return dict(self.m.combinacoes[nome]) if nome in self.m.combinacoes else {nome: 1.0}

    def _carga_combinada(self, nome, nocional=None):
        """(Pn bruto, p_raw por barra, cargas_loc, P linear equivalente) da combinacao."""
        Pn = np.zeros(self.ngdl); P_lin = np.zeros(self.ngdl)
        p_raw: Dict[int, np.ndarray] = {}; cl: Dict[int, list] = {}
        for caso, f in self._fatores(nome).items():
            pn, pr, c = self._vetor_cargas(caso, bruto=True)
            Pn += f * pn
            for k, v in pr.items():
                p_raw[k] = p_raw.get(k, 0) + f * v
            for k, lst in c.items():
                cl.setdefault(k, []).extend((f * t[0], *t[1:]) for t in lst)
            P_lin += f * self._vetor_cargas(caso)[0]
        if nocional:
            d, s = nocional
            gz = np.maximum(0.0, -P_lin[2::6])           # carga gravitacional por no
            H = np.zeros(self.ngdl)
            H[d::6] = s * 0.003 * gz
            Pn = Pn + H; P_lin = P_lin + H
        return Pn, p_raw, cl, P_lin

    def _pre_2a(self):
        """Dados fixos da montagem em 2a ordem (calculados uma vez por analise): indices da
        matriz esparsa, matrizes empilhadas (nb, 12, 12) e grupos de liberacoes."""
        if getattr(self, '_dados2', None) is None:
            ids = list(self.barras_calc)
            nb = len(ids)
            id_idx = {b: i for i, b in enumerate(ids)}
            if nb:
                gi = np.array([self.barras_calc[b].gi for b in ids], dtype=int)
                rr = np.repeat(gi, 12, axis=1).ravel()
                cc = np.tile(gi, (1, 12)).ravel()
                k_full = np.array([self.barras_calc[b].k_full for b in ids], dtype=float)
                g1 = np.array([geometrica_local(1.0, self.barras_calc[b].L, self.barras_calc[b].A,
                                                self.barras_calc[b].Iy, self.barras_calc[b].Iz) for b in ids], dtype=float)
                T = np.array([self.barras_calc[b].T for b in ids], dtype=float)
                Tt = np.swapaxes(T, 1, 2)
            else:
                gi = np.empty((0, 12), dtype=int)
                rr = cc = np.empty(0, dtype=int)
                k_full = g1 = T = Tt = np.empty((0, 12, 12), dtype=float)
            mr = np.array([g for g, _ in self._molas], dtype=int)
            mv = np.array([kv for _, kv in self._molas], dtype=float)
            rows = np.concatenate([rr, mr])
            cols = np.concatenate([cc, mr])
            grupos = {}
            for i, b in enumerate(ids):
                lib = tuple(bool(v) for v in self.barras_calc[b].lib)
                if any(lib):
                    grupos.setdefault(lib, []).append(i)
            grupos_lib = [(np.array(idxs, dtype=int), lib) for lib, idxs in grupos.items()]
            trac_idx = np.array([id_idx[b] for b in self.so_tracao], dtype=int)
            self._dados2 = (ids, id_idx, gi, rows, cols, k_full, g1, T, Tt, mv, grupos_lib, trac_idx)
        return self._dados2

    def _resolver_2a(self, Pn, p_raw, reducao, maxit=80, tol=1e-7):
        n = self.ngdl
        ids, id_idx, gi, rows, cols, k_full, g1, T, Tt, mv, grupos_lib, trac_idx = self._pre_2a()
        nb = len(ids)
        Nb = np.zeros(nb, dtype=float)
        P_raw = np.zeros((nb, 12), dtype=float)
        for bid, p in p_raw.items():
            P_raw[id_idx[bid]] = p
        k_base = reducao * k_full
        fora_idx = np.empty(0, dtype=int)                # tirantes comprimidos (desligados)
        for it in range(1, maxit + 1):
            Kk = k_base + Nb[:, None, None] * g1
            if fora_idx.size:
                kf = k_full[fora_idx].copy()
                a = kf[:, 0, 0] * (1 - 1e-6)
                kf[:, 0, 0] -= a; kf[:, 6, 6] -= a; kf[:, 0, 6] += a; kf[:, 6, 0] += a
                Kk[fora_idx] = reducao * kf
            Kc = Kk
            Pc = P_raw.copy() if grupos_lib else P_raw
            for idx, lib in grupos_lib:
                Kc[idx], Pc[idx] = condensar_lote(Kk[idx], P_raw[idx], lib)
            P = Pn.copy()
            if nb:
                Pg = (Tt @ Pc[..., None])[..., 0]
                np.add.at(P, gi, Pg)
                Kg = Tt @ Kc @ T
                vals = np.concatenate([Kg.ravel(), mv]) if mv.size else Kg.ravel()
            else:
                vals = mv
            K = sp.csr_matrix((vals, (rows, cols)), shape=(n, n))
            if self._K_extra is not None:
                K = K + self._K_extra
            Kff = K[self.livres][:, self.livres].tocsc()
            if self._Kff_extra is not None:
                Kff = Kff + self._Kff_extra
            try:
                lu = self._fatorar(Kff)
            except ErroAnalise:
                raise ErroAnalise('INSTABILIDADE: a estrutura perde a rigidez em 2a ordem (cargas acima da critica).')
            u = np.zeros(n)
            if lu is not None:
                u[self.livres] = lu.solve(P[self.livres])
            if nb:
                ul = (T @ u[gi][..., None])[..., 0]
                F = (Kc @ ul[..., None])[..., 0] - Pc
                Nn = 0.5 * (F[:, 6] - F[:, 0])
            else:
                F = np.empty((0, 12), dtype=float)
                Nn = np.empty(0, dtype=float)
            if trac_idx.size:
                along = ul[trac_idx, 6] - ul[trac_idx, 0]
                novo_idx = trac_idx[along < -1e-12]
                if novo_idx.size:
                    Nn[novo_idx] = 0.0
                mudou = not np.array_equal(novo_idx, fora_idx)
                fora_idx = novo_idx
            else:
                mudou = False
            dif = float(np.abs(Nn - Nb).max()) if nb else 0.0
            ref = max(1.0, float(np.abs(Nn).max()) if nb else 0.0)
            Nb = Nn
            if dif <= tol * ref and not mudou:
                break
        else:
            raise ErroAnalise('2a ordem nao convergiu - possivel instabilidade global (carga proxima da critica).')
        if Kff.shape[0] and Kff.shape[0] <= 3000:
            try:
                _cholesky(Kff)
            except np.linalg.LinAlgError:
                raise ErroAnalise('INSTABILIDADE: matriz de rigidez tangente nao positiva definida '
                                  '(cargas acima da critica de flambagem global).')
        forcas = {bid: F[i] for i, bid in enumerate(ids)}
        Nb_dict = {bid: float(Nb[i]) for i, bid in enumerate(ids)}
        fora = {ids[i] for i in fora_idx}
        return u, K, P, forcas, Nb_dict, it, fora

    def segunda_ordem(self, nome, reducao=1.0, nocional=None, rotulo=None) -> Resultado:
        """Analise P-Delta (com P-delta interno nas barras) de um caso ou combinacao."""
        Pn, p_raw, cl, _ = self._carga_combinada(nome, nocional)
        u, K, P, forcas, Nb, it, fora = self._resolver_2a(Pn, p_raw, reducao)
        if self.so_tracao:
            self.inativas[rotulo or nome] = sorted(fora)
        Ku = K @ u
        reac = {}
        for nn in self.m.nos.values():
            i = 6 * self.idx_no[nn.id]
            if any(nn.restricoes) or any(nn.molas):
                ap = np.array(nn.restricoes, bool)
                r = np.where(ap, Ku[i:i + 6] - P[i:i + 6], 0.0)
                r = r - np.where(ap, 0.0, np.array(nn.molas, float) * u[i:i + 6])
                reac[nn.id] = r
        return Resultado(rotulo or nome, self, u, reac, forcas, cl, N2=Nb, fator_E=reducao, iteracoes=it)

    def _linear_carga(self, P_lin, fora=()):
        """Deslocamentos de 1a ordem, com os tirantes de `fora` desligados."""
        u = np.zeros(self.ngdl)
        lu = self._rigidez_sem(fora)[1]
        if lu is not None:
            u[self.livres] = lu.solve(P_lin[self.livres])
        return u

    def preparar_segunda_ordem(self, elu, els, imperfeicoes=True, reducao='auto'):
        """Expande as combinacoes ELU com forcas nocionais (NBR 8800 4.9.7.1), calcula B2 e a
        classificacao de deslocabilidade e define a reducao de rigidez (0,8 se media/grande).
        Retorna a lista de nomes ELU expandidos; ELS passam a ser calculadas em 2a ordem sem
        imperfeicoes nem reducao."""
        xs = [nn.x for nn in self.m.nos.values()]; ys = [nn.y for nn in self.m.nos.values()]
        dirs = [0] if max(xs) - min(xs) > 1e-9 else []
        if max(ys) - min(ys) > 1e-9 and not self._eh_plano_xz():
            dirs.append(1)
        variantes, b2s, prontos = [], {}, {}
        for nome in elu:
            progresso.passo()
            _, _, _, P_lin = self._carga_combinada(nome)
            vtot = float(np.maximum(0, -P_lin[2::6]).sum())
            opcoes = [None]
            if imperfeicoes and dirs and vtot > 0:
                opcoes = []
                for d in dirs:
                    H = float(P_lin[d::6].sum())
                    if abs(H) > 1e-6 * max(vtot, 1.0):
                        opcoes.append((d, 1.0 if H > 0 else -1.0))
                    else:
                        opcoes += [(d, 1.0), (d, -1.0)]
            for noc in opcoes:
                rot = nome if noc is None else f'{nome} N{"XY"[noc[0]]}{"+" if noc[1] > 0 else "-"}'
                _, _, _, P_lin = self._carga_combinada(nome, noc)
                u1 = self._linear_carga(P_lin)
                h1 = max(np.abs(u1[0::6]).max(), np.abs(u1[1::6]).max())
                if h1 > 1e-9:
                    r2 = self.segunda_ordem(nome, 1.0, noc, rotulo=rot)
                    h2 = max(np.abs(r2.u[0::6]).max(), np.abs(r2.u[1::6]).max())
                    if self.inativas.get(rot):         # B2: 1a e 2a ordem com os mesmos tirantes desligados
                        u1 = self._linear_carga(P_lin, self.inativas[rot])
                        h1 = max(np.abs(u1[0::6]).max(), np.abs(u1[1::6]).max())
                    b2s[rot] = h2 / h1
                    prontos[rot] = r2
                variantes.append((rot, nome, noc))
        b2max = max(b2s.values(), default=1.0)
        classe = 'pequena' if b2max <= 1.1 else ('media' if b2max <= 1.4 else 'grande')
        if reducao == 'auto':
            red = 1.0 if classe == 'pequena' else 0.8
        else:
            red = float(reducao)
        self._mapa2.clear(); self._res2.clear()
        for rot, nome, noc in variantes:
            self._mapa2[rot] = (nome, noc, red)
            if red == 1.0 and rot in prontos:      # mesma analise (sem reducao): nao refaz
                self._res2[rot] = prontos[rot]
        for nome in els:
            self._mapa2[nome] = (nome, None, 1.0)
        self.info2 = dict(B2=b2s, B2max=b2max, classe=classe, reducao=red, imperfeicoes=imperfeicoes,
                          n_elu=len(variantes), direcoes=['XY'[d] for d in dirs])
        if classe == 'grande':
            self.avisos.append(f'Estrutura de GRANDE deslocabilidade (B2 = {b2max:.2f} > 1,4): a NBR 8800 exige '
                               'analise rigorosa; resultados P-Delta devem ser avaliados com cautela.')
        return [v[0] for v in variantes]

    # ---- casos locais (vento com cpe medio): valem so para vedacoes e seus apoios ----------------
    @property
    def barras_locais(self):
        iv = self.m.info_vento or {}
        return set(iv.get('barras_locais') or ())

    def combos_locais(self, nomes):
        """Nomes (combinacoes, variantes de 2a ordem ou casos) que contem um caso marcado como local
        (acoes[caso]['local']): so entram na verificacao das barras receptoras dos paineis de vento."""
        loc = {c for c, a in self.m.acoes.items() if a.get('local')}
        if not loc:
            return set()
        out = set()
        for nome in nomes:
            base = self._mapa2[nome][0] if nome in self._mapa2 else nome
            if loc & set(self._fatores(base)):
                out.add(nome)
        return out

    def envoltoria(self, nomes, n=41):
        """Maximos/minimos entre combinacoes. Retorna dict com:
        barras[bid][comp] = [min, comb_min, max, comb_max]   (comp em N, Vy, Vz, T, My, Mz)
        flecha[bid] = (flecha_rel_max_m, comb);  reacoes[no][gdl] = [min, cmin, max, cmax]
        desloc[no] = (|d|max_m, comb)
        Combinacoes com casos locais (cpe medio) entram so nas barras receptoras, sem reacoes."""
        inf = float('inf')
        barras = {b: {c: [inf, '', -inf, ''] for c in COMPONENTES} for b in self.barras_calc}
        flecha = {b: (0.0, '') for b in self.barras_calc}
        reac, desl = {}, {}
        locais, b_loc = self.combos_locais(nomes), self.barras_locais
        for nome in nomes:
            progresso.passo()
            r = self.resultado(nome)
            loc = nome in locais
            for b in self.barras_calc:
                if loc and b not in b_loc:
                    continue
                e = r.esforcos(b, n)
                for c in COMPONENTES:
                    v = barras[b][c]
                    lo, hi = float(e[c].min()), float(e[c].max())
                    if lo < v[0]: v[0], v[1] = lo, nome
                    if hi > v[2]: v[2], v[3] = hi, nome
                f = r.flecha_relativa(b, n)
                if f > flecha[b][0]:
                    flecha[b] = (f, nome)
            if loc:
                continue
            for no, rv in r.reacoes.items():
                lst = reac.setdefault(no, [[inf, '', -inf, ''] for _ in range(6)])
                for k in range(6):
                    if rv[k] < lst[k][0]: lst[k][0], lst[k][1] = float(rv[k]), nome
                    if rv[k] > lst[k][2]: lst[k][2], lst[k][3] = float(rv[k]), nome
            for no in self.m.nos:
                d = float(np.linalg.norm(r.deslocamento(no)[:3]))
                if d > desl.get(no, (0.0, ''))[0]:
                    desl[no] = (d, nome)
        return dict(barras=barras, flecha=flecha, reacoes=reac, desloc=desl)


def _k_original(an: Analise, bid):
    b = an.m.barras[bid]
    sec, mat = an.m.secoes[b.secao], an.m.materiais[b.material]
    return rigidez_local(mat.E, mat.G, sec.A, sec.Iy, sec.Iz, sec.J, an.barras_calc[bid].L)
