"""Pranchas executivas de estruturas metalicas: elevacoes, planta, secoes, ligacoes e listas."""
from __future__ import annotations
import math

from .. import detalhamento as DT
from .. import lista_material as LM
from ..dimensionamento.comum import CONCRETO_TIPOS, MISTA_TIPOS, PILAR_MISTO_TIPOS
from .modelo_prancha import (
    Prancha, Grupo, Linha, Polilinha, Circulo, Hachura, Texto, br, brg, largura_texto, novo_carimbo,
)
from .layout import Bloco, Zonas, melhor_escala, montar, notas, tabela
from .perfis_desenho import bloco_perfil, contornos
from .planta_formas import Rotulos, TOL, eixos_planta, nome_eixo, valores, vertical
from .simbologia import (
    ESC_ELEVACAO, bolha_eixo, chamada, cota_h, cota_v, cotas_cadeia_h, cotas_cadeia_v, nivel, quebra_h, quebra_v, retangulo,
    solda_filete, titulo,
)
from .detalhar_concreto import bloco_pendencias
from . import detalhes_apoio as DA
# compatibilidade: vigas mistas ficam em modulo proprio
from .detalhar_mistas import gerar_prancha_mistas, gerar_pranchas_mistas  # noqa: F401

FORA_DA_LISTA = MISTA_TIPOS | PILAR_MISTO_TIPOS       # detalhados na prancha de mistas
ORDEM_PAPEL = {'D': 0, 'M': 1, 'B': 2, 'P': 3}


def _metalicas(m) -> list:
    return [b for b in m.barras.values() if m.secoes[b.secao].tipo not in CONCRETO_TIPOS]


def _altura_visivel_m(m, an, b, normal: tuple) -> float:
    """Altura do perfil vista num plano de normal dada (m), pelos eixos locais da analise."""
    d = m.secoes[b.secao].dims or [0.05]
    h, w = d[0], (d[1] if len(d) > 1 and m.secoes[b.secao].tipo not in ('TC', 'RED') else d[0])
    if m.secoes[b.secao].tipo in MISTA_TIPOS:
        w = 0.15
    R = getattr(getattr(an, 'barras_calc', {}).get(b.id), 'R', None)
    if R is None:
        return h
    # direcao no plano perpendicular a barra: n x eixo
    ax = [float(v) for v in R[0]]
    q = (normal[1] * ax[2] - normal[2] * ax[1], normal[2] * ax[0] - normal[0] * ax[2], normal[0] * ax[1] - normal[1] * ax[0])
    n = math.sqrt(sum(v * v for v in q)) or 1.0
    py = abs(sum(float(R[1][i]) * q[i] for i in range(3))) / n
    pz = abs(sum(float(R[2][i]) * q[i] for i in range(3))) / n
    return max(h * pz, w * py, min(h, w))


def _planos(m, bs, papel) -> list[dict]:
    """Planos verticais de elevacao (porticos e trelicas), com os iguais agrupados."""
    ns = {n for b in bs for n in (b.ni, b.nf)}
    lx = max(m.nos[n].x for n in ns) - min(m.nos[n].x for n in ns)
    ly = max(m.nos[n].y for n in ns) - min(m.nos[n].y for n in ns)
    vistas = []
    for fixo, hor, livre in (('y', 'x', ly), ('x', 'y', lx)):
        planos = valores([getattr(m.nos[n], fixo) for n in ns])
        for p in planos:
            q = [b for b in bs if abs(getattr(m.nos[b.ni], fixo) - p) < TOL and abs(getattr(m.nos[b.nf], fixo) - p) < TOL]
            inc = [b for b in q if not vertical(m, b)]
            if not inc:
                continue
            cols = {round(getattr(m.nos[b.ni], hor), 2) for b in q if papel.get(b.id) == 'P'}
            zs = valores([m.nos[n].z for b in inc for n in (b.ni, b.nf)])
            hs = valores([getattr(m.nos[n], hor) for b in q for n in (b.ni, b.nf)])
            plana = livre < TOL
            if plana or len(cols) >= 2 or (fixo == 'y' and len(inc) >= 3 and len(zs) >= 2) or (fixo == 'x' and lx < TOL):
                sig = tuple(sorted(tuple(sorted(((round(getattr(m.nos[n], hor), 2), round(m.nos[n].z, 2)) for n in (b.ni, b.nf)))) + (b.secao,) for b in q))
                vistas.append({'fixo': fixo, 'hor': hor, 'pos': [p], 'barras': q, 'sig': (fixo, sig), 'largura': hs[-1] - hs[0]})
    out: dict = {}
    for v in vistas:
        if v['sig'] in out:
            out[v['sig']]['pos'].append(v['pos'][0])
            out[v['sig']].setdefault('iguais', []).append(v['barras'])
        else:
            out[v['sig']] = v
    return list(out.values())


def _eixos_colunas(m, bs, papel) -> tuple[list, list]:
    ap = [m.nos[n] for b in bs if papel.get(b.id) == 'P' for n in (b.ni, b.nf)] or [m.nos[n] for b in bs for n in (b.ni, b.nf) if any(m.nos[n].apoio)]
    ap = ap or [m.nos[n] for b in bs for n in (b.ni, b.nf)]
    return valores([n.x for n in ap]), valores([n.y for n in ap])


def _nome_plano(p, fixo, vx, vy, plano_unico, m=None) -> str:
    vs = vy if fixo == 'y' else vx
    i = next((k for k, v in enumerate(vs) if abs(v - p) < TOL), None)
    if plano_unico:
        return ''
    return nome_eixo(i, fixo == 'y', p, m) if i is not None else f'{fixo}={br(p)}'


