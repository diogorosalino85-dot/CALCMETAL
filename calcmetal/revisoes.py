"""
Comparativo de revisoes estruturais (R0, R1, R2...) e recomendacoes de otimizacao multi-material.
"""
from __future__ import annotations

from .dimensionamento.comum import CONCRETO_TIPOS, MISTA_TIPOS, PILAR_MISTO_TIPOS

PRECOS_PADRAO = {
    'aco_rs_kg': 18.0,
    'concreto_rs_m3': 650.0,
    'armadura_rs_kg': 11.0,
    'stud_rs_un': 15.0,
}


def extrair_metricas(modelo_dict: dict, m, r: dict | None = None,
                     nome: str = 'R0', precos: dict | None = None) -> dict:
    """Extrai indicadores quantitativos, estruturais e financeiros de uma revisao."""
    pc = dict(PRECOS_PADRAO)
    if precos:
        pc.update({k: float(v) for k, v in precos.items() if v is not None})

    peso_aco_kg = 0.0
    vol_conc_m3 = 0.0
    peso_arm_kg = 0.0
    n_studs = 0
    n_metal = n_conc = n_mista = 0

    for b in m.barras.values():
        sec = m.secoes.get(b.secao)
        if not sec:
            continue
        ni, nf = m.nos[b.ni], m.nos[b.nf]
        L = ((nf.x - ni.x) ** 2 + (nf.y - ni.y) ** 2 + (nf.z - ni.z) ** 2) ** 0.5
        if sec.tipo in CONCRETO_TIPOS:
            n_conc += 1
            vol_conc_m3 += sec.A * L
        elif sec.tipo in MISTA_TIPOS:
            n_mista += 1
            meta = sec.meta or {}
            peso_aco_kg += float(meta.get('massa_aco', 0.0)) * L
            hf = float(meta.get('hf_mm', 120.0)) / 1000.0
            bf = float(b.mista.get('trib_m') or float(meta.get('bf_mm', 1000.0)) / 1000.0)
            hc = float(meta.get('hc_mm', 0.0)) / 1000.0
            vol_conc_m3 += bf * max(0.05, hf - 0.5 * hc) * L
        elif sec.tipo in PILAR_MISTO_TIPOS:
            n_mista += 1
            meta = sec.meta or {}
            peso_aco_kg += float(meta.get('Aa', 0.0)) * 7850.0 * L
            vol_conc_m3 += float(meta.get('Ac', 0.0)) * L
        else:
            n_metal += 1
            ml = sec.massa if sec.massa else sec.A * 7850.0
            peso_aco_kg += ml * L

    # Extrai armadura, studs e status de dimensionamento
    dim_map = (r or {}).get('dim') or (r or {}).get('dimensionamento') or {}
    n_ok = n_fail = 0
    max_uso = 0.0
    for dres in dim_map.values():
        if not isinstance(dres, dict):
            continue
        rz = dres.get('razao')
        if rz is not None:
            max_uso = max(max_uso, float(rz))
            if float(rz) <= 1.001:
                n_ok += 1
            else:
                n_fail += 1
        conc = dres.get('concreto')
        if isinstance(conc, dict):
            peso_arm_kg += float(conc.get('peso_aco_kg', 0.0))
        mis = dres.get('mista')
        if isinstance(mis, dict) and mis.get('lider', True):
            n_studs += int(mis.get('n_studs_total', mis.get('n_studs', 0)))

    taxa_arm = peso_arm_kg / vol_conc_m3 if vol_conc_m3 > 1e-6 else 0.0
    custo_aco = peso_aco_kg * pc['aco_rs_kg']
    custo_conc = vol_conc_m3 * pc['concreto_rs_m3']
    custo_arm = peso_arm_kg * pc['armadura_rs_kg']
    custo_studs = n_studs * pc['stud_rs_un']
    custo_total = custo_aco + custo_conc + custo_arm + custo_studs

    return {
        'nome': str(nome),
        'n_barras': len(m.barras),
        'n_metalica': n_metal,
        'n_concreto': n_conc,
        'n_mista': n_mista,
        'peso_aco_kg': round(peso_aco_kg, 2),
        'volume_concreto_m3': round(vol_conc_m3, 3),
        'peso_armadura_kg': round(peso_arm_kg, 2),
        'taxa_armadura_kg_m3': round(taxa_arm, 1),
        'n_studs': int(n_studs),
        'n_ok': int(n_ok),
        'n_reprovadas': int(n_fail),
        'utilizacao_max': round(max_uso, 3),
        'custo_estimado_rs': round(custo_total, 2),
        'custos': {
            'aco': round(custo_aco, 2),
            'concreto': round(custo_conc, 2),
            'armadura': round(custo_arm, 2),
            'studs': round(custo_studs, 2),
        },
    }


