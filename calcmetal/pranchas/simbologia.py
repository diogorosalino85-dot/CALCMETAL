"""Simbologia de desenho estrutural: titulos de vista, chamadas, cortes, niveis, eixos, dobras e solda.

Todas as funcoes devolvem listas de primitivas do IR, em mm de papel.
"""
from __future__ import annotations
import math

from .modelo_prancha import Linha, Polilinha, Circulo, Texto, Cota, br, brg, largura_texto

# Escalas usadas em desenho estrutural (as do sistema decimal e as usuais 1:25, 1:75, 1:125...)
ESC_ELEVACAO = (20, 25, 50, 75, 100, 125, 150, 200, 250, 500)
ESC_SECAO = (5, 10, 20, 25, 50)


def titulo(x: float, y: float, txt: str, escala: str = '', sub: str = '', alt: float = 2.8) -> list:
    """Titulo de vista sublinhado, com a escala abaixo. (x, y) = canto superior esquerdo."""
    w = largura_texto(txt, alt, True)
    out = [Texto(x, y, txt, alt, 'TEXTOS', valign='topo', negrito=True),
           Linha(x, y - alt - 1.0, x + w, y - alt - 1.0, 'SIMBOLOS', 0.40)]
    linha2 = '  ·  '.join(p for p in ((f'ESC. {escala}' if escala else ''), sub) if p)
    if linha2:
        out.append(Texto(x, y - alt - 2.0, linha2, 1.7, 'COTAS', valign='topo'))
    return out


def alerta(x: float, y: float, txt: str, alt: float = 1.8) -> list:
    return [Texto(x, y, txt, alt, 'ALERTAS', valign='topo', negrito=True)]


def cota_h(x1: float, x2: float, y: float, dist: float, txt: str) -> Cota:
    """Cota horizontal a dist acima (> 0) ou abaixo (< 0) da linha y."""
    return Cota(min(x1, x2), y, max(x1, x2), y, dist, txt)


def cota_v(y1: float, y2: float, x: float, dist: float, txt: str) -> Cota:
    """Cota vertical a dist para a direita (> 0) ou para a esquerda (< 0) da linha x."""
    return Cota(x, min(y1, y2), x, max(y1, y2), -dist, txt)


def cotas_cadeia_h(xs, y: float, dist: float, txts) -> list:
    out = [cota_h(a, b, y, dist, t) for a, b, t in zip(xs, xs[1:], txts) if b - a > 0.05]
    if len(out) > 1:
        out[0].fora_ini = True
    return out


def cotas_cadeia_v(ys, x: float, dist: float, txts) -> list:
    out = [cota_v(a, b, x, dist, t) for a, b, t in zip(ys, ys[1:], txts) if b - a > 0.05]
    if len(out) > 1:
        out[0].fora_ini = True
    return out


def chamada(px: float, py: float, tx: float, ty: float, txt: str, camada: str = 'TEXTOS',
            alt: float = 1.8, ponto: bool = True, sub: str = '') -> list:
    """Linha de chamada do ponto (px, py) ate o texto; o texto fica sobre a linha horizontal."""
    dire = tx >= px
    w = max(largura_texto(txt, alt, True), largura_texto(sub, alt * 0.9) if sub else 0.0) + 1.0
    xf = tx + w if dire else tx - w
    out = [Linha(px, py, tx, ty, 'CHAMADAS', 0.13), Linha(tx, ty, xf, ty, 'CHAMADAS', 0.13),
           Texto(tx + 0.5 if dire else tx - 0.5, ty + 0.6, txt, alt, camada, 'esq' if dire else 'dir', negrito=True)]
    if sub:
        out.append(Texto(tx + 0.5 if dire else tx - 0.5, ty - 0.7, sub, alt * 0.9, 'COTAS', 'esq' if dire else 'dir', 'topo'))
    if ponto:
        out.append(Circulo(px, py, 0.28, 'CHAMADAS', '#37474f', 0.05))
    return out


def seta(x: float, y: float, ang: float, tam: float = 1.6, camada: str = 'SIMBOLOS') -> Polilinha:
    """Ponta de seta cheia em (x, y) apontando para ang (graus)."""
    a = math.radians(ang)
    pts = [(x, y)]
    for d in (165, -165):
        pts.append((x + tam * math.cos(a + math.radians(d)), y + tam * math.sin(a + math.radians(d))))
    return Polilinha(pts, True, camada, 0.05, preenchimento='#111111')


