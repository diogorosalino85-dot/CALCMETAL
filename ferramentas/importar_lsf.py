"""
Importa um projeto do mCalcLSF (.lsf) para o formato JSON do CalcMetal.

uso:  python ferramentas/importar_lsf.py "C:/.../projeto.lsf" [saida.json]

O que e importado:
  nos e apoios, barras (portico/trelica -> rotulas), rotacao (beta) e liberacoes de extremidade,
  perfis (nome), aco (CFG_aco),
  cargas distribuidas e concentradas por hipotese (kgf -> kN), combinacoes ELU definidas no mCalcLSF.
O que NAO e importado (revise no JSON):
  comprimentos de flambagem/travamentos (padrao K=1, L da barra),
  peso proprio automatico do mCalcLSF (o CalcMetal calcula o seu - caso "PP").
Rotacao: 1o valor apos o nome do perfil em LSF2Dimensionamento (graus). Liberacoes: campo 13 da Linha, mascara
  de bits (0-5 = Ux..Rz no inicio, 6-11 = no fim). Conferidas com os esforcos gravados pelo mCalcLSF em porticos 3D.
Codigos de direcao das cargas distribuidas (5 = X global, 6 = Y global, 7 e 8 = vertical global):
  5 conferido com esforcos gravados pelo mCalcLSF; 6 deduzido por simetria -> aviso para CONFERIR.
  8 CONFIRMADO (TELHADO.lsf, 2026-11-30): o mCalcLSF grava o peso proprio com codigo 8 e a mesma
    intensidade em barra horizontal, inclinada e vertical -> vertical global por comprimento real,
    igual a convencao do CalcMetal.
  7 a CONFERIR: em barra horizontal da o mesmo resultado; em barra inclinada (comprimento real x
    projecao) nao ha exemplo, entao o importador gera aviso so para 7 em barra inclinada (correcao 21).
Unidades: cargas e molas em kgf -> kN (molas kgf/m -> kN/m, kgf.m/rad -> kN.m/rad); trapezoidal q1/q2 -> q/qf.
"""
import sys, os, json, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
parse = None
_pairs = None        # carregado sob demanda de lsf_reader (Desktop/CALC) para manter testes isolados
from calcmetal import secoes as S
from calcmetal.materiais import ACOS

KGF = 9.80665e-3       # kgf -> kN


def classificar(nome):
    n = nome.upper()
    if n.startswith('AP'):
        return {'natureza': 'permanente', 'categoria': 'industrializados_adicoes',
                '_obs': 'acao permanente (gama 1,40 como no mCalcLSF) - CONFIRA'}
    if n.startswith('SC') and 'TELHADO' in n:
        return {'natureza': 'variavel', 'categoria': 'cobertura'}
    if n.startswith('SC'):
        return {'natureza': 'variavel', 'categoria': 'uso_residencial', '_obs': 'CONFIRA psi'}
    if re.match(r'^V\d', n):
        return {'natureza': 'variavel', 'categoria': 'vento', 'grupo': 'vento'}
    return {'natureza': 'variavel', 'categoria': 'uso_comercial', '_obs': 'classificacao padrao - CONFIRA'}


def _inclinada(nos, barra, tol=1e-6):
    """Barra nao horizontal (z diferente nas pontas): onde os codigos 7 e 8 podem divergir."""
    try:
        zi, zf = nos[barra['ni'] - 1]['z'], nos[barra['nf'] - 1]['z']
    except (IndexError, KeyError):
        return False
    return abs(zf - zi) > tol


def _lista(ids):
    return ', '.join(str(i) for i in ids)


def ler_combinacoes(vals, nestados):
    if len(vals) < 4:
        return []
    ncomb = vals[1]
    i = 4
    out = []
    for _ in range(ncomb):
        nome = vals[i]; i += 1
        fat = []
        for k in range(nestados):
            ativo, f = vals[i], vals[i + 1]
            i += 4
            fat.append(f if ativo else 0.0)
        i += 5
        out.append((nome, fat))
    return out


def _pairs_filhos(bloco, nome):
    f = bloco.get('filhos', [])
    return [(f[i], f[i + 1]['valores']) for i in range(0, len(f) - 1, 2) if f[i + 1].get('ent') == nome]


