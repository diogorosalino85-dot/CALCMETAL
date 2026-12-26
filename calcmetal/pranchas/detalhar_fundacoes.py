"""Pranchas executivas de fundacoes: locacao, sapatas e blocos sobre estacas (NBR 6122 / NBR 6118)."""
from __future__ import annotations
import math

from .modelo_prancha import (
    Prancha, Linha, Polilinha, Circulo, Hachura, Texto, br, brg, novo_carimbo,
)
from .layout import Bloco, Zonas, grupo_bloco, melhor_escala, melhor_montagem, montar, notas, tabela
from .detalhar_concreto import (
    agrupar, bloco_iguais, bloco_pendencias, juntar_pendencias, nome_grupo, quadros_aco, _chave_posicoes,
)
from .planta_formas import dimensoes_globais_pilar, eixos_planta, valores, vertical
from .simbologia import (
    ESC_ELEVACAO, alerta, chamada, cota_h, cota_v, cotas_cadeia_h, ferro_h, marca_corte_h, quebra_h, retangulo, titulo,
)

LASTRO_MM = 50.0        # lastro de concreto nao estrutural, minimo da NBR 6122 (7.7.3)


def _malha(n: int, esp_cm, faixa_mm: float) -> list[float]:
    """Posicoes (mm, centradas em 0) de n barras no espacamento dado; ajusta se passar da faixa util."""
    s = min(float(esp_cm or 0) * 10.0 or 1e9, faixa_mm / max(1, n - 1))
    return [(-(n - 1) / 2.0 + k) * s for k in range(n)]


def _pilar_planta(f, e, cy) -> list:
    ap, bp = f['pilar']['ap_mm'] * e, f['pilar']['bp_mm'] * e
    pts = retangulo(-ap / 2, cy - bp / 2, ap, bp)
    return [Polilinha(pts, True, 'FORMAS_CONC', 0.50, preenchimento='#ffffff'), Hachura(pts, 'ANSI31', 0.8)]


def _cabecalho(f, g, esc, y, x, extra='') -> list:
    nomes = [q['nome'] for q in g['elems']]
    geo = f['geometria']
    dims = f'{geo["A_mm"] / 10:.0f}×{geo["B_mm"] / 10:.0f}×{geo["h_mm"] / 10:.0f}'
    out = titulo(x, y, f'{nome_grupo(nomes, contar=False)}  ({dims})' + (f'  —  {g["n"]}×' if g['n'] > 1 else ''), f'1:{esc}', extra)
    if not all(q['ok'] for q in g['elems']):
        out += alerta(x, y - 7.8, 'NÃO ATENDE — ver pendências')
    return out


