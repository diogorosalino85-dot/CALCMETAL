"""
Verificacao de todas as barras: ELU (NBR 14762 ou NBR 8800 conforme o perfil) e ELS (flechas).

Parametros por barra (JSON, chave "flambagem"):
  Ky, Kz, Kt  : coeficientes de flambagem (padrao 1,0)  -> Ly = Ky*L (em torno de y'), Lz, Lt
  Ly, Lz, Lt  : comprimentos de flambagem explicitos (m), prevalecem sobre K
  Lb          : distancia entre travamentos laterais para FLT (padrao = Lz)
  Cb          : valor fixo (padrao: calculado pelo diagrama de My na barra; 1,0 se Lb < L)
  Cb          : em balanco (ponta livre sem apoio) o padrao e 1,0
  Ct_An       : Ct*An/Ag para ruptura na regiao da ligacao (NBR 14762: gama 1,65; padrao: nao verifica)
  ligacao     : {"tipo": "parafusada"|"soldada", "Lc": m, "todos": false, "An_Ag": 0.85, "x": m}
                -> Ct calculado quando Ct_An nao e informado: NBR 14762 9.6.2 (formados a frio) ou
                   NBR 8800 5.2.5 (L e U laminados, T: Ct = 1 - ec/Lc, 0,60 a 0,90)
  An0_Ag      : An0/Ag para ruptura da secao liquida fora da ligacao (NBR 14762: gama 1,35; padrao 1,0);
                na NBR 8800 vale como An/Ag (Ct = 1,0) quando nao ha ligacao nem Ct_An
  Lb_inf      : distancia entre travamentos da mesa INFERIOR (m), usada na FLT onde o momento a comprime
                (momento negativo). Padrao: o mesmo Lb da mesa superior
  c_apoio     : largura do apoio (m) para o esmagamento da alma (NBR 14762 Anexo D). Padrao: largura da barra
                que apoia a viga; sem barra, 20 mm (minimo do Anexo D), e nesse caso
                o programa pede o apoio minimo em vez de reprovar. 0 = ligada pela alma, nao verifica
                (padrao em terca e travessa, parafusadas pela alma)
  a           : perfis compostos (2L, 2U): espacamento das ligacoes entre os 2 perfis (m);
                verifica a/r_i <= 1/2 da esbeltez maxima da barra composta (sem 'a' nao verifica)
  aplicacao   : altura de aplicacao da carga transversal p/ FLT: "centro" | "superior" | "inferior".
                "superior" (desestabilizante; criterio complementar, fora da NBR, pois as formulas de Me
                da NBR 14762 9.8.2.2 e da NBR 8800:2024 5.4.2.3 valem para carga no centro de torcao):
                vao -> Cb calculado / 1,4 (Helwig, Frank & Yura 1997; Comentario AISC 360-22 F1:
                Cb x 1,4^(-2y/ho), y = ho/2); balanco -> Cb = 1,0 e Lb, Lt x 2,0 (AS 4100 Tab. 5.6.3).
                Cb informado pelo usuario e usado como esta (sem o ajuste).
                Padrao: "superior" para funcao 'terca' (telha apoiada na mesa), "centro" nas demais.
Esbeltez: compressao KL/r <= 200 (NBR 14762 9.7.4 / NBR 8800 5.3.4) entra na verificacao;
          tracao L/r <= 300 (NBR 14762 9.6.3 / NBR 8800 5.2.8.1, recomendacao) so e informada.
Tirante (barra com "so_tracao"): verifica so a tracao (escoamento e ruptura). Compressao, flexao, cortante,
          interacao N+M e flecha do peso proprio nao se aplicam; L/r vai como informacao (NBR 8800 5.2.8.1).
          Com carga transversal alem do peso proprio, mantem flexao, cortante, N+M e flecha. "limite_flecha"
          informado pelo usuario e sempre verificado.
Chaves de ELS: "funcao": viga | viga_cobertura | terca | travessa | viga_piso | viga_apoia_pilar |
               balanco | pilar | pilar_andar | pilar_fechamento | diagonal ;
               "limite_flecha": 250 (L/250). Padrao em LIMITES_PADRAO; 0 = nao verificar a flecha.
  Pilar automatico: 'pilar_andar' (h/500) se o modelo tiver 2 ou mais niveis de vigas horizontais
  (edificacao de 2+ pavimentos); senao 'pilar' (galpao / 1 pavimento, H/300).
  Viga dividida em trechos: a flecha tambem e medida entre os apoios da viga inteira (elementos.py).
  Balanco (ponta livre detectada ou funcao 'balanco'): flecha da ponta, limite sobre 2L.
  Lb < L sem Cb informado: travamentos igualmente espacados, Cb calculado em cada trecho.
"""
from __future__ import annotations
import math
import numpy as np
from . import nbr14762, nbr8800, nbr6118, nbr8800_mistas, nbr8800_pilares_mistos
from .comum import norma_da_secao, cb as calc_cb
from .. import progresso
from .elementos import Elementos

