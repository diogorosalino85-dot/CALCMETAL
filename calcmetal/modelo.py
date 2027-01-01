"""
Modelo estrutural (dados de entrada).

UNIDADES (internas, sempre):  kN, m, rad.   E e G em kN/m2,  peso especifico em kN/m3.

EIXOS LOCAIS DA BARRA
  x : do no inicial (ni) para o no final (nf)
  Barra nao vertical:  y = horizontal (Z_global x x),  z = x x y  (aponta "para cima")
  Barra vertical:      y = Y_global,                   z = x x y
  beta (graus): giro da secao em torno de x, aplicado depois.
  => Iy = inercia em torno do eixo local y (flexao no plano x-z, em geral o eixo FORTE
     quando a altura da secao esta na direcao z).  Iz = em torno de z.

GRAUS DE LIBERDADE por no: (ux, uy, uz, rx, ry, rz)
"""
from __future__ import annotations
import copy
from dataclasses import dataclass, field
from typing import Dict, List, Tuple, Optional

Vec6 = Tuple[float, float, float, float, float, float]
Bool6 = Tuple[bool, bool, bool, bool, bool, bool]
LIVRE: Bool6 = (False,) * 6
ENGASTE: Bool6 = (True,) * 6
ARTICULADO: Bool6 = (True, True, True, False, False, False)
ROTULA: Bool6 = (False, False, False, False, True, True)   # libera My e Mz numa extremidade


@dataclass
class Material:
    nome: str = 'Aco'
    E: float = 200e6        # kN/m2  (200 GPa)
    G: float = 77e6         # kN/m2  (77 GPa)
    gamma: float = 78.5     # kN/m3
    fy: float = 250e3       # kN/m2  (250 MPa)
    fu: float = 400e3       # kN/m2  (400 MPa)
    tipo: str = 'aco'       # 'aco' | 'concreto' | 'armadura'
    fck: float = 0.0        # kN/m2  (ex.: C25 = 25000 kN/m2)
    fctm: float = 0.0       # kN/m2
    caa: str = 'II'         # Classe de Agressividade Ambiental NBR 6118 (I a IV)
    cobrimento: float = 0.030   # m (padrao 30 mm)
    aco_armadura: str = 'CA-50'
    aco_estribo: str = 'CA-50'


@dataclass
class Secao:
    """Propriedades nos EIXOS PRINCIPAIS da secao (y' forte em geral, z')."""
    nome: str
    A: float            # m2
    Iy: float           # m4 (em torno do eixo principal y')
    Iz: float           # m4 (em torno do eixo principal z')
    J: float            # m4 (constante de torcao)
    Cw: float = 0.0     # m6 (constante de empenamento)
    alpha: float = 0.0  # graus: giro dos eixos principais em relacao aos geometricos (L, Z)
    Wy: float = 0.0     # m3 modulo elastico (fibra extrema) em torno de y'
    Wz: float = 0.0
    ry: float = 0.0     # m raios de giracao
    rz: float = 0.0
    y0: float = 0.0     # m centro de cisalhamento em relacao ao centroide (eixos principais)
    z0: float = 0.0
    r0: float = 0.0     # m raio de giracao polar em relacao ao centro de cisalhamento
    yc: float = 0.0     # m centroide no sistema da geometria (para desenho e FSM)
    zc: float = 0.0
    massa: float = 0.0  # kg/m
    tipo: str = ''
    dims: list = field(default_factory=list)   # dimensoes (m)
    fonte: str = 'usuario'
    geometria: list = field(default_factory=list, repr=False)  # para desenho / etapa 4
    meta: dict = field(default_factory=dict, repr=False)       # dados extras (concreto / vigas mistas)

    @property
    def peso(self) -> float:
        """Peso linear (kN/m)."""
        return (self.massa or self.A * 7850.0) * 9.80665 / 1000


@dataclass
class No:
    id: int
    x: float
    y: float
    z: float
    apoio: Bool6 = LIVRE
    molas: Vec6 = (0.0,) * 6      # rigidez de mola por GDL (kN/m ou kN.m/rad)
    travamento: Tuple[bool, bool, bool] = (False,) * 3   # deslocamento X, Y, Z impedido por elemento NAO modelado
                                                         # (terca, contraventamento): hipotese do projetista, nao e base

    @property
    def restricoes(self) -> Bool6:
        """GDL impedidos na analise: apoio + travamentos declarados."""
        t = (*self.travamento, False, False, False)
        return tuple(bool(a or b) for a, b in zip(self.apoio, t))


