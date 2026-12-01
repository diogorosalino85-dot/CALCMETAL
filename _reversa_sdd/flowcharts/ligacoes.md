# Fluxograma — `ligacoes`

## `ligacoes.calcular(tipo, p)` 🟢

```mermaid
flowchart TD
    A[tipo, params] --> B{tipo}
    B -- parafusos --> P{norma}
    P -- 8800 --> P1["Ft,Rd 0,75; Fv,Rd 0,45/0,56; contato min(1,2 lf t fu; 2,4 d t fu)/1,35; interação quadrática"]
    P -- 14762 --> P2["Ft,Rd 0,75; Fv,Rd 0,4/0,5; esmagamento; rasgamento; quadrática ou linear"]
    B -- solda --> S{norma}
    S -- 8800 --> S1["0,6 Aw fw/1,35; metal-base 0,6 fy t L/1,10; perna mínima Tab. 10"]
    S -- 14762 --> S2["metal-base normal/paralelo; solda se t > 2,5 mm"]
    B -- placa_base --> C["sigma_c,Rd; tp,min; atrito"]
    B -- outro --> E[ValueError]
    P1 & P2 & S1 & S2 & C --> R[verificações + avisos + razao_max]
```

## `detalhamento.ligacoes_soldadas(m, env, ...)` 🟢

```mermaid
flowchart TD
    A[modelo + envoltória ELU] --> B["topologia: banzo contínuo = par colinear (3°) com mais diagonais"]
    B --> C[para cada nó com 2+ barras]
    C --> D{tipo do nó}
    D --> D1["banzo contínuo / emenda / sem banzo / apoio"]
    D --> D2{nó marcado como gusset?}
    D2 -- sim --> G1["plano do nó; barras do plano soldadas na chapa"]
    D1 & G1 --> E[para cada barra soldada]
    E --> F{"esforços e geometria?"}
    F -- não --> F1[status sem dados]
    F -- sim --> H{"análise por combinação?"}
    H -- sim --> H1["cordão: hypot(N/2 + M_plano/hb; V/2)"]
    H -- não --> H2["F = sqrt(N² + Vy² + Vz²) da envoltória"]
    H1 & H2 --> I["perna auto; menor l (passo 5 mm, mín max(4w; 40)) que atende"]
    I --> J["avisos: theta < 30°, momento fora do plano"]
    J --> K["folga entre vizinhas (CIDECT) < t1+t2: excentricidade e, M = e dN0 no banzo"]
    K --> L[acréscimo eta + M/MRd no banzo]
    L --> M["padronização S1, S2... por (perfil, banzo, perna)"]
    M --> N["l > disponível (h0/sen theta): nao cabe"]
    G1 --> O["chapa: casco das pontas soldadas, Whitmore"]
    N & O --> Q[resumo: solda m, kg, tipos, problemas]
```
