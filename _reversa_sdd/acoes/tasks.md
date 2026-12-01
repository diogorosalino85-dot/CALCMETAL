# Ações e Combinações, Tarefas de Implementação

> Unit `acoes` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Pré-requisitos

- [ ] Tabelas 1 e 2 da NBR 8800:2024 (e NBR 8681:2003) para conferência.
- [ ] Nenhuma dependência de outra unit para o núcleo; a integração usa `modelo-e-arquivo`.

## Tarefas

- [ ] T-01, Declarar `GAMA_G`, `GAMA_Q`, `PSI` e `ErroAcoes`
  - Origem no legado: `calcmetal/acoes.py:18-49`
  - Critério de pronto: valores iguais às tabelas de `requirements.md`; `indireta` com γf = 0
  - Confiança: 🟢

- [ ] T-02, Implementar `_info` com as validações e mensagens de RN-01 a RN-03
  - Origem no legado: `calcmetal/acoes.py:52-66`
  - Critério de pronto: categoria inválida lista as opções; `psi` explícito libera a categoria; `grupo` padrão = nome. Aplicar a decisão de Q-02
  - Confiança: 🟢 / 🔴 (Q-02)

- [ ] T-03, Implementar `_fmt` e `chave`
  - Origem no legado: `calcmetal/acoes.py:69-75`
  - Critério de pronto: `chave({'SC': 1.5, 'PP': 1.25, '_tipo': 'ELU'}) == '1.25*PP + 1.5*SC'`
  - Confiança: 🟢

- [ ] T-04, Implementar `gerar`: agrupamento, `add` com arredondamento e deduplicação, `secundarios`
  - Origem no legado: `calcmetal/acoes.py:78-96`
  - Critério de pronto: mesma combinação gerada por dois caminhos aparece uma vez
  - Confiança: 🟢

- [ ] T-05, Gerar as ELU (com sucção) e as ELS rara, frequente e quase permanente
  - Origem no legado: `calcmetal/acoes.py:98-130`
  - Critério de pronto: `test_combinacoes_basicas` e `test_grupo_exclusivo` passam
  - Confiança: 🟢

- [ ] T-06, Numerar por tipo e montar a saída
  - Origem no legado: `calcmetal/acoes.py:132-136`
  - Critério de pronto: nomes `ELU01`… na ordem de geração; `descricao` = `_fmt`
  - Confiança: 🟢

- [ ] T-07, Integrar com o modelo: `gerar_combinacoes` (todas / só ELS), peso próprio padrão, casos sem classificação
  - Origem no legado: `calcmetal/modelo.py:166-182`
  - Critério de pronto: critério "Classifique os casos" de `requirements.md`. Aplicar a decisão de Q-01
  - Confiança: 🟢 / 🔴 (Q-01)

- [ ] T-08, Desativação por chave na leitura do arquivo e erro sem ELU
  - Origem no legado: `calcmetal/arquivo.py:108-122`
  - Critério de pronto: desativação sobrevive à troca de nomes; todas as ELU desativadas → `ValueError`
  - Confiança: 🟢

## Tarefas de Teste

- [ ] TT-01, Rodar `test_combinacoes_basicas`, `test_grupo_exclusivo` e `test_classificacao_obrigatoria` (`tests/test_acoes_vento.py`).
- [ ] TT-02, Sem variáveis: exatamente 1 ELU, 1 ELS_rara e 1 ELS_qp (tipos diferentes não se fundem, mesmo com fatores iguais).
- [ ] TT-03, Permanente `indireta` some da combinação de sucção.
- [ ] TT-04, Dois grupos de variáveis com 2 casos cada: contar as combinações (principal × (1 + produto dos outros)).
- [ ] TT-05, Chave estável: reordenar os casos não muda as chaves.

## Ordem Sugerida

1. T-01 a T-03 (tabelas, classificação, chave).
2. T-04 a T-06 (geração).
3. T-07 e T-08 (integração), depois da unit `modelo-e-arquivo`.

## Lacunas Pendentes (🔴)

- Q-01 `gerar_combinacoes: true` apaga as combinações manuais em silêncio.
- Q-02 Validação de `gama` e `psi` com mensagem clara.
- 🟡 ψ da categoria `truncada` a conferir com a norma.
