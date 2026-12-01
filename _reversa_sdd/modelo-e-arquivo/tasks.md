# Modelo e Arquivo, Tarefas de Implementação

> Unit `modelo-e-arquivo` · Reversa (Redator) · 2026-11-29
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Pré-requisitos

- [ ] Units `secoes` (`por_nome`, `nome_suspeito`) e `acoes` (`gerar`, `chave`, `ErroAcoes`) disponíveis ou substituídas por dublês.
- [ ] Units `cargas` (`moveis.aplicar`, `paineis.aplicar`) e `vento` (`aplicar_paineis`, `aplicar_portico`) disponíveis para o pipeline completo.
- [ ] Python 3 com `dataclasses`; sem dependências externas. 🟢

## Tarefas

- [ ] T-01, Definir os tipos `Vec6`, `Bool6` e as constantes `LIVRE`, `ENGASTE`, `ARTICULADO`, `ROTULA`
  - Origem no legado: `calcmetal/modelo.py:19-25`
  - Critério de pronto: valores iguais à tabela de constantes do `design.md`
  - Confiança: 🟢

- [ ] T-02, Implementar os dataclasses `Material` e `Secao`, com a property `Secao.peso`
  - Origem no legado: `calcmetal/modelo.py:28-66`
  - Critério de pronto: `Secao(A=1e-3, massa=0).peso` = 1e-3 × 7850 × 9,80665 / 1000 ≈ 0,07698 kN/m
  - Confiança: 🟢

- [ ] T-03, Implementar `No`, `Barra`, `CargaNodal`, `CargaDistribuida`, `CargaPontual`
  - Origem no legado: `calcmetal/modelo.py:69-123`
  - Critério de pronto: padrões iguais ao `data-dictionary.md` (ex.: `Barra.material = 'Aco'`, `so_tracao = False`)
  - Confiança: 🟢

- [ ] T-04, Implementar `Modelo` com os atalhos de construção, `combinacao` e `casos`
  - Origem no legado: `calcmetal/modelo.py:126-193`
  - Critério de pronto: `casos` devolve PP primeiro e sem repetição; com `caso_peso_proprio = None`, PP não aparece
  - Confiança: 🟢

- [ ] T-05, Implementar `Modelo.gerar_combinacoes(somente)`
  - Origem no legado: `calcmetal/modelo.py:166-183`
  - Critério de pronto: PP sem classificação entra como permanente/metálica; caso sem classificação lança `ErroAcoes`; `'ELS'` preserva as ELU existentes
  - Confiança: 🟢

- [ ] T-06, Implementar `Modelo.validar()` com as 10 verificações
  - Origem no legado: `calcmetal/modelo.py:195-227`
  - Critério de pronto: cada verificação tem um teste que produz a mensagem exata do legado
  - Confiança: 🟢

- [ ] T-07, Implementar a tabela `ACOS` e `materiais.material`
  - Origem no legado: `calcmetal/materiais.py:1-20`
  - Critério de pronto: os 20 aços com fy/fu iguais; busca ignora maiúsculas e espaços nas pontas; erro lista as opções
  - Confiança: 🟢

- [ ] T-08, Implementar `carregar` e `_b6`, com as tabelas `APOIOS` e `LIBS`
  - Origem no legado: `calcmetal/arquivo.py:7-21`
  - Critério de pronto: arquivo com BOM é lido; `"ENGASTE"` (maiúsculas) é aceito; lista `[1,0,...]` vira tupla de bool
  - Confiança: 🟢

- [ ] T-09, Implementar `de_dict`, etapas 1 a 7 (materiais, seções, nós, barras, cargas)
  - Origem no legado: `calcmetal/arquivo.py:24-64`
  - Critério de pronto: mescla de flambagem, carga em lista de barras e material pela tabela funcionam como no legado
  - Confiança: 🟢

- [ ] T-10, Implementar `de_dict`, etapas 8 a 12 (cargas móveis, avisos de perfil, painéis, ações, vento)
  - Origem no legado: `calcmetal/arquivo.py:65-93`
  - Critério de pronto: a ordem das chamadas é a mesma; aviso de perfil corta em 12 barras com "..."
  - Confiança: 🟢

- [ ] T-11, Implementar `de_dict`, etapas 13 e 14 (combinações manuais, automáticas e desativadas)
  - Origem no legado: `calcmetal/arquivo.py:94-119`
  - Critério de pronto: cenários de `requirements.md` passam, inclusive o erro de todas as ELU desativadas
  - Confiança: 🟢

## Tarefas de Teste

- [ ] TT-01, Happy path: JSON mínimo (2 nós, 1 barra, 1 caso classificado, `gerar_combinacoes: true`) produz modelo válido com combinações
- [ ] TT-02, Caso sem classificação lança `ErroAcoes`
- [ ] TT-03, Combinação manual com caso órfão: ignorado com aviso; combinação toda órfã é descartada
- [ ] TT-04, Desativar todas as ELU lança `ValueError`
- [ ] TT-05, Uma mensagem de `validar()` por regra (10 casos)
- [ ] TT-06, Aço por nome com maiúsculas e espaços; aço inexistente
- [ ] TT-07, Regressão: os modelos de `exemplos/` lidos pelo legado e pelo novo produzem os mesmos casos, combinações e cargas

> Hoje não há teste dedicado a `arquivo.py`. Ele é exercitado indiretamente por `test_paineis.py` (9 chamadas a `de_dict`/`carregar`), `test_acoes_vento.py`, `test_cargas_moveis.py`, `test_geradores.py` e outros. 🟢

## Ordem Sugerida

1. T-01 a T-03 (tipos), depois T-04 e T-07: não dependem de outras units.
2. T-06 e T-08: independentes do pipeline.
3. T-05 depende de `acoes`.
4. T-09 depende de `secoes`. T-10 depende de `cargas` e `vento`. T-11 depende de `acoes`.

## Lacunas Pendentes (🔴)

Nenhuma 🔴 nesta unit. Pontos 🟡 para decidir na reimplementação (ver `design.md` → Riscos):
- converter ou validar unidades em `materiais` do JSON;
- trocar `KeyError` cru por mensagem que cite a chave e o objeto;
- tratar seção explícita incompleta antes do dimensionamento.
