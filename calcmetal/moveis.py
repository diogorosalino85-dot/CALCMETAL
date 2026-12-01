"""
Cargas moveis (trem-tipo: rodas de ponte rolante, talha, veiculo) percorrendo um caminho de barras.

Formato no JSON do modelo:
  "cargas_moveis": [{"nome": "PR", "barras": [10, 11, 12],
                     "cargas": [{"F": [0, 0, -50], "d": 0.0}, {"F": [0, 0, -50], "d": 3.2}],
                     "passo": 0.5, "sistema": "global", "dois_sentidos": null,
                     "acao": {"natureza": "variavel", "categoria": "viga_rolamento"}}]

  - barras: caminho continuo (cada barra compartilha um no com a seguinte), na ordem do percurso.
  - cargas: forcas concentradas (kN) do trem-tipo; d = distancia (m) de cada roda a primeira, no sentido
    do percurso.
  - passo: deslocamento do trem entre posicoes (m). Padrao: o maior entre 0,25 m e 1/20 do caminho.
  - dois_sentidos: percorre tambem no sentido contrario (padrao: so quando o trem nao e simetrico).
  - acao: classificacao dos casos gerados (padrao variavel / viga_rolamento).

Cada posicao vira um caso de carga "<nome>@<posicao>" com o mesmo grupo (mutuamente exclusivos): as
combinacoes automaticas pegam uma posicao por vez e a envoltoria cobre todas. Rodas fora do caminho
(entrando ou saindo) sao ignoradas.

Ponte rolante (NBR 8800 Anexo B), bloco opcional "ponte" na carga movel:
  "ponte": {"comando": "cabine" | "controle_remoto" | "botoeira",
            "carga_icada": 100, "peso_trole": 15, "peso_ponte": 80, "trilhos": 2, "impacto": null}
  - cargas (rodas): cargas verticais maximas das rodas SEM impacto, sistema global (Fz).
  - impacto: 25 % (cabine ou controle remoto) ou 10 % (botoeira) sobre Fz das rodas; "impacto" (fracao)
    sobrepoe o valor do comando.
  - transversal (total da ponte) = maior de 10 % (carga icada + trole), 5 % (carga icada + ponte + trole)
    e 15 % da carga icada (so cabine ou controle remoto). Divide-se pelos "trilhos" (padrao 2: esta carga
    movel representa um trilho) e igualmente entre as rodas do trem; horizontal e perpendicular ao caminho.
  - longitudinal = 10 % da carga vertical de cada roda (sem impacto), na direcao do caminho. Simplificacao
    a favor da seguranca: todas as rodas tratadas como motrizes/freadas.
  - peso_ponte = peso da ponte SEM o trole (em kN).
  Cada posicao gera variantes do mesmo grupo: "<nome>@s" (vertical + impacto), "<nome>@s T+" / "T-"
  (+ transversal nos dois sentidos) e "<nome>@s L+" / "L-" (+ longitudinal). Transversal e longitudinal nao
  se somam entre si. As forcas ficam no eixo da barra (a torcao pela altura do trilho nao e considerada).
  Com "ponte", as posicoes por sentido ficam limitadas a MAX_POSICOES_PONTE (5 casos por posicao).
"""
from __future__ import annotations
import math

MAX_POSICOES = 80
MAX_POSICOES_PONTE = 40
IMPACTO = {'cabine': 0.25, 'controle_remoto': 0.25, 'botoeira': 0.10}


