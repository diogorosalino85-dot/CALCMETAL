# Fluxograma — `mcp`

## Mensagem JSON-RPC 🟢

```mermaid
flowchart TD
    A[linha do stdin] --> B{vazia ou JSON inválido?}
    B -- sim --> Z[ignora]
    B -- não --> C[tratar]
    C --> D{método}
    D -- initialize --> I["protocolVersion ecoado, tools, INSTRUCOES"]
    D -- ping --> P["{}"]
    D -- tools/list --> L[24 ferramentas]
    D -- tools/call --> T{ferramenta existe?}
    T -- não --> E1["KeyError: erro -32601"]
    T -- sim --> F[executa t_*]
    F -- exceção --> E2["isError true: Erro: msg (traceback em stderr)"]
    F --> OK["content: JSON indentado"]
    D -- outro --> N{tem id?}
    N -- não --> Z
    N -- sim --> E1
    I & P & L & OK & E2 & E1 --> R{tem id?}
    R -- não --> Z
    R -- sim --> W["escreve 1 linha no stdout original"]
```

## Ferramenta que altera o modelo 🟢

```mermaid
flowchart TD
    A[t_*] --> O[obter]
    O --> V{"GET /api/vivo traz modelo?"}
    V -- sim --> V1[adota modelo e arq da interface]
    V -- não --> M{ESTADO.modelo?}
    M -- não --> F{"_claude_atual.json existe?"}
    F -- sim --> F1[carrega]
    F -- não --> F2[_vazio]
    V1 & M & F1 & F2 --> C[deepcopy e altera]
    C --> P[publicar]
    P --> Q{validar?}
    Q -- sim --> Q1{de_dict ok?}
    Q1 -- não --> X["ValueError: nada muda"]
    Q1 -- sim --> S
    Q -- não --> S[ESTADO = modelo]
    S --> H["POST /api/vivo origem claude"]
    H --> G["grava exemplos/_claude_atual.json"]
    G --> UI["interface consulta a cada 1,2 s e recarrega (Ctrl+Z desfaz)"]
```

## `calcular` 🟢

```mermaid
flowchart TD
    A[obter] --> B["calcular.executar no processo MCP (stdout capturado)"]
    B --> C{erro?}
    C -- sim --> C1["ok false, últimos 3000 caracteres do relatório"]
    C -- não --> D["POST /api/vivo {modelo null, calcular true}"]
    D --> E[linhas por barra: taxas ELU/ELS, flecha]
    E --> F["ordena pela maior taxa (erro no topo)"]
    F --> G["piores max_barras + peso, B2max, avisos"]
```
