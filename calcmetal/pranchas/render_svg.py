"""Renderizador SVG vetorial autocontido (interativo no navegador) a partir do IR de Prancha."""
from __future__ import annotations
import html

from .modelo_prancha import (
    CAMADAS_ABNT, CAP_EM, Prancha, Grupo, Linha, Polilinha, Circulo, Hachura, Texto, Cota, Tabela,
    mascara_texto, expandir_cota, expandir_tabela, ponto_base_texto,
)

TRACOS = {True: '2.2,1.2', 'eixo': '6,1.2,1,1.2'}


class _Svg:
    def __init__(self, pr: Prancha):
        self.H = pr.altura
        self.mono = pr.mono
        self.out: list[str] = []

    def cor(self, camada: str, override: str | None = None) -> str:
        return '#000000' if self.mono else (override or CAMADAS_ABNT.get(camada, (7, '#111111', 0.25))[1])

    def pena(self, camada: str, esp: float | None) -> str:
        lw = esp if esp is not None else CAMADAS_ABNT.get(camada, (7, '', 0.25))[2]
        return f'stroke-width="{lw:.2f}"'

    def pts(self, pts) -> str:
        return ' '.join(f'{x:.2f},{self.H - y:.2f}' for x, y in pts)

    def fill(self, cor: str | None) -> str:
        if not cor:
            return 'none'
        return cor_mono(cor) if self.mono else cor

    def item(self, it):
        o = self.out
        if isinstance(it, Grupo):
            cls = 'elem-interativo' if it.barra_id is not None else 'grupo-prancha'
            attrs = f'class="{cls}" id="grp-{html.escape(it.id)}"'
            if it.barra_id is not None:
                attrs += (f' data-barra="{it.barra_id}" data-tipo="{html.escape(it.tipo_elem)}" '
                          f'data-titulo="{html.escape(it.titulo)}" '
                          f'data-barras="{",".join(str(b) for b in (it.barras or [it.barra_id]))}"')
            o.append(f'<g {attrs}>')
            if it.titulo and it.barra_id is not None:
                o.append(f'<title>{html.escape(it.titulo)} (clique para editar detalhamento)</title>')
            for sub in it.itens:
                self.item(sub)
            o.append('</g>')
        elif isinstance(it, Linha):
            dash = f' stroke-dasharray="{TRACOS[it.tracejada]}"' if it.tracejada else ''
            o.append(f'<line x1="{it.x1:.2f}" y1="{self.H - it.y1:.2f}" x2="{it.x2:.2f}" y2="{self.H - it.y2:.2f}" '
                     f'stroke="{self.cor(it.camada, it.cor_hex)}" {self.pena(it.camada, it.espessura_mm)} '
                     f'stroke-linecap="{"butt" if it.tracejada else "round"}"{dash}/>')
        elif isinstance(it, Polilinha):
            if len(it.pts) < 2:
                return
            dash = f' stroke-dasharray="{TRACOS[bool(it.tracejada)]}"' if it.tracejada else ''
            tag = 'polygon' if it.fechada else 'polyline'
            o.append(f'<{tag} points="{self.pts(it.pts)}" fill="{self.fill(it.preenchimento)}" '
                     f'stroke="{self.cor(it.camada)}" {self.pena(it.camada, it.espessura_mm)} stroke-linejoin="round"{dash}/>')
        elif isinstance(it, Circulo):
            o.append(f'<circle cx="{it.cx:.2f}" cy="{self.H - it.cy:.2f}" r="{it.r:.2f}" fill="{self.fill(it.preenchimento)}" '
                     f'stroke="{self.cor(it.camada)}" {self.pena(it.camada, it.espessura_mm)}/>')
        elif isinstance(it, Hachura):
            if len(it.pts) < 3:
                return
            fill = {'SOLID': self.cor(it.camada), 'ANSI31': 'url(#pat-ansi31)'}.get(it.padrao, 'url(#pat-conc)')
            o.append(f'<polygon points="{self.pts(it.pts)}" fill="{fill}" stroke="none"/>')
        elif isinstance(it, Texto):
            if not it.texto:
                return
            if it.fundo:
                o.append(f'<polygon points="{self.pts(mascara_texto(it))}" fill="#ffffff" stroke="none"/>')
            anchor = {'centro': 'middle', 'dir': 'end'}.get(it.alinhar, 'start')
            x, y = ponto_base_texto(it)
            y = self.H - y
            peso = ' font-weight="700"' if it.negrito else ''
            rot = f' transform="rotate({-it.rotacao:.2f} {x:.2f} {y:.2f})"' if abs(it.rotacao) > 1e-3 else ''
            o.append(f'<text x="{x:.2f}" y="{y:.2f}" font-family="Arial,Helvetica,sans-serif" '
                     f'font-size="{it.altura_mm / CAP_EM:.2f}" fill="{self.cor(it.camada, it.cor_hex)}" '
                     f'text-anchor="{anchor}"{peso}{rot}>{html.escape(it.texto)}</text>')
        elif isinstance(it, Cota):
            for sub in expandir_cota(it):
                self.item(sub)
        elif isinstance(it, Tabela):
            for sub in expandir_tabela(it):
                self.item(sub)


def cor_mono(cor: str) -> str:
    """Preenchimento em tons de cinza (claro continua claro; cor forte vira preto)."""
    h = cor.lstrip('#')
    if len(h) != 6:
        return cor
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    c = 0 if lum < 170 else int(round(lum))
    return f'#{c:02x}{c:02x}{c:02x}'


def renderizar_svg(pr: Prancha) -> str:
    W, H = pr.largura, pr.altura
    s = _Svg(pr)
    s.out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.1f} {H:.1f}" '
        f'width="{W:.1f}mm" height="{H:.1f}mm" class="prancha-svg">',
        '<defs>',
        '<pattern id="pat-conc" width="6" height="6" patternUnits="userSpaceOnUse">'
        '<rect width="6" height="6" fill="#f4f5f6"/><circle cx="1.2" cy="1.6" r="0.16" fill="#90a4ae"/>'
        '<circle cx="4.1" cy="4.4" r="0.13" fill="#90a4ae"/><circle cx="2.9" cy="3.1" r="0.10" fill="#90a4ae"/>'
        '<polygon points="4.0,1.0 4.7,1.7 3.7,1.9" fill="none" stroke="#90a4ae" stroke-width="0.10"/></pattern>',
        '<pattern id="pat-ansi31" width="1.4" height="1.4" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
        '<line x1="0" y1="0" x2="0" y2="1.4" stroke="#607d8b" stroke-width="0.22"/></pattern>',
        '</defs>',
        f'<rect x="0" y="0" width="{W:.1f}" height="{H:.1f}" fill="#ffffff"/>',
    ]
    for item in pr.itens:
        s.item(item)
    s.out.append('</svg>')
    return '\n'.join(s.out)
