"""Renderizador DXF (AutoCAD R2010+) via ezdxf a partir do IR de Prancha.

As folhas ficam lado a lado no modelspace (1 unidade = 1 mm de papel) e cada uma ganha tambem um layout
de plotagem no formato ABNT, com viewport 1:1.
"""
from __future__ import annotations
import io
import math
import re

import ezdxf
from ezdxf.enums import TextEntityAlignment

from .modelo_prancha import (
    CAMADAS_ABNT, Prancha, Linha, Polilinha, Circulo, Hachura, Texto, ponto_base_texto, primitivas, deslocar,
)

_VALID_LW = (0, 5, 9, 13, 15, 18, 20, 25, 30, 35, 40, 50, 53, 60, 70, 80, 90, 100)
_ALINHAR = {'centro': TextEntityAlignment.CENTER, 'dir': TextEntityAlignment.RIGHT}


def _lw_dxf(mm: float) -> int:
    alvo = int(round(mm * 100))
    return min(_VALID_LW, key=lambda v: abs(v - alvo))


def _setup_doc(doc):
    doc.header['$INSUNITS'] = 4  # mm
    doc.header['$LWDISPLAY'] = 1
    doc.header['$LTSCALE'] = 1.0
    if 'DASHED' not in doc.linetypes:
        doc.linetypes.add('DASHED', pattern=[3.4, 2.2, -1.2], description='Tracejada')
    if 'EIXO' not in doc.linetypes:
        doc.linetypes.add('EIXO', pattern=[9.4, 6.0, -1.2, 1.0, -1.2], description='Traco-ponto (eixo)')
    for nome, arq in (('CM_NORMAL', 'arial.ttf'), ('CM_NEGRITO', 'arialbd.ttf')):
        if nome not in doc.styles:
            doc.styles.add(nome, font=arq)
    for nome, (aci, _, lw_mm) in CAMADAS_ABNT.items():
        if nome not in doc.layers:
            lay = doc.layers.add(nome, color=aci, lineweight=_lw_dxf(lw_mm))
            if nome == 'EIXOS':
                lay.dxf.linetype = 'Continuous'
    if 'VIEWPORTS' not in doc.layers:
        doc.layers.add('VIEWPORTS', color=8).dxf.plot = 0


def _attrs(item, mono: bool) -> dict:
    at = {'layer': item.camada}
    if mono:
        at['color'] = 7
    esp = getattr(item, 'espessura_mm', None)
    if esp is not None:
        at['lineweight'] = _lw_dxf(esp)
    tr = getattr(item, 'tracejada', False)
    if tr:
        at['linetype'] = 'EIXO' if tr == 'eixo' else 'DASHED'
    return at


def _emitir_item(msp, item, mono: bool = False):
    at = _attrs(item, mono)
    aci = 7 if mono else CAMADAS_ABNT.get(item.camada, (7,))[0]
    if isinstance(item, Linha):
        msp.add_line((item.x1, item.y1), (item.x2, item.y2), dxfattribs=at)
    elif isinstance(item, Polilinha):
        if len(item.pts) >= 2:
            msp.add_lwpolyline(item.pts, close=item.fechada, dxfattribs=at)
    elif isinstance(item, Circulo):
        msp.add_circle((item.cx, item.cy), radius=item.r, dxfattribs=at)
        if item.preenchimento and item.preenchimento.lower() != '#ffffff':
            h = msp.add_hatch(color=aci, dxfattribs={'layer': item.camada})
            h.paths.add_polyline_path([(item.cx + item.r * math.cos(2 * math.pi * k / 16),
                                        item.cy + item.r * math.sin(2 * math.pi * k / 16)) for k in range(16)], is_closed=True)
    elif isinstance(item, Hachura):
        if len(item.pts) < 3:
            return
        h = msp.add_hatch(color=aci, dxfattribs={'layer': item.camada})
        h.paths.add_polyline_path(item.pts, is_closed=True)
        if item.padrao == 'SOLID':
            h.set_solid_fill(color=aci)
        elif item.padrao == 'AR-CONC':
            h.set_pattern_fill('AR-CONC', color=aci, scale=max(0.02, 0.045 * item.escala))
        else:
            h.set_pattern_fill(item.padrao, color=aci, scale=max(0.2, 0.35 * item.escala))
    elif isinstance(item, Texto):
        if not item.texto:
            return
        t = msp.add_text(item.texto, height=item.altura_mm, rotation=item.rotacao,
                         dxfattribs={**at, 'style': 'CM_NEGRITO' if item.negrito else 'CM_NORMAL'})
        t.set_placement(ponto_base_texto(item), align=_ALINHAR.get(item.alinhar, TextEntityAlignment.LEFT))


def renderizar_dxf(pranchas: list[Prancha]) -> str:
    """Uma ou mais pranchas lado a lado no modelspace + um layout de plotagem 1:1 por folha."""
    doc = ezdxf.new('R2010')
    _setup_doc(doc)
    msp = doc.modelspace()
    x_off, usados = 0.0, set()
    for i, pr in enumerate(pranchas, 1):
        for item in primitivas(pr.itens):
            _emitir_item(msp, deslocar(item, x_off, 0.0) if x_off else item, pr.mono)
        nome = re.sub(r'[<>/\\":;?*|=\'`,]', '-', f'{i:02d} {pr.id}')[:60]
        lay = doc.layouts.new(nome if nome not in usados else f'{nome}-{i}')
        usados.add(nome)
        lay.page_setup(size=(pr.largura, pr.altura), margins=(0, 0, 0, 0), units='mm', scale=(1, 1))
        lay.add_viewport(center=(pr.largura / 2, pr.altura / 2), size=(pr.largura, pr.altura),
                         view_center_point=(x_off + pr.largura / 2, pr.altura / 2), view_height=pr.altura,
                         dxfattribs={'layer': 'VIEWPORTS'})
        x_off += pr.largura + 40.0
    if pranchas and 'Layout1' in doc.layouts.names():
        doc.layouts.delete('Layout1')
    if x_off:
        msp.reset_extents((0, 0, 0), (x_off - 40.0, max(p.altura for p in pranchas), 0))
        msp.doc.set_modelspace_vport(height=pranchas[0].altura * 1.1, center=(pranchas[0].largura / 2, pranchas[0].altura / 2))
    buf = io.StringIO()
    doc.write(buf)
    return buf.getvalue()
