"""Pranchas de vigas mistas (NBR 8800 Anexo L) e pilares mistos (Anexo M)."""
from __future__ import annotations
import math

from .modelo_prancha import Prancha, Linha, Polilinha, Circulo, Hachura, Texto, br, brg, largura_texto, novo_carimbo
from .layout import Bloco, Zonas, grupo_bloco, melhor_escala, melhor_montagem, montar, notas, tabela
from .detalhar_concreto import agrupar, bloco_iguais, bloco_pendencias, juntar_pendencias, nome_grupo, pendencias_elemento
from .perfis_desenho import perfil_i_pts
from .simbologia import (
    ESC_ELEVACAO, alerta, chamada, cota_h, cota_v, cotas_cadeia_h, marca_corte, nivel, quebra_v, retangulo, titulo,
)


def _perfil_dims(sec) -> tuple[float, float, float, float]:
    """(d, bf, tf, tw) em mm do perfil de aco da viga mista."""
    mt = sec.meta or {}
    d = [float(x) * 1000 for x in (mt.get('sec_aco_dims') or [])]
    if len(d) >= 4:
        return tuple(d[:4])
    da = float(mt.get('d_aco') or 0.25) * 1000
    return da, da * 0.55, max(6.0, da * 0.035), max(4.0, da * 0.024)


def _stud(x: float, y: float, d: float, h: float, e: float) -> list:
    """Conector pino com cabeca: fuste d, cabeca 1,6 d x 0,5 d."""
    w, hw, hh = max(0.5, d * e), max(1.0, 1.65 * d * e), max(0.4, 0.5 * d * e)
    H = h * e
    return [Polilinha(retangulo(x - w / 2, y, w, H - hh), True, 'STUD_BOLT', 0.18, preenchimento='#e65100'),
            Polilinha(retangulo(x - hw / 2, y + H - hh, hw, hh), True, 'STUD_BOLT', 0.18, preenchimento='#e65100')]


def _texto_costura(c: dict | None) -> str:
    return f'Ø{brg(c["phi_mm"])} c/{br(c["esp_mm"] / 10, 1).replace(",0", "")} C={c["comp_mm"] / 10:.0f}' if c else '—'


def _pinos_txt(ms) -> str:
    n = ms.get('stud_nf') or 1
    return f'{n} por linha c/{br(ms["stud_esp_mm"] / 10, 1)}'


