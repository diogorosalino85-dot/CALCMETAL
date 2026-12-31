"""
Detalhamento automatico das ligacoes soldadas de trelicas (formados a frio ou laminados).

Para cada no do modelo:
  1. Classifica o no pela topologia:
       banzo continuo  - duas barras colineares (desvio <= TOL_COLINEAR) formam o banzo que passa pelo no
                         (entre varios pares: o que recebe mais diagonais; empate: maior area);
                         as demais barras (diagonais / montantes) sao soldadas nele.
       emenda          - banzo continuo com perfis diferentes dos dois lados (emenda a verificar a parte).
       sem banzo       - nenhum par colinear (cumeeira, apoio da tesoura...): as barras sao soldadas na de
                         maior area; detalhe a confirmar (em geral pede chapa de ligacao / gusset).
       apoio           - no com apoio: alem das soldas, verificar apoio / placa de base.
     Nos sem diagonais (pisos, grelhas, porticos) seguem a continuidade do modelo:
       - barra vertical ou apoio no no: a referencia e a viga mais pesada, mesmo que ela termine ali;
       - viga com rotula no no: termina no no (duas pecas; emenda listada em 'emendas');
       - outra viga continua que cruza a referencia: peca unica ('passantes'), com uma ligacao por cruzamento
         que transmite so o que passa para o apoio (soma dos esforcos dos dois lados do no).
     Trelicas com banzo rotulado nos nos continuam com o banzo em peca unica.
  2. Dimensiona a solda de filete de cada barra que chega (2 cordoes, um em cada aba/borda), pela
     calculadora de ligacoes (ligacoes.solda_filete): esforco F = sqrt(N^2 + Vy^2 + Vz^2) com os maximos
     absolutos da envoltoria ELU da barra (conservador: os maximos podem vir de combinacoes diferentes).
     Busca o menor comprimento por cordao l (passo PASSO_MM, minimo max(4w; L_MIN_MM)) que atende.
  3. Padroniza: barras com o mesmo par (perfil da barra, perfil do banzo) recebem o mesmo detalhe
     (maior l do grupo) -> poucos tipos de ligacao (S1, S2...) para a oficina.
  4. Verificacoes de detalhamento (estimativas geometricas, eixos concorrentes no no do modelo):
       - comprimento disponivel: cada cordao cabe em ~ h0 / sen(theta) (h0 = altura do banzo no plano
         da trelica, theta = angulo barra x banzo);
       - angulo barra x banzo < ANG_MIN (solda dificil / detalhe ruim);
       - folga entre barras vizinhas do mesmo lado do banzo, no no concentrico (CIDECT):
           g = (h0/2) sen(t1+t2) / (sen t1 sen t2) - h1/(2 sen t1) - h2/(2 sen t2)
         g < 0: as barras se sobrepoem; exige excentricidade (momento no banzo) ou ligacao sobreposta.
       - folga minima G_MIN_FATOR x (t1 + t2): a excentricidade e necessaria para afastar as barras gera
         M = e x dN0 (desequilibrio da forca do banzo no no, por combinacao), dividido entre os dois lados do banzo;
         acrescimo no aproveitamento do banzo pela interacao linear: eta + M / MRd (eixo no plano da trelica).
  Momento na solda: com a analise (an, combos), cada cordao recebe N/2 + M_plano / hb (binario entre os dois
  cordoes, braco = largura da barra no plano) combinado com V/2; a flexao fora do plano so gera aviso.

Unidades: modelo em kN e m; saidas em kN e mm.
"""
from __future__ import annotations
import math
import numpy as np

from .elemento import eixos_locais
from .dimensionamento.comum import norma_da_secao, CONCRETO_TIPOS
from . import ligacoes

TOL_COLINEAR = 3.0      # graus: desvio maximo para considerar duas barras colineares (banzo continuo)
ANG_MIN = 30.0          # graus: angulo minimo barra x banzo recomendado para solda
L_MIN_MM = 40.0         # comprimento minimo pratico de cada cordao
PASSO_MM = 5.0          # passo do comprimento do cordao
N_CORDOES = 2           # cordoes por barra (um em cada aba / borda)
M_AVISO = 0.05          # kN.m: momento acima disto numa barra nao rotulada gera aviso


G_MIN_FATOR = 1.0       # folga minima entre barras vizinhas = fator x (t1 + t2) (CIDECT, ligacoes com afastamento)


def _info_barras(m, P):
    info = {}
    for b in m.barras.values():
        R, _ = eixos_locais(P[b.ni], P[b.nf], b.beta)
        s = m.secoes[b.secao]
        if s.tipo in CONCRETO_TIPOS:
            continue
        mat = m.materiais.get(b.material) or next(iter(m.materiais.values()))
        info[b.id] = {'R': R, 'ext': _ext_secao(s), 'norma': norma_da_secao(s), 'A': s.A,
                      'fy': mat.fy / 1000, 'fu': mat.fu / 1000}
    return info


def _ext_dir(info, bid, u):
    """Extensao (mm) da secao da barra na direcao u (perpendicular ao eixo da barra)."""
    ib = info[bid]
    if not ib['ext']:
        return None
    R = ib['R']
    return abs(u @ R[1]) * ib['ext'][0] + abs(u @ R[2]) * ib['ext'][1]


def recuos(m):
    """Meia altura do banzo medida ao longo da barra, em cada ponta soldada sobre um banzo:
    r = (h0 / 2) / sen(theta) (mm). {bid: [ponta i, ponta f]} (0 nas pontas nao soldadas)."""
    P, nos = topologia(m)
    info = _info_barras(m, P)
    out = {b.id: [0.0, 0.0] for b in m.barras.values()}
    for nid, t in nos.items():
        c = t['cdir']
        for b in t['soldadas']:
            a = t['d'][b.id]
            u = a - (a @ c) * c
            nu = np.linalg.norm(u)
            if nu < 1e-9:
                continue
            h0 = _ext_dir(info, t['banzo'].id, u / nu)
            s = math.sqrt(max(0.0, 1 - float(a @ c) ** 2))
            if h0 and s > 1e-6:
                out[b.id][0 if b.ni == nid else 1] = float(h0 / 2 / s)
    return out


def _ext_secao(s):
    """(extensao em y, extensao em z, t) da secao, em mm, pela geometria (linha media + t)."""
    ys, zs, t = [], [], 0.0
    for g in (s.geometria or []):
        for p in g.get('pts', []):
            ys.append(p[0]); zs.append(p[1])
        if g.get('t'):
            t = max(t, max(g['t']) if isinstance(g['t'], list) else g['t'])
    if not ys or not t:
        return None
    return (max(ys) - min(ys) + t) * 1000, (max(zs) - min(zs) + t) * 1000, t * 1000


def _rotulada(b, no):
    lib = b.lib_i if b.ni == no else b.lib_f
    return bool(lib[4] and lib[5])


