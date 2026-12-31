"""
NBR 14762:2010 - Perfis formados a frio. Metodo da Resistencia Direta (Anexo C) com
cargas criticas local e distorcional obtidas pelo Metodo das Faixas Finitas (fsm.py).
Perfil U simples e 2U: tambem pelo Metodo das Larguras Efetivas (9.2), na compressao e na flexao em torno do
eixo perpendicular a alma; vale o MENOR dos dois metodos.

gama: compressao 1,20 | flexao 1,10 | tracao 1,10 (escoamento) / 1,35 (ruptura fora da ligacao) /
      1,65 (ruptura na regiao da ligacao) | cortante 1,10
"""
from __future__ import annotations
import math
from . import fsm
from .comum import (cargas_globais, momento_critico_flt, chi_compressao, ligacoes_composta, barras_isoladas,
                    momento_critico_cantoneira, TIPOS_CANTONEIRA, momento_critico_u_eixo_fraco,
                    TIPOS_U_ANEXO_E)
from .. import secoes as S

G_COMP, G_FLEX, G_TRAC, G_RUPT, G_CORT = 1.20, 1.10, 1.10, 1.35, 1.10
G_LIG = 1.65          # ruptura da secao liquida na regiao da ligacao (9.6.2-c)
G_ESMAG = 1.35        # esmagamento da alma (Anexo D)


def _mrd_local(Rref, Ncr):
    """Reducao por flambagem local (MRD): Rref = resistencia global."""
    lam = math.sqrt(Rref / Ncr) if Ncr not in (0, float('inf')) else 0.0
    if lam <= 0.776:
        return Rref, lam
    return Rref * (1 - 0.15 / lam**0.8) / lam**0.8, lam


MODO_LARG_EF = 'local (larguras efetivas)'
K_MESA_U = 0.43       # elemento AL (uma borda livre) sob compressao uniforme


def _largura_efetiva(b, t, k, sig, E):
    """Largura efetiva do elemento (9.2.2): lambda_p = (b/t) / [0,95 (k E/sigma)^0,5]."""
    lam = (b / t) / (0.95 * math.sqrt(k * E / sig))
    return b if lam <= 0.673 else b * (1 - 0.22 / lam) / lam


def _planos_u(sec):
    """(mesa, alma, t) em m: larguras planas do U simples, sem as dobras (valem para qualquer raio interno)."""
    g = sec.geometria[0]
    pts = g['pts']
    alma = 2 * max(abs(z) for y, z in pts if abs(y) < 1e-9)
    return pts[0][0] - pts[1][0], alma, g['t'][0]


def area_efetiva_u(sec, E, sig):
    """Area efetiva (m2) do U simples sob compressao uniforme sig: mesas AL (k = 0,43) e alma AA (k = 4)."""
    b, h, t = _planos_u(sec)
    return sec.A - t * (2 * (b - _largura_efetiva(b, t, K_MESA_U, sig, E)) + h - _largura_efetiva(h, t, 4.0, sig, E))


def modulo_efetivo_u(sec, E, sig):
    """Wef (m3) da fibra comprimida do U simples na flexao em torno do eixo y (perpendicular a alma), com
    tensao sig nessa fibra. Mesa comprimida AL (k = 0,43); alma AA com k = 4 + 2(1-psi) + 2(1-psi)^3.
    Desconta da secao bruta as faixas nao efetivas e itera a posicao da linha neutra."""
    b, h, t = _planos_u(sec)
    c = sec.dims[0] / 2                        # fibra extrema
    db = b - _largura_efetiva(b, t, K_MESA_U, sig, E)
    zn = 0.0                                   # linha neutra, a partir da meia altura (+ = lado comprimido)
    for _ in range(100):
        psi = (-h / 2 - zn) / (h / 2 - zn)
        k = 4 + 2 * (1 - psi) + 2 * (1 - psi)**3
        ef = _largura_efetiva(h, t, k, sig * (h / 2 - zn) / (c - zn), E)
        b1 = ef / (3 - psi)
        b2 = ef / 2 if psi <= -0.236 else ef - b1
        dh = max(0.0, h / 2 - zn - b1 - b2)    # faixa da alma comprimida nao efetiva
        faixas = [(db * t, c - t / 2, db * t**3 / 12), (dh * t, h / 2 - b1 - dh / 2, t * dh**3 / 12)]
        A = sec.A - sum(a for a, _, _ in faixas)
        novo = -sum(a * z for a, z, _ in faixas) / A
        if abs(novo - zn) < 1e-9 * c:
            break
        zn = novo
    Ief = sec.Iy - sum(i + a * z**2 for a, z, i in faixas) - A * novo**2
    return Ief / (c - novo)


