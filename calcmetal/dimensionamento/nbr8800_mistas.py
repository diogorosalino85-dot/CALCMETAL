"""
Dimensionamento de vigas mistas aco-concreto - ABNT NBR 8800:2024 Anexo L (era Anexo O na edicao de 2008).

Cobertura (viga I/W de alma cheia com laje macica ou com forma de aco incorporada / steel deck):
  - Largura efetiva, cada lado o menor entre L/8, metade da distancia a viga vizinha e a borda (L.2.2.1.1)
  - Conectores pino com cabeca (stud bolt): resistencia L.4.2.1 (Rg, Rp), quantidade, espacamento e filas L.4.3,
    limites L.4.1, L.4.4 e L.2.6.1, cargas concentradas L.4.3.1
  - Momento positivo: plastico, interacao completa ou parcial (L.2.3.1.1); elastico se 3,76 < h/tw/raiz(E/fy) <= 5,70
  - Grau de interacao minimo (L.2.3.1.1.2)
  - Construcao nao escorada: perfil isolado com peso proprio, concreto fresco e sobrecarga de construcao (L.2.3.2-a)
  - Tensao em servico na mesa inferior (L.2.3.2-b)
  - Cisalhamento longitudinal na laje e armadura de costura (L.1.3.4 a L.1.3.7)
  - Flechas por etapa, com longa duracao (razao modular x 3, L.1.2.1) e contraflecha (Anexo B)
Fora do escopo: vibracao do piso (Anexo I), dimensionamento da laje entre vigas (Anexo N / NBR 6118) e viga
mista resistindo a momento negativo com a armadura da laje (L.2.4): no apoio vale so o perfil de aco.

Unidades internas do CalcMetal: kN, m. Sufixos indicam as demais.
"""
from __future__ import annotations
import math
import numpy as np

from ..materiais import propriedades_concreto_mpa
from .. import secoes as S
from . import nbr8800

GAMA_A1 = 1.10
GAMA_C = 1.40
GAMA_S = 1.15
GAMA_CS = 1.25                 # L.4.2.1.1
E_ACO = 200000.0               # MPa
FUCS_PADRAO = 415.0            # MPa, aco do pino (AWS D1.1 tipo B)
FYS_COSTURA = 500.0            # MPa, CA-50
GAMA_G_CONSTR = 1.25           # Tabela 1, combinacao de construcao, permanentes agrupadas
GAMA_Q_CONSTR = 1.30           # Tabela 1, combinacao de construcao, demais variaveis
SC_CONSTR = 1.0                # kN/m2, sobrecarga de construcao adotada (editavel)
K_LONGA = 3.0                  # L.1.2.1: razao modular x 3
ALTURAS_STUD = (80, 100, 105, 120, 125, 135, 150, 155, 175, 200)      # mm apos a solda
BITOLAS = (6.3, 8.0, 10.0, 12.5, 16.0)
ESP_COSTURA = (250, 200, 175, 150, 125, 100)


# ------------------------------------------------------------------------------------------ resistencias
def resistencia_stud_kN(d_cs_mm: float = 19.0, fck_mpa: float = 25.0,
                        f_ucs_mpa: float = FUCS_PADRAO, Rg: float = 1.0, Rp: float = 0.75) -> float:
    """QRd (kN) de um pino com cabeca: menor entre 0,5 Acs raiz(fck Ec) e Rg Rp Acs fucs, / 1,25 (L.4.2.1.1).
    Rp = 0,75 para pino soldado direto no perfil (L.4.2.1.3-a)."""
    Acs = math.pi * d_cs_mm ** 2 / 4.0
    q1 = 0.5 * Acs * math.sqrt(fck_mpa * propriedades_concreto_mpa(fck_mpa)['Ecs']) / 1000.0
    q2 = Rg * Rp * Acs * f_ucs_mpa / 1000.0
    return min(q1, q2) / GAMA_CS


def eta_c(fck_mpa: float) -> float:
    """Coeficiente de fragilidade do concreto (L.1.3.4)."""
    return min(1.0, (40.0 / fck_mpa) ** (1.0 / 3.0)) if fck_mpa > 40.0 else 1.0


def _dims_i(sec_aco):
    d = list(sec_aco.dims or [])
    return tuple(d[:4]) if len(d) >= 4 else (0.25, 0.15, 0.01, 0.006)


def forcas_interacao(sec_aco, fy_mpa, bf_eff_mm, hf_mm, hc_mm, fck_mpa):
    """(Tad, Ccd) em kN: escoamento do perfil inteiro e esmagamento da laje acima da forma."""
    tc = max(0.01, (hf_mm - hc_mm) / 1000.0)
    return (sec_aco.A * fy_mpa / GAMA_A1 * 1000.0,
            0.85 * eta_c(fck_mpa) * fck_mpa / GAMA_C * 1000.0 * bf_eff_mm / 1000.0 * tc)


def momento_positivo_plastico_kNm(sec_aco, fy_mpa: float, bf_eff_mm: float, hf_mm: float,
                                  hc_mm: float, fck_mpa: float, eta_i: float = 1.0) -> dict:
    """MRd+ (kN.m) de viga mista compacta, interacao completa ou parcial (L.2.3.1.1.1). hf = altura total da laje."""
    fyd = fy_mpa / GAMA_A1 * 1000.0            # kN/m2
    d_a, bf_a, tf_a, tw_a = _dims_i(sec_aco)
    hc = hc_mm / 1000.0
    tc = max(0.01, (hf_mm - hc_mm) / 1000.0)
    Tad, Ccd = forcas_interacao(sec_aco, fy_mpa, bf_eff_mm, hf_mm, hc_mm, fck_mpa)
    eta_i = max(0.0, min(1.0, float(eta_i)))
    F_hd = min(Ccd, Tad)                       # interacao completa
    Q_hd = eta_i * F_hd                        # forca transferida pelos conectores
    a_c = min(tc, tc * Q_hd / max(Ccd, 1e-9))  # espessura comprimida (efetiva) da laje
    y_c = hc + tc - 0.5 * a_c                  # do topo do perfil ate a resultante no concreto
    Cad = 0.5 * (Tad - Q_hd)                   # compressao no perfil
    Af = bf_a * tf_a * fyd
    if Cad <= 1e-6 * Tad:
        MRd, lnp, yp = Tad * (d_a / 2.0 + y_c), 'laje', -(hc + tc - a_c)
    elif Cad <= Af:
        yp = Cad / (bf_a * fyd)
        MRd, lnp = Q_hd * y_c + Tad * d_a / 2.0 - Cad * yp, 'mesa superior'
    else:
        F_alma = Cad - Af
        yw = min(d_a - 2.0 * tf_a, F_alma / (tw_a * fyd))
        MRd, lnp, yp = Q_hd * y_c + Tad * d_a / 2.0 - Af * tf_a - F_alma * (2.0 * tf_a + yw), 'alma', tf_a + yw
    return {'MRd_pos_kNm': max(0.0, MRd), 'Tad_kN': Tad, 'Ccd_kN': Ccd, 'Fhd_kN': F_hd, 'Q_hd_kN': Q_hd,
            'eta_i': eta_i, 'a_c_mm': a_c * 1000.0, 'lnp': lnp, 'yp_mm': yp * 1000.0}


