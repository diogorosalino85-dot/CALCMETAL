# Ações e Combinações

> Unit `acoes` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA
> Fontes: `calcmetal/acoes.py`; integração em `calcmetal/modelo.py:166-182`, `calcmetal/arquivo.py:81-124`, `servidor.py:161-171`, `web/app.js:135-197`; ver `code-analysis.md` (módulo `acoes`), `domain.md` (RN-ACO-01 a 08), `flowcharts/acoes.md`, ADR-006.

## Visão Geral

Classifica cada caso de carga como permanente ou variável, com os coeficientes γ e ψ da NBR 8681:2003 / NBR 8800:2024 (Tabelas 1 e 2), e gera as combinações normais: ELU e ELS rara, frequente e quase permanente. Casos do mesmo grupo nunca entram juntos. Cada combinação tem uma chave estável (a expressão) que identifica as combinações desativadas pelo usuário. 🟢

## Responsabilidades

- Guardar as tabelas de γg, γq e ψ. 🟢 `acoes.py:18-45`
- Validar e classificar um caso (`_info`). 🟢 `acoes.py:52-66`
- Gerar as combinações ELU e ELS com grupos exclusivos e sem repetição (`gerar`). 🟢 `acoes.py:78-136`
- Gerar a chave estável da combinação (`chave`). 🟢 `acoes.py:73-75`
- Formatar a descrição legível (`_fmt`). 🟢 `acoes.py:69-70`

## Regras de Negócio

### Classificação
- RN-01: caso permanente: `{"natureza": "permanente", "categoria": <GAMA_G>, "gama"?: [desf, fav]}`. Categoria fora de `GAMA_G` → `ErroAcoes` com a lista de opções. `gama` informado substitui o da tabela. 🟢 `acoes.py:55-59`
- RN-02: caso variável: `{"natureza": "variavel", "categoria": <PSI>, "grupo"?: str, "psi"?: [ψ0, ψ1, ψ2], "gama"?: γq}`. Categoria fora de `PSI` só é aceita com `psi` explícito. γq = `gama` ou `GAMA_Q[categoria]` ou 1,5. 🟢 `acoes.py:60-65`
- RN-03: natureza diferente de `permanente`/`variavel` → `ErroAcoes` "natureza deve ser...". Natureza e categoria comparadas em minúsculas. 🟢 `acoes.py:53-54,66`
- RN-04: `grupo` padrão = nome do próprio caso. Casos do mesmo grupo são mutuamente exclusivos. 🟢 `acoes.py:65,83-85` (ADR-006)
- RN-05: os casos de vento gerados pelo módulo `vento` vêm com `grupo = "vento"` (todas as direções e os VLOC exclusivos entre si). As cargas móveis usam `grupo` = nome da carga móvel (posições exclusivas). 🟢 `vento.py:271,477,505`, `moveis.py:145-146` [Revisor: linha atualizada]

### Coeficientes (conferidos com a imagem da Tabela 1 em 2026-11-17) 🟢 `acoes.py:18-45`

| Permanente (`GAMA_G`) | γ desfavorável | γ favorável |
|-----------------------|----------------|-------------|
| `metalica` | 1,25 | 1,0 |
| `pre_moldada`, `industrializados` | 1,30 | 1,0 |
| `moldada_local`, `agrupadas` | 1,35 | 1,0 |
| `industrializados_adicoes` | 1,40 | 1,0 |
| `geral` | 1,50 | 1,0 |
| `indireta` | 1,20 | 0,0 |

γq (`GAMA_Q`): `vento` 1,4; `temperatura` 1,2; `temperatura_equipamentos` 1,5; `truncada` 1,2; demais 1,5.

| Variável (`PSI`) | ψ0 | ψ1 | ψ2 |
|------------------|----|----|----|
| `uso_residencial` | 0,5 | 0,4 | 0,3 |
| `uso_comercial` | 0,7 | 0,6 | 0,4 |
| `deposito`, `cobertura` | 0,8 | 0,7 | 0,6 |
| `vento` | 0,6 | 0,3 | 0,0 |
| `temperatura`, `temperatura_equipamentos` | 0,6 | 0,5 | 0,3 |
| `truncada` | 0,8 | 0,7 | 0,6 🟡 (o código pede para conferir e informar `psi`) |
| `passarela` | 0,6 | 0,4 | 0,3 |
| `viga_rolamento` | 1,0 | 0,8 | 0,5 |
| `ponte_rolante_pilares` | 0,7 | 0,6 | 0,4 |