# NBR 8800:2024 Anexo B (Tabela B.1) - L/limite; 0 = nao verifica. Balanco: limite aplicado sobre 2L.
# Pilares: deslocamento horizontal relativo entre as pontas da barra (galpao: topo x base H/300;
# edificio de 2+ pavimentos: entre pisos h/500; pilar de fechamento: H/250).
# Edificios de 2+ pavimentos: alem do h/500 entre pisos, cada pilar verifica o deslocamento horizontal do
# TOPO da sua prumada em relacao a base, limite H/400 (H = altura da prumada).
LIMITE_GLOBAL = 400
LIMITES_PADRAO = {'viga': 250, 'viga_cobertura': 250, 'terca': 250, 'travessa': 250, 'viga_piso': 350,
                  'viga_apoia_pilar': 500, 'balanco': 250, 'pilar': 300, 'pilar_andar': 500,
                  'pilar_fechamento': 250, 'diagonal': 0, 'tirante': 0}
FUNCOES_PILAR = ('pilar', 'pilar_andar', 'pilar_fechamento')
LAM_COMP, LAM_TRAC = 200.0, 300.0
COMPOSTOS_FSM = ('2L', '2LF', '2U', '2Ue', 'CU', 'IE')
CB_DESESTAB = 1.4               # Helwig/AISC: Cb* = Cb / 1,4 com carga na mesa superior (vao)
ESMAGAMENTO = 'esmagamento da alma (An. D)'
KL_BALANCO_DESESTAB = 2.0       # AS 4100 Tab. 5.6.3: balanco com carga na mesa superior


def _vertical(m, b):
    a, c = m.nos[b.ni], m.nos[b.nf]
    d = np.array([c.x - a.x, c.y - a.y, c.z - a.z])
    return abs(d[2]) / np.linalg.norm(d) > 0.9, float(np.linalg.norm(d))


def comprimentos(b, L, L_trav=None):
    """L_trav: distancia entre nos com travamento lateral ao longo da barra continua (None = sem
    travamentos marcados no modelo). Vale para Lz, Lt e Lb quando a barra nao tem valor explicito."""
    p = getattr(b, 'dim', {}) or {}
    Lfora = L_trav if L_trav else L
    Ly = p.get('Ly', p.get('Ky', 1.0) * L)
    Lz = p.get('Lz', p.get('Kz') * L if 'Kz' in p else Lfora)
    Lt = p.get('Lt', p.get('Kt') * L if 'Kt' in p else Lfora)
    trav = bool(L_trav) and not any(k in p for k in ('Lz', 'Kz', 'Lt', 'Kt', 'Lb'))
    return dict(Ly=Ly, Lz=Lz, Lt=Lt, Lb=p.get('Lb', Lz), Cb=p.get('Cb'), Ct_An=p.get('Ct_An'),
                An0_Ag=p.get('An0_Ag', 1.0), ligacao=p.get('ligacao'), a=p.get('a'), aplicacao=p.get('aplicacao'),
                Lb_inf=p.get('Lb_inf'),
                L_trav=L_trav if trav else None)