def importar(caminho):
    global parse, _pairs
    if parse is None:
        from lsf_reader import parse as _lsf_parse, _pairs as _lsf_pairs
        parse = _lsf_parse
        if _pairs is None:
            _pairs = _lsf_pairs
    elif _pairs is None:
        try:
            from lsf_reader import _pairs as _lsf_pairs
            _pairs = _lsf_pairs
        except (ImportError, OSError):
            _pairs = _pairs_filhos
    b = parse(caminho)
    avisos = []
    nos_ent = _pairs(b['LSF2Pontos'], 'Ponto')
    lin_ent = _pairs(b['LSF2Linhas'], 'Linha')
    dados = b['Dados']['valores']
    if 256 not in dados:
        avisos.append('Unidade de forca diferente de kgf? Conferir cargas.')
    estados = [v for v in b['LSF2Estados']['valores'] if isinstance(v, str)]
    pp_nome = next((v for v in b.get('LSF2PesoProprio', {'valores': []})['valores'] if isinstance(v, str)), 'Peso-Próprio')
    comb_vals = b['LSF2Combinacoes']['valores']
    nest = comb_vals[3] if len(comb_vals) > 3 else len(estados) + 1
    while len(estados) < nest:
        estados.append(pp_nome)
    lsfdata = dict(s.split('=', 1) for s in b['LSF2LSFDATA']['valores'] if isinstance(s, str) and '=' in s) \
        if 'LSF2LSFDATA' in b else {}
    aco = lsfdata.get('CFG_aco', 'ZAR-230')
    if aco.upper() not in (k.upper() for k in ACOS):
        avisos.append(f'Aco "{aco}" nao cadastrado; usando ZAR-230.'); aco = 'ZAR-230'
    # perfis por barra
    dim = b.get('LSF2Dimensionamento', {'valores': [0, 0, 0]})['valores']
    perfis, rotacoes, k = [], [], 3
    while k < len(dim) and isinstance(dim[k], str):
        perfis.append(dim[k])
        rot = dim[k + 1] if k + 1 < len(dim) else 0.0
        rotacoes.append(rot if isinstance(rot, (int, float)) else 0.0)
        k += 14
    # nos
    nos, nos_mola = [], []
    for idx, (ent, v) in enumerate(nos_ent):
        rest = v[5:17]
        ap = [bool(round(rest[2 * j])) for j in range(6)]
        molas = [0.0 if ap[j] else round(rest[2 * j + 1] * KGF, 9) for j in range(6)]
        d = {'id': idx + 1, 'x': round(v[1], 6), 'y': round(v[2], 6), 'z': round(v[3], 6)}
        if any(ap):
            d['apoio'] = [int(a) for a in ap]
        if any(molas):
            d['molas'] = molas
            nos_mola.append(idx + 1)
        nos.append(d)
    if nos_mola:                                          # Q-04: um aviso so, com a lista
        avisos.append(f'Molas convertidas kgf/m -> kN/m e kgf.m/rad -> kN.m/rad nos nos '
                      f'{_lista(nos_mola)} - CONFERIR')
    if perfis and len(perfis) != len(lin_ent):            # Q-02: associacao por posicao
        avisos.append(f'{len(perfis)} perfis para {len(lin_ent)} barras: a associacao perfil-barra '
                      'e por posicao e pode estar trocada - CONFERIR os perfis')
    # barras
    barras, secoes_ok = [], {}
    b_obliquas, b_lib, b_tipo = [], [], []
    for idx, (ent, v) in enumerate(lin_ent):
        perfil = perfis[idx] if idx < len(perfis) else None
        if perfil and perfil not in secoes_ok:
            try:
                S.por_nome(perfil); secoes_ok[perfil] = True
            except ValueError as e:
                secoes_ok[perfil] = False; avisos.append(f'Perfil "{perfil}" nao reconhecido: {e}')
        d = {'id': idx + 1, 'ni': v[1] + 1, 'nf': v[2] + 1, 'secao': perfil or 'DEFINIR', 'material': aco}
        if v[4] == 3:
            d['lib_i'] = d['lib_f'] = 'rotula'
            d['_tipo'] = 'trelica'
        elif len(v) > 13 and isinstance(v[13], int) and v[13]:
            lib = [(v[13] >> j) & 1 for j in range(12)]
            if any(lib[:6]):
                d['lib_i'] = lib[:6]
            if any(lib[6:]):
                d['lib_f'] = lib[6:]
            if v[13] >> 12 or any(lib[j] for j in (0, 1, 2, 3, 6, 7, 8, 9)):
                b_lib.append(idx + 1)                     # so My e Mz foram conferidos com o mCalcLSF
        if v[4] in (9, 10):
            b_tipo.append(idx + 1)
        beta = round(rotacoes[idx] % 360, 4) if idx < len(rotacoes) else 0.0
        if beta:
            d['beta'] = beta
            if beta % 90:
                b_obliquas.append(idx + 1)
        barras.append(d)
    if b_obliquas:
        avisos.append(f'Rotacao fora de multiplo de 90 graus nas barras {_lista(b_obliquas)}: sentido do giro '
                      'nao confirmado - CONFERIR')
    if b_lib:
        avisos.append(f'Liberacoes de forca ou torcao nas barras {_lista(b_lib)}: interpretacao nao confirmada - CONFERIR')
    if b_tipo:
        avisos.append(f'Barras {_lista(b_tipo)}: tipo especial do mCalcLSF (9 ou 10) importado como barra comum - CONFERIR')
    # cargas
    cargas_b, cargas_n, usados, b_incl, b_y = [], [], set(), [], []
    if 'Distribuida' in b:
        for ent, v in _pairs(b['Distribuida'], 'CDistribuida'):
            bar, est, q, cod = v[1], v[2], v[5], v[7]
            if est >= len(estados) or estados[est] == pp_nome:
                continue                                  # peso proprio do mCalcLSF
            eixo = {5: 0, 6: 1, 7: 2, 8: 2}.get(cod)       # X, Y, Z globais
            if eixo is None:
                avisos.append(f'Carga distribuida barra {bar+1}: codigo de direcao {cod} desconhecido - ignorada')
                continue
            c = {'caso': estados[est], 'barra': bar + 1, 'q': [0, 0, 0]}
            c['q'][eixo] = round(q * KGF, 6)
            q2 = v[6]
            if q2 and q2 != q:
                c['qf'] = [0, 0, 0]                       # trapezoidal: q1 no inicio, q2 no fim
                c['qf'][eixo] = round(q2 * KGF, 6)
            if cod == 6 and bar + 1 not in b_y:
                b_y.append(bar + 1)
            if cod == 7 and bar < len(barras) and _inclinada(nos, barras[bar]) and bar + 1 not in b_incl:
                b_incl.append(bar + 1)
            cargas_b.append(c)
            usados.add(estados[est])
    if b_incl:                                            # Q-04: um aviso so, com a lista
        avisos.append(f'Cargas distribuidas (codigo 7) em barras inclinadas {_lista(sorted(b_incl))}: '
                      'codigo 7 nao confirmado (comprimento real x projecao) - CONFERIR')
    if b_y:
        avisos.append(f'Cargas distribuidas (codigo 6) importadas na direcao Y global nas barras {_lista(sorted(b_y))} - CONFERIR')
    if 'Concentradas' in b:
        for ent, v in _pairs(b['Concentradas'], 'CConcentrada'):
            no, est = v[1], v[2]
            if est >= len(estados) or estados[est] == pp_nome:
                continue
            F = [v[4], v[5], v[6], v[8], v[9], v[10]]
            d = {'caso': estados[est], 'no': no + 1}
            for nome, val in zip(('Fx', 'Fy', 'Fz', 'Mx', 'My', 'Mz'), F):
                if val:
                    d[nome] = round(val * KGF, 6)
            cargas_n.append(d); usados.add(estados[est])
    acoes = {e: classificar(e) for e in estados if e in usados}
    # combinacoes do mCalcLSF
    combos = {}
    for nome, fat in ler_combinacoes(comb_vals, nest):
        f = {}
        for e, val in zip(estados, fat):
            e = 'PP' if e == pp_nome else e
            if val and (e in usados or e == 'PP'):
                f[e] = round(val, 4)
        if f:
            combos['mCalc ' + nome] = dict(f, _tipo='ELU')
    out = {'descricao': f'Importado de {os.path.basename(caminho)}',
           'avisos_importacao': avisos + ['Comprimentos de flambagem/travamentos NAO importados: revise "flambagem" das barras.'],
           'peso_proprio': 'PP', 'material_padrao': aco,
           'nos': nos, 'barras': barras, 'cargas_barras': cargas_b, 'cargas_nodais': cargas_n,
           'acoes': acoes}
    if combos:
        out['combinacoes'] = combos
        out['gerar_combinacoes'] = 'ELS'
    else:
        out['gerar_combinacoes'] = True
    return out, avisos


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(1)
    d, avisos = importar(sys.argv[1])
    saida = sys.argv[2] if len(sys.argv) > 2 else os.path.splitext(sys.argv[1])[0] + '_calcmetal.json'
    with open(saida, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    print(f'{len(d["nos"])} nos, {len(d["barras"])} barras, {len(d["cargas_barras"])} cargas distribuidas, '
          f'{len(d["cargas_nodais"])} concentradas, {len(d.get("combinacoes", {}))} combinacoes ELU importadas')
    for a in d['avisos_importacao']:
        print('AVISO:', a)
    print('Gravado:', saida)
