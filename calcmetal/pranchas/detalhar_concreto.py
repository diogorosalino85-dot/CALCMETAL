"""Pranchas executivas de armacao em concreto armado (vigas e pilares) - NBR 6118."""
from __future__ import annotations
import math

from ..dimensionamento.nbr6118 import comprimento_ancoragem_mm
from .modelo_prancha import (
    Prancha, Linha, Polilinha, Circulo, Hachura, Texto, br, brg, largura_texto, novo_carimbo,
)
from .layout import FOLGA, Bloco, Zonas, grupo_bloco, melhor_escala, melhor_montagem, montar, notas, tabela
from .planta_formas import blocos_formas, largura_pilar
from .simbologia import (
    ESC_ELEVACAO, ESC_SECAO, alerta, chamada, cota_h, cota_v, cotas_cadeia_h, estribo, ferro_h, marca_corte,
    nivel, quebra_h, retangulo, titulo,
)

BARRA_COMERCIAL_M = 12.0
PERDA = 1.10                 # 10 % de perda na compra


# =====================================================================================
# Agrupamento de elementos iguais e quadros de aco
# =====================================================================================
MAX_NOMES = 6


def nome_grupo(nomes: list[str], max_nomes: int = MAX_NOMES, contar: bool = True) -> str:
    """'V4=V5=V9' (com reticencias se forem muitos)."""
    if len(nomes) <= max_nomes:
        return '='.join(nomes)
    return '='.join(nomes[:max_nomes - 1]) + '=…' + (f' ({len(nomes)}×)' if contar else '')


def bloco_iguais(grupos_nomes: list[list[str]], largura: float) -> list[Bloco]:
    """Relacao completa dos elementos iguais quando o titulo do desenho nao mostra todos."""
    g = [' = '.join(n) for n in grupos_nomes if len(n) > MAX_NOMES]
    return [notas('ELEMENTOS IGUAIS', g, largura, numerar=False)] if g else []


def juntar_pendencias(textos: list[str]) -> list[str]:
    """Une as pendencias de mesmo texto: 'V1: x', 'V2: x' -> 'V1=V2: x'."""
    out: dict = {}
    for t in textos:
        nome, _, txt = t.partition(': ')
        out.setdefault(txt, []).append(nome)
    return [f'{nome_grupo(n)}: {t}' for t, n in out.items()]


def agrupar(elems: list[dict], chave) -> list[dict]:
    """[{'ref': 1o elemento, 'elems': [...], 'n': k}] para elementos com o mesmo detalhamento."""
    g: dict = {}
    for e in elems:
        g.setdefault(chave(e), []).append(e)
    return [{'ref': v[0], 'elems': v, 'n': len(v)} for v in g.values()]


def _chave_posicoes(e: dict) -> tuple:
    return tuple((p['pos'], p['aco'], p['bitola_mm'], p['qtd'], p['comp_unit_mm']) for p in e['posicoes'])


def linhas_ferros(grupos: list[dict]) -> tuple[list, dict, float]:
    """Linhas do quadro de ferros, soma por (aco, bitola) = [m, kg] e peso total, com os elementos repetidos."""
    linhas, soma, total = [], {}, 0.0
    for g in grupos:
        nomes = [e['posicoes'][0]['elem'] for e in g['elems'] if e['posicoes']]
        for i, p in enumerate(g['ref']['posicoes']):
            n = g['n']
            q = p['qtd'] * n
            m = p['comp_unit_mm'] * q / 1000.0
            kg = sum(e['posicoes'][i]['peso_kg'] for e in g['elems'])
            linhas.append([nome_grupo(nomes, 3) if i == 0 else '', p['pos'], p['aco'], brg(p['bitola_mm']), str(p['qtd']),
                           str(n), str(q), f'{p["comp_unit_mm"] / 10.0:.0f}', br(m, 1), br(kg, 1)])
            s = soma.setdefault((p['aco'], float(p['bitola_mm'])), [0.0, 0.0])
            s[0] += m
            s[1] += kg
            total += kg
    return linhas, soma, total


def quadros_aco(grupos: list[dict], vol_m3: float, largura: float) -> tuple[list, dict]:
    """[quadro de ferros, resumo do aco] e o resumo numerico da folha."""
    linhas, soma, total = linhas_ferros(grupos)
    q1 = tabela('QUADRO DE FERROS', ['ELEM.', 'POS.', 'AÇO', 'Ø mm', 'Nº/EL.', 'EL.', 'TOTAL', 'C cm', 'Ct m', 'kg'],
                linhas, largura, ['TOTAL', '', '', '', '', '', '', '', '', br(total, 1)], 'ecccddddd' + 'd')
    ordem = sorted(soma.items())
    lin = [[a, brg(f), br(m, 1), str(math.ceil(m * PERDA / BARRA_COMERCIAL_M)), br(kg, 1), br(kg * PERDA, 1)]
           for (a, f), (m, kg) in ordem]
    q2 = tabela('RESUMO DO AÇO', ['AÇO', 'Ø mm', 'COMP. m', 'BARRAS 12 m*', 'PESO kg', 'PESO +10% kg'], lin, largura,
                ['TOTAL', '', '', '', br(total, 1), br(total * PERDA, 1)], 'ccdddd')
    taxa = total / vol_m3 if vol_m3 > 0 else 0.0
    q3 = tabela('', ['CONCRETO m³', 'TAXA kg/m³', '* BARRAS'],
                [[br(vol_m3, 2), br(taxa, 0), 'por comprimento, com 10% de perda']], largura)
    resumo = {
        'peso_aco_kg': round(total, 2), 'peso_aco_compra_kg': round(total * PERDA, 2),
        'volume_concreto_m3': round(vol_m3, 3), 'taxa_aco_kg_m3': round(taxa, 1),
        'por_bitola': [{'aco': a, 'bitola_mm': f, 'comp_m': round(m, 1), 'peso_kg': round(kg, 2)} for (a, f), (m, kg) in ordem],
    }
    return [q1, q2, q3], resumo


