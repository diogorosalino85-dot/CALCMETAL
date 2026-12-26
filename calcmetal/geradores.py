"""Geradores parametricos de modelos (retornam o dicionario JSON do CalcMetal)."""
from __future__ import annotations
import copy
import re


def galpao(p: dict) -> dict:
    """Portico transversal de galpao (plano XZ) com cobertura em duas aguas.
    p: vao, pe_direito, altura_cumeeira, espacamento, comprimento, base ('engaste'|'articulado'),
       perfil_pilar, perfil_viga, aco, telha (kN/m2), sobrecarga (kN/m2), divisoes_viga,
       trav_pilar (m), trav_viga (m), vento {V0, categoria, S1, grupo_S3, cpi, zona} ou None
       (h do vento = pe_direito + altura_cumeeira, topo da edificacao),
       sc_area ('projecao' padrao | 'inclinada'): sobrecarga por m2 de projecao horizontal (NBR 8800
       Anexo B) -> por metro de barra inclinada vale sc * cos(theta). Telha continua por m2 inclinado."""
    v = float(p.get('vao', 10)); h = float(p.get('pe_direito', 5)); hc = float(p.get('altura_cumeeira', 0.5))
    e = float(p.get('espacamento', 5)); comp = float(p.get('comprimento', 30))
    nd = max(1, int(p.get('divisoes_viga', 2)))
    base = p.get('base', 'engaste')
    if v <= 0 or h <= 0 or e <= 0 or comp <= 0:
        raise ValueError('Galpao: vao, pe-direito, espacamento e comprimento devem ser maiores que zero')
    if hc < 0:
        raise ValueError('Galpao: a altura da cumeeira nao pode ser negativa')
    if base not in ('engaste', 'articulado'):
        raise ValueError(f'Galpao: base "{base}" invalida (use engaste ou articulado)')
    nos = [{'id': 1, 'x': 0, 'y': 0, 'z': 0, 'apoio': base}, {'id': 2, 'x': v, 'y': 0, 'z': 0, 'apoio': base}]
    # beiral esq (3) ... cumeeira ... beiral dir
    pts = []
    for i in range(2 * nd + 1):
        x = v * i / (2 * nd)
        z = h + hc * (1 - abs(x - v / 2) / (v / 2))
        pts.append((round(x, 6), round(z, 6)))
    for i, (x, z) in enumerate(pts):
        nos.append({'id': 3 + i, 'x': x, 'y': 0, 'z': z})
    ultimo = 3 + len(pts) - 1
    tp, tv = float(p.get('trav_pilar', 2.5)), float(p.get('trav_viga', 1.25))
    fp = {'Lz': tp, 'Lt': tp, 'Lb': tp}
    fv = {'Lz': tv, 'Lt': tv, 'Lb': tv}
    barras = [{'id': 1, 'ni': 1, 'nf': 3, 'secao': p.get('perfil_pilar', 'CA 250 x 85 x 25 x 3'), 'funcao': 'pilar', 'flambagem': fp},
              {'id': 2, 'ni': 2, 'nf': ultimo, 'secao': p.get('perfil_pilar', 'CA 250 x 85 x 25 x 3'), 'funcao': 'pilar', 'flambagem': fp}]
    viga = p.get('perfil_viga', 'Ue 250 x 85 x 25 x 3')
    esq, dirt = [], []
    for i in range(2 * nd):
        bid = 3 + i
        barras.append({'id': bid, 'ni': 3 + i, 'nf': 4 + i, 'secao': viga, 'funcao': 'viga', 'flambagem': dict(fv)})
        (esq if i < nd else dirt).append(bid)
    telha, sc = float(p.get('telha', 0.12)), float(p.get('sobrecarga', 0.25))
    vigas = esq + dirt
    cos_sc = _cos_sc(p, (v / 2) / ((v / 2) ** 2 + hc ** 2) ** 0.5)
    d = {'descricao': f'Galpao gerado: vao {v} m, pe-direito {h} m, porticos a cada {e} m',
         'peso_proprio': 'PP', 'material_padrao': p.get('aco', 'ZAR-250'),
         'nos': nos, 'barras': barras,
         'cargas_barras': [{'caso': 'TELHA', 'barra': vigas, 'q': [0, 0, -round(telha * e, 4)]},
                           {'caso': 'SC', 'barra': vigas, 'q': [0, 0, -round(sc * e * cos_sc, 4)]}],
         'acoes': {'PP': {'natureza': 'permanente', 'categoria': 'metalica'},
                   'TELHA': {'natureza': 'permanente', 'categoria': 'industrializados'},
                   'SC': {'natureza': 'variavel', 'categoria': 'cobertura'}},
         'gerar_combinacoes': True}
    vt = p.get('vento')
    if vt:
        d['vento'] = {'V0': float(vt.get('V0', 35)), 'S1': float(vt.get('S1', 1.0)),
                      'categoria': vt.get('categoria', 'IV'), 'classe': 'auto',
                      'grupo_S3': int(vt.get('grupo_S3', 3)), 'a': max(comp, v), 'b': min(comp, v),
                      'h': round(h + hc, 6),        # altura da edificacao = topo (cumeeira), a favor da seguranca
                      'largura_influencia': e, 'zona': vt.get('zona', 'intermediaria'),
                      'cpi': vt.get('cpi', [0.2, -0.3]),
                      'barras': {'parede_esq': [1], 'parede_dir': [2], 'telhado_esq': esq, 'telhado_dir': dirt}}
    return d