def _ceil(v, passo):
    return math.ceil(v / passo - 1e-9) * passo


def _solda_cordao(F, t, fy, fu, norma, eletrodo, w, l):
    """Verifica UM cordao de comprimento l (mm) com a parcela F / N_CORDOES."""
    return ligacoes.solda_filete({'norma': norma, 'w': w, 'L': l, 't': t, 'fy': fy, 'fu': fu,
                                  'eletrodo': eletrodo, 'F': F / N_CORDOES, 'direcao': 'paralela'})


def _razao(r):
    return max((v['razao'] for v in r['verificacoes']), default=0.0)


def _l_necessario(F, t, fy, fu, norma, eletrodo, w, l_max=3000.0):
    """Menor l (mm, multiplo de PASSO_MM, >= minimo) que atende; None se nem l_max atende."""
    l = _ceil(max(4 * w, L_MIN_MM), PASSO_MM)
    while l <= l_max:
        if _razao(_solda_cordao(F, t, fy, fu, norma, eletrodo, w, l)) <= 1.0 + 1e-9:
            return l
        l += PASSO_MM
    return None


def _perna_auto(t, norma):
    w = _ceil(t, 0.5)
    if norma == '8800':
        w = max(w, 3 if t <= 6.35 else (5 if t <= 12.5 else (6 if t <= 19 else 8)))
    return w


def _esforco(env, bid):
    e = env.get(bid)
    if not e:
        return None
    a = lambda c: max(abs(e[c][0]), abs(e[c][2])) if math.isfinite(e[c][0]) else 0.0
    N, Vy, Vz = a('N'), a('Vy'), a('Vz')
    return {'N': N, 'V': math.hypot(Vy, Vz), 'F': math.sqrt(N * N + Vy * Vy + Vz * Vz),
            'M': max(a('My'), a('Mz')), 'Nmin': e['N'][0], 'Nmax': e['N'][2]}


def _corta(b, no):
    """Rotula de flexao (My ou Mz) na ponta da barra que toca o no."""
    lib = b.lib_i if b.ni == no else b.lib_f
    return bool(lib[4] or lib[5])


def topologia(m):
    """Banzo de cada no. Devolve (P, nos): P[nid] = coordenadas; nos[nid] = {'bs': barras que chegam,
    'd': {bid: direcao saindo do no}, 'par': par colinear do banzo continuo ou None, 'banzo': barra de
    referencia (do par, ou a de maior area se nao ha par), 'soldadas': demais barras, 'cdir': direcao do banzo,
    'passantes': pares de barras continuas que cruzam a referencia em peca unica (fora de 'soldadas'),
    'cortado': True se o par da referencia tem rotula no no (duas pecas), 'viga': True se o no e de vigas (sem
    diagonais, com barras horizontais em duas direcoes)}."""
    P = {nid: np.array([n.x, n.y, n.z]) for nid, n in m.nos.items()}
    chegam = {}
    for b in m.barras.values():
        if m.secoes[b.secao].tipo in CONCRETO_TIPOS:
            continue
        chegam.setdefault(b.ni, []).append(b)
        chegam.setdefault(b.nf, []).append(b)
    area = {b.id: m.secoes[b.secao].A for b in m.barras.values() if m.secoes[b.secao].tipo not in CONCRETO_TIPOS}
    dirs = {}
    for nid, bs in chegam.items():
        d = {}
        for b in bs:
            v = P[b.nf] - P[b.ni]
            v = v / np.linalg.norm(v)
            d[b.id] = v if b.ni == nid else -v
        dirs[nid] = d
    c80, c10 = math.cos(math.radians(80)), math.cos(math.radians(10))
    c5 = math.cos(math.radians(5))

    def vertical(nid, b):
        return abs(float(dirs[nid][b.id][2])) >= c5

    def continuo(nid, p):
        return (p[0].secao == p[1].secao and p[0].material == p[1].material
                and not _corta(p[0], nid) and not _corta(p[1], nid))

    def obliquas(nid, eixo, fora):
        """Barras do no com 10 a 80 graus em relacao ao eixo (diagonais), sem contar as de 'fora'."""
        return sum(1 for b in chegam[nid] if b.id not in fora and c80 < abs(float(dirs[nid][b.id] @ eixo)) < c10)
    nos = {}
    for nid in sorted(chegam):
        bs, d = chegam[nid], dirs[nid]
        # banzo continuo: entre os pares colineares, o que recebe mais barras obliquas (diagonais, 10 a 80 graus
        # com o par) no no; depois, nos nos da outra ponta das duas barras; por fim, maior area minima.
        # Assim uma terca que atravessa o no da trelica nao corta o banzo.
        # Sem diagonais e sem pilar ou apoio no no, a viga continua sustenta a que tem rotula.
        banzo = None
        apoiado = any(m.nos[nid].apoio) or any(vertical(nid, b) for b in bs)
        par, melhor, pares = None, (-1, -1, -1, -1.0), []
        for i in range(len(bs)):
            for j in range(i + 1, len(bs)):
                if float(d[bs[i].id] @ d[bs[j].id]) <= -math.cos(math.radians(TOL_COLINEAR)):
                    eixo, ids = d[bs[i].id], {bs[i].id, bs[j].id}
                    obl = obliquas(nid, eixo, ids)
                    ext = sum(obliquas(b.nf if b.ni == nid else b.ni, eixo, ids) for b in (bs[i], bs[j]))
                    pares.append((bs[i], bs[j]))
                    chave = (obl, ext, int(apoiado or continuo(nid, pares[-1])), min(area[bs[i].id], area[bs[j].id]))
                    if chave > melhor:
                        par, melhor = (bs[i], bs[j]), chave
        trelica = melhor[0] > 0 or melhor[1] > 0
        horiz = [b for b in bs if abs(float(d[b.id][2])) <= math.sin(math.radians(10))]
        viga = (not trelica and all(b in horiz or vertical(nid, b) for b in bs)
                and any(abs(float(d[a.id] @ d[b.id])) < c80 for a in horiz for b in horiz))
        if viga and apoiado and par and par[0] in horiz:
            # viga mais pesada que termina sobre o pilar ou apoio: ela e a referencia, nao a leve que passa
            maior = max(horiz, key=lambda b: area[b.id])
            if maior not in par and area[maior.id] > 1.001 * melhor[3]:
                par = next((p for p in pares if maior in p), None)
                if par is None:
                    banzo = maior
        if par:
            banzo = par[0]
        elif banzo is None:
            banzo = max(horiz if viga else bs, key=lambda b: area[b.id])
        passantes = []
        for p in pares:
            n = np.cross(d[p[0].id], d[banzo.id])
            k = float(np.linalg.norm(n))
            if (p != par and banzo not in p and k > math.sin(math.radians(10))
                    and abs(float(n[2])) / k > math.cos(math.radians(45))       # cruzamento em planta
                    and not vertical(nid, p[0]) and not vertical(nid, banzo) and continuo(nid, p)
                    and not any(b in q for q in passantes for b in p)):
                passantes.append(p)
        fora = {b.id for p in passantes + ([par] if par else [(banzo,)]) for b in p}
        nos[nid] = {'bs': bs, 'd': d, 'par': par, 'banzo': banzo, 'soldadas': [b for b in bs if b.id not in fora],
                    'cdir': d[banzo.id], 'passantes': passantes, 'viga': viga,
                    'cortado': bool(par and not trelica and (_corta(par[0], nid) or _corta(par[1], nid)))}
    return P, nos