def homogeneizada(sec_aco, bf_eff_mm, hf_mm, hc_mm, alfa_e) -> dict:
    """Secao homogeneizada em aco (L.1.2.1): concreto tracionado e concreto dentro da forma desprezados."""
    d_a = _dims_i(sec_aco)[0]
    Aa, Ia, za = sec_aco.A, sec_aco.Iy, d_a / 2.0
    b, topo, base = bf_eff_mm / 1000.0 / alfa_e, d_a + hf_mm / 1000.0, d_a + hc_mm / 1000.0
    z0 = base
    for _ in range(60):                        # linha neutra dentro da laje: so a parte comprimida participa
        Ac = b * (topo - z0)
        z = (Aa * za + Ac * (topo + z0) / 2.0) / (Aa + Ac)
        novo = max(base, min(topo - 1e-4, z))
        if abs(novo - z0) < 1e-7:
            break
        z0 = novo
    t = topo - z0
    I = Ia + Aa * (z - za) ** 2 + b * t ** 3 / 12.0 + b * t * (topo - t / 2.0 - z) ** 2
    return {'I': I, 'z': z, 'Wi': I / z, 'Ws': I / (topo - z), 'alfa_e': alfa_e}


def grau_minimo(sec_aco, fy_mpa, Le_m, razao_M, escorada) -> float:
    """Grau de interacao minimo (L.2.3.1.1.2). Perfil com mesas iguais: rho = 0. O coeficiente de reducao do
    limite inferior 0,4 nao e aplicado (a favor da seguranca)."""
    rho = 0.0
    e0 = 1.0 - E_ACO / (580.0 * fy_mpa) * (0.75 - 0.45 * rho - (0.030 - 0.015 * rho) * Le_m)
    e0 = min(1.0, max(0.0, e0))
    return min(1.0, max(0.4 * (1.0 + 0.8 * rho), (1.0 if escorada else 0.85) * max(0.7, min(1.0, razao_M)) * e0))


# ------------------------------------------------------------------------------------------ conectores
def _altura_stud(d_cs, hf, hc):
    """Menor altura comercial que atende 4d (L.4.1) e 40 mm acima da forma (L.2.6.1-d), com cobrimento de 25 mm se couber."""
    lo = max(4.0 * d_cs, hc + 40.0 if hc > 0 else 0.0)
    for cob in (25.0, 10.0):
        for h in ALTURAS_STUD:
            if h >= lo - 1e-9 and h <= hf - cob:
                return float(h)
    return float(math.ceil(lo / 5.0) * 5)


def _rg_rp(tipo_laje, nervura, nf, bF, hc, favoravel):
    """Rg (L.4.2.1.2) e Rp (L.4.2.1.3)."""
    if tipo_laje == 'macica':
        return 1.0, 0.75
    if nervura == 'par':
        return (1.0 if bF / max(hc, 1.0) >= 1.5 else 0.85), 0.75
    return {1: 1.0, 2: 0.85}.get(nf, 0.70), (0.75 if favoravel else 0.60)


def _posicoes(L_mm, s, perp):
    """Linhas de pinos ao longo da viga (mm): simetricas na laje macica; uma por nervura no steel deck."""
    n = max(2, int(math.floor((L_mm - (s if perp else 100.0)) / s + 1e-9)) + 1)
    while n > 2 and (n - 1) * s > L_mm - 100.0:
        n -= 1
    x0 = (L_mm - (n - 1) * s) / 2.0
    return [x0 + k * s for k in range(n)]


def costura(fck_mpa, bfs_m, tc_m, SQ_kN, Lm_m, assim, tipo_laje, nervura, nf, st_mm, d_cs, h_cs, hc_mm) -> dict:
    """Cisalhamento longitudinal e armadura de costura (L.1.3.4 a L.1.3.6), por metro de viga.
    A forma de aco e desprezada (AF = 0) e nao se conta armadura longitudinal."""
    ec, fcd, fsd = eta_c(fck_mpa), fck_mpa / GAMA_C * 1000.0, FYS_COSTURA / GAMA_S * 1000.0
    fctd = 0.21 * fck_mpa ** (2.0 / 3.0) * 1000.0 / GAMA_C
    dch, st = 1.6 * d_cs / 1000.0, (st_mm / 1000.0 if nf > 1 else 0.0) * (nf - 1)
    hs = h_cs / 1000.0

    def sup(Ablc, Acv):
        v = max(0.0, (assim * SQ_kN - 0.85 * ec * fcd * Ablc) / Lm_m)
        return v, max(0.0, v - 0.6 * fctd * Acv) / fsd, 0.2 * ec * fcd * Acv
    v_a, As_a, max_a = sup(bfs_m * tc_m, 2.0 * tc_m)                         # secoes a-a (d-d, e-e)
    v, vmax, nome = v_a, max_a, 'a-a'
    if tipo_laje == 'macica':
        A_min = 0.002 * tc_m
        v_b, As_b, max_b = sup((st + dch) * hs, 2.0 * hs + st + dch)          # em volta dos pinos (b-b, c-c): 2 Ab
        Ab = max(As_b / 2.0, A_min)                                           # Ab: barra inferior, abaixo da cabeca do pino
        At = max(0.0, As_a / 2.0 - Ab)
        if v_b / max_b > v / vmax:
            v, vmax, nome = v_b, max_b, 'b-b' if nf > 1 else 'c-c'
    else:
        A_min = (0.001 if nervura == 'perp' else 0.002) * tc_m
        Ab, At = max(As_a / 2.0, A_min), 0.0                                  # malha acima da forma cruzando a viga

    def barra(A_m2):
        op = [(math.pi * phi ** 2 / 400.0 * 1000.0 / s, phi, s) for phi in BITOLAS for s in ESP_COSTURA]
        op = [o for o in op if o[0] >= A_m2 * 1e4 - 1e-9]
        op = [o for o in op if o[2] >= 150] or op                # espacamento folgado primeiro; depois o menor consumo
        return dict(zip(('As_cm2_m', 'phi_mm', 'esp_mm'), min(op))) if op else None

    def pronta(A_m2):                       # barra com ancoragem reta alem da mesa (NBR 6118 9.4.2: fbd = 2,25 fctd)
        x = barra(A_m2)
        if x:
            lb = x['phi_mm'] / 4.0 * fsd / (2.25 * fctd)
            x['comp_mm'] = math.ceil((bfs_m * 1000.0 + 2.0 * lb) / 50.0) * 50.0
        return x
    return {'v_Sd_kN_m': v, 'v_max_kN_m': vmax, 'superficie': nome, 'razao': v / vmax if vmax > 0 else 0.0,
            'As_inf_cm2_m': Ab * 1e4, 'As_sup_cm2_m': At * 1e4, 'As_min_cm2_m': A_min * 1e4, 'Lm_m': Lm_m,
            'inferior': pronta(Ab), 'superior': pronta(At) if At > 1e-9 else None,
            'posicao': 'inferior, abaixo da cabeça dos pinos' if tipo_laje == 'macica' else 'acima da fôrma, cruzando a viga'}


def _num(v):
    try:
        x = float(v)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


