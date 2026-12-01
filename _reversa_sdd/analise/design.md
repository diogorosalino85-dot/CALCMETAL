# Análise Estrutural, Design Técnico

> Unit `analise` · Reversa (Redator) · 2026-11-29
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Interface

### `elemento.py` (funções puras, numpy) 🟢

| Símbolo | Assinatura | Retorno | Observação |
|---------|-----------|---------|------------|
| `eixos_locais` | `(pi, pj, beta_graus=0.0)` | `(R 3×3, L)` | linha i de R = eixo local i; vertical se \|x·Z\| > 0,9999 |
| `matriz_transformacao` | `(R)` | `T 12×12` | R repetida em 4 blocos |
| `rigidez_local` | `(E, G, A, Iy, Iz, J, L)` | `k 12×12` | EA/L, GJ/L, flexão em z (uy, rz) e em y (uz, ry, sinais opostos) |
| `geometrica_local` | `(N, L, A, Iy, Iz)` | `kg 12×12` | consistente: 6/5, L/10, 2L²/15, −L²/30, × N/L; sem termo de torção |
| `carga_equivalente_local` | `(qa, qb, L)` | `p 12` | uniforme + triangular |
| `forca_pontual_local` | `(P, a, L)` | `p 12` | funções de Hermite |
| `carga_parcial_local` | `(qa, qb, L, a, b)` | `p 12` | Gauss-Legendre 5 pontos no trecho a..b |
| `condensar` | `(k, p, liberados)` | `(k', p')` | condensação estática; `ValueError("Liberacoes tornam a barra instavel")` |

### `analise.py` 🟢

| Símbolo | Assinatura | Retorno | Observação |
|---------|-----------|---------|------------|
| `ErroAnalise` | `Exception` | — | todos os erros da unit |
| `Analise.__init__` | `(modelo: Modelo)` | — | valida, monta, fatora; `avisos: list[str]` |
| `Analise.caso` | `(nome)` | `Resultado` | 1ª ordem linear |
| `Analise.combinacao` | `(nome)` | `Resultado` | superposição; tirantes → conjunto ativo |
| `Analise.resultado` | `(nome)` | `Resultado` | variante de 2ª ordem se mapeada, senão combinação, senão caso |
| `Analise.segunda_ordem` | `(nome, reducao=1.0, nocional=None, rotulo=None)` | `Resultado` | com `N2` preenchido |
| `Analise.preparar_segunda_ordem` | `(elu, els, imperfeicoes=True, reducao='auto')` | — | preenche `info2` e o mapa de variantes |
| `Analise.envoltoria` | `(nomes, n=41)` | `dict` | `barras`, `flecha`, `reacoes`, `desloc` |
| `Analise.barras_locais` | property | `set` | receptoras de vento local (`info_vento`) |
| `Analise.combos_locais` | `(nomes)` | `set` | combinações que contêm caso local |
| `Resultado.deslocamento` | `(no)` | `ndarray 6` | global |
| `Resultado.esforcos` | `(barra, n=21)` | `dict` | `x`, `N`, `Vy`, `Vz`, `T`, `My`, `Mz`, `uy`, `uz` |
| `Resultado.flecha_relativa` | `(barra, n=41)` | `float` m | maior flecha em relação à corda |
| `Resultado.extremos` | `(barra, n=41)` | `dict` | mín./máx. por componente |

Campos de `Resultado` e de `info2`: `data-dictionary.md` → "Entidades da análise".

## Fluxo Principal

1. `__init__`: `modelo.validar()`; erros → `ErroAnalise("Modelo invalido:\n  - ...")`. 🟢 `analise.py:202-205`
2. Conta tirantes; se houver, aviso de que casos isolados são lineares. 🟢 `analise.py:225`
3. `_montar` 🟢 `analise.py:229-298`:
   1. por barra: `eixos_locais(pi, pj, beta + alpha)`, `rigidez_local`, liberações (RN-04 treliça automática), `condensar`, `T`; guarda em `_BarraCalc`;
   2. molas somadas na diagonal; matriz COO → CSR;
   3. apoios → GDL restritos;
   4. `_eh_plano_xz()` → trava uy, rx, rz e avisa;
   5. bloco 3×3 de rotação de cada nó: autovalores; λ pequeno → rigidez artificial e aviso.
4. `_fatorar(Kff)`: `splu`; pivô pequeno ou não finito → falha; tenta `_estabilizar_rotacoes`. 🟢 `analise.py:325-357`
5. `caso(nome)`: `P = _vetor_cargas(caso)`; `u = LU⁻¹ P`; reações = (K u − P) nos restritos, menos a parcela das molas nos livres; forças de extremidade = k_loc · T · u − p_eq. 🟢 `analise.py:416-441`
6. `combinacao(nome)`: soma fatorada dos casos; com tirantes, `_combinacao_so_tracao`. 🟢 `analise.py:513-535`
7. Quem chama (dimensionamento, `calcular.py`, servidor) decide se roda `preparar_segunda_ordem` conforme `opcoes_analise`. 🟡

