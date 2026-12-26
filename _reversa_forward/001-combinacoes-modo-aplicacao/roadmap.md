# Roadmap: Combinações — janela própria, edição vertical e sugestões

> Identificador: `001-combinacoes-modo-aplicacao`
> Data: `2026-12-02`
> Requirements: `_reversa_forward/001-combinacoes-modo-aplicacao/requirements.md`
> Confidência: 🟢 CONFIRMADO, 🟡 INFERIDO, 🔴 LACUNA

## 1. Resumo da abordagem

Mudança só de front-end (`web/app.js`, `web/app.css`, `web/index.html` se preciso). A aba Ações perde a tabela larga de combinações e ganha um resumo ("N ELU e N ELS no cálculo") e o botão **Combinações**. O botão abre a janela `#modal` (classe `larga`, mesmo mecanismo da janela JSON, `abrirJson`) com uma **cópia de trabalho** de `gerar_combinacoes`, `combinacoes` e `combinacoes_desativadas`. O usuário edita nessa cópia; **Aplicar** grava no modelo com `salvarEstado()` (Ctrl+Z) e **Cancelar** descarta. Dentro da janela: seletor dos três modos com frases claras, lista única (automáticas + minhas, coluna de origem), editor vertical por combinação (linhas "caso + fator") e painel de sugestões. Backend (`acoes.gerar`, `arquivo.de_dict`, `/api/combinacoes`) e formato JSON ficam intactos. 🟢

## 2. Princípios aplicados

`.reversa/principles.md` não existe neste projeto; nenhum princípio a verificar. 🟢

## 3. Decisões técnicas

| ID | Decisão | Justificativa | Alternativas descartadas | Confidência |
|----|---------|----------------|--------------------------|-------------|
| D-01 | Janela = `#modal` com classe `larga`, criada por nova função `abrirCombinacoes()` no padrão de `abrirJson` | Reaproveita o mecanismo existente; `confirmar()` usa `#dialogo`, separado, então pode abrir sobre a janela (RF-08) | Painel lateral fixo; janela do navegador (`window.open`) — quebra no pywebview | 🟢 |
| D-02 | Edição numa cópia de trabalho, gravada só em **Aplicar** | Evita estado meio editado no modelo; um único `salvarEstado()` por sessão da janela (RF-07); igual à janela JSON | Gravar a cada tecla (como hoje) | 🟢 |
| D-03 | Mantém os 3 valores de `gerar_combinacoes` no arquivo (decisão do usuário) | RNF de compatibilidade, RF-09, MCP e JSON manual continuam válidos | Novo formato `automaticas` + lista | 🟢 |
| D-04 | Rótulos: "ELU e ELS automáticas" (`true`), "Só ELS automática (ELU é minha)" (`"ELS"`), "Nenhuma automática" (`false`) (decisão do usuário) | Texto diz o que cada modo faz (RF-05) | Rótulos atuais ("Sim — ELU e ELS…") | 🟢 |
| D-05 | Editor vertical: cada combinação é um cartão com linhas "caso (lista dos casos do modelo) + fator" e botão "+ caso"; remover linha apaga o fator | Sem coluna por caso, sem rolagem horizontal (RF-11). Fator vazio ou 0 continua removendo o caso (regra existente) | Manter tabela e fixar colunas; matriz transposta | 🟢 |
| D-06 | Sugestões = `COMBOS.auto` (resposta de `/api/combinacoes`, que já devolve todas as automáticas com `chave`) cuja `chave` ainda não existe entre as "minhas" (comparação por `chave(f)` calculada no cliente com a mesma regra de `acoes.chave`). Sem endpoint novo | Escopo decidido: só as automáticas da NBR 8681 (RF-12). Backend já entrega os dados | Endpoint `/api/sugestoes`; sugerir combinações fora do gerador (descartado pelo usuário) | 🟢 |
| D-07 | **Aceitar sugestão** copia a automática para as "minhas" (nome `MINHA0n` ou o nome da automática, ver D-08). Se o modo é `true` (automáticas ainda calculadas), a chave da automática entra em `combinacoes_desativadas` para a combinação não ser calculada duas vezes | Evita duplicar a mesma combinação no cálculo e na envoltória. Regra de `de_dict`: manual com mesmo nome prevalece, mas nome diferente com mesma expressão duplicaria | Deixar duplicar | 🟡 |
| D-08 | Nome da cópia = nome da automática (ex.: `ELU03`), se livre; senão `MINHA0n`. O nome da automática pode mudar quando um caso entra ou sai (RN-ACO-08), então a cópia ganha nome fixo na gravação | Usuário reconhece a combinação; manual de mesmo nome prevalece sobre a automática (RN-19), o que não causa duplicata | Sempre `MINHA0n` | 🟡 |
| D-09 | Resumo "N ELU e N ELS no cálculo" calculado no cliente: automáticas ativas do modo (`true`: todas; `"ELS"`: só ELS; `false`: nenhuma) menos desativadas, mais as minhas, por tipo. Aviso e botão Aplicar bloqueado se ELU = 0 | RF-06; a regra de erro de `de_dict` ("Todas as combinações ELU foram desativadas") continua como rede de segurança | Só confiar no erro do servidor | 🟢 |
| D-10 | Trocar de modo na janela que descartaria combinações do usuário (ex.: nada descarta hoje — `true` mantém as manuais) não precisa de confirmação; a confirmação fica para "Apagar as minhas" e "Substituir" | Na prática o código atual nunca apaga manuais ao trocar de modo (`ac-gerar` só muda o valor); RN-02 do requirements é atendida mostrando ao usuário a contagem das suas combinações ao trocar | Confirmação em toda troca | 🟡 |
| D-11 | Atalhos: Esc/Cancelar descarta, Ctrl+Enter aplica (como a janela JSON) | Consistência | — | 🟡 |

