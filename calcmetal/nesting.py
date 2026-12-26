"""
Nesting 2D de chapas metalicas (ligacoes, bases e enrijecedores) em chapas comerciais (ex.: 1200x3000 mm).

Algoritmo Shelf/GUILLOTINE Best-Fit com opcao de rotacao 90° e folga de corte (kerf).
Gera preview SVG interativo e DXF pronto para corte plasma/laser (ezdxf).
"""
from __future__ import annotations
import io
import math
import ezdxf


def _empacotar_espessura(pecas: list[dict], W: float, H: float, kerf: float, margem: float) -> tuple[list[dict], list[dict]]:
    """Empacota pecas da mesma espessura em chapas W x H. Retorna (chapas_usadas, nao_couberam)."""
    # Ordena por maior lado decrescente (First-Fit Decreasing)
    fila = sorted(pecas, key=lambda p: (-max(p['w'], p['h']), -min(p['w'], p['h'])))
    chapas = []
    nao_coube = []

    def _nova_chapa():
        return {'largura_mm': W, 'altura_mm': H, 'pecas': [], 'prateleiras': []}

    for p in fila:
        pw, ph = float(p['w']), float(p['h'])
        opcoes_rot = [(pw, ph, False)]
        if abs(pw - ph) > 1e-6:
            opcoes_rot.append((ph, pw, True))

        alocado = False
        # 1) Tenta encaixar em uma prateleira existente
        for ch in chapas:
            melhor_pr = None
            for rw, rh, rot in opcoes_rot:
                if rw > W - 2 * margem or rh > H - 2 * margem:
                    continue
                for pr in ch['prateleiras']:
                    if rh <= pr['h'] + 1e-6 and pr['x'] + rw <= W - margem + 1e-6:
                        sobra = pr['h'] - rh
                        if melhor_pr is None or sobra < melhor_pr[0]:
                            melhor_pr = (sobra, pr, rw, rh, rot)
            if melhor_pr is not None:
                _, pr, rw, rh, rot = melhor_pr
                ch['pecas'].append({
                    'nome': p['nome'], 'w': rw, 'h': rh, 'x': pr['x'], 'y': pr['y'],
                    'rot': rot, 't_mm': p['t_mm'],
                })
                pr['x'] += rw + kerf
                alocado = True
                break

        if alocado:
            continue

        # 2) Tenta abrir nova prateleira em chapa existente
        for ch in chapas:
            y_topo = margem if not ch['prateleiras'] else ch['prateleiras'][-1]['y'] + ch['prateleiras'][-1]['h'] + kerf
            for rw, rh, rot in sorted(opcoes_rot, key=lambda o: o[1]):  # menor altura otimiza prateleira
                if rw <= W - 2 * margem + 1e-6 and y_topo + rh <= H - margem + 1e-6:
                    pr = {'y': y_topo, 'h': rh, 'x': margem + rw + kerf}
                    ch['prateleiras'].append(pr)
                    ch['pecas'].append({
                        'nome': p['nome'], 'w': rw, 'h': rh, 'x': margem, 'y': y_topo,
                        'rot': rot, 't_mm': p['t_mm'],
                    })
                    alocado = True
                    break
            if alocado:
                break

        if alocado:
            continue

        # 3) Abre nova chapa
        rw, rh, rot = sorted(opcoes_rot, key=lambda o: o[1])[0]
        if rw > W - 2 * margem + 1e-6 or rh > H - 2 * margem + 1e-6:
            # Tenta outra rotacao
            al = next(((w2, h2, r2) for w2, h2, r2 in opcoes_rot if w2 <= W - 2 * margem and h2 <= H - 2 * margem), None)
            if al is None:
                nao_coube.append(p)
                continue
            rw, rh, rot = al
        ch = _nova_chapa()
        ch['prateleiras'].append({'y': margem, 'h': rh, 'x': margem + rw + kerf})
        ch['pecas'].append({
            'nome': p['nome'], 'w': rw, 'h': rh, 'x': margem, 'y': margem,
            'rot': rot, 't_mm': p['t_mm'],
        })
        chapas.append(ch)

    return chapas, nao_coube