def _bloco_viga_mista(g: dict, m, nomes: list[str], d_res: dict, e_l: int, e_s: int) -> Bloco:
    """Elevacao com os pinos, planta dos conectores e corte A-A. hf = altura total da laje (nervura incluida)."""
    ms = g['ref']
    sec = m.secoes[m.barras[ms['barra']].secao]
    d, bf, tf, tw = _perfil_dims(sec)
    e = 1.0 / e_l
    L, hf, hc = ms['L_m'] * 1000, ms['hf_mm'], ms.get('hc_mm') or 0.0
    nf, st = ms.get('stud_nf') or 1, ms.get('stud_st_mm') or 0.0
    perp = hc > 0 and ms.get('nervura') != 'par'
    lv, da, hl = L * e, d * e, hf * e
    el = [Hachura(retangulo(-4.0, da, lv + 8.0, hl), 'AR-CONC', 0.7), Linha(-4, da, lv + 4, da, 'FORMAS_CONC', 0.35),
          Linha(-4, da + hl, lv + 4, da + hl, 'FORMAS_CONC', 0.35)]
    if hc > 0:
        el.append(Linha(-4, da + hc * e, lv + 4, da + hc * e, 'ACO_PERFIL', 0.18, True))
    el += quebra_v(da, da + hl, -4.0) + quebra_v(da, da + hl, lv + 4.0)
    el.append(Polilinha(retangulo(0, 0, lv, da), True, 'ACO_PERFIL', 0.50, preenchimento='#eaf4f2'))
    ff = max(0.35, tf * e)
    el += [Linha(0, ff, lv, ff, 'ACO_PERFIL', 0.18), Linha(0, da - ff, lv, da - ff, 'ACO_PERFIL', 0.18)]
    ps = ms.get('pos_studs_mm') or []
    for x in ps:
        X, H = x * e, max(1.2, ms['stud_h_mm'] * e)
        el += [Linha(X, da, X, da + H, 'STUD_BOLT', 0.35), Linha(X - 0.5, da + H, X + 0.5, da + H, 'STUD_BOLT', 0.50)]
    el += marca_corte(lv / 2, da + hl + 1.2, -1.2)
    # planta da mesa superior com os conectores
    bm = max(3.0, bf * e)
    yp = -17.0 - bm
    el += [Polilinha(retangulo(0, yp, lv, bm), True, 'ACO_PERFIL', 0.35, preenchimento='#eaf4f2'), Linha(0, yp + bm / 2, lv, yp + bm / 2, 'EIXOS', 0.13, 'eixo')]
    r_p = max(0.3, ms['stud_d_mm'] * e / 2)
    for x in ps:
        for k in range(nf):
            el.append(Circulo(x * e, yp + bm / 2 + (k - (nf - 1) / 2) * max(st * e, 1.1 if nf > 1 else 0), r_p, 'STUD_BOLT', '#e65100', 0.05))
    el.append(Texto(-4.0, yp - 2.6, 'PLANTA DOS CONECTORES (mesa superior)' + (f'  ·  {nf} por linha, afastados {br(st / 10, 1)} cm' if nf > 1 else '  ·  sobre a alma'), 1.6, 'TEXTOS'))
    for x in (0.0, lv):
        el.append(Linha(x, yp - 0.5, x, da + hl + 11.0, 'EIXOS', 0.13, 'eixo'))
    el.append(cota_h(0, lv, da + hl, 10.0, f'{L / 10:.0f}'))
    if len(ps) >= 2:
        el += cotas_cadeia_h([0, ps[0] * e, ps[-1] * e, lv], 0, -9.5, [br(ps[0] / 10, 1), f'{ms["n_studs_total"]} pinos Ø{brg(ms["stud_d_mm"])}×{brg(ms["stud_h_mm"])}, {_pinos_txt(ms)}',
                                                               br((L - ps[-1]) / 10, 1)])
    ruim = (d_res.get('razao') or 0) > 1.0005 or ((d_res.get('els') or {}).get('razao') or 0) > 1.0005 or (ms.get('razao_flecha') or 0) > 1.0005
    y_sup = da + hl + (26.0 if ruim else 23.0)
    tit = f'{nome_grupo(nomes, contar=False)}  {ms["perfil_aco"]} + laje {br(hf / 10, 1).replace(",0", "")} cm' + (f'  —  {g["n"]}×' if g['n'] > 1 else '')
    cf = ms.get('contraflecha_mm') or 0
    el += titulo(-4.0, y_sup, tit, f'1:{e_l}', f'interação η = {br(ms["eta_i"])}  ·  {"escorada" if ms["escorada"] else "não escorada"}' + (f'  ·  contraflecha {cf:.0f} mm' if cf >= 1 else ''))
    if ruim:
        el += alerta(-4.0, y_sup - 7.9, 'NÃO ATENDE — ver pendências')
    # Corte A-A
    q = 1.0 / e_s
    D, HF, HC = d * q, hf * q, hc * q
    W = min(ms['bf_eff_mm'], 900.0) * q
    s = [Linha(-W / 2, D + HF, W / 2, D + HF, 'FORMAS_CONC', 0.50)]
    if hc > 0 and not perp:                            # nervuras paralelas a viga: aparecem cortadas (indicativas)
        pas, bF = (ms.get('passo_mm') or 274.0) * q, (ms.get('bF_mm') or 137.0) * q
        incl, pts = min(0.12 * pas, (pas - bF) / 2 * 0.8), [(-W / 2, D + HC)]
        k0 = -int(W / 2 / pas)
        for k in range(k0, -k0 + 1):
            for x, y in ((k * pas - bF / 2 - incl / 2, D + HC), (k * pas - bF / 2 + incl / 2, D), (k * pas + bF / 2 - incl / 2, D), (k * pas + bF / 2 + incl / 2, D + HC)):
                if -W / 2 < x < W / 2:
                    pts.append((x, y))
        pts.append((W / 2, D + HC))
        s = [Hachura(pts + [(W / 2, D + HF), (-W / 2, D + HF)], 'AR-CONC', 0.8), s[0], Polilinha(pts, False, 'ACO_PERFIL', 0.35)]
    else:
        s = [Hachura(retangulo(-W / 2, D, W, HF), 'AR-CONC', 0.8), s[0], Linha(-W / 2, D, W / 2, D, 'ACO_PERFIL' if hc > 0 else 'FORMAS_CONC', 0.50)]
        if hc > 0:                                     # corte dentro da nervura: topo da forma tracejado
            s.append(Linha(-W / 2, D + HC, W / 2, D + HC, 'ACO_PERFIL', 0.25, True))
    s += quebra_v(D, D + HF, -W / 2) + quebra_v(D, D + HF, W / 2)
    pi = [(x * q, y * q + D / 2) for x, y in perfil_i_pts(d, bf, tf, tw)]
    s += [Polilinha(pi, True, 'ACO_PERFIL', 0.50, preenchimento='#cfe3e0'), Hachura(pi, 'ANSI31', 0.6)]
    co = ms.get('costura') or {}
    xt = W / 2 + 4.0
    for nome_c, y_c, dy in (('inferior', (D + HC + 25.0 * q) if hc <= 0 else D + HC + 20.0 * q, -1.5), ('superior', D + HF - 25.0 * q, 0.0)):
        x = co.get(nome_c)
        if x:
            m2 = min(x['comp_mm'] * q / 2, W / 2 - 0.5)
            s.append(Linha(-m2, y_c, m2, y_c, 'ARM_LONG', 0.5))
            s += chamada(m2 - 1.0, y_c, xt, y_c + dy, f'Costura {_texto_costura(x)}', 'ARM_LONG')
    for k in range(nf):
        s += _stud((k - (nf - 1) / 2) * st * q, D, ms['stud_d_mm'], ms['stud_h_mm'], q)
    s += chamada((nf - 1) / 2 * st * q + ms['stud_d_mm'] * q * 0.5, D + ms['stud_h_mm'] * q * 0.75, xt, D + HF + 3.5, f'{nf}× pino Ø{brg(ms["stud_d_mm"])}×{brg(ms["stud_h_mm"])}' if nf > 1 else f'Pino Ø{brg(ms["stud_d_mm"])}×{brg(ms["stud_h_mm"])}', 'STUD_BOLT')
    s += chamada(bf / 2 * q, D - tf * q / 2, xt, D * 0.45, ms['perfil_aco'], 'ACO_PERFIL')
    s.append(cota_v(0, D, -W / 2, -4.0, br(d / 10, 1).replace(',0', '')))
    s.append(cota_v(D, D + HF, -W / 2, -4.0, br(hf / 10, 1).replace(',0', '')))
    if hc > 0:
        s.append(cota_v(D, D + HC, -W / 2, -9.0, br(hc / 10, 1).replace(',0', '')))
    s.append(cota_h(-bf / 2 * q, bf / 2 * q, 0, -4.0, br(bf / 10, 1).replace(',0', '')))
    s.append(cota_h(-W / 2, W / 2, D + HF, 6.5, f'bef = {ms["bf_eff_mm"] / 10:.0f}'))
    x_sec = max(lv + 11.0, largura_texto(tit, 2.8, True) + 3.0)
    el += titulo(x_sec, y_sup, 'CORTE A-A', f'1:{e_s}', alt=2.2)
    el += Bloco(s).em(x_sec, y_sup - 8.5)
    barras = [y for x in g['elems'] for y in (x.get('barras') or [x['barra']])]
    meta = {k: ms.get(k) for k in ('stud_d_mm', 'stud_h_mm', 'stud_esp_mm', 'stud_nf', 'eta_i', 'escorada')}
    return Bloco(grupo_bloco(el, f'mista-{barras[0]}', barras, 'viga_mista', f'Viga Mista {nome_grupo(nomes)} ({ms["perfil_aco"]} + laje {hf:.0f} mm)', meta), g, barras)


