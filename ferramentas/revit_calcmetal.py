"""
Revit -> CalcMetal: converte as pecas estruturais lidas do Revit (ferramentas/revit_extrair.py) no
JSON de modelo do CalcMetal. Python puro (sem Revit), para poder ser testado com pytest.

Entrada (lista de dicts, unidades mm):
  pecas   : {"id", "tipo": "viga"|"contraventamento"|"pilar", "p1": [x,y,z], "p2": [x,y,z],
             "perfil": {"familia": "U"|"Ue"|"L"|"W"|..., "dims": [mm...], "nome": "nome do tipo"},
             "secao_local": {"y": [ymin, ymax], "z": [zmin, zmax], "cy": yc, "cz": zc}}
             secao_local = extensao da secao real (com justificacao/deslocamentos) no sistema local
             do CalcMetal (x = p1->p2, y = Zg x x, z = x x y), em mm, relativa a linha p1-p2.
  apoios  : [{"id", "x": [min,max], "y": [min,max], "ztopo"}]   pilares/apoios NAO exportados
  travas  : [{"id", "p1": [..], "p2": [..]}]                       tercas/escoras NAO exportadas

Regras:
  - nos: pontas unidas com tolerancia (tol, padrao 20 mm); barra partida em cada no que fica sobre ela.
  - diagonais/montantes (contraventamentos): rotula nas 2 pontas e flambagem Kz = Kt = 1 (fora do plano
    entre os proprios nos).
  - par de cantoneiras com a mesma linha -> uma barra composta: 2LF (de frente: cantos para fora,
    abas apontando uma para a outra) ou 2L (costa com costa); e = largura total - 2b.
  - contraventamentos (diagonais/montantes) -> rotula nas 2 pontas; vigas continuas -> sem rotula.
  - apoio: um no por pilar (o mais proximo do eixo do pilar, a ate tol_apoio do topo e dentro da
    planta do pilar). 1o apoio "articulado", demais livres na direcao da barra que chega ao no
    (apoio deslizante), salvo apoio="articulado" em todos.
  - travamento lateral: no mais proximo de onde uma terca cruza uma barra exportada (ate tol_trava),
    so se o cruzamento cair a ate tol desse no; senao aviso "terca fora de no".
  - perfil: dimensao ausente na familia -> nome do tipo; nome validado com secoes.por_nome quando o
    pacote calcmetal importa (CPython); fora do catalogo -> aviso com o id Revit.
  - apoio deslizante: direcao livre pela barra mais horizontal do no; aviso se nao alinhada a X/Y.
"""
from __future__ import division
import math
import json

TOL = 20.0           # mm, uniao de nos (absorve montante de ponta recuado meia cantoneira etc.)
TOL_APOIO = 60.0     # mm, no a ate esta distancia do topo do pilar
TOL_TRAVA = 150.0    # mm, terca ate esta distancia da barra trava o no


# ----------------------------------------------------------------------------------- vetores
def _sub(a, b): return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
def _add(a, b): return [a[0] + b[0], a[1] + b[1], a[2] + b[2]]
def _mul(a, k): return [a[0] * k, a[1] * k, a[2] * k]
def _dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def _norm(a): return math.sqrt(_dot(a, a))
def _dist(a, b): return _norm(_sub(a, b))
def _cross(a, b): return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def eixos_locais(p1, p2):
    """Mesmo sistema do CalcMetal (calcmetal/elemento.eixos_locais), sem beta."""
    d = _sub(p2, p1)
    L = _norm(d)
    x = _mul(d, 1.0 / L)
    if abs(x[2]) > 0.9999:
        y = [0.0, 1.0, 0.0]
    else:
        y = _cross([0.0, 0.0, 1.0], x)
        y = _mul(y, 1.0 / _norm(y))
    z = _cross(x, y)
    return x, y, z


# ----------------------------------------------------------------------------------- perfis
def _g(v):
    return ('%.2f' % v).rstrip('0').rstrip('.')