def _u_do_perfil(sec):
    """(perfil U isolado, quantidade) para o metodo das larguras efetivas; (None, 0) nos demais tipos.
    2U: cada U tem as proprias mesas AL e alma AA, com a mesma linha neutra -> 2 x o U isolado."""
    if sec.tipo == 'U':
        return sec, 1
    if sec.tipo == '2U':
        return sec.secao_componente, 2
    return None, 0


def compressao(sec, mat, Ly, Lz, Lt, crit):
    A, fy, E, G = sec.A, mat.fy, mat.E, mat.G
    ge = cargas_globais(sec, E, G, Ly, Lz, Lt)
    lam0 = math.sqrt(A * fy / ge['Ne'])
    chi = chi_compressao(lam0)
    NcRe = chi * A * fy
    Nl = crit['N']['local'][0] * A if crit else float('inf')
    Nd = crit['N']['dist'][0] * A if crit else float('inf')
    NcRl, laml = _mrd_local(NcRe, Nl)
    lamd = math.sqrt(A * fy / Nd) if Nd != float('inf') else 0.0
    NcRdist = A * fy if lamd <= 0.561 else A * fy * (1 - 0.25 / lamd**1.2) / lamd**1.2
    casos = [(NcRe, 'global'), (NcRl, 'local'), (NcRdist, 'distorcional')]
    u, n_u = _u_do_perfil(sec)
    NcRef = n_u * area_efetiva_u(u, E, chi * fy) * chi * fy if u else None      # larguras efetivas
    if NcRef is not None:
        casos.append((NcRef, MODO_LARG_EF))
    NcR, modo = min(casos, key=lambda v: v[0])
    if NcR >= A * fy * 0.9999:
        modo = 'escoamento'
    return dict(NcRd=NcR / G_COMP, modo=modo, chi=chi, lam0=lam0, Ne=ge['Ne'], Nl=Nl, Ndist=Nd,
                lam_l=laml, lam_d=lamd, NcRe=NcRe / G_COMP, NcRl=NcRl / G_COMP, NcRdist=NcRdist / G_COMP,
                NcRef=None if NcRef is None else NcRef / G_COMP)


def tracao(sec, mat, Ct_An=None, An0_Ag=1.0):
    """NBR 14762 9.6.2:
      a) escoamento da secao bruta             A fy / 1,10
      b) ruptura da secao liquida fora da ligacao  An0 fu / 1,35   (An0_Ag = An0/Ag, 1,0 = sem furos)
      c) ruptura na regiao da ligacao          Ct An fu / 1,65  (Ct_An = Ct*An/Ag; None = ligacao nao
         informada -> item c nao verificado)."""
    N = min(sec.A * mat.fy / G_TRAC, An0_Ag * sec.A * mat.fu / G_RUPT)
    if Ct_An is not None:
        N = min(N, Ct_An * sec.A * mat.fu / G_LIG)
    return N


def excentricidade_ligacao(sec):
    """x (m): distancia do centroide a face externa do elemento conectado (alma do U, aba da cantoneira).
    Usa a menor distancia do centroide as faces externas do perfil: correto para U/Ue ligados pela alma e
    cantoneira de abas iguais; em cantoneira de abas desiguais corresponde a aba MAIOR ligada (informe
    "x" se a aba menor for a conectada)."""
    import numpy as np
    pts = [(np.array(g['pts']), max(g['t'])) for g in sec.geometria if not g.get('solido')]
    if not pts:
        raise ValueError('excentricidade da ligacao: perfil sem geometria de parede fina - informe "x"')
    out = float('inf')
    for k, c in ((0, sec.yc), (1, sec.zc)):
        lo = min(P[:, k].min() - t / 2 for P, t in pts)
        hi = max(P[:, k].max() + t / 2 for P, t in pts)
        out = min(out, c - lo, hi - c)
    return out