def angulos_corte(m):
    """Angulo do corte de cada ponta em relacao ao eixo da peca (graus; 90 = corte reto). A ponta de uma
    barra soldada sobre o banzo e cortada paralela ao banzo: angulo = theta (barra x banzo)."""
    _, nos = topologia(m)
    out = {b.id: [90.0, 90.0] for b in m.barras.values() if m.secoes[b.secao].tipo not in CONCRETO_TIPOS}
    for nid, t in nos.items():
        for b in t['soldadas']:
            th = math.degrees(math.acos(min(1.0, abs(float(t['d'][b.id] @ t['cdir'])))))
            out[b.id][0 if b.ni == nid else 1] = th
    return out


def papel_barras(m):
    """'P' pilar (vertical tocando apoio, ou continuacao colinear vertical de um pilar), 'B' banzo (faz parte
    de um banzo continuo ou de uma viga continua sobre outra), 'M' montante (vertical), 'D' diagonal / demais."""
    P, nos = topologia(m)
    banzos = {b.id for t in nos.values() for p in ([t['par']] if t['par'] else []) + t['passantes'] for b in p}

    def vertical(b):
        v = P[b.nf] - P[b.ni]
        return abs(v[2]) >= math.cos(math.radians(5.0)) * np.linalg.norm(v)
    pilares = {b.id for b in m.barras.values()
               if m.secoes[b.secao].tipo not in CONCRETO_TIPOS
               and vertical(b) and (any(m.nos[b.ni].apoio) or any(m.nos[b.nf].apoio))}
    mudou = True
    while mudou:                                   # o pilar segue pelos trechos verticais colineares acima do apoio
        mudou = False
        for t in nos.values():
            par = t['par']
            if par and vertical(par[0]) and (par[0].id in pilares) != (par[1].id in pilares):
                pilares |= {par[0].id, par[1].id}
                mudou = True
    out = {}
    for b in m.barras.values():
        if m.secoes[b.secao].tipo in CONCRETO_TIPOS:
            continue
        if b.id in pilares:
            out[b.id] = 'P'
        elif b.id in banzos:
            out[b.id] = 'B'
        else:
            out[b.id] = 'M' if vertical(b) else 'D'
    return out


FOLGA_GUSSET = 10.0     # mm: folga entre barras na chapa e margem da chapa alem das soldas
TAN30 = math.tan(math.radians(30))


def _normal_no(d, bs):
    """Plano do no com mais barras (desvio <= 5 graus); empate: o par menos colinear. None se todas colineares."""
    tol = math.sin(math.radians(5))
    best, n = (0, 0.0), None
    for i in range(len(bs)):
        for j in range(i + 1, len(bs)):
            c = np.cross(d[bs[i].id], d[bs[j].id])
            k = float(np.linalg.norm(c))
            if k <= tol:
                continue
            c = c / k
            cont = sum(1 for b in bs if abs(float(d[b.id] @ c)) <= tol)
            if (cont, k) > best:
                best, n = (cont, k), c
    return n


def _casco(pts):
    """Fecho convexo 2D (cadeia monotona)."""
    pts = sorted(set(pts))
    if len(pts) < 3:
        return pts
    cruz = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    inf, sup = [], []
    for p in pts:
        while len(inf) >= 2 and cruz(inf[-2], inf[-1], p) <= 0:
            inf.pop()
        inf.append(p)
    for p in reversed(pts):
        while len(sup) >= 2 and cruz(sup[-2], sup[-1], p) <= 0:
            sup.pop()
        sup.append(p)
    return inf[:-1] + sup[:-1]


def chapa_gusset(gn, t):
    """Chapa de ligacao estimada (pre-dimensionamento). No plano do no (base e1 = 1a barra, e2 = n x e1):
    cada barra comeca a d_i do no (sem encostar nas vizinhas: d_i >= (hb_i/2 + hb_j/2 + folga) / sen phi_ij
    para phi_ij < 90 graus) e e soldada num trecho l (cordao) sobre a chapa; a chapa e o fecho convexo das
    pontas soldadas com margem FOLGA_GUSSET. Whitmore: b_w = hb + 2 l tan 30;
    Nt,Rd = Nc,Rd = b_w t fy / 1,10 (sem flambagem - confirmar a flambagem livre da chapa)."""
    n, ligs = gn['npl'], [g for g in gn['ligs'] if g.get('hb')]
    if not ligs:
        return {'no': gn['no'], 't': t, 'area_mm2': 0.0, 'kg': 0.0, 'dims_mm': [0.0, 0.0], 'contorno': [],
                'verificacoes': [], 'avisos': ['sem barras com geometria']}
    e1 = ligs[0]['a'] - (ligs[0]['a'] @ n) * n
    e1 = e1 / np.linalg.norm(e1)
    e2 = np.cross(n, e1)
    dirs = [np.array([float(g['a'] @ e1), float(g['a'] @ e2)]) for g in ligs]
    dirs = [v / np.linalg.norm(v) for v in dirs]
    pts, ver, av = [(0.0, 0.0)], [], []
    for i, g in enumerate(ligs):
        di = 0.0
        for j, h in enumerate(ligs):
            if i == j:
                continue
            c = float(np.clip(dirs[i] @ dirs[j], -1, 1))
            phi = math.acos(c)
            if phi < math.radians(90) and math.sin(phi) > 1e-6:
                di = max(di, (g['hb'] / 2 + h['hb'] / 2 + FOLGA_GUSSET) / math.sin(phi))
        l = g.get('l') or g.get('l_nec') or L_MIN_MM
        g['d_gusset'] = di
        ax, pe = dirs[i], np.array([-dirs[i][1], dirs[i][0]])
        lat = g['hb'] / 2 + FOLGA_GUSSET
        for dist in (di, di + l + FOLGA_GUSSET):
            for sgn in (-1, 1):
                q = ax * dist + pe * sgn * lat
                pts.append((round(float(q[0]), 3), round(float(q[1]), 3)))
        bw = g['hb'] + 2 * l * TAN30
        Rd = bw * t * gn['fy'] / 1.10 / 1000
        Nmax = max(g.get('Nt', 0.0), g.get('Nc', 0.0))
        ver.append({'barra': g['barra'], 'perfil': g['perfil'], 'l': l, 'b_w': bw, 'Nt': g.get('Nt', 0.0),
                    'Nc': g.get('Nc', 0.0), 'Rd': Rd, 'razao': Nmax / Rd if Rd > 0 else math.inf,
                    'formula': f'Whitmore: b_w = hb + 2 l tan30 = {g["hb"]:.0f} + 2 x {l:.0f} x 0,577 = {bw:.0f} mm; '
                               f'Rd = b_w t fy / 1,10 = {bw:.0f} x {t:g} x {gn["fy"]:.0f} / 1,10'})
    cont = _casco(pts)
    area = 0.5 * abs(sum(cont[k][0] * cont[k - 1][1] - cont[k - 1][0] * cont[k][1] for k in range(len(cont))))
    xs, ys = [p[0] for p in cont], [p[1] for p in cont]
    if any(v['Nc'] > 0 for v in ver):
        av.append('compressao na chapa: Whitmore sem flambagem - confirmar a flambagem do trecho livre da chapa')
    if any(v['razao'] > 1 for v in ver):
        av.append('secao de Whitmore nao atende: aumentar a espessura da chapa ou o comprimento da solda')
    return {'no': gn['no'], 't': t, 'area_mm2': area, 'kg': area * t * 7.85e-6,
            'dims_mm': [max(xs) - min(xs), max(ys) - min(ys)], 'contorno': [list(p) for p in cont],
            'verificacoes': ver, 'razao': max((v['razao'] for v in ver), default=0.0), 'avisos': av}


