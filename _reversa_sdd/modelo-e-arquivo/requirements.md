# Modelo e Arquivo

> Unit `modelo-e-arquivo` · Reversa (Redator) · 2026-11-29
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA
> Fontes: `calcmetal/modelo.py`, `calcmetal/arquivo.py`, `calcmetal/materiais.py`; ver também `code-analysis.md` (módulo `modelo-e-arquivo`) e `data-dictionary.md` (seções "Entidades em memória" e "Formato JSON").

## Visão Geral

Representa o modelo estrutural de pórtico espacial em memória, com unidades internas fixas (kN, m, rad), e converte o JSON próprio do CalcMetal nesse modelo. Na conversão roda os pré-processadores de carga (cargas móveis, painéis, vento) e monta as combinações. É a base de todos os outros módulos: arquivo, interface web, MCP e geradores falam o mesmo JSON. 🟢

## Responsabilidades

- Definir as entidades `Material`, `Secao`, `No`, `Barra`, `CargaNodal`, `CargaDistribuida`, `CargaPontual` e `Modelo`. 🟢 `modelo.py:28-160`
- Fixar a convenção de eixos locais da barra e a ordem dos 6 GDL por nó. 🟢 `modelo.py:1-15`
- Ler o JSON do disco (UTF-8 com ou sem BOM) e convertê-lo em `Modelo`. 🟢 `arquivo.py:18-21`
- Resolver seções pelo nome (`"auto"`, `null` ou não declaradas) e avisar nomes suspeitos. 🟢 `arquivo.py:29-31,40-45,74-80`
- Resolver materiais: declarados no JSON, `material_padrao`, ou tabela `ACOS`. 🟢 `arquivo.py:46-48`, `materiais.py:15-20`
- Encadear os pré-processadores na ordem fixa: cargas móveis, painéis, ações, vento, combinações. 🟢 `arquivo.py:65-119`
- Gerar combinações NBR 8681/8800 a partir da classificação das ações. 🟢 `modelo.py:166-183`
- Validar a consistência topológica e de referências do modelo. 🟢 `modelo.py:195-227`

## Regras de Negócio

- RN-01: unidades internas sempre kN, m, rad. E e G em kN/m², γ em kN/m³, fy/fu em kN/m² (MPa × 1000). 🟢 `modelo.py:4`
- RN-02: eixo local x vai de `ni` para `nf`. Barra não vertical: y = Z_global × x, z = x × y. Barra vertical: y = Y_global. `beta` (graus) gira a seção em torno de x depois. 🟢 `modelo.py:6-11`
- RN-03: peso linear da seção = (`massa` kg/m, ou `A × 7850` se massa = 0) × 9,80665 / 1000 kN/m. 🟢 `modelo.py:63-66`
- RN-04: material padrão: E = 200 GPa, G = 77 GPa, γ = 78,5 kN/m³, fy = 250 MPa, fu = 400 MPa, nome `Aco`. 🟢 `modelo.py:28-35`
- RN-05: aço buscado na tabela `ACOS` (20 aços) sem diferenciar maiúsculas nem espaços nas pontas; aço desconhecido gera `ValueError` com a lista de opções. 🟢 `materiais.py:15-20`
- RN-06: `peso_proprio` padrão `"PP"`; `null` desliga o caso de peso próprio. 🟢 `arquivo.py:26`
- RN-07: peso próprio sem classificação em `acoes` entra como `permanente`/`metalica`. 🟢 `modelo.py:171-172`
- RN-08: todo caso com carga precisa de classificação em `acoes` para gerar combinações; senão `ErroAcoes` com a lista dos casos faltando. 🟢 `modelo.py:173-175`
- RN-09: `flambagem` da barra é mesclada sobre `flambagem_padrao` (a barra vence). 🟢 `arquivo.py:51`
- RN-10: `barra` de carga distribuída ou pontual aceita lista; a carga é replicada em cada barra. 🟢 `arquivo.py:57-64`
- RN-11: tipo de combinação manual: `_tipo` explícito; senão `ELS_rara` se o nome começa com "ELS" (sem diferenciar maiúsculas); senão `ELU`. 🟢 `arquivo.py:101`
- RN-12: combinação manual que cita caso sem carga: o caso é ignorado com aviso; se a combinação fica vazia, é descartada com aviso. 🟢 `arquivo.py:96-109`
- RN-13: `gerar_combinacoes: true` substitui todas as combinações; `"ELS"` gera só as de serviço e mantém as manuais. 🟢 `arquivo.py:110-113`, `modelo.py:176-183`
- RN-14: `combinacoes_desativadas` remove combinações automáticas pela expressão (`acoes.chave`), não pelo nome. Com `"ELS"`, combinações manuais não são removidas. 🟢 `arquivo.py:114-119`
- RN-15: se as desativações removem todas as ELU, a leitura falha com "Todas as combinações ELU foram desativadas: reative pelo menos uma na aba Ações." 🟢 `arquivo.py:118-119`
- RN-16: nó com `travado: true` entra em `Modelo.travados` (travamento lateral fora do plano, usado no comprimento destravado). 🟢 `arquivo.py:37-38`
- RN-17: vento com `modo: "paineis"` usa os painéis e a `camada` de cada barra; qualquer outro modo usa o vento de pórtico. Os casos de vento entram em `acoes`. 🟢 `arquivo.py:85-93`
- RN-18: a seção declarada com propriedades explícitas só recebe A, Iy, Iz, J; as demais ficam zeradas. 🟢 `arquivo.py:32-33`. O efeito disso no dimensionamento não foi verificado. 🟡

## Requisitos Funcionais

