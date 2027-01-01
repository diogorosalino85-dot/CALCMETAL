"""
Calculadora de ligacoes: parafusos, solda de filete e placa de base (compressao centrada).

Unidades de entrada: forcas em kN, dimensoes em mm, tensoes em MPa. Saida: lista de verificacoes
{nome, Sd, Rd, razao, formula} (kN) + avisos.

  Parafusos  NBR 8800 6.3.3 (perfis laminados/soldados, chapas grossas); edicao escolhida em p['edicao']
               Ft,Rd = 0,75 Ab fub / 1,35            Fv,Rd = 0,45 Ab fub / 1,35 (2024) | 0,4 (2008)
                                                       (rosca no plano; comuns em qualquer caso)
                                                      Fv,Rd = 0,56 Ab fub / 1,35 (2024) | 0,5 (2008)
                                                       (alta resist., fora da rosca)
               Fc,Rd = 1,2 lf t fu / 1,35 <= 2,4 db t fu / 1,35  (deformacao do furo limitada)
               (Ft,Sd/Ft,Rd)^2 + (Fv,Sd/Fv,Rd)^2 <= 1
             NBR 14762:2010 10.3 (chapas finas, t <= 4,75 mm)
               rasgamento  FRd = t e fu / 1,45        esmagamento FRd = (0,183 t + 1,53) d t fu / 1,55
               Ft,Rd = 0,75 Ab fub / 1,35             Fv,Rd = 0,4 (rosca) | 0,5 Ab fub / 1,35
               qualificacao estrutural: interacao quadratica; sem qualificacao: linear
  Solda de filete  NBR 8800:2024 Tabela 9: Fw,Rd = 0,6 Aw fw / 1,35, Aw = 0,7 w L (metal-base: 6.5,
               escoamento 0,6 fy Ag / 1,10 e ruptura 0,6 fu Anv / 1,35 da chapa no plano de corte junto ao filete)
               filete longitudinal com L > 100 w por cordao: L x beta, 0,6 <= beta = 1,2 - 0,002 L/w <= 1;
               L > 300 w: comprimento efetivo = 180 w (NBR 8800:2024 6.2.2.2-d)
             NBR 14762:2010 10.2.3: metal-base paralelo [1 - 0,01 L/t] t L fu / 1,65 (L/t < 25) ou
               0,75 t L fu / 2,00; normal t L fu / 1,55; solda (t > 2,5 mm) 0,75 tef L fw / 1,65
  Placa de base (compressao centrada, NBR 8800:2024 6.6.5 e 6.7 simplificado):
               sigma_c,Rd = 0,85 fck / (1,4 * 1,4) * sqrt(A2/A1) <= 1,7 fck / (1,4 * 1,4)
               tp,min = l_max * sqrt(2 sigma_Sd * 1,10 / fy), l_max = max(m, n, sqrt(d bf)/4)
               ATENCAO: confira na NBR 8800:2024 6.7 (casos C1 a C3, T1 a T3) - aqui so o caso C1.
"""
from __future__ import annotations
import math

PARAFUSOS = {      # nome: (fub MPa, alta resistencia, qualificacao estrutural)
    'ASTM A307': (415, False, True),
    'ISO 4.6': (400, False, True),
    'ASTM A325 (d <= 24)': (825, True, True),
    'ASTM A325 (d > 24)': (725, True, True),
    'ISO 8.8': (800, True, True),
    'ASTM A490': (1035, True, True),
    'ISO 10.9': (1000, True, True),
    'sem qualificacao (fub 300)': (300, False, False),
}
ELETRODOS = {'E60XX': 415, 'E70XX': 485}
GA1, GA2, GW2 = 1.10, 1.35, 1.35
GAMA_C, GAMA_N = 1.4, 1.4          # concreto e coeficiente adicional (NBR 8800 6.6.5; confira)


def _v(nome, Sd, Rd, formula):
    return {'nome': nome, 'Sd': Sd, 'Rd': Rd, 'razao': (Sd / Rd) if Rd > 0 else math.inf, 'formula': formula}

