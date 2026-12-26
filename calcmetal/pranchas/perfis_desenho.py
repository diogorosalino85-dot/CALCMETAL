"""Contornos dos perfis de aco para desenho (parede fina com espessura real, laminados e barras)."""
from __future__ import annotations
import math

from ..dimensionamento.comum import LAMINADOS, SOLDADOS
from .modelo_prancha import Hachura, Polilinha, br, brg
from .layout import Bloco
from .simbologia import cota_h, cota_v, titulo


def perfil_i_pts(d: float, bf: float, tf: float, tw: float) -> list:
    """Contorno de perfil I centrado em (0, 0), nas unidades de entrada."""
    b, w, h = bf / 2, tw / 2, d / 2
    return [(-b, -h), (b, -h), (b, -h + tf), (w, -h + tf), (w, h - tf), (b, h - tf), (b, h), (-b, h), (-b, h - tf),
            (-w, h - tf), (-w, -h + tf), (-b, -h + tf)]


def _lado(pts, d: float, fechada: bool) -> list:
    """Poligonal paralela a distancia d (com esquadria nos vertices)."""
    n, out = len(pts), []
    for i, (x, y) in enumerate(pts):
        viz = []
        if i or fechada:
            viz.append((pts[i - 1], pts[i]))
        if i < n - 1 or fechada:
            viz.append((pts[i], pts[(i + 1) % n]))
        ns = []
        for (xa, ya), (xb, yb) in viz:
            L = math.hypot(xb - xa, yb - ya)
            if L > 1e-9:
                ns.append((-(yb - ya) / L, (xb - xa) / L))
        if not ns:
            continue
        mx, my = sum(q[0] for q in ns) / len(ns), sum(q[1] for q in ns) / len(ns)
        k = max(0.35, mx * mx + my * my)
        out.append((x + d * mx / k, y + d * my / k))
    return out


def contornos(sec) -> list[tuple[list, list]]:
    """[(contorno externo, contorno interno ou [])] em mm."""
    if sec.tipo in (LAMINADOS | SOLDADOS) and len(sec.dims) >= 4:
        return [(perfil_i_pts(*[v * 1000 for v in sec.dims[:4]]), [])]
    out = []
    for g in sec.geometria or []:
        pts = [(float(p[0]) * 1000, float(p[1]) * 1000) for p in g.get('pts') or []]
        if len(pts) < 2:
            continue
        if g.get('solido') or 't' not in g:
            out.append((pts, []))
            continue
        t = g['t'][0] if isinstance(g['t'], (list, tuple)) else g['t']
        t = float(t) * 1000
        fe = bool(g.get('fechada'))
        a, b = _lado(pts, t / 2, fe), _lado(pts, -t / 2, fe)
        if fe:
            area = lambda q: abs(sum(q[i - 1][0] * q[i][1] - q[i][0] * q[i - 1][1] for i in range(len(q))))
            out.append((a, b) if area(a) > area(b) else (b, a))
        else:
            out.append((a + b[::-1], []))
    return out


def desenhar_perfil(sec, e: float, cx: float = 0.0, cy: float = 0.0, camada: str = 'ACO_PERFIL') -> list:
    """Secao transversal preenchida, com o centro da caixa em (cx, cy). e = mm de papel por mm real."""
    cs = contornos(sec)
    if not cs:
        return []
    xs = [p[0] for c, _ in cs for p in c]
    ys = [p[1] for c, _ in cs for p in c]
    mx, my = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    tr = lambda q: [(cx + (x - mx) * e, cy + (y - my) * e) for x, y in q]
    out = []
    for ext, inte in cs:
        out.append(Hachura(tr(ext), 'ANSI31', 0.6))
        out.append(Polilinha(tr(ext), True, camada, 0.25, preenchimento='#cfe3e0' if not inte else '#cfe3e0'))
        if inte:
            out.append(Polilinha(tr(inte), True, camada, 0.25, preenchimento='#ffffff'))
    return out


def bloco_perfil(sec, esc: int, material: str = '', usos: str = '') -> Bloco:
    """Detalhe cotado da secao de um perfil."""
    e = 1.0 / esc
    el = desenhar_perfil(sec, e)
    if not el:
        return Bloco(titulo(0, 0, sec.nome, '', material))
    b = Bloco(el).caixa
    w, h = (b[2] - b[0]) / e, (b[3] - b[1]) / e
    d = [v * 1000 for v in sec.dims]
    el.append(cota_h(b[0], b[2], b[1], -4.0, br(w, 1).replace(',0', '')))
    el.append(cota_v(b[1], b[3], b[0], -4.0, br(h, 1).replace(',0', '')))
    if sec.tipo in ('Ue', 'CA', 'Cr', 'Ze', '2Ue', 'IE') and len(d) >= 4 and d[2] * e > 1.0:
        el.append(cota_v(b[3] - d[2] * e, b[3], b[2], 3.5, brg(round(d[2], 1))))
    esp = f't = {brg(round(d[-1], 2))}'
    if sec.tipo in (LAMINADOS | SOLDADOS) and len(d) >= 4:
        esp = f'tf = {brg(round(d[2], 1))} / tw = {brg(round(d[3], 1))}'
    elif len(d) < 2 or sec.tipo in ('RED', '2RED', 'chapa'):
        esp = ''
    kg = sec.massa or sec.A * 7850.0
    y = Bloco(el).caixa
    sub = '  ·  '.join(p for p in (esp, f'{br(kg, 2)} kg/m', material) if p)
    el += titulo(y[0], y[3] + (10.0 if usos else 9.0), sec.nome, f'1:{esc}', sub, alt=2.0)
    return Bloco(el)
