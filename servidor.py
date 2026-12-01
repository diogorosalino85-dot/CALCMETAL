"""
CalcMetal - servidor local da interface grafica.
Abre http://127.0.0.1:8765 no navegador. Somente conexoes locais; grava apenas dentro da pasta do projeto.
"""
import json, math, os, sys, threading, traceback, urllib.parse, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

RAIZ = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RAIZ)
WEB = os.path.join(RAIZ, 'web')
PASTA_MODELOS = os.path.join(RAIZ, 'exemplos')
PORTA = 8765

import numpy as np
from calcmetal import secoes as S, geradores
from calcmetal.arquivo import de_dict
from calcmetal.dimensionamento.verificar import dimensionar  # noqa: F401 (pre-carrega)
import calcular
import perfil as perfil_cli

ESTADO = {'res': None, 'm': None, 'hash': None}
# Limitacoes conhecidas (uso local: um usuario, uma janela):
#  - ESTADO e unico para todos os clientes: o ultimo /api/calcular (de qualquer aba) vira a base de
#    resultados, troca de perfil, soldas, taxas do DXF e relatorio salvo. O MCP usa VIVO, nao ESTADO.
#  - A recarga do motor nao trava os calculos em andamento (sem bloqueio leitor/escritor): editar um .py
#    do motor durante um calculo pode misturar modulos antigos e novos nesse calculo.
# Modelo "ao vivo" compartilhado entre a interface e o Claude (servidor MCP mcp_calcmetal.py):
# cada lado publica o modelo com a sua origem; o outro le quando a versao muda.
VIVO = {'versao': 0, 'modelo': None, 'origem': '', 'arq': None, 'calcular': False}
ARQ_URL = os.path.join(RAIZ, '.servidor_url')   # URL do servidor em execucao (lida pelo MCP)
TRAVA = threading.Lock()
TIPOS_MIME = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
              '.css': 'text/css; charset=utf-8', '.svg': 'image/svg+xml', '.png': 'image/png', '.ico': 'image/x-icon'}


