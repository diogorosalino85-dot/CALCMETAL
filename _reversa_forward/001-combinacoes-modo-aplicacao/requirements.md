# Requirements: Combinações — modo de aplicação e interface mais claros

> Identificador: `001-combinacoes-modo-aplicacao`
> Data: `2026-12-02`
> Pasta da extração reversa: `_reversa_sdd/`
> Confidência: 🟢 CONFIRMADO, 🟡 INFERIDO, 🔴 LACUNA / DÚVIDA
> Pedido original: "alterar a forma de gerar combinações de ações"; esclarecido pelo usuário: "em relação à interface e ao modo de aplicação, está confuso" e "as cargas ficam em colunas horizontais, quero uma solução mais dinâmica: ao clicar em combinações abrir uma segunda janela, e dar sugestões".

## 1. Resumo executivo

Hoje a aba Ações controla as combinações com um seletor de três valores (`Sim` / `ELU minhas + ELS automáticas` / `Não`) e edita as combinações do usuário numa tabela com **uma coluna horizontal por caso de carga** (`app.js:198-205`), que cresce para o lado e fica ilegível com muitos casos. A feature move a gestão das combinações para uma **segunda janela (modal)**, aberta por um botão "Combinações" na aba Ações, com edição dinâmica por combinação e sugestões. Torna claro o que é automático, o que é do usuário e o que entra no cálculo. O usuário (engenheiro estrutural) passa a ver e controlar a origem de cada combinação sem apagar nem copiar nada sem querer. O gerador (`acoes.gerar`) e as regras da NBR 8681 não mudam.

## 2. Contexto a partir do legado

| Fonte | Trecho relevante | Confidência |
|-------|------------------|-------------|
| `_reversa_sdd/interface-web/design.md#Combinações` | Tabela dos 3 modos de `gerar_combinacoes`: `true` todas automáticas; `'ELS'` ELU do usuário + ELS automáticas; `false` só as do usuário | 🟢 |
| `_reversa_sdd/interface-web/design.md` (`renderCombos`, `app.js:162-260`) | Mesma tela mostra lista de automáticas com caixas, editor das "minhas", botões "Copiar as automáticas", "Copiar para editar como minhas" e "Apagar as minhas combinações", conforme o modo | 🟢 |
| `_reversa_sdd/acoes/requirements.md#Integração com o modelo` (RN-19) | `true` apaga as manuais lidas do JSON; `"ELS"` mantém as manuais e acrescenta as ELS | 🟢 |
| `_reversa_sdd/acoes/questions.md#Q-01` | Decidido em 2026-11-30: manter as manuais somadas às automáticas com `true` (manual de mesmo nome prevalece) | 🟢 |
| `_reversa_sdd/domain.md#RN-ACO-08` | A identidade da automática é a chave (expressão), usada em `combinacoes_desativadas` | 🟢 |
| `_reversa_sdd/domain.md#RN-MOD-04` | Desativar todas as ELU é erro | 🟢 |
| `_reversa_sdd/interface-web/requirements.md#RF-IW-C3` | Editor de combinações deve chamar `salvarEstado()` (Ctrl+Z) | 🟢 |
| `_reversa_sdd/interface-web/design.md` (diálogos nativos) | `confirm()` nativo bloqueia a janela do pywebview | 🟡 |

## 3. Personas e cenários de uso

| Persona | Objetivo | Cenário-chave |
|---------|----------|---------------|
| Engenheiro estrutural | Saber exatamente quais combinações o cálculo usa | Abre a aba Ações e vê uma lista única com a origem de cada combinação |
| Engenheiro estrutural | Montar uma combinação sem rolar uma tabela larga | Na janela de combinações, escolhe os casos de uma lista e informa o fator de cada um |
| Engenheiro estrutural | Partir de uma sugestão em vez de começar do zero | A janela sugere combinações; ele aceita, edita ou ignora |
| Engenheiro estrutural | Acrescentar uma combinação que o gerador não faz (ex.: permanente parcialmente favorável) | Cria a combinação sem perder as automáticas e sem trocar de modo |
| Engenheiro estrutural | Ajustar uma automática | Copia só essa combinação para as suas e a edita |

## 4. Regras de negócio novas ou alteradas

