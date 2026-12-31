"""Base de pilar, emenda sobre pilar e viga em pilar de concreto (calcmetal.apoios)."""
import math

import pytest

import calcular
import servidor
from calcmetal import apoios as AP, detalhamento as DT, pranchas as PR
from calcmetal.arquivo import de_dict

ROT = [0, 0, 0, 0, 1, 1]
TUBO, VIGA = 'TR 70x70x3', 'Ue 200x75x25x2.25'
ART = [1, 1, 1, 0, 0, 1]


def portico(q=-5.0, pilar=TUBO, rotula=True, base=ART, **extra):
    """Viga de dois vaos de 3 m sobre tres pilares de 2,5 m; a viga tem rotula sobre o pilar do meio."""
    nos = [dict(id=i + 1, x=3.0 * i, y=0, z=2.5) for i in range(3)] + [dict(id=i + 11, x=3.0 * i, y=0, z=0, apoio=base) for i in range(3)]
    barras = [dict(id=1, ni=1, nf=2, secao=VIGA), dict(id=2, ni=2, nf=3, secao=VIGA, **({'lib_i': ROT} if rotula else {}))]
    barras += [dict(id=i + 11, ni=i + 11, nf=i + 1, secao=pilar, funcao='pilar') for i in range(3)]
    return dict(material_padrao='ASTM A572 GR50', nos=nos, barras=barras, analise=dict(segunda_ordem=False),
                cargas_barras=[dict(caso='CP', barra=1, q=[0, 0, q]), dict(caso='CP', barra=2, q=[0, 0, q / 2])],
                combinacoes={'U': {'_tipo': 'ELU', 'CP': 1.4}, 'S': {'_tipo': 'ELS_rara', 'CP': 1.0}}, **extra)


def borda(q=-4.0, rotula=True):
    """Viga de dois vaos direto sobre tres apoios (pilares de concreto fora do modelo)."""
    nos = [dict(id=i + 1, x=3.0 * i, y=0, z=2.6, apoio=[1, 1, 1, 1, 0, 0]) for i in range(3)]
    return dict(material_padrao='ASTM A572 GR50', nos=nos, analise=dict(segunda_ordem=False),
                barras=[dict(id=1, ni=1, nf=2, secao=VIGA), dict(id=2, ni=2, nf=3, secao=VIGA, **({'lib_i': ROT} if rotula else {}))],
                cargas_barras=[dict(caso='CP', barra=b, q=[0, 0, q]) for b in (1, 2)],
                combinacoes={'U': {'_tipo': 'ELU', 'CP': 1.4}, 'S': {'_tipo': 'ELS_rara', 'CP': 1.0}})


def rodar(d, cfg):
    m = de_dict(d)
    r = calcular.executar(m)
    assert not r.get('erro'), r.get('erro')
    s = DT.ligacoes_soldadas(m, r['ev']['barras'], an=r['an'], combos=r['elu'], dim=r['dim'], apoios_cfg=cfg)
    return m, r, s, {x['tipo']: x for x in s['apoios_det']}


def v(x, nome):
    return next(q for q in x['verificacoes'] if q['nome'].startswith(nome))


CFG_BORDA = {'borda': {'ativo': True, 'pilar_b': 150, 'pilar_h': 550}}


def test_sem_opcao_nada_e_dimensionado_e_tudo_continua_pendente():
    _, _, s, x = rodar(portico(), None)
    assert set(x) == {'base', 'emenda'} and not any(q['ativo'] or q['ok'] for q in x.values())
    assert {q['local']: q['n'] for q in DT.grupos_sem_detalhe(s['apoios'], s['emendas'])} == {'Base de pilar': 3, 'Emenda sobre pilar': 1}


