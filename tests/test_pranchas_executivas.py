"""Pranchas executivas: diagramacao sem sobreposicao, quantitativos, paginacao, carimbo e pendencias."""
import io
import re

import ezdxf
import pymupdf
import pytest

from calcmetal import geradores, pranchas as PR
from calcmetal.arquivo import de_dict
from calcmetal.pranchas.modelo_prancha import (
    LEGENDA_LARGURA_MM, Cota, Grupo, Texto, altura_carimbo, expandir_cota, limites, primitivas,
)
import calcular


def _edificio(nx=2, ny=1, nz=2, viga='CONC 200x500', pilar='CONC 250x400'):
    base = geradores.portico_concreto({})
    nos, barras, vigas, idn = [], [], [], {}
    for k in range(nz + 1):
        for j in range(ny + 1):
            for i in range(nx + 1):
                n = {'id': len(nos) + 1, 'x': i * 5.0, 'y': j * 4.0, 'z': k * 3.0}
                if k == 0:
                    n['apoio'] = 'engaste'
                idn[i, j, k] = n['id']
                nos.append(n)

    def barra(a, z, sec, f):
        barras.append({'id': len(barras) + 1, 'ni': a, 'nf': z, 'secao': sec, 'material': 'C25', 'funcao': f})
        return len(barras)
    for k in range(nz):
        for j in range(ny + 1):
            for i in range(nx + 1):
                barra(idn[i, j, k], idn[i, j, k + 1], pilar, 'pilar')
        for j in range(ny + 1):
            vigas += [barra(idn[i, j, k + 1], idn[i + 1, j, k + 1], viga, 'viga') for i in range(nx)]
        for j in range(ny):
            vigas += [barra(idn[i, j, k + 1], idn[i, j + 1, k + 1], viga, 'viga') for i in range(nx + 1)]
    c0 = base['cargas_barras'][0]['barra']
    cargas = [{**c, 'barra': v} for v in vigas for c in base['cargas_barras'] if c['barra'] == c0]
    return {**base, 'nos': nos, 'barras': barras, 'cargas_barras': cargas}


CASOS = {
    'edificio': (_edificio(), {'incluir_fundacoes': True}),
    'edificio_t_circ': (_edificio(2, 1, 1, 'CONC_T 600x100x200x700', 'CONC_CIRC 400'),
                        {'incluir_fundacoes': True, 'fundacoes_opcoes': {'tipo': 'bloco'}}),
    'mista': (geradores.estrutura_mista({'vao': 8.0}), {}),
    'galpao': (geradores.galpao({'vao': 15.0, 'pe_direito': 6.0}), {'incluir_fundacoes': True}),
    'trelica': (geradores.trelica({}), {}),
}


@pytest.fixture(scope='module')
def calculados():
    out = {}
    for nome, (d, op) in CASOS.items():
        m = de_dict(d)
        r = calcular.executar(m, nome)
        assert not r.get('erro'), nome
        out[nome] = (d, m, r, op)
    return out


def _gerar(calc, nome, **op):
    d, m, r, op0 = calc[nome]
    return PR.gerar_pranchas(d, m, r, {**op0, **op})


def _textos(pr):
    return [t.texto for t in primitivas(pr.itens) if isinstance(t, Texto)]


@pytest.mark.parametrize('formato', ['A4', 'A3', 'A2', 'A1', 'A0'])
@pytest.mark.parametrize('nome', list(CASOS))
def test_nada_se_sobrepoe_nem_sai_da_margem(calculados, nome, formato):
    for pr in _gerar(calculados, nome, formato=formato):
        x0, y0, x1, y1 = pr.area_util
        caixas = pr.caixas + [(x1 - LEGENDA_LARGURA_MM, y0, x1, y0 + altura_carimbo(formato))]
        assert len(caixas) > 1
        for i, a in enumerate(caixas):
            assert a[0] >= x0 - 0.1 and a[1] >= y0 - 0.1 and a[2] <= x1 + 0.1 and a[3] <= y1 + 0.1, (pr.id, a)
            for b in caixas[i + 1:]:
                dx, dy = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
                assert dx <= 0.1 or dy <= 0.1, (pr.id, a, b)


@pytest.mark.parametrize('formato', ['A3', 'A1'])
def test_todas_as_barras_desenhadas_e_quantitativo_confere(calculados, formato):
    """Nenhum elemento fica so no quadro: todos desenhados, e o peso bate com o dimensionamento."""
    d, m, r, _ = calculados['edificio']
    prs = _gerar(calculados, 'edificio', formato=formato)
    conc = {b: x['concreto'] for b, x in r['dim'].items() if x.get('concreto')}
    desenhadas = {b for p in prs for g in p.itens if isinstance(g, Grupo) for b in g.barras}
    assert set(conc) <= desenhadas
    folhas = [p for p in prs if p.tipo.startswith('concreto')]
    assert sum(p.resumo.get('peso_aco_kg', 0) for p in folhas) == pytest.approx(
        sum(q['peso_kg'] for c in conc.values() for q in c['posicoes']), abs=0.05)
    assert sum(p.resumo.get('volume_concreto_m3', 0) for p in folhas) == pytest.approx(
        sum(c['volume_concreto_m3'] for c in conc.values()), abs=0.01)
    assert not any('...' == t for p in prs for t in _textos(p))


def test_escala_real_da_viga(calculados):
    """A cota de eixo a eixo mede L/escala no papel (sem exagero vertical nem escala aproximada)."""
    prs = _gerar(calculados, 'edificio', formato='A1')
    n = 0
    for p in prs:
        for g in p.itens:
            if isinstance(g, Grupo) and g.tipo_elem == 'viga':
                esc = int(next(re.search(r'1:(\d+)', t.texto).group(1) for t in g.itens if isinstance(t, Texto) and t.texto.startswith('ESC.')))
                c = next(c for c in g.itens if isinstance(c, Cota) and 'eixo a eixo' in c.valor_txt)
                assert (c.x2 - c.x1) * esc == pytest.approx(g.meta['L_m'] * 1000, rel=1e-6)
                n += 1
    assert n


