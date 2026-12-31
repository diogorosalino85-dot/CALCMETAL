"""
Elementos continuos: barras do modelo que formam UMA viga (ou pilar) dividida em trechos.

O modelo divide a viga em cada no onde chega outra barra. Este modulo junta os trechos de novo para:
  - membros(m)            : agrupar o resultado por viga;
  - flecha_vao(an, ...)   : flecha medida entre os APOIOS da viga, e nao entre os nos de cada trecho;
  - cargas_na_alma(an, ...): forcas concentradas (reacoes e vigas que chegam) para o Anexo D da NBR 14762.

Apoio de uma viga no no n: no restrito em Z; pilar chegando por baixo; no de trelica (barra inclinada no
mesmo plano vertical); ou barra que empurra a viga para cima quando toda a estrutura recebe carga
vertical para baixo (1 kN/m em todas as barras). O apoio nao depende da combinacao verificada.
"""
from __future__ import annotations
import math
import numpy as np

ANG_ELEMENTO = 2.0        # graus: acima disso o trecho seguinte nao e a mesma viga
FRAC_APOIO = 0.15         # reacao minima para contar como apoio, em relacao a maior reacao da viga
APOIO_MAX = 150           # mm: maior apoio considerado ao procurar o minimo necessario
VERTICAL = 0.9            # |dz|/L acima disso: pilar


def _vet(m, b, de=None):
    a, c = m.nos[b.ni], m.nos[b.nf]
    v = np.array([c.x - a.x, c.y - a.y, c.z - a.z])
    L = float(np.linalg.norm(v)) or 1.0
    return (v if de is None or de == b.ni else -v) / L, L


def membros(m):
    """Lista de elementos: {'id', 'barras': [ids em ordem], 'nos': [nos em ordem], 'L', 'perfil', 'pilar'}.
    Junta barras de mesmo perfil, material e beta, alinhadas, sem rotula entre elas."""
    viz = {}
    for b in m.barras.values():
        viz.setdefault(b.ni, []).append(b)
        viz.setdefault(b.nf, []).append(b)
    cosmin = math.cos(math.radians(ANG_ELEMENTO))
    rotulado = lambda b, n: any((b.lib_i if n == b.ni else b.lib_f)[k] for k in (4, 5))
    classe = lambda b: (b.secao, b.material, round(b.beta % 360, 3), bool(getattr(b, 'so_tracao', False)))

    def seguinte(b, n, usados):
        if rotulado(b, n):
            return None
        d = -_vet(m, b, n)[0]                     # sentido de quem sai da barra b pelo no n
        for o in viz[n]:
            if o.id != b.id and o.id not in usados and classe(o) == classe(b) and not rotulado(o, n) \
                    and float(d @ _vet(m, o, n)[0]) >= cosmin:
                return o
        return None
    usados, out = set(), []
    for b0 in m.barras.values():
        if b0.id in usados:
            continue
        usados.add(b0.id)
        seq, nos = [b0], [b0.ni, b0.nf]
        for frente in (True, False):
            b, n = b0, nos[-1] if frente else nos[0]
            while (o := seguinte(b, n, usados)) is not None:
                usados.add(o.id)
                n = o.nf if n == o.ni else o.ni
                b = o
                if frente:
                    seq.append(o); nos.append(n)
                else:
                    seq.insert(0, o); nos.insert(0, n)
        d, _ = _vet(m, b0)
        out.append(dict(id=min(b.id for b in seq), barras=[b.id for b in seq], nos=nos, perfil=b0.secao,
                        L=sum(_vet(m, b)[1] for b in seq), pilar=bool(abs(d[2]) > VERTICAL)))
    return out


