"""Vao real, esmagamento da alma (Anexo D), Lb por mesa e lista do nao verificado."""
import pytest
import calcular
from calcmetal import secoes as S, materiais
from calcmetal.arquivo import de_dict
from calcmetal.dimensionamento import nbr14762 as N
from calcmetal.dimensionamento.elementos import Elementos, membros
from calcmetal.dimensionamento.verificar import ESMAGAMENTO

FIX = [1, 1, 1, 1, 0, 0]


def rodar(xs, apoios, secao='Ue 200x75x25x2', q=-2.0, extra=(), nos_extra=(), **barra):
    d = dict(material_padrao='ASTM A572 GR50', nos=[dict(id=i + 1, x=x, y=0, z=0, **({'apoio': FIX} if x in apoios else {}))
                                                  for i, x in enumerate(xs)] + list(nos_extra),
             barras=[dict(id=i + 1, ni=i + 1, nf=i + 2, secao=secao, **barra) for i in range(len(xs) - 1)] + list(extra),
             cargas_barras=[dict(caso='CP', barra=i + 1, q=[0, 0, q]) for i in range(len(xs) - 1)],
             combinacoes={'U': {'_tipo': 'ELU', 'CP': 1.4}, 'S': {'_tipo': 'ELS_rara', 'CP': 1.0}},
             analise=dict(segunda_ordem=False))
    r = calcular.executar(de_dict(d))
    assert not r.get('erro'), r.get('erro')
    return r


def flecha_teorica(q, L, secao='Ue 200x75x25x2'):
    m = materiais.material('ASTM A572 GR50')
    return 5 * q * L**4 / (384 * m.E * S.por_nome(secao).Iy)


def test_flecha_da_viga_dividida_e_a_do_vao_inteiro():
    um, seis = rodar([0, 6], (0, 6)), rodar([0, 1, 2, 3, 4, 5, 6], (0, 6))
    assert um['dim'][1]['els']['desloc'] == pytest.approx(flecha_teorica(2.0, 6), rel=0.01)
    for i in range(1, 7):
        e = seis['dim'][i]['els']
        assert e['desloc'] == pytest.approx(um['dim'][1]['els']['desloc'], rel=0.01)
        assert e['razao'] == pytest.approx(um['dim'][1]['els']['razao'], rel=0.01)
        assert e['trecho']['razao'] < e['razao'] / 3           # o que o programa mostrava antes
    assert [e['barras'] for e in seis['elementos']] == [[1, 2, 3, 4, 5, 6]]


def test_vaos_param_no_apoio_do_meio_e_no_balanco():
    r = rodar([0, 2, 4, 6, 8, 9], (0, 4, 8))
    e = Elementos.de(r['an'])
    assert sorted((e.lista[0]['nos'][i], e.lista[0]['nos'][j], b) for i, j, b in e.vaos(e.lista[0])) == \
        [(1, 3, False), (3, 5, False), (5, 6, True)]
    ponta = r['dim'][5]['els']['vao']
    assert ponta['balanco'] and ponta['limite'] == pytest.approx(2 * 1 / 250)


def test_viga_que_chega_nao_e_apoio_e_a_que_sustenta_e():
    # viga 1-5 em X entre apoios; secundaria em Y pendurada no meio dela e apoiada nas pontas livres da principal
    nos = [dict(id=10, x=3, y=-2, z=0), dict(id=11, x=3, y=2, z=0)]
    sec = [dict(id=10, ni=10, nf=2, secao='Ue 200x75x25x2'), dict(id=11, ni=2, nf=11, secao='Ue 200x75x25x2')]
    r = rodar([0, 3, 6], (0, 6), extra=sec, nos_extra=nos)
    e = Elementos.de(r['an'])
    assert [(p['nos'][i], p['nos'][j]) for p in e.lista if 1 in p['barras'] for i, j, _ in e.vaos(p)] == [(1, 3)]
    assert {(p['nos'][i], p['nos'][j], b) for p in e.lista if 10 in p['barras'] for i, j, b in e.vaos(p)} == \
        {(2, 10, True), (2, 11, True)}


def test_rotula_separa_as_vigas():
    m = rodar([0, 3, 6], (0, 3, 6))['an'].m
    assert len(membros(m)) == 1
    m.barras[1].lib_f = (0, 0, 0, 0, 1, 0)
    assert len(membros(m)) == 2


