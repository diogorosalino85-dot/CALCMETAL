# Importação do mCalcLSF, Design Técnico

> Unit `importacao` · Reversa (Redator) · 2026-11-30 · unit enxuta (sem `tasks.md`)
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Arquitetura

```
mCalcLSF (instalação e projetos do usuário)
  ├─ projeto.lsf (TEXT4, cp1252) ──► ../lsf_reader.parse ──► importar_lsf.importar ──► modelo JSON + avisos
  │                                                             ▲             │
  │   %APPDATA%\Stabile64\Lsf1\Lsf.mru ──► servidor._lsf_recentes │             ├─► CLI: <arq>_calcmetal.json
  │                                          interface ──POST /api/importar_lsf ┘   (servidor._caminho_lsf)
  │
  └─ Perfis/Listas/Perfis.vis + Perfis.geo ──► importar_catalogo_mcalc.main ──► calcmetal/dados/catalogo.json (sobrescrita)
```

Sem estado. Cada chamada lê o arquivo e devolve um dicionário novo. 🟢

## Formato `TEXT4` 🟢 `lsf_reader.py`

Obtido por engenharia reversa do mCalcLSF 1.0.117.2235. Linha 1 `TEXT4`, linha 2 assinatura, depois pares `<código>\n<valor>`:

| Código | Significado |
|---|---|
| 1, 2 | char/bool, int → `int` |
| 3 | double → `float` |
| 4 | string cp1252 |
| 5 / 7 | abre / fecha bloco |
| 6 / 8 | abre / fecha entidade |
| 9 | blob `S=<bytes> L=<linhas>` + N linhas base64 (não decodificado) |
| 255 | fim |

- `tokens(path)`: gerador de `(código, valor)`.
- `parse(path)`: árvore com pilha; devolve `{nome_bloco: nó}` do primeiro nível (`nó['valores']` = lista plana de valores).
- `_pairs(bloco, nome)`: lista `(ent, valores)` juntando cada entidade `nome` com a `Entidade` que a precede (metadados `[ver, id, ?, layer?, ?, visivel, id_tempo]`).

## Fluxo de `importar(caminho)` 🟢 `importar_lsf.py:68-170`

1. `b = parse(caminho)`; `nos_ent = _pairs(b['LSF2Pontos'], 'Ponto')`; `lin_ent = _pairs(b['LSF2Linhas'], 'Linha')`. Bloco obrigatório ausente → `KeyError`.
2. Unidade: `256 not in b['Dados']['valores']` → aviso.
3. Hipóteses: strings de `LSF2Estados`; `pp_nome` de `LSF2PesoProprio` (padrão `Peso-Próprio`); `nest = LSF2Combinacoes.valores[3]` (ou `len(estados)+1`); completa `estados` com `pp_nome` até `nest`.
4. Aço: `LSF2LSFDATA` → dicionário de strings `chave=valor`; `CFG_aco` validado contra `ACOS` sem caixa.
5. Perfis: `dim = LSF2Dimensionamento.valores`; lê `dim[3], dim[17], …` enquanto for string.
6. Nós (enumerados, id = posição + 1):
   - `x, y, z = v[1], v[2], v[3]` (6 casas).
   - `rest = v[5:17]`; `apoio[j] = bool(round(rest[2j]))`; `molas[j] = 0` se restrito, senão `round(rest[2j+1] × KGF, 9)`.
   - `apoio` gravado só se algum GL restrito; `molas` só se alguma não nula (+ aviso por nó).
7. Barras (id = posição + 1): `secao = perfis[idx]` ou `'DEFINIR'`; `material = aco`; cada nome novo passa uma vez por `S.por_nome` (aviso no `ValueError`). `v[4] == 3` → rótulas e `_tipo: 'trelica'`.
8. Cargas distribuídas (`Distribuida`/`CDistribuida`): `bar, est, q, q2, cod = v[1], v[2], v[5], v[6], v[7]`.
   - `est` fora da lista ou PP → ignora.
   - `cod ∉ {7, 8}` → aviso e ignora.
   - `{caso, barra: bar+1, q: [0, 0, q·KGF]}`; `qf = [0, 0, q2·KGF]` se `q2` não nulo e diferente de `q`.
   - `_inclinada(nos, barras[bar])` → aviso dos códigos 7/8. Um aviso por carga.
