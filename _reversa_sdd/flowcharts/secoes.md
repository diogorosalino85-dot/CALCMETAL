# Fluxograma — `secoes`

## `por_nome(nome)` 🟢

```mermaid
flowchart TD
    A[nome do perfil] --> B{perfis_usuario.json?}
    B -- sim --> B1[construir família + dims, fonte: perfil do usuario]
    B -- não --> C{catalogo.json pela chave normalizada?}
    C -- não --> C1{formato mCalcLSF 'W 150 24' -> 'W 150 X 24'?}
    C1 -- sim --> C2
    C -- sim --> C2[construtor por tipo + props de catálogo prevalecem]
    C1 -- não --> D{regex 2L / 2LF / 2U / 2RED?}
    D -- sim --> D1[extrai e = afastamento livre, números]
    D1 --> D2{nº de números válido?}
    D2 -- sim --> D3[construtor composto]
    D2 -- não --> X1[ValueError: não reconhecido]
    D -- não --> E[tipo + números]
    E --> F{tipo e quantidade conhecidos?}
    F -- sim --> G[construtor da família]
    F -- não --> X2[ValueError: tipo X com N dimensoes]
```

## Motor de parede fina 🟢

```mermaid
flowchart LR
    A[dimensões mm] --> B[poligonal da linha média]
    B --> C[arredondar cantos raio ri + t/2, 8 segmentos]
    C --> D[Cadeia: pontos + espessura]
    D --> E[A, centroide, Iyy, Izz, Iyz por integral exata]
    E --> F{cadeia fechada?}
    F -- sim --> F1[J de Bredt]
    F -- não --> F2[J = soma L t3/3]
    F1 --> G
    F2 --> G{uma única cadeia aberta?}
    G -- sim --> G1[coordenada setorial: centro de cisalhamento e Cw]
    G -- não --> G2[CC no centroide, Cw definido pelo construtor]
    G1 --> H[_finalizar: eixos principais, W, r, r0]
    G2 --> H
```
