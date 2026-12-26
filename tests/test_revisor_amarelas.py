"""Decisoes do Revisor (Reversa, 2026-11-30): itens 🟡 de calculo.
dimensionamento Q-03, acoes Q-02, vento Q-01/Q-02/Q-04, cargas Q-01 a Q-04,
ligacoes Q-01/Q-02/Q-03/Q-05/Q-06, otimizacao Q-01 a Q-04."""
import pytest
from calcmetal import secoes as S, capacidade as CAP, ligacoes, detalhamento as D, vento as V
from calcmetal.acoes import ErroAcoes, gerar
from calcmetal.arquivo import de_dict
from calcmetal.materiais import material
from calcmetal.otimizar import otimizar, _SEC


# ---------------- dimensionamento Q-03: limite_flecha = 0 desliga o ELS ----------------

def _viga(lim=None):
    b = {'id': 1, 'ni': 1, 'nf': 2, 'secao': 'Ue 100x50x17x2'}
    if lim is not None:
        b['limite_flecha'] = lim
    return de_dict({'peso_proprio': 'PP',
                    'nos': [{'id': 1, 'x': 0, 'y': 0, 'z': 0, 'apoio': 'articulado'},
                            {'id': 2, 'x': 6, 'y': 0, 'z': 0, 'apoio': [0, 1, 1, 1, 0, 0]}],
                    'barras': [b],
                    'cargas_barras': [{'caso': 'SC', 'barra': 1, 'q': [0, 0, -1.0]}],
                    'acoes': {'SC': {'natureza': 'variavel', 'categoria': 'uso_comercial'}},
                    'gerar_combinacoes': True})


def test_limite_flecha_zero_nao_verifica():
    from calcmetal.otimizar import analisar
    from calcmetal.dimensionamento.verificar import verificar_barra
    for lim, tem in ((None, True), (0, False), (300, True)):
        m = _viga(lim)
        an, elu, els = analisar(m)
        d = verificar_barra(an, m.barras[1], elu, els)
        assert (d.get('els') is not None) == tem


# ---------------- acoes Q-02: validacao de gama e psi ----------------

@pytest.mark.parametrize('caso, trecho', [
    ({'natureza': 'permanente', 'categoria': 'metalica', 'gama': 1.25}, '"gama" da permanente'),
    ({'natureza': 'permanente', 'categoria': 'metalica', 'gama': [1.25]}, '"gama" da permanente'),
    ({'natureza': 'variavel', 'categoria': 'vento', 'gama': [1.4, 1.0]}, '"gama" da variavel'),
    ({'natureza': 'variavel', 'categoria': 'vento', 'psi': [0.6, 0.3]}, '"psi"'),
    ({'natureza': 'variavel', 'categoria': 'vento', 'psi': [0.6, 0.3, 1.5]}, '"psi"'),
])
def test_gama_psi_invalidos(caso, trecho):
    with pytest.raises(ErroAcoes, match=trecho) as e:
        gerar({'MEU_CASO': caso})
    assert 'MEU_CASO' in str(e.value)


def test_gama_psi_validos():
    r = gerar({'G': {'natureza': 'permanente', 'categoria': 'metalica', 'gama': [1.3, 1.0]},
               'V': {'natureza': 'variavel', 'categoria': 'vento', 'gama': 1.4, 'psi': [0.6, 0.3, 0.0]}})
    assert r


# ---------------- vento Q-01 / Q-02 / Q-04 ----------------

def _portico(dz=0.0, **vento):
    cfg = {'V0': 35, 'categoria': 'IV', 'a': 30, 'b': 10, 'h': 5, 'largura_influencia': 5, 'cpi': [0],
           'barras': {'parede_esq': [1], 'parede_dir': [2], 'telhado_esq': [3], 'telhado_dir': [4]}}
    cfg.update(vento)
    return de_dict({
        'peso_proprio': None,
        'nos': [{'id': 1, 'x': 0, 'y': 0, 'z': dz, 'apoio': 'engaste'}, {'id': 2, 'x': 10, 'y': 0, 'z': dz, 'apoio': 'engaste'},
                {'id': 3, 'x': 0, 'y': 0, 'z': 5 + dz}, {'id': 4, 'x': 5, 'y': 0, 'z': 5.5 + dz},
                {'id': 5, 'x': 10, 'y': 0, 'z': 5 + dz}],
        'barras': [{'id': 1, 'ni': 1, 'nf': 3, 'secao': 'BOX 150x60x3'}, {'id': 2, 'ni': 2, 'nf': 5, 'secao': 'BOX 150x60x3'},
                   {'id': 3, 'ni': 3, 'nf': 4, 'secao': 'Ue 200x75x25x2.65'}, {'id': 4, 'ni': 4, 'nf': 5, 'secao': 'Ue 200x75x25x2.65'}],
        'vento': cfg})