1. **RN-01:** A origem de cada combinação (automática ou do usuário) fica visível na lista. 🟡 — Tipo: nova.
2. **RN-02:** Trocar de modo nunca apaga nem substitui combinações do usuário sem confirmação que diga quantas serão afetadas. 🟡 — Origem: `_reversa_sdd/interface-web/design.md#Combinações` — Tipo: alterada.
3. **RN-03:** Com geração automática ligada, as combinações do usuário somam-se às automáticas; a do usuário com o mesmo nome prevalece. 🟢 — Origem: `_reversa_sdd/acoes/questions.md#Q-01` (decidido; o requisito deixa de depender do modo).
4. **RN-04:** O resultado do cálculo não muda para um mesmo conjunto de combinações ativas: `acoes.gerar`, a chave e `combinacoes_desativadas` ficam como estão. 🟢 — Origem: `_reversa_sdd/domain.md#RN-ACO-05..08` — Tipo: nova (restrição).
5. **RN-05:** Modelos e JSON já gravados com `gerar_combinacoes` `true`, `"ELS"` ou `false` abrem e calculam com o mesmo resultado de antes. 🟢 — Origem: `_reversa_sdd/acoes/requirements.md` (RN-19) — Tipo: nova (compatibilidade).
6. **RN-06:** A tela informa o total de combinações ELU e ELS efetivamente usadas pelo cálculo, e avisa se nenhuma ELU restar. 🟡 — Origem: `_reversa_sdd/domain.md#RN-MOD-04`.

## 5. Requisitos Funcionais

| ID | Requisito | Prioridade | Critério de aceite | Confidência |
|----|-----------|------------|--------------------|-------------|
| RF-10 | Botão "Combinações" na aba Ações abre uma segunda janela (modal próprio) com toda a gestão das combinações; a aba mantém só o resumo e o botão | Must | Clicar no botão abre a janela; fechar volta à aba sem perder alterações já aplicadas | 🟢 |
| RF-11 | Na janela, cada combinação é editada como uma lista vertical de linhas "caso + fator" (com "+ caso" escolhendo entre os casos do modelo), no lugar de uma coluna por caso | Must | Modelo com 12 casos edita uma combinação sem rolagem horizontal | 🟢 |
| RF-12 | A janela sugere as combinações automáticas da NBR 8681 (as geradas por `acoes.gerar`) que o usuário ainda não tem como suas; cada sugestão pode ser aceita, aceita e editada ou ignorada. Não sugere combinações que o gerador não faz | Must | Sugestão aceita aparece na lista como "minha" com os fatores da automática; nenhuma sugestão fora do conjunto de `acoes.gerar` | 🟢 |
| RF-01 | Mostrar uma lista única de combinações, cada linha com nome, tipo, expressão e origem (automática / minha) | Must | Modelo com 3 casos mostra automáticas e minhas na mesma tabela, com a coluna de origem | 🟡 |
| RF-02 | Permitir ativar ou desativar cada automática pela lista (grava em `combinacoes_desativadas`) | Must | Desmarcar uma automática a tira do cálculo e o contador cai em 1 | 🟢 |
| RF-03 | Permitir criar, editar e apagar combinações do usuário sem mudar o modo de geração | Must | Criar `MINHA01` com automáticas ligadas mantém as automáticas e inclui a nova no cálculo | 🟡 |
| RF-04 | Copiar uma combinação automática (individual) para as do usuário | Should | Botão numa linha cria a cópia editável; a automática correspondente pode ser desativada | 🟡 |
| RF-05 | Substituir o seletor de 3 valores por controles com texto que diga o que cada um faz, com os mesmos efeitos sobre `gerar_combinacoes` | Must | O texto de cada opção descreve ELU e ELS; `gerar_combinacoes` gravado equivale ao modo escolhido | 🟡 |
| RF-06 | Mostrar o resumo "N ELU e N ELS no cálculo" e avisar quando nenhuma ELU estiver ativa | Must | Desmarcar todas as ELU mostra o aviso antes de calcular | 🟢 |
| RF-07 | Toda alteração de combinação entra no desfazer (`salvarEstado()`) | Should | Ctrl+Z desfaz criar, apagar, copiar e trocar de modo | 🟢 |
| RF-08 | Usar o `modal()` próprio, não `confirm()` nativo, nas confirmações das combinações | Should | A janela do pywebview não trava ao confirmar | 🟡 |
| RF-09 | Abrir modelo antigo sem alterar o resultado | Must | Modelo salvo antes da mudança calcula as mesmas combinações e os mesmos esforços | 🟢 |

