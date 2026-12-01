# Ações e Combinações, Design Técnico

> Unit `acoes` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Interface

| Símbolo | Assinatura | Retorno | Observação |
|---------|-----------|---------|------------|
| `GAMA_G` | `dict[str, (float, float)]` | — | (desfavorável, favorável) `acoes.py:20` |
| `GAMA_Q` | `dict[str, float]` | — | ausente → 1,5 `acoes.py:32` |
| `PSI` | `dict[str, (ψ0, ψ1, ψ2)]` | — | `acoes.py:33` |
| `ErroAcoes` | `Exception` | — | erro de classificação `acoes.py:48` |
| `_info` | `(nome, d: dict)` | `{nome, perm: True, gd, gf}` ou `{nome, perm: False, gq, psi, grupo, cat}` | `acoes.py:52` |
| `_fmt` | `(f: dict)` | str | `"1.25*PP + 1.5*SC"` na ordem do dict, sem zeros `acoes.py:69` |
| `chave` | `(f: dict)` | str | ordenada, sem `_*`, sem zeros, `float(v):g` `acoes.py:73` |
| `gerar` | `(casos: dict[str, dict])` | `{nome: {'tipo', 'fatores', 'descricao'}}` | `acoes.py:78` |

`tipo` ∈ {`ELU`, `ELS_rara`, `ELS_freq`, `ELS_qp`}. 🟢

### Formato no JSON do modelo 🟢

```json
"acoes": {
  "PP": {"natureza": "permanente", "categoria": "metalica"},
  "CP": {"natureza": "permanente", "categoria": "geral", "gama": [1.4, 1.0]},
  "SC": {"natureza": "variavel", "categoria": "cobertura"},
  "PR1": {"natureza": "variavel", "categoria": "viga_rolamento", "grupo": "PONTE"},
  "X": {"natureza": "variavel", "categoria": "especial", "psi": [0.7, 0.5, 0.3], "gama": 1.4}
},
"gerar_combinacoes": true,
"combinacoes_desativadas": ["1.25*PP + 1.5*SC"],
"combinacoes": {"ELU_manual": {"_tipo": "ELU", "PP": 1.25, "SC": 1.5}}
```
Casos de vento (`vento.py`) e de cargas móveis (`moveis.py`) entram em `m.acoes` na leitura, com `grupo` próprio; o vento VLOC traz também `local: true`, que esta unit ignora e a análise usa. 🟢 `arquivo.py:82-92`, `vento.py:505`

## Fluxo Principal

### `gerar` 🟢 `acoes.py:78-136`
1. Classifica todos os casos com `_info` (erro interrompe).
2. Separa permanentes G e variáveis Q; agrupa Q por `grupo`, preservando a ordem.
3. `add(tipo, fat)`: arredonda a 6 casas, tira zeros, descarta vazio e repetido (chave interna = tipo + fatores ordenados).
4. `secundarios(q1)`: `[()]` + produto cartesiano dos outros grupos (um caso de cada).
5. ELU: sem Q → só G desfavoráveis. Para cada q1 e cada escolha de secundárias: G·γd + q1·γq + Σ qj·γq·ψ0. Se q1 é vento: G·γf + q1·γq.
6. ELS: sem Q → só G. Para cada q1 e escolha: rara (q1·1,0; qj·ψ1) e frequente (q1·ψ1; qj·ψ2).
7. ELS_qp: para cada escolha de um caso por grupo (todos os grupos): G + Σ q·ψ2.
8. Numera por tipo (`ELU01`…) e monta a descrição.

### Leitura do arquivo e desativação 🟢 `arquivo.py:81-124`
1. `m.acoes` = `acoes` do JSON + cargas móveis + casos de vento.
2. Combinações manuais validadas contra os casos existentes.
3. `gerar_combinacoes` verdadeiro → `Modelo.gerar_combinacoes` (`true`: substitui tudo; `"ELS"`: só ELS).
4. Remove as automáticas cuja `chave` está em `combinacoes_desativadas` (com `"ELS"`, só as não manuais).
5. Sem ELU restante → `ValueError`.

