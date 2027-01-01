"""
CalcMetal - servidor MCP (Model Context Protocol) para o Claude modelar, calcular e dimensionar.

Transporte stdio (JSON-RPC 2.0, uma mensagem por linha), sem dependencias externas.
Registro no Claude Code: arquivo .mcp.json nesta pasta. No Claude Desktop: ver "COMO USAR.txt".

Modelo de trabalho:
  - Se a interface do CalcMetal estiver aberta (abrir_interface.bat), o Claude le e altera o MESMO modelo
    que esta na tela: cada alteracao aparece no desenho em ~1 s (e o usuario pode desfazer com Ctrl+Z).
  - Sem a interface, o modelo fica na memoria deste processo e e gravado em exemplos\\_claude_atual.json
    a cada alteracao; use salvar_modelo para dar um nome.
Unidades kN, m. Eixo Z para cima (gravidade = carga negativa em z).

Limitacao conhecida: a recarga automatica do motor (calcmetal.*, calcular, perfil) NAO inclui servidor.py.
Depois de mudar servidor.py (api_otimizar, lista_perfis...), reinicie o MCP (/mcp no Claude Code).
"""
from __future__ import annotations
import contextlib, copy, io, json, math, os, sys, traceback, urllib.request

RAIZ = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RAIZ)
PASTA = os.path.join(RAIZ, 'exemplos')
ARQ_URL = os.path.join(RAIZ, '.servidor_url')
ARQ_LOCAL = os.path.join(PASTA, '_claude_atual.json')
TOL = 1e-3                     # m - pontos mais proximos que isso sao o mesmo no

_OUT = sys.stdout              # canal do protocolo; prints do calculo vao para stderr
sys.stdout = sys.stderr

ESTADO = {'modelo': None, 'arq': None}

INSTRUCOES = """CalcMetal: analise estrutural 3D e dimensionamento de perfis de aco (NBR 14762 formados a frio,
NBR 8800 laminados/soldados), acoes NBR 8681 e vento NBR 6123. Responda em portugues do Brasil.

Convencoes: kN, m. Eixo Z para cima; gravidade = carga negativa em z. Porticos planos no plano XZ (y = 0).
Eixo local x da barra vai de ni para nf; eixo local z = altura do perfil; beta (graus) gira o perfil.
Pilar vertical com beta = 0: altura do perfil em X. N > 0 = tracao.
Apoios: "engaste", "articulado", "rolete_z", "livre" ou lista de 6 (ux, uy, uz, rx, ry, rz; 1 = impedido).
Rotulas: "inicio", "fim", "ambas", "nenhuma" (liberam My e Mz na ponta).
Perfis por nome: "Ue 200x75x20x2", "U 100x50x2", "L 50x50x3", "CA 250x85x25x3" (caixa de 2 Ue),
"2L 50x50x3", "2U 150x50x2", "TR 100x50x2" (tubo retangular), "W 200 X 26.6", "RED 10"... use buscar_perfis.
Acoes: cada caso de carga precisa de classificacao em definir_acoes, ex. {"CP": {"natureza": "permanente",
"categoria": "geral"}, "SC": {"natureza": "variavel", "categoria": "cobertura"}}. Peso proprio = caso "PP"
(automatico). As combinacoes ELU/ELS sao geradas automaticamente.
Travamentos/flambagem por barra em "flambagem": Ly, Lz, Lt, Lb (m), Cb, Ct_An, ligacao.
Funcao ELS da barra (NBR 8800:2024 Tab. B.1): viga, terca, travessa, viga_piso, viga_apoia_pilar, balanco, pilar, pilar_andar, pilar_fechamento, diagonal.

Fluxo tipico: estado -> (gerar_galpao | gerar_trelica | novo_modelo + adicionar_barras) -> definir_acoes ->
adicionar_cargas -> calcular -> resultado_barra / otimizar_perfis -> salvar_modelo.
Barras de trelica: rotula "ambas". Barra nova NAO e dividida automaticamente nos nos que ela cruza:
crie os trechos separadamente (ou use dividir_barra).
Confira sempre os avisos do calculo e diga ao usuario os numeros importantes (taxas, flechas, peso)."""


# ------------------------------------------------------------------ ligacao com a interface
def _url():
    try:
        return open(ARQ_URL, encoding='utf-8').read().strip().rstrip('/')
    except OSError:
        return None


def _http(caminho, corpo=None, timeout=1.5):
    u = _url()
    if not u:
        return None
    try:
        dados = None if corpo is None else json.dumps(corpo, ensure_ascii=False).encode('utf-8')
        req = urllib.request.Request(u + caminho, data=dados, headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode('utf-8'))
    except urllib.error.HTTPError as e:
        if e.code == 409:       # conflito de versao no /api/vivo: devolve o corpo para quem chamou
            try:
                return json.loads(e.read().decode('utf-8'))
            except Exception:
                return {'ok': False, 'conflito': True}
        return None
    except Exception:
        return None


class Conflito(Exception):
    """A interface publicou uma versao mais nova do modelo depois da leitura: reler e reaplicar."""


def _interface_ligada():
    return _http('/api/vivo?desde=999999999') is not None


def obter():
    """Modelo atual: o da interface (se aberta) ou o local."""
    v = _http('/api/vivo?desde=-1')
    if v and 'versao' in v:
        ESTADO['versao'] = v['versao']
    if v and v.get('modelo') is not None:
        ESTADO['modelo'], ESTADO['arq'] = v['modelo'], v.get('arq')
    if ESTADO['modelo'] is None and os.path.exists(ARQ_LOCAL):
        ESTADO['modelo'] = json.load(open(ARQ_LOCAL, encoding='utf-8-sig'))
    if ESTADO['modelo'] is None:
        ESTADO['modelo'] = _vazio()
    return ESTADO['modelo']


def _vazio(descricao='modelo do Claude'):
    return {'descricao': descricao, 'peso_proprio': 'PP', 'material_padrao': 'ZAR-250', 'nos': [], 'barras': [],
            'cargas_barras': [], 'cargas_nodais': [], 'acoes': {}, 'gerar_combinacoes': True, 'analise': {}}


_MANTER = object()


