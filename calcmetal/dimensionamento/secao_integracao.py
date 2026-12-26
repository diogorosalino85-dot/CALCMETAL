"""Adaptador opcional para sectionproperties e concreteproperties.

Quando instalados no ambiente, permitem validacao cruzada e analise de secoes
arbitrarias por elementos finitos. O motor principal do CalcMetal continua
funcionando integralmente em NumPy/SciPy mesmo sem essas dependencias.
"""
from __future__ import annotations

try:
    import sectionproperties as _sp  # noqa: F401
    TEM_SECTIONPROPERTIES = True
except ImportError:
    TEM_SECTIONPROPERTIES = False

try:
    import concreteproperties as _cp  # noqa: F401
    TEM_CONCRETEPROPERTIES = True
except ImportError:
    TEM_CONCRETEPROPERTIES = False


def disponiveis() -> dict:
    return {
        'sectionproperties': TEM_SECTIONPROPERTIES,
        'concreteproperties': TEM_CONCRETEPROPERTIES,
    }


def propriedades_retangulo_fem(b_mm: float, h_mm: float, mesh_size: float = 25.0) -> dict | None:
    """Calcula propriedades geometricas via sectionproperties (se disponivel)."""
    if not TEM_SECTIONPROPERTIES:
        return None
    from sectionproperties.pre.library import rectangular_section
    from sectionproperties.analysis import Section
    geom = rectangular_section(d=float(h_mm), b=float(b_mm))
    geom.create_mesh(mesh_sizes=[float(mesh_size) ** 2])
    sec = Section(geom)
    sec.calculate_geometric_properties()
    ixx, iyy, _ = sec.get_ic()
    area = sec.get_area()
    return {
        'A_m2': float(area) * 1e-6,
        'Iy_m4': float(ixx) * 1e-12,
        'Iz_m4': float(iyy) * 1e-12,
    }


def diagrama_mn_concreto_cp(b_mm: float, h_mm: float, fck_mpa: float,
                            cobrimento_mm: float, barras_pos: list[tuple[float, float, float]]) -> dict | None:
    """Gera curva de interacao M-N via concreteproperties (se disponivel).
    barras_pos: lista de (y_mm, z_mm, dia_mm) relativas ao centroide da secao.
    """
    if not TEM_CONCRETEPROPERTIES:
        return None
    from sectionproperties.pre.library import rectangular_section
    from concreteproperties import Concrete, ConcreteSection, SteelBar
    from concreteproperties.stress_strain_profile import RectangularStressBlock, ElasticPlastic
    from concreteproperties.pre import add_bar

    fck = float(fck_mpa)
    fcd = fck / 1.4
    conc = Concrete(
        name=f'C{fck:.0f}',
        density=2.5e-6,
        stress_strain_profile=RectangularStressBlock(
            compressive_strength=fcd,
            alpha=0.85,
            gamma=0.80,
            ultimate_strain=0.0035,
        ),
        ultimate_stress_strain_profile=RectangularStressBlock(
            compressive_strength=fcd,
            alpha=0.85,
            gamma=0.80,
            ultimate_strain=0.0035,
        ),
        flexural_tensile_strength=0.3 * (fck ** (2.0 / 3.0)),
        colour='lightgrey',
    )
    steel = SteelBar(
        name='CA-50',
        density=7.85e-6,
        stress_strain_profile=ElasticPlastic(yield_strength=500.0 / 1.15, elastic_modulus=210000.0, fracture_strain=0.01),
        colour='red',
    )
    geom = rectangular_section(d=float(h_mm), b=float(b_mm), material=conc)
    # centralizar no centroide
    geom = geom.shift_section(x_offset=-b_mm / 2.0, y_offset=-h_mm / 2.0)
    for y_mm, z_mm, dia_mm in barras_pos:
        area_b = 3.141592653589793 * (dia_mm ** 2) / 4.0
        geom = add_bar(geometry=geom, area=area_b, material=steel, x=float(y_mm), y=float(z_mm))
    cs = ConcreteSection(geom)
    mn = cs.moment_interaction_diagram(progress_bar=False)
    n_list, m_list = mn.get_results_lists(moment='m_x')
    return {
        'N_kN': [float(v) / 1e3 for v in n_list],
        'M_kNm': [float(v) / 1e6 for v in m_list],
    }
