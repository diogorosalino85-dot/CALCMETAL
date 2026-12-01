# Seções e Catálogo de Perfis

> Unit `secoes` · Reversa (Redator) · 2026-11-29
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA
> Fontes: `calcmetal/secoes.py`, `calcmetal/dados/catalogo.json`, `calcmetal/dados/perfis_usuario.json`, `perfil.py`; ver `code-analysis.md` (módulo `secoes`), `data-dictionary.md` ("Seções e catálogo"), `flowcharts/secoes.md`, ADR-004.

## Visão Geral

Calcula as propriedades geométricas das seções transversais: motor de parede fina para formados a frio (NBR 6355, com cantos arredondados) e composição de retângulos para laminados e soldados. Constrói 21 famílias de perfis a partir das dimensões, interpreta o perfil pelo nome (formatos do mCalcLSF e da NBR 6355), consulta o catálogo de laminados/soldados e mantém os perfis do usuário ("Meus perfis"). 🟢

## Responsabilidades

- Calcular A, centroide, inércias, J, centro de cisalhamento, Cw, eixos principais, W, r e r0. 🟢 `secoes.py:33-186`
- Construir cada família de perfil a partir das dimensões em mm. 🟢 `secoes.py:212-496`
- Montar perfis compostos (2L, 2U, 2LF, 2RED, CA, CU, IE) com os atributos do componente isolado. 🟢 `secoes.py:294-431`
- Consultar o catálogo (`catalogo.json`) com chave normalizada. 🟢 `secoes.py:498-544`
- Resolver uma seção pelo nome (`por_nome`). 🟢 `secoes.py:681-765`
- Detectar nome suspeito (perfil renomeado ou com texto extra). 🟢 `secoes.py:666-678`
- Ler, salvar, validar e excluir perfis do usuário. 🟢 `secoes.py:607-663`
- Consulta por linha de comando com tabela e desenho (`perfil.py`). 🟢

## Regras de Negócio

- RN-01: sistema da seção no plano y-z, z = altura (alma em z), igual ao eixo local da barra com beta = 0. 🟢 `secoes.py:1-15`
- RN-02: entradas em mm, saídas em m (A m², I e J m⁴, Cw m⁶, W m³). 🟢
- RN-03: formados a frio pela linha média, raio interno padrão ri = 1,0 × t (`FATOR_RI`), cada canto em 8 segmentos (`NSEG_ARCO`). 🟢 `secoes.py:24-25`
- RN-04: laminados e soldados calculados por retângulos sem raios de concordância, ou valores de catálogo, que prevalecem. 🟢 `secoes.py:165-186,511-544`
- RN-05: propriedades nos eixos principais; `alpha` = giro dos principais em relação aos geométricos; com eixos inclinados, y' é sempre o eixo forte. 🟢 `secoes.py:141-163`
- RN-06: massa = A × 7850 kg/m. 🟢 `secoes.py:23`
- RN-07: J aberto = Σ L·t³/3; J fechado (Bredt) = 4·Am² / Σ(L/t). 🟢 `secoes.py:90-139`
- RN-08: centro de cisalhamento e Cw por coordenada setorial, só para uma única cadeia aberta; nos demais casos Cw vem do construtor. 🟢 `secoes.py:90-139`
- RN-09: J aproximado de retângulos: Σ lo·cu³·(1/3 − 0,21·cu/lo·(1 − cu⁴/(12·lo⁴))) quando não informado. 🟢 `secoes.py:165-186`
- RN-10: fórmulas por família (I soldado, IE, 2U, 2L, 2LF, 2RED, U laminado) conforme `code-analysis.md` → "Fórmulas e aproximações". 🟢
- RN-11: tubos retangulares, caixas CA e CU têm Cw = 0; 2L tem Cw = 0 e centro de cisalhamento no encontro das abas. 🟢
- RN-12: compostos guardam `r_comp`, `componente`, `secao_componente` e `espacado` (True em 2LF e 2RED). 🟢 `secoes.py:344-352`
- RN-13: no editor (perfis do usuário), o último campo dos compostos é a largura total E; E = 0 = encostados; afastamento livre = E − ocupado; E menor que o ocupado → `ValueError`. 🟢 `secoes.py:598-604`
- RN-14: no nome (`2L 60x40x2 e8`), `e` é o afastamento livre. São duas convenções diferentes para a mesma grandeza. 🟢 `secoes.py:705-712`
- RN-15: ordem de resolução por nome: perfis do usuário → catálogo (incluindo o formato mCalcLSF `W 150 24`) → compostos por regex → tipo + números → erro. 🟢 `secoes.py:681-765`
- RN-16: `L 50x2` = abas iguais; `L 60x40x2` = b1 60, b2 40; `RET 50 x 6.35` = chapa b 6,35 × h 50 (1º número é a altura); `BOX`/`TQ` com 2 números = quadrado. 🟢 `secoes.py:737-760`
- RN-17: `construir` exige família conhecida, número exato de dimensões, todas finitas e > 0 (só o `e`/`E` dos compostos pode ser 0). 🟢 `secoes.py:615-630`
- RN-18: nome de perfil do usuário com espaços normalizados (`\s+` → um espaço). 🟢 `secoes.py:634,658`
- RN-19: nome suspeito = fora dos perfis do usuário e do catálogo, com texto além do tipo, das dimensões e do `e`. 🟢 `secoes.py:666-678`

