# Fluxograma — `analise`

## Montagem e resolução linear 🟢

```mermaid
flowchart TD
    A[Modelo] --> B{validar ok?}
    B -- não --> X1[ErroAnalise: Modelo invalido]
    B -- sim --> C[por barra: R, L, k local, liberações]
    C --> C1{My e Mz liberados nas 2 pontas?}
    C1 -- sim --> C2[libera torção no fim: treliça]
    C1 -- não --> C3[condensa rótulas]
    C2 --> C3
    C3 --> D[K global esparsa + molas]
    D --> E{plano XZ automático?}
    E -- sim --> E1[trava uy, rx, rz + aviso]
    E -- não --> F
    E1 --> F[rotações sem rigidez: rigidez 1e-6 + aviso]
    F --> G{LU de Kff ok?}
    G -- sim --> H[pronto]
    G -- não --> G1{modo nulo com translação?}
    G1 -- sim --> X2[ErroAnalise: mecanismo]
    G1 -- não --> G2[estabiliza rotação + aviso] --> H
    H --> I[caso: P -> u -> reações, forças de extremidade]
    I --> J{tem tirantes?}
    J -- não --> K[combinação = soma fatorada dos casos]
    J -- sim --> L[conjunto ativo: desliga tirantes comprimidos, até 40 iterações]
```

## 2ª ordem com forças nocionais 🟢

```mermaid
flowchart TD
    A[combinações ELU] --> B[direções X / Y]
    B --> C["por combinação: H = 0,003 x carga gravitacional do nó"]
    C --> D[variantes NX+, NX-, NY+, NY-]
    D --> E[1ª ordem u1 e 2ª ordem u2]
    E --> F[B2 = máx horizontal u2 / u1]
    F --> G{B2máx}
    G -- "<= 1,1" --> G1[pequena: redução 1,0]
    G -- "<= 1,4" --> G2[média: redução 0,8]
    G -- "> 1,4" --> G3[grande: redução 0,8 + aviso]
    G1 --> H[_resolver_2a: itera N até 80x]
    G2 --> H
    G3 --> H
    H --> I{converge e Kff positiva definida?}
    I -- não --> X[ErroAnalise: INSTABILIDADE]
    I -- sim --> J[Resultado com N2: P-delta interno nos esforços]
```

## P-δ interno em `Resultado.esforcos` 🟢

```mermaid
flowchart LR
    A[N2 da barra] --> B{N > 0 tração?}
    B -- sim --> C[diferenças finitas tridiagonal: solução direta]
    B -- não --> D[iteração simples até 100x]
    D --> E{convergiu?}
    E -- não --> F[usa 1ª ordem + aviso: barra flamba]
    E -- sim --> G["M = M1 - N (u - u0)"]
    C --> G
```