def pendencias_elemento(nome: str, d: dict, avisos) -> list[str]:
    """Verificacoes nao atendidas (ELU/ELS) e avisos do calculo que precisam aparecer na prancha."""
    out = []
    if (d.get('razao') or 0.0) > 1.0005:
        out.append(f'{nome}: NÃO ATENDE ao ELU ({d.get("verif", "")}, η = {br(d["razao"], 2)}).')
    els = d.get('els') or {}
    if (els.get('razao') or 0.0) > 1.0005:
        out.append(f'{nome}: NÃO ATENDE ao ELS ({els.get("tipo", "deslocamento")}, η = {br(els["razao"], 2)}).')
    fiss = 'fissura' in str(els.get('tipo', '')) and out      # o aviso de wk repetiria a mesma pendencia
    return out + [f'{nome}: {a}' for a in (avisos or []) if not (fiss and 'fissura' in a)]


def bloco_pendencias(textos: list[str], largura: float, limite: int = 9) -> list[Bloco]:
    if not textos:
        return []
    t = textos[:limite] + ([f'… e mais {len(textos) - limite}: ver o relatório de cálculo.'] if len(textos) > limite else [])
    so_obs = all('Obs.: ' in q for q in textos)
    return [notas('OBSERVAÇÕES DO CÁLCULO — CONFERIR' if so_obs else 'PENDÊNCIAS — NÃO LIBERAR PARA EXECUÇÃO', t, largura, camada='ALERTAS')]


def notas_concreto(ref: dict, tipo: str) -> list[str]:
    fck = ref['fck_mpa']
    n = [
        'Dimensões em centímetros, níveis em metros e bitolas (Ø) em milímetros. Valem as cotas.',
        f'Concreto C{fck:.0f} (fck = {fck:.0f} MPa). Aço CA-50 (Ø ≥ 6,3) e CA-60 (Ø 5,0).',
        f'Classe de agressividade ambiental {ref["caa"]}. Cobrimento nominal: {br(ref["cobrimento_mm"] / 10, 1)} cm, garantido por espaçadores.',
        'Diâmetro interno dos pinos de dobramento, CA-50: 5Ø (Ø < 20) e 8Ø (Ø ≥ 20). Estribos até Ø 10: 3Øt (NBR 6118, Tabelas 9.1 e 9.2).',
        'Estribos fechados com ganchos a 135° e ponta reta ≥ 5Øt e ≥ 5 cm (NBR 6118, 9.4.6.1). Alternar a posição dos ganchos.',
        'Comprimento C = soma dos trechos retos medidos no desenho, sem desconto das curvas.',
    ]
    if tipo == 'viga':
        n.append('Vigas detalhadas vão a vão, com medidas de eixo a eixo. A continuidade sobre os apoios e as emendas devem ser definidas pelo projetista.')
    else:
        n.append('Esperas para o lance superior indicadas no topo. Conferir a posição do pilar com a planta de locação antes da concretagem.')
    n.append('Conferir medidas e interferências na obra antes do corte e dobra do aço.')
    return n


# =====================================================================================
# Vigas
# =====================================================================================
def _apoio_viga(m, an, bid: int, nid: int) -> dict:
    """O que existe na ponta da viga: pilar (largura na direcao da viga), apoio externo, outra barra ou nada."""
    no, b = m.nos[nid], m.barras[bid]
    o = m.nos[b.nf if b.ni == nid else b.ni]
    dx, dy = o.x - no.x, o.y - no.y
    c = math.hypot(dx, dy) or 1.0
    u = (dx / c, dy / c)
    outra = False
    for q in m.barras.values():
        if q.id == bid or nid not in (q.ni, q.nf):
            continue
        a, z = m.nos[q.ni], m.nos[q.nf]
        if math.hypot(a.x - z.x, a.y - z.y) > 0.05 * abs(a.z - z.z):
            outra = True
            continue
        larg = largura_pilar(m, an, q.id, u)
        nome = f'P{q.id}'
        sobe = any(nid in (k.ni, k.nf) and max(m.nos[k.ni].z, m.nos[k.nf].z) > no.z + 0.05
                   and math.hypot(m.nos[k.ni].x - m.nos[k.nf].x, m.nos[k.ni].y - m.nos[k.nf].y) < 0.05 for k in m.barras.values())
        return {'tipo': 'pilar', 'larg_mm': larg, 'nome': nome, 'sobe': sobe}
    if any(no.apoio):
        return {'tipo': 'apoio'}
    return {'tipo': 'viga' if outra else 'livre'}


def _barras_camadas(sel: dict, b_mm: float, cob: float, fe: float) -> list[tuple[float, float]]:
    """(y, altura acima da face do estribo) em mm das barras longitudinais, em camadas reais."""
    n, phi = sel['n'], sel['phi_mm']
    por = max(2, int(sel.get('por_camada') or n))
    e = cob + fe + phi / 2.0
    pts, resta, k = [], n, 0
    while resta > 0:
        nc = min(resta, por)
        for i in range(nc):
            t = 0.0 if nc == 1 else i / (nc - 1)
            pts.append((e + t * (b_mm - 2 * e), e + k * (phi + max(20.0, phi))))
        resta -= nc
        k += 1
    return pts