9. Cargas concentradas (`Concentradas`/`CConcentrada`): `no, est = v[1], v[2]`; componentes `v[4,5,6,8,9,10] × KGF`, só os não nulos.
10. `acoes = {e: classificar(e)}` só para hipóteses usadas.
11. Combinações: `ler_combinacoes(comb_vals, nest)`; para cada uma, fatores das hipóteses usadas e do PP (`'PP'`), 4 casas.
12. Monta a saída (abaixo). Retorna `(out, avisos)`; `avisos` **não** inclui o aviso fixo de flambagem, `out['avisos_importacao']` inclui.

### `_inclinada(nos, barra, tol=1e-6)` 🟢 `importar_lsf.py:41-47`
`|z(nf) − z(ni)| > tol`. Índice ou chave inválidos → `False`. Pilar (barra vertical) também conta como inclinada.

### `ler_combinacoes(vals, nestados)` 🟡 `importar_lsf.py:50-65`
Layout inferido: `[?, ncomb, ?, nestados, (nome, (ativo, fator, ?, ?) × nestados, 5 campos) × ncomb]`. Fator com `ativo` falso vira 0. Menos de 4 valores → lista vazia.

### `classificar(nome)` 🟢 `importar_lsf.py:27-38`

| Nome (maiúsculas) | natureza | categoria | Extra |
|---|---|---|---|
| começa com `AP` | permanente | `industrializados_adicoes` | `_obs` "gama 1,40 como no mCalcLSF - CONFIRA" |
| começa com `SC` e contém `TELHADO` | variável | `cobertura` | |
| começa com `SC` | variável | `uso_residencial` | `_obs` "CONFIRA psi" |
| `^V\d` | variável | `vento` | `grupo: 'vento'` |
| outros | variável | `uso_comercial` | `_obs` "classificacao padrao - CONFIRA" |

## Saída de `importar()` 🟢

| Campo | Tipo | Valor |
|---|---|---|
| `descricao` | str | `Importado de <nome do arquivo>` |
| `avisos_importacao` | list[str] | avisos + "Comprimentos de flambagem/travamentos NAO importados…" |
| `peso_proprio` | str | `'PP'` |
| `material_padrao` | str | `CFG_aco` ou `ZAR-230` |
| `nos[]` | `{id, x, y, z, apoio?[6], molas?[6]}` | m, kN/m, kN·m/rad |
| `barras[]` | `{id, ni, nf, secao, material, lib_i?, lib_f?, _tipo?}` | |
| `cargas_barras[]` | `{caso, barra, q:[0,0,qz], qf?:[0,0,qz2]}` | kN/m, global |
| `cargas_nodais[]` | `{caso, no, Fx?, Fy?, Fz?, Mx?, My?, Mz?}` | kN, kN·m |
| `acoes{}` | `{natureza, categoria, grupo?, _obs?}` | |
| `combinacoes{}` | `{'mCalc <nome>': {caso: fator, _tipo: 'ELU'}}` | opcional |
| `gerar_combinacoes` | `'ELS'` \| `true` | `'ELS'` se houver combinações importadas |

O modelo é lido depois por `arquivo.de_dict`, que já aceita `qf` (`arquivo.py:62`). 🟢

## Interfaces

### CLI 🟢 `importar_lsf.py:173-183`
`python ferramentas/importar_lsf.py arq.lsf [saida.json]` → grava `<arq>_calcmetal.json` (UTF-8, `indent=1`), imprime contagens, avisos e o caminho. Sem argumento: imprime o docstring e sai com código 1.

### HTTP 🟢 `servidor.py:645-680, 756-757, 851-855`

| Rota | Entrada | Saída |
|---|---|---|
| `GET /api/lsf_recentes` | — | `{ok, arquivos: [caminhos existentes do Lsf.mru]}` |
| `POST /api/importar_lsf` | `{caminho}` | `{ok, modelo, avisos}` |

