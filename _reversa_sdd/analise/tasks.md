# Análise Estrutural, Tarefas de Implementação

> Unit `analise` · Reversa (Redator) · 2026-11-29
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Pré-requisitos

- [ ] Unit `modelo-e-arquivo` pronta (`Modelo`, `validar`, `casos`).
- [ ] `numpy` e `scipy` instalados. 🟢 `dependencies.md`
- [ ] Casos de referência com solução fechada (viga biapoiada, balanço, pórtico simples) e os exercícios de `tests/test_exercicios_livro.py`.

## Tarefas

- [ ] T-01, Implementar `eixos_locais` e `matriz_transformacao`
  - Origem no legado: `calcmetal/elemento.py:6-33`
  - Critério de pronto: barra horizontal em X tem y = +Y global e z = +Z; barra vertical usa y = Y global; L < 1e-9 lança `ValueError`
  - Confiança: 🟢

- [ ] T-02, Implementar `rigidez_local` e `geometrica_local` (sem termo de torção)
  - Origem no legado: `calcmetal/elemento.py:35-70`
  - Critério de pronto: matrizes simétricas; Pcr de Euler de um pilar biarticulado com 4 elementos difere menos de 1 %
  - Confiança: 🟢

- [ ] T-03, Implementar cargas equivalentes: linear, pontual (Hermite) e parcial (Gauss 5 pontos)
  - Origem no legado: `calcmetal/elemento.py:72-91,110-146`
  - Critério de pronto: carga parcial em a = 0, b = L igual à carga inteira; engastamento perfeito qL²/12
  - Confiança: 🟢

- [ ] T-04, Implementar `condensar`
  - Origem no legado: `calcmetal/elemento.py:93-108`
  - Critério de pronto: barra com rótula numa ponta tem momento nulo nessa ponta; krr singular lança o erro do legado
  - Confiança: 🟢

- [ ] T-05, Implementar `Analise.__init__` e `_montar` (validação, rigidez, molas, apoios, treliça automática)
  - Origem no legado: `calcmetal/analise.py:201-298`
  - Critério de pronto: rigidez global igual à do legado (norma da diferença < 1e-9 relativa) nos exemplos
  - Confiança: 🟢

- [ ] T-06, Implementar `_eh_plano_xz` sem `plano_automatico` (correção 19)
  - Origem no legado: `calcmetal/analise.py:300-323`
  - Critério de pronto: detecção sempre ligada; mesmos critérios do legado (y único, sem alpha, beta múltiplo de 90°, sem carga fora do plano)
  - Confiança: 🟢

- [ ] T-07, Implementar a estabilização de rotações, `_fatorar` e `_estabilizar_rotacoes`
  - Origem no legado: `calcmetal/analise.py:270-290,325-357`
  - Critério de pronto: treliça com nós rotulados calcula com aviso; mecanismo com translação dá o erro com os GDL
  - Confiança: 🟢

- [ ] T-08, Implementar `_vetor_cargas` e `_montar_vetor_cargas` com cache
  - Origem no legado: `calcmetal/analise.py:359-414`
  - Critério de pronto: peso próprio = −A·γ em z global; `a` limitado a [0, L]; carga local girada por R
  - Confiança: 🟢

- [ ] T-09, Implementar `caso`, `combinacao`, `resultado` e `_fatores`
  - Origem no legado: `calcmetal/analise.py:416-441,513-548`
  - Critério de pronto: reações descontam a parcela das molas; combinação = soma fatorada
  - Confiança: 🟢

- [ ] T-10, Implementar tirantes: `_k_axial`, `_alongamento`, `_combinacao_so_tracao`
  - Origem no legado: `calcmetal/analise.py:443-511`
  - Critério de pronto: limite de 40 iterações, rigidez residual 1e-6, aviso se não estabiliza
  - Confiança: 🟢

- [ ] T-11, Implementar 2ª ordem: `_carga_combinada`, `_pre_2a`, `_resolver_2a`, `segunda_ordem`
  - Origem no legado: `calcmetal/analise.py:549-657`
  - Critério de pronto: 80 iterações, tolerância 1e-7, mensagens de instabilidade iguais; Cholesky até 3000 GDL
  - Confiança: 🟢

- [ ] T-12, Implementar `preparar_segunda_ordem` (direções, variantes, B2, classe, redução, ELS)
  - Origem no legado: `calcmetal/analise.py:664-717`
  - Critério de pronto: limites 1,1 e 1,4; redução 0,8 em média e grande; nomes das variantes `"<comb> NX+"` etc.
  - Confiança: 🟢

- [ ] T-13, Implementar `Resultado.esforcos`, `flechas`, P-δ interno, `flecha_relativa`, `extremos`
  - Origem no legado: `calcmetal/analise.py:37-199`
  - Critério de pronto: malha de 801 pontos; tração por `solve_banded`; compressão divergente usa 1ª ordem e avisa; desconto N·(u − u(0))
  - Confiança: 🟢

- [ ] T-14, Implementar `envoltoria`, `barras_locais`, `combos_locais`
  - Origem no legado: `calcmetal/analise.py:719-775`
  - Critério de pronto: combinações com caso local só nas receptoras; fora de reações e deslocamentos
  - Confiança: 🟢

## Tarefas de Teste

- [ ] TT-01, Viga biapoiada, balanço e pórtico simples contra solução fechada
- [ ] TT-02, Erros: modelo inválido, mecanismo com translação, liberação instável
- [ ] TT-03, Tirantes: X de contraventamento (hoje em `tests/test_tirantes.py`)
- [ ] TT-04, 2ª ordem: B2 e classes (hoje em `tests/test_segunda_ordem.py`)
- [ ] TT-05, P-δ interno com tração grande (N > π²EI/L²) sem divergir
- [ ] TT-06, Pórtico plano XZ travado automaticamente, com o aviso
- [ ] TT-07, Regressão contra o legado: `tests/test_analise.py`, `tests/test_regressao.py`, `tests/test_exercicios_livro.py`

> Hoje: 23 testes em `test_analise.py`, `test_segunda_ordem.py` e `test_tirantes.py`, mais regressão e exercícios. 🟢

## Ordem Sugerida

1. T-01 a T-04 (`elemento.py`): puros, testáveis isolados.
2. T-05 a T-09: análise linear completa.
3. T-13: esforços (precisa de T-09).
4. T-10, T-11, T-12: tirantes e 2ª ordem.
5. T-14 por último (precisa de esforços e de `info_vento` da unit `vento`).

## Lacunas Pendentes (🔴)

Nenhuma 🔴. Correção 19 decidida (T-06). Pontos 🟡 em `design.md` → Riscos.