def ct_ligacao(sec, lig):
    """Coeficiente Ct de reducao da area liquida na regiao da ligacao (NBR 14762:2010, 9.6.2;
    confira os limites com a norma). lig = {"tipo": "parafusada"|"soldada", "Lc": comprimento da ligacao
    na direcao da forca (m), "todos": true se todos os elementos do perfil estao conectados,
    "An_Ag": An/Ag (furos; padrao 1,0), "x": excentricidade (m, opcional)}.
      todos os elementos conectados: Ct = 1,0
      cantoneiras e perfis U PARAFUSADOS (2 ou mais parafusos na direcao da forca):
                   Ct = 1 - 1,2 x/Lc   (0,4 <= Ct <= 0,9)      [9.6.2-c, item 3]
      cantoneira com soldas longitudinais: Ct = 1 - 1,2 x/Lc  (0,4 <= Ct <= 0,9)
      perfil U com soldas longitudinais:   Ct = 1 - 0,36 x/Lc (0,5 <= Ct <= 0,9)   [9.6.2-c, item 4]
    tipo ausente = "parafusada" (a favor da seguranca). Ligacao com 1 parafuso (ou todos na mesma secao
    transversal) usa Ct = 2,5 d/g <= 1,0 -> informe Ct_An diretamente.
    Retorna dict(Ct, x, Lc, Ct_An, regra)."""
    An_Ag = float(lig.get('An_Ag', 1.0))
    if lig.get('todos'):
        return dict(Ct=1.0, x=None, Lc=lig.get('Lc'), Ct_An=An_Ag, regra='todos os elementos conectados')
    Lc = float(lig.get('Lc') or 0)
    if Lc <= 0:
        raise ValueError('ligacao: informe Lc (comprimento da ligacao, m) - distancia entre o 1o e o ultimo '
                         'parafuso (ou comprimento do cordao de solda) na direcao da forca')
    x = float(lig['x']) if lig.get('x') else excentricidade_ligacao(sec)
    soldada = str(lig.get('tipo', 'parafusada')).lower().startswith('sold')
    if sec.tipo in ('L', '2L', '2LF'):
        Ct, regra = min(0.9, max(0.4, 1 - 1.2 * x / Lc)), f'cantoneira {"soldada" if soldada else "parafusada"}: 1 - 1,2 x/Lc'
    elif sec.tipo in ('U', 'Ue', '2U', '2Ue') and soldada:
        Ct, regra = min(0.9, max(0.5, 1 - 0.36 * x / Lc)), 'perfil U com soldas longitudinais: 1 - 0,36 x/Lc'
    elif sec.tipo in ('U', 'Ue', '2U', '2Ue'):
        Ct, regra = min(0.9, max(0.4, 1 - 1.2 * x / Lc)), 'perfil U parafusado: 1 - 1,2 x/Lc'
    else:
        raise ValueError(f'ligacao: Ct automatico so para cantoneiras e perfis U (perfil {sec.tipo}) - informe Ct_An')
    return dict(Ct=Ct, x=x, Lc=Lc, Ct_An=Ct * An_Ag, regra=regra)


