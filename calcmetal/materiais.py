"""Acos estruturais usuais (fy, fu em MPa). E = 200 GPa, G = 77 GPa, gamma = 78,5 kN/m3."""
from .modelo import Material

ACOS = {
    'ASTM A36': (250, 400), 'ASTM A570 GR36': (250, 365), 'ASTM A572 GR50': (345, 450),
    'A572-GR42': (290, 415), 'A588': (345, 485), 'ASTM A500 GRB': (290, 400),
    'COS-AR-COR 400': (250, 380), 'COS-AR-COR 400E': (300, 380), 'COS-AR-COR 500': (375, 490),
    'COS-CIVIL 300': (300, 400), 'COS-CIVIL 350': (350, 490), 'CSN-COR 420': (300, 420),
    'USI-SAC-300': (300, 400), 'USI-SAC-350': (350, 485), 'USI-LN 380': (380, 490),
    'ZAR-230': (230, 310), 'ZAR-250': (250, 360), 'ZAR-280': (280, 380),
    'ZAR-345': (345, 430), 'ZAR-400': (400, 450),
}


def material(nome: str) -> Material:
    chave = nome.strip().upper()
    for k, (fy, fu) in ACOS.items():
        if k.upper() == chave:
            return Material(k, fy=fy * 1e3, fu=fu * 1e3)
    raise ValueError(f'Aco "{nome}" nao cadastrado. Opcoes: {", ".join(ACOS)}')