# ------------------------------------------------------------------------------------------ dimensionamento
def dimensionar_viga_mista(L_m: float, sec_aco, mat_aco, hf_mm: float, bf_mm: float,
                           hc_mm: float = 0.0, fck_mpa: float = 25.0,
                           M_pos_kNm: float = 0.0, M_neg_kNm: float = 0.0, V_max_kN: float = 0.0,
                           flecha_elastica_m: float = 0.0, I_tr_m4: float = 0.0,
                           tipo_laje: str = 'macica',
                           overrides: dict | None = None,
                           limite_flecha: float = 350.0, barra_id: int = 1, dados: dict | None = None) -> dict:
    """Dimensionamento completo de viga mista (NBR 8800:2024 Anexo L).

    overrides (campo "armadura" da barra): eta_i (numero, 'auto' = menor quantidade que atende, vazio = completa),
      stud_d_mm, stud_h_mm, stud_esp_mm, stud_nf (pinos por linha), escorada, contraflecha_mm, sc_constr_kNm2,
      nervura ('perp' | 'par'), passo_mm, bF_mm, pino_favoravel (Rp = 0,75 no steel deck).
    dados (da analise): lados [(m), (m)] do Mmax aos pontos de momento nulo, conc [(lado, dist. ao M nulo, M)],
      M_g1 (peso proprio, nominal), servico [(M antes, M depois da cura)], flechas(Ief, Ief_longa) -> lista,
      comp (comprimentos de flambagem do perfil na montagem), b1_mm, b2_mm (larguras efetivas), trib_m, borda_mm."""
    ov, dd = dict(overrides or {}), dict(dados or {})
    avisos: list[str] = []
    info: list[str] = []                    # observacoes que nao sao pendencia
    erros: list[str] = []
    fy = float(mat_aco.fy) / 1000.0 if mat_aco.fy > 0 else 345.0
    fyd = fy / GAMA_A1 * 1000.0
    d_a, bfs, tfs, tw = _dims_i(sec_aco)
    if tipo_laje != 'macica' or hc_mm > 0:
        tipo_laje = 'steel_deck'
    nervura = 'par' if ov.get('nervura') == 'par' else 'perp'
    perp = tipo_laje == 'steel_deck' and nervura == 'perp'
    L_mm = L_m * 1000.0
    L1, L2 = dd.get('lados') or (L_m / 2.0, L_m / 2.0)
    Lb_mm = L_mm
    if M_neg_kNm > 0.05 * M_pos_kNm > 0:                        # apoio com continuidade: distancia entre momentos nulos (L.2.2.2)
        Lb_mm = min(L_mm, (L1 + L2) * 1000.0)
    b1, b2 = _num(dd.get('b1_mm')), _num(dd.get('b2_mm'))
    if b1 is not None and b2 is not None:                       # L.2.2.1.1, cada lado
        b1, b2 = min(b1, Lb_mm / 8.0), min(b2, Lb_mm / 8.0)
        bef = b1 + b2
    else:
        bef = min(float(bf_mm), Lb_mm / 4.0)
        b1 = b2 = bef / 2.0
    assim = 2.0 * max(b1, b2) / max(b1 + b2, 1e-9)              # fator n de L.1.3.4
    escorada = bool(ov.get('escorada', False))
    tc_mm = hf_mm - hc_mm
    alfa_e = E_ACO / propriedades_concreto_mpa(fck_mpa)['Ecs']
    Ia, Wa = sec_aco.Iy, sec_aco.Iy / (d_a / 2.0)
    H1 = homogeneizada(sec_aco, bef, hf_mm, hc_mm, alfa_e)
    H3 = homogeneizada(sec_aco, bef, hf_mm, hc_mm, alfa_e * K_LONGA)
    lam, lp, lr = (d_a - 2 * tfs) / tw, 3.76 * math.sqrt(E_ACO / fy), 5.70 * math.sqrt(E_ACO / fy)
    if lam > lr:
        erros.append(f'Alma com h/tw = {lam:.0f} > {lr:.0f}: fora do Anexo L (L.1.1.2-c).')

    # ---- perfil isolado: montagem, apoio e cortante
    comp = dict(dd.get('comp') or {'Ly': L_m, 'Lz': L_m, 'Lt': L_m, 'Lb': L_m, 'Cb': 1.0})
    MRd_neg = nbr8800.resistencias(sec_aco, mat_aco, comp)['_flex_y'](1.0)['MRd']
    cc = dict(comp)
    if perp:                                                    # L.2.3.2-a: forma ligada a mesa contem o perfil
        cc.update(Lz=0.01, Lt=0.01, Lb=0.01)
    R_c = nbr8800.resistencias(sec_aco, mat_aco, cc)
    MRd_const, VRd = R_c['_flex_y'](1.0)['MRd'], R_c['VzRd']
    MaRd = nbr8800.resistencias(sec_aco, mat_aco, dict(comp, Lz=0.01, Lt=0.01, Lb=0.01))['_flex_y'](1.0)['MRd']
    trib = _num(dd.get('trib_m')) or bf_mm / 1000.0
    sc_c = _num(ov.get('sc_constr_kNm2'))
    sc_c = SC_CONSTR if sc_c is None else max(0.0, sc_c)
    if dados is None:
        M_g1 = 0.45 * M_pos_kNm / GAMA_G_CONSTR
        M_const = 0.0 if escorada else 0.45 * M_pos_kNm
    else:
        M_g1 = float(dd.get('M_g1') or 0.0)
        M_const = 0.0 if escorada else GAMA_G_CONSTR * M_g1 + GAMA_Q_CONSTR * sc_c * trib * L_m ** 2 / 8.0
    servico = dd.get('servico') or [(M_g1, max(0.0, M_pos_kNm / 1.4 - M_g1))]

    # ---- conectores: geometria
    d_cs = _num(ov.get('stud_d_mm')) or 19.0
    h_cs = _num(ov.get('stud_h_mm')) or _altura_stud(d_cs, hf_mm, hc_mm)
    passo = _num(ov.get('passo_mm')) or 274.0
    bF = _num(ov.get('bF_mm')) or 137.0
    st_mm = float(max(math.ceil(4.0 * d_cs / 10.0) * 10, 80))   # transversal, minimo 4 d (L.4.3.4)
    cabe = lambda nf: (nf - 1) * st_mm + d_cs + 50.0 <= bfs * 1000.0 + 1e-6 and (nf == 1 or d_cs <= 2.5 * tfs * 1000.0 + 1e-9)
    s_min = (4.0 if tipo_laje == 'steel_deck' else 6.0) * d_cs
    s_max = min(8.0 * hf_mm, 915.0) if perp else 8.0 * hf_mm    # L.4.3.3
    nf_ov = int(_num(ov.get('stud_nf')) or 0)
    nfs = [nf_ov] if nf_ov else [n for n in ((1, 2, 3) if perp else (1, 2)) if n == 1 or cabe(n)]
    s_ov = _num(ov.get('stud_esp_mm'))
    if perp:
        esp = [k * passo for k in range(max(1, int(s_max // passo)), 0, -1)]
        if s_ov:
            esp = [max(1, round(s_ov / passo)) * passo]
    else:
        esp = [float(s) for s in range(int(s_max // 10) * 10, int(math.ceil(s_min / 10.0)) * 10 - 1, -10)]
        if s_ov:
            esp = [s_ov]
    x_m = _num(dd.get('x_m'))
    x_m = L1 if x_m is None else x_m
    x0, x1 = x_m - L1, x_m + L2
    Le = L1 + L2
    F_hd = min(forcas_interacao(sec_aco, fy, bef, hf_mm, hc_mm, fck_mpa))

    alvo_txt = ov.get('eta_i')
    auto = isinstance(alvo_txt, str) and alvo_txt.strip().lower() == 'auto'
    alvo = 1.0 if auto else max(0.05, min(1.0, _num(alvo_txt) or 1.0))

    eta_nec = 1.0                                               # menor interacao com MRd >= MSd (n necessario em L.4.3.1)
    if dd.get('conc'):
        eta_nec = next((e / 50.0 for e in range(20, 51) if momento_positivo_plastico_kNm(
            sec_aco, fy, bef, hf_mm, hc_mm, fck_mpa, e / 50.0)['MRd_pos_kNm'] >= M_pos_kNm), 1.0)

    def layout(nf, s):
        ps = _posicoes(L_mm, s, perp)
        ne = nf * sum(1 for p in ps if x0 * 1000.0 - 1 <= p < x_m * 1000.0 - 1)
        nd = nf * sum(1 for p in ps if x_m * 1000.0 + 1 < p <= x1 * 1000.0 + 1)
        Rg, Rp = _rg_rp(tipo_laje, nervura, nf, bF, hc_mm, bool(ov.get('pino_favoravel')))
        q = resistencia_stud_kN(d_cs, fck_mpa, FUCS_PADRAO, Rg, Rp)
        lados = [n for n, Lx in ((ne, L1), (nd, L2)) if Lx > 1e-3] or [0]
        SQ = min(lados) * q
        eta = min(1.0, SQ / F_hd)
        conc = 0.0                                              # L.4.3.1: pinos entre a carga concentrada e o M nulo
        for lado, dist, M_P in dd.get('conc') or []:
            Lx = L1 if lado == 0 else L2
            if M_P > MaRd and M_pos_kNm > MaRd and dist > 0:
                nP = eta_nec * F_hd / q * (M_P - MaRd) / (M_pos_kNm - MaRd)
                nx = nf * sum(1 for p in ps if (x0 * 1e3 - 1 <= p <= (x0 + dist) * 1e3 + 1 if lado == 0 else (x1 - dist) * 1e3 - 1 <= p <= x1 * 1e3 + 1))
                conc = max(conc, nP / max(nx, 0.5))
        return dict(nf=nf, s=s, ps=ps, n=nf * len(ps), q=q, Rg=Rg, Rp=Rp, SQ=SQ, eta=eta, conc=conc, n_lado=min(lados))

    lim_m = L_m / limite_flecha if limite_flecha > 0 else 0.0
    cf_ov = max(0.0, _num(ov.get('contraflecha_mm')) or 0.0) / 1000.0

    def avaliar(y):
        eta = y['eta']
        r2 = math.sqrt(eta)
        Ief, Ief3 = Ia + r2 * (max(H1['I'], Ia) - Ia), Ia + r2 * (max(H3['I'], Ia) - Ia)
        Wef = Wa + r2 * (max(H1['Wi'], Wa) - Wa)
        mp = momento_positivo_plastico_kNm(sec_aco, fy, bef, hf_mm, hc_mm, fck_mpa, eta)
        MRd = mp['MRd_pos_kNm']
        if lam > lp:                                            # alma nao compacta: elastico (L.2.3.1.2)
            MRd = min(MRd, Wef * fyd, alfa_e * H1['Ws'] * 0.85 * eta_c(fck_mpa) * fck_mpa / GAMA_C * 1000.0)
        e_min = grau_minimo(sec_aco, fy, Le, M_pos_kNm / MRd if MRd > 0 else 1.0, escorada)
        ten = max((g / Wa + q / Wef) if not escorada else (g + q) / Wef for g, q in servico) / (fy * 1000.0)
        fl = None
        if dd.get('flechas'):
            for f in dd['flechas'](Ief, Ief3, escorada):
                cf = min(cf_ov, max(0.0, f['d1']))
                f = dict(f, contraflecha=cf, liquida=max(0.0, f['total'] - cf))
                if fl is None or f['liquida'] > fl['liquida']:
                    fl = f
            d_ef = fl['liquida'] if fl else 0.0
        else:
            d_ef = abs(flecha_elastica_m) * (I_tr_m4 or H1['I']) / max(Ief, 1e-12)
        rz = {'flexao positiva mista (M+/MRd+)': M_pos_kNm / MRd if MRd > 0 else 0.0,
              'cortante na alma (V/VRd)': V_max_kN / VRd if VRd > 0 else 0.0}
        if M_neg_kNm > max(1e-3, 0.005 * M_pos_kNm):
            rz['flexao negativa, so o perfil (M-/MRd-)'] = M_neg_kNm / MRd_neg if MRd_neg > 0 else 9.99
        if M_pos_kNm > 1e-3:
            rz['grau de interacao minimo (eta min/eta)'] = e_min / eta if eta > 0 else 9.99
            rz['tensao em servico na mesa inferior'] = ten
        if y['conc'] > 0:
            rz['conectores junto a carga concentrada'] = y['conc']
        if not escorada and M_const > 1e-3:
            rz['montagem, perfil isolado (nao escorada)'] = M_const / MRd_const if MRd_const > 0 else 9.99
        return dict(y, Ief=Ief, Ief3=Ief3, Wef=Wef, mp=mp, MRd=MRd, eta_min=e_min, flecha=d_ef, fl=fl, rz=rz,
                    rf=d_ef / lim_m if lim_m > 0 else 0.0)

    cands = [layout(nf, s) for nf in nfs for s in esp] or [layout(nfs[0], math.ceil(s_min / 10.0) * 10.0)]
    cands.sort(key=lambda y: (y['n'], y['nf']))
    fixas = ('cortante na alma (V/VRd)', 'montagem, perfil isolado (nao escorada)', 'flexao negativa, so o perfil (M-/MRd-)')
    def escolher(cs):
        """(arranjo avaliado, observacao, aviso) entre os candidatos, do menor para o maior numero de pinos."""
        if auto and not s_ov:                                   # menor quantidade que atende ao que depende dos pinos
            for y in cs:
                if y['eta'] >= 0.4 - 1e-9:
                    a = avaliar(y)
                    if a['rf'] <= 1.0 and all(v <= 1.0 for k, v in a['rz'].items() if k not in fixas):
                        return a, None, None
        ok = [y for y in cs if y['eta'] >= alvo - 1e-6 and y['conc'] <= 1.0]
        a = avaliar(ok[0] if ok else max(cs, key=lambda y: (round(y['eta'], 4), -y['n'])))
        obs = None if ok or s_ov or auto else f'Não cabem conectores para interação de {alvo * 100:.0f}%: o máximo nesta geometria é {a["eta"] * 100:.0f}%, usado no cálculo.'
        return a, obs, 'Aumentar os conectores não resolve: veja escoramento, contraflecha ou um perfil maior.' if auto and not s_ov else None

    Lm = max(0.1, min(x for x in (L1, L2) if x > 1e-3) if max(L1, L2) > 1e-3 else L_m / 2)
    calc_costura = lambda y, h: costura(fck_mpa, bfs, tc_mm / 1000.0, min(y['SQ'], F_hd), Lm, assim, tipo_laje, nervura, y['nf'], st_mm, d_cs, h, hc_mm)
    alturas = [h_cs]
    if tipo_laje == 'macica' and not _num(ov.get('stud_h_mm')):
        alturas += [float(h) for h in ALTURAS_STUD if h_cs < h <= hf_mm - 25.0]
    melhor = None                                               # laje esmagada em volta dos pinos: pino mais alto, depois 2 por linha
    for cs in ([cands] if tipo_laje != 'macica' or nf_ov else [cands, [y for y in cands if y['nf'] == 2]]):
        if not cs or (melhor and melhor[0] <= 1.0):
            continue
        esc = escolher(cs)
        for h in alturas:
            x = calc_costura(esc[0], h)
            if melhor is None or x['razao'] < melhor[0] - 1e-9:
                melhor = (x['razao'], esc, h, x)
            if x['razao'] <= 1.0:
                break
    _, (av, obs, av_txt), h_cs, cos = melhor
    if obs:
        info.append(obs)
    if av_txt:
        avisos.append(av_txt)
    s_cs, nf = av['s'], av['nf']
    for k in ('inferior', 'superior'):
        if cos[k]:
            x = cos[k]
            x['n'] = int(math.ceil(L_mm / x['esp_mm'])) + 1
            x['peso_kg'] = x['n'] * x['comp_mm'] / 1000.0 * x['phi_mm'] ** 2 * 0.00617

    # ---- verificacoes construtivas dos conectores
    if s_cs < s_min - 0.5:
        erros.append(f'Espaçamento dos pinos {s_cs:.0f} mm menor que o mínimo {s_min:.0f} mm (L.4.3.4).')
    if s_cs > s_max + 0.5:
        erros.append(f'Espaçamento dos pinos {s_cs:.0f} mm maior que o máximo {s_max:.0f} mm (L.4.3.3).')
    if h_cs < 4.0 * d_cs - 1e-6:
        erros.append(f'Altura do pino {h_cs:.0f} mm menor que 4 diâmetros = {4 * d_cs:.0f} mm (L.4.1).')
    if hf_mm - h_cs < 10.0 - 1e-6:
        erros.append(f'Cobrimento acima do pino de {hf_mm - h_cs:.0f} mm, menor que 10 mm (L.4.1).')
    elif hf_mm - h_cs < 25.0 - 1e-6:
        avisos.append(f'Cobrimento acima do pino de {hf_mm - h_cs:.0f} mm: em ambiente agressivo vale o da NBR 6118 (L.4.4.3).')
    if nf > 1 and d_cs > 2.5 * tfs * 1000.0 + 1e-6:
        erros.append(f'Pino Ø{d_cs:g} maior que 2,5 tf = {2500 * tfs:.0f} mm fora da linha da alma (L.4.4.1).')
    elif nf == 1 and d_cs > 2.5 * tfs * 1000.0 + 1e-6:
        avisos.append('Pinos exatamente sobre a alma: o diâmetro passa de 2,5 vezes a mesa (L.4.4.1).')
    if not cabe(nf) and nf > 1:
        erros.append(f'{nf} pinos por linha não cabem na mesa de {bfs * 1000:.0f} mm.')
    if tipo_laje == 'steel_deck':
        if hc_mm > 75.0 + 1e-6:
            erros.append(f'Nervura de {hc_mm:.0f} mm maior que 75 mm (L.2.6.1-a).')
        if tc_mm < 50.0 - 1e-6:
            erros.append(f'Concreto acima da fôrma de {tc_mm:.0f} mm, menor que 50 mm (L.2.6.1-e).')
        if h_cs < hc_mm + 40.0 - 1e-6:
            erros.append(f'O pino passa só {h_cs - hc_mm:.0f} mm da fôrma; o mínimo é 40 mm (L.2.6.1-d).')
        if d_cs > 19.0 + 1e-6:
            erros.append('Com steel deck o diâmetro máximo do pino é 19 mm (L.2.6.1-c).')
        if bF < 50.0 + (4.0 * d_cs * (nf - 1) if nervura == 'par' else 0.0) - 1e-6:
            erros.append(f'Nervura com largura média de {bF:.0f} mm, insuficiente para os pinos (L.2.6.1-b, L.2.6.3).')
    if M_neg_kNm > MRd_neg > 0:
        avisos.append('Momento negativo no apoio acima da resistência do perfil: se a ligação for flexível, rotule as pontas da viga; se for rígida, informe os travamentos (Lb) ou aumente o perfil.')
    if not escorada and M_const > MRd_const > 0:
        avisos.append('O perfil sozinho não resiste à montagem: escore a viga, informe travamentos (Lb) ou aumente o perfil.')
    borda = _num(dd.get('borda_mm'))
    laco = None
    if borda is not None and borda < 300.0:                     # L.1.3.7
        F = 0.5 * av['q'] * nf
        laco = {'borda_mm': borda, 'F_kN': F, 'As_cm2': F / (FYS_COSTURA / GAMA_S) * 10.0}
        if borda < 6.0 * d_cs:
            erros.append(f'Pino a {borda:.0f} mm da borda da laje; o mínimo é {6 * d_cs:.0f} mm (L.1.3.7).')
    razoes = av['rz']
    if M_pos_kNm > 1e-3:
        razoes['cisalhamento longitudinal na laje'] = cos['razao']
        if cos['razao'] > 1.0:
            avisos.append('Laje esmagada junto aos pinos: use pinos mais altos, 2 por linha ou uma laje mais espessa.')
        if cos['inferior'] is None or (cos['As_sup_cm2_m'] > 1e-6 and cos['superior'] is None):
            erros.append('Armadura de costura muito alta: aumente a laje ou reduza a largura colaborante.')
    if erros:
        razoes['disposicoes construtivas dos conectores'] = max(1.01, s_min / s_cs, s_cs / s_max)
    fl = av['fl']
    cf_sug = 0.0
    if fl and lim_m > 0 and fl['total'] > lim_m and fl['d1'] > 0:
        cf_sug = min(math.ceil((fl['total'] - lim_m) * 1000.0 / 5.0) * 5.0, math.floor(fl['d1'] * 1000.0))
        if av['rf'] > 1.0 and (fl['total'] * 1000.0 - cf_sug) <= lim_m * 1000.0 + 1e-6:
            avisos.append(f'Com contraflecha de {cf_sug:.0f} mm a flecha atende.')

    massa_aco = sec_aco.massa or sec_aco.A * 7850.0
    r = {
        'tipo_elem': 'viga_mista', 'barra': barra_id, 'perfil_aco': sec_aco.nome,
        'L_m': L_m, 'hf_mm': hf_mm, 'bf_mm': bf_mm, 'bf_eff_mm': bef, 'b1_mm': b1, 'b2_mm': b2, 'hc_mm': hc_mm, 'tc_mm': tc_mm,
        'fck_mpa': fck_mpa, 'fy_mpa': fy, 'tipo_laje': tipo_laje, 'nervura': nervura if tipo_laje == 'steel_deck' else None,
        'passo_mm': passo if tipo_laje == 'steel_deck' else None, 'bF_mm': bF if tipo_laje == 'steel_deck' else None, 'escorada': escorada,
        'eta_i': av['eta'], 'eta_min': av['eta_min'], 'interacao': 'auto' if auto else ('completa' if alvo >= 1.0 else 'manual'),
        'lnp': av['mp']['lnp'], 'a_c_mm': av['mp']['a_c_mm'], 'yp_mm': av['mp']['yp_mm'],
        'MRd_pos_kNm': av['MRd'], 'MRd_neg_kNm': MRd_neg, 'VRd_kN': VRd, 'MaRd_kNm': MaRd,
        'M_const_kNm': M_const, 'MRd_const_kNm': MRd_const, 'sc_constr_kNm2': sc_c, 'Lb_const_m': cc['Lb'], 'trib_m': trib,
        'Tad_kN': av['mp']['Tad_kN'], 'Ccd_kN': av['mp']['Ccd_kN'], 'Fhd_kN': F_hd, 'Q_hd_kN': av['mp']['Q_hd_kN'],
        'Q_Rd_stud_kN': av['q'], 'Rg': av['Rg'], 'Rp': av['Rp'],
        'stud_d_mm': d_cs, 'stud_h_mm': h_cs, 'stud_esp_mm': round(s_cs), 'stud_nf': nf, 'stud_st_mm': st_mm if nf > 1 else 0.0,
        'n_studs_meia': av['n_lado'], 'n_studs_total': av['n'], 'pos_studs_mm': [round(p) for p in av['ps']],
        's_min_mm': s_min, 's_max_mm': s_max, 'costura': cos, 'laco': laco, 'erros': erros,
        'Lado1_m': L1, 'Lado2_m': L2, 'alfa_e': alfa_e,
        'I_a_m4': Ia, 'I_tr_m4': H1['I'], 'I_tr3_m4': H3['I'], 'I_ef_m4': av['Ief'], 'I_ef3_m4': av['Ief3'], 'W_ef_m3': av['Wef'], 'W_a_m3': Wa,
        'flecha_ef_m': av['flecha'], 'limite_m': lim_m or 1e9, 'L_lim': limite_flecha, 'razao_flecha': av['rf'],
        'flechas': {k: (v * 1000.0 if isinstance(v, float) else v) for k, v in fl.items()} if fl else None,
        'contraflecha_mm': min(cf_ov, fl['d1']) * 1000.0 if fl else cf_ov * 1000.0, 'contraflecha_sugerida_mm': cf_sug,
        'volume_laje_m3': trib * (hf_mm - 0.5 * hc_mm) / 1000.0 * L_m, 'peso_aco_kg': massa_aco * L_m,
        'M_pos_kNm': M_pos_kNm, 'M_neg_kNm': M_neg_kNm, 'V_max_kN': V_max_kN, 'M_g1_kNm': M_g1,
        'razoes': razoes, 'avisos': erros + avisos, 'observacoes': info,
    }
    r['memoria'] = memoria(r)
    return r


def memoria(r) -> list:
    """Memoria de calculo resumida: [[titulo, [[grandeza, valor, item da norma], ...]], ...]."""
    f = lambda v, n=1: f'{v:.{n}f}'.replace('.', ',')
    c, fl = r['costura'], r['flechas']
    dk = r['tipo_laje'] == 'steel_deck'
    out = [
        ['Largura efetiva e materiais', [
            ['b de cada lado = menor entre L/8, meia distância e borda', f'{f(r["b1_mm"], 0)} + {f(r["b2_mm"], 0)} = {f(r["bf_eff_mm"], 0)} mm', 'L.2.2.1.1'],
            ['Concreto acima da fôrma' if dk else 'Espessura da laje', f'{f(r["tc_mm"], 0)} mm, C{f(r["fck_mpa"], 0)}', 'L.2.3.1.1'],
            ['Razão modular E/Ec (longa duração: ×3)', f(r['alfa_e'], 2), 'L.1.2.1']]],
        ['Conectores', [
            ['Pino com cabeça', f'Ø{f(r["stud_d_mm"], 0)} × {f(r["stud_h_mm"], 0)} mm, fucs = {FUCS_PADRAO:.0f} MPa', 'L.4.1'],
            ['QRd = menor entre 0,5 Acs √(fck Ec) e Rg Rp Acs fucs, ÷ 1,25', f'{f(r["Q_Rd_stud_kN"])} kN (Rg = {f(r["Rg"], 2)}, Rp = {f(r["Rp"], 2)})', 'L.4.2.1'],
            ['Aa fyd  |  0,85 ηc fcd b tc', f'{f(r["Tad_kN"], 0)}  |  {f(r["Ccd_kN"], 0)} kN', 'L.2.3.1.1'],
            ['Força para interação completa Fhd', f'{f(r["Fhd_kN"], 0)} kN', 'L.2.3.1.1.2'],
            ['Pinos entre Mmáx e M nulo', f'{r["n_studs_meia"]} × {f(r["Q_Rd_stud_kN"])} = {f(r["n_studs_meia"] * r["Q_Rd_stud_kN"], 0)} kN', 'L.4.3.1'],
            ['Grau de interação η (mínimo)', f'{f(r["eta_i"], 2)} ({f(r["eta_min"], 2)})', 'L.2.3.1.1.2'],
            ['Disposição', f'{r["n_studs_total"]} pinos: {r["stud_nf"]} por linha a cada {f(r["stud_esp_mm"], 0)} mm (de {f(r["s_min_mm"], 0)} a {f(r["s_max_mm"], 0)})', 'L.4.3.3 e L.4.3.4']]],
        ['Resistência', [
            ['Linha neutra plástica', r['lnp'], 'L.2.3.1.1.1'],
            ['MSd / MRd positivo', f'{f(r["M_pos_kNm"])} / {f(r["MRd_pos_kNm"])} kN·m', 'L.2.3.1.1.1'],
            ['VSd / VRd', f'{f(r["V_max_kN"])} / {f(r["VRd_kN"])} kN', 'L.3.1'],
            ['Montagem', 'escorada: não se aplica' if r['escorada'] else
             f'{f(r["M_const_kNm"])} / {f(r["MRd_const_kNm"])} kN·m (1,25 G + 1,30 × {f(r["sc_constr_kNm2"], 2)} kN/m²; ' + ('perfil contido pela fôrma)' if r['Lb_const_m'] < 0.05 else f'Lb = {f(r["Lb_const_m"], 2)} m)'), 'L.2.3.2-a']]],
        ['Laje sobre a viga', [
            ['Cisalhamento longitudinal νSd / νRd,máx', f'{f(c["v_Sd_kN_m"], 0)} / {f(c["v_max_kN_m"], 0)} kN/m (superfície {c["superficie"]})', 'L.1.3.4'],
            ['Armadura de costura ' + c['posicao'], f'{f(c["As_inf_cm2_m"], 2)} cm²/m (mínimo {f(c["As_min_cm2_m"], 2)})', 'L.1.3.5 e L.1.3.6']]],
    ]
    if fl:
        out.append(['Flechas (mm)', [
            ['Inércias Ia | Ief | Ief longa duração', f'{f(r["I_a_m4"] * 1e8, 0)} | {f(r["I_ef_m4"] * 1e8, 0)} | {f(r["I_ef3_m4"] * 1e8, 0)} cm⁴', 'L.1.2.2'],
            ['Peso próprio e concreto fresco' + (' (viga escorada, seção mista)' if r['escorada'] else ' (só o perfil)'), f(fl['g1']), 'L.1.2.3'],
            ['Demais permanentes', f(fl['g2']), ''], ['Longa duração das permanentes', f(fl['longa']), 'L.1.2.1'], ['Variáveis', f(fl['var']), ''],
            *([['Contraflecha', '−' + f(fl['contraflecha']), 'B.3.2']] if fl['contraflecha'] > 0.05 else []),
            ['Total / limite', f'{f(fl["liquida"])} / {f(r["limite_m"] * 1000.0) if r["razao_flecha"] else "não verificada"}', 'Tabela B.1']]])
    return out


# ------------------------------------------------------------------------------------------ viga no modelo
def _vertical(m, b):
    a, c = m.nos[b.ni], m.nos[b.nf]
    v = np.array([c.x - a.x, c.y - a.y, c.z - a.z])
    return abs(v[2]) > 0.9 * np.linalg.norm(v)


def _caso_pp(an):
    """Caso usado para reconhecer apoios: peso proprio; sem ele, o primeiro caso."""
    m = an.m
    return m.caso_peso_proprio or (m.casos[0] if m.casos else None)


def cadeia(an, b):
    """Barras que formam a mesma viga: [(barra, invertida)]. A viga e dividida em barras pelos nos onde outras
    vigas chegam; ela so termina em apoio, pilar, rotula, mudanca de secao ou de direcao, ou em no onde outra
    barra a sustenta (reacao para cima no peso proprio)."""
    m = an.m
    mapa = an.__dict__.setdefault('_viz_mistas', {})
    if not mapa:
        for x in m.barras.values():
            for n in (x.ni, x.nf):
                mapa.setdefault(n, []).append(x)
    pp = _caso_pp(an)

    def direcao(x, de):
        a, c = (m.nos[x.ni], m.nos[x.nf]) if de == x.ni else (m.nos[x.nf], m.nos[x.ni])
        v = np.array([c.x - a.x, c.y - a.y, c.z - a.z])
        return v / np.linalg.norm(v)

    def declive(x, n):                       # dM/dx (M > 0 = traciona embaixo) saindo do no n
        e = an.caso(pp).esforcos(x.id, 41)
        M, xs = -e['My'], e['x']
        return (M[1] - M[0]) / (xs[1] - xs[0]) if n == x.ni else (M[-2] - M[-1]) / (xs[1] - xs[0])

    def segue(x, n):
        no = m.nos[n]
        if any(no.apoio) or any(no.molas) or (x.lib_f if n == x.nf else x.lib_i)[4]:
            return None
        if any(_vertical(m, y) and min(m.nos[y.ni].z, m.nos[y.nf].z) < no.z - 1e-6 for y in mapa[n]):
            return None
        d = direcao(x, x.ni if n == x.nf else x.nf)
        for y in mapa[n]:
            if y.id == x.id or y.secao != x.secao or y.material != x.material or (y.lib_i if n == y.ni else y.lib_f)[4]:
                continue
            if float(np.dot(d, direcao(y, n))) > 0.9995:
                if pp:
                    s1, s2 = declive(x, n), declive(y, n)
                    if s1 + s2 > 1e-3 * (abs(s1) + abs(s2)) + 1e-6:         # soma dos declives > 0: reacao para cima
                        return None
                return y
        return None
    lado = {0: [], 1: []}
    for k, n0 in ((0, b.ni), (1, b.nf)):
        x, n, vis = b, n0, {b.id}
        while True:
            y = segue(x, n)
            if y is None or y.id in vis:
                break
            vis.add(y.id)
            lado[k].append((y, (y.ni == n) if k == 0 else (y.nf == n)))
            x, n = y, (y.nf if y.ni == n else y.ni)
    return list(reversed(lado[0])) + [(b, False)] + lado[1]


def _emendar(ident, comps):
    x, desl = [], 0.0
    for L in comps:
        x.append(desl + np.linspace(0.0, L, 41))
        desl += L
    return np.concatenate(x)


def _flecha_corda(x, kEI):
    """Deslocamento (positivo para baixo) em relacao a corda, integrando M (kN.m, positivo embaixo): devolve w.EI."""
    dx = np.diff(x)
    ci = lambda y: np.concatenate(([0.0], np.cumsum(0.5 * (y[1:] + y[:-1]) * dx)))
    w = ci(ci(kEI))
    return w[-1] * x / x[-1] - w


def _psi2(info):
    from ..acoes import PSI
    p = info.get('psi') or PSI.get(str(info.get('categoria', '')).lower()) or (0, 0, 0)
    return float(p[2])


def verificar_barra(an, b, sec, mat, elu, els, n, comp, L, balanco, funcao, lim) -> dict:
    """Verifica (NBR 8800:2024 Anexo L) a viga mista a que a barra pertence. Barras da mesma viga dao o mesmo resultado."""
    m, bid = an.m, b.id
    meta = sec.meta or {}
    sec_aco = S.por_nome(meta['perfil_aco'])
    base = {'barra': bid, 'perfil': sec.nome, 'norma': 'NBR 8800 (Mista)', 'L': L, 'comp': comp, 'funcao': funcao}
    if len(sec_aco.dims or []) < 4 or sec_aco.tipo in ('Ue', 'U', 'Ze', 'Z', 'Cr', 'L', 'CA', 'BOX', 'CU', 'TR', 'ULAM', 'LLM', 'WT'):
        return dict(base, erro=f'Viga mista exige perfil I ou W; "{sec_aco.nome}" não é aceito (Anexo L).')
    hf, bf = float(meta.get('hf_mm', 120.0)), float(meta.get('bf_mm', 1500.0))
    hc, fck = float(meta.get('hc_mm', 0.0)), float(meta.get('fck_mpa', 25.0))
    ov, geo = dict(getattr(b, 'armadura', None) or {}), dict(getattr(b, 'mista', None) or {})
    mat_aco = mat
    if getattr(mat, 'tipo', 'aco') != 'aco' or mat.fy <= 0:     # material de concreto por engano: aco padrao
        from ..materiais import material as get_mat
        mat_aco = get_mat('ASTM A572 GR50')

    # ---- viga inteira e diagramas
    cad = cadeia(an, b)
    lider = min(x.id for x, _ in cad)
    ref = m.barras[lider]
    if len(cad) > 1:
        ov, geo = dict(getattr(ref, 'armadura', None) or {}) or ov, dict(getattr(ref, 'mista', None) or {}) or geo
    ov = {'nervura': meta.get('nervura'), **(geo.get('cfg') or {}), **ov}      # padrao da laje; o que foi editado na viga prevalece
    comps = [float(an.barras_calc[x.id].L) for x, _ in cad]
    Lv = float(sum(comps))
    xs = _emendar(cad, comps)
    ini = float(sum(comps[:[x.id for x, _ in cad].index(bid)]))

    def diag(res):                          # M positivo traciona a mesa inferior
        p = []
        for x, inv in cad:
            M = -np.asarray(res.esforcos(x.id, 41)['My'])
            p.append(M[::-1] if inv else M)
        return np.concatenate(p)

    M_pos = M_neg = V_max = 0.0
    comb_m = comb_v = comb_n = elu[0] if elu else ''
    x_m, M_gov = Lv / 2.0, None
    for nome in elu:
        r_c = an.resultado(nome)
        M = diag(r_c)
        i = int(np.argmax(M))
        if M[i] > M_pos + 1e-9:
            M_pos, comb_m, x_m, M_gov = float(M[i]), nome, float(xs[i]), M
        if -float(M.min()) > M_neg:
            M_neg, comb_n = -float(M.min()), nome
        v = max(float(np.abs(r_c.esforcos(x.id, 41)['Vz']).max()) for x, _ in cad)
        if v > V_max:
            V_max, comb_v = v, nome
    x0, x1 = 0.0, Lv
    if M_gov is not None:                    # pontos de momento nulo em volta do maximo
        i = int(np.argmax(M_gov))
        e = np.where(M_gov[:i] <= 1e-6 * M_pos)[0]
        d = np.where(M_gov[i:] <= 1e-6 * M_pos)[0]
        x0, x1 = (float(xs[e[-1]]) if len(e) else 0.0), (float(xs[i + d[0]]) if len(d) else Lv)
        # patamar de momento constante: usa o centro
        pt = np.where(M_gov >= M_pos * (1 - 1e-6))[0]
        x_m = float((xs[pt[0]] + xs[pt[-1]]) / 2.0)
    # cargas concentradas: aplicadas na barra e nos intermediarios (outra viga chegando)
    pts, acc = [], 0.0
    for (x, inv), Lb_ in zip(cad, comps):
        for c in m.cargas_pont:
            if c.barra == x.id:
                pts.append(acc + (Lb_ - c.a if inv else c.a))
        acc += Lb_
        if acc < Lv - 1e-6:
            pts.append(acc)
    conc = []
    if M_gov is not None:
        for p in sorted(set(round(p, 4) for p in pts)):
            Mp = float(np.interp(p, xs, M_gov))
            if x0 + 1e-3 < p < x_m - 1e-3:
                conc.append((0, p - x0, Mp))
            elif x_m + 1e-3 < p < x1 - 1e-3:
                conc.append((1, x1 - p, Mp))

    # ---- parcelas antes e depois da cura (casos lineares)
    pp = m.caso_peso_proprio
    casos = {c: diag(an.caso(c)) for c in m.casos}
    zero = np.zeros_like(xs)
    M_pp = casos.get(pp, zero)
    aviso_pp = None
    if not pp or not np.any(M_pp):
        w = sec.peso
        M_pp = w * xs * (Lv - xs) / 2.0
        aviso_pp = 'Peso próprio desligado no modelo: a montagem foi verificada com o peso do perfil e da laje, mas as combinações não o incluem.'
    im = int(np.argmin(np.abs(xs - x_m)))
    servico, parc = [], []
    for nome in els:
        fat = m.combinacoes.get(nome) or {}
        g1 = fat.get(pp, 0.0) * casos.get(pp, zero) if pp else zero
        g2, q, qlp = zero.copy(), zero.copy(), zero.copy()
        for c, f in fat.items():
            if c == pp or c not in casos:
                continue
            info = m.acoes.get(c) or {}
            if str(info.get('natureza', 'permanente')).lower() == 'variavel':
                q = q + f * casos[c]
                qlp = qlp + min(f, _psi2(info)) * casos[c]
            else:
                g2 = g2 + f * casos[c]
        servico.append((max(0.0, float(g1[im])), max(0.0, float((g2 + q)[im]))))
        parc.append((nome, g1, g2, q, qlp))

    formas = [(nome, *(_flecha_corda(xs, v) for v in (g1, g2, q, qlp))) for nome, g1, g2, q, qlp in parc]
    Ea = E_ACO * 1000.0

    def flechas(I, I3, esc):
        out = []
        for nome, g1, g2, q, qlp in formas:
            I1 = I if esc else sec_aco.Iy
            lp = (1.0 / I3 - 1.0 / I)
            tot = g1 / I1 + (g2 + q) / I + lp * (g2 + qlp + (g1 if esc else 0.0))
            k = int(np.argmax(tot))
            p = {'g1': g1[k] / I1 / Ea, 'g2': g2[k] / I / Ea, 'longa': lp * (g2[k] + (g1[k] if esc else 0.0)) / Ea,
                 'var': (q[k] / I + lp * qlp[k]) / Ea}
            p = {a: float(v) for a, v in p.items()}
            out.append(dict(p, d1=p['g1'] + p['g2'], total=max(0.0, float(tot[k]) / Ea), comb=nome))
        return out

    fun_bal = bool(balanco)
    sec0 = m.secoes.get(b.secao)
    flecha_el, comb_els = 0.0, els[0] if els else ''
    if fun_bal:
        for nome in els:
            f = an.resultado(nome).flecha_relativa(bid)
            if f > flecha_el:
                flecha_el, comb_els = f, nome
    comp_v = dict(comp, Cb=1.0)
    if len(cad) > 1 and not (getattr(b, 'dim', None) or {}):     # viga dividida em barras: sem Lb informado, vale a viga toda
        comp_v.update(Ly=Lv, Lz=comp['L_trav'] or Lv, Lt=comp['L_trav'] or Lv, Lb=comp['L_trav'] or Lv)
    lim_v = float(lim) if lim not in (None, 0) else 350.0
    mista = dimensionar_viga_mista(
        L_m=Lv, sec_aco=sec_aco, mat_aco=mat_aco, hf_mm=hf, bf_mm=bf, hc_mm=hc, fck_mpa=fck,
        M_pos_kNm=M_pos, M_neg_kNm=M_neg, V_max_kN=V_max, tipo_laje=str(meta.get('tipo_laje', 'macica')),
        flecha_elastica_m=flecha_el, I_tr_m4=(sec0.Iy if sec0 else sec.Iy) if fun_bal else 0.0,
        overrides=ov, limite_flecha=lim_v if lim != 0 else 0.0, barra_id=lider,
        dados={'lados': (x_m - x0, x1 - x_m), 'x_m': x_m, 'conc': conc, 'M_g1': max(0.0, float(M_pp.max())),
               'servico': servico or None, 'flechas': None if fun_bal or not formas else flechas, 'comp': comp_v,
               'b1_mm': geo.get('b1_mm'), 'b2_mm': geo.get('b2_mm'), 'trib_m': geo.get('trib_m'), 'borda_mm': geo.get('borda_mm')})
    mista['barras'] = [x.id for x, _ in cad]
    mista['lider'] = bid == lider
    mista['laje'] = geo.get('laje')
    if aviso_pp:
        mista['avisos'].append(aviso_pp)
    if fun_bal:
        mista['avisos'].append('Balanço: a laje fica tracionada; a resistência usada é só a do perfil de aço.')
    if mista['flechas']:
        comb_els = mista['flechas']['comb']
    onde = lambda k: (comb_v if 'cortante' in k else comb_n if 'negativa' in k else 'montagem' if 'montagem' in k else comb_m)
    x_b = min(max(x_m - ini, 0.0), L)
    por_verif = {k: (float(v), onde(k), x_b, 1.0, {'N': 0.0, 'Vy': 0.0, 'Vz': V_max, 'T': 0.0, 'My': -M_pos, 'Mz': 0.0})
                 for k, v in mista['razoes'].items()}
    pior_k, pior_v = max(mista['razoes'].items(), key=lambda kv: kv[1])
    els_r = None
    if lim != 0 and els:
        els_r = {'desloc': mista['flecha_ef_m'], 'comb': comb_els, 'limite': mista['limite_m'], 'razao': mista['razao_flecha'],
                 'tipo': 'flecha por etapas, com longa duração' if mista['flechas'] else 'flecha (inércia efetiva)', 'L_lim': lim_v,
                 'aprox': sec0 is not None and sec.nome != sec0.nome, 'balanco': balanco}
    return dict(base, erro=None, R={'tipo_elem': 'viga_mista', 'MRd_pos_kNm': mista['MRd_pos_kNm'], 'MRd_neg_kNm': mista['MRd_neg_kNm'],
                                    'VRd_kN': mista['VRd_kN'], 'n_studs': mista['n_studs_total']},
                razao=float(pior_v), verif=pior_k, comb=onde(pior_k), x=x_b, por_verif=por_verif, MyRd={}, els=els_r, esbeltez=0.0, mista=mista)
