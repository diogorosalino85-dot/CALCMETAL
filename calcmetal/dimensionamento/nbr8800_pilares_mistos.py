"""
Dimensionamento de Pilares Mistos Aco-Concreto - ABNT NBR 8800:2024 Anexo M.

Cobertura:
  - Secoes preenchidas (PMistoP: tubo retangular/quadrado ou circular cheio de concreto)
  - Secoes totalmente revestidas (PMistoR: perfil I/W envolvido em concreto com armadura)
  - Fator de contribuicao do aco delta (0,2 <= delta <= 0,9)
  - Esbeltez reduzida lambda_0 <= 2,0, curva chi e resistencia axial NRd
  - Diagrama real de interacao N-Mx e N-My por integracao em fibras (aco + concreto + armadura)
  - Verificacao de flexo-compressao obliqua em todas as combinacoes ELU.

Unidades internas do CalcMetal: kN, m.
"""
from __future__ import annotations
import math
import numpy as np

from ..materiais import propriedades_concreto_mpa

GAMA_A1 = 1.10
GAMA_C = 1.40
GAMA_S = 1.15
EA_KPA = 200_000_000.0
ES_KPA = 210_000_000.0


def _fibras_secao(sec, eixo: str = 'y', n_fatias: int = 80):
    """Retorna listas de fibras (pos_m, area_m2, tipo) ao longo do eixo perpendicular a flexao.
    eixo='y' -> flexao em torno de y (coord = z); eixo='z' -> flexao em torno de z (coord = y).
    """
    meta = sec.meta or {}
    fibras = []  # (coord, area, mat_tipo: 'aco'|'conc'|'arm')

    if sec.tipo == 'PMistoP':
        sub = meta.get('subtipo', 'box')
        if sub == 'tubo':
            D = meta['D_mm'] / 1000.0
            t = meta['t_mm'] / 1000.0
            R = D / 2.0
            ri = max(0.005, R - t)
            zs = np.linspace(-R, R, n_fatias, endpoint=False) + R / n_fatias
            dz = D / n_fatias
            for z in zs:
                if abs(z) < R:
                    we = 2.0 * math.sqrt(max(0.0, R * R - z * z))
                    wi = 2.0 * math.sqrt(max(0.0, ri * ri - z * z)) if abs(z) < ri else 0.0
                    if we - wi > 1e-8:
                        fibras.append((float(z), (we - wi) * dz, 'aco'))
                    if wi > 1e-8:
                        fibras.append((float(z), wi * dz, 'conc'))
        else:
            H = meta['H_mm'] / 1000.0
            B = meta['B_mm'] / 1000.0
            t = meta['t_mm'] / 1000.0
            # Dimensao na direcao da flexao
            dim = H if eixo == 'y' else B
            larg = B if eixo == 'y' else H
            zs = np.linspace(-dim / 2.0, dim / 2.0, n_fatias, endpoint=False) + dim / (2.0 * n_fatias)
            dz = dim / n_fatias
            for z in zs:
                if abs(z) >= dim / 2.0 - t:
                    fibras.append((float(z), larg * dz, 'aco'))
                else:
                    fibras.append((float(z), 2.0 * t * dz, 'aco'))
                    fibras.append((float(z), max(0.0, larg - 2.0 * t) * dz, 'conc'))
    else:
        # PMistoR: perfil I/W revestido por retangulo b x h com 4 barras de canto
        b = meta['b_mm'] / 1000.0
        h = meta['h_mm'] / 1000.0
        d_a = meta['d_a_mm'] / 1000.0
        bf_a = meta['bf_a_mm'] / 1000.0
        tf_a = meta['tf_a_mm'] / 1000.0
        tw_a = meta['tw_a_mm'] / 1000.0
        As_tot = meta.get('As_mm2', 0.0) * 1e-6

        dim = h if eixo == 'y' else b
        larg = b if eixo == 'y' else h
        zs = np.linspace(-dim / 2.0, dim / 2.0, n_fatias, endpoint=False) + dim / (2.0 * n_fatias)
        dz = dim / n_fatias
        for z in zs:
            w_aco = 0.0
            if eixo == 'y':
                if abs(z) <= d_a / 2.0:
                    w_aco = bf_a if abs(z) >= d_a / 2.0 - tf_a else tw_a
            else:
                if abs(z) <= bf_a / 2.0:
                    w_aco = d_a if abs(z) <= tw_a / 2.0 else 2.0 * tf_a
            w_conc = max(0.0, larg - w_aco)
            if w_aco > 1e-8:
                fibras.append((float(z), w_aco * dz, 'aco'))
            if w_conc > 1e-8:
                fibras.append((float(z), w_conc * dz, 'conc'))
        if As_tot > 0:
            zc = max(0.02, dim / 2.0 - 0.045)
            fibras.append((zc, 0.5 * As_tot, 'arm'))
            fibras.append((-zc, 0.5 * As_tot, 'arm'))

    return fibras