### Geração
- RN-06: ELU = Σγg·G + γq1·Q1 + Σγqj·ψ0j·Qj. Para cada variável Q1 como principal: uma combinação sem secundárias e uma para cada escolha de **um caso de cada um dos outros grupos** (produto cartesiano). 🟢 `acoes.py:94-107`
- RN-07: Q1 de categoria `vento`: combinação extra com todas as permanentes com γ favorável e o vento com γq, sem secundárias (sucção). 🟢 `acoes.py:108-111`
- RN-08: sem variáveis: ELU só com as permanentes desfavoráveis; ELS_rara só com as permanentes (1,0). 🟢 `acoes.py:99-100,114-115`
- RN-09: ELS_rara = ΣG + Q1 + Σψ1j·Qj; ELS_freq = ΣG + ψ1·Q1 + Σψ2j·Qj; mesmas escolhas de secundárias do ELU. 🟢 `acoes.py:116-125`
- RN-10: ELS_qp = ΣG + Σψ2j·Qj, uma combinação para cada escolha de um caso de cada grupo; sem variáveis, só ΣG. 🟢 `acoes.py:126-130`
- RN-11: fatores arredondados a 6 casas; fatores com |v| ≤ 10⁻¹² saem; combinação vazia não entra; combinação repetida (mesmo tipo e mesmos fatores) é descartada. 🟢 `acoes.py:88-92`
- RN-12: nomes `ELU01`, `ELU02`, …, `ELS_rara01`, `ELS_freq01`, `ELS_qp01` pela ordem de geração, contados por tipo. Saída `{nome: {tipo, fatores, descricao}}`. 🟢 `acoes.py:132-136`
- RN-13: permanentes entram todas desfavoráveis ou todas favoráveis (esta só com vento principal). Não há permanente parcialmente favorável nem permanente favorável com outra variável principal. 🟡 `acoes.py:103,109` (limitação aceita implicitamente, RN-ACO-07)
- RN-14: secundárias entram como "nenhuma" ou "uma de cada outro grupo"; subconjuntos de grupos não são gerados. 🟢 `acoes.py:94-96` (RN-ACO-07) [Revisor 2026-11-30: 🟡→🟢]
- RN-15: a categoria `vento` dispara a combinação favorável pelo nome da categoria; um caso de vento com categoria livre e `psi` explícito não ganha essa combinação. 🟢 `acoes.py:108` (`if q1['cat'] == 'vento'`) [Revisor 2026-11-30: 🟡→🟢]

### Chave e desativação
- RN-16: `chave(f)` = termos `"<fator:g>*<caso>"` em ordem alfabética do caso, unidos por `" + "`, sem chaves que começam com `_` e sem fatores nulos. Ex.: `"1.25*CP + 1.5*SC"`. Independe do nome e da ordem. 🟢 `acoes.py:73-75`
- RN-17: `combinacoes_desativadas` guarda chaves; após gerar, as combinações automáticas com chave desativada são removidas. Se nenhuma ELU sobrar → `ValueError` "Todas as combinações ELU foram desativadas...". 🟢 `arquivo.py:108-122` (RN-ACO-08)

### Integração com o modelo
- RN-18: `Modelo.gerar_combinacoes`: o caso de peso próprio sem classificação recebe `permanente/metalica`; caso do modelo sem classificação → `ErroAcoes` "Classifique os casos em \"acoes\" (natureza/categoria): …". Só os casos com carga no modelo entram em `gerar`. 🟢 `modelo.py:166-182`
- RN-19: `gerar_combinacoes: true` apaga todas as combinações (inclusive as manuais lidas do JSON) e gera ELU e ELS; `gerar_combinacoes: "ELS"` mantém as manuais e acrescenta só as ELS. 🟢 `modelo.py:176-182`, `arquivo.py:108-111` (ver Q-01)
- RN-20: combinação manual com caso inexistente: o fator sai com aviso em `avisos_combinacoes`; se ficar vazia, é descartada. `_tipo` padrão: `ELS_rara` se o nome começa com "ELS", senão `ELU`. 🟢 `arquivo.py:94-106`

## Requisitos Funcionais