def _svg_nesting(chapas_grupos: list[dict]) -> str:
    """Gera SVG compacto mostrando todas as chapas empacotadas lado a lado / empilhadas."""
    if not chapas_grupos:
        return '<svg viewBox="0 0 400 80" xmlns="http://www.w3.org/2000/svg"><text x="200" y="42" text-anchor="middle" font-size="12" fill="#64748b">Nenhuma chapa para otimizar.</text></svg>'

    W_svg = 760.0
    esc = 0.21  # ~1200 mm -> 252 px, ~3000 mm -> 630 px (vamos desenhar na horizontal: X=altura 3000, Y=largura 1200)
    pad = 24.0
    y_cur = 22.0
    elems = []
    cores = ['#dbeafe', '#dcfce7', '#fef3c7', '#f3e8ff', '#ffe4e6', '#cffafe']

    for g in chapas_grupos:
        for ch in g['chapas']:
            # Gira visualmente (comprimento na horizontal) para melhor aproveitamento de tela
            ch_l = ch['altura_mm'] * esc
            ch_a = ch['largura_mm'] * esc
            ox = (W_svg - ch_l) / 2.0
            elems.append(f'<text x="{ox:.1f}" y="{y_cur - 6:.1f}" font-size="11" font-weight="600" fill="#1e293b">'
                         f'Chapa {ch["indice"]} — t = {g["t_mm"]:g} mm ({ch["altura_mm"]:.0f} × {ch["largura_mm"]:.0f} mm) · '
                         f'Aproveitamento: {ch["aproveitamento_pct"]:.1f}%</text>')
            elems.append(f'<rect x="{ox:.1f}" y="{y_cur:.1f}" width="{ch_l:.1f}" height="{ch_a:.1f}" '
                         f'fill="#f8fafc" stroke="#334155" stroke-width="1.3"/>')
            for idx, p in enumerate(ch['pecas']):
                px = ox + p['y'] * esc
                py = y_cur + p['x'] * esc
                pw = p['h'] * esc
                ph = p['w'] * esc
                cor = cores[idx % len(cores)]
                elems.append(f'<rect x="{px:.1f}" y="{py:.1f}" width="{pw:.1f}" height="{ph:.1f}" '
                             f'fill="{cor}" stroke="#0f172a" stroke-width="0.9"/>')
                if pw > 34 and ph > 18:
                    elems.append(f'<text x="{px + pw / 2:.1f}" y="{py + ph / 2 + 3:.1f}" text-anchor="middle" '
                                 f'font-size="8.5" fill="#0f172a">{p["nome"]} ({p["w"]:.0f}×{p["h"]:.0f})</text>')
            y_cur += ch_a + pad + 12.0

    H_svg = max(120.0, y_cur + 8.0)
    return (
        f'<svg viewBox="0 0 {W_svg:.0f} {H_svg:.0f}" xmlns="http://www.w3.org/2000/svg" '
        f'style="width:100%;height:auto;background:#ffffff;border:1px solid #cbd5e1;border-radius:3px">'
        + ''.join(elems)
        + '</svg>'
    )


