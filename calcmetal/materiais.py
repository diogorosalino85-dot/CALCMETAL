"""Acos estruturais (NBR 8800/14762), concretos (NBR 6118:2023) e acos de armadura (CA-50/CA-60).
Unidades internas: kN/m2 e kN/m3. Funcoes auxiliares expoem valores em MPa quando indicado."""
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

# Concretos estruturais usuais (fck em MPa) - ABNT NBR 6118:2023 (agregado granito/gnaisse, alpha_E = 1,0)
CONCRETOS = {
    'C20': 20.0,
    'C25': 25.0,
    'C30': 30.0,
    'C35': 35.0,
    'C40': 40.0,
    'C45': 45.0,
    'C50': 50.0,
}

# Acos de armadura passiva (fyk em MPa, Es em GPa) - ABNT NBR 7480 / NBR 6118:2023
ACOS_ARMADURA = {
    'CA-25': {'fyk': 250.0, 'Es': 210.0},
    'CA-50': {'fyk': 500.0, 'Es': 210.0},
    'CA-60': {'fyk': 600.0, 'Es': 210.0},
}

BITOLAS_MM = (5.0, 6.3, 8.0, 10.0, 12.5, 16.0, 20.0, 25.0, 32.0)

# Cobrimento nominal minimo (mm) - ABNT NBR 6118:2023 Tabela 7.2 (concreto armado)
COBRIMENTO_MIN_MM = {
    'I':   {'viga': 25, 'pilar': 25, 'laje': 20},
    'II':  {'viga': 30, 'pilar': 30, 'laje': 25},
    'III': {'viga': 40, 'pilar': 40, 'laje': 35},
    'IV':  {'viga': 50, 'pilar': 50, 'laje': 45},
}


def propriedades_concreto_mpa(fck_mpa: float, alpha_e: float = 1.0) -> dict:
    """Propriedades elasticas e de resistencia do concreto (MPa) - NBR 6118:2023 8.2.8."""
    fck = float(fck_mpa)
    if fck <= 0:
        raise ValueError(f'fck invalido: {fck}')
    if fck <= 50.0:
        eci = alpha_e * 5600.0 * (fck ** 0.5)
        fctm = 0.3 * (fck ** (2.0 / 3.0))
    else:
        eci = alpha_e * 21500.0 * (((fck / 10.0) + 1.25) ** (1.0 / 3.0))
        fctm = 2.12 * __import__('math').log(1.0 + 0.11 * fck)
    alpha_i = min(0.8 + 0.2 * fck / 80.0, 1.0)
    ecs = alpha_i * eci
    g = ecs / (2.0 * (1.0 + 0.2))
    return {
        'fck': fck,
        'Eci': eci,
        'alpha_i': alpha_i,
        'Ecs': ecs,
        'G': g,
        'fctm': fctm,
        'fctk_inf': 0.7 * fctm,
        'fctk_sup': 1.3 * fctm,
    }


def concreto(nome: str = 'C25', fck_mpa: float = None, caa: str = 'II', cobrimento_mm: float = None) -> Material:
    """Cria um Material de concreto armado (unidades internas kN/m2 e kN/m3)."""
    if fck_mpa is None:
        chave = nome.strip().upper().replace('CONCRETO', '').strip()
        if chave not in CONCRETOS:
            raise ValueError(f'Concreto "{nome}" nao cadastrado. Opcoes: {", ".join(CONCRETOS)}')
        fck_mpa = CONCRETOS[chave]
        nome_norm = chave
    else:
        nome_norm = nome.strip()
    p = propriedades_concreto_mpa(fck_mpa)
    caa_k = str(caa or 'II').upper()
    cob_mm = cobrimento_mm if cobrimento_mm is not None else COBRIMENTO_MIN_MM.get(caa_k, COBRIMENTO_MIN_MM['II'])['viga']
    return Material(
        nome=nome_norm,
        E=p['Ecs'] * 1e3,
        G=p['G'] * 1e3,
        gamma=25.0,
        fy=0.0,
        fu=0.0,
        tipo='concreto',
        fck=p['fck'] * 1e3,
        fctm=p['fctm'] * 1e3,
        caa=caa_k if caa_k in COBRIMENTO_MIN_MM else 'II',
        cobrimento=float(cob_mm) / 1000.0,
        aco_armadura='CA-50',
        aco_estribo='CA-50',
    )


def material(nome: str) -> Material:
    chave = nome.strip().upper()
    for k, (fy, fu) in ACOS.items():
        if k.upper() == chave:
            return Material(k, fy=fy * 1e3, fu=fu * 1e3, tipo='aco')
    chave_c = chave.replace('CONCRETO', '').strip()
    if chave_c in CONCRETOS:
        return concreto(chave_c)
    raise ValueError(f'Material "{nome}" nao cadastrado. Acos: {", ".join(ACOS)} | Concretos: {", ".join(CONCRETOS)}')


def listar_materiais() -> dict:
    """Catalogo completo de materiais para a API/interface."""
    concs = {}
    for k, fck in CONCRETOS.items():
        p = propriedades_concreto_mpa(fck)
        concs[k] = {'fck': fck, 'Ecs': round(p['Ecs'], 1), 'fctm': round(p['fctm'], 2), 'gamma': 25.0}
    return {
        'acos': {k: list(v) for k, v in ACOS.items()},
        'concretos': concs,
        'armaduras': ACOS_ARMADURA,
        'bitolas_mm': list(BITOLAS_MM),
        'cobrimento_min_mm': COBRIMENTO_MIN_MM,
    }