def flexao(sec, mat, eixo, Lz, Lt, Cb, crit, com_flt=True):
    """eixo 'y' (forte, My) ou 'z' (fraco, Mz). Retorna MRd (menor entre os dois sentidos)."""
    W = sec.Wy if eixo == 'y' else sec.Wz
    fy, E, G = mat.fy, mat.E, mat.G
    # FLT so na flexao em torno do eixo de MAIOR inercia (em torno do menor nao ha instabilidade lateral),
    # exceto cantoneira simples: flexao em torno do eixo perpendicular ao de simetria -> Anexo E
    # e U/Ue no eixo fraco (perpendicular ao de simetria): 9.8.2.2 + Anexo E, Me depende do sentido (Cs)
    cantoneira = sec.tipo in TIPOS_CANTONEIRA
    u_fraco = (com_flt and eixo == 'z' and sec.tipo in TIPOS_U_ANEXO_E and abs(sec.alpha) < 1e-6
               and sec.Iz < sec.Iy * 0.999)
    if not cantoneira and ((eixo == 'y' and sec.Iy < sec.Iz * 0.999) or (eixo == 'z' and sec.Iz < sec.Iy * 0.999)):
        com_flt = False

    def _chi(Me):
        lam0 = math.sqrt(W * fy / Me)
        chi = 1.0 if lam0 <= 0.6 else (1.11 * (1 - 0.278 * lam0**2) if lam0 < 1.336 else 1 / lam0**2)
        return min(chi, 1.0)
    if com_flt:
        Me = (momento_critico_cantoneira(sec, E, G, Lz, Lt, Cb, eixo)[0] if cantoneira
              else momento_critico_flt(sec, E, G, Lz, Lt, Cb, eixo))
        chi = _chi(Me)
    else:
        Me, chi = float('inf'), 1.0
    MRe = chi * W * fy
    u, n_u = _u_do_perfil(sec)
    melhor = None
    for sinal in ('+', '-'):
        anexo_e = None
        if u_fraco:
            Me, Cs, j = momento_critico_u_eixo_fraco(sec, E, G, Lz, Lt, sinal)
            chi = _chi(Me)
            MRe = chi * W * fy
            anexo_e = dict(Cs=Cs, j=j)
        c = crit[sinal + ('My' if eixo == 'y' else 'Mz')] if crit else None
        Ml = c['local'][0] * W if c else float('inf')
        Md = c['dist'][0] * W if c else float('inf')
        MRl, laml = _mrd_local(MRe, Ml)
        lamd = math.sqrt(W * fy / Md) if Md != float('inf') else 0.0
        MRdist = W * fy if lamd <= 0.673 else W * fy * (1 - 0.22 / lamd) / lamd
        casos = [(MRe, 'FLT' if chi < 1 else 'escoamento'), (MRl, 'local'), (MRdist, 'distorcional')]
        if u and eixo == 'y':
            casos.append((n_u * modulo_efetivo_u(u, E, chi * fy) * chi * fy, MODO_LARG_EF))
        MR, modo = min(casos, key=lambda v: v[0])
        r = dict(MRd=MR / G_FLEX, modo=modo,
                 chi_flt=chi, Me=Me, Ml=Ml, Mdist=Md, sentido=sinal)
        if anexo_e:
            r['anexo_e'] = anexo_e
        if melhor is None or r['MRd'] < melhor['MRd']:
            melhor = r
    return melhor


def _almas(sec, eixo):
    """(h plano, t, n_almas, kv) para cortante."""
    d = [v * 1000 for v in sec.dims]
    t = d[3] if sec.tipo in ('Z', 'Ze', '2Ue') else (d[2] if sec.tipo in ('2L', '2LF', '2U') else d[-1])
    ri = S.FATOR_RI * t
    # compostos de 2 perfis: 2L (2 abas verticais b1 / 2 horizontais b2), 2U (2 almas / 4 mesas), CU (caixa)
    if sec.tipo in ('2L', '2LF'):
        return (d[0] - (t + ri), t, 2, 1.2) if eixo == 'z' else (d[1] - (t + ri), t, 2, 1.2)
    if sec.tipo == '2U':
        return (d[0] - 2 * (t + ri), t, 2, 5.0) if eixo == 'z' else (d[1] - (t + ri), t, 4, 1.2)
    if sec.tipo == 'CU':
        return (d[0] - 2 * (t + ri), t, 2, 5.0) if eixo == 'z' else (2 * d[1] - 2 * (t + ri), t, 2, 5.0)
    if eixo == 'z':          # cortante Vz' (paralelo a alma)
        if sec.tipo in ('U', 'Ue', 'Z', 'Ze', 'IE', '2Ue', 'Cr', 'CA'):
            h = d[0] - 2 * (t + ri)
            n = 2 if sec.tipo in ('IE', '2Ue', 'Cr', 'CA') else 1
            return h, t, n, 5.0
        if sec.tipo == 'TR':
            return d[0] - 2 * (t + ri), t, 2, 5.0
        if sec.tipo == 'L':
            return d[0] - (t + ri), t, 1, 1.2
    else:                    # cortante Vy' (paralelo as mesas)
        if sec.tipo in ('U', 'Z'):
            return d[1] - (t + ri), t, 2, 1.2
        if sec.tipo in ('Ue', 'Ze', 'IE', '2Ue', 'CA', 'Cr'):
            n = 4 if sec.tipo in ('IE', '2Ue', 'CA') else 2
            return d[1] - 2 * (t + ri), t, n, 5.0
        if sec.tipo == 'TR':
            return d[1] - 2 * (t + ri), t, 2, 5.0
        if sec.tipo == 'L':
            return d[1] - (t + ri), t, 1, 1.2
    return None