class Elementos:
    """Elementos do modelo com apoios e forcas, calculados uma vez por analise (ver `de`)."""

    def __init__(self, an):
        self.an, self.m = an, an.m
        self.lista = membros(self.m)
        self.de_barra = {bid: e for e in self.lista for bid in e['barras']}
        self.viz = {}
        for b in self.m.barras.values():
            self.viz.setdefault(b.ni, []).append(b)
            self.viz.setdefault(b.nf, []).append(b)
        self._u = None
        self._vaos, self._flechas, self._forcas = {}, {}, {}

    @classmethod
    def de(cls, an):
        e = an.__dict__.get('_elementos')
        if e is None or e.an is not an:
            e = an.__dict__['_elementos'] = cls(an)
        return e

    # ------------------------------------------------------------------ geometria
    def outras(self, e, n):
        """Barras ligadas ao no n que nao fazem parte do elemento e."""
        dentro = set(e['barras'])
        return [b for b in self.viz[n] if b.id not in dentro]

    def _pilar_embaixo(self, e, n):
        return any((v := _vet(self.m, b, n)[0])[2] < -VERTICAL for b in self.outras(e, n))

    def _no_de_trelica(self, e, n):
        """Barra inclinada no mesmo plano vertical do elemento (diagonal, mao-francesa longitudinal)."""
        d = _vet(self.m, self.m.barras[e['barras'][0]])[0]
        lado = np.cross(d, (0.0, 0.0, 1.0))
        lado = lado / (np.linalg.norm(lado) or 1.0)
        for b in self.outras(e, n):
            v = _vet(self.m, b, n)[0]
            if abs(v @ lado) < 0.1 and 0.17 < abs(v[2]) < 0.985 and abs(v @ d) < 0.985:
                return True
        return False

    # ------------------------------------------------------------------ apoios e vaos
    def _reacoes_gravidade(self, e):
        """Forca vertical (+ = para cima) que o resto da estrutura faz na viga em cada no."""
        an, m = self.an, self.m
        if self._u is None:
            P = np.zeros(an.ngdl)
            self._meia = {}
            for b in m.barras.values():
                L = an.barras_calc[b.id].L
                for n in (b.ni, b.nf):
                    P[6 * an.idx_no[n] + 2] -= L / 2
                    self._meia[n] = self._meia.get(n, 0.0) + L / 2
            self._u = np.zeros(an.ngdl)
            if an._lu is not None:
                self._u[an.livres] = an._lu.solve(P[an.livres])
        f = {n: self._meia[n] for n in e['nos']}
        for bid in e['barras']:
            b, bc = m.barras[bid], an.barras_calc[bid]
            g = bc.T.T @ (bc.k_loc @ (bc.T @ self._u[bc.gi]))
            f[b.ni] += g[2]; f[b.nf] += g[8]
        return f

    def vaos(self, e):
        """[(i, j, balanco)]: indices em e['nos'] dos apoios (vao) ou apoio -> ponta (balanco)."""
        if e['id'] in self._vaos:
            return self._vaos[e['id']]
        nos, certo = e['nos'], set()
        for i, n in enumerate(nos):
            if self.m.nos[n].apoio[2] or self._pilar_embaixo(e, n) or self._no_de_trelica(e, n):
                certo.add(i)
        f = self._reacoes_gravidade(e)
        lim = FRAC_APOIO * max(max(f.values()), 1e-9)
        ap = sorted(certo | {i for i, n in enumerate(nos) if f[n] > lim and self.outras(e, n)})
        out = [(i, j, False) for i, j in zip(ap[:-1], ap[1:])]
        if ap and ap[0] > 0:
            out.append((ap[0], 0, True))
        if ap and ap[-1] < len(nos) - 1:
            out.append((ap[-1], len(nos) - 1, True))
        self._vaos[e['id']] = out
        return out

    # ------------------------------------------------------------------ flecha
    def flecha_vao(self, bid, els):
        """Pior flecha (m) do vao que contem a barra, medida entre os apoios da viga, nas combinacoes `els`.
        dict(desloc, comb, L, balanco, no_i, no_f, barras) ou None (barra unica ou viga sem apoio achado)."""
        e = self.de_barra[bid]
        if len(e['barras']) < 2 or e['pilar']:
            return None
        chave = (e['id'], tuple(els))
        if chave not in self._flechas:
            self._flechas[chave] = self._calcular_flechas(e, els)
        k = e['barras'].index(bid)
        return next((v for v in self._flechas[chave] if v['_k0'] <= k < v['_k1']), None)

    def _calcular_flechas(self, e, els):
        an, m = self.an, self.m
        d = _vet(m, m.barras[e['barras'][0]], e['nos'][0])[0]
        normal = np.array([0.0, 0.0, 1.0]) - d[2] * d
        normal /= np.linalg.norm(normal)
        s = np.concatenate(([0.0], np.cumsum([an.barras_calc[i].L for i in e['barras']])))
        out = []
        for i, j, bal in self.vaos(e):
            k0, k1 = min(i, j), max(i, j)
            out.append(dict(desloc=0.0, comb='', L=float(s[k1] - s[k0]), balanco=bal, no_i=e['nos'][i], no_f=e['nos'][j],
                            barras=e['barras'][k0:k1], _k0=k0, _k1=k1))
        for nome in els:
            rr = an.resultado(nome)
            xs, us = [], []
            for k, bid in enumerate(e['barras']):
                x, u = rr.esforcos(bid, 21), an.barras_calc[bid].R
                w = x['uy'] * float(u[1] @ normal) + x['uz'] * float(u[2] @ normal)
                direto = m.barras[bid].ni == e['nos'][k]
                xs.append(s[k] + (x['x'] if direto else x['x'][-1] - x['x'][::-1]))
                us.append(w if direto else w[::-1])
            for v in out:
                x, w = np.concatenate(xs[v['_k0']:v['_k1']]), np.concatenate(us[v['_k0']:v['_k1']])
                if v['balanco']:             # deslocamento da ponta em relacao ao apoio
                    ref = w[0] if e['nos'].index(v['no_i']) == v['_k0'] else w[-1]
                else:
                    ref = w[0] + (w[-1] - w[0]) * (x - x[0]) / v['L']
                f = float(np.abs(w - ref).max())
                if f > v['desloc']:
                    v.update(desloc=f, comb=nome)
        return out

    # ------------------------------------------------------------------ forcas concentradas na alma
    def _largura(self, b, d):
        """Largura (m) da secao da barra b medida na direcao d (o comprimento em que ela apoia a viga)."""
        geo = self.m.secoes[b.secao].geometria or []
        pts = [p for g in geo for p in g['pts']]
        if not pts:
            return None
        t = max(max(g['t']) if isinstance(g.get('t'), list) and g['t'] else 0.0 for g in geo)
        R = self.an.barras_calc[b.id].R
        return sum(abs(float(R[1 + k] @ d)) * (max(p[k] for p in pts) - min(p[k] for p in pts) + t) for k in (0, 1))

    def cargas_na_alma(self, e, combs):
        """{no: {'x': posicao (m), 'forcas': {comb: (F, c, origem)}}}. F (kN) no plano da alma, com sinal;
        c = largura de apoio (m) e origem 'informado' | 'modelo' | 'adotado'. Nao entram: no de trelica,
        ponta com ligacao rigida, pilar que passa pelo no (viga chega na face), apoio informado = 0 e
        terca/travessa sem apoio informado (parafusada pela alma no suporte)."""
        chave = (e['id'], tuple(combs))
        if chave in self._forcas:
            return self._forcas[chave]
        from ..analise import eixos_locais
        an, m, out = self.an, self.m, {}
        if e['pilar']:
            return self._forcas.setdefault(chave, out)
        d = _vet(m, m.barras[e['barras'][0]], e['nos'][0])[0]
        x = 0.0
        for k, n in enumerate(e['nos']):
            if k:
                x += an.barras_calc[e['barras'][k - 1]].L
            outras, no = self.outras(e, n), m.nos[n]
            segs = [e['barras'][i] for i in (k - 1, k) if 0 <= i < len(e['barras'])]
            info = next((v for i in segs if (v := (m.barras[i].dim or {}).get('c_apoio')) is not None), None)
            if info is None and any(getattr(m.barras[i], 'funcao', None) in ('terca', 'travessa') for i in segs):
                continue
            if info == 0 or not (outras or any(no.apoio[:3]) or any(no.molas[:3])) or self._no_de_trelica(e, n):
                continue
            dz = [_vet(m, b, n)[0][2] for b in outras]
            if any(v > VERTICAL for v in dz) and any(v < -VERTICAL for v in dz):
                continue
            b0 = m.barras[segs[0]]
            a, c_ = m.nos[b0.ni], m.nos[b0.nf]
            alma = eixos_locais((a.x, a.y, a.z), (c_.x, c_.y, c_.z), b0.beta)[0][2]
            forcas, momento = {}, 0.0
            larg = {b.id: self._largura(b, d) for b in outras}

            def ponta(rr, bid):                    # forcas do no sobre a barra (globais) e momento My local
                f, o = rr.forcas_ext[bid], 0 if m.barras[bid].ni == n else 6
                R = an.barras_calc[bid].R
                return R.T @ f[o:o + 3], float(math.hypot(f[o + 4], f[o + 5]))
            for nome in combs:
                rr = an.resultado(nome)
                F = 0.0
                for i in segs:
                    g, my = ponta(rr, i)
                    F += float(g @ alma)
                    momento = max(momento, my)
                if info is not None:
                    c, origem = float(info), 'informado'
                else:                              # quem mais empurra a viga nesse no e quem a apoia
                    pior = max(outras, key=lambda b: abs(float(ponta(rr, b.id)[0] @ alma)), default=None)
                    c = larg.get(pior.id) if pior is not None and not any(no.apoio[:3]) else None
                    c, origem = (c, 'modelo') if c else (0.020, 'adotado')
                forcas[nome] = (F, c, origem)
            if len(segs) == 1 and momento > 1e-2:   # ponta rigida (solda/chapa na alma): nao e apoio de contato
                continue
            out[n] = dict(x=x, forcas=forcas)
        return self._forcas.setdefault(chave, out)

    def esmagamento(self, bid, combs, sec, mat):
        """Pior aproveitamento da alma (NBR 14762 Anexo D) nas 2 pontas da barra: dict(razao, comb, no, F, c,
        origem, FRd, interna, duas_mesas) | None (sem forca concentrada) | 'fora' (caso fora das tabelas)."""
        from . import nbr14762
        e = self.de_barra[bid]
        b = self.m.barras[bid]
        cargas = self.cargas_na_alma(e, combs)
        alvo = [n for n in (b.ni, b.nf) if n in cargas]
        if not alvo:
            return None
        a = nbr14762._almas(sec, 'z')
        if a is None or sec.tipo not in nbr14762.TABELA_D:
            return 'fora'
        h, pior, cache = a[0] / 1000, None, {}
        for n in alvo:
            x = cargas[n]['x']
            for nome, (F, c, origem) in cargas[n]['forcas'].items():
                if abs(F) < 1e-3:
                    continue
                interna = min(x, e['L'] - x) - c / 2 > 1.5 * h
                duas = any(o != n and g[0] * F < 0 and abs(g[0]) > 1e-3 and abs(v['x'] - x) - (c + g[1]) / 2 < 1.5 * h
                           for o, v in cargas.items() for g in (v['forcas'][nome],))
                k = (round(c, 5), interna, duas)
                if k not in cache:
                    cache[k] = nbr14762.esmagamento_alma(sec, mat, c, interna, duas)
                if cache[k] is None:
                    return 'fora'
                r = abs(F) / cache[k]
                if pior is None or r > pior['razao']:
                    pior = dict(razao=r, comb=nome, no=n, F=abs(F), c=c, origem=origem, FRd=cache[k],
                                interna=interna, duas_mesas=duas)
        if pior and pior['razao'] > 1:           # menor apoio que passa, se houver
            pior['c_min'] = next((mm / 1000 for mm in range(20, APOIO_MAX + 1, 5) if (nbr14762.esmagamento_alma(
                sec, mat, mm / 1000, pior['interna'], pior['duas_mesas']) or 0) >= pior['F']), None)
            # largura suposta pelo programa nao reprova sozinha: pede o apoio minimo. Se nem APOIO_MAX resolve, reprova
            pior['conferir'] = pior['origem'] == 'adotado' and pior['c_min'] is not None
        return pior