def parametros_ponte(p, n_rodas):
    """Valida o bloco "ponte" e devolve dict(impacto, HT_total, HT_roda, comando)."""
    if not isinstance(p, dict):
        raise ValueError('carga movel: o bloco "ponte" deve ser um objeto')
    comando = str(p.get('comando') or 'cabine').lower().replace(' ', '_')
    if comando not in IMPACTO:
        raise ValueError(f'ponte rolante: comando "{comando}" invalido (use {", ".join(IMPACTO)})')
    Q = float(p.get('carga_icada') or 0.0)
    Pt = float(p.get('peso_trole') or 0.0)
    Pp = float(p.get('peso_ponte') or 0.0)
    if Q <= 0:
        raise ValueError('ponte rolante: informe "carga_icada" (kN) maior que zero')
    if Pt < 0 or Pp < 0:
        raise ValueError('ponte rolante: pesos do trole e da ponte nao podem ser negativos')
    trilhos = int(p.get('trilhos') or 2)
    if trilhos < 1:
        raise ValueError('ponte rolante: "trilhos" deve ser 1 ou mais')
    imp = p.get('impacto')
    imp = IMPACTO[comando] if imp is None else float(imp)
    HT = max(0.10 * (Q + Pt), 0.05 * (Q + Pt + Pp), 0.15 * Q if comando != 'botoeira' else 0.0)
    return dict(comando=comando, impacto=imp, HT_total=HT, HT_roda=HT / trilhos / max(n_rodas, 1),
                trilhos=trilhos)


def _direcoes(m, bid):
    """Versores horizontais (longitudinal no sentido ni->nf, transversal) da barra."""
    b = m.barras[bid]
    a, c = m.nos[b.ni], m.nos[b.nf]
    t = (c.x - a.x, c.y - a.y, c.z - a.z)
    L = math.sqrt(sum(v * v for v in t))
    t = tuple(v / L for v in t)
    h = math.hypot(t[0], t[1])
    if h < 1e-6:
        raise ValueError(f'ponte rolante: barra {bid} do caminho e vertical')
    return (t[0] / h, t[1] / h, 0.0), (-t[1] / h, t[0] / h, 0.0)


def caminho(m, barras):
    """Lista [(barra, L, invertida)] na ordem do percurso; ValueError se o caminho nao for continuo."""
    ids = [int(b) for b in barras]
    falta = [b for b in ids if b not in m.barras]
    if falta:
        raise ValueError(f'carga movel: barra(s) {falta} nao existem')
    if not ids:
        raise ValueError('carga movel: informe as barras do caminho')
    out = []
    no_atual = None
    for k, bid in enumerate(ids):
        b = m.barras[bid]
        a, c = m.nos[b.ni], m.nos[b.nf]
        L = math.dist((a.x, a.y, a.z), (c.x, c.y, c.z))
        if k == 0:
            if len(ids) > 1:
                prox = m.barras[ids[1]]
                inv = b.ni in (prox.ni, prox.nf)          # o caminho segue pelo no final da 1a barra
                inv = inv and b.nf not in (prox.ni, prox.nf)
            else:
                inv = False
        else:
            if b.ni == no_atual:
                inv = False
            elif b.nf == no_atual:
                inv = True
            else:
                raise ValueError(f'carga movel: a barra {bid} nao continua o caminho (no {no_atual})')
        out.append((bid, L, inv))
        no_atual = b.ni if inv else b.nf
    return out


PASSO_MIN = 0.01         # m


def posicoes(cm, S, maximo=MAX_POSICOES):
    rodas = cm.get('cargas') or []
    if not rodas:
        raise ValueError(f'carga movel {cm.get("nome", "")}: sem cargas (rodas)')
    dmax = max(float(r.get('d', 0.0)) for r in rodas)
    passo = float(cm.get('passo') or max(0.25, S / 20))
    if passo < PASSO_MIN:          # nomes "<nome>@<s:+.2f>" colidiriam e as cargas somariam (Revisor cargas Q-04)
        raise ValueError(f'carga movel {cm.get("nome", "")}: passo {passo:g} m menor que o minimo de {PASSO_MIN:g} m')
    n = int(math.floor((S + dmax) / passo + 1e-9)) + 1
    if n > maximo:
        passo = (S + dmax) / (maximo - 1)
        n = maximo
    return [-dmax + i * passo for i in range(n)], passo