def test_portico_z_desconta_base():
    for dz in (0.0, 3.0, -1.0):
        info = _portico(dz).info_vento
        assert info['z'] == pytest.approx(5.5)
        assert info['z0'] == pytest.approx(dz)
    assert any('base z0' in l for l in V.memoria(_portico(3.0).info_vento))


@pytest.mark.parametrize('campo, valor, trecho', [
    ('categoria', 'VI', 'Categoria'), ('classe', 'D', 'Classe'), ('grupo_S3', 7, 'Grupo S3')])
def test_vento_entradas_invalidas(campo, valor, trecho):
    with pytest.raises(Exception, match=trecho) as e:     # classe pela nome: outros testes recarregam o motor
        _portico(**{campo: valor})
    assert type(e.value).__name__ == 'ErroVento'


def test_cpi_repetido_sai_com_aviso():
    m1, m2 = _portico(cpi=[0]), _portico(cpi=[0, 0.0])
    assert m2.info_vento['entrada']['cpi'] == [0.0]
    assert any('repetido' in a for a in m2.info_vento['avisos'])
    q1 = [c.qi for c in m1.cargas_dist]
    q2 = [c.qi for c in m2.cargas_dist]
    assert q1 == q2                                 # nao dobra a carga


def test_tab8_fora_do_campo_avisa():
    # telhado de uma agua estreito e alto: h/b >= 2
    nos = [{'id': 1, 'x': 0, 'y': 0, 'z': 0, 'apoio': 'engaste'}, {'id': 2, 'x': 2, 'y': 0, 'z': 0, 'apoio': 'engaste'},
           {'id': 3, 'x': 2, 'y': 2, 'z': 0, 'apoio': 'engaste'}, {'id': 4, 'x': 0, 'y': 2, 'z': 0, 'apoio': 'engaste'},
           {'id': 5, 'x': 0, 'y': 0, 'z': 8}, {'id': 6, 'x': 2, 'y': 0, 'z': 8.5},
           {'id': 7, 'x': 2, 'y': 2, 'z': 8.5}, {'id': 8, 'x': 0, 'y': 2, 'z': 8}]
    sec = 'Ue 100x50x17x2'
    barras = [{'id': i + 1, 'ni': a, 'nf': b, 'secao': sec} for i, (a, b) in enumerate(
        [(1, 5), (2, 6), (3, 7), (4, 8), (5, 6), (6, 7), (7, 8), (8, 5)])]
    paineis = [{'id': 1, 'nos': [5, 6, 7, 8]}, {'id': 2, 'nos': [1, 2, 6, 5]}, {'id': 3, 'nos': [2, 3, 7, 6]},
               {'id': 4, 'nos': [3, 4, 8, 7]}, {'id': 5, 'nos': [4, 1, 5, 8]}]
    m = de_dict({'peso_proprio': None, 'nos': nos, 'barras': barras, 'paineis': paineis,
                 'vento': {'modo': 'paineis', 'V0': 35, 'categoria': 'IV', 'cpi': [0]}})
    info = m.info_vento
    assert info['uma_agua']
    assert any('h/b' in a for a in info['avisos'])
    assert any('ATENCAO: Telhado de uma agua' in l for l in V.memoria(info))


# ---------------- cargas Q-01 a Q-03 (paineis) ----------------

def _laje(paineis, z_terca=0.0):
    nos, barras = [], []
    for j, y in enumerate((0.0, 1.0, 3.0)):
        for i, x in enumerate((0.0, 4.0)):
            nos.append({'id': 10 * j + i + 1, 'x': x, 'y': y, 'z': z_terca if j == 1 else 0.0, 'apoio': 'articulado'})
    for j in range(3):
        barras.append({'id': j + 1, 'ni': 10 * j + 1, 'nf': 10 * j + 2, 'secao': 'Ue 100x50x17x2'})
    return {'nos': nos, 'barras': barras, 'paineis': paineis,
            'acoes': {'G': {'natureza': 'permanente', 'categoria': 'metalica'}}}