def secao_viga(c: dict, esc: int) -> list:
    """Corte transversal A-A em escala, com chamadas, cotas e estribo em destaque. Origem no canto inferior esquerdo."""
    e = 1.0 / esc
    b, h, cob = c['b_mm'], c['h_mm'], c['cobrimento_mm']
    fe = c['estribos']['phi_mm']
    lp, ln = c['long_pos'], c['long_neg']
    bw, hw = b * e, h * e
    out = []
    if c.get('bf_mm') and c.get('hf_mm') and c['bf_mm'] > b:
        dxf, hf = (c['bf_mm'] - b) / 2.0 * e, c['hf_mm'] * e
        pts = [(0, 0), (bw, 0), (bw, hw - hf), (bw + dxf, hw - hf), (bw + dxf, hw), (-dxf, hw), (-dxf, hw - hf), (0, hw - hf)]
        x_dir, x_esq = bw + dxf, -dxf
        out.append(cota_v(hw - hf, hw, x_esq, -3.0, br(c['hf_mm'] / 10, 0)))
        out.append(cota_h(x_esq, x_dir, hw, 3.5, br(c['bf_mm'] / 10, 0)))
    else:
        pts, x_dir, x_esq = retangulo(0, 0, bw, hw), bw, 0.0
    out.append(Hachura(pts, 'AR-CONC', 0.8))
    out.append(Polilinha(pts, True, 'FORMAS_CONC', 0.50))
    o = (cob + fe / 2) * e
    r = min(1.0, 0.1 * bw)
    x1, y1, x2, y2 = o, o, bw - o, hw - o
    out.append(Polilinha([(x1 + r, y1), (x2 - r, y1), (x2, y1 + r), (x2, y2 - r), (x2 - r, y2), (x1 + r, y2), (x1, y2 - r), (x1, y1 + r)],
                         True, 'ARM_ESTRIBO', 0.35))
    g = min(2.2, 0.25 * bw)
    out += [Linha(x1 + 0.2, y2 - r - 0.5, x1 + g, y2 - r - 0.5 - g + 0.4, 'ARM_ESTRIBO', 0.25),
            Linha(x1 + r + 0.5, y2 - 0.2, x1 + g + 0.4, y2 - g, 'ARM_ESTRIBO', 0.25)]

    def barras(sel, sup):
        pts_b = [(x * e, (hw - y * e) if sup else y * e) for x, y in _barras_camadas(sel, b, cob, fe)]
        rb = max(0.45, sel['phi_mm'] / 2.0 * e)
        out.extend(Circulo(x, y, rb, 'ARM_LONG', '#c62828', 0.05) for x, y in pts_b)
        return max(pts_b, key=lambda p: (round(p[1], 3) if sup else -round(p[1], 3), p[0]))
    p_inf, p_sup = barras(lp, False), barras(ln, True)
    xt = x_dir + 4.0
    out += chamada(*p_sup, xt, hw - 0.4, f'{ln["n"]} N2 Ø{brg(ln["phi_mm"])}', 'ARM_LONG')
    out += chamada(x2, hw * 0.56, xt, hw * 0.56, f'N3 Ø{brg(fe)}', 'ARM_ESTRIBO')
    out += chamada(*p_inf, xt, min(p_inf[1], hw * 0.56 - 4.5), f'{lp["n"]} N1 Ø{brg(lp["phi_mm"])}', 'ARM_LONG')
    if c.get('pele'):
        np_ = c['pele']['n_por_face']
        for k in range(np_):
            y = o + (hw - 2 * o) * (k + 1) / (np_ + 1)
            for x in (x1 + 0.6, x2 - 0.6):
                out.append(Circulo(x, y, 0.4, 'ARM_LONG', '#c62828', 0.05))
        yk = o + (hw - 2 * o) * np_ / (np_ + 1)
        out += chamada(x2 - 0.6, yk, xt, max(yk, hw * 0.56 + 4.2), f'2×{np_} N4 Ø{brg(c["pele"]["phi_mm"])}', 'ARM_LONG')
    out.append(cota_h(0, bw, 0, -4.0, br(b / 10, 0)))
    out.append(cota_v(0, hw, x_esq, -4.0 if x_esq == 0 else -6.5, br(h / 10, 0)))
    return out