def ligacoes_soldadas(m, env, barras=None, eletrodo='E70XX', w=None, padronizar=True, an=None, combos=None,
                      dim=None, gussets=None, t_gusset=3.0, fy_gusset=None, fu_gusset=None, material_gusset=None, apoios_cfg=None):
    """m: Modelo; env: envoltoria ELU (r['ev']['barras']); barras: ids cujas soldas calcular (None = todas; o banzo vem do modelo inteiro);
    w: perna fixa em mm (None = automatica: w = t_min arredondado a 0,5 mm, minimo da Tab. 10 na 8800).
    an, combos: analise e combinacoes ELU -> esforcos na ponta por combinacao (momento no plano na solda,
    desequilibrio de forca no banzo para o momento de excentricidade); sem eles usa a envoltoria.
    dim: resultados do dimensionamento (r['dim']) -> acrescimo no aproveitamento do banzo.
    gussets: ids dos nos com chapa de ligacao (OPCIONAL, escolha do usuario; nada e colocado automaticamente).
      Nesses nos todas as barras sao soldadas na chapa (t_gusset mm; aco fy/fu_gusset MPa, padrao = aco da barra);
      a chapa e estimada pelo contorno das soldas (chapa_gusset) e verificada pela secao de Whitmore.
    material_gusset: nome de um material do modelo para a chapa (fy/fu); prevalece sobre fy/fu_gusset.
    apoios_cfg: opcoes da base de pilar, da emenda sobre pilar e da viga em pilar de concreto (modulo apoios)."""
    if material_gusset:
        mg = m.materiais.get(material_gusset)
        if mg is None:
            raise ValueError(f'material do gusset "{material_gusset}" nao existe no modelo '
                             f'(opcoes: {", ".join(m.materiais)})')
        fy_gusset, fu_gusset = mg.fy / 1000, mg.fu / 1000
    sel = set(barras) if barras else None
    gus = {int(g) for g in (gussets or [])}
    t_g = float(t_gusset or 3.0)
    gnos = []                                           # nos com gusset: dados para a chapa
    P, topo = topologia(m)
    info_b = _info_barras(m, P)
    combos = list(combos or [])
    locais = an.combos_locais(combos) if (an is not None and combos) else set()
    b_loc = an.barras_locais if (an is not None and combos) else set()
    cache_esf = {}

    def esf_ponta(bid, no):
        """[(comb, N, Vy, Vz, My, Mz)] na ponta da barra que toca o no, por combinacao ELU."""
        ch = (bid, no)
        if ch not in cache_esf:
            b, out = m.barras[bid], []
            k = 0 if b.ni == no else -1
            for c in combos:
                if c in locais and bid not in b_loc:
                    continue
                e = an.resultado(c).esforcos(bid, 3)
                out.append((c, float(e['N'][k]), float(e['Vy'][k]), float(e['Vz'][k]), float(e['My'][k]), float(e['Mz'][k])))
            cache_esf[ch] = out
        return cache_esf[ch]

    def soma_no(bids, no):
        """[(comb, F global, M global)]: soma dos esforcos que as pontas das barras passam ao no (kN, kN.m)."""
        out = {}
        for bid in bids:
            R, s = info_b[bid]['R'], (1.0 if m.barras[bid].ni == no else -1.0)
            for c, N, Vy, Vz, My, Mz in esf_ponta(bid, no):
                f, mm = out.setdefault(c, [np.zeros(3), np.zeros(3)])
                f += s * (N * R[0] + Vy * R[1] + Vz * R[2])
                mm += s * (My * R[1] + Mz * R[2])
        return [(c, f, mm) for c, (f, mm) in out.items()]

    apoios, emendas = [], []                            # apoios de viga sem detalhe e emendas (rotulas) sobre os nos
    nos_out, ligs, avisos_g, excs = [], [], [], []
    M_banzo = {}                                        # bid -> (M kN.m, no, comb, n_plano) do maior momento de excentricidade
    for nid, tp in topo.items():
        bs = tp['bs']
        d, par, banzo, soldadas, cdir = tp['d'], tp['par'], tp['banzo'], tp['soldadas'], tp['cdir']
        no = m.nos[nid]
        apoio = any(no.apoio)
        av = []
        # passante: uma ligacao por cruzamento, representada pela primeira barra do par
        outra = {p[0].id: p[1].id for p in tp['passantes']} if nid not in gus else {}
        soldadas = soldadas + [b for p in tp['passantes'] for b in (p[:1] if outra else p)]
        if apoio and (sel is None or any(b.id in sel for b in bs)):
            _registrar_apoio(apoios, m, nid, bs, d, banzo, soma_no)
        if len(bs) < 2:
            continue
        pilar = next((b for b in soldadas if abs(float(d[b.id][2])) >= math.cos(math.radians(5.0))), None)
        if tp['cortado'] and (sel is None or any(b.id in sel for b in par)):
            V = [max((float(np.linalg.norm(f)) for _, f, _ in soma_no([b.id], nid)), default=0.0) for b in par]
            emendas.append({'no': nid, 'barras': [b.id for b in par], 'perfil': par[0].secao, 'perfil2': par[1].secao,
                            'V': max(V), 'sobre': 'apoio' if apoio else ('pilar' if pilar else 'livre')})
            av.append(f'viga {par[0].secao} com rotula no calculo: duas pecas neste no, detalhar a ligacao das pontas '
                      f'(ate {max(V):.1f} kN por ponta)')
            if pilar and not apoio and ((apoios_cfg or {}).get('emenda') or {}).get('ativo') is True:
                soldadas = [b for b in soldadas if b is not pilar]     # o pilar solda na chapa de topo (modulo apoios)
        if par:
            tipo = 'emenda' if par[0].secao != par[1].secao else 'banzo continuo'
            if tipo == 'emenda':
                av.append(f'emenda de banzo ({par[0].secao} / {par[1].secao}): verificar a emenda a parte')
        else:
            tipo = 'ponta de viga' if tp['viga'] else 'sem banzo'
            if nid not in gus and not tp['viga']:
                av.append('sem banzo continuo (cumeeira / apoio da tesoura): confirmar o detalhe; '
                          'chapa de ligacao (gusset) opcional: marque o no para dimensionar')
        npl_no = _normal_no(d, bs) if nid in gus else None
        usa_g = npl_no is not None
        if nid in gus and not usa_g:
            av.append('gusset pedido, mas as barras do no sao colineares (sem plano): ignorado')
        if usa_g:
            tol5 = math.sin(math.radians(5))
            soldadas = [b for b in bs if abs(float(d[b.id] @ npl_no)) <= tol5]
            fora = [b.id for b in bs if b not in soldadas]
            av.append(f'gusset t = {t_g:g} mm: barras do plano do no soldadas na chapa')
            if fora:
                av.append(f'barras {", ".join(map(str, fora))} fora do plano do gusset: ligacao a parte (nao calculada)')
        if sel is not None:
            soldadas = [b for b in soldadas if b.id in sel or outra.get(b.id) in sel]
            if not soldadas:
                continue
        if usa_g:
            tipo = 'gusset'
        if apoio:
            tipo = 'apoio' if tipo == 'banzo continuo' else tipo + ' + apoio'
            av.append('no de apoio: verificar o apoio / placa de base (Ferramentas > Calculadora de ligacoes)')
        if not soldadas:
            if av:                      # registra todo no com aviso (ex.: 'emenda + apoio'); Revisor ligacoes Q-02
                nos_out.append({'no': nid, 'tipo': tipo, 'banzo': banzo.secao, 'barras': [], 'avisos': av})
            continue
        if usa_g:
            mb = m.materiais.get(banzo.material) or next(iter(m.materiais.values()))
            ib0 = {'ext': (0.0, 0.0, t_g), 'norma': 'NBR 8800', 'A': 0.0,
                   'fy': float(fy_gusset or mb.fy / 1000), 'fu': float(fu_gusset or mb.fu / 1000)}
            rotulo_ref = f'gusset {t_g:g} mm'
        else:
            ib0 = info_b[banzo.id]
            rotulo_ref = banzo.secao
        lig_no = []
        for b in soldadas:
            ib = info_b[b.id]
            a = d[b.id]
            cosang = float(np.clip(a @ cdir, -1, 1))
            theta = math.degrees(math.acos(abs(cosang)))         # angulo agudo barra x banzo (referencia)
            if usa_g:
                u, h0, npl = np.zeros(3), None, npl_no
                v = np.cross(npl_no, a)                           # direcao no plano da chapa perpendicular a barra
                hb = _ext_dir(info_b, b.id, v / np.linalg.norm(v))
            else:
                u = a - (a @ cdir) * cdir                         # direcao da barra perpendicular ao banzo
                nu = np.linalg.norm(u)
                u = u / nu if nu > 1e-9 else u
                h0 = _ext_dir(info_b, banzo.id, u)
                v = cdir - (cdir @ a) * a                         # direcao do banzo perpendicular a barra
                nv = np.linalg.norm(v)
                hb = _ext_dir(info_b, b.id, v / nv) if nv > 1e-9 else None
                npl = np.cross(cdir, a)                           # normal ao plano barra-banzo
                npl = npl / np.linalg.norm(npl) if np.linalg.norm(npl) > 1e-9 else None
            lg = {'no': nid, 'barra': b.id, 'perfil': b.secao, 'banzo': rotulo_ref, 'banzo_id': None if usa_g else banzo.id,
                  'gusset': usa_g, 'passante': b.id in outra, 'barra2': outra.get(b.id),
                  'pilar': b is pilar, 'cortado': tp['cortado'],
                  'theta': theta, 'h0': h0, 'hb': hb, 'u': u, 'a': a, 'npl': npl, 'cos': float(a @ cdir),
                  'tb': ib['ext'][2] if ib['ext'] else None, 'avisos': []}
            es = _esforco(env, b.id)
            if es is None or not ib['ext'] or not ib0['ext']:
                lg.update(status='sem dados', l_nec=None)
                lg['avisos'].append('sem esforcos (calcule o modelo) ou perfil sem geometria (espessura)')
                lig_no.append(lg); ligs.append(lg)
                continue
            t = min(ib['ext'][2], ib0['ext'][2])
            fy, fu = min(ib['fy'], ib0['fy']), min(ib['fu'], ib0['fu'])
            norma = '14762' if 'NBR 14762' in (ib['norma'], ib0['norma']) else '8800'
            ww = float(w) if w else _perna_auto(t, norma)
            F, comb, M_pl, M_fora = es['F'], 'envoltoria', 0.0, es['M']
            if an is not None and combos and hb and npl is not None:
                # por combinacao: cada cordao (braco hb no plano) recebe N/2 + M_plano/hb e V/2
                R = ib['R']
                F, M_fora = 0.0, 0.0
                if b.id in outra:                         # so o que a peca continua passa ao apoio
                    es_no = [(c, float(f @ R[0]), float(f @ R[1]), float(f @ R[2]), float(mm @ R[1]), float(mm @ R[2]))
                             for c, f, mm in soma_no([b.id, outra[b.id]], nid)]
                else:
                    es_no = esf_ponta(b.id, nid)
                # viga cortada sobre o pilar: cada ponta tem metade do cordao; vale a ponta mais carregada
                dif = {}
                if tp['cortado'] and b is pilar:
                    f1, f2 = ({c: float(f @ a) for c, f, _ in soma_no([q.id], nid)} for q in par)
                    dif = {c: abs(f1[c] - f2[c]) for c in f1 if c in f2}
                for c, N_, Vy, Vz, My, Mz in es_no:
                    N_ = abs(N_) + dif.get(c, 0.0)
                    Mv = My * R[1] + Mz * R[2]
                    mp = abs(float(Mv @ npl))
                    mf = float(np.linalg.norm(Mv - (Mv @ npl) * npl))
                    fl = math.hypot(abs(N_) / N_CORDOES + mp / (hb / 1000), math.hypot(Vy, Vz) / N_CORDOES)
                    if N_CORDOES * fl > F:
                        F, comb, M_pl = N_CORDOES * fl, c, mp
                    M_fora = max(M_fora, mf)
            if an is not None and combos:
                Ns = [x[1] for x in (es_no if b.id in outra else esf_ponta(b.id, nid))]
                Nt_, Nc_ = max([0.0] + Ns), max([0.0] + [-x for x in Ns])
            else:
                Nt_, Nc_ = max(0.0, es['Nmax']), max(0.0, -es['Nmin'])
            l_nec = _l_necessario(F, t, fy, fu, norma, eletrodo, ww)
            lg.update(F=F, comb=comb, M_plano=M_pl, Nt=Nt_, Nc=Nc_, N=es['N'], V=es['V'], Nmin=es['Nmin'], Nmax=es['Nmax'], t=t,
                      fy=fy, fu=fu, norma=norma, w=ww, l_nec=l_nec,
                      l_disp=hb if (b is pilar and tp['viga'] and hb) else        # topo do pilar: cordao na largura dele
                      (h0 / max(math.sin(math.radians(theta)), 1e-6)) if h0 else None,
                      status='ok' if l_nec else 'nao atende')
            if l_nec is None:
                lg['avisos'].append('solda de filete nao atende nem com 3 m por cordao: rever perfil / chapa')
            if usa_g and t_g < ib['ext'][2]:
                lg['avisos'].append(f'gusset t = {t_g:g} mm mais fino que a barra ({ib["ext"][2]:g} mm)')
            if theta < ANG_MIN and not usa_g:
                lg['avisos'].append(f'angulo barra x banzo {theta:.0f} graus < {ANG_MIN:.0f}: solda dificil')
            if M_pl > M_AVISO:
                lg['avisos'].append(f'momento no plano M = {M_pl:.2f} kN.m incluido na solda (binario entre os '
                                    f'cordoes, braco {hb:.0f} mm; {comb})')
            if not _rotulada(b, nid) and M_fora > M_AVISO:
                lg['avisos'].append(f'flexao fora do plano ate {M_fora:.2f} kN.m nao considerada na solda - verificar')
                lg['status'] = 'verificar'
            lig_no.append(lg); ligs.append(lg)
        # folga entre barras vizinhas do mesmo lado do banzo; excentricidade necessaria e momento no banzo
        validas = [g for g in lig_no if not g['passante'] and g.get('h0') and g.get('hb') and g.get('tb') and np.linalg.norm(g['u']) > 0.5]
        for i in range(len(validas)):
            for j in range(i + 1, len(validas)):
                g1, g2 = validas[i], validas[j]
                if float(g1['u'] @ g2['u']) < 0.99:              # lados opostos ou fora do plano
                    continue
                if g1['cos'] < g2['cos']:
                    g1, g2 = g2, g1                               # g1 inclinada para +banzo
                t1 = math.acos(np.clip(g1['cos'], -1, 1))
                t2 = math.acos(np.clip(-g2['cos'], -1, 1))
                s1, s2, s12 = math.sin(t1), math.sin(t2), math.sin(t1 + t2)
                if s1 < 1e-6 or s2 < 1e-6 or s12 < 1e-6:
                    continue
                h0 = g1['h0']
                gap = (h0 / 2) * s12 / (s1 * s2) - g1['hb'] / (2 * s1) - g2['hb'] / (2 * s2)
                g_min = G_MIN_FATOR * (g1['tb'] + g2['tb'])
                if gap >= g_min - 1e-6:
                    continue
                e = (g1['hb'] / (2 * s1) + g2['hb'] / (2 * s2) + g_min) * s1 * s2 / s12 - h0 / 2
                # desequilibrio de forca no banzo entre os dois lados do no: dN0 = sum N_i (a_i . c)
                if an is not None and combos:
                    e1 = {c: N_ for c, N_, *_ in esf_ponta(g1['barra'], nid)}
                    e2 = {c: N_ for c, N_, *_ in esf_ponta(g2['barra'], nid)}
                    dN, cmax = max(((abs(e1[c] * g1['cos'] + e2[c] * g2['cos']), c) for c in e1 if c in e2),
                                   default=(0.0, ''))
                else:
                    dN, cmax = abs(g1.get('N', 0) * g1['cos']) + abs(g2.get('N', 0) * g2['cos']), 'envoltoria (conservador)'
                M = e / 1000 * dN
                lados = list(par) if par else [banzo]
                for bz in lados:
                    Mb = M / len(lados)
                    if Mb > M_banzo.get(bz.id, (0.0,))[0]:
                        M_banzo[bz.id] = (Mb, nid, cmax, g1['npl'])
                excs.append({'no': nid, 'barras': [g1['barra'], g2['barra']], 'folga_concentrica': gap, 'g_min': g_min,
                             'e': e, 'dN': dN, 'M': M, 'comb': cmax, 'banzos': [bz.id for bz in lados]})
                av.append(f'barras {g1["barra"]} e {g2["barra"]}: folga no no concentrico {gap:.0f} mm < minima {g_min:.1f} mm '
                          f'(t1 + t2): afastar com excentricidade e = {e:.0f} mm -> M = {M:.2f} kN.m no banzo ({cmax})')
                for g in (g1, g2):
                    g['sobreposicao_mm'] = max(g.get('sobreposicao_mm', 0.0), -gap) if gap < 0 else g.get('sobreposicao_mm', 0.0)
        if usa_g:
            gnos.append({'no': nid, 'npl': npl_no, 'ligs': lig_no, 'fy': ib0['fy'], 'fu': ib0['fu']})
        nos_out.append({'no': nid, 'tipo': tipo, 'banzo': rotulo_ref, 'gusset': usa_g, 'sugerir_gusset': tipo.startswith('sem banzo'),
                        'barras': [g['barra'] for g in lig_no], 'avisos': av})

    # acrescimo no aproveitamento do banzo: interacao linear N/NRd + My/MyRd + Mz/MzRd (+ M_e / MRd no plano)
    banzos_exc = []
    for bid, (Mb, nid, cmax, npl) in sorted(M_banzo.items()):
        it = {'barra': bid, 'perfil': m.barras[bid].secao, 'M': Mb, 'no': nid, 'comb': cmax}
        dd = (dim or {}).get(bid)
        if dd and not dd.get('erro') and npl is not None:
            R = info_b[bid]['R']
            eixo = 'y' if abs(float(npl @ R[1])) >= abs(float(npl @ R[2])) else 'z'
            try:
                MRd = min(v['MRd'] for v in dd['MyRd'].values()) if eixo == 'y' else dd['R']['MzRd']['MRd']
            except (KeyError, TypeError, ValueError):
                MRd = None
            if MRd:
                it.update(eixo=eixo, MRd=MRd, razao=dd['razao'], delta=Mb / MRd, razao_e=dd['razao'] + Mb / MRd)
        banzos_exc.append(it)

    # padronizacao por par (perfil da barra, perfil do banzo, perna)
    grupos = {}
    for g in ligs:
        if g.get('l_nec'):
            grupos.setdefault((g['perfil'], g['banzo'], g['w'], g['passante']), []).append(g)
    tipos = []
    for k, (chave, gs) in enumerate(sorted(grupos.items(), key=lambda kv: (kv[0][1], kv[0][0], kv[0][2], kv[0][3])), 1):
        l_pad = max(g['l_nec'] for g in gs)
        nome = f'S{k}'
        for g in gs:
            g['tipo'] = nome
            g['l'] = l_pad if padronizar else g['l_nec']
        g0 = gs[0]
        F_max = max(g['F'] for g in gs)
        ver = _solda_cordao(F_max, g0['t'], g0['fy'], g0['fu'], g0['norma'], eletrodo, g0['w'], l_pad)
        tipos.append({'tipo': nome, 'perfil': chave[0], 'banzo': chave[1], 'w': chave[2], 'l': l_pad,
                      'passante': chave[3], 'cordoes': N_CORDOES, 'n': len(gs), 'F_max': F_max, 'razao': _razao(ver),
                      'norma': g0['norma'], 't': g0['t'], 'verificacoes': ver['verificacoes'],
                      'avisos': ver['avisos'], 'nos': sorted({g['no'] for g in gs})})
    chapas = [chapa_gusset(gn, t_g) for gn in gnos]
    for g in ligs:
        if g.get('l'):
            g['L_total'] = g['l'] * N_CORDOES
            g['razao'] = _razao(_solda_cordao(g['F'], g['t'], g['fy'], g['fu'], g['norma'], eletrodo, g['w'], g['l']))
            if g.get('l_disp') and g['l'] > g['l_disp'] + 1e-6:
                g['avisos'].append(f'cordao l = {g["l"]:.0f} mm > disponivel ~ {g["l_disp"]:.0f} mm '
                                   '(h0 / sen theta): aumentar perna, usar chapa de ligacao ou trocar perfil')
                if g['status'] == 'ok':
                    g['status'] = 'nao cabe'
        for k in ('u', 'a', 'npl'):
            g.pop(k, None)
    L_solda = sum(g.get('L_total', 0.0) for g in ligs) / 1000                      # m
    kg = sum(0.5 * g['w'] ** 2 * g['L_total'] * 7.85e-6 for g in ligs if g.get('L_total'))
    por_perna = {}
    for g in ligs:
        if g.get('L_total'):
            por_perna[g['w']] = por_perna.get(g['w'], 0.0) + g['L_total'] / 1000
    apoios_det = _dimensionar_apoios(m, topo, soma_no, info_b, apoios, emendas, apoios_cfg, eletrodo, dim) if combos else []
    feitos = {n for x in apoios_det if x['ok'] for n in x['nos']}
    for n in nos_out:                                   # o detalhe dimensionado encerra o aviso do no
        if n['no'] in feitos:
            n['avisos'] = [a for a in n['avisos'] if not a.startswith('no de apoio:') and 'com rotula no calculo' not in a]
    detalhes_sem = len({(g['perfil'], g['banzo'], g['w'], g['l_nec']) for g in ligs if g.get('l_nec')})
    return {'nos': nos_out, 'ligacoes': ligs, 'tipos': tipos, 'apoios': apoios, 'emendas': emendas, 'apoios_det': apoios_det, 'excentricidades': excs, 'banzos': banzos_exc,
            'chapas': chapas, 't_gusset': t_g, 'eletrodo': eletrodo, 'padronizado': bool(padronizar),
            'resumo': {'n_nos': len(nos_out), 'n_ligacoes': len(ligs), 'n_tipos': len(tipos),
                       'n_detalhes_sem_padronizar': detalhes_sem, 'solda_m': L_solda, 'metal_depositado_kg': kg,
                       'solda_m_por_perna': por_perna,
                       'n_passantes': sum(1 for g in ligs if g.get('passante')),
                       'n_problemas': sum(1 for g in ligs if g['status'] != 'ok' or g['avisos']),
                       'n_chapas': len(chapas), 'chapas_kg': sum(c['kg'] for c in chapas)},
            'avisos': _resumo_avisos(nos_out, ligs, banzos_exc, chapas) + sem_detalhe(apoios, emendas)}