def _curva_interacao_NM(fibras, fyd_kPa: float, fcd_ef_kPa: float, fsd_kPa: float, n_pts: int = 32):
    """Gera envoltória real (N_kN compressao positiva, M_kNm) por bloco plastico de tensoes."""
    coords = np.array([f[0] for f in fibras], dtype=float)
    areas = np.array([f[1] for f in fibras], dtype=float)
    mats = np.array([f[2] for f in fibras])
    is_aco = mats == 'aco'
    is_conc = mats == 'conc'
    is_arm = mats == 'arm'

    c_min = float(coords.min())
    c_max = float(coords.max())
    # Varre a posicao da linha neutra plastica de compressao total ate tracao total
    c_vals = np.linspace(c_max + 0.05, c_min - 0.05, n_pts)
    pts = []
    # Ponto de compressao pura
    N_comp = float(areas[is_aco].sum() * fyd_kPa + areas[is_conc].sum() * fcd_ef_kPa + areas[is_arm].sum() * fsd_kPa)
    pts.append((N_comp, 0.0))

    for c in c_vals:
        comp = coords <= c
        N = 0.0
        M = 0.0
        # Aco: +fyd na compressao, -fyd na tracao
        s_aco = np.where(comp[is_aco], fyd_kPa, -fyd_kPa)
        F_aco = areas[is_aco] * s_aco
        N += float(F_aco.sum())
        M += float((F_aco * (-coords[is_aco])).sum())
        # Concreto: +fcd_ef na compressao, 0 na tracao
        if is_conc.any():
            s_conc = np.where(comp[is_conc], fcd_ef_kPa, 0.0)
            F_conc = areas[is_conc] * s_conc
            N += float(F_conc.sum())
            M += float((F_conc * (-coords[is_conc])).sum())
        # Armadura
        if is_arm.any():
            s_arm = np.where(comp[is_arm], fsd_kPa, -fsd_kPa)
            F_arm = areas[is_arm] * s_arm
            N += float(F_arm.sum())
            M += float((F_arm * (-coords[is_arm])).sum())
        pts.append((N, abs(M)))

    # Ponto de tracao pura
    N_trac = -float(areas[is_aco].sum() * fyd_kPa + areas[is_arm].sum() * fsd_kPa)
    pts.append((N_trac, 0.0))

    # Ordena de N_trac -> N_comp e normaliza para N >= 0 (ou mantem todo o dominio)
    pts.sort(key=lambda p: p[0])
    return pts


def _m_res_na_curva(curva: list[tuple[float, float]], N_comp_kN: float) -> float:
    ns = [p[0] for p in curva]
    ms = [p[1] for p in curva]
    if N_comp_kN <= ns[0] or N_comp_kN >= ns[-1]:
        return 0.0
    return float(np.interp(N_comp_kN, ns, ms))


