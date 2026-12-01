# Fluxograma — `vento`

## Seleção do modo (em `arquivo.de_dict`) e pressão 🟢

```mermaid
flowchart TD
    A[JSON vento] --> B{modo = paineis?}
    B -- não --> P[aplicar_portico]
    B -- sim --> Q[aplicar_paineis]
    P --> C[q = 0,613 Vk², Vk = V0 S1 S2 S3]
    Q --> C
    C --> D{h/b <= 6?}
    D -- não --> X[ErroVento]
    D -- sim --> E[Cpe: Tabela 6 paredes; Tabela 7 duas águas ou 8 uma água]
```

## Modo pórtico 🟢

```mermaid
flowchart LR
    A[barras parede/telhado + a, b, h, L influência] --> B[theta médio do telhado]
    B --> C[situações V90E, V90D, V0]
    C --> D[para cada Cpi]
    D --> E["w = (Cpe - Cpi) q L na normal para dentro"]
    E --> F[cargas distribuídas globais nas barras]
    F --> G[casos grupo vento]
```

## Modo painéis 🟢

```mermaid
flowchart TD
    A[painéis] --> B[papel: informado ou pela normal]
    B --> C[a, b, h, z automáticos]
    C --> D{todas as águas no mesmo sentido?}
    D -- sim --> D1[uma água: Tabela 8 por metade alta/baixa ou faixa b/2]
    D -- não --> D2[duas águas: EF / GH / EG ou FH]
    D1 --> E[4 direções x Cpi]
    D2 --> E
    E --> F[paredes: barlavento, sotavento, lateral]
    F --> G[paineis.distribuir -> barras receptoras]
    G --> H{cpe_medio?}
    H -- sim --> I["VLOC: classe A, faixas junto às arestas, envoltória das 4 direções"]
    I --> J[casos local: true + barras_locais]
    H -- não --> K[fim]
    J --> K
```
