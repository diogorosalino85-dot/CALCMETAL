"""Planilha Excel (.xlsx) do modelo: exporta nos, barras e cargas (e resultados, se houver) e le de volta.

Usa so a biblioteca padrao (zipfile + xml): nao depende de openpyxl. Unidades: kN e m.
As abas de resultados (Dimensionamento, Esforços, Reações, Material) sao so para consulta: nao sao lidas.
"""
from __future__ import annotations
import copy
import io
import math
import re
import unicodedata
import zipfile
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
NSR = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
GDL = ('Fx', 'Fy', 'Fz', 'Mx', 'My', 'Mz')
LEIA = [
    'CalcMetal: modelo em planilha. Unidades: kN, m e kN.m.',
    'Edite as abas Nós, Barras, Cargas barras, Cargas pontuais, Cargas nós e Casos. Depois use Arquivo > Importar > Planilha Excel.',
    'As colunas são lidas pelo título: mude a ordem se quiser, mas não o título. Linhas vazias são ignoradas.',
    'Nós, apoio: livre, engaste, articulado, rolete_z ou 6 dígitos (1 = preso) na ordem x y z rx ry rz, como 111000.',
    'Barras, rótulas: nenhuma, rotula ou 6 dígitos (1 = liberado).  Só tração: sim ou vazio.',
    'Cargas barras: z para cima (gravidade = qz negativo). Barras: 3 ou 3, 4, 5. qxf, qyf, qzf só para carga variável; a e b só para trecho.',
    'Coluna laje: carga gerada por uma laje mista. Mude a laje no programa: editada aqui, ela volta ao valor calculado.',
    'Casos, natureza: permanente ou variavel. Categoria: a mesma da aba Ações do programa.',
    'As abas Dimensionamento, Esforços, Reações e Material são resultados do último cálculo: não são lidas na importação.',
]


# ---------------------------------------------------------------------------------- xlsx minimo
def _col(i):
    s = ''
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def _celula(ref, v, estilo):
    if v is None or v == '':
        return ''
    if isinstance(v, bool):
        v = 'sim' if v else ''
    if isinstance(v, (int, float)) or hasattr(v, 'dtype'):
        v = float(v)
        return '' if not math.isfinite(v) else f'<c r="{ref}" s="{estilo}"><v>{int(v) if v == int(v) and abs(v) < 1e15 else repr(v)}</v></c>'
    return f'<c r="{ref}" s="{estilo}" t="inlineStr"><is><t xml:space="preserve">{escape(str(v))}</t></is></c>'