def _detalhe_conector(ms: dict, d: tuple, esc: int = 5) -> Bloco:
    """Vista ao longo da viga com 3 linhas de pinos: altura, cobrimento, espacamento e nervuras do steel deck."""
    e = 1.0 / esc
    hf, hc, h, ds, tf = ms['hf_mm'], ms.get('hc_mm') or 0.0, ms['stud_h_mm'], ms['stud_d_mm'], d[2]
    s, perp = ms['stud_esp_mm'], hc > 0 and ms.get('nervura') != 'par'
    n = 3 if 2 * s * e <= 90 else 2
    xs = [(k - (n - 1) / 2) * s * e for k in range(n)]
    W = (n - 1) * s * e + max(24.0, 0.5 * s * e if s * e < 60 else 24.0)
    HF = hf * e
    if perp:
        pas, bF = (ms.get('passo_mm') or 274.0) * e, (ms.get('bF_mm') or 137.0) * e
        incl, pts = min(0.12 * pas, (pas - bF) / 2 * 0.8), [(-W / 2, hc * e)]
        k = -int(W / pas) - 2
        while xs[0] + k * pas < W / 2 + pas:
            c = xs[0] + k * pas
            pts += [(x, y) for x, y in ((c - bF / 2 - incl / 2, hc * e), (c - bF / 2 + incl / 2, 0.0), (c + bF / 2 - incl / 2, 0.0), (c + bF / 2 + incl / 2, hc * e)) if -W / 2 < x < W / 2]
            k += 1
        pts.append((W / 2, hc * e))
        el = [Hachura(pts + [(W / 2, HF), (-W / 2, HF)], 'AR-CONC', 0.9), Polilinha(pts, False, 'ACO_PERFIL', 0.35)]
    else:
        el = [Hachura(retangulo(-W / 2, 0, W, HF), 'AR-CONC', 0.9)] + ([Linha(-W / 2, hc * e, W / 2, hc * e, 'ACO_PERFIL', 0.25, True)] if hc else [])
    el.append(Linha(-W / 2, HF, W / 2, HF, 'FORMAS_CONC', 0.50))
    t = max(1.2, tf * e)
    me = retangulo(-W / 2, -t, W, t)
    el += [Hachura(me, 'ANSI31', 0.8), Polilinha(me, True, 'ACO_PERFIL', 0.50)] + quebra_v(-t, HF, -W / 2) + quebra_v(-t, HF, W / 2)
    x_c = (ms.get('costura') or {}).get('inferior')
    if x_c:
        y, dx = (hc + 20.0 if hc else 25.0) * e, x_c['esp_mm'] * e
        k = -int(W / 2 / dx)
        while k * dx + dx / 2 < W / 2 - 1:
            if k * dx + dx / 2 > -W / 2 + 1:
                el.append(Circulo(k * dx + dx / 2, y, max(0.45, x_c['phi_mm'] * e / 2), 'ARM_LONG', '#c62828', 0.05))
            k += 1
    for x in xs:
        el += _stud(x, 0, ds, h, e)
        for k in (-1, 1):
            p = max(0.5, 5.0 * e)
            el.append(Polilinha([(x + k * ds * e / 2, 0), (x + k * (ds * e / 2 + p), 0), (x + k * ds * e / 2, p)], True, 'ACO_LIGACAO', 0.13, preenchimento='#6a1b9a'))
    el.append(cota_v(0, h * e, -W / 2, -4.0, f'{h:.0f}'))
    el.append(cota_v(0, HF, -W / 2, -9.0, f'{hf:.0f}'))
    el.append(cota_v(h * e, HF, W / 2, 4.0, f'{hf - h:.0f}'))
    for a, b in zip(xs, xs[1:]):
        el.append(cota_h(a, b, HF, 4.0, f'{s:.0f}'))
    el += chamada(xs[-1] + ds * e / 2 + 0.4, 0.3, W / 2 + 9.0, -t - 3.0, 'Solda por eletrofusão', 'ACO_LIGACAO', 1.6, sub='em todo o contorno')
    c = Bloco(el).caixa
    el += titulo(c[0], c[3] + 9.0, 'DETALHE DOS CONECTORES', f'1:{esc}', f'vista ao longo da viga · {ms["perfil_aco"]} · cotas em mm', alt=2.2)
    return Bloco(el)


