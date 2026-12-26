"""
Dimensionamento de Fundacoes (Sapatas Isoladas e Blocos sobre Estacas) - ABNT NBR 6118:2023 / NBR 6122:2022.

Unidades de entrada: forcas em kN, momentos em kN.m, dimensoes de pilar/estaca em mm, tensoes em kPa/MPa.
Saidas incluem geometria otimizada, verificacoes ELU/ELS, armaduras comerciais (posicoes N1..Nk),
volume de concreto (m3) e peso de aco (kg).
"""
from __future__ import annotations
import math

GAMA_C = 1.40
GAMA_S = 1.15
GAMA_F = 1.40
GAMA_CONC = 25.0  # kN/m3
GAMA_SOLO_PADRAO = 18.0  # kN/m3

BITOLAS_FUND_MM = (8.0, 10.0, 12.5, 16.0, 20.0, 25.0)
MASSA_ACO_KG_M = {phi: (math.pi * (phi ** 2) / 4.0) * 7.85e-3 for phi in BITOLAS_FUND_MM}


def _arred_cm(valor_m: float, passo_m: float = 0.05) -> float:
    return math.ceil((valor_m - 1e-9) / passo_m) * passo_m


def _escolher_malha(As_cm2: float, largura_m: float, cob_m: float,
                    s_min_m: float = 0.10, s_max_m: float = 0.20) -> dict:
    """Seleciona bitola comercial e espacamento (10 a 20 cm) para cobrir As_cm2 na faixa largura_m."""
    largura_util = max(0.20, largura_m - 2.0 * cob_m)
    melhor = None
    for phi in BITOLAS_FUND_MM:
        area_1 = math.pi * (phi / 10.0) ** 2 / 4.0  # cm2
        n = max(3, math.ceil(As_cm2 / area_1 - 1e-9))
        s = largura_util / max(1, n - 1)
        if s > s_max_m:
            n = math.ceil(largura_util / s_max_m) + 1
            s = largura_util / max(1, n - 1)
        if s < s_min_m:
            continue
        s_adot = math.floor(s * 100.0) / 100.0
        s_adot = max(s_min_m, min(s_max_m, s_adot))
        n_adot = max(3, math.floor(largura_util / s_adot + 1e-9) + 1)
        As_ef = n_adot * area_1
        if As_ef + 1e-6 >= As_cm2:
            # prioriza menor peso total de aco (n * area_1)
            peso_rel = As_ef
            if melhor is None or peso_rel < melhor['peso_rel']:
                melhor = {
                    'bitola_mm': phi,
                    'qtd': int(n_adot),
                    'espac_cm': round(s_adot * 100.0, 1),
                    'As_ef_cm2': round(As_ef, 2),
                    'peso_rel': peso_rel,
                }
    if melhor is None:
        phi = BITOLAS_FUND_MM[-1]
        area_1 = math.pi * (phi / 10.0) ** 2 / 4.0
        n = max(3, math.ceil(As_cm2 / area_1 - 1e-9))
        s_adot = max(0.06, largura_util / max(1, n - 1))
        melhor = {
            'bitola_mm': phi,
            'qtd': int(n),
            'espac_cm': round(s_adot * 100.0, 1),
            'As_ef_cm2': round(n * area_1, 2),
        }
    melhor.pop('peso_rel', None)
    return melhor


# Tensao limite da biela junto ao pilar (Blevot e Fremy, 1967): alfa x KR x fcd, por numero de estacas
ALFA_BLEVOT = {2: 1.40, 3: 1.75}          # 4 ou mais: 2,10
KR_BLEVOT = 0.90                          # perda de resistencia no tempo (usual 0,90 a 0,95; adotado o menor)
THETA_MIN_BIELA, THETA_MAX_BIELA = 45.0, 55.0
FATOR_TIRANTE = 1.15                      # acrescimo na forca dos tirantes
TAXA_DISTRIBUICAO = 0.20                  # NBR 6118 22.7.4.1.2


def _apoio_biela(n: int, x: float, y: float, ap: float, bp: float) -> tuple[float, float]:
    """Projecao horizontal (dx, dy) em m da biela, da estaca ate o ponto de aplicacao da carga no pilar.
    Quartos do pilar (ap/4, bp/4); em 3 estacas, 0,3 do lado do pilar quadrado equivalente."""
    if n == 3:
        r = math.hypot(x, y)
        k = max(0.0, r - 0.30 * math.sqrt(ap * bp)) / r
        return abs(x) * k, abs(y) * k
    return max(0.0, abs(x) - ap / 4.0), max(0.0, abs(y) - bp / 4.0)


def _gancho_tirante_mm(phi_mm: float) -> float:
    """Dobra a 90 graus medida por fora: 8 phi retos + raio do pino + barra (NBR 6118 9.4.2.3 e Tab. 9.1)."""
    return max(150.0, math.ceil((11.5 if phi_mm < 20.0 else 13.0) * phi_mm / 10.0) * 10.0)


def _escolher_barras_tirante(As_cm2: float, faixa_m: float, disp_m: float, fck_mpa: float, min_n: int = 2) -> dict:
    """Barras de uma faixa: cabem em 1 camada na largura da faixa e ancoram sobre a estaca
    (lb,nec com gancho <= disp_m, medido da face interna da estaca - NBR 6118 22.7.4.1.1)."""
    from .nbr6118 import comprimento_ancoragem_mm
    ops = []
    for phi in (10.0, 12.5, 16.0, 20.0, 25.0):
        area_1 = math.pi * (phi / 10.0) ** 2 / 4.0
        n = max(min_n, math.ceil(As_cm2 / area_1 - 1e-9))
        As_ef = n * area_1
        lb = comprimento_ancoragem_mm(phi, fck_mpa, gancho=True, ratio_calc_ef=As_cm2 / As_ef)['lb_nec_mm']
        cabe = (n - 1) * (phi + 30.0) + phi <= faixa_m * 1000.0 + 1e-6
        ops.append((not (cabe and lb <= disp_m * 1000.0), As_ef,
                    {'bitola_mm': phi, 'qtd': int(n), 'As_ef_cm2': round(As_ef, 2), 'lb_nec_mm': round(lb),
                     'lb_disp_mm': round(disp_m * 1000.0), 'detalhe_ok': bool(cabe and lb <= disp_m * 1000.0)}))
    return min(ops, key=lambda o: o[:2])[2]


def _tirantes_bloco(coords: list[tuple[float, float]], R_d: list[float], ap: float, bp: float, d_ef: float,
                    fyd_kPa: float, phi: float, disp_m: float, fck_mpa: float) -> list[dict]:
    """Tirantes do bloco rigido nas faixas definidas pelas estacas (NBR 6118 22.7.3 e 22.7.4.1.1).

    R_d: reacoes de calculo das estacas, sem o peso proprio do bloco (kN).
    - 3 estacas: faixas nos 3 lados do triangulo, T = H / raiz(3), H = R r / d (empuxo radial da biela).
    - Demais: direcoes X e Y, T = soma(R_i dx_i) / d das estacas de um lado do eixo (o mais carregado).
    """
    n = len(coords)
    if n == 3:
        r = max(math.hypot(*_apoio_biela(n, x, y, ap, bp)) for x, y in coords)
        faixas = [('LADOS', 3, max(R_d) * r / d_ef / math.sqrt(3.0))]
    else:
        faixas = []
        for eixo, nome in ((0, 'X'), (1, 'Y')):
            braco = [_apoio_biela(n, x, y, ap, bp)[eixo] for x, y in coords]
            lados = [sum(r * b for r, b, c in zip(R_d, braco, coords) if sg * c[eixo] > 1e-6) for sg in (1, -1)]
            linhas = {round(c[1 - eixo], 4) for c in coords if abs(c[eixo]) > 1e-6}
            if linhas:
                faixas.append((nome, len(linhas), max(lados) / d_ef / len(linhas)))
    out = []
    for nome, k, T in faixas:
        T *= FATOR_TIRANTE
        As = max(2.5, T / fyd_kPa * 1e4)               # minimo construtivo por faixa
        b = _escolher_barras_tirante(As, 1.2 * phi, disp_m, fck_mpa)
        out.append({**b, 'direcao': nome, 'faixas': k, 'qtd_faixa': b['qtd'], 'qtd': b['qtd'] * k,
                    'As_ef_cm2': round(b['As_ef_cm2'] * k, 2), 'As_cm2': round(As * k, 2), 'T_faixa_kN': round(T, 1),
                    'gancho_mm': _gancho_tirante_mm(b['bitola_mm'])})
    return out


