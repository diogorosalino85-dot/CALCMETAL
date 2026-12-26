"""
Exportacao do modelo para DXF (AutoCAD R12, ASCII): barras como LINE, uma camada por perfil (ou pela
camada do CalcMetal), texto com o perfil no meio de cada barra, numeros de nos opcionais e, se houver
resultado, a taxa de utilizacao na cor (verde < 0,9 < amarelo < 1,0 < vermelho).

Unidade de desenho: mm (escala 1000) por padrao. Modelo plano XZ (todos os nos com o mesmo y): sai como
vista frontal 2D (x, z) -> (X, Y), pronta para detalhar; senao, 3D.
"""
from __future__ import annotations
import math
import re


def _camada(nome):
    """Nome de camada valido no DXF R12 (sem caracteres especiais, maiusculas)."""
    return (re.sub(r'[^A-Za-z0-9_\-$]', '_', str(nome)).upper() or 'CALCMETAL')[:31]


def _cor_taxa(r):
    if r is None:
        return 256                     # BYLAYER
    return 3 if r < 0.9 else (2 if r <= 1.0 else 1)


def exportar(d, m, dim=None, escala=1000.0, textos=True, nos=False, por='perfil', altura_texto=None, vista='auto'):
    """d: modelo JSON (para as camadas); m: Modelo; dim: {barra: razao} opcional. Retorna o texto DXF."""
    ys0 = [n.y for n in m.nos.values()]
    plano = vista == 'xz' or (vista == 'auto' and bool(ys0) and max(ys0) - min(ys0) < 1e-9)

    def P(n):
        return (n.x, n.z, 0.0) if plano else (n.x, n.y, n.z)
    out = []

    def par(c, v):
        out.append(f'{c}\n{v}')
    pts = [P(n) for n in m.nos.values()] or [(0, 0, 0)]
    tam = max(max(p[i] for p in pts) - min(p[i] for p in pts) for i in range(3))
    tam = max(tam, 1.0)
    ht = (altura_texto or tam / 150) * escala
    cam_json = {int(b['id']): b.get('camada') for b in (d or {}).get('barras', [])}

    def camada_da(b):
        return _camada(cam_json.get(b.id) if por == 'camada' and cam_json.get(b.id) else b.secao)
    camadas = {}
    for b in m.barras.values():
        camadas.setdefault(camada_da(b), len(camadas) % 6 + 1)
    # cabecalho e tabela de camadas
    par(0, 'SECTION'); par(2, 'HEADER'); par(9, '$ACADVER'); par(1, 'AC1009')   # R12: sem $INSUNITS (R2000+)
    par(0, 'ENDSEC')
    par(0, 'SECTION'); par(2, 'TABLES'); par(0, 'TABLE'); par(2, 'LAYER'); par(70, len(camadas) + 2)
    for nome, cor in list(camadas.items()) + [('TEXTO_PERFIS', 7), ('NOS', 8)]:
        par(0, 'LAYER'); par(2, nome); par(70, 0); par(62, cor); par(6, 'CONTINUOUS')
    par(0, 'ENDTAB'); par(0, 'ENDSEC')
    par(0, 'SECTION'); par(2, 'ENTITIES')
    for b in m.barras.values():
        pa, pc = P(m.nos[b.ni]), P(m.nos[b.nf])
        par(0, 'LINE'); par(8, camada_da(b))
        cor = _cor_taxa((dim or {}).get(b.id)) if dim else 256
        if cor != 256:
            par(62, cor)
        par(10, f'{pa[0] * escala:.3f}'); par(20, f'{pa[1] * escala:.3f}'); par(30, f'{pa[2] * escala:.3f}')
        par(11, f'{pc[0] * escala:.3f}'); par(21, f'{pc[1] * escala:.3f}'); par(31, f'{pc[2] * escala:.3f}')
        if textos:
            mx, my, mz = ((pa[i] + pc[i]) / 2 * escala for i in range(3))
            ang = math.degrees(math.atan2(pc[1] - pa[1], pc[0] - pa[0]))
            if ang > 90.001 or ang < -89.999:
                ang += 180
            txt = f'{b.id}: {b.secao}'
            if dim and dim.get(b.id) is not None:
                txt += f' ({dim[b.id] * 100:.0f}%)'
            par(0, 'TEXT'); par(8, 'TEXTO_PERFIS')
            par(10, f'{mx:.3f}'); par(20, f'{my:.3f}'); par(30, f'{mz:.3f}'); par(40, f'{ht:.3f}')
            par(1, txt.replace('\n', ' ')); par(50, f'{ang:.3f}')
    if nos:
        for n in m.nos.values():
            q = P(n)
            par(0, 'POINT'); par(8, 'NOS'); par(10, f'{q[0] * escala:.3f}'); par(20, f'{q[1] * escala:.3f}')
            par(30, f'{q[2] * escala:.3f}')
            par(0, 'TEXT'); par(8, 'NOS'); par(10, f'{q[0] * escala:.3f}'); par(20, f'{q[1] * escala:.3f}')
            par(30, f'{q[2] * escala:.3f}'); par(40, f'{ht * 0.8:.3f}'); par(1, f'N{n.id}')
    par(0, 'ENDSEC'); par(0, 'EOF')
    return '\n'.join(out) + '\n'


def exportar_pranchas(d, m, r, opcoes=None) -> str:
    """Exporta pranchas tecnicas ABNT completas (ezdxf R2010+) com carimbo, cotas e tabelas."""
    from .pranchas import gerar_pranchas, exportar_dxf as _exp_dxf
    pranchas = gerar_pranchas(d, m, r, opcoes)
    return _exp_dxf(pranchas)