def test_receptora_pedida_e_descartada_avisa():
    d = _laje([{'id': 1, 'nos': [1, 2, 21, 22], 'receptoras': {'barras': [1, 2, 3, 99]},
                'cargas': [{'caso': 'G', 'valor': 1.0}]}], z_terca=0.03)
    m = de_dict(d)
    av = ' '.join(m.avisos_paineis)
    assert '2 (fora do plano' in av and '99 (inexistente)' in av
    assert '1 (' not in av


def test_painel_concavo_avisa():
    d = _laje([{'id': 1, 'nos': [1, 2, 21, 22, 12], 'cargas': [{'caso': 'G', 'valor': 1.0}]}])
    d['nos'][3]['x'] = 2.0             # no 12 em (2, 1): interior do casco
    m = de_dict(d)
    assert any('interior do contorno' in a for a in m.avisos_paineis)
    m2 = de_dict(_laje([{'id': 1, 'nos': [1, 2, 21, 22], 'cargas': [{'caso': 'G', 'valor': 1.0}]}]))
    assert not any('interior' in a for a in m2.avisos_paineis)


def test_2d_lado_sem_receptora_avisa():
    d = _laje([{'id': 1, 'nos': [1, 2, 21, 22], 'distribuicao': 2, 'cargas': [{'caso': 'G', 'valor': 1.0}]}])
    m = de_dict(d)               # so as tercas em y: os lados x = 0 e x = 4 ficam sem receptora
    assert any('sem barra receptora' in a for a in m.avisos_paineis)
    d['barras'] += [{'id': 10 + k, 'ni': a, 'nf': b, 'secao': 'Ue 100x50x17x2'}
                    for k, (a, b) in enumerate([(1, 11), (11, 21), (2, 12), (12, 22)])]
    m = de_dict(d)
    assert not any('sem barra receptora' in a for a in m.avisos_paineis)


# ---------------- cargas Q-04 (cargas moveis) ----------------

def _movel(*cms, **extra):
    d = dict(nos=[dict(id=1, x=0, y=0, z=0, apoio='articulado'), dict(id=2, x=8, y=0, z=0, apoio=[0, 1, 1, 1, 0, 0])],
             barras=[dict(id=1, ni=1, nf=2, secao='W 200 X 26.6')], peso_proprio=None, cargas_moveis=list(cms))
    d.update(extra)
    return de_dict(d)


def test_movel_nome_repetido_e_passo_minimo():
    cm = dict(nome='PR', barras=[1], passo=0.5, cargas=[dict(F=[0, 0, -10], d=0)])
    with pytest.raises(ValueError, match='repetido'):
        _movel(cm, dict(cm))
    with pytest.raises(ValueError, match='passo'):
        _movel(dict(cm, passo=0.004))
    with pytest.raises(ValueError, match='ja existe caso'):
        _movel(cm, cargas_nodais=[dict(no=2, caso='PR@+1.00', Fz=-1)])
    assert _movel(cm, dict(cm, nome='PR2'))


# ---------------- ligacoes Q-01 / Q-02 / Q-03 ----------------

BANZO, BANZO2, DIAG = 'Ue 100 x 50 x 17 x 1.5', 'Ue 100 x 50 x 17 x 2', 'U 50 x 25 x 1.2'


def _env(N):
    z = [0.0, '', 0.0, '']
    return {bid: {'N': [-n, 'C1', n, 'C1'], 'Vy': z, 'Vz': z, 'T': z, 'My': z, 'Mz': z} for bid, n in N.items()}


def test_no_emenda_apoio_sem_soldadas_aparece():
    m = de_dict(dict(peso_proprio=None, material_padrao='ZAR-250',
                     nos=[{'id': 1, 'x': 0, 'y': 0, 'z': 0}, {'id': 2, 'x': 1, 'y': 0, 'z': 0, 'apoio': 'articulado'},
                          {'id': 3, 'x': 2, 'y': 0, 'z': 0}],
                     barras=[{'id': 1, 'ni': 1, 'nf': 2, 'secao': BANZO}, {'id': 2, 'ni': 2, 'nf': 3, 'secao': BANZO2}]))
    r = D.ligacoes_soldadas(m, _env({1: 10.0, 2: 10.0}))
    (no,) = [n for n in r['nos'] if n['no'] == 2]
    assert no['tipo'] == 'emenda + apoio'
    assert any('emenda' in a for a in no['avisos']) and any('apoio' in a for a in no['avisos'])
    assert any('no(s) com aviso' in a for a in r['avisos'])


