"""
NBR 8800:2024 - Perfis laminados e soldados.
  Tracao 5.2 | Compressao 5.3 + Anexo F (fator Q) | Flexao 5.4.2 + Anexo D (FLT, FLM, FLA; Anexo G na edicao de 2008)
  Cortante 5.4.3 | Flexo-compressao 5.5.1.2.     gama_a1 = 1,10
Cobertura completa: perfis I/H (laminados e soldados, flexao no eixo forte e fraco), U laminado,
tubo circular, barras macicas. Cantoneiras laminadas e T: compressao com Q (Anexo F);
flexao pelo AISC 360-16 F9 (T) e F10 (cantoneira simples), que a NBR 8800 nao trata (lacuna Q-04,
2026-11-30). Dupla cantoneira (2L) fletida: simplificado (formula classica) - CONFERIR.
"""
from __future__ import annotations
import math
from .comum import (cargas_globais, momento_critico_flt, chi_compressao, modulo_plastico, LAMINADOS, SOLDADOS,
                    momento_critico_cantoneira, TIPOS_CANTONEIRA, parametro_j,
                    ligacoes_composta, barras_isoladas)

GA1 = 1.10
TIPOS_I = LAMINADOS | SOLDADOS


def _qs_al(bt, E, fy, grupo, kc=0.76):
    """Anexo F - elementos AL. grupo: 3 (cantoneiras), 4 (mesas laminadas), 5 (mesas soldadas), 6 (alma de T)."""
    if grupo == 3:
        a, b = 0.45, 0.91
        if bt <= a * math.sqrt(E / fy): return 1.0
        if bt <= b * math.sqrt(E / fy): return 1.340 - 0.76 * bt * math.sqrt(fy / E)
        return 0.53 * E / (fy * bt**2)
    if grupo == 4:
        if bt <= 0.56 * math.sqrt(E / fy): return 1.0
        if bt <= 1.03 * math.sqrt(E / fy): return 1.415 - 0.74 * bt * math.sqrt(fy / E)
        return 0.69 * E / (fy * bt**2)
    if grupo == 5:
        if bt <= 0.64 * math.sqrt(E / (fy / kc)): return 1.0
        if bt <= 1.17 * math.sqrt(E / (fy / kc)): return 1.415 - 0.65 * bt * math.sqrt(fy / (kc * E))
        return 0.90 * E * kc / (fy * bt**2)
    if grupo == 6:
        if bt <= 0.75 * math.sqrt(E / fy): return 1.0
        if bt <= 1.03 * math.sqrt(E / fy): return 1.908 - 1.22 * bt * math.sqrt(fy / E)
        return 0.69 * E / (fy * bt**2)
    raise ValueError(grupo)


def _bef_aa(b, t, E, sigma, ca=0.34):
    """Largura efetiva de elemento AA (F.3.2)."""
    if b / t <= 1.49 * math.sqrt(E / sigma):
        return b
    s = math.sqrt(E / sigma)
    return min(b, 1.92 * t * s * (1 - ca / (b / t) * s))


def fator_q(sec, mat):
    E, fy, A = mat.E, mat.fy, sec.A
    t = sec.tipo
    if t in TIPOS_I:
        d, bf, tf, tw = sec.dims
        h = d - 2 * tf
        if t in SOLDADOS:
            kc = min(0.76, max(0.35, 4 / math.sqrt(h / tw)))
            Qs = _qs_al(bf / 2 / tf, E, fy, 5, kc)
        else:
            Qs = _qs_al(bf / 2 / tf, E, fy, 4)
        bef = _bef_aa(h, tw, E, fy)
        Qa = (A - (h - bef) * tw) / A
        return Qs * Qa
    if t == 'U lam':
        d, bf, tf, tw = sec.dims
        h = d - 2 * tf
        Qs = _qs_al(bf / tf, E, fy, 4)
        Qa = (A - (h - _bef_aa(h, tw, E, fy)) * tw) / A
        return Qs * Qa
    if t == 'L lam':
        b, b2, tt = sec.dims
        return _qs_al(max(b, b2) / tt, E, fy, 3)
    if t in ('T', 'WT'):
        d, bf, tf, tw = sec.dims
        return min(_qs_al(bf / 2 / tf, E, fy, 4), _qs_al(d / tw, E, fy, 6))
    if t == 'TC':
        D, tt = sec.dims
        if D / tt <= 0.11 * E / fy: return 1.0
        if D / tt <= 0.45 * E / fy: return 0.038 * E / (fy * D / tt) + 2 / 3
        raise ValueError('Tubo circular com D/t > 0,45E/fy (fora do escopo da NBR 8800)')
    return 1.0