| ID | Requisito | Prioridade | Critério de Aceite |
|----|-----------|-----------|-------------------|
| RF-01 | Ler arquivo JSON (UTF-8, com ou sem BOM) e devolver `Modelo` | Must | `carregar(caminho)` lê arquivo salvo pelo Bloco de Notas com BOM sem erro |
| RF-02 | Converter dicionário em `Modelo` (`de_dict`) seguindo a ordem do pipeline | Must | Modelo com cargas móveis, painéis e vento gera os casos e as combinações esperados |
| RF-03 | Aceitar `apoio` como nome (`livre`, `engaste`, `articulado`, `rolete_z`) ou lista de 6 | Must | `"rolete_z"` impede só uz; lista `[1,1,1,0,0,0]` equivale a `articulado` |
| RF-04 | Aceitar `lib_i`/`lib_f` como `nenhuma`, `rotula` ou lista de 6 | Must | `"rotula"` libera My e Mz na extremidade |
| RF-05 | Resolver seção pelo nome quando `"auto"`, `null` ou não declarada | Must | Barra com `secao: "Ue 150x60x20x2"` sem declaração recebe propriedades do catálogo |
| RF-06 | Avisar perfil não declarado com nome suspeito, listando até 12 barras | Should | `m.avisos_perfis` contém o perfil, as barras e as dimensões interpretadas em mm |
| RF-07 | Resolver material pela tabela `ACOS` quando não declarado | Must | `material: "ASTM A572 GR50"` dá fy = 345 MPa, fu = 450 MPa |
| RF-08 | Gerar combinações automáticas a partir de `acoes` | Must | `gerar_combinacoes: true` preenche `combinacoes` e `tipo_combinacao` |
| RF-09 | Remover combinações automáticas desativadas pela expressão | Should | Renomear a combinação não reativa a desativada |
| RF-10 | Validar o modelo e devolver lista de erros legíveis | Must | Barra com nó inexistente gera "Barra N: no M inexistente" |
| RF-11 | Expor `casos` com o peso próprio primeiro, sem repetição | Must | Ordem: PP, depois casos na ordem em que aparecem nas cargas |
| RF-12 | Atalhos de construção programática (`no`, `barra`, `secao`, `carga_*`, `combinacao`) | Should | Testes e geradores montam modelos sem JSON |

## Requisitos Não Funcionais

| Tipo | Requisito inferido | Evidência no código | Confiança |
|------|--------------------|---------------------|-----------|
| Portabilidade | Leitura tolerante a BOM (arquivos editados no Windows) | `arquivo.py:19` (`utf-8-sig`) | 🟢 |
| Interoperabilidade | Um formato JSON único para arquivo, interface e MCP | `arquivo.py:1`, ADR-002 | 🟢 |
| Desempenho | Importações dos pré-processadores tardias (só quando a chave existe) | `arquivo.py:67,84,87` | 🟢 |

> Inferido a partir do código.

## Critérios de Aceitação

```gherkin
Dado um JSON com nós, barras e um caso "Q" classificado em "acoes"
E "gerar_combinacoes": true
Quando o modelo é lido com de_dict
Então combinacoes contém as ELU e ELS geradas para PP e Q
E tipo_combinacao marca cada uma como ELU ou ELS_*

Dado um JSON com caso de carga "Q" sem classificação em "acoes"
E "gerar_combinacoes": true
Quando o modelo é lido
Então a leitura falha com ErroAcoes citando "Q"

Dado uma combinação manual {"ELU1": {"PP": 1.25, "V9": 1.4}} e nenhum carregamento no caso V9
Quando o modelo é lido
Então ELU1 fica só com PP
E avisos_combinacoes registra que V9 foi ignorado

Dado todas as combinações ELU automáticas listadas em combinacoes_desativadas
Quando o modelo é lido
Então a leitura falha com "Todas as combinações ELU foram desativadas"

Dado uma barra com material "AÇO INEXISTENTE" fora de "materiais"
Quando o modelo é lido
Então a leitura falha com ValueError listando os aços cadastrados

Dado um modelo sem nenhum apoio e sem molas
Quando validar() é chamado
Então a lista contém "Modelo sem apoios"
```

## Prioridade (MoSCoW)

| Requisito | MoSCoW | Justificativa |
|-----------|--------|---------------|
| Entidades e convenções de eixos (RN-01, RN-02) | Must | Base de análise, dimensionamento e saídas |
| `de_dict` e pipeline (RF-02) | Must | Porta de entrada de arquivo, servidor e MCP |
| Validação (RF-10) | Must | Chamada antes de toda análise |
| Geração de combinações (RF-08) | Must | Sem ela não há ELU automática |
| Desativação por expressão (RF-09) | Should | Recurso da aba Ações; há alternativa manual |
| Aviso de perfil suspeito (RF-06) | Should | Evita erro silencioso de perfil renomeado |
| Atalhos programáticos (RF-12) | Should | Usados por testes e geradores |

> Prioridade inferida por posição na cadeia de dependências (`traceability/spec-impact-matrix.md`).

## Rastreabilidade de Código

| Arquivo | Função / Classe | Cobertura |
|---------|-----------------|-----------|
| `calcmetal/modelo.py` | `Material`, `Secao`, `No`, `Barra`, `Carga*`, `Modelo` | 🟢 |
| `calcmetal/modelo.py` | `Modelo.gerar_combinacoes`, `casos`, `validar` | 🟢 |
| `calcmetal/arquivo.py` | `carregar`, `de_dict`, `_b6`, `APOIOS`, `LIBS` | 🟢 |
| `calcmetal/materiais.py` | `ACOS`, `material` | 🟢 |
| `calcmetal/__init__.py` | pacote | 🟢 |
