"""Leitura do modelo em JSON (formato proprio do CalcMetal)."""
import json
from .modelo import Modelo, Material, LIVRE, ENGASTE, ARTICULADO, ROTULA
from . import secoes as S
from . import materiais

APOIOS = {'livre': LIVRE, 'engaste': ENGASTE, 'articulado': ARTICULADO,
          'rolete_z': (False, False, True, False, False, False)}
LIBS = {'nenhuma': LIVRE, 'rotula': ROTULA}


def _b6(v, tabela):
    if isinstance(v, str):
        return tabela[v.lower()]
    return tuple(bool(x) for x in v)


def carregar(caminho) -> Modelo:
    with open(caminho, encoding='utf-8-sig') as f:
        d = json.load(f)
    return de_dict(d)


def de_dict(d) -> Modelo:
    m = Modelo()
    m.caso_peso_proprio = d.get('peso_proprio', 'PP')
    for nome, p in d.get('materiais', {}).items():
        kw = {}
        for k, v in p.items():
            if k in ('tipo', 'caa', 'aco_armadura', 'aco_estribo'):
                kw[k] = str(v)
            else:
                kw[k] = float(v)
        m.materiais[nome] = Material(nome, **kw)
    for nome, p in d.get('secoes', {}).items():
        if p == 'auto' or p is None:
            m.secoes[nome] = S.por_nome(nome)
        else:
            m.secao(nome, p['A'], p['Iy'], p['Iz'], p['J'])
    for n in d['nos']:
        m.no(n['id'], n['x'], n['y'], n['z'], _b6(n.get('apoio', 'livre'), APOIOS),
             tuple(n.get('molas', (0,) * 6)))
        if n.get('travado'):                 # travamento lateral no no (terca, mao-francesa, escora)
            m.travados.add(n['id'])
        if n.get('travamento'):              # deslocamento impedido por elemento nao modelado: [X, Y, Z]
            m.nos[n['id']].travamento = tuple(bool(x) for x in n['travamento'])
    padrao_mat = d.get('material_padrao', 'Aco')
    padrao_conc = d.get('concreto_padrao', 'C25')
    padrao_aco = d.get('aco_padrao') or (padrao_mat if padrao_mat not in materiais.CONCRETOS else 'ASTM A572 GR50')
    suspeitos = {}
    for b in d['barras']:
        if b['secao'] not in m.secoes:
            m.secoes[b['secao']] = S.por_nome(b['secao'])
            if b['secao'] not in d.get('secoes', {}) and S.nome_suspeito(b['secao']):
                suspeitos[b['secao']] = []
        if b['secao'] in suspeitos:
            suspeitos[b['secao']].append(b['id'])
        sec_b = m.secoes[b['secao']]
        eh_conc = sec_b.tipo in ('CRet', 'CT', 'CCirc')
        if eh_conc and not b.get('material'):
            mat = padrao_conc
        else:
            mat = b.get('material', padrao_mat if not eh_conc else padrao_conc)
            # o aco pode ainda nao ter sido carregado (1a barra): sem isto a barra de concreto ficava com E e peso do aco
            if eh_conc and getattr(m.materiais.get(mat) or materiais.material(mat), 'tipo', 'aco') == 'aco':
                mat = padrao_conc
            elif not eh_conc and (mat in materiais.CONCRETOS or (mat in m.materiais and getattr(m.materiais[mat], 'tipo', 'aco') == 'concreto')):
                mat = padrao_aco
        if mat not in m.materiais:
            m.materiais[mat] = materiais.material(mat)
        br = m.barra(b['id'], b['ni'], b['nf'], b['secao'], mat, b.get('beta', 0.0),
                     _b6(b.get('lib_i', 'nenhuma'), LIBS), _b6(b.get('lib_f', 'nenhuma'), LIBS))
        br.dim = dict(d.get('flambagem_padrao', {}), **b.get('flambagem', {}))
        br.funcao = b.get('funcao')
        br.limite_flecha = b.get('limite_flecha')
        br.so_tracao = bool(b.get('so_tracao', False))
        br.armadura = dict(b.get('armadura') or {})
        br.mista = dict(b.get('mista') or {})
        br.auxiliar = bool(b.get('auxiliar', False))
    for c in d.get('cargas_nodais', []):
        m.carga_no(c['caso'], c['no'], *(c.get(k, 0.0) for k in ('Fx', 'Fy', 'Fz', 'Mx', 'My', 'Mz')))
    for c in d.get('cargas_barras', []):
        barras = c['barra'] if isinstance(c['barra'], list) else [c['barra']]
        for bid in barras:
            m.carga_barra(c['caso'], bid, c['q'], c.get('qf'), c.get('sistema', 'global'), c.get('a'), c.get('b'))
    # forcas concentradas no interior das barras: {"caso", "barra", "a" (m a partir de ni), "F": [Fx, Fy, Fz]}
    for c in d.get('cargas_pontuais', []):
        barras = c['barra'] if isinstance(c['barra'], list) else [c['barra']]
        for bid in barras:
            m.carga_pontual(c['caso'], bid, c['a'], c['F'], c.get('sistema', 'global'))
    # cargas moveis (trem-tipo): geram um caso por posicao, mutuamente exclusivos (mesmo grupo)
    if d.get('cargas_moveis'):
        from . import moveis
        moveis.aplicar(m, d)
    m.avisos_perfis = []
    for nome, ids in suspeitos.items():
        sec = m.secoes[nome]
        m.avisos_perfis.append(
            f'Perfil "{nome}" (barras {", ".join(map(str, ids[:12]))}{"..." if len(ids) > 12 else ""}) nao existe em '
            f'"Meus perfis" nem no catalogo: foi interpretado pelo nome como {sec.tipo} '
            f'{" x ".join(f"{v * 1000:g}" for v in sec.dims)} mm. Se o perfil foi renomeado, reatribua as barras.')
    # paineis de carga (kN/m2 num poligono plano) -> cargas lineares nas barras receptoras
    from . import paineis
    paineis.aplicar(m, d)
    m.acoes = dict(d.get('acoes', {}))
    m.acoes.update(getattr(m, 'acoes_moveis', {}))
    m.opcoes_analise = dict(d.get('analise', {}))
    if 'vento' in d:
        from . import vento
        if d['vento'].get('modo') == 'paineis':      # vento pelos paineis de carga (paredes e aguas)
            camadas = {int(b['id']): b.get('camada') for b in d.get('barras', [])}
            casos_v, m.info_vento = vento.aplicar_paineis(m, d['vento'], d.get('paineis') or [], camadas)
        else:
            casos_v, m.info_vento = vento.aplicar_portico(m, d['vento'])
        m.acoes.update(casos_v)
    # combinacoes do usuario: fatores de casos que nao existem mais (ex.: cargas apagadas) sao ignorados
    # com aviso, e combinacoes que ficam vazias saem (antes o modelo ficava invalido)
    existentes = set(m.casos)
    m.avisos_combinacoes = []
    for nome, f in d.get('combinacoes', {}).items():
        f = dict(f)
        tipo = f.pop('_tipo', 'ELS_rara' if nome.upper().startswith('ELS') else 'ELU')
        faltam = [c for c in f if c not in existentes]
        if faltam:
            f = {c: v for c, v in f.items() if c in existentes}
            m.avisos_combinacoes.append(f'Combinacao "{nome}": caso(s) {", ".join(faltam)} sem cargas no modelo - '
                                        + ('ignorado(s)' if f else 'combinacao descartada'))
        if f:
            m.combinacao(nome, tipo, **f)
    g = d.get('gerar_combinacoes', False)
    if g:
        # as combinacoes manuais continuam valendo junto com as automaticas (tambem com
        # gerar_combinacoes = true); manual com o mesmo nome de uma automatica prevalece
        manuais = {n: (dict(m.combinacoes[n]), m.tipo_combinacao.get(n, 'ELU')) for n in m.combinacoes}
        m.gerar_combinacoes('ELS' if g == 'ELS' else None)
        for n, (f, tipo) in manuais.items():
            m.combinacoes[n] = f; m.tipo_combinacao[n] = tipo
        # combinacoes automaticas desativadas pelo usuario (identificadas pela expressao, nao pelo nome)
        desat = set(d.get('combinacoes_desativadas', []))
        if desat:
            from .acoes import chave
            for nome in [n for n in m.combinacoes if n not in manuais]:
                if chave(m.combinacoes[nome]) in desat:
                    del m.combinacoes[nome]; m.tipo_combinacao.pop(nome, None)
            if not any(m.tipo_combinacao.get(n, 'ELU') == 'ELU' for n in m.combinacoes):
                raise ValueError('Todas as combinações ELU foram desativadas: reative pelo menos uma na aba Ações.')
    m.eixos_ref = d.get('eixos') or {}           # eixos de referencia da interface: dao nome aos eixos das pranchas
    return m