def notas_mistas(ms: dict) -> list[str]:
    n = ['Dimensões em centímetros, salvo indicação. Pinos e chapas em milímetros. Valem as cotas.',
         f'Concreto da laje C{ms["fck_mpa"]:.0f} (fck = {ms["fck_mpa"]:.0f} MPa).',
         f'Conectores tipo pino com cabeça Ø{brg(ms["stud_d_mm"])} mm, fu ≥ 415 MPa, altura após a solda, soldados por eletrofusão (AWS D1.1) na mesa superior limpa e sem pintura.',
         'Ensaiar os conectores por dobramento conforme o plano de qualidade da obra.']
    n.append('Vigas escoradas: manter o escoramento até o concreto atingir a resistência definida em projeto.' if ms['escorada']
             else 'Vigas não escoradas: respeitar a sobrecarga de construção usada no cálculo. Não acumular concreto na concretagem.')
    if ms.get('hc_mm'):
        n.append(f'Steel deck: um grupo de pinos por nervura, no centro dela. Passo {brg(ms["passo_mm"])} mm e largura média {brg(ms["bF_mm"])} mm: conferir com o catálogo da fôrma. Qualificar a solda através da fôrma.')
    if ms.get('laco'):
        n.append(f'Viga de borda: laço em volta dos pinos, no mínimo {br(ms["laco"]["As_cm2"])} cm² por linha de pinos, 25 mm abaixo do topo do pino (NBR 8800 L.1.3.7).')
    return n + ['Costura: barras cruzando a viga, sob a cabeça dos pinos. A armadura da laje que cruza a viga na mesma posição pode ser descontada.',
                'Armadura da laje entre vigas e controle de fissuração: conforme projeto da laje.', 'Conferir medidas na obra antes da fabricação.']


