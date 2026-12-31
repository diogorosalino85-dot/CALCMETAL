"""Detalhes dimensionados de base de pilar, emenda sobre pilar e viga de borda em pilar de concreto (modulo apoios)."""
from __future__ import annotations

from .modelo_prancha import Circulo, Hachura, Linha, Polilinha, Texto, br, brg
from .layout import Bloco, tabela
from .perfis_desenho import contornos
from .simbologia import chamada, cota_h, cota_v, cotas_cadeia_h, cotas_cadeia_v, quebra_h, quebra_v, retangulo, solda_filete, titulo

ACO, LIGA, CHUMB, CONC, EIXO = 'ACO_PERFIL', 'ACO_LIGACAO', 'STUD_BOLT', 'FORMAS_CONC', 'EIXOS'
CLARO, CHAPA, BRANCO = '#eaf4f2', '#d9c8e3', '#ffffff'
TITULOS = {'base': 'BASE DE PILAR', 'emenda': 'EMENDA SOBRE PILAR', 'borda': 'BORDA NO PILAR DE CONCRETO'}


def detalhados(solda) -> list:
    """Grupos com detalhe calculado e dentro do alcance do metodo."""
    return [x for x in (solda or {}).get('apoios_det') or [] if x['ativo'] and x['dims'] and not x['fora']]


def _ret(x, y, w, h, e, cam, esp, cor=None):
    return Polilinha(retangulo(x * e, y * e, w * e, h * e), True, cam, esp, preenchimento=cor)


def _lin(x1, y1, x2, y2, e, cam=ACO, esp=0.5, tipo=False):
    return Linha(x1 * e, y1 * e, x2 * e, y2 * e, cam, esp, 'eixo') if tipo else Linha(x1 * e, y1 * e, x2 * e, y2 * e, cam, esp)


def _porca(x, y, d, e, vert):
    """Arruela, porca e ponta do chumbador saindo da chapa em (x, y); vert: eixo vertical, senao horizontal (para +x)."""
    out = []
    a = 0.0
    for comp, larg in ((0.2 * d, 2.0 * d), (0.8 * d, 1.5 * d), (0.6 * d, 1.0 * d)):
        r = (x - larg / 2, y + a, larg, comp) if vert else (x + a, y - larg / 2, comp, larg)
        out.append(_ret(*r, e, CHUMB, 0.25, BRANCO))
        a += comp
    return out


def _base(x, sec, eletrodo):
    lado, _, tp = x['dims']
    u, g = x['usado'], x['geo']
    esc = next((q for q in (5, 10) if lado / q <= 50), 20)
    e = 1.0 / esc
    el = [_ret(-lado / 2, -lado / 2, lado, lado, e, LIGA, 0.5)]
    cs = contornos(sec)
    xs, ys = [p[0] for c, _ in cs for p in c], [p[1] for c, _ in cs for p in c]
    mx, my = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    k = g['b'] / (max(xs) - min(xs)) * e
    for ext, inte in cs:
        for q, cor in ((ext, '#cfe3e0'), (inte, BRANCO)):
            if q:
                el.append(Polilinha([((a - mx) * k, (b - my) * k) for a, b in q], True, ACO, 0.35, preenchimento=cor))
    c, d = g['x'], u['d']
    for sx in (-1, 1):
        for sy in (-1, 1):
            el += [Circulo(sx * c * e, sy * c * e, d / 2 * e, CHUMB, None, 0.35), _lin(sx * c - d, sy * c, sx * c + d, sy * c, e, EIXO, 0.13),
                   _lin(sx * c, sy * c - d, sx * c, sy * c + d, e, EIXO, 0.13)]
    b = lado / 2
    el += cotas_cadeia_h([-b * e, -c * e, c * e, b * e], -b * e, -4.0, [f'{b - c:.0f}', f'{2 * c:.0f}', f'{b - c:.0f}'])
    el.append(cota_v(-b * e, b * e, -b * e, -4.0, f'{lado:.0f}'))
    # elevacao
    x0, alt = lado + 28 / e, 1.1 * g['b'] + 40
    y0 = -b + 60
    cc = retangulo((x0 - b - 20) * e, (y0 - 25 - 80) * e, (lado + 40) * e, 80 * e)
    el += [Hachura(cc, 'AR-CONC', 0.6), Linha(cc[0][0], (y0 - 25) * e, cc[1][0], (y0 - 25) * e, CONC, 0.5),
           _ret(x0 - b, y0 - 25, lado, 25, e, CONC, 0.18, '#f1f1ee'), _ret(x0 - b, y0, lado, tp, e, LIGA, 0.35, CHAPA),
           _ret(x0 - g['b'] / 2, y0 + tp, g['b'], alt, e, ACO, 0.5, CLARO)]
    el += quebra_h((x0 - g['b'] / 2) * e, (x0 + g['b'] / 2) * e, (y0 + tp + alt) * e)
    for s in (-1, 1):
        el.append(_ret(x0 + s * c - d / 2, y0 - 25 - 60, d, 85, e, CHUMB, 0.25, BRANCO))
        el += _porca(x0 + s * c, y0 + tp, d, e, True)
    el += solda_filete((x0 - g['b'] / 2) * e, (y0 + tp) * e, (x0 - g['b'] / 2) * e - 7, (y0 + tp + alt * 0.75) * e, u['w'], g['b'], False, eletrodo, x['lados'])
    xt = (x0 + b) * e + 5
    el += chamada((x0 + b - 5) * e, (y0 + tp / 2) * e, xt, (y0 + tp) * e + 7, f'Placa {lado:.0f}×{lado:.0f}×{brg(tp)}', 'TEXTOS', 1.5)
    el += chamada((x0 + b - 5) * e, (y0 - 12) * e, xt, (y0 - 12) * e, 'Graute 25 (mínimo 2 × fck)', 'TEXTOS', 1.5)
    el += chamada((x0 + c) * e, (y0 - 70) * e, xt, (y0 - 75) * e, f'4 M{d}, construtivos', 'TEXTOS', 1.5)
    return el, esc