def _dims_ok(d):
    """Todas as dimensoes presentes e numericas (o Revit devolve None se falta o parametro)."""
    return bool(d) and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in d)


def _validador():
    """secoes.por_nome do CalcMetal, ou None (IronPython/pyRevit nao importa o pacote: f-strings)."""
    try:
        import os, sys
        raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if raiz not in sys.path:
            sys.path.append(raiz)
        from calcmetal import secoes
        return secoes.por_nome
    except Exception:
        return None


def nome_perfil(perfil):
    """Nome no padrao do CalcMetal (secoes.por_nome) a partir da familia e das dimensoes (mm)."""
    fam = (perfil or {}).get('familia')
    d = (perfil or {}).get('dims') or []
    if not _dims_ok(d):
        fam = None                       # parametro ausente na familia: cai para o nome do tipo (Q-01)
    if fam == 'U' and len(d) == 3:
        return 'U %sx%sx%s' % tuple(_g(v) for v in d)
    if fam == 'Ue' and len(d) == 4:
        return 'Ue %sx%sx%sx%s' % tuple(_g(v) for v in d)
    if fam == 'L' and len(d) == 2:
        return 'L %sx%s' % tuple(_g(v) for v in d)
    if fam == 'TR' and len(d) == 3:
        return 'TR %sx%sx%s' % tuple(_g(v) for v in d)
    nome = (perfil or {}).get('nome') or 'DEFINIR'
    # catalogo Gerdau: 'W200X26.6' -> 'W 200 X 26.6'
    import re
    m = re.match(r'^\s*(W|HP)\s*(\d+)\s*[xX]\s*([\d.,]+)\s*$', nome)
    if m:
        return '%s %s X %s' % (m.group(1), m.group(2), m.group(3).replace(',', '.'))
    return nome


# ----------------------------------------------------------------------------------- nos
class _Nos(object):
    def __init__(self, tol):
        self.tol = tol
        self.pts = []

    def id(self, p):
        for i, q in enumerate(self.pts):
            if _dist(p, q) <= self.tol:
                return i
        self.pts.append(list(p))
        return len(self.pts) - 1


def _sobre(p, a, b, tol):
    """Parametro t (0..1) de p sobre o segmento a-b, ou None se p nao esta no interior."""
    ab = _sub(b, a)
    L2 = _dot(ab, ab)
    t = _dot(_sub(p, a), ab) / L2
    if t <= 0 or t >= 1:
        return None
    if _dist(p, _add(a, _mul(ab, t))) > tol:
        return None
    if min(t, 1 - t) * math.sqrt(L2) <= tol:
        return None
    return t


def _dist_segmentos(p1, p2, q1, q2):
    """Menor distancia entre os segmentos p1-p2 e q1-q2 e o ponto em p1-p2 mais proximo."""
    d1, d2, r = _sub(p2, p1), _sub(q2, q1), _sub(p1, q1)
    a, e, f = _dot(d1, d1), _dot(d2, d2), _dot(d2, r)
    c, b = _dot(d1, r), _dot(d1, d2)
    den = a * e - b * b
    s = min(1.0, max(0.0, (b * f - c * e) / den)) if den > 1e-12 else 0.0
    t = (b * s + f) / e
    if t < 0:
        t, s = 0.0, min(1.0, max(0.0, -c / a))
    elif t > 1:
        t, s = 1.0, min(1.0, max(0.0, (b - c) / a))
    cp = _add(p1, _mul(d1, s))
    cq = _add(q1, _mul(d2, t))
    return _dist(cp, cq), cp


# ----------------------------------------------------------------------------------- conversao
def _mesma_linha(a, b, tol):
    return ((_dist(a['p1'], b['p1']) <= tol and _dist(a['p2'], b['p2']) <= tol) or
            (_dist(a['p1'], b['p2']) <= tol and _dist(a['p2'], b['p1']) <= tol))