def gerar_pranchas_mistas(modelo_dict: dict, m, r: dict, formato: str = 'A3', carimbo_extra: dict | None = None) -> list[Prancha]:
    dim = r.get('dim') or {}
    mistas = [d['mista'] for _, d in sorted(dim.items()) if not d.get('erro') and d.get('mista') and d['mista'].get('lider', True)]
    if not mistas:
        return []
    grupos = agrupar(mistas, lambda s: (m.barras[s['barra']].secao, round(s['L_m'], 3), s['n_studs_total'], s['stud_d_mm'], s['stud_h_mm'], s['stud_esp_mm'], s.get('stud_nf'), s['escorada'], round(s['eta_i'], 3), round(s['bf_eff_mm']),
                                       round(s.get('contraflecha_mm') or 0), _texto_costura((s.get('costura') or {}).get('inferior')), _texto_costura((s.get('costura') or {}).get('superior'))))
    z = Zonas(formato)
    nome = lambda s: f'VM{s["barra"]}'

    def construir(div, h_sec):
        bls = []
        for g in grupos:
            ms = g['ref']
            d = _perfil_dims(m.secoes[m.barras[ms['barra']].secao])
            es = next((e for e in (5, 10, 20, 25) if (d[0] + ms['hf_mm']) / e <= h_sec and min(ms['bf_eff_mm'], 900) / e <= (62 if formato == 'A4' else 92)), 50)
            pior = max((dim[x['barra']] for x in g['elems']), key=lambda q: q.get('razao') or 0)
            bls.append(melhor_escala(lambda e, g=g, p=pior, es=es: _bloco_viga_mista(g, m, [nome(x) for x in g['elems']], p, e, es), ESC_ELEVACAO, z, h_lim=z.h_max / div))
        vistos = set()                                  # um detalhe por arranjo diferente de conectores (ate 3)
        for g in grupos:
            ms = g['ref']
            k = (ms['stud_d_mm'], ms['stud_h_mm'], ms['stud_esp_mm'], ms['hf_mm'], ms.get('hc_mm'))
            if k not in vistos and len(vistos) < 3:
                vistos.add(k)
                bls.append(_detalhe_conector(ms, _perfil_dims(m.secoes[m.barras[ms['barra']].secao]), 5 if ms['stud_esp_mm'] <= 450 else 10))
        return bls

    def pend(gs):
        ps = []
        for g in gs:
            for x in g['elems']:
                q = dim[x['barra']]
                ps += pendencias_elemento(nome(x), q, x.get('avisos'))
                if (x.get('razao_flecha') or 0) > 1.0005 and not ((q.get('els') or {}).get('razao') or 0) > 1.0005:
                    ps.append(f'{nome(x)}: flecha com inércia efetiva acima do limite L/{x["L_lim"]:.0f} (η = {br(x["razao_flecha"])}).')
        return juntar_pendencias(ps)

    def coluna(bls, k):
        gs = [b.dados for b in bls if b.dados]
        nt = notas('NOTAS GERAIS', notas_mistas(grupos[0]['ref']), z.col_w)
        if not gs:
            return [nt], []
        es = [(g, x) for g in gs for x in g['elems']]
        aco, st, vol = (sum(x[c] for _, x in es) for c in ('peso_aco_kg', 'n_studs_total', 'volume_laje_m3'))
        t1 = tabela('RESUMO DE VIGAS MISTAS', ['ELEM.', 'PERFIL', 'L m', 'PINOS', 'AÇO kg', 'LAJE m³'],
                    [[nome_grupo([nome(x) for x in g['elems']], 3), g['ref']['perfil_aco'], br(g['ref']['L_m']), sum(x['n_studs_total'] for x in g['elems']),
                      br(sum(x['peso_aco_kg'] for x in g['elems']), 1), br(sum(x['volume_laje_m3'] for x in g['elems']))] for g in gs], z.col_w,
                    ['TOTAL', '', '', str(int(st)), br(aco, 1), br(vol)], 'eedddd')
        t3 = tabela('CONECTORES E COSTURA', ['ELEM.', 'PINO mm', 'LINHAS cm', 'QTD.', 'QRd kN', 'COSTURA'],
                    [[nome_grupo([nome(x) for x in g['elems']], 3), f'Ø{brg(g["ref"]["stud_d_mm"])}×{brg(g["ref"]["stud_h_mm"])}', f'{g["ref"].get("stud_nf") or 1}× c/{br(g["ref"]["stud_esp_mm"] / 10, 1)}',
                      sum(x['n_studs_total'] for x in g['elems']), br(g['ref']['Q_Rd_stud_kN'], 1),
                      ' + '.join(_texto_costura(c) for c in (g['ref']['costura']['inferior'], g['ref']['costura']['superior']) if c)] for g in gs], z.col_w, alinhar='eccddc')
        lin, al = [], []
        for g in gs:
            p = max(g['elems'], key=lambda x: max(x['razoes'].values()))
            rz = max(max(p['razoes'].values()), p.get('razao_flecha') or 0)
            if rz > 1.0005:
                al.append(len(lin))
            lin.append([nome_grupo([nome(x) for x in g['elems']], 3), f'{br(p["M_pos_kNm"], 0)} / {br(p["MRd_pos_kNm"], 0)}', f'{br(p["V_max_kN"], 0)} / {br(p["VRd_kN"], 0)}',
                        f'{br(p["flecha_ef_m"] * 1000, 1)} / {br(p["limite_m"] * 1000, 1) if p["limite_m"] < 1e3 else "—"}', br(p['eta_i']), br(rz)])
        t2 = tabela('VERIFICAÇÕES', ['ELEM.', 'Md / MRd kN·m', 'Vd / VRd kN', 'f / flim mm', 'INTER.', 'η'], lin, z.col_w, alinhar='eccccd', alerta=al)
        return [t1, t3, t2] + bloco_pendencias(pend(gs), z.col_w) + bloco_iguais([[nome(x) for x in g['elems']] for g in gs], z.col_w) + ([nt] if k == 0 else []), ([nt] if k else [])

    def criar(k, bls):
        ms = grupos[0]['ref']
        pr = Prancha(id='vigas_mistas' if k == 0 else f'vigas_mistas-{k + 1}', titulo='Vigas Mistas Aço-Concreto (NBR 8800 Anexo L)', tipo='vigas_mistas', formato=formato,
                     carimbo=novo_carimbo(carimbo_extra, (modelo_dict or {}).get('descricao') or 'CalcMetal — Vigas Mistas', 'Vigas mistas — elevações, cortes e conectores',
                                          f'EST-MIS-{k + 1:02d}', fck_texto=f'Laje C{ms["fck_mpa"]:.0f}'))
        es = [x for b in bls if b.dados for x in b.dados['elems']]
        pr.resumo = {'n_vigas': len(es), 'peso_aco_kg': round(sum(x['peso_aco_kg'] for x in es), 1), 'n_studs': int(sum(x['n_studs_total'] for x in es)),
                     'volume_laje_m3': round(sum(x['volume_laje_m3'] for x in es), 2), 'pendencias': pend([b.dados for b in bls if b.dados])}
        return pr
    ops = [(1.0, 60.0), (1.6, 60.0), (2.0, 60.0), (2.6, 38.0 if formato in ('A4', 'A3') else 60.0)]
    return melhor_montagem([lambda o=o: montar(formato, construir(*o), criar, coluna) for o in ops])