def _cos_sc(p: dict, cos_t: float) -> float:
    """Fator da sobrecarga por metro de barra: cos(theta) se 'projecao' (padrao), 1 se 'inclinada'."""
    return 1.0 if str(p.get('sc_area', 'projecao')).lower().startswith('inc') else cos_t


def _nos_travados(v, n: int) -> set:
    """Posicoes (0..n) dos nos travados do banzo inferior; os apoios (0 e n) sempre entram."""
    if v is None or v == '':
        itens = []
    elif isinstance(v, (int, float)):
        itens = [v]
    elif isinstance(v, str):
        itens = [t for t in re.split(r'[;\s]+', v.strip()) if t]
    else:
        itens = list(v)
    out = {0, n}
    for t in itens:
        try:
            f = float(str(t).replace(',', '.')) if isinstance(t, str) else float(t)
        except ValueError:
            raise ValueError(f'Travamento do banzo inferior: "{t}" nao e numero de no (use 0 a {n}, separados por espaco)')
        if f != int(f) or not 0 <= f <= n:
            raise ValueError(f'Travamento do banzo inferior: no {t} invalido (use inteiros de 0 a {n}, separados por espaco)')
        out.add(int(f))
    return out


def trelica(p: dict) -> dict:
    """Trelica plana biapoiada (plano XZ). Banzos continuos, diagonais e montantes rotulados.
    p: tipo ('Pratt'|'Howe'|'Warren'), forma ('Banzos paralelos'|'Uma agua'|'Duas aguas'), vao, altura (no lado baixo,
       se uma agua; pode ser 0 = meia-tesoura triangular), altura_alta (lado alto, uma agua),
       lado_alto ('direita'|'esquerda'), paineis (par), banzo_sup, banzo_inf, diagonal, montante, aco,
       carga_perm (kN/m no banzo sup.), sobrecarga (kN/m), succao_vento (kN/m de banzo, normal ao
       banzo superior e para fora; em banzo inclinado tem componente horizontal w.sen(theta)),
       sc_area ('projecao' padrao | 'inclinada'): sobrecarga por metro de projecao horizontal ->
       por metro de banzo inclinado vale sc * cos(theta).
       lig_banzos, lig_alma: perfis compostos (2L, 2LF, 2U, 2RED) - espacamento 'a' (m) das chapas/ligacoes
       entre os 2 perfis nos banzos e nas diagonais/montantes (0 = nao informado).
       trav_banzo_inf: nos do banzo inferior travados fora do plano, pela posicao do painel (0 = apoio
       esquerdo, paineis = apoio direito), lista ou texto separado por espaco/';'. Os apoios sao sempre
       travados. Vazio = so os apoios. Lz = Lt = Lb do banzo inferior = distancia entre nos travados
       (sob succao o banzo inferior comprime; na pratica o travamento fica a cada 2 a 4 paineis)."""
    tipo = str(p.get('tipo', 'Pratt')).capitalize()
    forma = str(p.get('forma', 'Banzos paralelos')).lower()
    if tipo not in ('Pratt', 'Howe', 'Warren'):
        raise ValueError(f'Tipo de trelica desconhecido: "{p.get("tipo")}" (use Pratt, Howe ou Warren)')
    if not any(t in forma for t in ('uma', 'duas', 'paralel')):
        raise ValueError(f'Forma de trelica desconhecida: "{p.get("forma")}" '
                         '(use Banzos paralelos, Uma agua ou Duas aguas)')
    uma_agua, duas_aguas = 'uma' in forma, 'duas' in forma
    inclinada = uma_agua or duas_aguas
    v = float(p.get('vao', 12)); h = float(p.get('altura', 1.2)); n = int(p.get('paineis', 8))
    h2 = float(p.get('altura_alta', 2.0)) if inclinada else h
    alto_dir = str(p.get('lado_alto', 'direita')).lower() != 'esquerda'
    if v <= 0 or n < 2:
        raise ValueError('Vao deve ser positivo e o numero de paineis >= 2')
    if h < 0 or h2 <= 0 or (not inclinada and h <= 0):
        raise ValueError('Alturas invalidas: a altura maxima deve ser > 0 (a altura no apoio pode ser 0)')
    if inclinada and h2 <= h:
        raise ValueError('A altura no ponto alto (cumeeira) deve ser maior que a altura no apoio')
    n += n % 2                     # numero par: ha sempre um no no meio do vao (cumeeira)
    dx = v / n

    def z_sup(i):
        if duas_aguas:             # cumeeira no meio do vao
            t = 1 - abs(i - n / 2) / (n / 2)
        elif uma_agua:
            t = i / n if alto_dir else 1 - i / n
        else:
            t = 0.0
        return h + (h2 - h) * t
    nos, coord = [], {}
    for i in range(n + 1):        # banzo inferior: ids 1..n+1
        ap = [1, 1, 1, 1, 0, 0] if i == 0 else ([0, 1, 1, 0, 0, 0] if i == n else 'livre')
        nos.append({'id': i + 1, 'x': round(i * dx, 6), 'y': 0, 'z': 0, 'apoio': ap})
        coord[i + 1] = (i * dx, 0.0)
    sup_map = {}
    for i in range(n + 1):        # banzo superior (no de altura 0 coincide com o inferior)
        z = z_sup(i)
        if z < 1e-6:
            sup_map[i] = i + 1
            continue
        nid = len(nos) + 1
        nos.append({'id': nid, 'x': round(i * dx, 6), 'y': 0, 'z': round(z, 6)})
        sup_map[i] = nid; coord[nid] = (i * dx, z)
    inf = lambda i: i + 1
    sup = lambda i: sup_map[i]
    bs, bi = p.get('banzo_sup', 'Ue 100 x 50 x 17 x 2'), p.get('banzo_inf', 'Ue 100 x 50 x 17 x 2')
    dg, mt = p.get('diagonal', 'U 75 x 40 x 2'), p.get('montante', 'U 75 x 40 x 2')
    barras, sup_ids = [], []
    a_bz, a_alma = float(p.get('lig_banzos', 0) or 0), float(p.get('lig_alma', 0) or 0)
    rot = {'lib_i': 'rotula', 'lib_f': 'rotula'}
    if a_alma > 0:
        rot['flambagem'] = {'a': a_alma}

    def comp(a, b):
        (x1, z1), (x2, z2) = coord[a], coord[b]
        return round(((x2 - x1) ** 2 + (z2 - z1) ** 2) ** 0.5, 6)

    def add(ni, nf, sec, extra=None, func='viga'):
        b = {'id': len(barras) + 1, 'ni': ni, 'nf': nf, 'secao': sec, 'funcao': func}
        b.update(extra or {})
        barras.append(b)
        return b['id']

    def trav(a, b):               # travamento fora do plano nos nos (comprimento real da barra)
        L = comp(a, b)
        return {'flambagem': {'Lz': L, 'Lt': L, 'Lb': L, **({'a': a_bz} if a_bz > 0 else {})}}
    trav_inf = _nos_travados(p.get('trav_banzo_inf'), n)

    def trav_inf_barra(i):        # Lz = Lt = Lb = trecho entre nos travados que contem o painel i
        a = max(k for k in trav_inf if k <= i)
        b = min(k for k in trav_inf if k >= i + 1)
        L = round(sum(comp(inf(k), inf(k + 1)) for k in range(a, b)), 6)
        return {'flambagem': {'Lz': L, 'Lt': L, 'Lb': L, **({'a': a_bz} if a_bz > 0 else {})}}
    for i in range(n):
        add(inf(i), inf(i + 1), bi, trav_inf_barra(i))
    for i in range(n):
        sup_ids.append(add(sup(i), sup(i + 1), bs, trav(sup(i), sup(i + 1))))
    # montantes: todos (Pratt/Howe); na Warren so nas extremidades (ou junto delas, se a ponta for triangular)
    warren_mt = {0, n} | ({1} if sup(0) == inf(0) else set()) | ({n - 1} if sup(n) == inf(n) else set())
    for i in range(n + 1):
        if sup(i) == inf(i):
            continue                 # altura nula: sem montante
        if tipo != 'Warren' or i in warren_mt:
            add(inf(i), sup(i), mt, copy.deepcopy(rot), 'diagonal')
    for i in range(n):
        if sup(i) == inf(i) or sup(i + 1) == inf(i + 1):
            continue                 # painel triangular da ponta: ja fechado pelos banzos e montante
        esquerda = i < n // 2
        if tipo == 'Pratt':          # diagonais tracionadas sob gravidade (descem para o centro)
            a, b = (sup(i), inf(i + 1)) if esquerda else (inf(i), sup(i + 1))
        elif tipo == 'Howe':
            a, b = (inf(i), sup(i + 1)) if esquerda else (sup(i), inf(i + 1))
        else:                        # Warren: alternadas
            a, b = (inf(i), sup(i + 1)) if i % 2 == 0 else (sup(i), inf(i + 1))
        add(a, b, dg, copy.deepcopy(rot), 'diagonal')
    cp, sc, w = float(p.get('carga_perm', 0.6)), float(p.get('sobrecarga', 1.25)), float(p.get('succao_vento', 0))
    cargas = [{'caso': 'CP', 'barra': sup_ids, 'q': [0, 0, -cp]}]
    grupos_sc = {}                # barras do banzo sup. agrupadas pela intensidade da SC (cos da inclinacao)
    for b in barras:
        if b['id'] in sup_ids:
            dx_b = abs(coord[b['nf']][0] - coord[b['ni']][0])
            q = round(sc * _cos_sc(p, dx_b / comp(b['ni'], b['nf'])), 4)
            grupos_sc.setdefault(q, []).append(b['id'])
    for q, ids in grupos_sc.items():
        cargas.append({'caso': 'SC', 'barra': ids, 'q': [0, 0, -q]})
    acoes = {'PP': {'natureza': 'permanente', 'categoria': 'metalica'},
             'CP': {'natureza': 'permanente', 'categoria': 'industrializados'},
             'SC': {'natureza': 'variavel', 'categoria': 'cobertura'}}
    if w:                         # succao normal a cada barra do banzo superior, apontando para fora (cima)
        grupos_v = {}
        for b in barras:
            if b['id'] in sup_ids:
                (x1, z1), (x2, z2) = coord[b['ni']], coord[b['nf']]
                L = comp(b['ni'], b['nf'])
                nx, nz = -(z2 - z1) / L, (x2 - x1) / L
                if nz < 0:
                    nx, nz = -nx, -nz
                q = (round(abs(w) * nx, 4) + 0.0, 0, round(abs(w) * nz, 4))
                grupos_v.setdefault(q, []).append(b['id'])
        for q, ids in grupos_v.items():
            cargas.append({'caso': 'V', 'barra': ids, 'q': list(q)})
        acoes['V'] = {'natureza': 'variavel', 'categoria': 'vento', 'grupo': 'vento'}
    nt = sorted(trav_inf)
    obs_trav = ('; banzo inf. travado so nos apoios' if nt == [0, n]
                else '; banzo inf. travado nos paineis ' + ' '.join(str(k) for k in nt))
    if uma_agua:
        desc = f'Trelica {tipo} uma agua: vao {v} m, altura {h} -> {h2} m (lado alto a {"direita" if alto_dir else "esquerda"}), {n} paineis'
    elif duas_aguas:
        desc = f'Trelica {tipo} duas aguas: vao {v} m, altura {h} m nos apoios, {h2} m na cumeeira, {n} paineis'
    else:
        desc = f'Trelica {tipo} banzos paralelos: vao {v} m, altura {h} m, {n} paineis'
    return {'descricao': desc + obs_trav,
            'peso_proprio': 'PP', 'material_padrao': p.get('aco', 'ZAR-250'),
            'nos': nos, 'barras': barras, 'cargas_barras': cargas, 'acoes': acoes, 'gerar_combinacoes': True}