def extrair_casos_simultaneos_no(an, nomes_comb, nid: int, m=None) -> list[dict]:
    """Extrai reacoes simultaneas (sem misturar maximos de combinacoes diferentes) em um no de apoio.

    Convencao de sinal: Rz > 0 = compressao na fundacao; Rz < 0 = arrancamento/succao.
    """
    casos: list[dict] = []
    if an is None or not nomes_comb:
        return casos
    acoes = getattr(m, 'acoes', None) or {}
    combs = getattr(m, 'combinacoes', None) or {}
    for nome in nomes_comb:
        try:
            rv = an.resultado(nome).reacoes.get(nid)
        except Exception:
            continue
        if rv is None or len(rv) < 5:
            continue
        fats = combs.get(nome) or {}
        com_vento = False
        for k, v in fats.items():
            if not v:
                continue
            ac = acoes.get(k) or {}
            if ac.get('categoria') == 'vento' or str(k).upper().startswith('V'):
                com_vento = True
                break
        if not com_vento and ('NX' in str(nome).upper() or 'NY' in str(nome).upper()):
            com_vento = True
        casos.append({
            'nome': str(nome),
            'N_kN': float(rv[2]),
            'Fx_kN': abs(float(rv[0])),
            'Fy_kN': abs(float(rv[1])),
            'Mx_kNm': abs(float(rv[3])),
            'My_kNm': abs(float(rv[4])),
            'com_vento': com_vento,
        })
    return casos


def _avaliar_caso_solo(A: float, B: float, h: float, pp_conc: float, peso_solo: float,
                       caso: dict, sigma_adm: float, permitir_descolamento: bool) -> dict:
    """Avalia tensao de contato, area comprimida e arrancamento para um unico estado simultaneo (ELS)."""
    P_lastro = pp_conc + peso_solo
    N_vert = float(caso['N_kN'])
    N_tot = N_vert + P_lastro
    fs_arranc = (P_lastro / abs(N_vert)) if N_vert < -1e-6 else None
    falha_arranc = (fs_arranc is not None and fs_arranc < 1.5 - 1e-6) or (N_tot <= 1e-6)
    M_base_x = abs(float(caso['Mx_kNm'])) + abs(float(caso['Fy_kN'])) * h
    M_base_y = abs(float(caso['My_kNm'])) + abs(float(caso['Fx_kN'])) * h
    if N_tot <= 1e-6:
        return {
            'nome': caso.get('nome', ''),
            'sigma_max': 1e9, 'sigma_min': 0.0, 'frac': 0.0,
            'ex': 1e6, 'ey': 1e6, 'k_nuc': 1e6,
            'fs_arranc': fs_arranc,
            'falha_arranc': True, 'falha_exc': True, 'falha_solo': True,
            'M_base_x': M_base_x, 'M_base_y': M_base_y, 'N_tot': N_tot,
        }
    ex = M_base_y / N_tot
    ey = M_base_x / N_tot
    k_nuc = 6.0 * ex / A + 6.0 * ey / B
    min_frac = (2.0 / 3.0) if (permitir_descolamento and (caso.get('com_vento') or ex > 1e-6 or ey > 1e-6)) else 1.0
    if k_nuc <= 1.0:
        sigma_med = N_tot / (A * B)
        sigma_max = sigma_med * (1.0 + k_nuc)
        sigma_min = sigma_med * (1.0 - k_nuc)
        frac = 1.0
    else:
        sigma_min = 0.0
        if ey / B < 1e-4:
            c = A / 2.0 - ex
            if c <= 1e-4:
                frac, sigma_max = 0.0, 1e9
            else:
                frac = min(1.0, max(0.0, 3.0 * c / A))
                sigma_max = 2.0 * N_tot / (3.0 * B * c)
        elif ex / A < 1e-4:
            c = B / 2.0 - ey
            if c <= 1e-4:
                frac, sigma_max = 0.0, 1e9
            else:
                frac = min(1.0, max(0.0, 3.0 * c / B))
                sigma_max = 2.0 * N_tot / (3.0 * A * c)
        else:
            frac = max(0.0, 1.0 - 0.5 * (k_nuc - 1.0))
            A_eff = max(1e-4, (A - 2.0 * ex) * (B - 2.0 * ey))
            sigma_max = max(N_tot / A_eff, 2.0 * N_tot / max(1e-4, A * B * max(frac, 0.05)))
    falha_exc = (frac < min_frac - 1e-4)
    falha_solo = (sigma_max > sigma_adm + 1e-6)
    return {
        'nome': caso.get('nome', ''),
        'sigma_max': sigma_max, 'sigma_min': sigma_min, 'frac': frac,
        'ex': ex, 'ey': ey, 'k_nuc': k_nuc,
        'fs_arranc': fs_arranc,
        'falha_arranc': falha_arranc, 'falha_exc': falha_exc, 'falha_solo': falha_solo,
        'M_base_x': M_base_x, 'M_base_y': M_base_y, 'N_tot': N_tot,
    }