def _bloco_sapata(g: dict, esc: int) -> Bloco:
    f = g['ref']
    e, geo = 1.0 / esc, f['geometria']
    A, B, h, h0, cob = geo['A_mm'] * e, geo['B_mm'] * e, geo['h_mm'] * e, geo['h0_mm'] * e, geo['cob_mm']
    ap, bp = f['pilar']['ap_mm'] * e, f['pilar']['bp_mm'] * e
    n1, n2 = f['posicoes'][0], f['posicoes'][1]
    c = max(0.7, cob * e)
    el = []
    # ---- Planta (centro em 0,0)
    el.append(Polilinha(retangulo(-A / 2, -B / 2, A, B), True, 'FORMAS_CONC', 0.50))
    if h0 < h - 1e-6:
        fo = min(2.5e1 * e, 1.0)                       # folga de 2,5 cm para a forma do pilar
        for sx in (-1, 1):
            for sy in (-1, 1):
                el.append(Linha(sx * A / 2, sy * B / 2, sx * (ap / 2 + fo), sy * (bp / 2 + fo), 'FORMAS_CONC', 0.18))
        el.append(Polilinha(retangulo(-ap / 2 - fo, -bp / 2 - fo, ap + 2 * fo, bp + 2 * fo), True, 'FORMAS_CONC', 0.18))
    ys = _malha(n1['qtd'], n1.get('espac_cm'), geo['B_mm'] - 2 * cob - n1['bitola_mm'])
    xs = _malha(n2['qtd'], n2.get('espac_cm'), geo['A_mm'] - 2 * cob - n2['bitola_mm'])
    for y in ys:                                       # malha inteira em pena fina; uma barra de cada em destaque
        el.append(Linha(-A / 2 + c, y * e, A / 2 - c, y * e, 'ARM_LONG', 0.13))
    for x in xs:
        el.append(Linha(x * e, -B / 2 + c, x * e, B / 2 - c, 'ARM_ESTRIBO', 0.13))
    y1, x2 = ys[max(0, len(ys) // 5)] * e, xs[-1 - max(0, len(xs) // 5)] * e
    el.append(Linha(-A / 2 + c, y1, A / 2 - c, y1, 'ARM_LONG', 0.50))
    el.append(Linha(x2, -B / 2 + c, x2, B / 2 - c, 'ARM_ESTRIBO', 0.50))
    el += _pilar_planta(f, e, 0.0)
    el += [Linha(-A / 2 - 3, 0, A / 2 + 3, 0, 'EIXOS', 0.13, 'eixo'), Linha(0, -B / 2 - 2, 0, B / 2 + 2, 'EIXOS', 0.13, 'eixo')]
    el += chamada(A / 2 - c - 1.0, y1, A / 2 + 5.0, y1 - 3.0, f'{n1["qtd"]} N1 Ø{brg(n1["bitola_mm"])} c/{brg(n1["espac_cm"])}', 'ARM_LONG')
    el += chamada(x2, B / 2 - c - 0.8, A / 2 + 5.0, B / 2 - 1.5, f'{n2["qtd"]} N2 Ø{brg(n2["bitola_mm"])} c/{brg(n2["espac_cm"])}', 'ARM_ESTRIBO')
    cm = lambda v: br(v / 10 / e, 1).replace(',0', '')
    el += cotas_cadeia_h([-A / 2, -ap / 2, ap / 2, A / 2], B / 2, 4.5, [cm((A - ap) / 2), cm(ap), cm((A - ap) / 2)])
    el.append(cota_h(-A / 2, A / 2, B / 2, 9.5, cm(A)))
    el += [cota_v(-B / 2, -bp / 2, -A / 2, -5.0, cm((B - bp) / 2)), cota_v(-bp / 2, bp / 2, -A / 2, -5.0, cm(bp)),
           cota_v(bp / 2, B / 2, -A / 2, -5.0, cm((B - bp) / 2)), cota_v(-B / 2, B / 2, -A / 2, -10.0, cm(B))]
    el += marca_corte_h(0.0, -A / 2 - 16.0, A / 2 + 4.0)
    # ---- Corte A-A (base em yb)
    yb = -B / 2 - 14.0 - h - 8.0
    topo = yb + h + 7.0
    l = LASTRO_MM * e
    lastro = retangulo(-A / 2 - l, yb - l, A + 2 * l, l)
    el += [Hachura(lastro, 'ANSI31', 0.7), Polilinha(lastro, True, 'FORMAS_CONC', 0.25)]
    pts = [(-A / 2, yb), (A / 2, yb), (A / 2, yb + h0), (ap / 2, yb + h), (ap / 2, topo), (-ap / 2, topo), (-ap / 2, yb + h), (-A / 2, yb + h0)]
    el += [Hachura(pts, 'AR-CONC', 0.8), Polilinha(pts[7:] + pts[:4] + [pts[4]], False, 'FORMAS_CONC', 0.50),
           Polilinha([pts[5], pts[6], pts[7]], False, 'FORMAS_CONC', 0.50)]
    el += quebra_h(-ap / 2, ap / 2, topo)
    phi1, phi2 = max(0.5, n1['bitola_mm'] * e), max(0.5, n2['bitola_mm'] * e)
    ya = yb + c + phi1 / 2
    ga = min(n1['gancho_mm'] * e, max(0.8, h0 - 2 * c))
    el.append(Polilinha([(-A / 2 + c, ya + ga), (-A / 2 + c, ya), (A / 2 - c, ya), (A / 2 - c, ya + ga)], False, 'ARM_LONG', 0.50))
    el += [Circulo(x * e, ya + phi1 / 2 + phi2 / 2, phi2 / 2, 'ARM_ESTRIBO', '#1565c0', 0.05) for x in xs]
    for s in (-1, 1):                                  # esperas do pilar (dimensionadas na prancha de pilares)
        xa = s * max(0.6, ap / 2 - c)
        el.append(Polilinha([(xa, topo + 2.0), (xa, ya + phi1 + phi2), (xa + s * min(3.0, A * 0.12), ya + phi1 + phi2)], False, 'ARM_LONG', 0.25, True))
    el += chamada(ap / 2 - c, topo - 2.0, A / 2 + 4.0, topo - 2.0, 'Esperas do pilar', 'TEXTOS', 1.6)
    el += chamada(A / 2 + l * 0.3, yb - l / 2, A / 2 + 5.0, yb - l / 2 - 1.5, 'Lastro e = 5 cm', 'TEXTOS', 1.6)
    if h - h0 > 0.05:
        el += [cota_v(yb, yb + h0, A / 2, 4.0, cm(h0))]
    el.append(cota_v(yb, yb + h, -A / 2, -5.0, cm(h)))
    el.append(Texto(-A / 2, topo + 3.0, 'CORTE A-A', 2.2, 'TEXTOS', 'esq', negrito=True))
    # ---- Ferros em destaque
    y = yb - l - 7.5 - ga
    for n, comp, cam in ((n1, geo['A_mm'], 'ARM_LONG'), (n2, geo['B_mm'], 'ARM_ESTRIBO')):
        reto = comp - 2 * cob
        g_ = n['gancho_mm']
        gp = max(1.6, min(g_ * e, 6.0))
        el += ferro_h(-reto * e / 2, y, reto * e, gp, gp, True, f'{n["qtd"]} {n["pos"]} Ø{brg(n["bitola_mm"])} C={n["comp_unit_mm"] / 10:.0f}',
                      [round(g_ / 10), round(reto / 10), round(g_ / 10)], cam)
        y -= gp + 6.0
    b0 = Bloco(el)
    df = (f['verificacoes'].get('Df_m') or 0.0)
    el += _cabecalho(f, g, esc, b0.caixa[3] + 12.0, b0.caixa[0], f'assentamento Df = {br(df)} m' if df else '')
    bs = [q['barra'] for q in g['elems'] if q.get('barra')]
    nomes = nome_grupo([q['nome'] for q in g['elems']])
    return Bloco(grupo_bloco(el, f'fund-{f["nome"]}', [], 'sapata', f'SAPATA {nomes}', {}), g, bs)


def recortar(x1, y1, x2, y2, a, b):
    """Trecho do segmento dentro do retangulo |x| <= a, |y| <= b (Liang-Barsky); None se ficar fora."""
    t0, t1 = 0.0, 1.0
    dx, dy = x2 - x1, y2 - y1
    for p, q in ((-dx, x1 + a), (dx, a - x1), (-dy, y1 + b), (dy, b - y1)):
        if abs(p) < 1e-9:
            if q < -1e-6:
                return None
        elif p < 0:
            t0 = max(t0, q / p)
        else:
            t1 = min(t1, q / p)
    return (x1 + t0 * dx, y1 + t0 * dy, x1 + t1 * dx, y1 + t1 * dy) if t0 < t1 else None


def _bloco_estacas(g: dict, esc: int) -> Bloco:
    f = g['ref']
    e, geo = 1.0 / esc, f['geometria']
    A, B, h, cob = geo['A_mm'] * e, geo['B_mm'] * e, geo['h_mm'] * e, geo['cob_mm']
    phi = geo['phi_estaca_mm'] * e
    ap = f['pilar']['ap_mm'] * e
    pos = {p['pos']: p for p in f['posicoes']}
    c = max(0.7, cob * e)
    cm = lambda v: br(v / 10 / e, 1).replace(',0', '')
    el = [Polilinha(retangulo(-A / 2, -B / 2, A, B), True, 'FORMAS_CONC', 0.50)]
    est = geo['estacas_xy_mm']
    for i, (x, y) in enumerate(est, 1):
        X, Y = x * e, y * e
        n = 24
        ps = [(X + phi / 2 * math.cos(2 * math.pi * k / n), Y + phi / 2 * math.sin(2 * math.pi * k / n)) for k in range(n)]
        el.append(Polilinha(ps, True, 'APOIOS', 0.35, True))
        el += [Linha(X - phi / 2 - 1, Y, X + phi / 2 + 1, Y, 'EIXOS', 0.13, 'eixo'), Linha(X, Y - phi / 2 - 1, X, Y + phi / 2 + 1, 'EIXOS', 0.13, 'eixo')]
        el.append(Texto(X + phi * 0.42, Y + phi * 0.42, f'E{i}', 1.7, 'TEXTOS', 'esq', negrito=True))
    # Tirantes nas faixas definidas pelas estacas
    n1, n4 = pos['N1'], pos.get('N4')
    el += _pilar_planta(f, e, 0.0)
    passo = max(0.9, phi / 6)

    def faixa(p0, p1, n, cam):
        """n barras paralelas a p0-p1, centradas na linha das estacas."""
        L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        nx, ny = -(p1[1] - p0[1]) / L, (p1[0] - p0[0]) / L
        q = min(passo, phi / max(1, n - 1))
        for i in range(n):
            k = (i - (n - 1) / 2) * q
            r = recortar(p0[0] + nx * k, p0[1] + ny * k, p1[0] + nx * k, p1[1] + ny * k, A / 2 - c, B / 2 - c)
            if r:
                el.append(Linha(*r, cam, 0.35))
    if n1['direcao'].endswith('LADOS'):
        for i in range(3):
            (xa, ya_), (xb, yb_) = est[i], est[(i + 1) % 3]
            L = math.hypot(xb - xa, yb_ - ya_)
            ux, uy, r = (xb - xa) / L, (yb_ - ya_) / L, (n1['comp_unit_mm'] - 2 * n1['gancho_mm'] - L) / 2
            faixa(((xa - ux * r) * e, (ya_ - uy * r) * e), ((xb + ux * r) * e, (yb_ + uy * r) * e), n1['qtd_faixa'], 'ARM_LONG')
    else:
        for y in valores([q[1] for q in est if abs(q[0]) > 1], 1.0):
            faixa((-A / 2 + c, y * e), (A / 2 - c, y * e), n1['qtd_faixa'], 'ARM_LONG')
        if n4:
            for x in valores([q[0] for q in est if abs(q[1]) > 1], 1.0):
                faixa((x * e, -B / 2 + c), (x * e, B / 2 - c), n4['qtd_faixa'], 'ARM_ESTRIBO')
    por = lambda n: f'{n["faixas"]}×{n["qtd_faixa"]} {n["pos"]} Ø{brg(n["bitola_mm"])}' if n['faixas'] > 1 else f'{n["qtd"]} {n["pos"]} Ø{brg(n["bitola_mm"])}'
    y1 = min(q[1] for q in est if abs(q[0]) > 1) * e
    el += chamada(A / 2 - c - (phi * 0.5 if n1['direcao'].endswith('LADOS') else 1.0), y1, A / 2 + 5.0, min(y1 - 3.0, -8.0), por(n1), 'ARM_LONG')
    if n4:
        el += chamada(max(q[0] for q in est) * e, B / 2 - c - 1.0, A / 2 + 5.0, B / 2 - 1.5, por(n4), 'ARM_ESTRIBO')
    xs, ys = valores([p[0] for p in est], 1.0), valores([p[1] for p in est], 1.0)
    px = [-A / 2] + [x * e for x in xs] + [A / 2]
    py = [-B / 2] + [y * e for y in ys] + [B / 2]
    el += cotas_cadeia_h(px, B / 2, 4.5, [cm(b - a) for a, b in zip(px, px[1:])])
    el.append(cota_h(-A / 2, A / 2, B / 2, 9.5, cm(A)))
    el += [cota_v(a, b, -A / 2, -5.0, cm(b - a)) for a, b in zip(py, py[1:]) if b - a > 0.05]
    el.append(cota_v(-B / 2, B / 2, -A / 2, -10.0, cm(B)))
    el += marca_corte_h(0.0, -A / 2 - 16.0, A / 2 + 4.0)
    # Corte
    yb = -B / 2 - 14.0 - h - 8.0
    topo = yb + h + 7.0
    l = LASTRO_MM * e
    la = retangulo(-A / 2 - l, yb - l, A + 2 * l, l)
    el += [Hachura(la, 'ANSI31', 0.7), Polilinha(la, True, 'FORMAS_CONC', 0.25)]
    pts = retangulo(-A / 2, yb, A, h)
    pil = retangulo(-ap / 2, yb + h, ap, 7.0)
    el += [Hachura(pts, 'AR-CONC', 0.8), Polilinha(pts, True, 'FORMAS_CONC', 0.50), Hachura(pil, 'AR-CONC', 0.8),
           Linha(-ap / 2, yb + h, -ap / 2, topo, 'FORMAS_CONC', 0.50), Linha(ap / 2, yb + h, ap / 2, topo, 'FORMAS_CONC', 0.50)]
    el += quebra_h(-ap / 2, ap / 2, topo)
    emb = 50.0 * e                                     # cabeca da estaca 5 cm dentro do bloco
    for x in xs:
        X = x * e
        p = retangulo(X - phi / 2, yb - l - 7.0, phi, 7.0 + l + emb)
        el += [Polilinha(p, True, 'APOIOS', 0.05, preenchimento='#ffffff'), Hachura(p, 'ANSI31', 0.7),
               Polilinha([p[0], p[3], p[2], p[1]], False, 'APOIOS', 0.35)]
        el += quebra_h(X - phi / 2, X + phi / 2, yb - l - 7.0)
    g1 = n1['gancho_mm']
    reto1 = n1['comp_unit_mm'] - 2 * g1
    ya = yb + emb + 0.9
    ga = min(g1 * e, h - emb - 2 * c)
    el.append(Polilinha([(-A / 2 + c, ya + ga), (-A / 2 + c, ya), (A / 2 - c, ya), (A / 2 - c, ya + ga)], False, 'ARM_LONG', 0.50))
    el += chamada(A / 2 - c, ya, A / 2 + 5.0, ya, f'{n1["qtd"]} N1', 'ARM_LONG')
    if n4:                                             # tirantes transversais em corte
        for x in valores([q[0] for q in est if abs(q[1]) > 1], 1.0):
            q = min(passo, phi / max(1, n4['qtd_faixa'] - 1))
            el += [Circulo(x * e + (i - (n4['qtd_faixa'] - 1) / 2) * q, ya + 0.75, 0.4, 'ARM_ESTRIBO', '#1565c0', 0.05) for i in range(n4['qtd_faixa'])]
    n5, n6 = pos.get('N5'), pos.get('N6')
    ym = ya + (1.7 if n4 else 1.1)                     # malha de distribuicao sobre os tirantes
    if n5 and n6:
        el.append(Linha(-A / 2 + c, ym, A / 2 - c, ym, 'ARM_LONG', 0.25))
        el += [Circulo(x * e, ym + 0.45, 0.28, 'ARM_ESTRIBO', '#1565c0', 0.05) for x in _malha(n6['qtd'], n6['espac_cm'], geo['A_mm'] - 2 * cob)]
        el += chamada(A / 2 - c - 0.6, ym, A / 2 + 5.0, ya + 4.0, 'N5 / N6 malha', 'ARM_LONG')
    n2, n3 = pos.get('N2'), pos.get('N3')
    if n2:
        ys2 = yb + h - c
        el.append(Linha(-A / 2 + c, ys2, A / 2 - c, ys2, 'ARM_LONG', 0.35))
        el += chamada(A / 2 - c - 1.0, ys2, A / 2 + 5.0, ys2 + 2.0, f'{n2["qtd"]} N2 Ø{brg(n2["bitola_mm"])} c/{brg(n2.get("espac_cm") or 0)}', 'ARM_LONG')
    if n3 and n3['qtd'] > 0:
        for k in range(n3['qtd']):
            yk = ym + (yb + h - c - ym) * (k + 1) / (n3['qtd'] + 1)
            el.append(Linha(-A / 2 + c * 0.7, yk, A / 2 - c * 0.7, yk, 'ARM_ESTRIBO', 0.25))
        yk = ym + (yb + h - c - ym) / (n3['qtd'] + 1)
        el += chamada(A / 2 - c, yk, A / 2 + 5.0, max(yk, ya + 8.0), f'{n3["qtd"]} N3 Ø{brg(n3["bitola_mm"])}', 'ARM_ESTRIBO')
    el.append(cota_v(yb, yb + h, -A / 2, -5.0, cm(h)))
    el.append(Texto(-A / 2, topo + 3.0, 'CORTE A-A', 2.2, 'TEXTOS', 'esq', negrito=True))
    y = yb - l - 7.0 - 7.0
    gp = max(1.6, min(g1 * e, 6.0))
    y -= gp
    el += ferro_h(-reto1 * e / 2, y, reto1 * e, gp, gp, True, f'{n1["qtd"]} N1 Ø{brg(n1["bitola_mm"])} C={n1["comp_unit_mm"] / 10:.0f}',
                  [round(g1 / 10), round(reto1 / 10), round(g1 / 10)])
    if n4:
        y -= gp + 6.5
        g4 = n4['gancho_mm']
        r4 = n4['comp_unit_mm'] - 2 * g4
        gp4 = max(1.6, min(g4 * e, 6.0))
        el += ferro_h(-r4 * e / 2, y, r4 * e, gp4, gp4, True, f'{n4["qtd"]} N4 Ø{brg(n4["bitola_mm"])} C={n4["comp_unit_mm"] / 10:.0f}',
                      [round(g4 / 10), round(r4 / 10), round(g4 / 10)], 'ARM_ESTRIBO')
    y -= 2.5
    for n, cam, nome in ((n5, 'ARM_LONG', 'malha inferior, direção A'), (n6, 'ARM_ESTRIBO', 'malha inferior, direção B'),
                         (n2, 'ARM_LONG', 'malha superior'), (n3, 'ARM_ESTRIBO', 'estribo horizontal fechado')):
        if n and n['qtd'] > 0:
            y -= 4.6
            esp = f' c/{brg(n["espac_cm"])}' if n.get('espac_cm') else ''
            el.append(Texto(-A / 2, y, f'{n["qtd"]} {n["pos"]} Ø{brg(n["bitola_mm"])}{esp} C={n["comp_unit_mm"] / 10:.0f}  ({nome})', 1.8, cam, negrito=True))
    b0 = Bloco(el)
    el += _cabecalho(f, g, esc, b0.caixa[3] + 12.0, b0.caixa[0], f'{geo["n_estacas"]} estacas Ø{geo["phi_estaca_mm"] / 10:.0f} cm · bielas a {br(f["verificacoes"]["theta_biela_graus"], 0)}°')
    bs = [q['barra'] for q in g['elems'] if q.get('barra')]
    nomes = nome_grupo([q['nome'] for q in g['elems']])
    return Bloco(grupo_bloco(el, f'fund-{f["nome"]}', [], 'bloco', f'BLOCO {nomes}', {}), g, bs)


def _planta_locacao(lista: list[dict], esc: int, m=None) -> Bloco:
    e = 1000.0 / esc
    el = []
    cs = [f['coord_m'] for f in lista]
    for f in lista:
        X, Y = f['coord_m'][0] * e, f['coord_m'][1] * e
        A, B = f['geometria']['A_mm'] / 1000 * e, f['geometria']['B_mm'] / 1000 * e
        ap, bp = max(1.0, f['pilar']['ap_mm'] / 1000 * e), max(1.0, f['pilar']['bp_mm'] / 1000 * e)
        el.append(Polilinha(retangulo(X - A / 2, Y - B / 2, A, B), True, 'FORMAS_CONC', 0.35, preenchimento='#ffffff'))
        for x, y in f['geometria'].get('estacas_xy_mm') or []:
            el.append(Circulo(X + x / 1000 * e, Y + y / 1000 * e, f['geometria']['phi_estaca_mm'] / 2000 * e, 'APOIOS', None, 0.18))
        p = retangulo(X - ap / 2, Y - bp / 2, ap, bp)
        el += [Polilinha(p, True, 'FORMAS_CONC', 0.35, preenchimento='#ffffff'), Hachura(p, 'SOLID', 1.0, 'FORMAS_CONC')]
        el.append(Texto(X + 1.0, Y - B / 2 - 0.9, f['nome'], 1.8, 'TEXTOS', 'esq', 'topo', negrito=True, fundo=True))
    xs, ys = valores([c[0] for c in cs]), valores([c[1] for c in cs])
    b0 = Bloco(list(el))
    folga = max(5.0, b0.caixa[3] - ys[-1] * e + 2.0, xs[0] * e - b0.caixa[0] + 2.0)
    el = eixos_planta(xs, ys, 0, 0, e, 0, 0, folga, m) + el
    b0 = Bloco(el)
    el += titulo(b0.caixa[0], b0.caixa[3] + 11.0, 'PLANTA DE LOCAÇÃO DAS FUNDAÇÕES', f'1:{esc}', 'cotas de eixo a eixo, em cm')
    return Bloco(el)


def _quadro(gs, larg) -> object:
    lin, al = [], []
    sap = gs[0]['ref'].get('tipo') != 'bloco'
    for g in gs:
        for f in g['elems']:
            v, geo = f['verificacoes'], f['geometria']
            dims = f'{geo["A_mm"] / 10:.0f}×{geo["B_mm"] / 10:.0f}×{geo["h_mm"] / 10:.0f}'
            q = [f['nome'], dims, br(f['esforcos']['N_kN'], 1), br(math.hypot(f['esforcos']['Mx_kNm'], f['esforcos']['My_kNm']), 1)]
            if not f['ok']:
                al.append(len(lin))
            if f.get('tipo') == 'bloco':
                q += [f'{br(v["N_est_max_kN"], 0)} / {br(v["cap_estaca_kN"], 0)}', br(f['razao'])]
            else:
                q += [f'{br(v["sigma_max_kPa"], 0)} / {br(v["sigma_adm_kPa"], 0)}', br(f['razao'])]
            lin.append(q)
    return tabela('QUADRO DE FUNDAÇÕES', ['ELEM.', 'A×B×h cm', 'N kN', 'M kN·m', 'σmáx / σadm kPa' if sap else 'N/estaca / adm. kN', 'η'],
                  lin, larg, alinhar='ecdddd', alerta=al)


def notas_fundacoes(res: dict, ref: dict) -> list[str]:
    fck = ref.get('fck_mpa') or (res.get('resumo') or {}).get('fck_mpa', 25.0)
    v, cob = ref['verificacoes'], ref['geometria']['cob_mm']
    n = ['Dimensões em centímetros, níveis em metros e bitolas (Ø) em milímetros. Valem as cotas.',
         f'Concreto C{fck:.0f} (fck = {fck:.0f} MPa). Aço CA-50. Cobrimento nominal: {br(cob / 10, 1)} cm.',
         'Lastro de concreto não estrutural com no mínimo 5 cm sob todas as peças (NBR 6122, 7.7.3).']
    if ref.get('tipo') == 'bloco':
        n += [f'Carga admissível adotada por estaca: {br(v["cap_estaca_kN"], 0)} kN. Confirmar com o projeto geotécnico e a prova de carga aplicável.',
              f'Tirantes N1 e N4 concentrados sobre as estacas, em faixas de {br(1.2 * ref["geometria"]["phi_estaca_mm"] / 10, 0)} cm.',
              'Arrasar as estacas 5 cm acima do lastro. Verificar excentricidades de execução antes da armação do bloco.']
    else:
        n += [f'Tensão admissível adotada: {br(v["sigma_adm_kPa"], 0)} kPa. Confirmar com a sondagem e o engenheiro geotécnico na cava aberta.',
              'Não apoiar sapatas sobre aterro não controlado, solo mole ou saturado. Compactar o reaterro em camadas de 20 cm.']
    return n + ['Esperas dos pilares: conforme prancha de pilares. Conferir locação e prumo antes da concretagem.',
                'Comprimento C = soma dos trechos retos medidos no desenho, sem desconto das curvas.']


def _pendencias(gs, m, r) -> list[str]:
    out = []
    an = (r or {}).get('an')
    for g in gs:
        for f in g['elems']:
            if not f['ok']:
                out.append(f'{f["nome"]}: NÃO ATENDE (η = {br(f["razao"])}; {f["verificacoes"].get("criterio_governante") or "ver relatório"}).')
            if f.get('tipo') == 'bloco':
                geo, n2 = f['geometria'], next((p for p in f['posicoes'] if p['pos'] == 'N2'), None)
                if n2 and n2['comp_unit_mm'] < geo['A_mm'] - 2 * geo['cob_mm'] - 1:
                    out.append(f'{f["nome"]}: N2 distribuída em B, mas com comprimento de {n2["comp_unit_mm"] / 10:.0f} cm (o lado A pede {(geo["A_mm"] - 2 * geo["cob_mm"] + 240) / 10:.0f} cm). Rever o comprimento e o peso.')
                xy = geo['estacas_xy_mm']
                dirs = {p['direcao'] for p in f['posicoes']}
                if len({round(p[1]) for p in xy}) > 1 and not dirs & {'TIRANTE_Y', 'TIRANTE_LADOS'}:
                    out.append(f'{f["nome"]}: armadura principal N1 calculada em uma só direção. Detalhar também a outra direção do bloco.')
            if m is not None and f.get('no') in m.nos:
                p = next((b for b in m.barras.values() if f['no'] in (b.ni, b.nf) and vertical(m, b)), None)
                if p is not None and m.secoes[p.secao].tipo == 'CRet':
                    dx, dy = dimensoes_globais_pilar(m, an, p.id)
                    ap, bp = f['pilar']['ap_mm'], f['pilar']['bp_mm']
                    if abs(dx - dy) > 1 and abs(dx - bp) < 1 and abs(dy - ap) < 1:
                        out.append(f'{f["nome"]}: pilar girado 90° em relação ao modelo (na análise mede {dx / 10:.0f} cm em X e {dy / 10:.0f} cm em Y).')
        out += [f'{g["ref"]["nome"]}: {"Obs.: " if g["ref"]["ok"] else ""}{a}' for a in g['ref'].get('avisos') or []]
    return juntar_pendencias(out)


def gerar_pranchas_fundacoes(resultado: dict, formato: str = 'A3', carimbo_extra: dict | None = None, m=None, r=None,
                             projeto: str = 'CalcMetal') -> list[Prancha]:
    """Todas as folhas de fundacoes (locacao, formas, armacao e quadros)."""
    lista = (resultado or {}).get('fundacoes') or []
    if not lista:
        return []
    grupos = agrupar(lista, lambda f: (f.get('tipo'), tuple(sorted((k, str(v)) for k, v in f['geometria'].items() if k != 'cargas_estacas_kN')),
                                       f['pilar']['ap_mm'], f['pilar']['bp_mm'], _chave_posicoes(f), bool(f['ok'])))
    z = Zonas(formato)
    com_xy = [f for f in lista if f.get('coord_m')]
    xy = {(round(f['coord_m'][0], 2), round(f['coord_m'][1], 2)) for f in com_xy}

    def construir(esc, frac):
        bls = []
        if len(xy) > 1:
            bls.append(melhor_escala(lambda e: _planta_locacao(com_xy, e, m), [e for e in ESC_ELEVACAO if e >= 50], z, z.w_max * frac, z.h_max / 2.4))
        for g in grupos:
            fn = _bloco_estacas if g['ref'].get('tipo') == 'bloco' else _bloco_sapata
            bls.append(melhor_escala(lambda e, g=g, fn=fn: fn(g, e), [e for e in ESC_ELEVACAO if e >= esc], z))
        return bls

    def coluna(bls, k):
        gs = [b.dados for b in bls if b.dados]
        nt = notas('NOTAS GERAIS', notas_fundacoes(resultado, grupos[0]['ref']), z.col_w)
        if not gs:
            return [nt], []
        qs, _ = quadros_aco(gs, sum(f['volume_concreto_m3'] for g in gs for f in g['elems']), z.col_w)
        obr = qs + bloco_pendencias(_pendencias(gs, m, r), z.col_w) + bloco_iguais([[f['nome'] for f in g['elems']] for g in gs], z.col_w) + ([nt] if k == 0 else [])
        return obr, [_quadro(gs, z.col_w)] + ([nt] if k else [])

    def criar(k, bls):
        fck = grupos[0]['ref'].get('fck_mpa') or 25.0
        pr = Prancha(id='F-01' if k == 0 else f'F-01-{k + 1}', titulo='Fundações — Formas e Armaduras', tipo='fundacoes', formato=formato,
                     carimbo=novo_carimbo(carimbo_extra, projeto, 'Fundações — locação, formas e armação', f'EST-FUN-{k + 1:02d}', fck_texto=f'C{fck:g} / CA-50'))
        gs = [b.dados for b in bls if b.dados]
        if gs:
            _, pr.resumo = quadros_aco(gs, sum(f['volume_concreto_m3'] for g in gs for f in g['elems']), 100.0)
            pr.resumo['pendencias'] = _pendencias(gs, m, r)
        return pr
    return melhor_montagem([lambda e=e, f=f: montar(formato, construir(e, f), criar, coluna) for e in (20, 25, 50) for f in (1.0, 0.6)])


def gerar_prancha_fundacoes(resultado_fundacoes: dict, formato: str = 'A3', carimbo_extra: dict | None = None) -> Prancha | None:
    """Primeira folha de fundacoes (compatibilidade); use gerar_pranchas_fundacoes para todas."""
    prs = gerar_pranchas_fundacoes(resultado_fundacoes, formato, carimbo_extra)
    return prs[0] if prs else None
