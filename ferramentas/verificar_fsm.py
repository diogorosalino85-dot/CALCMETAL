"""Confere o FSM contra teoria de placas e Euler e mostra tensoes criticas de alguns perfis."""
import math, time, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import numpy as np
from calcmetal import secoes as S
from calcmetal.dimensionamento import fsm

E = 200e6
s = S.tubo_retangular('Q', 100, 100, 2, ri=-1)
m = fsm.modelo_da_secao(s, E); sig = np.ones(len(m.nos))
print('placa  FSM %.1f MPa | teoria k=4 %.1f MPa' % (m.lambda_critico(0.098, sig) / 1e3,
      4 * math.pi**2 * E / (12 * 0.91) * (0.002 / 0.098)**2 / 1e3))
print('global FSM %.2f MPa | Euler %.2f MPa' % (m.lambda_critico(6.0, sig) / 1e3, math.pi**2 * E * s.Iz / (s.A * 36) / 1e3))
nomes = sys.argv[1:] or ['Ue 200x75x25x2.65', 'U 100x50x2', 'Ze 200x75x20x2', 'Cr 50x100x20x2', 'L 50x3',
                         'BOX 150x60x3', 'CA 142x40x12x0.95', 'IENR 90x40x12x0.95', 'Ue 90x40x12x0.95']
for nome in nomes:
    t = time.time(); sec = S.por_nome(nome); c = fsm.criticos(sec, E)
    n = len(fsm.modelo_da_secao(sec, E).nos)
    f = lambda caso, k: c[caso][k][0] / 1e3
    print(f'{nome:22s} nos={n:3d} {time.time()-t:5.2f}s | N: local {f("N","local"):7.1f} dist {f("N","dist"):7.1f}'
          f' | +My: local {f("+My","local"):7.1f} dist {f("+My","dist"):7.1f} MPa')
