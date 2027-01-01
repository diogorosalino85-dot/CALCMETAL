"""
O que o calculo NAO verificou ou verificou com valor suposto. Vai no resumo do resultado e no relatorio, para
que "OK" nao seja lido como "estrutura aprovada".
Cada item: {'nivel': 'atencao' | 'fora', 'titulo', 'texto', 'barras': [ids]}.
  atencao = depende de um dado que o usuario pode informar; fora = o programa nao verifica aqui.
"""
from __future__ import annotations

M_NEG_MIN = 0.10          # momento negativo relevante: acima de 10 % da resistencia


def _mm(v):
    return f'{v * 1000:.0f} mm'


def listar(m, dim):
    out = []

    def item(nivel, titulo, texto, barras=()):
        out.append(dict(nivel=nivel, titulo=titulo, texto=texto, barras=sorted(barras)))
    d_ok = {b: d for b, d in dim.items() if not d.get('erro')}
    esm = {b: d.get('esmagamento') for b, d in d_ok.items() if d.get('esmagamento')}

    # ---- pilar de concreto abaixo da dimensao minima da norma
    grupos = {}
    for b, d in d_ok.items():
        c = d.get('concreto') or {}
        if c.get('tipo_elem') == 'pilar' and c.get('gama_n', 1.0) > 1.0 and min(c['b_mm'], c['h_mm']) >= 140.0 - 1e-6:
            grupos.setdefault((min(c['b_mm'], c['h_mm']), c['gama_n']), []).append(b)
    for (lado, gn), bs in sorted(grupos.items()):
        item('atencao', f'Pilar de {lado / 10:g} cm: esforços aumentados em {(gn - 1) * 100:.0f}%'.replace('.', ','),
             'A seção está fora da dimensão mínima da norma (19 cm, NBR 6118 13.2.3). O aumento (γn = '
             + f'{gn:.2f}'.replace('.', ',') + ') já está incluído no resultado.', bs)
    pp = m.acoes.get(m.caso_peso_proprio) or {}
    if pp.get('categoria') == 'metalica' and 'gama' not in pp and m.acao_peso_proprio()['categoria'] != 'metalica':
        item('atencao', 'Peso próprio classificado como estrutura metálica',
             'O modelo tem concreto, e o coeficiente usado foi 1,25. Para concreto moldado no local é 1,35 (NBR 8681, '
             'Tabela 1): troque a categoria do peso próprio na aba Ações.')

    # ---- depende de dado do usuario
    conf = {b: e for b, e in esm.items() if isinstance(e, dict) and e.get('conferir')}
    if conf:
        c = max(e['c_min'] for e in conf.values())
        item('atencao', 'Largura do apoio não informada',
             f'Com os 20 mm supostos a alma esmaga no apoio (NBR 14762 Anexo D). Estas barras precisam de até {_mm(c)} de '
             'apoio. Informe a largura real em Propriedades > Avançado, ou 0 se a ligação for pela alma.', conf)
    sup = [b for b, e in esm.items() if isinstance(e, dict) and e['origem'] == 'adotado' and b not in conf and e['razao'] <= 1]
    if sup:
        item('atencao', 'Apoio de 20 mm suposto',
             'A alma passa mesmo com o apoio mínimo da norma (20 mm). Confira se o apoio real não é menor.', sup)
    nao = [b for b, e in esm.items() if isinstance(e, dict) and e['origem'] == 'adotado' and e['razao'] > 1 and b not in conf]
    if nao:
        item('atencao', 'Alma não resiste à reação do apoio',
             'Nem com 150 mm de apoio a alma passa (NBR 14762 Anexo D). Se a viga é ligada pela alma, informe largura do '
             'apoio = 0 em Propriedades > Avançado; senão, preveja enrijecedor.', nao)
    neg = []
    for b, d in d_ok.items():
        c = d.get('comp') or {}
        if d.get('M_neg') and not c.get('Lb_inf') and c.get('Lb') and c['Lb'] < d['L'] * 1.5 and d.get('MyRd'):
            explicito = 'Lb' in (m.barras[b].dim or {}) or 'Lz' in (m.barras[b].dim or {}) or c.get('L_trav')
            if explicito and d['M_neg'] > M_NEG_MIN * min(v['MRd'] for v in d['MyRd'].values()):
                neg.append(b)
    if neg:
        item('atencao', 'Momento negativo com a mesa inferior comprimida',
             'O Lb informado foi usado nas duas mesas. Se a chapa ou a laje trava só a mesa de cima, informe o "Lb mesa '
             'inferior" em Propriedades > Avançado.', neg)

    # ---- fora do que o programa verifica
    metal = [b for b, d in d_ok.items() if d['norma'] in ('NBR 14762', 'NBR 8800')]
    if metal:
        item('fora', 'Ligações, chapas de base e chumbadores',
             'Não entram no OK das barras. Verifique em Ferramentas ou à parte.')
    fora = [b for b, e in esm.items() if e == 'fora']
    if fora:
        item('fora', 'Esmagamento da alma fora das tabelas',
             'O Anexo D da NBR 14762 não cobre este perfil ou caso (tubo, caixa, h/t > 200). Preveja enrijecedor ou '
             'verifique à parte.', fora)
    soltas = {c.barra for c in m.cargas_pont if c.barra in d_ok and d_ok[c.barra]['norma'] == 'NBR 14762'}
    if soltas:
        item('fora', 'Força concentrada no meio da barra',
             'O esmagamento da alma sob a força não foi verificado: o modelo não diz a largura em que ela atua.', soltas)
    lam = [b for b, d in d_ok.items() if d['norma'] == 'NBR 8800' and d.get('funcao') not in
           ('pilar', 'pilar_andar', 'pilar_fechamento', 'diagonal', 'tirante')]
    if lam:
        item('fora', 'Força concentrada na alma de laminados e soldados',
             'Escoamento e enrugamento local da alma e flambagem lateral da alma (NBR 8800 5.7) não são verificados.', lam)
    piso = [b for b, d in d_ok.items() if d.get('funcao') == 'viga_piso' or d['norma'] == 'NBR 8800 (Mista)']
    if piso:
        item('fora', 'Vibração do piso', 'A flecha não garante conforto. Verifique a frequência natural do piso.', piso)
    tor = []
    for b, d in d_ok.items():
        if d['norma'] in ('NBR 14762', 'NBR 8800') and any(
                abs(v[4].get('T', 0)) > 0.05 * max(abs(v[4].get('My', 0)), 0.2) for v in d['por_verif'].values() if len(v) > 4):
            tor.append(b)
    if tor:
        item('fora', 'Torção', 'Há momento de torção nestas barras e ele não entra na verificação das tensões.', tor)
    sem = [b for b, d in d_ok.items() if not d.get('els') and d.get('funcao') not in ('diagonal', 'tirante')]
    if sem:
        item('fora', 'Flecha não verificada', 'Limite de flecha 0 ou modelo sem combinação de serviço (ELS).', sem)
    return out


def texto(lista, maximo=20):
    """Linhas para o relatorio em texto."""
    out = []
    for p in lista:
        b = p['barras']
        ids = f' [barras {", ".join(map(str, b[:maximo]))}{"..." if len(b) > maximo else ""}]' if b else ''
        out.append(f'  {"!" if p["nivel"] == "atencao" else "-"} {p["titulo"]}: {p["texto"]}{ids}')
    return out