def test_base_comprimida_confere_com_a_conta_a_mao():
    _, r, s, x = rodar(portico(), {'base': {'ativo': True, 'lado': 200, 'tp': 9.5, 'fck': 20}})
    b = x['base']
    N = max(float(r['an'].resultado('U').reacoes[n][2]) for n in (11, 12, 13))
    sig = N * 1e3 / 200**2
    assert v(b, 'pressão')['Sd'] == pytest.approx(sig, rel=1e-3)
    assert v(b, 'espessura')['Sd'] == pytest.approx((200 - 0.8 * 70) / 2 * math.sqrt(2 * sig * 1.1 / 250), rel=1e-3)
    assert b['ok'] and b['pendencias'] == ['fck de 20 MPa não confirmado']
    assert {q['local'] for q in DT.grupos_sem_detalhe(s['apoios'], s['emendas'])} == {'Emenda sobre pilar'}


def test_base_com_momento_ou_arrancamento_fica_fora():
    for d, txt in ((portico(base=[1] * 6), 'momento'), (portico(q=5.0), 'arrancamento')):
        b = rodar(d, {'base': {'ativo': True}})[3]['base']
        assert not b['ok'] and any(txt in f for f in b['fora'])


def test_placa_fina_nao_atende_e_continua_pendente():
    _, _, s, x = rodar(portico(q=-9.0), {'base': {'ativo': True, 'lado': 300, 'tp': 4.0}})
    assert not x['base']['ok'] and x['base']['razao'] > 1
    assert 'Base de pilar' in {q['local'] for q in DT.grupos_sem_detalhe(s['apoios'], s['emendas'])}


def test_emenda_equilibra_as_pontas_e_tira_a_solda_direta_do_pilar():
    d = portico()
    _, _, s0, _ = rodar(d, None)
    _, _, s, x = rodar(d, {'emenda': {'ativo': True}})
    e = x['emenda']
    assert e['ok'] and not e['fora']
    assert v(e, 'esmagamento')['Sd'] == pytest.approx(1.4 * 5.0 * 3 / 2, rel=0.03)      # ponta do vao mais carregado
    solda = lambda q: {g['no'] for g in q['ligacoes'] if g['perfil'] == TUBO}
    assert solda(s0) - solda(s) == {2}
    lc, folga = e['usado']['lc'], e['usado']['folga']
    M = 1.4 * (5.0 - 2.5) * 3 / 2 * (lc + folga) / 4 / 1e3
    assert f'M = {M:.2f}' in v(e, 'pilar')['formula']


def test_emenda_em_pilar_aberto_fica_fora():
    e = rodar(portico(pilar='Ue 100x50x17x2'), {'emenda': {'ativo': True}})[3]['emenda']
    assert not e['ok'] and any('tubo' in f for f in e['fora'])


def test_chumbadores_equilibrio_e_caso_conhecido():
    r = AP.chumbadores_em_linha(29.02, 29.02 * 56.5, 0.0, 0.0, 0.0, 5, 120.0, 12, 70.0, 20.0, 75.0, 60.0, 500.0)
    assert sum(t * y for t, y in zip(r['T'], r['ys'])) == pytest.approx(29.02 * 56.5)
    q = {k['nome']: k for k in r['verificacoes']}
    V0 = 1.7 * 12**(0.1 * math.sqrt(70 / 75)) * 70**(0.1 * (12 / 75)**0.2) * math.sqrt(20) * 75**1.5 / 1e3
    assert q['borda do concreto, corte']['razao'] == pytest.approx(29.02 / (V0 * (225 + 480) / 225 * 2 / 1.5), rel=1e-6)
    # concreto melhor ou chumbador mais longe da borda sempre alivia
    pior = lambda **k: max(z['razao'] for z in AP.chumbadores_em_linha(**{**dict(V=29.0, M=1600.0, N=0.0, H=100.0, Vp=0.1, n=5, s=120.0, d=12, hef=70.0,
                                                                              fck=20.0, c1=75.0, c0=60.0, fu=500.0), **k})['verificacoes'])
    assert pior(fck=30.0) < pior() and pior(c1=100.0) < pior() and pior(n=3) > pior() and pior(fissurado=False) < pior()


def test_borda_automatica_atende_e_guarda_as_pendencias():
    _, _, s, x = rodar(borda(), CFG_BORDA)
    b = x['borda']
    assert b['ok'] and b['n'] == 3 and len(b['pendencias']) == 2
    assert DT.grupos_sem_detalhe(s['apoios'], s['emendas']) == []
    ok = {**CFG_BORDA['borda'], 'fck_ok': True, 'fabricante_ok': True}
    assert rodar(borda(), {'borda': ok})[3]['borda']['pendencias'] == []


