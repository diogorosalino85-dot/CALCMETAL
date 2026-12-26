"""Contrato que a janela de combinacoes (web/combinacoes.js) usa: modos de gerar_combinacoes,
copia de automatica como manual e chave estavel (feature 001-combinacoes-modo-aplicacao)."""
import pytest
from calcmetal.acoes import chave
from calcmetal.arquivo import de_dict


def _modelo(combinacoes=None, gerar=True, desat=None):
    d = {
        'peso_proprio': 'PP',
        'nos': [{'id': 1, 'x': 0, 'y': 0, 'z': 0, 'apoio': 'articulado'}, {'id': 2, 'x': 4, 'y': 0, 'z': 0, 'apoio': 'articulado'},
                {'id': 3, 'x': 2, 'y': 0, 'z': 0}],
        'barras': [{'id': 1, 'ni': 1, 'nf': 3, 'secao': 'Ue 200x75x25x2.65'},
                   {'id': 2, 'ni': 3, 'nf': 2, 'secao': 'Ue 200x75x25x2.65'}],
        'cargas_nodais': [{'no': 3, 'caso': 'SC', 'Fz': -1.0}],
        'acoes': {'SC': {'natureza': 'variavel', 'categoria': 'uso_comercial'}},
        'combinacoes': combinacoes or {},
        'gerar_combinacoes': gerar,
    }
    if desat:
        d['combinacoes_desativadas'] = desat
    return de_dict(d)


def _tipo(m, t):
    return [n for n in m.combinacoes if m.tipo_combinacao.get(n, 'ELU') == t]


def test_chave_exemplo_de_referencia_do_cliente():
    assert chave({'SC': 1.5, 'CP': 1.25}) == '1.25*CP + 1.5*SC'
    assert chave({'_tipo': 'ELU', 'CP': 1.25, 'X': 0}) == '1.25*CP'


def test_tres_modos_de_gerar_combinacoes():
    manual = {'MINHA': {'_tipo': 'ELU', 'PP': 1.0, 'SC': 1.5}}
    tudo = _modelo(manual, gerar=True)
    assert 'MINHA' in tudo.combinacoes and len(_tipo(tudo, 'ELU')) > 1 and _tipo(tudo, 'ELS_rara')
    so_els = _modelo(manual, gerar='ELS')
    assert _tipo(so_els, 'ELU') == ['MINHA'] and _tipo(so_els, 'ELS_rara')
    nenhuma = _modelo(manual, gerar=False)
    assert list(nenhuma.combinacoes) == ['MINHA']


def test_copiar_automatica_como_minha_e_desativar_nao_duplica():
    auto = _modelo()
    nome = next(n for n in auto.combinacoes if auto.tipo_combinacao[n] == 'ELU')
    f = dict(auto.combinacoes[nome])
    m = _modelo({f'MINHA_{nome}': {'_tipo': 'ELU', **f}}, desat=[chave(f)])
    chaves = [chave(v) for v in m.combinacoes.values()]
    assert chaves.count(chave(f)) == 1                       # so a minha entra no calculo
    assert f'MINHA_{nome}' in m.combinacoes


def test_copiar_sem_desativar_duplicaria():
    """Documenta por que a janela desativa a chave da automatica ao copiar."""
    auto = _modelo()
    nome = next(n for n in auto.combinacoes if auto.tipo_combinacao[n] == 'ELU')
    f = dict(auto.combinacoes[nome])
    m = _modelo({f'MINHA_{nome}': {'_tipo': 'ELU', **f}})
    assert [chave(v) for v in m.combinacoes.values()].count(chave(f)) == 2


def test_desativar_todas_as_elu_e_erro():
    auto = _modelo()
    desat = [chave(auto.combinacoes[n]) for n in _tipo(auto, 'ELU')]
    with pytest.raises(ValueError, match='ELU'):
        _modelo(desat=desat)
