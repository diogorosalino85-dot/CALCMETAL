# Modelo e Arquivo, Design Técnico

> Unit `modelo-e-arquivo` · Reversa (Redator) · 2026-11-29
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Interface

### Funções e métodos

| Símbolo | Assinatura | Retorno | Observação |
|---------|-----------|---------|------------|
| `arquivo.carregar` | `(caminho)` | `Modelo` | abre com `utf-8-sig` e chama `de_dict` 🟢 `arquivo.py:18` |
| `arquivo.de_dict` | `(d: dict)` | `Modelo` | pipeline completo; lança `ValueError`, `ErroAcoes`, `KeyError` 🟢 `arquivo.py:24` |
| `arquivo._b6` | `(v: str \| list, tabela)` | `Bool6` | nome → tabela (minúsculas); lista → tupla de bool 🟢 `arquivo.py:12` |
| `Modelo.no` | `(id, x, y, z, apoio=LIVRE, molas=0×6)` | `No` | 🟢 `modelo.py:142` |
| `Modelo.barra` | `(id, ni, nf, secao, material='Aco', beta=0, lib_i, lib_f)` | `Barra` | 🟢 `modelo.py:145` |
| `Modelo.secao` | `(nome, A, Iy, Iz, J)` | `Secao` | 🟢 `modelo.py:149` |
| `Modelo.carga_no` | `(caso, no, Fx..Mz=0)` | — | 🟢 `modelo.py:152` |
| `Modelo.carga_barra` | `(caso, barra, qi, qf=None, sistema='global', a=None, b=None)` | — | 🟢 `modelo.py:155` |
| `Modelo.carga_pontual` | `(caso, barra, a, F, sistema='global')` | — | 🟢 `modelo.py:159` |
| `Modelo.combinacao` | `(nome, tipo='ELU', **fatores)` | — | 🟢 `modelo.py:162` |
| `Modelo.gerar_combinacoes` | `(somente=None \| 'ELS')` | — | chama `acoes.gerar` 🟢 `modelo.py:166` |
| `Modelo.casos` | property | `list[str]` | PP primeiro, depois ordem de aparição 🟢 `modelo.py:185` |
| `Modelo.validar` | `()` | `list[str]` | lista vazia = válido 🟢 `modelo.py:195` |
| `Secao.peso` | property | `float` kN/m | RN-03 🟢 `modelo.py:64` |
| `materiais.material` | `(nome: str)` | `Material` | `ValueError` se não cadastrado 🟢 `materiais.py:15` |

### Constantes

| Nome | Valor (ux, uy, uz, rx, ry, rz) | Chave JSON |
|------|-------------------------------|------------|
| `LIVRE` | todos `False` | `"livre"`, `"nenhuma"` |
| `ENGASTE` | todos `True` | `"engaste"` |
| `ARTICULADO` | translações `True` | `"articulado"` |
| (sem nome) | só uz `True` | `"rolete_z"` |
| `ROTULA` | ry e rz `True` (libera My, Mz) | `"rotula"` |

🟢 `modelo.py:22-25`, `arquivo.py:7-9`. Em `lib_i`/`lib_f` a ordem dos 6 é (N, Vy, Vz, T, My, Mz). 🟢 `modelo.py:89`

### Formato de entrada

Esquema completo em `data-dictionary.md` → "Formato JSON do modelo". Obrigatórios: `nos` e `barras`. Cada nó exige `id, x, y, z`; cada barra exige `id, ni, nf, secao`. Falta de chave obrigatória gera `KeyError` sem mensagem amigável. 🟢 `arquivo.py:34,42`

## Fluxo Principal (`de_dict`)

A ordem é contrato: cada etapa depende da anterior. 🟢 `arquivo.py:24-120`

1. Cria `Modelo()` (já com `materiais = {'Aco': Material()}`).
2. `caso_peso_proprio = d.get('peso_proprio', 'PP')`.
3. `materiais`: cada entrada vira `Material(nome, **floats)`; os valores entram como estão, já em unidades internas (kN/m²). 🟢 `arquivo.py:27-28`
4. `secoes`: `"auto"`/`null` → `secoes.por_nome(nome)`; senão `Modelo.secao(nome, A, Iy, Iz, J)`.
5. `nos`: apoio por `_b6(..., APOIOS)`, `molas` como tupla de 6, `travado` → `travados`.
6. `barras`, para cada uma:
   1. seção ausente → `por_nome`; se o nome não foi declarado e é suspeito (`secoes.nome_suspeito`), guarda para aviso;
   2. material = `b.material` ou `material_padrao` (padrão `"Aco"`); se não está em `m.materiais`, busca em `ACOS`;
   3. cria a barra; `dim = {**flambagem_padrao, **flambagem}`; copia `funcao`, `limite_flecha`, `so_tracao`.
