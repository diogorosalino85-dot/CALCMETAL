# Fluxograma — `geradores`

## `galpao(p)` 🟢

```mermaid
flowchart TD
    A[params] --> B["lê vão, pé-direito, cumeeira, espaçamento, divisões (sem validação)"]
    B --> C["nós 1 e 2 na base (apoio = base)"]
    C --> D["2·nd+1 pontos da viga: z = h + hc·(1 − |x − v/2|/(v/2))"]
    D --> E["barras 1-2 pilares (Lz=Lt=Lb=trav_pilar)"]
    E --> F["barras da viga, água esq. e dir. (Lz=Lt=Lb=trav_viga)"]
    F --> G["TELHA e SC: q = −valor·espaçamento em Z global nas vigas"]
    G --> H["ações PP, TELHA, SC; gerar_combinacoes"]
    H --> I{vento?}
    I -- sim --> J["bloco vento: a=máx, b=mín, h=pé-direito, barras por face"]
    I -- não --> K[dict do modelo]
    J --> K
```

## `trelica(p)` 🟢

```mermaid
flowchart TD
    A[params] --> B["tipo, forma (uma/duas águas/paralelos), vão, alturas, painéis"]
    B --> C{válido?}
    C -- não --> E[ValueError]
    C -- sim --> D["painéis ímpar → +1; dx = vão/n"]
    D --> F["banzo inferior: nós 1..n+1; apoios fixo / móvel em X"]
    F --> G["banzo superior: z = h + (h2−h)·t; z≈0 reaproveita nó inferior"]
    G --> H["banzos: viga contínua, Lz=Lt=Lb=L do painel (+a lig_banzos)"]
    H --> I{tipo}
    I -- Pratt/Howe --> J[montantes em todos os nós com altura]
    I -- Warren --> J2[montantes só nas pontas]
    J & J2 --> K["diagonais: Pratt desce p/ centro, Howe espelho, Warren alterna; pula painel triangular"]
    K --> L["montantes e diagonais rotulados (+a lig_alma)"]
    L --> M["CP e SC no banzo sup.; V para cima se sucção ≠ 0"]
    M --> N[dict do modelo]
```