# NBR 8800 6.3.3.2: coeficiente da Fv,Rd (rosca no plano ou parafuso comum, alta resistencia fora da rosca)
EDICOES_8800 = {'2008': (0.4, 0.5), '2024': (0.45, 0.56)}


def parafusos(p):
    """p: norma ('8800' | '14762'), d (mm), n (parafusos), planos (de corte), rosca_no_plano (bool),
    parafuso (nome em PARAFUSOS) ou fub (MPa), t (mm, menor espessura ligada), fu (MPa, chapa),
    e (mm, borda na direcao da forca, centro do furo), s (mm, entre centros), Fv (kN, cortante total),
    Ft (kN, tracao total), Lg (mm, comprimento do grupo na direcao da forca, entre os centros dos parafusos
    extremos; 0 ou ausente = nao informado), edicao ('2024' padrao | '2008', so NBR 8800: muda o
    coeficiente da Fv,Rd; gama_a2 = 1,35 nas duas)."""
    norma = str(p.get('norma', '8800'))
    d, n = float(p['d']), max(1, int(p.get('n', 1)))
    planos = max(1, int(p.get('planos', 1)))
    nome_p = p.get('parafuso', 'ASTM A325 (d <= 24)')
    fub_inf = p.get('fub')
    try:
        fub_inf = float(fub_inf) if fub_inf not in (None, '') else None
    except (TypeError, ValueError):
        fub_inf = None
    if fub_inf is not None and fub_inf <= 0:
        fub_inf = None
    desconhecido = nome_p not in PARAFUSOS
    if desconhecido and fub_inf is None and p.get('parafuso') not in (None, ''):
        # Revisor ligacoes Q-05: nome digitado errado, sem fub valido -> erro
        raise ValueError(f'parafuso "{nome_p}" nao existe na tabela e "fub" nao foi informado. '
                         f'Opcoes: {", ".join(PARAFUSOS)}')
    fub, alta, qualif = PARAFUSOS.get(nome_p, (fub_inf or 415.0, False, True))
    if fub_inf is not None:
        fub = fub_inf
    t, fu = float(p['t']), float(p.get('fu', 400))
    e, s = float(p.get('e', 1.5 * d)), float(p.get('s', 3 * d))
    Fv, Ft = abs(float(p.get('Fv', 0))), abs(float(p.get('Ft', 0)))
    rosca = bool(p.get('rosca_no_plano', True))
    Ab = math.pi * d**2 / 4                         # mm2
    k = 1e-3                                        # N -> kN
    out, avisos = [], []
    if desconhecido and p.get('parafuso') not in (None, ''):
        avisos.append(f'parafuso "{nome_p}" fora da tabela: usado fub = {fub:.0f} MPa informado, '
                      'como parafuso comum (sem alta resistencia)')
    fv_sd, ft_sd = Fv / n / planos, Ft / n           # por parafuso e plano
    if norma == '14762':
        Ftr = 0.75 * Ab * fub / 1.35 * k
        cf = 0.4 if rosca else 0.5
        Fvr = cf * Ab * fub / 1.35 * k
        out.append(_v('cisalhamento do parafuso (por plano)', fv_sd, Fvr, f'{cf} Ab fub / 1,35 = {cf} x {Ab:.1f} x {fub:.0f} / 1,35'))
        if Ft:
            out.append(_v('tracao do parafuso', ft_sd, Ftr, f'0,75 Ab fub / 1,35 = 0,75 x {Ab:.1f} x {fub:.0f} / 1,35'))
        if t > 4.75:
            avisos.append('t > 4,75 mm: a NBR 14762 10.3.5 vale para t <= 4,75 mm - use a NBR 8800')
        a = min(3.0, 0.183 * min(t, 4.75) + 1.53)
        Fesm = a * d * t * fu / 1.55 * k
        e_ras = min(e, s - d / 2 if s else e)
        Fras = t * e_ras * fu / 1.45 * k
        out.append(_v('esmagamento da chapa (por parafuso)', Fv / n, Fesm, f'(0,183 t + 1,53) d t fu / 1,55 = {a:.3f} x {d} x {t} x {fu:.0f} / 1,55'))
        out.append(_v('rasgamento furo-borda (por parafuso)', Fv / n, Fras, f't e fu / 1,45 = {t} x {e_ras:.1f} x {fu:.0f} / 1,45'))
        if Ft and Fv:
            r = (ft_sd / Ftr)**2 + (fv_sd / Fvr)**2 if qualif else ft_sd / Ftr + fv_sd / Fvr
            out.append({'nome': 'tracao + cisalhamento', 'Sd': None, 'Rd': None, 'razao': r,
                        'formula': '(Ft/FtRd)^2 + (Fv/FvRd)^2' if qualif else 'Ft/FtRd + Fv/FvRd (sem qualificacao)'})
        if e < 1.5 * d:
            avisos.append(f'distancia a borda e = {e:.1f} mm < 1,5 d = {1.5 * d:.1f} mm (NBR 14762 10.3.3)')
        if s and s < 3 * d:
            avisos.append(f'espacamento s = {s:.1f} mm < 3 d = {3 * d:.1f} mm (NBR 14762 10.3.3)')
    else:
        Ftr = 0.75 * Ab * fub / GA2 * k
        edicao = str(p.get('edicao') or '2024').strip()
        if edicao not in EDICOES_8800:
            raise ValueError(f"edicao da NBR 8800 invalida: {edicao!r} (use '2008' ou '2024')")
        cf = EDICOES_8800[edicao][1 if (alta and not rosca) else 0]
        Fvr = cf * Ab * fub / GA2 * k
        f_fv = f'{cf} Ab fub / 1,35 = {cf} x {Ab:.1f} x {fub:.0f} / 1,35 (NBR 8800:{edicao} 6.3.3.2)'
        # ligacao longa: Fv,Rd x 0,833 quando o grupo passa de 950 mm na direcao da forca
        # (criterio da AISC 360-16 Tab. J3.2 nota b; correcao 1 do Reversa, conferir o texto da NBR 8800:2024)
        try:
            Lg = float(p.get('Lg') or 0)
        except (TypeError, ValueError):
            Lg = 0.0
        if not math.isfinite(Lg) or Lg < 0:
            Lg = 0.0
        if Lg > 950:
            Fvr *= 0.833
            f_fv = f'0,833 x {cf} Ab fub / 1,35 = 0,833 x {cf} x {Ab:.1f} x {fub:.0f} / 1,35 (ligacao longa, Lg = {Lg:.0f} mm > 950 mm)'
            avisos.append(f'ligacao longa (Lg = {Lg:.0f} mm > 950 mm): Fv,Rd reduzida para 83,3 %')
        elif Lg == 0 and n > 1:
            avisos.append('informe Lg (comprimento do grupo na direcao da forca): acima de 950 mm a Fv,Rd cai para 83,3 %')
        out.append(_v('cisalhamento do parafuso (por plano)', fv_sd, Fvr, f_fv))
        if Ft:
            out.append(_v('tracao do parafuso', ft_sd, Ftr, f'Abe fub / 1,35 = 0,75 x {Ab:.1f} x {fub:.0f} / 1,35'))
        dfuro = d + 1.5 + 2.0                       # furo padrao + 2 mm para a borda danificada (6.3.2)
        lf_borda = e - dfuro / 2
        lf_furo = s - dfuro if s else lf_borda
        lf = min(lf_borda, lf_furo)
        Fc = min(1.2 * lf * t * fu, 2.4 * d * t * fu) / GA2 * k
        out.append(_v('pressao de contato / rasgamento (por parafuso)', Fv / n, Fc,
                      f'min(1,2 lf t fu; 2,4 db t fu) / 1,35, lf = {lf:.1f} mm'))
        if Ft and Fv:
            r = (ft_sd / Ftr)**2 + (fv_sd / Fvr)**2
            out.append({'nome': 'tracao + cisalhamento', 'Sd': None, 'Rd': None, 'razao': r,
                        'formula': '(Ft,Sd/Ft,Rd)^2 + (Fv,Sd/Fv,Rd)^2 <= 1 (6.3.3.4)'})
        if s and s < 3 * d:
            avisos.append(f'espacamento s = {s:.1f} mm < 3 db = {3 * d:.1f} mm (NBR 8800 6.3.9)')
    res = {'verificacoes': out, 'avisos': avisos, 'Ab_mm2': Ab, 'fub': fub}
    if norma != '14762':
        res['edicao'] = edicao
    return res