def _bloco_viga(g: dict, ap: tuple, nomes: list[str], d: dict, e_l: int, e_s: int) -> Bloco:
    c = g['ref']
    e = 1.0 / e_l
    L, h, cob = c['L_m'] * 1000.0, c['h_mm'], c['cobrimento_mm']
    lv, hv = L * e, h * e
    lp, ln, est = c['long_pos'], c['long_neg'], c['estribos']
    pos = {p['pos']: p for p in c['posicoes']}
    fe = est['phi_mm']
    el = []

    # Apoios
    for lado, (xa, a) in enumerate(((0.0, ap[0]), (lv, ap[1]))):
        if a['tipo'] == 'pilar':
            wp = max(2.0, a['larg_mm'] * e)
            topo = hv + 4.0 if a['sobe'] else hv
            p = retangulo(xa - wp / 2, -4.0, wp, topo + 4.0)
            el.append(Hachura(p, 'AR-CONC', 0.7))
            el += [Linha(xa - wp / 2, -4.0, xa - wp / 2, topo, 'APOIOS', 0.25), Linha(xa + wp / 2, -4.0, xa + wp / 2, topo, 'APOIOS', 0.25)]
            el += quebra_h(xa - wp / 2, xa + wp / 2, -4.0)
            if a['sobe']:
                el += quebra_h(xa - wp / 2, xa + wp / 2, topo)
        elif a['tipo'] == 'apoio':
            el.append(Polilinha([(xa, 0), (xa - 1.8, -3.0), (xa + 1.8, -3.0)], True, 'APOIOS', 0.25))
    # Contorno
    el.append(Polilinha(retangulo(0, 0, lv, hv), True, 'FORMAS_CONC', 0.50))
    if c.get('hf_mm') and c.get('bf_mm') and c['bf_mm'] > c['b_mm']:
        el.append(Linha(0, hv - c['hf_mm'] * e, lv, hv - c['hf_mm'] * e, 'FORMAS_CONC', 0.25))
    # Estribos no espacamento real
    o = cob * e
    x = o
    marcos = [0.0, o]
    for k in ('esq', 'meio', 'dir'):
        lz = est[k]['L_mm'] * e
        for i in range(est[k]['n']):
            xi = x + lz * (i + 0.5) / est[k]['n']
            el.append(Linha(xi, o, xi, hv - o, 'ARM_ESTRIBO', 0.18))
        x += lz
        marcos.append(x)
    # Barras longitudinais
    y1, y2 = o + max(0.35, (fe + lp['phi_mm'] / 2) * e), hv - o - max(0.35, (fe + ln['phi_mm'] / 2) * e)
    t1, t2 = pos['N1']['trechos_mm'], pos['N2']['trechos_mm']
    lim = max(0.0, y2 - y1)
    g1, g2 = min(t1[0] * e, lim), min(t2[0] * e, lim)
    el.append(Polilinha([(o, y1 + g1), (o, y1), (lv - o, y1), (lv - o, y1 + g1)], False, 'ARM_LONG', 0.50))
    el.append(Polilinha([(o + 0.5, y2 - g2), (o + 0.5, y2), (lv - o - 0.5, y2), (lv - o - 0.5, y2 - g2)], False, 'ARM_LONG', 0.50))
    if c.get('pele'):
        for k in range(c['pele']['n_por_face']):
            yp = y1 + (y2 - y1) * (k + 1) / (c['pele']['n_por_face'] + 1)
            el.append(Linha(o, yp, lv - o, yp, 'ARM_LONG', 0.25, True))
    # Eixos dos apoios
    y_eixo = hv + 6.0
    for xa in (0.0, lv):
        el.append(Linha(xa, -5.5, xa, y_eixo, 'EIXOS', 0.13, 'eixo'))
    el += marca_corte(lv * 0.5, hv + 1.2, -1.2)

    # Cotas acima: vao livre (se ha pilares) e eixo a eixo
    y = hv + 5.0
    w1 = ap[0]['larg_mm'] / 2 if ap[0]['tipo'] == 'pilar' else 0.0
    w2 = ap[1]['larg_mm'] / 2 if ap[1]['tipo'] == 'pilar' else 0.0
    d1 = 6.5
    if w1 or w2:
        el += cotas_cadeia_h([0, w1 * e, lv - w2 * e, lv], hv, d1,
                             [br(w1 / 10, 1).replace(',0', ''), br((L - w1 - w2) / 10, 1).replace(',0', ''), br(w2 / 10, 1).replace(',0', '')])
        d1 += 5.0
    el.append(cota_h(0, lv, hv, d1, f'{L / 10:.0f} (eixo a eixo)'))
    y = hv + d1 + 5.0
    # Ferro superior em destaque
    n2 = pos['N2']
    g2p = max(1.6, t2[0] * e)
    el += ferro_h(o, y + g2p, (L - 2 * cob) * e, g2p, g2p, False,
                  f'{n2["qtd"]} N2 Ø{brg(n2["bitola_mm"])} C={n2["comp_unit_mm"] / 10:.0f}' + ('  (porta-estribos)' if ln.get('porta_estribo') else ''),
                  [round(v / 10) for v in t2])
    y_top = y + g2p + 5.5
    # Cotas abaixo: faixas de estribos
    yb = -5.0
    txt = [f'{est[k]["n"]} N3 c/{brg(est[k]["esp_mm"] / 10)}' for k in ('esq', 'meio', 'dir')]
    el += cotas_cadeia_h(marcos[1:], yb, -4.0, txt)
    y = yb - 4.0 - 6.5
    if 'N4' in pos:
        p4 = pos['N4']
        el += ferro_h(o, y, (L - 2 * cob) * e, 0, 0, True, f'2×{c["pele"]["n_por_face"]} N4 Ø{brg(p4["bitola_mm"])} C={p4["comp_unit_mm"] / 10:.0f}  (pele)')
        y -= 5.5
    n1 = pos['N1']
    g1p = max(1.6, t1[0] * e)
    el += ferro_h(o, y, (L - 2 * cob) * e, g1p, g1p, True, f'{n1["qtd"]} N1 Ø{brg(n1["bitola_mm"])} C={n1["comp_unit_mm"] / 10:.0f}',
                  [round(v / 10) for v in t1])
    anc = c.get('ancoragem_mm') or {}
    xt = -max(3.0, w1 * e)
    # Titulo
    ruim = max(d.get('razao') or 0.0, (d.get('els') or {}).get('razao') or 0.0) > 1.0005
    sec_txt = f'{c["b_mm"] / 10:.0f}×{c["h_mm"] / 10:.0f}'
    tit = f'{nome_grupo(nomes, contar=False)}  ({sec_txt})' + (f'  —  {g["n"]}×' if g['n'] > 1 else '')
    sub = f'lb,nec: inf. {anc.get("pos", 0) / 10:.0f} cm / sup. {anc.get("neg", 0) / 10:.0f} cm'
    y_sup = y_top + (12.8 if ruim else 10.0)
    el += titulo(xt, y_sup, tit, f'1:{e_l}', sub)
    if ruim:
        el += alerta(xt, y_sup - 7.9, 'NÃO ATENDE — ver pendências')

    # Corte A-A e estribo em destaque, ao lado da elevacao
    sec = secao_viga(c, e_s)
    bs = Bloco(sec)
    x_sec = lv + max(3.0, w2 * e) + 9.0
    el += titulo(x_sec, y_sup, 'CORTE A-A', f'1:{e_s}', alt=2.2)
    bb = bs.caixa
    itens_sec = bs.em(x_sec, y_sup - 9.0)
    el += itens_sec
    p3 = pos['N3']
    es = 1.0 / e_s
    be, he = p3['b_est_mm'] * es, p3['h_est_mm'] * es
    txt3 = f'{p3["qtd"]} N3 Ø{brg(p3["bitola_mm"])} C={p3["comp_unit_mm"] / 10:.0f}'
    wt = largura_texto(txt3, 1.8, True)
    x_e = x_sec + (bb[2] - bb[0]) + 4.0 + max(0.0, (wt - be) / 2)
    el += estribo(x_e, y_sup - 9.0 - bb[3] + c['h_mm'] * es - (c['h_mm'] * es - he) / 2 - he , be, he, txt3,
                  p3['b_est_mm'] / 10, p3['h_est_mm'] / 10, p3['gancho_mm'] * es)
    barras = [x['barra'] for x in g['elems']]
    tit_g = f'Viga {nome_grupo(nomes)} ({sec_txt} cm, L={br(c["L_m"])} m)'
    meta = {'b_mm': c['b_mm'], 'h_mm': h, 'L_m': c['L_m'], 'cobrimento_mm': cob, 'bitola_pos': lp['phi_mm'], 'n_pos': lp['n'],
            'bitola_neg': ln['phi_mm'], 'n_neg': ln['n'], 'bitola_est': fe, 'esp_est_mm': est['meio']['esp_mm'], 'caa': c['caa']}
    return Bloco(grupo_bloco(el, f'viga-{barras[0]}', barras, 'viga', tit_g, meta), g, barras)