def gerar_prancha_mistas(modelo_dict: dict, m, r: dict, formato: str = 'A3', carimbo_extra: dict | None = None) -> Prancha | None:
    """Primeira folha de vigas mistas (compatibilidade)."""
    prs = gerar_pranchas_mistas(modelo_dict, m, r, formato, carimbo_extra)
    return prs[0] if prs else None


# =====================================================================================
# Pilares mistos
# =====================================================================================
def _secao_pilar_misto(sec, esc: int) -> list:
    e, mt = 1.0 / esc, sec.meta
    el = []
    if sec.tipo == 'PMistoR':
        b, h = mt['b_mm'] * e, mt['h_mm'] * e
        q = retangulo(-b / 2, -h / 2, b, h)
        el += [Hachura(q, 'AR-CONC', 0.8), Polilinha(q, True, 'FORMAS_CONC', 0.50)]
        pi = [(x * e, y * e) for x, y in perfil_i_pts(mt['d_a_mm'], mt['bf_a_mm'], mt['tf_a_mm'], mt['tw_a_mm'])]
        el += [Polilinha(pi, True, 'ACO_PERFIL', 0.50, preenchimento='#cfe3e0'), Hachura(pi, 'ANSI31', 0.6)]
        phi = math.sqrt(mt['As_mm2'])* 2 / math.sqrt(4 * math.pi) if mt.get('As_mm2') else 0.0
        o = 45.0 * e                                    # posicao das barras de canto adotada no calculo
        el.append(Polilinha(retangulo(-b / 2 + o * 0.72, -h / 2 + o * 0.72, b - 1.44 * o, h - 1.44 * o), True, 'ARM_ESTRIBO', 0.25))
        for sx in (-1, 1):
            for sy in (-1, 1):
                el.append(Circulo(sx * (b / 2 - o), sy * (h / 2 - o), max(0.5, phi / 2 * e), 'ARM_LONG', '#c62828', 0.05))
        el += chamada(b / 2 - o, h / 2 - o, b / 2 + 4, h / 2 - 1, f'4 barras de canto, As = {br(mt["As_mm2"] / 100)} cm²', 'ARM_LONG', sub='estribos: detalhar conforme NBR 6118')
        el += chamada(mt['bf_a_mm'] / 2 * e, -mt['d_a_mm'] / 2 * e + 0.5, b / 2 + 4, -h / 4, mt['perfil_aco'], 'ACO_PERFIL')
    elif mt.get('subtipo') == 'tubo':
        D = mt['D_mm'] * e
        ci = lambda R: [(R * math.cos(math.pi * k / 32), R * math.sin(math.pi * k / 32)) for k in range(64)]
        b = h = D
        el += [Polilinha(ci(D / 2), True, 'ACO_PERFIL', 0.35, preenchimento='#00695c'), Polilinha(ci(D / 2 - max(0.35, mt['t_mm'] * e)), True, 'ACO_PERFIL', 0.13, preenchimento='#ffffff'),
               Hachura(ci(D / 2 - max(0.35, mt['t_mm'] * e)), 'AR-CONC', 0.8)]
        el += chamada(D / 2 * 0.707, D / 2 * 0.707, b / 2 + 4, h / 2 - 1, f'Tubo Ø{brg(mt["D_mm"])}×{brg(mt["t_mm"])}', 'ACO_PERFIL')
    else:
        b, h, t = mt['B_mm'] * e, mt['H_mm'] * e, max(0.35, mt['t_mm'] * e)
        q = retangulo(-b / 2 + t, -h / 2 + t, b - 2 * t, h - 2 * t)
        el += [Polilinha(retangulo(-b / 2, -h / 2, b, h), True, 'ACO_PERFIL', 0.35, preenchimento='#00695c'), Polilinha(q, True, 'ACO_PERFIL', 0.13, preenchimento='#ffffff'), Hachura(q, 'AR-CONC', 0.8)]
        el += chamada(b / 2, h / 2 - 1.5, b / 2 + 4, h / 2 - 1, f'Tubo {brg(mt["H_mm"])}×{brg(mt["B_mm"])}×{brg(mt["t_mm"])}', 'ACO_PERFIL')
    el += chamada(0 if sec.tipo != 'PMistoR' else -b / 2 + 45 * e * 1.8, 0 if sec.tipo != 'PMistoR' else -h / 2 + 2.0, b / 2 + 4, -h / 2 + 0.5, f'Concreto C{mt["fck_mpa"]:.0f}', 'TEXTOS')
    el += [cota_h(-b / 2, b / 2, -h / 2, -4.0, br(b / e / 10, 1).replace(',0', '')), cota_v(-h / 2, h / 2, -b / 2, -4.0, br(h / e / 10, 1).replace(',0', ''))]
    return el


