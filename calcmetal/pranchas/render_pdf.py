"""Renderizador PDF vetorial multipagina via PyMuPDF a partir do IR de Prancha."""
from __future__ import annotations
import math
import random

import pymupdf as fitz

from .modelo_prancha import (
    CAMADAS_ABNT, CAP_EM, Prancha, Linha, Polilinha, Circulo, Hachura, Texto,
    mascara_texto, fonte, largura_texto, ponto_base_texto, primitivas,
)
from .render_svg import cor_mono

MM_TO_PT = 72.0 / 25.4
TRACOS = {True: '[6 3.4] 0', 'eixo': '[17 3.4 2.8 3.4] 0'}


def _rgb(hex_str: str) -> tuple[float, float, float]:
    h = hex_str.lstrip('#')
    if len(h) != 6:
        return (0.1, 0.1, 0.1)
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def _dentro(x, y, pts) -> bool:
    d, j = False, len(pts) - 1
    for i in range(len(pts)):
        (xi, yi), (xj, yj) = pts[i], pts[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            d = not d
        j = i
    return d


def _linhas_45(pts, passo: float) -> list:
    """Segmentos a 45 graus recortados pelo poligono (hachura de aco/corte)."""
    cs = [y - x for x, y in pts]
    out, c = [], math.floor(min(cs) / passo) * passo
    while c < max(cs):
        xs = []
        for i in range(len(pts)):
            (xa, ya), (xb, yb) = pts[i - 1], pts[i]
            fa, fb = ya - xa - c, yb - xb - c
            if (fa > 0) != (fb > 0):
                xs.append(xa + (xb - xa) * fa / (fa - fb))
        xs.sort()
        out += [(xs[k], xs[k] + c, xs[k + 1], xs[k + 1] + c) for k in range(0, len(xs) - 1, 2)]
        c += passo
    return out


class _Pdf:
    def __init__(self, page, pr: Prancha):
        self.page, self.H, self.mono = page, pr.altura, pr.mono
        for neg in (False, True):
            page.insert_font(fontname=self.nome(neg), fontbuffer=fonte(neg).buffer)
        self.sh = page.new_shape()

    @staticmethod
    def nome(neg: bool) -> str:
        return 'CMb' if neg else 'CMr'

    def cor(self, camada, override=None):
        return (0, 0, 0) if self.mono else _rgb(override or CAMADAS_ABNT.get(camada, (7, '#111111', 0.25))[1])

    def fill(self, c):
        return _rgb(cor_mono(c) if self.mono else c) if c else None

    def pena(self, camada, esp):
        return (esp if esp is not None else CAMADAS_ABNT.get(camada, (7, '', 0.25))[2]) * MM_TO_PT

    def p(self, x, y):
        return fitz.Point(x * MM_TO_PT, (self.H - y) * MM_TO_PT)

    def item(self, it):
        sh = self.sh
        if isinstance(it, Linha):
            sh.draw_line(self.p(it.x1, it.y1), self.p(it.x2, it.y2))
            sh.finish(color=self.cor(it.camada, it.cor_hex), width=self.pena(it.camada, it.espessura_mm),
                      dashes=TRACOS[it.tracejada] if it.tracejada else None, lineCap=0 if it.tracejada else 1)
        elif isinstance(it, Polilinha) and len(it.pts) >= 2:
            pts = [self.p(*q) for q in it.pts]
            sh.draw_polyline(pts + ([pts[0]] if it.fechada else []))
            sh.finish(color=self.cor(it.camada), fill=self.fill(it.preenchimento), closePath=it.fechada, lineJoin=1,
                      width=self.pena(it.camada, it.espessura_mm), dashes=TRACOS[True] if it.tracejada else None)
        elif isinstance(it, Circulo):
            sh.draw_circle(self.p(it.cx, it.cy), it.r * MM_TO_PT)
            sh.finish(color=self.cor(it.camada), fill=self.fill(it.preenchimento), width=self.pena(it.camada, it.espessura_mm))
        elif isinstance(it, Hachura) and len(it.pts) >= 3:
            self.hachura(it)
        elif isinstance(it, Texto) and it.texto:
            if it.fundo:
                pts = [self.p(*q) for q in mascara_texto(it)]
                sh.draw_polyline(pts + [pts[0]])
                sh.finish(color=None, fill=(1, 1, 1), closePath=True)
            bx, by = ponto_base_texto(it)
            w = largura_texto(it.texto, it.altura_mm, it.negrito)
            dx = {'centro': -w / 2.0, 'dir': -w}.get(it.alinhar, 0.0)
            piv = self.p(bx, by)
            sh.insert_text(fitz.Point(piv.x + dx * MM_TO_PT, piv.y), it.texto, fontname=self.nome(it.negrito),
                           fontsize=it.altura_mm / CAP_EM * MM_TO_PT, color=self.cor(it.camada, it.cor_hex),
                           morph=(piv, fitz.Matrix(it.rotacao)) if abs(it.rotacao) > 1e-3 else None)

    def hachura(self, it):
        sh = self.sh
        pts = [self.p(*q) for q in it.pts]
        if it.padrao in ('SOLID', 'AR-CONC'):
            sh.draw_polyline(pts + [pts[0]])
            sh.finish(color=None, fill=self.cor(it.camada) if it.padrao == 'SOLID' else (0.957, 0.961, 0.965), closePath=True)
        cor = self.cor('HACHURA')
        if it.padrao == 'ANSI31':
            for x1, y1, x2, y2 in _linhas_45(it.pts, 1.1 * max(0.5, it.escala)):
                sh.draw_line(self.p(x1, y1), self.p(x2, y2))
            sh.finish(color=cor, width=0.10 * MM_TO_PT)
        elif it.padrao == 'AR-CONC':
            xs, ys = [q[0] for q in it.pts], [q[1] for q in it.pts]
            x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
            n = int(min(1500, (x1 - x0) * (y1 - y0) / 7.0))
            rnd = random.Random(7)                    # padrao deterministico: o mesmo PDF a cada exportacao
            tri = []
            for k in range(n):
                x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
                if not _dentro(x, y, it.pts):
                    continue
                if k % 6 == 0:
                    t = [(x + 0.55 * math.cos(a), y + 0.45 * math.sin(a)) for a in (k, k + 2.1, k + 4.0)]
                    if all(_dentro(*q, it.pts) for q in t):
                        tri.append(t)
                else:
                    r = 0.11 * MM_TO_PT
                    c = self.p(x, y)
                    sh.draw_rect(fitz.Rect(c.x - r, c.y - r, c.x + r, c.y + r))
            sh.finish(color=None, fill=cor, width=0)
            if tri:
                for t in tri:
                    q = [self.p(*v) for v in t]
                    sh.draw_polyline(q + [q[0]])
                sh.finish(color=cor, width=0.09 * MM_TO_PT)


def renderizar_pdf(pranchas: list[Prancha]) -> bytes:
    """Gera PDF vetorial multipagina com formato ABNT exato (escala 1:1 na plotagem)."""
    doc = fitz.open()
    for pr in pranchas:
        page = doc.new_page(width=pr.largura * MM_TO_PT, height=pr.altura * MM_TO_PT)
        pdf = _Pdf(page, pr)
        for item in primitivas(pr.itens):
            pdf.item(item)
        pdf.sh.commit()
    if pranchas:
        cb = pranchas[0].carimbo
        doc.set_metadata({'title': cb.projeto, 'author': cb.responsavel or cb.empresa, 'creator': 'CalcMetal',
                          'subject': 'Pranchas de projeto estrutural'})
        doc.set_toc([[1, f'{p.carimbo.folha} — {p.carimbo.conteudo or p.titulo}', i] for i, p in enumerate(pranchas, 1)])
    data = doc.tobytes(garbage=3, deflate=True)
    doc.close()
    return data