# =====================================================================================
# Pilares
# =====================================================================================
def secao_pilar(c: dict, esc: int) -> tuple[list, list]:
    """(secao transversal com chamadas e cotas, estribos e grampos em destaque)."""
    e = 1.0 / esc
    b, h, cob = c['b_mm'] * e, c['h_mm'] * e, c['cobrimento_mm']
    lp, est = c['long'], c['estribos']
    fe = est['phi_mm']
    pos = {p['pos']: p for p in c['posicoes']}
    o = (cob + fe / 2) * e
    out, dest = [], []
    circ = c.get('tipo_secao') == 'CCirc'
    pts_b = [(b / 2 + y * e, h / 2 + z * e) for y, z in lp.get('barras_yz', [])]
    n2 = pos['N2']
    t2 = f'{n2["qtd"]} N2 Ø{brg(fe)} C={n2["comp_unit_mm"] / 10:.0f}'
    if circ:
        R = b / 2
        pts = [(R + R * math.cos(math.pi * k / 24), R + R * math.sin(math.pi * k / 24)) for k in range(48)]
        out += [Hachura(pts, 'AR-CONC', 0.8), Polilinha(pts, True, 'FORMAS_CONC', 0.50), Circulo(R, R, R - o, 'ARM_ESTRIBO', None, 0.35)]
        de = (c['b_mm'] - 2 * cob - fe)
        r2 = de / 2 * e
        dest += [Circulo(r2, r2, r2, 'ARM_ESTRIBO', None, 0.35), Texto(r2, r2, f'Ø{br(de / 10, 1)}', 1.5, 'TEXTOS', 'centro', 'meio'),
                 Texto(r2, -1.0, t2, 1.8, 'ARM_ESTRIBO', 'centro', 'topo', negrito=True)]
    else:
        pts = retangulo(0, 0, b, h)
        out += [Hachura(pts, 'AR-CONC', 0.8), Polilinha(pts, True, 'FORMAS_CONC', 0.50)]
        r = min(1.0, 0.1 * b)
        x1, x2, y1, y2 = o, b - o, o, h - o
        out.append(Polilinha([(x1 + r, y1), (x2 - r, y1), (x2, y1 + r), (x2, y2 - r), (x2 - r, y2), (x1 + r, y2), (x1, y2 - r), (x1, y1 + r)],
                             True, 'ARM_ESTRIBO', 0.35))
        g = min(2.2, 0.25 * min(b, h))
        out += [Linha(x1 + 0.2, y2 - r - 0.5, x1 + g, y2 - r - 0.1 - g, 'ARM_ESTRIBO', 0.25),
                Linha(x1 + r + 0.5, y2 - 0.2, x1 + g + 0.4, y2 - g, 'ARM_ESTRIBO', 0.25)]
        # Grampos: ligam as barras intermediarias opostas
        ng = est.get('grampos') or 0
        if ng:
            inter = lp['barras_yz'][4:]
            for k in range(0, min(len(inter), 2 * ng), 2):
                if k + 1 < len(inter):
                    (ya, za), (yb, zb) = inter[k], inter[k + 1]
                    out.append(Linha(b / 2 + ya * e, h / 2 + za * e, b / 2 + yb * e, h / 2 + zb * e, 'ARM_ESTRIBO', 0.25))
        be, he = c['b_mm'] - 2 * cob - fe, c['h_mm'] - 2 * cob - fe
        gan = max(5.0 * fe, 50.0) * e
        dx = max(0.0, (largura_texto(t2, 1.8, True) - be * e) / 2)
        dest += estribo(dx, 0, be * e, he * e, t2, be / 10, he / 10, gan)
        if 'N3' in pos:
            n3 = pos['N3']
            lg = (min(c['b_mm'], c['h_mm']) - 2 * cob) * e
            x0 = dx + be * e / 2 - lg / 2
            dest += ferro_h(x0, -10.5, lg, min(2.0, gan), min(2.0, gan), False,
                            f'{n3["qtd"]} N3 Ø{brg(fe)} C={n3["comp_unit_mm"] / 10:.0f}', camada='ARM_ESTRIBO')
    rb = max(0.5, lp['phi_mm'] / 2 * e)
    out += [Circulo(x, y, rb, 'ARM_LONG', '#c62828', 0.05) for x, y in pts_b]
    xt = b + 4.0
    p = max(pts_b, key=lambda q: (round(q[1], 2), q[0])) if pts_b else (b / 2, h / 2)
    out += chamada(*p, xt, max(p[1], h - 1.0), f'{lp["n"]} N1 Ø{brg(lp["phi_mm"])}', 'ARM_LONG')
    ye = h * 0.36
    xe = b - o if not circ else b / 2 + math.sqrt(max(0.0, (b / 2 - o) ** 2 - (ye - h / 2) ** 2))
    out += chamada(xe, ye, xt, ye, f'N2 Ø{brg(fe)} c/{brg(est["esp_mm"] / 10)}', 'ARM_ESTRIBO')
    out.append(cota_h(0, b, 0, -4.0, br(c['b_mm'] / 10, 0)))
    if not circ:
        out.append(cota_v(0, h, 0, -4.0, br(c['h_mm'] / 10, 0)))
    return out, dest