ANG_CONTINUA = 25.0       # graus: barra seguinte considerada continuacao da mesma linha (banzo, viga)


def comprimentos_travados(m):
    """{barra: distancia entre nos travados} quando o modelo tem nos com travamento lateral.
    A partir de cada ponta da barra segue pelas barras que continuam a mesma linha (desvio <= 25 graus,
    a mais alinhada) ate um no travado, um apoio ou uma quina/ponta livre. Sem nos travados -> {}."""
    trav = getattr(m, 'travados', None)
    if not trav:
        return {}
    nos = m.nos
    viz = {}
    for b in m.barras.values():
        viz.setdefault(b.ni, []).append(b)
        viz.setdefault(b.nf, []).append(b)

    def vet(b, de):
        a, c = (nos[b.ni], nos[b.nf]) if de == b.ni else (nos[b.nf], nos[b.ni])
        v = np.array([c.x - a.x, c.y - a.y, c.z - a.z])
        L = float(np.linalg.norm(v))
        return v / (L or 1.0), L
    cosmin = math.cos(math.radians(ANG_CONTINUA))
    para = lambda nid: nid in trav or any(nos[nid].apoio)

    def andar(b, n):               # comprimento alem do no n seguindo a linha da barra b
        tot, vis = 0.0, {b.id}
        d, _ = vet(b, b.ni if n == b.nf else b.nf)
        while not para(n):
            cand = []
            for o in viz.get(n, []):
                if o.id in vis:
                    continue
                v, L = vet(o, n)
                c = float(d @ v)
                if c >= cosmin:
                    cand.append((c, o, v, L))
            if not cand:
                break
            c, o, v, L = max(cand, key=lambda t: t[0])
            vis.add(o.id); tot += L; d = v
            n = o.nf if n == o.ni else o.ni
        return tot
    out = {}
    for b in m.barras.values():
        _, L = vet(b, b.ni)
        out[b.id] = L + andar(b, b.ni) + andar(b, b.nf)
    return out


def multipavimento(m, tol=0.01):
    """True se houver vigas horizontais (nao rotuladas nas 2 pontas) em 2 ou mais niveis acima da base."""
    if not m.nos:
        return False
    zmin = min(n.z for n in m.nos.values())
    niveis = set()
    for b in m.barras.values():
        a, c = m.nos[b.ni], m.nos[b.nf]
        L = math.dist((a.x, a.y, a.z), (c.x, c.y, c.z))
        if L < 1e-9 or abs(c.z - a.z) > 1e-3 * L or a.z <= zmin + tol:
            continue
        if all(b.lib_i[k] and b.lib_f[k] for k in (4, 5)):      # barra de trelica
            continue
        niveis.add(round(a.z / tol))
    return len(niveis) >= 2


def colunas_globais(m, tol=0.01):
    """Prumadas de pilares: {barra vertical: (no da base, no do topo, H)} agrupando as barras verticais
    pela posicao (x, y). Usado no limite global H/400 de edificios de 2+ pavimentos."""
    linhas = {}
    for b in m.barras.values():
        a, c = m.nos[b.ni], m.nos[b.nf]
        L = math.dist((a.x, a.y, a.z), (c.x, c.y, c.z))
        if L < 1e-9 or math.hypot(c.x - a.x, c.y - a.y) > 0.02 * L:
            continue
        k = (round((a.x + c.x) / 2 / tol), round((a.y + c.y) / 2 / tol))
        linhas.setdefault(k, []).append(b)
    out = {}
    for bs in linhas.values():
        nos = {n for b in bs for n in (b.ni, b.nf)}
        base = min(nos, key=lambda n: m.nos[n].z)
        topo = max(nos, key=lambda n: m.nos[n].z)
        H = m.nos[topo].z - m.nos[base].z
        if H > 1e-6:
            for b in bs:
                out[b.id] = (base, topo, H)
    return out