def cortante(sec, mat, eixo):
    a = _almas(sec, eixo)
    if a is None:
        return float('inf')
    h, t, n, kv = a
    h, t = h / 1000, t / 1000
    E, fy = mat.E, mat.fy
    r = math.sqrt(E * kv / fy)
    if h / t <= 1.08 * r:
        V = 0.6 * fy * h * t
    elif h / t <= 1.4 * r:
        V = 0.65 * t**2 * math.sqrt(kv * fy * E)
    else:
        V = 0.905 * E * kv * t**3 / h
    return n * V / G_CORT


# Anexo D (esmagamento da alma): {tipo de tabela: {(enrijecido, duas mesas, interna): [(alfa, ar, ac, ah), ...]}}.
# Quando a tabela traz mesa conectada e nao conectada ao apoio, ficam as duas linhas e vale a MENOR resistencia
# (o modelo nao informa a fixacao da mesa). Lista ausente = caso nao coberto pela norma.
_U_SEM = {(False, False, False): [(4.6, 0.40, 0.60, 0.03)], (False, False, True): [(14.9, 0.32, 0.10, 0.01)],
          (False, True, False): [(2.0, 0.11, 0.37, 0.01)], (False, True, True): [(14.0, 0.47, 0.25, 0.04)]}
ANEXO_D = {
    'I': {(True, False, False): [(10.1, 0.14, 0.28, 0.001)], (True, False, True): [(23.5, 0.17, 0.11, 0.001)],
          (True, True, False): [(15.7, 0.09, 0.08, 0.04)], (True, True, True): [(36.5, 0.14, 0.08, 0.04)],
          (False, False, False): [(10.1, 0.14, 0.28, 0.001)], (False, False, True): [(23.5, 0.17, 0.11, 0.001)]},
    'U': {(True, False, False): [(4.6, 0.14, 0.35, 0.02), (4.3, 0.14, 0.35, 0.02)],
          (True, False, True): [(15.8, 0.23, 0.14, 0.01)],
          (True, True, False): [(8.6, 0.08, 0.12, 0.048), (15.8, 0.32, 0.05, 0.04)],
          (True, True, True): [(23.0, 0.10, 0.08, 0.031), (25.9, 0.52, 0.15, 0.001)], **_U_SEM},
    'Z': {(True, False, False): [(4.6, 0.14, 0.35, 0.02), (5.7, 0.09, 0.02, 0.001)],
          (True, False, True): [(15.8, 0.23, 0.14, 0.01)],
          (True, True, False): [(10.3, 0.05, 0.16, 0.052), (15.8, 0.32, 0.05, 0.04)],
          (True, True, True): [(25.9, 0.07, 0.07, 0.04), (25.9, 0.52, 0.15, 0.001)], **_U_SEM},
    'Cr': {(True, False, False): [(4.0, 0.25, 0.68, 0.04)], (True, False, True): [(19.5, 0.13, 0.13, 0.04)]},
}
TABELA_D = {'IE': ('I', True), '2Ue': ('I', True), '2U': ('I', False), 'U': ('U', False), 'Ue': ('U', True),
            'Z': ('Z', False), 'Ze': ('Z', True), 'Cr': ('Cr', True)}
C_MIN_D = 0.020          # comprimento minimo de atuacao da forca (m)