def dimensionar_sapata(N_kN: float, Mx_kNm: float = 0.0, My_kNm: float = 0.0,
                       Fx_kN: float = 0.0, Fy_kN: float = 0.0,
                       ap_mm: float = 250.0, bp_mm: float = 250.0,
                       sigma_adm_kPa: float = 200.0, fck_mpa: float = 25.0,
                       cob_mm: float = 40.0, nome: str = 'S1',
                       aco: str = 'CA-50',
                       Df_m: float = 0.0,
                       gamma_solo_kN_m3: float = GAMA_SOLO_PADRAO,
                       permitir_descolamento: bool = True,
                       casos_els: list[dict] | None = None,
                       casos_elu: list[dict] | None = None,
                       esforcos_ja_elu: bool = False) -> dict:
    """Dimensiona sapata isolada rigida (ABNT NBR 6118:2023 §22.6 e NBR 6122:2022 §7.7.1).

    Quando `casos_els` e fornecido, verifica tensao no solo, area comprimida (>= 2/3 sob
    momento/vento quando `permitir_descolamento=True`) e arrancamento (FS >= 1,5 com
    lastro de concreto + reaterro em `Df_m`) combinacao por combinacao simultanea.
    A sapata cresce preferencialmente na direcao do momento predominante (aspecto <= 2,2).
    """
    ap = max(0.14, float(ap_mm) / 1000.0)
    bp = max(0.14, float(bp_mm) / 1000.0)
    sigma_adm = max(30.0, float(sigma_adm_kPa))
    fck = max(20.0, float(fck_mpa))
    cob = max(0.03, float(cob_mm) / 1000.0)
    Df_in = max(0.0, float(Df_m or 0.0))
    g_solo = max(0.0, float(gamma_solo_kN_m3 if gamma_solo_kN_m3 is not None else GAMA_SOLO_PADRAO))
    fy_mpa = 500.0 if '50' in aco else (600.0 if '60' in aco else 250.0)
    fyd_kPa = (fy_mpa / GAMA_S) * 1000.0
    fcd_kPa = (fck / GAMA_C) * 1000.0

    if casos_els:
        lista_els = [
            {
                'nome': str(c.get('nome') or f'C{i+1}'),
                'N_kN': float(c.get('N_kN', 0.0)),
                'Mx_kNm': abs(float(c.get('Mx_kNm', 0.0))),
                'My_kNm': abs(float(c.get('My_kNm', 0.0))),
                'Fx_kN': abs(float(c.get('Fx_kN', 0.0))),
                'Fy_kN': abs(float(c.get('Fy_kN', 0.0))),
                'com_vento': bool(c.get('com_vento', False)),
            }
            for i, c in enumerate(casos_els)
        ]
    else:
        has_mom = (abs(float(Mx_kNm)) > 1e-6 or abs(float(My_kNm)) > 1e-6
                   or abs(float(Fx_kN)) > 1e-6 or abs(float(Fy_kN)) > 1e-6)
        lista_els = [{
            'nome': 'Entrada',
            'N_kN': float(N_kN),
            'Mx_kNm': abs(float(Mx_kNm)),
            'My_kNm': abs(float(My_kNm)),
            'Fx_kN': abs(float(Fx_kN)),
            'Fy_kN': abs(float(Fy_kN)),
            'com_vento': has_mom,
        }]

    N_max_pos = max([max(0.0, c['N_kN']) for c in lista_els] + [1.0])
    N_arranc_max = max([max(0.0, -c['N_kN']) for c in lista_els] + [0.0])
    Mx_rep = max(c['Mx_kNm'] for c in lista_els)
    My_rep = max(c['My_kNm'] for c in lista_els)
    Fx_rep = max(c['Fx_kN'] for c in lista_els)
    Fy_rep = max(c['Fy_kN'] for c in lista_els)

    # Area inicial com 5% para peso proprio e balancos iguais
    A_req = max(0.60 * 0.60, 1.05 * N_max_pos / sigma_adm)
    s_ab = ap + bp
    disc = max(0.0, s_ab ** 2 - 4.0 * (ap * bp - A_req))
    delta = max(0.20, (-s_ab + math.sqrt(disc)) / 2.0)
    A = max(0.60, _arred_cm(ap + delta, 0.05))
    B = max(0.60, _arred_cm(bp + delta, 0.05))

    def _geom_e_lastro(A_m: float, B_m: float) -> tuple[float, float, float, float, float]:
        h_m = max(0.40, _arred_cm(max((A_m - ap) / 3.0, (B_m - bp) / 3.0), 0.05))
        h0_m = max(0.20, min(h_m, _arred_cm(h_m / 3.0, 0.05)))
        vol_base = A_m * B_m * h0_m
        vol_tronco = ((h_m - h0_m) / 3.0) * (A_m * B_m + ap * bp + math.sqrt(A_m * B_m * ap * bp))
        vol_c = vol_base + vol_tronco
        pp_c = vol_c * GAMA_CONC
        if Df_in > 1e-6:
            Df_ef = max(Df_in, h_m)
            vol_solo = max(0.0, A_m * B_m * Df_ef - vol_c - ap * bp * max(0.0, Df_ef - h_m))
            p_solo = vol_solo * g_solo
        else:
            p_solo = 0.0
        return h_m, h0_m, vol_c, pp_c, p_solo

    h, h0, vol_m3, pp_kN, peso_solo_kN = _geom_e_lastro(A, B)
    evals = []
    criterio_ultimo = 'Dimensão mínima'

    for _ in range(120):
        h, h0, vol_m3, pp_kN, peso_solo_kN = _geom_e_lastro(A, B)
        evals = [
            _avaliar_caso_solo(A, B, h, pp_kN, peso_solo_kN, c, sigma_adm, permitir_descolamento)
            for c in lista_els
        ]
        falhas_arr = [ev for ev in evals if ev['falha_arranc']]
        falhas_exc = [ev for ev in evals if ev['falha_exc']]
        falhas_sol = [ev for ev in evals if ev['falha_solo']]
        if not falhas_arr and not falhas_exc and not falhas_sol:
            break

        if falhas_arr:
            criterio_ultimo = 'Arrancamento (vento)'
            if A < B - 1e-4:
                A = round(A + 0.05, 4)
            elif B < A - 1e-4:
                B = round(B + 0.05, 4)
            else:
                A = round(A + 0.05, 4)
                B = round(B + 0.05, 4)
        elif falhas_exc:
            criterio_ultimo = 'Excentricidade / Momento'
            ev_pior = min(falhas_exc, key=lambda x: x['frac'])
            rx = ev_pior['ex'] / A
            ry = ev_pior['ey'] / B
            if rx > 1.2 * ry:
                A = round(A + 0.05, 4)
                if A / B > 2.2:
                    B = round(B + 0.05, 4)
            elif ry > 1.2 * rx:
                B = round(B + 0.05, 4)
                if B / A > 2.2:
                    A = round(A + 0.05, 4)
            else:
                A = round(A + 0.05, 4)
                B = round(B + 0.05, 4)
        else:
            criterio_ultimo = 'Tensão no solo'
            ev_pior = max(falhas_sol, key=lambda x: x['sigma_max'])
            rx = ev_pior['ex'] / A
            ry = ev_pior['ey'] / B
            if rx > 1.5 * ry and A / B < 2.2:
                A = round(A + 0.05, 4)
            elif ry > 1.5 * rx and B / A < 2.2:
                B = round(B + 0.05, 4)
            else:
                A = round(A + 0.05, 4)
                B = round(B + 0.05, 4)

    ev_max_sig = max(evals, key=lambda x: x['sigma_max'])
    ev_min_frac = min(evals, key=lambda x: x['frac'])
    sigma_max = ev_max_sig['sigma_max']
    sigma_min = min(ev['sigma_min'] for ev in evals)
    area_comp_pct = round(ev_min_frac['frac'] * 100.0, 1)
    fs_list = [ev['fs_arranc'] for ev in evals if ev['fs_arranc'] is not None]
    fs_arranc_min = round(min(fs_list), 2) if fs_list else None
    any_falha_exc = any(ev['falha_exc'] for ev in evals)
    any_falha_arranc = any(ev['falha_arranc'] for ev in evals)
    comb_critica = (
        min((ev for ev in evals if ev['fs_arranc'] is not None), key=lambda x: x['fs_arranc'])['nome']
        if criterio_ultimo == 'Arrancamento (vento)' and fs_list
        else (ev_min_frac['nome'] if criterio_ultimo == 'Excentricidade / Momento' else ev_max_sig['nome'])
    )

    # Altura util e verificacao de compressao diagonal junto ao pilar (NBR 6118 §19.5.3.1 / §22.6.2)
    d = max(0.15, h - cob - 0.015)
    u0 = 2.0 * (ap + bp)
    alpha_v2 = max(0.5, 1.0 - fck / 250.0)
    if casos_elu:
        N_elu_max = max([max(0.0, float(c.get('N_kN', 0.0))) for c in casos_elu] + [1.0])
        VSd = N_elu_max
        evals_elu = [
            _avaliar_caso_solo(A, B, h, GAMA_F * pp_kN, GAMA_F * peso_solo_kN, c, 1e9, True)
            for c in casos_elu
        ]
        sigma_ref_d = max(
            [ev['sigma_max'] for ev in evals_elu if ev['sigma_max'] < 1e8]
            + [N_elu_max / (A * B)]
        )
    else:
        gama_est = 1.0 if esforcos_ja_elu else GAMA_F
        VSd = gama_est * N_max_pos
        sigma_ref_d = gama_est * max(sigma_max if sigma_max < 1e8 else 0.0, (N_max_pos + pp_kN) / (A * B))

    VRd2 = 0.27 * alpha_v2 * fcd_kPa * u0 * d
    razao_punc = VSd / max(VRd2, 1e-6)
    if razao_punc > 1.0:
        criterio_ultimo = 'Punção'
        while razao_punc > 1.0 and h < 1.80:
            h = round(h + 0.05, 4)
            d = h - cob - 0.015
            VRd2 = 0.27 * alpha_v2 * fcd_kPa * u0 * d
            razao_punc = VSd / max(VRd2, 1e-6)
        h0 = max(0.20, min(h, _arred_cm(h / 3.0, 0.05)))
        vol_m3 = A * B * h0 + ((h - h0) / 3.0) * (A * B + ap * bp + math.sqrt(A * B * ap * bp))

    # Momentos fletores na secao de referencia (0,15*a dentro do pilar)
    ca = (A - ap) / 2.0 + 0.15 * ap
    cb = (B - bp) / 2.0 + 0.15 * bp
    Md_x = sigma_ref_d * B * (ca ** 2) / 2.0  # kN.m (armadura paralela a A)
    Md_y = sigma_ref_d * A * (cb ** 2) / 2.0  # kN.m (armadura paralela a B)

    # Areas de aco (cm2)
    As_x_calc = (Md_x / max(0.85 * d * fyd_kPa, 1e-6)) * 1e4
    As_y_calc = (Md_y / max(0.85 * d * fyd_kPa, 1e-6)) * 1e4
    As_x_min = 0.0015 * B * h * 1e4
    As_y_min = 0.0015 * A * h * 1e4
    As_x = max(As_x_calc, As_x_min)
    As_y = max(As_y_calc, As_y_min)

    malha_x = _escolher_malha(As_x, B, cob)
    malha_y = _escolher_malha(As_y, A, cob)

    # Comprimentos com gancho vertical (h0 - cob) nas extremidades
    gancho_mm = max(120.0, (h0 - cob) * 1000.0)
    cx_mm = (A - 2.0 * cob) * 1000.0 + 2.0 * gancho_mm
    cy_mm = (B - 2.0 * cob) * 1000.0 + 2.0 * gancho_mm

    peso_n1 = malha_x['qtd'] * (cx_mm / 1000.0) * MASSA_ACO_KG_M[malha_x['bitola_mm']]
    peso_n2 = malha_y['qtd'] * (cy_mm / 1000.0) * MASSA_ACO_KG_M[malha_y['bitola_mm']]
    posicoes = [
        {
            'pos': 'N1', 'elem': nome, 'aco': aco, 'bitola_mm': malha_x['bitola_mm'],
            'qtd': malha_x['qtd'], 'espac_cm': malha_x['espac_cm'],
            'comp_unit_mm': round(cx_mm, 0), 'gancho_mm': round(gancho_mm, 0),
            'direcao': 'X', 'peso_kg': round(peso_n1, 2),
        },
        {
            'pos': 'N2', 'elem': nome, 'aco': aco, 'bitola_mm': malha_y['bitola_mm'],
            'qtd': malha_y['qtd'], 'espac_cm': malha_y['espac_cm'],
            'comp_unit_mm': round(cy_mm, 0), 'gancho_mm': round(gancho_mm, 0),
            'direcao': 'Y', 'peso_kg': round(peso_n2, 2),
        },
    ]

    avisos: list[str] = []
    if fs_arranc_min is not None:
        avisos.append(
            f'Arrancamento detectado (vento): FS = {fs_arranc_min:.2f} (mín. 1,50) '
            f'com lastro concreto + reaterro (Df = {Df_in:.2f} m). Detalhar espera/chumbadores.'
        )
    if area_comp_pct < 99.9:
        avisos.append(
            f'Descolamento parcial sob vento/momento: área comprimida mín. = {area_comp_pct:.0f}% '
            f'(mín. 67% — NBR 6122 §7.7.1).'
        )

    peso_aco = round(peso_n1 + peso_n2, 2)
    razao_solo = (sigma_max / sigma_adm) if sigma_max < 1e8 else 999.0
    razao = max(razao_solo, razao_punc, (1.5 / fs_arranc_min) if (fs_arranc_min and fs_arranc_min > 0) else 0.0)
    ok = (razao_solo <= 1.001) and (razao_punc <= 1.001) and (not any_falha_exc) and (not any_falha_arranc)

    return {
        'tipo': 'sapata',
        'nome': nome,
        'ok': bool(ok),
        'razao': round(razao, 3),
        'esforcos': {
            'N_kN': round(N_max_pos, 2),
            'N_arranc_kN': round(N_arranc_max, 2),
            'Mx_kNm': round(Mx_rep, 2),
            'My_kNm': round(My_rep, 2),
            'Fx_kN': round(Fx_rep, 2),
            'Fy_kN': round(Fy_rep, 2),
        },
        'pilar': {'ap_mm': round(ap * 1000.0, 0), 'bp_mm': round(bp * 1000.0, 0)},
        'geometria': {
            'A_mm': round(A * 1000.0, 0),
            'B_mm': round(B * 1000.0, 0),
            'h_mm': round(h * 1000.0, 0),
            'h0_mm': round(h0 * 1000.0, 0),
            'd_mm': round(d * 1000.0, 0),
            'cob_mm': round(cob * 1000.0, 0),
            'balanco_x_mm': round((A - ap) * 500.0, 0),
            'balanco_y_mm': round((B - bp) * 500.0, 0),
        },
        'verificacoes': {
            'sigma_adm_kPa': round(sigma_adm, 1),
            'sigma_max_kPa': round(min(sigma_max, 99999.0), 1),
            'sigma_min_kPa': round(sigma_min, 1),
            'razao_solo': round(razao_solo, 3),
            'area_comprimida_pct': area_comp_pct,
            'VSd_kN': round(VSd, 1),
            'VRd2_kN': round(VRd2, 1),
            'razao_puncao': round(razao_punc, 3),
            'Md_x_kNm': round(Md_x, 2),
            'Md_y_kNm': round(Md_y, 2),
            'peso_proprio_kN': round(pp_kN, 2),
            'peso_solo_kN': round(peso_solo_kN, 2),
            'Df_m': round(Df_in, 2),
            'FS_arrancamento': fs_arranc_min,
            'criterio_governante': criterio_ultimo,
            'comb_critica': comb_critica,
        },
        'armaduras': {
            'As_x_cm2': round(As_x, 2),
            'As_y_cm2': round(As_y, 2),
            'malha_x': malha_x,
            'malha_y': malha_y,
        },
        'posicoes': posicoes,
        'avisos': avisos,
        'volume_concreto_m3': round(vol_m3, 3),
        'peso_aco_kg': peso_aco,
        'taxa_aco_kg_m3': round(peso_aco / max(vol_m3, 1e-6), 1),
        'fck_mpa': fck,
        'aco': aco,
    }


