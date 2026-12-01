# Análise Estrutural

> Unit `analise` · Reversa (Redator) · 2026-11-29
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA
> Fontes: `calcmetal/elemento.py`, `calcmetal/analise.py`; ver `code-analysis.md` (módulo `analise`), `data-dictionary.md` ("Entidades da análise"), `flowcharts/analise.md`, ADR-003, ADR-010, ADR-011.

## Visão Geral

Análise linear elástica de pórticos espaciais pelo método da rigidez direta, com elemento de barra Euler-Bernoulli de 12 GDL. Cobre 2ª ordem P-Δ/P-δ com forças nocionais (NBR 8800 4.9.7), tirantes só à tração, envoltória de esforços e consultas de esforços e flechas ao longo das barras. Recebe um `Modelo` já pré-processado (unit `modelo-e-arquivo`) e entrega `Resultado`s ao dimensionamento e às saídas. 🟢

## Responsabilidades

- Montar a rigidez global esparsa a partir do elemento de 12 GDL, com rótulas condensadas e molas. 🟢 `analise.py:229-298`, `elemento.py:35-108`
- Detectar e travar automaticamente pórtico plano XZ. 🟢 `analise.py:300-323`
- Estabilizar rotações sem rigidez e diagnosticar mecanismos. 🟢 `analise.py:325-357`
- Montar o vetor de cargas por caso: nodais, distribuídas (inteiras ou em trecho), pontuais, peso próprio. 🟢 `analise.py:359-414`
- Resolver casos e combinações por superposição; tirantes por conjunto ativo. 🟢 `analise.py:416-535`
- Resolver 2ª ordem iterativa com forças nocionais, B2 e redução de rigidez automática. 🟢 `analise.py:549-717`
- Calcular esforços e flechas ao longo das barras, com P-δ interno. 🟢 `analise.py:58-186`
- Montar a envoltória com a combinação que gera cada extremo, tratando casos locais de vento. 🟢 `analise.py:719-775`

## Regras de Negócio

