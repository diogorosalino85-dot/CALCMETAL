"""
Calculadora rapida de capacidade de uma barra isolada (sem montar modelo).

Barra reta de vao L com vinculos tipicos, travamentos intermediarios e um tipo de carga; devolve a
carga CARACTERISTICA maxima que a barra suporta pelo ELU (mesmas rotinas de resistencia do
dimensionamento: NBR 14762 / NBR 8800) e pelo ELS (flecha), o criterio determinante e a memoria.

Esforcos: viga de Euler-Bernoulli resolvida por elementos finitos 1D (40-80 elementos) para carga
unitaria; superposicao linear. Carga maxima por bissecao do fator de carga ate a verificacao mais
critica chegar a 100 %.

Convencoes (eixos locais do programa):
  eixo 'forte' -> carga em z', momento My, cortante Vz, flecha com Iy, flambagem no plano: Ly
  beta (giro do perfil, graus): carga vertical decomposta em z' (cos beta) e y' (sen beta) -> flexao obliqua
  eixo 'fraco' -> carga em y', momento Mz, cortante Vy, flecha com Iz
  travamentos laterais (contra deslocamento em y' e giro de torcao) -> Lz, Lb (FLT) e Lt
  travamentos no plano (contra deslocamento em z') -> Ly
"""
from __future__ import annotations
import math
import numpy as np
from .dimensionamento import nbr14762, nbr8800
from .dimensionamento.comum import norma_da_secao, cb as calc_cb

# coeficientes de flambagem recomendados (NBR 8800, tabela E.1) para a barra sem travamentos
K_VINC = {'biapoiada': 1.0, 'biengastada': 0.65, 'apoio_engaste': 0.80, 'balanco': 2.10}
NOMES_VINC = {'biapoiada': 'biapoiada', 'biengastada': 'biengastada', 'apoio_engaste': 'apoio + engaste',
              'balanco': 'balanço (engaste + livre)'}
# carga na mesa superior (desestabilizante) na FLT - criterio complementar, fora da NBR (as formulas
# de Me da NBR 14762 9.8.2.2 e da NBR 8800:2024 5.4.2.3 valem para carga no centro de torcao):
#  - vao: ajuste de Cb de Helwig, Frank & Yura (1997), Comentario do AISC 360-22 F1:
#    Cb* = Cb x 1,4^(-2y/ho), y = ho/2 (mesa superior) -> Cb* = Cb / 1,4; Lb inalterado
#  - balanco: a formula acima nao vale; Cb = 1,0 e Lb, Lt x 2,0 (AS 4100 Tab. 5.6.3, kl = 2,0)
CB_DESESTAB = 1.4
KL_BALANCO_DESESTAB = 2.0
GAMA_G = 1.25            # peso proprio (permanente, estrutura metalica)


def _viga(L, vinc, EI, q=0.0, P=0.0, a=None, ne=60):
    """Esforcos de viga para carga distribuida q e/ou concentrada P em x = a.
    Retorna x, M, V, w (M > 0 tracionando a face oposta a carga; so os modulos importam)."""
    xs = set(np.linspace(0.0, L, ne + 1).round(10))
    if P and a is not None:
        xs.add(round(min(max(a, 0.0), L), 10))
    x = np.array(sorted(xs))
    n = len(x)
    K = np.zeros((2 * n, 2 * n))
    F = np.zeros(2 * n)
    fe_all = []
    for i in range(n - 1):
        le = x[i + 1] - x[i]
        k = EI / le**3 * np.array([[12, 6 * le, -12, 6 * le], [6 * le, 4 * le**2, -6 * le, 2 * le**2],
                                   [-12, -6 * le, 12, -6 * le], [6 * le, 2 * le**2, -6 * le, 4 * le**2]])
        fe = q * np.array([le / 2, le**2 / 12, le / 2, -le**2 / 12])
        g = [2 * i, 2 * i + 1, 2 * i + 2, 2 * i + 3]
        K[np.ix_(g, g)] += k
        F[g] += fe
        fe_all.append((k, fe, g))
    if P and a is not None:
        j = int(np.argmin(np.abs(x - a)))
        F[2 * j] += P
    fixos = {'biapoiada': [0, 2 * n - 2], 'biengastada': [0, 1, 2 * n - 2, 2 * n - 1],
             'apoio_engaste': [0, 2 * n - 2, 2 * n - 1], 'balanco': [0, 1]}[vinc]
    livres = [d for d in range(2 * n) if d not in fixos]
    u = np.zeros(2 * n)
    u[livres] = np.linalg.solve(K[np.ix_(livres, livres)], F[livres])
    M = np.zeros(n); V = np.zeros(n)
    for i, (k, fe, g) in enumerate(fe_all):
        f = k @ u[g] - fe                 # forcas de extremidade do elemento
        if i == 0:
            V[0], M[0] = f[0], -f[1]
        V[i + 1], M[i + 1] = -f[2], f[3]
    return x, M, V, u[0::2]