def _emenda(x, sec, eletrodo):
    lc, larg, tp = x['dims']
    u, g = x['usado'], x['geo']
    esc = 5 if max(lc, g['hv']) <= 260 else 10
    e = 1.0 / esc
    f, hv, dp = u['folga'] / 2, g['hv'], g['dp']
    ab = lc / 2 + 60
    el = []
    for s in (-1, 1):
        a = f if s > 0 else -ab
        el += [_ret(a, tp, ab - f, hv, e, ACO, 0.05, CLARO), _lin(s * f, tp, s * ab, tp, e), _lin(s * f, tp + hv, s * ab, tp + hv, e), _lin(s * f, tp, s * f, tp + hv, e)]
        el += quebra_v(tp * e, (tp + hv) * e, s * ab * e)
        n = max(3, int(g['lb'] * e / 0.8))
        el += [Linha(s * (f + g['lb'] * k / n) * e - 0.25, tp * e, s * (f + g['lb'] * k / n) * e + 0.25, tp * e + 0.9, LIGA, 0.25) for k in range(n + 1)]
    el += [_ret(-lc / 2, 0, lc, tp, e, LIGA, 0.5, CHAPA), _ret(-dp / 2, -110, dp, 110, e, ACO, 0.5, CLARO), _lin(0, -125, 0, tp + hv + 15, e, EIXO, 0.13, True)]
    el += quebra_h(-dp / 2 * e, dp / 2 * e, -110 * e)
    el.append(cota_h(-lc / 2 * e, lc / 2 * e, -110 * e, -4.0, f'{lc:.0f}'))
    el.append(cota_h(-f * e, f * e, (tp + hv) * e, 4.0, f'{u["folga"]:.0f}'))
    el += solda_filete((f + g['lb'] * 0.7) * e, tp * e + 0.4, (ab + 12) * e, (tp + hv * 0.55) * e, u['w'], g['lb'], True, eletrodo)
    el += solda_filete(-dp / 2 * e, -0.2, -dp / 2 * e - 9, -60 * e, u['w'], min(dp, g['bp']), False, eletrodo, '4 lados')
    el += chamada((lc / 2 - 4) * e, tp / 2 * e, (ab + 12) * e, -45 * e, f'Chapa {lc:.0f}×{larg:.0f}×{brg(tp)}', 'TEXTOS', 1.5)
    return el, esc


