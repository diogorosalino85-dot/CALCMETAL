"""Testes de integracao ponta-a-ponta: portico concreto armado e estrutura mista."""
import pytest

from calcmetal import geradores
from calcmetal.arquivo import de_dict
import calcular
import servidor


def test_portico_concreto_ponta_a_ponta():
    d = geradores.portico_concreto({'vaos': 2, 'comprimento_vao': 5.0, 'pavimentos': 2, 'concreto': 'C25'})
    m = de_dict(d)
    assert m.validar() == []
    r = calcular.executar(m, 'portico_concreto')
    assert 'erro' not in r
    # Todas as barras verificadas pela NBR 6118
    for bid, dr in r['dim'].items():
        assert dr['erro'] is None
        assert dr['norma'] == 'NBR 6118'
        assert dr.get('concreto') is not None
    api_r = servidor.api_calcular(d)
    assert api_r['ok'] is True
    assert len(api_r['dim']) == len(m.barras)


def test_estrutura_mista_coexistencia_completa():
    d = geradores.estrutura_mista({'vao': 8.0, 'concreto': 'C30', 'perfil_viga_mista': 'W 250 x 32.7'})
    m = de_dict(d)
    assert m.validar() == []
    r = calcular.executar(m, 'estrutura_mista')
    assert 'erro' not in r
    normas = {dr['norma'] for dr in r['dim'].values()}
    assert 'NBR 6118' in normas
    assert 'NBR 8800 (Mista)' in normas
    assert 'NBR 14762' in normas
    # Verifica API do servidor + lista_material sem quebrar com concreto
    api_r = servidor.api_calcular(d)
    assert api_r['ok'] is True
    assert api_r['lista_material']['total_kg'] > 0
    # Garante que nenhuma barra falhou com excecao interna
    for bid, dr in api_r['dim'].items():
        assert not dr.get('erro'), f'Barra {bid} com erro: {dr.get("erro")}'


def test_projeto_unico_aco_concreto_ret_circ_mistas_e_painel():
    """Garante que aco, concreto (retangular e circular), viga mista, pilar misto e painel m2
    coexistem e calculam no mesmo modelo mesmo quando material_padrao = C25."""
    modelo = {
        'descricao': 'Projeto unico multi-material',
        'material_padrao': 'C25',
        'concreto_padrao': 'C25',
        'peso_proprio': 'PP',
        'nos': [
            {'id': 1, 'x': 0, 'y': 0, 'z': 0, 'apoio': 'engaste'},
            {'id': 2, 'x': 5, 'y': 0, 'z': 0, 'apoio': 'engaste'},
            {'id': 3, 'x': 10, 'y': 0, 'z': 0, 'apoio': 'engaste'},
            {'id': 4, 'x': 0, 'y': 0, 'z': 3.5, 'apoio': 'livre'},
            {'id': 5, 'x': 5, 'y': 0, 'z': 3.5, 'apoio': 'livre'},
            {'id': 6, 'x': 10, 'y': 0, 'z': 3.5, 'apoio': 'livre'},
            {'id': 7, 'x': 0, 'y': 4, 'z': 3.5, 'apoio': 'articulado'},
            {'id': 8, 'x': 5, 'y': 4, 'z': 3.5, 'apoio': 'articulado'},
        ],
        'barras': [
            # Pilar concreto retangular
            {'id': 1, 'ni': 1, 'nf': 4, 'secao': 'CONC 250x400'},
            # Pilar concreto circular
            {'id': 2, 'ni': 2, 'nf': 5, 'secao': 'CONC_CIRC 350'},
            # Pilar misto preenchido (sem material explicito, deve virar aco automaticamente!)
            {'id': 3, 'ni': 3, 'nf': 6, 'secao': 'PMISTA BOX 200x200x6.3 C30'},
            # Viga concreto retangular
            {'id': 4, 'ni': 4, 'nf': 5, 'secao': 'CONC 200x500'},
            # Viga mista aco-concreto
            {'id': 5, 'ni': 5, 'nf': 6, 'secao': 'VMISTA W 250 x 32.7 + 120x1500'},
            # Barra metalica pura
            {'id': 6, 'ni': 4, 'nf': 7, 'secao': 'W 200 x 35.9'},
            {'id': 7, 'ni': 5, 'nf': 8, 'secao': 'W 200 x 35.9'},
        ],
        'cargas_barras': [
            {'caso': 'SC', 'barra': 4, 'q': [0, 0, -8.0]},
        ],
        'paineis': [
            {
                'id': 1, 'nome': 'Laje 1', 'nos': [4, 5, 8, 7], 'receptoras': {'barras': [6, 7]},
                'cargas': [{'caso': 'SC', 'valor': 2.5, 'direcao': 'Z', 'area': 'real'}],
            },
        ],
        'acoes': {
            'PP': {'natureza': 'permanente', 'categoria': 'moldada_local'},
            'SC': {'natureza': 'variavel', 'categoria': 'uso_comercial'},
        },
        'gerar_combinacoes': True,
    }
    m = de_dict(modelo)
    assert m.validar() == []
    r = calcular.executar(m, 'multi_material')
    assert 'erro' not in r
    normas = {dr['norma'] for dr in r['dim'].values()}
    assert 'NBR 6118' in normas
    assert 'NBR 8800' in normas
    assert 'NBR 8800 (Mista)' in normas
    assert 'NBR 8800 (Pilar Misto)' in normas
    # Painel deve ter distribuido carga nas barras 6 e 7
    assert any(c.barra in (6, 7) for c in m.cargas_dist if c.caso == 'SC')
    api_r = servidor.api_calcular(modelo)
    assert api_r['ok'] is True
    for bid, dr in api_r['dim'].items():
        assert not dr.get('erro'), f'Barra {bid} com erro: {dr.get("erro")}'