def perna_minima(t):
    """Perna minima do filete (mm) pela menor espessura ligada t (mm): NBR 8800:2024 Tabela 11."""
    return 3 if t <= 6.3 else (5 if t <= 12.5 else (6 if t <= 19 else 8))


def atrito_base(N, mu, A, fck):
    """Corte resistente por atrito na base (kN) e a formula. N (kN, compressao), A (mm2, placa), fck (MPa).
    mu N / 1,4 <= tau_c,Rd A, tau_c,Rd = 0,2 fck / 1,4 <= 4 MPa (NBR 8800:2024 6.7.2.1 e 6.7.2.2-a; conferir no PDF
    o gama do atrito, o mu e o tau_c,Rd, ilegiveis ou incompletos no texto consultado)."""
    tau = min(0.2 * fck / GAMA_C, 4.0)
    Vat, Vlim = mu * N / 1.4, tau * A * 1e-3
    if Vlim < Vat:
        return Vlim, f'limite tau_c,Rd A, tau_c,Rd = 0,2 fck / 1,4 <= 4 MPa = {tau:.3f} MPa (mu N / 1,4 = {Vat:.1f} kN)'
    return Vat, f'mu N / 1,4, mu = {mu}'


def solda_filete(p):
    """p: norma, w (perna, mm), L (comprimento total, mm), fw (MPa) ou eletrodo, t (mm, menor espessura
    ligada), fu, fy (MPa, metal-base), F (kN), direcao 'paralela' | 'normal', cordoes (numero de cordoes iguais que
    somam L; padrao 1; so NBR 8800: comprimento minimo e filete longo valem para cada cordao)."""
    norma = str(p.get('norma', '8800'))
    w, L, t = float(p['w']), float(p['L']), float(p['t'])
    fw = float(p.get('fw') or ELETRODOS.get(p.get('eletrodo', 'E70XX'), 485))
    fu, fy = float(p.get('fu', 400)), float(p.get('fy', 250))
    F = abs(float(p.get('F', 0)))
    k = 1e-3
    out, avisos = [], []
    tef = 0.7 * w
    if norma == '14762':
        if p.get('direcao', 'paralela') == 'normal':
            Rmb = t * L * fu / 1.55 * k
            out.append(_v('metal-base (forca normal ao filete)', F, Rmb, f't L fu / 1,55 = {t} x {L} x {fu:.0f} / 1,55'))
        elif L / t < 25:
            Rmb = (1 - 0.01 * L / t) * t * L * fu / 1.65 * k
            out.append(_v('metal-base (forca paralela, L/t < 25)', F, Rmb, f'(1 - 0,01 L/t) t L fu / 1,65, L/t = {L / t:.1f}'))
        else:
            Rmb = 0.75 * t * L * fu / 2.0 * k
            out.append(_v('metal-base (forca paralela, L/t >= 25)', F, Rmb, '0,75 t L fu / 2,00'))
        if t > 2.5:
            Rs = 0.75 * tef * L * fw / 1.65 * k
            out.append(_v('metal da solda (t > 2,5 mm)', F, Rs, f'0,75 tef L fw / 1,65, tef = 0,7 w = {tef:.2f} mm'))
    else:
        L1 = L / max(1, int(p.get('cordoes') or 1))      # comprimento de cada cordao
        beta = 1.0
        if p.get('direcao', 'paralela') != 'normal' and L1 > 100 * w:
            beta = 180 * w / L1 if L1 > 300 * w else 1.2 - 0.002 * L1 / w       # 6.2.2.2-d
            avisos.append(f'filete longo (L = {L1:g} mm por cordao > 100 w = {100 * w:g} mm): comprimento efetivo reduzido '
                          f'por beta = {beta:.3f}')
        Aw = tef * L * beta
        Rs = 0.6 * Aw * fw / GW2 * k
        f_aw = f'0,7 w L = {Aw:.1f} mm2' if beta == 1 else f'0,7 w L beta = {Aw:.1f} mm2, beta = {beta:.3f} (6.2.2.2-d)'
        out.append(_v('metal da solda', F, Rs, f'0,6 Aw fw / 1,35, Aw = {f_aw}'))
        Rmb = 0.6 * fy * t * L / GA1 * k
        out.append(_v('metal-base (escoamento por cisalhamento, 6.5)', F, Rmb, f'0,6 fy t L / 1,10 = 0,6 x {fy:.0f} x {t} x {L}'))
        Rrup = 0.6 * fu * t * L / GA2 * k
        out.append(_v('metal-base (ruptura por cisalhamento, 6.5)', F, Rrup, f'0,6 fu t L / 1,35 = 0,6 x {fu:.0f} x {t} x {L}'))
        wmin = perna_minima(t)
        if w < wmin:
            avisos.append(f'perna w = {w} mm abaixo do minimo {wmin} mm para t = {t} mm (NBR 8800:2024 Tabela 11)')
        lmin = max(4 * w, 40)
        if L1 < lmin:
            avisos.append(f'comprimento L = {L1:g} mm por cordao < minimo {lmin:g} mm (maior entre 4 w e 40 mm, NBR 8800 6.2.6.2)')
    return {'verificacoes': out, 'avisos': avisos, 'tef_mm': tef}


