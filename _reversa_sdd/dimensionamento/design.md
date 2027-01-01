# Dimensionamento (ELU e ELS), Design Técnico

> Unit `dimensionamento` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Interface

Unidades internas: kN, m, kN/m² (tensões), conforme ADR-002. 🟢

### Entrada de alto nível 🟢

| Símbolo | Assinatura | Retorno | Observação |
|---------|-----------|---------|------------|
| `dimensionar` | `(an: Analise, elu: list[str], els: list[str], n=21)` | `{barra_id: resultado}` | pré-calcula grau dos nós, multipavimento, travados, combinações locais e prumadas; acrescenta o aviso de compostos `verificar.py:194` |
| `verificar_barra` | `(an, b, elu, els, n=21, sec=None, grau=None, multi=None, trav=None, locais=None, glob=None)` | resultado | `sec` = prévia de troca; parâmetros opcionais são calculados se ausentes `verificar.py:212` |

Chamadores: `calcular.py:176-177` (CLI e relatório), `servidor.py:426-473` (troca de perfil na interface), `calcmetal/otimizar.py:118-158` (dimensionamento automático), `calcmetal/capacidade.py:22-23` (usa `nbr14762`, `nbr8800`, `norma_da_secao`, `cb` direto), `calcmetal/detalhamento.py:39` (`norma_da_secao`). 🟢

### Parâmetros por barra (`b.dim`, chave `flambagem` no JSON) 🟢 `verificar.py:4-28,57-68`

| Campo | Tipo | Padrão | Efeito |
|-------|------|--------|--------|
| `Ky`, `Kz`, `Kt` | float | 1,0 / travados | Ly = Ky·L; Lz, Lt = K·L se informados |
| `Ly`, `Lz`, `Lt` | m | — | prevalecem sobre K e travados |
| `Lb` | m | Lz | distância entre travamentos para FLT |
| `Cb` | float | calculado | fixo em todos os pontos |
| `Ct_An` | float | None | Ct·An/Ag; prevalece sobre `ligacao` |
| `ligacao` | `{tipo, Lc, todos, An_Ag, x}` | None | Ct automático (só NBR 14762) |
| `An0_Ag` | float | 1,0 | ruptura fora da ligação (só NBR 14762) |
| `a` | m | None | espaçamento das ligações de compostos |
| `aplicacao` | `centro`/`superior`/`inferior` | `superior` em `terca`, senão `centro` | FLT desestabilizante |

Na barra (fora de `dim`): `funcao` e `limite_flecha` (ELS); `lib_i`, `lib_f` (liberações, índices 4 e 5 = My, Mz); `secao`, `material`. No modelo: `travados` (conjunto de nós). 🟢

### Resultado de `verificar_barra` 🟢 `verificar.py:241,345-347`

| Campo | Conteúdo |
|-------|----------|
| `barra`, `perfil`, `norma`, `L` | identificação; `perfil` = nome da seção verificada (a da prévia, se houver) |
| `comp` | comprimentos efetivos: `Ly`, `Lz`, `Lt`, `Lb` (já × 1,2 se `superior`), `Lt_flt` (só `superior`), `Cb`, `Ct_An`, `An0_Ag`, `ligacao`, `a`, `aplicacao`, `L_trav` |
| `erro` | `None` ou a mensagem da exceção; com erro, o dict para aqui |
| `R` | resistências sem as chaves internas (`_flex_y`, `crit`) |
| `razao`, `verif`, `comb`, `x` | pior taxa e onde ocorreu |
| `por_verif` | `{verificacao: (razao, comb, x, Cb, {N, Vy, Vz, T, My, Mz})}` |
| `MyRd` | `{Cb: resultado de flexao}` (um por Cb usado) |
| `els` | `None` ou `{desloc, comb, limite, razao, tipo, L_lim, aprox, balanco}` + `global` e `andar` em `pilar_andar` |
| `funcao`, `esbeltez` | função ELS aplicada e λ = máx(Ly/ry, Lz/rz) |

