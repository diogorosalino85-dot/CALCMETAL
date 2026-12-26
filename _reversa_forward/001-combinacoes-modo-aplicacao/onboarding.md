# Onboarding — testar 001-combinacoes-modo-aplicacao

1. Inicie o servidor (porta 8766+; a 8765 é do cam-web) e abra um modelo com 3 ou mais casos classificados (ex.: PP, SC, vento).
2. Aba **Ações**: confira que sobraram o resumo "N ELU e N ELS no cálculo" e o botão **Combinações**; a tabela larga sumiu.
3. Clique em **Combinações**: a janela abre com o seletor de modo, a lista única (nome, tipo, expressão, origem) e o painel de sugestões.
4. Modo "ELU e ELS automáticas": desmarque uma automática; o resumo cai em 1. Aplique e calcule.
5. Clique em **+ combinação**: o cartão vertical aparece; use "+ caso" para PP 1,25 e SC 1,5. Não deve haver rolagem horizontal.
6. Em **Sugestões**, aceite uma: ela vira "minha" e, no modo `true`, a automática correspondente fica desativada (sem linha repetida no relatório).
7. Troque para "Só ELS automática (ELU é minha)": só ELS ficam automáticas; as ELU são as suas.
8. Desmarque/remova todas as ELU: aviso na janela e **Aplicar** bloqueado.
9. **Cancelar**: nada muda no modelo. **Aplicar** e Ctrl+Z: volta ao estado anterior.
10. Abra um modelo antigo (`gerar_combinacoes` `"ELS"` com duas ELU suas): os esforços devem ser iguais aos de antes.