7. `cargas_nodais` (Fx..Mz com padrão 0), `cargas_barras` (`q`, `qf`, `sistema`, `a`, `b`), `cargas_pontuais` (`a`, `F`, `sistema`). Campo `barra` em lista replica a carga.
8. Se `cargas_moveis` não vazio: `moveis.aplicar(m, d)` (ver unit `cargas`).
9. Monta `avisos_perfis` (até 12 ids de barra por perfil, dimensões em mm).
10. `paineis.aplicar(m, d)` (sempre chamado; trata ausência de painéis).
11. `acoes = d.acoes` + `acoes_moveis`; `opcoes_analise = d.analise`.
12. Se existe `vento`: `modo == "paineis"` → `vento.aplicar_paineis(m, vento, paineis, camadas)`; senão `vento.aplicar_portico(m, vento)`. Guarda `info_vento` e junta os casos em `acoes`.
13. Combinações do usuário, filtradas pelos casos existentes (RN-11, RN-12).
14. `gerar_combinacoes` (RN-13) e desativações por expressão (RN-14, RN-15).
15. Devolve o modelo. Não chama `validar()`: quem consome (análise, servidor) valida. 🟢

## Fluxos Alternativos

- **Aço desconhecido:** `materiais.material` lança `ValueError("Aco \"X\" nao cadastrado. Opcoes: ...")` durante a leitura. 🟢 `materiais.py:20`
- **Seção com nome irreconhecível:** o erro vem de `secoes.por_nome` (ver unit `secoes`). 🟢
- **Caso sem classificação:** `gerar_combinacoes` lança `ErroAcoes` com os casos faltando. Sem `gerar_combinacoes`, não há erro na leitura. 🟢 `modelo.py:173-175`
- **Desativações sem `gerar_combinacoes`:** `combinacoes_desativadas` é ignorado. 🟢 `arquivo.py:110`
- **`gerar_combinacoes: "ELS"`:** as manuais ficam (inclusive ELU manuais) e só as automáticas desativadas saem. 🟢 `arquivo.py:116`

## Dependências

- `calcmetal.secoes`: `por_nome`, `nome_suspeito` (resolução de perfis). 🟢
- `calcmetal.materiais`: tabela `ACOS`. 🟢
- `calcmetal.moveis`: `aplicar` (trem-tipo). 🟢
- `calcmetal.paineis`: `aplicar` (cargas de área). 🟢
- `calcmetal.vento`: `aplicar_paineis`, `aplicar_portico`. 🟢
- `calcmetal.acoes`: `gerar`, `chave`, `ErroAcoes`. 🟢

## Decisões de Design Identificadas

| Decisão | Evidência no código | Confiança |
|---------|---------------------|-----------|
| JSON único, unidades internas fixas kN/m/rad (ADR-002) | `modelo.py:4`, `arquivo.py:1` | 🟢 |
| Pré-processadores aplicados na leitura, não na análise: o `Modelo` já sai com cargas lineares e casos de vento | `arquivo.py:65-93` | 🟢 |
| Combinações identificadas pela expressão, para sobreviverem a renomeação | `arquivo.py:114-117` | 🟢 |
| Casos órfãos em combinação manual viram aviso, não erro | comentário em `arquivo.py:94-95` | 🟢 |
| Atributos de aviso criados dinamicamente fora do dataclass | `arquivo.py:73,97`; `moveis` | 🟢 |
| Seção pelo nome como caminho padrão (catálogo + paramétrico) | `arquivo.py:30,42-45` | 🟢 |

## Estado Interno

`Modelo` é um contêiner mutável sem invariantes garantidas entre chamadas. Campos dinâmicos (`avisos_perfis`, `avisos_combinacoes`, `acoes_moveis`) só existem depois de `de_dict` ou `moveis.aplicar`. Quem consome deve usar `getattr(m, campo, padrão)`. 🟢

## Observabilidade

Não há log. Os avisos ficam em `m.avisos_perfis` e `m.avisos_combinacoes`; o servidor e o relatório os exibem. 🟢

## Riscos e Lacunas

- 🟡 A validação "material inexistente" (`modelo.py:206`) nunca dispara para modelos vindos de JSON, porque `de_dict` busca na tabela ou lança `ValueError` antes. Só vale para modelos montados por código.
- 🟡 A seção declarada com A, Iy, Iz, J explícitos fica sem `Wy`, `Wz`, `ry`, `rz`, `tipo`. O dimensionamento dessa barra pode falhar ou ser pulado. Conferir na unit `dimensionamento`.
- 🟡 Chaves obrigatórias ausentes (`nos`, `barras`, `id`...) geram `KeyError` cru. A interface e o MCP mostram a mensagem sem contexto.
- 🟡 `materiais` do JSON não converte unidades. Um usuário que escreva fy em MPa obtém fy mil vezes menor sem aviso.
