# Fluxograma — `dimensionamento`

## `verificar_barra` 🟢

```mermaid
flowchart TD
    A[barra + Analise + ELU + ELS] --> B{combinações com vento local?}
    B -- "sim e barra não receptora" --> B1[remove essas combinações]
    B -- não --> C
    B1 --> C[comprimentos: K, explícitos, nós travados]
    C --> D{tipo do perfil}
    D -- formado a frio --> D1[NBR 14762: FSM + MRD]
    D -- laminado/soldado/maciço --> D2[NBR 8800: fator Q, FLT/FLM/FLA]
    D1 --> E{aplicação superior?}
    D2 --> E
    E -- sim --> E1[Lb, Lt x 1,2 e Cb = 1]
    E -- não --> F
    E1 --> F[resistências]
    F --> F1{erro?}
    F1 -- sim --> X[r.erro, sem verificação]
    F1 -- não --> G[para cada ELU e cada ponto: Cb, verificações da norma]
    G --> H[esbeltez: KL/r <= 200 reprova, L/r <= 300 informa]
    H --> I[função ELS: informada ou automática]
    I --> J{função}
    J -- pilar --> J1[deslocamento horizontal entre pontas]
    J -- pilar_andar --> J2[h/500 entre pisos + H/400 da prumada]
    J -- balanco --> J3[flecha da ponta, limite sobre 2L]
    J -- viga etc. --> J4[flecha relativa à corda]
    J -- diagonal --> J5[sem ELS]
    J1 --> K[resultado: pior taxa, por verificação, ELS]
    J2 --> K
    J3 --> K
    J4 --> K
    J5 --> K
```

## Compressão NBR 14762 (MRD) 🟢

```mermaid
flowchart LR
    A[Ne flexo-torção] --> B["chi(lambda0) -> NcRe"]
    C[FSM: sigma local e distorcional] --> D[NcRl = MRD local sobre NcRe]
    C --> E[NcRdist]
    B --> F[mínimo / 1,20]
    D --> F
    E --> F
    F --> G{2LF / espaçado?}
    G -- sim --> H[no mínimo 2 x uma cantoneira; sem 'a' = 2 isoladas]
    G -- não --> I[NcRd]
    H --> I
```

## FSM 🟢

```mermaid
flowchart LR
    A[geometria parede fina, 1ª cadeia] --> B[simplifica arcos, subdivide faixas]
    B --> C[40 comprimentos de meia-onda]
    C --> D["autovalor (Kg - mu K)"]
    D --> E[curva de assinatura]
    E --> F[1º mínimo = local, 2º = distorcional]
    F --> G[cache memória + fsm_cache.json]
```
