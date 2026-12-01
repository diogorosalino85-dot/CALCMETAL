# Fluxograma — `acoes`

## `gerar(casos)` 🟢

```mermaid
flowchart TD
    A[casos classificados] --> B[permanentes G / variáveis Q por grupo]
    B --> C{há variáveis?}
    C -- não --> C1[ELU: soma gama_g G] --> C2[ELS_rara: soma G]
    C -- sim --> D[para cada Q1]
    D --> E["secundárias: nenhuma ou 1 de cada outro grupo"]
    E --> F["ELU: gama_g G + gama_q1 Q1 + gama_qj psi0j Qj"]
    D --> G{Q1 é vento?}
    G -- sim --> G1["ELU extra: gama_f G + 1,4 Q1"]
    E --> H["ELS_rara: G + Q1 + psi1j Qj"]
    E --> I["ELS_freq: G + psi1 Q1 + psi2j Qj"]
    B --> J["ELS_qp: G + psi2 de 1 caso de cada grupo"]
    F --> K[remove repetidas e fatores nulos]
    G1 --> K
    H --> K
    I --> K
    J --> K
    C2 --> K
    K --> L[nomes ELU01, ELS_rara01...]
```
