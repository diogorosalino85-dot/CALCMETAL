# Fluxograma — `modelo-e-arquivo`

## `arquivo.de_dict(d)` 🟢

```mermaid
flowchart TD
    A[JSON do modelo] --> B[peso_proprio, materiais]
    B --> C{secao = auto/null?}
    C -- sim --> C1[secoes.por_nome]
    C -- não --> C2[A, Iy, Iz, J explícitos]
    C1 --> D[nos: apoio, molas, travado]
    C2 --> D
    D --> E[barras]
    E --> E1{seção declarada?}
    E1 -- não --> E2[por_nome + aviso se nome suspeito]
    E1 -- sim --> E3[material: barra ou material_padrao ou tabela ACOS]
    E2 --> E3
    E3 --> E4[flambagem = flambagem_padrao + flambagem da barra]
    E4 --> F[cargas nodais, distribuídas, pontuais]
    F --> G{cargas_moveis?}
    G -- sim --> G1[moveis.aplicar]
    G -- não --> H
    G1 --> H[paineis.aplicar]
    H --> I[acoes + acoes_moveis, opcoes_analise]
    I --> J{vento?}
    J -- modo paineis --> J1[vento.aplicar_paineis]
    J -- pórtico --> J2[vento.aplicar_portico]
    J -- não --> K
    J1 --> K[combinações do usuário: descarta casos sem carga]
    J2 --> K
    K --> L{gerar_combinacoes?}
    L -- true --> L1[substitui todas]
    L -- ELS --> L2[gera só ELS]
    L -- false --> M
    L1 --> L3[remove desativadas pela expressão]
    L2 --> L3
    L3 --> L4{sobrou ELU?}
    L4 -- não --> X[ValueError]
    L4 -- sim --> M[Modelo]
```

## `Modelo.validar()` 🟢

```mermaid
flowchart LR
    A[para cada barra] --> B[nós existem? ni != nf? seção e material existem?]
    B --> C[torção ou axial liberados nas 2 pontas?]
    C --> D[para cada carga: nó/barra existe?]
    D --> E[combinações citam só casos com carga?]
    E --> F{algum apoio ou mola?}
    F -- não --> G[erro: Modelo sem apoios]
    F -- sim --> H[lista de erros]
```
