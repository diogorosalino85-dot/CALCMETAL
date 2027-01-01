"""
Dimensionamento e detalhamento de concreto armado - ABNT NBR 6118:2023.

Cobertura:
  - Vigas (secoes retangular e T): flexao simples/dupla, armadura minima/maxima, pele (h > 600 mm),
    cisalhamento (Modelo I), decalagem, comprimento de ancoragem, detalhamento automatico de barras
    comerciais (posicoes N1, N2...), estribos em ate 3 regioes, ELS flecha (Branson + fluencia) e
    estimativa de abertura de fissura wk.
  - Pilares (secoes retangular e circular): indice de esbeltez (<= 90), esbeltez limite lambda_1,
    momento minimo de 1a ordem, 2a ordem local (Pilar-Padrao com curvatura aproximada),
    flexo-compressao normal e obliqua por integracao de fibras (parabola-retangulo NBR 6118),
    estribos e grampos, arranques/traspasse.

Unidades internas do CalcMetal: kN, m.
Funcoes puras aceitam mm, MPa, kN, kN.m para clareza e testes analiticos diretos.
"""
from __future__ import annotations
import math
import numpy as np

from ..materiais import (
    ACOS_ARMADURA, BITOLAS_MM, COBRIMENTO_MIN_MM, propriedades_concreto_mpa,
)

DIM_MIN_PILAR_MM = 190.0      # NBR 6118 13.2.3: abaixo disto, gama_n
DIM_ABS_PILAR_MM = 140.0      # abaixo disto o pilar nao e permitido
AREA_MIN_PILAR_CM2 = 360.0
GAMA_C = 1.4
GAMA_S = 1.15
RHO_ACO_KG_M3 = 7850.0

# Taxa minima de armadura de flexao em vigas (NBR 6118:2023 Tabela 17.3, secoes retangulares, CA-50)
_RHO_MIN_TAB = (
    (20.0, 0.00150),
    (25.0, 0.00150),
    (30.0, 0.00150),
    (35.0, 0.00164),
    (40.0, 0.00179),
    (45.0, 0.00194),
    (50.0, 0.00208),
)


def _param_bloco(fck_mpa: float) -> tuple[float, float, float, float]:
    """(alpha_c, lambda_b, eps_c2, eps_cu) e x/d limite para bloco retangular NBR 6118:2023."""
    if fck_mpa <= 50.0:
        return 0.85, 0.80, 0.0020, 0.0035
    alpha_c = 0.85 * (1.0 - (fck_mpa - 50.0) / 200.0)
    lam = 0.80 - (fck_mpa - 50.0) / 400.0
    eps_c2 = 0.0020 + 0.000085 * ((fck_mpa - 50.0) ** 0.53)
    eps_cu = 0.0026 + 0.035 * (((90.0 - fck_mpa) / 100.0) ** 4)
    return alpha_c, lam, eps_c2, eps_cu


def _xi_lim(fck_mpa: float) -> float:
    return 0.45 if fck_mpa <= 50.0 else 0.35


def _rho_min(fck_mpa: float) -> float:
    """Taxa minima de armadura de flexao (retangular, CA-50) - Tabela 17.3 NBR 6118."""
    if fck_mpa <= 20.0:
        return _RHO_MIN_TAB[0][1]
    if fck_mpa >= 50.0:
        return _RHO_MIN_TAB[-1][1]
    for (f0, r0), (f1, r1) in zip(_RHO_MIN_TAB[:-1], _RHO_MIN_TAB[1:]):
        if f0 <= fck_mpa <= f1:
            return r0 + (r1 - r0) * (fck_mpa - f0) / (f1 - f0)
    return 0.00150


def _area_barra_cm2(phi_mm: float) -> float:
    return math.pi * (phi_mm / 10.0) ** 2 / 4.0


def gama_n_pilar(b_mm: float) -> float:
    """Coeficiente adicional dos esforcos de calculo de pilar com menor dimensao abaixo de 19 cm
    (NBR 6118 13.2.3, Tabela 13.1). Abaixo de 14 cm a norma nao permite o pilar: a reta segue e a razao reprova."""
    return 1.0 if b_mm >= DIM_MIN_PILAR_MM - 1e-6 else 1.95 - 0.05 * b_mm / 10.0


def _peso_barra_kg(phi_mm: float, L_m: float) -> float:
    return math.pi * (phi_mm / 1000.0) ** 2 / 4.0 * L_m * RHO_ACO_KG_M3


def _fck_mpa_de_mat(mat) -> float:
    if getattr(mat, 'fck', 0.0) > 0:
        return float(mat.fck) / 1000.0
    nome = str(getattr(mat, 'nome', 'C25')).upper().replace('CONCRETO', '').strip()
    if nome.startswith('C') and nome[1:].isdigit():
        return float(nome[1:])
    return 25.0


def _cobrimento_mm(mat, arm: dict, tipo_elem: str) -> float:
    if arm.get('cobrimento_mm'):
        return float(arm['cobrimento_mm'])
    caa = str(arm.get('caa') or getattr(mat, 'caa', 'II') or 'II').upper()
    cob_tab = COBRIMENTO_MIN_MM.get(caa, COBRIMENTO_MIN_MM['II']).get(tipo_elem, 30)
    cob_mat = float(getattr(mat, 'cobrimento', 0.030) or 0.030) * 1000.0
    return max(cob_tab, cob_mat) if arm.get('caa') else (cob_mat if cob_mat >= 15 else cob_tab)


def _wk_limite_mm(caa: str) -> float:
    return {'I': 0.4, 'II': 0.3, 'III': 0.3, 'IV': 0.2}.get(str(caa).upper(), 0.3)


# =====================================================================================
# Flexao simples / dupla (secao retangular e secao T) - NBR 6118:2023 §17.2.2
# =====================================================================================
def flexao_simples_retangular(M_kNm: float, b_mm: float, h_mm: float, d_mm: float,
                              fck_mpa: float, fyk_mpa: float = 500.0,
                              d_linha_mm: float = 40.0, b_comprimida_mm: float | None = None) -> dict:
    """Dimensiona armadura longitudinal (As e A's em cm2) para momento M_kNm >= 0.
    Retorna dict com As_cm2, As_linha_cm2, x_mm, xi, dupla, As_min_cm2, As_max_cm2, MRd_lim_kNm.
    """
    M_kNm = abs(float(M_kNm))
    b = float(b_comprimida_mm if b_comprimida_mm is not None else b_mm)
    bw = float(b_mm)
    h = float(h_mm)
    d = max(float(d_mm), 30.0)
    dl = min(float(d_linha_mm), 0.4 * d)
    fck = float(fck_mpa)
    fcd = fck / GAMA_C / 10.0                  # kN/cm2
    fyd = fyk_mpa / GAMA_S / 10.0              # kN/cm2
    Es = 21000.0                               # kN/cm2
    alpha_c, lam, _, eps_cu = _param_bloco(fck)
    xi_lim = _xi_lim(fck)

    b_cm, bw_cm, h_cm, d_cm, dl_cm = b / 10.0, bw / 10.0, h / 10.0, d / 10.0, dl / 10.0
    Md = M_kNm * 100.0                         # kN.cm
    Ac_cm2 = bw_cm * h_cm
    As_min = _rho_min(fck) * Ac_cm2
    As_max = 0.04 * Ac_cm2

    # Momento limite com xi = xi_lim (armadura simples)
    x_lim_cm = xi_lim * d_cm
    MRd_lim = alpha_c * fcd * b_cm * (lam * x_lim_cm) * (d_cm - 0.5 * lam * x_lim_cm)

    if Md < 1e-9:
        return {
            'As_cm2': As_min, 'As_calc_cm2': 0.0, 'As_linha_cm2': 0.0,
            'x_mm': 0.0, 'xi': 0.0, 'dupla': False,
            'As_min_cm2': As_min, 'As_max_cm2': As_max,
            'MRd_lim_kNm': MRd_lim / 100.0,
        }

    if Md <= MRd_lim:
        kmd = Md / (b_cm * d_cm ** 2 * alpha_c * fcd)
        disc = max(0.0, 1.0 - 2.0 * kmd)
        kx = (1.0 - math.sqrt(disc)) / lam
        x_cm = kx * d_cm
        z_cm = d_cm - 0.5 * lam * x_cm
        As_calc = Md / (z_cm * fyd)
        As_linha = 0.0
        dupla = False
    else:
        # Armadura dupla (NBR 6118:2023): parcela 1 com x = xi_lim * d, parcela 2 binário As2/A's
        x_cm = x_lim_cm
        kx = xi_lim
        z1_cm = d_cm - 0.5 * lam * x_cm
        As1 = MRd_lim / (z1_cm * fyd)
        M2 = Md - MRd_lim
        eps_sl = eps_cu * (x_cm - dl_cm) / x_cm
        fsd_l = min(fyd, max(0.0, Es * eps_sl))
        if fsd_l < 1e-6:
            fsd_l = fyd
        As_linha = M2 / (fsd_l * (d_cm - dl_cm))
        As2 = M2 / (fyd * (d_cm - dl_cm))
        As_calc = As1 + As2
        dupla = True

    return {
        'As_cm2': max(As_calc, As_min),
        'As_calc_cm2': As_calc,
        'As_linha_cm2': As_linha,
        'x_mm': x_cm * 10.0,
        'xi': kx,
        'dupla': dupla,
        'As_min_cm2': As_min,
        'As_max_cm2': As_max,
        'MRd_lim_kNm': MRd_lim / 100.0,
    }