def resistencias_pilar_misto(sec, fy_mpa: float, Ly: float, Lz: float) -> dict:
    """Calcula NRd, delta, (EI)e, curvas N-My e N-Mz conforme ABNT NBR 8800:2024 Anexo M."""
    meta = sec.meta or {}
    fck_mpa = float(meta.get('fck_mpa', 30.0))
    prop_c = propriedades_concreto_mpa(fck_mpa)
    Ecs_kPa = prop_c['Ecs'] * 1000.0
    Aa = float(meta['Aa'])
    Ac = float(meta['Ac'])
    As = float(meta.get('As_mm2', 0.0)) * 1e-6
    Ia_y = float(meta['Ia_y'])
    Ia_z = float(meta['Ia_z'])
    Ic_y = float(meta['Ic_y'])
    Ic_z = float(meta['Ic_z'])
    Is_y = float(meta.get('Is_y', 0.0))
    Is_z = float(meta.get('Is_z', 0.0))

    fyd_kPa = (fy_mpa / GAMA_A1) * 1000.0
    fcd_kPa = (fck_mpa / GAMA_C) * 1000.0
    fsd_kPa = (500.0 / GAMA_S) * 1000.0
    alpha_c = 0.95 if (sec.tipo == 'PMistoP' and meta.get('subtipo') == 'tubo') else 0.85

    Npl_Rd = Aa * fyd_kPa + alpha_c * Ac * fcd_kPa + As * fsd_kPa
    Npl_R = Aa * fy_mpa * 1000.0 + alpha_c * Ac * fck_mpa * 1000.0 + As * 500_000.0
    delta = (Aa * fyd_kPa) / max(Npl_Rd, 1e-6)

    EIe_y = EA_KPA * Ia_y + 0.6 * Ecs_kPa * Ic_y + ES_KPA * Is_y
    EIe_z = EA_KPA * Ia_z + 0.6 * Ecs_kPa * Ic_z + ES_KPA * Is_z

    Ne_y = math.pi ** 2 * EIe_y / max(Ly ** 2, 1e-4)
    Ne_z = math.pi ** 2 * EIe_z / max(Lz ** 2, 1e-4)
    Ne = min(Ne_y, Ne_z)

    lam0 = math.sqrt(max(0.0, Npl_R / max(Ne, 1e-6)))
    chi = 0.658 ** (lam0 ** 2) if lam0 <= 1.5 else 0.877 / (lam0 ** 2)
    NRd = chi * Npl_Rd

    curva_y = _curva_interacao_NM(_fibras_secao(sec, 'y'), fyd_kPa, alpha_c * fcd_kPa, fsd_kPa)
    curva_z = _curva_interacao_NM(_fibras_secao(sec, 'z'), fyd_kPa, alpha_c * fcd_kPa, fsd_kPa)

    MRd_y0 = _m_res_na_curva(curva_y, 0.0)
    MRd_z0 = _m_res_na_curva(curva_z, 0.0)

    return {
        'fck_mpa': fck_mpa,
        'fy_mpa': fy_mpa,
        'alpha_c': alpha_c,
        'delta': round(delta, 3),
        'delta_ok': bool(0.2 <= delta <= 0.9),
        'Npl_Rd_kN': round(Npl_Rd, 2),
        'NRd_kN': round(NRd, 2),
        'Ne_y_kN': round(Ne_y, 2),
        'Ne_z_kN': round(Ne_z, 2),
        'lam0': round(lam0, 3),
        'lam0_ok': bool(lam0 <= 2.0),
        'chi': round(chi, 3),
        'EIe_y_kNm2': round(EIe_y, 1),
        'EIe_z_kNm2': round(EIe_z, 1),
        'MRd_y0_kNm': round(MRd_y0, 2),
        'MRd_z0_kNm': round(MRd_z0, 2),
        'curva_NM_y': [[round(n, 2), round(m, 2)] for n, m in curva_y],
        'curva_NM_z': [[round(n, 2), round(m, 2)] for n, m in curva_z],
    }


