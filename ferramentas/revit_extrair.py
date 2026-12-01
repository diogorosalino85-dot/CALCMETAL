"""
Revit -> CalcMetal (parte que roda DENTRO do Revit, via pyRevit, IronPython ou CPython).

Le as pecas estruturais (quadro estrutural / pilares) escolhidas, os pilares e tercas em volta, e grava
o JSON do CalcMetal usando ferramentas/revit_calcmetal.py.

uso (pyRevit / agente):
    import revit_extrair
    resumo = revit_extrair.exportar(doc, ids, r'C:/.../exemplos/importados/modelo.json')
    ids = ElementIds das pecas a exportar (ex.: uidoc.Selection.GetElementIds()).

Perfis: o nome sai das dimensoes do tipo (familias ArcelorMittal U/Ue, Gerdau cantoneiras, tubos
retangulares); nas demais, do nome do tipo (ex.: catalogo Gerdau 'W200X26.6' -> 'W 200 X 26.6').
Apoios: pilares estruturais NAO exportados sob as pontas das barras. Travamentos: tercas/escoras de aco
NAO exportadas que cruzam as barras exportadas (familias com 'CONCRETO' no nome sao ignoradas).
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import revit_calcmetal as RC
from pyrevit.api import DB

FT = 304.8


def _mm(p):
    return [p.X * FT, p.Y * FT, p.Z * FT]


def _par(el, nome):
    p = el.LookupParameter(nome)
    return p.AsDouble() * FT if p and p.HasValue else None


def perfil_do_tipo(sym):
    fam = sym.FamilyName or ''
    nome = sym.get_Parameter(DB.BuiltInParameter.SYMBOL_NAME_PARAM).AsString() or ''
    f = fam.upper()
    esp = _par(sym, 'Espessura nominal da parede') or _par(sym, 'Espessura da parede do projeto')
    if 'ENRIJECIDO-UE' in f:
        return {'familia': 'Ue', 'dims': [_par(sym, 'Altura'), _par(sym, 'Largura'), _par(sym, 'Comprimento da aba'), esp], 'nome': nome}
    if 'SIMPLES-U' in f:
        return {'familia': 'U', 'dims': [_par(sym, 'Altura'), _par(sym, 'Largura'), esp], 'nome': nome}
    if 'CANTONEIRA' in f and _par(sym, 'b') and _par(sym, 't'):
        return {'familia': 'L', 'dims': [_par(sym, 'b'), _par(sym, 't')], 'nome': nome}
    if 'TUBULARRETANGULAR' in f.replace(' ', ''):
        return {'familia': 'TR', 'dims': [_par(sym, 'Altura'), _par(sym, 'Largura'), esp], 'nome': nome}
    return {'familia': None, 'dims': [], 'nome': nome}


def _vertices(el):
    opt = DB.Options()
    opt.DetailLevel = DB.ViewDetailLevel.Fine
    pts, cent, vol = [], DB.XYZ(0, 0, 0), 0.0
    geo = el.get_Geometry(opt)
    if geo is None:
        return pts, None
    for g in geo:
        objs = g.GetInstanceGeometry() if isinstance(g, DB.GeometryInstance) else [g]
        for o in objs:
            if isinstance(o, DB.Solid) and o.Volume > 1e-9:
                cent = cent + o.ComputeCentroid().Multiply(o.Volume)
                vol += o.Volume
                for e in o.Edges:
                    for p in e.Tessellate():
                        pts.append(_mm(p))
    return pts, (_mm(cent.Divide(vol)) if vol else None)


def secao_local(el, p1, p2):
    """Extensao da secao real (y, z locais do CalcMetal) e centroide, em mm, relativos a linha."""
    pts, c = _vertices(el)
    if not pts or c is None:
        return None
    x, y, z = RC.eixos_locais(p1, p2)
    ys = [RC._dot(RC._sub(p, p1), y) for p in pts]
    zs = [RC._dot(RC._sub(p, p1), z) for p in pts]
    rc = RC._sub(c, p1)
    return {'y': [min(ys), max(ys)], 'z': [min(zs), max(zs)], 'cy': RC._dot(rc, y), 'cz': RC._dot(rc, z)}


def _linha(el):
    loc = el.Location
    if isinstance(loc, DB.LocationCurve):
        c = loc.Curve
        return _mm(c.GetEndPoint(0)), _mm(c.GetEndPoint(1))
    if isinstance(loc, DB.LocationPoint):           # pilar vertical: base e topo pela caixa
        bb = el.get_BoundingBox(None)
        p = loc.Point
        return [p.X * FT, p.Y * FT, bb.Min.Z * FT], [p.X * FT, p.Y * FT, bb.Max.Z * FT]
    return None


def _tipo(el):
    st = el.StructuralType
    if st == DB.Structure.StructuralType.Brace:
        return 'contraventamento'
    if st == DB.Structure.StructuralType.Column:
        return 'pilar'
    return 'viga'


def coletar(doc, ids):
    sel = set(int(str(i)) for i in ids)
    pecas, ignorados = [], []
    for i in ids:
        el = doc.GetElement(i)
        if not isinstance(el, DB.FamilyInstance) or el.Category is None:
            continue
        cat = int(str(el.Category.Id))
        if cat not in (int(DB.BuiltInCategory.OST_StructuralFraming), int(DB.BuiltInCategory.OST_StructuralColumns)):
            ignorados.append(el.Id); continue
        ln = _linha(el)
        if not ln:
            ignorados.append(el.Id); continue
        p1, p2 = ln
        pecas.append({'id': int(str(el.Id)), 'tipo': _tipo(el), 'p1': p1, 'p2': p2,
                      'perfil': perfil_do_tipo(el.Symbol), 'secao_local': secao_local(el, p1, p2)})
    apoios = []
    for c in DB.FilteredElementCollector(doc).OfCategory(DB.BuiltInCategory.OST_StructuralColumns).WhereElementIsNotElementType():
        if int(str(c.Id)) in sel:
            continue
        bb = c.get_BoundingBox(None)
        if bb:
            apoios.append({'id': int(str(c.Id)), 'x': [bb.Min.X * FT, bb.Max.X * FT], 'y': [bb.Min.Y * FT, bb.Max.Y * FT],
                           'ztopo': bb.Max.Z * FT})
    travas = []
    for f in DB.FilteredElementCollector(doc).OfCategory(DB.BuiltInCategory.OST_StructuralFraming).WhereElementIsNotElementType():
        if int(str(f.Id)) in sel or not isinstance(f, DB.FamilyInstance):
            continue
        if 'CONCRETO' in (f.Symbol.FamilyName or '').upper():
            continue
        ln = _linha(f)
        if ln:
            travas.append({'id': int(str(f.Id)), 'p1': ln[0], 'p2': ln[1]})
    return pecas, apoios, travas, ignorados


def exportar(doc, ids, caminho, **opcoes):
    pecas, apoios, travas, ign = coletar(doc, list(ids))
    modelo = RC.converter(pecas, apoios, travas,
                          descricao='Exportado do Revit: %s' % doc.Title, **opcoes)
    RC.gravar(modelo, caminho)
    return {'arquivo': caminho, 'pecas_revit': len(pecas), 'nos': len(modelo['nos']), 'barras': len(modelo['barras']),
            'apoios': sum(1 for n in modelo['nos'] if 'apoio' in n), 'travados': sum(1 for n in modelo['nos'] if n.get('travado')),
            'perfis': sorted(set(b['secao'] for b in modelo['barras'])), 'avisos': modelo['avisos_importacao'],
            'ignorados': len(ign)}