def _layout_estacas(n: int, s: float) -> list[tuple[float, float]]:
    """Coordenadas locais (x, y) em m para blocos de 2 a 9 estacas."""
    if n == 2:
        return [(-s / 2.0, 0.0), (s / 2.0, 0.0)]
    if n == 3:
        h_tri = s * math.sqrt(3.0) / 2.0
        return [(-s / 2.0, -h_tri / 3.0), (s / 2.0, -h_tri / 3.0), (0.0, 2.0 * h_tri / 3.0)]
    if n == 4:
        return [(-s / 2.0, -s / 2.0), (s / 2.0, -s / 2.0), (s / 2.0, s / 2.0), (-s / 2.0, s / 2.0)]
    if n == 5:
        return [(-s / 2.0, -s / 2.0), (s / 2.0, -s / 2.0), (s / 2.0, s / 2.0), (-s / 2.0, s / 2.0), (0.0, 0.0)]
    if n == 6:
        return [(-s, -s / 2.0), (0.0, -s / 2.0), (s, -s / 2.0),
                (-s, s / 2.0), (0.0, s / 2.0), (s, s / 2.0)]
    if n == 8:
        return [(-s, -s), (0.0, -s), (s, -s), (-s, 0.0), (s, 0.0),
                (-s, s), (0.0, s), (s, s)]
    return [(i * s, j * s) for i in (-1.0, 0.0, 1.0) for j in (-1.0, 0.0, 1.0)]