def placa_base(p):
    """Placa de base sob compressao centrada (caso C1). p: N (kN), d e bf (mm, pilar), B e Lp (mm, placa:
    B paralelo a bf, Lp paralelo a d), fy (MPa, placa), fck (MPa), A2_A1 (>= 1), V (kN), mu (atrito)."""
    N, V = abs(float(p['N'])), abs(float(p.get('V', 0)))
    d, bf = float(p['d']), float(p['bf'])
    B, Lp = float(p['B']), float(p['Lp'])
    fy, fck = float(p.get('fy', 250)), float(p.get('fck', 25))
    r = max(1.0, min(4.0, float(p.get('A2_A1', 1.0))))
    mu = float(p.get('mu', 0.4))
    A1 = B * Lp
    sig_rd = min(0.85 * fck / (GAMA_C * GAMA_N) * math.sqrt(r), 1.7 * fck / (GAMA_C * GAMA_N))     # MPa
    sig_sd = N * 1e3 / A1
    m = (Lp - 0.95 * d) / 2
    n = (B - 0.8 * bf) / 2
    n1 = math.sqrt(d * bf) / 4
    lmax = max(m, n, n1)
    tp = lmax * math.sqrt(2 * sig_sd * GA1 / fy)
    out = [_v('pressao no concreto (MPa)', sig_sd, sig_rd,
              f'0,85 fck / (1,4 x 1,4) x sqrt(A2/A1) <= 1,7 fck / 1,96, A2/A1 = {r:.2f}')]
    res = {'verificacoes': out, 'avisos': ['Caso C1 (compressao centrada) simplificado: confira com a NBR 8800:2024 6.7 '
                                           '(momento, tracao nos chumbadores, casos C2/C3 e T1 a T3).'],
           'tp_min_mm': tp, 'l_max_mm': lmax, 'm': m, 'n': n, 'n1': n1}
    if V:
        Vrd, f_at = atrito_base(N, mu, A1, fck)    # sem chumbadores ao cisalhamento
        out.append(_v('cisalhamento por atrito na base', V, Vrd, f_at))
    return res


def calcular(tipo, p):
    f = {'parafusos': parafusos, 'solda': solda_filete, 'placa_base': placa_base}.get(tipo)
    if not f:
        raise ValueError('tipo de ligacao: parafusos | solda | placa_base')
    r = f(p)
    r['tipo'] = tipo
    r['razao_max'] = max((v['razao'] for v in r['verificacoes']), default=0.0)
    return r