def _segmentos(L, pos):
    p = sorted(v for v in (pos or []) if 1e-6 < v < L - 1e-6)
    b = [0.0] + p + [L]
    return list(zip(b[:-1], b[1:]))


def _comp_flamb(L, vinc, pos):
    """Comprimento de flambagem com travamentos: sem travamento = K*L; com travamentos = maior trecho
    (K = 1 entre travamentos; no balanco o trecho da ponta livre usa K = 2,1)."""
    segs = _segmentos(L, pos)
    if len(segs) == 1:
        return K_VINC[vinc] * L
    out = 0.0
    for i, (a, b) in enumerate(segs):
        k = 2.1 if (vinc == 'balanco' and i == len(segs) - 1) else 1.0
        out = max(out, k * (b - a))
    return out


def capacidade(sec, mat, L, vinculo='biapoiada', tipo='q', eixo='forte', a=None, N_fixo=0.0, q_fixo=0.0,
               trav_lateral=None, trav_plano=None, lateral_torcao=True, aplicacao='centro',
               gama=1.4, peso_proprio=True, lim_flecha=250, ne=60, memoria=True, beta=0.0, unidade='kN'):
    """tipo: 'compressao' | 'tracao' | 'q' (kN/m) | 'P' (kN em x = a) | 'N+q' (N_fixo de compressao,
    q maximo) | 'q+N' (q_fixo, N de compressao maximo). Cargas de entrada e de saida CARACTERISTICAS;
    ELU com gama (variavel) e 1,25 (peso proprio)."""
    if L <= 0:
        raise ValueError('Comprimento deve ser maior que zero')
    if vinculo not in K_VINC:
        raise ValueError(f'vinculo invalido: {vinculo}')
    norma = norma_da_secao(sec)
    mod = nbr14762 if norma == 'NBR 14762' else nbr8800
    E = mat.E
    # giro do perfil (beta, graus, como nas barras do modelo): a carga transversal (vertical) se decompoe
    # em z' (cos beta -> My, Vz, flecha com Iy) e y' (sen beta -> Mz, Vy, flecha com Iz).
    # eixo = 'fraco' (versao anterior) equivale a beta = 90.
    if eixo == 'fraco' and not beta:
        beta = 90.0
    cb_, sb_ = math.cos(math.radians(beta)), math.sin(math.radians(beta))
    cb_ = 0.0 if abs(cb_) < 1e-12 else cb_
    sb_ = 0.0 if abs(sb_) < 1e-12 else sb_
    EI = 1.0                     # momentos independem de EI (EI constante); flechas divididas por E*I depois
    if tipo == 'P' and a is None:
        a = L if vinculo == 'balanco' else L / 2
    # comprimentos de flambagem
    Ly = _comp_flamb(L, vinculo, trav_plano)
    Lz = _comp_flamb(L, vinculo, trav_lateral)
    Lt = Lz if lateral_torcao else K_VINC[vinculo] * L
    comp = dict(Ly=Ly, Lz=Lz, Lt=Lt, Lb=Lz, Cb=None, Ct_An=None, a=None)
    R = mod.resistencias(sec, mat, comp)
    # trechos entre travamentos laterais: Lb e Cb proprios
    segs = _segmentos(L, trav_lateral)
    desestab = aplicacao == 'superior'
    kalt = KL_BALANCO_DESESTAB if (desestab and vinculo == 'balanco') else 1.0
    Rseg = []
    for i, (s0, s1) in enumerate(segs):
        Lb = (s1 - s0) * kalt          # vao: K = 1 para FLT entre apoios com giro de torcao impedido
        Lt_s = (s1 - s0) if lateral_torcao else Lt
        cs = dict(comp, Lb=Lb, Lt=Lt_s, Lt_flt=Lt_s * kalt)
        Rseg.append(mod.resistencias(sec, mat, cs) if (Lb, Lt_s, kalt) != (Lz, Lt, 1.0) else R)
    # esforcos unitarios
    pp = sec.peso if peso_proprio else 0.0                  # kN/m
    x, Mq, Vq, wq = _viga(L, vinculo, EI, q=1.0, ne=ne, a=a if tipo == 'P' else None)
    if tipo == 'P':
        _, MP, VP, wP = _viga(L, vinculo, EI, P=1.0, a=a, ne=ne)
    else:
        MP = VP = wP = np.zeros_like(x)
    seg_de = np.array([min(i for i, (s0, s1) in enumerate(segs) if xi <= s1 + 1e-9) for xi in x])
    # Cb por trecho (balanco: 1,0); depende da forma do diagrama -> calcula com a carga do tipo
    forma = MP if tipo == 'P' else Mq
    Cbs = []
    for i, (s0, s1) in enumerate(segs):
        msk = (x >= s0 - 1e-9) & (x <= s1 + 1e-9)
        xs = np.linspace(s0, s1, 21)
        if vinculo == 'balanco':
            Cbs.append(1.0)
        else:
            cb = calc_cb(np.interp(xs, x[msk], np.abs(forma[msk])))
            Cbs.append(round(cb / CB_DESESTAB if desestab else cb, 3))
    MyRd = [Rseg[i]['_flex_y'](Cbs[i]) for i in range(len(segs))]
    # cargas criticas de Euler de cada plano (amplificacao B1 = 1/(1 - Nsd/Ne), Cm = 1 a favor da seguranca)
    Ne_y = math.pi**2 * E * sec.Iy / Ly**2          # flexao em torno de y' (My)
    Ne_z = math.pi**2 * E * sec.Iz / Lz**2          # flexao em torno de z' (Mz)

    def esforcos(lam):
        """Esforcos de calculo (ELU) para o fator lam da carga variavel."""
        if tipo in ('compressao', 'tracao', 'q+N'):
            N = (gama * lam) * (1 if tipo == 'tracao' else -1)
        else:
            N = -gama * N_fixo if tipo == 'N+q' else 0.0
        qd = GAMA_G * pp + gama * (lam if tipo in ('q', 'N+q') else (q_fixo if tipo == 'q+N' else 0.0))
        Pd = gama * lam if tipo == 'P' else 0.0
        M = qd * Mq + Pd * MP
        V = qd * Vq + Pd * VP

        def b1(Ne):
            if N >= 0:
                return 1.0
            return math.inf if -N >= Ne else 1.0 / (1.0 + N / Ne)
        B1y = b1(Ne_y) if cb_ else 1.0
        B1z = b1(Ne_z) if sb_ else 1.0
        return N, M * cb_ * B1y, M * sb_ * B1z, V * cb_, V * sb_, (B1y, B1z)

    def razao(lam, detalhe=False):
        N, My_, Mz_, Vz_, Vy_, B1 = esforcos(lam)
        if not all(math.isfinite(b) for b in B1):
            return (math.inf, 'instabilidade (N >= Ne)', 0.0) if detalhe else math.inf
        pior, qual, xc = 0.0, '', 0.0
        for i in range(len(x)):
            for nome, r in mod.verificar_ponto(R, N, Vy_[i], Vz_[i], My_[i], Mz_[i], MyRd[seg_de[i]]):
                if r > pior:
                    pior, qual, xc = r, nome, float(x[i])
        return (pior, qual, xc) if detalhe else pior

    # bissecao do fator de carga (ELU)
    r0 = razao(0.0)
    if r0 >= 1.0:
        lam_elu = 0.0
    else:
        hi = 1.0
        while razao(hi) < 1.0 and hi < 1e7:
            hi *= 2
        lo = hi / 2 if hi > 1 else 0.0
        for _ in range(48):
            mid = (lo + hi) / 2
            if razao(mid) < 1.0:
                lo = mid
            else:
                hi = mid
            if hi - lo < 1e-6 * max(hi, 1e-9):
                break
        lam_elu = lo
    r_elu, crit_elu, x_elu = razao(lam_elu * 0.999999, detalhe=True) if lam_elu > 0 else razao(0.0, detalhe=True)

    # ELS: flecha com cargas caracteristicas
    lam_els, flecha_lim = None, None
    transversal = tipo in ('q', 'P', 'N+q') or (tipo == 'q+N' and q_fixo) or pp
    if lim_flecha and transversal:
        Lref = 2 * L if vinculo == 'balanco' else L
        flecha_lim = Lref / lim_flecha
        # flecha resultante dos 2 planos para a carga vertical (w calculado com EI = 1)
        kw_ = math.hypot(cb_ / (E * sec.Iy), sb_ / (E * sec.Iz))
        w_fix = kw_ * np.abs(pp * wq + (q_fixo * wq if tipo == 'q+N' else 0.0)).max()
        if tipo in ('q', 'N+q', 'P'):
            w_un = kw_ * np.abs(wP if tipo == 'P' else wq).max()
            lam_els = max(0.0, (flecha_lim - w_fix) / w_un) if w_un > 0 else None
        elif w_fix > flecha_lim:
            lam_els = 0.0
    lam = lam_elu if lam_els is None else min(lam_elu, lam_els)
    governa = 'ELU' if lam_els is None or lam_elu <= lam_els else 'ELS'
    un = {'q': 'kN/m', 'N+q': 'kN/m', 'P': 'kN'}.get(tipo, 'kN')
    out = dict(norma=norma, perfil=sec.nome, kg_m=sec.massa or sec.A * 7850.0, unidade=un,
               max=lam, governa=governa, elu=lam_elu, elu_calculo=lam_elu * gama, crit_elu=crit_elu, x_elu=x_elu,
               els=lam_els, flecha_lim=flecha_lim, Ly=Ly, Lz=Lz, Lt=Lt, Cb=Cbs, segmentos=segs, Ne_y=Ne_y, Ne_z=Ne_z, beta=beta,
               NcRd=R['comp']['NcRd'], modo_c=R['comp']['modo'], NtRd=R['NtRd'],
               MyRd=[m['MRd'] for m in MyRd], modo_My=[m.get('modo', '') for m in MyRd],
               MzRd=R['MzRd']['MRd'], VzRd=R['VzRd'], VyRd=R['VyRd'], pp=pp)
    if memoria:
        out['memoria'] = _memoria(sec, mat, L, vinculo, tipo, beta, a, N_fixo, q_fixo, aplicacao, gama, pp,
                                  lim_flecha, out, esforcos, lam_elu, unidade)
    return out