def test_otimizar_portico_concreto():
    from calcmetal.otimizar import otimizar
    d = geradores.portico_concreto({'vaos': 1, 'comprimento_vao': 5.0, 'pavimentos': 1, 'concreto': 'C25'})
    m = de_dict(d)
    r = otimizar(m, servidor.lista_perfis(), limite=1.0)
    assert r['vol_conc_antes'] > 0
    assert r['vol_conc_depois'] > 0
    assert r['sem_solucao'] == []
    # Pilares devem respeitar b >= 200 mm (NBR 6118 §13.2.3)
    for b in m.barras.values():
        sec = m.secoes[b.secao]
        a, c = m.nos[b.ni], m.nos[b.nf]
        if abs(c.z - a.z) > 0.5:
            assert sec.meta['b_mm'] >= 200.0
    for bid, dr in r['dim'].items():
        assert not dr.get('erro'), f'Barra {bid} erro: {dr.get("erro")}'
        assert dr['razao'] <= 1.001


def test_otimizar_estrutura_mista_e_pilar_misto():
    modelo = {
        'descricao': 'Otimizacao multi-material completa',
        'material_padrao': 'C25',
        'concreto_padrao': 'C25',
        'peso_proprio': 'PP',
        'nos': [
            {'id': 1, 'x': 0, 'y': 0, 'z': 0, 'apoio': 'engaste'},
            {'id': 2, 'x': 5, 'y': 0, 'z': 0, 'apoio': 'engaste'},
            {'id': 3, 'x': 10, 'y': 0, 'z': 0, 'apoio': 'engaste'},
            {'id': 4, 'x': 0, 'y': 0, 'z': 3.5, 'apoio': 'livre'},
            {'id': 5, 'x': 5, 'y': 0, 'z': 3.5, 'apoio': 'livre'},
            {'id': 6, 'x': 10, 'y': 0, 'z': 3.5, 'apoio': 'livre'},
        ],
        'barras': [
            {'id': 1, 'ni': 1, 'nf': 4, 'secao': 'CONC 400x400'},
            {'id': 2, 'ni': 2, 'nf': 5, 'secao': 'CONC_CIRC 500'},
            {'id': 3, 'ni': 3, 'nf': 6, 'secao': 'PMISTA BOX 300x300x9.5 C30'},
            {'id': 4, 'ni': 4, 'nf': 5, 'secao': 'VMISTA W 310 x 52 + 120x1500'},
            {'id': 5, 'ni': 5, 'nf': 6, 'secao': 'W 250 x 32.7'},
        ],
        'cargas_barras': [
            {'caso': 'SC', 'barra': [4, 5], 'q': [0, 0, -6.0]},
        ],
        'acoes': {
            'PP': {'natureza': 'permanente', 'categoria': 'moldada_local'},
            'SC': {'natureza': 'variavel', 'categoria': 'uso_comercial'},
        },
        'gerar_combinacoes': True,
    }
    res = servidor.api_otimizar(modelo, por_barra=False, limite=1.0)
    assert res['peso_aco_antes'] > 0
    assert res['vol_conc_antes'] > 0
    assert res['peso_depois'] <= res['peso_antes'] + 1e-3
    assert res['sem_solucao'] == []
    assert res['convergiu'] is True


