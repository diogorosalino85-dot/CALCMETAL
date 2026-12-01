"""
Confere os motores do CalcMetal contra as listas de exercicios resolvidos:
  exercicio 1.pdf - Tracao e compressao (cantoneiras L, 2L e W150x22,5) - NBR 8800
  exercicio 2.pdf - Galpao Manual CBCA, portico W310x38,7, combinacao FD1, coluna D-E (flexao composta)
Uso:  .venv\\Scripts\\python.exe ferramentas\\conferir_exercicios.py
Os valores "livro" sao os resultados finais impressos nas resolucoes.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from calcmetal import secoes as S, Modelo, Analise, ARTICULADO
from calcmetal.modelo import Material
from calcmetal.materiais import material
from calcmetal.dimensionamento import nbr8800 as N8, comum

LINHAS = []


def cmp(rotulo, software, livro, tol=0.03):
    d = (software - livro) / livro if livro else 0.0
    ok = 'OK ' if abs(d) <= tol else 'DIF'
    LINHAS.append(f'  [{ok}] {rotulo:<48} software {software:10.2f}   livro {livro:10.2f}   ({d:+.1%})')


def mat(nome, E=None, G=None):
    m = material(nome)
    if E: m.E = E
    if G: m.G = G
    return m


def dupla_l_laminada(b_mm, t_mm, e_mm):
    """2L laminada costa com costa (abas verticais separadas pela chapa e), sem raios de concordancia."""
    b, t, e = b_mm / 1000, t_mm / 1000, e_mm / 1000
    rets = []
    for sg in (-1, 1):
        y_in, y_t, y_out = sg * e / 2, sg * (e / 2 + t), sg * (e / 2 + b)
        rets.append((min(y_in, y_t), max(y_in, y_t), 0, b))          # aba vertical
        rets.append((min(y_t, y_out), max(y_t, y_out), 0, t))        # aba horizontal
    p = S.retangulos(rets, J=2 * (2 * b - t) * t**3 / 3, sc=(0.0, t / 2))
    return S._secao(f'2L {b_mm}x{t_mm} e{e_mm}', p, 'L lam', (b, b, t), fonte='calculado (sem raios)')


def tracao(sec, m, Ct_An):
    return min(sec.A * m.fy / 1.1, Ct_An * sec.A * m.fu / 1.35)


E205, G77 = 205e6, 77e6           # exercicio 1 usa E = 20500 kN/cm2, G = 7700 kN/cm2
A36 = mat('ASTM A36', E205, G77)
A572 = mat('ASTM A572 GR50', E205, G77)

# ---------------------------------------------------------------- EXERCICIO 1
LINHAS.append('EXERCICIO 1 - Tracao e compressao (NBR 8800), E = 205 GPa como no livro')

# 01 - L4" x 1/4" tracao, Ct = 1 - 2,77/10,5
s = S.por_nome('LLM 101.6 X 6.35')
Ct = 1 - 2.77 / 10.5
cmp('01 L4x1/4 tracao - escoamento Ag fy/1,1', s.A * A36.fy / 1.1, 284.31)
cmp('01 L4x1/4 tracao - ruptura Ct An fu/1,35', Ct * s.A * A36.fu / 1.35, 272.81)
cmp('01 L4x1/4 tracao - NtRd do motor (Ct_An=0,736)', tracao(s, A36, Ct), 272.81)
cmp('01 esbeltez L/rmin', 5.39 / s.rz, 269.5)

# 02 - L3" x 1/4" compressao. O livro usa NBR 8800 5.3.4.? (cantoneira simples ligada por uma aba):
#      KL = 32 rx1 + 1,25 Lx1 com Lx1/rx1 > 80 e Ne = pi2 E Ix1 / (KL)2  (eixo geometrico, Ix1 = 50 cm4)
s = S.por_nome('LLM 76.2 X 6.35')
Q = N8.fator_q(s, A36)
cmp('02 L3x1/4 fator Q', Q, 1.00)
Ix1 = 50e-8; rx1 = 0.0236; Lx1 = 5.39
KL = 32 * rx1 + 1.25 * Lx1
Ne = math.pi**2 * A36.E * Ix1 / KL**2
lam0 = math.sqrt(Q * s.A * A36.fy / Ne)
cmp('02 Ne (E.1.4 cantoneira ligada por 1 aba, a mao)', Ne, 18.01)
cmp('02 NcRd (E.1.4 a mao + chi do motor)', comum.chi_compressao(lam0) * Q * s.A * A36.fy / 1.1, 14.44)
c = N8.compressao(s, A36, Lx1, Lx1, Lx1)
LINHAS.append(f'        motor (flexo-torcao, eixos principais, K=1, L=5,39 m): NcRd = {c["NcRd"]:.2f} kN  '
              f'(Ne={c["Ne"]:.2f}) - o motor NAO tem o metodo da cantoneira ligada por 1 aba')

# 03 - 2L3" x 1/4" chapa 10 mm, tracao. Ct = 1 - 2,13/10,5
s = dupla_l_laminada(76.2, 6.35, 10)
cmp('03 2L3x1/4 A (cm2)', s.A * 1e4, 18.58, 0.01)
# 2L: no motor y' = eixo horizontal (x do livro), z' = eixo de simetria (y do livro)
cmp('03 2L3x1/4 rx (cm)', s.ry * 100, 2.36)
cmp('03 2L3x1/4 ry (cm) - livro usa tabela de outro afastamento', s.rz * 100, 3.73, 0.07)
cmp('03 tracao - escoamento', s.A * A36.fy / 1.1, 422.27)
cmp('03 tracao - ruptura (Ct=0,797)', (1 - 2.13 / 10.5) * s.A * A36.fu / 1.35, 438.76)
cmp('03 NtRd do motor', tracao(s, A36, 1 - 2.13 / 10.5), 422.27)

# 04 - 2L3" x 1/4" compressao. Livro: KxLx = 0,5 x 269,5 ; KyLy = 0,5 x 539 (sem flexo-torcao)
Lx, Ly = 0.5 * 2.695, 0.5 * 5.39
cmp('04 Q', N8.fator_q(s, A36), 1.00)
g = comum.cargas_globais(s, A36.E, A36.G, Lx, Ly, Ly)     # motor: (L em torno de y'=x livro, z'=y livro, torcao)
cmp('04 Nex', g['Ny'], 1114.28)
cmp('04 Ney (livro ry=3,73 de outro afastamento)', g['Nz'], 720.10, 0.12)
c = N8.compressao(s, A36, Lx, Ly, Ly)
cmp('04 NcRd do motor (inclui flexo-torcao)', c['NcRd'], 323.0)
lam0 = math.sqrt(s.A * A36.fy / min(g['Ny'], g['Nz']))
cmp('04 NcRd do motor sem flexo-torcao (como o livro)', comum.chi_compressao(lam0) * s.A * A36.fy / 1.1, 323.0)
LINHAS.append(f'        flexo-torcao: Nt={g["Nt"]:.0f} kN, Ne(cubica)={g["Ne"]:.0f} kN < Ney={g["Nz"]:.0f} -> o livro ignorou')
cmp('04 espacamento max. chapas l = 1,5 x lambda_max / 2 (cm)', 0.5 * max(Lx / s.ry, Ly / s.rz) * 1.50, 54.19, 0.07)

# 05 - W150x22,5 A572 Gr50, K = 0,7 em x e y, Kz = 1, L = 269,6 cm
s = S.por_nome('W 150 X 22.5')
L = 2.696
cmp('05 W150x22,5 Q', N8.fator_q(s, A572), 1.00)
g = comum.cargas_globais(s, A572.E, A572.G, 0.7 * L, 0.7 * L, L)
cmp('05 Nex', g['Ny'], 6981.83)
cmp('05 Ney', g['Nz'], 2198.51)
cmp('05 Nez (torcao)', g['Nt'], 1678.45)
c = N8.compressao(s, A572, 0.7 * L, 0.7 * L, L)
cmp('05 NcRd', c['NcRd'], 708.72)

# 06 - 2L 2" x 1/8" A36, chapa 5/16" (7,94 mm), L = 250 cm, K = 1, Nsd = 125 kN
s = dupla_l_laminada(50.8, 3.2, 7.94)
cmp('06 2L2x1/8 A (cm2)', s.A * 1e4, 6.20, 0.02)
cmp('06 Q', N8.fator_q(s, A36), 0.9186)
g = comum.cargas_globais(s, A36.E, A36.G, 2.5, 2.5, 2.5)
cmp('06 Nex', g['Ny'], 51.21)
cmp('06 Ney', g['Nz'], 113.86, 0.05)
c = N8.compressao(s, A36, 2.5, 2.5, 2.5)
cmp('06 NcRd (livro 40,83 < 125 -> reprovado)', c['NcRd'], 40.83)

# 07 - 2L 3" x 3/16", mesmas condicoes
s = dupla_l_laminada(76.2, 4.76, 7.94)
cmp('07 2L3x3/16 A (cm2)', s.A * 1e4, 14.06, 0.02)
cmp('07 Q', N8.fator_q(s, A36), 0.9153)
g = comum.cargas_globais(s, A36.E, A36.G, 2.5, 2.5, 2.5)
cmp('07 Nex', g['Ny'], 258.97)
c = N8.compressao(s, A36, 2.5, 2.5, 2.5)
cmp('07 NcRd (livro 174,6 > 125 -> aprovado)', c['NcRd'], 174.6)

# 08 - 2L3" x 1/4" tracao 350 kN: An = 17,55 cm2, Ct = 1 - 2,13/8
s = dupla_l_laminada(76.2, 6.35, 7.94)
Ct, An = 1 - 2.13 / 8, 17.55e-4
cmp('08 ruptura secao liquida', Ct * An * A36.fu / 1.35, 379.6)
cmp('08 NtRd do motor (Ct_An = Ct An/Ag)', tracao(s, A36, Ct * An / s.A), 379.6)

# ---------------------------------------------------------------- EXERCICIO 2
LINHAS.append('')
LINHAS.append('EXERCICIO 2 - Galpao CBCA, portico W310x38,7, FD1 (E = 200 GPa, A572 Gr50)')
W = 'W 310 X 38.7'
m = Modelo(); m.caso_peso_proprio = None
m.materiais['A572'] = mat('ASTM A572 GR50')
m.secoes[W] = S.por_nome(W)
m.no(1, 0, 0, 0, ARTICULADO); m.no(2, 0, 0, 6.0); m.no(3, 7.5, 0, 7.322); m.no(4, 15, 0, 6.0); m.no(5, 15, 0, 0, ARTICULADO)
for i, (a, b) in enumerate([(1, 2), (2, 3), (3, 4), (4, 5)], 1):
    m.barra(i, a, b, W, 'A572')
for bid in (2, 3):
    m.carga_barra('FD1', bid, (0, 0, -5.63))       # 5,63 kN/m ao longo da barra (soma das reacoes 85,74 kN)
m.carga_no('FD1', 2, Fx=0.25)
r = Analise(m).caso('FD1')
R1, R5 = r.reacoes[1], r.reacoes[5]
cmp('FD1 reacao vertical A', R1[2], 42.77)
cmp('FD1 reacao vertical E', R5[2], 42.97)
cmp('FD1 reacao horizontal A', R1[0], 13.42)
cmp('FD1 reacao horizontal E', -R5[0], 13.67)
e1, e4, e2 = r.esforcos(1), r.esforcos(4), r.esforcos(2)
cmp('FD1 momento em B (|M|)', abs(e1['My'][-1]), 80.51)
cmp('FD1 momento em D (|M|)', abs(e4['My'][0]), 82.01)
cmp('FD1 momento em C (|M|)', abs(e2['My'][-1]), 61.49)
cmp('FD1 normal coluna D-E (|N|)', abs(e4['N'][0]), 42.97)
dB = r.deslocamento(2)[0] * 1000
cmp('FD1 deslocamento horizontal B (mm, livro -14,02)', abs(dB), 14.02, 0.05)

# Coluna D-E: L = 6 m, Kx = Ky = Kz = 1, Lb = 6 m, Cb do diagrama triangular
s, A = m.secoes[W], m.materiais['A572']
c = N8.compressao(s, A, 6.0, 6.0, 6.0)
cmp('D-E Q (livro Qa = 0,94)', c['Q'], 0.94)
cmp('D-E Ne', c['Ne'], 398.62)
cmp('D-E NcRd', c['NcRd'], 317.8)
Cb = comum.cb(abs(e4['My']))
cmp('D-E Cb', Cb, 1.667)
f = N8.flexao(s, A, 'y', 6.0, 6.0, Cb)
cmp('D-E Mpl (Z fy)', f['Mpl'], 212.313)
cmp(f'D-E MRd ({f["modo"]})', f['MRd'], 132.40)
cmp('D-E VRd (alma)', N8.cortante(s, A, 'z'), 338.35)
Nsd, Msd = abs(e4['N'][0]), abs(e4['My'][0])
cmp('D-E interacao N+M (5.5.1.2)', Nsd / (2 * c['NcRd']) + Msd / f['MRd'], 0.69)

print('\n'.join(LINHAS))
print(f'\n{sum("[OK ]" in l for l in LINHAS)} OK, {sum("[DIF]" in l for l in LINHAS)} com diferenca > tolerancia')