def compressao(sec, mat, Ly, Lz, Lt):
    ge = cargas_globais(sec, mat.E, mat.G, Ly, Lz, Lt)
    Q = fator_q(sec, mat)
    lam0 = math.sqrt(Q * sec.A * mat.fy / ge['Ne'])
    chi = chi_compressao(lam0)
    esb = max(Ly / sec.ry, Lz / sec.rz)
    return dict(NcRd=chi * Q * sec.A * mat.fy / GA1, chi=chi, Q=Q, lam0=lam0, Ne=ge['Ne'],
                modo=f'chi={chi:.2f} Q={Q:.2f}', esbeltez=esb)


def _interp(lam, lp, lr, Mpl, Mr, Mcr_fun):
    if lam <= lp:
        return Mpl
    if lam <= lr:
        return Mpl - (Mpl - Mr) * (lam - lp) / (lr - lp)
    return min(Mcr_fun(), Mpl)


def _flexao_t(sec, E, fy, eixo, Lb):
    """Perfil T (AISC 360-16 F9; a NBR 8800 nao trata T fletido). Eixo y: plano de simetria (F9);
    o sentido do momento nao e conhecido aqui, entao calcula alma tracionada e alma comprimida e o
    chamador fica com o menor (a favor da seguranca, como no U eixo fraco da NBR 14762). Cb = 1,0
    (F9 de 2016 nao usa Cb). Eixo z (em torno do eixo de simetria): plastificacao e FLM como F6.
    Retorna {modo: Mn} sem gama."""
    d, bf, tf, tw = sec.dims
    lam_f = bf / 2 / tf
    rq = math.sqrt(E / fy)
    Zy, Zz = modulo_plastico(sec)
    if eixo == 'z':
        Mp = min(fy * Zz, 1.6 * fy * sec.Wz)
        return {'plast': Mp,
                'FLM': _interp(lam_f, 0.38 * rq, 1.0 * rq, Mp, 0.7 * fy * sec.Wz, lambda: 0.69 * E / lam_f**2 * sec.Wz)}
    Iy_f, J = sec.Iz, sec.J                       # eixo fraco (AISC Iy)
    ry_f = math.sqrt(Iy_f / sec.A)
    Sxc = sec.Iy / (d - sec.zc)                   # modulo da fibra da mesa
    Sxs = sec.Iy / sec.zc                         # modulo da ponta da alma
    My = fy * min(Sxc, Sxs)
    Mcr = lambda B: 1.95 * E / Lb * math.sqrt(Iy_f * J) * (B + math.sqrt(1 + B**2))
    B = 2.3 * d / Lb * math.sqrt(Iy_f / J)
    m = {}
    # alma tracionada (mesa comprimida): F9.1(a), F9.2(a), F9.3
    Mp = min(fy * Zy, 1.6 * My)
    Lp = 1.76 * ry_f * rq
    Lr = 1.95 * (E / fy) * math.sqrt(Iy_f * J) / Sxc * math.sqrt(2.36 * fy / E * d * Sxc / J + 1)
    if Lb <= Lp:
        flt = Mp
    elif Lb <= Lr:
        flt = Mp - (Mp - My) * (Lb - Lp) / (Lr - Lp)
    else:
        flt = Mcr(B)
    m['FLT (alma tracionada)'] = min(Mp, flt)
    m['FLM (alma tracionada)'] = min(1.6 * My, _interp(lam_f, 0.38 * rq, 1.0 * rq, Mp, 0.7 * fy * Sxc,
                                                       lambda: 0.7 * E * Sxc / lam_f**2))
    # alma comprimida: F9.1(b), F9.2(b), F9.4
    m['FLT (alma comprimida)'] = min(My, Mcr(-B))
    dt = d / tw
    if dt <= 0.84 * rq:
        Fcr = fy
    elif dt <= 1.52 * rq:
        Fcr = (1.43 - 0.515 * dt / rq) * fy
    else:
        Fcr = 1.52 * E / dt**2
    m['FLA (alma comprimida)'] = min(My, Fcr * Sxs)
    return m


