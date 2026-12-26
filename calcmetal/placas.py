"""
Analise de Lajes Bidirecionais por Elementos Finitos de Placa (MITC4 / DKMQ equivalente em retangulos)
e dimensionamento / detalhamento ABNT NBR 6118:2023.

Elemento retangular de 4 nos, 3 GDL/no (w, phix, phiy):
  - Flexao: Gauss 2x2
  - Cisalhamento transversal: deformacoes naturais assumidas (MITC4 / DKMQ) -> livre de travamento
    (shear locking) mesmo em lajes muito esbeltas (L/h > 100) e sem modos espurios.

Unidades internas: kN, m, kN.m. Entradas amigaveis em m, mm, MPa, kN/m2.
"""
from __future__ import annotations
import math
import numpy as np
from scipy.sparse import lil_matrix
from scipy.sparse.linalg import spsolve

from .materiais import propriedades_concreto_mpa

GAMA_C = 1.40
GAMA_S = 1.15
GAMA_F = 1.40
BITOLAS_LAJE_MM = (6.3, 8.0, 10.0, 12.5)
MASSA_ACO_KG_M = {phi: (math.pi * (phi ** 2) / 4.0) * 7.85e-3 for phi in BITOLAS_LAJE_MM}


def _ke_mitc4(a: float, b: float, h: float, E: float, nu: float) -> np.ndarray:
    """Matriz de rigidez 12x12 do elemento retangular de placa MITC4/DKMQ (a x b)."""
    D = E * h ** 3 / (12.0 * (1.0 - nu ** 2))
    Db = D * np.array([
        [1.0, nu, 0.0],
        [nu, 1.0, 0.0],
        [0.0, 0.0, 0.5 * (1.0 - nu)],
    ])
    G = E / (2.0 * (1.0 + nu))
    kappa_s = 5.0 / 6.0
    Ds = (kappa_s * G * h) * np.eye(2)

    gp = (-1.0 / math.sqrt(3.0), 1.0 / math.sqrt(3.0))
    detJ = 0.25 * a * b
    Ke = np.zeros((12, 12), dtype=float)

    # Nos locais: 0=(-1,-1), 1=(+1,-1), 2=(+1,+1), 3=(-1,+1)
    s_xi = (-1.0, 1.0, 1.0, -1.0)
    s_et = (-1.0, -1.0, 1.0, 1.0)

    for xi in gp:
        for et in gp:
            dN_dx = [0.25 * s_xi[i] * (1.0 + s_et[i] * et) * (2.0 / a) for i in range(4)]
            dN_dy = [0.25 * s_et[i] * (1.0 + s_xi[i] * xi) * (2.0 / b) for i in range(4)]

            # Matriz Bb (3x12): kappa = [dphix/dx, dphiy/dy, dphix/dy + dphiy/dx]
            Bb = np.zeros((3, 12))
            for i in range(4):
                c_px = 3 * i + 1
                c_py = 3 * i + 2
                Bb[0, c_px] = dN_dx[i]
                Bb[1, c_py] = dN_dy[i]
                Bb[2, c_px] = dN_dy[i]
                Bb[2, c_py] = dN_dx[i]

            # Matriz Bs MITC4 (2x12): gamma = [dw/dx - phix, dw/dy - phiy]
            Bs = np.zeros((2, 12))
            c_bot = 0.5 * (1.0 - et)
            c_top = 0.5 * (1.0 + et)
            # gamma_xz(eta=-1): (w1 - w0)/a - 0.5*(phix0 + phix1)
            Bs[0, 0] += c_bot * (-1.0 / a)
            Bs[0, 1] += c_bot * (-0.5)
            Bs[0, 3] += c_bot * (1.0 / a)
            Bs[0, 4] += c_bot * (-0.5)
            # gamma_xz(eta=+1): (w2 - w3)/a - 0.5*(phix2 + phix3)
            Bs[0, 9] += c_top * (-1.0 / a)
            Bs[0, 10] += c_top * (-0.5)
            Bs[0, 6] += c_top * (1.0 / a)
            Bs[0, 7] += c_top * (-0.5)

            c_lft = 0.5 * (1.0 - xi)
            c_rgt = 0.5 * (1.0 + xi)
            # gamma_yz(xi=-1): (w3 - w0)/b - 0.5*(phiy0 + phiy3)
            Bs[1, 0] += c_lft * (-1.0 / b)
            Bs[1, 2] += c_lft * (-0.5)
            Bs[1, 9] += c_lft * (1.0 / b)
            Bs[1, 11] += c_lft * (-0.5)
            # gamma_yz(xi=+1): (w2 - w1)/b - 0.5*(phiy1 + phiy2)
            Bs[1, 3] += c_rgt * (-1.0 / b)
            Bs[1, 5] += c_rgt * (-0.5)
            Bs[1, 6] += c_rgt * (1.0 / b)
            Bs[1, 8] += c_rgt * (-0.5)

            Ke += (Bb.T @ Db @ Bb + Bs.T @ Ds @ Bs) * detJ

    return Ke, Db


