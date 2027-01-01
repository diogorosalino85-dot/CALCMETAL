"""
Apoios e emendas que nao sao solda direta de barra em barra. Tres detalhes, um por local:

  base   : placa de base com graute e 4 chumbadores, pilar em compressao centrada (NBR 8800:2024 6.6.5 e 6.7,
           caso C1). Em pilar tubular a norma manda usar a NBR 16239: aqui o caso C1 entra por analogia.
  emenda : viga com rotula sobre pilar metalico. Chapa de topo soldada no pilar; cada ponta apoia nela.
           Verifica o esmagamento da alma (NBR 14762 Anexo D), a chapa em balanco, as soldas e o momento que o
           desequilibrio entre as duas pontas leva ao pilar.
  borda  : viga U ou Ue encostada na face de um pilar de concreto. Chapa vertical com uma linha de chumbadores no
           eixo do pilar e a alma soldada na chapa (formulas da EN 1992-4 para fixacao posterior).

As opcoes ficam em modelo['detalhamento']['apoios'] = {'base': {...}, 'emenda': {...}, 'borda': {...}}.
Campo vazio = automatico (o programa escolhe a menor medida da lista que atende). O caso que o metodo nao cobre
volta com 'fora' preenchido e continua na lista de ligacoes sem detalhe. Unidades: mm, kN, MPa; momento em kN.mm.
"""
from __future__ import annotations
import math

import numpy as np

from . import ligacoes
from . import secoes as S
from .dimensionamento import nbr14762

LOCAIS = {'Base de pilar': 'base', 'Emenda sobre pilar': 'emenda', 'Viga no apoio': 'borda'}
MARCAS = {'base': 'PB', 'emenda': 'PT', 'borda': 'PF'}
CHAPAS = (6.3, 8.0, 9.5, 12.5, 16.0, 19.0, 22.4, 25.0)
T_MIN = {'base': 9.5, 'emenda': 6.3, 'borda': 9.5}       # menor chapa do modo automatico
AREA_ROSCA = {8: 36.6, 10: 58.0, 12: 84.3, 16: 157.0, 20: 245.0, 24: 353.0}    # mm2
GA1, GC, GMS_V = 1.10, 1.50, 1.25                        # aco; concreto (chumbador); aco do chumbador ao corte
M_TOL = 0.02                                             # kN.m: momento de apoio tratado como nulo
USO_AUTO = 0.95                                          # uso maximo aceito pelo modo automatico
FECHADOS = ('TR', 'TC', 'TQ', 'CU')

_n = lambda k, rot, v=None, dica='': {'id': k, 'rotulo': rot, 'padrao': v, 'dica': dica}
_b = lambda k, rot, v, dica='': {'id': k, 'rotulo': rot, 'padrao': v, 'dica': dica, 'sim_nao': True}
_FCK = [_n('fck', 'fck do concreto (MPa)', 20.0), _b('fck_ok', 'fck confirmado', False, 'Marque só com projeto ou ensaio. Sem isso a prancha mantém a pendência.')]
CAMPOS = {
    'base': _FCK + [_n('lado', 'lado da placa (mm)'), _n('tp', 'espessura (mm)'), _n('d', 'chumbador Ø (mm)', 12),
                    _n('borda', 'furo à borda (mm)', 35.0), _n('fy', 'fy da placa (MPa)', 250.0), _n('mu', 'atrito μ', 0.4),
                    _n('w', 'perna da solda (mm)')],
    'emenda': [_n('lc', 'comprimento da chapa (mm)'), _n('tp', 'espessura (mm)'), _n('folga', 'folga entre pontas (mm)', 10.0),
               _n('fy', 'fy da chapa (MPa)', 250.0), _n('w', 'perna da solda (mm)')],
    'borda': _FCK + [_n('pilar_b', 'pilar: face da chapa (mm)', None, 'Largura da face do pilar de concreto onde a chapa encosta. Obrigatório.'),
                     _n('pilar_h', 'pilar: outro lado (mm)', None, 'Profundidade do pilar, na direção do furo. Obrigatório.'),
                     _n('n', 'nº de chumbadores'), _n('s', 'espaçamento (mm)'), _n('d', 'chumbador Ø (mm)', 12), _n('hef', 'embutimento efetivo (mm)', 70.0),
                     _n('fu', 'fu do chumbador (MPa)', 500.0), _n('tp', 'espessura (mm)'), _n('folga', 'folga entre pontas (mm)', 50.0),
                     _n('fy', 'fy da chapa (MPa)', 250.0), _n('w', 'perna da solda (mm)'),
                     _b('fissurado', 'concreto fissurado', True, 'Desmarque só se for demonstrado que o concreto não fissura.'),
                     _b('fabricante_ok', 'fabricante confirmou o arranjo', False, 'Distância à borda, espaçamento e nº de chumbadores em linha.')]}
