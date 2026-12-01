"""
CalcMetal - consulta de perfis.

uso:
  python perfil.py "Ue 200x75x25x2,65" "W 150 x 13" "L 50x3"     -> tabela + desenho (perfis.html)
  python perfil.py --lista W                                      -> lista perfis do catalogo
"""
import sys, os, math, html, webbrowser
import numpy as np
from calcmetal import secoes as S

LINHAS = [('A', 'cm²', 1e4), ('massa', 'kg/m', 1), ('peso', 'kN/m', 1), ('Iy', 'cm⁴', 1e8), ('Iz', 'cm⁴', 1e8),
          ('Wy', 'cm³', 1e6), ('Wz', 'cm³', 1e6), ('ry', 'cm', 1e2), ('rz', 'cm', 1e2),
          ('J', 'cm⁴', 1e8), ('Cw', 'cm⁶', 1e12), ('y0', 'cm', 1e2), ('z0', 'cm', 1e2),
          ('r0', 'cm', 1e2), ('alpha', 'graus', 1)]


def svg(s, tam=260):
    cads = s.geometria
    pts = np.vstack([np.array(g['pts']) for g in cads])
    tmax = max([max(g['t']) for g in cads if 't' in g] or [0])
    lo, hi = pts.min(0) - tmax, pts.max(0) + tmax
    esc = (tam - 40) / max(hi - lo)
    cx, cz = (lo + hi) / 2
    P = lambda y, z: (tam / 2 + (y - cx) * esc, tam / 2 - (z - cz) * esc)
    # cores como atributos (o desenho nao depende de CSS externo)
    out = [f'<svg viewBox="0 0 {tam} {tam}" width="{tam}" height="{tam}" xmlns="http://www.w3.org/2000/svg">']
    for g in cads:
        q = ' '.join('%.2f,%.2f' % P(*p) for p in g['pts'])
        if g.get('solido'):
            out.append(f'<polygon points="{q}" fill="#4a6fa5" stroke="#2f4f7f" stroke-width="0.6"/>')
        else:
            tag = 'polygon' if g.get('fechada') else 'polyline'
            out.append(f'<{tag} points="{q}" fill="none" stroke="#4a6fa5" stroke-linejoin="round" '
                       f'stroke-width="{max(max(g["t"]) * esc, 1.2):.2f}"/>')
    # centroide: recalculado das cadeias nao e necessario -> usa media ponderada guardada no desenho
    yc, zc = _centroide(s)
    a = math.radians(s.alpha)
    for ang, cor in ((a, '#d1495b'), (a + math.pi / 2, '#2e933c')):
        d = (tam / 2.4) / esc
        x1, y1 = P(yc - d * math.cos(ang), zc - d * math.sin(ang))
        x2, y2 = P(yc + d * math.cos(ang), zc + d * math.sin(ang))
        out.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{cor}" '
                   f'stroke-width="1" stroke-dasharray="5 3"/>')
    gx, gy = P(yc, zc)
    out.append(f'<circle cx="{gx:.1f}" cy="{gy:.1f}" r="4" fill="#fff" stroke="#1d2330" stroke-width="2"/>')
    ys = yc + s.y0 * math.cos(a) - s.z0 * math.sin(a)
    zs = zc + s.y0 * math.sin(a) + s.z0 * math.cos(a)
    sx, sy = P(ys, zs)
    out.append(f'<rect x="{sx-4:.1f}" y="{sy-4:.1f}" width="8" height="8" fill="#f2a541" stroke="#8a5a10" stroke-width="0.8"/>')
    out.append('</svg>')
    return '\n'.join(out)


def _centroide(s):
    num = np.zeros(2); A = 0.0
    for g in s.geometria:
        P = np.array(g['pts'])
        if g.get('solido'):
            a = (P[:, 0].max() - P[:, 0].min()) * (P[:, 1].max() - P[:, 1].min()) if len(P) == 4 else \
                abs(0.5 * np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1]))
            num += a * P.mean(0); A += a
        else:
            idx = list(range(len(P) - 1)) + ([len(P) - 1] if g.get('fechada') else [])
            for k, i in enumerate(idx):
                p1, p2 = P[i], P[(i + 1) % len(P)]
                w = np.linalg.norm(p2 - p1) * g['t'][min(k, len(g['t']) - 1)]
                num += w * (p1 + p2) / 2; A += w
    return num / A


def pagina(secs):
    css = """body{font-family:Segoe UI,Arial,sans-serif;background:#f5f6f8;color:#1d2330;margin:0;padding:16px}
    h1{font-size:20px;margin:0 0 12px}.grade{display:flex;flex-wrap:wrap;gap:16px}
    .card{background:#fff;border:1px solid #dde1e7;border-radius:8px;padding:12px;width:300px}
    .card h2{font-size:15px;margin:0 0 4px}.fonte{font-size:11px;color:#6b7383;margin-bottom:6px}
    table{border-collapse:collapse;width:100%;font-size:12.5px}td{padding:2px 4px;border-bottom:1px solid #eef0f3}
    td.v{text-align:right;font-variant-numeric:tabular-nums}td.u{color:#6b7383;width:44px}
    .parede{fill:none;stroke:#4a6fa5;stroke-linejoin:round}.aco{fill:#4a6fa5}
    .eixo1{stroke:#d1495b;stroke-dasharray:5 3}.eixo2{stroke:#2e933c;stroke-dasharray:5 3}
    .cg{fill:#fff;stroke:#1d2330;stroke-width:2}.cc{fill:#f2a541}
    .leg{font-size:11.5px;color:#4b5363;margin:8px 0 14px}"""
    cards = []
    for s in secs:
        linhas = ''.join(f'<tr><td>{k}</td><td class="v">{getattr(s, k) * f:,.3f}</td><td class="u">{u}</td></tr>'
                         for k, u, f in LINHAS)
        cards.append(f'<div class="card"><h2>{html.escape(s.nome)}</h2><div class="fonte">{html.escape(s.fonte)}'
                     f' · tipo {html.escape(s.tipo)}</div>{svg(s)}<table>{linhas}</table></div>')
    return (f'<!doctype html><html lang="pt-br"><head><meta charset="utf-8"><title>Perfis</title>'
            f'<style>{css}</style></head><body><h1>CalcMetal · Propriedades de perfis</h1>'
            f'<div class="leg">○ centroide · ■ centro de cisalhamento · <span style="color:#d1495b">- - eixo y\'</span>'
            f' · <span style="color:#2e933c">- - eixo z\'</span> · propriedades nos eixos principais</div>'
            f'<div class="grade">{"".join(cards)}</div></body></html>')


def main(args):
    if not args:
        print(__doc__); return 1
    if args[0] == '--lista':
        filtro = (args[1] if len(args) > 1 else '').upper()
        nomes = [k for k in S.catalogo() if k.startswith(filtro)]
        print('\n'.join(nomes) or 'nenhum'); return 0
    secs = []
    for n in args:
        try:
            s = S.por_nome(n)
        except ValueError as e:
            print('ERRO:', e); continue
        secs.append(s)
        print(f'\n{s.nome}   [{s.tipo}]  {s.fonte}')
        for k, u, f in LINHAS:
            print(f'  {k:6s} = {getattr(s, k) * f:14.4f} {u}')
    if secs:
        arq = os.path.abspath('perfis.html')
        open(arq, 'w', encoding='utf-8').write(pagina(secs))
        print(f'\nDesenho: {arq}')
        if '--sem-abrir' not in os.environ.get('CALCMETAL_OPCOES', ''):
            webbrowser.open('file:///' + arq.replace('\\', '/'))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