## Requisitos Funcionais

| ID | Requisito | Prioridade | Critério de Aceite |
|----|-----------|-----------|-------------------|
| RF-01 | Calcular propriedades de parede fina com cantos arredondados | Must | `Ue 200x75x25x2,65` confere com a tabela da NBR 6355 (ver `tests/test_secoes.py`) |
| RF-02 | Construir as 21 famílias de `FAMILIAS` | Must | Cada código monta uma `Secao` com `tipo`, `dims` e `geometria` |
| RF-03 | Resolver seção pelo nome com a ordem de RN-15 | Must | Perfil do usuário com o mesmo nome de um do catálogo vence |
| RF-04 | Aceitar formatos do mCalcLSF e da NBR 6355 | Must | `UENR 90 x 40 x 12 x 0.95`, `[ 92 x 40 x 0.95`, `W 150 24` resolvem |
| RF-05 | Valores de catálogo prevalecem sobre o cálculo | Must | `fonte` começa com "catalogo" e `props` sobrescrevem o calculado |
| RF-06 | Compostos com afastamento | Must | `2L 60x40x2 e8` tem afastamento livre de 8 mm |
| RF-07 | Salvar, validar e excluir perfis do usuário | Should | Dimensão negativa não grava; excluir inexistente dá erro |
| RF-08 | Detectar nome suspeito | Should | `2L 30 x 2.25 (meu)` sem perfil do usuário → True |
| RF-09 | Mensagens de erro claras para nome não reconhecido | Must | "Perfil \"X\" nao reconhecido (tipo T com N dimensoes)" |
| RF-10 | Consulta por CLI com tabela e desenho SVG | Could | `python perfil.py "Ue 200x75x25x2,65"` gera `perfis.html` |

## Requisitos Não Funcionais

| Tipo | Requisito inferido | Evidência no código | Confiança |
|------|--------------------|---------------------|-----------|
| Desempenho | Catálogo em cache global (`_CATALOGO`), lido uma vez por processo | `secoes.py:26,498-505` | 🟢 |
| Desempenho | Perfis do usuário relidos do disco a cada resolução de nome | `secoes.py:607-612,656-658` | 🟢 |
| Confiabilidade | Gravação de `perfis_usuario.json` não atômica; leitura falha em silêncio (`{}`) | `secoes.py:607-612,642-644` | 🟢 |
| Portabilidade | JSON em UTF-8, `ensure_ascii=False` | `secoes.py:643` | 🟢 |

## Critérios de Aceitação

```gherkin
Dado o nome "Ue 200x75x25x2,65"
Quando por_nome é chamado
Então a seção tem tipo "Ue", ri = t e Cw > 0
E as propriedades estão nos eixos principais

Dado o nome "W 150 24" (formato mCalcLSF)
Quando por_nome é chamado
Então resolve a chave "W 150 X 24" do catálogo
E fonte começa com "catalogo"

Dado um perfil do usuário "Terça especial" da família Ue
Quando por_nome("Terça  especial") é chamado (dois espaços)
Então devolve o perfil do usuário com fonte "perfil do usuario · ..."

Dado o nome "XYZ 10x10"
Quando por_nome é chamado
Então ValueError "Perfil \"XYZ 10x10\" nao reconhecido (tipo XYZ com 2 dimensoes)"

Dado a família 2L com largura total E = 50 mm e abas de 30 mm
Quando construir é chamado
Então ValueError "largura total E = 50 mm menor que a soma dos 2 perfis (60 mm)"

Dado salvar_perfil_usuario com uma dimensão igual a 0 (fora do campo E)
Quando a gravação é tentada
Então ValueError "Todas as dimensoes devem ser maiores que zero" e nada é gravado
```

## Prioridade (MoSCoW)

| Requisito | MoSCoW | Justificativa |
|-----------|--------|---------------|
| Motor de parede fina e retângulos (RF-01) | Must | Toda barra depende das propriedades |
| Famílias e `por_nome` (RF-02 a RF-06, RF-09) | Must | Caminho padrão de resolução de perfis no JSON |
| Perfis do usuário (RF-07) | Should | Recurso da interface; há alternativa pelo nome |
| Nome suspeito (RF-08) | Should | Só gera aviso |
| CLI `perfil.py` (RF-10) | Could | Ferramenta de consulta avulsa |

## Rastreabilidade de Código

| Arquivo | Função / Classe | Cobertura |
|---------|-----------------|-----------|
| `calcmetal/secoes.py` | `arredondar`, `Cadeia`, `_int2`, `parede_fina`, `_finalizar`, `retangulos`, `_secao` | 🟢 |
| `calcmetal/secoes.py` | construtores de família (21) e `_composto`, `_espelhar_par`, `_centro_cisalhamento` | 🟢 |
| `calcmetal/secoes.py` | `catalogo`, `_chave`, `_do_catalogo`, `FAMILIAS`, `_livre`, `construir` | 🟢 |
| `calcmetal/secoes.py` | `perfis_usuario`, `salvar_perfil_usuario`, `excluir_perfil_usuario`, `_do_usuario`, `nome_suspeito`, `por_nome` | 🟢 |
| `calcmetal/dados/catalogo.json` | catálogo de laminados/soldados | 🟢 |
| `calcmetal/dados/perfis_usuario.json` | perfis do usuário | 🟢 |
| `perfil.py` | CLI de consulta | 🟢 |