Nomes das verificações (chaves de `por_verif`): NBR 14762 → `compressao (<modo>)`, `ligacoes barra composta (a/ri)`, `tracao`, `flexao My`, `flexao Mz`, `N+M (9.9)`, `cortante Vz`, `cortante Vy`, `M+V alma (9.8.4)`. NBR 8800 → `compressao (chi=… Q=…)`, `ligacoes barra composta (a/ri)`, `tracao`, `flexao My (<modo>)`, `flexao Mz (<modo>)`, `N+M (5.5.1.2)`, `cortante Vz`, `cortante Vy`. As duas → `esbeltez KL/r <= 200 (compressao)`, `esbeltez L/r <= 300 (tracao, recomendacao)`. 🟢 `nbr14762.py:216-233`, `nbr8800.py:219-235`, `verificar.py:279-280`

### Resistências (`resistencias`) 🟢

| Norma | Chaves | Origem |
|-------|--------|--------|
| NBR 14762 | `norma`, `crit` (FSM), `comp` (`NcRd`, `modo`, `chi`, `lam0`, `Ne`, `Nl`, `Ndist`, `lam_l`, `lam_d`, `NcRe`, `NcRl`, `NcRdist`), `NtRd`, `ct`, `lig`, `VyRd`, `VzRd`, `MzRd`, `MyRd_semFLT`, `_flex_y(Cb)` | `nbr14762.py:193-213` |
| NBR 8800 | `norma`, `comp` (`NcRd`, `chi`, `Q`, `lam0`, `Ne`, `modo`, `esbeltez`), `lig`, `NtRd`, `VyRd`, `VzRd`, `MzRd`, `_flex_y(Cb)` | `nbr8800.py:205-216` |

`flexao` devolve `{MRd, modo, ...}`: NBR 14762 com `chi_flt`, `Me`, `Ml`, `Mdist`, `sentido`; NBR 8800 com `Mpl`. 🟢

### FSM 🟢

| Símbolo | Assinatura | Retorno | Observação |
|---------|-----------|---------|------------|
| `criticos` | `(sec, E, distorcional=True)` | `{caso: {'local': (σ, L), 'dist': (σ, L), 'curva'?: (L[], λ[])}}` ou `None` | σ em kN/m²; casos `N`, `+My`, `-My`, `+Mz`, `-Mz` `fsm.py:162` |
| `modelo_da_secao` | `(sec, E, nsub_max=6)` | `ModeloFSM` ou `None` | 1ª cadeia não sólida `fsm.py:103` |
| `ModeloFSM.lambda_critico` | `(a, sigma)` | float | autovalor generalizado (`scipy.linalg.eigh`, só o maior μ) `fsm.py:78` |
| `ModeloFSM.curva` | `(sigma, comprimentos)` | `ndarray` | `fsm.py:99` |

### Formato do `fsm_cache.json` 🟢 `fsm.py:169,206-211`

```json
{"Ue 200x75x25x2,65|200000000|1.234560e-03|5.678900e-06|v1":
  {"N":   {"local": ["<sigma>", "<L>"], "dist": ["<sigma>", "<L>"]},
   "+My": {...}, "-My": {...}, "+Mz": {...}, "-Mz": {...}}}
```
Números gravados como texto (`str`) para preservar `inf` e `nan`, que o JSON não aceita; lidos com `float()`. 🟡 (motivo inferido)

## Fluxo Principal

### `dimensionar` 🟢 `verificar.py:194-209`
1. Calcula `grau_nos`, `multipavimento`, `comprimentos_travados`, combinações locais (`an.combos_locais`, `an.barras_locais`) e, se multipavimento, `colunas_globais`.
2. Se houver seções do tipo 2L, 2LF, 2U, CU ou IE, acrescenta o aviso único em `an.avisos`.
3. Chama `verificar_barra` para cada barra com os dados pré-calculados.

### `verificar_barra` 🟢 `verificar.py:212-348`
1. Retira as combinações locais se a barra não for receptora.
2. Pega seção (ou a da prévia), material, verticalidade e L; monta `comprimentos` com a distância travada da barra.
3. Escolhe o módulo (`nbr14762` ou `nbr8800`) por `norma_da_secao`.
4. Define a aplicação da carga. Se `superior`: guarda `Lb_trecho`, faz `Lb × 1,2` e `Lt_flt = Lt × 1,2`.
5. Chama `resistencias`. Exceção `ValueError` ou `ZeroDivisionError` → `r['erro']` e retorna.
6. Para cada combinação ELU: pega os esforços em n pontos; define o vetor de Cb (RN-35); para cada ponto obtém MyRd do cache por Cb e roda `verificar_ponto`; atualiza `por_verif` e a pior taxa.
7. Ainda por combinação: verifica esbeltez à compressão e à tração com o limiar de 0,1 %·A·fy.
8. ELS: define a função (informada ou automática), o limite e Lref (2L em balanço). Para cada combinação ELS mede o deslocamento conforme a função; guarda o pior.
9. Em `pilar_andar` com prumada: calcula o H/400 do topo e substitui se governar.
10. Monta o resultado.

