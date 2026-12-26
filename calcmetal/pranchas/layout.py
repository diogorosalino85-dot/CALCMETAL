"""Diagramacao das folhas: blocos medidos pela caixa real, sem sobreposicao, com paginacao automatica.

A folha tem uma zona de desenho (esquerda), uma coluna de quadros e notas (direita) e o carimbo no canto
inferior direito. Cada desenho e um Bloco; o que nao cabe vai para a folha seguinte.
"""
from __future__ import annotations
import dataclasses
from dataclasses import dataclass, field
from typing import Any, Callable, List, Optional

from .modelo_prancha import (
    FORMATOS_MM, LEGENDA_LARGURA_MM, Grupo, Linha, Prancha, Tabela, Texto,
    adicionar_moldura_e_carimbo, altura_carimbo, deslocar, largura_texto, limites, quebrar_texto,
)

COLUNA_MM = {'A4': 104.0, 'A3': 138.0, 'A2': 174.0, 'A1': 174.0, 'A0': 174.0}
FOLGA = 5.0          # afastamento minimo entre blocos (mm)
BORDA = 3.0          # afastamento da margem (mm)


@dataclass(eq=False)
class Bloco:
    itens: List[Any]
    dados: Any = None                       # elemento(s) representado(s), para os quadros da folha
    barras: List[int] = field(default_factory=list)
    escala: int = 0
    _cx: Optional[tuple] = None

    @property
    def caixa(self):
        if self._cx is None:
            self._cx = limites(self.itens)
        return self._cx

    @property
    def w(self) -> float:
        return self.caixa[2] - self.caixa[0]

    @property
    def h(self) -> float:
        return self.caixa[3] - self.caixa[1]

    def em(self, x: float, y_topo: float) -> list:
        """Itens deslocados com o canto superior esquerdo da caixa em (x, y_topo)."""
        x0, _, _, y1 = self.caixa
        return [deslocar(i, x - x0, y_topo - y1) for i in self.itens]


class Zonas:
    """Retangulos uteis da folha: desenho (acima e ao lado do carimbo) e coluna de quadros."""
    def __init__(self, formato: str):
        self.formato = formato if formato in FORMATOS_MM else 'A3'
        x0, y0, x1, y1 = Prancha('', '', '', self.formato).area_util
        self.x0, self.y0, self.y1 = x0 + BORDA + 1.0, y0 + BORDA + 1.5, y1 - BORDA - 1.0
        self.col_w = COLUNA_MM[self.formato]
        self.col_x = x1 - BORDA - self.col_w
        self.y_car = y0 + altura_carimbo(self.formato) + BORDA
        self.dir_alto = self.col_x - FOLGA                         # limite direito acima do carimbo
        self.dir_baixo = min(self.dir_alto, x1 - LEGENDA_LARGURA_MM - FOLGA)
        self.col_h = self.y1 - self.y_car

    @property
    def w_max(self) -> float:
        return self.dir_alto - self.x0

    @property
    def h_max(self) -> float:
        return self.y1 - self.y0

    @property
    def h_alto(self) -> float:
        """Altura da zona de desenho acima do carimbo (onde a largura e w_max)."""
        return self.y1 - self.y_car

    def cabe(self, w: float, h: float) -> bool:
        return (w <= self.w_max and h <= self.h_alto) or (w <= self.dir_baixo - self.x0 and h <= self.h_max)


def melhor_escala(fn: Callable[[int], Bloco], escalas, zonas: Zonas, w_lim: float | None = None,
                  h_lim: float | None = None) -> Bloco:
    """Constroi o bloco na maior escala da serie que cabe na folha (e nos limites pedidos)."""
    b = None
    for e in escalas:
        b = fn(e)
        b.escala = e
        if zonas.cabe(b.w, b.h) and (w_lim is None or b.w <= w_lim) and (h_lim is None or b.h <= h_lim):
            break
    return b