def _borda(x, sec, eletrodo):
    larg, H, tp = x['dims']
    u, g = x['usado'], x['geo']
    esc = 5 if H <= 330 else 10
    e = 1.0 / esc
    n, s, d, pb, f, h, bf, t = u['n'], u['s'], u['d'], u['pilar_b'], u['folga'] / 2, g['h'], g['bf'], g['t']
    ys = [-H + g['c0'] + i * s for i in range(n)]
    ab = pb / 2 + 110
    el = [_ret(-pb / 2, -H - 70, pb, H + 130, e, CONC, 0.05, '#f1f1ee'), _lin(-pb / 2, -H - 70, -pb / 2, 60, e, CONC), _lin(pb / 2, -H - 70, pb / 2, 60, e, CONC)]
    el += quebra_h(-pb / 2 * e, pb / 2 * e, 60 * e) + quebra_h(-pb / 2 * e, pb / 2 * e, (-H - 70) * e)
    el.append(_ret(-larg / 2, -H, larg, H, e, LIGA, 0.5, '#e3d6ec'))
    for k in (-1, 1):
        a = f if k > 0 else -ab
        el += [_ret(a, -h, ab - f, h, e, ACO, 0.05, CLARO), _lin(k * f, 0, k * ab, 0, e), _lin(k * f, -h, k * ab, -h, e), _lin(k * f, 0, k * f, -h, e)]
        el += quebra_v(-h * e, 0, k * ab * e)
        q = max(4, int(g['lw'] * e / 0.8))
        y0 = -(h + g['lw']) / 2
        el += [Linha(k * f * e - 0.8, (y0 + g['lw'] * i / q) * e - 0.25, k * f * e, (y0 + g['lw'] * i / q) * e + 0.25, LIGA, 0.25) for i in range(q + 1)]
    for y in ys:
        el += [Circulo(0, y * e, d * e, CHUMB, None, 0.25), Circulo(0, y * e, d / 2 * e, CHUMB, None, 0.35), _lin(-1.6 * d, y, 1.6 * d, y, e, EIXO, 0.13)]
    el.append(_lin(0, -H - 85, 0, 75, e, EIXO, 0.13, True))
    cad = [-H] + ys + [0.0]
    el += cotas_cadeia_v([y * e for y in cad], -ab * e, -4.5, [f'{b - a:.0f}' for a, b in zip(cad, cad[1:])])
    el.append(cota_v(-H * e, 0, -ab * e, -9.5, f'{H:.0f}'))
    el.append(cota_h(-pb / 2 * e, pb / 2 * e, (-H - 70) * e, -4.0, f'{pb:.0f}'))
    el.append(cota_h(-f * e, f * e, 60 * e, 4.0, f'{2 * f:.0f}'))
    el += solda_filete(f * e, -0.8 * h * e, (pb / 2 + 25) * e, (-h - 60) * e, u['w'], g['lw'], False, eletrodo, 'cada viga')
    el += chamada(0.4 * larg * e, ys[0] * e + 5, (pb / 2 + 25) * e, ys[0] * e + 9, f'Chapa {larg:.0f}×{H:.0f}×{brg(tp)}', 'TEXTOS', 1.5)
    el += chamada(0.5 * d * e, ys[0] * e, (pb / 2 + 25) * e, ys[0] * e, f'{n} M{d}', 'TEXTOS', 1.5)
    # corte lateral: face do pilar em x0, concreto a esquerda
    prof = min(u['pilar_h'], u['hef'] + 90)
    x0 = ab + prof + 38 / e
    cc = retangulo((x0 - prof) * e, (-H - 70) * e, prof * e, (H + 130) * e)
    el += [Hachura(cc, 'AR-CONC', 0.6), _lin(x0, -H - 70, x0, 60, e, CONC)] + quebra_v((-H - 70) * e, 60 * e, (x0 - prof) * e)
    el.append(_ret(x0, -H, tp, H, e, LIGA, 0.5, CHAPA))
    xv, lb = x0 + tp, (sec.dims[2] * 1000 if sec.tipo == 'Ue' else 0.0)
    tv = max(t, 0.25 / e)
    perfil = [(xv, 0), (xv + bf, 0)] + ([(xv + bf, -lb), (xv + bf - tv, -lb)] if lb else []) + [(xv + bf - (tv if lb else 0), -tv), (xv + tv, -tv), (xv + tv, -h + tv), (xv + bf - (tv if lb else 0), -h + tv)]
    perfil += ([(xv + bf - tv, -h + lb), (xv + bf, -h + lb)] if lb else []) + [(xv + bf, -h), (xv, -h)]
    el.append(Polilinha([(a * e, b * e) for a, b in perfil], True, ACO, 0.18, preenchimento='#00695c'))
    for y in ys:
        el.append(_ret(x0 - u['hef'], y - d / 2, u['hef'], d, e, CHUMB, 0.25, BRANCO))
        el += _porca(xv, y, d, e, False)
    el.append(cota_h((x0 - u['hef']) * e, x0 * e, (-H - 70) * e, -4.0, f'{u["hef"]:.0f}'))
    el.append(cota_h(xv * e, (xv + bf) * e, 0, 4.0, f'{bf:.0f}'))
    el.append(cota_v(-h * e, 0, (xv + bf) * e, 4.0, f'{h:.0f}'))
    el += chamada((xv + 1.2 * d) * e, ys[0] * e, (xv + 45) * e, ys[0] * e + 4, 'Folga do furo preenchida', 'TEXTOS', 1.5)
    return el, esc