def _bloco_pilar(g: dict, niveis: tuple | None, nomes: list[str], d: dict, e_l: int, e_s: int) -> Bloco:
    c = g['ref']
    e = 1.0 / e_l
    L, tr, cob = c['L_m'] * 1000.0, c['traspasse_mm'], c['cobrimento_mm']
    lp, est = c['long'], c['estribos']
    pos = {p['pos']: p for p in c['posicoes']}
    face = max(c['b_mm'], c['h_mm'])
    H, w, o = L * e, face * e, max(0.5, cob * e)
    el = []
    p = retangulo(0, 0, w, H)
    el.append(Polilinha(p, True, 'FORMAS_CONC', 0.50))
    # Pisos inferior e superior
    ab = 5.0
    for y in (0.0, H):
        el += [Linha(-ab, y, 0, y, 'FORMAS_CONC', 0.35), Linha(w, y, w + ab, y, 'FORMAS_CONC', 0.35)]
    # Barras longitudinais visiveis na face maior
    eixo = 1 if c['h_mm'] >= c['b_mm'] else 0
    xs = sorted({round(q[eixo], 1) for q in lp.get('barras_yz', [])})
    for q in xs:
        x = w / 2 + q * e
        el.append(Linha(x, 0.3, x, H + tr * e, 'ARM_LONG', 0.50))
    n = est['n_total']
    y0, y1 = min(50.0, L * 0.05) * e, H - min(50.0, L * 0.05) * e
    for k in range(n):
        y = y0 + (y1 - y0) * k / max(n - 1, 1)
        el.append(Linha(o, y, w - o, y, 'ARM_ESTRIBO', 0.18))
    el.append(cota_v(0, H, -ab, -2.0, f'{L / 10:.0f}'))
    el.append(cota_v(H, H + tr * e, 0 if tr * e > 7 else w, -(ab + 2.0) if tr * e > 7 else 3.0, f'{tr / 10:.0f}'))
    if niveis:
        el += nivel(w + ab * 0.4, 0, niveis[0])
        el += nivel(w + ab * 0.4, H, niveis[1])
    # Ferro N1 em destaque
    n1 = pos['N1']
    xf = w + 16.0
    el.append(Linha(xf, 0.3, xf, H + tr * e, 'ARM_LONG', 0.50))
    el.append(Texto(xf - 0.9, (H + tr * e) / 2, f'{n1["qtd"]} N1 Ø{brg(n1["bitola_mm"])} C={n1["comp_unit_mm"] / 10:.0f}', 1.8, 'ARM_LONG', 'centro', 'base', 90, True))
    el.append(cota_v(y0, y1, w, 3.2, f'{n} N2 c/{brg(est["esp_mm"] / 10)}'))
    y_top = max(H + tr * e, H + 3.0) + 3.0
    # Secao e estribos
    sec, dest = secao_pilar(c, e_s)
    bs, bd = Bloco(sec), Bloco(dest)
    x_sec = xf + 6.0
    y_sup = y_top + 1.0
    el += titulo(x_sec, y_sup, 'SEÇÃO', f'1:{e_s}', alt=2.2)
    el += bs.em(x_sec, y_sup - 8.5)
    # Destaque ao lado da secao, ou abaixo se couber na altura da elevacao
    if bs.h + bd.h + 13.0 <= y_sup:
        el += bd.em(x_sec + 4.0, y_sup - 8.5 - bs.h - 4.0)
    else:
        el += bd.em(x_sec + bs.w + 5.0, y_sup - 8.5)
    nome = nome_grupo(nomes, contar=False)
    dims = f'Ø{c["b_mm"] / 10:.0f}' if c.get('tipo_secao') == 'CCirc' else f'{c["b_mm"] / 10:.0f}×{c["h_mm"] / 10:.0f}'
    tit = f'{nome}  ({dims})' + (f'  —  {g["n"]}×' if g['n'] > 1 else '')
    ruim = (d.get('razao') or 0.0) > 1.0005 or ((d.get('els') or {}).get('razao') or 0.0) > 1.0005
    y_t = y_top + (12.5 if ruim else 9.5)
    el += titulo(-ab - 6.0, y_t, tit, f'1:{e_l}', f'λ = {c["lambda_max"]:.0f}')
    if ruim:
        el += alerta(-ab - 6.0, y_t - 7.9, 'NÃO ATENDE — ver pendências')
    barras = [x['barra'] for x in g['elems']]
    meta = {'b_mm': c['b_mm'], 'h_mm': c['h_mm'], 'L_m': c['L_m'], 'cobrimento_mm': cob, 'bitola_long': lp['phi_mm'], 'n_long': lp['n'],
            'bitola_est': est['phi_mm'], 'esp_est_mm': est['esp_mm'], 'caa': c['caa']}
    return Bloco(grupo_bloco(el, f'pilar-{barras[0]}', barras, 'pilar', f'Pilar {nome} ({dims} cm, H={br(c["L_m"])} m)', meta), g, barras)