def empacotar(blocos: List[Bloco], z: Zonas) -> Optional[list]:
    """Posicoes (x, y_topo) em fileiras; blocos baixos empilham na coluna vizinha a um bloco alto. None se nao cabe."""
    fileiras, y, i = [], z.y1, 0
    while i < len(blocos):
        cols, larg, alt = [], 0.0, 0.0                 # cada coluna: [blocos, largura, altura]
        while i < len(blocos):
            b = blocos[i]
            if len(cols) > 1:                          # tenta empilhar sob o bloco anterior, sem aumentar a fileira
                q = cols[-1]
                nl = larg - q[1] + max(q[1], b.w)
                lim = z.dir_alto if y - alt >= z.y_car else z.dir_baixo
                if q[2] + FOLGA + b.h <= alt and nl <= lim - z.x0 + 1e-6:
                    q[0].append(b)
                    q[1], q[2], larg = max(q[1], b.w), q[2] + FOLGA + b.h, nl
                    i += 1
                    continue
            nl, na = larg + (FOLGA if cols else 0.0) + b.w, max(alt, b.h)
            lim = z.dir_alto if y - na >= z.y_car else z.dir_baixo
            if y - na < z.y0 or nl > lim - z.x0 + 1e-6:
                break
            cols.append([[b], b.w, b.h])
            larg, alt = nl, na
            i += 1
        if not cols:
            return None
        fileiras.append((cols, larg, alt, y))
        y -= alt + FOLGA
    # Distribui a sobra vertical entre as fileiras (sem invadir o carimbo) e a horizontal entre as colunas
    sobra = max(0.0, (y + FOLGA) - z.y0)
    extra = min(12.0, sobra / len(fileiras))
    while extra > 0.5:
        if all(yt - k * extra - alt >= (z.y_car if z.x0 + larg > z.dir_baixo else z.y0)
               for k, (_, larg, alt, yt) in enumerate(fileiras)):
            break
        extra *= 0.5
    else:
        extra = 0.0
    pos = []
    for k, (cols, larg, alt, yt) in enumerate(fileiras):
        yt -= k * extra
        lim = z.dir_alto if yt - alt >= z.y_car else z.dir_baixo
        gx = min(14.0, max(0.0, lim - z.x0 - larg) / max(1, len(cols)))
        x = z.x0
        for bs, w, h in cols:
            gy = min(10.0, (alt - h) / max(1, len(bs) - 1)) if len(bs) > 1 else 0.0
            yb = yt
            for b in bs:
                pos.append((x, yb))
                yb -= b.h + FOLGA + gy
            x += w + FOLGA + gx
    return pos


def melhor_montagem(tentativas: list) -> List[Prancha]:
    """Menor numero de folhas; no empate, a primeira tentativa (ordenar da maior escala para a menor)."""
    melhor = None
    for t in tentativas:
        prs = t()
        if melhor is None or len(prs) < len(melhor):
            melhor = prs
        if len(melhor) == 1:
            break
    return melhor


# =====================================================================================
# Quadros e notas
# =====================================================================================
def tabela(titulo: str, colunas: list, linhas: list, largura: float, totais: list | None = None,
           alinhar: str = '', alt_linha: float = 4.0, alt_txt: float = 1.6, alerta: list | None = None) -> Tabela:
    """Tabela com colunas proporcionais ao conteudo. alinhar: uma letra por coluna (e, c, d)."""
    linhas = [[str(v) for v in l] for l in linhas]
    todas = [(colunas, True)] + [(l, False) for l in linhas] + ([(totais, True)] if totais else [])
    ws = [max(largura_texto(l[j], alt_txt, neg) for l, neg in todas) + 2.2 for j in range(len(colunas))]
    f = largura / sum(ws)
    ws = [w + (largura - sum(ws)) / len(ws) for w in ws] if f >= 1.0 else [w * f for w in ws]
    al = {'e': 'esq', 'd': 'dir'}
    return Tabela(0.0, 0.0, ws, titulo, list(colunas), linhas, totais, alt_linha, alt_txt,
                  alinhar_cols=[al.get(c, 'centro') for c in (alinhar or 'c' * len(colunas))], linhas_alerta=list(alerta or []))


def dividir_tabela(tb: Tabela, h_max: float) -> tuple[Optional[Tabela], Optional[Tabela]]:
    """(parte que cabe em h_max, resto). Os totais ficam na ultima parte."""
    if tb.altura <= h_max:
        return tb, None
    n = int((h_max - (tb.altura_linha + 1.0) - tb.altura_linha) / tb.altura_linha)
    n = min(n, len(tb.linhas) - 1)
    if n < 3:
        return None, tb
    base = tb.titulo.replace(' (continuação)', '')
    a = dataclasses.replace(tb, linhas=tb.linhas[:n], totais=None, linhas_alerta=[i for i in tb.linhas_alerta if i < n])
    b = dataclasses.replace(tb, linhas=tb.linhas[n:], titulo=base + ' (continuação)',
                            linhas_alerta=[i - n for i in tb.linhas_alerta if i >= n])
    return a, b


