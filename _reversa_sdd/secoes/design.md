# Seções e Catálogo de Perfis, Design Técnico

> Unit `secoes` · Reversa (Redator) · 2026-11-29
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Interface

### Motor geométrico 🟢

| Símbolo | Assinatura | Retorno | Observação |
|---------|-----------|---------|------------|
| `arredondar` | `(pts, rm, fechado=False, nseg=8)` | pontos | troca cada canto por arco de raio rm (linha média); reduz rm se a tangente passa da metade do segmento `secoes.py:33` |
| `Cadeia` | classe | — | pontos + espessura por segmento + `fechada` `secoes.py:67` |
| `parede_fina` | `(cadeias, setorial=True)` | dict de propriedades | integral exata por segmento (`_int2`), Bredt, coordenada setorial `secoes.py:90` |
| `_finalizar` | `(A, yc, zc, Iyy, Izz, Iyz, J, Cw, ysc, zsc, fibras)` | dict | eixos principais θ = ½·atan(2Iyz/(Izz−Iyy)), W, r, r0 `secoes.py:141` |
| `retangulos` | `(rets, J=None, Cw=0.0, sc=None)` | dict | Steiner por retângulo; J aproximado se None `secoes.py:165` |
| `_secao` | `(nome, p, tipo, dims, cadeias=None, fonte=..., contorno=None)` | `Secao` | monta a `Secao` com `geometria` `secoes.py:188` |

### Construtores de família (dimensões em mm) 🟢

Tabela completa (código, dimensões, ri, construtor) em `code-analysis.md` → "Famílias". Assinaturas principais:
`u_simples(nome, bw, bf, t, ri)`, `u_enrijecido(nome, bw, bf, D, t, ri)`, `cartola(...)`, `z_enrijecido(nome, bw, bf, D, t, ang_enrij=90, bf2, D2, ri)`, `cantoneira_ff(nome, b1, t, b2, ri)`, `tubo_retangular(nome, h, b, t, ri)`, `tubo_circular(nome, d, t)`, `caixa_2ue`, `i_enrijecido`, `dupla_cantoneira(nome, b1, b2, t, e, ri)`, `duplo_u(nome, bw, bf, t, e, ri)`, `cantoneiras_frente(nome, b1, b2, t, e, ri)`, `barras_redondas_duplas(nome, D, e)`, `caixa_2u`, `perfil_i(nome, d, bf, tf, tw, tipo, fonte)`, `u_laminado`, `cantoneira_laminada(nome, b, t, b2)`, `perfil_t`, `chapa(nome, b, h)`, `barra_redonda(nome, d)`.

### Catálogo, nome e perfis do usuário 🟢

| Símbolo | Assinatura | Retorno | Observação |
|---------|-----------|---------|------------|
| `catalogo` | `()` | dict | cache global `_CATALOGO` `secoes.py:498` |
| `_chave` | `(nome)` | str | maiúsculas, vírgula → ponto, `X` → ` X ` `secoes.py:507` |
| `_do_catalogo` | `(nome)` | `Secao` ou None | tenta também `W 150 24` → `W 150 X 24`; `props` prevalecem `secoes.py:511` |
| `FAMILIAS` | dict | código → (rótulo, campos, aceita_ri, construtor) | `secoes.py:549` |
| `construir` | `(nome, familia, dims, ri=None)` | `Secao` | valida e chama o construtor `secoes.py:615` |
| `perfis_usuario` | `()` | dict | lê o arquivo; erro → `{}` `secoes.py:607` |
| `salvar_perfil_usuario` | `(nome, familia, dims, ri=None)` | `Secao` | valida construindo, grava `secoes.py:633` |
| `excluir_perfil_usuario` | `(nome)` | — | `ValueError` se não existe `secoes.py:648` |
| `nome_suspeito` | `(nome)` | bool | RN-19 `secoes.py:666` |
| `por_nome` | `(nome)` | `Secao` | RN-15 `secoes.py:681` |

### Formatos de dados

- `catalogo.json`: chave normalizada → `{tipo, dims (mm), props, origem}`. Gerado por `ferramentas/importar_catalogo_mcalc.py`. 🟢
- `perfis_usuario.json`: nome → `{familia, dims (mm), ri?}`. 🟢
- `Secao.geometria`: cadeias `{pts [[y,z] m], t [por segmento], fechada}` ou contornos `{pts, solido: true}`. 🟢

