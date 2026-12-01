# Fluxograma — `saidas`

## `calcular.executar(m, nome, base, detalhado)` 🟢

```mermaid
flowchart TD
    A[Modelo] --> B{Analise monta?}
    B -- erro --> E1[erro]
    B -- sim --> C[perfis, painéis, barras, resumo de materiais]
    C --> D[lista de material + cargas móveis]
    D --> F[vento, casos, combinações]
    F --> G["ELU = combinações ELU ou casos; ELS = combinações ELS ou ELU"]
    G --> H{2ª ordem?}
    H -- sim --> H1[preparar_segunda_ordem: B2, nocionais, 80%]
    H1 -- erro --> E2[erro + texto parcial]
    H1 --> I
    H -- não --> I[envoltória ELU + reações]
    I --> J[deslocamentos ELS]
    J --> K[dimensionar: ELU/ELS por barra + resistências]
    K --> L{base?}
    L -- sim --> L1[grava txt e CSVs]
    L --> M[retorna texto, an, ev, es, dim]
    L1 --> M
```

## `lista_material.lista(m, ...)` 🟢

```mermaid
flowchart TD
    A[Modelo] --> B["peças físicas: une banzo contínuo (mesmo perfil e aço)"]
    B --> C{encaixe}
    C -- eixo --> D[L entre nós]
    C -- topo --> D1["L - r - folga por ponta soldada"]
    C -- sobreposta --> D2["L + r por ponta soldada"]
    D & D1 & D2 --> E["marcas: papel, perfil, aço, L arredondado, ângulos ordenados"]
    E --> F[por perfil e aço]
    F --> G{"L > barra comercial?"}
    G -- sim --> G1["barras inteiras + resto"]
    G -- não --> H[peça no plano]
    G1 --> H
    H --> I["first-fit e best-fit decrescentes: menos barras, maior sobra"]
    I --> J["limite inferior: ótimo se igual"]
    J --> K[compra, aproveitamento, sobras, padrões]
    K --> L["conjuntos T1.. por plano conexo; chapas G1..; solda"]
    L --> M[totais]
```