def _dxf_nesting(chapas_grupos: list[dict]) -> str:
    doc = ezdxf.new('R2010')
    msp = doc.modelspace()
    doc.layers.add('CHAPA_BRUTA', color=8)
    doc.layers.add('CORTE_PECA', color=1)
    doc.layers.add('TEXTO_PECA', color=7)
    x_off = 0.0
    for g in chapas_grupos:
        for ch in g['chapas']:
            W = ch['largura_mm']
            H = ch['altura_mm']
            msp.add_lwpolyline([(x_off, 0), (x_off + W, 0), (x_off + W, H), (x_off, H)],
                               close=True, dxfattribs={'layer': 'CHAPA_BRUTA'})
            msp.add_text(f'CHAPA {ch["indice"]} t={g["t_mm"]:g}mm ({ch["aproveitamento_pct"]:.1f}%)',
                         dxfattribs={'layer': 'TEXTO_PECA', 'height': 32.0}).set_placement((x_off, H + 40.0))
            for p in ch['pecas']:
                x0, y0 = x_off + p['x'], p['y']
                w, h = p['w'], p['h']
                msp.add_lwpolyline([(x0, y0), (x0 + w, y0), (x0 + w, y0 + h), (x0, y0 + h)],
                                   close=True, dxfattribs={'layer': 'CORTE_PECA'})
                msp.add_text(f'{p["nome"]} {w:.0f}x{h:.0f}',
                             dxfattribs={'layer': 'TEXTO_PECA', 'height': 18.0}).set_placement((x0 + 8.0, y0 + h / 2.0))
            x_off += W + 250.0
    buf = io.StringIO()
    doc.write(buf)
    return buf.getvalue()


def gerar_nesting(pecas_entrada: list[dict], largura_chapa_mm: float = 1200.0,
                  altura_chapa_mm: float = 3000.0, kerf_mm: float = 4.0,
                  margem_mm: float = 10.0) -> dict:
    """Agrupa chapas por espessura e executa nesting 2D para corte plasma/laser."""
    W = max(200.0, float(largura_chapa_mm))
    H = max(200.0, float(altura_chapa_mm))
    kerf = max(0.0, float(kerf_mm))
    margem = max(0.0, float(margem_mm))

    por_esp: dict[float, list[dict]] = {}
    for p in pecas_entrada or []:
        t = round(float(p.get('t_mm', 12.7)), 2)
        w = max(10.0, float(p.get('w_mm', p.get('w', 200.0))))
        h = max(10.0, float(p.get('h_mm', p.get('h', 200.0))))
        qtd = max(1, int(p.get('qtd', 1)))
        nome = str(p.get('nome', 'CH'))
        for _ in range(qtd):
            por_esp.setdefault(t, []).append({'nome': nome, 'w': w, 'h': h, 't_mm': t})

    grupos = []
    nao_couberam = []
    idx_global = 1
    area_util_tot = 0.0
    area_bruta_tot = 0.0
    peso_util_tot = 0.0
    peso_bruto_tot = 0.0

    for t in sorted(por_esp.keys()):
        chapas, nc = _empacotar_espessura(por_esp[t], W, H, kerf, margem)
        nao_couberam.extend(nc)
        chapas_fmt = []
        for ch in chapas:
            area_pecas = sum(p['w'] * p['h'] for p in ch['pecas'])
            area_ch = W * H
            aprov = (area_pecas / area_ch) * 100.0
            area_util_tot += area_pecas
            area_bruta_tot += area_ch
            peso_util_tot += area_pecas * t * 7.85e-6
            peso_bruto_tot += area_ch * t * 7.85e-6
            chapas_fmt.append({
                'indice': idx_global,
                'largura_mm': W,
                'altura_mm': H,
                'n_pecas': len(ch['pecas']),
                'aproveitamento_pct': round(aprov, 1),
                'retalho_pct': round(100.0 - aprov, 1),
                'pecas': ch['pecas'],
            })
            idx_global += 1
        grupos.append({'t_mm': t, 'n_chapas': len(chapas_fmt), 'chapas': chapas_fmt})

    aprov_global = (area_util_tot / area_bruta_tot * 100.0) if area_bruta_tot > 0 else 0.0
    return {
        'grupos': grupos,
        'nao_couberam': nao_couberam,
        'resumo': {
            'n_chapas_total': idx_global - 1,
            'aproveitamento_pct': round(aprov_global, 1),
            'retalho_pct': round(100.0 - aprov_global, 1),
            'peso_pecas_kg': round(peso_util_tot, 2),
            'peso_bruto_kg': round(peso_bruto_tot, 2),
            'peso_sucata_kg': round(peso_bruto_tot - peso_util_tot, 2),
        },
        'svg': _svg_nesting(grupos),
        'dxf': _dxf_nesting(grupos),
    }