def grau_nos(m):
    """{no: numero de barras ligadas}."""
    g = {}
    for x in m.barras.values():
        g[x.ni] = g.get(x.ni, 0) + 1
        g[x.nf] = g.get(x.nf, 0) + 1
    return g


def em_balanco(m, b, grau=None):
    """Barra com uma ponta livre: no sem apoio, sem mola e sem outra barra ligada a ele.
    NBR 14762 / NBR 8800: balanco com extremidade livre sem contencao lateral -> Cb = 1,0."""
    grau = grau if grau is not None else grau_nos(m)

    def livre(nid):
        n = m.nos[nid]
        return grau.get(nid, 0) == 1 and not any(n.apoio) and not any(n.molas)
    return livre(b.ni) or livre(b.nf)


def cb_trechos(e, L, Lb):
    """Cb de cada trecho entre travamentos laterais (supostos igualmente espacados, trechos <= Lb).
    Retorna o Cb de cada ponto de e['x']; no ponto de travamento vale o menor dos 2 trechos."""
    x, My = np.asarray(e['x']), np.abs(np.asarray(e['My']))
    nseg = max(1, math.ceil(L / Lb - 1e-6))
    bordas = np.linspace(0.0, L, nseg + 1)
    cbs = []
    for s0, s1 in zip(bordas[:-1], bordas[1:]):
        xs = np.linspace(s0, s1, 21)
        cbs.append(round(calc_cb(np.interp(xs, x, My)), 3))
    tol = 1e-9 * max(L, 1.0)
    return [min(c for c, s0, s1 in zip(cbs, bordas[:-1], bordas[1:]) if s0 - tol <= xi <= s1 + tol) for xi in x]


def dimensionar(an, elu, els, n=21):
    m = an.m
    g = grau_nos(m)
    mp = multipavimento(m)
    tv = comprimentos_travados(m)
    loc = (an.combos_locais(list(elu) + list(els)), an.barras_locais)
    gl = colunas_globais(m) if mp else {}
    comp = sorted({m.secoes[b.secao].nome for b in m.barras.values() if m.secoes[b.secao].tipo in COMPOSTOS_FSM})
    if comp:
        msg = ('Perfis compostos (' + ', '.join(comp[:6]) + ('...' if len(comp) > 6 else '') + '): flambagem local e '
               'distorcional (faixas finitas) calculadas para UM perfil do par; a interacao entre os dois perfis '
               '(chapas espacadoras, solda) nao e considerada - confira os modos locais se o par for muito esbelto.')
        if msg not in an.avisos:
            an.avisos.append(msg)
    out = {}
    for bid, b in m.barras.items():
        progresso.passo()
        if b.auxiliar:
            continue
        out[bid] = verificar_barra(an, b, elu, els, n, grau=g, multi=mp, trav=tv, locais=loc, glob=gl)
    return out


def _escala_desloc_pilar(an, bid, d_xy, sec0, sec) -> float:
    """Escala o deslocamento horizontal (x, y) de um pilar conforme a razao de inercia local."""
    ky = (sec0.Iy / sec.Iy) if (sec0.Iy > 0 and sec.Iy > 0) else 1.0
    kz = (sec0.Iz / sec.Iz) if (sec0.Iz > 0 and sec.Iz > 0) else 1.0
    bc = getattr(an, 'barras_calc', {}).get(bid)
    if bc is not None and hasattr(bc, 'R'):
        v = np.array([float(d_xy[0]), float(d_xy[1]), 0.0])
        vl = bc.R @ v
        return float(math.hypot(float(vl[1]) * kz, float(vl[2]) * ky))
    return float(np.linalg.norm(d_xy)) * ky