def _registrar_apoio(apoios, m, nid, bs, d, banzo, soma_no):
    """Guarda a forca de calculo no apoio (soma das barras) e por ponta da viga; base = pilar metalico sobre o apoio."""
    modulo = lambda bids: max((float(np.linalg.norm(f)) for _, f, _ in soma_no(bids, nid)), default=0.0)
    base = any(d[b.id][2] >= math.cos(math.radians(5.0)) for b in bs)
    vigas = [b for b in bs if b.secao == banzo.secao] or [banzo]
    apoios.append({'no': nid, 'perfil': banzo.secao, 'base': base, 'pontas': len(vigas),
                   'F_ponta': max(modulo([b.id]) for b in vigas), 'F': modulo([b.id for b in bs])})


def _dimensionar_apoios(m, topo, soma_no, info_b, apoios, emendas, cfg, eletrodo, dim):
    """Dimensiona os detalhes escolhidos pelo usuario; o que atende recebe 'detalhe' (marca) e sai de grupos_sem_detalhe."""
    from . import apoios as AP
    det = AP.dimensionar({'m': m, 'topo': topo, 'soma_no': soma_no, 'info': info_b, 'eletrodo': eletrodo, 'dim': dim},
                         grupos_sem_detalhe(apoios, emendas), cfg)
    for x in det:
        if x['ok']:
            for q in (emendas if x['tipo'] == 'emenda' else apoios):
                if q['no'] in x['nos']:
                    q['detalhe'] = x['marca']
    return det


