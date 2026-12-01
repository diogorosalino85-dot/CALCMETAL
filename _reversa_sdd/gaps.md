# Lacunas abertas: CalcMetal

> Revisor · 2026-11-30 · `doc_level = completo`
> Lacunas que dependem da leitura da norma ou de arquivo do usuário. Ficam 🔴 no relatório de confiança até serem resolvidas.

| # | Unit | Questão | O que falta | Depende de |
|---|---|---|---|---|
| 1 | `dimensionamento` | ⏸ Q-04 🟡 L laminada e T na flexão | usar `Ly` no eixo fraco também na NBR 8800? E qual referência adotar para validar a flexão de L laminada e T (AISC 360 F9/F10, por exemplo)? | NBR 14762 / AISC 360, 2 exemplos |
| 2 | `importacao` | Q-01 🔴 Códigos de direção 7 e 8 das cargas distribuídas | gerar no mCalcLSF um `.lsf` de teste com uma barra inclinada, uma carga de cada código, e comparar as reações? | arquivo `.lsf` de teste do mCalcLSF |
| 3 | `importacao` | Q-03 🟡 Combinações e cargas concentradas sem teste | usar um `.lsf` real com momento concentrado e combinações para criar um teste de regressão? | arquivo `.lsf` de teste do mCalcLSF |
| 4 | `interface-web` | ✅ Q-01 Isopletas de V0 por estado: NBR 6123:1988 ou 2023? | ver `interface-web/questions.md` | NBR 6123:2023, mapa de isopletas |
| 5 | `ligacoes` | ✅ Q-04 Placa de base: conferir σc,Rd e atrito | conferir contra o texto da 2024 e ajustar, ou manter como pré-dimensionamento com o aviso atual? | NBR 8800:2024, placa de base |
| 6 | `vento` | ✅ Q-03 Larguras das faixas VLOC (RN-VEN-08) | conferir as figuras das Tabelas 6, 7 e 8 da NBR 6123:2023 (texto disponível na acervo de normas do usuário) e confirmar ou corrigir as duas larguras? | NBR 6123:2023, figuras das Tabelas 6, 7 e 8 |

Cada lacuna tem uma tarefa correspondente em `.reversa/roteiro.md`, seção 3.

## Fechamento 2026-11-30

- **#4 isopletas:** resolvida pela correção 22 (mapa da 2023 = 1988, referência e aviso de V0 já no código).
- **#6 VLOC:** paredes d = mín(0,2b; h) confirmada no texto da NBR 6123:2023 (Tabela 6, Nota 4). Largura do telhado y = mín(h; 0,15b) só aparece nas figuras (fora da transcrição); valores das Tabelas 7 e 8 iguais aos de 1988. Decisão do usuário: manter y e trocar o "CONFERIR larguras" pela fonte (`calcmetal/vento.py`, `web/memoria_vento.js`).
- **#5 placa de base:** fórmulas de 6.6.5 e 6.7.2.2 ilegíveis na transcrição da NBR 8800:2024 (μ cortado). Decisão: manter como pré-dimensionamento com o aviso atual (`ligacoes.py`), sem mudança de cálculo.
- **#1 L/T eixo fraco:** ✅ fechada em 2026-11-30. `nbr8800.flexao`: T pelo AISC 360-16 F9 (menor dos sentidos, Cb = 1) e eixo de simetria como F6; cantoneira simples laminada pelo F10 (βw = 2j, sinal desfavorável). MzRd passa a usar Ly. 2L segue simplificado. Validado: βw e rz da L6x4x3/8 contra tabela AISC; F10 = Anexo E (1 %); F9 próximo do Anexo E e conservador com alma comprimida (`tests/test_flexao_l_t_nbr8800.py`).
- **#2, #3 .lsf:** abertas até o usuário gerar um `.lsf` de teste no mCalcLSF.

- **Códigos 7/8 do .lsf (2026-11-30, TELHADO.lsf):** código 8 confirmado como vertical global por comprimento real (peso próprio com a mesma intensidade em barra horizontal, inclinada e vertical). Leitura das combinações conferida com o arquivo. Ainda sem exemplo: código 7 em barra inclinada (aviso só para 7) e momento concentrado (o arquivo não tem cargas concentradas).
