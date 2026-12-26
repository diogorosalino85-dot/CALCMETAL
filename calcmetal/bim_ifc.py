"""
Interoperabilidade BIM IFC 4 (IfcOpenShell) para CalcMetal.

Exportacao:
  - Gera arquivo IFC4 em metros (IfcProject -> IfcSite -> IfcBuilding -> IfcBuildingStorey)
  - Converte barras em IfcColumn / IfcBeam / IfcMember com perfis extrudados
  - Atribui IfcMaterial, Pset_CalcMetal (Perfil, Norma, Utilizacao) e IfcReinforcingBar
    para armaduras longitudinais detalhadas em concreto armado.

Importacao:
  - Le IfcBeam / IfcColumn / IfcMember de um arquivo IFC
  - Extrai coordenadas 3D das extremidades, deduplica nos (tol 1 mm) e devolve modelo CalcMetal JSON.
"""
from __future__ import annotations
import math
import os
import tempfile
import numpy as np

import ifcopenshell
import ifcopenshell.api
import ifcopenshell.util.placement
import ifcopenshell.util.unit
import ifcopenshell.util.element


def _base_ortonormal(vx: np.ndarray):
    """Dada a direcao unitaria do eixo da barra (local Z da extrusao IFC), retorna (x_dir, z_dir)."""
    L = float(np.linalg.norm(vx))
    z_dir = vx / L if L > 1e-12 else np.array([0.0, 0.0, 1.0])
    ref = np.array([0.0, 0.0, 1.0]) if abs(z_dir[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    x_dir = np.cross(ref, z_dir)
    nx = float(np.linalg.norm(x_dir))
    x_dir = x_dir / nx if nx > 1e-12 else np.array([1.0, 0.0, 0.0])
    return x_dir, z_dir


def _dim_secao_m(sec) -> tuple[float, float, str]:
    """Retorna (largura_m, altura_m, formato) aproximados para extrusao IFC."""
    meta = getattr(sec, 'meta', None) or {}
    if sec.tipo == 'CCirc' or (sec.tipo == 'PMistoP' and meta.get('subtipo') == 'tubo'):
        d = float(meta.get('d_mm') or meta.get('D_mm') or (sec.dims[0] * 1000.0 if sec.dims else 300.0)) / 1000.0
        return d, d, 'circ'
    if 'b_mm' in meta and 'h_mm' in meta:
        return float(meta['b_mm']) / 1000.0, float(meta['h_mm']) / 1000.0, 'rect'
    if 'B_mm' in meta and 'H_mm' in meta:
        return float(meta['B_mm']) / 1000.0, float(meta['H_mm']) / 1000.0, 'rect'
    dims = list(getattr(sec, 'dims', None) or [])
    if len(dims) >= 2:
        return max(0.05, float(dims[1])), max(0.05, float(dims[0])), 'rect'
    if len(dims) == 1:
        d = max(0.05, float(dims[0]))
        return d, d, 'circ'
    return 0.15, 0.25, 'rect'


def _criar_perfil_ifc(model, sec):
    w, h, fmt = _dim_secao_m(sec)
    if fmt == 'circ':
        return model.create_entity('IfcCircleProfileDef', ProfileType='AREA', ProfileName=sec.nome, Radius=w / 2.0)
    return model.create_entity('IfcRectangleProfileDef', ProfileType='AREA', ProfileName=sec.nome, XDim=w, YDim=h)


def _matrix_barra(p1: np.ndarray, p2: np.ndarray) -> np.ndarray:
    """Matriz 4x4 onde a origem e p1 e o eixo Z local aponta de p1 -> p2."""
    x_dir, z_dir = _base_ortonormal(p2 - p1)
    y_dir = np.cross(z_dir, x_dir)
    mat = np.eye(4, dtype=float)
    mat[:3, 0] = x_dir
    mat[:3, 1] = y_dir
    mat[:3, 2] = z_dir
    mat[:3, 3] = p1
    return mat


def exportar_ifc(modelo_dict: dict, m, r: dict | None = None) -> bytes:
    """Exporta modelo CalcMetal para IFC 4 (bytes UTF-8)."""
    model = ifcopenshell.api.run('project.create_file', version='IFC4')
    project = ifcopenshell.api.run('root.create_entity', model, ifc_class='IfcProject',
                                   name=str((modelo_dict or {}).get('nome') or 'CalcMetal'))
    ifcopenshell.api.run('unit.assign_unit', model, length={'is_metric': True, 'raw': 'METERS'})

    ctx = ifcopenshell.api.run('context.add_context', model, context_type='Model')
    body = ifcopenshell.api.run('context.add_context', model, context_type='Model',
                                context_identifier='Body', target_view='MODEL_VIEW', parent=ctx)

    site = ifcopenshell.api.run('root.create_entity', model, ifc_class='IfcSite', name='Terreno')
    building = ifcopenshell.api.run('root.create_entity', model, ifc_class='IfcBuilding', name='Edificacao')
    storey = ifcopenshell.api.run('root.create_entity', model, ifc_class='IfcBuildingStorey', name='Pavimento 01')

    ifcopenshell.api.run('aggregate.assign_object', model, products=[site], relating_object=project)
    ifcopenshell.api.run('aggregate.assign_object', model, products=[building], relating_object=site)
    ifcopenshell.api.run('aggregate.assign_object', model, products=[storey], relating_object=building)

    mats_ifc = {}
    perfis_ifc = {}
    dim_map = (r or {}).get('dim') or (r or {}).get('dimensionamento') or {}

    for bid, b in sorted(m.barras.items()):
        ni, nf = m.nos[b.ni], m.nos[b.nf]
        p1 = np.array([ni.x, ni.y, ni.z], dtype=float)
        p2 = np.array([nf.x, nf.y, nf.z], dtype=float)
        L = float(np.linalg.norm(p2 - p1))
        if L < 1e-4:
            continue

        dz = abs(p2[2] - p1[2]) / L
        dx_h = math.hypot(p2[0] - p1[0], p2[1] - p1[1]) / L
        if dz > 0.85:
            ifc_cls = 'IfcColumn'
        elif dx_h > 0.90:
            ifc_cls = 'IfcBeam'
        else:
            ifc_cls = 'IfcMember'

        sec = m.secoes[b.secao]
        elem = ifcopenshell.api.run('root.create_entity', model, ifc_class=ifc_cls,
                                    name=f'B{bid} - {sec.nome}')
        ifcopenshell.api.run('spatial.assign_container', model, products=[elem], relating_structure=storey)

        if sec.nome not in perfis_ifc:
            perfis_ifc[sec.nome] = _criar_perfil_ifc(model, sec)
        profile = perfis_ifc[sec.nome]

        solid = model.create_entity(
            'IfcExtrudedAreaSolid',
            SweptArea=profile,
            Position=model.create_entity(
                'IfcAxis2Placement3D',
                Location=model.create_entity('IfcCartesianPoint', Coordinates=(0.0, 0.0, 0.0)),
            ),
            ExtrudedDirection=model.create_entity('IfcDirection', DirectionRatios=(0.0, 0.0, 1.0)),
            Depth=L,
        )
        rep = model.create_entity('IfcShapeRepresentation', ContextOfItems=body,
                                  RepresentationIdentifier='Body', RepresentationType='SweptSolid', Items=[solid])
        elem.Representation = model.create_entity('IfcProductDefinitionShape', Representations=[rep])

        mat4 = _matrix_barra(p1, p2)
        ifcopenshell.api.run('geometry.edit_object_placement', model, product=elem, matrix=mat4.tolist(), is_si=True)

        # Material
        mat_nome = b.material or 'Aco'
        if mat_nome not in mats_ifc:
            mats_ifc[mat_nome] = ifcopenshell.api.run('material.add_material', model, name=mat_nome)
        ifcopenshell.api.run('material.assign_material', model, products=[elem], material=mats_ifc[mat_nome])

        # Pset_CalcMetal
        dres = dim_map.get(bid) or dim_map.get(str(bid)) or {}
        pset = ifcopenshell.api.run('pset.add_pset', model, product=elem, name='Pset_CalcMetal')
        props = {
            'BarraID': int(bid),
            'Perfil': str(sec.nome),
            'Material': str(mat_nome),
            'Comprimento_m': round(L, 3),
            'Norma': str(dres.get('norma') or ''),
        }
        if dres.get('razao') is not None:
            props['UtilizacaoELU'] = round(float(dres['razao']), 3)
        ifcopenshell.api.run('pset.edit_pset', model, pset=pset, properties=props)

        # IfcReinforcingBar para elementos de concreto armado detalhados
        conc = dres.get('concreto') if isinstance(dres, dict) else None
        if isinstance(conc, dict):
            grupos_arm = []
            for chave, rot in (('long_pos', 'INF'), ('long_neg', 'SUP'), ('long', 'LONG')):
                lp = conc.get(chave)
                if isinstance(lp, dict) and lp.get('n'):
                    grupos_arm.append((rot, int(lp.get('n', 2)), float(lp.get('phi_mm', 10.0))))
            for rot, qtd, phi_mm in grupos_arm:
                phi_m = max(0.006, phi_mm / 1000.0)
                for k in range(min(qtd, 4)):
                    bar = ifcopenshell.api.run(
                        'root.create_entity', model, ifc_class='IfcReinforcingBar',
                        name=f'B{bid}-{rot}-{k + 1}',
                    )
                    bar.NominalDiameter = phi_m
                    bar.CrossSectionArea = math.pi * (phi_m ** 2) / 4.0
                    bar.BarLength = L
                    ifcopenshell.api.run('spatial.assign_container', model, products=[bar], relating_structure=storey)
                    ifcopenshell.api.run('geometry.edit_object_placement', model, product=bar, matrix=mat4.tolist(), is_si=True)

    # Grava em bytes via arquivo temporario (compativel com Windows/IfcOpenShell)
    fd, tmp_path = tempfile.mkstemp(suffix='.ifc')
    os.close(fd)
    try:
        model.write(tmp_path)
        with open(tmp_path, 'rb') as f:
            return f.read()
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def _extrair_extremidades(elem) -> tuple[np.ndarray, np.ndarray, str] | None:
    """Extrai (p1, p2, perfil_nome) de um elemento estrutural IFC (m)."""
    try:
        mat = ifcopenshell.util.placement.get_local_placement(elem.ObjectPlacement)
    except Exception:
        return None
    p1 = np.array(mat[:3, 3], dtype=float)
    z_dir = np.array(mat[:3, 2], dtype=float)
    nz = float(np.linalg.norm(z_dir))
    z_dir = z_dir / nz if nz > 1e-12 else np.array([0.0, 0.0, 1.0])

    depth = None
    perfil = None
    rep = getattr(elem, 'Representation', None)
    if rep:
        for r in rep.Representations or []:
            for item in r.Items or []:
                if item.is_a('IfcExtrudedAreaSolid'):
                    depth = float(item.Depth)
                    ed = item.ExtrudedDirection
                    if ed:
                        ldir = np.array(ed.DirectionRatios, dtype=float)
                        wdir = mat[:3, :3] @ ldir
                        nw = float(np.linalg.norm(wdir))
                        if nw > 1e-12:
                            z_dir = wdir / nw
                    sa = item.SweptArea
                    if sa and getattr(sa, 'ProfileName', None):
                        perfil = str(sa.ProfileName)
                    break
            if depth is not None:
                break

    if depth is None or depth < 1e-4:
        return None
    p2 = p1 + z_dir * depth
    return p1, p2, (perfil or '')


def importar_ifc(ifc_bytes: bytes) -> dict:
    """Importa arquivo IFC (bytes) e converte IfcBeam/IfcColumn/IfcMember em JSON CalcMetal."""
    fd, tmp_path = tempfile.mkstemp(suffix='.ifc')
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(ifc_bytes)
        model = ifcopenshell.open(tmp_path)
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass

    avisos = []
    # Escala para metros (caso o arquivo esteja em mm)
    escala = 1.0
    try:
        escala = float(ifcopenshell.util.unit.calculate_unit_scale(model))
    except Exception:
        escala = 1.0

    nos_lista: list[tuple[float, float, float]] = []
    mapa_nos: dict[tuple[int, int, int], int] = {}

    def _get_no(pt: np.ndarray) -> int:
        x, y, z = float(pt[0]) * escala, float(pt[1]) * escala, float(pt[2]) * escala
        key = (round(x * 1000.0), round(y * 1000.0), round(z * 1000.0))
        if key in mapa_nos:
            return mapa_nos[key]
        # Tolerancia de 1 mm nos vizinhos
        for dk in (-1, 0, 1):
            for dj in (-1, 0, 1):
                for di in (-1, 0, 1):
                    k2 = (key[0] + di, key[1] + dj, key[2] + dk)
                    if k2 in mapa_nos:
                        return mapa_nos[k2]
        nid = len(nos_lista) + 1
        nos_lista.append((round(x, 4), round(y, 4), round(z, 4)))
        mapa_nos[key] = nid
        return nid

    barras = []
    for cls in ('IfcColumn', 'IfcBeam', 'IfcMember'):
        for elem in model.by_type(cls):
            ext = _extrair_extremidades(elem)
            if ext is None:
                avisos.append(f'{cls} "{getattr(elem, "Name", "")}" ignorado (sem IfcExtrudedAreaSolid).')
                continue
            p1, p2, perfil = ext
            ni = _get_no(p1)
            nf = _get_no(p2)
            if ni == nf:
                continue
            if not perfil:
                # Tenta ler de Pset_CalcMetal
                try:
                    psets = ifcopenshell.util.element.get_psets(elem)
                    perfil = str((psets.get('Pset_CalcMetal') or {}).get('Perfil') or '')
                except Exception:
                    perfil = ''
            if not perfil:
                perfil = 'W 200 x 35.9' if cls == 'IfcColumn' else 'IPE 200'
            barras.append({
                'id': len(barras) + 1,
                'ni': ni,
                'nf': nf,
                'secao': perfil,
                'material': 'A572-50',
            })

    if not nos_lista:
        return {'modelo': None, 'avisos': ['Nenhum IfcBeam, IfcColumn ou IfcMember válido encontrado no arquivo IFC.']}

    z_min = min(p[2] for p in nos_lista)
    nos = []
    for idx, (x, y, z) in enumerate(nos_lista, 1):
        eh_base = abs(z - z_min) < 0.02
        nos.append({
            'id': idx, 'x': x, 'y': y, 'z': z,
            'apoio': [1, 1, 1, 0, 0, 0] if eh_base else [0, 0, 0, 0, 0, 0],
        })

    if not any(n['apoio'][2] for n in nos):
        avisos.append('Nenhum apoio automático detectado; confira os vínculos na base.')

    modelo = {
        'nome': 'Importado IFC',
        'nos': nos,
        'barras': barras,
        'materiais': {
            'A572-50': {'E': 200000000.0, 'G': 77000000.0, 'fy': 345000.0, 'fu': 450000.0, 'gamma': 78.5},
        },
        'casos': ['PP'],
        'peso_proprio': 'PP',
        'cargas_nos': [],
        'cargas_barras': [],
    }
    return {'modelo': modelo, 'avisos': avisos, 'resumo': {'nos': len(nos), 'barras': len(barras)}}