def publicar(m, arq=_MANTER, calcular=False, validar=True):
    """Valida (de_dict) e publica o modelo na interface + grava a copia local."""
    if validar:
        _, avisos = _validar(m)
        ESTADO['avisos_modelo'] = list(avisos or [])   # devolvidos no resultado da ferramenta (nao bloqueiam)
    ESTADO['modelo'] = m
    corpo = {'modelo': m, 'origem': 'claude', 'calcular': calcular}
    if arq is not _MANTER:             # None = modelo novo, sem arquivo (o Salvar da interface pede um nome)
        ESTADO['arq'] = arq
        corpo['arq'] = arq
    elif ESTADO.get('versao') is not None:
        corpo['versao_base'] = ESTADO['versao']   # alteracao sobre o modelo lido: controle otimista (409)
    r = _http('/api/vivo', corpo)
    if r is not None and r.get('conflito'):
        ESTADO['versao'] = None
        raise Conflito('a interface alterou o modelo depois da leitura')
    if r is not None and 'versao' in r:
        ESTADO['versao'] = r['versao']
    ok = r is not None
    try:
        os.makedirs(PASTA, exist_ok=True)
        with open(ARQ_LOCAL, 'w', encoding='utf-8') as f:
            json.dump(m, f, ensure_ascii=False, indent=1)
    except OSError:
        pass
    return ok


def _validar(m):
    from calcmetal.arquivo import de_dict
    try:
        mm = de_dict(copy.deepcopy(m))
    except KeyError as e:
        raise ValueError(f'modelo invalido: referencia inexistente {e}')
    erros = mm.validar() if hasattr(mm, 'validar') else []
    return mm, erros


# ------------------------------------------------------------------ utilidades do modelo
def _prox(lista):
    return max((int(x['id']) for x in lista), default=0) + 1


def _no_em(m, p, apoio=None):
    """Id do no em p (cria se nao existir)."""
    x, y, z = (float(v) for v in p)
    for n in m['nos']:
        if abs(n['x'] - x) < TOL and abs(n['y'] - y) < TOL and abs(n['z'] - z) < TOL:
            if apoio is not None:
                n['apoio'] = apoio
            return n['id']
    n = {'id': _prox(m['nos']), 'x': x, 'y': y, 'z': z}
    if apoio is not None:
        n['apoio'] = apoio
    m['nos'].append(n)
    return n['id']


def _ref_no(m, v):
    if isinstance(v, (list, tuple)):
        return _no_em(m, v)
    ids = {n['id'] for n in m['nos']}
    if int(v) not in ids:
        raise ValueError(f'no {v} nao existe')
    return int(v)


ROT = {'inicio': ('rotula', 'nenhuma'), 'fim': ('nenhuma', 'rotula'), 'ambas': ('rotula', 'rotula'),
       'nenhuma': ('nenhuma', 'nenhuma')}


def _aplicar_rotula(b, r):
    if r is None:
        return
    if r not in ROT:
        raise ValueError('rotula deve ser inicio, fim, ambas ou nenhuma')
    i, f = ROT[r]
    for k, v in (('lib_i', i), ('lib_f', f)):
        if v == 'nenhuma':
            b.pop(k, None)
        else:
            b[k] = v


def _comp(m, b):
    n = {x['id']: x for x in m['nos']}
    a, c = n[b['ni']], n[b['nf']]
    return math.dist((a['x'], a['y'], a['z']), (c['x'], c['y'], c['z']))


def _resumo(m):
    from calcmetal import secoes as S
    perfis = {}
    for b in m['barras']:
        perfis.setdefault(b['secao'], []).append(b['id'])
    casos = sorted({c['caso'] for c in m.get('cargas_barras', []) + m.get('cargas_nodais', [])})
    xs = [n['x'] for n in m['nos']] or [0]; ys = [n['y'] for n in m['nos']] or [0]; zs = [n['z'] for n in m['nos']] or [0]
    return {'arquivo': ESTADO['arq'], 'descricao': m.get('descricao'), 'n_nos': len(m['nos']),
            'n_barras': len(m['barras']), 'dimensoes_m': {'x': [min(xs), max(xs)], 'y': [min(ys), max(ys)],
                                                          'z': [min(zs), max(zs)]},
            'apoios': {n['id']: n['apoio'] for n in m['nos'] if n.get('apoio') not in (None, 'livre')},
            'perfis': {k: _compactar(v) for k, v in perfis.items()},
            'casos_de_carga': casos, 'acoes': m.get('acoes', {}),
            'vento': bool(m.get('vento')), 'paineis': len(m.get('paineis') or []),
            'material_padrao': m.get('material_padrao')}


def _compactar(ids):
    ids = sorted(ids)
    out, i = [], 0
    while i < len(ids):
        j = i
        while j + 1 < len(ids) and ids[j + 1] == ids[j] + 1:
            j += 1
        out.append(str(ids[i]) if i == j else f'{ids[i]}-{ids[j]}')
        i = j + 1
    return ', '.join(out)


# ------------------------------------------------------------------ ferramentas
def t_estado(a):
    m = obter()
    return {'interface_aberta': _interface_ligada(), **_resumo(m)}


def t_ler_modelo(a):
    m = obter()
    if a.get('completo'):
        return m
    bs = set(a.get('barras') or [])
    ns = set(a.get('nos') or [])
    out = {}
    if bs or not ns:
        out['barras'] = [b for b in m['barras'] if not bs or b['id'] in bs]
    if ns or not bs:
        out['nos'] = [n for n in m['nos'] if not ns or n['id'] in ns]
    if not bs and not ns:
        out['cargas_barras'] = m.get('cargas_barras', [])
        out['cargas_nodais'] = m.get('cargas_nodais', [])
        for k in ('cargas_pontuais', 'cargas_moveis', 'paineis'):
            if m.get(k):
                out[k] = m[k]
        out['acoes'] = m.get('acoes', {})
    return out


def t_novo_modelo(a):
    m = _vazio(a.get('descricao', 'modelo do Claude'))
    if a.get('material_padrao'):
        m['material_padrao'] = a['material_padrao']
    publicar(m, arq=None, validar=False)
    return {'ok': True, 'mensagem': 'modelo vazio criado'}


def t_definir_modelo(a):
    m = a['modelo']
    for k in ('nos', 'barras'):
        m.setdefault(k, [])
    publicar(m, arq=a.get('arquivo'))
    return {'ok': True, **_resumo(m)}


def t_atualizar_campos(a):
    m = copy.deepcopy(obter())
    campos = a.get('campos') or {}
    rem = list(a.get('remover') or [])
    for k in list(campos) + rem:
        if k in ('nos', 'barras'):
            raise ValueError('use as ferramentas de nos/barras (ou definir_modelo) para nos e barras')
    for k, v in campos.items():
        if v is not None:          # null NAO apaga (clientes MCP mandam null em campo vazio): use remover
            m[k] = v
    for k in rem:
        m.pop(k, None)
    publicar(m)
    return {'ok': True, 'campos': [k for k, v in campos.items() if v is not None], 'removidos': rem}


def t_gerar_galpao(a):
    from calcmetal import geradores
    m = geradores.galpao(a.get('parametros', {}))
    publicar(m, arq=None)
    return {'ok': True, **_resumo(m)}