def tirante_carregado(m, bid) -> bool:
    """Tirante com carga aplicada ao longo da barra (fora o peso proprio): trabalha tambem a flexao."""
    return (any(c.barra == bid and any(abs(v) > 1e-9 for v in (*c.qi, *(c.qf or ()))) for c in m.cargas_dist)
            or any(c.barra == bid and any(abs(v) > 1e-9 for v in c.F) for c in m.cargas_pont))


def verificar_barra(an, b, elu, els, n=21, sec=None, grau=None, multi=None, trav=None, locais=None, glob=None):
    """Verifica uma barra (ELU + ELS) com os esforcos da analise `an`.
    sec: outro perfil no lugar do atual (previa de troca) -> usa os MESMOS esforcos (exato para barras
    birrotuladas; aproximado quando a rigidez da barra redistribui esforcos) e corrige as flechas pela
    razao das inercias (r['els']['aprox'] = True)."""
    m = an.m
    bid = b.id
    # combinacoes com casos locais (vento com cpe medio) so valem para as barras receptoras dos paineis
    if locais is None:
        locais = (an.combos_locais(list(elu) + list(els)), an.barras_locais)
    if locais[0] and bid not in locais[1]:
        elu = [c for c in elu if c not in locais[0]]
        els = [c for c in els if c not in locais[0]]
    sec0 = m.secoes[b.secao]
    sec = sec or sec0
    mat = m.materiais[b.material]
    vert, L = _vertical(m, b)
    if trav is None:
        trav = comprimentos_travados(m)
    comp = comprimentos(b, L, trav.get(b.id))
    norma = norma_da_secao(sec)
    if norma in ('NBR 6118', 'NBR 8800 (Mista)', 'NBR 8800 (Pilar Misto)'):
        balanco = em_balanco(m, b, grau)
        trelica = norma != 'NBR 8800 (Mista)' and all(b.lib_i[k] and b.lib_f[k] for k in (4, 5))      # viga mista rotulada nao e diagonal: verifica a flecha
        if multi is None:
            multi = multipavimento(m)
        pilar_auto = 'pilar_andar' if multi else 'pilar'
        funcao = (getattr(b, 'funcao', None) or ('diagonal' if trelica else (pilar_auto if vert else
                                                                          ('balanco' if balanco else ('viga_piso' if norma == 'NBR 8800 (Mista)' else 'viga')))))
        lim = getattr(b, 'limite_flecha', None)
        if lim is None:
            lim = LIMITES_PADRAO.get(funcao, 250 if norma == 'NBR 6118' else 350)
        if norma == 'NBR 6118':
            return nbr6118.verificar_barra(an, b, sec, mat, elu, els, n, comp, vert, L, balanco, funcao, lim)
        if norma == 'NBR 8800 (Pilar Misto)':
            return nbr8800_pilares_mistos.verificar_barra(an, b, sec, mat, elu, els, n, comp, vert, L, balanco, funcao, lim)
        return nbr8800_mistas.verificar_barra(an, b, sec, mat, elu, els, n, comp, L, balanco, funcao, lim)
    mod = nbr14762 if norma == 'NBR 14762' else nbr8800
    # altura de aplicacao da carga (FLT): superior = desestabilizante
    aplic = comp.get('aplicacao') or ('superior' if getattr(b, 'funcao', None) == 'terca' else 'centro')
    comp['aplicacao'] = aplic
    Lb_trecho = comp['Lb']                # trechos entre travamentos (para o Cb)
    balanco = em_balanco(m, b, grau)
    desestab = aplic == 'superior'
    if desestab and balanco:
        comp['Lb'] = comp['Lb'] * KL_BALANCO_DESESTAB
        comp['Lt_flt'] = comp['Lt'] * KL_BALANCO_DESESTAB
        if comp['Lb_inf']:
            comp['Lb_inf'] = comp['Lb_inf'] * KL_BALANCO_DESESTAB
    r = dict(barra=bid, perfil=sec.nome, norma=norma, L=L, comp=comp, erro=None)
    try:
        R = mod.resistencias(sec, mat, comp)
    except (ValueError, ZeroDivisionError) as e:
        r['erro'] = str(e)
        return r
    tirante = bool(getattr(b, 'so_tracao', False))
    carregado = tirante and tirante_carregado(m, bid)
    flex_cache, flex_inf = {}, {}
    # mesa inferior comprimida: My > 0 com o z local para cima (o sinal acompanha a barra girada)
    s_inf = 1.0 if an.barras_calc[bid].R[2][2] >= 0 else -1.0
    Lb_inf = comp['Lb_inf'] if not vert else None
    neg = 0.0                       # maior momento que comprime a mesa inferior
    lam = max(comp['Ly'] / sec.ry, comp['Lz'] / sec.rz)          # maior indice de esbeltez KL/r
    pior = (0.0, '', '', 0.0)       # razao, verificacao, combinacao, x
    por_verif = {}
    for nome in elu:
        e = an.resultado(nome).esforcos(bid, n)
        if comp['Cb'] is not None:
            cbs = [comp['Cb']] * n
        elif balanco or (comp.get('L_trav') or 0) > L * 1.001:
            cbs = [1.0] * n                   # balanco / trecho travado maior que a barra
        else:
            if Lb_trecho < L * 0.999:         # Cb proprio de cada trecho entre travamentos
                cbs = cb_trechos(e, L, Lb_trecho)
            else:
                cbs = [round(calc_cb(e['My']), 3)] * n
            if desestab:                      # Helwig/AISC: carga na mesa superior
                cbs = [round(c / CB_DESESTAB, 3) for c in cbs]
        cbs_inf = cbs
        if Lb_inf and comp['Cb'] is None and not balanco:
            # travamento mais espacado que a barra: o diagrama do trecho inteiro nao esta aqui -> Cb = 1,0
            cbs_inf = cb_trechos(e, L, Lb_inf) if Lb_inf < L * 0.999 else [1.0] * n
        neg = max(neg, float(np.max(s_inf * np.asarray(e['My']))))
        for i in range(n):
            Cb = cbs[i]
            if Cb not in flex_cache:
                flex_cache[Cb] = R['_flex_y'](Cb)
            MyRd = flex_cache[Cb]
            if Lb_inf and s_inf * e['My'][i] > 0:
                Cb = cbs_inf[i]
                if Cb not in flex_inf:
                    flex_inf[Cb] = R['_flex_y_inf'](Cb)
                MyRd = flex_inf[Cb]
            Ni = max(float(e['N'][i]), 0.0) if tirante else e['N'][i]      # tirante comprimido sai da analise
            pontos = (mod.verificar_ponto(R, Ni, e['Vy'][i], e['Vz'][i], e['My'][i], e['Mz'][i], MyRd)
                      if carregado or not tirante else [('tracao', Ni / R['NtRd'])])
            for verif, razao in pontos:
                if razao > por_verif.get(verif, (0,))[0]:
                    # esforcos solicitantes concomitantes no ponto critico desta verificacao
                    sd = {k: float(e[k][i]) for k in ('N', 'Vy', 'Vz', 'T', 'My', 'Mz')}
                    por_verif[verif] = (razao, nome, float(e['x'][i]), Cb, sd)
                if razao > pior[0]:
                    pior = (razao, verif, nome, float(e['x'][i]))
        # esbeltez: compressao (obrigatoria) e tracao (recomendacao, nao reprova). Esforco axial abaixo de
        # 0,1 % de A fy e tratado como nulo (ruido numerico em vigas, efeitos de 2a ordem desprezaveis)
        Nmin, Nmax = float(min(e['N'])), float(max(e['N']))
        n_lim = float('inf') if tirante else 1e-3 * sec.A * mat.fy
        for verif, ativo, lim_l, conta in (('esbeltez KL/r <= 200 (compressao)', Nmin < -n_lim, LAM_COMP, True),
                                           ('esbeltez L/r <= 300 (tracao, recomendacao)', Nmax > n_lim, LAM_TRAC, False)):
            if ativo and lam / lim_l > por_verif.get(verif, (0,))[0]:
                i = int(np.argmin(e['N'])) if conta else int(np.argmax(e['N']))
                sd = {k: float(e[k][i]) for k in ('N', 'Vy', 'Vz', 'T', 'My', 'Mz')}
                por_verif[verif] = (lam / lim_l, nome, float(e['x'][i]), cbs[i], sd)
                if conta and lam / lim_l > pior[0]:
                    pior = (lam / lim_l, verif, nome, float(e['x'][i]))
    # forca concentrada na alma sem enrijecedor (reacao de apoio ou viga que chega)
    if norma == 'NBR 14762' and not tirante and not vert and elu:
        esm = Elementos.de(an).esmagamento(bid, elu, sec, mat)
        r['esmagamento'] = esm
        if isinstance(esm, dict) and not esm.get('conferir'):
            i = 0 if esm['no'] == b.ni else -1
            e = an.resultado(esm['comb']).esforcos(bid, n)
            sd = {k: float(e[k][i]) for k in ('N', 'Vy', 'Vz', 'T', 'My', 'Mz')}
            sd.update({k: esm[k] for k in ('F', 'FRd', 'c', 'origem', 'no')})
            por_verif[ESMAGAMENTO] = (esm['razao'], esm['comb'], float(e['x'][i]), None, sd)
            if esm['razao'] > pior[0]:
                pior = (esm['razao'], ESMAGAMENTO, esm['comb'], float(e['x'][i]))
    # ELS
    # barra de trelica (My e Mz liberados nas 2 pontas) -> 'diagonal' (sem ELS): a diferenca de
    # deslocamento entre as pontas e giro de corpo rigido, nao deformacao da barra (ex.: montante
    # vertical era tratado como pilar e reprovava em L/300 com ELU de 4%)
    trelica = all(b.lib_i[k] and b.lib_f[k] for k in (4, 5))
    if multi is None:
        multi = multipavimento(m)
    pilar_auto = 'pilar_andar' if multi else 'pilar'
    funcao = (getattr(b, 'funcao', None) or ('diagonal' if trelica else (pilar_auto if vert else
                                                                      ('balanco' if balanco else 'viga'))))
    lim = getattr(b, 'limite_flecha', None)
    if tirante:
        r['tirante'] = dict(L_r=lam, carregado=carregado)
        if not carregado:
            funcao = 'tirante'
            if not pior[1]:          # nunca tracionado: mostra 0 %
                pior = (0.0, 'tracao', elu[0] if elu else '', 0.0)
    if lim is None:              # 0 = nao verificar a flecha desta barra (Revisor dimensionamento Q-03)
        lim = LIMITES_PADRAO.get(funcao, 250)
    # balanco: flecha = deslocamento da ponta livre em relacao a ponta fixa (a corda entre as pontas
    # acompanha a ponta e escondia a flecha); limite sobre 2L (NBR 8800:2024 Tabela B.1)
    modo_balanco = balanco and funcao not in FUNCOES_PILAR + ('diagonal', 'tirante')
    Lref = 2 * L if modo_balanco else L
    troca = sec is not sec0
    ky, kz = (sec0.Iy / sec.Iy, sec0.Iz / sec.Iz) if troca else (1.0, 1.0)
    els_r = None
    if lim and els:
        worst = (0.0, '')
        for nome in els:
            rr = an.resultado(nome)
            if funcao in FUNCOES_PILAR:
                da, dc = rr.deslocamento(b.ni)[:2], rr.deslocamento(b.nf)[:2]
                d = _escala_desloc_pilar(an, bid, dc - da, sec0, sec) if troca else float(np.linalg.norm(dc - da))
            elif modo_balanco:
                e = rr.esforcos(bid, 41)
                d = max(kz * abs(float(e['uy'][-1] - e['uy'][0])), ky * abs(float(e['uz'][-1] - e['uz'][0])))
            elif troca:      # flecha de cada plano local escalada pela inercia que a governa
                e = rr.esforcos(bid, 41)
                x = e['x']
                d = 0.0
                for u, k in ((e['uy'], kz), (e['uz'], ky)):
                    d = max(d, k * float(np.abs(u - (u[0] + (u[-1] - u[0]) * x / L)).max()))
            else:
                d = rr.flecha_relativa(bid)
            if d > worst[0]:
                worst = (d, nome)
        els_r = dict(desloc=worst[0], comb=worst[1], limite=Lref / lim, razao=worst[0] / (Lref / lim),
                     tipo='deslocamento horizontal' if funcao in FUNCOES_PILAR else 'flecha', L_lim=lim, aprox=troca, balanco=modo_balanco)
        # viga dividida em trechos: a flecha que importa e a do vao entre apoios, nao a de cada trecho
        vao = (Elementos.de(an).flecha_vao(bid, els)
               if funcao not in FUNCOES_PILAR + ('diagonal', 'tirante') else None)
        if vao and vao['comb']:
            dv = vao['desloc'] * ky
            lim_v = (2 if vao['balanco'] else 1) * vao['L'] / lim
            els_r['vao'] = dict(desloc=dv, comb=vao['comb'], limite=lim_v, razao=dv / lim_v, L=vao['L'],
                                balanco=vao['balanco'], no_i=vao['no_i'], no_f=vao['no_f'], barras=vao['barras'])
            if dv / lim_v > els_r['razao']:
                els_r['trecho'] = {k: els_r[k] for k in ('desloc', 'comb', 'limite', 'razao')}
                els_r.update(desloc=dv, comb=vao['comb'], limite=lim_v, razao=dv / lim_v, balanco=vao['balanco'],
                             tipo=f'flecha do {"balanço" if vao["balanco"] else "vão"} de {vao["L"]:.2f} m '
                                  f'(nós {vao["no_i"]}-{vao["no_f"]})')
        # edificio de 2+ pavimentos: topo da prumada em relacao a base <= H/400 (NBR 8800:2024 Tabela B.1)
        if glob is None and multi and funcao == 'pilar_andar':
            glob = colunas_globais(m)
        if funcao == 'pilar_andar' and glob and bid in glob:
            nb, nt, H = glob[bid]
            pior_g = (0.0, '')
            for nome in els:
                rr = an.resultado(nome)
                d_vec = rr.deslocamento(nt)[:2] - rr.deslocamento(nb)[:2]
                d = _escala_desloc_pilar(an, bid, d_vec, sec0, sec) if troca else float(np.linalg.norm(d_vec))
                if d > pior_g[0]:
                    pior_g = (d, nome)
            lim_g = H / LIMITE_GLOBAL
            g = dict(desloc=pior_g[0], comb=pior_g[1], limite=lim_g, razao=pior_g[0] / lim_g, H=H, no_base=nb, no_topo=nt)
            els_r['global'] = g
            els_r['andar'] = {k: els_r[k] for k in ('desloc', 'comb', 'limite', 'razao', 'L_lim')}
            if g['razao'] > els_r['razao']:
                els_r.update(desloc=g['desloc'], comb=g['comb'], limite=lim_g, razao=g['razao'], L_lim=LIMITE_GLOBAL,
                             tipo=f'deslocamento do topo da prumada (nós {nb}-{nt}, H = {H:.2f} m)')
    r.update(R={k: v for k, v in R.items() if not k.startswith('_') and k != 'crit'},
             razao=pior[0], verif=pior[1], comb=pior[2], x=pior[3], por_verif=por_verif,
             MyRd=flex_cache, MyRd_inf=flex_inf, M_neg=neg, els=els_r, funcao=funcao, esbeltez=lam)
    return r