- RN-01: elemento sem termo de torção N·(Iy+Iz)/A na rigidez geométrica. Ele gerava flambagem por torção espúria em perfis formados a frio abertos; a flambagem por torção fica no dimensionamento. 🟢 `elemento.py:63-67`, ADR-003
- RN-02: barra vertical quando |x·Z| > 0,9999; barra com L < 1e-9 m gera `ValueError("Barra com comprimento nulo")`. 🟢 `elemento.py:11-15`
- RN-03: a seção gira por `beta + secao.alpha` (eixos principais de L e Z). 🟢 `analise.py:_montar`
- RN-04: treliça automática: My e Mz liberados nas duas pontas e torção não liberada → libera também a torção no fim (barra só axial). 🟢 `analise.py:239-240`
- RN-05: pórtico plano XZ automático: todos os nós com o mesmo y, nenhuma seção com `alpha`, `beta` múltiplo de 90°, nenhuma carga fora do plano → trava uy, rx, rz de todos os nós e avisa. 🟢 `analise.py:261,300-323`
- RN-06: rotação sem rigidez (nó só com barras rotuladas): autovalor < 1e-9·escala recebe rigidez 1e-6·escala e aviso. 🟢 `analise.py:284`
- RN-07: pivô < 1e-11·máx ou não finito → "Estrutura hipostatica (mecanismo)". Até 4000 GDL tenta estabilizar; modo nulo com translação é erro com os GDL envolvidos. 🟢 `analise.py:325-357`
- RN-08: peso próprio = −A·γ em z global, em todas as barras, no caso `caso_peso_proprio`. 🟢 `analise.py:_montar_vetor_cargas`
- RN-09: força pontual com `a` fora da barra é limitada a [0, L]. 🟢 `analise.py:_montar_vetor_cargas`
- RN-10: N > 0 = tração, em toda a unit. 🟢
- RN-11: tirante (`so_tracao`) comprimido fica com 1e-6 da rigidez axial; até 40 iterações; não estabilizou → aviso. Casos isolados continuam lineares (aviso no início). 🟢 `analise.py:225,456-511`, ADR-011
- RN-12: força nocional por nó = 0,003 × carga gravitacional do nó, no sentido da resultante horizontal; nos dois sentidos se a resultante for nula. Variantes `"<comb> NX+"`, `"NX-"`, `"NY+"`, `"NY-"`. 🟢 `analise.py:549-567`
- RN-13: direção X se há extensão em x; Y se há extensão em y e o modelo não é plano XZ. 🟢 `analise.py:preparar_segunda_ordem`
- RN-14: B2 = deslocamento horizontal máx. de 2ª ordem / 1ª ordem, por variante. Classe pequena se B2máx ≤ 1,1; média se ≤ 1,4; grande acima, com aviso. 🟢 `analise.py:698`
- RN-15: `reducao = 'auto'` → 1,0 na pequena deslocabilidade, 0,8 na média e na grande. 🟢 `analise.py:700`
- RN-16: ELS em 2ª ordem sem imperfeições nem redução de rigidez. 🟢 `analise.py:preparar_segunda_ordem`
- RN-17: 2ª ordem itera N até 80 vezes, tolerância relativa 1e-7; tirante comprimido tem N = 0 e rigidez axial desligada. 🟢 `analise.py:582-641`
- RN-18: até 3000 GDL, a matriz tangente precisa ser positiva definida (Cholesky); senão `ErroAnalise("INSTABILIDADE...")`. 🟢 `analise.py:635-640`
- RN-19: esforços integrados numa malha de 801 pontos e interpolados nos pontos pedidos. 🟢 `analise.py:68-69`
- RN-20: P-δ interno com tração resolvido por diferenças finitas (tridiagonal); com compressão por iteração simples (até 100); se diverge, usa 1ª ordem e avisa que a barra flamba. 🟢 `analise.py:112-160`
- RN-21: momento de 2ª ordem desconta N·(u − u(0)), não N·(u − corda). 🟢 `analise.py:121-125`
- RN-22: casos locais de vento (`acoes[caso]['local']`) só entram nas barras receptoras e ficam fora de reações e deslocamentos. 🟢 `analise.py:719-735`, ADR-008
- RN-23: decisão do usuário (correção 19): detecção de pórtico plano sempre ligada; remover o `getattr(m, 'plano_automatico', True)`. 🟢 decisão em `domain.md` seção 6. Implementação pendente.

## Requisitos Funcionais

| ID | Requisito | Prioridade | Critério de Aceite |
|----|-----------|-----------|-------------------|
| RF-01 | Rejeitar modelo inválido antes de montar | Must | `ErroAnalise` começando por "Modelo invalido:" com a lista de `validar()` |
| RF-02 | Resolver caso de carga: deslocamentos, reações e forças de extremidade | Must | Viga biapoiada com q uniforme: flecha 5qL⁴/384EI e reações qL/2 |
| RF-03 | Resolver combinação por superposição dos casos | Must | Resultado = Σ fator × caso, sem tirantes |
| RF-04 | Tirantes só à tração | Must | X de contraventamento com uma diagonal comprimida: ela sai e a outra trabalha |
| RF-05 | 2ª ordem com forças nocionais e B2 | Must | `info2` com B2 por variante, classe e redução |
| RF-06 | Esforços N, Vy, Vz, T, My, Mz em n pontos | Must | Momento máximo da biapoiada = qL²/8 |
| RF-07 | Flecha relativa à corda nos planos y e z locais | Must | Compatível com RF-02 |
| RF-08 | Envoltória com a combinação geradora de cada extremo | Must | `barras[bid]['My'] = [mín, comb, máx, comb]` |
| RF-09 | Travar pórtico plano XZ automaticamente | Should | Pórtico plano sem apoio fora do plano não vira mecanismo |
| RF-10 | Diagnosticar mecanismo indicando os GDL | Should | Mensagem cita nós e GDL do modo nulo |
| RF-11 | Estabilizar rotações sem rigidez | Should | Nó de treliça com todas as barras rotuladas calcula, com aviso |
| RF-12 | Tratar casos locais de vento na envoltória | Should | Reações não incluem combinações com caso local |