def portico_concreto(p: dict) -> dict:
    """Portico plano de concreto armado (NBR 6118:2023).
    p: vaos (num), comprimento_vao (m), pavimentos (num), pe_direito (m),
       secao_pilar ('CONC 250x400'), secao_viga ('CONC 200x500'), concreto ('C25'),
       carga_perm (kN/m), sobrecarga (kN/m), base ('engaste'|'articulado').
    """
    n_vaos = max(1, int(p.get('vaos', 2)))
    L_vao = float(p.get('comprimento_vao', 5.0))
    n_pav = max(1, int(p.get('pavimentos', 2)))
    h_pav = float(p.get('pe_direito', 3.2))
    sec_p = str(p.get('secao_pilar', 'CONC 250x400'))
    sec_v = str(p.get('secao_viga', 'CONC 200x500'))
    conc = str(p.get('concreto', 'C25')).upper()
    base = str(p.get('base', 'engaste'))
    cp = float(p.get('carga_perm', 12.0))
    sc = float(p.get('sobrecarga', 8.0))
    if L_vao <= 0 or h_pav <= 0:
        raise ValueError('Portico de concreto: vao e pe-direito devem ser maiores que zero')

    nos = []
    id_no = {}
    nid = 1
    for j in range(n_pav + 1):
        z = round(j * h_pav, 6)
        for i in range(n_vaos + 1):
            x = round(i * L_vao, 6)
            no_d = {'id': nid, 'x': x, 'y': 0.0, 'z': z}
            if j == 0:
                no_d['apoio'] = base if base in ('engaste', 'articulado') else 'engaste'
            nos.append(no_d)
            id_no[(i, j)] = nid
            nid += 1

    barras = []
    vigas_ids = []
    bid = 1
    for j in range(n_pav):
        for i in range(n_vaos + 1):
            barras.append({
                'id': bid, 'ni': id_no[(i, j)], 'nf': id_no[(i, j + 1)],
                'secao': sec_p, 'material': conc, 'funcao': 'pilar',
            })
            bid += 1
        for i in range(n_vaos):
            barras.append({
                'id': bid, 'ni': id_no[(i, j + 1)], 'nf': id_no[(i + 1, j + 1)],
                'secao': sec_v, 'material': conc, 'funcao': 'viga',
            })
            vigas_ids.append(bid)
            bid += 1

    return {
        'descricao': f'Portico Concreto Armado: {n_vaos}x{L_vao:g} m, {n_pav} pav., {conc}',
        'peso_proprio': 'PP',
        'concreto_padrao': conc,
        'material_padrao': conc,
        'nos': nos,
        'barras': barras,
        'cargas_barras': [
            {'caso': 'CP', 'barra': vigas_ids, 'q': [0, 0, -cp]},
            {'caso': 'SC', 'barra': vigas_ids, 'q': [0, 0, -sc]},
        ],
        'acoes': {
            'PP': {'natureza': 'permanente', 'categoria': 'moldada_local'},
            'CP': {'natureza': 'permanente', 'categoria': 'geral'},
            'SC': {'natureza': 'variavel', 'categoria': 'uso_comercial'},
        },
        'analise': {'segunda_ordem': True, 'imperfeicoes': True, 'reducao_rigidez': 'auto'},
        'gerar_combinacoes': True,
    }