def gerar_pranchas_pilares_mistos(modelo_dict: dict, m, r: dict, formato: str = 'A3', carimbo_extra: dict | None = None) -> list[Prancha]:
    dim = r.get('dim') or {}
    ps = [{'barra': bid, 'd': d} for bid, d in sorted(dim.items()) if not d.get('erro') and d.get('pilar_misto')]
    if not ps:
        return []
    grupos = agrupar(ps, lambda p: (m.barras[p['barra']].secao, round(p['d']['L'], 3)))
    z = Zonas(formato)

    def bloco(g, e_l, e_s):
        p = g['ref']
        sec, L = m.secoes[m.barras[p['barra']].secao], p['d']['L'] * 1000
        e = 1.0 / e_l
        w, H = sec.dims[1] * 1000 * e if len(sec.dims) > 1 else sec.dims[0] * 1000 * e, L * e
        cam = 'FORMAS_CONC' if sec.tipo == 'PMistoR' else 'ACO_PERFIL'
        q = retangulo(0, 0, w, H)
        el = ([Hachura(q, 'AR-CONC', 0.8)] if sec.tipo == 'PMistoR' else []) + [Polilinha(q, True, cam, 0.50, preenchimento=None if sec.tipo == 'PMistoR' else '#eaf4f2')]
        if sec.tipo == 'PMistoR':
            bf = sec.meta['bf_a_mm'] * e
            el += [Linha(w / 2 + s * bf / 2, 0, w / 2 + s * bf / 2, H, 'ACO_PERFIL', 0.35, True) for s in (-1, 1)]
        for y in (0, H):
            el += [Linha(-4, y, 0, y, 'FORMAS_CONC', 0.35), Linha(w, y, w + 4, y, 'FORMAS_CONC', 0.35)]
        el.append(cota_v(0, H, -4.0, -3.0, f'{L / 10:.0f}'))
        nz = {tuple(sorted((round(m.nos[m.barras[x['barra']].ni].z, 3), round(m.nos[m.barras[x['barra']].nf].z, 3)))) for x in g['elems']}
        if len(nz) == 1:
            for y, v in zip((0, H), nz.pop()):
                el += nivel(w + 2.0, y, v)
        y_sup = H + 14.0
        nomes = [f'P{x["barra"]}' for x in g['elems']]
        el += titulo(-10.0, y_sup, nome_grupo(nomes, contar=False) + (f'  —  {g["n"]}×' if g['n'] > 1 else ''), f'1:{e_l}', sec.nome)
        xs = max(w + 18.0, Bloco(el).caixa[2] + 5.0)
        el += titulo(xs, y_sup, 'SEÇÃO', f'1:{e_s}', alt=2.2)
        el += Bloco(_secao_pilar_misto(sec, e_s)).em(xs, y_sup - 9.0)
        bs = [x['barra'] for x in g['elems']]
        return Bloco(grupo_bloco(el, f'pmisto-{bs[0]}', bs, 'pilar_misto', f'Pilar misto {nome_grupo(nomes)} ({sec.nome})'), g, bs)

    def pend(gs):
        return juntar_pendencias([t for g in gs for x in g['elems'] for t in pendencias_elemento(f'P{x["barra"]}', x['d'], [])])

    def coluna(bls, k):
        gs = [b.dados for b in bls]
        lin, al = [], []
        for g in gs:
            p = max(g['elems'], key=lambda x: x['d'].get('razao') or 0)
            q = p['d']['pilar_misto']
            if (p['d'].get('razao') or 0) > 1.0005:
                al.append(len(lin))
            lin.append([nome_grupo([f'P{x["barra"]}' for x in g['elems']], 3), br(q['NRd_kN'], 0), br(q['MRd_y0_kNm'], 1), br(q['MRd_z0_kNm'], 1), br(q['delta']), br(q['lam0']), br(p['d'].get('razao') or 0)])
        t = tabela('QUADRO DE PILARES MISTOS', ['ELEM.', 'NRd kN', 'MRd,y kN·m', 'MRd,z kN·m', 'δ', 'λ0', 'η'], lin, z.col_w, alinhar='edddddd', alerta=al)
        lm = []
        for g in gs:
            s = m.secoes[m.barras[g['ref']['barra']].secao]
            Lt = sum(x['d']['L'] for x in g['elems'])
            lm.append([nome_grupo([f'P{x["barra"]}' for x in g['elems']], 3), br(Lt), br(s.meta['Aa'] * 7850 * Lt, 1), br(s.meta['Ac'] * Lt, 3)])
        t2 = tabela('MATERIAIS', ['ELEM.', 'COMP. m', 'AÇO DO PERFIL kg', 'CONCRETO m³'], lm, z.col_w, alinhar='eddd')
        n = ['Dimensões em centímetros, salvo indicação. Perfis em milímetros. Valem as cotas.',
             'Pilares preenchidos: prever furos de respiro no topo e na base de cada lance (segurança em incêndio e concretagem).',
             'Introdução de cargas e ligações com as vigas: detalhar conforme NBR 8800, Anexo M.', 'Conferir medidas na obra antes da fabricação.']
        return [t, t2] + bloco_pendencias(pend(gs), z.col_w) + bloco_iguais([[f'P{x["barra"]}' for x in g['elems']] for g in gs], z.col_w) + [notas('NOTAS GERAIS', n, z.col_w)], []

    def criar(k, bls):
        return Prancha(id='pilares_mistos' if k == 0 else f'pilares_mistos-{k + 1}', titulo='Pilares Mistos Aço-Concreto (NBR 8800 Anexo M)', tipo='pilares_mistos', formato=formato,
                       resumo={'pendencias': pend([b.dados for b in bls])},
                       carimbo=novo_carimbo(carimbo_extra, (modelo_dict or {}).get('descricao') or 'CalcMetal — Pilares Mistos', 'Pilares mistos — elevações e seções', f'EST-PMI-{k + 1:02d}'))

    def construir(h):
        out = []
        for g in grupos:
            s = m.secoes[m.barras[g['ref']['barra']].secao]
            es = next((e for e in (5, 10, 20) if max(s.dims[:2]) * 1000 / e <= 45), 25)
            out.append(melhor_escala(lambda e, g=g, es=es: bloco(g, e, es), ESC_ELEVACAO, z, h_lim=h))
        return out
    return melhor_montagem([lambda h=h: montar(formato, construir(h), criar, coluna) for h in (z.h_max, z.h_max / 1.5, z.h_max / 2.1)])