@dataclass
class Barra:
    id: int
    ni: int
    nf: int
    secao: str
    material: str = 'Aco'
    beta: float = 0.0              # graus
    lib_i: Bool6 = LIVRE           # liberacoes na extremidade inicial (N, Vy, Vz, T, My, Mz)
    lib_f: Bool6 = LIVRE
    dim: dict = field(default_factory=dict)        # parametros de flambagem (Ky, Kz, Kt, Lb, Cb...)
    funcao: Optional[str] = None                   # viga | pilar | diagonal (ELS)
    limite_flecha: Optional[float] = None          # ex.: 250 -> L/250
    so_tracao: bool = False                        # tirante: sai da analise (rigidez axial nula) se comprimido
    armadura: dict = field(default_factory=dict)   # overrides de armadura / conectores (UI / pranchas)
    mista: dict = field(default_factory=dict)      # faixa de laje da viga mista: b1_mm, b2_mm, trib_m, borda_mm, laje
    auxiliar: bool = False                         # so transmite esforco na analise: nao e peca, nao tem peso nem verificacao


@dataclass
class CargaNodal:
    caso: str
    no: int
    F: Vec6                        # (Fx, Fy, Fz, Mx, My, Mz) globais


@dataclass
class CargaDistribuida:
    """Carga linearmente variavel ao longo de toda a barra (kN/m, por comprimento real)."""
    caso: str
    barra: int
    qi: Tuple[float, float, float]                  # no inicio
    qf: Optional[Tuple[float, float, float]] = None  # no fim (None = uniforme)
    sistema: str = 'global'                         # 'global' ou 'local'
    a: Optional[float] = None                       # trecho carregado: de a ate b (m a partir de ni);
    b: Optional[float] = None                       #   None = barra inteira


@dataclass
class CargaPontual:
    """Forca concentrada no interior da barra, a distancia a (m) do no inicial."""
    caso: str
    barra: int
    a: float
    F: Tuple[float, float, float]
    sistema: str = 'global'