def _eh_L(p):
    perf = p.get('perfil') or {}
    return perf.get('familia') == 'L' and _dims_ok(perf.get('dims'))


def _par_cantoneiras(pecas, tol, avisos=None):
    """Agrupa cantoneiras (familia L) com a mesma linha e as mesmas dims (Q-04). Retorna lista de
    grupos (listas de pecas). Cantoneira que sobra sobreposta a outra na mesma linha gera aviso."""
    grupos, usados = [], set()
    for i, a in enumerate(pecas):
        if i in usados:
            continue
        g = [a]
        if _eh_L(a):
            da = a['perfil']['dims']
            for j in range(i + 1, len(pecas)):
                b = pecas[j]
                if j in usados or not _eh_L(b) or not _mesma_linha(a, b, tol):
                    continue
                db = b['perfil']['dims']
                if len(da) == len(db) and all(abs(x - y) <= 0.01 for x, y in zip(da, db)):
                    g.append(b); usados.add(j)
                    break
        usados.add(i)
        grupos.append(g)
    if avisos is not None:
        sobra = [g[0] for g in grupos if len(g) == 1 and _eh_L(g[0])
                 and any(q is not g[0] and _eh_L(q) and _mesma_linha(g[0], q, tol) for q in pecas)]
        if sobra:
            avisos.append('Cantoneiras sobrepostas a outra na mesma linha sem formar par (dimensoes diferentes '
                          'ou terceira peca), exportadas isoladas: pecas Revit %s - CONFERIR.'
                          % ', '.join(str(p['id']) for p in sobra))
    return grupos


def _composta(g):
    """Nome e beta da barra (peca unica ou par de cantoneiras) no padrao do CalcMetal."""
    a = g[0]
    perf = a.get('perfil') or {}
    sl = a.get('secao_local') or {}
    if len(g) == 2:
        b_ = perf['dims'][0]; t_ = perf['dims'][1]
        sa, sb = g[0].get('secao_local') or {}, g[1].get('secao_local') or {}
        # eixo em que os 2 perfis estao lado a lado: o de maior largura total
        tot = {}
        for k in ('y', 'z'):
            lo = min(sa[k][0], sb[k][0]); hi = max(sa[k][1], sb[k][1])
            tot[k] = (hi - lo, (lo + hi) / 2)
        k = 'y' if tot['y'][0] >= tot['z'][0] else 'z'
        larg, meio = tot[k]
        c = 'c' + k
        # de frente: centroide (lado do canto) mais longe do meio que o centro da peca
        def fora(s):
            centro = (s[k][0] + s[k][1]) / 2
            return abs(s[c] - meio) > abs(centro - meio)
        frente = fora(sa) and fora(sb)
        e = max(0.0, larg - 2 * b_)
        tipo = '2LF' if frente else '2L'
        nome = '%s %sx%sx%s' % (tipo, _g(b_), _g(b_), _g(t_)) + (' e%s' % _g(round(e, 1)) if e > 0.5 else '')
        return nome, (0.0 if k == 'y' else 90.0)
    nome = nome_perfil(perf)
    beta = 0.0
    if sl and perf.get('familia') in ('U', 'Ue') and perf.get('dims'):
        h = perf['dims'][0]
        ly = sl['y'][1] - sl['y'][0]; lz = sl['z'][1] - sl['z'][0]
        if abs(ly - h) < abs(lz - h):           # altura do perfil na direcao y local -> girado 90
            beta = 90.0
    return nome, beta


