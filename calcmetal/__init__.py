"""CalcMetal - analise e dimensionamento de estruturas metalicas de barras."""
from .modelo import (Modelo, Material, Secao, No, Barra, LIVRE, ENGASTE, ARTICULADO, ROTULA)
from .analise import Analise, Resultado, ErroAnalise

__version__ = '0.1.0'