def test_borda_fora_do_alcance():
    assert any('contínua' in f for f in rodar(borda(rotula=False), CFG_BORDA)[3]['borda']['fora'])
    assert any('dois lados' in f for f in rodar(borda(), {'borda': {'ativo': True}})[3]['borda']['fora'])
    raso = {'borda': {'ativo': True, 'pilar_b': 150, 'pilar_h': 100}}
    assert any('2 × hef' in f for f in rodar(borda(), raso)[3]['borda']['fora'])


@pytest.mark.parametrize('c', [{'lado': 'abc'}, {'tp': -5}, {'fck': 0}, {'d': 13}])
def test_entrada_invalida_da_erro_claro(c):
    with pytest.raises(ValueError):
        AP._params('base', c)


def test_prancha_desenha_o_detalhe_e_troca_a_pendencia():
    cfg = {'base': {'ativo': True}, 'emenda': {'ativo': True}}
    d = portico(detalhamento={'apoios': cfg})
    m = de_dict(d)
    r = calcular.executar(m)
    prs = PR.gerar_pranchas(d, m, r, {})
    pend, txt = prs[0].resumo['pendencias'], PR.exportar_dxf(prs)
    assert not any('SEM DETALHE' in p for p in pend) and any('fck' in p for p in pend)
    assert 'PB1' in txt and 'PT1' in txt and 'DETALHE T' not in txt
    assert servidor.hash_modelo(d) == servidor.hash_modelo(portico())
    ruim = PR.gerar_pranchas(portico(detalhamento={'apoios': {'base': {'ativo': True, 'lado': 400, 'tp': 3}}}), m, r, {})[0].resumo['pendencias']
    assert any('PB1' in p and 'NÃO ATENDE' in p for p in ruim)


def test_borda_que_troca_de_perfil_no_apoio_conta_as_duas_vigas():
    d = borda()
    d['barras'][1]['secao'] = 'Ue 200x75x25x2.65'
    m, _, s, _ = rodar(d, CFG_BORDA)
    det = [x for x in s['apoios_det'] if x['tipo'] == 'borda']
    assert sum(x['n'] for x in det) == 3 and all(x['ok'] for x in det)
    assert sum(int(o.split()[0]) for x in det for o in x['obs'] if 'um lado só' in o) == 2      # so as duas pontas
    # sem rotula, a troca de perfil nao esconde a viga continua
    d = borda(rotula=False)
    d['barras'][1]['secao'] = 'Ue 200x75x25x2.65'
    assert any('contínua' in f for x in rodar(d, CFG_BORDA)[2]['apoios_det'] for f in x['fora'])
    # alturas diferentes nao cabem no mesmo detalhe
    d = borda()
    d['barras'][1]['secao'] = 'Ue 150x60x20x2.65'
    assert any('altura' in f for x in rodar(d, CFG_BORDA)[2]['apoios_det'] for f in x['fora'])


# ---------------------------------------------------------------- material, lista do que falta e arquivo alterado
CFG_TUDO = {'base': {'ativo': True}, 'emenda': {'ativo': True}}


def _calculado(d, cfg):
    d = {**d, 'detalhamento': {'apoios': cfg}}
    assert servidor.api_calcular(d)['ok']
    return d, servidor.api_falta(d)


def test_material_traz_chapas_e_chumbadores_dos_apoios():
    d, f = _calculado(portico(), CFG_TUDO)
    m = f['material']
    assert [(c['marca'], c['qtd']) for c in m['chapas']] == [('PB1', 3), ('PT1', 1)]
    assert [(x['qtd'], x['marcas']) for x in m['fixadores']] == [(12, ['PB1'])]
    kg = sum(c['dims_mm'][0] * c['dims_mm'][1] * c['t'] * 7.85e-6 * c['qtd'] for c in m['chapas'])
    assert m['total_chapas_kg'] == pytest.approx(kg)
    assert m['total_compra_geral_kg'] == pytest.approx(m['total_compra_kg'] + kg)
    r = servidor.api_lista_material(d, {'solda': {'apoios_cfg': CFG_TUDO}})
    assert 'COMPRA: perfis' in r['texto'] and '\nPB1;Chapa' in r['csv'] and 'Chumbador M12' in r['csv']


