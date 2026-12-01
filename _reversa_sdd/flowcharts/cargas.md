# Fluxograma — `cargas`

## `paineis.distribuir(m, painel, camadas)` 🟢

```mermaid
flowchart TD
    A[painel JSON] --> B["geometria: plano SVD, desvio <= max(2 cm; 0,5% L)"]
    B -- fora do plano / alinhados --> E1[ValueError]
    B --> C[casco convexo 2D + área]
    C --> D["receptoras: barras no plano com meio dentro"]
    D --> D1{receptoras?}
    D1 -- barras --> D2[filtra por id]
    D1 -- camada --> D3[filtra por camada]
    D1 -- 2 direções --> D4[todas]
    D1 -- automático --> D5["direção predominante (maior comprimento, ±10°)"]
    D2 & D3 & D4 & D5 --> F{nenhuma?}
    F -- sim --> E2[ValueError]
    F -- não --> G{distribuição 2?}
    G -- sim --> H["grade 80x80: ponto vai para a barra mais próxima"]
    H --> H1["8 trechos por barra: trapézio com mesma F e centro"]
    G -- não --> I["21 pontos por barra: faixa = metade até a vizinha ou até a borda"]
    I --> I1{área distribuída difere > 2%?}
    I1 -- sim --> I2[aviso]
    I1 --> J["por carga: vetor Z / -n / dentro; fator nz se projetada"]
    I2 --> J
    J --> K["q(s) = valor x fator x largura (ou integral de funcao)"]
    K --> L["trapézio: qf = 6(Mo - F L/3)/L², qi = 2F/L - qf"]
    L --> M[cargas globais qi, qf + info + avisos]
    H1 --> M
```

## `moveis.aplicar(m, d)` 🟢

```mermaid
flowchart TD
    A[cargas_moveis] --> B["caminho: orienta barras pelo nó compartilhado"]
    B -- descontínuo --> E1[ValueError]
    B --> C["S = soma L; simetria do trem"]
    C --> D{"dois_sentidos ou (null e assimétrico)?"}
    D -- sim --> D1[sentidos ida e volta]
    D -- não --> D2[só ida]
    D1 & D2 --> P["posições -dmax..S, passo max(0,25; S/20), máx 80"]
    P --> Q[para cada sentido e posição]
    Q --> R["roda: s = s0+d ou S-(s0+d); fora de 0..S ignora"]
    R --> S["acha barra pela abscissa; a = t ou L-t"]
    S --> T["carga_pontual no caso nome@s0"]
    T --> U{alguma roda?}
    U -- sim --> V["caso registrado; ação com grupo = nome"]
    V --> W[info_moveis]
```
