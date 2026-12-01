# Importação do mCalcLSF (projetos `.lsf` e catálogo de perfis)

> Unit `importacao` · Reversa (Redator) · 2026-11-30 · unit enxuta (sem `tasks.md`)
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Visão Geral

A unit traz dados do mCalcLSF (Stabile) para o CalcMetal por dois caminhos independentes: 🟢
- **Projeto:** `ferramentas/importar_lsf.py` converte um arquivo `.lsf` (formato texto `TEXT4`) no modelo JSON do CalcMetal. Entrada pela interface (`POST /api/importar_lsf`) ou pela linha de comando. 🟢 `importar_lsf.py:68-170`
- **Catálogo:** `ferramentas/importar_catalogo_mcalc.py` lê a biblioteca de perfis laminados e soldados da instalação local do mCalcLSF e **reescreve** `calcmetal/dados/catalogo.json`. Uso manual do autor. 🟢

O leitor do formato (`lsf_reader.py`) fica **fora** do projeto, em `Desktop/CALC` (`../`). 🟢 `importar_lsf.py:18-20`

Usuários: o engenheiro, pela aba de importação da interface (lista dos recentes do mCalcLSF) ou pelo terminal. 🟢

## Responsabilidades

- Ler o formato `TEXT4` do `.lsf` e montar a árvore de blocos e entidades. 🟢
- Converter nós, apoios, molas, barras, perfis, aço, cargas, hipóteses e combinações para o JSON do CalcMetal. 🟢
- Converter unidades de kgf para kN (cargas, momentos e molas). 🟢
- Classificar cada hipótese em natureza e categoria da NBR 8681, sempre pedindo conferência. 🟢
- Gerar avisos para tudo que não é importado ou é interpretado. 🟢
- Gerar o catálogo de perfis laminados e soldados a partir de `Perfis.vis` e `Perfis.geo`. 🟢

## Regras de Negócio

### Leitura do `.lsf`
- RN-IMP-L01: arquivo texto cp1252; linha 1 tem de ser `TEXT4`, senão `ValueError`. Depois da assinatura (linha 2) vêm pares `<código>\n<valor>`. 🟢 `lsf_reader.tokens`
- RN-IMP-L02: só os blocos de primeiro nível entram no resultado; blocos com o mesmo nome se sobrescrevem (fica o último). 🟢 `lsf_reader.parse`
- RN-IMP-L03: blobs (código 9) são lidos e não decodificados. 🟢