def t_gerar_trelica(a):
    from calcmetal import geradores
    m = geradores.trelica(a.get('parametros', {}))
    publicar(m, arq=None)
    return {'ok': True, **_resumo(m)}


def t_listar_modelos(a):
    out = []
    for raiz, _, fs in os.walk(PASTA):
        for f in fs:
            if f.lower().endswith('.json') and not f.startswith('_'):
                out.append(os.path.relpath(os.path.join(raiz, f), PASTA).replace('\\', '/'))
    return sorted(out)


def _dentro(arq):
    if not arq.lower().endswith('.json'):
        arq += '.json'
    c = os.path.realpath(os.path.join(PASTA, arq))
    if not c.startswith(os.path.realpath(PASTA) + os.sep):
        raise ValueError('o arquivo deve ficar dentro da pasta exemplos')
    return c, os.path.relpath(c, PASTA).replace('\\', '/')


def t_abrir_modelo(a):
    c, rel = _dentro(a['arquivo'])
    m = json.load(open(c, encoding='utf-8-sig'))
    for k in ('nos', 'barras', 'cargas_barras', 'cargas_nodais'):
        m.setdefault(k, [])
    publicar(m, arq=rel, validar=False)
    return {'ok': True, **_resumo(m)}


def t_salvar_modelo(a):
    m = obter()
    c, rel = _dentro(a.get('arquivo') or ESTADO['arq'] or 'modelo_claude')
    if os.path.exists(c) and not a.get('sobrescrever') and rel != ESTADO['arq']:
        raise ValueError(f'{rel} ja existe - passe sobrescrever=true para substituir')
    os.makedirs(os.path.dirname(c), exist_ok=True)
    with open(c, 'w', encoding='utf-8') as f:
        json.dump(m, f, ensure_ascii=False, indent=1)
    publicar(m, arq=rel, validar=False)
    return {'ok': True, 'arquivo': 'exemplos/' + rel}


def t_adicionar_nos(a):
    m = copy.deepcopy(obter())
    ids = [_no_em(m, (n['x'], n.get('y', 0.0), n['z']), n.get('apoio')) for n in a['nos']]
    publicar(m)
    return {'ok': True, 'ids': ids}


def t_adicionar_barras(a):
    m = copy.deepcopy(obter())
    padrao = a.get('padrao', {})
    ids = []
    for d in a['barras']:
        d = {**padrao, **d}
        ni, nf = _ref_no(m, d['de']), _ref_no(m, d['para'])
        if ni == nf:
            raise ValueError(f'barra com as duas pontas no mesmo no ({d})')
        if 'secao' not in d:
            raise ValueError('informe secao (perfil) de cada barra ou em padrao')
        b = {'id': _prox(m['barras']), 'ni': ni, 'nf': nf, 'secao': d['secao']}
        for k in ('material', 'beta', 'funcao', 'limite_flecha', 'camada', 'flambagem'):
            if d.get(k) is not None:
                b[k] = d[k]
        _aplicar_rotula(b, d.get('rotula'))
        m['barras'].append(b)
        ids.append(b['id'])
    publicar(m)
    return {'ok': True, 'ids': ids, 'n_nos': len(m['nos'])}


def t_editar_nos(a):
    m = copy.deepcopy(obter())
    alvo = set(a['ids'])
    achou = 0
    for n in m['nos']:
        if n['id'] in alvo:
            achou += 1
            for k in ('x', 'y', 'z', 'apoio', 'molas'):
                if k in a and a[k] is not None:
                    n[k] = a[k]
            if a.get('travado') is not None:
                if a['travado']:
                    n['travado'] = True
                else:
                    n.pop('travado', None)
    if not achou:
        raise ValueError('nenhum no encontrado')
    publicar(m)
    return {'ok': True, 'alterados': achou}


REMOVIVEIS = {'beta', 'funcao', 'limite_flecha', 'camada', 'so_tracao', 'flambagem', 'lib_i', 'lib_f'}


def t_editar_barras(a):
    m = copy.deepcopy(obter())
    alvo = set(a['ids'])
    rem = list(a.get('remover') or [])
    ruins = [c for c in rem if not (c in REMOVIVEIS or
                                    (c.startswith('flambagem.') and len(c) > len('flambagem.')))]
    if ruins:
        raise ValueError(f'remover: campo(s) {ruins} nao removivel(is); use {sorted(REMOVIVEIS)} '
                         'ou "flambagem.<chave>" (secao e material sao obrigatorios)')
    achou = 0
    for b in m['barras']:
        if b['id'] not in alvo:
            continue
        achou += 1
        for k in ('secao', 'material', 'beta', 'funcao', 'limite_flecha', 'camada'):
            if k in a and a[k] is not None:
                b[k] = a[k]
        if a.get('so_tracao') is not None:
            if a['so_tracao']:
                b['so_tracao'] = True
            else:
                b.pop('so_tracao', None)
        if a.get('flambagem') is not None:
            fl = dict(b.get('flambagem', {}))
            for k, v in a['flambagem'].items():
                if v is not None:      # null NAO apaga: use remover ["flambagem.<chave>"]
                    fl[k] = v
            b['flambagem'] = fl
        _aplicar_rotula(b, a.get('rotula'))
        # remover: apaga campos explicitamente (null em campo opcional NAO apaga: clientes MCP mandam null vazio)
        for campo in rem:
            if campo.startswith('flambagem.'):
                fl = b.get('flambagem')
                if fl:
                    fl.pop(campo.split('.', 1)[1], None)
            else:
                b.pop(campo, None)
    if not achou:
        raise ValueError('nenhuma barra encontrada')
    publicar(m)
    return {'ok': True, 'alteradas': achou}