def dimensionar_bloco_estacas(N_kN: float, Mx_kNm: float = 0.0, My_kNm: float = 0.0,
                              ap_mm: float = 250.0, bp_mm: float = 250.0,
                              cap_estaca_kN: float = 350.0, phi_estaca_mm: float = 300.0,
                              fck_mpa: float = 25.0, cob_mm: float = 40.0,
                              nome: str = 'BL1', aco: str = 'CA-50') -> dict:
    """Dimensiona bloco rigido sobre estacas por bielas e tirantes (NBR 6118 22.3 e 22.7).

    Bielas: junto ao pilar, limite de Blevot (alfa KR fcd); junto a estaca, no CCT ou CTT da NBR 6118 22.3.2.
    Altura: a menor (passo 5 cm) com a biela mais inclinada entre 45 e 55 graus que atende as tensoes.
    Estacas: o menor numero que atende capacidade e bielas.
    """
    N = max(1.0, abs(float(N_kN)))
    Mx = abs(float(Mx_kNm))
    My = abs(float(My_kNm))
    ap = max(0.14, float(ap_mm) / 1000.0)
    bp = max(0.14, float(bp_mm) / 1000.0)
    cap = max(50.0, float(cap_estaca_kN))
    phi = max(0.20, float(phi_estaca_mm) / 1000.0)
    fck = max(20.0, float(fck_mpa))
    cob = max(0.03, float(cob_mm) / 1000.0)
    fy_mpa = 500.0 if '50' in aco else (600.0 if '60' in aco else 250.0)
    fyd_kPa = (fy_mpa / GAMA_S) * 1000.0
    fcd_kPa = (fck / GAMA_C) * 1000.0

    s = max(3.0 * phi, 0.90)
    eb = max(phi, 0.25)

    alpha_v2 = 1.0 - fck / 250.0
    area_est = math.pi * phi ** 2 / 4.0
    tan_max = math.tan(math.radians(THETA_MAX_BIELA))

    def avaliar(n_est: int) -> dict:
        coords = _layout_estacas(n_est, s)
        xs, ys = [c[0] for c in coords], [c[1] for c in coords]
        # Bloco centrado no pilar: a estaca mais afastada tambem guarda eb ate a face (3 estacas: triangulo assimetrico)
        A = _arred_cm(2.0 * max(abs(x) for x in xs) + 2.0 * eb, 0.05)
        B = _arred_cm(2.0 * max(abs(y) for y in ys) + 2.0 * eb, 0.05)
        A, B = max(A, _arred_cm(ap + 0.30, 0.05)), max(B, _arred_cm(bp + 0.30, 0.05))
        proj = [math.hypot(*_apoio_biela(n_est, x, y, ap, bp)) for x, y in coords]
        r_max = max(proj)
        sum_x2, sum_y2 = sum(x ** 2 for x in xs), sum(y ** 2 for y in ys)
        lim_pilar = ALFA_BLEVOT.get(n_est, 2.10) * KR_BLEVOT * fcd_kPa
        lim_estaca = (0.72 if n_est == 2 else 0.60) * alpha_v2 * fcd_kPa      # fcd3 (CCT) ou fcd2 (CTT)
        # Altura inicial: biela a 45 graus, bloco rigido (h >= (a - ap)/3) e minimo construtivo
        h = _arred_cm(max(0.45 + cob + 0.10, r_max * math.tan(math.radians(THETA_MIN_BIELA)) + cob + 0.10,
                          (A - ap) / 3.0, (B - bp) / 3.0), 0.05)
        while True:
            d = h - cob - 0.10                         # embutimento da estaca + camada de barras (~10 cm)
            pp = A * B * h * GAMA_CONC
            cargas = [(N + pp) / n_est + (Mx * y / sum_y2 if sum_y2 > 1e-6 else 0.0)
                      + (My * x / sum_x2 if sum_x2 > 1e-6 else 0.0) for x, y in coords]
            theta = math.degrees(math.atan2(d, max(r_max, 1e-6)))
            # Acima de 55 graus a biela nao ganha resistencia: trava o angulo (tensoes e tirantes)
            sin2 = [math.sin(min(math.atan2(d, max(r, 1e-6)), math.radians(THETA_MAX_BIELA))) ** 2 for r in proj]
            sem_pp = [max(0.0, c - pp / n_est) for c in cargas]
            s_pil = GAMA_F * sum(r / q for r, q in zip(sem_pp, sin2)) / (ap * bp)
            s_est = GAMA_F * max(max(c, 0.0) / q for c, q in zip(cargas, sin2)) / area_est
            rz_pil, rz_est = s_pil / lim_pilar, s_est / lim_estaca
            if max(rz_pil, rz_est) <= 1.0 or theta >= THETA_MAX_BIELA:
                break
            h = round(h + 0.05, 4)
        razao = max(max(cargas) / cap, rz_pil, rz_est)
        return dict(n_est=n_est, coords=coords, A=A, B=B, h=h, d=d, vol=A * B * h, pp=pp, cargas=cargas, theta=theta,
                    r_max=r_max, sem_pp=sem_pp, s_pil=s_pil, s_est=s_est, lim_pilar=lim_pilar, lim_estaca=lim_estaca,
                    rz_pil=rz_pil, rz_est=rz_est, razao=razao, tracao=min(cargas) < -0.05 * cap)

    opcoes = [avaliar(n) for n in (2, 3, 4, 5, 6, 8, 9)]
    e = next((o for o in opcoes if o['razao'] <= 1.0 and not o['tracao']), None) or min(opcoes, key=lambda o: (o['tracao'], o['razao']))
    n_est, coords, A, B, h, d = (e[k] for k in ('n_est', 'coords', 'A', 'B', 'h', 'd'))
    vol, pp_kN, cargas, theta_deg = e['vol'], e['pp'], e['cargas'], e['theta']
    n_max, n_min = max(cargas), min(cargas)
    razao_est, razao_pilar_no, razao_est_no = n_max / cap, e['rz_pil'], e['rz_est']

    # Tirantes principais (horizontais), por faixa de estacas; d limitado ao da biela a 55 graus
    d_ef = min(d, e['r_max'] * tan_max) if e['r_max'] > 1e-6 else d
    tirantes = _tirantes_bloco(coords, [r * GAMA_F for r in e['sem_pp']], ap, bp, max(d_ef, 0.10), fyd_kPa, phi,
                               phi / 2.0 + eb - cob, fck)
    tirante = tirantes[0]
    R_td = tirante['T_faixa_kN'] * tirante['faixas']
    As_tir_cm2 = tirante['As_cm2']

    # Armadura de distribuicao: malha inferior nas 2 direcoes, 20 % da tracao em cada uma, alem dos tirantes
    if tirante['direcao'] == 'LADOS':                  # soma das componentes dos 3 lados cortados em cada direcao
        As_x, As_y = As_tir_cm2 / 3.0 * 1.5, As_tir_cm2 / 3.0 * math.sqrt(3.0)
    else:
        As_x, As_y = As_tir_cm2, (tirantes[1]['As_cm2'] if len(tirantes) > 1 else 0.0)
    dist_x = _escolher_malha(TAXA_DISTRIBUICAO * As_x, B, cob)
    dist_y = _escolher_malha(TAXA_DISTRIBUICAO * As_y, A, cob)

    # Armadura complementar: malha superior (20% As_tir) e estribos horizontais (pele)
    As_sup_cm2 = max(0.0015 * B * 0.25 * 1e4, 0.20 * As_tir_cm2)
    malha_sup = _escolher_malha(As_sup_cm2, B, cob, s_min_m=0.12, s_max_m=0.20)
    n_pele = max(2, math.floor((h - 0.20) / 0.20))

    # Barras de face a face, com ganchos nas duas pontas (12 cm nas malhas)
    comp_faixa_mm = {
        'X': (A - 2.0 * cob) * 1000.0,
        'Y': (B - 2.0 * cob) * 1000.0,
        'LADOS': (s + 2.0 * (eb - cob)) * 1000.0,
    }
    comp_t = [comp_faixa_mm[t['direcao']] + 2.0 * t['gancho_mm'] for t in tirantes]
    comp_sup_mm = (A - 2.0 * cob) * 1000.0 + 240.0     # distribuida na largura B: corre na direcao A
    comp_est_mm = 2.0 * ((A - 2.0 * cob) + (B - 2.0 * cob)) * 1000.0 + 200.0

    comp_dist = {'X': comp_faixa_mm['X'] + 240.0, 'Y': comp_faixa_mm['Y'] + 240.0}
    pesos_t = [t['qtd'] * (c / 1000.0) * MASSA_ACO_KG_M[t['bitola_mm']] for t, c in zip(tirantes, comp_t)]
    p5 = dist_x['qtd'] * comp_dist['X'] / 1000.0 * MASSA_ACO_KG_M[dist_x['bitola_mm']]
    p6 = dist_y['qtd'] * comp_dist['Y'] / 1000.0 * MASSA_ACO_KG_M[dist_y['bitola_mm']]
    p1 = sum(pesos_t)
    p2 = malha_sup['qtd'] * (comp_sup_mm / 1000.0) * MASSA_ACO_KG_M[malha_sup['bitola_mm']]
    p3 = n_pele * (comp_est_mm / 1000.0) * MASSA_ACO_KG_M[8.0]
    posicoes = [
        {'pos': 'N1', 'elem': nome, 'aco': aco, 'bitola_mm': tirante['bitola_mm'],
         'qtd': tirante['qtd'], 'faixas': tirante['faixas'], 'qtd_faixa': tirante['qtd_faixa'],
         'comp_unit_mm': round(comp_t[0], 0), 'gancho_mm': tirante['gancho_mm'],
         'direcao': 'TIRANTE_' + tirante['direcao'], 'peso_kg': round(pesos_t[0], 2)},
        {'pos': 'N2', 'elem': nome, 'aco': aco, 'bitola_mm': malha_sup['bitola_mm'],
         'qtd': malha_sup['qtd'], 'espac_cm': malha_sup['espac_cm'],
         'comp_unit_mm': round(comp_sup_mm, 0), 'direcao': 'SUP', 'peso_kg': round(p2, 2)},
        {'pos': 'N3', 'elem': nome, 'aco': aco, 'bitola_mm': 8.0,
         'qtd': int(n_pele), 'comp_unit_mm': round(comp_est_mm, 0), 'direcao': 'ESTRIBO', 'peso_kg': round(p3, 2)},
    ]
    if len(tirantes) > 1:
        t2 = tirantes[1]
        posicoes.append({'pos': 'N4', 'elem': nome, 'aco': aco, 'bitola_mm': t2['bitola_mm'], 'qtd': t2['qtd'],
                         'faixas': t2['faixas'], 'qtd_faixa': t2['qtd_faixa'],
                         'comp_unit_mm': round(comp_t[1], 0), 'gancho_mm': t2['gancho_mm'],
                         'direcao': 'TIRANTE_' + t2['direcao'], 'peso_kg': round(pesos_t[1], 2)})
    for p_nome, mal, dr, peso in (('N5', dist_x, 'X', p5), ('N6', dist_y, 'Y', p6)):
        posicoes.append({'pos': p_nome, 'elem': nome, 'aco': aco, 'bitola_mm': mal['bitola_mm'], 'qtd': mal['qtd'],
                         'espac_cm': mal['espac_cm'], 'comp_unit_mm': round(comp_dist[dr], 0), 'gancho_mm': 120.0,
                         'direcao': 'DISTRIB_' + dr, 'peso_kg': round(peso, 2)})
    avisos = []
    if n_est == 2 and Mx > 0.02 * N * s:
        avisos.append(f'Momento Mx = {Mx:.1f} kN.m, transversal as 2 estacas, nao e resistido pelo bloco: '
                      f'prever viga de travamento ou mais estacas.')
    if e['tracao'] or n_min < 0.0:
        avisos.append(f'Estaca tracionada ({n_min:.1f} kN): verificar o arrancamento e ancorar a armadura da estaca no topo do bloco.')
    if not all(t['detalhe_ok'] for t in tirantes):
        avisos.append('Tirante nao cabe em uma camada na faixa ou nao ancora sobre a estaca: aumentar o bloco ou o fck.')

    peso_aco = round(p1 + p2 + p3 + p5 + p6, 2)
    criterios = {'Capacidade da estaca': razao_est, 'Biela junto ao pilar': razao_pilar_no, 'Biela junto a estaca': razao_est_no}
    governa, razao = max(criterios.items(), key=lambda kv: kv[1])
    ok = razao <= 1.001 and theta_deg >= THETA_MIN_BIELA - 0.1 and not e['tracao'] and all(t['detalhe_ok'] for t in tirantes)

    return {
        'tipo': 'bloco',
        'nome': nome,
        'ok': bool(ok),
        'razao': round(razao, 3),
        'esforcos': {'N_kN': round(N, 2), 'Mx_kNm': round(Mx, 2), 'My_kNm': round(My, 2)},
        'pilar': {'ap_mm': round(ap * 1000.0, 0), 'bp_mm': round(bp * 1000.0, 0)},
        'geometria': {
            'A_mm': round(A * 1000.0, 0),
            'B_mm': round(B * 1000.0, 0),
            'h_mm': round(h * 1000.0, 0),
            'd_mm': round(d * 1000.0, 0),
            'cob_mm': round(cob * 1000.0, 0),
            'n_estacas': n_est,
            'phi_estaca_mm': round(phi * 1000.0, 0),
            'espac_estacas_mm': round(s * 1000.0, 0),
            'estacas_xy_mm': [[round(x * 1000.0, 0), round(y * 1000.0, 0)] for x, y in coords],
            'cargas_estacas_kN': [round(c, 1) for c in cargas],
        },
        'verificacoes': {
            'cap_estaca_kN': round(cap, 1),
            'N_est_max_kN': round(n_max, 1),
            'N_est_min_kN': round(n_min, 1),
            'razao_estaca': round(razao_est, 3),
            'theta_biela_graus': round(theta_deg, 1),
            'sigma_pilar_MPa': round(e['s_pil'] / 1000.0, 2),
            'sigma_estaca_MPa': round(e['s_est'] / 1000.0, 2),
            'sigma_lim_MPa': round(e['lim_pilar'] / 1000.0, 2),
            'sigma_lim_estaca_MPa': round(e['lim_estaca'] / 1000.0, 2),
            'criterio_governante': governa,
            'razao_no_pilar': round(razao_pilar_no, 3),
            'razao_no_estaca': round(razao_est_no, 3),
            'R_td_kN': round(R_td, 1),
            'peso_proprio_kN': round(pp_kN, 2),
        },
        'armaduras': {
            'As_tir_cm2': round(As_tir_cm2, 2),
            'tirante': tirante,
            'tirantes': tirantes,
            'malha_sup': malha_sup,
            'distribuicao': {'X': dist_x, 'Y': dist_y},
            'n_estribos_pele': int(n_pele),
        },
        'posicoes': posicoes,
        'avisos': avisos,
        'volume_concreto_m3': round(vol, 3),
        'peso_aco_kg': peso_aco,
        'taxa_aco_kg_m3': round(peso_aco / max(vol, 1e-6), 1),
        'fck_mpa': fck,
        'aco': aco,
    }