def _f(v, d=2):
    return '-' if v is None or not math.isfinite(v) else f'{v:.{d}f}'.replace('.', ',')


KGF = 1 / 0.00980665          # kgf por kN


def _memoria(sec, mat, L, vinc, tipo, beta, a, N_fixo, q_fixo, aplic, gama, pp, lim, r, esforcos, lam, unidade='kN'):
    k = KGF if unidade == 'kgf' else 1.0
    uF, uq, uM = ('kgf', 'kgf/m', 'kgf.m') if unidade == 'kgf' else ('kN', 'kN/m', 'kN.m')
    uR = uq if r['unidade'] == 'kN/m' else uF

    def F(v, d=2):
        return _f(None if v is None else v * k, d)
    nomes = {'compressao': 'compressão axial', 'tracao': 'tração axial', 'q': 'carga distribuída q (vertical)',
             'P': f'carga concentrada P (vertical) em x = {_f(a)} m',
             'N+q': f'N = {F(N_fixo)} {uF} (compressão) fixo + q máximo',
             'q+N': f'q = {F(q_fixo)} {uq} fixo + N (compressão) máximo'}
    cb_, sb_ = math.cos(math.radians(beta)), math.sin(math.radians(beta))
    L_ = [f'CAPACIDADE DE BARRA ISOLADA - {r["norma"]}',
          f'Perfil: {sec.nome}   ({_f(r["kg_m"])} kg/m; A = {_f(sec.A * 1e4)} cm2; Iy = {_f(sec.Iy * 1e8, 1)} cm4; Iz = {_f(sec.Iz * 1e8, 1)} cm4)',
          f'Aço: {mat.nome}  fy = {_f(mat.fy / 1e3, 0)} MPa  fu = {_f(mat.fu / 1e3, 0)} MPa  E = {_f(mat.E / 1e6, 0)} GPa',
          f'Vão L = {_f(L, 3)} m, {NOMES_VINC[vinc]}; carga: {nomes[tipo]}',
          f"Giro do perfil β = {_f(beta, 1)}°: carga vertical em z' x cos β = {_f(cb_, 3)} (My, Iy) e em y' x sen β = {_f(sb_, 3)} (Mz, Iz)",
          f'Aplicação da carga: {aplic}' + ((' - carga desestabilizante: Cb = 1,0 e Lb, Lt x 2,0 (AS 4100 Tab. 5.6.3, kl = 2,0)'
                                             if vinc == 'balanco' else
                                             ' - carga desestabilizante: Cb* = Cb / 1,4 (Helwig, Frank & Yura 1997; Comentário AISC 360-22 F1)')
                                            + '. Critério complementar, fora da NBR: as fórmulas de Me da norma valem para carga no centro de torção.'
                                            if aplic == 'superior' else ''),
          (f'Majoração: variável x {_f(gama)}; peso próprio {F(pp, 3)} {uq} x {_f(GAMA_G)}' if pp
           else f'Majoração: variável x {_f(gama)}; sem peso próprio'),
          '',
          'COMPRIMENTOS DE FLAMBAGEM',
          f'  Ly = {_f(r["Ly"], 3)} m   Lz = {_f(r["Lz"], 3)} m   Lt = {_f(r["Lt"], 3)} m  (sem travamento: K x L, K = {_f(K_VINC[vinc])})',
          '  trechos entre travamentos laterais (Lb; Cb): ' + '; '.join(
              f'{_f(s0)}-{_f(s1)} m (Cb = {_f(c, 3)})' for (s0, s1), c in zip(r['segmentos'], r['Cb'])),
          '',
          'RESISTÊNCIAS DE CÁLCULO',
          f'  NcRd = {F(r["NcRd"])} {uF} ({r["modo_c"]})',
          f'  NtRd = {F(r["NtRd"])} {uF}',
          '  MyRd = ' + '; '.join(f'{F(m, 3)} {uM} ({md})' for m, md in zip(r['MyRd'], r['modo_My'])),
          f'  MzRd = {F(r["MzRd"], 3)} {uM}',
          f'  VzRd = {F(r["VzRd"])} {uF}   VyRd = {F(r["VyRd"])} {uF}',
          '']
    N, My, Mz, Vz, Vy, (B1y, B1z) = esforcos(lam)

    def mx(v):
        return float(np.abs(v).max())
    L_ += ['ELU (carga característica máxima pelo ELU)',
           f'  máximo = {F(r["elu"], 3)} {uR}  (cálculo: {F(r["elu_calculo"], 3)} {uR})',
           f'  esforços de cálculo nesse nível: Nsd = {F(N)} {uF}; My,sd = {F(mx(My), 3)} {uM} (B1 = {_f(B1y, 3)}); '
           f'Mz,sd = {F(mx(Mz), 3)} {uM} (B1 = {_f(B1z, 3)}); Vz,sd = {F(mx(Vz))} {uF}; Vy,sd = {F(mx(Vy))} {uF}',
           f'  Ne,y = {F(r["Ne_y"], 1)} {uF}   Ne,z = {F(r["Ne_z"], 1)} {uF}',
           f'  verificação determinante: {r["crit_elu"]} em x = {_f(r["x_elu"])} m']
    if r['els'] is not None:
        L_ += ['', 'ELS (flecha resultante dos 2 planos, cargas características)',
               f'  limite = {"2L" if vinc == "balanco" else "L"}/{lim:g} = {_f(r["flecha_lim"] * 1000, 1)} mm',
               f'  máximo = {F(r["els"], 3)} {uR}']
    L_ += ['', f'RESULTADO: carga característica máxima = {F(r["max"], 3)} {uR}  (governa {r["governa"]})']
    return '\n'.join(L_)


def curva(sec, mat, vinculo, frac_lateral, frac_plano, Lmin=0.5, Lmax=12.0, passo=0.5, a_frac=None, **kw):
    """Carga maxima x vao (travamentos nas mesmas fracoes do vao). Retorna lista de dict L, elu, els, max."""
    out = []
    L = Lmin
    while L <= Lmax + 1e-9:
        try:
            r = capacidade(sec, mat, L, vinculo, trav_lateral=[f * L for f in frac_lateral],
                           trav_plano=[f * L for f in frac_plano], ne=30, memoria=False,
                           a=None if a_frac is None else a_frac * L, **kw)
            out.append(dict(L=round(L, 3), elu=r['elu'], els=r['els'], max=r['max']))
        except (ValueError, ZeroDivisionError, np.linalg.LinAlgError):
            pass
        L += passo
    return out
