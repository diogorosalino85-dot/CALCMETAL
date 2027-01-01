"""
CalcMetal - calcula um modelo JSON e gera relatorio.

uso:  python calcular.py exemplos\\portico_galpao.json [--detalhado]
Gera <modelo>_resultado.txt, <modelo>_envoltoria.csv e <modelo>_materiais.csv ao lado do arquivo.
"""
import sys, os, csv, math
import numpy as np
from calcmetal import Analise, ErroAnalise
from calcmetal.arquivo import carregar
from calcmetal.acoes import ErroAcoes
from calcmetal.vento import ErroVento, relatorio as rel_vento

F = lambda v: f'{v:10.3f}'
COMP = ('N', 'Vy', 'Vz', 'T', 'My', 'Mz')


def comprimento(m, b):
    a, c = m.nos[b.ni], m.nos[b.nf]
    return math.dist((a.x, a.y, a.z), (c.x, c.y, c.z))


def massa_linear(s):
    return s.massa if s.massa else s.A * 7850.0


def main(caminho, detalhado=False):
    try:
        m = carregar(caminho)
    except (ErroAnalise, ErroAcoes, ErroVento, ValueError) as ex:
        print('ERRO:', ex); return 1
    base = os.path.splitext(caminho)[0]
    r = executar(m, os.path.basename(caminho), base, detalhado)
    if r.get('erro'):
        print(r.get('texto', '')); print('ERRO:', r['erro']); return 1
    print(r['texto'])
    print(f'\nArquivos: {base}_resultado.txt | _envoltoria.csv | _materiais.csv | _dimensionamento.csv | _lista_material.csv')
    return 0