def _pilar_vertical(m, b) -> bool:
    a, z = m.nos.get(b.ni), m.nos.get(b.nf)
    return bool(a and z) and math.hypot(a.x - z.x, a.y - z.y) < 0.05 * max(abs(a.z - z.z), 1e-9)


def _dim_pilar_barra(m, bid: int) -> tuple[float, float]:
    """(ap_mm, bp_mm) da barra. Em pilar vertical, ap e a medida em X global e bp em Y global, pelos eixos
    locais da analise (b na direcao y local, h na direcao z local, com o giro beta)."""
    b = m.barras.get(int(bid))
    if not b:
        return 250.0, 250.0
    sec = m.secoes.get(b.secao)
    if not sec:
        return 250.0, 250.0
    meta = getattr(sec, 'meta', None) or {}
    if 'b_mm' in meta and 'h_mm' in meta:
        larg, alt = float(meta['b_mm']), float(meta['h_mm'])
    elif 'd_mm' in meta:
        larg = alt = float(meta['d_mm'])
    elif sec.dims and len(sec.dims) >= 2:
        larg, alt = max(200.0, float(sec.dims[1]) * 1000.0), max(200.0, float(sec.dims[0]) * 1000.0)
    elif sec.dims:
        larg = alt = max(200.0, float(sec.dims[0]) * 1000.0)
    else:
        return 250.0, 250.0
    if not _pilar_vertical(m, b):
        return larg, alt
    from ..elemento import eixos_locais
    a, z = m.nos[b.ni], m.nos[b.nf]
    R, _ = eixos_locais((a.x, a.y, a.z), (z.x, z.y, z.z), getattr(b, 'beta', 0.0) or 0.0)
    y_em_x = abs(float(R[1][0])) > abs(float(R[1][1]))
    return (larg, alt) if y_em_x else (alt, larg)