def estrutura_mista(p: dict) -> dict:
    """Estrutura mista: pilares de concreto armado + viga de piso mista + cobertura metalica.
    p: vao (m), pe_direito_piso (m), pe_direito_cob (m), altura_cumeeira (m),
       secao_pilar ('CONC 300x400'), perfil_viga_mista ('W 250 x 32.7'),
       hf_laje (mm), bf_laje (mm), concreto ('C30'), aco_mista ('ASTM A572 GR50'),
       perfil_cob ('Ue 200 x 75 x 20 x 2.65'), aco_cob ('ZAR-250'),
       cp_piso (kN/m), sc_piso (kN/m), cp_cob (kN/m), sc_cob (kN/m).
    """
    vao = float(p.get('vao', 8.0))
    hp = float(p.get('pe_direito_piso', 3.5))
    hcob = float(p.get('pe_direito_cob', 3.0))
    hcum = float(p.get('altura_cumeeira', 0.8))
    if vao <= 0 or hp <= 0 or hcob <= 0:
        raise ValueError('Estrutura mista: dimensoes devem ser maiores que zero')

    conc = str(p.get('concreto', 'C30')).upper()
    aco_m = str(p.get('aco_mista', 'ASTM A572 GR50'))
    aco_c = str(p.get('aco_cob', 'ZAR-250'))
    sec_p = str(p.get('secao_pilar', 'CONC 300x400'))
    perf_vm = str(p.get('perfil_viga_mista', 'W 250 x 32.7'))
    hf = float(p.get('hf_laje', 120))
    bf = float(p.get('bf_laje', 1500))
    sec_vm = f'VMISTA {perf_vm} + {hf:g}x{bf:g} {conc}'
    sec_cob = str(p.get('perfil_cob', 'Ue 200 x 75 x 20 x 2.65'))

    z1 = round(hp, 6)
    z2 = round(hp + hcob, 6)
    z3 = round(hp + hcob + hcum, 6)
    nos = [
        {'id': 1, 'x': 0.0, 'y': 0.0, 'z': 0.0, 'apoio': 'engaste'},
        {'id': 2, 'x': vao, 'y': 0.0, 'z': 0.0, 'apoio': 'engaste'},
        {'id': 3, 'x': 0.0, 'y': 0.0, 'z': z1},
        {'id': 4, 'x': vao, 'y': 0.0, 'z': z1},
        {'id': 5, 'x': 0.0, 'y': 0.0, 'z': z2},
        {'id': 6, 'x': vao / 2.0, 'y': 0.0, 'z': z3},
        {'id': 7, 'x': vao, 'y': 0.0, 'z': z2},
    ]
    barras = [
        {'id': 1, 'ni': 1, 'nf': 3, 'secao': sec_p, 'material': conc, 'funcao': 'pilar'},
        {'id': 2, 'ni': 2, 'nf': 4, 'secao': sec_p, 'material': conc, 'funcao': 'pilar'},
        {'id': 3, 'ni': 3, 'nf': 4, 'secao': sec_vm, 'material': aco_m, 'funcao': 'viga_piso',
         'lib_i': 'rotula', 'lib_f': 'rotula'},
        {'id': 4, 'ni': 3, 'nf': 5, 'secao': sec_p, 'material': conc, 'funcao': 'pilar'},
        {'id': 5, 'ni': 4, 'nf': 7, 'secao': sec_p, 'material': conc, 'funcao': 'pilar'},
        {'id': 6, 'ni': 5, 'nf': 6, 'secao': sec_cob, 'material': aco_c, 'funcao': 'viga_cobertura',
         'flambagem': {'Lz': 1.5, 'Lt': 1.5, 'Lb': 1.5}},
        {'id': 7, 'ni': 6, 'nf': 7, 'secao': sec_cob, 'material': aco_c, 'funcao': 'viga_cobertura',
         'flambagem': {'Lz': 1.5, 'Lt': 1.5, 'Lb': 1.5}},
    ]
    cp_piso = float(p.get('cp_piso', 8.0))
    sc_piso = float(p.get('sc_piso', 12.0))
    cp_cob = float(p.get('cp_cob', 0.8))
    sc_cob = float(p.get('sc_cob', 1.25))

    return {
        'descricao': f'Estrutura Mista: vao {vao:g} m ({conc} + {perf_vm} + {sec_cob})',
        'peso_proprio': 'PP',
        'concreto_padrao': conc,
        'material_padrao': aco_c,
        'nos': nos,
        'barras': barras,
        'cargas_barras': [
            {'caso': 'CP', 'barra': [3], 'q': [0, 0, -cp_piso]},
            {'caso': 'SC_PISO', 'barra': [3], 'q': [0, 0, -sc_piso]},
            {'caso': 'CP', 'barra': [6, 7], 'q': [0, 0, -cp_cob]},
            {'caso': 'SC_COB', 'barra': [6, 7], 'q': [0, 0, -sc_cob]},
        ],
        'acoes': {
            'PP': {'natureza': 'permanente', 'categoria': 'moldada_local'},
            'CP': {'natureza': 'permanente', 'categoria': 'geral'},
            'SC_PISO': {'natureza': 'variavel', 'categoria': 'uso_comercial'},
            'SC_COB': {'natureza': 'variavel', 'categoria': 'cobertura'},
        },
        'gerar_combinacoes': True,
    }