def blocos(solda, m) -> list:
    """Um desenho por detalhe diferente; grupos com as mesmas medidas dividem o desenho."""
    iguais: dict = {}
    for x in detalhados(solda):
        iguais.setdefault((x['tipo'], x['dims'], x['fixacao'], x['usado']['w'], tuple(round(v, 1) for k, v in sorted(x['geo'].items()) if k != 't')), []).append(x)
    out = []
    for (tipo, *_), xs in iguais.items():
        x = max(xs, key=lambda q: q['razao'])
        el, esc = {'base': _base, 'emenda': _emenda, 'borda': _borda}[tipo](x, m.secoes[x['perfil']], solda.get('eletrodo', 'E70XX'))
        c = Bloco(el).caixa
        ruim = x['razao'] > 1.0005
        q = sum(k['n'] for k in xs)
        el.append(Texto(c[0], c[1] - 1.5, f'{q} {"local" if q == 1 else "locais"}  ·  η = {br(x["razao"])}' + ('  NÃO ATENDE' if ruim else ''), 1.6,
                        'ALERTAS' if ruim else 'COTAS', valign='topo', negrito=ruim))
        el += titulo(c[0], c[3] + 9.5, f'{" = ".join(k["marca"] for k in xs)} — {TITULOS[tipo]}', f'1:{esc}', 'cotas em mm', alt=2.2)
        out.append(Bloco(el))
    return out


def quadro(solda, w) -> list:
    ds = detalhados(solda)
    if not ds:
        return []
    dim = lambda x: '×'.join(brg(v) for v in x['dims'])
    return [tabela('APOIOS E EMENDAS — DETALHES', ['MARCA', 'PERFIL', 'QTD', 'CHAPA mm', 'FIXAÇÃO', 'kg', 'η'],
                   [[x['marca'], x['perfil'], x['n'], dim(x), x['fixacao'], br(x['kg'], 1), br(x['razao'])] for x in ds], w,
                   ['TOTAL', '', str(sum(x['n'] for x in ds)), '', '', br(sum(x['kg'] for x in ds), 1), ''], 'cecccdd',
                   alerta=[i for i, x in enumerate(ds) if x['razao'] > 1.0005])]


def _juntar(solda, chave) -> list:
    """'PF1, PF2: texto' com as marcas que repetem o mesmo texto."""
    g: dict = {}
    for x in detalhados(solda):
        for t in x.get(chave) or []:
            g.setdefault(t, []).append(x['marca'])
    return [f'{", ".join(ms)}: {t}' for t, ms in g.items()]


def pendencias(solda) -> list:
    out = [f'{x["marca"]} ({x["local"].lower()}): NÃO ATENDE, η = {br(x["razao"])} ({max(x["verificacoes"], key=lambda v: v["razao"])["nome"]}).'
           for x in detalhados(solda) if x['razao'] > 1.0005]
    return out + [t + '.' for t in _juntar(solda, 'pendencias')]


def notas_apoio(solda) -> list:
    ds = detalhados(solda)
    out = [t[0].upper() + t[1:] + '.' for t in _juntar(solda, 'obs')]
    if any(x['tipo'] in ('base', 'emenda') for x in ds):
        out.append('Descontar do comprimento do pilar a chapa de topo, a placa de base e o graute.')
    return out