def test_anexo_d_contra_conta_manual():
    # Ue 125x50x17x1,5, fy 250, c = 100 mm, forca interna, uma mesa: conta feita a mao no mezanino Halau = 9,896 kN
    mat = materiais.material('ASTM A572 GR50')
    mat = type(mat)(**{**mat.__dict__, 'fy': 250e3}) if hasattr(mat, '__dict__') else mat
    ue = S.por_nome('Ue 125x50x17x1,5')
    h, t = 125 - 4 * 1.5, 1.5
    F = 15.8 * t**2 * 250 * (1 - 0.23) * (1 + 0.14 * (100 / t)**0.5) * (1 - 0.01 * (h / t)**0.5) / 1.35 / 1000
    assert F == pytest.approx(9.896, abs=0.01)
    assert N.esmagamento_alma(ue, mat, 0.100, True) == pytest.approx(F, rel=1e-6)
    assert N.esmagamento_alma(ue, mat, 0.005, True) == N.esmagamento_alma(ue, mat, 0.020, True)     # minimo de 20 mm
    assert N.esmagamento_alma(S.por_nome('CU 200x50x3'), mat, 0.1, True) is None                   # caixa: fora das tabelas
    # costa com costa: 2 almas
    assert N.esmagamento_alma(S.por_nome('2Ue 200x75x25x2'), mat, 0.05, True) == \
        pytest.approx(N.esmagamento_alma(S.por_nome('IE 200x75x25x2'), mat, 0.05, True))


def test_esmagamento_largura_suposta_pede_dado_e_informada_reprova():
    r = rodar([0, 3], (0, 3), q=-4.5)
    e = r['dim'][1]['esmagamento']
    assert e['origem'] == 'adotado' and e['F'] == pytest.approx(1.4 * 4.5 * 3 / 2, rel=1e-3)
    assert e['conferir'] and e['c_min'] > 0.020 and ESMAGAMENTO not in r['dim'][1]['por_verif']
    assert any(1 in p['barras'] and p['titulo'] == 'Largura do apoio não informada' for p in r['pendencias'])
    r = rodar([0, 3], (0, 3), q=-4.5, flambagem=dict(c_apoio=0.020))
    assert r['dim'][1]['verif'] == ESMAGAMENTO and r['dim'][1]['razao'] > 1 and r['n_falha'] == 1
    r = rodar([0, 3], (0, 3), q=-4.5, flambagem=dict(c_apoio=e['c_min']))
    assert r['dim'][1]['por_verif'][ESMAGAMENTO][0] <= 1
    assert rodar([0, 3], (0, 3), q=-4.5, flambagem=dict(c_apoio=0))['dim'][1]['esmagamento'] is None
    assert rodar([0, 3], (0, 3), q=-4.5, funcao='terca')['dim'][1]['esmagamento'] is None


def test_esmagamento_usa_a_largura_da_barra_que_apoia():
    pilar = [dict(id=9, ni=9, nf=2, secao='TR 100x100x3')]
    r = rodar([0, 3, 6], (0, 6), extra=pilar, nos_extra=[dict(id=9, x=3, y=0, z=-3, apoio=[1] * 6)])
    F, c, origem = Elementos.de(r['an']).cargas_na_alma(Elementos.de(r['an']).de_barra[1], r['elu'])[2]['forcas']['U']
    assert origem == 'modelo' and c == pytest.approx(0.100, abs=1e-6) and F > 0


def test_lb_da_mesa_inferior_so_vale_no_momento_negativo():
    base = dict(Lb=0.5, Lz=0.5, Lt=0.5, c_apoio=0)
    a = rodar([0, 4, 8], (0, 4, 8), flambagem=base)
    b = rodar([0, 4, 8], (0, 4, 8), flambagem=dict(base, Lb_inf=4.0))
    assert b['dim'][1]['razao'] > a['dim'][1]['razao'] * 1.1             # apoio central: mesa inferior comprimida
    assert a['dim'][1]['M_neg'] > 0 and any(p['titulo'].startswith('Momento negativo') for p in a['pendencias'])
    assert not any(p['titulo'].startswith('Momento negativo') for p in b['pendencias'])
    c, d = (rodar([0, 6], (0, 6), flambagem=f) for f in (base, dict(base, Lb_inf=6.0)))   # biapoiada: so positivo
    assert c['dim'][1]['razao'] == pytest.approx(d['dim'][1]['razao'])


def test_perfil_ie_tem_o_mesmo_cortante_de_2_ue():
    mat = materiais.material('ASTM A572 GR50')
    ie, ue = S.por_nome('IE 200x75x25x2'), S.por_nome('Ue 200x75x25x2')
    for eixo in 'yz':
        assert N.cortante(ie, mat, eixo) == pytest.approx(2 * N.cortante(ue, mat, eixo))