def converter(pecas, apoios=(), travas=(), tol=TOL, tol_apoio=TOL_APOIO, tol_trava=TOL_TRAVA,
              apoio='deslizante', aco=None, descricao='Exportado do Revit'):
    avisos = []
    nos = _Nos(tol)
    barras_brutas = []
    validar = _validador()
    sem_dims, invalidos = [], {}
    for g in _par_cantoneiras(list(pecas), tol, avisos):
        a = g[0]
        nome, beta = _composta(g)
        perf = a.get('perfil') or {}
        if perf.get('familia') and not _dims_ok(perf.get('dims')):
            sem_dims.extend(p['id'] for p in g)
        if validar is not None:
            try:
                validar(nome)
            except Exception:
                invalidos.setdefault(nome, []).extend(p['id'] for p in g)
        ni, nf = nos.id(a['p1']), nos.id(a['p2'])
        if ni == nf:
            avisos.append('Peca %s com comprimento nulo - ignorada' % a['id']); continue
        rot = a.get('tipo') == 'contraventamento'
        barras_brutas.append(dict(ni=ni, nf=nf, secao=nome, beta=beta, rotula=rot,
                                  revit=[p['id'] for p in g]))
    # partir barras nos nos intermediarios
    barras = []
    for b in barras_brutas:
        a, c = nos.pts[b['ni']], nos.pts[b['nf']]
        meio = sorted((t, k) for k, p in enumerate(nos.pts)
                      for t in [_sobre(p, a, c, tol)] if t is not None and k not in (b['ni'], b['nf']))
        seq = [b['ni']] + [k for _, k in meio] + [b['nf']]
        for i in range(len(seq) - 1):
            barras.append(dict(b, ni=seq[i], nf=seq[i + 1], parte=(i + 1, len(seq) - 1)))
    # apoios: um no por pilar, o mais proximo do eixo
    apoiados = []
    for ap in apoios:
        cx = (ap['x'][0] + ap['x'][1]) / 2; cy = (ap['y'][0] + ap['y'][1]) / 2
        cand = [(math.hypot(p[0] - cx, p[1] - cy), k) for k, p in enumerate(nos.pts)
                if ap['x'][0] - tol <= p[0] <= ap['x'][1] + tol and ap['y'][0] - tol <= p[1] <= ap['y'][1] + tol
                and abs(p[2] - ap['ztopo']) <= tol_apoio]
        if cand:
            k = min(cand)[1]
            if k not in apoiados:
                apoiados.append(k)
    if not apoiados:
        avisos.append('Nenhum apoio encontrado (pilar sob as pontas das barras): defina os apoios no CalcMetal.')
    # travamentos laterais (tercas que cruzam as barras exportadas)
    # Q-03: so trava quando o cruzamento cai a ate tol de um no; senao aviso (Lt/Lz contra a seguranca)
    travados, fora_no = set(), []
    for tr in travas:
        for b in barras:
            a, c = nos.pts[b['ni']], nos.pts[b['nf']]
            d, cp = _dist_segmentos(a, c, tr['p1'], tr['p2'])
            if d <= tol_trava:
                k = b['ni'] if _dist(cp, a) <= _dist(cp, c) else b['nf']
                if _dist(cp, nos.pts[k]) <= tol:
                    travados.add(k)
                elif tr['id'] not in fora_no:
                    fora_no.append(tr['id'])
    if fora_no:
        avisos.append('Terca/escora fora de no (cruza a barra entre nos, travamento NAO marcado): pecas Revit %s'
                      ' - crie o no no CalcMetal ou ajuste o modelo.' % ', '.join(map(str, fora_no)))
    # JSON
    nos_json = []
    for k, p in enumerate(nos.pts):
        d = {'id': k + 1, 'x': round(p[0] / 1000.0, 5), 'y': round(p[1] / 1000.0, 5), 'z': round(p[2] / 1000.0, 5)}
        if k in apoiados:
            if apoio == 'articulado' or k == apoiados[0]:
                d['apoio'] = 'articulado'
            else:
                # livre na direcao da barra MAIS HORIZONTAL que chega ao no (Q-02), eixo global dominante
                viz = [_sub(nos.pts[b['nf']], nos.pts[b['ni']]) for b in barras if k in (b['ni'], b['nf'])]
                livre = 0
                if viz:
                    dv = max(viz, key=lambda v: math.hypot(v[0], v[1]) / (_norm(v) or 1.0))
                    livre = 0 if abs(dv[0]) >= abs(dv[1]) else 1
                    h = math.hypot(dv[0], dv[1])
                    if h > 0 and min(abs(dv[0]), abs(dv[1])) / h > math.sin(math.radians(2.0)):
                        ang = math.degrees(math.asin(min(abs(dv[0]), abs(dv[1])) / h))
                        avisos.append('No %d: apoio deslizante liberado em %s, mas a barra faz %.0f graus com o '
                                      'eixo global - CONFERIR a direcao livre do apoio.' % (k + 1, 'XY'[livre], ang))
                ap6 = [1, 1, 1, 0, 0, 0]; ap6[livre] = 0
                d['apoio'] = ap6
        if k in travados:
            d['travado'] = True
        nos_json.append(d)
    barras_json = []
    for i, b in enumerate(barras):
        d = {'id': i + 1, 'ni': b['ni'] + 1, 'nf': b['nf'] + 1, 'secao': b['secao']}
        if b['beta']:
            d['beta'] = b['beta']
        if b['rotula']:
            d['lib_i'] = d['lib_f'] = 'rotula'
            # diagonal/montante: flambagem fora do plano entre os nos da propria barra. Sem isso o
            # CalcMetal segue barras alinhadas ate 25 graus (verificar.comprimentos_travados) e uma
            # diagonal rasa de ponta herdava o banzo inteiro como Lz.
            d['flambagem'] = {'Kz': 1.0, 'Kt': 1.0}
        d['revit'] = b['revit']
        barras_json.append(d)
    # conectividade: grupos sem apoio
    pai = list(range(len(nos.pts)))
    def raiz(i):
        while pai[i] != i:
            pai[i] = pai[pai[i]]; i = pai[i]
        return i
    for b in barras:
        pai[raiz(b['ni'])] = raiz(b['nf'])
    grupos = {}
    for b in barras:
        grupos.setdefault(raiz(b['ni']), set()).update(b['revit'])
    sem = [sorted(v) for r, v in grupos.items() if not any(raiz(k) == r for k in apoiados)]
    if sem:
        avisos.append('%d grupo(s) de barras sem apoio nem ligacao com o resto (ex.: pecas Revit %s) - '
                      'confira as ligacoes ou exporte separado.' % (len(sem), ', '.join(map(str, sem[0][:6]))))
    if sem_dims:
        avisos.append('Familia sem parametro de dimensao (usado o nome do tipo): pecas Revit %s - CONFERIR o perfil.'
                      % ', '.join(map(str, sem_dims)))
    for nome, ids in sorted(invalidos.items()):
        avisos.append('Perfil "%s" fora do catalogo do CalcMetal: pecas Revit %s - defina a secao no CalcMetal.'
                      % (nome, ', '.join(map(str, ids))))
    compostos = sorted(set(b['secao'] for b in barras if b['secao'].startswith('2L')))
    if compostos:
        avisos.append('Perfis compostos %s: informe "a" (espacamento das chapas/ligacoes entre as cantoneiras) '
                      'em "flambagem" - sem "a" contam como 2 barras isoladas na compressao.' % ', '.join(compostos))
    avisos.append('Cargas e acoes NAO exportadas: aplique as cargas no CalcMetal.')
    out = {'descricao': descricao, 'avisos_importacao': avisos, 'peso_proprio': 'PP',
           'nos': nos_json, 'barras': barras_json, 'cargas_barras': [], 'cargas_nodais': [],
           'acoes': {}, 'gerar_combinacoes': True}
    if aco:
        out['material_padrao'] = aco
    return out


def gravar(modelo, caminho):
    import io
    txt = json.dumps(modelo, ensure_ascii=False, indent=1)
    if not isinstance(txt, type(u'')):
        txt = txt.decode('utf-8')
    with io.open(caminho, 'w', encoding='utf-8') as f:
        f.write(txt)