### NBR 14762 `resistencias` 🟢 `nbr14762.py:193-213`
1. `fsm.criticos(sec, E)`.
2. Compressão MRD; se `espacado`, compara com 2 × a de um componente (com o FSM do componente).
3. Ct automático se `ligacao` sem `Ct_An`.
4. Tração, ligações de composto, cortantes Vy e Vz.
5. MzRd com Ly e Lt e Cb = 1; MyRd sem FLT; `_flex_y(Cb)` com Lb e `Lt_flt` (ou Lt).

### NBR 8800 `resistencias` 🟢 `nbr8800.py:205-216`
1. Compressão com Q; se `espacado` (2RED), compara com 2 barras isoladas.
2. Tração só com `Ct_An` (padrão 1,0).
3. Cortantes; MzRd com Lz e Lt e Cb = 1; `_flex_y(Cb)` com Lb e `Lt_flt` (ou Lt).

### FSM `criticos` 🟢 `fsm.py:162-190`
1. Procura em memória por `(nome, round(E))`. Achou → retorna.
2. Lê o disco e procura `nome|E|A|Iy|v1`. Achou → guarda em memória sem a curva e retorna.
3. Monta o modelo; sem cadeia → `None`.
4. Para cada caso: tensões de referência, curva em 40 comprimentos, mínimos locais; 1º = local, 2º = distorcional.
5. Grava em memória (com curva) e no disco (sem curva), regravando o arquivo inteiro.

## Fluxos Alternativos

- **Prévia de troca (`sec` ≠ seção da barra):** mesmos esforços; flechas escaladas por Iy0/Iy e Iz0/Iz; em pilares, pelo maior dos dois; em vigas, cada plano local pela sua inércia sobre a flecha relativa à corda recalculada em 41 pontos. 🟢 `verificar.py:302-320`
- **Balanço:** Cb = 1,0; ELS na ponta livre, limite sobre 2L (exceto se a função for de pilar ou diagonal). 🟢 `verificar.py:248,256,300-314`
- **Trecho travado maior que a barra** (banzo contínuo além da barra): Cb = 1,0. 🟢 `verificar.py:256`
- **Seção sem geometria de parede fina** na NBR 14762: `crit = None`; local e distorcional = ∞; só a resistência global. 🟢 `nbr14762.py:33-34,127-129`
- **Erro de dados** (Lc ≤ 0, Ct não automático, x sem geometria, alma esbelta, tubo fora do escopo): `r['erro']`; a barra não tem taxa. Na lista do MCP aparece no topo (taxa 99, ver unit `mcp`). 🟢
- **Combinação sem esforço axial relevante** (|N| < 0,1 %·A·fy): esbeltez não é verificada. 🟢 `verificar.py:277-281`

## Dependências

- `Analise` (unit `analise`): `resultado(nome).esforcos(bid, n)` com `x`, `N`, `Vy`, `Vz`, `T`, `My`, `Mz`, `uy`, `uz`; `deslocamento(no)`; `flecha_relativa(bid)`; `combos_locais`, `barras_locais`, `avisos`, `m`. 🟢
- `Modelo` (unit `modelo-e-arquivo`): `nos` (com `apoio`, `molas`), `barras` (com `lib_i`, `lib_f`, `dim`, `funcao`, `limite_flecha`), `secoes`, `materiais` (`E`, `G`, `fy`, `fu`), `travados`. 🟢
- `Secao` (unit `secoes`): `tipo`, `dims` (m), `A`, `Iy`, `Iz`, `J`, `Cw`, `Wy`, `Wz`, `ry`, `rz`, `r0`, `y0`, `z0`, `yc`, `zc`, `alpha`, `geometria`, `nome`; nos compostos, `r_comp`, `secao_componente`, `espacado`; `secoes.FATOR_RI`. 🟢
- `numpy`, `scipy` (`sparse`, `linalg.eigh`). 🟢 `fsm.py:15-18`

## Decisões de Design Identificadas