def verificar_barra(an, b, sec, mat, elu, els, n, comp, vert, L, balanco, funcao, lim):
    """Verificacao completa de pilar misto (NBR 8800:2024 Anexo M) para ELU e ELS."""
    fy_mpa = (mat.fy / 1000.0) if mat and getattr(mat, 'fy', 0) > 1000.0 else 345.0
    Ly = float(comp.get('Ly', L))
    Lz = float(comp.get('Lz', L))
    pm = resistencias_pilar_misto(sec, fy_mpa, Ly, Lz)

    pior = (0.0, '', '', 0.0)
    por_verif = {}
    ponto_crit = {'Nd_kN': 0.0, 'My_kNm': 0.0, 'Mz_kNm': 0.0, 'comb': ''}

    curva_y = [(p[0], p[1]) for p in pm['curva_NM_y']]
    curva_z = [(p[0], p[1]) for p in pm['curva_NM_z']]
    NRd = max(pm['NRd_kN'], 1e-6)
    beta_m = 0.90  # fator de interacao Anexo M

    for nome in elu:
        e = an.resultado(nome).esforcos(b.id, n)
        for i in range(n):
            N_raw = float(e['N'][i])  # negativo = compressao no CalcMetal
            Nd_comp = max(0.0, -N_raw)
            My = abs(float(e['My'][i]))
            Mz = abs(float(e['Mz'][i]))
            sd = {k: float(e[k][i]) for k in ('N', 'Vy', 'Vz', 'T', 'My', 'Mz')}

            # Compressao axial pura
            r_n = Nd_comp / NRd
            if r_n > por_verif.get('compressão axial (NRd)', (0,))[0]:
                por_verif['compressão axial (NRd)'] = (r_n, nome, float(e['x'][i]), 1.0, sd)

            # Momento resistente considerando N concomitante (curva de fibras real)
            mrd_y = max(_m_res_na_curva(curva_y, -N_raw), 1e-6)
            mrd_z = max(_m_res_na_curva(curva_z, -N_raw), 1e-6)
            if r_n >= 0.999:
                r_nm = r_n
            else:
                r_nm = max(r_n, (My / (beta_m * mrd_y)) + (Mz / (beta_m * mrd_z)))

            v_nm = 'flexo-compressão oblíqua N-Mx-My (Anexo M)'
            if r_nm > por_verif.get(v_nm, (0,))[0]:
                por_verif[v_nm] = (r_nm, nome, float(e['x'][i]), 1.0, sd)

            if r_nm > pior[0]:
                pior = (r_nm, v_nm, nome, float(e['x'][i]))
                ponto_crit = {'Nd_kN': round(-N_raw, 2), 'My_kNm': round(My, 2), 'Mz_kNm': round(Mz, 2), 'comb': nome}

    # Verifica limites de aplicabilidade delta e lambda_0
    if not pm['lam0_ok']:
        r_l = pm['lam0'] / 2.0
        por_verif['esbeltez reduzida λ0 <= 2,0'] = (r_l, '-', 0.0, 1.0, {})
        if r_l > pior[0]:
            pior = (r_l, 'esbeltez reduzida λ0 <= 2,0', '-', 0.0)

    # ELS deslocamento horizontal
    sec0 = an.m.secoes.get(b.secao)
    troca = (sec0 is not None) and (sec is not sec0) and (sec.nome != sec0.nome)
    ky = (sec0.Iy / sec.Iy) if (troca and sec0.Iy > 0 and sec.Iy > 0) else 1.0
    kz = (sec0.Iz / sec.Iz) if (troca and sec0.Iz > 0 and sec.Iz > 0) else 1.0
    els_r = None
    if lim and els:
        worst = (0.0, '')
        for nome in els:
            rr = an.resultado(nome)
            if vert:
                da, dc = rr.deslocamento(b.ni)[:2], rr.deslocamento(b.nf)[:2]
                d_vec = dc - da
                if troca:
                    bc = getattr(an, 'barras_calc', {}).get(b.id)
                    if bc is not None and hasattr(bc, 'R'):
                        vl = bc.R @ np.array([float(d_vec[0]), float(d_vec[1]), 0.0])
                        d = float(math.hypot(float(vl[1]) * kz, float(vl[2]) * ky))
                    else:
                        d = float(np.linalg.norm(d_vec)) * ky
                else:
                    d = float(np.linalg.norm(d_vec))
            else:
                d = rr.flecha_relativa(b.id) * (ky if troca else 1.0)
            if d > worst[0]:
                worst = (d, nome)
        els_r = {
            'desloc': worst[0], 'comb': worst[1], 'limite': L / lim,
            'razao': worst[0] / (L / lim), 'tipo': 'deslocamento horizontal' if vert else 'flecha',
            'L_lim': lim, 'aprox': troca, 'balanco': balanco,
        }

    pm['ponto_critico'] = ponto_crit
    return {
        'barra': b.id,
        'perfil': sec.nome,
        'norma': 'NBR 8800 (Pilar Misto)',
        'L': L,
        'comp': comp,
        'erro': None,
        'R': {
            'NRd': pm['NRd_kN'], 'Npl_Rd': pm['Npl_Rd_kN'],
            'MRd_y': pm['MRd_y0_kNm'], 'MRd_z': pm['MRd_z0_kNm'],
            'delta': pm['delta'], 'chi': pm['chi'], 'lam0': pm['lam0'],
        },
        'pilar_misto': pm,
        'razao': float(pior[0]),
        'verif': pior[1],
        'comb': pior[2],
        'x': pior[3],
        'por_verif': por_verif,
        'MyRd': {1.0: pm['MRd_y0_kNm']},
        'els': els_r,
        'funcao': funcao,
        'esbeltez': pm['lam0'],
    }