def test_otimizar_respeita_els_viga_concreto():
    from calcmetal.otimizar import otimizar, razao_elu, razao_els
    modelo = {
        'descricao': 'Viga concreto governada por ELS',
        'material_padrao': 'C25',
        'concreto_padrao': 'C25',
        'peso_proprio': 'PP',
        'nos': [
            {'id': 1, 'x': 0, 'y': 0, 'z': 0, 'apoio': 'articulado'},
            {'id': 2, 'x': 6.0, 'y': 0, 'z': 0, 'apoio': [0, 1, 1, 0, 0, 0]},
        ],
        'barras': [
            {'id': 1, 'ni': 1, 'nf': 2, 'secao': 'CONC 140x300', 'funcao': 'viga'},
        ],
        'cargas_barras': [
            {'caso': 'SC', 'barra': 1, 'q': [0, 0, -5.0]},
        ],
        'acoes': {
            'PP': {'natureza': 'permanente', 'categoria': 'moldada_local'},
            'SC': {'natureza': 'variavel', 'categoria': 'uso_residencial'},
        },
        'gerar_combinacoes': True,
    }
    m = de_dict(modelo)
    r = otimizar(m, servidor.lista_perfis(), limite=1.0)
    assert r['sem_solucao'] == []
    assert razao_elu(r['dim'][1]) <= 1.001
    assert razao_els(r['dim'][1]) <= 1.001
    assert 'razao_elu' in r['trocas'][0]
    assert 'razao_els' in r['trocas'][0]
    assert r['trocas'][0]['governa'] in ('ELU', 'ELS')
    assert m.barras[1].secao != 'CONC 140x300'


def test_otimizar_respeita_els_viga_aco():
    from calcmetal.otimizar import otimizar, razao_elu, razao_els
    modelo = {
        'descricao': 'Viga aco governada por ELS (flecha)',
        'material_padrao': 'ASTM A572 GR50',
        'peso_proprio': 'PP',
        'nos': [
            {'id': 1, 'x': 0, 'y': 0, 'z': 0, 'apoio': 'articulado'},
            {'id': 2, 'x': 8.0, 'y': 0, 'z': 0, 'apoio': [0, 1, 1, 0, 0, 0]},
        ],
        'barras': [
            {'id': 1, 'ni': 1, 'nf': 2, 'secao': 'W 150 x 13', 'funcao': 'viga_piso', 'flambagem': {'Lb': 1.0, 'Lz': 1.0, 'Lt': 1.0}},
        ],
        'cargas_barras': [
            {'caso': 'SC', 'barra': 1, 'q': [0, 0, -4.5]},
        ],
        'acoes': {
            'PP': {'natureza': 'permanente', 'categoria': 'metalica'},
            'SC': {'natureza': 'variavel', 'categoria': 'uso_comercial'},
        },
        'gerar_combinacoes': True,
    }
    m = de_dict(modelo)
    r = otimizar(m, servidor.lista_perfis(), limite=1.0)
    assert r['sem_solucao'] == []
    assert razao_elu(r['dim'][1]) <= 1.001
    assert razao_els(r['dim'][1]) <= 1.001
    assert r['trocas'][0]['governa'] == 'ELS'