MINIMO_ZERO = ('mu', 'folga')


def _params(tipo, cfg):
    """Valores digitados + padroes. None = automatico. Erro claro para texto, negativo ou zero."""
    p = {}
    for c in CAMPOS[tipo]:
        v = (cfg or {}).get(c['id'])
        if c.get('sim_nao'):
            p[c['id']] = c['padrao'] if v is None else v is True
            continue
        if v is None or v == '':
            p[c['id']] = c['padrao']
            continue
        try:
            x = float(v)
        except (TypeError, ValueError):
            x = math.nan
        if not math.isfinite(x) or x < 0 or (x == 0 and c['id'] not in MINIMO_ZERO):
            raise ValueError(f'{c["rotulo"]}: valor inválido ({v})')
        p[c['id']] = x
    if p.get('d') is not None:
        if p['d'] not in AREA_ROSCA:
            raise ValueError(f'chumbador Ø {p["d"]:g}: use {", ".join(str(k) for k in AREA_ROSCA)} mm')
        p['d'] = int(p['d'])
    if p.get('n') is not None:
        if p['n'] != int(p['n']) or not 2 <= p['n'] <= 8:
            raise ValueError('nº de chumbadores: use um número inteiro de 2 a 8')
        p['n'] = int(p['n'])
    return p


def _v(nome, sd, rd, un, formula):
    return {'nome': nome, 'Sd': float(sd), 'Rd': float(rd), 'un': un, 'razao': float(sd / rd) if rd > 0 else math.inf, 'formula': formula}


def _pior(vs):
    return max((v['razao'] for v in vs), default=0.0)


def _solda(F, L, t, mat, eletrodo, w, nome):
    """Filete de comprimento L (mm) com a forca F (kN) ao longo dele."""
    norma = '14762' if t <= 4.75 else '8800'
    r = ligacoes.solda_filete({'norma': norma, 'w': w, 'L': L, 't': t, 'fy': mat[0], 'fu': mat[1], 'eletrodo': eletrodo, 'F': F})
    v = max(r['verificacoes'], key=lambda q: q['razao'])
    return _v(nome, F, v['Rd'], 'kN', f'{v["nome"]}: {v["formula"]} (NBR {norma})')


def _perna(t, tp):
    """Perna automatica: espessura do perfil arredondada a 0,5 mm, com o minimo da NBR 8800:2024 Tab. 11 se t > 4,75."""
    w = math.ceil(t * 2 - 1e-9) / 2
    return max(w, float(ligacoes.perna_minima(t))) if t > 4.75 else w


def _combina(soma_no, bids, no):
    return {c: (f, mm) for c, f, mm in soma_no(bids, no)}


def _auto(fixo, opcoes):
    return [fixo] if fixo is not None else list(opcoes)