def traspasse_minimo_mm(c: dict) -> float:
    """Traspasse de barras comprimidas: l0c = lb,nec >= max(0,6 lb; 15 phi; 200 mm) - NBR 6118 9.5.2.3."""
    phi = c['long']['phi_mm']
    a = comprimento_ancoragem_mm(phi, c['fck_mpa'], boa_aderencia=True, gancho=False)
    return max(a['lb_nec_mm'], 0.6 * a['lb_mm'], 15.0 * phi, 200.0)


# =====================================================================================
# Orquestracao
# =====================================================================================
def _quadro_vigas(gr, dim, larg):
    lin, al = [], []
    for i, g in enumerate(gr):
        c, piores = g['ref'], [dim[e['barra']] for e in g['elems']]
        rz = max(max(q.get('razao') or 0, (q.get('els') or {}).get('razao') or 0) for q in piores)
        mneg = max(max(abs(e['M_neg_esq_kNm']), abs(e['M_neg_dir_kNm'])) for e in g['elems'])
        lin.append([nome_grupo([f'V{e["barra"]}' for e in g['elems']], 3), br(max(e['M_pos_kNm'] for e in g['elems']), 1), br(mneg, 1),
                    br(max(max(abs(e['V_esq_kN']), abs(e['V_dir_kN'])) for e in g['elems']), 1), br(c['long_pos']['As_ef_cm2'], 2),
                    br(c['long_neg']['As_ef_cm2'], 2), br(max(e['els_concreto']['flecha_total_m'] for e in g['elems']) * 1000, 1), br(rz, 2)])
        if rz > 1.0005:
            al.append(i)
    return tabela('QUADRO DE VIGAS (ELU: kN·m, kN)', ['ELEM.', 'Md+', 'Md−', 'Vd', 'As inf cm²', 'As sup cm²', 'f mm', 'η'], lin, larg,
                  alinhar='eddddddd', alerta=al)


def _quadro_pilares(gr, dim, larg):
    lin, al = [], []
    for i, g in enumerate(gr):
        c = g['ref']
        rz = max(max(dim[e['barra']].get('razao') or 0, (dim[e['barra']].get('els') or {}).get('razao') or 0) for e in g['elems'])
        ac = math.pi * c['b_mm'] ** 2 / 400 if c.get('tipo_secao') == 'CCirc' else c['b_mm'] * c['h_mm'] / 100
        lin.append([nome_grupo([f'P{e["barra"]}' for e in g['elems']], 3), br(max((e.get('pior') or {}).get('Nd_kN', 0) for e in g['elems']), 1),
                    br(c['long']['As_ef_cm2'], 2), br(100 * c['long']['As_ef_cm2'] / ac, 2), f'{c["lambda_max"]:.0f}',
                    f'{c["traspasse_mm"] / 10:.0f}', br(rz, 2)])
        if rz > 1.0005:
            al.append(i)
    return tabela('QUADRO DE PILARES', ['ELEM.', 'Nd kN', 'As cm²', 'ρ %', 'λ', 'l0 cm', 'η'], lin, larg, alinhar='edddddd', alerta=al)


