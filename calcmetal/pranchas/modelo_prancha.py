"""Modelo semantico (IR) independente de backend para pranchas tecnicas ABNT.

Todas as coordenadas nas primitivas de `Prancha` estao em milimetros da folha
(origem no canto inferior esquerdo: x para direita, y para cima).
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, List, Optional, Tuple
import copy
import datetime
import math

# Formatos ABNT NBR 16752 em mm (largura, altura) - paisagem
FORMATOS_MM = {
    'A4': (297.0, 210.0),
    'A3': (420.0, 297.0),
    'A2': (594.0, 420.0),
    'A1': (841.0, 594.0),
    'A0': (1189.0, 841.0),
}

# Margens NBR 16752:2020 (esquerda = 20 mm para arquivamento, demais = 10 mm): (esq, dir, inf, sup)
MARGENS_MM = {f: (20.0, 10.0, 10.0, 10.0) for f in FORMATOS_MM}
# Espessura da linha de margem (NBR 16752:2020)
LINHA_MARGEM_MM = {'A4': 0.7, 'A3': 0.7, 'A2': 0.7, 'A1': 1.0, 'A0': 1.0}
LEGENDA_LARGURA_MM = 180.0   # comprimento da legenda (carimbo), NBR 16752:2020

# Camadas padronizadas: nome -> (cor ACI DXF, cor HEX SVG/PDF, espessura mm)
# Hierarquia de penas: 0,70/0,50 armadura e contorno cortado; 0,35 vista; 0,25 estribo; 0,18/0,13 cota e eixo.
CAMADAS_ABNT = {
    'CARIMBO':     (7,   '#1a1a1a', 0.35),
    'FORMAS_CONC': (7,   '#222222', 0.35),
    'ARM_LONG':    (1,   '#c62828', 0.50),
    'ARM_ESTRIBO': (5,   '#1565c0', 0.25),
    'ACO_PERFIL':  (4,   '#00695c', 0.35),
    'ACO_LIGACAO': (6,   '#6a1b9a', 0.30),
    'STUD_BOLT':   (30,  '#e65100', 0.30),
    'COTAS':       (8,   '#455a64', 0.13),
    'TEXTOS':      (7,   '#111111', 0.18),
    'CHAMADAS':    (8,   '#37474f', 0.13),
    'SIMBOLOS':    (7,   '#111111', 0.25),
    'HACHURA':     (9,   '#78909c', 0.09),
    'EIXOS':       (8,   '#78909c', 0.13),
    'TABELAS':     (7,   '#222222', 0.18),
    'APOIOS':      (8,   '#546e7a', 0.25),
    'ALERTAS':     (1,   '#d50000', 0.35),
}

# Razao entre a altura nominal da letra (maiuscula, NBR 16861) e o corpo da fonte (Helvetica/Arial)
CAP_EM = 0.718


def br(v, n: int = 2) -> str:
    """Numero no padrao brasileiro (virgula decimal) com n casas."""
    return f'{float(v):.{n}f}'.replace('.', ',')


def brg(v) -> str:
    """Numero compacto com virgula decimal (12.5 -> 12,5; 10.0 -> 10)."""
    return f'{float(v):g}'.replace('.', ',')


_FONTES: dict = {}
_AVANCOS: dict = {False: {}, True: {}}       # avanco de cada letra, por negrito


def fonte(negrito: bool = False):
    """Fonte embutida (Helvetica com grego e simbolos), usada para medir e para o PDF."""
    if negrito not in _FONTES:
        import pymupdf
        _FONTES[negrito] = pymupdf.Font('hebo' if negrito else 'helv')
    return _FONTES[negrito]


def largura_texto(txt: str, altura_mm: float, negrito: bool = False) -> float:
    """Largura (mm) do texto com altura nominal de letra altura_mm."""
    f = _AVANCOS[negrito]
    total = 0.0
    for c in str(txt):
        a = f.get(c)
        if a is None:
            a = f[c] = fonte(negrito).text_length(c, fontsize=1.0)
        total += a
    return total * altura_mm / CAP_EM


def ajustar_texto(txt: str, larg_max: float, altura_mm: float, negrito: bool = False) -> str:
    """Corta o texto com reticencias para caber em larg_max."""
    txt = str(txt)
    if largura_texto(txt, altura_mm, negrito) <= larg_max:
        return txt
    while txt and largura_texto(txt + '…', altura_mm, negrito) > larg_max:
        txt = txt[:-1]
    return txt.rstrip() + '…' if txt else ''


def quebrar_texto(txt: str, larg_max: float, altura_mm: float, negrito: bool = False) -> List[str]:
    """Quebra o texto em linhas que cabem em larg_max."""
    linhas, atual = [], ''
    for p in str(txt).split():
        t = f'{atual} {p}'.strip()
        if atual and largura_texto(t, altura_mm, negrito) > larg_max:
            linhas.append(atual)
            atual = p
        else:
            atual = t
    return linhas + ([atual] if atual else [])


@dataclass
class Linha:
    x1: float
    y1: float
    x2: float
    y2: float
    camada: str = 'TEXTOS'
    espessura_mm: Optional[float] = None
    tracejada: Any = False          # False | True (tracejada) | 'eixo' (traco-ponto)
    cor_hex: Optional[str] = None


@dataclass
class Polilinha:
    pts: List[Tuple[float, float]]
    fechada: bool = False
    camada: str = 'FORMAS_CONC'
    espessura_mm: Optional[float] = None
    tracejada: bool = False
    preenchimento: Optional[str] = None  # hex opcional


@dataclass
class Circulo:
    cx: float
    cy: float
    r: float
    camada: str = 'ARM_LONG'
    preenchimento: Optional[str] = None
    espessura_mm: Optional[float] = None


@dataclass
class Hachura:
    pts: List[Tuple[float, float]]
    padrao: str = 'AR-CONC'  # 'AR-CONC' | 'ANSI31' | 'SOLID'
    escala: float = 1.0
    camada: str = 'HACHURA'


@dataclass
class Texto:
    x: float
    y: float
    texto: str
    altura_mm: float = 2.5   # altura nominal da letra (maiuscula)
    camada: str = 'TEXTOS'
    alinhar: str = 'esq'     # 'esq' | 'centro' | 'dir'
    valign: str = 'base'     # 'base' | 'meio' | 'topo'
    rotacao: float = 0.0
    negrito: bool = False
    cor_hex: Optional[str] = None
    fundo: bool = False      # mascara branca atras do texto


@dataclass
class Cota:
    x1: float
    y1: float
    x2: float
    y2: float
    offset: float
    valor_txt: str
    camada: str = 'COTAS'
    altura_mm: float = 1.8
    fora_ini: bool = False    # se o texto nao couber, sai para o lado da 1a ponta


@dataclass
class Tabela:
    x: float
    y: float                 # canto superior esquerdo
    larguras: List[float]
    titulo: str
    colunas: List[str]
    linhas: List[List[str]]
    totais: Optional[List[str]] = None
    altura_linha: float = 4.2
    altura_txt: float = 1.6
    camada: str = 'TABELAS'
    alinhar_cols: Optional[List[str]] = None
    linhas_alerta: List[int] = field(default_factory=list)   # indices de linhas em vermelho

    @property
    def altura(self) -> float:
        n = 1 + len(self.linhas) + (1 if self.totais else 0)
        return (self.altura_linha + 1.0 if self.titulo else 0.0) + n * self.altura_linha

    @property
    def largura(self) -> float:
        return sum(self.larguras)


@dataclass
class Grupo:
    id: str
    barra_id: Optional[int] = None
    tipo_elem: str = ''
    titulo: str = ''
    meta: dict = field(default_factory=dict)
    itens: List[Any] = field(default_factory=list)
    barras: List[int] = field(default_factory=list)   # todas as barras representadas (elementos iguais)


@dataclass
class Carimbo:
    projeto: str = 'CalcMetal'
    obra: str = ''                  # endereco / local da obra
    conteudo: str = ''
    escala: str = 'Indicadas'
    data: str = field(default_factory=lambda: datetime.date.today().strftime('%d/%m/%Y'))
    responsavel: str = ''
    crea: str = ''
    folha: str = '01/01'
    revisao: str = 'R0'
    fck_texto: str = ''
    cliente: str = ''
    empresa: str = ''
    desenhista: str = ''
    verificador: str = ''
    fase: str = 'Projeto Executivo'
    disciplina: str = 'Estrutural'
    codigo: str = ''                # ex.: EST-CON-01
    art: str = ''
    revisoes: List[dict] = field(default_factory=list)   # {'rev','data','descricao','por'}


CAMPOS_CARIMBO = ('obra', 'responsavel', 'crea', 'cliente', 'empresa', 'desenhista', 'verificador',
                  'fase', 'disciplina', 'art')


def novo_carimbo(extra: Optional[dict], projeto_padrao: str, conteudo: str, codigo: str = '',
                 escala: str = 'Indicadas', fck_texto: str = '') -> Carimbo:
    """Carimbo a partir dos campos digitados pelo usuario (os vazios ficam com o padrao)."""
    ex = extra or {}
    cb = Carimbo(projeto=str(ex.get('projeto') or projeto_padrao), conteudo=conteudo, escala=escala,
                 fck_texto=fck_texto, codigo=codigo)
    for k in CAMPOS_CARIMBO:
        if ex.get(k):
            setattr(cb, k, str(ex[k]).strip())
    if ex.get('data'):
        cb.data = str(ex['data'])
    if ex.get('prefixo') and codigo:
        cb.codigo = f'{str(ex["prefixo"]).strip()}-{codigo}'
    revs = [r for r in (ex.get('revisoes') or []) if isinstance(r, dict) and (r.get('rev') or r.get('descricao'))]
    cb.revisoes = [{k: str(r.get(k) or '') for k in ('rev', 'data', 'descricao', 'por')} for r in revs]
    if ex.get('revisao'):
        cb.revisao = str(ex['revisao'])
    elif cb.revisoes:
        cb.revisao = cb.revisoes[-1]['rev'] or cb.revisao
    if not cb.revisoes:
        cb.revisoes = [{'rev': cb.revisao, 'data': cb.data, 'descricao': 'Emissão inicial', 'por': cb.desenhista}]
    return cb


@dataclass
class Prancha:
    id: str
    titulo: str
    tipo: str                # 'concreto_vigas' | 'concreto_pilares' | 'vigas_mistas' | 'metalica'
    formato: str = 'A3'
    escala_label: str = 'Indicadas'
    carimbo: Carimbo = field(default_factory=Carimbo)
    itens: List[Any] = field(default_factory=list)
    resumo: dict = field(default_factory=dict)
    barras: List[int] = field(default_factory=list)
    mono: bool = False       # penas em preto (plotagem P&B)
    caixas: List[Tuple[float, float, float, float]] = field(default_factory=list)   # area ocupada por desenho/quadro

    @property
    def largura(self) -> float:
        return FORMATOS_MM.get(self.formato, FORMATOS_MM['A3'])[0]

    @property
    def altura(self) -> float:
        return FORMATOS_MM.get(self.formato, FORMATOS_MM['A3'])[1]

    @property
    def area_util(self) -> Tuple[float, float, float, float]:
        """(x0, y0, x1, y1) da area util dentro da margem ABNT."""
        esq, dir_, inf, sup = MARGENS_MM.get(self.formato, MARGENS_MM['A3'])
        return esq, inf, self.largura - dir_, self.altura - sup


# =====================================================================================
# Geometria comum aos renderizadores: cota e tabela viram linhas, poligonos e textos
# =====================================================================================
def ponto_base_texto(t: Texto) -> Tuple[float, float]:
    """Ponto na linha de base, conforme o alinhamento vertical e a rotacao."""
    dy = {'meio': -t.altura_mm / 2.0, 'topo': -t.altura_mm}.get(t.valign, 0.0)
    a = math.radians(t.rotacao)
    return t.x - dy * math.sin(a), t.y + dy * math.cos(a)


def caixa_texto(t: Texto, folga: float = 0.0) -> List[Tuple[float, float]]:
    """Quatro cantos da caixa do texto (considera alinhamento e rotacao)."""
    bx, by = ponto_base_texto(t)
    w = largura_texto(t.texto, t.altura_mm, t.negrito)
    x0 = {'centro': -w / 2.0, 'dir': -w}.get(t.alinhar, 0.0) - folga
    x1, y0, y1 = x0 + w + 2 * folga, -folga - 0.25 * t.altura_mm, t.altura_mm + folga
    a = math.radians(t.rotacao)
    c, s = math.cos(a), math.sin(a)
    return [(bx + x * c - y * s, by + x * s + y * c) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]


def mascara_texto(t: Texto, folga: float = 0.3) -> List[Tuple[float, float]]:
    """Retangulo branco atras do texto (sem a area dos descendentes, para nao apagar a linha de cota)."""
    p = caixa_texto(t, folga)
    k = 0.25 * t.altura_mm
    a = math.radians(t.rotacao)
    ux, uy = -math.sin(a) * k, math.cos(a) * k
    return [(p[0][0] + ux, p[0][1] + uy), (p[1][0] + ux, p[1][1] + uy), p[2], p[3]]


def expandir_cota(c: Cota) -> list:
    dx, dy = c.x2 - c.x1, c.y2 - c.y1
    L = math.hypot(dx, dy)
    if L < 1e-6:
        return []
    ux, uy = dx / L, dy / L
    nx, ny = -uy, ux
    s = 1.0 if c.offset >= 0 else -1.0
    ax1, ay1 = c.x1 + nx * c.offset, c.y1 + ny * c.offset
    ax2, ay2 = c.x2 + nx * c.offset, c.y2 + ny * c.offset
    out = []
    g = min(1.0, abs(c.offset))                      # a linha de chamada nao encosta na peca
    for (px, py), (qx, qy) in (((c.x1, c.y1), (ax1, ay1)), ((c.x2, c.y2), (ax2, ay2))):
        out.append(Linha(px + nx * g * s, py + ny * g * s, qx + nx * 1.2 * s, qy + ny * 1.2 * s, c.camada, 0.13))
    out.append(Linha(ax1 - ux * 1.2, ay1 - uy * 1.2, ax2 + ux * 1.2, ay2 + uy * 1.2, c.camada, 0.13))
    for px, py in ((ax1, ay1), (ax2, ay2)):
        tx, ty = (ux + nx) * 0.75, (uy + ny) * 0.75
        out.append(Linha(px - tx, py - ty, px + tx, py + ty, c.camada, 0.30))
    ang = math.degrees(math.atan2(dy, dx))
    inv = ang > 90.1 or ang < -89.9
    if inv:
        ang += 180.0
        nx, ny = -nx, -ny
    h = c.altura_mm
    w = largura_texto(c.valor_txt, h)
    mx, my = (ax1 + ax2) / 2.0, (ay1 + ay2) / 2.0
    if w > L - 1.8:                                   # apertado: reduz ate 1,4 mm; se nao couber, vai para fora
        h = max(1.4, h * (L - 1.8) / w) if L > 2.0 else 1.4
        w = largura_texto(c.valor_txt, h)
        if w > L - 0.9:
            k, d = w / 2.0 + 2.0, w + 2.6
            (qx, qy), sg = ((ax1, ay1), -1.0) if c.fora_ini else ((ax2, ay2), 1.0)
            mx, my = qx + sg * ux * k, qy + sg * uy * k
            out.append(Linha(qx + sg * ux * 1.2, qy + sg * uy * 1.2, qx + sg * ux * d, qy + sg * uy * d, c.camada, 0.13))
    out.append(Texto(mx + nx * 0.7, my + ny * 0.7, c.valor_txt, h, 'TEXTOS', 'centro', 'base', ang, fundo=True))
    return out


def expandir_tabela(tb: Tabela) -> list:
    out, w, hl, x0, y = [], tb.largura, tb.altura_linha, tb.x, tb.y

    def ret(ya, alt, cor, esp):
        out.append(Polilinha([(x0, ya), (x0 + w, ya), (x0 + w, ya - alt), (x0, ya - alt)], True, tb.camada, esp,
                             preenchimento=cor))
    if tb.titulo:
        ret(y, hl + 1.0, '#dfe5e8', 0.35)
        ht = tb.altura_txt + 0.3
        out.append(Texto(x0 + w / 2.0, y - (hl + 1.0) / 2.0, ajustar_texto(tb.titulo, w - 2.0, ht, True), ht,
                         'TEXTOS', 'centro', 'meio', negrito=True))
        y -= hl + 1.0
    y_col = y
    todas = [tb.colunas] + tb.linhas + ([tb.totais] if tb.totais else [])
    for i, row in enumerate(todas):
        cab, tot = i == 0, bool(tb.totais) and i == len(todas) - 1
        alerta = (i - 1) in tb.linhas_alerta and not cab and not tot
        ret(y, hl, '#eef2f4' if cab else ('#f6f1e1' if tot else '#ffffff'), 0.13)
        cx = x0
        for j, (val, wc) in enumerate(zip(row, tb.larguras)):
            al = 'centro' if cab else (tb.alinhar_cols[j] if tb.alinhar_cols and j < len(tb.alinhar_cols) else 'centro')
            px = cx + 0.9 if al == 'esq' else (cx + wc - 0.9 if al == 'dir' else cx + wc / 2.0)
            neg, h = cab or tot, tb.altura_txt
            txt = str(val)
            lw = largura_texto(txt, h, neg)
            if lw > wc - 1.0:                          # reduz ate 85 % antes de cortar com reticencias
                h = max(0.85 * h, h * (wc - 1.0) / lw)
                txt = ajustar_texto(txt, wc - 0.9, h, neg)
            if txt:
                out.append(Texto(px, y - hl / 2.0, txt, h, 'ALERTAS' if alerta else 'TEXTOS', al, 'meio', negrito=neg))
            cx += wc
        y -= hl
    cx = x0
    for wc in tb.larguras[:-1]:
        cx += wc
        out.append(Linha(cx, y_col, cx, y, tb.camada, 0.13))
    out.append(Polilinha([(x0, tb.y), (x0 + w, tb.y), (x0 + w, y), (x0, y)], True, tb.camada, 0.35))
    return out


def primitivas(itens) -> list:
    """Achata grupos, cotas e tabelas em Linha/Polilinha/Circulo/Hachura/Texto (ordem de desenho)."""
    out = []
    for it in itens:
        if isinstance(it, Grupo):
            out.extend(primitivas(it.itens))
        elif isinstance(it, Cota):
            out.extend(expandir_cota(it))
        elif isinstance(it, Tabela):
            out.extend(expandir_tabela(it))
        else:
            out.append(it)
    return out


def limites(itens) -> Tuple[float, float, float, float]:
    """Caixa envolvente (x0, y0, x1, y1) real dos itens, com textos medidos pela fonte."""
    xs, ys = [], []
    for it in primitivas(itens):
        if isinstance(it, Linha):
            pts = [(it.x1, it.y1), (it.x2, it.y2)]
        elif isinstance(it, Circulo):
            pts = [(it.cx - it.r, it.cy - it.r), (it.cx + it.r, it.cy + it.r)]
        elif isinstance(it, Texto):
            pts = caixa_texto(it)
        else:
            pts = it.pts
        xs += [p[0] for p in pts]
        ys += [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys)) if xs else (0.0, 0.0, 0.0, 0.0)


def deslocar(item, dx: float, dy: float):
    """Copia transladada de qualquer item da prancha."""
    it = copy.copy(item)
    if isinstance(it, Grupo):
        it.itens = [deslocar(s, dx, dy) for s in it.itens]
    elif isinstance(it, (Linha, Cota)):
        it.x1 += dx; it.y1 += dy; it.x2 += dx; it.y2 += dy
    elif isinstance(it, (Polilinha, Hachura)):
        it.pts = [(p[0] + dx, p[1] + dy) for p in it.pts]
    elif isinstance(it, Circulo):
        it.cx += dx; it.cy += dy
    elif isinstance(it, (Texto, Tabela)):
        it.x += dx; it.y += dy
    return it


# =====================================================================================
# Moldura, malha de referencia, quadro de revisoes e carimbo
# =====================================================================================
def n_revisoes_visiveis(formato: str) -> int:
    return {'A4': 1, 'A3': 2}.get(formato, 4)


def altura_carimbo(formato: str) -> float:
    """Altura do carimbo + quadro de revisoes (mm)."""
    return 56.0 + 4.0 * (n_revisoes_visiveis(formato) + 1)


def adicionar_moldura_e_carimbo(pr: Prancha):
    """Moldura NBR 16752, malha de referencia, quadro de revisoes e carimbo executivo (180 mm)."""
    W, H = pr.largura, pr.altura
    x0, y0, x1, y1 = pr.area_util
    add = pr.itens.append
    add(Polilinha([(0, 0), (W, 0), (W, H), (0, H)], fechada=True, camada='EIXOS', espessura_mm=0.13))
    add(Polilinha([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], fechada=True, camada='CARIMBO',
                  espessura_mm=LINHA_MARGEM_MM.get(pr.formato, 0.7)))
    if pr.formato != 'A4':                            # malha de referencia (campos de ~50 mm)
        e = 4.5
        add(Polilinha([(x0 - e, y0 - e), (x1 + e, y0 - e), (x1 + e, y1 + e), (x0 - e, y1 + e)], True, 'CARIMBO', 0.18))
        nx, ny = 2 * max(1, round((x1 - x0) / 100.0)), 2 * max(1, round((y1 - y0) / 100.0))
        letras = 'ABCDEFGHJKLMNPQRSTUVWXYZ'
        for k in range(nx):
            xa, xb = x0 + (x1 - x0) * k / nx, x0 + (x1 - x0) * (k + 1) / nx
            for yy in (y0 - e, y1):
                if k:
                    add(Linha(xa, yy, xa, yy + e, 'CARIMBO', 0.18))
                add(Texto((xa + xb) / 2, yy + e / 2, str(k + 1), 2.0, 'CARIMBO', 'centro', 'meio'))
        for k in range(ny):
            ya, yb = y1 - (y1 - y0) * k / ny, y1 - (y1 - y0) * (k + 1) / ny
            for xx in (x0 - e, x1):
                if k:
                    add(Linha(xx, ya, xx + e, ya, 'CARIMBO', 0.18))
                add(Texto(xx + e / 2, (ya + yb) / 2, letras[k], 2.0, 'CARIMBO', 'centro', 'meio'))

    cb = pr.carimbo
    cw = LEGENDA_LARGURA_MM
    cx0, cy0 = x1 - cw, y0
    nrev = n_revisoes_visiveis(pr.formato)
    ht = altura_carimbo(pr.formato)

    def ret(x, y, w, h, esp=0.18, cor=None):
        add(Polilinha([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], True, 'CARIMBO', esp, preenchimento=cor))

    def campo(x, y, w, h, rot, val, alt=2.0, neg=False, centro=False, linhas=1):
        """Celula: rotulo pequeno em cima e valor embaixo (cortado para caber)."""
        ret(x, y, w, h)
        add(Texto(x + 1.2, y + h - 1.0, rot, 1.2, 'COTAS', valign='topo'))
        ls = quebrar_texto(val, w - 2.4, alt, neg) if linhas > 1 else [str(val or '')]
        if len(ls) > linhas:
            ls = ls[:linhas - 1] + [' '.join(ls[linhas - 1:])]
        for i, t in enumerate(ls):
            ty = y + 1.5 + (len(ls) - 1 - i) * alt * 1.55
            t = ajustar_texto(t, w - 2.4, alt, neg)
            if t:
                add(Texto(x + (w / 2 if centro else 1.2), ty, t, alt, 'TEXTOS', 'centro' if centro else 'esq', negrito=neg))

    ret(cx0, cy0, cw, ht, 0.5, '#ffffff')
    # Linha 1: empresa | projeto
    y = cy0 + 43.0
    campo(cx0, y, 52, 13, 'EMPRESA / AUTOR DO PROJETO', cb.empresa or cb.responsavel, 2.2, True, linhas=2)
    grande = largura_texto(cb.projeto, 3.0, True) <= cw - 55
    campo(cx0 + 52, y, cw - 52, 13, 'PROJETO', cb.projeto, 3.0 if grande else 2.3, True, linhas=1 if grande else 2)
    # Linha 2: cliente | obra
    y -= 8.0
    campo(cx0, y, 52, 8, 'CLIENTE / PROPRIETÁRIO', cb.cliente, 1.9)
    campo(cx0 + 52, y, cw - 52, 8, 'OBRA / ENDEREÇO', cb.obra, 1.9)
    # Linha 3: conteudo
    y -= 12.0
    campo(cx0, y, cw - 40, 12, 'CONTEÚDO DA PRANCHA', cb.conteudo or pr.titulo, 2.6, True, linhas=2)
    campo(cx0 + cw - 40, y, 40, 12, 'FASE / DISCIPLINA', f'{cb.fase} {cb.disciplina}'.strip(), 1.9, linhas=2)
    # Linha 4: responsavel + assinatura
    y -= 11.0
    resp = ' · '.join(p for p in (cb.responsavel, cb.crea) if p)
    campo(cx0, y, 92, 11, 'RESPONSÁVEL TÉCNICO / CREA', resp, 2.0, linhas=2)
    campo(cx0 + 92, y, 48, 11, 'ASSINATURA', '')
    campo(cx0 + 140, y, 40, 11, 'ART / RRT', cb.art, 1.9)
    # Linha 5: controle
    y = cy0
    for x, w, rot, val in ((0, 27, 'DESENHO', cb.desenhista), (27, 27, 'VERIFICAÇÃO', cb.verificador),
                           (54, 21, 'DATA', cb.data), (75, 28, 'ESCALA', cb.escala),
                           (103, 13, 'FORMATO', pr.formato), (116, 11, 'REV.', cb.revisao)):
        campo(cx0 + x, y, w, 12, rot, val, 2.0, rot in ('ESCALA', 'REV.'), True, linhas=2)
    campo(cx0 + 127, y, 27, 12, 'CÓDIGO', cb.codigo, 2.0, True, True)
    campo(cx0 + 154, y, 26, 12, 'PRANCHA', cb.folha, 4.2, True, True)
    # Quadro de revisoes (a mais recente embaixo, encostada no carimbo)
    y = cy0 + 56.0
    cols = ((0, 12, 'REV.', 'rev'), (12, 22, 'DATA', 'data'), (34, 118, 'DESCRIÇÃO DA REVISÃO', 'descricao'), (152, 28, 'POR', 'por'))
    revs = cb.revisoes[-nrev:]
    for i in range(nrev + 1):
        yi = y + 4.0 * (nrev - i)
        ret(cx0, yi, cw, 4.0, 0.13, '#eef2f4' if i == 0 else None)
        for x, w, rot, k in cols:
            t = rot if i == 0 else (revs[i - 1][k] if i - 1 < len(revs) else '')
            if t:
                al = 'esq' if k == 'descricao' else 'centro'
                add(Texto(cx0 + x + (1.2 if al == 'esq' else w / 2), yi + 2.0, ajustar_texto(t, w - 1.6, 1.5, i == 0), 1.5,
                          'TEXTOS', al, 'meio', negrito=i == 0))
            if x:
                add(Linha(cx0 + x, yi, cx0 + x, yi + 4.0, 'CARIMBO', 0.13))
    ret(cx0, y, cw, ht - 56.0, 0.35)
    ret(cx0, cy0, cw, 56.0, 0.5)
    add(Texto(x0 + 1.5, y0 + 1.2, 'CalcMetal — Resultado para conferência do responsável técnico. Não medir em escala: valem as cotas.',
              1.3, 'COTAS'))