def grupos_sem_detalhe(apoios, emendas):
    """Ligacoes ainda sem detalhe que atenda, agrupadas: [{'local', 'perfil', 'n', 'F_ponta', 'F' ou None, 'nos'}]."""
    g = {}
    apoios, emendas = ([q for q in v if not q.get('detalhe')] for v in (apoios, emendas))
    for a in apoios:
        g.setdefault(('Base de pilar' if a['base'] else 'Viga no apoio', a['perfil']), []).append((a['no'], a['F_ponta'], a['F']))
    for e in emendas:
        if e['sobre'] != 'apoio':                        # a emenda sobre o apoio ja esta no apoio
            g.setdefault(('Emenda sobre pilar' if e['sobre'] == 'pilar' else 'Emenda de viga', e['perfil']), []).append((e['no'], e['V'], None))
    return [{'local': k[0], 'perfil': k[1], 'n': len(v), 'F_ponta': max(x[1] for x in v),
             'F': max((x[2] for x in v if x[2] is not None), default=None), 'nos': sorted(x[0] for x in v)}
            for k, v in sorted(g.items())]


def sem_detalhe(apoios, emendas):
    return [f'{x["local"]} ({x["perfil"]}): {x["n"]} sem detalhe dimensionado, ate {x["F_ponta"]:.1f} kN por ponta'
            + (f' e {x["F"]:.1f} kN por apoio' if x['F'] else '') for x in grupos_sem_detalhe(apoios, emendas)]