def aplicar(m, d):
    """Gera os casos de cada carga movel em m (cargas concentradas) e m.acoes_moveis."""
    m.acoes_moveis = {}
    m.info_moveis = []
    m.avisos_moveis = []
    vistos = set()
    for k, cm in enumerate(d.get('cargas_moveis') or []):
        nome = str(cm.get('nome') or f'MOV{k + 1}')
        if nome in vistos:                   # Revisor cargas Q-04: casos iguais somariam as cargas
            raise ValueError(f'carga movel: nome "{nome}" repetido; use um nome diferente para cada carga movel')
        vistos.add(nome)
        if any(str(c).startswith(f'{nome}@') for c in m.casos):
            raise ValueError(f'carga movel {nome}: ja existe caso de carga com o nome "{nome}@...": troque o nome')
        cam = caminho(m, cm.get('barras') or [])
        S = sum(L for _, L, _ in cam)
        rodas = [(tuple(float(v) for v in r['F']), float(r.get('d', 0.0))) for r in cm.get('cargas') or []]
        simetrico = sorted(rodas, key=lambda r: r[1]) == sorted(
            [(F, max(x for _, x in rodas) - x) for F, x in rodas], key=lambda r: r[1])
        sentidos = [1]
        dois = cm.get('dois_sentidos')
        if dois or (dois is None and not simetrico):
            sentidos.append(-1)
        acao = dict(cm.get('acao') or {'natureza': 'variavel', 'categoria': 'viga_rolamento'})
        acao['grupo'] = acao.get('grupo') or nome
        sistema = cm.get('sistema', 'global')
        pr = None
        if cm.get('ponte') is not None:
            if sistema != 'global':
                raise ValueError(f'carga movel {nome}: com "ponte", as rodas devem estar no sistema global')
            pr = parametros_ponte(cm['ponte'], len(rodas))
        elif acao.get('categoria') == 'viga_rolamento':
            m.avisos_moveis.append(
                f'Carga movel "{nome}" (viga de rolamento) sem bloco "ponte": impacto vertical, forca transversal '
                f'e longitudinal (NBR 8800 Anexo B) nao foram geradas. Informe comando, carga icada e pesos do '
                f'trole e da ponte, ou inclua essas forcas nas rodas.')
        pos, passo = posicoes(cm, S, MAX_POSICOES_PONTE if pr else MAX_POSICOES)
        dirs = {bid: _direcoes(m, bid) for bid, _, _ in cam} if pr else {}
        casos = []
        for sent in sentidos:
            for s0 in pos:
                caso = f'{nome}@{s0:+.2f}' + ('' if sent == 1 else ' inv')
                no_caminho = []                     # (barra, a, F) de cada roda dentro do caminho
                for F, dr in rodas:
                    s = s0 + dr if sent == 1 else S - (s0 + dr)
                    if s < -1e-9 or s > S + 1e-9:
                        continue
                    acc = 0.0
                    for bid, L, inv in cam:
                        if s <= acc + L + 1e-9:
                            t = min(L, max(0.0, s - acc))
                            no_caminho.append((bid, L - t if inv else t, F))
                            break
                        acc += L
                if not no_caminho:
                    continue
                if not pr:
                    for bid, a, F in no_caminho:
                        m.carga_pontual(caso, bid, a, F, sistema)
                    casos.append(caso)
                    m.acoes_moveis[caso] = dict(acao)
                    continue
                variantes = {caso: None, caso + ' T+': ('T', 1), caso + ' T-': ('T', -1),
                             caso + ' L+': ('L', 1), caso + ' L-': ('L', -1)}
                for cv, hz in variantes.items():
                    for bid, a, F in no_caminho:
                        Fv = (F[0], F[1], F[2] * (1 + pr['impacto']))
                        if hz:
                            tg, tr = dirs[bid]
                            if hz[0] == 'T':
                                H, u = pr['HT_roda'], tr
                            else:
                                H, u = 0.10 * abs(F[2]), tg
                            Fv = tuple(Fv[i] + hz[1] * H * u[i] for i in range(3))
                        m.carga_pontual(cv, bid, a, Fv, 'global')
                    casos.append(cv)
                    m.acoes_moveis[cv] = dict(acao)
        info = dict(nome=nome, comprimento=S, passo=passo, n_casos=len(casos),
                    sentidos=len(sentidos), barras=[b for b, _, _ in cam])
        if pr:
            info['ponte'] = pr
        m.info_moveis.append(info)