def _escolhe(cands):
    """Primeiro candidato folgado; senao, o de menor uso."""
    melhor = None
    for r in cands:
        u = _pior(r['verificacoes'])
        if u <= USO_AUTO and not r['fora']:
            return r
        chave = (bool(r['fora']), u)
        if melhor is None or chave < melhor[0]:
            melhor = (chave, r)
    return melhor[1]


# ---------------------------------------------------------------- base de pilar
def _base(g, p, cx):
    m, soma, info, topo, eletrodo = cx['m'], cx['soma_no'], cx['info'], cx['topo'], cx['eletrodo']
    sec = m.secoes[g['perfil']]
    fora, esf = [], []
    for no in g['nos']:
        for c, (f, mm) in _combina(soma, [b.id for b in topo[no]['bs']], no).items():
            esf.append((-float(f[2]), float(np.linalg.norm(f[:2])), float(np.linalg.norm(mm)), no, c))
    if max(e[2] for e in esf) > M_TOL:
        fora.append(f'base com momento de até {max(e[2] for e in esf):.2f} kN.m: o método cobre só compressão centrada')
    if min(e[0] for e in esf) < -0.01:
        fora.append(f'arrancamento de até {-min(e[0] for e in esf):.2f} kN: o método cobre só compressão centrada')
    pil = next(b for b in topo[g['nos'][0]]['bs'] if b.secao == g['perfil'])
    b, d, t = info[pil.id]['ext']
    N, _, _, no, comb = max(esf)
    tubo = sec.tipo in FECHADOS
    w = p['w'] or _perna(t, 0)

    def um(lado, tp):
        r = ligacoes.placa_base({'N': N, 'V': 0, 'd': d, 'bf': b, 'Lp': lado, 'B': lado, 'fy': p['fy'], 'fck': p['fck'], 'mu': p['mu']})
        c = r['verificacoes'][0]
        vs = [_v('pressão no concreto', c['Sd'], c['Rd'], 'MPa', '0,85 fck / (1,4 × 1,4), A2/A1 = 1 (NBR 8800 6.6.5)'),
              _v('espessura da placa', r['tp_min_mm'], tp, 'mm', 'tp,mín = ℓmáx √(2 σ γa1 / fy) (NBR 8800 6.7.2.2, caso C1)')]
        # o limite tau_c,Rd A nao depende de N: a pior combinacao e a de menor folga entre todas
        pv = max(esf, key=lambda e: e[1] / max(ligacoes.atrito_base(max(e[0], 0.0), p['mu'], lado * lado, p['fck'])[0], 1e-6) if e[1] > 1e-3 else 0.0)
        Vat = ligacoes.atrito_base(max(pv[0], 0.0), p['mu'], lado * lado, p['fck'])[0]
        vs.append(_v('corte por atrito', pv[1], max(Vat, 1e-9), 'kN', f'μ N / 1,4 ≤ τc,Rd A, τc,Rd = 0,2 fck / 1,4 ≤ 4 MPa, na pior combinação ({pv[4]}, nó {pv[3]})'))
        F = max(math.hypot(e[0], e[1]) for e in esf)
        L, n = (d, math.pi if sec.tipo == 'TC' else 2 * (b + d) / d) if tubo else (d, 2.0)
        vs.append(_solda(F / n, L, t, (info[pil.id]['fy'], info[pil.id]['fu']), eletrodo, w, 'solda pilar–placa'))
        x = lado / 2 - p['borda']
        f2 = list(fora)
        if x - max(b, d) / 2 < 1.5 * p['d']:
            f2.append(f'placa de {lado:g} mm pequena: chumbador a menos de 1,5 Ø do pilar')
        if p['borda'] < 1.5 * p['d']:
            f2.append(f'furo a {p["borda"]:g} mm da borda: mínimo de 1,5 Ø')
        return {'verificacoes': vs, 'fora': f2,
                'usado': dict(p, lado=lado, tp=tp, w=w), 'dims': (lado, lado, tp),
                'fixacao': f'4 M{p["d"]}', 'geo': {'b': b, 'd': d, 't': t, 'x': x}}
    lados = _auto(p['lado'], [math.ceil((max(b, d) + a) / 10) * 10 for a in (130, 180, 230, 280)])
    r = _escolhe(um(l, t_) for l in lados for t_ in _auto(p['tp'], [q for q in CHAPAS if q >= T_MIN['base']]))
    r.update(no=no, comb=comb, lados='toda a volta' if tubo else '2 lados', obs=[
        'chumbadores construtivos: posicionam o pilar; o corte vai por atrito e não há tração no cálculo',
        'bloco, piso ou fundação sob a placa não verificado',
        *(['pilar tubular: caso C1 da NBR 8800 usado por analogia; conferir pela NBR 16239'] if tubo else [])])
    return r