def escrever_xlsx(abas) -> bytes:
    """abas: [(nome, titulos ou None, linhas, {coluna: 'pct'})]. Titulo em negrito, congelado e com filtro."""
    est = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
           '<fonts count="2"><font><sz val="10"/><name val="Arial"/></font><font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Arial"/></font></fonts>'
           '<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>'
           '<fill><patternFill patternType="solid"><fgColor rgb="FF0E5A7A"/></patternFill></fill></fills>'
           '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
           '<cellXfs count="4"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="2" borderId="0" applyFont="1" applyFill="1"/>'
           '<xf numFmtId="9" fontId="0" fillId="0" borderId="0" applyNumberFormat="1"/><xf numFmtId="2" fontId="0" fillId="0" borderId="0" applyNumberFormat="1"/></cellXfs>'
           '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        n = len(abas)
        z.writestr('[Content_Types].xml', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
                   '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                   '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
                   + ''.join(f'<Override PartName="/xl/worksheets/sheet{i + 1}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for i in range(n)) + '</Types>')
        z.writestr('_rels/.rels', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        filtros = ''.join(f"<definedName name=\"_xlnm._FilterDatabase\" localSheetId=\"{i}\" hidden=\"1\">'{escape(a[0])}'!$A$1:${_col(len(a[1]) - 1)}${len(a[2]) + 1}</definedName>"
                          for i, a in enumerate(abas) if a[1])
        z.writestr('xl/workbook.xml', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                   'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
                   + ''.join(f'<sheet name="{escape(a[0])}" sheetId="{i + 1}" r:id="rId{i + 1}"/>' for i, a in enumerate(abas))
                   + f'</sheets><definedNames>{filtros}</definedNames></workbook>')
        z.writestr('xl/_rels/workbook.xml.rels', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   + ''.join(f'<Relationship Id="rId{i + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i + 1}.xml"/>' for i in range(n))
                   + f'<Relationship Id="rId{n + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>')
        z.writestr('xl/styles.xml', est)
        for k, (nome, tit, linhas, fmt) in enumerate(abas):
            todas = ([tit] if tit else []) + [list(l) for l in linhas]
            nc = max((len(l) for l in todas), default=1)
            larg = [min(60, max([8] + [len(str(l[c])) + 2 for l in todas[:300] if c < len(l) and l[c] is not None and not isinstance(l[c], float)])) for c in range(nc)]
            if not tit:
                larg = [120]
            x = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetViews><sheetView workbookViewId="0">']
            if tit:
                x.append('<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>')
            x.append('</sheetView></sheetViews><cols>' + ''.join(f'<col min="{c + 1}" max="{c + 1}" width="{w}" customWidth="1"/>' for c, w in enumerate(larg)) + '</cols><sheetData>')
            for i, l in enumerate(todas):
                cab = bool(tit) and i == 0
                x.append(f'<row r="{i + 1}">' + ''.join(_celula(f'{_col(c)}{i + 1}', v, 1 if cab else (2 if fmt.get(c) == 'pct' else 3 if fmt.get('dec') and isinstance(v, float) else 0)) for c, v in enumerate(l)) + '</row>')
            x.append('</sheetData>')
            if tit:
                x.append(f'<autoFilter ref="A1:{_col(len(tit) - 1)}{len(linhas) + 1}"/>')
            x.append('</worksheet>')
            z.writestr(f'xl/worksheets/sheet{k + 1}.xml', ''.join(x))
    return buf.getvalue()


def ler_xlsx(dados: bytes) -> dict:
    """{nome da aba: [[valores da linha], ...]} com numeros como float e o resto como texto."""
    try:
        z = zipfile.ZipFile(io.BytesIO(dados))
        wb = ET.fromstring(z.read('xl/workbook.xml'))
        rels = {r.get('Id'): r.get('Target') for r in ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))}
    except (zipfile.BadZipFile, KeyError, ET.ParseError):
        raise ValueError('O arquivo nao e uma planilha .xlsx valida (salve como "Pasta de Trabalho do Excel")')
    textos = []
    if 'xl/sharedStrings.xml' in z.namelist():
        textos = [''.join(t.text or '' for t in si.iter(NS + 't')) for si in ET.fromstring(z.read('xl/sharedStrings.xml'))]
    out = {}
    for s in wb.iter(NS + 'sheet'):
        alvo = rels.get(s.get(NSR + 'id'), '')
        alvo = alvo.lstrip('/') if alvo.startswith('/') else 'xl/' + alvo
        if alvo not in z.namelist():
            continue
        linhas = []
        for row in ET.fromstring(z.read(alvo)).iter(NS + 'row'):
            nr = int(row.get('r') or len(linhas) + 1)
            while len(linhas) < nr:
                linhas.append([])
            lin = linhas[nr - 1]
            for c in row.iter(NS + 'c'):
                letras = re.match(r'[A-Z]+', c.get('r') or '')
                k = len(lin)
                if letras:
                    k = 0
                    for ch in letras.group():
                        k = k * 26 + ord(ch) - 64
                    k -= 1
                v, t = c.find(NS + 'v'), c.get('t')
                if t == 'inlineStr':
                    val = ''.join(x.text or '' for x in c.iter(NS + 't'))
                elif v is None or v.text is None:
                    val = None
                elif t == 's':
                    val = textos[int(v.text)]
                elif t in ('str', 'b', 'e'):
                    val = v.text
                else:
                    val = float(v.text)
                while len(lin) <= k:
                    lin.append(None)
                lin[k] = val
        out[s.get('name')] = linhas
    return out


# ---------------------------------------------------------------------------------- modelo -> planilha
def _bits(v, nomes):
    """apoio/rotula do JSON -> texto da planilha."""
    if v is None:
        return nomes[0]
    if isinstance(v, str):
        return v
    return ''.join('1' if float(x) else '0' for x in v)


def _lista(v):
    return ', '.join(str(i) for i in v) if isinstance(v, (list, tuple)) else v


def exportar(d: dict, r: dict | None = None) -> bytes:
    nos = [[n['id'], n['x'], n['y'], n['z'], _bits(n.get('apoio'), ('livre',))] for n in d.get('nos', [])]
    barras = []
    for b in d.get('barras', []):
        f = b.get('flambagem') or {}
        barras.append([b['id'], b['ni'], b['nf'], b['secao'], b.get('material'), b.get('beta') or None, _bits(b.get('lib_i'), ('nenhuma',)), _bits(b.get('lib_f'), ('nenhuma',)),
                       b.get('funcao'), bool(b.get('so_tracao')), f.get('Ly'), f.get('Lz'), f.get('Lt'), f.get('Lb'), b.get('camada')])
    cb = [[c.get('caso'), _lista(c.get('barra')), *c['q'], *(c.get('qf') or [None] * 3), c.get('sistema', 'global'), c.get('a'), c.get('b'), c.get('laje')] for c in d.get('cargas_barras', [])]
    cp = [[c.get('caso'), _lista(c.get('barra')), c.get('a'), *c['F'], c.get('sistema', 'global')] for c in d.get('cargas_pontuais') or []]
    cn = [[c.get('caso'), c.get('no'), *(c.get(k) or 0 for k in GDL)] for c in d.get('cargas_nodais', [])]
    casos = [[k, a.get('natureza'), a.get('categoria')] for k, a in (d.get('acoes') or {}).items()]
    abas = [('Leia-me', None, [[t] for t in LEIA], {}),
            ('Nós', ['nó', 'x (m)', 'y (m)', 'z (m)', 'apoio'], nos, {}),
            ('Barras', ['barra', 'nó inicial', 'nó final', 'perfil', 'material', 'beta (graus)', 'rótula início', 'rótula fim', 'função', 'só tração',
                        'Ly (m)', 'Lz (m)', 'Lt (m)', 'Lb (m)', 'camada'], barras, {}),
            ('Cargas barras', ['caso', 'barras', 'qx (kN/m)', 'qy (kN/m)', 'qz (kN/m)', 'qxf (kN/m)', 'qyf (kN/m)', 'qzf (kN/m)', 'sistema', 'a (m)', 'b (m)', 'laje'], cb, {}),
            ('Cargas pontuais', ['caso', 'barras', 'a (m)', 'Fx (kN)', 'Fy (kN)', 'Fz (kN)', 'sistema'], cp, {}),
            ('Cargas nós', ['caso', 'nó', 'Fx (kN)', 'Fy (kN)', 'Fz (kN)', 'Mx (kN.m)', 'My (kN.m)', 'Mz (kN.m)'], cn, {}),
            ('Casos', ['caso', 'natureza', 'categoria'], casos, {})]
    if r:
        dim = []
        for bid, x in r['dim'].items():
            if x.get('erro'):
                dim.append([bid, x['perfil'], x['norma'], None, x['erro'], None, None, None, 'ERRO'])
                continue
            els = x.get('els')
            ok = x['razao'] <= 1.0 and (not els or els['razao'] <= 1.0)
            dim.append([bid, x['perfil'], x['norma'], float(x['razao']), x['verif'], x['comb'], float(els['razao']) if els else None, els['comb'] if els else None, 'OK' if ok else 'NÃO PASSA'])
        esf = []
        for bid, comps in r['ev']['barras'].items():
            l = [bid]
            for c in ('N', 'Vy', 'Vz', 'T', 'My', 'Mz'):
                mn, cmn, mx, cmx = comps[c]
                l += [float(mn), float(mx)]
            fl = r['es']['flecha'].get(bid)
            esf.append(l + [float(fl[0]) * 1000 if fl else None])
        rea = [[no] + [float(v) for g in lst for v in (g[0], g[2])] for no, lst in r['ev']['reacoes'].items()]
        from . import detalhamento as DT, lista_material as LM
        try:
            try:
                solda = DT.do_calculo(r, d.get('detalhamento'))
            except Exception:                                  # opcao de detalhe invalida: a lista sai so com os perfis
                solda = None
            lm = LM.lista(r['an'].m, solda=solda)
            mat = [[p['perfil'], p['n_pecas'], p['comprimento'], p['kg'], p['barras_comerciais'], p['kg_compra']] for p in lm['perfis']]
            mat += [[f'{c["marca"]} chapa {c["dims_mm"][0]:g}x{c["dims_mm"][1]:g}x{c["t"]:g} mm', c['qtd'], None, c['kg'], None, c['kg']] for c in lm['chapas']]
            mat += [[f['item'], f['qtd'], None, None, None, None] for f in lm['fixadores']]
        except Exception:
            mat = []
        pares = lambda cs, u: [f'{c} {q} ({u(c)})' for c in cs for q in ('mín', 'máx')]
        abas += [('Dimensionamento', ['barra', 'perfil', 'norma', 'ELU', 'verificação', 'combinação ELU', 'ELS', 'combinação ELS', 'situação'], dim, {3: 'pct', 6: 'pct'}),
                 ('Esforços', ['barra'] + pares(('N', 'Vy', 'Vz', 'T', 'My', 'Mz'), lambda c: 'kN' if c[0] in 'NV' else 'kN.m') + ['flecha ELS (mm)'], esf, {'dec': True}),
                 ('Reações', ['nó'] + pares(GDL, lambda c: 'kN' if c[0] == 'F' else 'kN.m'), rea, {'dec': True}),
                 ('Material', ['perfil', 'peças', 'comprimento (m)', 'peso (kg)', 'barras comerciais', 'compra (kg)'], mat, {'dec': True})]
    return escrever_xlsx(abas)


# ---------------------------------------------------------------------------------- planilha -> modelo
def _chave(t):
    """Titulo sem acento, unidade nem espaco: 'Nó inicial' -> 'noinicial'; 'qz (kN/m)' -> 'qz'."""
    t = unicodedata.normalize('NFD', re.sub(r'\(.*?\)', '', str(t or '')).lower())
    return re.sub(r'[^a-z0-9]', '', ''.join(c for c in t if not unicodedata.combining(c)))


SINON = {'id': 'barra', 'numero': 'barra', 'secao': 'perfil', 'aco': 'material', 'ni': 'noinicial', 'nf': 'nofinal', 'noi': 'noinicial', 'nof': 'nofinal'}


class _Aba:
    def __init__(self, nome, linhas, erros):
        self.nome, self.erros, self.regs = nome, erros, []
        i0 = next((i for i, l in enumerate(linhas) if sum(1 for v in l if v not in (None, '')) >= 2), None)
        if i0 is None:
            return
        tit = [_chave(v) for v in linhas[i0]]
        for i in range(i0 + 1, len(linhas)):
            reg = {t: v for t, v in zip(tit, linhas[i]) if t and v is not None and str(v).strip() != ''}
            if reg:
                self.regs.append((i + 1, reg))
        self.titulos = set(tit)

    def erro(self, lin, msg):
        self.erros.append(f'{self.nome}, linha {lin}: {msg}')

    def num(self, lin, reg, k, padrao=None, obrig=False):
        v = reg.get(k)
        if v is None:
            if obrig:
                self.erro(lin, f'falta "{k}"')
            return padrao
        try:
            x = float(v) if isinstance(v, float) else float(str(v).strip().replace(',', '.'))
            if math.isfinite(x):
                return x
        except ValueError:
            pass
        self.erro(lin, f'"{v}" nao e numero em "{k}"')
        return padrao

    def inteiro(self, lin, reg, k):
        x = self.num(lin, reg, k, obrig=True)
        if x is not None and x != int(x):
            self.erro(lin, f'"{k}" deve ser inteiro')
        return None if x is None else int(x)


def _texto(v):
    if isinstance(v, float):
        return str(int(v)) if v == int(v) else repr(v)
    return str(v).strip()


def _ler_bits(aba, lin, v, nomes, padrao):
    if v is None:
        return padrao
    t = _texto(v).lower().replace('ó', 'o').replace(' ', '')
    if t in nomes:
        return t
    if re.fullmatch(r'[01]{1,6}', t):
        return [int(c) for c in t.zfill(6)]
    aba.erro(lin, f'"{v}" invalido: use {", ".join(nomes)} ou 6 digitos 0/1')
    return padrao


def _ler_barras(aba, lin, v, ids):
    out = []
    for p in re.split(r'[,;\s]+', _texto(v) if v is not None else ''):
        m = re.fullmatch(r'(\d+)(?:-(\d+))?', p)
        if m:
            out += range(int(m[1]), int(m[2] or m[1]) + 1)
        elif p:
            aba.erro(lin, f'barra "{p}" invalida')
    faltam = [i for i in out if i not in ids]
    if not out or faltam:
        aba.erro(lin, f'barra {", ".join(map(str, faltam))} nao existe' if faltam else 'falta a barra')
    return out[0] if len(out) == 1 else out


def importar(dados: bytes, base: dict | None = None) -> dict:
    """Retorna {'modelo', 'avisos', 'resumo'}. Com base, atualiza o modelo atual: o que a planilha nao tem
    (vento, paineis, combinacoes, eixos, armaduras...) e mantido. Erros de preenchimento -> ValueError com a linha."""
    from . import secoes as S, materiais
    pl = {_chave(k): (k, v) for k, v in ler_xlsx(dados).items()}
    erros, avisos = [], []

    def aba(*nomes):
        for n in nomes:
            if n in pl:
                return _Aba(*pl[n], erros)
        return None
    an, ab = aba('nos', 'no'), aba('barras', 'barra')
    if an is None or ab is None or not an.regs:
        raise ValueError('A planilha precisa das abas "Nós" e "Barras". Exporte um modelo para ver o formato.')
    d = copy.deepcopy(base) if base else {'descricao': 'Importado de planilha', 'peso_proprio': 'PP', 'gerar_combinacoes': True, 'analise': {}, 'cargas_barras': [], 'cargas_nodais': [], 'cargas_pontuais': [],
                                          'material_padrao': 'ASTM A572 GR50', 'concreto_padrao': 'C25', 'acoes': {'PP': {'natureza': 'permanente', 'categoria': 'metalica'}}}
    velhos = {int(n['id']): n for n in d.get('nos') or []}
    nos, vistos = [], set()
    for lin, reg in an.regs:
        nid = an.inteiro(lin, reg, 'no')
        xyz = [an.num(lin, reg, k, 0.0, obrig=(k != 'y')) for k in 'xyz']
        if nid is None:
            continue
        if nid in vistos:
            an.erro(lin, f'nó {nid} repetido')
        vistos.add(nid)
        n = {**velhos.get(nid, {}), 'id': nid, **dict(zip('xyz', xyz))}
        ap = _ler_bits(an, lin, reg.get('apoio'), ('livre', 'engaste', 'articulado', 'rolete_z'), 'livre')
        if ap == 'livre':
            n.pop('apoio', None)
        else:
            n['apoio'] = ap
        nos.append(n)
    velhas = {int(b['id']): b for b in d.get('barras') or []}
    barras, ids = [], set()
    for lin, reg in ab.regs:
        reg = {SINON.get(k, k): v for k, v in reg.items()}
        bid, ni, nf = (ab.inteiro(lin, reg, k) for k in ('barra', 'noinicial', 'nofinal'))
        if None in (bid, ni, nf):
            continue
        if bid in ids:
            ab.erro(lin, f'barra {bid} repetida')
        ids.add(bid)
        for n in (ni, nf):
            if n not in vistos:
                ab.erro(lin, f'nó {n} não existe')
        if ni == nf:
            ab.erro(lin, 'nó inicial igual ao final')
        b = {**velhas.get(bid, {}), 'id': bid, 'ni': ni, 'nf': nf}
        perfil = _texto(reg.get('perfil') or '')
        try:
            b['secao'] = perfil
            S.por_nome(perfil)
        except Exception as ex:
            ab.erro(lin, str(ex) if perfil else 'falta o perfil')
        mat = _texto(reg.get('material') or '')
        if mat:
            if mat not in (d.get('materiais') or {}):
                try:
                    materiais.material(mat)
                except Exception:
                    ab.erro(lin, f'material "{mat}" nao reconhecido')
            b['material'] = mat
        else:
            b.pop('material', None)
        for k, t in (('lib_i', 'rotulainicio'), ('lib_f', 'rotulafim')):
            b[k] = _ler_bits(ab, lin, reg.get(t), ('nenhuma', 'rotula'), 'nenhuma')
        for k, t in (('funcao', 'funcao'), ('camada', 'camada')):
            if t in ab.titulos:
                b.pop(k, None)
                if reg.get(t):
                    b[k] = _texto(reg[t])
        if 'beta' in ab.titulos:
            b.pop('beta', None)
            if ab.num(lin, reg, 'beta'):
                b['beta'] = ab.num(lin, reg, 'beta')
        if 'sotracao' in ab.titulos:
            b.pop('so_tracao', None)
            if _texto(reg.get('sotracao') or '').lower() in ('sim', 's', '1', 'x', 'true', 'verdadeiro'):
                b['so_tracao'] = True
        f = dict(b.get('flambagem') or {})
        for k in ('Ly', 'Lz', 'Lt', 'Lb'):
            if k.lower() in ab.titulos:
                f.pop(k, None)
                v = ab.num(lin, reg, k.lower())
                if v is not None:
                    f[k] = v
        b.pop('flambagem', None)
        if f:
            b['flambagem'] = f
        barras.append(b)
    d['nos'], d['barras'] = nos, barras

    def sis(a, lin, reg):
        s = _texto(reg.get('sistema') or 'global').lower()
        if s not in ('global', 'local'):
            a.erro(lin, 'sistema deve ser global ou local')
        return s

    def caso(a, lin, reg):
        c = _texto(reg.get('caso') or '')
        if not c:
            a.erro(lin, 'falta o caso')
        return c
    a = aba('cargasbarras', 'cargasbarra')
    if a is not None:
        d['cargas_barras'] = []
        for lin, reg in a.regs:
            c = {'caso': caso(a, lin, reg), 'barra': _ler_barras(a, lin, reg.get('barras', reg.get('barra')), ids), 'q': [a.num(lin, reg, k, 0.0) for k in ('qx', 'qy', 'qz')]}
            if any(k in reg for k in ('qxf', 'qyf', 'qzf')):
                c['qf'] = [a.num(lin, reg, k, 0.0) for k in ('qxf', 'qyf', 'qzf')]
            if sis(a, lin, reg) == 'local':
                c['sistema'] = 'local'
            for k in ('a', 'b'):
                if k in reg:
                    c[k] = a.num(lin, reg, k)
            if reg.get('laje') and any(x.get('id') == _texto(reg['laje']) for x in d.get('lajes_mistas') or []):
                c['laje'] = _texto(reg['laje'])          # carga da laje mista: o programa a refaz
            d['cargas_barras'].append(c)
    a = aba('cargaspontuais', 'cargaspontual')
    if a is not None:
        d['cargas_pontuais'] = []
        for lin, reg in a.regs:
            bs = _ler_barras(a, lin, reg.get('barras', reg.get('barra')), ids)
            for bid in bs if isinstance(bs, list) else [bs]:
                c = {'caso': caso(a, lin, reg), 'barra': bid, 'a': a.num(lin, reg, 'a', 0.0), 'F': [a.num(lin, reg, k, 0.0) for k in ('fx', 'fy', 'fz')]}
                if sis(a, lin, reg) == 'local':
                    c['sistema'] = 'local'
                d['cargas_pontuais'].append(c)
    a = aba('cargasnos', 'cargasno')
    if a is not None:
        d['cargas_nodais'] = []
        for lin, reg in a.regs:
            no = a.inteiro(lin, reg, 'no')
            if no is not None and no not in vistos:
                a.erro(lin, f'nó {no} não existe')
            d['cargas_nodais'].append({'caso': caso(a, lin, reg), 'no': no, **{k: a.num(lin, reg, k.lower(), 0.0) for k in GDL if reg.get(k.lower())}})
    a = aba('casos', 'caso')
    if a is not None and a.regs:
        velhas_ac = d.get('acoes') or {}
        d['acoes'] = {}
        for lin, reg in a.regs:
            c = caso(a, lin, reg)
            d['acoes'][c] = {**velhas_ac.get(c, {}), 'natureza': _texto(reg.get('natureza') or 'variavel').lower().replace('á', 'a'), 'categoria': _texto(reg.get('categoria') or 'geral')}
    if erros:
        raise ValueError(f'{len(erros)} erro(s) na planilha:\n' + '\n'.join(erros[:12]) + ('\n...' if len(erros) > 12 else ''))
    usados = {c['caso'] for k in ('cargas_barras', 'cargas_pontuais', 'cargas_nodais') for c in d.get(k) or []}
    sem = sorted(usados - set(d.get('acoes') or {}))
    if sem:
        avisos.append('Classifique na aba Ações: ' + ', '.join(sem) + '.')
    vb = (d.get('vento') or {}).get('barras') or {}
    fora = set()
    for k, l in list(vb.items()):
        if isinstance(l, list):
            fora |= {i for i in l if i not in ids}
            vb[k] = [i for i in l if i in ids]
    if fora:
        avisos.append(f'Barras retiradas do vento por não existirem mais: {", ".join(map(str, sorted(fora)))}.')
    orf = [p.get('nome') or p.get('id') for p in d.get('paineis') or [] if any(n not in vistos for n in p.get('nos') or [])]
    if orf:
        d['paineis'] = [p for p in d['paineis'] if all(n in vistos for n in p.get('nos') or [])]
        avisos.append(f'Painel removido por falta de nó: {", ".join(map(str, orf))}.')
    return {'modelo': d, 'avisos': avisos, 'resumo': {'nos': len(nos), 'barras': len(barras), 'cargas': sum(len(d.get(k) or []) for k in ('cargas_barras', 'cargas_pontuais', 'cargas_nodais'))}}
