"""
Lista unica do que falta resolver no projeto: junta o que estava espalhado no resultado das barras, nas ligacoes, nos
apoios e emendas e na lista de material. Cada item diz onde resolver:
  {'nivel': 'ruim' | 'atencao' | 'fora', 'titulo', 'texto', 'barras': [ids], 'nos': [ids], 'acao', 'campo'}
  ruim = nao atende; atencao = falta um dado ou uma decisao do usuario; fora = o programa nao verifica.
  acao = janela da interface que resolve (ou None); campo = campo a focar nela.
"""
from __future__ import annotations
import re

GENERICO = 'Ligações, chapas de base e chumbadores'      # trocado pelos itens de cada ligacao
ORDEM = {'ruim': 0, 'atencao': 1, 'fora': 2}
NUM = re.compile(r'\d+(?:[.,]\d+)?')
FORA_DO_PLANO = 'flexao fora do plano ate'


def _br(v, d=2):
    return f'{v:.{d}f}'.replace('.', ',')


def _agrupar(pares):
    """[(texto, id)] -> [(texto com o maior valor, ids)]: o mesmo aviso com numeros diferentes vira uma linha."""
    g = {}
    for t, i in pares:
        g.setdefault(NUM.sub('#', t), []).append((t, i))
    maior = lambda t: max((float(x.replace(',', '.')) for x in NUM.findall(t)), default=0.0)
    return [(max((t for t, _ in v), key=maior), sorted({i for _, i in v})) for v in g.values()]


def listar(r, solda=None, lm=None):
    """r: calcular.executar; solda: detalhamento.do_calculo (None se falhou); lm: lista de material com a solda."""
    out = []

    def item(nivel, titulo, texto, barras=(), nos=(), acao=None, campo=None):
        out.append(dict(nivel=nivel, titulo=titulo, texto=texto, barras=sorted(barras), nos=sorted(nos), acao=acao, campo=campo))

    uso = lambda d: max(d['razao'], d['els']['razao'] if d.get('els') else 0.0)
    ruins = [b for b, d in r['dim'].items() if d.get('erro') or uso(d) > 1.0]
    if ruins:
        item('ruim', f'{len(ruins)} barra(s) não passam', 'Troque o perfil, o vão ou o travamento.', ruins)
    for p in r['pendencias']:
        if p['titulo'] != GENERICO or solda is None:
            item(p['nivel'], p['titulo'], p['texto'], p['barras'])

    if solda:
        _ligacoes(item, solda)
        _apoios(item, solda)
    longas = [k for k in (lm or {}).get('marcas', []) if k.get('emenda')]
    if longas:
        item('atencao', 'Peças maiores que a barra comercial',
             f'{", ".join(k["marca"] for k in longas)}: até {_br(max(k["L"] for k in longas))} m, barra de {_br(lm["comprimento_barra"], 0)} m. '
             'Defina a emenda ou compre no comprimento.', [b for k in longas for b in k['barras']], acao='lista-material')
    fora = r['an'].m.casos_fora if r.get('an') else []
    if fora:
        item('ruim', 'Carga fora do cálculo', f'Caso(s) sem nenhuma combinação: {", ".join(fora)}. O cálculo ignorou essas cargas. '
             'Inclua o caso nas combinações, na aba Ações.')
    return sorted(out, key=lambda p: ORDEM[p['nivel']])


def _ligacoes(item, solda):
    ligs = solda['ligacoes']
    ruins = [g for g in ligs if g['status'] in ('nao atende', 'nao cabe')]
    if ruins:
        item('ruim', f'{len(ruins)} solda(s) não atendem', 'O cordão não resiste ou não cabe. Aumente a perna ou use chapa de ligação.',
             {g['barra'] for g in ruins}, {g['no'] for g in ruins}, 'ligacoes-soldadas')
    for t, bs in _agrupar((a, g['barra']) for g in ligs if g not in ruins for a in g['avisos']):
        if t.startswith('momento no plano'):                 # ja esta na conta da solda
            continue
        if t.startswith(FORA_DO_PLANO):
            item('atencao', 'Solda: flexão fora do plano',
                 f'Até {NUM.search(t).group().replace(".", ",")} kN·m, não incluídos na solda.', bs, acao='ligacoes-soldadas')
        else:
            item('atencao', 'Solda', t[0].upper() + t[1:] + '.', bs, acao='ligacoes-soldadas')
    feitos = {n for x in solda.get('apoios_det') or [] if x['ativo'] for n in x['nos']}
    for t, nos in _agrupar((a, n['no']) for n in solda['nos'] if n['no'] not in feitos for a in n['avisos']):
        item('atencao', 'Nó', t[0].upper() + t[1:] + '.', nos=nos, acao='ligacoes-soldadas')


def _apoios(item, solda):
    det, obs, pend = solda.get('apoios_det') or [], {}, {}
    for x in det:
        nome = f'{x["marca"]} ({x["local"].lower()})' if x['ativo'] else x['local']
        if not x['ativo']:
            item('atencao', f'{x["local"]} sem detalhe', f'{x["n"]} de {x["perfil"]}. '
                 + ('Marque e preencha o detalhe.' if x['tipo'] else 'O programa não tem este detalhe: dimensione à parte.'),
                 nos=x['nos'], acao='apoios-emendas' if x['tipo'] else None, campo=f'ae-{x["tipo"]}-ativo' if x['tipo'] else None)
            continue
        if x['fora']:
            item('ruim', f'{nome}: fora do alcance do método', '; '.join(x['fora']) + '.', nos=x['nos'], acao='apoios-emendas', campo=f'ae-{x["tipo"]}-ativo')
        elif not x['ok']:
            pior = max(x['verificacoes'], key=lambda v: v['razao'])
            item('ruim', f'{nome}: não atende', f'{pior["nome"]}, {pior["razao"] * 100:.0f}%.', nos=x['nos'], acao='apoios-emendas', campo=f'ae-{x["tipo"]}-ativo')
        for t in x['pendencias']:
            pend.setdefault((t, x['tipo'], 'fck_ok' if t.startswith('fck') else 'fabricante_ok'), []).append(x)
        for t in x['obs']:
            if 'não verificad' in t or 'conferir' in t:
                obs.setdefault(t, []).append(x)
    juntos = {}                                              # o mesmo fck em base e borda e uma pendencia so
    for (t, tipo, campo), xs in pend.items():
        q = juntos.setdefault(t, {'campo': f'ae-{tipo}-{campo}', 'xs': []})
        q['xs'] += xs
    for t, q in juntos.items():
        item('atencao', ', '.join(x['marca'] for x in q['xs']), (t if t.startswith('fck') else t[0].upper() + t[1:]) + '.', nos={n for x in q['xs'] for n in x['nos']},
             acao='apoios-emendas', campo=q['campo'])
    for t, xs in obs.items():
        item('fora', ', '.join(x['marca'] for x in xs), t[0].upper() + t[1:] + '.', nos={n for x in xs for n in x['nos']})