def _flexao_cantoneira(sec, E, fy, eixo, Lb, Cb):
    """Cantoneira simples laminada (AISC 360-16 F10), eixos principais. Eixo maior: plastificacao 1,5 My,
    FLT (F10-4, beta_w = 2 j; sinal desconhecido -> beta_w negativo, a favor da seguranca) e
    flambagem local da aba. Eixo menor: sem FLT. W = menor modulo (aba na ponta, a favor da seguranca)."""
    b, b2, t = sec.dims
    rq = math.sqrt(E / fy)
    W = sec.Wy if eixo == 'y' else sec.Wz
    My = fy * W
    m = {'plast': 1.5 * My}
    maior = (sec.Iy >= sec.Iz) == (eixo == 'y')
    if maior:
        rz = math.sqrt(min(sec.Iy, sec.Iz) / sec.A)
        jy, jz = parametro_j(sec)
        bw = -2 * abs(jy if eixo == 'y' else jz)
        k = 4.4 * bw * rz / (Lb * t)
        Mcr = 9 * E * sec.A * rz * t * Cb / (8 * Lb) * (math.sqrt(1 + k**2) + k)
        if My / Mcr <= 1:
            m['FLT'] = min(1.5 * My, (1.92 - 1.17 * math.sqrt(My / Mcr)) * My)
        else:
            m['FLT'] = (0.92 - 0.17 * Mcr / My) * Mcr
    bt = max(b, b2) / t
    if bt > 0.54 * rq:
        m['FLM (aba)'] = (fy * W * (2.43 - 1.72 * bt / rq) if bt <= 0.91 * rq else 0.71 * E / bt**2 * W)
    return m