| Decisão | Evidência no código | Confiança |
|---------|---------------------|-----------|
| Norma decidida só pelo tipo da seção (ADR-004) | `comum.py:6-12` | 🟢 |
| FSM próprio em vez de CUFSM externo (ADR-005) | `fsm.py:1-10` | 🟢 |
| Flexo-torção verificada no dimensionamento com Cw; a rigidez geométrica não tem o termo de torção (ADR-003) | `comum.py:15-34`, `elemento.py:63-67` | 🟢 |
| Esbeltez 200 reprova, 300 só informa (ADR-018) | `verificar.py:279-286` | 🟢 |
| Carga desestabilizante por fator 1,2 em Lb/Lt e Cb = 1 (ADR-015), a ser trocado pelas correções 3 e 4 | `verificar.py:48,238-240` | 🟢 |
| Travamento lateral por nó com continuação da linha até 25° (ADR-019) | `verificar.py:71-117` | 🟢 |
| Cantoneira com sentido de momento desfavorável e Cm = 1 (momento desconhecido na rotina) | `comum.py:102-116` | 🟢 |
| Resistências independentes da combinação; só MyRd depende de Cb (fechamento `_flex_y`) | `nbr14762.py:194,213`, `nbr8800.py:216` | 🟢 |
| Taxa M + V como raiz (taxa equivalente) para comparar com as outras | `nbr14762.py:232` | 🟢 |
| Cache FSM em disco com A e Iy na chave para invalidar perfis editados | `fsm.py:169` | 🟡 (intenção inferida) |

## Estado Interno

- `fsm._CACHE`: dict global por processo, chave `(nome, round(E))`, nunca limpo. 🟢 `fsm.py:159`
- `calcmetal/dados/fsm_cache.json`: cache versionado, só leitura. Perfis novos vão para `fsm_cache_local.json` (fora do Git), regravado inteiro a cada perfil novo. 🟢 `fsm.py`
- `sec._j`: parâmetro j guardado na própria seção. 🟢 `comum.py:59-60,96-98`
- `an.avisos`: recebe o aviso de compostos (mutação do objeto da análise). 🟢 `verificar.py:206-207`
- Recarga a quente do servidor reimporta `verificar` (ADR-014); o processo do MCP não recarrega (correção 9). 🟢 `servidor.py:88`

## Observabilidade

Não há log. A rastreabilidade do cálculo está no próprio resultado (`por_verif`, `R`, `comp`, `MyRd`, `els`), usada no relatório (`calcular.py`) e na memória de cálculo da interface. Avisos vão para `an.avisos`. 🟢

## Riscos e Lacunas

- 🟢 [Revisor 2026-11-30: chave `(sec.nome, round(E))` em `fsm.py:165`] Cache FSM em memória sem as dimensões: perfil do usuário editado com o mesmo nome reaproveita as tensões antigas até reiniciar o processo (servidor ou MCP). Ver Q-01.
- 🟡 `fsm_cache.json` sem escrita atômica; arquivo corrompido vira `{}` em silêncio e o cache recomeça (sem erro de cálculo, só custo). Ver Q-01.
- 🟡 Entrada vinda do disco não tem `curva`; quem desenhar a curva de assinatura precisa tratar a ausência. 🟢 `fsm.py:171,188`
- 🟡 NBR 8800 ignora `ligacao` e `An0_Ag` (RN-31). Ver Q-02.
- 🟡 L laminada e T na flexão simplificada, "CONFERIR" (RN-29). No eixo fraco, a NBR 8800 passa Lt como comprimento de flambagem do outro eixo (`nbr8800.py:163,215`), enquanto a NBR 14762 passa Ly (`nbr14762.py:211`). Ver Q-04.
- 🟡 `limite_flecha = 0` não desliga o ELS (RN-48). Ver Q-03.
- ~~Linha duplicada `cbs = [1.0] * n`~~ [Revisor 2026-11-30: não existe mais; `verificar.py:259-262` tem um único ramo].
- 🟡 Compostos no FSM: só um perfil do par; CU/CA supostos caixa fechada; Cw do 2U aproximado (sessão 2026-11-13). Aviso ao usuário cobre só o FSM.
- 🔴 Correção 20 (Anexo E em U/Ue no eixo fraco) muda todas as terças; precisa de validação externa antes de liberar.
- 🔴 Correções 3 e 4 (Cb/1,4 de Helwig no lugar do fator 1,2) mudam todas as terças e a calculadora de capacidade.