def test_detalhe_que_nao_atende_fica_fora_do_material_e_vai_para_a_lista():
    _, f = _calculado(portico(), {'base': {'ativo': True, 'lado': 200, 'tp': 0.5}})
    assert not f['material']['chapas'] and f['material']['n_sem_detalhe'] == 4
    ruim = next(p for p in f['falta'] if p['nivel'] == 'ruim')
    assert 'PB1' in ruim['titulo'] and ruim['acao'] == 'apoios-emendas'
    sem = next(p for p in f['falta'] if p['titulo'] == 'Emenda sobre pilar sem detalhe')
    assert sem['campo'] == 'ae-emenda-ativo' and sem['nos'] == [2]


def test_falta_junta_o_mesmo_fck_e_aponta_o_campo():
    _, f = _calculado(portico(), CFG_TUDO)
    fck = [p for p in f['falta'] if 'fck' in p['texto']]
    assert len(fck) == 1 and fck[0]['campo'] == 'ae-base-fck_ok' and fck[0]['nos'] == [11, 12, 13]
    assert not any('chapas de base e chumbadores' in p['titulo'] for p in f['falta'])
    ordem = [p['nivel'] for p in f['falta']]
    assert ordem == sorted(ordem, key=['ruim', 'atencao', 'fora'].index)
    cfg = {**CFG_TUDO, 'base': {'ativo': True, 'fck_ok': True}}
    _, f = _calculado(portico(), cfg)
    assert not any('fck' in p['texto'] for p in f['falta'])


def test_avisos_iguais_com_numeros_diferentes_viram_um():
    from calcmetal import falta
    g = falta._agrupar([('ate 0.20 kN.m aqui', 3), ('ate 1.04 kN.m aqui', 1), ('outro', 2)])
    assert g == [('ate 1.04 kN.m aqui', [1, 3]), ('outro', [2])]


def test_opcao_invalida_nao_derruba_a_lista():
    _, f = _calculado(portico(), {'base': {'ativo': True, 'd': 13}})
    assert f['falta'][0]['titulo'] == 'Ligações não analisadas' and 'Ø 13' in f['falta'][0]['texto']


def test_arquivo_alterado_no_disco_avisa_antes_de_salvar(tmp_path):
    import json
    c = str(tmp_path / 'a.json')
    servidor._gravar_modelo(c, portico())
    marca = servidor._ler_modelo(c)['marca']
    novo = {**portico(), 'descricao': 'meu'}
    assert not servidor._mudou_no_disco(c, marca, novo)
    json.dump({**portico(), 'descricao': 'de outro'}, open(c, 'w', encoding='utf-8'))
    assert servidor._mudou_no_disco(c, marca, novo)
    json.dump(novo, open(c, 'w', encoding='utf-8'))               # outro programa gravou exatamente o mesmo modelo
    assert not servidor._mudou_no_disco(c, marca, novo)
    assert not servidor._mudou_no_disco(str(tmp_path / 'sumiu.json'), marca, novo)


def test_calculo_informa_o_tempo_de_cada_etapa():
    from calcmetal import progresso
    r = servidor.api_calcular(portico())
    assert {'Lendo o modelo', 'Envoltória ELU', 'Dimensionando as barras'} <= set(r['tempos'])
    assert progresso.estado()['ativo'] is False


def test_cholesky_em_faixa_reconhece_matriz_instavel():
    import numpy as np
    import scipy.sparse as sp
    from calcmetal.analise import _cholesky
    n = 60
    K = sp.diags([-1.0, 2.0, -1.0], [-1, 0, 1], shape=(n, n)).tocsc()
    emb = np.random.default_rng(1).permutation(n)
    K = K[emb][:, emb]
    _cholesky(K)
    with pytest.raises(np.linalg.LinAlgError):
        _cholesky(K - 0.01 * sp.identity(n, format='csc'))        # menor autovalor de K: 0,0027