def gerar_pranchas_concreto(modelo_dict: dict, m, r: dict, formato: str = 'A3', carimbo_extra: dict | None = None) -> list[Prancha]:
    """Pranchas de armacao de vigas e pilares (NBR 6118), com elementos iguais agrupados e paginacao."""
    dim, an = r.get('dim') or {}, r.get('an')
    projeto = (modelo_dict or {}).get('descricao') or 'CalcMetal — Concreto Armado'
    validos = [(bid, d) for bid, d in sorted(dim.items()) if not d.get('erro') and d.get('norma') == 'NBR 6118' and d.get('concreto')]
    z = Zonas(formato)
    out: list[Prancha] = []
    com_formas = 'viga' if any(d['concreto']['tipo_elem'] == 'viga' for _, d in validos) else 'pilar'

    for tipo in ('viga', 'pilar'):
        elems = [d['concreto'] for _, d in validos if (d['concreto']['tipo_elem'] == 'viga') == (tipo == 'viga')]
        if not elems:
            continue
        letra = 'V' if tipo == 'viga' else 'P'
        apoios, niveis = {}, {}
        for c in elems:
            b = m.barras[c['barra']]
            if tipo == 'viga':
                a = tuple(_apoio_viga(m, an, b.id, n) for n in (b.ni, b.nf))
                apoios[b.id] = a
            else:
                zs = sorted((m.nos[b.ni].z, m.nos[b.nf].z))
                niveis[b.id] = (round(zs[0], 3), round(zs[1], 3))

        def chave(c):
            k = (c['b_mm'], c['h_mm'], c.get('bf_mm'), c.get('tipo_secao'), round(c['L_m'], 3), c['fck_mpa'], c['cobrimento_mm'], _chave_posicoes(c))
            if tipo == 'viga':
                k += tuple((a['tipo'], a.get('larg_mm'), a.get('sobe')) for a in apoios[c['barra']])
                k += tuple((c['estribos'][q]['n'], c['estribos'][q]['esp_mm']) for q in ('esq', 'meio', 'dir'))
            return k
        grupos = agrupar(elems, chave)

        def construir(div, h_sec, e_min, formas, cols=1):
            """Blocos com a altura limitada a 1/div da folha e secoes de ate h_sec mm."""
            w_col = (z.w_max - 2 * FOLGA) / cols if cols > 1 else None
            bls = blocos_formas(m, an, z, max(80.0, z.h_max / max(2.0, div)), w_col or z.w_max * (0.62 if len(grupos) > 1 or tipo == 'pilar' else 1.0)) if formas else []
            for g in grupos:
                c = g['ref']
                nomes = [f'{letra}{x["barra"]}' for x in g['elems']]
                pior = max((dim[x['barra']] for x in g['elems']), key=lambda q: max(q.get('razao') or 0, (q.get('els') or {}).get('razao') or 0))
                es = next((e for e in ESC_SECAO if e >= e_min and c['h_mm'] / e <= h_sec and (c.get('bf_mm') or c['b_mm']) / e <= 60.0), 50)
                if tipo == 'viga':
                    fn = lambda e, g=g, n=nomes, p=pior, s=es: _bloco_viga(g, apoios[g['ref']['barra']], n, p, e, s)
                    bls.append(melhor_escala(fn, ESC_ELEVACAO, z, w_col, z.h_max / div))
                else:
                    nv = {niveis[x['barra']] for x in g['elems']}
                    fn = lambda e, g=g, n=nomes, p=pior, s=es, v=(nv.pop() if len(nv) == 1 else None): _bloco_pilar(g, v, n, p, e, s)
                    bls.append(melhor_escala(fn, ESC_ELEVACAO, z, w_col, min(z.h_max / min(div, 2.05), 215.0)))
            return bls

        def pend(gs):
            ps = []
            for g in gs:
                for x in g['elems']:
                    nome = f'{letra}{x["barra"]}'
                    ps += pendencias_elemento(nome, dim[x['barra']], x.get('avisos'))
            if tipo == 'pilar':
                falta = [(g, traspasse_minimo_mm(g['ref'])) for g in gs]
                for g, t in falta:
                    if g['ref']['traspasse_mm'] < t - 1.0:
                        ps.append(f'{nome_grupo([f"P{x["barra"]}" for x in g["elems"]])}: espera de {g["ref"]["traspasse_mm"] / 10:.0f} cm menor que '
                                  f'o traspasse mínimo l0c = lb,nec = {math.ceil(t / 10):.0f} cm (NBR 6118, 9.5.2.3).')
            return juntar_pendencias(ps)

        def coluna(bls, k):
            gs = [b.dados for b in bls if b.dados]
            if not gs:
                return [notas('NOTAS GERAIS', notas_concreto(grupos[0]['ref'], tipo), z.col_w)], []
            vol = sum(x['volume_concreto_m3'] for g in gs for x in g['elems'])
            qs, _ = quadros_aco(gs, vol, z.col_w)
            obr = qs + bloco_pendencias(pend(gs), z.col_w) + bloco_iguais([[f'{letra}{x["barra"]}' for x in g['elems']] for g in gs], z.col_w)
            nt = notas('NOTAS GERAIS', notas_concreto(gs[0]['ref'], tipo), z.col_w)
            if k == 0:
                obr.append(nt)
            return obr, ([] if k == 0 else [nt]) + [(_quadro_vigas if tipo == 'viga' else _quadro_pilares)(gs, dim, z.col_w)]

        def criar(k, bls):
            c = next((b.dados for b in bls if b.dados), grupos[0])['ref']
            nome = 'Vigas' if tipo == 'viga' else 'Pilares'
            base = 'conc_vigas' if tipo == 'viga' else 'conc_pilares'
            pr = Prancha(
                id=base if k == 0 else f'{base}-{k + 1}', titulo=f'Armadura de {nome} — Concreto Armado (NBR 6118)', tipo=f'concreto_{nome.lower()}',
                formato=formato, escala_label='Indicadas',
                carimbo=novo_carimbo(carimbo_extra, projeto, f'Armação de {nome.lower()} — formas, armaduras e quadro de ferros',
                                     f'EST-{"VIG" if tipo == "viga" else "PIL"}-{k + 1:02d}', 'Indicadas',
                                     f'C{c["fck_mpa"]:.0f} · CA-50/CA-60 · c = {br(c["cobrimento_mm"] / 10, 1)} cm'))
            gs = [b.dados for b in bls if b.dados]
            _, pr.resumo = quadros_aco(gs, sum(x['volume_concreto_m3'] for g in gs for x in g['elems']), 100.0)
            pr.resumo['pendencias'] = pend(gs)
            return pr
        # Menor numero de folhas; no empate, a maior escala
        pequeno = formato in ('A4', 'A3')
        sem = tipo != com_formas
        ops = [(div, 62.0, 10, True, c) for div in (1.0, 1.5, 2.0) for c in ((1,) if pequeno else (1, 2))]
        ops += [(div, 62.0, 10, False, 1) for div in (1.0, 1.5, 2.0)] if sem else []
        ops += [(2.0 if formato == 'A4' else 2.9, 38.0 if pequeno else 62.0, 20 if pequeno else 10, not sem, c) for c in ((1,) if pequeno else (1, 2))]
        base = melhor_montagem([lambda o=o: montar(formato, construir(*o), criar, coluna) for o in ops])
        out += base
    return out