# ---------------------------------------------------------------- emenda sobre pilar
def _frd_alma(sec, mat, c_mm):
    """Esmagamento da alma na ponta da viga (Anexo D). Caixa 2U: duas almas U sem enrijecedor de borda."""
    if sec.tipo == 'CU':
        h, bf, t = (1000 * q for q in sec.dims[:3])
        um = S.u_simples(f'U {h} {bf} {t}', h, bf, t)
        f = nbr14762.esmagamento_alma(um, mat, c_mm / 1000, interna=False)
        return 2 * f if f else None
    return nbr14762.esmagamento_alma(sec, mat, c_mm / 1000, interna=False)


def _emenda(g, p, cx):
    m, soma, info, topo, eletrodo, dim = cx['m'], cx['soma_no'], cx['info'], cx['topo'], cx['eletrodo'], cx['dim'] or {}
    casos, fora = [], []
    for no in g['nos']:
        tp_, par = topo[no], topo[no]['par']
        pil = next(b for b in tp_['bs'] if abs(float(tp_['d'][b.id][2])) >= 0.996)
        if tp_['d'][pil.id][2] > 0:
            fora.append(f'nó {no}: o pilar nasce sobre a viga')
        f1, f2 = (_combina(soma, [b.id], no) for b in par)
        fp = _combina(soma, [pil.id], no)
        for c in f1:
            casos.append({'no': no, 'comb': c, 'pil': pil.id, 'V': [-float(f1[c][0][2]), -float(f2[c][0][2])],
                          'R': [float(np.linalg.norm(q[c][0])) for q in (f1, f2)], 'N': float(np.linalg.norm(fp[c][0])) if c in fp else 0.0})
    if min(min(k['V']) for k in casos) < -0.05:
        fora.append('ponta de viga com força para cima: a chapa de topo só cobre apoio')
    pil = m.barras[casos[0]['pil']]
    if len({m.barras[k['pil']].secao for k in casos}) > 1:
        fora.append('pilares de perfis diferentes no mesmo grupo')
    viga = topo[g['nos'][0]]['par'][0]
    eixo = topo[g['nos'][0]]['cdir']
    ip, iv = info[pil.id], info[viga.id]
    ext = lambda i, u: abs(float(u @ i['R'][1])) * i['ext'][0] + abs(float(u @ i['R'][2])) * i['ext'][1]
    lado = np.cross([0.0, 0.0, 1.0], eixo)
    dp, bp, bv, hv = ext(ip, eixo), ext(ip, lado), ext(iv, lado), ext(iv, np.array([0.0, 0.0, 1.0]))
    sec, mat = m.secoes[viga.secao], m.materiais.get(viga.material) or next(iter(m.materiais.values()))
    V = max(max(k['V']) for k in casos)
    R = max(max(k['R']) for k in casos)
    w = p['w'] or _perna(max(ip['ext'][2], iv['ext'][2]), 0)
    larg = math.ceil((max(bv, bp) + 20) / 10) * 10
    if m.secoes[pil.secao].tipo not in ('TR', 'TQ', 'CU'):
        fora.append('a solda da chapa de topo só está prevista para pilar em tubo retangular ou caixa')

    def um(lc, tp):
        lb, e = (lc - p['folga']) / 2, (lc + p['folga']) / 4
        if lb < 25:
            raise ValueError('chapa de topo curta: cada ponta precisa de pelo menos 25 mm de apoio')
        vs, f2 = [], list(fora)
        frd = _frd_alma(sec, mat, lb) if iv['norma'] == 'NBR 14762' else None
        if frd:
            vs.append(_v('esmagamento da alma da viga', V, frd, 'kN', f'NBR 14762 Anexo D, força na ponta, c = {lb:.0f} mm'))
        else:
            f2.append(f'resistência da alma de {viga.secao} sob o apoio não coberta pelo Anexo D da NBR 14762')
        bal = max(0.0, (lc - dp) / 2)
        c_ = min(bal, lb)
        Mp = V / lb * c_ * (bal - c_ / 2)
        vs.append(_v('chapa em balanço', Mp / 1e3, min(bv, larg) * tp**2 / 6 * p['fy'] / GA1 / 1e6, 'kN.m',
                     f'pressão uniforme no apoio, balanço de {bal:.0f} mm; Rd = b tp² / 6 × fy / 1,10'))
        # solda e pilar: cada combinacao com o seu desequilibrio entre pontas
        sol, pl = 0.0, (0.0, 0.0, 0.0)
        for k in casos:
            M = abs(k['V'][0] - k['V'][1]) * e                       # kN.mm
            sol = max(sol, k['N'] * dp / (2 * (dp + bp)) + M / dp)
            dd = dim.get(k['pil']) or {}
            try:
                mrd = min(min(v['MRd'] for v in dd['MyRd'].values()), dd['R']['MzRd']['MRd'])
                u = dd['razao'] + M / 1e3 / mrd
                if u > pl[0]:
                    pl = (u, dd['razao'], M / 1e3)
            except (KeyError, TypeError, ValueError):
                f2.append(f'pilar {k["pil"]} sem resistência ao momento disponível: momento do apoio não verificado')
        vs.append(_solda(sol, min(dp, bp), ip['ext'][2], (ip['fy'], ip['fu']), eletrodo, w, 'solda pilar–chapa (por lado)'))
        vs.append(_solda(R / 2, lb, iv['ext'][2], (iv['fy'], iv['fu']), eletrodo, w, 'solda viga–chapa (por cordão)'))
        if pl[0]:
            vs.append(_v('pilar com o momento do apoio', pl[0], 1.0, '', f'uso do pilar {pl[1]:.2f} + M / MRd, M = {pl[2]:.2f} kN.m (excentricidade {e:.0f} mm)'))
        return {'verificacoes': vs, 'fora': sorted(set(f2)), 'usado': dict(p, lc=lc, tp=tp, w=w), 'dims': (lc, larg, tp),
                'fixacao': 'solda', 'geo': {'dp': dp, 'bp': bp, 'bv': bv, 'hv': hv, 'lb': lb}}
    lcs = _auto(p['lc'], [math.ceil((dp + a) / 10) * 10 for a in (60, 80, 100, 130)])
    r = _escolhe(um(l, t_) for l in lcs for t_ in _auto(p['tp'], [q for q in CHAPAS if q >= T_MIN['emenda']]))
    k = max(casos, key=lambda q: max(q['V']))
    r.update(no=k['no'], comb=k['comb'], obs=['reação suposta no centro do apoio de cada ponta; a análise não tem o momento da excentricidade'])
    return r


