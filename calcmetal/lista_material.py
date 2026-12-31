"""
Lista de material: pecas com marca, comprimento de corte, angulo de corte das pontas, plano de corte em barras
comerciais, sobras aproveitaveis e (opcional) solda das ligacoes.

Pecas de fabricacao: trechos colineares do mesmo perfil e aco que formam o banzo continuo num no viram uma
peca so (unir_banzos); acima da barra comercial a peca leva emenda. Em pisos e grelhas, a viga continua que
cruza a outra tambem e uma peca so, e a rotula do modelo separa as pecas (detalhamento.topologia).
Marcas: pecas iguais (mesmo papel, perfil, aco, comprimento arredondado a agrupar_mm e angulos de corte das
pontas arredondados a 1 grau) recebem a mesma marca. Prefixo pelo papel da barra no modelo
(detalhamento.papel_barras): B banzo, D diagonal, M montante, P pilar. Pecas espelhadas recebem a mesma marca.
Angulo de corte: em relacao ao eixo da peca (90 = reto); a ponta soldada sobre o banzo e cortada paralela a ele.
Comprimento de corte: entre nos (encaixe 'eixo'), ate a face do banzo ('topo', com folga) ou ate a face oposta
('sobreposta'), pela meia altura do banzo ao longo da peca, (h0/2)/sen theta, em cada ponta soldada.

Plano de corte (por perfil e aco), barras comerciais de comprimento Lc: cada peca consome L + serra.
Pecas maiores que Lc sao emendadas: floor(L / Lc) barras inteiras e o resto entra no plano como peca.
Roda "maior primeiro" em duas versoes (first-fit e best-fit decreasing) e fica com a de menos barras
(empate: a de maior sobra, mais aproveitavel). Limite inferior (_limite_inferior): area total e pecas
maiores que meia barra; quando o plano atinge o limite, e otimo. Sobras >= sobra_min_mm sao listadas como aproveitaveis.
A perda percentual adicional incide no peso de compra.
"""
from __future__ import annotations
import math


def _comprimento(m, b):
    a, c = m.nos[b.ni], m.nos[b.nf]
    return math.dist((a.x, a.y, a.z), (c.x, c.y, c.z))


def _kg_m(s):
    return s.massa if s.massa else s.A * 7850.0


def _empacotar(itens, Lc, corte, best_fit):
    """itens: [(rotulo, L)] ja ordenados do maior para o menor. Devolve lista de barras [{'pecas', 'sobra'}]."""
    barras = []
    for rot, L in itens:
        cabe = [i for i, b in enumerate(barras) if b['sobra'] + 1e-9 >= L + corte]
        if cabe:
            i = min(cabe, key=lambda k: barras[k]['sobra']) if best_fit else cabe[0]
        else:
            barras.append({'pecas': [], 'sobra': Lc})
            i = len(barras) - 1
        barras[i]['pecas'].append((rot, L))
        barras[i]['sobra'] -= L + corte
    for b in barras:
        b['sobra'] = max(0.0, b['sobra'])
    return barras


def _limite_inferior(Ls, Lc, corte):
    """Minimo de barras comerciais que qualquer plano precisa: max(area total; pecas maiores que meia barra
    (nunca duas na mesma barra) + barras para as pecas que nao cabem na sobra de nenhuma delas)."""
    if not Ls:
        return 0
    area = math.ceil(sum(L + corte for L in Ls) / Lc - 1e-9)
    grandes = [L for L in Ls if 2 * (L + corte) > Lc + 1e-9]
    folga = max((Lc - L - corte for L in grandes), default=0.0)
    resto = [L for L in Ls if L not in grandes and L + corte > folga + 1e-9]
    return max(area, len(grandes) + math.ceil(sum(L + corte for L in resto) / Lc - 1e-9))


