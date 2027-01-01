"""Correcoes decididas pelo Revisor (Reversa, 2026-11-30): itens 🔴 de calculo.
secoes Q-01, dimensionamento Q-01/Q-02, acoes Q-01."""
import json
import os
import warnings
import pytest
from calcmetal import secoes as S
from calcmetal.arquivo import de_dict
from calcmetal.dimensionamento import fsm, nbr8800
from calcmetal.materiais import ACOS


# ---------------- secoes Q-01: gravacao atomica de perfis_usuario.json ----------------

@pytest.fixture
def arq_usuario(tmp_path, monkeypatch):
    arq = str(tmp_path / 'perfis_usuario.json')
    monkeypatch.setattr(S, '_ARQ_USUARIO', arq)
    monkeypatch.setattr(S, '_DIR_DADOS', str(tmp_path))
    return arq


def test_salvar_grava_e_mantem_bak(arq_usuario):
    S.salvar_perfil_usuario('MEU A', 'U', [100, 50, 2])
    S.salvar_perfil_usuario('MEU B', 'U', [120, 50, 2])
    assert set(S.perfis_usuario()) == {'MEU A', 'MEU B'}
    with open(arq_usuario + '.bak', encoding='utf-8') as f:
        assert set(json.load(f)) == {'MEU A'}
    assert not [n for n in os.listdir(os.path.dirname(arq_usuario)) if n.endswith('.tmp')]


def test_arquivo_truncado_usa_bak_e_avisa(arq_usuario):
    S.salvar_perfil_usuario('MEU A', 'U', [100, 50, 2])
    S.salvar_perfil_usuario('MEU B', 'U', [120, 50, 2])
    with open(arq_usuario, 'w', encoding='utf-8') as f:
        f.write('{"MEU A": {"famil')                      # gravacao interrompida
    with pytest.warns(UserWarning, match='bak'):
        d = S.perfis_usuario()
    assert 'MEU A' in d


def test_arquivo_ilegivel_sem_bak_avisa_e_nao_sobrescreve(arq_usuario):
    with open(arq_usuario, 'w', encoding='utf-8') as f:
        f.write('{quebrado')
    with pytest.warns(UserWarning, match='ilegivel'):
        assert S.perfis_usuario() == {}
    with pytest.raises(ValueError, match='ilegivel'):
        S.salvar_perfil_usuario('MEU A', 'U', [100, 50, 2])
    with open(arq_usuario, encoding='utf-8') as f:
        assert f.read() == '{quebrado'                   # nada foi gravado por cima


def test_arquivo_ausente_sem_aviso(arq_usuario):
    with warnings.catch_warnings():
        warnings.simplefilter('error')
        assert S.perfis_usuario() == {}


# ---------------- dimensionamento Q-01: cache do FSM ----------------

def test_cache_fsm_considera_dimensoes(tmp_path, monkeypatch):
    monkeypatch.setattr(fsm, '_ARQ', str(tmp_path / 'fsm_cache.json'))
    monkeypatch.setattr(fsm, '_CACHE', {})
    a = S.construir('MESMO NOME', 'Ue', [100, 50, 15, 1.2])
    b = S.construir('MESMO NOME', 'Ue', [100, 50, 15, 2.0])
    ra = fsm.criticos(a, 200e6)
    rb = fsm.criticos(b, 200e6)
    assert ra['N']['local'][0] != pytest.approx(rb['N']['local'][0], rel=0.05)
    assert len(fsm._CACHE) == 2
    with open(tmp_path / 'fsm_cache.json', encoding='utf-8') as f:
        assert len(json.load(f)) == 2
    assert not [n for n in os.listdir(tmp_path) if n.endswith('.tmp')]


def test_cache_fsm_versionado_nao_e_regravado(tmp_path, monkeypatch):
    base, local = tmp_path / 'fsm_cache.json', tmp_path / 'fsm_cache_local.json'
    monkeypatch.setattr(fsm, '_ARQ_BASE', str(base))
    a = S.construir('PERFIL A', 'Ue', [100, 50, 15, 1.2])
    b = S.construir('PERFIL B', 'Ue', [100, 50, 15, 2.0])
    monkeypatch.setattr(fsm, '_ARQ', str(base))               # monta o cache "distribuido" com o perfil A
    monkeypatch.setattr(fsm, '_CACHE', {})
    ra = fsm.criticos(a, 200e6)
    antes = base.read_bytes()

    monkeypatch.setattr(fsm, '_ARQ', str(local))
    monkeypatch.setattr(fsm, '_CACHE', {})
    assert fsm.criticos(a, 200e6)['N']['local'] == pytest.approx(ra['N']['local'])
    assert not local.exists()                                 # A veio do cache distribuido
    fsm.criticos(b, 200e6)
    assert base.read_bytes() == antes
    assert [k.split('|')[0] for k in json.loads(local.read_text(encoding='utf-8'))] == ['PERFIL B']


# ---------------- dimensionamento Q-02: tracao NBR 8800 com ligacao ----------------

def _mat():
    from calcmetal.materiais import material
    return material('ASTM A36')