def marca_corte(x: float, y_sup: float, y_inf: float, letra: str = 'A', lado: int = 1) -> list:
    """Plano de corte vertical: tracos grossos nas pontas, setas no sentido da visada e letras."""
    out = []
    for y, s in ((y_sup, 1), (y_inf, -1)):
        out.append(Linha(x, y, x, y + s * 2.6, 'SIMBOLOS', 0.50))
        out.append(Linha(x, y + s * 2.6, x + lado * 2.4, y + s * 2.6, 'SIMBOLOS', 0.18))
        out.append(seta(x + lado * 3.4, y + s * 2.6, 0 if lado > 0 else 180, 1.4))
        out.append(Texto(x - lado * 1.4, y + s * 2.6, letra, 2.0, 'SIMBOLOS', 'centro', 'meio', negrito=True))
    return out


def marca_corte_h(y: float, x_esq: float, x_dir: float, letra: str = 'A') -> list:
    """Plano de corte horizontal em planta (visada para cima)."""
    out = []
    for x, s in ((x_dir, 1), (x_esq, -1)):
        out.append(Linha(x, y, x + s * 2.6, y, 'SIMBOLOS', 0.50))
        out.append(Linha(x + s * 2.6, y, x + s * 2.6, y + 2.0, 'SIMBOLOS', 0.18))
        out.append(seta(x + s * 2.6, y + 3.0, 90, 1.4))
        out.append(Texto(x + s * 2.6, y - 1.4, letra, 2.0, 'SIMBOLOS', 'centro', 'topo', negrito=True))
    return out


def nivel(x: float, y: float, z_m: float, lado: int = 1, comp: float = 9.0) -> list:
    """Simbolo de nivel em elevacao (triangulo + cota em m)."""
    s = 1.0 if lado > 0 else -1.0
    xt = x + s * comp * 0.45
    txt = ('±' if abs(z_m) < 5e-4 else ('+' if z_m > 0 else '−')) + br(abs(z_m), 2)
    return [Linha(x, y, x + s * comp, y, 'COTAS', 0.13),
            Polilinha([(xt, y), (xt - 1.1, y + 1.7), (xt + 1.1, y + 1.7)], True, 'COTAS', 0.18),
            Texto(xt + s * 1.7, y + 0.6, txt, 1.7, 'TEXTOS', 'esq' if s > 0 else 'dir')]


def bolha_eixo(x: float, y: float, txt: str, r: float = 3.2) -> list:
    return [Circulo(x, y, r, 'SIMBOLOS', '#ffffff', 0.25),
            Texto(x, y, txt, 2.4, 'SIMBOLOS', 'centro', 'meio', negrito=True)]


def quebra_h(x1: float, x2: float, y: float) -> list:
    """Linha de ruptura horizontal (zigue-zague) entre x1 e x2."""
    xm, d = (x1 + x2) / 2.0, min(1.0, abs(x2 - x1) * 0.18)
    return [Polilinha([(x1 - 0.8, y), (xm - d, y), (xm - d * 0.4, y + 1.1), (xm + d * 0.4, y - 1.1), (xm + d, y), (x2 + 0.8, y)],
                      False, 'CHAMADAS', 0.18)]


def quebra_v(y1: float, y2: float, x: float) -> list:
    ym, d = (y1 + y2) / 2.0, min(1.0, abs(y2 - y1) * 0.18)
    return [Polilinha([(x, y1 - 0.8), (x, ym - d), (x + 1.1, ym - d * 0.4), (x - 1.1, ym + d * 0.4), (x, ym + d), (x, y2 + 0.8)],
                      False, 'CHAMADAS', 0.18)]


def ferro_h(x: float, y: float, comp: float, g1: float, g2: float, para_cima: bool, txt: str,
            trechos_cm=None, camada: str = 'ARM_LONG') -> list:
    """Barra horizontal fora da peca (ferro em destaque) com ganchos e comprimentos parciais (cm)."""
    s = 1.0 if para_cima else -1.0
    pts = ([(x, y + s * g1)] if g1 else []) + [(x, y), (x + comp, y)] + ([(x + comp, y + s * g2)] if g2 else [])
    out = [Polilinha(pts, False, camada, 0.50)]
    out.append(Texto(x + comp / 2.0, y + 0.9, txt, 1.8, camada, 'centro', negrito=True))
    if trechos_cm:
        if g1:
            out.append(Texto(x - 0.8, y + s * g1 / 2.0, brg(trechos_cm[0]), 1.5, 'TEXTOS', 'dir', 'meio'))
        out.append(Texto(x + comp / 2.0, y - 0.8, brg(trechos_cm[1]), 1.5, 'TEXTOS', 'centro', 'topo'))
        if g2:
            out.append(Texto(x + comp + 0.8, y + s * g2 / 2.0, brg(trechos_cm[2]), 1.5, 'TEXTOS', 'esq', 'meio'))
    return out