def flexao_simples_t(M_kNm: float, bf_mm: float, hf_mm: float, bw_mm: float, h_mm: float,
                     d_mm: float, fck_mpa: float, fyk_mpa: float = 500.0, d_linha_mm: float = 40.0) -> dict:
    """Flexao positiva em secao T (mesa comprimida)."""
    M_kNm = abs(float(M_kNm))
    alpha_c, lam, _, _ = _param_bloco(fck_mpa)
    fcd = fck_mpa / GAMA_C / 10.0
    fyd = fyk_mpa / GAMA_S / 10.0
    bf_cm, hf_cm, bw_cm, d_cm = bf_mm / 10.0, hf_mm / 10.0, bw_mm / 10.0, d_mm / 10.0
    # Verifica se linha neutra comprimida cabe na mesa: a = lam * x <= hf
    M_mesa_kNm = (alpha_c * fcd * bf_cm * hf_cm * (d_cm - 0.5 * hf_cm)) / 100.0
    if M_kNm <= M_mesa_kNm:
        res = flexao_simples_retangular(M_kNm, bw_mm, h_mm, d_mm, fck_mpa, fyk_mpa, d_linha_mm, b_comprimida_mm=bf_mm)
        res['secao_T_mesa'] = True
        return res
    # Parte absorvida pelas abas da mesa
    Md = M_kNm * 100.0
    M_abas = alpha_c * fcd * (bf_cm - bw_cm) * hf_cm * (d_cm - 0.5 * hf_cm)
    As_abas = M_abas / (fyd * (d_cm - 0.5 * hf_cm))
    M_alma_kNm = max(0.0, (Md - M_abas) / 100.0)
    res_w = flexao_simples_retangular(M_alma_kNm, bw_mm, h_mm, d_mm, fck_mpa, fyk_mpa, d_linha_mm)
    As_calc = As_abas + res_w['As_calc_cm2']
    As_min = res_w['As_min_cm2']
    return {
        'As_cm2': max(As_calc, As_min),
        'As_calc_cm2': As_calc,
        'As_linha_cm2': res_w['As_linha_cm2'],
        'x_mm': res_w['x_mm'],
        'xi': res_w['xi'],
        'dupla': res_w['dupla'],
        'As_min_cm2': As_min,
        'As_max_cm2': res_w['As_max_cm2'],
        'MRd_lim_kNm': (M_abas / 100.0) + res_w['MRd_lim_kNm'],
        'secao_T_mesa': False,
    }


def cisalhamento_modelo_i(V_kN: float, bw_mm: float, d_mm: float, fck_mpa: float,
                          fyk_est_mpa: float = 500.0) -> dict:
    """Cisalhamento em vigas - NBR 6118:2023 Modelo I (§17.4.2)."""
    V = abs(float(V_kN))
    prop = propriedades_concreto_mpa(fck_mpa)
    fcd = fck_mpa / GAMA_C / 10.0                  # kN/cm2
    fctd = prop['fctk_inf'] / GAMA_C / 10.0        # kN/cm2
    fywd = min(fyk_est_mpa / GAMA_S, 435.0) / 10.0 # kN/cm2 (limite 435 MPa)
    bw_cm, d_cm = bw_mm / 10.0, max(d_mm, 30.0) / 10.0
    av2 = 1.0 - fck_mpa / 250.0
    VRd2 = 0.27 * av2 * fcd * bw_cm * d_cm         # kN
    Vc0 = 0.6 * fctd * bw_cm * d_cm                # kN
    rho_sw_min = 0.2 * prop['fctm'] / fyk_est_mpa
    Asw_s_min_cm2_m = rho_sw_min * bw_cm * 100.0   # cm2/m
    Vsw = max(0.0, V - Vc0)
    Asw_s_calc_cm2_m = (Vsw / (0.9 * d_cm * fywd)) * 100.0 if d_cm > 0 else 0.0
    Asw_s_cm2_m = max(Asw_s_calc_cm2_m, Asw_s_min_cm2_m)
    razao_biela = V / VRd2 if VRd2 > 0 else math.inf
    if V <= 0.67 * VRd2:
        s_max_mm = min(0.6 * d_mm, 300.0)
    else:
        s_max_mm = min(0.3 * d_mm, 200.0)
    return {
        'VRd2_kN': VRd2,
        'Vc0_kN': Vc0,
        'Vsw_kN': Vsw,
        'razao_biela': razao_biela,
        'Asw_s_calc_cm2_m': Asw_s_calc_cm2_m,
        'Asw_s_min_cm2_m': Asw_s_min_cm2_m,
        'Asw_s_cm2_m': Asw_s_cm2_m,
        's_max_mm': max(70.0, s_max_mm),
    }


def comprimento_ancoragem_mm(phi_mm: float, fck_mpa: float, fyk_mpa: float = 500.0,
                             boa_aderencia: bool = True, gancho: bool = True,
                             ratio_calc_ef: float = 1.0) -> dict:
    """Comprimento de ancoragem basico lb e necessario lb,nec (NBR 6118:2023 §9.3/9.4)."""
    prop = propriedades_concreto_mpa(fck_mpa)
    fctd = prop['fctk_inf'] / GAMA_C               # MPa
    fyd = fyk_mpa / GAMA_S                         # MPa
    eta1 = 2.25                                    # barra nervurada CA-50
    eta2 = 1.0 if boa_aderencia else 0.7
    eta3 = 1.0 if phi_mm <= 32.0 else (132.0 - phi_mm) / 100.0
    fbd = eta1 * eta2 * eta3 * fctd                # MPa
    lb = max((phi_mm / 4.0) * (fyd / max(fbd, 0.1)), 25.0 * phi_mm)
    lb_min = max(0.3 * lb, 10.0 * phi_mm, 100.0)
    alpha1 = 0.7 if gancho else 1.0
    lb_nec = max(alpha1 * lb * min(1.0, max(0.3, ratio_calc_ef)), lb_min)
    return {'lb_mm': lb, 'lb_nec_mm': lb_nec, 'lb_min_mm': lb_min, 'fbd_MPa': fbd}