def esmagamento_alma(sec, mat, c, interna, duas_mesas=False):
    """FRd (kN) do Anexo D para forca concentrada na alma sem enrijecedor, ou None se a norma nao cobre o caso
    (perfil fora das Tabelas D.1 a D.4, ou h/t > 200, que exige enrijecedor). c em m (minimo 20 mm); acima dos
    limites de validade (c/t, c/h) o valor e cortado no limite, a favor da seguranca."""
    tab = TABELA_D.get(sec.tipo)
    linhas = ANEXO_D[tab[0]].get((tab[1], bool(duas_mesas), bool(interna))) if tab else None
    if not linhas:
        return None
    h, t, n_almas, _ = _almas(sec, 'z')
    if h / t > 200:
        return None
    c = min(max(c, C_MIN_D) * 1000, (200 if tab[0] == 'Cr' else 210) * t, (1.0 if tab[0] == 'I' else 2.0) * h)
    f = min(a * (1 - ar * math.sqrt(S.FATOR_RI)) * (1 + ac * math.sqrt(c / t)) * (1 - ah * math.sqrt(h / t))
            for a, ar, ac, ah in linhas)
    return n_almas * f * (t / 1000)**2 * mat.fy / G_ESMAG


def resistencias(sec, mat, comp):
    """Resistencias independentes da combinacao (Cb tratado a parte para My)."""
    crit = fsm.criticos(sec, mat.E)
    Ly, Lz, Lt, Lb = comp['Ly'], comp['Lz'], comp['Lt'], comp['Lb']
    c = compressao(sec, mat, Ly, Lz, Lt, crit)
    if getattr(sec, 'espacado', False):      # 2LF: sem 'a' vale so 2 cantoneiras isoladas; com 'a', nunca menos que isso
        um = sec.secao_componente
        c1 = compressao(um, mat, Ly, Lz, Lt, fsm.criticos(um, mat.E))
        if barras_isoladas(sec, comp) or 2 * c1['NcRd'] > c['NcRd']:
            c = dict(c1, NcRd=2 * c1['NcRd'], NcRe=2 * c1['NcRe'], NcRl=2 * c1['NcRl'], NcRdist=2 * c1['NcRdist'],
                     modo=c1['modo'] + ', 2 perfis isolados' + (' (sem a)' if barras_isoladas(sec, comp) else ''))
    ct = None
    if comp.get('Ct_An') is None and comp.get('ligacao'):
        ct = ct_ligacao(sec, comp['ligacao'])
    Ct_An = ct['Ct_An'] if ct else comp.get('Ct_An')
    return dict(norma='NBR 14762', crit=crit, comp=c, NtRd=tracao(sec, mat, Ct_An, comp.get('An0_Ag', 1.0)), ct=ct,
                lig=ligacoes_composta(sec, comp),
                VyRd=cortante(sec, mat, 'y'), VzRd=cortante(sec, mat, 'z'),
                MzRd=flexao(sec, mat, 'z', Ly, Lt, 1.0, crit),
                MyRd_semFLT=flexao(sec, mat, 'y', Lb, Lt, 1.0, crit, com_flt=False),
                _flex_y=lambda Cb: flexao(sec, mat, 'y', Lb, comp.get('Lt_flt', Lt), Cb, crit),
                _flex_y_inf=lambda Cb: flexao(sec, mat, 'y', comp['Lb_inf'], max(comp.get('Lt_flt', Lt), comp['Lb_inf']), Cb, crit))


def verificar_ponto(R, N, Vy, Vz, My, Mz, MyRd):
    """Retorna lista de (nome, razao)."""
    out = []
    if N < 0:
        nrd = R['comp']['NcRd']; out.append((f'compressao ({R["comp"]["modo"]})', -N / nrd))
        lig = R.get('lig')
        if lig and lig['razao'] is not None:
            out.append(('ligacoes barra composta (a/ri)', lig['razao']))
    else:
        nrd = R['NtRd']; out.append(('tracao', N / nrd))
    out.append(('flexao My', abs(My) / MyRd['MRd']))
    out.append(('flexao Mz', abs(Mz) / R['MzRd']['MRd']))
    out.append(('N+M (9.9)', abs(N) / nrd + abs(My) / MyRd['MRd'] + abs(Mz) / R['MzRd']['MRd']))
    out.append(('cortante Vz', abs(Vz) / R['VzRd']))
    out.append(('cortante Vy', abs(Vy) / R['VyRd']))
    m0 = R['MyRd_semFLT']['MRd']
    out.append(('M+V alma (9.8.4)', math.sqrt((My / m0)**2 + (Vz / R['VzRd'])**2)))   # raiz: taxa equivalente
    return out