## 6. Requisitos Não Funcionais

| Tipo | Requisito | Evidência ou justificativa | Confidência |
|------|-----------|----------------------------|-------------|
| Compatibilidade | Formato JSON (`gerar_combinacoes`, `combinacoes`, `combinacoes_desativadas`) continua lido; qualquer campo novo é opcional | RF-IW-02 e `arquivo.de_dict` (ordem RN-MOD-07) | 🟢 |
| Segurança de cálculo | Nenhuma mudança altera os coeficientes γ e ψ ou as combinações geradas | `_reversa_sdd/acoes/requirements.md` | 🟢 |
| Usabilidade | Cada controle diz o que faz sem exigir leitura do manual | Pedido do usuário ("está confuso") | 🟡 |
| Desempenho | Lista com centenas de combinações continua fluida (produto cartesiano dos grupos) | `_reversa_sdd/acoes/requirements.md#Requisitos Não Funcionais` | 🟡 |

## 7. Critérios de Aceitação

```gherkin
Cenário: Automáticas e minhas na mesma lista
  Dado um modelo com PP, SC e V classificados e geração automática ligada
  Quando o usuário cria a combinação MINHA01
  Então a lista mostra as automáticas e MINHA01, cada uma com sua origem
  E o cálculo usa todas as ativas

Cenário: Desativar uma automática
  Dado a lista de combinações
  Quando o usuário desmarca uma automática
  Então ela entra em combinacoes_desativadas pela chave
  E o resumo mostra uma combinação a menos

Cenário: Modelo antigo
  Dado um modelo gravado com gerar_combinacoes "ELS" e duas ELU do usuário
  Quando o modelo é aberto e calculado
  Então as combinações e os esforços são os mesmos de antes da mudança

Cenário: Nenhuma ELU ativa (negativo)
  Dado a lista de combinações
  Quando o usuário desmarca todas as ELU
  Então a tela avisa que não há ELU e o cálculo não roda sem elas

Cenário: Troca de modo com combinações do usuário (negativo)
  Dado um modelo com 3 combinações do usuário
  Quando o usuário escolhe uma opção que as descartaria
  Então a tela pede confirmação dizendo que 3 serão apagadas
  E, se recusar, nada muda
```

## 8. Prioridade MoSCoW

| Item | MoSCoW | Justificativa |
|------|--------|---------------|
| RF-01, RF-02, RF-03, RF-05, RF-06, RF-09 | Must | Resolvem a confusão apontada e protegem o cálculo |
| RF-04, RF-07, RF-08 | Should | Conforto e consistência com correções já decididas (RF-IW-C3) |
| Mudar `acoes.gerar` (permanente parcialmente favorável, subconjuntos) | Won't | Fora do pedido; limitação RN-ACO-07 permanece |

## 9. Esclarecimentos

- 2026-12-02, resposta direta do usuário: as sugestões da janela são as combinações automáticas da NBR 8681. Aplicado em RF-12.
- 2026-12-02, decisão do usuário (aceitou a recomendação): os 3 valores de `gerar_combinacoes` (`true`, `"ELS"`, `false`) continuam no arquivo; só a tela muda. Aplicado em RNF de compatibilidade e RF-05.
- 2026-12-02, decisão do usuário: manter "só ELS automática". Textos na tela: "ELU e ELS automáticas", "Só ELS automática (ELU é minha)", "Nenhuma automática".

## 10. Lacunas


## 11. Histórico de alterações

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-12-02 | Versão inicial gerada por `/reversa-requirements` | reversa |
| 2026-12-02 | Decididas as duas dúvidas restantes (formato mantido; "só ELS" mantida). Nenhum `[DÚVIDA]` pendente | reversa |
| 2026-12-02 | Usuário definiu: sugestões = automáticas da NBR 8681 (RF-12 fechado, dúvida removida) | reversa |
| 2026-12-02 | Usuário esclareceu a confusão: colunas horizontais por caso; pede segunda janela com sugestões. Acrescentados RF-10 a RF-12; dúvida 1 substituída pela dúvida sobre as sugestões | reversa |
