# Perguntas para validação: CalcMetal

> Revisor · 2026-11-30 · `answer_mode = chat`
> Índice das 62 questões das units. O texto completo (fato, risco, pergunta, sugestão) fica em `<unit>/questions.md`.

## Decisões da sessão de 2026-11-30

1. **Sugestões do Redator:** aceitas em bloco. A decisão vale como especificação do comportamento desejado. O código continua como está até a correção ser implementada pelo roteiro (`.reversa/roteiro.md`, seção 3).
2. **Questões de norma ou arquivo de teste:** seis ficam como lacuna 🔴 em `gaps.md`.
3. **MCP Q-02:** `null` deixa de apagar em `flambagem` e `atualizar_campos`; remoção só por `remover`.
4. **Interface Q-02 a Q-06 e MCP Q-03, Q-04, Q-06:** propostas do Revisor aceitas.

## Índice

| Unit | Questão | Status / decisão |
|---|---|---|
| `acoes` | Q-01 🔴 `gerar_combinacoes: true` apaga as combinações manuais | aceita a sugestão do Redator. |
| `acoes` | Q-02 🟡 Validação de `gama` e `psi` | aceita a sugestão do Redator. |
| `cargas` | Q-01 🟡 Receptora escolhida por id e descartada sem aviso | aceita a sugestão do Redator. |
| `cargas` | Q-02 🟡 Painel côncavo vira o casco convexo | aceita a sugestão do Redator. |
| `cargas` | Q-03 🟡 Distribuição em 2 direções sem conferência | aceita a sugestão do Redator. |
| `cargas` | Q-04 🟡 Colisão de nomes de caso das cargas móveis | aceita a sugestão do Redator. |
| `dimensionamento` | Q-01 🔴 Cache do FSM | aceita a sugestão do Redator. |
| `dimensionamento` | Q-02 🔴 Tração na NBR 8800 ignora `ligacao` e `An0_Ag` | aceita a sugestão do Redator. |
| `dimensionamento` | Q-03 🟡 `limite_flecha = 0` não desliga o ELS | aceita a sugestão do Redator. |
| `dimensionamento` | Q-04 🟡 L laminada e T na flexão | 🔴 lacuna mantida (ver gaps.md) |
| `exportador-revit` | Q-01 🔴 Perfil: parâmetro ausente quebra a exportação; nome não validado | aceita a sugestão do Redator. |
| `exportador-revit` | Q-02 🟡 Direção livre do apoio deslizante | aceita a sugestão do Redator. |
| `exportador-revit` | Q-03 🟡 Travamento: ponta da barra e quais peças contam | aceita a sugestão do Redator. |
| `exportador-revit` | Q-04 🟡 Par de cantoneiras com dimensões diferentes | aceita a sugestão do Redator. |
| `geradores` | Q-01 🟡 `galpao` não valida parâmetros | aceita a sugestão do Redator. |
| `geradores` | Q-02 🟡 Tipo de treliça desconhecido não gera erro | aceita a sugestão do Redator. |
| `geradores` | Q-03 🟡 Caso `V` da treliça vertical em banzo inclinado | aceita a sugestão do Redator. |
| `geradores` | Q-04 🟡 Esquemas MCP desatualizados | aceita a sugestão do Redator. |
| `geradores` | Q-05 🟡 Altura `h` do vento do galpão = pé-direito | aceita a sugestão do Redator. |
| `importacao` | Q-01 🔴 Códigos de direção 7 e 8 das cargas distribuídas | 🔴 lacuna mantida (ver gaps.md) |
| `importacao` | Q-02 🟡 Associação por posição (perfil ↔ barra, nó ↔ índice) | decidido em 2026-11-30: implementar o aviso quando `len(perfis) != len(barras)`. ✅ Implementado em 2026-11-30 (`ferramentas/importar_lsf.py`, testes em `tests/test_importar_lsf.py`). |
| `importacao` | Q-03 🟡 Combinações e cargas concentradas sem teste | 🔴 lacuna mantida (ver gaps.md) |
| `importacao` | Q-04 🟡 Aviso repetido de barra inclinada e de molas | decidido em 2026-11-30: agrupar em um aviso de barras inclinadas e um de molas, cada um com a lista. ✅ Implementado em 2026-11-30 (`ferramentas/importar_lsf.py`, testes em `tests/test_importar_lsf.py`). |
| `importacao` | Q-05 🟡 Alteração do importador exige reiniciar o servidor | registrado; sem ação sugerida. |
| `interface-web` | Q-01 🔴 Isopletas de V0 por estado: NBR 6123:1988 ou 2023? | 🔴 lacuna mantida (ver gaps.md) |
| `interface-web` | Q-02 🟡 Localizar: faixa truncada sem aviso | avisar quando a busca for truncada em 5000. |
| `interface-web` | Q-03 🟡 `confirm()` e `alert()` nativos no pywebview | trocar `confirm()`/`alert()` nativos por modal próprio. |
| `interface-web` | Q-04 🟡 Erros do modelo ao vivo engolidos | mostrar os erros do modelo ao vivo na barra de status. |
| `interface-web` | Q-05 🟡 `/api/relatorio_salvar` sem uso | manter a rota `/api/relatorio_salvar` e documentá-la. |
| `interface-web` | Q-06 🟡 Sem testes de JavaScript | sem testes de JavaScript por ora; limitação conhecida. |
| `ligacoes` | Q-01 🟡 `avisos` globais sempre vazio | aceita a sugestão do Redator. |
| `ligacoes` | Q-02 🟡 Nó `emenda + apoio` sem barras soldadas some da saída | aceita a sugestão do Redator. |
| `ligacoes` | Q-03 🟡 Aço do gusset fora da API | aceita a sugestão do Redator. |
| `ligacoes` | Q-04 🟡 Placa de base: conferir σc,Rd e atrito | 🔴 lacuna mantida (ver gaps.md) |
| `ligacoes` | Q-05 🟡 Nome de parafuso desconhecido aceito em silêncio | aceita a sugestão do Redator. |
| `ligacoes` | Q-06 🟡 Texto da fórmula de rasgamento com s = 0 (NBR 14762) | aceita a sugestão do Redator. |
| `mcp` | Q-01 🔴 `calcular` põe barra com taxa 0 no topo das piores | aceita a sugestão do Redator. |
| `mcp` | Q-02 🟡 `null` ainda apaga em `flambagem` e em `atualizar_campos` | passar `flambagem` e `atualizar_campos` para `remover`; `null` deixa de apagar (consistente com a correção 23). |
| `mcp` | Q-03 🟡 Avisos de `mm.validar()` descartados | devolver os avisos de `mm.validar()` no resultado, sem bloquear. |
| `mcp` | Q-04 🟡 Mudança em `servidor.py` exige reiniciar o MCP | documentar como limitação conhecida (reiniciar o MCP após mudar `servidor.py`). |
| `mcp` | Q-05 🟡 Arquivo local não é gravado quando há conflito | só registro; nenhuma decisão necessária. |
| `mcp` | Q-06 🟡 Lacunas de teste | incluir os testes junto com a correção da Q-01. |
| `otimizacao` | Q-01 🟡 Grupo listado em `sem_solucao` mesmo passando no fim | aceita a sugestão do Redator. |
| `otimizacao` | Q-02 🟡 Cache de seções sem invalidação | aceita a sugestão do Redator. |
| `otimizacao` | Q-03 🟡 `lim_flecha` ausente no servidor desliga o ELS | aceita a sugestão do Redator. |
| `otimizacao` | Q-04 🟡 Calculadora sem testes automatizados | aceita a sugestão do Redator. |
| `saidas` | Q-01 🟡 Zero vira o valor padrão nas fachadas do servidor | aceita a sugestão do Redator. |
| `saidas` | Q-02 🟡 Solda e taxas vêm do último cálculo, que pode ser de outro modelo | aceita a sugestão do Redator. |
| `saidas` | Q-03 🟡 Dois pesos totais e mensagem do CLI incompleta | aceita a sugestão do Redator. |
| `saidas` | Q-04 🟡 DXF: `$INSUNITS` no R12 e ângulo do texto em 3D | aceita a sugestão do Redator. |
| `saidas` | Q-05 🟡 `executar` e `dxf` sem testes próprios | aceita a sugestão do Redator. |
| `secoes` | Q-01 🔴 Gravação de `perfis_usuario.json` | aceita a sugestão do Redator. |
| `servidor-http` | Q-01 🟡 Recarga do motor apaga o resultado em uso pela tela | aceita a sugestão do Redator. |
| `servidor-http` | Q-02 🟡 `/api/relatorio_salvar` sem cálculo | aceita a sugestão do Redator. |
| `servidor-http` | Q-03 🟡 `/api/gerar` com tipo desconhecido | aceita a sugestão do Redator. |
| `servidor-http` | Q-04 🟡 Recarga concorrente com cálculos em andamento | aceita a sugestão do Redator. |
| `servidor-http` | Q-05 🟡 `ESTADO` único para todos os clientes | aceita a sugestão do Redator. |
| `servidor-http` | Q-06 🟡 Docstring da janela e falta de testes funcionais | aceita a sugestão do Redator. |
| `vento` | Q-01 🟡 Modo pórtico: z para S2 não desconta a cota da base | aceita a sugestão do Redator. |
| `vento` | Q-02 🟡 Tabela 8 aplicada sem conferir h/b < 2 | aceita a sugestão do Redator. |
| `vento` | Q-03 🔴 Larguras das faixas VLOC (RN-VEN-08) | 🔴 lacuna mantida (ver gaps.md) |
| `vento` | Q-04 🟡 Entradas inválidas sem mensagem e `cpi` repetido | aceita a sugestão do Redator. |