### Conversão do projeto (`importar(caminho) -> (modelo, avisos)`)
- RN-IMP-01: `KGF = 9.80665e-3` (kgf → kN). Sinal das cargas igual nos dois programas (para baixo = negativo), sem inversão. 🟢 `importar_lsf.py:24,129` (confirmado pelo usuário em 2026-11-29)
- RN-IMP-02: carga distribuída trapezoidal: `q1 → q`, `q2 → qf` quando `q2 ≠ 0` e `q2 ≠ q1`; uniforme sem `qf`. 🟢 `importar_lsf.py:129-132` (correção 21, 2026-11-30)
- RN-IMP-03: molas convertidas kgf/m → kN/m e kgf·m/rad → kN·m/rad (fator `KGF`), arredondadas a 9 casas, com aviso por nó. Mola em grau de liberdade restrito vira 0. 🟢 `importar_lsf.py:97-103` (correção 21)
- RN-IMP-04: classificação das hipóteses por prefixo do nome (ver tabela no design). Sempre com `_obs` "CONFIRA", exceto cobertura e vento. 🟢 `importar_lsf.py:27-38`
- RN-IMP-05: comprimentos de flambagem e travamentos **não** são importados; aviso fixo no fim da lista. 🟢 `importar_lsf.py:161`
- RN-IMP-06: códigos de direção 7 e 8 aceitos como vertical global (eixo Z). Em barra inclinada (z das pontas difere mais de 1e-6 m) gera aviso "codigos 7/8 nao confirmados (comprimento real x projecao) - CONFERIR". Outros códigos: aviso e carga descartada. 🟢 código · 🔴 significado de 7 × 8 `importar_lsf.py:126-135` (decisão do usuário, 2026-11-30)
- RN-IMP-07: unidade de força: se o inteiro 256 não aparece no bloco `Dados`, aviso "Unidade de forca diferente de kgf?". Teste heurístico. 🟡 `importar_lsf.py:74-75`
- RN-IMP-08: hipóteses = strings de `LSF2Estados`, completadas com o nome do peso próprio (`LSF2PesoProprio`, padrão `Peso-Próprio`) até `nest = LSF2Combinacoes[3]`. Supõe que o PP é o último estado. 🟡 `importar_lsf.py:76-81`
- RN-IMP-09: cargas do estado PP (ou com índice de estado fora da lista) são descartadas: o CalcMetal gera o próprio PP no caso `PP`. 🟢 `importar_lsf.py:124,141`
- RN-IMP-10: aço = `CFG_aco` de `LSF2LSFDATA` (padrão `ZAR-230`). Nome fora de `materiais.ACOS` (sem diferenciar caixa) → aviso e `ZAR-230`. O nome guarda a caixa original; `materiais.material()` também ignora caixa, então funciona. 🟢 `importar_lsf.py:82-86`, `materiais.py:15-20`
- RN-IMP-11: perfil da barra k = `LSF2Dimensionamento.valores[3 + 14k]`, associado **por posição** à k-ésima `Linha`. Nome validado por `secoes.por_nome` (aviso se falhar, nome mantido). Sem perfil → `secao = 'DEFINIR'`. 🟡 associação · 🟢 validação `importar_lsf.py:88-114`
- RN-IMP-12: nó: id sequencial (posição + 1), não o id da entidade. Coordenadas em m, 6 casas. `apoio` só se houver restrição. 🟢 `importar_lsf.py:94-104`
- RN-IMP-13: barra: `ni = v[1]+1`, `nf = v[2]+1`. Tipo `v[4] == 3` → treliça (`lib_i = lib_f = 'rotula'`, `_tipo = 'trelica'`). E, G, nome e liberações parciais da `Linha` não são importados. 🟡 índices · 🟢 omissões `importar_lsf.py:114-118`
- RN-IMP-14: carga concentrada: `[Fx, Fy, Fz, Mx, My, Mz] = v[4,5,6,8,9,10] × KGF`, só componentes não nulos, eixos globais. 🟡 `importar_lsf.py:139-148`
- RN-IMP-15: `acoes` só para hipóteses que têm alguma carga importada. 🟢 `importar_lsf.py:149`
- RN-IMP-16: combinações do mCalcLSF viram `combinacoes['mCalc <nome>'] = {caso: fator, _tipo: 'ELU'}`; PP renomeado para `PP`; fatores de hipóteses sem carga caem em silêncio; combinação vazia descartada. Com combinações importadas → `gerar_combinacoes = 'ELS'`; sem → `True`. 🟢 `importar_lsf.py:151-169`

### Entrada pela interface
- RN-IMP-20: `POST /api/importar_lsf {caminho}` só aceita arquivo `.lsf` existente na lista de recentes do mCalcLSF, na pasta do usuário, na pasta do projeto ou nas pastas de `CALCMETAL_PASTAS_LSF` (separadas por `;`). 🟢 `servidor.py:664-680` (correção 23)
- RN-IMP-21: resposta `{ok, modelo, avisos}`; `avisos = modelo.avisos_importacao`. A interface carrega o modelo como não salvo e mostra os avisos na aba Seleção. 🟢 `servidor.py:851-855`, `web/app.js` (`acaoImportar`)
- RN-IMP-22: `GET /api/lsf_recentes` lê `%APPDATA%\Stabile64\Lsf1\Lsf.mru` (cp1252) e devolve só caminhos que existem. 🟢 `servidor.py:657-661`

### Catálogo
- RN-IMP-30: o script **sobrescreve** `calcmetal/dados/catalogo.json` inteiro (866 entradas na extração). Perfis acrescentados à mão se perdem. 🟢
- RN-IMP-31: grupos lidos: `WHP, IPE, HELDP, CS, CVS, VS, ULAM, LLM, TW`. Chave normalizada; o primeiro perfil com a mesma chave vence; IPE ganha apelido `IPE <altura>`. 🟢
- RN-IMP-32: só W/HP recebem `props` de tabela (eixos trocados para a convenção do CalcMetal, y forte); `Wz = Iy/(bf/2)` calculado. Os demais tipos têm propriedades calculadas pelas dimensões no módulo `secoes`. 🟢

