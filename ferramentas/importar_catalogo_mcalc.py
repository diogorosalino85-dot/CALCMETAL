"""
Gera calcmetal/dados/catalogo.json com perfis laminados/soldados a partir da instalacao
local do mCalcLSF (uso pessoal). Le:
  Perfis/Listas/Perfis.vis : dimensoes (W/HP, IPE, HE, CS, CVS, VS, U lam., L lam., WT)
  Perfis/Listas/Perfis.geo : propriedades de tabela dos W/HP (inclui raios de concordancia)

uso:  python ferramentas/importar_catalogo_mcalc.py ["C:/Program Files/Stabile/mCalcLSF"]
"""
import json, os, re, struct, sys

PASTA = sys.argv[1] if len(sys.argv) > 1 else r'C:\Program Files\Stabile\mCalcLSF'
SAIDA = os.path.join(os.path.dirname(__file__), '..', 'calcmetal', 'dados', 'catalogo.json')
GRUPOS = {'WHP': None, 'IPE': 'IPE', 'HELDP': None, 'CS': 'CS', 'CVS': 'CVS', 'VS': 'VS',
          'ULAM': 'U lam', 'LLM': 'L lam', 'TW': 'WT'}


def chave(nome):
    return re.sub(r'\s+', ' ', nome.upper().replace(',', '.').replace('X', ' X ')).strip()


def ler_vis():
    grupos, g = {}, None
    for l in open(os.path.join(PASTA, 'Perfis', 'Listas', 'Perfis.vis'), encoding='cp1252'):
        l = l.strip()
        m = re.match(r'^;([A-Za-z0-9_]+)\s*$', l)
        if m:
            g = m.group(1); grupos[g] = []
        elif g and l and not l.startswith(';'):
            grupos[g].append(l)
    return grupos


def ler_geo_whp():
    b = open(os.path.join(PASTA, 'Perfis', 'Listas', 'Perfis.geo'), 'rb').read()
    assert b[:16] == b'STABILE STPERFIS'
    n = struct.unpack_from('<i', b, 0x14)[0]
    for i in range(n):
        e = 0x30 + 16 * i
        nome = b[e:e + 8].split(b'\0')[0].decode('latin1')
        tam, off = struct.unpack_from('<ii', b, e + 8)
        if nome == 'WHP':
            dados = b[off + 12: off + 12 + tam]
            return [struct.unpack_from('<13d', dados, k) for k in range(0, tam, 104)]
    return []


def main():
    grupos = ler_vis()
    whp = {tuple(round(v, 2) for v in r[:4]): r for r in ler_geo_whp()}
    cat = {}
    for g, tipo_fixo in GRUPOS.items():
        for l in grupos.get(g, []):
            if ';' in l:
                nome_txt, dim_txt = l.split(';', 1)
            else:
                nome_txt, dim_txt = f'{g} {l.replace(" x ", " ")}', l.replace(' x ', ' ')
            dims = [float(v) for v in dim_txt.replace(',', '.').split()]
            partes = nome_txt.split()
            tipo = tipo_fixo or partes[0].replace('_EN', '')
            if tipo == 'L lam':
                nome = 'LLM ' + ' x '.join(f'{v:g}' for v in dims[:2]); dims = [dims[0], dims[1]]
            else:
                dims = dims[:4]
                nome = partes[0] + ' ' + ' x '.join(partes[1:3]) + (' ' + ' '.join(partes[3:]) if len(partes) > 3 else '')
            item = {'tipo': tipo, 'dims': dims, 'origem': 'mCalcLSF ' + g}
            r = whp.get(tuple(round(v, 2) for v in dims)) if g == 'WHP' else None
            if r:
                d, bf, tf, tw, Ix, Wx, rx, A, Iy, ry, Cw, J, massa = r
                item['props'] = {'A': A * 1e-4, 'Iy': Ix * 1e-8, 'Iz': Iy * 1e-8, 'Wy': Wx * 1e-6,
                                 'Wz': Iy * 1e-8 / (bf / 2000), 'J': J * 1e-8, 'Cw': Cw * 1e-12, 'massa': massa}
            cat.setdefault(chave(nome), item)
            if tipo == 'IPE':
                cat.setdefault(chave(f'IPE {partes[1]}'), item)
    os.makedirs(os.path.dirname(SAIDA), exist_ok=True)
    json.dump(cat, open(SAIDA, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    n_props = sum(1 for v in cat.values() if 'props' in v)
    print(f'{len(cat)} perfis gravados em {os.path.abspath(SAIDA)} ({n_props} com propriedades de tabela)')
    from collections import Counter
    print(dict(Counter(v['tipo'] for v in cat.values())))


if __name__ == '__main__':
    main()
