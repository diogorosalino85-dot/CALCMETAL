# Fluxograma — `otimizacao`

## `otimizar(m, lista, limite, por_barra, barras)` 🟢

```mermaid
flowchart TD
    A[modelo] --> B["grupos: por perfil original ou por barra"]
    B --> C["candidatos da mesma família, do mais leve ao mais pesado (+ atual)"]
    C --> D["análise e dimensionamento originais: rz0"]
    D --> E[rodada it]
    E --> F{it > 1?}
    F -- sim --> F1[refaz análise e dimensionamento]
    F1 --> G
    F -- não --> G[para cada grupo]
    G --> H{"it > 1 e taxa <= limite?"}
    H -- sim --> G
    H -- não --> I["candidatos: peso > atual (it > 1), passa no pré-filtro N+M"]
    I --> J{"verificar_barra(sec) <= limite?"}
    J -- sim --> K[escolhe o primeiro que passa]
    J -- nenhum --> L["sem_solucao; mais pesado da família"]
    K & L --> M{mudou?}
    M -- "sim e it < 5" --> E
    M -- não --> N[análise final]
    N --> O{"original passava e resultado não é melhor?"}
    O -- sim --> P[restaura perfis originais]
    O -- não --> Q[resumo: trocas, sem_solucao, pesos]
    P --> Q
```

## `capacidade(sec, mat, L, ...)` 🟢

```mermaid
flowchart TD
    A[perfil, aço, L, vínculo, tipo] --> B["Ly, Lz, Lt: K x L ou maior trecho entre travamentos"]
    B --> C["resistências R; por trecho: Lb x K_altura, Cb do diagrama"]
    C --> D["FEM 1D: M, V, w para q = 1 e P = 1"]
    D --> E["bisseção de lambda: dobra hi até razão >= 1, 48 iterações"]
    E --> F["esforços: N, qd = 1,25 pp + gama q, B1 = 1/(1 - N/Ne)"]
    F --> G["razão = max verificar_ponto em todos os x"]
    G --> E
    E --> H[lambda ELU]
    H --> I{lim_flecha e carga transversal?}
    I -- sim --> J["lambda ELS = (lim - w_fixo)/w_unit, w em 2 planos"]
    I -- não --> K
    J --> K["max = min(ELU, ELS); governa"]
    K --> L[memória + curva carga x vão]
```