def pecas_fisicas(m, unir_banzos=True):
    """Pecas de fabricacao. Com unir_banzos, barras colineares do mesmo perfil e aco que formam o banzo
    continuo num no (detalhamento.topologia) viram uma peca so. Devolve [{'barras': [ids em ordem], 'L' (m),
    'corte': [graus na ponta 1, graus na ponta 2], 'secao', 'material', 'papel'}]."""
    from .detalhamento import angulos_corte, papel_barras, topologia, recuos
    from .dimensionamento.comum import CONCRETO_TIPOS
    ang, papel, rec = angulos_corte(m), papel_barras(m), recuos(m)
    barras_met = {bid: b for bid, b in m.barras.items() if m.secoes[b.secao].tipo not in CONCRETO_TIPOS}
    pai = {bid: bid for bid in barras_met}

    def raiz(x):
        while pai[x] != x:
            pai[x] = pai[pai[x]]
            x = pai[x]
        return x
    if unir_banzos:
        for t in topologia(m)[1].values():
            par = t['par']
            unir = [par] if par and not t['cortado'] and par[0].secao == par[1].secao and par[0].material == par[1].material else []
            for a, b in unir + t['passantes']:
                pai[raiz(a.id)] = raiz(b.id)
    grupos = {}
    for bid in barras_met:
        grupos.setdefault(raiz(bid), []).append(barras_met[bid])
    out = []
    for bs in grupos.values():
        cont = {}
        for b in bs:
            cont[b.ni] = cont.get(b.ni, 0) + 1
            cont[b.nf] = cont.get(b.nf, 0) + 1
        pontas = sorted(n for n, k in cont.items() if k == 1)
        ordem, cortes, recuo = [b.id for b in bs], [90.0, 90.0], [0.0, 0.0]
        if len(pontas) == 2:                          # percorre a cadeia de uma ponta a outra
            ordem, no, livres = [], pontas[0], {b.id: b for b in bs}
            while livres:
                b = next((x for x in livres.values() if no in (x.ni, x.nf)), None)
                if b is None:
                    break
                ordem.append(b.id)
                del livres[b.id]
                no = b.nf if b.ni == no else b.ni
            ordem += list(livres)
            b1, b2 = m.barras[ordem[0]], m.barras[ordem[-1]]
            k1, k2 = (0 if b1.ni == pontas[0] else 1), (0 if b2.ni == no else 1)
            cortes = [ang[b1.id][k1], ang[b2.id][k2]]
            recuo = [rec[b1.id][k1], rec[b2.id][k2]]
        elif len(bs) == 1:
            recuo = list(rec[bs[0].id])
        papeis = {papel[b.id] for b in bs}
        out.append({'barras': ordem, 'L': sum(_comprimento(m, b) for b in bs), 'corte': cortes, 'recuo_mm': recuo,
                    'secao': bs[0].secao, 'material': bs[0].material,
                    'papel': 'P' if 'P' in papeis else ('B' if 'B' in papeis else papel[bs[0].id])})
    return out


def _marcas(pecas, agrupar_mm):
    grupos = {}
    for p in pecas:
        p['L'] = round(p['L'] * 1000 / agrupar_mm) * agrupar_mm / 1000
        a = tuple(sorted(round(x) for x in p['corte']))
        grupos.setdefault((p['papel'], p['secao'], p['material'], p['L'], a), []).append(p)
    marcas, cont = [], {}
    for (pp, sec, mat, L, a), ps in sorted(grupos.items(),
                                           key=lambda kv: ('BPMD'.index(kv[0][0]), kv[0][1], -kv[0][3], kv[0][4])):
        cont[pp] = cont.get(pp, 0) + 1
        nome = f'{pp}{cont[pp]}'
        for p in ps:
            p['marca'] = nome
        marcas.append({'marca': nome, 'papel': pp, 'perfil': sec, 'material': mat, 'L': L, 'corte_graus': list(a),
                       'qtd': len(ps), 'barras': sorted(i for p in ps for i in p['barras']),
                       'L_eixo': round(ps[0].get('L_eixo', ps[0]['L']), 4), 'recuo_mm': [round(r, 1) for r in ps[0]['recuo_mm']],
                       'pecas_modelo': [p['barras'] for p in ps]})
    return marcas


