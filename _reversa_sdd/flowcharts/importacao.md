# Fluxogramas — módulo `importacao`

## Importar projeto `.lsf` (`importar_lsf.importar`)

```mermaid
flowchart TD
    A[UI: Importar .lsf<br/>recentes de Lsf.mru ou caminho] --> B[POST /api/importar_lsf]
    CLI[CLI importar_lsf.py arq.lsf] --> C
    B --> C[lsf_reader.parse: tokens TEXT4 -> blocos]
    C --> D{256 em Dados?}
    D -- não --> D1[aviso: unidade != kgf]
    D --> E[estados + nome do PP; completar até nest]
    E --> F{CFG_aco em ACOS?}
    F -- não --> F1[aviso; ZAR-230]
    F --> G[perfis por índice de LSF2Dimensionamento]
    G --> H[nós: id sequencial, apoio, molas sem conversão]
    H --> I[barras: ni/nf +1; tipo 3 -> rótulas]
    I --> J[validar perfil em secoes.por_nome -> aviso]
    J --> K[distribuídas]
    K --> K1{estado = PP?}
    K1 -- sim --> K
    K1 -- não --> K2{cod 7 ou 8?}
    K2 -- não --> K3[aviso; ignorar]
    K2 -- sim --> K4[q = 0,0,q1·KGF; q2 -> aviso]
    K4 --> L[concentradas × KGF, exceto PP]
    L --> M[acoes = classificar nome: AP / SC / V# / outros]
    M --> N[combinações mCalc -> ELU; PP -> 'PP']
    N --> O{alguma combinação?}
    O -- sim --> O1[gerar_combinacoes = 'ELS']
    O -- não --> O2[gerar_combinacoes = true]
    O1 --> P[modelo + avisos_importacao]
    O2 --> P
    P --> Q[UI: carregarModelo, importados/nome.json não salvo, avisos na aba Seleção]
```

## Gerar catálogo (`importar_catalogo_mcalc.main`)

```mermaid
flowchart TD
    A[pasta do mCalcLSF] --> B[ler_vis: Perfis.vis cp1252, grupos ;NOME]
    A --> C[ler_geo_whp: Perfis.geo binário STABILE STPERFIS -> registros WHP 13 doubles]
    B --> D[para cada grupo em GRUPOS]
    D --> E[nome + dims; L lam = 2 dims, outros = 4]
    E --> F{grupo WHP e dims casam com .geo?}
    F -- sim --> G[props: A, Iy<-Ix, Iz<-Iy, Wy, Wz calculado, J, Cw, massa]
    F -- não --> H[sem props: secoes calcula pelas dims]
    G --> I[cat.setdefault chave nome]
    H --> I
    I --> J{IPE?} -- sim --> J1[apelido IPE altura]
    I --> K[sobrescrever calcmetal/dados/catalogo.json]
```