def comparar_revisoes(lista_revs: list[dict]) -> dict:
    """Compara lista de metricas de revisoes em relacao a primeira (R0) e gera recomendacoes."""
    if not lista_revs:
        return {'base': None, 'comparacoes': [], 'recomendacoes': []}
    base = lista_revs[0]

    def _delta(atual, ref):
        diff = float(atual) - float(ref)
        pct = (diff / float(ref) * 100.0) if abs(float(ref)) > 1e-9 else 0.0
        return {'abs': round(diff, 2), 'pct': round(pct, 1)}

    comps = []
    for rev in lista_revs:
        comps.append({
            'nome': rev.get('nome', '?'),
            'metricas': rev,
            'deltas': {
                'peso_aco_kg': _delta(rev.get('peso_aco_kg', 0), base.get('peso_aco_kg', 0)),
                'volume_concreto_m3': _delta(rev.get('volume_concreto_m3', 0), base.get('volume_concreto_m3', 0)),
                'peso_armadura_kg': _delta(rev.get('peso_armadura_kg', 0), base.get('peso_armadura_kg', 0)),
                'taxa_armadura_kg_m3': _delta(rev.get('taxa_armadura_kg_m3', 0), base.get('taxa_armadura_kg_m3', 0)),
                'custo_estimado_rs': _delta(rev.get('custo_estimado_rs', 0), base.get('custo_estimado_rs', 0)),
                'utilizacao_max': _delta(rev.get('utilizacao_max', 0), base.get('utilizacao_max', 0)),
            },
        })

    # Melhor revisao viavel (sem reprovacoes, menor custo)
    viaveis = [r for r in lista_revs if r.get('n_reprovadas', 0) == 0]
    melhor = min(viaveis, key=lambda r: r.get('custo_estimado_rs', 1e18)) if viaveis else None

    recs = []
    ultima = lista_revs[-1]
    if ultima.get('n_reprovadas', 0) > 0:
        recs.append(f'Há {ultima["n_reprovadas"]} barra(s) reprovada(s) em {ultima["nome"]}: priorize aumentar a seção ou reduzir o vão.')
    if ultima.get('utilizacao_max', 1.0) < 0.65 and ultima.get('n_barras', 0) > 0:
        recs.append(f'Utilização máxima baixa ({ultima["utilizacao_max"] * 100:.0f}%) em {ultima["nome"]}: há margem para otimizar perfis/seções e reduzir custo.')
    if ultima.get('taxa_armadura_kg_m3', 0) > 130.0:
        recs.append(f'Taxa de armadura elevada ({ultima["taxa_armadura_kg_m3"]:.0f} kg/m³): avalie aumentar fck ou altura das seções de concreto.')
    if melhor and melhor.get('nome') != base.get('nome'):
        econ = float(base.get('custo_estimado_rs', 0)) - float(melhor.get('custo_estimado_rs', 0))
        if econ > 0:
            recs.append(f'Melhor revisão viável: {melhor["nome"]} (economia estimada de R$ {econ:,.2f} em relação a {base["nome"]}).')
    if not recs:
        recs.append('Nenhuma anomalia detectada: as revisões estão equilibradas entre aproveitamento e custo.')

    return {
        'base': base.get('nome'),
        'melhor_revisao': melhor.get('nome') if melhor else None,
        'comparacoes': comps,
        'recomendacoes': recs,
    }