# ---------------------------------------------------------------- viga de borda em pilar de concreto
def chumbadores_em_linha(V, M, N, H, Vp, n, s, d, hef, fck, c1, c0, fu, fissurado=True, esp=1e9):
    """Uma linha vertical de n chumbadores no eixo de uma face de largura 2 c1. Formulas da EN 1992-4 (7.2.1.4
    cone, 7.2.2.4 pryout, 7.2.2.5 borda, 7.2.3 interacao). V vertical (paralela a borda), M que afasta o topo da chapa
    (kN.mm), N que puxa, H momento no plano da face (kN.mm), Vp horizontal paralela a face. c0: 1o furo a borda inferior."""
    ys = [c0 + i * s for i in range(n)]
    T = [M * y / sum(q * q for q in ys) for y in ys]          # chapa rigida, giro na borda inferior
    Nt = max(sum(T), N)
    yc = [y - sum(ys) / n for y in ys]
    Hc = H * yc[-1] / sum(y * y for y in yc) + Vp / n         # horizontal no chumbador extremo
    # borda do concreto
    k9, k1 = (1.7, 7.7) if fissurado else (2.4, 11.0)
    lf = min(hef, 12 * d)
    V0 = k9 * d**(0.1 * math.sqrt(lf / c1)) * lf**(0.1 * (d / c1)**0.2) * math.sqrt(fck) * c1**1.5 / 1e3
    A = (3 * c1 + (n - 1) * s) / (3 * c1) if s < 3 * c1 else n
    esb = min(1.0, esp / (1.5 * c1))                          # pilar raso: cone de borda cortado
    Vrd, Vrd1 = V0 * A * 2.0 * esb / GC, V0 * esb / GC        # 2,0: forca paralela a borda
    uv = math.hypot(V / Vrd, Hc / Vrd1)
    # cone de tracao
    scr = 3 * hef
    psi = min(1.0, 0.7 + 0.3 * c1 / (1.5 * hef))
    Nrd0 = k1 * math.sqrt(fck) * hef**1.5 / 1e3 * min(2 * c1, scr) * (scr + (n - 1) * min(s, scr)) / scr**2 * psi / GC
    ecc = abs(sum(t * y for t, y in zip(T, yc)) / sum(T)) if sum(T) > 1e-9 else 0.0
    Nrd = Nrd0 / (1 + 2 * ecc / scr)
    un = Nt / Nrd
    Pr = (2.0 if hef >= 60 else 1.0) * Nrd0
    ui = un**1.5 + max(uv, V / Pr)**1.5
    As = AREA_ROSCA[d]
    Nrs, Vrs = As * fu / 1.4 / 1e3, 0.8 * 0.6 * As * fu / GMS_V / 1e3
    Vs = math.hypot(V / n, Hc)
    return {'T': T, 'ys': ys, 'verificacoes': [
        _v('borda do concreto, corte', uv, 1.0, '', f'√((V / {Vrd:.1f} kN)² + (H / {Vrd1:.1f} kN)²), V = {V:.1f} kN, H = {Hc:.2f} kN (EN 1992-4 7.2.2.5)'),
        _v('cone do concreto, tração', Nt, Nrd, 'kN', f'hef = {hef:g} mm, largura {2 * c1:g} mm (EN 1992-4 7.2.1.4)'),
        _v('alavanca do concreto (pryout)', V, Pr, 'kN', 'k8 NRd,c (EN 1992-4 7.2.2.4)'),
        _v('tração + corte no concreto', ui, 1.0, '', 'βN^1,5 + βV^1,5 ≤ 1 (EN 1992-4 7.2.3)'),
        _v('aço do chumbador', (max(T) / Nrs)**2 + (Vs / Vrs)**2, 1.0, '', f'(T / {Nrs:.1f} kN)² + (V / {Vrs:.1f} kN)², fu = {fu:g} MPa')]}