def t_dividir_barra(a):
    """Divide a barra em n partes iguais (ou nos pontos x relativos)."""
    m = copy.deepcopy(obter())
    b = next((x for x in m['barras'] if x['id'] == a['id']), None)
    if b is None:
        raise ValueError('barra nao existe')
    nos = {n['id']: n for n in m['nos']}
    p0, p1 = nos[b['ni']], nos[b['nf']]
    Lb = math.dist([p0[k] for k in 'xyz'], [p1[k] for k in 'xyz'])
    if a.get('posicoes'):
        try:
            fr = sorted(float(f) for f in a['posicoes'])
        except (TypeError, ValueError):
            raise ValueError('posicoes: use numeros entre 0 e 1 (fracao do comprimento)')
        fora = [f for f in fr if not 0 < f < 1]
        if fora:
            raise ValueError(f'posicoes {fora} fora do intervalo 0 < f < 1 (fracao do comprimento, nao metros)')
        fs_chk = [0.0] + fr + [1.0]
        if any((f1 - f0) * Lb < 1e-3 for f0, f1 in zip(fs_chk[:-1], fs_chk[1:])):
            raise ValueError('posicoes repetidas ou trecho menor que 1 mm')
    else:
        n = a.get('partes', 2)
        if isinstance(n, bool) or not isinstance(n, (int, float)) or n != int(n) or int(n) < 2:
            raise ValueError(f'partes = {n!r}: use inteiro >= 2')
        n = int(n)
        if Lb / n < 1e-3:
            raise ValueError('partes demais: trecho menor que 1 mm')
        fr = [i / n for i in range(1, n)]
    pts =[b['ni']] + [_no_em(m, [p0[k] + f * (p1[k] - p0[k]) for k in 'xyz']) for f in sorted(fr)] + [b['nf']]
    lib_i, lib_f = b.pop('lib_i', None), b.pop('lib_f', None)
    m['barras'].remove(b)
    novos = []
    for k, (i, j) in enumerate(zip(pts[:-1], pts[1:])):
        nb = {**copy.deepcopy(b), 'id': b['id'] if k == 0 else _prox(m['barras']), 'ni': i, 'nf': j}
        if k == 0 and lib_i:
            nb['lib_i'] = lib_i
        if k == len(pts) - 2 and lib_f:
            nb['lib_f'] = lib_f
        m['barras'].append(nb)
        novos.append(nb['id'])
    # cargas distribuidas da barra original passam para os trechos (trapezoidal: interpolada por trecho)
    fs = [0.0] + sorted(fr) + [1.0]
    Lb = math.dist([p0[k] for k in 'xyz'], [p1[k] for k in 'xyz'])
    for c in list(m.get('cargas_pontuais', [])):      # forca concentrada vai para o trecho que a contem
        if c['barra'] == b['id']:
            x = float(c.get('a', 0))
            for bid, f0, f1 in zip(novos, fs[:-1], fs[1:]):
                if x <= f1 * Lb + 1e-9:
                    c['barra'], c['a'] = bid, x - f0 * Lb
                    break
    for c in list(m.get('cargas_moveis', [])):
        if b['id'] in c.get('barras', []):
            i = c['barras'].index(b['id'])
            c['barras'][i:i + 1] = novos
    for c in list(m.get('cargas_barras', [])):
        alvo = c['barra'] if isinstance(c['barra'], list) else [c['barra']]
        if b['id'] not in alvo:
            continue
        if c.get('a') is not None or c.get('b') is not None:     # trecho a..b: recorta em cada parte
            resto = [x for x in alvo if x != b['id']]
            if resto:
                c['barra'] = resto
            else:
                m['cargas_barras'].remove(c)
            a0, b0 = float(c.get('a') or 0), float(c['b']) if c.get('b') is not None else Lb
            for bid, f0, f1 in zip(novos, fs[:-1], fs[1:]):
                x0, x1 = max(a0, f0 * Lb), min(b0, f1 * Lb)
                if x1 - x0 > 1e-9:
                    nc = {**{k: v for k, v in c.items() if k not in ('barra', 'a', 'b')},
                          'barra': bid, 'a': x0 - f0 * Lb, 'b': x1 - f0 * Lb}
                    if c.get('qf') is not None:                  # trapezio: interpola nas pontas do recorte
                        t = lambda x: (x - a0) / (b0 - a0) if b0 > a0 else 0.0
                        nc['q'] = [u + (w - u) * t(x0) for u, w in zip(c['q'], c['qf'])]
                        nc['qf'] = [u + (w - u) * t(x1) for u, w in zip(c['q'], c['qf'])]
                    m['cargas_barras'].append(nc)
            continue
        if c.get('qf') is None:
            c['barra'] = alvo + novos[1:]
            continue
        resto = [x for x in alvo if x != b['id']]
        if resto:
            c['barra'] = resto
        else:
            m['cargas_barras'].remove(c)
        qi, qf = c['q'], c['qf']
        for bid, f0, f1 in zip(novos, fs[:-1], fs[1:]):
            m['cargas_barras'].append({**{k: v for k, v in c.items() if k not in ('barra', 'q', 'qf')}, 'barra': bid,
                                       'q': [a + (z - a) * f0 for a, z in zip(qi, qf)],
                                       'qf': [a + (z - a) * f1 for a, z in zip(qi, qf)]})
    publicar(m)
    return {'ok': True, 'barras': novos, 'nos_intermediarios': pts[1:-1]}


def t_remover(a):
    m = copy.deepcopy(obter())
    nos, barras = set(a.get('nos') or []), set(a.get('barras') or [])
    barras |= {b['id'] for b in m['barras'] if b['ni'] in nos or b['nf'] in nos}
    m['barras'] = [b for b in m['barras'] if b['id'] not in barras]
    cargas = []
    for c in m.get('cargas_barras', []):           # tira as barras removidas das cargas (e as cargas que ficam vazias)
        if isinstance(c['barra'], list):
            resto = [x for x in c['barra'] if x not in barras]
            if resto:
                cargas.append({**c, 'barra': resto})
        elif c['barra'] not in barras:
            cargas.append(c)
    m['cargas_barras'] = cargas
    if m.get('cargas_pontuais'):
        m['cargas_pontuais'] = [c for c in m['cargas_pontuais'] if c['barra'] not in barras]
    if m.get('cargas_moveis'):
        m['cargas_moveis'] = [c for c in m['cargas_moveis'] if not set(c.get('barras', [])) & barras]
    usados = {b['ni'] for b in m['barras']} | {b['nf'] for b in m['barras']}
    if a.get('nos_soltos', True):
        nos |= {n['id'] for n in m['nos'] if n['id'] not in usados and not n.get('apoio')}
    m['nos'] = [n for n in m['nos'] if n['id'] not in nos]
    m['cargas_nodais'] = [c for c in m.get('cargas_nodais', []) if c['no'] not in nos]
    publicar(m)
    return {'ok': True, 'barras_removidas': sorted(barras), 'nos_removidos': sorted(nos)}


def t_definir_acoes(a):
    m = copy.deepcopy(obter())
    m.setdefault('acoes', {}).update(a['acoes'])
    publicar(m)
    return {'ok': True, 'acoes': m['acoes']}