### Editor da interface 🟢 `servidor.py:161-171`, `web/app.js:135-197`
1. `api_combinacoes` gera as automáticas num modelo temporário sem desativações e devolve `{casos, auto: [{nome, tipo, fatores, chave, ativa}]}`.
2. A tabela marca/desmarca por `chave` e grava `combinacoes_desativadas` (lista vazia → campo removido).
3. A conversão em manuais (`app.js:189-197`) copia as automáticas ativas para `combinacoes` com `_tipo` e desliga `gerar_combinacoes`.

## Fluxos Alternativos

- **Categoria livre com `psi`:** aceita; γq = `gama` ou 1,5. Não gera a combinação de sucção mesmo que seja vento (RN-15). 🟢
- **Permanente `indireta` na sucção:** γf = 0 → o caso sai da combinação. 🟢 `acoes.py:28,89`
- **Vento com ψ2 = 0 no ELS_qp:** o fator zero sai e as combinações iguais são fundidas. 🟢 `acoes.py:89-92`
- **`gama` de permanente escalar ou `psi` com menos de 3 valores:** erro do Python (`TypeError`/`IndexError`), não `ErroAcoes`. 🟢 `acoes.py:58-59,63-65` [Revisor 2026-11-30: 🟡→🟢] (ver Q-02)

## Dependências

- `itertools.product`. 🟢
- Consumidores: `Modelo.gerar_combinacoes` (`modelo.py:166`), `arquivo.de_dict` (`chave`), `servidor.api_combinacoes` (`chave`), `calcular.py` (captura `ErroAcoes`). 🟢
- Produtores de casos classificados: `vento.aplicar_portico` / `aplicar_paineis`, `moveis`, `geradores` (modelos prontos com `acoes`). 🟢

## Decisões de Design Identificadas

| Decisão | Evidência no código | Confiança |
|---------|---------------------|-----------|
| Exclusividade por `grupo`, padrão = nome do caso (ADR-006) | `acoes.py:65,83-96` | 🟢 |
| Identidade da combinação pela expressão, não pelo nome (ADR-006) | `acoes.py:73-75`, `arquivo.py:112-118` | 🟢 |
| Sucção só com vento principal e sem secundárias | `acoes.py:108-111` | 🟢 |
| Coeficientes da edição de 2024 da NBR 8800 (ADR-007) | `acoes.py:2,18-19` | 🟢 |
| Sem combinações especiais/excepcionais nem de construção | ausência em `acoes.py` | 🟢 |

## Estado Interno

Nenhum. Funções puras sobre o dict de casos; tabelas constantes de módulo. 🟢

## Observabilidade

Sem log. A `descricao` de cada combinação aparece no relatório e no editor. Erros sobem como `ErroAcoes`, exibidos pelo `calcular.py` e pelo servidor. 🟢

## Riscos e Lacunas

- 🟡 RN-13 e RN-14 (sem permanente parcialmente favorável; sem subconjuntos de secundárias): casos em que uma secundária alivia exigem combinação manual. Limitação aceita implicitamente.
- 🟡 `truncada` com ψ de cobertura por padrão; o código pede conferência.
- 🟡 `gerar_combinacoes: true` descarta as combinações manuais do JSON em silêncio. Ver Q-01.
- 🟡 Erros de tipo em `gama`/`psi` saem como exceção genérica. Ver Q-02.
- 🟡 Crescimento combinatório: com vários grupos de cargas móveis e de vento, o número de ELU cresce com o produto dos tamanhos dos grupos (até 80 posições por sentido em `moveis.py`); sem limite nem aviso.
- 🟢 Correção 5 (bloco `ponte` com impacto e forças horizontais como variantes no mesmo grupo) usa esta unit sem mudá-la: as variantes entram como casos do mesmo `grupo`.