def _borda(g, p, cx):
    m, soma, info, topo, eletrodo = cx['m'], cx['soma_no'], cx['info'], cx['topo'], cx['eletrodo']
    sec = m.secoes[g['perfil']]
    if not p['pilar_b'] or not p['pilar_h']:
        return {'fora': ['informe os dois lados do pilar de concreto'], 'verificacoes': [], 'usado': p, 'dims': None,
                'fixacao': '', 'geo': {}, 'obs': [], 'no': None, 'comb': ''}
    fora, casos, pontas, todas = [], [], 0, []
    if sec.tipo not in ('U', 'Ue'):
        fora.append(f'{g["perfil"]}: o detalhe só vale para U ou Ue com a alma na chapa')
    for no in g['nos']:
        tp_ = topo[no]
        a = tp_['cdir']
        if abs(float(a[2])) > 0.05:
            fora.append(f'nó {no}: viga inclinada')
            continue
        nrm = np.cross([0.0, 0.0, 1.0], a)
        vigas = [b for b in tp_['bs'] if abs(float(tp_['d'][b.id] @ a)) > 0.996]     # a borda pode trocar de perfil no no
        todas += vigas
        if len(vigas) == 2 and not tp_['cortado']:
            fora.append(f'nó {no}: viga contínua no apoio; o detalhe precisa de duas pontas (rótula no nó)')
        pontas += len(vigas) == 1
        tot = _combina(soma, [b.id for b in tp_['bs']], no)
        pts = [(1.0 if float(tp_['d'][b.id] @ a) > 0 else -1.0, _combina(soma, [b.id], no)) for b in vigas]
        for c, (f, mm) in tot.items():
            casos.append({'no': no, 'comb': c, 'V': -float(f[2]), 'N': abs(float(f @ nrm)), 'Vp': abs(float(f @ a)), 'M': float(np.linalg.norm(mm)),
                          'dV': abs(sum(s * float(q[c][0][2]) for s, q in pts)), 'Vp1': max(abs(float(q[c][0][2])) for _, q in pts)})
    if casos and max(k['M'] for k in casos) > M_TOL:
        fora.append(f'apoio com momento de até {max(k["M"] for k in casos):.2f} kN.m: o detalhe é de apoio simples')
    if casos and min(k['V'] for k in casos) < -0.01:
        fora.append('apoio com força para cima: o detalhe só cobre carga para baixo')
    if not casos:
        return {'fora': sorted(set(fora)), 'verificacoes': [], 'usado': p, 'dims': None, 'fixacao': '', 'geo': {}, 'obs': [], 'no': None, 'comb': ''}
    if any(m.secoes[b.secao].tipo not in ('U', 'Ue') or abs(info[b.id]['ext'][1] - info[todas[0].id]['ext'][1]) > 1.0 for b in todas):
        fora.append('vigas de tipo ou altura diferente no mesmo apoio')
    viga = min(todas, key=lambda b: info[b.id]['ext'][2])        # a solda e a da alma mais fina
    bf, h, t = info[viga.id]['ext']
    c1, hef, folga = p['pilar_b'] / 2, p['hef'], p['folga']
    larg = math.floor((p['pilar_b'] - 20) / 10) * 10
    cont = (larg - folga) / 2                                 # apoio da alma na chapa, de cada lado
    if cont < 20:
        fora.append(f'pilar de {p["pilar_b"]:g} mm: sobram {cont:.0f} mm de chapa para soldar a alma (mínimo 20)')
    if folga / 2 < 1.2 * p['d']:
        fora.append('folga entre pontas menor que a arruela do chumbador')
    if p['pilar_h'] < 2 * hef:
        fora.append(f'pilar com {p["pilar_h"]:g} mm na direção do furo: mínimo de 2 × hef = {2 * hef:g} mm')
    if hef < 40:
        fora.append('embutimento efetivo menor que 40 mm')
    w = p['w'] or _perna(t, 0)
    lw = math.floor((h - 50) / 10) * 10
    c0 = 60.0

    def um(n, s, tp):
        H = (n - 1) * s + 2 * c0
        e = bf / 2 + tp
        pior = None
        for k in casos:
            M = k['V'] * e + k['N'] * max(H - h / 2, 0.0)
            r = chumbadores_em_linha(k['V'], M, k['N'], k['dV'] * (folga / 2 + max(cont, 0) / 2), k['Vp'], n, s, p['d'], hef, p['fck'],
                                     c1, c0, p['fu'], p['fissurado'], p['pilar_h'])
            y0 = H - h                                       # secao da chapa logo abaixo da viga
            Mp = sum(r['T']) * y0 - sum(f * (y0 - y) for f, y in zip(r['T'], r['ys']) if y < y0) if y0 > 0 else 0.0
            vs = r['verificacoes'] + [_v('chapa, flexão', abs(Mp) / 1e3, larg * tp**2 / 6 * p['fy'] / GA1 / 1e6, 'kN.m',
                                         'chapa rígida, seção logo abaixo da viga; Rd = b tp² / 6 × fy / 1,10')]
            v1 = k['Vp1']
            vs.append(_solda(math.hypot(v1, 6 * v1 * bf / 2 / lw), lw, t, (info[viga.id]['fy'], info[viga.id]['fu']), eletrodo, w, 'solda da alma na chapa'))
            if pior is None or _pior(vs) > _pior(pior[1]):
                pior = (k, vs)
        f2 = list(fora) + (['chapa mais curta que a altura da viga'] if H < h else [])
        return {'verificacoes': pior[1], 'fora': sorted(set(f2)), 'no': pior[0]['no'], 'comb': pior[0]['comb'],
                'usado': dict(p, n=n, s=s, tp=tp, w=w), 'dims': (larg, H, tp), 'fixacao': f'{n} M{p["d"]} c/ {s:g}',
                'geo': {'bf': bf, 'h': h, 't': t, 'c0': c0, 'lw': lw, 'cont': cont}}
    ts = _auto(p['tp'], [q for q in CHAPAS if q >= T_MIN['borda']])
    r = _escolhe(um(n, s, tp) for n in _auto(p['n'], (2, 3, 4, 5, 6)) for s in _auto(p['s'], (100.0, 110.0, 120.0, 130.0, 150.0)) for tp in ts)
    r['obs'] = ['pilar de concreto não verificado para a carga excêntrica',
                'preencher a folga entre chumbador e chapa; localizar a armadura antes de furar',
                *([f'{pontas} apoio(s) com viga de um lado só, com a mesma chapa'] if pontas else []),
                'arrancamento por deslizamento e fendilhamento dependem do chumbador: conferir no catálogo']
    return r