def t_adicionar_cargas(a):
    m = copy.deepcopy(obter())
    n_n = n_b = n_p = n_m = 0
    for c in a['cargas']:
        if c.get('tipo') == 'movel' or 'rodas' in c:
            d = {'nome': c.get('nome') or c.get('caso') or f'MOV{len(m.get("cargas_moveis", [])) + 1}',
                 'barras': [int(v) for v in c['barras']],
                 'cargas': [{'F': [float(v) for v in r['F']], 'd': float(r.get('d', 0))} for r in c['rodas']]}
            for k in ('passo', 'dois_sentidos', 'sistema', 'acao'):
                if c.get(k) is not None:
                    d[k] = c[k]
            m.setdefault('cargas_moveis', []).append(d); n_m += 1
            continue
        if c.get('tipo') == 'pontual' or ('F' in c and 'barra' in c):
            d = {'caso': c['caso'], 'barra': int(c['barra']), 'a': float(c.get('a', 0)), 'F': [float(v) for v in c['F']]}
            if c.get('sistema'):
                d['sistema'] = c['sistema']
            m.setdefault('cargas_pontuais', []).append(d); n_p += 1
            continue
        if c.get('tipo') == 'nodal' or 'no' in c:
            d = {'caso': c['caso'], 'no': _ref_no(m, c['no'])}
            for k in ('Fx', 'Fy', 'Fz', 'Mx', 'My', 'Mz'):
                if c.get(k):
                    d[k] = float(c[k])
            m['cargas_nodais'].append(d); n_n += 1
        else:
            d = {'caso': c['caso'], 'barra': c['barras'] if isinstance(c.get('barras'), list) else c.get('barra', c.get('barras')),
                 'q': [float(v) for v in c['q']]}
            if c.get('qf') is not None:
                d['qf'] = [float(v) for v in c['qf']]
            if c.get('sistema'):
                d['sistema'] = c['sistema']
            for k in ('a', 'b'):
                if c.get(k) is not None:
                    d[k] = float(c[k])
            m['cargas_barras'].append(d); n_b += 1
    publicar(m)
    faltam = sorted({c['caso'] for c in a['cargas'] if c.get('caso') and not ('rodas' in c or c.get('tipo') == 'movel')}
                    - set(m.get('acoes', {})) - {m.get('peso_proprio')})
    out = {'ok': True, 'nodais': n_n, 'em_barras': n_b, 'concentradas': n_p, 'moveis': n_m}
    if faltam:
        out['aviso'] = f'casos sem classificacao (use definir_acoes): {", ".join(faltam)}'
    return out


def t_remover_cargas(a):
    m = copy.deepcopy(obter())
    caso = a.get('caso')
    cont = lambda: (len(m['cargas_barras']) + len(m['cargas_nodais']) + len(m.get('cargas_pontuais', []))
                    + len(m.get('cargas_moveis', [])))
    antes = cont()
    m['cargas_barras'] = [c for c in m['cargas_barras'] if caso and c['caso'] != caso]
    m['cargas_nodais'] = [c for c in m['cargas_nodais'] if caso and c['caso'] != caso]
    m['cargas_pontuais'] = [c for c in m.get('cargas_pontuais', []) if caso and c['caso'] != caso]
    m['cargas_moveis'] = [c for c in m.get('cargas_moveis', []) if caso and c.get('nome') != caso]
    publicar(m)
    return {'ok': True, 'removidas': antes - cont()}


def t_ligacao(a):
    from calcmetal import ligacoes
    return ligacoes.calcular(a['tipo'], a.get('params') or {})


def t_lista_material(a):
    from calcmetal.arquivo import de_dict
    from calcmetal import lista_material as LM
    r = LM.lista(de_dict(obter()), float(a.get('comprimento_barra') or 6.0), float(a.get('corte_mm') or 3.0),
                 float(a.get('perda_pct') or 0.0))
    return {'ok': True, 'texto': '\n'.join(LM.texto(r)), 'total_kg': r['total_kg'], 'total_compra_kg': r['total_compra_kg']}


def _executar(m):
    import calcular
    from calcmetal.arquivo import de_dict
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        r = calcular.executar(de_dict(copy.deepcopy(m)), (m.get('descricao') or 'modelo')[:60])
    return r


def _chave_pior(x):
    """Ordem das piores barras: barra com erro no topo; taxa 0 (barra de forca nula) NAO vira 99."""
    if x.get('erro'):
        return -99.0
    return -max(x.get('taxa_ELU') or 0.0, x.get('taxa_ELS') or 0.0)


def t_calcular(a):
    m = obter()
    r = _executar(m)
    if r.get('erro'):
        return {'ok': False, 'erro': r['erro'], 'trecho_relatorio': (r.get('texto') or '')[-3000:]}
    _http('/api/vivo', {'modelo': None, 'origem': 'claude', 'calcular': True})   # a interface recalcula e mostra
    an = r['an']
    linhas = []
    for bid, d in r['dim'].items():
        if d.get('erro'):
            linhas.append({'barra': bid, 'perfil': d['perfil'], 'erro': d['erro']}); continue
        e = d['els']
        linhas.append({'barra': bid, 'perfil': d['perfil'], 'taxa_ELU': round(float(d['razao']), 3),
                       'verificacao': d['verif'], 'comb': d['comb'],
                       'taxa_ELS': round(float(e['razao']), 3) if e else None,
                       'flecha_mm': round(float(e['desloc']) * 1000, 1) if e else None,
                       'limite_mm': round(float(e['limite']) * 1000, 1) if e else None})
    linhas.sort(key=_chave_pior)
    n = int(a.get('max_barras', 15))
    info2 = an.info2 or {}
    return {'ok': True, 'barras_ok': r['n_ok'], 'barras_que_falham': r['n_falha'],
            'peso_total_kg': round(float(r['peso_total']), 1),
            'segunda_ordem': {'B2max': round(float(info2['B2max']), 3), 'classe': info2.get('classe')} if info2 else None,
            'avisos': an.avisos[:15], 'combinacoes_ELU': len(r['elu']),
            'piores_barras': linhas[:n], 'total_barras': len(linhas)}