def flexao(sec, mat, eixo, Lb, Lt, Cb):
    E, fy, G = mat.E, mat.fy, mat.G
    Zy, Zz = modulo_plastico(sec)
    t = sec.tipo
    W = sec.Wy if eixo == 'y' else sec.Wz
    Mpl = min((Zy if eixo == 'y' else Zz) * fy, 1.5 * W * fy)
    sr = 0.3 * fy
    modos = {}
    if t in TIPOS_I or t == 'U lam':
        d, bf, tf, tw = sec.dims
        h = d - 2 * tf
        sold = t in SOLDADOS
        kc = min(0.76, max(0.35, 4 / math.sqrt(h / tw))) if sold else 1.0
        bt = bf / 2 / tf if t != 'U lam' else bf / tf
        lp = 0.38 * math.sqrt(E / fy)
        if eixo == 'y':
            # FLT (G.2.1)
            Iy_f, J, Cw = sec.Iz, sec.J, sec.Cw          # Iz (eixo fraco) no nosso sistema
            ry_f = math.sqrt(Iy_f / sec.A)
            lam = Lb / ry_f
            lpf = 1.76 * math.sqrt(E / fy)
            b1 = (fy - sr) * W / (E * J)
            lrf = 1.38 * math.sqrt(Iy_f * J) / (ry_f * J * b1) * math.sqrt(1 + math.sqrt(1 + 27 * Cw * b1**2 / Iy_f))
            Mr = (fy - sr) * W
            Mcr = lambda: Cb * math.pi**2 * E * Iy_f / Lb**2 * math.sqrt(Cw / Iy_f * (1 + 0.039 * J * Lb**2 / Cw))
            if lam <= lpf:
                modos['FLT'] = Mpl
            elif lam <= lrf:
                modos['FLT'] = min(Mpl, Cb * (Mpl - (Mpl - Mr) * (lam - lpf) / (lrf - lpf)))
            else:
                modos['FLT'] = min(Mcr(), Mpl)
            # FLM
            lr = 0.95 * math.sqrt(E / ((fy - sr) / kc)) if sold else 0.83 * math.sqrt(E / (fy - sr))
            Mcr_flm = (lambda: 0.90 * E * kc * W / bt**2) if sold else (lambda: 0.69 * E * W / bt**2)
            modos['FLM'] = _interp(bt, lp, lr, Mpl, (fy - sr) * W, Mcr_flm)
            # FLA
            lw = h / tw
            lpw, lrw = 3.76 * math.sqrt(E / fy), 5.70 * math.sqrt(E / fy)
            if lw > lrw:
                raise ValueError(f'{sec.nome}: alma esbelta (h/tw={lw:.0f}) - Anexo H nao implementado')
            modos['FLA'] = _interp(lw, lpw, lrw, Mpl, fy * W, lambda: Mpl)
        else:
            lr = 0.95 * math.sqrt(E / ((fy - sr) / kc)) if sold else 0.83 * math.sqrt(E / (fy - sr))
            Mcr_flm = (lambda: 0.90 * E * kc * W / bt**2) if sold else (lambda: 0.69 * E * W / bt**2)
            modos['FLM'] = _interp(bt, lp, lr, Mpl, (fy - sr) * W, Mcr_flm)
    elif t == 'TC':
        D, tt = sec.dims
        r = D / tt
        if r <= 0.07 * E / fy:
            modos['FLL'] = Mpl
        elif r <= 0.31 * E / fy:
            modos['FLL'] = (0.021 * E / r + fy) * W
        else:
            modos['FLL'] = 0.33 * E / r * W
    elif t in ('RET', 'RED', '2RED'):
        modos['plast'] = Mpl
        if t == 'RET' and eixo == 'y':
            Me = momento_critico_flt(sec, E, G, Lb, Lt, Cb, 'y')
            lam0 = math.sqrt(Mpl / Me)
            modos['FLT'] = Mpl if lam0 <= 0.6 else min(Mpl, Mpl / lam0**2 if lam0 >= 1.336 else 1.11 * (1 - 0.278 * lam0**2) * Mpl)
    elif t in ('T', 'WT'):
        modos.update(_flexao_t(sec, E, fy, eixo, Lb))
    elif t == 'L lam' and len(sec.dims) == 3 and len(getattr(sec, 'geometria', None) or []) <= 2:   # 2L: simplificado
        modos.update(_flexao_cantoneira(sec, E, fy, eixo, Lb, Cb))
    else:   # demais: simplificado (Me como na NBR 14762)
        if t in TIPOS_CANTONEIRA:
            Me = momento_critico_cantoneira(sec, E, G, Lb if eixo == 'y' else Lt, Lt, Cb, eixo)[0]
        else:
            Me = momento_critico_flt(sec, E, G, Lb if eixo == 'y' else Lt, Lt, Cb, eixo)
        My_ = W * fy
        lam0 = math.sqrt(My_ / Me)
        chi = 1.0 if lam0 <= 0.6 else (1.11 * (1 - 0.278 * lam0**2) if lam0 < 1.336 else 1 / lam0**2)
        modos['FLT (simplif.)'] = min(chi, 1.0) * My_
    modo = min(modos, key=modos.get)
    return dict(MRd=modos[modo] / GA1, modo=modo, Mpl=Mpl)