def _num(v):
    if isinstance(v, np.bool_):          # ex.: razao <= 1.0 com razao numpy (troca de perfil)
        return bool(v)
    if isinstance(v, (np.floating, float)):
        v = float(v)
        return v if math.isfinite(v) else None
    if isinstance(v, np.integer):
        return int(v)
    if isinstance(v, np.ndarray):
        return [_num(x) for x in v.tolist()]
    if isinstance(v, dict):
        return {str(k): _num(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_num(x) for x in v]
    return v


def _dentro(caminho):
    c = os.path.realpath(os.path.join(PASTA_MODELOS, caminho))
    if not c.startswith(os.path.realpath(PASTA_MODELOS) + os.sep):
        raise ValueError('Caminho fora da pasta de modelos')
    return c


_LISTA = None

# ---------------------------------------------------------------- recarga do motor (sem reiniciar)
_ARQS_MOTOR = None
TRAVA_MOTOR = threading.Lock()


def _mtime_motor():
    """Maior data de modificacao dos .py do motor (pasta calcmetal, calcular.py e perfil.py)."""
    arqs = [os.path.join(RAIZ, 'calcular.py'), os.path.join(RAIZ, 'perfil.py')]
    for raiz, _, fs in os.walk(os.path.join(RAIZ, 'calcmetal')):
        arqs += [os.path.join(raiz, f) for f in fs if f.endswith('.py')]
    return max((os.path.getmtime(a) for a in arqs if os.path.exists(a)), default=0.0)


def recarregar_motor(forcar=False):
    """Recarrega os modulos do motor (calcmetal.*, calcular, perfil) se algum .py mudou desde a ultima
    carga (ou sempre, com forcar). O proprio servidor.py nao e recarregado. Devolve True se recarregou."""
    global _ARQS_MOTOR, S, geradores, de_dict, calcular, perfil_cli, _LISTA
    import importlib
    with TRAVA_MOTOR:
        mt = _mtime_motor()
        if _ARQS_MOTOR is None:
            _ARQS_MOTOR = mt
            if not forcar:
                return False
        if not forcar and mt <= _ARQS_MOTOR:
            return False
        for nome in [n for n in list(sys.modules) if n == 'calcmetal' or n.startswith('calcmetal.')]:
            del sys.modules[nome]
        import calcmetal.secoes as S_
        import calcmetal.geradores as G_
        from calcmetal.arquivo import de_dict as D_
        import calcmetal.dimensionamento.verificar  # noqa: F401
        calcular = importlib.reload(calcular)
        perfil_cli = importlib.reload(perfil_cli)
        S, geradores, de_dict = S_, G_, D_
        _LISTA = None
        _SEC_TROCA.clear()
        # ESTADO (ultimo calculo) e mantido: so o proximo /api/calcular o substitui
        _ARQS_MOTOR = mt
        return True


def lista_perfis():
    global _LISTA
    if _LISTA is not None:
        return _LISTA
    nomes = []
    vis = r'C:\Program Files\Stabile\mCalcLSF\Perfis\Listas\Perfis.vis'
    mapa = {'U': ('U', 3), 'UENR': ('Ue', 4), 'CART': ('Cr', 4), 'ZS': ('Ze', 4), 'L': ('L', 2),
            'BOX': ('BOX', 3), 'TUBO': ('TUBO', 2), 'CA': ('CA', 4)}
    if os.path.exists(vis):
        g = None
        for l in open(vis, encoding='cp1252'):
            l = l.strip()
            if l.startswith(';') and l[1:].strip() and ' ' not in l[1:].strip():
                g = l[1:].strip(); continue
            if g in mapa and l and not l.startswith(';'):
                pref, n = mapa[g]
                vals = l.replace(',', '.').split()[:n]
                if len(vals) == n:
                    nomes.append(pref + ' ' + ' x '.join(vals))
    # compostos de 2 perfis gerados a partir das cantoneiras e U simples da lista
    nomes += ['2' + n for n in nomes if n.split()[0] in ('L', 'U')] + ['CU' + n[1:] for n in nomes if n.split()[0] == 'U']
    nomes += [k.replace(' X ', ' x ') for k in S.catalogo()]
    # barras redondas macicas: bitolas CA-50/CA-60 (mm) e redondo laminado em polegadas (1/4" a 2")
    diam = ['5', '6.3', '8', '10', '12.5', '16', '20', '25', '32',
            '6.35', '7.94', '9.53', '12.7', '15.88', '19.05', '22.23', '25.4', '31.75', '38.1', '44.45', '50.8']
    nomes += ['RED ' + d for d in diam] + ['2RED ' + d for d in diam]
    _LISTA = sorted(set(nomes), key=lambda s: (s.split()[0], [float(x) if x.replace('.', '').isdigit() else 0
                                                              for x in s.split()[1:] if x != 'x']))
    return _LISTA


# grupos exibidos no navegador de perfis (prefixo do nome -> grupo)
GRUPOS = [('Formados a frio', ('Ue', 'U', 'Ze', 'Z', 'Cr', 'L', 'CA', 'IE', 'IENR')),
          ('Compostos (2 perfis)', ('2L', '2LF', '2U', 'CU', '2RED')),
          ('Tubos e caixas', ('BOX', 'TR', 'TUBO', 'TC')),
          ('Laminados W / HP', ('W', 'HP', 'HP_EN', 'WT')),
          ('Laminados europeus', ('IPE', 'HE', 'HL', 'HD')),
          ('Soldados', ('CS', 'CVS', 'VS', 'I', 'PS')),
          ('U e cantoneiras laminados', ('ULAM', 'LLM')),
          ('Barras', ('RET', 'RED'))]


def perfis_agrupados():
    pref = {p: g for g, ps in GRUPOS for p in ps}
    usuario = sorted(S.perfis_usuario(), key=str.lower)
    out = [{'grupo': 'Meus perfis', 'familia': '★', 'nome': n} for n in usuario]
    ordem = {g: i for i, (g, _) in enumerate(GRUPOS)}
    ordem_fam = {p: i for _, ps in GRUPOS for i, p in enumerate(ps)}
    cat = []
    for k, n in enumerate(lista_perfis()):
        p = n.split()[0]
        g = pref.get(p, 'Outros')
        cat.append(((ordem.get(g, 99), ordem_fam.get(p, 99), k), {'grupo': g, 'familia': p, 'nome': n}))
    return out + [d for _, d in sorted(cat, key=lambda x: x[0])]


def api_perfil(nome=None, sec=None):
    s = sec or S.por_nome(nome)
    props = {k: getattr(s, k) for k in ('A', 'Iy', 'Iz', 'J', 'Cw', 'Wy', 'Wz', 'ry', 'rz', 'y0', 'z0', 'r0', 'alpha', 'massa')}
    return {'nome': s.nome, 'tipo': s.tipo, 'fonte': s.fonte, 'props': props, 'peso': s.peso, 'svg': perfil_cli.svg(s, 220)}


def api_combinacoes(modelo):
    """Lista os casos do modelo (inclusive os de vento gerados) e as combinacoes automaticas da norma,
    marcando as desativadas. Usado pelo editor de combinacoes da aba Acoes."""
    from calcmetal.acoes import chave
    desat = set(modelo.get('combinacoes_desativadas', []))
    base = {**modelo, 'combinacoes': {}, 'gerar_combinacoes': True, 'combinacoes_desativadas': []}
    m = de_dict(base)
    auto = [{'nome': n, 'tipo': m.tipo_combinacao.get(n, 'ELU'), 'fatores': f, 'chave': chave(f), 'ativa': chave(f) not in desat}
            for n, f in m.combinacoes.items()]
    return {'casos': list(m.casos), 'auto': auto}


def api_vento_assistente(modelo, cfg):
    """Assistente NBR 6123: completa a configuracao (S1, barras, b, h) a partir das respostas e do
    modelo, gera os casos de vento e devolve a memoria + as cargas por barra para a previa."""
    from calcmetal import vento as V
    base = {k: v for k, v in modelo.items() if k != 'vento'}
    if cfg.get('modo') == 'paineis':
        return _vento_paineis(base, cfg)
    m0 = de_dict(base)
    if not m0.barras:
        raise ValueError('O modelo nao tem barras.')
    br, b_aut, h_aut, avisos = V.identificar_barras(m0)
    cfg = dict(cfg)
    resp = dict(cfg.get('assistente', {}))
    h_usuario, z_usuario = cfg.get('h'), cfg.get('z')
    if not cfg.get('barras') or not any(cfg['barras'].values()):
        cfg['barras'] = br
    cfg['b'] = float(cfg.get('b') or b_aut)
    cfg['h'] = float(cfg.get('h') or h_aut)
    z_aut = max(n.z for n in m0.nos.values())
    if not cfg.get('z'):
        cfg.pop('z', None)
    detec = {'barras': br, 'b': b_aut, 'h': h_aut, 'z': z_aut, 'tem_pilares': bool(br['parede_esq'] or br['parede_dir'])}
    # sem pilares no modelo (ex.: so a trelica), as cotas do modelo NAO sao as da edificacao:
    # usa-las subestimaria S2 e q (contra a seguranca) -> exige as alturas reais
    if not detec['tem_pilares'] and (not h_usuario or not z_usuario):
        return {'cfg': cfg, 'deteccao': detec, 'avisos': avisos,
                'pendente': 'Este modelo não tem pilares, então as alturas dele não são as da edificação. '
                            'Na pergunta 5, informe a altura do beiral (h) e a altura do topo da edificação, medidas a partir do chão.'}
    if cfg['h'] <= 0:
        return {'cfg': cfg, 'deteccao': detec, 'avisos': avisos,
                'pendente': 'Informe a altura do beiral (h) da edificação na pergunta 5.'}
    topo = resp.get('topografia', 'plano')
    if topo == 'vale':
        cfg['S1'] = 0.9
    elif topo == 'talude':
        zt = float(resp.get('z_talude') or max(n.z for n in m0.nos.values()))
        cfg['S1'] = round(V.s1_talude(zt, float(resp.get('d_talude', 0)), float(resp.get('theta_talude', 0))), 3)
    elif topo == 'plano':
        cfg['S1'] = 1.0
    if not any(cfg['barras'].values()):
        raise ValueError('Nenhuma barra de parede ou telhado identificada para receber vento.')
    m = de_dict({**base, 'vento': cfg})
    info = m.info_vento
    casos = []
    for nome, cpi, cpes in info['memoria']:
        cargas = {c.barra: list(c.qi) for c in m.cargas_dist if c.caso == nome}
        casos.append({'nome': nome, 'cpi': cpi, 'cpe': list(cpes),
                      'regiao': [(c - cpi) * info['q'] * info['Linf'] for c in cpes], 'cargas': cargas})
    out = {k: info[k] for k in ('q', 'Vk', 'S2', 'S3', 'classe', 'z', 'theta', 'a', 'b', 'h', 'Linf', 'cpe_paredes', 'cpe_telhado')}
    out['S1'] = float(cfg.get('S1', 1.0))
    return {'cfg': cfg, 'info': out, 'casos': casos, 'deteccao': detec, 'avisos': avisos,
            'memoria': V.relatorio(info), 'memoria_dados': V.memoria_dados(info)}


def _vento_paineis(base, cfg):
    """Assistente de vento no modo 'paineis': papel de cada painel (parede / telhado), Cpe por direcao
    e as cargas geradas, para a previa do assistente."""
    from calcmetal import vento as V
    pans = base.get('paineis') or []
    if not pans:
        return {'cfg': cfg, 'avisos': [], 'paineis': [], 'pendente': 'O modelo não tem painéis de carga. Crie um painel '
                'para cada parede e cada água do telhado (selecione os nós e use "Criar painel de carga").'}
    cfg = dict(cfg)
    resp = dict(cfg.get('assistente', {}))
    topo = resp.get('topografia', 'plano')
    m0 = de_dict({**base, 'combinacoes': {}, 'gerar_combinacoes': False})
    if topo == 'vale':
        cfg['S1'] = 0.9
    elif topo == 'talude':
        zt = float(resp.get('z_talude') or max(n.z for n in m0.nos.values()))
        cfg['S1'] = round(V.s1_talude(zt, float(resp.get('d_talude', 0)), float(resp.get('theta_talude', 0))), 3)
    else:
        cfg['S1'] = 1.0
    det, avisos = [], []
    for p in pans:
        try:
            g, cont = V._geo_painel(m0, p)
            det.append({'id': p.get('id'), 'nome': p.get('nome', ''), 'auto': V.papel_auto(g['n']),
                        'inclinacao': math.degrees(math.acos(min(1.0, abs(g['n'][2])))), 'area': g['area']})
        except ValueError as ex:
            avisos.append(str(ex))
    m = de_dict({**base, 'vento': cfg, 'combinacoes': {}, 'gerar_combinacoes': False})
    i = m.info_vento
    out = {k: i[k] for k in ('q', 'Vk', 'S2', 'S3', 'classe', 'z', 'theta', 'a', 'b', 'h', 'eixo_a', 'uma_agua',
                             'cpe_paredes', 'cpe_telhado', 'cpe_uma_agua')}
    out['S1'] = float(cfg.get('S1', 1.0))
    return {'cfg': cfg, 'info': out, 'por_caso': i['por_caso'], 'paineis': det, 'avisos': avisos + list(m.avisos_paineis),
            'casos': [{'nome': c['nome']} for c in i['por_caso']], 'memoria': V.relatorio(i), 'memoria_dados': V.memoria_dados(i),
            'deteccao': {'b': i['b'], 'h': i['h'], 'z': i['z'], 'a': i['a']}}


def _limpar_cache_fsm(nome):
    from calcmetal.dimensionamento import fsm
    for k in [k for k in fsm._CACHE if k[0] == nome]:
        del fsm._CACHE[k]


def api_otimizar(modelo, por_barra=False, barras=None, limite=1.0):
    """Dimensionamento automatico: perfil mais leve do mesmo tipo que atende ELU e ELS (refaz a analise
    ate convergir). Devolve o modelo com os perfis trocados e o resumo; nao altera o calculo atual."""
    from calcmetal.otimizar import otimizar
    m = de_dict(modelo)
    r = otimizar(m, lista_perfis(), float(limite or 1.0), bool(por_barra), barras or None)
    novo = json.loads(json.dumps(modelo))
    for b in novo['barras']:
        b['secao'] = m.barras[int(b['id'])].secao
    kg = 1000 / 9.80665
    return {'modelo': novo, 'trocas': [{k: v for k, v in t.items()} for t in r['trocas']],
            'sem_solucao': r['sem_solucao'], 'iteracoes': r['iteracoes'], 'convergiu': r['convergiu'],
            'peso_antes': r['peso_antes'] * kg, 'peso_depois': r['peso_depois'] * kg}


def hash_modelo(modelo):
    """Impressao digital do modelo (JSON canonico) para saber se o ultimo calculo e deste modelo."""
    import hashlib
    txt = json.dumps(modelo, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha1(txt.encode('utf-8')).hexdigest()


def _calculo_do_modelo(modelo):
    """(res, m) do ultimo calculo se ele for deste modelo; senao (None, None)."""
    with TRAVA:
        res, m, h = ESTADO['res'], ESTADO['m'], ESTADO.get('hash')
    if res is None or h != hash_modelo(modelo):
        return None, None
    return res, m


AVISO_RECALCULE = 'recalcule o modelo: o ultimo calculo nao corresponde ao modelo atual'


def api_calcular(modelo):
    m = de_dict(modelo)
    r = calcular.executar(m, modelo.get('descricao', 'modelo')[:60])
    if r.get('erro'):
        return {'ok': False, 'erro': r['erro'], 'texto': r.get('texto', '')}
    an = r['an']
    with TRAVA:
        ESTADO['res'], ESTADO['m'], ESTADO['hash'] = r, m, hash_modelo(modelo)
    dim = {}
    for bid, d in r['dim'].items():
        if d.get('erro'):
            dim[bid] = {'erro': d['erro'], 'perfil': d['perfil'], 'norma': d['norma']}
            continue
        R = d['R']
        cp = R['comp']
        det = {'NcRd': cp['NcRd'], 'modo_c': cp['modo'], 'chi': cp['chi'], 'lam0': cp['lam0'], 'Ne': cp['Ne'],
               'NtRd': R['NtRd'], 'VzRd': R['VzRd'], 'VyRd': R['VyRd'], 'MzRd': R['MzRd']['MRd'],
               'MyRd': min(v['MRd'] for v in d['MyRd'].values()) if d['MyRd'] else None,
               'modo_My': min(d['MyRd'].values(), key=lambda v: v['MRd'])['modo'] if d['MyRd'] else '',
               'Nl': cp.get('Nl'), 'Ndist': cp.get('Ndist'), 'comp': d['comp'], 'L': d['L']}
        dim[bid] = {'razao': d['razao'], 'verif': d['verif'], 'comb': d['comb'], 'x': d['x'], 'norma': d['norma'],
                    'perfil': d['perfil'], 'por_verif': {k: v[0] for k, v in d['por_verif'].items()},
                    'els': ({'razao': d['els']['razao'], 'tipo': d['els']['tipo'], 'L_lim': d['els']['L_lim'],
                             'desloc': d['els']['desloc'], 'comb': d['els']['comb']} if d['els'] else None),
                    'det': det}
    for bid, d in r['dim'].items():           # detalhes extras para o relatorio
        if d.get('erro'):
            continue
        R, c = d['R'], d['comp']
        dim[bid]['det'].update({'Ly': c['Ly'], 'Lz': c['Lz'], 'Lt': c['Lt'], 'Lb': c['Lb'],
                                'modo_Mz': R['MzRd']['modo'],
                                'MyRd_cb': sorted([[k, v['MRd'], v['modo']] for k, v in d['MyRd'].items()])})
        dim[bid]['por_verif_comb'] = {k: v[1] for k, v in d['por_verif'].items()}
        dim[bid]['sd_verif'] = {k: {'comb': v[1], 'x': v[2], 'Cb': v[3], **(v[4] if len(v) > 4 else {})}
                                for k, v in d['por_verif'].items()}
        if d['els']:
            dim[bid]['els']['limite'] = d['els'].get('limite')
    eixos = {bid: bc.R for bid, bc in an.barras_calc.items()}
    combs = [{'nome': c, 'tipo': 'ELU'} for c in r['elu']] + \
            [{'nome': c, 'tipo': m.tipo_combinacao.get(c, 'ELS')} for c in r['els'] if c not in r['elu']]
    casos = [{'nome': c, 'tipo': 'caso'} for c in m.casos]
    from calcmetal import lista_material as LM
    lm = LM.lista(m)
    extras = {'lista_material': {k: lm[k] for k in ('perfis', 'marcas', 'conjuntos', 'avulsas', 'total_kg', 'total_compra_kg',
                                                    'comprimento_barra')},
              'moveis': getattr(m, 'info_moveis', None) or [],
              'tirantes_inativos': {k: v for k, v in an.inativas.items() if v}}
    return _num({'ok': True, **extras, 'texto': r['texto'], 'avisos': an.avisos, 'info2': an.info2, 'peso_total': r['peso_total'],
                 'n_ok': r['n_ok'], 'n_falha': r['n_falha'], 'dim': dim, 'eixos': eixos,
                 'combinacoes': combs + casos,
                 'reacoes_env': r['ev']['reacoes'], 'vento': (m.info_vento and {k: m.info_vento[k] for k in
                                                              ('q', 'Vk', 'S2', 'S3', 'classe', 'theta')}),
                 'relatorio': dados_relatorio(m, r)})


def dados_relatorio(m, r):
    """Dados estruturados para o relatorio grafico da interface."""
    secoes = {}
    for s in m.secoes.values():
        ml = s.massa if s.massa else s.A * 7850.0
        secoes[s.nome] = {'tipo': s.tipo, 'fonte': s.fonte, 'A': s.A, 'Iy': s.Iy, 'Iz': s.Iz, 'J': s.J, 'Cw': s.Cw,
                          'Wy': s.Wy, 'Wz': s.Wz, 'ry': s.ry, 'rz': s.rz, 'kg_m': ml}
    barras = []
    for b in m.barras.values():
        L = calcular.comprimento(m, b)
        barras.append({'id': b.id, 'ni': b.ni, 'nf': b.nf, 'perfil': b.secao, 'material': b.material, 'L': L,
                       'kg': L * secoes[b.secao]['kg_m']})
    casos = []
    for c in m.casos:
        a = m.acoes.get(c) or ({'natureza': 'permanente', 'categoria': 'metalica'} if c == m.caso_peso_proprio else {})
        casos.append({'nome': c, 'natureza': a.get('natureza', '-'), 'categoria': a.get('categoria', '-')})
    combs = [{'nome': n, 'tipo': m.tipo_combinacao.get(n, ''), 'fatores': f} for n, f in m.combinacoes.items()]
    env = {bid: {c: list(e[c]) for c in calcular.COMP} for bid, e in r['ev']['barras'].items()}
    flechas = {bid: {'f': fl, 'comb': nome} for bid, (fl, nome) in r['es']['flecha'].items()}
    desloc = None
    if r['es']['desloc']:
        no, (d, nome) = max(r['es']['desloc'].items(), key=lambda x: x[1][0])
        desloc = {'no': no, 'd': d, 'comb': nome}
    op = m.opcoes_analise
    return {'secoes': secoes, 'barras': barras, 'casos': casos, 'combinacoes': combs, 'envoltoria': env,
            'reacoes': r['ev']['reacoes'], 'flechas': flechas, 'desloc_max': desloc,
            'segunda_ordem': bool(op.get('segunda_ordem', True)), 'n_elu': len(r['elu']), 'n_els': len(r['els']),
            'vento_dados': (__import__('calcmetal.vento', fromlist=['memoria_dados']).memoria_dados(m.info_vento) if m.info_vento else None),
            'vento_texto': (__import__('calcmetal.vento', fromlist=['relatorio']).relatorio(m.info_vento)
                            if m.info_vento else None)}


def api_resultado(nome, n=21):
    with TRAVA:
        r, m = ESTADO['res'], ESTADO['m']
    if r is None:
        raise ValueError('Calcule o modelo primeiro')
    an = r['an']
    if nome == '__ENV_ELU__':
        comps = ('N', 'Vy', 'Vz', 'T', 'My', 'Mz')
        barras = {}
        for c in r['elu']:
            res = an.resultado(c)
            for bid in m.barras:
                e = res.esforcos(bid, n)
                b = barras.setdefault(bid, {'x': e['x'], **{k + '_min': e[k].copy() for k in comps},
                                            **{k + '_max': e[k].copy() for k in comps}})
                for k in comps:
                    b[k + '_min'] = np.minimum(b[k + '_min'], e[k]); b[k + '_max'] = np.maximum(b[k + '_max'], e[k])
        return _num({'envoltoria': True, 'barras': barras})
    res = an.resultado(nome)
    barras = {bid: res.esforcos(bid, n) for bid in m.barras}
    nos = {nid: res.deslocamento(nid) for nid in m.nos}
    return _num({'envoltoria': False, 'barras': barras, 'nos': nos, 'reacoes': res.reacoes})


_SEC_TROCA = {}       # nome -> secao (ou None se invalida), para a busca de perfis substitutos


def _secao_cand(nome):
    if nome not in _SEC_TROCA:
        try:
            _SEC_TROCA[nome] = S.por_nome(nome)
        except Exception:  # perfil do catalogo que nao se constroi: fica fora da lista
            _SEC_TROCA[nome] = None
    return _SEC_TROCA[nome]


def _dims_mm(s):
    """Altura (eixo z' do desenho) e largura (eixo y') externas aproximadas, em mm."""
    ys, zs, t = [], [], 0.0
    for g in (s.geometria or []):
        for p in g.get('pts', []):
            ys.append(p[0]); zs.append(p[1])
        if g.get('t'):
            t = max(t, max(g['t']) if isinstance(g['t'], list) else g['t'])
    if not ys:
        return None, None
    return (max(zs) - min(zs) + t) * 1000, (max(ys) - min(ys) + t) * 1000


def api_trocar(barra, filtro='mesmo_tipo', so_meus=False, h_max=None, b_max=None, max_ok=8, tempo=20.0):
    """Previa de troca de perfil de uma barra: verifica perfis candidatos com os esforcos ATUAIS da barra
    (do mais leve ao mais pesado, ate achar max_ok que passam ou acabar o tempo)."""
    import time
    from calcmetal.dimensionamento.verificar import verificar_barra
    from calcmetal.dimensionamento.comum import norma_da_secao
    with TRAVA:
        r, m = ESTADO['res'], ESTADO['m']
    if r is None:
        raise ValueError('Calcule o modelo primeiro')
    barra = int(barra)
    if barra not in m.barras:
        raise ValueError(f'Barra {barra} nao existe no ultimo calculo')
    an, b = r['an'], m.barras[barra]
    sec0, mat = m.secoes[b.secao], m.materiais[b.material]
    fyd = mat.fy / 1.1
    # esforcos ELU da barra em cada ponto (para o pre-filtro barato)
    pts = []
    for c in r['elu']:
        e = an.resultado(c).esforcos(barra, 21)
        pts.append((np.abs(e['N']), np.abs(e['My']), np.abs(e['Mz'])))
    trelica = all(b.lib_i[k] and b.lib_f[k] for k in (4, 5))
    pref = {p: g for g, ps in GRUPOS for p in ps}
    grupo0 = pref.get(b.secao.split()[0]) or pref.get(sec0.tipo, 'Outros')   # '[ 75x40' -> tipo U
    cands = []
    for it in perfis_agrupados():
        nome = it['nome']
        if nome == b.secao or (so_meus and it['grupo'] != 'Meus perfis'):
            continue
        if filtro != 'todos' and it['grupo'] != 'Meus perfis' and it['grupo'] != grupo0:
            continue
        s = _secao_cand(nome)
        if s is None or (filtro == 'mesmo_tipo' and s.tipo != sec0.tipo):
            continue
        h, bb = _dims_mm(s)
        if (h_max and h and h > h_max + 0.01) or (b_max and bb and bb > b_max + 0.01):
            continue
        # condicao necessaria: com as resistencias maximas possiveis (escoamento da secao bruta;
        # 1,7 cobre o fator de forma plastico dos laminados) a interacao ja passaria de 1 -> nem verifica
        k = 1.0 if norma_da_secao(s) == 'NBR 14762' else 1.7
        lim = max(float((N / (s.A * fyd) + My / (k * s.Wy * fyd) + Mz / (k * s.Wz * fyd)).max())
                  for N, My, Mz in pts) if s.Wy and s.Wz else 0.0
        cands.append((s.massa or s.A * 7850.0, nome, s, h, bb, lim))
    cands.sort(key=lambda c: c[0])
    out, n_ok, t0, pulados = [], 0, time.time(), 0
    for i, (kg, nome, s, h, bb, lim) in enumerate(cands):
        if lim > 1.0:
            pulados += 1
            continue
        if n_ok >= max_ok or time.time() - t0 > tempo:
            break
        d = verificar_barra(an, b, r['elu'], r['els'], 21, sec=s)
        if d.get('erro'):
            continue
        els = d['els']['razao'] if d['els'] else 0.0
        ok = d['razao'] <= 1.0 and els <= 1.0
        n_ok += ok
        out.append({'nome': nome, 'kg_m': kg, 'h': h, 'b': bb, 'razao': d['razao'], 'verif': d['verif'],
                    'comb': d['comb'], 'els': els, 'ok': ok, 'norma': d['norma']})
    avaliados = len(out) + pulados
    atual = r['dim'][barra]
    return {'barra': barra, 'atual': {'nome': b.secao, 'kg_m': sec0.massa or sec0.A * 7850.0,
                                      'razao': atual.get('razao'), 'verif': atual.get('verif'),
                                      'els': atual['els']['razao'] if atual.get('els') else 0.0},
            'confiavel': trelica, 'candidatos': out, 'total': len(cands),
            'nao_avaliados': len(cands) - avaliados, 'tempo_esgotado': time.time() - t0 > tempo}


def api_paineis(modelo):
    """Previa dos paineis de carga: contorno, barras receptoras, conferencia de totais e as cargas
    lineares geradas (para desenhar e para 'explodir' o painel em cargas de barra)."""
    from calcmetal import paineis as PN
    base = {k: v for k, v in modelo.items() if k not in ('vento', 'paineis')}
    base.update(combinacoes={}, gerar_combinacoes=False)
    m = de_dict(base)
    camadas = {int(b['id']): b.get('camada') for b in modelo.get('barras', [])}
    out = []
    for p in modelo.get('paineis') or []:
        try:
            cargas, info, avisos = PN.distribuir(m, p, camadas)
            out.append({'id': p.get('id'), 'ok': True, 'info': info, 'cargas': cargas, 'avisos': avisos})
        except ValueError as ex:
            out.append({'id': p.get('id'), 'ok': False, 'erro': str(ex)})
    return {'paineis': out}


def api_cargas_vento(modelo):
    """Cargas geradas pelo vento (NBR 6123) a partir de modelo['vento'], por caso, para desenhar as setas.
    Os casos de vento nao ficam em cargas_barras: sao refeitos a cada calculo."""
    if not modelo.get('vento'):
        return {'casos': [], 'cargas_barras': [], 'cargas_nodais': []}
    m = de_dict({**modelo, 'combinacoes': {}, 'gerar_combinacoes': False})
    proprios = {c.get('caso') for k in ('cargas_barras', 'cargas_nodais', 'cargas_pontuais')
                for c in (modelo.get(k) or [])}
    proprios |= {c.get('caso') for p in (modelo.get('paineis') or []) for c in (p.get('cargas') or [])}
    proprios.add(modelo.get('peso_proprio'))
    casos, cb, cn = [], [], []
    for c in m.cargas_dist:
        if c.caso in proprios:
            continue
        if c.caso not in casos:
            casos.append(c.caso)
        cb.append({'caso': c.caso, 'barra': c.barra, 'q': list(c.qi), 'qf': list(c.qf) if c.qf else None,
                   'sistema': c.sistema, 'a': c.a, 'b': c.b})
    for c in m.cargas_nodais:
        if c.caso in proprios:
            continue
        if c.caso not in casos:
            casos.append(c.caso)
        cn.append({'caso': c.caso, 'no': c.no, 'Fx': c.F[0], 'Fy': c.F[1], 'Fz': c.F[2]})
    info = getattr(m, 'info_vento', None) or {}
    from calcmetal import vento as V
    return {'casos': casos, 'cargas_barras': cb, 'cargas_nodais': cn,
            'q': info.get('q'), 'avisos': list(getattr(m, 'avisos_paineis', []) or []),
            'memoria': V.memoria(info) if info else [], 'memoria_dados': V.memoria_dados(info) if info else {}}


def api_capacidade(c):
    """Calculadora de capacidade (aba Calculadora): resultado do perfil principal com memoria, curva
    carga maxima x vao e comparacao com outros perfis na mesma situacao."""
    from calcmetal import capacidade as CAP
    from calcmetal.materiais import material
    mat = material(c.get('aco') or 'ASTM A36')
    L = float(c['L'])
    if not 0 < L <= 100:
        raise ValueError('Comprimento L deve estar entre 0 e 100 m')
    lat = [float(v) for v in c.get('trav_lateral') or []]
    pla = [float(v) for v in c.get('trav_plano') or []]
    kw = dict(tipo=c.get('tipo', 'q'), eixo=c.get('eixo', 'forte'), N_fixo=float(c.get('N_fixo') or 0),
              q_fixo=float(c.get('q_fixo') or 0), lateral_torcao=bool(c.get('lateral_torcao', True)),
              aplicacao=c.get('aplicacao', 'centro'), gama=float(c.get('gama') or 1.4),
              peso_proprio=bool(c.get('peso_proprio', True)), lim_flecha=(250.0 if c.get('lim_flecha') in (None, '') else float(c['lim_flecha'])),
              beta=float(c.get('beta') or 0), unidade='kgf' if c.get('unidade') == 'kgf' else 'kN')
    # cargas fixas chegam sempre em kN (a interface converte de kgf); 'unidade' so muda a memoria
    a = c.get('a')
    a = None if a in (None, '') else float(a)
    vinc = c.get('vinculo', 'biapoiada')
    nomes = [c['perfil']] + [n for n in (c.get('comparar') or []) if n and n != c['perfil']][:5]
    cv = c.get('curva') or {}
    Lmin, Lmax, passo = float(cv.get('Lmin', 0.5)), float(cv.get('Lmax', 12)), float(cv.get('passo', 0.5))
    if (Lmax - Lmin) / passo > 200:
        passo = (Lmax - Lmin) / 200
    fl, fp = [v / L for v in lat], [v / L for v in pla]
    out = []
    for i, nome in enumerate(nomes):
        try:
            sec = S.por_nome(nome)
            r = CAP.capacidade(sec, mat, L, vinc, a=a, trav_lateral=lat, trav_plano=pla, memoria=(i == 0), **kw)
            r['curva'] = CAP.curva(sec, mat, vinc, fl, fp, Lmin, Lmax, passo,
                                   a_frac=None if a is None else a / L, **kw) if cv.get('ativa', True) else []
            out.append(r)
        except Exception as ex:  # perfil invalido na comparacao nao derruba o resto
            if i == 0:
                raise
            out.append({'perfil': nome, 'erro': str(ex)})
    return {'resultados': out}


def api_ligacao(corpo):
    from calcmetal import ligacoes
    return ligacoes.calcular(corpo['tipo'], corpo.get('params') or {})


def api_ligacoes_auto(op):
    """Ligacoes soldadas automaticas das trelicas, com a envoltoria ELU do ultimo calculo."""
    from calcmetal import detalhamento as DT
    with TRAVA:
        r, m = ESTADO['res'], ESTADO['m']
    if r is None:
        raise ValueError('Calcule o modelo primeiro (as soldas usam a envoltoria ELU)')
    d = DT.ligacoes_soldadas(m, r['ev']['barras'], barras=op.get('barras') or None,
                             eletrodo=op.get('eletrodo') or 'E70XX', w=op.get('w') or None,
                             padronizar=op.get('padronizar', True), an=r['an'], combos=r['elu'], dim=r['dim'],
                             gussets=op.get('gussets') or None, t_gusset=float(op.get('t_gusset') or 3.0),
                             material_gusset=op.get('material_gusset') or None)
    d['texto'] = '\n'.join(DT.texto(d))
    cab = ['no', 'barra', 'perfil', 'banzo', 'theta_graus', 'tipo', 'F_kN', 'w_mm', 'cordoes', 'l_mm', 'L_total_mm',
           'uso_pct', 'status', 'avisos']
    lin = [cab] + [[g['no'], g['barra'], g['perfil'], g['banzo'], round(g['theta'], 1), g.get('tipo', ''),
                    round(g.get('F', 0), 2), g.get('w', ''), DT.N_CORDOES, g.get('l', ''), g.get('L_total', ''),
                    round(g['razao'] * 100) if g.get('razao') is not None else '', g['status'], ' | '.join(g['avisos'])]
                   for g in d['ligacoes']]
    d['csv'] = '\n'.join(';'.join(str(c).replace('.', ',') if isinstance(c, float) else str(c) for c in l) for l in lin)
    return d


def api_lista_material(modelo, op):
    from calcmetal import lista_material as LM
    m = de_dict(modelo)
    solda = None
    calc_outro = False
    if op.get('solda'):                    # solda das trelicas: precisa da envoltoria do ultimo calculo
        from calcmetal import detalhamento as DT
        res, m_calc = _calculo_do_modelo(modelo)
        with TRAVA:
            calc_outro = res is None and ESTADO['res'] is not None
        if res is not None:
            sd = op['solda'] if isinstance(op['solda'], dict) else {}
            solda = DT.ligacoes_soldadas(m_calc, res['ev']['barras'], eletrodo=sd.get('eletrodo') or 'E70XX',
                                         w=sd.get('w') or None, padronizar=sd.get('padronizar', True), an=res['an'],
                                         combos=res['elu'], dim=res['dim'], gussets=sd.get('gussets') or None,
                                         t_gusset=float(sd.get('t_gusset') or 3.0),
                                         material_gusset=sd.get('material_gusset') or None)
    nz = lambda k, padrao: float(padrao if op.get(k) is None or op.get(k) == '' else op[k])   # 0 e valor valido
    r = LM.lista(m, float(op.get('comprimento_barra') or 6.0), nz('corte_mm', 3.0),
                 float(op.get('perda_pct') or 0.0), sobra_min_mm=nz('sobra_min_mm', 300.0), solda=solda,
                 unir_banzos=op.get('unir_banzos', True), encaixe=op.get('encaixe') or 'eixo',
                 folga_mm=float(op.get('folga_mm') or 0.0))
    if op.get('solda') and solda is None:
        r['aviso_solda'] = ('Solda não incluída: ' + AVISO_RECALCULE + '.' if calc_outro else
                            'Solda não incluída: calcule o modelo primeiro (usa a envoltória ELU).')
    r['texto'] = '\n'.join(LM.texto(r))
    r['csv'] = '\n'.join(';'.join(str(c) for c in l) for l in LM.csv_linhas(r))
    r['csv_plano'] = '\n'.join(';'.join(str(c) for c in l) for l in LM.csv_plano(r))
    return r


def api_dxf(modelo, op):
    from calcmetal import dxf
    m = de_dict(modelo)
    dim = None
    aviso = None
    if op.get('taxas'):
        r, _ = _calculo_do_modelo(modelo)
        if r is not None:
            dim = {bid: max(d.get('razao') or 0, (d.get('els') or {}).get('razao') or 0)
                   for bid, d in r['dim'].items() if not d.get('erro')}
        else:
            aviso = 'Taxas não incluídas no DXF: ' + AVISO_RECALCULE + '.'
    out = {'dxf': dxf.exportar(modelo, m, dim, escala=float(op.get('escala') or 1000), textos=op.get('textos', True),
                               nos=bool(op.get('nos')), por=op.get('por', 'perfil'), vista=op.get('vista', 'auto'))}
    if aviso:
        out['aviso'] = aviso
    return out


# Pastas de onde /api/importar_lsf aceita ler (alem da pasta do usuario e dos recentes do mCalcLSF).
# Outras pastas: variavel de ambiente CALCMETAL_PASTAS_LSF com caminhos separados por ';'.
LSF_MRU = os.path.join(os.environ.get('APPDATA', ''), 'Stabile64', 'Lsf1', 'Lsf.mru')
MAX_RELATORIO = 30 * 1024 * 1024
# A pagina do relatorio guardada em /api/relatorio_temp roda isolada (sandbox sem allow-same-origin):
# mesmo que contenha script injetado, nao le as APIs nem outras janelas da origem local.
CSP_RELATORIO = ("sandbox allow-scripts allow-modals allow-popups allow-downloads; "
                 "connect-src 'none'; form-action 'none'; base-uri 'none'; frame-src 'none'")


def _lsf_recentes():
    if not os.path.exists(LSF_MRU):
        return []
    lst = [l.strip() for l in open(LSF_MRU, encoding='cp1252')]
    return [l for l in lst if l and os.path.exists(l)]


def _caminho_lsf(caminho):
    """Valida o caminho de um .lsf a importar. So aceita arquivo .lsf existente dentro da pasta do usuario,
    da pasta do projeto, das pastas de CALCMETAL_PASTAS_LSF ou da lista de recentes do mCalcLSF."""
    if not isinstance(caminho, str) or not caminho.strip():
        raise ValueError('Informe o caminho do arquivo .lsf')
    c = os.path.realpath(caminho.strip().strip('"'))
    if os.path.splitext(c)[1].lower() != '.lsf':
        raise ValueError('So arquivos .lsf podem ser importados')
    if not os.path.isfile(c):
        raise ValueError(f'Arquivo nao encontrado: {caminho}')
    if os.path.normcase(c) in {os.path.normcase(os.path.realpath(r)) for r in _lsf_recentes()}:
        return c
    pastas = [os.environ.get('USERPROFILE') or os.path.expanduser('~'), RAIZ]
    pastas += [p for p in os.environ.get('CALCMETAL_PASTAS_LSF', '').split(os.pathsep) if p.strip()]
    for p in pastas:
        p = os.path.normcase(os.path.realpath(p))
        if os.path.normcase(c).startswith(p.rstrip(os.sep) + os.sep):
            return c
    raise ValueError('Pasta nao permitida para importar .lsf. Coloque o arquivo na pasta do usuario '
                     'ou acrescente a pasta na variavel de ambiente CALCMETAL_PASTAS_LSF.')


class Manipulador(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _hosts(self):
        porta = self.server.server_address[1]
        return {f'127.0.0.1:{porta}', f'localhost:{porta}'}

    def _recusa(self, post):
        """Motivo para recusar a requisicao, ou None. Protege contra paginas de outros sites abertas no
        navegador do usuario: Host diferente (DNS rebinding), Origin de outro site, Sec-Fetch-Site cross-site
        e POST sem Content-Type JSON (que pularia o preflight de CORS)."""
        hosts = self._hosts()
        if (self.headers.get('Host') or '').strip().lower() not in hosts:
            return 'Host nao permitido'
        if not post:
            return None
        origem = self.headers.get('Origin')
        if origem is not None and origem.strip().lower().rstrip('/') not in {'http://' + h for h in hosts}:
            return 'Origem nao permitida'
        if (self.headers.get('Sec-Fetch-Site') or '').strip().lower() == 'cross-site':
            return 'Requisicao de outro site'
        if not (self.headers.get('Content-Type') or '').strip().lower().startswith('application/json'):
            return 'Content-Type deve ser application/json'
        return None

    def _json(self, obj, status=200):
        dados = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)

    def _erro(self, ex):
        self._json({'ok': False, 'erro': str(ex), 'detalhe': traceback.format_exc()[-1500:]}, 200)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = dict(urllib.parse.parse_qsl(u.query))
        motivo = self._recusa(post=False)
        if motivo:
            return self._json({'ok': False, 'erro': motivo}, 403)
        try:
            if u.path == '/api/vivo':
                desde = int(q.get('desde', -1))
                with TRAVA:
                    v = dict(VIVO)
                if v['versao'] <= desde:
                    return self._json({'ok': True, 'versao': v['versao']})
                return self._json({'ok': True, **v})
            if u.path == '/api/arquivos':
                arqs = []
                for raiz, _, fs in os.walk(PASTA_MODELOS):
                    for f in fs:
                        if f.lower().endswith('.json'):
                            arqs.append(os.path.relpath(os.path.join(raiz, f), PASTA_MODELOS).replace('\\', '/'))
                return self._json({'ok': True, 'arquivos': sorted(arqs)})
            if u.path == '/api/modelo':
                with open(_dentro(q['arq']), encoding='utf-8-sig') as f:
                    return self._json({'ok': True, 'modelo': json.load(f)})
            if u.path == '/api/perfil':
                return self._json({'ok': True, **_num(api_perfil(q['nome']))})
            if u.path == '/api/perfis':
                return self._json({'ok': True, 'nomes': sorted(S.perfis_usuario(), key=str.lower) + lista_perfis(),
                                   'itens': perfis_agrupados(), 'grupos': [g for g, _ in GRUPOS]})
            if u.path == '/api/familias':
                return self._json({'ok': True, 'familias': [{'id': k, 'rotulo': v[0], 'campos': v[1], 'ri': v[2]}
                                                            for k, v in S.FAMILIAS.items()],
                                   'meus': S.perfis_usuario()})
            if u.path == '/api/lsf_recentes':
                return self._json({'ok': True, 'arquivos': _lsf_recentes()})
            if u.path == '/api/acos':
                from calcmetal.materiais import ACOS
                return self._json({'ok': True, 'acos': {k: v for k, v in ACOS.items()}})
            if u.path == '/relatorio_temp':
                # pagina do relatorio enviada pela janela propria (pywebview), aberta no navegador padrao
                dados = (ESTADO.get('relatorio_html') or '<p>Nenhum relatório gerado.</p>').encode('utf-8')
                self.send_response(200)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.send_header('Content-Security-Policy', CSP_RELATORIO)
                self.send_header('X-Content-Type-Options', 'nosniff')
                self.send_header('Cache-Control', 'no-store')
                self.send_header('Content-Length', str(len(dados)))
                self.end_headers()
                self.wfile.write(dados)
                return
            # arquivos estaticos
            nome ='index.html' if u.path in ('/', '') else u.path.lstrip('/')
            arq = os.path.realpath(os.path.join(WEB, nome))
            if not arq.startswith(os.path.realpath(WEB) + os.sep) or not os.path.isfile(arq):
                self.send_error(404); return
            dados = open(arq, 'rb').read()
            self.send_response(200)
            self.send_header('Content-Type', TIPOS_MIME.get(os.path.splitext(arq)[1], 'application/octet-stream'))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Length', str(len(dados)))
            self.end_headers()
            self.wfile.write(dados)
        except Exception as ex:
            self._erro(ex)

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        motivo = self._recusa(post=True)
        if motivo:
            return self._json({'ok': False, 'erro': motivo}, 403)
        try:
            n = int(self.headers.get('Content-Length', 0))
            corpo = json.loads(self.rfile.read(n).decode('utf-8')) if n else {}
            if u.path == '/api/recarregar':
                return self._json({'ok': True, 'recarregou': recarregar_motor(forcar=True)})
            if u.path in ('/api/calcular', '/api/otimizar', '/api/capacidade', '/api/paineis', '/api/vento_assistente',
                          '/api/ligacao', '/api/lista_material', '/api/dxf', '/api/cargas_vento'):
                recarregar_motor()             # .py do motor alterado no disco: recarrega antes de calcular
            if u.path == '/api/calcular':
                return self._json(api_calcular(corpo['modelo']))
            if u.path == '/api/vivo':
                with TRAVA:
                    base = corpo.get('versao_base')
                    if corpo.get('modelo') is not None and base is not None and int(base) != VIVO['versao']:
                        # controle otimista: quem publicou leu uma versao velha; rele e reaplica
                        return self._json({'ok': False, 'erro': 'conflito', 'conflito': True,
                                           'versao': VIVO['versao']}, 409)
                    if corpo.get('modelo') is not None:
                        VIVO['modelo'] = corpo['modelo']
                    if 'arq' in corpo:
                        VIVO['arq'] = corpo['arq']
                    VIVO['origem'] = corpo.get('origem', 'ui')
                    VIVO['calcular'] = bool(corpo.get('calcular'))
                    VIVO['versao'] += 1
                    v = VIVO['versao']
                return self._json({'ok': True, 'versao': v})
            if u.path == '/api/resultado':
                return self._json({'ok': True, **api_resultado(corpo['nome'], int(corpo.get('n', 21)))})
            if u.path == '/api/paineis':
                return self._json({'ok': True, **_num(api_paineis(corpo['modelo']))})
            if u.path == '/api/cargas_vento':
                return self._json({'ok': True, **_num(api_cargas_vento(corpo['modelo']))})
            if u.path == '/api/ligacao':
                return self._json({'ok': True, **_num(api_ligacao(corpo))})
            if u.path == '/api/ligacoes_auto':
                return self._json({'ok': True, **_num(api_ligacoes_auto(corpo.get('opcoes') or {}))})
            if u.path == '/api/lista_material':
                return self._json({'ok': True, **_num(api_lista_material(corpo['modelo'], corpo.get('opcoes') or {}))})
            if u.path == '/api/dxf':
                return self._json({'ok': True, **api_dxf(corpo['modelo'], corpo.get('opcoes') or {})})
            if u.path == '/api/capacidade':
                return self._json({'ok': True, **_num(api_capacidade(corpo))})
            if u.path == '/api/otimizar':
                return self._json({'ok': True, **_num(api_otimizar(corpo['modelo'], corpo.get('por_barra'),
                                                                   corpo.get('barras'), corpo.get('limite', 1.0)))})
            if u.path == '/api/trocar_perfil':
                return self._json({'ok': True, **_num(api_trocar(
                    corpo['barra'], corpo.get('filtro', 'mesmo_tipo'), bool(corpo.get('so_meus')),
                    corpo.get('h_max') or None, corpo.get('b_max') or None))})
            if u.path == '/api/salvar':
                nome = corpo['arq']
                if not nome.lower().endswith('.json'):
                    nome += '.json'
                c = _dentro(nome)
                os.makedirs(os.path.dirname(c), exist_ok=True)
                with open(c, 'w', encoding='utf-8') as f:
                    json.dump(corpo['modelo'], f, ensure_ascii=False, indent=1)
                return self._json({'ok': True, 'arq': nome})
            if u.path == '/api/importar_lsf':
                sys.path.insert(0, os.path.join(RAIZ, 'ferramentas'))
                import importar_lsf
                d, avisos = importar_lsf.importar(_caminho_lsf(corpo.get('caminho')))
                return self._json({'ok': True, 'modelo': d, 'avisos': d.get('avisos_importacao', [])})
            if u.path == '/api/combinacoes':
                return self._json({'ok': True, **_num(api_combinacoes(corpo['modelo']))})
            if u.path == '/api/vento_assistente':
                return self._json({'ok': True, **_num(api_vento_assistente(corpo['modelo'], corpo['cfg']))})
            if u.path == '/api/geometrias':
                out = {}
                for nome in corpo.get('nomes', [])[:500]:
                    try:
                        s = S.por_nome(nome)
                        out[nome] = {'geo': s.geometria, 'yc': s.yc, 'zc': s.zc}
                    except Exception as ex:  # perfil invalido: o desenho usa linha simples
                        out[nome] = {'erro': str(ex)}
                return self._json({'ok': True, 'geometrias': _num(out)})
            if u.path == '/api/perfil_previa':
                s = S.construir(corpo.get('nome') or 'prévia', corpo['familia'], corpo['dims'], corpo.get('ri'))
                return self._json({'ok': True, **_num(api_perfil(sec=s))})
            if u.path == '/api/perfil_salvar':
                s = S.salvar_perfil_usuario(corpo['nome'], corpo['familia'], corpo['dims'], corpo.get('ri'))
                _limpar_cache_fsm(s.nome)
                _SEC_TROCA.pop(s.nome, None)
                return self._json({'ok': True, 'nome': s.nome})
            if u.path == '/api/perfil_excluir':
                S.excluir_perfil_usuario(corpo['nome'])
                _SEC_TROCA.pop(corpo['nome'], None)
                _limpar_cache_fsm(corpo['nome'])
                return self._json({'ok': True})
            if u.path == '/api/gerar':
                tipos = {'galpao': geradores.galpao, 'trelica': geradores.trelica}
                if corpo.get('tipo') not in tipos:
                    raise ValueError(f"Tipo de gerador desconhecido: {corpo.get('tipo')} (use galpao ou trelica)")
                f = tipos[corpo['tipo']]
                return self._json({'ok': True, 'modelo': f(corpo.get('params', {}))})
            if u.path == '/api/relatorio_temp':
                html = corpo.get('html')
                if not isinstance(html, str) or len(html) > MAX_RELATORIO:
                    raise ValueError('Relatorio invalido')
                ESTADO['relatorio_html'] = html
                return self._json({'ok': True})
            if u.path == '/api/relatorio_salvar':
                # Mantida de proposito (Revisor interface-web Q-05), sem botao na interface: uso por script.
                # POST {"arq": "pasta/nome"} grava o relatorio TEXTO do ultimo calculo (ESTADO['res']['texto'])
                # em <arq>.txt dentro da pasta de modelos (_dentro). Sem calculo -> "Calcule o modelo primeiro".
                with TRAVA:
                    r = ESTADO['res']
                if r is None:
                    raise ValueError('Calcule o modelo primeiro')
                nome = str(corpo['arq'])
                if not nome.lower().endswith('.txt'):
                    nome = os.path.splitext(nome)[0] + '.txt'
                c = _dentro(nome)
                with open(c, 'w', encoding='utf-8') as f:
                    f.write(r['texto'])
                return self._json({'ok': True})
            self.send_error(404)
        except Exception as ex:
            self._erro(ex)


class Servidor(ThreadingHTTPServer):
    # No Windows, SO_REUSEADDR deixa um segundo servidor abrir a MESMA porta de outro ja em uso
    # (dois CalcMetal disputariam as conexoes). Sem ele, a porta ocupada da erro e tentamos a proxima.
    allow_reuse_address = os.name != 'nt'


def criar_servidor():
    """Abre o servidor na primeira porta livre a partir de PORTA. Devolve (servidor, url)."""
    # Se a porta padrao estiver ocupada por outro programa, tenta as seguintes.
    srv = None
    for porta in range(PORTA, PORTA + 20):
        try:
            srv = Servidor(('127.0.0.1', porta), Manipulador)
            break
        except OSError:
            continue
    if srv is None:
        raise SystemExit(f'Nenhuma porta livre entre {PORTA} e {PORTA + 19}.')
    url = f'http://127.0.0.1:{srv.server_address[1]}/'
    try:                                   # o servidor MCP (Claude) acha a interface por este arquivo
        with open(ARQ_URL, 'w', encoding='utf-8') as f:
            f.write(url)
    except OSError:
        pass
    return srv, url


def liberar_url(url):
    """Apaga .servidor_url ao encerrar (se ainda for desta instancia)."""
    try:
        if open(ARQ_URL, encoding='utf-8').read().strip() == url:
            os.remove(ARQ_URL)
    except OSError:
        pass


def main():
    recarregar_motor()                         # registra a data dos .py carregados
    srv, url = criar_servidor()
    print(f'CalcMetal rodando em {url}  (feche esta janela para encerrar)')
    if '--sem-navegador' not in sys.argv:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        liberar_url(url)


if __name__ == '__main__':
    main()
