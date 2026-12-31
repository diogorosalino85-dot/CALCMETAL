"""Ligacoes e pecas de piso: o detalhamento segue a continuidade e as rotulas do modelo."""
import numpy as np
import pytest

import calcular
import servidor
from calcmetal import detalhamento as DT, lista_material as LM, pranchas as PR
from calcmetal.arquivo import de_dict

ROT = [0, 0, 0, 0, 1, 1]
VIGA, BARROTE, PILAR = 'Ue 200x75x25x2.65', 'Ue 125x50x17x2', 'Ue 100x50x17x2'
XS, YS = (-0.5, 0.0, 3.0, 3.5), (0.0, 1.5, 3.0, 4.5, 6.0)


def dados(rotula=True, **extra):
    """Duas vigas (em y, dois vaos) sobre 6 pilares; 5 barrotes (em x) passam sobre elas, com balancos."""
    nid = {(i, j): 10 * i + j + 1 for i in range(4) for j in range(5)}
    nos = [dict(id=nid[i, j], x=x, y=y, z=2.6) for i, x in enumerate(XS) for j, y in enumerate(YS)]
    barras = []
    nova = lambda ni, nf, sec, **k: barras.append(dict(id=len(barras) + 1, ni=ni, nf=nf, secao=sec, **k))
    for i in (1, 2):
        for j in (0, 2, 4):
            nos.append(dict(id=100 + nid[i, j], x=XS[i], y=YS[j], z=0, apoio=[1] * 6))
            nova(100 + nid[i, j], nid[i, j], PILAR, funcao='pilar')
        for j in range(4):
            nova(nid[i, j], nid[i, j + 1], VIGA, **({'lib_i': ROT} if rotula and j == 2 else {}))
    for j in range(5):
        for i in range(3):
            nova(nid[i, j], nid[i + 1, j], BARROTE)
    return dict(material_padrao='ASTM A572 GR50', nos=nos, barras=barras, analise=dict(segunda_ordem=False),
                cargas_barras=[dict(caso='CP', barra=b['id'], q=[0, 0, -2.0]) for b in barras if b['secao'] == BARROTE],
                combinacoes={'U': {'_tipo': 'ELU', 'CP': 1.4}, 'S': {'_tipo': 'ELS_rara', 'CP': 1.0}}, **extra)


def rodar(d):
    m = de_dict(d)
    r = calcular.executar(m)
    assert not r.get('erro'), r.get('erro')
    return m, r, DT.ligacoes_soldadas(m, r['ev']['barras'], an=r['an'], combos=r['elu'], dim=r['dim'])


def comprimentos(m, sec):
    return sorted(round(p['L'], 3) for p in LM.pecas_fisicas(m) if p['secao'] == sec)


@pytest.fixture(scope='module')
def piso():
    return rodar(dados())


def test_pecas_seguem_rotulas_e_continuidade(piso):
    assert comprimentos(piso[0], BARROTE) == [4.0] * 5            # barrote inteiro sobre as vigas
    assert comprimentos(piso[0], VIGA) == [3.0] * 4               # viga cortada na rotula
    assert comprimentos(de_dict(dados(rotula=False)), VIGA) == [6.0] * 2
    assert LM.lista(piso[0])['conjuntos'] == []                   # piso nao e conjunto de fabricacao


def test_pilar_de_ponta_recebe_a_viga_e_nao_o_barrote(piso):
    m, _, s = piso
    pil = [g for g in s['ligacoes'] if g['perfil'] == PILAR]
    assert len(pil) == 6 and {g['banzo'] for g in pil} == {VIGA}
    assert not [g for g in s['ligacoes'] if g['perfil'] == VIGA]
    assert all(g['l_disp'] == pytest.approx(g['hb']) for g in pil)


def test_barrote_continuo_tem_uma_ligacao_por_cruzamento_com_a_soma_dos_lados(piso):
    m, r, s = piso
    pas = [g for g in s['ligacoes'] if g['passante']]
    assert len(pas) == 10 and s['resumo']['n_passantes'] == 10
    # equilibrio: tudo o que esta sobre os barrotes passa pelas 10 ligacoes
    soma = sum(g['F'] for g in pas)
    carga = 1.4 * 2.0 * 4.0 * 5
    assert soma == pytest.approx(carga, rel=0.03)