### 2ª ordem (`preparar_segunda_ordem` → `segunda_ordem` → `_resolver_2a`) 🟢

1. Direções das forças nocionais (RN-13).
2. Por combinação ELU e direção: carga com forças nocionais (`_carga_combinada`, RN-12); se a resultante horizontal é nula, variantes nos dois sentidos.
3. Resolve 1ª e 2ª ordem; B2 por variante (RN-14).
4. Classe e redução (RN-15); aviso na grande deslocabilidade.
5. `_resolver_2a(Pn, p_raw, reducao)`: K = redução·k_full + N·Kg(N=1), condensada; itera N = (f6 − f0)/2 até convergir (RN-17). Fatoração falha → "INSTABILIDADE"; não converge → "2a ordem nao convergiu"; Cholesky falha (≤ 3000 GDL) → "matriz de rigidez tangente nao positiva definida".
6. ELS: 2ª ordem sem imperfeição nem redução (RN-16).
7. `resultado(nome)` passa a devolver a variante de 2ª ordem.

### Esforços ao longo da barra (`Resultado.esforcos`) 🟢

1. Pedido com n < 801 → calcula com 801 e interpola.
2. Integra cargas locais (trapézios acumulados) a partir das forças de extremidade.
3. Flechas: integração dupla da curvatura, com os deslocamentos das pontas como contorno (`_flecha`).
4. Se `N2[barra]`: P-δ interno (RN-20, RN-21).
5. Guarda em cache por `(barra, n)`.

## Fluxos Alternativos

- **Barra de comprimento nulo:** `ValueError` de `eixos_locais` (só se `validar` deixar passar, ex. nós distintos coincidentes). 🟡
- **Liberações instáveis numa barra:** `ValueError("Liberacoes tornam a barra instavel")` de `condensar`. 🟢
- **Mecanismo com só rotação:** estabilizado com aviso; **com translação:** `ErroAnalise` com GDL. 🟢
- **Modelo > 4000 GDL e singular:** erro direto, sem estabilizar. 🟢
- **Tirantes não estabilizam em 40 iterações:** aviso, resultado da última iteração. 🟢
- **P-δ interno em compressão diverge:** momentos de 1ª ordem + aviso "compressao N = ... acima da carga critica". 🟢

## Dependências

- `calcmetal.modelo`: `Modelo` e entidades. 🟢
- `calcmetal.elemento`: matrizes e cargas equivalentes. 🟢
- `numpy`, `scipy.sparse`, `scipy.sparse.linalg.splu`, `scipy.linalg` (`solve_banded`, `cholesky`). 🟢

## Decisões de Design Identificadas

| Decisão | Evidência no código | Confiança |
|---------|---------------------|-----------|
| Sem termo de torção na rigidez geométrica (ADR-003) | `elemento.py:63-67` | 🟢 |
| 2ª ordem por forças nocionais 0,003 e redução automática 0,8 (ADR-010) | `analise.py:565,698-700` | 🟢 |
| Tirantes por conjunto ativo só nas combinações (ADR-011) | `analise.py:456-511` | 🟢 |
| Pórtico plano detectado e travado automaticamente | `analise.py:300-323` | 🟢 |
| Estabilização de rotações em vez de erro imediato | `analise.py:284,338-357` | 🟢 |
| Malha fina fixa de 801 pontos para esforços | `analise.py:68` | 🟢 |
| Tração no P-δ por diferenças finitas: a iteração simples diverge para N > π²EI/L² | `analise.py:133-150` | 🟢 |

## Estado Interno

- `Analise`: modelo, `barras_calc` (`_BarraCalc` por barra), K global, LU de Kff, GDL livres/restritos, `avisos`, cache de vetores de carga e de dados fixos da 2ª ordem, `info2`, mapa combinação → variante de 2ª ordem. 🟢
- `Resultado`: imutável após criado, exceto `_cache` (esforços por `('e', barra, n)` e flechas). 🟢 `analise.py:62-71`

## Observabilidade

Sem log. Mensagens vão para `Analise.avisos` (lista de str) e exceções `ErroAnalise`. O servidor e o relatório exibem os avisos. 🟢

## Riscos e Lacunas

- 🟢 Decidido (correção 19): remover `getattr(m, 'plano_automatico', True)` de `analise.py:302`. Implementação pendente.
- 🟡 Em `_eh_plano_xz`, os ramos `global` e `local` de carga distribuída têm a mesma condição. Carga local em y também tira o modelo do plano. É conservador, mas pode deixar o modelo sem a trava automática.
- 🟡 A escolha de rodar ou não a 2ª ordem fica com quem chama, a partir de `opcoes_analise`. Ver units `dimensionamento` e `saidas`.
- 🟡 Os limites de 3000/4000 GDL desligam verificações em modelos grandes, sem aviso explícito.