def executar(m, nome='modelo', base=None, detalhado=False):
    """Analisa, dimensiona e monta o relatorio. Retorna dict com texto, analise, combinacoes,
    envoltorias e dimensionamento. Se base for dado, grava os arquivos de saida."""
    from calcmetal import progresso
    progresso.etapa('Montando a estrutura')
    try:
        an = Analise(m)
    except (ErroAnalise, ErroAcoes, ErroVento, ValueError) as ex:
        return {'erro': str(ex), 'mecanismo': getattr(ex, 'mecanismo', None)}
    L = []; p = L.append
    p('CALCMETAL - RELATORIO DE ANALISE E DIMENSIONAMENTO')
    p(f'Modelo: {nome}')
    p(f'Nos: {len(m.nos)}   Barras: {len(m.barras)}   Casos: {len(m.casos)}   Combinacoes: {len(m.combinacoes)}')
    p('Unidades: kN, m, kN.m  |  deslocamentos e flechas em mm  |  pesos em kg')
    for a in an.avisos:
        p('AVISO: ' + a)

    # ------------------------------------------------------------------ perfis e pesos
    p(''); p('PERFIS')
    p(f'  {"perfil":28s} {"A cm2":>8s} {"Iy cm4":>10s} {"Iz cm4":>9s} {"J cm4":>8s} {"Cw cm6":>10s} {"kg/m":>7s} {"kN/m":>7s}  origem')
    for s in m.secoes.values():
        ml = massa_linear(s)
        p(f'  {s.nome[:28]:28s} {s.A*1e4:8.3f} {s.Iy*1e8:10.2f} {s.Iz*1e8:9.2f} {s.J*1e8:8.3f} {s.Cw*1e12:10.1f}'
          f' {ml:7.2f} {ml*9.80665/1000:7.4f}  {s.fonte}' + (f' alpha={s.alpha:.1f}' if s.alpha else ''))
    if getattr(m, 'info_paineis', None):
        p(''); p('PAINEIS DE CARGA (carga por area distribuida nas barras receptoras por faixa de influencia)')
        for pi in m.info_paineis:
            p(f'  painel {pi["id"]} {pi["nome"]}: area {pi["area"]:.3f} m2 (projecao horizontal {pi["area_projetada"]:.3f} m2, '
              f'inclinacao {pi["inclinacao"]:.1f} graus); {len(pi["receptoras"])} barras receptoras')
            for c in pi['cargas']:
                p(f'    {c["caso"]:12s} {c["valor"]:8.4f} kN/m2 {c["direcao"]:6s} area {c["area_tipo"]:9s}'
                  f' total {c["total_esperado"]:9.3f} kN  distribuido {c["total_distribuido"]:9.3f} kN')
    p(''); p('BARRAS')
    p('  barra   ni   nf  perfil                       material        L (m)   peso (kg)')
    resumo = {}
    reais = m.sem_auxiliares()
    for b in reais.barras.values():
        s = m.secoes[b.secao]; Lb = comprimento(m, b); kg = Lb * massa_linear(s)
        p(f'  {b.id:5d} {b.ni:4d} {b.nf:4d}  {b.secao[:28]:28s} {b.material[:14]:14s} {Lb:7.3f}  {kg:10.2f}')
        r = resumo.setdefault((b.secao, b.material), [0, 0.0, 0.0, massa_linear(s)])
        r[0] += 1; r[1] += Lb; r[2] += kg
    p(''); p('RESUMO DE MATERIAIS')
    p('  perfil                       material        qtd   compr. (m)    kg/m    peso (kg)')
    tot = 0.0
    for (sec, mat), (q, Lt, kg, ml) in sorted(resumo.items(), key=lambda x: -x[1][2]):
        p(f'  {sec[:28]:28s} {mat[:14]:14s} {q:4d}   {Lt:10.2f}  {ml:7.2f}   {kg:10.2f}')
        tot += kg
    p(f'  {"TOTAL":28s} {"":14s} {len(reais.barras):4d}   {sum(r[1] for r in resumo.values()):10.2f}  {"":7s}   {tot:10.2f}'
      f'   ({tot*9.80665/1000:.2f} kN)')
    from calcmetal import lista_material as LM
    lm = LM.lista(reais)
    p(''); L.extend(LM.texto(lm))
    if getattr(m, 'info_moveis', None):
        p(''); p('CARGAS MOVEIS (trem-tipo)')
        for i in m.info_moveis:
            p(f'  {i["nome"]}: caminho {i["comprimento"]:.2f} m (barras {", ".join(map(str, i["barras"]))}), passo '
              f'{i["passo"]:.3f} m, {i["n_casos"]} posicoes (casos), {i["sentidos"]} sentido(s)')
            if i.get('ponte'):
                pr = i['ponte']
                p(f'    ponte rolante ({pr["comando"]}): impacto {pr["impacto"] * 100:.0f} %, transversal total '
                  f'{pr["HT_total"]:.2f} kN / {pr["trilhos"]} trilho(s) = {pr["HT_roda"]:.2f} kN por roda (+/-), '
                  f'longitudinal 10 % da carga vertical de cada roda (+/-); variantes T+/T-/L+/L- por posicao')
    if base:
        with open(base + '_lista_material.csv', 'w', newline='', encoding='utf-8-sig') as f:
            csv.writer(f, delimiter=';').writerows(LM.csv_linhas(lm))
        with open(base + '_materiais.csv', 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.writer(f, delimiter=';')
            w.writerow(['perfil', 'material', 'quantidade', 'comprimento_m', 'kg_por_m', 'peso_kg'])
            for (sec, mat), (q, Lt, kg, ml) in resumo.items():
                w.writerow([sec, mat, q, round(Lt, 3), round(ml, 3), round(kg, 2)])

    # ------------------------------------------------------------------ acoes
    if m.info_vento:
        p(''); L.extend(rel_vento(m.info_vento))
    p(''); p('CASOS DE CARGA')
    for c in m.casos:
        a = m.acoes.get(c) or (m.acao_peso_proprio() if c == m.caso_peso_proprio else {})
        p(f'  {c:18s} {a.get("natureza", "-"):11s} {a.get("categoria", "-"):14s} {a.get("grupo", "")}')
    p(''); p('COMBINACOES')
    for nome, f in m.combinacoes.items():
        p(f'  {nome:10s} {m.tipo_combinacao.get(nome, ""):9s} ' + ' + '.join(f'{v:g}*{k}' for k, v in f.items()))

    elu = [c for c in m.combinacoes if m.tipo_combinacao.get(c, 'ELU') == 'ELU'] or m.casos
    els = [c for c in m.combinacoes if m.tipo_combinacao.get(c, '').startswith('ELS')]
    els_proprias = bool(els)
    els = els or elu

    # ------------------------------------------------------------------ 2a ordem
    op = m.opcoes_analise
    if op.get('segunda_ordem', True):
        progresso.etapa('Análise de 2ª ordem', len(elu))
        try:
            elu = an.preparar_segunda_ordem(elu, [c for c in els if c not in elu],
                                            op.get('imperfeicoes', True), op.get('reducao_rigidez', 'auto'))
        except ErroAnalise as ex:
            p(''); p('ERRO NA ANALISE DE 2a ORDEM: ' + str(ex))
            return {'erro': 'Analise de 2a ordem: ' + str(ex), 'texto': '\n'.join(L)}
        i2 = an.info2
        p(''); p('=' * 110); p('ANALISE DE 2a ORDEM (P-Delta + P-delta nas barras) - NBR 8800 4.9'); p('=' * 110)
        p(f'  B2 maximo = {i2["B2max"]:.3f}  ->  {i2["classe"].upper()} deslocabilidade'
          f'  (pequena <= 1,10 < media <= 1,40 < grande)')
        p(f'  Imperfeicoes geometricas (forcas nocionais 0,3% das cargas gravitacionais): '
          f'{"sim, direcoes " + ", ".join(i2["direcoes"]) if i2["imperfeicoes"] and i2["direcoes"] else "nao"}')
        p(f'  Imperfeicoes de material (rigidez EI e EA): {"reduzida a 80%" if i2["reducao"] < 1 else "integral"}'
          f'   |  combinacoes ELU analisadas: {i2["n_elu"]}  |  ELS em 2a ordem sem reducao')
        for a in an.avisos:
            if 'GRANDE' in a:
                p('  AVISO: ' + a)
        b2 = sorted(i2['B2'].items(), key=lambda kv: -kv[1])[:5]
        if b2:
            p('  maiores B2: ' + '  '.join(f'{k}: {v:.3f}' for k, v in b2))
    else:
        p(''); p('ANALISE DE 1a ORDEM (2a ordem desativada em "analise": {"segunda_ordem": false})')

    # ------------------------------------------------------------------ envoltoria ELU
    progresso.etapa('Envoltória ELU', len(elu))
    ev = an.envoltoria(elu)
    p(''); p('=' * 110); p(f'ENVOLTORIA ELU ({len(elu)} combinacoes)  -  N>0 tracao  -  (combinacao determinante)'); p('=' * 110)
    p(' barra perfil                     Nmin       Nmax      |Vy|      |Vz|       |T|      |My|      |Mz|')
    linhas_csv = []
    for bid, e in ev['barras'].items():
        amax = {c: (max(abs(e[c][0]), abs(e[c][2])), e[c][1] if abs(e[c][0]) >= abs(e[c][2]) else e[c][3]) for c in COMP}
        p(f'{bid:6d} {m.barras[bid].secao[:22]:22s}' + F(e['N'][0]) + F(e['N'][2])
          + ''.join(F(amax[c][0]) for c in COMP[1:]))
        p(f'{"":29s}' + f'{e["N"][1][:9]:>10s}{e["N"][3][:9]:>10s}' + ''.join(f'{amax[c][1][:9]:>10s}' for c in COMP[1:]))
        linhas_csv.append([bid, m.barras[bid].secao, round(comprimento(m, m.barras[bid]), 3),
                           round(e['N'][0], 3), e['N'][1], round(e['N'][2], 3), e['N'][3],
                           *[x for c in COMP[1:] for x in (round(amax[c][0], 3), amax[c][1])]])
    p(''); p('REACOES DE APOIO - ENVOLTORIA ELU (min / max)')
    p('   no' + ''.join(f'{c:>21s}' for c in ('Fx', 'Fy', 'Fz', 'Mx', 'My', 'Mz')))
    for no, lst in ev['reacoes'].items():
        p(f'{no:5d} ' + ''.join(f'{v[0]:10.2f}/{v[2]:<10.2f}' for v in lst))

    # ------------------------------------------------------------------ ELS
    progresso.etapa('Deslocamentos ELS', len(els))
    es = an.envoltoria(els)
    p(''); p('=' * 110)
    if els_proprias:
        p(f'DESLOCAMENTOS - ELS ({len(els)} combinacoes)')
    else:
        p(f'DESLOCAMENTOS - SEM COMBINACOES ELS: usando as {len(els)} combinacoes ELU (flechas conservadoras)')
    p('=' * 110)
    p(' barra perfil                      L (m)   flecha (mm)      L/f   combinacao')
    for bid, (fl, nome) in es['flecha'].items():
        Lb = comprimento(m, m.barras[bid])
        lf = f'{Lb/fl:8.0f}' if fl > 1e-9 else '       -'
        p(f'{bid:6d} {m.barras[bid].secao[:24]:24s} {Lb:8.3f}  {fl*1000:11.2f}  {lf}   {nome}')
        linhas_csv[[r[0] for r in linhas_csv].index(bid)] += [round(fl * 1000, 3), nome]
    if es['desloc']:
        no, (d, nome) = max(es['desloc'].items(), key=lambda x: x[1][0])
        p(f'MAIOR DESLOCAMENTO NODAL: no {no}  |d| = {d*1000:.2f} mm  ({nome})')

    # ------------------------------------------------------------------ dimensionamento
    from calcmetal.dimensionamento.verificar import dimensionar
    progresso.etapa('Dimensionando as barras', len(m.barras))
    dim = dimensionar(an, elu, els if els != elu else [c for c in m.combinacoes if m.tipo_combinacao.get(c, '').startswith('ELS')])
    p(''); p('=' * 110); p('DIMENSIONAMENTO  (ELU: NBR 14762:2010 | NBR 8800:2024 | NBR 6118:2023 concreto | NBR 8800 Anexo L mistas)')
    p('=' * 110)
    p(' barra perfil                   norma      ELU   situacao  verificacao determinante          combinacao   ELS')
    n_ok = n_falha = 0
    linhas_dim = []
    for bid, r in dim.items():
        if r['erro']:
            p(f'{bid:6d} {r["perfil"][:24]:24s} {r["norma"]:9s}    ERRO: {r["erro"]}'); n_falha += 1; continue
        els_txt = '-'
        ok_els = True
        if r['els']:
            ok_els = r['els']['razao'] <= 1.0
            els_txt = f'{r["els"]["razao"]*100:5.0f}% (L/{r["els"]["L_lim"]:.0f})'
        ok = r['razao'] <= 1.0 and ok_els
        n_ok += ok; n_falha += not ok
        p(f'{bid:6d} {r["perfil"][:24]:24s} {r["norma"]:9s} {r["razao"]*100:5.0f}%  {"OK" if ok else "NAO PASSA":9s} '
          f'{r["verif"][:32]:32s} {r["comb"]:11s} {els_txt}')
        linhas_dim.append([bid, r['perfil'], r['norma'], round(r['razao'] * 100, 1), r['verif'], r['comb'],
                           round(r['x'], 3), round(r['els']['razao'] * 100, 1) if r['els'] else '', 'OK' if ok else 'NAO PASSA'])
    progresso.etapa('Montando os resultados')
    from calcmetal.dimensionamento.elementos import Elementos
    from calcmetal.dimensionamento import pendencias as PEND
    pend = PEND.listar(m, dim)
    elementos = [e for e in Elementos.de(an).lista if all(i in dim for i in e['barras'])]
    p(f'  >> {n_ok} barra(s) OK, {n_falha} barra(s) NAO PASSAM.   Peso total: {tot:.1f} kg')
    if len(elementos) < len(dim):
        uso = lambda i: float('inf') if dim[i]['erro'] else max(dim[i]['razao'], dim[i]['els']['razao'] if dim[i]['els'] else 0.0)
        p(''); p('RESULTADO POR VIGA / PILAR (pior trecho de cada um)')
        p('  elemento perfil                     L (m)  trechos  pior barra    uso')
        for e in sorted(elementos, key=lambda e: -max(map(uso, e['barras']))):
            bp = max(e['barras'], key=uso)
            p(f'  {e["id"]:8d} {e["perfil"][:24]:24s} {e["L"]:7.3f}  {len(e["barras"]):7d}  {bp:10d}  '
              + ('  ERRO' if dim[bp]['erro'] else f'{uso(bp) * 100:5.0f}%'))
    if pend:
        p(''); p('NAO VERIFICADO OU COM VALOR SUPOSTO (o OK das barras nao cobre estes itens)')
        L.extend(PEND.texto(pend))
    p(''); p('DETALHAMENTO DAS RESISTENCIAS DE CALCULO (kN, kN.m)')
    for bid, r in dim.items():
        if r['erro']:
            continue
        if r['norma'] == 'NBR 6118' and r.get('concreto'):
            c_res = r['concreto']
            p(f'  Barra {bid} - {r["perfil"]} (NBR 6118, {c_res["tipo_elem"]})  L={r["L"]:.3f} m  fck={c_res["fck_mpa"]:.0f} MPa  cob={c_res["cobrimento_mm"]:.0f} mm')
            if c_res['tipo_elem'] == 'viga':
                lp, ln, est = c_res['long_pos'], c_res['long_neg'], c_res['estribos']
                p(f'    As+={lp["As_ef_cm2"]:.2f} cm2 ({lp["n"]}x{lp["phi_mm"]:g})  As-={ln["As_ef_cm2"]:.2f} cm2 ({ln["n"]}x{ln["phi_mm"]:g})  '
                  f'Estribo={est["phi_mm"]:g} c/{est["meio"]["esp_mm"]:.0f} ({est["n_total"]} un)  Vol={c_res["volume_concreto_m3"]:.3f} m3  Aco={c_res["peso_aco_kg"]:.1f} kg')
            else:
                lp, est = c_res['long'], c_res['estribos']
                p(f'    Long={lp["As_ef_cm2"]:.2f} cm2 ({lp["n"]}x{lp["phi_mm"]:g})  Estribo={est["phi_mm"]:g} c/{est["esp_mm"]:.0f} ({est["n_total"]} un)  '
                  f'lambda={c_res["lambda_max"]:.1f}  Vol={c_res["volume_concreto_m3"]:.3f} m3  Aco={c_res["peso_aco_kg"]:.1f} kg')
            for a in c_res.get('avisos') or []:
                p('    AVISO: ' + a)
            p('    ' + ' | '.join(f'{k}: {v[0]*100:.0f}% ({v[1]})' for k, v in sorted(r['por_verif'].items(), key=lambda kv: -kv[1][0])))
            if r['els']:
                e = r['els']
                p(f'    ELS {e["tipo"]}: {e["desloc"]*1000:.2f} mm  limite L/{e["L_lim"]:.0f} = {e["limite"]*1000:.2f} mm  ({e["comb"]})')
            continue
        if r['norma'] == 'NBR 8800 (Mista)' and r.get('mista'):
            ms = r['mista']
            p(f'  Barra {bid} - {r["perfil"]} (NBR 8800 Anexo L - Mista)  L={r["L"]:.3f} m  eta_i={ms["eta_i"]:.2f}')
            p(f'    MRd+={ms["MRd_pos_kNm"]:.2f} kN.m (LNP: {ms["lnp"]})  MRd-={ms["MRd_neg_kNm"]:.2f} kN.m  VRd={ms["VRd_kN"]:.2f} kN  '
              f'Studs={ms["n_studs_total"]}x D{ms["stud_d_mm"]:g}x{ms["stud_h_mm"]:g} c/{ms["stud_esp_mm"]:.0f} mm')
            p('    ' + ' | '.join(f'{k}: {v[0]*100:.0f}% ({v[1]})' for k, v in sorted(r['por_verif'].items(), key=lambda kv: -kv[1][0])))
            if r['els']:
                e = r['els']
                p(f'    ELS {e["tipo"]}: {e["desloc"]*1000:.2f} mm  limite L/{e["L_lim"]:.0f} = {e["limite"]*1000:.2f} mm  ({e["comb"]})')
            continue
        if r['norma'] == 'NBR 8800 (Pilar Misto)' and r.get('pilar_misto'):
            pm = r['pilar_misto']
            p(f'  Barra {bid} - {r["perfil"]} (NBR 8800 Anexo M - Pilar Misto)  L={r["L"]:.3f} m  delta={pm["delta"]:.2f}  lam0={pm["lam0"]:.2f}')
            p(f'    NRd={pm["NRd_kN"]:.1f} kN (Npl,Rd={pm["Npl_Rd_kN"]:.1f}, chi={pm["chi"]:.3f})  MRd,y={pm["MRd_y0_kNm"]:.1f} kN.m  MRd,z={pm["MRd_z0_kNm"]:.1f} kN.m')
            p('    ' + ' | '.join(f'{k}: {v[0]*100:.0f}% ({v[1]})' for k, v in sorted(r['por_verif'].items(), key=lambda kv: -kv[1][0])))
            if r['els']:
                e = r['els']
                p(f'    ELS {e["tipo"]}: {e["desloc"]*1000:.2f} mm  limite L/{e["L_lim"]:.0f} = {e["limite"]*1000:.2f} mm  ({e["comb"]})')
            continue
        R, c = r['R'], r['comp']
        cp = R['comp']
        if r.get('tirante') and not r['tirante']['carregado']:
            p(f'  Barra {bid} - {r["perfil"]} ({r["norma"]})  L={r["L"]:.3f} m  TIRANTE (so tracao)')
            p(f'    NtRd={R["NtRd"]:.2f}   tracao: {r["razao"]*100:.0f}% ({r["comb"]})   L/r={r["tirante"]["L_r"]:.0f} '
              f'(NBR 8800 5.2.8.1 recomenda ate 300, exceto tirante montado com pre-tensao)')
            if r['els']:
                e = r['els']
                p(f'    ELS {e["tipo"]}: {e["desloc"]*1000:.2f} mm  limite L/{e["L_lim"]:.0f} = {e["limite"]*1000:.2f} mm  ({e["comb"]})')
            continue
        p(f'  Barra {bid} - {r["perfil"]} ({r["norma"]})  L={r["L"]:.3f} m  Ly={c["Ly"]:.3f}  Lz={c["Lz"]:.3f}  Lt={c["Lt"]:.3f}  Lb={c["Lb"]:.3f}')
        linha = f'    NcRd={cp["NcRd"]:.2f} ({cp["modo"]}; chi={cp["chi"]:.3f}, lambda0={cp["lam0"]:.3f}, Ne={cp["Ne"]:.1f})'
        if r['norma'] == 'NBR 14762':
            linha += f'  Nl={cp["Nl"]:.1f}  Ndist={cp["Ndist"]:.1f}'
        p(linha)
        p(f'    NtRd={R["NtRd"]:.2f}   VzRd={R["VzRd"]:.2f}   VyRd={R["VyRd"]:.2f}   MzRd={R["MzRd"]["MRd"]:.3f} ({R["MzRd"]["modo"]})')
        if c.get('Lb_inf'):
            p(f'    Lb da mesa inferior = {c["Lb_inf"]:.3f} m' + (f'   MyRd (momento negativo) = '
              f'{min(v["MRd"] for v in r["MyRd_inf"].values()):.3f}' if r.get('MyRd_inf') else ''))
        cbs = sorted(r['MyRd'].items())
        txt_my = '   '.join(f'Cb={k:.2f} -> {v["MRd"]:.3f} ({v["modo"]})' for k, v in ([cbs[0], cbs[-1]] if len(cbs) > 1 else cbs))
        p('    MyRd: ' + txt_my + ('   (faixa de Cb das combinacoes)' if len(cbs) > 1 else ''))
        p('    ' + ' | '.join(f'{k}: {v[0]*100:.0f}% ({v[1]})' for k, v in sorted(r['por_verif'].items(), key=lambda kv: -kv[1][0])))
        vd = r['por_verif'].get(r['verif'])
        if vd and len(vd) > 4:
            sd = vd[4]
            p(f'    Solicitantes no ponto critico ({r["verif"]}, {vd[1]}, x={vd[2]:.2f} m): '
              f'NSd={sd["N"]:.2f}  VySd={sd["Vy"]:.2f}  VzSd={sd["Vz"]:.2f}  MySd={sd["My"]:.3f}  MzSd={sd["Mz"]:.3f}  TSd={sd["T"]:.3f}')
        es_ = r.get('esmagamento')
        if isinstance(es_, dict):
            p(f'    Alma no no {es_["no"]} (Anexo D): FSd={es_["F"]:.2f}  FRd={es_["FRd"]:.2f}  apoio c={es_["c"]*1000:.0f} mm ({es_["origem"]})  '
              f'{es_["razao"]*100:.0f}% ({es_["comb"]})' + (f'  -> CONFERIR: precisa de {es_["c_min"]*1000:.0f} mm' if es_.get('conferir') else ''))
        if r['els']:
            e = r['els']
            p(f'    ELS {e["tipo"]}: {e["desloc"]*1000:.2f} mm  limite L/{e["L_lim"]:.0f} = {e["limite"]*1000:.2f} mm  ({e["comb"]})')
            if e.get('global') and e.get('andar'):
                g, a = e['global'], e['andar']
                p(f'      entre pisos: {a["desloc"]*1000:.2f} mm / h/500 = {a["limite"]*1000:.2f} mm ({a["razao"]*100:.0f}%)   '
                  f'topo da prumada (nos {g["no_base"]}-{g["no_topo"]}): {g["desloc"]*1000:.2f} mm / H/400 = '
                  f'{g["limite"]*1000:.2f} mm ({g["razao"]*100:.0f}%)')
    if base:
        with open(base + '_dimensionamento.csv', 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.writer(f, delimiter=';')
            w.writerow(['barra', 'perfil', 'norma', 'ELU_%', 'verificacao', 'combinacao', 'x_m', 'ELS_%', 'situacao'])
            w.writerows(linhas_dim)

    if detalhado:
        for nome in m.combinacoes:
            r = an.resultado(nome)
            p(''); p(f'--- {nome} ({m.tipo_combinacao.get(nome, "")}): '
                     + ' + '.join(f'{v:g}*{k}' for k, v in m.combinacoes[nome].items()))
            for no, rv in r.reacoes.items():
                p(f'  reacao no {no}: ' + ''.join(F(v) for v in rv))

    if an.so_tracao and an.inativas:
        p(''); p('TIRANTES (so tracao) DESLIGADOS POR COMPRESSAO')
        for nome, ids in an.inativas.items():
            if ids:
                p(f'  {nome}: barras {", ".join(map(str, ids))}')
    txt = '\n'.join(L)
    if base:
        open(base + '_resultado.txt', 'w', encoding='utf-8').write(txt)
        with open(base + '_envoltoria.csv', 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.writer(f, delimiter=';')
            w.writerow(['barra', 'perfil', 'L_m', 'Nmin', 'comb', 'Nmax', 'comb', 'Vy', 'comb', 'Vz', 'comb', 'T', 'comb',
                        'My', 'comb', 'Mz', 'comb', 'flecha_mm', 'comb_ELS'])
            w.writerows(linhas_csv)
    return dict(texto=txt, an=an, elu=elu, els=els, ev=ev, es=es, dim=dim, peso_total=tot, n_ok=n_ok, n_falha=n_falha,
                pendencias=pend, elementos=elementos, lm=lm)


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if not args:
        print(__doc__); sys.exit(1)
    sys.exit(main(args[0], '--detalhado' in sys.argv))