def _dim_pilar_no(m, nid: int) -> tuple[float, float]:
    """(ap_mm, bp_mm) do pilar ligado ao no de apoio (barra vertical primeiro)."""
    bs = [b for b in m.barras.values() if nid in (b.ni, b.nf) and m.secoes.get(b.secao)]
    bs.sort(key=lambda b: not _pilar_vertical(m, b))
    return _dim_pilar_barra(m, bs[0].id) if bs else (250.0, 250.0)


def _extrair_reacao_no(rec) -> tuple[float, float, float, float, float]:
    """Extrai (N_kN, Mx_kNm, My_kNm, Fx_kN, Fy_kN) da envoltoria de reacoes de um no."""
    def _ext_rec(r_item, idx_comp, chave):
        if isinstance(r_item, (list, tuple)) and len(r_item) > idx_comp:
            v = r_item[idx_comp]
            if isinstance(v, (list, tuple)) and len(v) >= 3:
                return float(v[0]), float(v[2])
        if isinstance(r_item, dict):
            v = r_item.get(chave)
            if v is None:
                return 0.0, 0.0
            if isinstance(v, (list, tuple)) and len(v) >= 3:
                return float(v[0]), float(v[2])
            if isinstance(v, dict):
                return float(v.get('min', 0.0)), float(v.get('max', 0.0))
            return float(v), float(v)
        return 0.0, 0.0

    fx_min, fx_max = _ext_rec(rec, 0, 'Rx')
    fy_min, fy_max = _ext_rec(rec, 1, 'Ry')
    rz_min, rz_max = _ext_rec(rec, 2, 'Rz')
    mx_min, mx_max = _ext_rec(rec, 3, 'Mx')
    my_min, my_max = _ext_rec(rec, 4, 'My')
    # Reacao de apoio vertical +Rz (para cima) -> compressao na fundacao
    N_kN = max(abs(rz_max), abs(rz_min), 1.0)
    Fx = max(abs(fx_min), abs(fx_max))
    Fy = max(abs(fy_min), abs(fy_max))
    Mx = max(abs(mx_min), abs(mx_max))
    My = max(abs(my_min), abs(my_max))
    return N_kN, Mx, My, Fx, Fy


def extrair_esforcos_barra_fundacao(m, ev_reacoes: dict | None, ev_barras: dict | None, barra_id: int) -> dict:
    """Extrai esforcos para fundacao a partir de uma barra/pilar clicada.

    Prioriza a reacao de apoio se a barra tocar um no apoiado (escolhendo o no de menor Z).
    Caso contrario, usa a envoltoria ELU da propria barra.
    """
    bid = int(barra_id)
    b = m.barras.get(bid)
    if b is None:
        raise ValueError(f'Barra {bid} nao encontrada no modelo')

    ap_mm, bp_mm = _dim_pilar_barra(m, bid)
    apoios_b = [nid for nid in (b.ni, b.nf) if nid in m.nos and any(m.nos[nid].apoio)]
    apoios_b.sort(key=lambda nid: m.nos[nid].z)

    ev_reacoes = ev_reacoes or {}
    if apoios_b:
        nid = apoios_b[0]
        rec = ev_reacoes.get(nid) or ev_reacoes.get(str(nid))
        if rec:
            N_kN, Mx, My, Fx, Fy = _extrair_reacao_no(rec)
            return {
                'fonte': 'apoio',
                'no': nid,
                'barra': bid,
                'secao': b.secao,
                'N_kN': round(N_kN, 2),
                'Mx_kNm': round(Mx, 2),
                'My_kNm': round(My, 2),
                'Fx_kN': round(Fx, 2),
                'Fy_kN': round(Fy, 2),
                'ap_mm': round(ap_mm, 0),
                'bp_mm': round(bp_mm, 0),
            }

    ev_barras = ev_barras or {}
    eb = ev_barras.get(bid) or ev_barras.get(str(bid))
    if not eb:
        raise ValueError(f'Sem esforcos calculados para a barra {bid}')

    def _amax(chave: str) -> float:
        v = eb.get(chave)
        if not v or len(v) < 3:
            return 0.0
        return max(abs(float(v[0])), abs(float(v[2])))

    nid_ref = min((b.ni, b.nf), key=lambda nid: m.nos[nid].z if nid in m.nos else 0.0)
    return {
        'fonte': 'barra',
        'no': nid_ref,
        'barra': bid,
        'secao': b.secao,
        'N_kN': round(max(_amax('N'), 1.0), 2),
        'Mx_kNm': round(_amax('Mz'), 2),
        'My_kNm': round(_amax('My'), 2),
        'Fx_kN': round(_amax('Vz'), 2),
        'Fy_kN': round(_amax('Vy'), 2),
        'ap_mm': round(ap_mm, 0),
        'bp_mm': round(bp_mm, 0),
    }


def _dimensionar_um(tipo: str, N_kN: float, Mx: float, My: float, Fx: float, Fy: float,
                    ap_mm: float, bp_mm: float, sigma_adm: float, cap_est: float,
                    phi_est: float, fck: float, cob: float, nome: str,
                    Df_m: float = 0.0, gamma_solo: float = GAMA_SOLO_PADRAO,
                    permitir_descolamento: bool = True,
                    casos_els: list[dict] | None = None,
                    casos_elu: list[dict] | None = None,
                    esforcos_ja_elu: bool = False) -> dict:
    if tipo == 'bloco':
        return dimensionar_bloco_estacas(
            N_kN, Mx, My, ap_mm, bp_mm,
            cap_estaca_kN=cap_est, phi_estaca_mm=phi_est,
            fck_mpa=fck, cob_mm=cob, nome=nome,
        )
    return dimensionar_sapata(
        N_kN, Mx, My, Fx, Fy, ap_mm, bp_mm,
        sigma_adm_kPa=sigma_adm, fck_mpa=fck, cob_mm=cob, nome=nome,
        Df_m=Df_m, gamma_solo_kN_m3=gamma_solo,
        permitir_descolamento=permitir_descolamento,
        casos_els=casos_els, casos_elu=casos_elu,
        esforcos_ja_elu=esforcos_ja_elu,
    )