# ---------------------------------------------------------------- entrada
def dimensionar(cx, grupos, cfg):
    """grupos: detalhamento.grupos_sem_detalhe(...). Devolve [{'local', 'perfil', 'tipo', 'n', 'nos', 'ativo', 'ok', ...}]."""
    out, conta = [], {}
    for g in grupos:
        tipo = LOCAIS.get(g['local'])
        it = dict(g, tipo=tipo, ativo=False, ok=False)
        out.append(it)
        c = (cfg or {}).get(tipo) or {}
        if not tipo or c.get('ativo') is not True:
            continue
        p = _params(tipo, c)
        r = {'base': _base, 'emenda': _emenda, 'borda': _borda}[tipo](g, p, cx)
        conta[tipo] = conta.get(tipo, 0) + 1
        razao = _pior(r['verificacoes'])
        it.update(r, ativo=True, marca=f'{MARCAS[tipo]}{conta[tipo]}', razao=razao, ok=not r['fora'] and razao <= 1.0005)
        if r['dims']:
            a, b, t = r['dims']
            it['kg_un'] = a * b * t * 7.85e-6
            it['kg'] = it['kg_un'] * g['n']
        pend = []
        if 'fck_ok' in p and not p['fck_ok']:
            pend.append(f'fck de {p["fck"]:g} MPa não confirmado')
        if tipo == 'borda' and not p['fabricante_ok']:
            pend.append(f'{r["usado"].get("n") or ""} chumbadores em linha junto à borda: falta o aval do fabricante'.strip())
        it['pendencias'] = pend
    return out