def lista(m, comprimento_barra=6.0, corte_mm=3.0, perda_pct=0.0, agrupar_mm=1.0, sobra_min_mm=300.0, solda=None,
          unir_banzos=True, encaixe='eixo', folga_mm=0.0):
    """Retorna {'perfis': [...], 'pecas': [...], 'marcas': [...], 'total_kg', 'total_compra_kg', ...} (kg, m).
    solda: resultado de detalhamento.ligacoes_soldadas (opcional) para incluir a solda na lista.
    unir_banzos: trechos colineares do banzo (mesmo perfil) formam uma peca so.
    encaixe (pontas soldadas sobre um banzo; r = (h0/2)/sen theta, ver detalhamento.recuos):
      'eixo'       comprimento entre nos (eixos);
      'topo'       a peca para na face do banzo: L - r - folga_mm em cada ponta soldada;
      'sobreposta' a peca passa sobre o banzo ate a face oposta: L + r em cada ponta soldada."""
    Lc = float(comprimento_barra)
    corte = float(corte_mm) / 1000
    sobra_min = float(sobra_min_mm) / 1000
    fis = pecas_fisicas(m, unir_banzos)
    if encaixe not in ('eixo', 'topo', 'sobreposta'):
        raise ValueError("encaixe: 'eixo' | 'topo' | 'sobreposta'")
    for p in fis:
        p['L_eixo'] = p['L']
        if encaixe != 'eixo':
            sold = [r for r in p['recuo_mm'] if r > 0]
            dL = (-sum(sold) - len(sold) * float(folga_mm)) if encaixe == 'topo' else sum(sold)
            p['L'] = max(p['L'] + dL / 1000, 0.001)
    marcas = _marcas(fis, agrupar_mm)
    kg_marca = {}
    grupos = {}
    for p in fis:
        grupos.setdefault((p['secao'], p['material']), []).append(p)
    perfis, todas = [], []
    for (sec, mat), ps in sorted(grupos.items()):
        s = m.secoes[sec]
        kgm = _kg_m(s)
        pecas = {}
        for p in ps:
            pecas.setdefault(p['L'], []).append(p)
        itens, inteiras, emendas = [], [], 0
        for p in ps:
            L, mk = p['L'], p['marca']
            if L > Lc + 1e-9:
                emendas += 1
                q = int(L // Lc)
                resto = L - q * Lc
                inteiras += [(f'{mk} (inteira)', Lc)] * q
                if resto > corte:
                    itens.append((f'{mk} (resto)', resto))
            else:
                itens.append((mk, L))
        itens.sort(key=lambda x: (-x[1], x[0]))
        planos = [_empacotar(itens, Lc, corte, bf) for bf in (False, True)]
        plano = min(planos, key=lambda p: (len(p), -max((b['sobra'] for b in p), default=0.0)))
        n_com = len(plano) + len(inteiras)
        limite = _limite_inferior([L for _, L in itens], Lc, corte) + len(inteiras)
        Ltot = sum(p['L'] for p in ps)
        kg = Ltot * kgm
        compra = n_com * Lc * kgm * (1 + perda_pct / 100)
        lst = [{'L': L, 'qtd': len(pp), 'barras': sorted(i for p in pp for i in p['barras']), 'kg': L * kgm * len(pp),
                'emenda': L > Lc + 1e-9} for L, pp in sorted(pecas.items(), key=lambda kv: -kv[0])]
        sobras = sorted((b['sobra'] for b in plano if b['sobra'] >= sobra_min), reverse=True)
        # plano agrupado: barras comerciais com o mesmo padrao de corte
        padroes = {}
        for b in plano:
            chave = tuple(sorted(b['pecas'], key=lambda x: (-x[1], x[0])))
            p = padroes.setdefault(chave, {'pecas': [{'marca': r, 'L': L} for r, L in chave], 'sobra': b['sobra'], 'n': 0})
            p['n'] += 1
        for r_, L in inteiras:
            p = padroes.setdefault(((r_, L),), {'pecas': [{'marca': r_, 'L': L}], 'sobra': 0.0, 'n': 0})
            p['n'] += 1
        perfis.append({'perfil': sec, 'material': mat, 'kg_m': kgm, 'n_pecas': len(ps), 'comprimento': Ltot,
                       'kg': kg, 'barras_comerciais': n_com, 'limite_inferior': limite, 'otimo': n_com == limite,
                       'kg_compra': compra, 'aproveitamento': (Ltot / (n_com * Lc)) if n_com else 1.0,
                       'emendas': emendas, 'pecas': lst, 'plano': sorted(padroes.values(), key=lambda p: -p['n']),
                       'sobras_aproveitaveis': sobras})
        for mk in marcas:
            if mk['perfil'] == sec and mk['material'] == mat:
                kg_marca[mk['marca']] = mk['L'] * kgm
        for p in lst:
            todas.append({'perfil': sec, 'material': mat, **p})
    for mk in marcas:
        mk['kg_un'] = kg_marca.get(mk['marca'], 0.0)
        mk['kg'] = mk['kg_un'] * mk['qtd']
        mk['emenda'] = mk['L'] > Lc + 1e-9
    tot = sum(p['kg'] for p in perfis)
    r = {'perfis': perfis, 'pecas': todas, 'marcas': marcas, 'total_kg': tot,
         'total_compra_kg': sum(p['kg_compra'] for p in perfis), 'comprimento_barra': Lc,
         'corte_mm': corte_mm, 'perda_pct': perda_pct, 'sobra_min_mm': sobra_min_mm, 'encaixe': encaixe,
         'folga_mm': folga_mm}
    from .dimensionamento.comum import CONCRETO_TIPOS
    conc_barras = [b for b in m.barras.values() if m.secoes[b.secao].tipo in CONCRETO_TIPOS]
    if conc_barras:
        vol_conc = sum(_comprimento(m, b) * m.secoes[b.secao].A for b in conc_barras)
        r['resumo_concreto'] = {
            'n_barras': len(conc_barras),
            'volume_m3': vol_conc,
            'peso_kg': sum(_comprimento(m, b) * (m.secoes[b.secao].massa or m.secoes[b.secao].A * 2500.0) for b in conc_barras),
        }
    r['chapas'] = chapas_lista(solda) + chapas_apoios(solda)
    r['fixadores'] = fixadores(solda)
    r['n_sem_detalhe'] = sum(x['n'] for x in (solda or {}).get('apoios_det') or [] if not x['ok'])
    r['total_chapas_kg'] = sum(c['kg'] for c in r['chapas'])
    r['conjuntos'], r['avulsas'] = conjuntos(m, fis, marcas, solda)
    r['total_solda_kg'] = solda['resumo']['metal_depositado_kg'] if solda else 0.0
    r['total_geral_kg'] = tot + r['total_chapas_kg'] + r['total_solda_kg']
    r['total_compra_geral_kg'] = r['total_compra_kg'] + r['total_chapas_kg']      # chapa pelo peso da peça cortada
    if solda:
        s = solda['resumo']
        r['solda'] = {'eletrodo': solda['eletrodo'], 'total_m': s['solda_m'],
                      'por_perna_m': {float(k): v for k, v in s['solda_m_por_perna'].items()},
                      'metal_depositado_kg': s['metal_depositado_kg'], 'n_ligacoes': s['n_ligacoes'],
                      'n_tipos': s['n_tipos'], 'n_problemas': s['n_problemas'],
                      'tipos': [{k: t[k] for k in ('tipo', 'perfil', 'banzo', 'w', 'l', 'cordoes', 'n')} for t in solda['tipos']]}
    return r


def _planos_conjuntos(m, papel):
    """Agrupa as barras (menos pilares 'P') em conjuntos planos conexos: candidatos a plano vem de pares de
    barras nao colineares em cada no; cada barra fica no plano com mais barras; dentro do plano, componentes
    conexas com >= 3 barras sao conjuntos (trelicas). Devolve (lista de (normal, [ids]), ids avulsos)."""
    import numpy as np
    from .detalhamento import topologia
    P, nos = topologia(m)
    cand = []                                             # [(n, off)]
    for nid, t in nos.items():
        bs = [b for b in t['bs'] if papel[b.id] != 'P']
        for i in range(len(bs)):
            for j in range(i + 1, len(bs)):
                c = np.cross(t['d'][bs[i].id], t['d'][bs[j].id])
                k = float(np.linalg.norm(c))
                if k < math.sin(math.radians(5)):
                    continue
                n = c / k
                if n[np.argmax(np.abs(n))] < 0:
                    n = -n
                off = float(n @ P[nid])
                if not any(float(n @ n2) > math.cos(math.radians(1)) and abs(off - o2) < 1e-3 for n2, o2 in cand):
                    cand.append((n, off))
    no_plano = lambda n, off, b: abs(float(n @ P[b.ni]) - off) < 1e-3 and abs(float(n @ P[b.nf]) - off) < 1e-3
    livres = {b.id for b in m.barras.values() if b.id in papel and papel[b.id] != 'P'}
    grupos = []
    for n, off in sorted(cand, key=lambda c: -sum(1 for b in m.barras.values() if no_plano(c[0], c[1], b))):
        ids = [bid for bid in sorted(livres) if no_plano(n, off, m.barras[bid])]
        if len(ids) < 3:
            continue
        # componentes conexas pelos nos
        resto, comps = set(ids), []
        while resto:
            pilha, comp = [resto.pop()], set()
            while pilha:
                x = pilha.pop()
                comp.add(x)
                bx = m.barras[x]
                viz = [y for y in resto if {m.barras[y].ni, m.barras[y].nf} & {bx.ni, bx.nf}]
                for y in viz:
                    resto.discard(y)
                    pilha.append(y)
            comps.append(comp)
        for comp in comps:
            # piso ou grelha no plano horizontal, sem diagonais: montado no local, nao e conjunto de fabricacao
            nn = {x for y in comp for x in (m.barras[y].ni, m.barras[y].nf)}
            if abs(float(n[2])) > 0.999 and any(nos[x]['viga'] for x in nn) and not any(
                    0.17 < abs(float(nos[x]['d'][p.id] @ nos[x]['d'][q.id])) < 0.985
                    for x in nn for p in nos[x]['bs'] for q in nos[x]['bs'] if p.id in comp and q.id in comp):
                continue
            if len(comp) >= 3:
                grupos.append((n, sorted(comp)))
                livres -= comp
    return grupos, P


def conjuntos(m, fis, marcas, solda=None):
    """Conjuntos de fabricacao/montagem (trelicas): pecas, solda e chapas de cada um; conjuntos iguais
    (mesmas marcas e mesmas chapas) recebem o mesmo nome T1, T2... Devolve (conjuntos, pecas avulsas)."""
    import numpy as np
    from .detalhamento import papel_barras
    papel = papel_barras(m)
    grupos, P = _planos_conjuntos(m, papel)
    kg_marca = {k['marca']: k['kg_un'] for k in marcas}
    peca_de = {}
    for p in fis:
        for bid in p['barras']:
            peca_de[bid] = p
    lig_por_barra, chapa_por_no = {}, {}
    if solda:
        for g in solda.get('ligacoes', []):
            if g.get('L_total'):
                lig_por_barra.setdefault(g['barra'], []).append(g)
        for c in solda.get('chapas', []):
            chapa_por_no[c['no']] = c
    usadas, inst = set(), []
    for n, ids in grupos:
        pecas = []
        for bid in ids:
            p = peca_de[bid]
            if id(p) not in usadas:
                usadas.add(id(p))
                pecas.append(p)
        nos = sorted({x for bid in ids for x in (m.barras[bid].ni, m.barras[bid].nf)})
        chapas = [chapa_por_no[x] for x in nos if x in chapa_por_no]
        ligs = [g for bid in ids for g in lig_por_barra.get(bid, [])]
        # dimensoes no plano: e1 = direcao da maior peca (de ponta a ponta da cadeia de barras)
        pl = max(pecas, key=lambda p: p['L'])
        b1, b2 = m.barras[pl['barras'][0]], m.barras[pl['barras'][-1]]
        ext = [P[x] for x in (b1.ni, b1.nf, b2.ni, b2.nf)]
        e1 = max(((a, b) for a in ext for b in ext), key=lambda ab: float(np.linalg.norm(ab[1] - ab[0])))
        e1 = (e1[1] - e1[0]) / np.linalg.norm(e1[1] - e1[0])
        e2 = np.cross(n, e1)
        xs = [float(P[x] @ e1) for x in nos]
        ys = [float(P[x] @ e2) for x in nos]
        cont = {}
        for p in pecas:
            cont[p['marca']] = cont.get(p['marca'], 0) + 1
        assin = (tuple(sorted(cont.items())), tuple(sorted((round(c['t'], 2), round(c['dims_mm'][0] / 5), round(c['dims_mm'][1] / 5))
                                                       for c in chapas)))
        kg_p = sum(kg_marca.get(p['marca'], 0.0) for p in pecas)
        kg_c = sum(c['kg'] for c in chapas)
        kg_s = sum(0.5 * g['w'] ** 2 * g['L_total'] * 7.85e-6 for g in ligs)
        inst.append({'assin': assin, 'barras': ids, 'pecas': cont, 'kg_perfis': kg_p, 'kg_chapas': kg_c, 'kg_solda': kg_s,
                     'solda_m': sum(g['L_total'] for g in ligs) / 1000, 'n_chapas': len(chapas),
                     'dims_mm': [(max(xs) - min(xs)) * 1000, (max(ys) - min(ys)) * 1000]})
    tipos = {}
    for it in inst:
        tipos.setdefault(it['assin'], []).append(it)
    out = []
    for k, (assin, its) in enumerate(sorted(tipos.items(), key=lambda kv: (-len(kv[1]), -kv[1][0]['kg_perfis'])), 1):
        i0 = its[0]
        kg = i0['kg_perfis'] + i0['kg_chapas'] + i0['kg_solda']
        out.append({'conjunto': f'T{k}', 'qtd': len(its), 'kg_un': kg, 'kg': kg * len(its), 'kg_perfis': i0['kg_perfis'],
                    'kg_chapas': i0['kg_chapas'], 'kg_solda': i0['kg_solda'], 'solda_m': i0['solda_m'],
                    'n_chapas': i0['n_chapas'], 'dims_mm': i0['dims_mm'],
                    'pecas': [{'marca': mk, 'qtd': q} for mk, q in sorted(i0['pecas'].items(), key=lambda x: ('BPMD'.index(x[0][0]) if x[0][0] in 'BPMD' else 9, x[0]))],
                    'instancias': [it['barras'] for it in its]})
    avulsas = {}
    for p in fis:
        if id(p) not in usadas:
            avulsas[p['marca']] = avulsas.get(p['marca'], 0) + 1
    return out, [{'marca': mk, 'qtd': q} for mk, q in sorted(avulsas.items())]


def chapas_lista(solda):
    """Chapas de ligacao (gussets escolhidos pelo usuario) agrupadas por espessura e envolvente (5 mm)."""
    grupos = {}
    for c in (solda or {}).get('chapas', []):
        k = (round(c['t'], 2), round(c['dims_mm'][0] / 5) * 5, round(c['dims_mm'][1] / 5) * 5)
        grupos.setdefault(k, []).append(c)
    out = []
    for i, (k, cs) in enumerate(sorted(grupos.items()), 1):
        kg_un = max(c['kg'] for c in cs)
        out.append({'marca': f'G{i}', 't': k[0], 'dims_mm': [k[1], k[2]], 'qtd': len(cs), 'kg_un': kg_un,
                    'kg': kg_un * len(cs), 'area_mm2': max(c['area_mm2'] for c in cs), 'nos': sorted(c['no'] for c in cs)})
    return out


def chapas_apoios(solda):
    """Chapas de Apoios e emendas (base, topo e borda): so os detalhes que atendem."""
    return [{'marca': x['marca'], 't': x['dims'][2], 'dims_mm': list(x['dims'][:2]), 'qtd': x['n'], 'kg_un': x['kg_un'], 'kg': x['kg'],
             'area_mm2': x['dims'][0] * x['dims'][1], 'nos': x['nos'], 'local': x['local']}
            for x in (solda or {}).get('apoios_det') or [] if x['ok']]


def fixadores(solda):
    """Chumbadores dos detalhes que atendem, somados por tipo."""
    g = {}
    for x in (solda or {}).get('apoios_det') or []:
        if not x['ok'] or x['tipo'] not in ('base', 'borda'):
            continue
        u = x['usado']
        nome, n = ((f'Chumbador M{u["d"]} da placa de base', 4) if x['tipo'] == 'base' else
                   (f'Chumbador M{u["d"]}, hef {u["hef"]:g} mm, fu {u["fu"]:g} MPa', u['n']))
        it = g.setdefault(nome, {'item': nome, 'qtd': 0, 'marcas': []})
        it['qtd'] += n * x['n']
        it['marcas'].append(x['marca'])
    return list(g.values())


ENCAIXE_TXT = {'eixo': 'comprimento entre nos', 'topo': 'ate a face do banzo', 'sobreposta': 'ate a face oposta do banzo'}


def texto(r):
    L = [f'LISTA DE MATERIAL (barras comerciais de {r["comprimento_barra"]:g} m, corte {r["corte_mm"]:g} mm, '
         f'perda adicional {r["perda_pct"]:g}%)',
         '  perfil                       material        pecas  compr. (m)   kg/m   peso (kg)  barras  compra (kg)  aprov.']
    for p in r['perfis']:
        L.append(f'  {p["perfil"][:28]:28s} {p["material"][:14]:14s} {p["n_pecas"]:5d} {p["comprimento"]:11.2f} '
                 f'{p["kg_m"]:6.2f} {p["kg"]:11.2f} {p["barras_comerciais"]:6d} {p["kg_compra"]:11.2f}  '
                 f'{p["aproveitamento"] * 100:5.1f}%' + (f'  ({p["emendas"]} peca(s) com emenda)' if p['emendas'] else '')
                 + ('' if p.get('otimo', True) else f'  [limite inferior {p["limite_inferior"]}]'))
    rot = '' if r.get('encaixe', 'eixo') == 'eixo' else ' (peso de corte; o relatorio usa o comprimento entre nos)'
    L.append(f'  TOTAL: {r["total_kg"]:.1f} kg na estrutura{rot}, {r["total_compra_kg"]:.1f} kg de compra')
    if r.get('marcas'):
        enc = r.get('encaixe', 'eixo')
        L.append(f'  Pecas por marca (comprimento {ENCAIXE_TXT[enc]}'
                 + (f', folga {r["folga_mm"]:g} mm por ponta' if enc == 'topo' and r.get('folga_mm') else '')
                 + '; corte em graus com o eixo, 90 = reto):')
        for k in r['marcas']:
            ids = ', '.join(map(str, k['barras'][:15])) + ('...' if len(k['barras']) > 15 else '')
            L.append(f'    {k["marca"]:5s} {k["perfil"][:26]:26s} {k["qtd"]:4d} x {k["L"] * 1000:8.0f} mm  '
                     + (f'(eixo {k["L_eixo"] * 1000:.0f})  ' if enc != 'eixo' else '')
                     + f'corte {k["corte_graus"][0]:3d}/{k["corte_graus"][1]:3d}  {k["kg"]:8.2f} kg'
                     + (' EMENDA' if k['emenda'] else '') + f'   barras {ids}')
    L.append('  Plano de corte:')
    for p in r['perfis']:
        L.append(f'    {p["perfil"]} ({p["material"]}): {p["barras_comerciais"]} barra(s)'
                 + (' - otimo' if p.get('otimo') else f' - limite inferior {p.get("limite_inferior")}'))
        for pl in p.get('plano', []):
            cortes = ' + '.join(f'{c["marca"]} {c["L"] * 1000:.0f}' for c in pl['pecas'])
            L.append(f'      {pl["n"]:3d} x [{cortes}]  sobra {pl["sobra"] * 1000:.0f} mm')
        if p.get('sobras_aproveitaveis'):
            L.append('      sobras aproveitaveis (mm): ' + ', '.join(f'{x * 1000:.0f}' for x in p['sobras_aproveitaveis']))
    if r.get('chapas'):
        L.append('  Chapas (G = gusset, envolvente arredondada a 5 mm; PB = base; PT = topo; PF = borda):')
        for c in r['chapas']:
            L.append(f'    {c["marca"]:5s} chapa {c["t"]:g} mm  {c["dims_mm"][0]:.0f} x {c["dims_mm"][1]:.0f} mm  {c["qtd"]:3d} x '
                     f'{c["kg_un"]:.2f} kg = {c["kg"]:.2f} kg   nos {", ".join(map(str, c["nos"]))}')
    for f in r.get('fixadores') or []:
        L.append(f'    {f["qtd"]:5d} x {f["item"]} ({", ".join(f["marcas"])})')
    if r.get('n_sem_detalhe'):
        L.append(f'  FALTA: {r["n_sem_detalhe"]} apoio(s) ou emenda(s) sem detalhe que atenda; chapas e chumbadores deles nao estao na lista.')
    if r.get('conjuntos'):
        L.append('  Conjuntos (trelicas iguais = mesmo nome; peso de icamento inclui chapas e solda):')
        for c in r['conjuntos']:
            L.append(f'    {c["conjunto"]:4s} {c["qtd"]:3d} x {c["kg_un"]:8.1f} kg  ({c["dims_mm"][0]:.0f} x {c["dims_mm"][1]:.0f} mm)  '
                     + ', '.join(f'{x["qtd"]} {x["marca"]}' for x in c['pecas'])
                     + (f' + {c["n_chapas"]} chapa(s)' if c['n_chapas'] else '') + (f', solda {c["solda_m"]:.2f} m' if c['solda_m'] else ''))
        if r.get('avulsas'):
            L.append('    pecas avulsas: ' + ', '.join(f'{x["qtd"]} {x["marca"]}' for x in r['avulsas']))
    if r.get('total_chapas_kg') or r.get('total_solda_kg'):
        L.append(f'  PESO TOTAL: perfis {r["total_kg"]:.1f} + chapas {r["total_chapas_kg"]:.1f} + solda {r["total_solda_kg"]:.2f} '
                 f'= {r["total_geral_kg"]:.1f} kg')
    if r.get('total_chapas_kg'):
        L.append(f'  COMPRA: perfis {r["total_compra_kg"]:.1f} + chapas {r["total_chapas_kg"]:.1f} = {r["total_compra_geral_kg"]:.1f} kg '
                 '(chapas pelo peso cortado, sem perda)')
    if r.get('solda'):
        s = r['solda']
        L.append(f'  Solda ({s["eletrodo"]}): {s["total_m"]:.2f} m de filete ('
                 + ', '.join(f'perna {w:g} mm: {v:.2f} m' for w, v in sorted(s['por_perna_m'].items()))
                 + f'); metal depositado ~ {s["metal_depositado_kg"]:.2f} kg; {s["n_ligacoes"]} ligacoes em {s["n_tipos"]} tipos')
    return L


def csv_linhas(r):
    linhas = [['marca', 'perfil', 'material', 'quantidade', 'comprimento_mm', 'comprimento_eixo_mm', 'corte_1_graus',
               'corte_2_graus', 'kg_unit', 'kg', 'emenda', 'barras']]
    for k in r.get('marcas', []):
        linhas.append([k['marca'], k['perfil'], k['material'], k['qtd'], round(k['L'] * 1000),
                       round(k.get('L_eixo', k['L']) * 1000), k['corte_graus'][0],
                       k['corte_graus'][1], round(k['kg_un'], 2), round(k['kg'], 2), 'sim' if k['emenda'] else '',
                       ' '.join(map(str, k['barras']))])
    for c in r.get('chapas') or []:
        a, b = c['dims_mm']
        linhas.append([c['marca'], f'Chapa {c["t"]:g} x {b:g}', '', c['qtd'], round(a), round(a), '', '', round(c['kg_un'], 2), round(c['kg'], 2), '',
                       'nos ' + ' '.join(map(str, c['nos']))])
    for f in r.get('fixadores') or []:
        linhas.append(['', f['item'], '', f['qtd'], '', '', '', '', '', '', '', ' '.join(f['marcas'])])
    return linhas


def csv_plano(r):
    linhas = [['perfil', 'material', 'quantidade_barras', 'cortes (marca comprimento_mm)', 'sobra_mm']]
    for p in r['perfis']:
        for pl in p.get('plano', []):
            linhas.append([p['perfil'], p['material'], pl['n'],
                           ' + '.join(f'{c["marca"]} {c["L"] * 1000:.0f}' for c in pl['pecas']), round(pl['sobra'] * 1000)])
    return linhas