Detalhes em `data-dictionary.md` → "Seções e catálogo".

## Fluxo Principal (`por_nome`)

1. `_do_usuario(nome)`: nome exato ou com espaços normalizados; constrói com `construir`; `fonte = "perfil do usuario · " + fonte`. 🟢 `secoes.py:656-663`
2. `_do_catalogo(nome)`: chave normalizada; se não acha, tenta inserir ` X ` no formato mCalcLSF; constrói pelo tipo e sobrescreve com `props`. 🟢
3. Texto com vírgula → ponto.
4. Regex `^2\s*(LF|RED|L|U)`: extrai `e` (afastamento livre), lê os números e chama o construtor composto. Contagem errada → `ValueError` com o formato esperado. 🟢 `secoes.py:701-724`
5. Regex `tipo + números`: tabela de despacho por tipo e quantidade de números (RN-16). 🟢 `secoes.py:725-762`
6. Erros de geometria (`ValueError`, `LinAlgError`, `ZeroDivisionError`) viram `ValueError("Perfil ...: dimensoes invalidas (...)")`.
7. Sem despacho → `ValueError("Perfil ... nao reconhecido (tipo X com N dimensoes)")`.

### Motor de parede fina (formados a frio)

1. Poligonal da linha média a partir das dimensões.
2. `arredondar` com rm = ri + t/2 em cada canto (8 segmentos).
3. `parede_fina`: A, centroide, Iyy, Izz, Iyz por integral exata; J aberto ou de Bredt.
4. Uma única cadeia aberta → coordenada setorial: centro de cisalhamento e Cw. Senão, CC no centroide e Cw do construtor.
5. `_finalizar`: eixos principais, W pelas fibras extremas (linha média ± t/2), r e r0 = √(ry² + rz² + y0² + z0²).

## Fluxos Alternativos

- **Arquivo de perfis do usuário ausente ou corrompido:** `perfis_usuario()` devolve `{}` sem aviso. 🟢
- **`catalogo.json` alterado em disco:** só vale após reiniciar o processo (cache global). 🟢 Se `/api/recarregar` limpa o cache: conferir na unit `servidor-http`. 🟡
- **IE com mais de 4 números:** usa só os 4 primeiros. 🟢 `secoes.py:752`

## Dependências

- `calcmetal.modelo.Secao`. 🟢
- `numpy` (álgebra, `LinAlgError`). 🟢
- `json`, `os`, `re`, `math`. 🟢
- Consumidores: `arquivo.de_dict`, interface (editor de perfis via servidor), MCP, `dimensionamento` (atributos dos compostos), `fsm` (geometria). 🟢

## Decisões de Design Identificadas

| Decisão | Evidência no código | Confiança |
|---------|---------------------|-----------|
| Parede fina com cantos arredondados (NBR 6355) em vez de tabela fixa | `secoes.py:24-25,33-139` | 🟢 |
| Catálogo prevalece sobre o cálculo sem raios para laminados | `secoes.py:511-544` | 🟢 |
| Perfis do usuário têm precedência sobre o catálogo | `secoes.py:695` | 🟢 |
| Duas convenções para o afastamento (E total no editor, `e` livre no nome) | `secoes.py:598-604,705-712` | 🟢 |
| Norma escolhida pelo tipo de seção (ADR-004): o `tipo` alimenta o dimensionamento | ADR-004 | 🟢 |

## Estado Interno

- `_CATALOGO`: cache global do catálogo, preenchido na primeira chamada. 🟢
- Sem cache para perfis do usuário. 🟢

## Observabilidade

Sem log. `Secao.fonte` registra a origem: "perfil do usuario · ...", "catalogo (...)", "calculado (parede fina)", "calculado (soldado, exato)", "calculado (sem raios)". 🟢

## Riscos e Lacunas

- 🔴 `perfis_usuario.json` é gravado sem escrita atômica. Uma falha no meio corrompe o arquivo, e a leitura devolve `{}` em silêncio: todos os perfis do usuário somem sem aviso. Ver `questions.md`.
- 🟡 Cada `por_nome` lê o disco (perfis do usuário). Em modelos grandes, isso repete leituras. Hoje sem impacto relatado.
- 🟡 As duas convenções de afastamento (RN-13, RN-14) podem confundir quem edita o JSON à mão.