def _comp(**kw):
    d = dict(Ly=1.0, Lz=1.0, Lt=1.0, Lb=1.0, Cb=None, Ct_An=None, An0_Ag=1.0, ligacao=None, a=None)
    d.update(kw)
    return d


def test_ct_nbr8800_cantoneira_laminada():
    sec = S.construir('L lam', 'LLM', [76.2, 76.2, 6.35])
    mat = _mat()
    sem = nbr8800.resistencias(sec, mat, _comp())
    com = nbr8800.resistencias(sec, mat, _comp(ligacao={'tipo': 'parafusada', 'Lc': 0.15}))
    ec = nbr8800.excentricidade_ligacao(sec)
    assert ec == pytest.approx(sec.yc)
    Ct = min(0.9, 1 - ec / 0.15)
    assert com['ct']['Ct'] == pytest.approx(Ct)
    assert com['NtRd'] == pytest.approx(min(sec.A * mat.fy / 1.10, Ct * sec.A * mat.fu / 1.35))
    assert com['NtRd'] < sem['NtRd'] or Ct * mat.fu / 1.35 >= mat.fy / 1.10


def test_ct_nbr8800_limites():
    sec = S.construir('L lam', 'LLM', [76.2, 76.2, 6.35])
    assert nbr8800.ct_ligacao(sec, {'Lc': 10.0})['Ct'] == pytest.approx(0.90)
    with pytest.raises(ValueError, match='0,60'):
        nbr8800.ct_ligacao(sec, {'Lc': 0.03})
    assert nbr8800.ct_ligacao(sec, {'todos': True, 'An_Ag': 0.85})['Ct_An'] == pytest.approx(0.85)
    w = S.construir('I', 'I', [300, 150, 9.5, 6.3]) if 'I' in S.FAMILIAS else None
    if w is not None and w.tipo not in ('L lam', 'U lam', 'T'):
        with pytest.raises(ValueError, match='Ct_An'):
            nbr8800.ct_ligacao(w, {'Lc': 0.2})


def test_an0_ag_vale_na_nbr8800():
    sec = S.construir('L lam', 'LLM', [76.2, 76.2, 6.35])
    mat = _mat()
    r = nbr8800.resistencias(sec, mat, _comp(An0_Ag=0.7))
    assert r['NtRd'] == pytest.approx(min(sec.A * mat.fy / 1.10, 0.7 * sec.A * mat.fu / 1.35))


# ---------------- acoes Q-01: manuais mantidas com gerar_combinacoes = true ----------------

def _modelo(combinacoes, gerar=True, desat=None):
    d = {
        'peso_proprio': 'PP',
        'nos': [{'id': 1, 'x': 0, 'y': 0, 'z': 0, 'apoio': 'articulado'}, {'id': 2, 'x': 4, 'y': 0, 'z': 0, 'apoio': 'articulado'},
                {'id': 3, 'x': 2, 'y': 0, 'z': 0}],
        'barras': [{'id': 1, 'ni': 1, 'nf': 3, 'secao': 'Ue 200x75x25x2.65'},
                   {'id': 2, 'ni': 3, 'nf': 2, 'secao': 'Ue 200x75x25x2.65'}],
        'cargas_nodais': [{'no': 3, 'caso': 'SC', 'Fz': -1.0}],
        'acoes': {'SC': {'natureza': 'variavel', 'categoria': 'uso_comercial'}},
        'combinacoes': combinacoes,
        'gerar_combinacoes': gerar,
    }
    if desat:
        d['combinacoes_desativadas'] = desat
    return de_dict(d)


def test_manual_mantida_com_gerar_true():
    m = _modelo({'MINHA': {'_tipo': 'ELU', 'PP': 1.0, 'SC': 1.5}})
    assert 'MINHA' in m.combinacoes
    assert m.combinacoes['MINHA'] == {'PP': 1.0, 'SC': 1.5}
    assert any(n != 'MINHA' for n in m.combinacoes)              # automaticas tambem estao la


def test_manual_com_mesmo_nome_prevalece():
    auto = _modelo({})
    nome = next(iter(auto.combinacoes))
    m = _modelo({nome: {'_tipo': 'ELU', 'PP': 0.9, 'SC': 1.0}})
    assert m.combinacoes[nome] == {'PP': 0.9, 'SC': 1.0}


def test_desativadas_nao_apagam_manuais():
    from calcmetal.acoes import chave
    auto = _modelo({})
    elu = [n for n in auto.combinacoes if auto.tipo_combinacao[n] == 'ELU']
    m0 = _modelo({'MINHA': {'_tipo': 'ELU', 'PP': 1.0, 'SC': 1.5}})
    desat = [chave(m0.combinacoes['MINHA'])] + [chave(auto.combinacoes[n]) for n in elu]
    m = _modelo({'MINHA': {'_tipo': 'ELU', 'PP': 1.0, 'SC': 1.5}}, desat=desat)
    assert 'MINHA' in m.combinacoes
    assert not any(n in m.combinacoes for n in elu if n != 'MINHA')