def _escolher_malha_laje(As_cm2_m: float) -> dict:
    """Seleciona bitola e espacamento (10 a 20 cm) por metro de largura."""
    As_req = max(0.0, float(As_cm2_m))
    if As_req < 1e-3:
        return {'bitola_mm': 6.3, 'espac_cm': 20.0, 'As_ef_cm2_m': 1.56, 'texto': 'Ø6.3 c/20'}
    melhor = None
    for phi in BITOLAS_LAJE_MM:
        area_1 = math.pi * (phi / 10.0) ** 2 / 4.0  # cm2
        s_m = area_1 / As_req  # m
        if s_m < 0.10:
            continue
        s_cm = min(20.0, math.floor(s_m * 100.0 + 1e-9))
        s_cm = max(10.0, s_cm)
        As_ef = area_1 / (s_cm / 100.0)
        if As_ef + 1e-6 >= As_req:
            if melhor is None or As_ef < melhor['As_ef_cm2_m']:
                melhor = {
                    'bitola_mm': phi,
                    'espac_cm': round(s_cm, 1),
                    'As_ef_cm2_m': round(As_ef, 2),
                    'texto': f'Ø{phi:g} c/{s_cm:g}',
                }
    if melhor is None:
        phi = BITOLAS_LAJE_MM[-1]
        area_1 = math.pi * (phi / 10.0) ** 2 / 4.0
        s_cm = max(7.5, min(20.0, math.floor((area_1 / As_req) * 100.0)))
        melhor = {
            'bitola_mm': phi,
            'espac_cm': round(s_cm, 1),
            'As_ef_cm2_m': round(area_1 / (s_cm / 100.0), 2),
            'texto': f'Ø{phi:g} c/{s_cm:g}',
        }
    return melhor


def _as_flexao_cm2_m(Md_kNm_m: float, h_m: float, cob_m: float, fck_mpa: float, fy_mpa: float = 500.0) -> float:
    """Dimensionamento a flexao simples para faixa de 1,0 m (NBR 6118:2023)."""
    if Md_kNm_m <= 1e-6:
        return 0.0
    d = max(0.05, h_m - cob_m - 0.005)
    fcd = (fck_mpa / GAMA_C) * 1000.0  # kN/m2
    fyd = (fy_mpa / GAMA_S) * 1000.0
    kmd = Md_kNm_m / (1.0 * d ** 2 * 0.85 * fcd)
    if kmd >= 0.36:
        # Altura insuficiente (retorna estimativa majorada)
        z = 0.72 * d
    else:
        z = d * (0.5 + 0.5 * math.sqrt(max(0.0, 1.0 - 2.0 * kmd)))
    return (Md_kNm_m / max(z * fyd, 1e-6)) * 1e4