def _trelica():
    nos = [{'id': 1, 'x': 0, 'y': 0, 'z': 0}, {'id': 2, 'x': 1, 'y': 0, 'z': 0}, {'id': 3, 'x': 2, 'y': 0, 'z': 0},
           {'id': 4, 'x': 1, 'y': 0, 'z': 1}, {'id': 5, 'x': 2, 'y': 0, 'z': 1}]
    barras = [{'id': 1, 'ni': 1, 'nf': 2, 'secao': BANZO}, {'id': 2, 'ni': 2, 'nf': 3, 'secao': BANZO},
              {'id': 3, 'ni': 2, 'nf': 4, 'secao': DIAG, 'lib_i': 'rotula', 'lib_f': 'rotula'},
              {'id': 4, 'ni': 2, 'nf': 5, 'secao': DIAG, 'lib_i': 'rotula', 'lib_f': 'rotula'}]
    m = de_dict(dict(peso_proprio=None, material_padrao='ZAR-250', nos=nos, barras=barras))
    m.materiais['CHAPA'] = material('ASTM A572 GR50')
    return m


def test_resumo_avisos_e_material_gusset():
    m = _trelica()
    r = D.ligacoes_soldadas(m, _env({1: 20.0, 2: 20.0, 3: 400.0, 4: 10.0}))
    assert any('nao atendem' in a for a in r['avisos'])
    with pytest.raises(ValueError, match='material do gusset'):
        D.ligacoes_soldadas(m, _env({1: 20.0, 2: 20.0, 3: 4.0, 4: 10.0}), gussets=[2], material_gusset='NAO EXISTE')
    a = D.ligacoes_soldadas(m, _env({1: 20.0, 2: 20.0, 3: 4.0, 4: 10.0}), gussets=[2])
    b = D.ligacoes_soldadas(m, _env({1: 20.0, 2: 20.0, 3: 4.0, 4: 10.0}), gussets=[2], material_gusset='CHAPA')
    mc = m.materiais['CHAPA']
    c = D.ligacoes_soldadas(m, _env({1: 20.0, 2: 20.0, 3: 4.0, 4: 10.0}), gussets=[2],
                            fy_gusset=mc.fy / 1000, fu_gusset=mc.fu / 1000)
    assert a['chapas'] and b['chapas']
    assert b['chapas'][0]['razao'] == pytest.approx(c['chapas'][0]['razao'])
    assert b['chapas'][0]['razao'] != pytest.approx(a['chapas'][0]['razao'])


# ---------------- ligacoes Q-05 / Q-06 ----------------

BASE = {'norma': '8800', 'd': 16, 'n': 2, 'planos': 1, 't': 8, 'fu': 400, 'Fv': 50}


def test_parafuso_desconhecido():
    with pytest.raises(ValueError, match='nao existe na tabela'):
        ligacoes.parafusos({**BASE, 'parafuso': 'A325'})
    r = ligacoes.parafusos({**BASE, 'parafuso': 'A325', 'fub': 825})
    assert any('fora da tabela' in a for a in r['avisos'])
    r = ligacoes.parafusos({**BASE, 'parafuso': 'ASTM A325 (d <= 24)'})
    assert not any('fora da tabela' in a for a in r['avisos'])


def test_rasgamento_14762_texto_com_s_zero():
    r = ligacoes.parafusos({**BASE, 'norma': '14762', 't': 2, 'e': 30, 's': 0, 'parafuso': 'ASTM A307'})
    v = next(x for x in r['verificacoes'] if x['nome'].startswith('rasgamento'))
    assert 'x 30.0 x' in v['formula'] and '-' not in v['formula'].split('=')[1]


# ---------------- otimizacao Q-01 / Q-02 ----------------

