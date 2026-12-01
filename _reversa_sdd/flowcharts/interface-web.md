# Fluxograma — `interface-web`

## Inicialização da página 🟢

```mermaid
flowchart TD
    A[index.html carrega 11 scripts em ordem] --> T["setInterval(consultarVivo, 1200)"]
    A --> L["ligar(): eventos, abas e painéis do localStorage"]
    L --> P["carregarPerfis + GET /api/acos (paralelo)"]
    P --> V{"GET /api/vivo?desde=-1 traz modelo?"}
    V -- sim --> V1["carregarModelo(modelo do servidor)"]
    V -- não --> V2["GET /api/modelo?arq=portico_galpao.json"]
    V -- erro --> V3[modelo vazio]
    V1 & V2 & V3 --> H{hash da URL?}
    H -- "arq, un, vista, cmds, calc, relatorio..." --> H1[automação]
    H -- não --> F[pronto]
    H1 --> F
```

## Modelo ao vivo: interface ⇄ Claude 🟢

```mermaid
flowchart TD
    E[edição na interface] --> AL["alterado()"]
    AL --> PV["publicarVivo: espera 400 ms"]
    PV --> PO["POST /api/vivo origem ui"]
    PO --> VV[VIVO_V = versão]
    C[a cada 1,2 s] --> G["GET /api/vivo?desde=VIVO_V"]
    G --> N{versão nova?}
    N -- não --> FIM[nada]
    N -- sim --> O{origem}
    O -- ui --> VV
    O -- claude --> D{modelo diferente?}
    D -- não --> K
    D -- sim --> S[salvarEstado]
    S --> CM["carregarModelo (VIVO_APLICANDO)"]
    CM --> X["CAD.aoCarregar zera pilhaDesf 🔴 Ctrl+Z perdido"]
    X --> K{calcular?}
    K -- sim --> CA["calcular()"]
    K -- não --> FIM
```

## Comando CAD 🟢

```mermaid
flowchart TD
    I[tecla ou linha de comando] --> E["enviar(txt)"]
    E --> A{comando ativo?}
    A -- não --> V{texto vazio?}
    V -- sim --> R[repete o último comando]
    V -- não --> IC["iniciarComando(1ª palavra)"]
    IC --> D{existe em COMANDOS?}
    D -- não --> ER["Comando desconhecido"]
    D -- sim --> FB["fábrica() → CAD.cmd; inicio()"]
    A -- sim --> T{entrada}
    T -- vazia --> EN["enter() ou finalizar()"]
    T -- texto --> TX{"texto() tratou?"}
    TX -- sim --> OK
    TX -- não --> PT{requer ponto?}
    PT -- sim --> LP["lerPonto: x,y,z · u,v · @d · d&lt;ang · distância"]
    LP --> PO["ponto(p) → salvarEstado → altera M → posAlteracao"]
    PT -- não --> ER2[Entrada inválida]
    PO --> OK{feito?}
    OK -- sim --> FN["finalizar (limpa seleção se limparSel)"]
```

## Snap do cursor (`calcularCursor`) 🟢

```mermaid
flowchart TD
    M[posição do mouse] --> O{OSNAP?}
    O -- sim --> N1{"nó visível ≤ 11 px?"}
    N1 -- sim --> R1[nó]
    N1 -- não --> N2{interseção de barras?}
    N2 -- sim --> R2[interseção]
    N2 -- não --> N3{"meio de barra ≤ 11 px?"}
    N3 -- sim --> R3[meio]
    N3 -- não --> N4{"sobre barra ≤ 7 px e não (ORTO com ponto anterior)?"}
    N4 -- sim --> R4[sobre barra]
    O -- não --> PL
    N4 -- não --> PL[ponto no plano de trabalho]
    PL --> PA{PASSO?}
    PA -- sim --> PG[arredonda à grade]
    PA -- não --> OR
    PG --> OR{ORTO e ponto anterior?}
    OR -- sim --> PO[trava no eixo dominante u ou v]
    OR -- não --> RL[livre]
```

## Cálculo 🟢

```mermaid
flowchart TD
    B["Calcular / F5 / vivo calcular"] --> P["POST /api/calcular {modelo}"]
    P --> OK{ok?}
    OK -- não --> E["RES = null; aba Resultados mostra erro + texto"]
    OK -- sim --> R["RES; combinações; relatório; status n OK / n falham / peso"]
    R --> M{modo = modelo?}
    M -- sim --> AP[modo aproveitamento]
    M -- não --> DG
    AP --> DG["POST /api/resultado {nome, n: 21} → DIAG"]
    DG --> FIM[desenha e abre aba Seleção ou Resultados]
```

## Prévias com atraso e número de sequência 🟢

```mermaid
flowchart LR
    A["alterado()"] --> P1["agendarPaineis 300 ms → /api/paineis"]
    A --> P2["agendarVentoG 400 ms → /api/cargas_vento"]
    A --> P3["publicarVivo 400 ms → /api/vivo"]
    P1 & P2 --> S{"seq da resposta = seq atual?"}
    S -- não --> D[descarta]
    S -- sim --> U[atualiza cache e redesenha]
```