def _svg_mapa_laje(lx: float, ly: float, grade: np.ndarray, titulo: str,
                   unidade: str = 'mm', nx: int = 8, ny: int = 8) -> str:
    """Gera SVG compacto com mapa de calor dos valores nodais/elementos."""
    W, H = 360, 250
    ml, mr, mt, mb = 36, 62, 26, 26
    gw, gh = W - ml - mr, H - mt - mb
    esc = min(gw / max(lx, 1e-3), gh / max(ly, 1e-3))
    pw, ph = lx * esc, ly * esc
    ox = ml + (gw - pw) / 2.0
    oy = mt + (gh - ph) / 2.0

    rows, cols = grade.shape
    vmin = float(np.min(grade))
    vmax = float(np.max(grade))
    span = max(vmax - vmin, 1e-9)

    def _cor(val):
        t = max(0.0, min(1.0, (val - vmin) / span))
        # Azul -> Verde -> Amarelo -> Vermelho
        if t < 0.33:
            k = t / 0.33
            r, g, b = int(35 + 20 * k), int(100 + 110 * k), int(210 - 50 * k)
        elif t < 0.66:
            k = (t - 0.33) / 0.33
            r, g, b = int(55 + 190 * k), int(210 + 10 * k), int(160 - 130 * k)
        else:
            k = (t - 0.66) / 0.34
            r, g, b = int(245 - 20 * k), int(220 - 165 * k), int(30 + 10 * k)
        return f'rgb({r},{g},{b})'

    rects = []
    cw = pw / cols
    ch = ph / rows
    for j in range(rows):
        for i in range(cols):
            val = float(grade[j, i])
            x = ox + i * cw
            y = oy + (rows - 1 - j) * ch
            rects.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{cw + 0.5:.1f}" height="{ch + 0.5:.1f}" fill="{_cor(val)}"/>')

    # Barra de cores
    bx = W - mr + 12
    bh = gh
    lg_stops = []
    for k in range(11):
        t = k / 10.0
        val = vmax - t * span
        lg_stops.append(f'<stop offset="{t * 100:.0f}%" stop-color="{_cor(val)}"/>')
    return (
        f'<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" '
        f'style="width:100%;height:auto;background:#ffffff;border:1px solid #cbd5e1;border-radius:3px">'
        f'<defs><linearGradient id="lg_dkmq" x1="0" y1="0" x2="0" y2="1">{"".join(lg_stops)}</linearGradient></defs>'
        f'<text x="{W / 2:.1f}" y="16" text-anchor="middle" font-size="11" font-weight="600" fill="#1e293b">{titulo}</text>'
        + ''.join(rects)
        + f'<rect x="{ox:.1f}" y="{oy:.1f}" width="{pw:.1f}" height="{ph:.1f}" fill="none" stroke="#0f172a" stroke-width="1.2"/>'
        f'<text x="{ox + pw / 2:.1f}" y="{oy + ph + 15:.1f}" text-anchor="middle" font-size="10" fill="#334155">Lx = {lx:.2f} m</text>'
        f'<text x="{ox - 10:.1f}" y="{oy + ph / 2:.1f}" text-anchor="middle" font-size="10" fill="#334155" '
        f'transform="rotate(-90 {ox - 10:.1f} {oy + ph / 2:.1f})">Ly = {ly:.2f} m</text>'
        f'<rect x="{bx}" y="{mt}" width="12" height="{bh}" fill="url(#lg_dkmq)" stroke="#475569" stroke-width="0.6"/>'
        f'<text x="{bx + 16}" y="{mt + 8}" font-size="9" fill="#1e293b">{vmax:.2f} {unidade}</text>'
        f'<text x="{bx + 16}" y="{mt + bh / 2 + 3:.1f}" font-size="9" fill="#475569">{(vmax + vmin) / 2:.2f}</text>'
        f'<text x="{bx + 16}" y="{mt + bh}" font-size="9" fill="#1e293b">{vmin:.2f} {unidade}</text>'
        f'</svg>'
    )