def opcoes_ligacoes(det):
    """Opcoes salvas no modelo ('detalhamento') como argumentos de ligacoes_soldadas."""
    d = det or {}
    return {'eletrodo': d.get('eletrodo') or 'E70XX', 'w': float(d['w']) if d.get('w') else None,
            'padronizar': d.get('padronizar', True) is not False, 'gussets': d.get('gussets') or None,
            't_gusset': float(d.get('t_gusset') or 3.0), 'material_gusset': d.get('material_gusset') or None,
            'apoios_cfg': d.get('apoios') or None}


def do_calculo(r, det):
    """Ligacoes do ultimo calculo (r = calcular.executar) com as opcoes salvas no modelo."""
    return ligacoes_soldadas(r['an'].m.sem_auxiliares(), r['ev']['barras'], an=r['an'], combos=r['elu'], dim=r['dim'], **opcoes_ligacoes(det))


def _resumo_avisos(nos_out, ligs, banzos_exc, chapas):
    """Resumo global para a interface (Revisor ligacoes Q-01); o detalhe fica em nos[] e ligacoes[]."""
    out = []
    nf = sum(1 for g in ligs if g.get('status') not in ('ok', 'verificar'))
    if nf:
        out.append(f'{nf} ligacao(oes) nao atendem: veja a lista de ligacoes')
    na = sum(1 for g in ligs if g.get('status') in ('ok', 'verificar') and g.get('avisos'))
    if na:
        out.append(f'{na} ligacao(oes) com aviso')
    nn = sum(1 for n in nos_out if n.get('avisos'))
    if nn:
        out.append(f'{nn} no(s) com aviso (emenda, apoio, gusset)')
    nb = sum(1 for b in (banzos_exc or []) if isinstance(b, dict) and (b.get('razao_e') or 0) > 1.0)
    if nb:
        out.append(f'{nb} banzo(s) passam de 100 % com o momento de excentricidade')
    nc = sum(1 for c in (chapas or []) if isinstance(c, dict) and (c.get('razao') or 0) > 1.0)
    if nc:
        out.append(f'{nc} chapa(s) de ligacao (gusset) nao atendem')
    return out