def _resumo_fundacoes(tipo: str, itens: list[dict], sigma_adm: float, cap_est: float, fck: float) -> dict:
    vol_tot = round(sum(it['volume_concreto_m3'] for it in itens), 3)
    peso_tot = round(sum(it['peso_aco_kg'] for it in itens), 2)
    n_ok = sum(1 for it in itens if it['ok'])
    return {
        'tipo': tipo,
        'fundacoes': itens,
        'resumo': {
            'total': len(itens),
            'n_ok': n_ok,
            'n_reprovadas': len(itens) - n_ok,
            'volume_concreto_m3': vol_tot,
            'peso_aco_kg': peso_tot,
            'taxa_media_kg_m3': round(peso_tot / max(vol_tot, 1e-6), 1) if vol_tot else 0.0,
            'sigma_adm_kPa': sigma_adm,
            'cap_estaca_kN': cap_est,
            'fck_mpa': fck,
        },
    }


def dimensionar_fundacoes_modelo(m, ev_reacoes: dict | None, opcoes: dict | None = None,
                                 ev_barras: dict | None = None,
                                 an=None, combs_els: list[str] | None = None,
                                 combs_elu: list[str] | None = None,
                                 ev_reacoes_els: dict | None = None) -> dict:
    """Dimensiona automaticamente fundacoes para todos os nos de apoio do modelo,
    para uma barra especifica (`opcoes['barra_id']`) ou com esforcos manuais (`opcoes['esforcos_manuais']`).

    Quando `an` e `combs_els` sao fornecidos, verifica cada sapata combinacao por combinacao
    simultanea em ELS (solo, area comprimida e arrancamento) e ELU (puncao e armadura).
    """
    op = dict(opcoes or {})
    tipo = str(op.get('tipo') or 'sapata').lower()
    sigma_adm = float(op.get('sigma_adm_kPa') or 200.0)
    cap_est = float(op.get('cap_estaca_kN') or 350.0)
    phi_est = float(op.get('phi_estaca_mm') or 300.0)
    fck = float(op.get('fck_mpa') or 25.0)
    cob = float(op.get('cob_mm') or 40.0)
    Df_m = float(op['Df_m']) if op.get('Df_m') is not None else 1.2
    gamma_solo = float(op['gamma_solo_kN_m3']) if op.get('gamma_solo_kN_m3') is not None else GAMA_SOLO_PADRAO
    permitir_desc = bool(op.get('permitir_descolamento', True))

    ev_reacoes = ev_reacoes or {}
    ev_els_ou_elu = ev_reacoes_els if ev_reacoes_els else ev_reacoes
    manuais = op.get('esforcos_manuais')
    if isinstance(manuais, dict):
        bid = manuais.get('barra_id')
        nid = manuais.get('no')
        nome = str(manuais.get('nome') or (f'BL-B{bid}' if tipo == 'bloco' and bid is not None else (f'S-B{bid}' if bid is not None else ('BL1' if tipo == 'bloco' else 'S1'))))
        ap_mm = float(manuais.get('ap_mm') or 250.0)
        bp_mm = float(manuais.get('bp_mm') or 250.0)
        nid_int = int(nid) if nid is not None else 0
        usar_comb = bool(manuais.get('usar_combinacoes_simultaneas')) and an is not None and bool(combs_els) and nid_int in (m.nos if m else {})
        c_els = extrair_casos_simultaneos_no(an, combs_els, nid_int, m=m) if usar_comb else None
        c_elu = extrair_casos_simultaneos_no(an, combs_elu, nid_int, m=m) if (usar_comb and combs_elu) else None
        res = _dimensionar_um(
            tipo,
            float(manuais.get('N_kN') or 1.0),
            float(manuais.get('Mx_kNm') or 0.0),
            float(manuais.get('My_kNm') or 0.0),
            float(manuais.get('Fx_kN') or 0.0),
            float(manuais.get('Fy_kN') or 0.0),
            ap_mm, bp_mm, sigma_adm, cap_est, phi_est, fck, cob, nome,
            Df_m=Df_m, gamma_solo=gamma_solo, permitir_descolamento=permitir_desc,
            casos_els=c_els or None, casos_elu=c_elu or None,
            esforcos_ja_elu=bool(manuais.get('esforcos_ja_elu', False)),
        )
        res['no'] = nid_int
        if bid is not None:
            res['barra'] = int(bid)
        if manuais.get('fonte'):
            res['fonte'] = str(manuais['fonte'])
        no_obj = m.nos.get(res['no']) if m else None
        res['coord_m'] = [round(no_obj.x, 3), round(no_obj.y, 3), round(no_obj.z, 3)] if no_obj else [0.0, 0.0, 0.0]
        return _resumo_fundacoes(tipo, [res], sigma_adm, cap_est, fck)

    if op.get('barra_id') is not None:
        ef = extrair_esforcos_barra_fundacao(m, ev_els_ou_elu, ev_barras, int(op['barra_id']))
        nome = f'BL-B{ef["barra"]}' if tipo == 'bloco' else f'S-B{ef["barra"]}'
        c_els = extrair_casos_simultaneos_no(an, combs_els, ef['no'], m=m) if (ef['fonte'] == 'apoio' and an is not None and combs_els) else None
        c_elu = extrair_casos_simultaneos_no(an, combs_elu, ef['no'], m=m) if (c_els and combs_elu) else None
        res = _dimensionar_um(
            tipo, ef['N_kN'], ef['Mx_kNm'], ef['My_kNm'], ef['Fx_kN'], ef['Fy_kN'],
            ef['ap_mm'], ef['bp_mm'], sigma_adm, cap_est, phi_est, fck, cob, nome,
            Df_m=Df_m, gamma_solo=gamma_solo, permitir_descolamento=permitir_desc,
            casos_els=c_els or None, casos_elu=c_elu or None,
            esforcos_ja_elu=(ef['fonte'] == 'barra'),
        )
        res['no'] = ef['no']
        res['barra'] = ef['barra']
        res['fonte'] = ef['fonte']
        no_obj = m.nos.get(ef['no'])
        res['coord_m'] = [round(no_obj.x, 3), round(no_obj.y, 3), round(no_obj.z, 3)] if no_obj else [0.0, 0.0, 0.0]
        return _resumo_fundacoes(tipo, [res], sigma_adm, cap_est, fck)

    apoios = [nid for nid, no in sorted(m.nos.items()) if any(no.apoio)]
    itens = []
    idx = 1

    for nid in apoios:
        no = m.nos[nid]
        rec = ev_els_ou_elu.get(nid) or ev_els_ou_elu.get(str(nid)) or {}
        c_els = extrair_casos_simultaneos_no(an, combs_els, nid, m=m) if (an is not None and combs_els) else None
        c_elu = extrair_casos_simultaneos_no(an, combs_elu, nid, m=m) if (c_els and combs_elu) else None
        if not rec and not c_els:
            continue
        N_kN, Mx, My, Fx, Fy = _extrair_reacao_no(rec) if rec else (1.0, 0.0, 0.0, 0.0, 0.0)
        ap_mm, bp_mm = _dim_pilar_no(m, nid)
        nome = f'BL{idx}' if tipo == 'bloco' else f'S{idx}'
        res = _dimensionar_um(
            tipo, N_kN, Mx, My, Fx, Fy, ap_mm, bp_mm,
            sigma_adm, cap_est, phi_est, fck, cob, nome,
            Df_m=Df_m, gamma_solo=gamma_solo, permitir_descolamento=permitir_desc,
            casos_els=c_els or None, casos_elu=c_elu or None,
            esforcos_ja_elu=(not c_els and ev_reacoes_els is None),
        )
        res['no'] = nid
        res['coord_m'] = [round(no.x, 3), round(no.y, 3), round(no.z, 3)]
        itens.append(res)
        idx += 1

    return _resumo_fundacoes(tipo, itens, sigma_adm, cap_est, fck)