def estribo(x: float, y: float, b: float, h: float, txt: str, b_cm: float, h_cm: float, gancho: float = 2.0) -> list:
    """Estribo retangular em destaque com ganchos a 135 graus. (x, y) = canto inferior esquerdo."""
    g = min(gancho, 0.35 * min(b, h)) * 0.7071
    r = min(0.8, 0.12 * min(b, h))
    pts = [(x + r + g, y + h - g * 1.35), (x + r * 0.3, y + h - r * 0.7), (x, y + h - r * 1.6), (x, y + r), (x + r, y),
           (x + b - r, y), (x + b, y + r), (x + b, y + h - r), (x + b - r, y + h), (x + r * 1.6, y + h),
           (x + r * 0.7, y + h - r * 0.3), (x + g * 1.35, y + h - r - g)]
    out = [Polilinha(pts, False, 'ARM_ESTRIBO', 0.35),
           Texto(x + b / 2.0, y - 0.8, brg(round(b_cm, 1)), 1.5, 'TEXTOS', 'centro', 'topo'),
           Texto(x + b + 0.8, y + h / 2.0, brg(round(h_cm, 1)), 1.5, 'TEXTOS', 'esq', 'meio')]
    if txt:
        out.append(Texto(x + b / 2.0, y - 3.4, txt, 1.8, 'ARM_ESTRIBO', 'centro', 'topo', negrito=True))
    return out


def solda_filete(px: float, py: float, tx: float, ty: float, perna_mm: float, comp_mm: float,
                 dois_lados: bool = True, cauda: str = '', n: str = '') -> list:
    """Simbolo de solda de filete (AWS A2.4): seta, linha de referencia, triangulos, perna e comprimento."""
    s = 1.0 if tx >= px else -1.0
    t_w, t_l = brg(perna_mm), f'{comp_mm:.0f}'
    larg = max(14.0, largura_texto(t_w, 1.7) + largura_texto(t_l, 1.7) + 8.0)
    xa, xb = (tx, tx + larg) if s > 0 else (tx - larg, tx)
    out = [Linha(px, py, tx, ty, 'ACO_LIGACAO', 0.18), Linha(xa, ty, xb, ty, 'ACO_LIGACAO', 0.25),
           seta(px, py, math.degrees(math.atan2(py - ty, px - tx)), 1.7, 'ACO_LIGACAO')]
    xm = (xa + xb) / 2.0
    for lado in ((-1, 1) if dois_lados else (-1,)):
        out.append(Polilinha([(xm - 1.1, ty), (xm - 1.1, ty + lado * 2.2), (xm + 1.1, ty)], True, 'ACO_LIGACAO', 0.25))
        va = 'base' if lado > 0 else 'topo'
        out.append(Texto(xm - 1.9, ty + lado * 0.6, t_w, 1.7, 'ACO_LIGACAO', 'dir', va, negrito=True))
        out.append(Texto(xm + 1.9, ty + lado * 0.6, t_l, 1.7, 'ACO_LIGACAO', 'esq', va, negrito=True))
    if cauda:
        xc = xb if s > 0 else xa
        out += [Linha(xc, ty, xc + s * 1.8, ty + 1.8, 'ACO_LIGACAO', 0.18), Linha(xc, ty, xc + s * 1.8, ty - 1.8, 'ACO_LIGACAO', 0.18),
                Texto(xc + s * 2.2, ty, cauda, 1.5, 'ACO_LIGACAO', 'esq' if s > 0 else 'dir', 'meio')]
    if n:
        out.append(Texto(xm, ty - 4.6 if dois_lados else ty - 3.6, n, 1.5, 'COTAS', 'centro', 'topo'))
    return out


def retangulo(x: float, y: float, w: float, h: float) -> list:
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