def cortante(sec, mat, eixo):
    E, fy = mat.E, mat.fy
    t = sec.tipo

    def v(Aw, lam, kv):
        lp, lr = 1.10 * math.sqrt(kv * E / fy), 1.37 * math.sqrt(kv * E / fy)
        Vpl = 0.6 * Aw * fy
        if lam <= lp: return Vpl / GA1
        if lam <= lr: return lp / lam * Vpl / GA1
        return 1.24 * (lp / lam)**2 * Vpl / GA1
    if t in TIPOS_I or t == 'U lam':
        d, bf, tf, tw = sec.dims
        if eixo == 'z':
            return v(d * tw, (d - 2 * tf) / tw, 5.0)
        return v(2 * bf * tf, (bf / 2 if t != 'U lam' else bf) / tf, 1.2)
    if t == 'TC':
        D, tt = sec.dims
        return 0.6 * fy * sec.A / 2 / GA1
    if t == 'L lam':
        b, b2, tt = sec.dims
        return v((b if eixo == 'z' else b2) * tt, (b if eixo == 'z' else b2) / tt, 1.2)
    if t in ('T', 'WT'):
        d, bf, tf, tw = sec.dims
        return v(d * tw, d / tw, 1.2) if eixo == 'z' else v(bf * tf, bf / 2 / tf, 1.2)
    if t == 'RET':
        return 0.6 * fy * sec.A / 1.5 / GA1          # tensao maxima 1,5 V/A
    if t in ('RED', '2RED'):
        return 0.6 * fy * sec.A * 3 / 4 / GA1        # tensao maxima 4/3 V/A
    return float('inf')


def excentricidade_ligacao(sec):
    """ec (m): menor distancia do centroide as faces externas do perfil (aba da cantoneira, alma do U,
    mesa do T). Em cantoneira de abas desiguais corresponde a aba MAIOR ligada: informe "x" se a aba
    menor for a conectada."""
    import numpy as np
    pts = [np.array(g['pts'], dtype=float) for g in sec.geometria]
    if not pts:
        raise ValueError('excentricidade da ligacao: perfil sem geometria - informe "x"')
    out = float('inf')
    for k, c in ((0, sec.yc), (1, sec.zc)):
        lo = min(P[:, k].min() for P in pts)
        hi = max(P[:, k].max() for P in pts)
        out = min(out, c - lo, hi - c)
    return out


def ct_ligacao(sec, lig):
    """Coeficiente Ct da area liquida efetiva Ae = Ct An (NBR 8800:2008, 5.2.5; confira os limites com a
    norma). lig = {"tipo": "parafusada"|"soldada", "Lc": comprimento da ligacao na direcao da forca (m),
    "todos": true se todos os elementos estao conectados, "An_Ag": An/Ag (furos; padrao 1,0),
    "x": excentricidade ec (m, opcional)}.
      todos os elementos conectados: Ct = 1,0                                  [5.2.5-a]
      cantoneira, U laminado e T com parte dos elementos conectados:
                   Ct = 1 - ec/Lc   (0,60 <= Ct <= 0,90)                       [5.2.5-c]
    Ct abaixo de 0,60 nao e aceito: aumente Lc. Outros perfis: informe Ct_An diretamente.
    Retorna dict(Ct, x, Lc, Ct_An, regra)."""
    An_Ag = float(lig.get('An_Ag', 1.0))
    if lig.get('todos'):
        return dict(Ct=1.0, x=None, Lc=lig.get('Lc'), Ct_An=An_Ag, regra='todos os elementos conectados')
    Lc = float(lig.get('Lc') or 0)
    if Lc <= 0:
        raise ValueError('ligacao: informe Lc (comprimento da ligacao, m) - distancia entre o 1o e o ultimo '
                         'parafuso (ou comprimento do cordao de solda) na direcao da forca')
    if sec.tipo not in ('L lam', 'U lam', 'T'):
        raise ValueError(f'ligacao: Ct automatico (NBR 8800) so para cantoneiras, U laminados e T '
                         f'(perfil {sec.tipo}) - informe Ct_An')
    x = float(lig['x']) if lig.get('x') else excentricidade_ligacao(sec)
    ct = 1 - x / Lc
    if ct < 0.60 - 1e-9:
        raise ValueError(f'ligacao: Ct = 1 - ec/Lc = {ct:.2f} < 0,60 (NBR 8800 5.2.5) - aumente Lc '
                         f'(ec = {x * 1000:.1f} mm, Lc = {Lc * 1000:.0f} mm) ou informe Ct_An')
    Ct = min(0.90, ct)
    return dict(Ct=Ct, x=x, Lc=Lc, Ct_An=Ct * An_Ag, regra='NBR 8800 5.2.5: 1 - ec/Lc (0,60 <= Ct <= 0,90)')


