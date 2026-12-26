"""Pacote unificado de geracao de pranchas ABNT (DXF, SVG e PDF)."""
from __future__ import annotations

from .modelo_prancha import Prancha, FORMATOS_MM
from .detalhar_concreto import gerar_pranchas_concreto
from .detalhar_metalica import gerar_pranchas_metalicas
from .detalhar_mistas import gerar_pranchas_mistas, gerar_pranchas_pilares_mistos
from .detalhar_fundacoes import gerar_pranchas_fundacoes
from .render_dxf import renderizar_dxf
from .render_svg import renderizar_svg
from .render_pdf import renderizar_pdf


def gerar_pranchas(modelo_dict: dict, m, r: dict, opcoes: dict | None = None) -> list[Prancha]:
    """Gera automaticamente todas as pranchas aplicaveis ao modelo calculado."""
    op = dict(opcoes or {})
    formato = str(op.get('formato') or 'A3').upper()
    if formato not in FORMATOS_MM:
        formato = 'A3'
    carimbo_extra = op.get('carimbo') or {}

    pranchas: list[Prancha] = []
    pranchas.extend(gerar_pranchas_concreto(modelo_dict, m, r, formato=formato, carimbo_extra=carimbo_extra))
    for fn in (gerar_pranchas_mistas, gerar_pranchas_pilares_mistos, gerar_pranchas_metalicas):
        pranchas.extend(fn(modelo_dict, m, r, formato=formato, carimbo_extra=carimbo_extra))
    if op.get('incluir_fundacoes') or op.get('fundacoes_resultado') or modelo_dict.get('fundacoes'):
        f_res = op.get('fundacoes_resultado')
        ev_reac = (r or {}).get('reacoes_env') or ((r or {}).get('ev') or {}).get('reacoes')
        if not f_res and ev_reac:
            from ..dimensionamento.fundacoes import dimensionar_fundacoes_modelo
            f_res = dimensionar_fundacoes_modelo(
                m, ev_reac, op.get('fundacoes_opcoes') or modelo_dict.get('fundacoes'),
                ev_barras=((r or {}).get('ev') or {}).get('barras'),
                an=(r or {}).get('an'), combs_els=(r or {}).get('els'), combs_elu=(r or {}).get('elu'),
                ev_reacoes_els=((r or {}).get('es') or {}).get('reacoes'),
            )
        if f_res:
            pranchas.extend(gerar_pranchas_fundacoes(f_res, formato, carimbo_extra, m, r,
                                                     modelo_dict.get('descricao') or 'CalcMetal — Fundações'))

    total = len(pranchas)
    for i, pr in enumerate(pranchas, 1):
        pr.mono = bool(op.get('mono'))
        pr.carimbo.folha = f'{i:02d}/{total:02d}'
        # Atualiza o numero da prancha ja desenhado no carimbo
        for it in reversed(pr.itens):
            if hasattr(it, 'texto') and it.texto == '01/01':
                it.texto = pr.carimbo.folha
                break
    return pranchas


def filtrar(pranchas: list[Prancha], prancha_id: str | None) -> list[Prancha]:
    """Folha pedida; o id base ('F-01') traz tambem as continuacoes ('F-01-2', ...)."""
    if not prancha_id:
        return pranchas
    pid = str(prancha_id)
    return [p for p in pranchas if p.id == pid or (p.id.startswith(pid + '-') and p.id[len(pid) + 1:].isdigit())]


def exportar_dxf(pranchas: list[Prancha]) -> str:
    return renderizar_dxf(pranchas)


def exportar_svg(prancha: Prancha) -> str:
    return renderizar_svg(prancha)


def exportar_pdf(pranchas: list[Prancha]) -> bytes:
    return renderizar_pdf(pranchas)


__all__ = [
    'Prancha', 'FORMATOS_MM', 'gerar_pranchas', 'filtrar',
    'exportar_dxf', 'exportar_svg', 'exportar_pdf',
]