def t_resultado_barra(a):
    m = obter()
    r = _executar(m)
    if r.get('erro'):
        return {'ok': False, 'erro': r['erro']}
    bid = int(a['id'])
    d = r['dim'].get(bid)
    if d is None:
        raise ValueError('barra nao existe')
    if d.get('erro'):
        return {'barra': bid, 'erro': d['erro']}
    R = d['R']
    an = r['an']
    ext = {}
    for c in r['elu']:
        e = an.resultado(c).esforcos(bid, 21)
        for k in ('N', 'Vy', 'Vz', 'T', 'My', 'Mz'):
            lo, hi = float(min(e[k])), float(max(e[k]))
            a0, a1 = ext.get(k, (lo, hi))
            ext[k] = (min(a0, lo), max(a1, hi))
    f = lambda v: None if v is None else round(float(v), 3)
    return {'barra': bid, 'perfil': d['perfil'], 'norma': d['norma'], 'L_m': f(d['L']), 'funcao': d.get('funcao'),
            'comprimentos_flambagem': {k: f(v) for k, v in d['comp'].items() if isinstance(v, (int, float))},
            'taxa': f(d['razao']), 'verificacao_critica': d['verif'], 'comb': d['comb'], 'x_m': f(d['x']),
            'por_verificacao': {k: {'taxa': f(v[0]), 'comb': v[1], 'x': f(v[2]), 'Cb': f(v[3])} for k, v in d['por_verif'].items()},
            'resistencias_kN_kNm': {'NcRd': f(R['comp']['NcRd']), 'modo_compressao': R['comp']['modo'],
                                    'NtRd': f(R['NtRd']), 'MyRd': {str(k): f(v['MRd']) for k, v in d['MyRd'].items()},
                                    'MzRd': f(R['MzRd']['MRd']), 'VzRd': f(R['VzRd']), 'VyRd': f(R['VyRd'])},
            'envoltoria_ELU': {k: [round(v[0], 3), round(v[1], 3)] for k, v in ext.items()},
            'ELS': ({k: (f(v) if isinstance(v, (int, float)) else v) for k, v in d['els'].items()} if d['els'] else None)}


def t_otimizar_perfis(a):
    import servidor as SV
    m = obter()
    r = SV.api_otimizar(m, a.get('por_barra'), a.get('barras'), a.get('limite', 1.0))
    publicar(r['modelo'], calcular=True, validar=False)
    return {'ok': True, 'peso_antes_kg': round(r['peso_antes'], 1), 'peso_depois_kg': round(r['peso_depois'], 1),
            'rodadas': r['iteracoes'], 'convergiu': r['convergiu'],
            'trocas': [{'de': t['de'], 'para': t['para'], 'barras': _compactar(t['barras']), 'taxa': round(float(t['razao']), 3)}
                       for t in r['trocas'] if t['de'] != t['para']],
            'sem_solucao': r['sem_solucao']}


def t_buscar_perfis(a):
    import servidor as SV
    termos = [t.lower() for t in str(a.get('texto', '')).replace('x', ' x ').split() if t != 'x']
    out = [n for n in SV.lista_perfis() if all(t in n.lower() for t in termos)]
    lim = int(a.get('limite', 40))
    return {'total': len(out), 'perfis': out[:lim],
            'obs': 'outros perfis formados a frio podem ser criados pelo nome (ex.: "Ue 180x70x20x2.25")'}


def t_propriedades_perfil(a):
    from calcmetal import secoes as S
    s = S.por_nome(a['nome'])
    return {'nome': s.nome, 'tipo': s.tipo, 'A_cm2': round(s.A * 1e4, 3), 'Iy_cm4': round(s.Iy * 1e8, 2),
            'Iz_cm4': round(s.Iz * 1e8, 2), 'Wy_cm3': round(s.Wy * 1e6, 2), 'Wz_cm3': round(s.Wz * 1e6, 2),
            'ry_cm': round(s.ry * 100, 3), 'rz_cm': round(s.rz * 100, 3), 'J_cm4': round(s.J * 1e8, 4),
            'Cw_cm6': round(s.Cw * 1e12, 1), 'kg_m': round(s.peso * 1000 / 9.80665, 2), 'fonte': s.fonte}


S_ID = {'type': 'array', 'items': {'type': 'integer'}}
PONTO = {'description': 'id de no existente ou ponto [x, y, z] em m (cria o no se nao existir)',
         'anyOf': [{'type': 'integer'}, {'type': 'array', 'items': {'type': 'number'}, 'minItems': 3, 'maxItems': 3}]}
APOIO = {'description': 'engaste | articulado | rolete_z | livre | lista de 6 (0/1: ux uy uz rx ry rz)',
         'anyOf': [{'type': 'string'}, {'type': 'array', 'items': {'type': 'integer'}}]}
FLAMB = {'type': 'object', 'description': 'Ly, Lz, Lt, Lb (m), Ky, Kz, Kt, Cb, Ct_An, An0_Ag, a, '
                                          'ligacao {tipo, Lc, An_Ag, todos, x}; null e ignorado (para apagar use '
                                          'remover ["flambagem.<chave>"] em editar_barras)'}