def _terca():
    return de_dict({'peso_proprio': 'PP',
                    'nos': [{'id': 1, 'x': 0, 'y': 0, 'z': 0, 'apoio': 'articulado'},
                            {'id': 2, 'x': 6, 'y': 0, 'z': 0, 'apoio': [0, 1, 1, 1, 0, 0]}],
                    'barras': [{'id': 1, 'ni': 1, 'nf': 2, 'secao': 'Ue 150x60x20x2'}],
                    'cargas_barras': [{'caso': 'SC', 'barra': 1, 'q': [0, 0, -0.5]}],
                    'acoes': {'SC': {'natureza': 'variavel', 'categoria': 'uso_comercial'}},
                    'gerar_combinacoes': True})


def test_otimizar_limpa_cache_e_sem_solucao_pela_taxa_final():
    _SEC['LIXO'] = object()
    r = otimizar(_terca(), ['Ue 100x50x17x2', 'Ue 150x60x20x2', 'Ue 200x75x25x2.65'])
    assert 'LIXO' not in _SEC
    assert all('mais_pesado_da_familia' in t for t in r['trocas'])
    assert {s['grupo'] for s in r['sem_solucao']} == {t['grupo'] for t in r['trocas'] if t['razao'] > 1.0}


def test_otimizar_sem_solucao_quando_nao_passa():
    m = _terca()
    m.cargas_dist[0].qi = m.cargas_dist[0].qf = (0, 0, -50.0)
    r = otimizar(m, ['Ue 100x50x17x2', 'Ue 150x60x20x2'])
    assert r['sem_solucao'] and r['trocas'][0]['razao'] > 1.0
    assert not r['trocas'][0]['mais_pesado_da_familia']


# ---------------- otimizacao Q-03: lim_flecha ausente no servidor = 250 ----------------

def test_api_capacidade_lim_flecha_padrao():
    import servidor
    base = {'perfil': 'Ue 200x75x25x2.65', 'aco': 'ZAR-345', 'L': 6, 'tipo': 'q', 'curva': {'Lmin': 3, 'Lmax': 3}}
    sem = servidor.api_capacidade(dict(base))
    zero = servidor.api_capacidade(dict(base, lim_flecha=0))
    r_sem, r_zero = sem['resultados'][0], zero['resultados'][0]
    assert r_sem['els'] is not None and r_zero['els'] is None


# ---------------- otimizacao Q-04 (TT-06 / TT-07): resultados atuais da calculadora ----------------
# Base de comparacao registrada em 2026-11-30 (depois das correcoes 3 e 20), ZAR-345, biapoiada.

TT06 = {
    'Ue 200x75x25x2.65': (1.6865, 0.4986, 75.8324, 0.7254),
    'Ue 150x60x20x2': (0.5436, 0.1373, 30.0154, 0.2083),
    'U 150x50x2.65': (0.4591, 0.0804, 15.8294, 0.1301),
}
TT07 = {
    'Ue 200x75x25x2.65': (11.7833, 4.1046, 1.6865),
    'Ue 150x60x20x2': (4.6685, 1.3511, 0.5436),
    'U 150x50x2.65': (4.0351, 1.2726, 0.4595),   # menor entre resistencia direta e larguras efetivas
}


@pytest.mark.parametrize('nome', list(TT06))
def test_tt06_capacidade(nome):
    s, mat = S.por_nome(nome), material('ZAR-345')
    q_trav, q_sup, Nc, q_sem_els = TT06[nome]
    assert CAP.capacidade(s, mat, 6.0, tipo='q', trav_lateral=[3.0], memoria=False)['max'] == pytest.approx(q_trav, rel=1e-3)
    assert CAP.capacidade(s, mat, 6.0, tipo='q', aplicacao='superior', memoria=False)['max'] == pytest.approx(q_sup, rel=1e-3)
    assert CAP.capacidade(s, mat, 3.0, tipo='compressao', memoria=False)['max'] == pytest.approx(Nc, rel=1e-3)
    assert CAP.capacidade(s, mat, 6.0, tipo='q', lim_flecha=0, memoria=False)['max'] == pytest.approx(q_sem_els, rel=1e-3)


@pytest.mark.parametrize('nome', list(TT07))
def test_tt07_curva(nome):
    c = CAP.curva(S.por_nome(nome), material('ZAR-345'), 'biapoiada', [0.5], [], Lmin=3, Lmax=6, passo=1.5)
    assert [x['L'] for x in c] == pytest.approx([3.0, 4.5, 6.0])
    assert [float(x['max']) for x in c] == pytest.approx(list(TT07[nome]), rel=1e-3)