| ID | Requisito | Prioridade | Critério de Aceite |
|----|-----------|-----------|-------------------|
| RF-01 | Classificar casos com as tabelas de γ e ψ | Must | `cobertura` → γq 1,5, ψ (0,8; 0,7; 0,6) |
| RF-02 | Recusar classificação inválida com mensagem que lista as opções | Must | `test_classificacao_obrigatoria` |
| RF-03 | Gerar ELU com principal e secundárias por grupo | Must | `{'PP': 1.25, 'SC': 1.5, 'V': 0.84}` e `{'PP': 1.25, 'V': 1.4, 'SC': 1.2}` presentes (`test_combinacoes_basicas`) |
| RF-04 | Combinação de sucção com permanentes favoráveis | Must | `{'PP': 1.0, 'V': 1.4}` presente |
| RF-05 | Grupos exclusivos | Must | `test_grupo_exclusivo`: V1 e V2 nunca juntos |
| RF-06 | Gerar ELS rara, frequente e quase permanente | Must | qp = `[{'PP': 1.0, 'SC': 0.6}]` no caso PP + SC + V |
| RF-07 | Eliminar combinações repetidas e fatores nulos | Must | Vento com ψ2 = 0 não aparece no ELS_qp |
| RF-08 | Chave estável e desativação por chave | Must | Acrescentar um caso muda os nomes, mas as combinações desativadas continuam desativadas |
| RF-09 | Aceitar γ e ψ explícitos por caso | Should | `{"natureza": "variavel", "categoria": "x", "psi": [0.7, 0.5, 0.3]}` aceito com γq 1,5 |
| RF-10 | Gerar só as ELS mantendo as ELU manuais | Should | `gerar_combinacoes: "ELS"` preserva as manuais |

## Requisitos Não Funcionais

| Tipo | Requisito inferido | Evidência no código | Confiança |
|------|--------------------|---------------------|-----------|
| Desempenho | Número de combinações cresce com o produto do tamanho dos grupos (cada principal × produto dos outros grupos) | `acoes.py:94-96,126` | 🟢 |
| Determinismo | Ordem de geração segue a ordem dos casos no dict; mesmos casos → mesmos nomes | `acoes.py:80-85,132-135` | 🟢 |

## Critérios de Aceitação

```gherkin
Dado os casos PP (permanente, metalica), SC (variavel, cobertura) e V (variavel, vento)
Quando gerar é chamado
Então ELU contém {PP: 1.25, SC: 1.5}, {PP: 1.25, SC: 1.5, V: 0.84}, {PP: 1.25, V: 1.4, SC: 1.2} e {PP: 1.0, V: 1.4}
E ELS_rara contém {PP: 1.0, SC: 1.0, V: 0.3}
E ELS_qp é exatamente [{PP: 1.0, SC: 0.6}]

Dado dois ventos V1 e V2 no grupo "vento"
Quando gerar é chamado
Então nenhuma combinação contém V1 e V2 juntos

Dado um caso {"natureza": "variavel", "categoria": "inexistente"} sem psi
Quando gerar é chamado
Então ErroAcoes "Caso X: categoria variavel \"inexistente\" invalida. Opcoes: uso_residencial, ..."

Dado um caso {"natureza": "acidental"}
Quando gerar é chamado
Então ErroAcoes "Caso X: natureza deve ser \"permanente\" ou \"variavel\""

Dado um modelo com combinacoes_desativadas = ["1.25*PP + 1.5*SC"]
Quando um caso novo é acrescentado e o arquivo é lido de novo
Então a combinação com essa chave continua fora, mesmo com outro nome

Dado todas as chaves ELU em combinacoes_desativadas
Quando o arquivo é lido
Então ValueError "Todas as combinações ELU foram desativadas: reative pelo menos uma na aba Ações."

Dado um modelo com caso "SC" com cargas e sem classificação em "acoes"
Quando gerar_combinacoes é chamado
Então ErroAcoes "Classifique os casos em \"acoes\" (natureza/categoria): SC"
```

## Prioridade (MoSCoW)

| Requisito | MoSCoW | Justificativa |
|-----------|--------|---------------|
| Classificação e tabelas (RF-01, RF-02) | Must | Toda análise com combinações automáticas depende delas |
| Geração ELU/ELS, grupos, sucção (RF-03 a RF-07) | Must | Base das envoltórias e do dimensionamento |
| Chave e desativação (RF-08) | Must | Editor de combinações da interface |
| γ/ψ explícitos (RF-09) | Should | Alternativa às categorias da tabela |
| Só ELS (RF-10) | Should | Modo usado com ELU manuais |

## Rastreabilidade de Código

| Arquivo | Função / Classe | Cobertura |
|---------|-----------------|-----------|
| `calcmetal/acoes.py` | `GAMA_G`, `GAMA_Q`, `PSI`, `ErroAcoes`, `_info`, `_fmt`, `chave`, `gerar` | 🟢 |
| `calcmetal/modelo.py` | `Modelo.gerar_combinacoes`, `Modelo.combinacao` | 🟢 (integração) |
| `calcmetal/arquivo.py` | leitura de `acoes`, `combinacoes`, `gerar_combinacoes`, `combinacoes_desativadas` | 🟢 (integração; spec principal em `modelo-e-arquivo`) |
| `servidor.py` | `api_combinacoes` | 🟢 (integração; spec principal em `servidor-http`) |
