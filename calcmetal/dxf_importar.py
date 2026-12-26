"""Importa linhas de um DXF (AutoCAD, Revit...) como barras. LINE, LWPOLYLINE e POLYLINE, inclusive dentro de
blocos. Cada camada escolhida vira barras de um perfil; pontas coincidentes viram um no so."""
from __future__ import annotations
import io
import math
import re

UNID = {1: 0.0254, 2: 0.3048, 4: 0.001, 5: 0.01, 6: 1.0}       # $INSUNITS -> metros
LADO_MIN = 0.01                                                # m: segmentos menores sao ignorados
MAX_BARRAS = 5000


def _abrir(dados: bytes):
    from ezdxf import recover, DXFError
    if dados[:6] == b'AC1032' or dados[:4] == b'AC10':
        raise ValueError('Este arquivo e um DWG. No AutoCAD use Salvar como > DXF e importe o .dxf.')
    try:
        doc, _ = recover.read(io.BytesIO(dados))
    except (IOError, DXFError, UnicodeDecodeError) as ex:
        raise ValueError(f'Nao foi possivel ler o DXF: {ex}')
    return doc


def _segmentos(doc):
    """[(camada, p, q)] na unidade do desenho e {tipo ignorado: quantidade}."""
    segs, fora = [], {}

    def ler(e, camada_pai=None, nivel=0):
        t, cam = e.dxftype(), e.dxf.get('layer', '0')
        if cam == '0' and camada_pai:
            cam = camada_pai
        if t == 'LINE':
            segs.append((cam, tuple(e.dxf.start), tuple(e.dxf.end)))
        elif t == 'LWPOLYLINE':
            z = float(e.dxf.get('elevation', 0) or 0)
            pts = [(x, y, z) for x, y in e.get_points('xy')]
            pts += pts[:1] if e.closed else []
            segs.extend((cam, a, b) for a, b in zip(pts, pts[1:]))
        elif t == 'POLYLINE' and (e.is_2d_polyline or e.is_3d_polyline):
            pts = [tuple(v.dxf.location) for v in e.vertices]
            pts += pts[:1] if e.is_closed else []
            segs.extend((cam, a, b) for a, b in zip(pts, pts[1:]))
        elif t == 'INSERT' and nivel < 6:
            for x in e.virtual_entities():
                ler(x, cam, nivel + 1)
        elif t not in ('TEXT', 'MTEXT', 'POINT', 'DIMENSION', 'ATTRIB', 'ATTDEF', 'VIEWPORT', 'LEADER', 'MULTILEADER'):
            fora[t] = fora.get(t, 0) + 1
    for e in doc.modelspace():
        ler(e)
    return segs, fora


def _nome_camada(n):
    return re.sub(r'[^A-Za-z0-9]+', '_', str(n)).strip('_').upper()


def analisar(dados: bytes, perfis=()) -> dict:
    """Camadas com linhas, perfil sugerido pelo nome da camada, unidade e tamanho do desenho."""
    doc = _abrir(dados)
    segs, fora = _segmentos(doc)
    if not segs:
        raise ValueError('O DXF nao tem linhas nem polilinhas no espaco do modelo.')
    por_nome = {}
    for p in perfis:
        por_nome.setdefault(_nome_camada(p), p)
    cams = {}
    for c, p, q in segs:
        x = cams.setdefault(c, {'nome': c, 'n': 0, 'perfil': por_nome.get(_nome_camada(c))})
        x['n'] += 1
    pts = [p for _, a, b in segs for p in (a, b)]
    tam = [max(p[i] for p in pts) - min(p[i] for p in pts) for i in range(3)]
    u = UNID.get(int(doc.header.get('$INSUNITS', 0) or 0))
    if not u:                                                  # sem unidade no arquivo: pelo tamanho
        m = max(tam)
        u = 0.001 if m > 1000 else 0.01 if m > 250 else 1.0
    return {'camadas': sorted(cams.values(), key=lambda c: -c['n']), 'unidade': u, 'tamanho': tam, 'plano': tam[2] < 1e-6 * max(max(tam), 1.0), 'ignorados': fora}