def tracao(sec, mat, Ct_An=None, An0_Ag=1.0):
    """NtRd = min(Ag fy / 1,10 ; Ae fu / 1,35), Ae = Ct An (NBR 8800 5.2.2). Ct_An = Ct*An/Ag; sem
    ligacao informada usa An0_Ag (An/Ag dos furos, Ct = 1,0)."""
    ae = Ct_An if Ct_An is not None else An0_Ag
    return min(sec.A * mat.fy / GA1, ae * sec.A * mat.fu / 1.35)


def resistencias(sec, mat, comp):
    Ly, Lz, Lt, Lb = comp['Ly'], comp['Lz'], comp['Lt'], comp['Lb']
    ct = None
    if comp.get('Ct_An') is None and comp.get('ligacao'):
        ct = ct_ligacao(sec, comp['ligacao'])
    Ct_An = ct['Ct_An'] if ct else comp.get('Ct_An')
    c = compressao(sec, mat, Ly, Lz, Lt)
    if getattr(sec, 'espacado', False):      # 2RED: sem 'a' vale so 2 barras isoladas; com 'a', nunca menos que isso
        c1 = compressao(sec.secao_componente, mat, Ly, Lz, Lt)
        if barras_isoladas(sec, comp) or 2 * c1['NcRd'] > c['NcRd']:
            c = dict(c1, NcRd=2 * c1['NcRd'], modo=c1['modo'] + ', 2 barras isoladas' + (' (sem a)' if barras_isoladas(sec, comp) else ''))
    return dict(norma='NBR 8800', comp=c, lig=ligacoes_composta(sec, comp),
                NtRd=tracao(sec, mat, Ct_An, comp.get('An0_Ag', 1.0)), ct=ct,
                VyRd=cortante(sec, mat, 'y'), VzRd=cortante(sec, mat, 'z'),
                MzRd=flexao(sec, mat, 'z', Ly, Lt, 1.0),       # FLT no eixo z: deslocamento lateral em torno de y (Ly)
                _flex_y=lambda Cb: flexao(sec, mat, 'y', Lb, comp.get('Lt_flt', Lt), Cb),
                _flex_y_inf=lambda Cb: flexao(sec, mat, 'y', comp['Lb_inf'], max(comp.get('Lt_flt', Lt), comp['Lb_inf']), Cb))


def verificar_ponto(R, N, Vy, Vz, My, Mz, MyRd):
    out = []
    if N < 0:
        nrd = R['comp']['NcRd']; out.append((f'compressao ({R["comp"]["modo"]})', -N / nrd))
        lig = R.get('lig')
        if lig and lig['razao'] is not None:
            out.append(('ligacoes barra composta (a/ri)', lig['razao']))
    else:
        nrd = R['NtRd']; out.append(('tracao', N / nrd))
    my, mz = abs(My) / MyRd['MRd'], abs(Mz) / R['MzRd']['MRd']
    out.append((f'flexao My ({MyRd["modo"]})', my))
    out.append((f'flexao Mz ({R["MzRd"]["modo"]})', mz))
    r = abs(N) / nrd
    out.append(('N+M (5.5.1.2)', r + 8 / 9 * (my + mz) if r >= 0.2 else r / 2 + my + mz))
    out.append(('cortante Vz', abs(Vz) / R['VzRd']))
    out.append(('cortante Vy', abs(Vy) / R['VyRd']))
    return out