# =====================================================================================
# Selecao comercial e detalhamento automatico de barras em vigas
# =====================================================================================
def _capacidade_camada(bw_mm: float, cob_mm: float, phi_est_mm: float, phi_mm: float) -> int:
    """Numero maximo de barras em 1 camada respeitando ah >= max(20, phi, 23 mm para brita 1)."""
    b_util = bw_mm - 2.0 * (cob_mm + phi_est_mm)
    ah_min = max(20.0, phi_mm, 23.0)
    if b_util < phi_mm:
        return 1
    return max(1, int((b_util + ah_min) // (phi_mm + ah_min)))


def _escolher_barras_viga(As_cm2: float, bw_mm: float, cob_mm: float, phi_est_mm: float,
                          phi_fixo: float | None = None, n_fixo: int | None = None) -> dict:
    """Escolhe quantidade e bitola comercial (minimo 2 barras para construtividade)."""
    if phi_fixo and n_fixo:
        phi = float(phi_fixo)
        n = max(2, int(n_fixo))
        cap = _capacidade_camada(bw_mm, cob_mm, phi_est_mm, phi)
        return {'n': n, 'phi_mm': phi, 'As_ef_cm2': n * _area_barra_cm2(phi), 'camadas': math.ceil(n / cap),
                'por_camada': cap}

    candidatos_phi = [float(phi_fixo)] if phi_fixo else [8.0, 10.0, 12.5, 16.0, 20.0, 25.0]
    melhor = None
    for phi in candidatos_phi:
        a1 = _area_barra_cm2(phi)
        n = max(2, int(n_fixo) if n_fixo else math.ceil(As_cm2 / a1 - 1e-6))
        cap = _capacidade_camada(bw_mm, cob_mm, phi_est_mm, phi)
        cam = math.ceil(n / cap)
        if cam > 3 and not (phi_fixo or n_fixo):
            continue
        As_ef = n * a1
        # Penaliza ligeiramente excesso de area e excesso de camadas; prefere bitolas 10-20 mm
        score = (As_ef - As_cm2) * 1.5 + (cam - 1) * 0.6 + (0.4 if phi == 8.0 and As_cm2 > 2.0 else 0.0)
        if melhor is None or score < melhor[0]:
            melhor = (score, {'n': n, 'phi_mm': phi, 'As_ef_cm2': As_ef, 'camadas': cam, 'por_camada': cap})
    if melhor is not None:
        return melhor[1]
    phi = 25.0
    n = max(2, math.ceil(As_cm2 / _area_barra_cm2(phi) - 1e-6))
    cap = _capacidade_camada(bw_mm, cob_mm, phi_est_mm, phi)
    return {'n': n, 'phi_mm': phi, 'As_ef_cm2': n * _area_barra_cm2(phi), 'camadas': math.ceil(n / cap),
            'por_camada': cap}


def _escolher_estribo(Asw_s_cm2_m: float, s_max_mm: float,
                      phi_fixo: float | None = None, s_fixo: float | None = None) -> dict:
    """Seleciona bitola (5.0, 6.3, 8.0, 10.0) e espacamento multiplo de 10 mm (2 ramos)."""
    ramos = 2
    if phi_fixo and s_fixo:
        phi = float(phi_fixo)
        s = max(50.0, float(s_fixo))
        asw_ef = ramos * _area_barra_cm2(phi) * (1000.0 / s)
        return {'phi_mm': phi, 'esp_mm': s, 'ramos': ramos, 'Asw_s_ef_cm2_m': asw_ef}

    phis = [float(phi_fixo)] if phi_fixo else [5.0, 6.3, 8.0, 10.0]
    for phi in phis:
        area_2r = ramos * _area_barra_cm2(phi)  # cm2
        if Asw_s_cm2_m <= 1e-6:
            s_req = s_max_mm
        else:
            s_req = min(s_max_mm, area_2r / Asw_s_cm2_m * 1000.0)
        if s_fixo:
            s = float(s_fixo)
        else:
            s = math.floor(s_req / 10.0) * 10.0
        if s >= 100.0 or phi == phis[-1] or s_fixo:
            s = max(60.0, min(s, 300.0) if not s_fixo else s)
            asw_ef = area_2r * (1000.0 / s)
            return {'phi_mm': phi, 'esp_mm': s, 'ramos': ramos, 'Asw_s_ef_cm2_m': asw_ef}
    return {'phi_mm': 8.0, 'esp_mm': 100.0, 'ramos': ramos, 'Asw_s_ef_cm2_m': ramos * _area_barra_cm2(8.0) * 10.0}


def _inercia_estadio_ii_m4(bw_m: float, d_m: float, As_m2: float, Es_kPa: float, Ecs_kPa: float) -> float:
    """Inercia fissurada no Estadio II (secao retangular simples)."""
    if As_m2 <= 0 or Ecs_kPa <= 0:
        return bw_m * (d_m / 0.9) ** 3 / 12.0
    alpha_e = Es_kPa / Ecs_kPa
    a = bw_m / 2.0
    b = alpha_e * As_m2
    c = -alpha_e * As_m2 * d_m
    disc = max(0.0, b * b - 4.0 * a * c)
    x = (-b + math.sqrt(disc)) / (2.0 * a)
    return bw_m * x ** 3 / 3.0 + alpha_e * As_m2 * (d_m - x) ** 2


def dimensionar_viga(L_m: float, b_mm: float, h_mm: float, fck_mpa: float,
                     M_pos_kNm: float, M_neg_esq_kNm: float, M_neg_dir_kNm: float,
                     V_esq_kN: float, V_meio_kN: float, V_dir_kN: float,
                     cob_mm: float = 30.0, caa: str = 'II',
                     bf_mm: float | None = None, hf_mm: float | None = None,
                     arm_override: dict | None = None,
                     flecha_elastica_m: float = 0.0, Ma_els_kNm: float = 0.0,
                     T_kNm: float = 0.0, N_kN: float = 0.0,
                     limite_flecha: float = 250.0, barra_id: int = 1) -> dict:
    """Dimensionamento completo e detalhamento de viga segundo ABNT NBR 6118:2023."""
    arm = dict(arm_override or {})
    if arm.get('cobrimento_mm'):
        cob_mm = float(arm['cobrimento_mm'])
    if arm.get('caa'):
        caa = str(arm['caa']).upper()
    fyk = 500.0
    fyk_est = 500.0
    prop = propriedades_concreto_mpa(fck_mpa)
    Ecs_kPa = prop['Ecs'] * 1000.0
    Es_kPa = ACOS_ARMADURA['CA-50']['Es'] * 1e6

    phi_est_guess = float(arm.get('bitola_est') or 6.3)
    phi_long_guess = float(arm.get('bitola_pos') or 12.5)
    d_mm = max(h_mm - cob_mm - phi_est_guess - phi_long_guess / 2.0, 0.55 * h_mm)
    d_linha_mm = min(cob_mm + phi_est_guess + 6.0, 0.25 * h_mm)

    # Flexao positiva (no vao)
    if bf_mm and hf_mm and bf_mm > b_mm:
        fl_pos = flexao_simples_t(M_pos_kNm, bf_mm, hf_mm, b_mm, h_mm, d_mm, fck_mpa, fyk, d_linha_mm)
    else:
        fl_pos = flexao_simples_retangular(M_pos_kNm, b_mm, h_mm, d_mm, fck_mpa, fyk, d_linha_mm)
    # Flexao negativa (nos apoios) - mesa sempre tracionada (retangular bw)
    M_neg_kNm = max(abs(M_neg_esq_kNm), abs(M_neg_dir_kNm))
    fl_neg = flexao_simples_retangular(M_neg_kNm, b_mm, h_mm, d_mm, fck_mpa, fyk, d_linha_mm)

    # Cisalhamento por regiao (esquerdo, central, direito)
    V_max = max(abs(V_esq_kN), abs(V_meio_kN), abs(V_dir_kN))
    cis_esq = cisalhamento_modelo_i(V_esq_kN, b_mm, d_mm, fck_mpa, fyk_est)
    cis_meio = cisalhamento_modelo_i(V_meio_kN, b_mm, d_mm, fck_mpa, fyk_est)
    cis_dir = cisalhamento_modelo_i(V_dir_kN, b_mm, d_mm, fck_mpa, fyk_est)
    cis_max = cisalhamento_modelo_i(V_max, b_mm, d_mm, fck_mpa, fyk_est)

    # Selecao comercial das barras longitudinais
    pos_sel = _escolher_barras_viga(fl_pos['As_cm2'], b_mm, cob_mm, phi_est_guess,
                                    arm.get('bitola_pos'), arm.get('n_pos'))
    # Refina d com bitola selecionada e verifica razao de flexao
    if M_neg_kNm > 1e-3 or fl_pos['As_linha_cm2'] > 0:
        As_neg_req = max(fl_neg['As_cm2'], fl_pos['As_linha_cm2'])
        neg_sel = _escolher_barras_viga(As_neg_req, b_mm, cob_mm, phi_est_guess,
                                        arm.get('bitola_neg'), arm.get('n_neg'))
    else:
        # Porta-estribos
        neg_sel = {'n': 2, 'phi_mm': float(arm.get('bitola_neg') or 8.0),
                   'As_ef_cm2': 2 * _area_barra_cm2(float(arm.get('bitola_neg') or 8.0)),
                   'camadas': 1, 'por_camada': 2, 'porta_estribo': True}

    # Selecao dos estribos (3 regioes se houver variacao relevante)
    est_esq = _escolher_estribo(cis_esq['Asw_s_cm2_m'], cis_esq['s_max_mm'],
                                arm.get('bitola_est'), arm.get('esp_est_mm'))
    est_meio = _escolher_estribo(cis_meio['Asw_s_cm2_m'], cis_meio['s_max_mm'],
                                 arm.get('bitola_est'), arm.get('esp_est_mm'))
    est_dir = _escolher_estribo(cis_dir['Asw_s_cm2_m'], cis_dir['s_max_mm'],
                                arm.get('bitola_est'), arm.get('esp_est_mm'))
    # Padroniza bitola do estribo para a maior das 3 regioes
    phi_est = max(est_esq['phi_mm'], est_meio['phi_mm'], est_dir['phi_mm'])
    est_esq = _escolher_estribo(cis_esq['Asw_s_cm2_m'], cis_esq['s_max_mm'], phi_est, arm.get('esp_est_mm'))
    est_meio = _escolher_estribo(cis_meio['Asw_s_cm2_m'], cis_meio['s_max_mm'], phi_est, arm.get('esp_est_mm'))
    est_dir = _escolher_estribo(cis_dir['Asw_s_cm2_m'], cis_dir['s_max_mm'], phi_est, arm.get('esp_est_mm'))

    # Armadura de pele (h > 600 mm, §17.3.5.2.3)
    As_pele_face = 0.0
    pele_sel = None
    if h_mm > 600.0:
        As_pele_face = 0.0010 * (b_mm / 10.0) * (h_mm / 10.0)   # cm2 por face
        n_pele = max(2, math.ceil(As_pele_face / _area_barra_cm2(8.0)))
        pele_sel = {'n_por_face': n_pele, 'phi_mm': 8.0, 'As_ef_face_cm2': n_pele * _area_barra_cm2(8.0)}

    # Ancoragem e decalagem (al = d para Modelo I)
    al_mm = d_mm
    anc_pos = comprimento_ancoragem_mm(pos_sel['phi_mm'], fck_mpa, fyk, boa_aderencia=True, gancho=True,
                                       ratio_calc_ef=fl_pos['As_calc_cm2'] / max(pos_sel['As_ef_cm2'], 0.01))
    anc_neg = comprimento_ancoragem_mm(neg_sel['phi_mm'], fck_mpa, fyk, boa_aderencia=False, gancho=True,
                                       ratio_calc_ef=fl_neg['As_calc_cm2'] / max(neg_sel['As_ef_cm2'], 0.01))

    # Posicoes de detalhamento (N1, N2...) para prancha e quadro de aco
    L_mm = L_m * 1000.0
    gancho_mm = max(10.0 * pos_sel['phi_mm'], 120.0)
    comp_pos_mm = round(L_mm - 2.0 * cob_mm + 2.0 * gancho_mm)
    gancho_neg_mm = max(10.0 * neg_sel['phi_mm'], 120.0)
    comp_neg_mm = round(L_mm - 2.0 * cob_mm + 2.0 * gancho_neg_mm)

    b_est_mm = max(40.0, b_mm - 2.0 * cob_mm - phi_est)
    h_est_mm = max(60.0, h_mm - 2.0 * cob_mm - phi_est)
    gancho_est_mm = max(5.0 * phi_est, 50.0)
    comp_est_mm = round(2.0 * (b_est_mm + h_est_mm) + 2.0 * gancho_est_mm)

    # Quantidade de estribos nas 3 faixas (L/4, L/2, L/4)
    L_faixa = max(0.0, L_mm - 2.0 * cob_mm)
    L_esq = L_faixa * 0.25
    L_meio = L_faixa * 0.50
    L_dir = L_faixa * 0.25
    n_est_esq = max(1, math.ceil(L_esq / est_esq['esp_mm']))
    n_est_meio = max(1, math.ceil(L_meio / est_meio['esp_mm']))
    n_est_dir = max(1, math.ceil(L_dir / est_dir['esp_mm']))
    n_est_total = n_est_esq + n_est_meio + n_est_dir

    posicoes = [
        {
            'pos': 'N1', 'elem': f'V{barra_id}', 'tipo': 'gancho_90',
            'descricao': 'Longitudinal positiva (inf.)', 'aco': 'CA-50',
            'bitola_mm': pos_sel['phi_mm'], 'qtd': pos_sel['n'],
            'comp_unit_mm': comp_pos_mm,
            'peso_kg': round(_peso_barra_kg(pos_sel['phi_mm'], comp_pos_mm / 1000.0) * pos_sel['n'], 2),
            'trechos_mm': [round(gancho_mm), round(L_mm - 2.0 * cob_mm), round(gancho_mm)],
        },
        {
            'pos': 'N2', 'elem': f'V{barra_id}', 'tipo': 'gancho_90',
            'descricao': 'Porta-estribo' if neg_sel.get('porta_estribo') else 'Longitudinal negativa (sup.)',
            'aco': 'CA-50', 'bitola_mm': neg_sel['phi_mm'], 'qtd': neg_sel['n'],
            'comp_unit_mm': comp_neg_mm,
            'peso_kg': round(_peso_barra_kg(neg_sel['phi_mm'], comp_neg_mm / 1000.0) * neg_sel['n'], 2),
            'trechos_mm': [round(gancho_neg_mm), round(L_mm - 2.0 * cob_mm), round(gancho_neg_mm)],
        },
        {
            'pos': 'N3', 'elem': f'V{barra_id}', 'tipo': 'estribo',
            'descricao': f'Estribo 2 ramos ({b_est_mm:.0f}x{h_est_mm:.0f} mm)',
            'aco': 'CA-50' if phi_est >= 6.3 else 'CA-60',
            'bitola_mm': phi_est, 'qtd': n_est_total,
            'comp_unit_mm': comp_est_mm,
            'peso_kg': round(_peso_barra_kg(phi_est, comp_est_mm / 1000.0) * n_est_total, 2),
            'b_est_mm': round(b_est_mm), 'h_est_mm': round(h_est_mm),
            'gancho_mm': round(gancho_est_mm),
        },
    ]
    if pele_sel:
        comp_pele = round(L_mm - 2.0 * cob_mm)
        qtd_pele = pele_sel['n_por_face'] * 2
        posicoes.append({
            'pos': 'N4', 'elem': f'V{barra_id}', 'tipo': 'reta',
            'descricao': 'Armadura de pele (2 faces)', 'aco': 'CA-50',
            'bitola_mm': pele_sel['phi_mm'], 'qtd': qtd_pele,
            'comp_unit_mm': comp_pele,
            'peso_kg': round(_peso_barra_kg(pele_sel['phi_mm'], comp_pele / 1000.0) * qtd_pele, 2),
        })

    # Razoes ELU
    razao_flex_pos = fl_pos['As_cm2'] / max(pos_sel['As_ef_cm2'], 0.01) if M_pos_kNm > 1e-3 else 0.0
    razao_flex_neg = fl_neg['As_cm2'] / max(neg_sel['As_ef_cm2'], 0.01) if M_neg_kNm > 1e-3 else 0.0
    razao_biela = cis_max['razao_biela']
    razao_est = max(
        cis_esq['Asw_s_cm2_m'] / max(est_esq['Asw_s_ef_cm2_m'], 0.01),
        cis_meio['Asw_s_cm2_m'] / max(est_meio['Asw_s_ef_cm2_m'], 0.01),
        cis_dir['Asw_s_cm2_m'] / max(est_dir['Asw_s_ef_cm2_m'], 0.01),
    )
    As_tot = pos_sel['As_ef_cm2'] + neg_sel['As_ef_cm2']
    razao_taxa_max = As_tot / max(fl_pos['As_max_cm2'], 0.01)

    # ELS: Branson (inercia equivalente) + fluencia diferida + estimativa wk
    bw_m, h_m, d_m = b_mm / 1000.0, h_mm / 1000.0, d_mm / 1000.0
    Ic = bw_m * h_m ** 3 / 12.0
    if bf_mm and hf_mm and bf_mm > b_mm:
        bf_m, hf_m = bf_mm / 1000.0, hf_mm / 1000.0
        hw_m = h_m - hf_m
        Af, Aw = bf_m * hf_m, bw_m * hw_m
        z_cg = (Af * (hw_m + hf_m / 2.0) + Aw * (hw_m / 2.0)) / (Af + Aw)
        Ic = (bf_m * hf_m ** 3 / 12.0 + Af * (hw_m + hf_m / 2.0 - z_cg) ** 2) + (bw_m * hw_m ** 3 / 12.0 + Aw * (hw_m / 2.0 - z_cg) ** 2)
        yt = z_cg
        alpha_mr = 1.2
    else:
        yt = h_m / 2.0
        alpha_mr = 1.5
    Mr_kNm = alpha_mr * (prop['fctm'] * 1000.0) * Ic / max(yt, 1e-4)
    I_ii = _inercia_estadio_ii_m4(bw_m, d_m, pos_sel['As_ef_cm2'] * 1e-4, Es_kPa, Ecs_kPa)
    Ma = max(abs(Ma_els_kNm), 0.7 * M_pos_kNm)
    if Ma <= Mr_kNm or Ma < 1e-6:
        I_eq = Ic
        fissurada = False
    else:
        r3 = (Mr_kNm / Ma) ** 3
        I_eq = min(Ic, r3 * Ic + (1.0 - r3) * I_ii)
        fissurada = True
    rho_l = (neg_sel['As_ef_cm2'] * 1e-4) / max(bw_m * d_m, 1e-6)
    alpha_f = 1.32 / (1.0 + 50.0 * rho_l)          # fluencia longa duracao (NBR 6118 §17.3.2.1.2)
    f_imediata = abs(flecha_elastica_m) * (Ic / max(I_eq, 1e-9))
    f_total = f_imediata * (1.0 + alpha_f)
    lim_m = L_m / limite_flecha if limite_flecha > 0 else 1e9
    razao_flecha = f_total / lim_m if limite_flecha > 0 else 0.0

    # Estimativa de abertura de fissura wk (NBR 6118 §17.3.3.2)
    wk_mm = 0.0
    if fissurada and Ma > 1e-6:
        sigma_si = min(400.0, (Ma * 100.0) / max(0.85 * (d_mm / 10.0) * pos_sel['As_ef_cm2'], 0.01) * 10.0)  # MPa
        Es_mpa = ACOS_ARMADURA['CA-50']['Es'] * 1000.0
        eta1 = 2.25
        phi_i = pos_sel['phi_mm']
        A_cr = (b_mm * min(2.0 * (h_mm - d_mm), 0.5 * h_mm)) / max(pos_sel['n'], 1)
        rho_ri = (math.pi * phi_i ** 2 / 4.0) / max(A_cr, 1.0)
        wk1 = (phi_i / (12.5 * eta1)) * (sigma_si / Es_mpa) * (3.0 * sigma_si / max(prop['fctm'], 0.5))
        wk2 = (phi_i / (12.5 * eta1)) * (sigma_si / Es_mpa) * (4.0 / max(rho_ri, 0.005) + 45.0)
        wk_mm = min(wk1, wk2)
    wk_lim = _wk_limite_mm(caa)

    # Volume e avisos
    if bf_mm and hf_mm and bf_mm > b_mm:
        area_m2 = (bf_mm * hf_mm + b_mm * (h_mm - hf_mm)) * 1e-6
    else:
        area_m2 = (b_mm * h_mm) * 1e-6
    vol_m3 = area_m2 * L_m
    peso_aco_kg = sum(p['peso_kg'] for p in posicoes)

    avisos = []
    if fl_pos['dupla']:
        avisos.append('Flexao positiva com armadura dupla (x/d > limite).')
    if fl_neg['dupla']:
        avisos.append('Flexao negativa com armadura dupla (x/d > limite).')
    if razao_biela > 1.0:
        avisos.append('Esmagamento da biela comprimida (VSd > VRd2): aumente b, h ou fck.')
    if abs(T_kNm) > 0.05 * max(M_pos_kNm, 1.0):
        avisos.append(f'Torcao TSd = {abs(T_kNm):.2f} kN.m detectada: verificar armadura de torcao separadamente.')
    if abs(N_kN) > 0.10 * (fck_mpa / GAMA_C * 1000.0) * area_m2:
        avisos.append(f'Esforco normal relevante (NSd = {N_kN:.1f} kN): considerar verificacao como pilar/viga-pilar.')
    if wk_mm > wk_lim:
        avisos.append(f'Abertura estimada de fissura wk = {wk_mm:.2f} mm > limite {wk_lim:.2f} mm (CAA {caa}).')

    return {
        'tipo_elem': 'viga',
        'barra': barra_id,
        'b_mm': b_mm, 'h_mm': h_mm, 'd_mm': round(d_mm, 1),
        'bf_mm': bf_mm, 'hf_mm': hf_mm,
        'L_m': L_m, 'fck_mpa': fck_mpa, 'caa': caa, 'cobrimento_mm': cob_mm,
        'M_pos_kNm': M_pos_kNm, 'M_neg_esq_kNm': M_neg_esq_kNm, 'M_neg_dir_kNm': M_neg_dir_kNm,
        'V_esq_kN': V_esq_kN, 'V_meio_kN': V_meio_kN, 'V_dir_kN': V_dir_kN, 'T_kNm': T_kNm,
        'flexao_pos': fl_pos, 'flexao_neg': fl_neg, 'cisalhamento': cis_max,
        'long_pos': pos_sel, 'long_neg': neg_sel,
        'estribos': {
            'phi_mm': phi_est,
            'esq': {**est_esq, 'n': n_est_esq, 'L_mm': round(L_esq)},
            'meio': {**est_meio, 'n': n_est_meio, 'L_mm': round(L_meio)},
            'dir': {**est_dir, 'n': n_est_dir, 'L_mm': round(L_dir)},
            'n_total': n_est_total,
        },
        'pele': pele_sel,
        'ancoragem_mm': {'pos': round(anc_pos['lb_nec_mm']), 'neg': round(anc_neg['lb_nec_mm']), 'al_mm': round(al_mm)},
        'posicoes': posicoes,
        'volume_concreto_m3': vol_m3,
        'peso_aco_kg': peso_aco_kg,
        'els_concreto': {
            'Mr_kNm': Mr_kNm, 'I_c_m4': Ic, 'I_ii_m4': I_ii, 'I_eq_m4': I_eq,
            'fissurada': fissurada, 'alpha_f': alpha_f,
            'flecha_imediata_m': f_imediata, 'flecha_total_m': f_total,
            'limite_m': lim_m, 'L_lim': limite_flecha, 'razao': razao_flecha,
            'wk_mm': wk_mm, 'wk_lim_mm': wk_lim,
        },
        'razoes': {
            'flexao positiva (As)': razao_flex_pos,
            'flexao negativa (As)': razao_flex_neg,
            'biela comprimida (VSd/VRd2)': razao_biela,
            'estribos (Asw/s)': razao_est,
            'taxa max. armadura (<= 4% Ac)': razao_taxa_max,
        },
        'avisos': avisos,
    }


# =====================================================================================
# Flexo-compressao normal e obliqua em pilares (fibras exatas) - NBR 6118:2023 §15.8 / §17.2
# =====================================================================================
def _sigma_concreto_mpa(eps: np.ndarray, fck_mpa: float) -> np.ndarray:
    """Diagrama parabola-retangulo NBR 6118:2023 (compressao > 0, tracao = 0)."""
    alpha_c, _, eps_c2, eps_cu = _param_bloco(fck_mpa)
    fcd = fck_mpa / GAMA_C
    n_exp = 2.0 if fck_mpa <= 50.0 else (1.4 + 23.4 * (((90.0 - fck_mpa) / 100.0) ** 4))
    sig = np.zeros_like(eps, dtype=float)
    parab = (eps > 0.0) & (eps < eps_c2)
    plat = (eps >= eps_c2)
    if np.any(parab):
        sig[parab] = alpha_c * fcd * (1.0 - (1.0 - eps[parab] / eps_c2) ** n_exp)
    if np.any(plat):
        sig[plat] = alpha_c * fcd
    return sig


def _sigma_aco_mpa(eps: np.ndarray, fyk_mpa: float = 500.0) -> np.ndarray:
    """Diagrama elastoplastico perfeito do aco de armadura (compressao > 0)."""
    fyd = fyk_mpa / GAMA_S
    Es = ACOS_ARMADURA['CA-50']['Es'] * 1000.0  # MPa
    return np.clip(Es * eps, -fyd, fyd)


def _gerar_fibras_concreto(tipo: str, b_mm: float, h_mm: float, d_mm: float, n_grid: int = 16):
    """Retorna (y_mm, z_mm, A_mm2) das fibras de concreto centradas no centroide."""
    if tipo == 'CCirc':
        r_ext = d_mm / 2.0
        nr, nt = 8, 24
        dr = r_ext / nr
        dt = 2.0 * math.pi / nt
        rs = (np.arange(nr) + 0.5) * dr
        ts = (np.arange(nt) + 0.5) * dt
        R, T = np.meshgrid(rs, ts, indexing='ij')
        return (R * np.cos(T)).ravel(), (R * np.sin(T)).ravel(), (R * dr * dt).ravel()
    dy = b_mm / n_grid
    dz = h_mm / n_grid
    ys = -b_mm / 2.0 + (np.arange(n_grid) + 0.5) * dy
    zs = -h_mm / 2.0 + (np.arange(n_grid) + 0.5) * dz
    Y, Z = np.meshgrid(ys, zs, indexing='ij')
    return Y.ravel(), Z.ravel(), np.full(Y.size, dy * dz)


def _posicoes_barras_pilar(tipo: str, b_mm: float, h_mm: float, d_mm: float,
                           cob_mm: float, phi_est_mm: float, phi_l_mm: float,
                           n_barras: int) -> list[tuple[float, float]]:
    """Distribuicao simetrica das barras longitudinais no perimetro do pilar (mm)."""
    offset = cob_mm + phi_est_mm + phi_l_mm / 2.0
    if tipo == 'CCirc':
        r = max(10.0, d_mm / 2.0 - offset)
        return [(r * math.cos(2 * math.pi * k / n_barras), r * math.sin(2 * math.pi * k / n_barras))
                for k in range(n_barras)]
    y0 = max(10.0, b_mm / 2.0 - offset)
    z0 = max(10.0, h_mm / 2.0 - offset)
    pts = [(-y0, -z0), (y0, -z0), (y0, z0), (-y0, z0)]
    rest = max(0, n_barras - 4)
    if rest <= 0:
        return pts
    # Distribui os pares extras prioritariamente nas faces maiores (mais eficientes a flexao)
    n_z = rest // 2 if h_mm >= b_mm else 0
    n_y = (rest - n_z * 2) // 2
    if h_mm < b_mm:
        n_y = rest // 2
        n_z = (rest - n_y * 2) // 2
    if n_z > 0:
        for k in range(1, n_z + 1):
            zk = -z0 + 2.0 * z0 * k / (n_z + 1)
            pts.append((-y0, zk))
            pts.append((y0, zk))
    if n_y > 0:
        for k in range(1, n_y + 1):
            yk = -y0 + 2.0 * y0 * k / (n_y + 1)
            pts.append((yk, -z0))
            pts.append((yk, z0))
    return pts[:n_barras]


def _capacidade_flexo_compressao(Nd_kN: float, theta_rad: float,
                                 fy_c, fz_c, fA_c,
                                 barras_yz: list[tuple[float, float]], As_b_mm2: float,
                                 fck_mpa: float, fyk_mpa: float = 500.0) -> tuple[float, float]:
    """Calcula (MRd_kNm, NRd_max_kN) para uma direcao de momento theta_rad (no plano y-z).
    Convencao: compressao > 0 (Nd_kN >= 0).
    """
    _, _, eps_c2, eps_cu = _param_bloco(fck_mpa)
    ct, st = math.cos(theta_rad), math.sin(theta_rad)
    # Coordenada projetada na direcao perpendicular a linha neutra (maior = mais comprimida)
    sc = fy_c * ct + fz_c * st
    s_min, s_max = float(sc.min()), float(sc.max())
    h_proj = max(s_max - s_min, 1.0)
    by = np.array([p[0] for p in barras_yz], dtype=float)
    bz = np.array([p[1] for p in barras_yz], dtype=float)
    sb = by * ct + bz * st
    d_proj = max(s_max - float(sb.min()), 0.5 * h_proj)

    # Resistencia maxima a compressao centrada (eps uniforme = eps_c2)
    fcd_eff = _sigma_concreto_mpa(np.array([eps_c2]), fck_mpa)[0]
    fsd_c2 = _sigma_aco_mpa(np.array([eps_c2]), fyk_mpa)[0]
    NRd_max = (float(fA_c.sum()) * fcd_eff + len(barras_yz) * As_b_mm2 * fsd_c2) / 1000.0
    if Nd_kN > NRd_max:
        return 0.0, NRd_max
    # Resistencia maxima a tracao centrada
    fyd = fyk_mpa / GAMA_S
    NRd_min = -(len(barras_yz) * As_b_mm2 * fyd) / 1000.0
    if Nd_kN < NRd_min:
        return 0.0, NRd_max

    def estado(x_rel: float) -> tuple[float, float]:
        # x_rel = profundidade da LN em fracao de d_proj (de 0.001 a 20.0)
        x = x_rel * d_proj
        if x_rel <= 1.0:
            # Dominios 2-4: eps na fibra mais comprimida limitada por eps_cu e tracao maxima = 0.010
            eps_s_max = 0.010
            k_curv = min(eps_cu / max(x, 1e-3), eps_s_max / max(d_proj - x, 1e-3))
            eps_top = k_curv * x
        else:
            # Dominio 5: pivo (1 - eps_c2/eps_cu) * h_proj
            c_piv = (1.0 - eps_c2 / eps_cu) * h_proj
            k_curv = eps_c2 / max(x - c_piv, 1e-3)
            eps_top = k_curv * x
        eps_c = eps_top - k_curv * (s_max - sc)
        eps_b = eps_top - k_curv * (s_max - sb)
        fc = _sigma_concreto_mpa(eps_c, fck_mpa) * fA_c  # N
        fb = _sigma_aco_mpa(eps_b, fyk_mpa) * As_b_mm2   # N
        N = (float(fc.sum()) + float(fb.sum())) / 1000.0  # kN
        # Momento em torno do eixo da LN projetada (eixo centroidal)
        M = (float(np.sum(fc * sc)) + float(np.sum(fb * sb))) / 1e6  # kN.m
        return N, abs(M)

    # Bissecao em log(x_rel) - N(x_rel) e monotonica crescente!
    lo, hi = -3.0, 1.5
    n_lo, m_lo = estado(10.0 ** lo)
    n_hi, m_hi = estado(10.0 ** hi)
    if Nd_kN <= n_lo:
        return m_lo, NRd_max
    if Nd_kN >= n_hi:
        return m_hi, NRd_max
    for _ in range(32):
        mid = 0.5 * (lo + hi)
        n_mid, m_mid = estado(10.0 ** mid)
        if abs(n_mid - Nd_kN) < max(0.2, 0.002 * abs(Nd_kN)):
            return m_mid, NRd_max
        if n_mid < Nd_kN:
            lo = mid
        else:
            hi = mid
    return m_mid, NRd_max


def dimensionar_pilar(L_m: float, b_mm: float, h_mm: float, fck_mpa: float,
                      esforcos_comb: list[dict],
                      tipo_secao: str = 'CRet', d_mm: float | None = None,
                      Ky: float = 1.0, Kz: float = 1.0,
                      cob_mm: float = 30.0, caa: str = 'II',
                      arm_override: dict | None = None, barra_id: int = 1) -> dict:
    """Dimensionamento completo de pilar de concreto armado (NBR 6118:2023).
    esforcos_comb: lista de {'comb', 'N_kN' (compressao < 0 na convencao CalcMetal), 'My_kNm', 'Mz_kNm'}.
    """
    arm = dict(arm_override or {})
    if arm.get('cobrimento_mm'):
        cob_mm = float(arm['cobrimento_mm'])
    if arm.get('caa'):
        caa = str(arm['caa']).upper()
    if tipo_secao == 'CCirc':
        d_c = float(d_mm or b_mm)
        b_mm = h_mm = d_c
        Ac_cm2 = math.pi * (d_c / 10.0) ** 2 / 4.0
        ry_mm = rz_mm = d_c / 4.0
    else:
        d_c = h_mm
        Ac_cm2 = (b_mm / 10.0) * (h_mm / 10.0)
        ry_mm = h_mm / math.sqrt(12.0)   # flexao em torno de y -> altura h
        rz_mm = b_mm / math.sqrt(12.0)   # flexao em torno de z -> altura b

    # Esbeltez (lambda <= 90 para pilar-padrao curvatura aproximada)
    ley_mm = Ky * L_m * 1000.0
    lez_mm = Kz * L_m * 1000.0
    lam_y = ley_mm / max(ry_mm, 1.0)
    lam_z = lez_mm / max(rz_mm, 1.0)
    lam_max = max(lam_y, lam_z)

    # Pilar estreito: gama_n majora os esforcos finais de calculo (13.2.3)
    dim_min_mm = min(b_mm, h_mm)
    gama_n = gama_n_pilar(dim_min_mm)

    # Pior combinacao de compressao para As_min
    Nd_max_comp = gama_n * max([max(0.0, -float(c.get('N_kN', 0.0))) for c in esforcos_comb] or [0.0])
    fyk = 500.0
    fyd_kN_cm2 = fyk / GAMA_S / 10.0
    fcd_kN_cm2 = fck_mpa / GAMA_C / 10.0
    As_min = max(0.15 * Nd_max_comp / fyd_kN_cm2, 0.004 * Ac_cm2)
    As_max = 0.04 * Ac_cm2

    # Gera fibras de concreto uma unica vez
    fy_c, fz_c, fA_c = _gerar_fibras_concreto(tipo_secao, b_mm, h_mm, d_c)

    # Prepara solicitacoes totais (com momento minimo e 2a ordem local pilar-padrao)
    solicitacoes = []
    for c in esforcos_comb:
        Nd = max(0.0, -float(c.get('N_kN', 0.0)))  # compressao positiva para pilar
        My1 = abs(float(c.get('My_kNm', 0.0)))     # flexao em torno de y (plano x-z, altura h)
        Mz1 = abs(float(c.get('Mz_kNm', 0.0)))     # flexao em torno de z (plano x-y, altura b)
        # Momento minimo NBR 6118 §11.3.3.4.3
        My_min = Nd * (0.015 + 0.03 * (h_mm / 1000.0))
        Mz_min = Nd * (0.015 + 0.03 * (b_mm / 1000.0))
        My1_eff = max(My1, My_min)
        Mz1_eff = max(Mz1, Mz_min)
        # Esbeltez limite lambda_1 (§15.8.2) - conservador alpha_b = 1.0
        nu = Nd / max(Ac_cm2 * fcd_kN_cm2, 1e-3)
        lam1_y = max(35.0, min(90.0, (25.0 + 12.5 * (My1_eff / max(Nd * h_mm / 1000.0, 1e-6))) / 1.0)) if Nd > 1e-3 else 35.0
        lam1_z = max(35.0, min(90.0, (25.0 + 12.5 * (Mz1_eff / max(Nd * b_mm / 1000.0, 1e-6))) / 1.0)) if Nd > 1e-3 else 35.0
        # 2a ordem local - Pilar-Padrao com curvatura aproximada (§15.8.3.3.2)
        My2 = 0.0
        if lam_y > lam1_y and Nd > 1e-3:
            inv_r_y = min(0.005 / ((h_mm / 1000.0) * (nu + 0.5)), 0.005 / (h_mm / 1000.0))
            My2 = Nd * ((ley_mm / 1000.0) ** 2 / 10.0) * inv_r_y
        Mz2 = 0.0
        if lam_z > lam1_z and Nd > 1e-3:
            inv_r_z = min(0.005 / ((b_mm / 1000.0) * (nu + 0.5)), 0.005 / (b_mm / 1000.0))
            Mz2 = Nd * ((lez_mm / 1000.0) ** 2 / 10.0) * inv_r_z
        # gama_n entra depois da 2a ordem: majora o esforco final, nao a deformacao
        My2, Mz2, Nd = gama_n * My2, gama_n * Mz2, gama_n * Nd
        My_tot = gama_n * My1_eff + My2
        Mz_tot = gama_n * Mz1_eff + Mz2
        M_res = math.hypot(My_tot, Mz_tot)
        theta = math.atan2(My_tot, Mz_tot)  # angulo no plano (y, z)
        solicitacoes.append({
            'comb': c.get('comb', 'ELU'), 'Nd_kN': Nd,
            'My_tot_kNm': My_tot, 'Mz_tot_kNm': Mz_tot,
            'My2_kNm': My2, 'Mz2_kNm': Mz2,
            'M_res_kNm': M_res, 'theta_rad': theta,
        })
    if not solicitacoes:
        solicitacoes.append({'comb': 'ELU', 'Nd_kN': 0.0, 'My_tot_kNm': 0.0, 'Mz_tot_kNm': 0.0,
                             'My2_kNm': 0.0, 'Mz2_kNm': 0.0, 'M_res_kNm': 0.0, 'theta_rad': 0.0})

    # Busca da menor configuracao pratica de barras que atenda todas as combinacoes
    phi_est_guess = float(arm.get('bitola_est') or 5.0)
    if arm.get('bitola_long') and arm.get('n_long'):
        candidatos = [(int(arm['n_long']), float(arm['bitola_long']))]
    else:
        n_opts = [6, 8, 10, 12] if tipo_secao == 'CCirc' else [4, 6, 8, 10, 12]
        phi_opts = [float(arm['bitola_long'])] if arm.get('bitola_long') else [10.0, 12.5, 16.0, 20.0, 25.0]
        candidatos = []
        for n_b in n_opts:
            for phi in phi_opts:
                as_tot = n_b * _area_barra_cm2(phi)
                if as_tot >= As_min - 1e-6 and as_tot <= As_max * 1.05:
                    candidatos.append((n_b, phi))
        candidatos.sort(key=lambda t: (t[0] * _area_barra_cm2(t[1]), t[0]))
        if not candidatos:
            candidatos = [(8, 25.0)]

    escolhido = None
    for n_b, phi in candidatos:
        phi_e = max(phi_est_guess, 5.0, math.ceil(phi / 4.0 * 10) / 10)
        # Padroniza bitola do estribo para comercial
        phi_est_c = float(arm.get('bitola_est') or next((x for x in (5.0, 6.3, 8.0, 10.0) if x >= max(5.0, phi / 4.0)), 8.0))
        barras_yz = _posicoes_barras_pilar(tipo_secao, b_mm, h_mm, d_c, cob_mm, phi_est_c, phi, n_b)
        As_b_mm2 = math.pi * phi ** 2 / 4.0
        pior_eta = 0.0
        pior_det = None
        for sol in solicitacoes:
            mrd, nrd_max = _capacidade_flexo_compressao(
                sol['Nd_kN'], sol['theta_rad'], fy_c, fz_c, fA_c, barras_yz, As_b_mm2, fck_mpa, fyk
            )
            if sol['Nd_kN'] > nrd_max:
                eta = sol['Nd_kN'] / max(nrd_max, 1e-3)
            elif mrd <= 1e-6:
                eta = 2.0 if sol['M_res_kNm'] > 1e-3 else 0.0
            else:
                eta = sol['M_res_kNm'] / mrd
            if eta > pior_eta or pior_det is None:
                pior_eta = eta
                pior_det = {**sol, 'MRd_kNm': mrd, 'NRd_max_kN': nrd_max, 'eta': eta}
        escolhido = {
            'n': n_b, 'phi_mm': phi, 'phi_est_mm': phi_est_c,
            'As_ef_cm2': n_b * _area_barra_cm2(phi),
            'barras_yz': barras_yz, 'eta': pior_eta, 'pior': pior_det,
        }
        if pior_eta <= 1.0:
            break

    phi_l = escolhido['phi_mm']
    n_l = escolhido['n']
    phi_est = escolhido['phi_est_mm']
    # Espacamento maximo de estribos em pilar (§18.4.3)
    s_max_p = min(200.0, b_mm if tipo_secao != 'CCirc' else d_c, h_mm if tipo_secao != 'CCirc' else d_c, 12.0 * phi_l)
    s_est = float(arm.get('esp_est_mm') or max(80.0, math.floor(s_max_p / 10.0) * 10.0))

    # Grampos se distancia livre entre barra nao travada e barra de canto > 20 * phi_est
    n_grampos = 0
    if tipo_secao != 'CCirc' and n_l >= 8:
        n_grampos = (n_l - 4) // 2

    # Arranque / traspasse no topo
    anc = comprimento_ancoragem_mm(phi_l, fck_mpa, fyk, boa_aderencia=True, gancho=False)
    # Barras comprimidas: l0c = lb,nec >= l0c,min = max(0,6 lb; 15 phi; 200 mm) - NBR 6118 9.5.2.3.
    # Adota lb,nec sem reducao por As,calc/As,ef, arredondado para cima ao cm.
    l_traspasse_mm = math.ceil(max(anc['lb_nec_mm'], 0.6 * anc['lb_mm'], 15.0 * phi_l, 200.0) / 10.0 - 1e-9) * 10
    L_mm = L_m * 1000.0
    comp_long_mm = round(L_mm + l_traspasse_mm)
    n_est = max(2, math.ceil(L_mm / s_est) + 1)
    gancho_est = max(5.0 * phi_est, 50.0)

    if tipo_secao == 'CCirc':
        d_est = max(40.0, d_c - 2.0 * cob_mm - phi_est)
        comp_est_mm = round(math.pi * d_est + 2.0 * gancho_est)
        desc_est = f'Estribo circular (D={d_est:.0f} mm)'
    else:
        b_est = max(40.0, b_mm - 2.0 * cob_mm - phi_est)
        h_est = max(40.0, h_mm - 2.0 * cob_mm - phi_est)
        comp_est_mm = round(2.0 * (b_est + h_est) + 2.0 * gancho_est)
        desc_est = f'Estribo retangular ({b_est:.0f}x{h_est:.0f} mm)'

    posicoes = [
        {
            'pos': 'N1', 'elem': f'P{barra_id}', 'tipo': 'reta',
            'descricao': f'Longitudinal + arranque ({l_traspasse_mm:.0f} mm)',
            'aco': 'CA-50', 'bitola_mm': phi_l, 'qtd': n_l,
            'comp_unit_mm': comp_long_mm,
            'peso_kg': round(_peso_barra_kg(phi_l, comp_long_mm / 1000.0) * n_l, 2),
        },
        {
            'pos': 'N2', 'elem': f'P{barra_id}', 'tipo': 'estribo',
            'descricao': desc_est, 'aco': 'CA-50' if phi_est >= 6.3 else 'CA-60',
            'bitola_mm': phi_est, 'qtd': n_est,
            'comp_unit_mm': comp_est_mm,
            'peso_kg': round(_peso_barra_kg(phi_est, comp_est_mm / 1000.0) * n_est, 2),
        },
    ]
    if n_grampos > 0:
        comp_g = round(min(b_mm, h_mm) - 2.0 * cob_mm + 2.0 * gancho_est)
        posicoes.append({
            'pos': 'N3', 'elem': f'P{barra_id}', 'tipo': 'grampo',
            'descricao': 'Grampo suplementar', 'aco': 'CA-50' if phi_est >= 6.3 else 'CA-60',
            'bitola_mm': phi_est, 'qtd': n_est * n_grampos,
            'comp_unit_mm': comp_g,
            'peso_kg': round(_peso_barra_kg(phi_est, comp_g / 1000.0) * (n_est * n_grampos), 2),
        })

    vol_m3 = (Ac_cm2 * 1e-4) * L_m
    peso_aco_kg = sum(p['peso_kg'] for p in posicoes)
    avisos = []
    razoes_geo = {}
    if gama_n > 1.0:
        cm = f'{dim_min_mm / 10.0:g}'.replace('.', ',')
        if dim_min_mm >= DIM_ABS_PILAR_MM - 1e-6:
            avisos.append(f'Seção fora da dimensão mínima da norma: menor lado de {cm} cm, abaixo de 19 cm (NBR 6118 13.2.3). Por isso os esforços '
                          f'de cálculo foram aumentados em {(gama_n - 1) * 100:.0f}% (γn = {gama_n:.2f}'.replace('γn = 1.', 'γn = 1,') + ').')
        else:
            razoes_geo['dimensao minima 14 cm (13.2.3)'] = DIM_ABS_PILAR_MM / dim_min_mm
            avisos.append(f'Seção não permitida pela norma: menor lado de {cm} cm, abaixo de 14 cm (NBR 6118 13.2.3). Aumente a seção.')
    if Ac_cm2 < AREA_MIN_PILAR_CM2 - 1e-6:
        razoes_geo['area minima 360 cm2 (13.2.3)'] = AREA_MIN_PILAR_CM2 / Ac_cm2
        avisos.append(f'Seção não permitida pela norma: área de {Ac_cm2:.0f} cm², abaixo de 360 cm² (NBR 6118 13.2.3). Aumente a seção.')
    if lam_max > 90.0:
        avisos.append(f'Esbeltez lambda = {lam_max:.1f} > 90: metodo do pilar-padrao simplificado nao e suficiente.')
    if escolhido['eta'] > 1.0:
        avisos.append('Secao insuficiente para a flexo-compressao mesmo com a armadura maxima avaliada: aumente secao ou fck.')

    return {
        'tipo_elem': 'pilar',
        'tipo_secao': tipo_secao,
        'barra': barra_id,
        'b_mm': b_mm, 'h_mm': h_mm, 'd_mm': d_c,
        'L_m': L_m, 'fck_mpa': fck_mpa, 'caa': caa, 'cobrimento_mm': cob_mm,
        'lambda_y': lam_y, 'lambda_z': lam_z, 'lambda_max': lam_max,
        'As_min_cm2': As_min, 'As_max_cm2': As_max,
        'long': {'n': n_l, 'phi_mm': phi_l, 'As_ef_cm2': escolhido['As_ef_cm2'], 'barras_yz': escolhido['barras_yz']},
        'estribos': {'phi_mm': phi_est, 'esp_mm': s_est, 'n_total': n_est, 's_max_mm': s_max_p, 'grampos': n_grampos},
        'traspasse_mm': l_traspasse_mm,
        'pior': escolhido['pior'],
        'posicoes': posicoes,
        'volume_concreto_m3': vol_m3,
        'peso_aco_kg': peso_aco_kg,
        'razoes': {
            'flexo-compressao obliqua': escolhido['eta'],
            'esbeltez lambda <= 90': lam_max / 90.0,
            'taxa max. armadura (<= 4% Ac)': escolhido['As_ef_cm2'] / max(As_max, 0.01),
            **razoes_geo,
        },
        'gama_n': gama_n,
        'avisos': avisos,
    }


# =====================================================================================
# Integracao com CalcMetal verificar.py
# =====================================================================================
def verificar_barra(an, b, sec, mat, elu, els, n, comp, vert, L, balanco, funcao, lim) -> dict:
    """Executa o dimensionamento NBR 6118 de uma barra de concreto no modelo."""
    bid = b.id
    fck_mpa = _fck_mpa_de_mat(mat)
    arm = dict(getattr(b, 'armadura', None) or {})
    eh_pilar = vert or funcao in ('pilar', 'pilar_andar', 'pilar_fechamento')
    tipo_elem = 'pilar' if eh_pilar else 'viga'
    cob_mm = _cobrimento_mm(mat, arm, tipo_elem)
    caa = str(arm.get('caa') or getattr(mat, 'caa', 'II') or 'II').upper()
    sec0 = an.m.secoes.get(b.secao)
    troca = (sec0 is not None) and (sec is not sec0) and (sec.nome != sec0.nome)
    ky = (sec0.Iy / sec.Iy) if (troca and sec0.Iy > 0 and sec.Iy > 0) else 1.0
    kz = (sec0.Iz / sec.Iz) if (troca and sec0.Iz > 0 and sec.Iz > 0) else 1.0

    if eh_pilar:
        esf_comb = []
        for nome in elu:
            e = an.resultado(nome).esforcos(bid, max(n, 5))
            # Pega as duas extremidades e o meio (pontos criticos de pilar)
            for idx in (0, len(e['x']) // 2, len(e['x']) - 1):
                esf_comb.append({
                    'comb': nome,
                    'N_kN': float(e['N'][idx]),
                    'My_kNm': float(e['My'][idx]),
                    'Mz_kNm': float(e['Mz'][idx]),
                })
        b_mm = sec.meta.get('b_mm', sec.dims[0] * 1000.0)
        h_mm = sec.meta.get('h_mm', sec.dims[1] * 1000.0 if len(sec.dims) > 1 else sec.dims[0] * 1000.0)
        d_mm = sec.meta.get('d_mm', b_mm)
        Ky = comp['Ly'] / L if L > 0 else 1.0
        Kz = comp['Lz'] / L if L > 0 else 1.0
        conc = dimensionar_pilar(
            L_m=L, b_mm=b_mm, h_mm=h_mm, fck_mpa=fck_mpa, esforcos_comb=esf_comb,
            tipo_secao=sec.tipo, d_mm=d_mm, Ky=Ky, Kz=Kz,
            cob_mm=cob_mm, caa=caa, arm_override=arm, barra_id=bid,
        )
        pior_k, pior_v = max(conc['razoes'].items(), key=lambda kv: kv[1])
        comb_det = conc['pior']['comb'] if conc.get('pior') else (elu[0] if elu else '')
        por_verif = {
            k: (float(v), comb_det, 0.0, 1.0, {
                'N': -conc['pior']['Nd_kN'], 'Vy': 0.0, 'Vz': 0.0, 'T': 0.0,
                'My': conc['pior']['My_tot_kNm'], 'Mz': conc['pior']['Mz_tot_kNm'],
            })
            for k, v in conc['razoes'].items()
        }
        els_r = None
        if lim and els:
            worst = (0.0, '')
            for nome in els:
                rr = an.resultado(nome)
                da, dc = rr.deslocamento(b.ni)[:2], rr.deslocamento(b.nf)[:2]
                d_vec = dc - da
                if troca:
                    bc = getattr(an, 'barras_calc', {}).get(bid)
                    if bc is not None and hasattr(bc, 'R'):
                        vl = bc.R @ np.array([float(d_vec[0]), float(d_vec[1]), 0.0])
                        d_h = float(math.hypot(float(vl[1]) * kz, float(vl[2]) * ky))
                    else:
                        d_h = float(np.linalg.norm(d_vec)) * ky
                else:
                    d_h = float(np.linalg.norm(d_vec))
                if d_h > worst[0]:
                    worst = (d_h, nome)
            lim_m = L / lim
            els_r = {
                'desloc': worst[0], 'comb': worst[1], 'limite': lim_m,
                'razao': worst[0] / lim_m if lim_m > 0 else 0.0,
                'tipo': 'deslocamento horizontal', 'L_lim': lim, 'aprox': troca, 'balanco': False,
            }
        return {
            'barra': bid, 'perfil': sec.nome, 'norma': 'NBR 6118', 'L': L, 'comp': comp, 'erro': None,
            'R': {'tipo_elem': 'pilar', 'As_ef_cm2': conc['long']['As_ef_cm2'], 'NRd_max_kN': conc['pior']['NRd_max_kN']},
            'razao': float(pior_v), 'verif': pior_k, 'comb': comb_det, 'x': 0.0,
            'por_verif': por_verif, 'MyRd': {}, 'els': els_r, 'funcao': funcao,
            'esbeltez': conc['lambda_max'], 'concreto': conc,
        }

    # Vigas: convencao CalcMetal -> sagging (tracao inferior) tem My < 0; hogging (tracao superior) My > 0
    M_pos = 0.0
    M_neg_esq = 0.0
    M_neg_dir = 0.0
    V_esq = 0.0
    V_meio = 0.0
    V_dir = 0.0
    T_max = 0.0
    N_abs_max = 0.0
    comb_m_pos = elu[0] if elu else ''
    x_m_pos = L / 2.0
    comb_v = elu[0] if elu else ''
    for nome in elu:
        e = an.resultado(nome).esforcos(bid, n)
        My = e['My']
        Vz = np.abs(e['Vz'])
        i_min = int(np.argmin(My))
        mp = max(0.0, -float(My[i_min]))
        if mp > M_pos:
            M_pos = mp
            comb_m_pos = nome
            x_m_pos = float(e['x'][i_min])
        k4 = max(2, len(My) // 4)
        mne = max(0.0, float(np.max(My[:k4])))
        mnd = max(0.0, float(np.max(My[-k4:])))
        if mne > M_neg_esq:
            M_neg_esq = mne
        if mnd > M_neg_dir:
            M_neg_dir = mnd
        ve = float(np.max(Vz[:k4]))
        vm = float(np.max(Vz[k4:-k4])) if len(Vz) > 2 * k4 else float(np.max(Vz))
        vd = float(np.max(Vz[-k4:]))
        if max(ve, vm, vd) > max(V_esq, V_meio, V_dir):
            comb_v = nome
        V_esq = max(V_esq, ve)
        V_meio = max(V_meio, vm)
        V_dir = max(V_dir, vd)
        T_max = max(T_max, float(np.max(np.abs(e['T']))))
        N_abs_max = max(N_abs_max, float(np.max(np.abs(e['N']))))

    # ELS flecha elástica + momento de serviço Ma
    flecha_el = 0.0
    comb_els = els[0] if els else ''
    Ma_els = 0.0
    for nome in els:
        rr = an.resultado(nome)
        f = rr.flecha_relativa(bid) * (ky if troca else 1.0)
        if f > flecha_el:
            flecha_el = f
            comb_els = nome
        e = rr.esforcos(bid, n)
        Ma_els = max(Ma_els, float(np.max(np.abs(e['My']))))

    if sec.tipo == 'CT':
        b_mm = sec.meta.get('bw_mm', sec.dims[2] * 1000.0)
        h_mm = sec.meta.get('h_mm', sec.dims[3] * 1000.0)
        bf_mm = sec.meta.get('bf_mm', sec.dims[0] * 1000.0)
        hf_mm = sec.meta.get('hf_mm', sec.dims[1] * 1000.0)
    else:
        b_mm = sec.meta.get('b_mm', sec.dims[0] * 1000.0)
        h_mm = sec.meta.get('h_mm', sec.dims[1] * 1000.0)
        bf_mm = hf_mm = None

    lim_viga = float(lim) if lim not in (None, 0) else 250.0
    conc = dimensionar_viga(
        L_m=L, b_mm=b_mm, h_mm=h_mm, fck_mpa=fck_mpa,
        M_pos_kNm=M_pos, M_neg_esq_kNm=M_neg_esq, M_neg_dir_kNm=M_neg_dir,
        V_esq_kN=V_esq, V_meio_kN=V_meio, V_dir_kN=V_dir,
        cob_mm=cob_mm, caa=caa, bf_mm=bf_mm, hf_mm=hf_mm,
        arm_override=arm, flecha_elastica_m=flecha_el, Ma_els_kNm=Ma_els,
        T_kNm=T_max, N_kN=N_abs_max, limite_flecha=lim_viga if lim != 0 else 0.0, barra_id=bid,
    )
    pior_k, pior_v = max(conc['razoes'].items(), key=lambda kv: kv[1])
    comb_det = comb_v if 'biela' in pior_k or 'estrib' in pior_k else comb_m_pos
    por_verif = {
        k: (float(v), comb_v if 'biela' in k or 'estrib' in k else comb_m_pos, x_m_pos, 1.0, {
            'N': N_abs_max, 'Vy': 0.0, 'Vz': max(V_esq, V_meio, V_dir), 'T': T_max,
            'My': -M_pos, 'Mz': 0.0,
        })
        for k, v in conc['razoes'].items()
    }
    ec = conc['els_concreto']
    els_r = None
    if lim != 0 and els:
        wk_lim = float(ec.get('wk_lim_mm') or 0.0)
        wk_razao = (float(ec.get('wk_mm') or 0.0) / wk_lim) if wk_lim > 0 else 0.0
        els_razao = max(float(ec['razao']), wk_razao)
        els_tipo = 'fissuração wk (ELS-W)' if wk_razao > float(ec['razao']) else 'flecha (Branson + fluência)'
        els_r = {
            'desloc': ec['flecha_total_m'], 'comb': comb_els, 'limite': ec['limite_m'],
            'razao': els_razao, 'tipo': els_tipo, 'L_lim': lim_viga,
            'aprox': troca, 'balanco': balanco, 'wk_mm': ec['wk_mm'], 'wk_lim_mm': ec['wk_lim_mm'],
        }
    return {
        'barra': bid, 'perfil': sec.nome, 'norma': 'NBR 6118', 'L': L, 'comp': comp, 'erro': None,
        'R': {
            'tipo_elem': 'viga',
            'As_pos_cm2': conc['long_pos']['As_ef_cm2'],
            'As_neg_cm2': conc['long_neg']['As_ef_cm2'],
            'VRd2_kN': conc['cisalhamento']['VRd2_kN'],
        },
        'razao': float(pior_v), 'verif': pior_k, 'comb': comb_det, 'x': x_m_pos,
        'por_verif': por_verif, 'MyRd': {}, 'els': els_r, 'funcao': funcao,
        'esbeltez': 0.0, 'concreto': conc,
    }