def test_carimbo_revisoes_e_numeracao(calculados):
    cb = {'projeto': 'Obra X', 'cliente': 'Cliente Y', 'empresa': 'Escritório Z', 'crea': 'CREA-RJ 1', 'prefixo': 'P24',
          'revisoes': [{'rev': 'R0', 'data': '01/01/2026', 'descricao': 'Emissão inicial', 'por': 'AB'},
                       {'rev': 'R1', 'data': '02/02/2026', 'descricao': 'Ajuste nas vigas', 'por': 'AB'}]}
    prs = _gerar(calculados, 'edificio', formato='A3', carimbo=cb)
    ids = [p.id for p in prs]
    assert len(ids) == len(set(ids))
    for i, p in enumerate(prs, 1):
        t = _textos(p)
        for esperado in ('Obra X', 'Cliente Y', 'Escritório Z', 'Ajuste nas vigas', 'R1', f'{i:02d}/{len(prs):02d}'):
            assert esperado in t, (p.id, esperado)
        assert p.carimbo.codigo.startswith('P24-EST-')
        assert p.area_util == (20.0, 10.0, p.largura - 10.0, p.altura - 10.0)      # margens NBR 16752:2020


def test_id_base_traz_as_continuacoes(calculados):
    prs = _gerar(calculados, 'edificio', formato='A4')
    vig = [p.id for p in prs if p.tipo == 'concreto_vigas']
    assert len(vig) > 1
    assert [p.id for p in PR.filtrar(prs, 'conc_vigas')] == vig
    assert [p.id for p in PR.filtrar(prs, vig[1])] == [vig[1]]
    assert PR.filtrar(prs, None) == prs


def test_elemento_reprovado_sai_marcado(calculados):
    """Perfil com razao > 1 tem de aparecer como pendencia; nunca sair como prancha liberada."""
    d, m, r, op = calculados['galpao']
    bid = next(iter(r['dim']))
    r2 = {**r, 'dim': {**r['dim'], bid: {**r['dim'][bid], 'razao': 1.37}}}
    p = PR.gerar_pranchas(d, m, r2, {'formato': 'A3'})[0]
    assert any('NÃO ATENDE' in t and '1,37' in t for t in p.resumo['pendencias'])
    assert 'PENDÊNCIAS — NÃO LIBERAR PARA EXECUÇÃO' in _textos(p)


def test_viga_mista_usa_o_perfil_real(calculados):
    """A altura do perfil no corte vem da secao (W 250 x 32.7: d = 258 mm), nao de um valor fixo."""
    p = next(p for p in _gerar(calculados, 'mista', formato='A2') if p.tipo == 'vigas_mistas')
    assert '25,8' in _textos(p) and '14,6' in _textos(p)


def test_pilar_misto_tem_prancha():
    d = geradores.estrutura_mista({'vao': 8.0})
    for b in d['barras']:
        if b['secao'].startswith('CONC'):
            b['secao'] = 'PMISTA_REV W 200 x 35.9 + 350x350 C30' if b['id'] == 1 else 'PMISTA TUBO 219x6.3 C30'
            b['material'] = 'Aco'
    m = de_dict(d)
    prs = PR.gerar_pranchas(d, m, calcular.executar(m, 't'), {'formato': 'A3'})
    p = next(p for p in prs if p.tipo == 'pilares_mistos')
    assert 'W 200 x 35.9' in _textos(p)


def test_pdf_com_acentos_e_gregos_e_mono(calculados):
    prs = _gerar(calculados, 'edificio', formato='A3', mono=True)
    doc = pymupdf.open(stream=PR.exportar_pdf(prs), filetype='pdf')
    txt = ''.join(pg.get_text() for pg in doc)
    for s in ('λ', 'σmáx', 'η', '—', '≥', 'Ø'):
        assert s in txt, s
    assert len(doc.get_toc()) == len(prs)
    cores = {tuple(round(c, 2) for c in q['color']) for q in doc[0].get_drawings() if q.get('color')}
    assert cores <= {(0.0, 0.0, 0.0)}


def test_dxf_com_um_layout_por_folha(calculados):
    prs = _gerar(calculados, 'edificio', formato='A3')
    doc = ezdxf.read(io.StringIO(PR.exportar_dxf(prs)))
    assert not doc.audit().errors
    assert len([n for n in doc.layouts.names() if n != 'Model']) == len(prs)


def test_cota_apertada_nao_cruza_os_tracos():
    itens = expandir_cota(Cota(0, 0, 3.0, 0, 5.0, '1234,5'))
    t = next(i for i in itens if isinstance(i, Texto))
    assert limites([t])[0] >= 3.0                      # texto fora do intervalo cotado


def test_incoerencias_do_calculo_viram_pendencia(calculados):
    """Espera menor que lb,nec, pilar girado na sapata e malha curta no bloco nao podem sair como prancha liberada."""
    txt = ' '.join(t for p in _gerar(calculados, 'edificio', formato='A3') for t in p.resumo.get('pendencias', []))
    d, m, r, _ = calculados['edificio']
    pil = next(x['concreto'] for x in r['dim'].values() if (x.get('concreto') or {}).get('tipo_elem') == 'pilar')
    from calcmetal.pranchas.detalhar_concreto import traspasse_minimo_mm
    assert ('traspasse mínimo' in txt) == (pil['traspasse_mm'] < traspasse_minimo_mm(pil) - 1.0)