def analisar_laje_dkmq(lx_m: float, ly_m: float, h_mm: float, q_kNm2: float,
                       fck_mpa: float = 25.0,
                       apoios: tuple[str, str, str, str] = ('art', 'art', 'art', 'art'),
                       nx: int = 8, ny: int = 8, cob_mm: float = 25.0,
                       q_els_kNm2: float | None = None,
                       nu: float = 0.20) -> dict:
    """Resolve laje retangular bidirecional por MEF de placa MITC4/DKMQ.

    apoios: (borda_esq x=0, borda_dir x=lx, borda_inf y=0, borda_sup y=ly)
            cada uma em {'art' (apoiada), 'eng' (engastada), 'livre'}.
    """
    lx = max(0.5, float(lx_m))
    ly = max(0.5, float(ly_m))
    h = max(0.07, float(h_mm) / 1000.0)
    q = float(q_kNm2)
    q_els = float(q_els_kNm2) if q_els_kNm2 is not None else q
    fck = max(20.0, float(fck_mpa))
    cob = max(0.015, float(cob_mm) / 1000.0)
    nx = max(4, min(20, int(nx)))
    ny = max(4, min(20, int(ny)))

    prop = propriedades_concreto_mpa(fck)
    E_kPa = prop['Ecs'] * 1000.0  # MPa -> kN/m2
    a = lx / nx
    b = ly / ny
    Ke, Db = _ke_mitc4(a, b, h, E_kPa, nu)

    n_nos = (nx + 1) * (ny + 1)
    n_gdl = 3 * n_nos

    def nid(i, j):
        return j * (nx + 1) + i

    K = lil_matrix((n_gdl, n_gdl), dtype=float)
    F = np.zeros(n_gdl, dtype=float)
    fe_q = q * a * b / 4.0  # carga nodal equivalente uniforme

    elems = []
    for j in range(ny):
        for i in range(nx):
            ns = [nid(i, j), nid(i + 1, j), nid(i + 1, j + 1), nid(i, j + 1)]
            gdls = [3 * n + k for n in ns for k in range(3)]
            elems.append((i, j, ns, gdls))
            for r in range(12):
                gr = gdls[r]
                for c in range(12):
                    val = Ke[r, c]
                    if val != 0.0:
                        K[gr, gdls[c]] += val
            for n in ns:
                F[3 * n] += fe_q

    # Condicoes de contorno: (esq, dir, inf, sup)
    a_esq, a_dir, a_inf, a_sup = (str(x).lower() for x in apoios)
    fixos = set()
    for j in range(ny + 1):
        # Borda esquerda x = 0
        if a_esq in ('art', 'eng'):
            n = nid(0, j)
            fixos.add(3 * n)
            if a_esq == 'eng':
                fixos.add(3 * n + 1)
                fixos.add(3 * n + 2)
        # Borda direita x = lx
        if a_dir in ('art', 'eng'):
            n = nid(nx, j)
            fixos.add(3 * n)
            if a_dir == 'eng':
                fixos.add(3 * n + 1)
                fixos.add(3 * n + 2)
    for i in range(nx + 1):
        # Borda inferior y = 0
        if a_inf in ('art', 'eng'):
            n = nid(i, 0)
            fixos.add(3 * n)
            if a_inf == 'eng':
                fixos.add(3 * n + 1)
                fixos.add(3 * n + 2)
        # Borda superior y = ly
        if a_sup in ('art', 'eng'):
            n = nid(i, ny)
            fixos.add(3 * n)
            if a_sup == 'eng':
                fixos.add(3 * n + 1)
                fixos.add(3 * n + 2)

    livres = np.array(sorted(set(range(n_gdl)) - fixos), dtype=int)
    u = np.zeros(n_gdl, dtype=float)
    if livres.size == 0:
        raise ValueError('Todos os GDLs da laje estao travados.')
    K_csc = K.tocsc()
    u[livres] = spsolve(K_csc[livres][:, livres], F[livres])

    # Grade de deslocamentos w (mm) e momentos no centro de cada elemento
    w_grid = np.zeros((ny + 1, nx + 1))
    for j in range(ny + 1):
        for i in range(nx + 1):
            w_grid[j, i] = u[3 * nid(i, j)] * 1000.0  # mm

    mx_grid = np.zeros((ny, nx))
    my_grid = np.zeros((ny, nx))
    mxy_grid = np.zeros((ny, nx))

    # Bb no centro do elemento (xi=0, eta=0)
    s_xi = (-1.0, 1.0, 1.0, -1.0)
    s_et = (-1.0, -1.0, 1.0, 1.0)
    Bb0 = np.zeros((3, 12))
    for k in range(4):
        dN_dx = 0.25 * s_xi[k] * (2.0 / a)
        dN_dy = 0.25 * s_et[k] * (2.0 / b)
        Bb0[0, 3 * k + 1] = dN_dx
        Bb0[1, 3 * k + 2] = dN_dy
        Bb0[2, 3 * k + 1] = dN_dy
        Bb0[2, 3 * k + 2] = dN_dx

    for i, j, _, gdls in elems:
        ue = u[gdls]
        m_el = -(Db @ (Bb0 @ ue))  # kN.m/m (positivo = tracao inferior)
        mx_grid[j, i] = m_el[0]
        my_grid[j, i] = m_el[1]
        mxy_grid[j, i] = m_el[2]

    w_max_mm = float(np.max(np.abs(w_grid)))
    mx_pos = max(0.0, float(np.max(mx_grid)))
    my_pos = max(0.0, float(np.max(my_grid)))
    mx_neg = max(0.0, float(-np.min(mx_grid)))
    my_neg = max(0.0, float(-np.min(my_grid)))
    mxy_max = float(np.max(np.abs(mxy_grid)))

    # Verificacao ELS (Branson simplificado + fluencia alpha_f = 1.46 para tempo infinito)
    escala_els = (q_els / q) if abs(q) > 1e-9 else 0.0
    w_els_lin_mm = w_max_mm * escala_els
    m_serv = max(mx_pos, my_pos) * escala_els
    fctm_kPa = prop['fctm'] * 1000.0
    I_bruto = 1.0 * h ** 3 / 12.0
    Mr = 1.5 * fctm_kPa * (I_bruto / (h / 2.0))  # laje retangular: alpha=1.5
    if m_serv > Mr and m_serv > 1e-6:
        raz = Mr / m_serv
        I_ii = max(0.25 * I_bruto, 0.35 * I_bruto)
        I_ef = min(I_bruto, (raz ** 3) * I_bruto + (1.0 - raz ** 3) * I_ii)
        fator_fiss = I_bruto / I_ef
    else:
        fator_fiss = 1.0
    alpha_f = 1.46  # fluencia simplificada (NBR 6118 §17.3.2.1.2)
    w_total_mm = w_els_lin_mm * fator_fiss * (1.0 + alpha_f)
    L_menor = min(lx, ly)
    lim_els_mm = L_menor * 1000.0 / 250.0
    els_ok = w_total_mm <= lim_els_mm

    # Dimensionamento NBR 6118 (armadura minima 0,15% b*h)
    As_min = 0.0015 * 1.0 * h * 1e4  # cm2/m
    As_x_pos = max(As_min, _as_flexao_cm2_m(GAMA_F * mx_pos, h, cob, fck))
    As_y_pos = max(As_min, _as_flexao_cm2_m(GAMA_F * my_pos, h, cob, fck))
    As_x_neg = _as_flexao_cm2_m(GAMA_F * mx_neg, h, cob, fck) if mx_neg > 0.25 else 0.0
    As_y_neg = _as_flexao_cm2_m(GAMA_F * my_neg, h, cob, fck) if my_neg > 0.25 else 0.0
    if As_x_neg > 0:
        As_x_neg = max(As_min, As_x_neg)
    if As_y_neg > 0:
        As_y_neg = max(As_min, As_y_neg)

    mx_p_det = _escolher_malha_laje(As_x_pos)
    my_p_det = _escolher_malha_laje(As_y_pos)
    mx_n_det = _escolher_malha_laje(As_x_neg) if As_x_neg > 0 else None
    my_n_det = _escolher_malha_laje(As_y_neg) if As_y_neg > 0 else None

    # Quantitativo de concreto e aco
    vol_conc_m3 = lx * ly * h
    area_m2 = lx * ly
    peso_pos = (
        (As_x_pos * 1e-4) * lx * ly * 7850.0
        + (As_y_pos * 1e-4) * lx * ly * 7850.0
    )
    peso_neg = (
        (As_x_neg * 1e-4) * (0.30 * lx) * ly * 7850.0
        + (As_y_neg * 1e-4) * (0.30 * ly) * lx * 7850.0
    )
    peso_aco_kg = (peso_pos + peso_neg) * 1.10

    svg_w = _svg_mapa_laje(lx, ly, w_grid, 'Deslocamento vertical w (mm)', 'mm', nx, ny)
    svg_mx = _svg_mapa_laje(lx, ly, mx_grid, 'Momento Mx (kN.m/m)', 'kN.m/m', nx, ny)

    return {
        'geometria': {
            'lx_m': lx, 'ly_m': ly, 'h_mm': h * 1000.0, 'cob_mm': cob * 1000.0,
            'area_m2': round(area_m2, 2), 'apoios': list(apoios), 'nx': nx, 'ny': ny,
        },
        'materiais': {'fck_mpa': fck, 'Ecs_mpa': round(prop['Ecs'], 0), 'fctm_mpa': round(prop['fctm'], 2)},
        'esforcos': {
            'q_kNm2': q,
            'w_max_mm': round(w_max_mm, 3),
            'mx_pos_kNm_m': round(mx_pos, 3),
            'my_pos_kNm_m': round(my_pos, 3),
            'mx_neg_kNm_m': round(mx_neg, 3),
            'my_neg_kNm_m': round(my_neg, 3),
            'mxy_max_kNm_m': round(mxy_max, 3),
        },
        'els': {
            'q_els_kNm2': q_els,
            'w_imediata_mm': round(w_els_lin_mm * fator_fiss, 2),
            'w_total_mm': round(w_total_mm, 2),
            'limite_mm': round(lim_els_mm, 2),
            'razao': round(w_total_mm / max(lim_els_mm, 1e-6), 3),
            'fissurada': bool(fator_fiss > 1.001),
            'ok': bool(els_ok),
        },
        'armaduras': {
            'As_min_cm2_m': round(As_min, 2),
            'As_x_pos_cm2_m': round(As_x_pos, 2),
            'As_y_pos_cm2_m': round(As_y_pos, 2),
            'As_x_neg_cm2_m': round(As_x_neg, 2),
            'As_y_neg_cm2_m': round(As_y_neg, 2),
            'x_pos': mx_p_det,
            'y_pos': my_p_det,
            'x_neg': mx_n_det,
            'y_neg': my_n_det,
        },
        'quantitativo': {
            'volume_concreto_m3': round(vol_conc_m3, 3),
            'peso_aco_kg': round(peso_aco_kg, 2),
            'taxa_kg_m2': round(peso_aco_kg / max(area_m2, 1e-6), 2),
            'taxa_kg_m3': round(peso_aco_kg / max(vol_conc_m3, 1e-6), 1),
        },
        'grade_w_mm': np.round(w_grid, 3).tolist(),
        'grade_mx_kNm_m': np.round(mx_grid, 3).tolist(),
        'grade_my_kNm_m': np.round(my_grid, 3).tolist(),
        'svg_w': svg_w,
        'svg_mx': svg_mx,
    }