def _elevacao(m, an, vista, papel, lm, vx, vy, esc: int, unico: bool, conjunto: dict | None = None) -> Bloco:
    e = 1000.0 / esc
    hor = vista['hor']
    co = lambda n: getattr(m.nos[n], hor) * e
    normal = (0.0, 1.0, 0.0) if vista['fixo'] == 'y' else (1.0, 0.0, 0.0)
    bs = sorted(vista['barras'], key=lambda b: ORDEM_PAPEL.get(papel.get(b.id), 0))
    ids = {b.id for b in bs}
    el, rot, meia = [], Rotulos(), {}
    for b in bs:
        xa, ya, xb, yb = co(b.ni), m.nos[b.ni].z * e, co(b.nf), m.nos[b.nf].z * e
        L = math.hypot(xb - xa, yb - ya)
        if L < 0.2:
            continue
        nx, ny = -(yb - ya) / L, (xb - xa) / L
        hw = max(0.30, _altura_visivel_m(m, an, b, normal) * e / 2)
        meia[b.id] = hw
        sec = m.secoes[b.secao]
        g = Grupo(f'met-{b.id}', b.id, 'metalica', f'Barra {b.id} — {b.secao}', barras=[b.id])
        g.itens.append(Polilinha([(xa + nx * hw, ya + ny * hw), (xb + nx * hw, yb + ny * hw), (xb - nx * hw, yb - ny * hw), (xa - nx * hw, ya - ny * hw)],
                                 True, 'ACO_PERFIL', 0.35, preenchimento='#eaf4f2'))
        tf = (sec.dims[2] if len(sec.dims) >= 4 and sec.tipo in ('W', 'HP', 'CS', 'CVS', 'VS', 'I', 'IPE', 'HE') else sec.dims[-1] if sec.dims else 0) * e
        if hw > 1.4:                                   # mesas do perfil em pena fina
            k = hw - max(0.35, tf)
            for s in (-1, 1):
                g.itens.append(Linha(xa + s * nx * k, ya + s * ny * k, xb + s * nx * k, yb + s * ny * k, 'ACO_PERFIL', 0.13))
        el.append(g)
        rot.reservar_barra(xa, ya, xb, yb, hw)
    # Marca de cada peca (uma vez por peca)
    txts = []
    for mk in lm['marcas']:
        for peca in mk['pecas_modelo']:
            q = [i for i in peca if i in ids and i in meia]
            if not q:
                continue
            b = m.barras[q[len(q) // 2]]
            xa, ya, xb, yb = co(b.ni), m.nos[b.ni].z * e, co(b.nf), m.nos[b.nf].z * e
            L = math.hypot(xb - xa, yb - ya)
            ang = math.degrees(math.atan2(yb - ya, xb - xa))
            ang += 180 if ang > 90.1 else (180 if ang < -89.9 else 0)
            nx, ny = -math.sin(math.radians(ang)), math.cos(math.radians(ang))
            comp = f'{mk["marca"]}  {mk["perfil"]}'
            ops = ([comp] if largura_texto(comp, 1.8, True) < 0.85 * L else []) + [mk['marca']]
            cand = [Texto(xa + (xb - xa) * f + nx * s * (meia[b.id] + 0.9), ya + (yb - ya) * f + ny * s * (meia[b.id] + 0.9), t, h, 'TEXTOS', 'centro',
                          'base' if s > 0 else 'topo', ang, True, fundo=True)
                    for h in (1.8, 1.5) for t in ops for s in (1, -1) for f in (0.5, 0.4, 0.6, 0.28, 0.72)]
            t = rot.por(cand)
            if t is None:                              # sem espaco ao lado: marca sobre a propria barra
                t = rot.por([Texto(xa + (xb - xa) * f, ya + (yb - ya) * f, mk['marca'], h, 'TEXTOS', 'centro', 'meio', ang, True, fundo=True)
                             for h in (1.8, 1.5) for f in (0.5, 0.4, 0.6, 0.3, 0.7)], True)
            if t:
                txts.append(t)
    el += txts
    ns = {n for b in bs for n in (b.ni, b.nf)}
    zmin = min(m.nos[n].z for n in ns)
    for n in ns:
        no = m.nos[n]
        if any(no.apoio) and not conjunto:
            X, Z = co(n), no.z * e
            if all(no.apoio):
                p = retangulo(X - 3.2, Z - 2.2, 6.4, 2.2)
                el += [Hachura(p, 'ANSI31', 0.7), Linha(X - 3.2, Z, X + 3.2, Z, 'APOIOS', 0.50)]
            else:
                el += [Polilinha([(X, Z), (X - 1.8, Z - 2.8), (X + 1.8, Z - 2.8)], True, 'APOIOS', 0.35), Linha(X - 2.8, Z - 2.8, X + 2.8, Z - 2.8, 'APOIOS', 0.35)]
    # Cotas, eixos e niveis
    vs = vx if hor == 'x' else vy
    todos = valores([getattr(m.nos[n], hor) for n in ns])
    vs = [v for v in vs if todos[0] - TOL <= v <= todos[-1] + TOL] or [todos[0], todos[-1]]
    ext = valores(vs + [todos[0], todos[-1]])
    cx = Bloco(list(el)).caixa
    ex, eixos, y0 = [], [], cx[1]
    mm = lambda a, b: f'{(b - a) * 1000:.0f}'
    d = -5.0
    vaos = [v for v in todos if any(abs(v - q) < TOL for q in todos)]
    if len(todos) > len(ext) and min((b - a) for a, b in zip(todos, todos[1:])) * e >= 6.0:
        ex += cotas_cadeia_h([v * e for v in vaos], y0, d, [mm(a, b) for a, b in zip(vaos, vaos[1:])])
        d -= 5.0
    ex += cotas_cadeia_h([v * e for v in ext], y0, d, [mm(a, b) for a, b in zip(ext, ext[1:])])
    if len(ext) > 2:
        d -= 5.0
        ex.append(cota_h(ext[0] * e, ext[-1] * e, y0, d, mm(ext[0], ext[-1])))
    ult = None
    for i, v in enumerate([] if conjunto else (vx if hor == 'x' else vy)):
        if todos[0] - TOL <= v <= todos[-1] + TOL and (ult is None or v * e - ult >= 7.0):
            eixos += [Linha(v * e, y0 + d - 4.0, v * e, cx[3] + 2.0, 'EIXOS', 0.13, 'eixo')]
            eixos += bolha_eixo(v * e, y0 + d - 7.2, nome_eixo(i, hor == 'y', v, m))
            ult = v * e
    if conjunto:                                       # altura da trelica em cada extremidade
        ext_z = [[m.nos[n].z for n in ns if abs(getattr(m.nos[n], hor) - v) < TOL] for v in (todos[0], todos[-1])]
        for q, x, s in ((ext_z[0], cx[0], -1), (ext_z[1], cx[2], 1)):
            if max(q) - min(q) > TOL:
                ex.append(cota_v(min(q) * e, max(q) * e, x, s * 5.0, mm(min(q), max(q))))
    zcol = [] if conjunto else valores([zmin] + [max(m.nos[n].z for n in (b.ni, b.nf)) for b in bs if papel.get(b.id) == 'P'] + [max(m.nos[n].z for n in ns)])
    zc = zcol[:1] + [z for a, z in zip(zcol, zcol[1:]) if (z - a) * e >= 3.0]
    ex += cotas_cadeia_v([z * e for z in zc], cx[0], -5.0, [mm(a, b) for a, b in zip(zc, zc[1:])])
    if len(zc) > 2:
        ex.append(cota_v(zc[0] * e, zc[-1] * e, cx[0], -10.0, mm(zc[0], zc[-1])))
    if not conjunto:
        for z in zc:
            ex += nivel(cx[2] + 2.0, z * e, z)
    el = eixos + ex + el
    # Titulo com a inclinacao da cobertura
    incl = valores([round(abs(m.nos[b.nf].z - m.nos[b.ni].z) / abs(getattr(m.nos[b.nf], hor) - getattr(m.nos[b.ni], hor)) * 100, 1)
                    for b in bs if papel.get(b.id) == 'B' and abs(getattr(m.nos[b.nf], hor) - getattr(m.nos[b.ni], hor)) > TOL], 0.2)
    incl = [i for i in incl if i > 0.5]
    sub = 'cotas em mm' + (f'  ·  i = {br(incl[-1], 1)} %' if len(incl) == 1 else '')
    nomes = [_nome_plano(p, vista['fixo'], vx, vy, unico, m) for p in vista['pos']]
    tit = 'ELEVAÇÃO' + (f' — {"EIXO" if len(nomes) == 1 else "EIXOS"} ' + '='.join(nomes) if nomes[0] else ' — ESTRUTURA METÁLICA')
    if len(nomes) > 1:
        tit += f'  ({len(nomes)}×)'
    if conjunto:
        tit = f'CONJUNTO {conjunto["conjunto"]}' + (f'  —  {conjunto["qtd"]}×' if conjunto['qtd'] > 1 else '')
        sub += f'  ·  {br(conjunto["kg_un"], 1)} kg/un'
    cx = Bloco(el).caixa
    el += titulo(cx[0], cx[3] + 11.0, tit, f'1:{esc}', sub)
    return Bloco(el, barras=[b.id for q in [vista['barras']] + vista.get('iguais', []) for b in q])


def _vista_conjunto(m, c: dict) -> dict | None:
    """Vista de um conjunto de fabricacao (trelica) contido num plano vertical; None se nao for o caso."""
    bs = [m.barras[i] for i in c['instancias'][0]]
    ns = [m.nos[n] for b in bs for n in (b.ni, b.nf)]
    for fixo, hor in (('y', 'x'), ('x', 'y')):
        v = [getattr(n, fixo) for n in ns]
        if max(v) - min(v) < TOL:
            return {'fixo': fixo, 'hor': hor, 'pos': [v[0]], 'barras': bs}
    return None


def _planta(m, an, bs, papel, lm, vistas_ids: set, vx, vy, esc: int) -> Bloco:
    """Planta da estrutura metalica; marca so as pecas que nao aparecem nas elevacoes."""
    e = 1000.0 / esc
    el, rot, txt = [], Rotulos(), []
    hor = [b for b in bs if not vertical(m, b)]
    for b in sorted(hor, key=lambda q: max(m.nos[q.ni].z, m.nos[q.nf].z)):
        a, z = m.nos[b.ni], m.nos[b.nf]
        xa, ya, xb, yb = a.x * e, a.y * e, z.x * e, z.y * e
        L = math.hypot(xb - xa, yb - ya)
        if L < 0.2:
            continue
        nx, ny = -(yb - ya) / L, (xb - xa) / L
        hw = max(0.25, _altura_visivel_m(m, an, b, (0.0, 0.0, 1.0)) * e / 2)
        g = Grupo(f'metp-{b.id}', b.id, 'metalica', f'Barra {b.id} — {b.secao}', barras=[b.id])
        g.itens.append(Polilinha([(xa + nx * hw, ya + ny * hw), (xb + nx * hw, yb + ny * hw), (xb - nx * hw, yb - ny * hw), (xa - nx * hw, ya - ny * hw)],
                                 True, 'ACO_PERFIL', 0.25, preenchimento='#eaf4f2'))
        el.append(g)
    for mk in lm['marcas']:
        for peca in mk['pecas_modelo']:
            q = [i for i in peca if i not in vistas_ids and not vertical(m, m.barras[i])]
            if not q:
                continue
            b = m.barras[q[len(q) // 2]]
            a, z = m.nos[b.ni], m.nos[b.nf]
            ang = math.degrees(math.atan2(z.y - a.y, z.x - a.x))
            ang += 180 if ang > 90.1 or ang < -89.9 else 0
            nx, ny = -math.sin(math.radians(ang)), math.cos(math.radians(ang))
            hw = max(0.25, _altura_visivel_m(m, an, b, (0.0, 0.0, 1.0)) * e / 2) + 0.8
            t = rot.por([Texto((a.x + (z.x - a.x) * f) * e + nx * s * hw, (a.y + (z.y - a.y) * f) * e + ny * s * hw, mk['marca'], 1.8, 'TEXTOS', 'centro',
                               'base' if s > 0 else 'topo', ang, True, fundo=True) for s in (1, -1) for f in (0.5, 0.35, 0.65)])
            if t:
                txt.append(t)
    for b in bs:
        if papel.get(b.id) == 'P':
            n = m.nos[b.ni]
            hx, hy = (max(0.8, _altura_visivel_m(m, an, b, q) * e) for q in ((0.0, 1.0, 0.0), (1.0, 0.0, 0.0)))
            el.append(Polilinha(retangulo(n.x * e - hx / 2, n.y * e - hy / 2, hx, hy), True, 'ACO_PERFIL', 0.50, preenchimento='#00695c'))
    el += txt
    c = Bloco(el).caixa
    folga = max(5.0, c[3] - vy[-1] * e + 2.0, vx[0] * e - c[0] + 2.0)
    el = eixos_planta(vx, vy, 0, 0, e, 0, 0, folga, m) + el
    c = Bloco(el).caixa
    el += titulo(c[0], c[3] + 11.0, 'PLANTA DA ESTRUTURA METÁLICA', f'1:{esc}', 'cotas em cm; marcas das peças fora das elevações')
    return Bloco(el, barras=[b.id for b in bs])


def _detalhe_solda(tp: dict, lig: dict | None, eletrodo: str, esc: int, m) -> Bloco:
    """Detalhe da ligacao soldada com alturas, angulo e filete reais, visto no plano das barras."""
    e = 1.0 / esc
    lig = lig or {}
    h0, hb = float(lig.get('h0') or 80.0) * e, float(lig.get('hb') or 60.0) * e
    th = float(lig.get('theta') or 90.0)
    th = 180.0 - th if th > 90.0 else th
    a = math.radians(th)
    fundo = '#eaf4f2'
    el = []
    if lig.get('passante'):                            # planta: a peca continua cruza a viga de apoio
        xl, yl = max(1.2 * h0, hb / 2 + 9.0), h0 / 2 + 8.0
        el += [Polilinha(retangulo(-xl, -h0 / 2, 2 * xl, h0), True, 'ACO_PERFIL', 0.05, preenchimento=fundo),
               Linha(-xl, h0 / 2, xl, h0 / 2, 'ACO_PERFIL', 0.50), Linha(-xl, -h0 / 2, xl, -h0 / 2, 'ACO_PERFIL', 0.50)]
        el += quebra_v(-h0 / 2, h0 / 2, -xl) + quebra_v(-h0 / 2, h0 / 2, xl)
        el += [Polilinha(retangulo(-hb / 2, -yl, hb, 2 * yl), True, 'ACO_PERFIL', 0.05, preenchimento='#ffffff'),
               Linha(-hb / 2, -yl, -hb / 2, yl, 'ACO_PERFIL', 0.50), Linha(hb / 2, -yl, hb / 2, yl, 'ACO_PERFIL', 0.50)]
        el += quebra_h(-hb / 2, hb / 2, yl) + quebra_h(-hb / 2, hb / 2, -yl)
        el += [Linha(-xl - 2, 0, xl + 2, 0, 'EIXOS', 0.13, 'eixo'), Linha(0, -yl - 2, 0, yl + 2, 'EIXOS', 0.13, 'eixo')]
        lw = min(tp['l'] * e, h0)
        n = max(3, int(lw / 0.7))
        for s in (-1, 1):
            el += [Linha(s * hb / 2, -lw / 2 + lw * k / n - 0.25, s * (hb / 2 + 0.8), -lw / 2 + lw * k / n + 0.25, 'ACO_LIGACAO', 0.25) for k in range(n + 1)]
        el += solda_filete(-hb / 2 - 0.4, lw / 2 - 0.4, -xl - 2.0, yl, tp['w'], tp['l'], tp.get('cordoes', 2) >= 2, eletrodo)
    elif th < 30.0:                                      # barras quase alinhadas: emenda de topo
        xl = max(0.8 * h0, 14.0)
        c, s = math.cos(a), math.sin(a)
        el += [Polilinha(retangulo(-xl, -h0 / 2, xl, h0), True, 'ACO_PERFIL', 0.05, preenchimento=fundo),
               Linha(-xl, h0 / 2, 0, h0 / 2, 'ACO_PERFIL', 0.50), Linha(-xl, -h0 / 2, 0, -h0 / 2, 'ACO_PERFIL', 0.50)]
        dy = -xl * s / c
        el += [Polilinha([(0, -hb / 2), (0, hb / 2), (xl, hb / 2 + dy), (xl, -hb / 2 + dy)], True, 'ACO_PERFIL', 0.05, preenchimento='#ffffff'),
               Linha(0, hb / 2, xl, hb / 2 + dy, 'ACO_PERFIL', 0.50), Linha(0, -hb / 2, xl, -hb / 2 + dy, 'ACO_PERFIL', 0.50),
               Linha(0, -max(h0, hb) / 2, 0, max(h0, hb) / 2, 'ACO_PERFIL', 0.50)]
        el += quebra_v(-h0 / 2, h0 / 2, -xl) + quebra_v(-hb / 2 + dy, hb / 2 + dy, xl)
        el += [Linha(-xl - 2, 0, 0, 0, 'EIXOS', 0.13, 'eixo'), Linha(0, 0, xl + 2, dy * (xl + 2) / xl, 'EIXOS', 0.13, 'eixo')]
        lw = min(tp['l'] * e, hb)
        n = max(3, int(lw / 0.7))
        el += [Linha(-0.6, -lw / 2 + lw * k / n - 0.25, 0.6, -lw / 2 + lw * k / n + 0.25, 'ACO_LIGACAO', 0.25) for k in range(n + 1)]
        if th > 0.5:
            el.append(Texto(xl * 0.5, 0.8, f'{th:.0f}°', 1.6, 'TEXTOS', 'centro', fundo=True))
        el += solda_filete(-0.4, lw / 2 - 0.4, -xl * 0.45, h0 / 2 + 6.0, tp['w'], tp['l'], tp.get('cordoes', 2) >= 2, eletrodo)
    else:
        pe = hb / math.sin(a)                          # base da barra sobre a face do banzo
        xl = max(pe / 2 + 9.0, 0.7 * h0 + 6.0)
        el += [Polilinha(retangulo(-xl, -h0, 2 * xl, h0), True, 'ACO_PERFIL', 0.05, preenchimento=fundo),
               Linha(-xl, 0, xl, 0, 'ACO_PERFIL', 0.50), Linha(-xl, -h0, xl, -h0, 'ACO_PERFIL', 0.50)]
        el += quebra_v(-h0, 0, -xl) + quebra_v(-h0, 0, xl)
        ux, uy = math.cos(a), math.sin(a)
        hv = max(14.0, 1.6 * hb) * uy
        dx = ux / uy * hv
        el.append(Polilinha([(-pe / 2, 0), (pe / 2, 0), (pe / 2 + dx, hv), (-pe / 2 + dx, hv)], True, 'ACO_PERFIL', 0.05, preenchimento='#ffffff'))
        el += [Linha(-pe / 2, 0, -pe / 2 + dx, hv, 'ACO_PERFIL', 0.50), Linha(pe / 2, 0, pe / 2 + dx, hv, 'ACO_PERFIL', 0.50)]
        el += quebra_h(-pe / 2 + dx, pe / 2 + dx, hv)
        el += [Linha(-ux / uy * h0 / 2 - ux * 2, -h0 / 2 - uy * 2, dx + ux * 3, hv + uy * 3, 'EIXOS', 0.13, 'eixo'), Linha(-xl - 2, -h0 / 2, xl + 2, -h0 / 2, 'EIXOS', 0.13, 'eixo')]
        lw = min(tp['l'] * e, pe)
        p = max(0.6, tp['w'] * e)
        n = max(3, int(lw / 0.7))
        el += [Linha(-lw / 2 + lw * k / n - 0.25, 0, -lw / 2 + lw * k / n + 0.25, p + 0.25, 'ACO_LIGACAO', 0.25) for k in range(n + 1)]
        sg = 1.0
        if lig.get('pilar') and abs(th - 90.0) <= 0.5:  # topo do pilar: viga em cima, pilar embaixo
            if lig.get('cortado'):                     # rotula no calculo: pontas das duas pecas
                el.append(Linha(0, -h0, 0, 0, 'ACO_PERFIL', 0.50))
            for it in el:
                if isinstance(it, Linha):
                    it.y1, it.y2 = -it.y1, -it.y2
                elif isinstance(it, Polilinha):
                    it.pts = [(q[0], -q[1], *q[2:]) for q in it.pts]
            sg = -1.0
        if abs(th - 90.0) > 0.5:
            el.append(Polilinha([(pe / 2 + 4.5 * math.cos(a * k / 10), 4.5 * math.sin(a * k / 10)) for k in range(11)], False, 'COTAS', 0.13))
            el.append(Texto(pe / 2 + 5.8, 1.2, f'{th:.0f}°', 1.6, 'TEXTOS'))
        el += solda_filete(-lw / 2 + 0.4, sg * 0.4, -xl - 2.0, sg * max(6.0, 0.55 * hv), tp['w'], tp['l'], tp.get('cordoes', 2) >= 2, eletrodo)
    c = Bloco(el).caixa
    y = c[1] - 1.5
    txt = [f'{tp["perfil"]} em', f'{tp["banzo"]}']
    if lig.get('passante'):
        txt = [f'{tp["perfil"]} contínua sobre', f'{tp["banzo"]}  (planta)']
    elif lig.get('pilar') and lig.get('cortado'):
        txt.append('Viga em duas peças: cordão dividido entre elas')
    for t in txt:
        el.append(Texto(c[0], y, t, 1.6, 'TEXTOS', valign='topo'))
        y -= 2.7
    ruim = (tp.get('razao') or 0) > 1.0005
    el.append(Texto(c[0], y, f'{tp["n"]} {"ligação" if tp["n"] == 1 else "ligações"}  ·  η = {br(tp.get("razao") or 0)}' + ('  NÃO ATENDE' if ruim else ''), 1.6,
                    'ALERTAS' if ruim else 'COTAS', valign='topo', negrito=ruim))
    falta = cordao_sem_espaco(tp, lig)
    if falta:
        el.append(Texto(c[0], y - 2.7, f'Cordão de {tp["l"]:.0f} mm não cabe: há {falta:.0f} mm', 1.6, 'ALERTAS', valign='topo', negrito=True))
    el += titulo(c[0], c[3] + 9.5, f'LIGAÇÃO {tp["tipo"]}', f'1:{esc}', alt=2.2)
    return Bloco(el)


def ligacao_do_tipo(solda: dict, tipo: str) -> dict | None:
    """Ligacao que representa o tipo: a de menor contato disponivel para o cordao; empate, a de viga emendada."""
    return min((g for g in solda['ligacoes'] if g.get('tipo') == tipo), key=lambda g: (g.get('l_disp') or 1e9, not g.get('cortado')), default=None)


def cordao_sem_espaco(tp: dict, lig: dict | None) -> float:
    """Comprimento disponivel (mm) quando o cordao pedido e maior que o contato; 0 se couber."""
    d = float((lig or {}).get('l_disp') or 0.0)
    return d if d and tp['l'] > d + 0.5 else 0.0


def _detalhe_chapa(ch: dict, contorno: list, esc: int) -> Bloco:
    e = 1.0 / esc
    pts = [(x * e, y * e) for x, y in contorno]
    el = [Hachura(pts, 'ANSI31', 1.2), Polilinha(pts, True, 'ACO_LIGACAO', 0.50)]
    c = Bloco(el).caixa
    el += [cota_h(c[0], c[2], c[1], -4.0, f'{(c[2] - c[0]) / e:.0f}'), cota_v(c[1], c[3], c[0], -4.0, f'{(c[3] - c[1]) / e:.0f}')]
    c = Bloco(el).caixa
    el += titulo(c[0], c[3] + 9.0, f'CHAPA {ch["marca"]}  t = {brg(ch["t"])}', f'1:{esc}', f'{ch["qtd"]}×', alt=2.2)
    return Bloco(el)


def _detalhe_base(sec) -> Bloco:
    """Detalhe tipico (sem escala, sem dimensionamento) da base do pilar metalico."""
    el = []
    cs = contornos(sec)
    xs, ys = [p[0] for c, _ in cs for p in c] or [0, 1], [p[1] for c, _ in cs for p in c] or [0, 1]
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    e = 16.0 / max(w, h, 1.0)
    # Planta
    B, H = w * e + 14.0, h * e + 14.0
    el.append(Polilinha(retangulo(-B / 2, -H / 2, B, H), True, 'ACO_LIGACAO', 0.50))
    mx, my = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    for ext, inte in cs:
        for q, cor in ((ext, '#cfe3e0'), (inte, '#ffffff')):
            if q:
                el.append(Polilinha([((x - mx) * e, (y - my) * e) for x, y in q], True, 'ACO_PERFIL', 0.35, preenchimento=cor))
    for sx in (-1, 1):
        for sy in (-1, 1):
            X, Y = sx * (B / 2 - 3.4), sy * (H / 2 - 3.4)
            el += [Circulo(X, Y, 1.2, 'STUD_BOLT', None, 0.35), Linha(X - 2, Y, X + 2, Y, 'EIXOS', 0.13), Linha(X, Y - 2, X, Y + 2, 'EIXOS', 0.13)]
    # Elevacao
    x0, y0 = B / 2 + 16.0, -H / 2 + 11.0
    xc = x0 + B / 2
    conc = retangulo(x0 - 4.0, y0 - 12.0, B + 8.0, 12.0)
    el += [Hachura(conc, 'AR-CONC', 0.8), Linha(conc[0][0], y0, conc[1][0], y0, 'FORMAS_CONC', 0.50)]
    gr = retangulo(x0 + 0.5, y0, B - 1.0, 1.8)
    ch = retangulo(x0, y0 + 1.8, B, 1.4)
    el += [Hachura(gr, 'AR-CONC', 0.4), Polilinha(gr, True, 'FORMAS_CONC', 0.18), Polilinha(ch, True, 'ACO_LIGACAO', 0.35, preenchimento='#d9c8e3')]
    topo = y0 + 3.2 + max(12.0, H - 14.0)
    el += [Polilinha(retangulo(xc - w * e / 2, y0 + 3.2, w * e, topo - y0 - 3.2), True, 'ACO_PERFIL', 0.05, preenchimento='#eaf4f2'),
           Linha(xc - w * e / 2, y0 + 3.2, xc - w * e / 2, topo, 'ACO_PERFIL', 0.50), Linha(xc + w * e / 2, y0 + 3.2, xc + w * e / 2, topo, 'ACO_PERFIL', 0.50)]
    el += quebra_h(xc - w * e / 2, xc + w * e / 2, topo)
    for s in (-1, 1):
        X = xc + s * (B / 2 - 3.4)
        el += [Polilinha([(X, y0 + 6.2), (X, y0 - 9.5), (X - s * 2.4, y0 - 9.5)], False, 'STUD_BOLT', 0.50),
               Polilinha(retangulo(X - 1.3, y0 + 3.2, 2.6, 0.5), True, 'STUD_BOLT', 0.18, preenchimento='#ffffff'),
               Polilinha(retangulo(X - 1.0, y0 + 3.7, 2.0, 1.4), True, 'STUD_BOLT', 0.25, preenchimento='#ffffff')]
        el.append(Polilinha([(xc + s * w * e / 2, y0 + 3.2), (xc + s * (w * e / 2 + 1.1), y0 + 3.2), (xc + s * w * e / 2, y0 + 4.3)], True, 'ACO_LIGACAO', 0.13, preenchimento='#6a1b9a'))
    xt = x0 + B + 7.0
    el += chamada(xc + B / 2 - 3.4, y0 + 5.6, xt, topo - 2.0, 'Porca, contraporca e arruela', 'TEXTOS', 1.5)
    el += chamada(x0 + B - 0.4, y0 + 2.6, xt, topo - 6.5, 'Placa de base', 'TEXTOS', 1.5)
    el += chamada(x0 + B - 1.2, y0 + 0.9, xt, y0 + 0.4, 'Graute de nivelamento', 'TEXTOS', 1.5)
    el += chamada(xc + B / 2 - 3.4, y0 - 6.0, xt, y0 - 6.0, 'Chumbador', 'TEXTOS', 1.5)
    c = Bloco(el).caixa
    el += titulo(c[0], c[3] + 9.5, 'BASE DO PILAR — DETALHE TÍPICO', '', 'sem escala', alt=2.2)
    el.append(Texto(c[0], c[1] - 1.2, 'Placa, chumbadores e solda: dimensionar em Analisar › Ligações.', 1.5, 'ALERTAS', valign='topo'))
    return Bloco(el)


def _pendencias_met(m, r, lm, solda) -> list[str]:
    dim, out = r.get('dim') or {}, []
    for mk in lm['marcas']:
        piores = [(dim[i].get('razao') or 0.0, 'ELU', dim[i].get('verif', ''), i) for i in mk['barras'] if i in dim and not dim[i].get('erro')]
        piores += [((dim[i].get('els') or {}).get('razao') or 0.0, 'ELS', (dim[i].get('els') or {}).get('tipo', ''), i) for i in mk['barras'] if i in dim and not dim[i].get('erro')]
        for tipo in ('ELU', 'ELS'):
            p = max((q for q in piores if q[1] == tipo), default=None)
            if p and p[0] > 1.0005:
                out.append(f'{mk["marca"]} ({mk["perfil"]}): NÃO ATENDE ao {tipo}, η = {br(p[0])} ({p[2]}; barra {p[3]}).')
        errs = [i for i in mk['barras'] if (dim.get(i) or {}).get('erro')]
        if errs:
            out.append(f'{mk["marca"]}: barra {errs[0]} sem verificação ({dim[errs[0]]["erro"]}).')
    for t in (solda or {}).get('tipos') or []:
        if (t.get('razao') or 0) > 1.0005:
            out.append(f'Ligação {t["tipo"]}: solda NÃO ATENDE, η = {br(t["razao"])}.')
        falta = cordao_sem_espaco(t, ligacao_do_tipo(solda, t['tipo']))
        if falta:
            out.append(f'Ligação {t["tipo"]}: cordão de {t["l"]:.0f} mm maior que os {falta:.0f} mm disponíveis. Usar chapa de ligação ou aumentar a perna.')
    out += DA.pendencias(solda)
    faltam = DT.grupos_sem_detalhe((solda or {}).get('apoios') or [], (solda or {}).get('emendas') or [])
    marcados = {n for x in DA.detalhados(solda) for n in x['nos']}      # desenhado, mas nao atende: ja tem a sua linha
    faltam = [x for x in faltam if not set(x['nos']) <= marcados]
    if faltam:
        out.append(f'{sum(x["n"] for x in faltam)} apoio(s) e emenda(s) SEM DETALHE dimensionado: ver a tabela de ligações a dimensionar.')
    longas = [k['marca'] for k in lm['marcas'] if k.get('emenda')]
    if longas:
        out.append(f'Obs.: {", ".join(longas)}: maior(es) que a barra comercial de {brg(lm["comprimento_barra"])} m. Definir a emenda ou comprar no comprimento.')
    n = ((solda or {}).get('resumo') or {}).get('n_problemas') or 0
    if n:
        out.append(f'Obs.: {n} aviso(s) no detalhamento das ligações soldadas: ver a aba Ligações do relatório.')
    return out


def _lista(m) -> dict:
    """Lista de material sem os elementos mistos (tem prancha propria)."""
    lm = LM.lista(m)
    ok = lambda nome: m.secoes[nome].tipo not in FORA_DA_LISTA
    out = dict(lm)
    out['marcas'] = [k for k in lm['marcas'] if ok(k['perfil'])]
    out['perfis'] = [p for p in lm['perfis'] if ok(p['perfil'])]
    out['total_kg'] = sum(p['kg'] for p in out['perfis'])
    out['total_compra_kg'] = sum(p['kg_compra'] for p in out['perfis'])
    return out


def _quadros(m, lm, solda, chapas, w) -> list:
    qs = [tabela('LISTA DE MATERIAL — PEÇAS E CORTE', ['MARCA', 'PERFIL', 'AÇO', 'QTD', 'L mm', 'CORTE', 'kg/pç', 'kg'],
                 [[k['marca'], k['perfil'], k['material'], k['qtd'], f'{k["L"] * 1000:.0f}', '/'.join(f'{a:.0f}°' for a in k['corte_graus']),
                   br(k['kg_un'], 2), br(k['kg'], 1)] for k in lm['marcas']], w,
                 ['TOTAL', '', '', str(sum(k['qtd'] for k in lm['marcas'])), '', '', '', br(lm['total_kg'], 1)], 'ceeddcdd')]
    qs.append(tabela(f'RESUMO POR PERFIL E COMPRA (barras de {brg(lm["comprimento_barra"])} m)', ['PERFIL', 'kg/m', 'COMP. m', 'PESO kg', 'BARRAS', 'COMPRA kg', 'APROV. %'],
                     [[p['perfil'], br(p['kg_m'], 2), br(p['comprimento'], 1), br(p['kg'], 1), p['barras_comerciais'], br(p['kg_compra'], 1),
                       f'{p["aproveitamento"] * 100:.0f}'] for p in lm['perfis']], w,
                     ['TOTAL', '', '', br(lm['total_kg'], 1), '', br(lm['total_compra_kg'], 1), ''], 'edddddd'))
    if chapas:
        qs.append(tabela('CHAPAS DE LIGAÇÃO', ['MARCA', 't mm', 'DIMENSÕES mm', 'QTD', 'kg/pç', 'kg'],
                         [[c['marca'], brg(c['t']), f'{c["dims_mm"][0]:.0f}×{c["dims_mm"][1]:.0f}', c['qtd'], br(c['kg_un'], 2), br(c['kg'], 2)] for c in chapas], w,
                         ['TOTAL', '', '', str(sum(c['qtd'] for c in chapas)), '', br(sum(c['kg'] for c in chapas), 2)], 'cdcddd'))
    if solda and solda.get('tipos'):
        tp = solda['tipos']
        qs.append(tabela('TABELA DE SOLDAS (filete)', ['TIPO', 'BARRA', 'EM', 'PERNA mm', 'CORDÕES', 'QTD', 'η'],
                         [[t['tipo'], t['perfil'], t['banzo'], brg(t['w']), f'{t["cordoes"]}×{t["l"]:.0f}', t['n'], br(t.get('razao') or 0)] for t in tp], w,
                         ['TOTAL', '', '', '', f'{br(solda["resumo"]["solda_m"], 2)} m', str(sum(t['n'] for t in tp)), ''], 'ceedcdd',
                         alerta=[i for i, t in enumerate(tp) if (t.get('razao') or 0) > 1.0005]))
    qs += DA.quadro(solda, w)
    ap, fix = LM.chapas_apoios(solda), LM.fixadores(solda)
    if ap:
        kg = sum(c['kg'] for c in list(chapas) + ap)
        qs.append(tabela('RESUMO DE COMPRA', ['ITEM', 'QTD', 'kg'],
                         [['Perfis em barras comerciais', sum(p['barras_comerciais'] for p in lm['perfis']), br(lm['total_compra_kg'], 1)],
                          ['Chapas (peso cortado, sem perda)', sum(c['qtd'] for c in list(chapas) + ap), br(kg, 1)]]
                         + [[f['item'], f['qtd'], '-'] for f in fix], w, ['TOTAL', '', br(lm['total_compra_kg'] + kg, 1)], 'edd'))
    faltam = DT.grupos_sem_detalhe(solda.get('apoios') or [], solda.get('emendas') or []) if solda else []
    marcados = {n for x in DA.detalhados(solda) for n in x['nos']}
    faltam = [x for x in faltam if not set(x['nos']) <= marcados]
    if faltam:
        qs.append(tabela('LIGAÇÕES A DIMENSIONAR (sem detalhe)', ['LOCAL', 'PERFIL', 'QTD', 'kN/PONTA', 'kN/APOIO'],
                         [[x['local'], x['perfil'], x['n'], br(x['F_ponta'], 1), br(x['F'], 1) if x['F'] else '-'] for x in faltam], w,
                         alinhar='eecdd', alerta=list(range(len(faltam)))))
    cj = lm.get('conjuntos') or []
    if cj:
        qs.append(tabela('CONJUNTOS DE FABRICAÇÃO', ['CONJ.', 'QTD', 'ENVOLVENTE mm', 'PEÇAS', 'kg/un'],
                         [[c['conjunto'], c['qtd'], f'{c["dims_mm"][0]:.0f}×{c["dims_mm"][1]:.0f}', ' '.join((f'{p["qtd"]}×' if p['qtd'] > 1 else '') + p['marca'] for p in c['pecas']),
                           br(c['kg_un'], 1)] for c in cj], w, alinhar='cdced'))
    return qs


def notas_metalica(m, bs, solda) -> list[str]:
    mats = sorted({b.material for b in bs})
    aco = '; '.join(f'{k} (fy = {m.materiais[k].fy / 1000:.0f} MPa, fu = {m.materiais[k].fu / 1000:.0f} MPa)' for k in mats if k in m.materiais)
    n = ['Dimensões em milímetros e níveis em metros, salvo indicação. Valem as cotas.',
         f'Aço dos perfis: {aco or "conforme lista de material"}.']
    if solda and solda.get('tipos'):
        n.append(f'Solda: eletrodo {solda.get("eletrodo", "E70XX")}, filetes nos dois lados. Soldadores e procedimentos qualificados (AWS D1.1 / D1.3).')
        cont = [t['tipo'] for t in solda['tipos'] if t.get('passante')]
        if cont:
            n.append(f'{", ".join(cont)}: peça contínua, passa inteira sobre a viga de apoio (não cortar no cruzamento).')
        if solda.get('emendas'):
            n.append('Vigas com rótula no cálculo são peças separadas em cada apoio.')
    n += DA.notas_apoio(solda)
    n += ['L da lista: comprimento de eixo a eixo dos nós. Descontar encaixes e folgas de montagem antes do corte.',
          'Remover rebarbas, carepa e respingos. Proteção contra corrosão conforme a agressividade do ambiente, a definir em projeto.',
          'Garantir a estabilidade da estrutura com travamentos provisórios em todas as fases da montagem.',
          'Conferir medidas na obra antes da fabricação.']
    return n


def gerar_pranchas_metalicas(modelo_dict: dict, m, r: dict, formato: str = 'A3', carimbo_extra: dict | None = None) -> list[Prancha]:
    """Todas as folhas da estrutura metalica."""
    met = _metalicas(m)
    bs = [b for b in met if m.secoes[b.secao].tipo not in FORA_DA_LISTA]
    if not bs:
        return []
    an, papel = r.get('an'), DT.papel_barras(m)
    lm = _lista(m)
    solda = None
    try:
        solda = DT.ligacoes_soldadas(m, r['ev']['barras'], an=an, combos=r.get('elu'), dim=r.get('dim'),
                                     **DT.opcoes_ligacoes((modelo_dict or {}).get('detalhamento')))
    except Exception:
        solda = None
    chapas = LM.chapas_lista(solda) if solda else []
    z = Zonas(formato)
    vx, vy = _eixos_colunas(m, bs, papel)
    ns = [m.nos[n] for b in bs for n in (b.ni, b.nf)]
    unico = min(max(n.x for n in ns) - min(n.x for n in ns), max(n.y for n in ns) - min(n.y for n in ns)) < TOL
    vistas = _planos(m, bs, papel)
    ids = {b.id for v in vistas for q in [v['barras']] + v.get('iguais', []) for b in q}
    escs = [e for e in ESC_ELEVACAO if e >= 25]
    pequeno = formato in ('A4', 'A3')
    usados: dict = {}
    for b in bs:
        usados.setdefault(b.secao, b.material)

    def construir(h_vista):
        bls = []
        if not unico:
            bls.append(melhor_escala(lambda e: _planta(m, an, bs, papel, lm, ids, vx, vy, e), escs, z, h_lim=h_vista))
        for v in vistas:
            bls.append(melhor_escala(lambda e, v=v: _elevacao(m, an, v, papel, lm, vx, vy, e, unico), escs, z, h_lim=h_vista))
        for c in lm.get('conjuntos') or []:
            v = _vista_conjunto(m, c) if len(c['pecas']) >= 4 and len(c['instancias'][0]) < 0.85 * len(bs) else None
            if v:
                bls.append(melhor_escala(lambda e, v=v, c=c: _elevacao(m, an, v, papel, lm, vx, vy, e, unico, c), [20] + escs, z, h_lim=h_vista))
        for nome in sorted(usados):
            sec = m.secoes[nome]
            hmax = max([d for d in sec.dims] or [0.05]) * 1000
            lim = 28.0 if pequeno else 50.0
            bls.append(bloco_perfil(sec, next((e for e in (2, 5, 10, 20, 25) if hmax / e <= lim), 50), usados[nome]))
        for tp in (solda or {}).get('tipos') or []:
            lig = ligacao_do_tipo(solda, tp['tipo'])
            hh = max(float((lig or {}).get('h0') or 80), float((lig or {}).get('hb') or 60))
            bls.append(_detalhe_solda(tp, lig, solda.get('eletrodo', 'E70XX'), next((e for e in (5, 10, 20, 25) if hh / e <= (16 if pequeno else 26)), 50), m))
        for ch in chapas:
            c = next((q for q in solda['chapas'] if q['no'] in ch['nos'] and q.get('contorno')), None)
            if c:
                bls.append(_detalhe_chapa(ch, c['contorno'], next((e for e in (2, 5, 10, 20) if max(ch['dims_mm']) / e <= 40), 25)))
        bases = [b for b in bs if papel.get(b.id) == 'P' and any(any(m.nos[n].apoio) for n in (b.ni, b.nf))]
        bls += DA.blocos(solda, m)
        if bases and not any(x['tipo'] == 'base' for x in DA.detalhados(solda)):
            bls.append(_detalhe_base(m.secoes[bases[0].secao]))
        return bls
    pend = _pendencias_met(m, r, lm, solda)
    projeto = (modelo_dict or {}).get('descricao') or 'CalcMetal — Estrutura Metálica'

    def fila():
        qs = _quadros(m, lm, solda, chapas, z.col_w)
        return qs[:1] + bloco_pendencias(pend, z.col_w) + [notas('NOTAS GERAIS', notas_metalica(m, bs, solda), z.col_w)] + qs[1:]

    def criar(k, bls):
        pr = Prancha(id='metalica' if k == 0 else f'metalica-{k + 1}', titulo='Estrutura Metálica — Elevações, Ligações e Lista de Material', tipo='metalica', formato=formato,
                     carimbo=novo_carimbo(carimbo_extra, projeto, 'Estrutura metálica — elevações, ligações e lista de material', f'EST-MET-{k + 1:02d}',
                                          fck_texto='NBR 14762 / NBR 8800'))
        if k == 0:
            pr.resumo = {'n_marcas': len(lm['marcas']), 'peso_estrutura_kg': round(lm['total_kg'], 1), 'peso_compra_kg': round(lm['total_compra_kg'], 1),
                         'peso_chapas_kg': round(sum(c['kg'] for c in list(chapas) + LM.chapas_apoios(solda)), 1),
                         'solda_m': round(solda['resumo']['solda_m'], 2) if solda else 0.0, 'pendencias': pend}
        return pr
    base = montar(formato, construir(z.h_max / 2.6), criar, fila=fila())
    for f in (1.0, 1.35, 1.8, 2.2):
        t = montar(formato, construir(z.h_max / f), criar, fila=fila())
        if len(t) <= len(base) + (1 if len(base) > 1 and pequeno else 0):   # vale uma folha a mais por elevacoes legiveis
            base = t
            break
    for pr in base:
        pr.barras = sorted(set(pr.barras))
    return base


def gerar_prancha_metalica(modelo_dict: dict, m, r: dict, formato: str = 'A3', carimbo_extra: dict | None = None) -> Prancha | None:
    """Primeira folha da estrutura metalica (compatibilidade)."""
    prs = gerar_pranchas_metalicas(modelo_dict, m, r, formato, carimbo_extra)
    return prs[0] if prs else None