## Requisitos Não Funcionais

| Tipo | Requisito | Evidência | Confiança |
|---|---|---|---|
| Segurança | Importação pela interface restrita a pastas permitidas e extensão `.lsf` | `servidor._caminho_lsf` | 🟢 |
| Rastreabilidade | Toda interpretação incerta gera aviso visível na interface | `avisos_importacao` | 🟢 |
| Portabilidade | Depende de `../lsf_reader.py` fora do projeto; mover a pasta quebra a importação | `importar_lsf.py:19-20` | 🟢 |
| Manutenção | Alterar `importar_lsf.py` exige reiniciar o servidor: o módulo fica no cache de import e não está na recarga do motor | `servidor.py:852-853` | 🟡 |
| Testes | 4 testes do importador (trapezoidal, uniforme, molas, aviso 7/8) e 1 de `_caminho_lsf`; catálogo e leitor sem testes | `tests/test_importar_lsf.py`, `tests/test_servidor_seguranca.py:114` | 🟢 |

## Critérios de Aceitação

```gherkin
Dado um .lsf com carga distribuída q1 = -100 kgf/m e q2 = -200 kgf/m na barra 1
Quando importar(caminho) é chamado
Então cargas_barras contém {barra: 1, q: [0, 0, -0.980665], qf: [0, 0, -1.96133]}

Dado um .lsf com carga uniforme (q2 = 0)
Quando importar(caminho) é chamado
Então a carga não tem o campo qf

Dado um nó com mola de 1000 kgf/m em grau de liberdade livre
Quando importar(caminho) é chamado
Então molas tem 9.80665 kN/m nesse grau
E avisos_importacao contém "molas convertidas"

Dado uma carga de código 7 numa barra horizontal
Quando importar(caminho) é chamado
Então a carga é importada sem aviso de código

Dado uma carga de código 8 numa barra inclinada
Quando importar(caminho) é chamado
Então a carga é importada
E avisos_importacao contém "codigos 7/8 nao confirmados"

Dado uma carga com código de direção 5
Quando importar(caminho) é chamado
Então a carga é descartada com aviso "codigo de direcao 5 desconhecido"

Dado um .lsf com combinações definidas no mCalcLSF
Quando importar(caminho) é chamado
Então combinacoes tem chaves "mCalc <nome>" com _tipo "ELU"
E gerar_combinacoes = "ELS"

Dado um caminho fora das pastas permitidas
Quando POST /api/importar_lsf é chamado
Então a resposta é erro e o arquivo não é lido
```

## Prioridade (MoSCoW)

| Requisito | Prioridade | Justificativa |
|---|---|---|
| Nós, barras, apoios, perfis | Must | Sem eles não há modelo |
| Cargas com unidades e sinal corretos | Must | Erro aqui é erro de segurança estrutural |
| Avisos de interpretação | Must | O usuário precisa saber o que conferir |
| Restrição de caminho na interface | Must | Segurança local (correção 23) |
| Combinações do mCalcLSF | Should | O CalcMetal gera as próprias se faltar |
| Classificação automática das hipóteses | Should | Sempre revisada pelo usuário |
| Gerador do catálogo | Could | Uso pontual do autor |

## Rastreabilidade de Código

| Arquivo | Função / Classe | Cobertura |
|---|---|---|
| `ferramentas/importar_lsf.py` | `importar`, `classificar`, `ler_combinacoes`, `_inclinada`, CLI | 🟢 |
| `../lsf_reader.py` | `tokens`, `parse`, `_pairs` | 🟢 |
| `ferramentas/importar_catalogo_mcalc.py` | `main`, `ler_vis`, `ler_geo_whp`, `chave` | 🟢 |
| `servidor.py` | `_caminho_lsf`, `_lsf_recentes`, rotas `/api/importar_lsf`, `/api/lsf_recentes` | 🟢 |
| `tests/test_importar_lsf.py` | 4 testes | 🟢 |