def test_forca_do_apoio_e_a_reacao_da_analise(piso):
    _, r, s = piso
    assert len(s['apoios']) == 6 and all(a['base'] for a in s['apoios'])
    for a in s['apoios']:
        assert a['F'] == pytest.approx(float(np.linalg.norm(r['an'].resultado('U').reacoes[a['no']][:3])), rel=1e-3)


def test_emenda_sobre_pilar_e_listada_e_carrega_o_cordao_da_ponta_pior(piso):
    _, _, s = piso
    assert [e['sobre'] for e in s['emendas']] == ['pilar', 'pilar']
    assert {x['local']: x['n'] for x in DT.grupos_sem_detalhe(s['apoios'], s['emendas'])} == \
        {'Base de pilar': 6, 'Emenda sobre pilar': 2}


def test_prancha_usa_as_opcoes_salvas_no_modelo_e_lista_o_que_falta(piso):
    m, r, _ = piso
    d = dados(detalhamento={'eletrodo': 'E60XX', 'w': 3})
    pr = PR.gerar_pranchas(d, m, r, {})
    txt = PR.exportar_dxf(pr)
    assert 'E60XX' in txt and 'E70XX' not in txt
    assert any('SEM DETALHE' in p for p in pr[0].resumo['pendencias'])
    s = DT.ligacoes_soldadas(m, r['ev']['barras'], an=r['an'], combos=r['elu'], dim=r['dim'],
                             **DT.opcoes_ligacoes(d['detalhamento']))
    assert pr[0].resumo['solda_m'] == pytest.approx(s['resumo']['solda_m'], abs=0.01)
    assert {t['w'] for t in s['tipos']} == {3.0}


def test_opcoes_de_ligacao_nao_invalidam_o_calculo():
    assert servidor.hash_modelo(dados()) == servidor.hash_modelo(dados(detalhamento={'eletrodo': 'E60XX'}))
    assert servidor.hash_modelo(dados()) != servidor.hash_modelo(dados(rotula=False))


def test_viga_rotulada_sem_pilar_apoia_na_continua():
    """Sem pilar no no, a viga continua (mesmo mais leve) sustenta a que tem rotula."""
    d = dict(material_padrao='ASTM A572 GR50',
             nos=[dict(id=1, x=-2, y=0, z=0), dict(id=2, x=0, y=0, z=0), dict(id=3, x=2, y=0, z=0),
                  dict(id=4, x=0, y=-2, z=0), dict(id=5, x=0, y=2, z=0)],
             barras=[dict(id=1, ni=1, nf=2, secao=VIGA, lib_f=ROT), dict(id=2, ni=2, nf=3, secao=VIGA, lib_i=ROT),
                     dict(id=3, ni=4, nf=2, secao=BARROTE), dict(id=4, ni=2, nf=5, secao=BARROTE)])
    t = DT.topologia(de_dict(d))[1][2]
    assert t['banzo'].id == 3 and not t['cortado'] and {b.id for b in t['soldadas']} == {1, 2}


def test_trelica_rotulada_mantem_o_banzo_inteiro():
    d = dict(material_padrao='ASTM A572 GR50',
             nos=[dict(id=1, x=0, y=0, z=0), dict(id=2, x=1, y=0, z=0), dict(id=3, x=2, y=0, z=0), dict(id=4, x=0.5, y=0, z=1),
                  dict(id=5, x=1.5, y=0, z=1)],
             barras=[dict(id=k + 1, ni=a, nf=b, secao=BARROTE, lib_i=ROT, lib_f=ROT)
                     for k, (a, b) in enumerate([(1, 2), (2, 3), (4, 5), (1, 4), (4, 2), (2, 5), (5, 3)])])
    assert 2.0 in comprimentos(de_dict(d), BARROTE)