FERRAMENTAS = [
    ('estado', 'Resumo do modelo atual (nos, barras, perfis, apoios, casos, acoes) e se a interface esta aberta. '
               'Use antes de alterar.', {}, [], t_estado),
    ('ler_modelo', 'Le o modelo: completo=true devolve o JSON inteiro; ou filtre por ids de barras/nos.',
     {'completo': {'type': 'boolean'}, 'barras': S_ID, 'nos': S_ID}, [], t_ler_modelo),
    ('novo_modelo', 'Comeca um modelo vazio (substitui o atual na tela; o usuario pode desfazer com Ctrl+Z).',
     {'descricao': {'type': 'string'}, 'material_padrao': {'type': 'string', 'description': 'ex.: ZAR-250, ZAR-345, ASTM A36'}},
     [], t_novo_modelo),
    ('gerar_galpao', 'Gera um portico de galpao em duas aguas (plano XZ) com cargas, acoes e opcionalmente vento.',
     {'parametros': {'type': 'object', 'description':
                     'vao, pe_direito, altura_cumeeira, espacamento, comprimento (m); base engaste|articulado; '
                     'perfil_pilar, perfil_viga, aco; telha e sobrecarga (kN/m2); divisoes_viga; trav_pilar, trav_viga (m); '
                     'sc_area projecao|inclinada (area da sobrecarga; padrao projecao horizontal); '
                     'vento {V0, categoria, S1, grupo_S3, cpi, zona} ou null'}}, ['parametros'], t_gerar_galpao),
    ('gerar_trelica', 'Gera uma trelica plana biapoiada (plano XZ).',
     {'parametros': {'type': 'object', 'description':
                     'tipo Pratt|Howe|Warren; forma "Banzos paralelos"|"Uma agua"|"Duas aguas"; vao, altura '
                     '(lado baixo), altura_alta (lado alto/cumeeira), lado_alto direita|esquerda, paineis (par); '
                     'perfis banzo_sup, banzo_inf, diagonal, montante; aco; carga_perm e sobrecarga (kN/m no banzo '
                     'sup.), sc_area projecao|inclinada (padrao projecao horizontal), succao_vento (kN/m, normal ao banzo '
                     'superior, para fora); lig_banzos, lig_alma (m, espacamento das ligacoes '
                     'de perfis compostos); trav_banzo_inf (lista de nos 0..paineis do banzo inferior travados fora '
                     'do plano; padrao = so apoios, Lz=Lt=Lb = distancia entre nos travados)'}}, ['parametros'], t_gerar_trelica),
    ('adicionar_nos', 'Adiciona nos (pontos coincidentes reaproveitam o no existente).',
     {'nos': {'type': 'array', 'items': {'type': 'object', 'properties': {
         'x': {'type': 'number'}, 'y': {'type': 'number'}, 'z': {'type': 'number'}, 'apoio': APOIO}, 'required': ['x', 'z']}}},
     ['nos'], t_adicionar_nos),
    ('adicionar_barras', 'Adiciona barras entre nos (ids) ou pontos [x,y,z]. Campos comuns podem ir em "padrao".',
     {'barras': {'type': 'array', 'items': {'type': 'object', 'properties': {
         'de': PONTO, 'para': PONTO, 'secao': {'type': 'string'}, 'beta': {'type': 'number'},
         'rotula': {'type': 'string', 'enum': ['inicio', 'fim', 'ambas', 'nenhuma']},
         'funcao': {'type': 'string'}, 'limite_flecha': {'type': 'number'}, 'material': {'type': 'string'},
         'camada': {'type': 'string'}, 'flambagem': FLAMB}, 'required': ['de', 'para']}},
      'padrao': {'type': 'object', 'description': 'campos aplicados a todas as barras (ex.: secao, rotula)'}},
     ['barras'], t_adicionar_barras),
    ('editar_nos', 'Altera coordenadas, apoio, molas ou travamento lateral de nos. travado=true: o no e ponto de '
     'travamento lateral (terca, mao-francesa, escora); Lz/Lt/Lb das barras continuas que passam por nos nao '
     'travados passam a ser medidos entre nos travados (valores explicitos na barra prevalecem).',
     {'ids': S_ID, 'x': {'type': 'number'}, 'y': {'type': 'number'}, 'z': {'type': 'number'}, 'apoio': APOIO,
      'molas': {'type': 'array', 'items': {'type': 'number'}}, 'travado': {'type': 'boolean'}}, ['ids'], t_editar_nos),
    ('editar_barras', 'Altera perfil, beta, rotulas, flambagem/travamentos, funcao ELS, material ou camada de barras.',
     {'ids': S_ID, 'secao': {'type': 'string'}, 'beta': {'type': 'number'},
      'rotula': {'type': 'string', 'enum': ['inicio', 'fim', 'ambas', 'nenhuma']}, 'flambagem': FLAMB,
      'funcao': {'type': 'string'}, 'limite_flecha': {'type': 'number'}, 'material': {'type': 'string'},
      'camada': {'type': 'string'},
      'so_tracao': {'type': 'boolean', 'description': 'tirante: comprimido sai da analise nas combinacoes'},
      'remover': {'type': 'array', 'items': {'type': 'string'},
                  'description': 'campos a apagar da barra (null NAO apaga): beta, funcao, limite_flecha, camada, '
                                 'so_tracao, flambagem, lib_i, lib_f ou "flambagem.<chave>" (ex. flambagem.Lz)'}},
     ['ids'], t_editar_barras),
    ('dividir_barra', 'Divide uma barra em partes iguais (partes) ou nas posicoes relativas 0..1 (posicoes).',
     {'id': {'type': 'integer'}, 'partes': {'type': 'integer'}, 'posicoes': {'type': 'array', 'items': {'type': 'number'}}},
     ['id'], t_dividir_barra),
    ('remover', 'Remove barras e nos (remover um no remove as barras ligadas a ele). Nos soltos sem apoio saem junto.',
     {'nos': S_ID, 'barras': S_ID, 'nos_soltos': {'type': 'boolean'}}, [], t_remover),
    ('definir_acoes', 'Classifica casos de carga. Permanente: categoria metalica|pre_moldada|moldada_local|'
                      'industrializados|industrializados_adicoes|geral|agrupadas|indireta (NBR 8800:2024 Tab. 1). Variavel: categoria '
                      'uso_residencial|uso_comercial|deposito|cobertura|vento|temperatura|temperatura_equipamentos|truncada|'
                      'passarela|viga_rolamento|ponte_rolante_pilares; '
                      '"grupo" igual = casos mutuamente exclusivos (ex.: ventos).',
     {'acoes': {'type': 'object', 'description': '{"CP": {"natureza": "permanente", "categoria": "geral"}, ...}'}},
     ['acoes'], t_definir_acoes),
    ('adicionar_cargas', 'Adiciona cargas. Nodal: {caso, no (id ou [x,y,z]), Fx, Fy, Fz, Mx, My, Mz} em kN/kN.m. '
                         'Distribuida: {caso, barras: [ids], q: [qx, qy, qz] kN/m, qf opcional (trapezoidal), '
                         'a/b opcionais (trecho em m a partir do no inicial), sistema global|local}. '
                         'Concentrada no vao: {tipo: "pontual", caso, barra, a (m do no inicial), F: [Fx, Fy, Fz]}. '
                         'Movel (trem-tipo): {tipo: "movel", nome, barras: [caminho em ordem], rodas: [{F: [0,0,-50], d: 0}, '
                         '{F: [0,0,-50], d: 3.2}], passo (m), acao {natureza, categoria}} -> um caso por posicao. '
                         'Gravidade: z negativo.',
     {'cargas': {'type': 'array', 'items': {'type': 'object'}}}, ['cargas'], t_adicionar_cargas),
    ('remover_cargas', 'Remove cargas de um caso (ou todas se caso nao for informado; carga movel pelo nome).',
     {'caso': {'type': 'string'}}, [], t_remover_cargas),
    ('ligacao', 'Calculadora de ligacoes (NBR 8800:2024 / NBR 14762:2010). tipo parafusos: params {norma 8800|14762, '
                'edicao 2024|2008 (so 8800: Fv,Rd 0,45/0,56 ou 0,4/0,5), '
                'parafuso (ASTM A325 (d <= 24), ASTM A307, ISO 8.8...), d, n, planos, rosca_no_plano, t, fu, e, s, Lg, Fv, Ft}; '
                'solda: {norma, eletrodo E70XX|E60XX, w, L, cordoes, t, fy, fu, F, direcao paralela|normal}; placa_base (compressao '
                'centrada): {N, V, d, bf, Lp, B, fy, fck, A2_A1, mu}. mm, MPa, kN.',
     {'tipo': {'type': 'string', 'enum': ['parafusos', 'solda', 'placa_base']}, 'params': {'type': 'object'}},
     ['tipo'], t_ligacao),
    ('lista_material', 'Lista de material do modelo atual: pecas por perfil com comprimento de corte, peso e barras '
                       'comerciais (plano de corte).',
     {'comprimento_barra': {'type': 'number'}, 'corte_mm': {'type': 'number'}, 'perda_pct': {'type': 'number'}},
     [], t_lista_material),
    ('atualizar_campos', 'Altera campos gerais do modelo: descricao, material_padrao, peso_proprio, materiais, '
                         'vento (NBR 6123), paineis (cargas por area), combinacoes manuais, gerar_combinacoes, '
                         'combinacoes_desativadas, analise {segunda_ordem, imperfeicoes, reducao_rigidez}, '
                         'flambagem_padrao. null e ignorado; para apagar um campo use remover.',
     {'campos': {'type': 'object'},
      'remover': {'type': 'array', 'items': {'type': 'string'}, 'description': 'campos gerais a apagar do modelo'}},
     [], t_atualizar_campos),
    ('definir_modelo', 'Substitui o modelo inteiro pelo JSON informado (formato do CalcMetal).',
     {'modelo': {'type': 'object'}, 'arquivo': {'type': 'string'}}, ['modelo'], t_definir_modelo),
    ('calcular', 'Analisa (2a ordem) e dimensiona todas as barras; devolve resumo e as piores barras. '
                 'A interface aberta tambem recalcula e mostra as cores de aproveitamento.',
     {'max_barras': {'type': 'integer', 'description': 'quantas barras listar (padrao 15)'}}, [], t_calcular),
    ('resultado_barra', 'Detalhe de uma barra: resistencias, cada verificacao, envoltoria de esforcos ELU, ELS.',
     {'id': {'type': 'integer'}}, ['id'], t_resultado_barra),
    ('otimizar_perfis', 'Dimensionamento automatico: perfil mais leve do mesmo tipo que atende ELU e ELS.',
     {'por_barra': {'type': 'boolean', 'description': 'false (padrao) = barras com o mesmo perfil continuam iguais'},
      'barras': S_ID, 'limite': {'type': 'number', 'description': 'taxa maxima (padrao 1,0)'}}, [], t_otimizar_perfis),
    ('buscar_perfis', 'Procura perfis do catalogo pelo texto (ex.: "Ue 150", "W 200", "L 50").',
     {'texto': {'type': 'string'}, 'limite': {'type': 'integer'}}, ['texto'], t_buscar_perfis),
    ('propriedades_perfil', 'Propriedades geometricas de um perfil pelo nome.',
     {'nome': {'type': 'string'}}, ['nome'], t_propriedades_perfil),
    ('listar_modelos', 'Lista os modelos .json da pasta exemplos.', {}, [], t_listar_modelos),
    ('abrir_modelo', 'Abre um modelo .json da pasta exemplos (aparece na interface).',
     {'arquivo': {'type': 'string'}}, ['arquivo'], t_abrir_modelo),
    ('salvar_modelo', 'Grava o modelo atual em exemplos/<arquivo>.json.',
     {'arquivo': {'type': 'string'}, 'sobrescrever': {'type': 'boolean'}}, [], t_salvar_modelo),
]
POR_NOME = {f[0]: f for f in FERRAMENTAS}


