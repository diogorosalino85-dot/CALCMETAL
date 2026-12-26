"""Plantas de formas por nivel, elevacao de formas (portico plano) e planta de locacao de pilares/fundacoes."""
from __future__ import annotations
import math

from ..dimensionamento.comum import CONCRETO_TIPOS, MISTA_TIPOS, PILAR_MISTO_TIPOS
from .modelo_prancha import Hachura, Linha, Polilinha, Texto, br, caixa_texto
from .layout import Bloco, Zonas, melhor_escala
from .simbologia import ESC_ELEVACAO, bolha_eixo, cotas_cadeia_h, cotas_cadeia_v, cota_h, cota_v, nivel, retangulo, titulo

LETRAS = 'ABCDEFGHJKLMNPQRSTUVWXYZ'
TOL = 0.02     # m


def valores(vs, tol: float = TOL) -> list[float]:
    """Valores distintos em ordem crescente."""
    out: list[float] = []
    for v in sorted(vs):
        if not out or v - out[-1] > tol:
            out.append(v)
    return out


def nome_eixo(i: int, letra: bool, p: float | None = None, m=None) -> str:
    """Nome do eixo i na posicao p (m): o dado pelo usuario (m.eixos_ref), senao numero em X e letra em Y.
    Fora dos eixos do usuario usa o anterior com apostrofo (2' = entre 2 e 3), para nao repetir nomes."""
    ref = sorted((getattr(m, 'eixos_ref', None) or {}).get('y' if letra else 'x') or [], key=lambda a: a['p'])
    if ref and p is not None:
        ig = next((a for a in ref if abs(a['p'] - p) < TOL), None)
        ant = [a for a in ref if a['p'] < p]
        return str(ig['n']) if ig else (f"{ant[-1]['n']}'" if ant else f"{ref[0]['n']}''")
    if not letra:
        return str(i + 1)
    return LETRAS[i % 24] * (1 + i // 24)


def vertical(m, b) -> bool:
    a, z = m.nos[b.ni], m.nos[b.nf]
    return math.hypot(a.x - z.x, a.y - z.y) < 0.05 * max(abs(a.z - z.z), 1e-9)


def rotulo_elemento(m, b) -> str:
    t = m.secoes[b.secao].tipo
    if vertical(m, b) or b.funcao in ('pilar', 'pilar_andar', 'pilar_fechamento'):
        return f'P{b.id}'
    return f'VM{b.id}' if t in MISTA_TIPOS else f'V{b.id}'


def _largura_altura_mm(sec) -> tuple[float, float]:
    """(largura em planta, altura em elevacao) da viga, em mm."""
    mt, d = getattr(sec, 'meta', None) or {}, [x * 1000 for x in (sec.dims or [0.15, 0.15])]
    if sec.tipo == 'CRet':
        return mt.get('b_mm', d[0]), mt.get('h_mm', d[-1])
    if sec.tipo == 'CT':
        return mt['bw_mm'], mt['h_mm']
    if sec.tipo in MISTA_TIPOS:
        da = mt.get('sec_aco_dims') or [0.25, 0.15]
        return da[1] * 1000, d[0]
    return (d[1] if len(d) > 1 else d[0]), d[0]


def dimensoes_globais_pilar(m, an, bid: int) -> tuple[float, float]:
    """Dimensoes do pilar (mm) ao longo de X e Y globais, pelos eixos locais usados na analise."""
    sec = m.secoes[m.barras[bid].secao]
    meta = getattr(sec, 'meta', None) or {}
    if 'd_mm' in meta:
        return float(meta['d_mm']), float(meta['d_mm'])
    d = [x * 1000.0 for x in (sec.dims or [0.2, 0.2])]
    if sec.tipo == 'CRet':
        by, hz = meta.get('b_mm', d[0]), meta.get('h_mm', d[-1])
    else:
        hz, by = d[0], (d[1] if len(d) > 1 else d[0])
    bc = getattr(an, 'barras_calc', {}).get(bid) if an is not None else None
    R = getattr(bc, 'R', None)
    y_loc = (abs(float(R[1][0])), abs(float(R[1][1]))) if R is not None else (0.0, 1.0)
    return (float(by), float(hz)) if y_loc[0] > y_loc[1] else (float(hz), float(by))


def largura_pilar(m, an, bid: int, u: tuple[float, float]) -> float:
    dx, dy = dimensoes_globais_pilar(m, an, bid)
    return dx if abs(u[0]) >= abs(u[1]) else dy


class Rotulos:
    """Evita textos sobrepostos: so aceita um rotulo se a caixa dele estiver livre."""
    def __init__(self):
        self.obstaculos: list[tuple] = []
        self.textos: list[tuple] = []

    def reservar(self, x0, y0, x1, y1):
        self.obstaculos.append((x0, y0, x1, y1))

    def reservar_barra(self, xa, ya, xb, yb, hw):
        """Reserva a faixa ocupada por uma barra inclinada (quadradinhos ao longo do eixo)."""
        n = max(1, int(math.hypot(xb - xa, yb - ya) / 1.5))
        k = max(0.25, 0.8 * hw)
        for i in range(n + 1):
            x, y = xa + (xb - xa) * i / n, ya + (yb - ya) * i / n
            self.obstaculos.append((x - k, y - k, x + k, y + k))

    def por(self, candidatos: list[Texto], so_textos: bool = False) -> Texto | None:
        """Primeiro candidato livre (so_textos: ignora os obstaculos do desenho)."""
        cx = self.textos if so_textos else self.textos + self.obstaculos
        for t in candidatos:
            p = caixa_texto(t, 0.2)
            c = (min(q[0] for q in p), min(q[1] for q in p), max(q[0] for q in p), max(q[1] for q in p))
            if all(c[2] <= k[0] or c[0] >= k[2] or c[3] <= k[1] or c[1] >= k[3] for k in cx):
                self.textos.append(c)
                return t
        return None


def eixos_planta(xs, ys, ox, oy, e, w, h, folga: float = 5.0, m=None) -> list:
    """Eixos com bolhas (numeros em X, letras em Y) e cotas parciais e totais em cm. e = mm de papel por m."""
    out = []
    px, py = [ox + x * e for x in xs], [oy + y * e for y in ys]
    x0, x1, y0, y1 = min(px, default=ox), max(px, default=ox), min(py, default=oy), max(py, default=oy)
    topo, esq = y1 + folga + 13.0, x0 - folga - 13.0
    for i, x in enumerate(px):
        if i and x - px[i - 1] < 7.0:
            continue
        out.append(Linha(x, y0 - 3.0, x, topo, 'EIXOS', 0.13, 'eixo'))
        out += bolha_eixo(x, topo + 3.2, nome_eixo(i, False, xs[i], m))
    for i, y in enumerate(py):
        if i and y - py[i - 1] < 7.0:
            continue
        out.append(Linha(esq, y, x1 + 3.0, y, 'EIXOS', 0.13, 'eixo'))
        out += bolha_eixo(esq - 3.2, y, nome_eixo(i, True, ys[i], m))
    if len(px) > 1:
        out += cotas_cadeia_h(px, y1, folga + 3.0, [f'{(b - a) * 100:.0f}' for a, b in zip(xs, xs[1:])])
        if len(px) > 2:
            out.append(cota_h(px[0], px[-1], y1, folga + 8.0, f'{(xs[-1] - xs[0]) * 100:.0f}'))
    if len(py) > 1:
        out += cotas_cadeia_v(py, x0, -(folga + 3.0), [f'{(b - a) * 100:.0f}' for a, b in zip(ys, ys[1:])])
        if len(py) > 2:
            out.append(cota_v(py[0], py[-1], x0, -(folga + 8.0), f'{(ys[-1] - ys[0]) * 100:.0f}'))
    return out


def _barras_forma(m):
    ok = CONCRETO_TIPOS | MISTA_TIPOS | PILAR_MISTO_TIPOS
    return [b for b in m.barras.values() if m.secoes[b.secao].tipo in ok]


def _planta_nivel(m, an, zn: float, esc: int) -> Bloco:
    e = 1000.0 / esc
    bs = _barras_forma(m)
    vig = [b for b in bs if not vertical(m, b) and abs(m.nos[b.ni].z - zn) < TOL and abs(m.nos[b.nf].z - zn) < TOL]
    pil = [b for b in bs if vertical(m, b) and min(m.nos[b.ni].z, m.nos[b.nf].z) - TOL <= zn <= max(m.nos[b.ni].z, m.nos[b.nf].z) + TOL]
    itens, rot = [], Rotulos()
    vistos: dict = {}
    for b in sorted(pil, key=lambda q: -max(m.nos[q.ni].z, m.nos[q.nf].z)):       # nome do lance que chega no nivel
        n = m.nos[b.ni]
        vistos[(round(n.x, 2), round(n.y, 2))] = b
    tx = []
    for b in vig:
        a, z = m.nos[b.ni], m.nos[b.nf]
        dx, dy = z.x - a.x, z.y - a.y
        L = math.hypot(dx, dy) or 1.0
        ux, uy = dx / L, dy / L
        bw, hh = _largura_altura_mm(m.secoes[b.secao])
        s = max(0.4, bw / 2000.0 * e)
        pa, pz = (a.x * e, a.y * e), (z.x * e, z.y * e)
        cam = 'FORMAS_CONC' if m.secoes[b.secao].tipo in CONCRETO_TIPOS else 'ACO_PERFIL'
        itens.append(Polilinha([(pa[0] - uy * s, pa[1] + ux * s), (pz[0] - uy * s, pz[1] + ux * s), (pz[0] + uy * s, pz[1] - ux * s),
                                (pa[0] + uy * s, pa[1] - ux * s)], True, cam, 0.35, preenchimento='#ffffff'))
        ang = math.degrees(math.atan2(uy, ux))
        if ang > 90.1 or ang < -89.9:
            ang += 180
        nx, ny = -math.sin(math.radians(ang)), math.cos(math.radians(ang))
        txt = f'{rotulo_elemento(m, b)} ({bw / 10:.0f}×{hh / 10:.0f})'
        cand = [Texto((pa[0] + (pz[0] - pa[0]) * f) + nx * (s + 1.0) * k, (pa[1] + (pz[1] - pa[1]) * f) + ny * (s + 1.0) * k - (0), t, h, 'TEXTOS',
                      'centro', 'base' if k > 0 else 'topo', ang, True, fundo=True)
                for t, h in ((txt, 1.8), (txt.split(' ')[0], 1.8), (txt.split(' ')[0], 1.5)) for k in (1, -1) for f in (0.5, 0.35, 0.65)]
        tx.append(cand)
    for (x, y), b in vistos.items():
        dx, dy = (d / 1000.0 * e for d in dimensoes_globais_pilar(m, an, b.id))
        dx, dy = max(dx, 1.2), max(dy, 1.2)
        if m.secoes[b.secao].tipo == 'CCirc':
            pts = [(x * e + dx / 2 * math.cos(math.pi * k / 16), y * e + dx / 2 * math.sin(math.pi * k / 16)) for k in range(32)]
        else:
            pts = retangulo(x * e - dx / 2, y * e - dy / 2, dx, dy)
        itens += [Polilinha(pts, True, 'FORMAS_CONC', 0.50, preenchimento='#ffffff'), Hachura(pts, 'ANSI31', 0.8)]
        rot.reservar(x * e - dx / 2, y * e - dy / 2, x * e + dx / 2, y * e + dy / 2)
        tx.append([Texto(x * e + sx * (dx / 2 + 0.9), y * e + sy * (dy / 2 + 0.9), f'P{b.id}', 1.8, 'TEXTOS', 'esq' if sx > 0 else 'dir',
                         'base' if sy > 0 else 'topo', negrito=True, fundo=True) for sx, sy in ((1, -1), (-1, -1), (1, 1), (-1, 1))])
    itens += [t for t in (rot.por(c) for c in tx) if t]
    xs = valores([p[0] for p in vistos] or [m.nos[n].x for b in vig for n in (b.ni, b.nf)])
    ys = valores([p[1] for p in vistos] or [m.nos[n].y for b in vig for n in (b.ni, b.nf)])
    x0 = min([q[0] for i in itens if isinstance(i, Polilinha) for q in i.pts])
    y1 = max([q[1] for i in itens if isinstance(i, Polilinha) for q in i.pts])
    itens = eixos_planta(xs, ys, 0, 0, e, 0, 0, max(5.0, y1 - ys[-1] * e + 3.0, xs[0] * e - x0 + 3.0), m) + itens
    b0 = Bloco(itens)
    sinal = '+' if zn > 5e-4 else ('±' if abs(zn) <= 5e-4 else '−')
    itens += titulo(b0.caixa[0], b0.caixa[3] + 11.0, f'FORMAS — NÍVEL {sinal}{br(abs(zn))}', f'1:{esc}')
    return Bloco(itens)


def _elevacao_formas(m, an, esc: int, eixo_x: bool) -> Bloco:
    e = 1000.0 / esc
    itens, rot, tx = [], Rotulos(), []
    bs = _barras_forma(m)
    co = (lambda n: n.x * e) if eixo_x else (lambda n: n.y * e)
    pil, vig = [b for b in bs if vertical(m, b)], [b for b in bs if not vertical(m, b)]
    for b in vig:
        a, z = m.nos[b.ni], m.nos[b.nf]
        _, hh = _largura_altura_mm(m.secoes[b.secao])
        h = hh / 1000.0 * e
        cam = 'FORMAS_CONC' if m.secoes[b.secao].tipo in CONCRETO_TIPOS else 'ACO_PERFIL'
        # nivel do no = topo da viga
        itens.append(Polilinha([(co(a), a.z * e - h), (co(z), z.z * e - h), (co(z), z.z * e), (co(a), a.z * e)],
                               True, cam, 0.35, preenchimento='#ffffff'))
        x, y = (co(a) + co(z)) / 2, (a.z + z.z) / 2 * e
        bw, _ = _largura_altura_mm(m.secoes[b.secao])
        t = f'{rotulo_elemento(m, b)} ({bw / 10:.0f}×{hh / 10:.0f})'
        tx.append([Texto(x, y - h - 1.0, q, 1.8, 'TEXTOS', 'centro', 'topo', negrito=True, fundo=True) for q in (t, t.split(' ')[0])])
    for b in pil:
        a, z = m.nos[b.ni], m.nos[b.nf]
        dx, dy = dimensoes_globais_pilar(m, an, b.id)
        w = max(1.2, (dx if eixo_x else dy) / 1000.0 * e)
        y0, y1 = sorted((a.z * e, z.z * e))
        itens.append(Polilinha(retangulo(co(a) - w / 2, y0, w, y1 - y0), True, 'FORMAS_CONC', 0.50, preenchimento='#f4f5f6'))
        t = f'P{b.id}'
        tx.append([Texto(co(a) + s * (w / 2 + 1.0), (y0 + y1) / 2, t, 1.8, 'TEXTOS', 'esq' if s > 0 else 'dir', 'meio', negrito=True, fundo=True) for s in (1, -1)])
    itens += [t for t in (rot.por(c) for c in tx) if t]
    ns = {n for b in bs for n in (b.ni, b.nf)}
    vx = valores([(m.nos[b.ni].x if eixo_x else m.nos[b.ni].y) for b in pil] or [(m.nos[n].x if eixo_x else m.nos[n].y) for n in ns])
    vz = valores([m.nos[n].z for n in ns])
    b0 = Bloco(list(itens))
    yb, xd, xe = b0.caixa[1], b0.caixa[2], b0.caixa[0]
    ex = []
    for i, x in enumerate(vx):
        ex.append(Linha(x * e, yb - 12.0, x * e, b0.caixa[3] + 2.0, 'EIXOS', 0.13, 'eixo'))
        ex += bolha_eixo(x * e, yb - 15.2, nome_eixo(i, not eixo_x, x, m))
    ex += cotas_cadeia_h([x * e for x in vx], yb, -7.0, [f'{(b - a) * 100:.0f}' for a, b in zip(vx, vx[1:])])
    ex += cotas_cadeia_v([z * e for z in vz], xe, -5.0, [f'{(b - a) * 100:.0f}' for a, b in zip(vz, vz[1:])])
    for z in vz:
        ex += nivel(xd + 2.0, z * e, z)
    itens = ex + itens
    b0 = Bloco(itens)
    itens += titulo(b0.caixa[0], b0.caixa[3] + 11.0, 'ELEVAÇÃO DE FORMAS', f'1:{esc}')
    return Bloco(itens)


def blocos_formas(m, an, z: Zonas, h_lim: float | None = None, w_lim: float | None = None) -> list[Bloco]:
    """Uma planta por nivel com vigas; se a estrutura e um portico plano, uma elevacao de formas."""
    bs = _barras_forma(m)
    if not bs:
        return []
    ns = [m.nos[n] for b in bs for n in (b.ni, b.nf)]
    lx, ly = max(n.x for n in ns) - min(n.x for n in ns), max(n.y for n in ns) - min(n.y for n in ns)
    escs = [e for e in ESC_ELEVACAO if e >= 50]
    if ly < TOL or lx < TOL:
        return [melhor_escala(lambda e: _elevacao_formas(m, an, e, ly < TOL), escs, z, w_lim, h_lim)]
    nz = valores([m.nos[b.ni].z for b in bs if not vertical(m, b) and abs(m.nos[b.ni].z - m.nos[b.nf].z) < TOL])
    return [melhor_escala(lambda e, zn=zn: _planta_nivel(m, an, zn, e), escs, z, w_lim, h_lim) for zn in nz]