## Requisitos Não Funcionais

| Tipo | Requisito inferido | Evidência no código | Confiança |
|------|--------------------|---------------------|-----------|
| Desempenho | Matriz esparsa CSR e LU esparsa (`splu`) | `analise.py:_montar`, `_fatorar` | 🟢 |
| Desempenho | Cache de vetores de carga por `(caso, bruto)` e de esforços por `(barra, n)` | `analise.py:359-368`, `58-70` | 🟢 |
| Desempenho | Integração vetorizada; comentário: "era o gargalo da envoltoria" | `analise.py:esforcos` | 🟢 |
| Escalabilidade | Verificações densas limitadas: estabilização até 4000 GDL, Cholesky até 3000 GDL | `analise.py:342,635` | 🟢 |
| Robustez | Convergência limitada: 40 (tirantes), 80 (2ª ordem), 100 (P-δ interno) iterações | `analise.py:469,582` | 🟢 |

## Critérios de Aceitação

```gherkin
Dado uma viga biapoiada de 6 m com q = 10 kN/m
Quando o caso é resolvido
Então as reações verticais valem 30 kN
E o momento máximo vale 45 kN·m no meio do vão

Dado um modelo com barra ligada a nó inexistente
Quando Analise(modelo) é criada
Então ErroAnalise "Modelo invalido:" é lançado

Dado um pórtico sem apoios suficientes (mecanismo com translação)
Quando a análise fatora a rigidez
Então ErroAnalise "Estrutura hipostatica (mecanismo com translacao)" cita os GDL

Dado um contraventamento em X com tirantes so_tracao
Quando a combinação comprime uma diagonal
Então a diagonal comprimida fica com rigidez axial desprezível
E a força passa pela outra diagonal

Dado um pórtico com B2máx = 1,25
Quando preparar_segunda_ordem roda com reducao 'auto'
Então a classe é "media" e a redução é 0,8

Dado uma combinação acima da carga crítica
Quando a 2ª ordem itera
Então ErroAnalise começando por "INSTABILIDADE" ou "2a ordem nao convergiu" é lançado

Dado um pórtico plano XZ sem carga fora do plano e sem apoio em y
Quando a análise monta
Então uy, rx e rz são travados
E o aviso "Modelo plano XZ sem cargas fora do plano" é emitido
```

## Prioridade (MoSCoW)

| Requisito | MoSCoW | Justificativa |
|-----------|--------|---------------|
| Montagem, caso e combinação (RF-01 a RF-03) | Must | Caminho crítico de todo cálculo |
| Esforços, flechas, envoltória (RF-06 a RF-08) | Must | Consumidos pelo dimensionamento e pelas saídas |
| 2ª ordem (RF-05) | Must | Exigida pela NBR 8800 4.9.7 nas ELU |
| Tirantes (RF-04) | Must | Contraventamentos em X dependem disso |
| Pórtico plano, mecanismo, rotações (RF-09 a RF-11) | Should | Conveniência e diagnóstico; o usuário pode apoiar manualmente |
| Vento local (RF-12) | Should | Só com vento por painéis |

## Rastreabilidade de Código

| Arquivo | Função / Classe | Cobertura |
|---------|-----------------|-----------|
| `calcmetal/elemento.py` | `eixos_locais`, `matriz_transformacao`, `rigidez_local`, `geometrica_local` | 🟢 |
| `calcmetal/elemento.py` | `carga_equivalente_local`, `forca_pontual_local`, `carga_parcial_local`, `condensar`, `_hermite` | 🟢 |
| `calcmetal/analise.py` | `ErroAnalise`, `_BarraCalc`, `Resultado` | 🟢 |
| `calcmetal/analise.py` | `Analise` (montagem, casos, combinações, tirantes, 2ª ordem, envoltória) | 🟢 |
| `calcmetal/analise.py` | `_cumint`, `_flecha`, `_k_original` | 🟢 |