def importar(dados: bytes, camadas: dict, escala: float, vista: str = '3d', material: str | None = None, apoio: str = '',
             dividir: bool = True, tol: float = 0.002) -> dict:
    """camadas: {camada: perfil}; escala: m por unidade; vista: 'xz' (desenho 2D = elevacao), 'xy' (planta) ou '3d'.
    apoio: '' | 'engaste' | 'articulado' nos nos mais baixos. dividir: quebra a barra onde outra termina nela."""
    from . import secoes as S
    for p in set(camadas.values()):
        S.por_nome(p)                                          # perfil invalido -> erro ja com o nome
    segs, _ = _segmentos(_abrir(dados))
    segs = [s for s in segs if s[0] in camadas]
    if not segs:
        raise ValueError('Escolha pelo menos uma camada com linhas.')
    P = (lambda p: (p[0] * escala, 0.0, p[1] * escala)) if vista == 'xz' else (lambda p: (p[0] * escala, p[1] * escala, 0.0 if vista == 'xy' else p[2] * escala))
    pts = [[P(a), P(b), c] for c, a, b in segs]
    # desenho longe da origem: traz para (0, 0, 0)
    o = [min(p[i] for s in pts for p in s[:2]) for i in range(3)]
    cel, coords = {}, []

    def no(p):
        p = tuple(round(p[i] - o[i], 5) for i in range(3))
        k = tuple(math.floor(v / tol) for v in p)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for i in cel.get((k[0] + dx, k[1] + dy, k[2] + dz), ()):
                        if math.dist(coords[i], p) <= tol:
                            return i
        coords.append(p)
        cel.setdefault(k, []).append(len(coords) - 1)
        return len(coords) - 1
    bruto, curtas = [], 0
    for a, b, c in pts:
        if math.dist(a, b) < LADO_MIN:
            curtas += 1
            continue
        i, j = no(a), no(b)
        if i != j:
            bruto.append((i, j, c))
    barras, vistos, rep, div = [], set(), 0, 0
    for i, j, c in bruto:
        seq = [i, j]
        if dividir:
            A, B = coords[i], coords[j]
            L = math.dist(A, B)
            u = [(B[k] - A[k]) / L for k in range(3)]
            lo, hi = [min(A[k], B[k]) - tol for k in range(3)], [max(A[k], B[k]) + tol for k in range(3)]
            meio = []
            for n, q in enumerate(coords):
                if n in (i, j) or not all(lo[k] <= q[k] <= hi[k] for k in range(3)):
                    continue
                t = sum((q[k] - A[k]) * u[k] for k in range(3))
                if tol < t < L - tol and math.dist(q, [A[k] + t * u[k] for k in range(3)]) <= tol:
                    meio.append((t, n))
            div += bool(meio)
            seq = [i] + [n for _, n in sorted(meio)] + [j]
        for a, b in zip(seq, seq[1:]):
            ch = (min(a, b), max(a, b))
            if ch in vistos:
                rep += 1
                continue
            vistos.add(ch)
            barras.append({'id': len(barras) + 1, 'ni': a + 1, 'nf': b + 1, 'secao': camadas[c], **({'material': material} if material else {})})
    if len(barras) > MAX_BARRAS:
        raise ValueError(f'O desenho gera {len(barras)} barras (maximo {MAX_BARRAS}). Escolha menos camadas.')
    usados = {n for b in barras for n in (b['ni'], b['nf'])}
    zmin = min(coords[n - 1][2] for n in usados)
    nos = [{'id': n, 'x': coords[n - 1][0], 'y': coords[n - 1][1], 'z': coords[n - 1][2], **({'apoio': apoio} if apoio and coords[n - 1][2] - zmin < 0.01 else {})} for n in sorted(usados)]
    avisos = [t for t in (curtas and f'{curtas} traço(s) menor(es) que 1 cm ignorado(s).', rep and f'{rep} linha(s) repetida(s) ignorada(s).',
                          div and f'{div} linha(s) dividida(s) onde outra termina.', not apoio and 'Defina os apoios.') if t]
    return {'modelo': {'descricao': 'Importado de DXF', 'peso_proprio': 'PP', 'gerar_combinacoes': True, 'material_padrao': material or 'ASTM A572 GR50', 'concreto_padrao': 'C25',
                       'nos': nos, 'barras': barras, 'cargas_barras': [], 'cargas_nodais': [], 'acoes': {'PP': {'natureza': 'permanente', 'categoria': 'metalica'}}},
            'avisos': avisos, 'resumo': {'nos': len(nos), 'barras': len(barras)}}