`_caminho_lsf(caminho)`:
1. String não vazia (aspas externas removidas), senão `ValueError`.
2. `realpath`; extensão `.lsf`; arquivo existe.
3. Aceita se estiver em `_lsf_recentes()`.
4. Senão, aceita se estiver dentro de `USERPROFILE`, da raiz do projeto ou de uma pasta de `CALCMETAL_PASTAS_LSF` (comparação com `os.sep` no fim do prefixo).
5. Senão, `ValueError`. O erro sai no envelope `{ok: false, erro}` do servidor.

A rota faz `sys.path.insert(0, 'ferramentas')` e `import importar_lsf` a cada chamada (o caminho se repete em `sys.path`; o módulo fica em cache). 🟢

## Gerador do catálogo 🟢 `importar_catalogo_mcalc.py` (83 linhas)

`python ferramentas/importar_catalogo_mcalc.py ["C:/Program Files/Stabile/mCalcLSF"]`

| Passo | Detalhe |
|---|---|
| `ler_vis()` | `Perfis/Listas/Perfis.vis` (cp1252); grupos `;NOME`; linhas `nome;dims` ou só dims |
| `ler_geo_whp()` | `Perfis/Listas/Perfis.geo` binário; assinatura `STABILE STPERFIS` (assert); nº de grupos em `0x14`; diretório em `0x30`, 16 bytes por entrada (nome 8, tamanho, offset); grupo `WHP` = registros de 13 doubles (104 bytes) a partir de `offset + 12` |
| `chave(nome)` | maiúsculas, `,` → `.`, `X` → ` X `, espaços únicos |
| Cantoneira `LLM` | nome `LLM a x t`, 2 dims |
| W/HP | `props` casados pelas 4 dims (2 casas): `A` cm² → m²; `Ix → Iy`, `Iy → Iz`; `Wx → Wy`; `Wz = Iy/(bf/2)`; `J`; `Cw` cm⁶ → m⁶; `massa`. `rx, ry` descartados |
| Saída | `{chave: {tipo, dims (mm), origem: 'mCalcLSF <grupo>', props?}}` gravado sobre `calcmetal/dados/catalogo.json` |

## Decisões de Design

| Decisão | Motivo | Confiança |
|---|---|---|
| Cargas 7 e 8 importadas, aviso só em barra inclinada | Recusar as duas zeraria toda carga distribuída; em barra horizontal as duas dão o mesmo resultado | 🟢 (usuário, 2026-11-30, correção 21) |
| PP do mCalcLSF descartado | O CalcMetal gera o próprio PP pelas seções | 🟢 |
| Classificação sempre com "CONFIRA" | Nomes livres no mCalcLSF; heurística por prefixo | 🟢 |
| Combinações importadas só como ELU, ELS automáticas | O mCalcLSF não marca o tipo; o CalcMetal gera as ELS | 🟡 |
| Catálogo regenerado por sobrescrita | Fonte única = instalação do mCalcLSF | 🟢 |
| Leitor fora do projeto (`../lsf_reader.py`) | Criado antes do CalcMetal, compartilhado em `Desktop/CALC` | 🟡 |

## Dívidas Técnicas

| # | Item | Confiança |
|---|---|---|
| DT-IMP-1 | Diferença entre códigos 7 e 8 não confirmada (só um `.lsf` de teste resolve) | 🔴 |
| DT-IMP-2 | Associação perfil ↔ barra e nó ↔ índice por posição; divergência de ordem troca perfis sem aviso | 🟡 |
| DT-IMP-3 | Layout de `LSF2Combinacoes` e índices de `CConcentrada` inferidos | 🟡 |
| DT-IMP-4 | `lsf_reader.py` fora do projeto | 🟢 |
| DT-IMP-5 | Catálogo apaga perfis adicionados à mão | 🟢 |
| DT-IMP-6 | Sem testes do leitor, do catálogo, das cargas concentradas e das combinações (`_caminho_lsf` tem teste em `tests/test_servidor_seguranca.py:114`) | 🟢 |
