"""Eixos de referencia da interface (chave "eixos" do modelo): nome nas pranchas e nenhum efeito no calculo."""
import calcular
from calcmetal import geradores
from calcmetal import pranchas as PR
from calcmetal.arquivo import de_dict
from calcmetal.pranchas.planta_formas import nome_eixo


def _modelo(eixos=None):
    d = geradores.portico_concreto({'vaos': 2, 'comprimento_vao': 5.0, 'pavimentos': 1})
    if eixos:
        d['eixos'] = eixos
    m = de_dict(d)
    return d, m, calcular.executar(m, 't')


def _svg(eixos=None):
    d, m, r = _modelo(eixos)
    return r, ' '.join(PR.exportar_svg(p) for p in PR.gerar_pranchas(d, m, r, {'formato': 'A3'}))


def test_nome_do_usuario_e_padrao():
    _, m, _ = _modelo({'x': [{'n': 'E1', 'p': 0}, {'n': 'E2', 'p': 5}]})
    assert nome_eixo(0, False, 0.0, m) == 'E1' and nome_eixo(1, False, 5.0, m) == 'E2'
    assert nome_eixo(1, False, 2.0, m) == "E1'"          # fora dos eixos do usuario: nao repete nome
    assert nome_eixo(1, True, 6.0, m) == 'B'             # direcao sem eixos do usuario: padrao
    assert nome_eixo(2, False) == '3'


def test_pranchas_usam_os_nomes_e_o_calculo_nao_muda():
    r0, s0 = _svg()
    r1, s1 = _svg({'x': [{'n': 'EIXO-K', 'p': 0}, {'n': 'EIXO-L', 'p': 5}, {'n': 'EIXO-M', 'p': 10}], 'y': [], 'z': [{'n': 'N1', 'p': 0}]})
    assert 'EIXO-L' not in s0 and all(n in s1 for n in ('EIXO-K', 'EIXO-L', 'EIXO-M'))
    assert {k: v['razao'] for k, v in r0['dim'].items()} == {k: v['razao'] for k, v in r1['dim'].items()}