def texto(r):
    L = ['LIGACOES SOLDADAS DAS TRELICAS (detalhamento automatico)',
         f'Eletrodo {r["eletrodo"]}; {N_CORDOES} cordoes de filete por barra; esforco por cordao, por combinacao ELU: '
         'N/2 + M_plano/hb (binario entre cordoes) com V/2 (sem a analise: envoltoria, sqrt(N^2+V^2)).', '']
    L.append('TIPOS DE LIGACAO')
    L.append(f'{"tipo":5} {"barra":>16} {"banzo":>16} {"w mm":>5} {"l mm":>6} {"qtd":>4} {"F max kN":>9} {"uso":>5}')
    for t in r['tipos']:
        L.append(f'{t["tipo"]:5} {t["perfil"][:16]:>16} {t["banzo"][:16]:>16} {t["w"]:5.1f} {t["l"]:6.0f} '
                 f'{t["n"]:4d} {t["F_max"]:9.2f} {t["razao"] * 100:4.0f}%')
    s = r['resumo']
    L += ['', f'Solda total: {s["solda_m"]:.2f} m ({", ".join(f"w {k:g} mm: {v:.2f} m" for k, v in sorted(s["solda_m_por_perna"].items()))}); '
          f'metal depositado ~ {s["metal_depositado_kg"]:.2f} kg',
          f'{s["n_tipos"]} tipos padronizados (sem padronizar: {s["n_detalhes_sem_padronizar"]} detalhes diferentes)', '']
    L.append('LIGACOES POR NO')
    for g in r['ligacoes']:
        txt = (f'no {g["no"]:>4}  barra {g["barra"]:>4} ({g["perfil"]}) -> banzo {g["banzo"]}  '
               f'theta {g["theta"]:4.0f}  ')
        if g.get('l'):
            txt += (f'{g["tipo"]}: F {g["F"]:.2f} kN, w {g["w"]:g} mm, {N_CORDOES} x {g["l"]:.0f} mm, '
                    f'uso {g["razao"] * 100:.0f}%  [{g["status"]}]')
        else:
            txt += f'[{g["status"]}]'
        L.append(txt)
        for a in g['avisos']:
            L.append('        ! ' + a)
    if r.get('excentricidades'):
        L += ['', 'EXCENTRICIDADE NOS NOS (folga minima t1 + t2 entre barras vizinhas; M = e x dN0 no banzo)']
        for e in r['excentricidades']:
            L.append(f'no {e["no"]:>4}  barras {e["barras"][0]}/{e["barras"][1]}  folga concentrica {e["folga_concentrica"]:6.1f} mm  '
                     f'min {e["g_min"]:4.1f}  e = {e["e"]:5.1f} mm  dN0 {e["dN"]:6.2f} kN  M {e["M"]:.3f} kN.m  ({e["comb"]})')
    bz = [b for b in r.get('banzos', []) if b.get('delta') is not None and b['M'] >= 0.0005]
    if bz:
        L += ['', 'BANZOS: ACRESCIMO DO MOMENTO DE EXCENTRICIDADE (interacao linear, eta + M / MRd no plano)']
        for b in sorted(bz, key=lambda x: -x['razao_e']):
            L.append(f'barra {b["barra"]:>4} {b["perfil"][:26]:26s} M {b["M"]:.3f} kN.m  MRd {b["MRd"]:.2f}  '
                     f'eta {b["razao"] * 100:5.1f}% -> {b["razao_e"] * 100:5.1f}%' + ('  NAO ATENDE' if b['razao_e'] > 1 else ''))
    if r.get('chapas'):
        L += ['', f'CHAPAS DE LIGACAO (gusset opcional, t = {r["t_gusset"]:g} mm; contorno estimado pelas soldas)']
        for c in r['chapas']:
            L.append(f'no {c["no"]:>4}  {c["dims_mm"][0]:.0f} x {c["dims_mm"][1]:.0f} mm (envolvente), area {c["area_mm2"] / 100:.0f} cm2, '
                     f'{c["kg"]:.2f} kg, Whitmore uso max {c.get("razao", 0) * 100:.0f}%')
            for v in c['verificacoes']:
                L.append(f'        barra {v["barra"]}: Nt {v["Nt"]:.2f} / Nc {v["Nc"]:.2f} kN, Rd {v["Rd"]:.2f} kN ({v["razao"] * 100:.0f}%)')
            for a in c['avisos']:
                L.append('        ! ' + a)
    av_nos = [(n['no'], a) for n in r['nos'] for a in n['avisos']]
    if av_nos:
        L += ['', 'AVISOS DOS NOS']
        L += [f'no {n}: {a}' for n, a in av_nos]
    return L