@dataclass
class Modelo:
    nos: Dict[int, No] = field(default_factory=dict)
    barras: Dict[int, Barra] = field(default_factory=dict)
    secoes: Dict[str, Secao] = field(default_factory=dict)
    materiais: Dict[str, Material] = field(default_factory=lambda: {'Aco': Material()})
    cargas_nodais: List[CargaNodal] = field(default_factory=list)
    cargas_dist: List[CargaDistribuida] = field(default_factory=list)
    cargas_pont: List[CargaPontual] = field(default_factory=list)
    caso_peso_proprio: Optional[str] = 'PP'          # None = nao gerar peso proprio
    combinacoes: Dict[str, Dict[str, float]] = field(default_factory=dict)
    tipo_combinacao: Dict[str, str] = field(default_factory=dict)   # nome -> ELU / ELS_rara / ...
    acoes: Dict[str, dict] = field(default_factory=dict)            # classificacao dos casos
    info_vento: Optional[dict] = None
    opcoes_analise: dict = field(default_factory=dict)   # segunda_ordem, imperfeicoes, reducao_rigidez
    travados: set = field(default_factory=set)            # nos com travamento lateral (fora do plano)

    # --- atalhos de construcao -------------------------------------------------
    def no(self, id, x, y, z, apoio=LIVRE, molas=(0.0,) * 6):
        self.nos[id] = No(id, x, y, z, tuple(apoio), tuple(molas)); return self.nos[id]

    def sem_auxiliares(self):
        """O mesmo modelo so com as barras que existem na obra (peso, lista de material, ligacoes)."""
        if not any(b.auxiliar for b in self.barras.values()):
            return self
        m = copy.copy(self)
        m.barras = {i: b for i, b in self.barras.items() if not b.auxiliar}
        return m

    def barra(self, id, ni, nf, secao, material='Aco', beta=0.0, lib_i=LIVRE, lib_f=LIVRE):
        self.barras[id] = Barra(id, ni, nf, secao, material, beta, tuple(lib_i), tuple(lib_f))
        return self.barras[id]

    def secao(self, nome, A, Iy, Iz, J):
        self.secoes[nome] = Secao(nome, A, Iy, Iz, J); return self.secoes[nome]

    def carga_no(self, caso, no, Fx=0, Fy=0, Fz=0, Mx=0, My=0, Mz=0):
        self.cargas_nodais.append(CargaNodal(caso, no, (Fx, Fy, Fz, Mx, My, Mz)))

    def carga_barra(self, caso, barra, qi, qf=None, sistema='global', a=None, b=None):
        self.cargas_dist.append(CargaDistribuida(caso, barra, tuple(qi), tuple(qf) if qf else None, sistema,
                                                 None if a is None else float(a), None if b is None else float(b)))

    def carga_pontual(self, caso, barra, a, F, sistema='global'):
        self.cargas_pont.append(CargaPontual(caso, barra, float(a), tuple(float(v) for v in F), sistema))

    def combinacao(self, nome, tipo='ELU', **fatores):
        self.combinacoes[nome] = dict(fatores)
        self.tipo_combinacao[nome] = tipo

    def acao_peso_proprio(self) -> dict:
        """Classificacao do peso proprio quando o modelo nao informa: com concreto (armado ou misto), moldada no local."""
        from .dimensionamento.comum import CONCRETO_TIPOS, MISTA_TIPOS, PILAR_MISTO_TIPOS
        com_conc = any(self.secoes[b.secao].tipo in CONCRETO_TIPOS | MISTA_TIPOS | PILAR_MISTO_TIPOS
                       for b in self.barras.values() if b.secao in self.secoes)
        return {'natureza': 'permanente', 'categoria': 'moldada_local' if com_conc else 'metalica'}

    def gerar_combinacoes(self, somente=None):
        """Gera combinacoes NBR 8681/8800 a partir de self.acoes. somente='ELS' gera apenas as de
        servico e mantem as ELU existentes; caso contrario substitui todas."""
        from .acoes import gerar, ErroAcoes
        acoes = dict(self.acoes)
        if self.caso_peso_proprio and self.caso_peso_proprio not in acoes:
            acoes[self.caso_peso_proprio] = self.acao_peso_proprio()
        faltando = [c for c in self.casos if c not in acoes]
        if faltando:
            raise ErroAcoes('Classifique os casos em "acoes" (natureza/categoria): ' + ', '.join(faltando))
        if somente != 'ELS':
            self.combinacoes.clear(); self.tipo_combinacao.clear()
        for nome, c in gerar({k: v for k, v in acoes.items() if k in self.casos}).items():
            if somente == 'ELS' and not c['tipo'].startswith('ELS'):
                continue
            self.combinacoes[nome] = c['fatores']
            self.tipo_combinacao[nome] = c['tipo']

    @property
    def casos(self) -> List[str]:
        c = []
        if self.caso_peso_proprio:
            c.append(self.caso_peso_proprio)
        for x in [*self.cargas_nodais, *self.cargas_dist, *self.cargas_pont]:
            if x.caso not in c:
                c.append(x.caso)
        return c

    @property
    def casos_fora(self) -> List[str]:
        """Casos com carga que nenhuma combinacao usa: o calculo os ignora."""
        usados = {c for f in self.combinacoes.values() for c in f}
        return [c for c in self.casos if c not in usados] if usados else []      # sem combinacoes, cada caso e calculado sozinho

    # --- validacao --------------------------------------------------------------
    def validar(self) -> List[str]:
        erros = []
        for b in self.barras.values():
            for n in (b.ni, b.nf):
                if n not in self.nos:
                    erros.append(f'Barra {b.id}: no {n} inexistente')
            if b.ni == b.nf:
                erros.append(f'Barra {b.id}: nos inicial e final iguais')
            if b.secao not in self.secoes:
                erros.append(f'Barra {b.id}: secao "{b.secao}" inexistente')
            if b.material not in self.materiais:
                erros.append(f'Barra {b.id}: material "{b.material}" inexistente')
            if b.lib_i[3] and b.lib_f[3]:
                erros.append(f'Barra {b.id}: torcao liberada nas duas extremidades (instavel)')
            if b.lib_i[0] and b.lib_f[0]:
                erros.append(f'Barra {b.id}: axial liberado nas duas extremidades (instavel)')
        for c in self.cargas_nodais:
            if c.no not in self.nos:
                erros.append(f'Carga nodal ({c.caso}): no {c.no} inexistente')
        for c in self.cargas_dist:
            if c.barra not in self.barras:
                erros.append(f'Carga distribuida ({c.caso}): barra {c.barra} inexistente')
        for c in self.cargas_pont:
            if c.barra not in self.barras:
                erros.append(f'Carga concentrada ({c.caso}): barra {c.barra} inexistente')
        casos = set(self.casos)
        for nome, f in self.combinacoes.items():
            for caso in f:
                if caso not in casos:
                    erros.append(f'Combinacao {nome}: caso "{caso}" nao possui cargas')
        if not any(any(n.apoio) or any(n.molas) for n in self.nos.values()):
            erros.append('Modelo sem apoios')
        return erros