## 4. Premissas

n/a — nenhum `[DÚVIDA]` pendente. As decisões das três dúvidas estão em `requirements.md` seção 9. 🟢

## 5. Delta arquitetural

| Componente | Arquivo de origem no legado | Tipo de mudança | Resumo |
|------------|------------------------------|-----------------|--------|
| `renderAcoes` (bloco "Combinações") | `_reversa_sdd/interface-web/design.md`, `web/app.js:691-697` | regra-alterada | Troca o seletor e o `#ac-combos` por resumo + botão "Combinações" |
| `renderCombos` | `web/app.js:164-268` | componente-extinto / substituído | Lógica migra para `abrirCombinacoes()`; funções puras de cálculo (chave, resumo, sugestões) viram helpers testáveis |
| `abrirCombinacoes` | — (novo) | componente-novo | Janela larga com modo, lista única, editor vertical e sugestões |
| `modal()` | `web/app.js:1672` | nenhum | Reaproveitado; ajustar CSS da classe `larga` se faltar altura |
| `app.css` | `web/app.css:209-216` | regra-alterada | Estilos de cartão vertical, selo de origem e painel de sugestões; remove regras de `.tab-combos input[data-caso]` |
| `acoes.py`, `arquivo.py`, `modelo.py`, `servidor.py` | `_reversa_sdd/acoes/` | nenhum | Sem mudança |

## 6. Delta no modelo de dados

Nenhuma mudança de formato. `gerar_combinacoes`, `combinacoes`, `combinacoes_desativadas` mantêm tipos e semântica. Detalhe em `data-delta.md`.

## 7. Delta de contratos externos

Nenhum. `POST /api/combinacoes` e o JSON do modelo não mudam; sem diretório `interfaces/`.

## 8. Plano de migração

n/a. Modelos antigos abrem sem conversão (RF-09).

## 9. Riscos e mitigações

| Risco | Impacto | Probabilidade | Mitigação |
|-------|---------|---------------|-----------|
| Combinação duplicada ao aceitar sugestão com modo `true` (mesma expressão como automática e como minha) | médio (envoltória e relatório com linha repetida) | médio | D-07: desativar a chave da automática ao aceitar; teste de duplicidade |
| Chave calculada no cliente diverge de `acoes.chave` (arredondamento, ordem) | alto (desativação por chave falha) | baixo | Reusar a chave que vem do servidor (`COMBOS.auto[].chave`) para as automáticas; para as minhas, replicar a regra de `acoes.py:73-75` e testar com os mesmos exemplos |
| Cópia de trabalho perdida ao fechar a janela por engano | baixo | médio | Confirmar ao Cancelar se houver alteração |
| `confirmar()` aberta sobre `#modal` perde o foco/ordem de z-index | baixo | baixo | `#dialogo` está acima (`z-index`); testar no navegador e no pywebview |
| Regressão em atalhos e Ctrl+Z da aba Ações | médio | baixo | RF-07 com um `salvarEstado()` na gravação; teste manual do desfazer |
| Modelo sem casos classificados: `/api/combinacoes` falha | médio | médio | Janela mostra o erro e a dica "Classifique os casos" como hoje (`web/app.js:175`), com o modo e as minhas ainda editáveis |

## 10. Critério de pronto

- [ ] Todas as ações do `actions.md` marcadas `[X]`
- [ ] `cross-check.md` (se executado) sem CRITICAL nem HIGH
- [ ] `regression-watch.md` gerado
- [ ] Modelo antigo (3 modos) abre e calcula com os mesmos esforços
- [ ] Testes existentes (`tests/test_acoes_vento.py`, `tests/test_correcoes_revisor.py`) passam sem alteração
- [ ] Re-extração reversa executada e sem regressão vermelha (recomendado, não obrigatório)

## 11. Histórico de alterações

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-12-02 | Versão inicial gerada por `/reversa-plan` | reversa |