# ------------------------------------------------------------------ protocolo MCP (JSON-RPC via stdio)
def _ferramentas_json():
    return [{'name': n, 'description': d,
             'inputSchema': {'type': 'object', 'properties': p, **({'required': r} if r else {})}}
            for n, d, p, r, _ in FERRAMENTAS]


def _numpy_ok(o):
    try:
        import numpy as np
        if isinstance(o, np.generic):
            return o.item()
        if isinstance(o, np.ndarray):
            return o.tolist()
    except ImportError:
        pass
    return str(o)


def _motor_atual():
    """Recarrega o motor (calcmetal.*, calcular, perfil) se algum .py mudou desde a ultima carga.
    Usa a mesma rotina da interface (servidor.recarregar_motor), para o MCP nunca calcular com codigo
    antigo depois de uma correcao no motor. Devolve True se recarregou."""
    import servidor as SV
    return SV.recarregar_motor()


def tratar(msg):
    met, mid = msg.get('method'), msg.get('id')
    if met == 'initialize':
        versao = (msg.get('params') or {}).get('protocolVersion') or '2024-11-05'
        return {'protocolVersion': versao, 'capabilities': {'tools': {}},
                'serverInfo': {'name': 'calcmetal', 'version': '1.0'}, 'instructions': INSTRUCOES}
    if met == 'ping':
        return {}
    if met == 'tools/list':
        return {'tools': _ferramentas_json()}
    if met == 'tools/call':
        p = msg.get('params') or {}
        f = POR_NOME.get(p.get('name'))
        if f is None:
            raise KeyError(f'ferramenta desconhecida: {p.get("name")}')
        try:
            if _motor_atual():
                sys.stderr.write('[calcmetal] motor recarregado (arquivos .py alterados)\n')
            for tentativa in range(3):     # conflito de versao: a ferramenta rele (obter) e reaplica
                ESTADO['avisos_modelo'] = []
                try:
                    out = f[4](p.get('arguments') or {})
                    break
                except Conflito:
                    if tentativa == 2:
                        raise
            if ESTADO.get('avisos_modelo') and isinstance(out, dict):
                out['avisos_modelo'] = ESTADO['avisos_modelo'][:20]
            texto = json.dumps(out, ensure_ascii=False, default=_numpy_ok, indent=1)
            return {'content': [{'type': 'text', 'text': texto}], 'isError': False}
        except Exception as e:
            sys.stderr.write(traceback.format_exc())
            return {'content': [{'type': 'text', 'text': f'Erro: {e}'}], 'isError': True}
    if mid is None:
        return None             # notificacao
    raise KeyError(f'metodo nao suportado: {met}')


def main():
    try:
        _motor_atual()          # marca a data do motor carregado agora (referencia para as recargas)
    except Exception:
        sys.stderr.write(traceback.format_exc())
    entrada = io.TextIOWrapper(sys.stdin.buffer, encoding='utf-8')
    saida = io.TextIOWrapper(_OUT.buffer, encoding='utf-8', newline='\n')
    for linha in entrada:
        linha = linha.strip()
        if not linha:
            continue
        try:
            msg = json.loads(linha)
        except json.JSONDecodeError:
            continue
        mid = msg.get('id')
        try:
            res = tratar(msg)
            if mid is None:
                continue
            resp = {'jsonrpc': '2.0', 'id': mid, 'result': res}
        except Exception as e:
            if mid is None:
                continue
            resp = {'jsonrpc': '2.0', 'id': mid, 'error': {'code': -32601 if isinstance(e, KeyError) else -32603,
                                                           'message': str(e)}}
        saida.write(json.dumps(resp, ensure_ascii=False, default=_numpy_ok) + '\n')
        saida.flush()


if __name__ == '__main__':
    main()