def notas(titulo: str, textos: List[str], largura: float, alt: float = 1.6, camada: str = 'TEXTOS',
          numerar: bool = True) -> Bloco:
    """Bloco de notas numeradas com quebra de linha."""
    itens = [Texto(0.0, 0.0, titulo, 2.0, camada, valign='topo', negrito=True),
             Linha(0.0, -3.0, largura, -3.0, 'SIMBOLOS' if camada == 'TEXTOS' else camada, 0.25)]
    y, rec = -4.2, 4.6 if numerar else 0.0
    for i, t in enumerate(textos, 1):
        if numerar:
            itens.append(Texto(0.0, y, f'{i}.', alt, camada, valign='topo', negrito=True))
        for l in quebrar_texto(t, largura - rec - 0.5, alt):
            itens.append(Texto(rec, y, l, alt, camada, valign='topo'))
            y -= alt * 1.55
        y -= 0.5
    return Bloco(itens)


def bloco_tabela(tb: Tabela) -> Bloco:
    return Bloco([tb])


def montar(formato: str, blocos: List[Bloco], criar: Callable[[int, List[Bloco]], Prancha],
           coluna: Callable[[List[Bloco], int], tuple] | None = None, fila: List[Any] | None = None) -> List[Prancha]:
    """Distribui os blocos em folhas.

    coluna(blocos, indice) -> (obrigatorios, opcionais): quadros que dependem do que esta na folha.
    fila: quadros comuns a todo o conjunto (Tabela ou Bloco), consumidos em ordem folha a folha.
    """
    z = Zonas(formato)
    pend, fila, folhas = list(blocos), list(fila or []), []

    def altura(lst) -> float:
        return sum((q.altura if isinstance(q, Tabela) else q.h) + 3.5 for q in lst) - 3.5 if lst else 0.0

    while pend or fila:
        k = len(folhas)
        atual, pos = [], []
        if not pend:                                   # so restaram quadros: ocupam a zona de desenho
            while fila:
                q = fila[0]
                if isinstance(q, Tabela):
                    a, resto = dividir_tabela(q, z.h_alto)
                    b, novo = bloco_tabela(a or q), ([resto] if a is not None and resto is not None else [])
                else:
                    b, novo = q, []
                p = empacotar(atual + [b], z)
                if p is None:
                    break
                atual.append(b)
                pos = p
                fila = novo + fila[1:]
            if not atual:                              # quadro maior que a folha: forca a entrada
                q = fila.pop(0)
                atual, pos = [bloco_tabela(q) if isinstance(q, Tabela) else q], [(z.x0, z.y1)]
        for b in list(pend):                           # na ordem; os menores preenchem a sobra da folha
            t = atual + [b]
            p = empacotar(t, z)
            if p is not None and not (coluna and altura(coluna(t, k)[0]) > z.col_h):
                atual, pos = t, p
                pend.remove(b)
        if not atual:
            atual, pos = [pend.pop(0)], [(z.x0, z.y1)]
        pr = criar(k, atual)
        pr.formato = z.formato
        for b, (x, y) in zip(atual, pos):
            pr.itens.extend(b.em(x, y))
            pr.barras.extend(b.barras)
            pr.caixas.append((x, y - b.h, x + b.w, y))
        # Coluna de quadros
        y = z.y1
        col = []
        if coluna:
            obr, opc = coluna(atual, k)
            col = list(obr)
            for q in opc:
                if altura(col + [q]) <= z.col_h:
                    col.append(q)
        while fila:
            q = fila[0]
            livre = z.col_h - altura(col) - (3.5 if col else 0.0)
            if isinstance(q, Tabela):
                a, resto = dividir_tabela(q, livre)
                if a is None:
                    break
                col.append(a)
                fila = ([resto] if resto is not None else []) + fila[1:]
                if resto is not None:
                    break
            elif q.h <= livre:
                col.append(q)
                fila.pop(0)
            else:
                break
        for q in col:
            b = bloco_tabela(q) if isinstance(q, Tabela) else q
            if y - b.h < z.y_car - 0.5:                # so acontece se um quadro obrigatorio for maior que a coluna
                fila.append(q)
                continue
            pr.itens.extend(b.em(z.col_x, y))
            pr.caixas.append((z.col_x, y - b.h, z.col_x + b.w, y))
            y -= b.h + 3.5
        folhas.append(pr)
    for pr in folhas:
        adicionar_moldura_e_carimbo(pr)
    return folhas


def grupo_bloco(itens: list, gid: str, barras: List[int], tipo: str, titulo: str, meta: dict | None = None) -> list:
    """Envolve os itens num Grupo interativo (clique no navegador)."""
    return [Grupo(gid, barras[0] if barras else None, tipo, titulo, meta or {}, itens, list(barras))]
