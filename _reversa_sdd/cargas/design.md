# Cargas de Área e Cargas Móveis, Design Técnico

> Unit `cargas` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Interface

### `paineis.py`

| Símbolo | Assinatura | Retorno | Observação |
|---------|-----------|---------|------------|
| `geometria` | `(m, painel: dict)` | `{c, n, e1, e2, poli, area, loc}` | `poli` = casco 2D anti-horário; `loc(X)` → (u, v) `paineis.py:96` |
| `receptoras` | `(m, painel, g, camadas=None)` | `([(barra, a2, b2)], ignoradas: list[int])` | `paineis.py:119` |
| `duas_direcoes` | `(painel)` | bool | `paineis.py:191` |
| `distribuir` | `(m, painel, camadas=None, amostras=21)` | `(cargas: list[dict], info: dict, avisos: list[str])` | não muta `m` `paineis.py:237` |
| `aplicar` | `(m, d: dict)` | None | **muta** `m` `paineis.py:371` |
| `_plano`, `_casco`, `_dentro`, `_cruza`, `_largura2`, `_seg_dist`, `_grade_2d`, `_integra_faixa`, `_vetor_e_fator`, `_distribuir_2d` | internas | — | `paineis.py:39-368` |

Carga gerada: `{caso, barra, qi: [qx,qy,qz], qf: [...], painel, a?, b?}` (kN/m globais; `a`/`b` só em 2 direções). 🟢

`info`: `{id, nome, area, area_projetada, inclinacao, receptoras: [ids], ignoradas: [ids], contorno: [[x,y,z]], cargas: [{caso, valor, direcao, area_tipo, total_esperado, total_distribuido}], distribuicao?: 2}`. 🟢 `paineis.py:304-307,364-367`

### `moveis.py`

| Símbolo | Assinatura | Retorno | Observação |
|---------|-----------|---------|------------|
| `MAX_POSICOES` | `80` | — | por sentido `moveis.py:24` |
| `caminho` | `(m, barras: list)` | `[(id, L, invertida)]` | `moveis.py:27` |
| `posicoes` | `(cm: dict, S: float)` | `(lista de s0, passo)` | `moveis.py:60` |
| `aplicar` | `(m, d: dict)` | None | **muta** `m`: cargas pontuais, `acoes_moveis`, `info_moveis` `moveis.py:73` |

### Formato no JSON do modelo 🟢

```json
"paineis": [{
  "id": 1, "nome": "agua 1", "nos": [1, 5, 9, 13],
  "receptoras": null,
  "distribuicao": 1,
  "cargas": [
    {"caso": "TELHA", "valor": 0.15},
    {"caso": "SC", "valor": 0.25, "area": "projetada"},
    {"caso": "SUC", "valor": -0.4, "direcao": "normal"}
  ]
}],
"cargas_moveis": [{
  "nome": "PR", "barras": [10, 11, 12],
  "cargas": [{"F": [0, 0, -50], "d": 0.0}, {"F": [0, 0, -50], "d": 3.2}],
  "passo": 0.5, "sistema": "global", "dois_sentidos": null,
  "acao": {"natureza": "variavel", "categoria": "viga_rolamento"}
}]
```
`receptoras`: `null` (automático), `{"camada": "tercas"}` ou `{"barras": [86, 102]}`. Campos internos do vento numa carga de painel: `direcao: "dentro"`, `centro: [x,y,z]`, `funcao` (callable; não vem do JSON). 🟢 `paineis.py:6-24`, `moveis.py:4-15`, `vento.py:543-548`

## Fluxo Principal

### Leitura do arquivo 🟢 `arquivo.py:64-83`
1. Cargas pontuais do JSON.
2. `cargas_moveis` presente → `moveis.aplicar(m, d)`.
3. `paineis.aplicar(m, d)` (sempre; sem painéis só zera `info_paineis`/`avisos_paineis`).
4. `m.acoes` = `acoes` do JSON, depois `m.acoes_moveis`; depois o vento (unit `vento`).

### `geometria` 🟢 `paineis.py:96-116`
1. Valida nós (existência, ≥ 3 distintos).
2. `_plano` → c, n, e1, e2, desvio; recusa desvio > máx(0,02; 0,005 · maior extensão).
3. Projeta os nós em (e1, e2); `_casco` (pontos arredondados a 10⁻⁹, produto vetorial ≤ 10⁻¹² remove colineares).
4. Área pelo laço.

### `receptoras` 🟢 `paineis.py:119-162`
1. Candidatas: barras com as duas pontas no plano e meio dentro do casco.
2. Filtro por `barras` ou `camada`, se houver; 2 direções → todas.
3. Automático: ângulo de cada candidata no plano (mod 180°); peso por comprimento das paralelas (± 10°); referência = maior peso; separa paralelas e `ignoradas`.

### `distribuir` (1 direção) 🟢 `paineis.py:237-308`
1. `geometria`, `receptoras`; sem receptora → erro; 2 direções → `_distribuir_2d`.
2. Para cada receptora: direção u, perpendicular d = (−uy, ux); 21 pontos; `_largura2` → (w+, w−) por ponto: `_cruza` com as arestas do casco (borda) e com as outras receptoras (vizinha); vizinha ≤ borda + 10⁻⁶ → vizinha/2, senão borda.
3. Área distribuída (`np.trapezoid`) × área do painel → aviso se > 2 %.
4. Para cada carga válida: vetor e fator (RN-15, RN-16); q nos 21 pontos (valor · fator · w ou integral de `funcao`); F, Mo; trapézio qi/qf; carga = escalar × vetor.
5. Resumo e `info`.

### `_distribuir_2d` 🟢 `paineis.py:325-368`
1. `_grade_2d`: centros de 80 × 80 células no retângulo envolvente; dentro do casco → receptora mais próxima e parâmetro t ao longo dela; peso = área / nº de pontos.
2. Para cada carga: vetor e fator (`_vetor_e_fator`); valor = constante ou `funcao(ponto)`; acumula dF e dF·x local em 8 trechos por barra.
3. Trapézio por trecho (h = L/8): qf = 6(Mo − F·h/3)/h², qi = 2F/h − qf, `a = j·h`, `b = (j+1)·h`.

### `moveis.aplicar` 🟢 `moveis.py:73-112`
1. Para cada carga móvel: nome, `caminho`, S = Σ L, rodas `(F, d)`.
2. Simetria → sentidos; `posicoes`; ação com grupo.
3. Para cada sentido e s0: para cada roda, s; localiza barra e distância; `m.carga_pontual`.
4. Registra o caso (se houve roda) em `acoes_moveis`; `info_moveis`.

## Fluxos Alternativos

- **Nenhum painel:** `aplicar` só zera as listas. 🟢 `paineis.py:374-376`
- **Carga com `valor` 0 ou sem `caso`:** ignorada sem aviso. 🟢 `paineis.py:268-269,333-334`
- **Receptora sem carga (|F| < 10⁻¹²):** sem entrada na saída. 🟢 `paineis.py:294-295,348-353`
- **Painel inválido na leitura:** `ValueError` interrompe `de_dict`. Na prévia, `ok: false`. 🟢 `servidor.py:499-504`
- **Uma só barra no caminho:** nunca invertida. 🟢 `moveis.py:46-47`
- **Mais de 80 posições:** passo refeito, 80 posições. 🟢 `moveis.py:67-69`
- **Dois trens com o mesmo nome, ou passo < 0,005 m:** nomes de caso repetidos; as cargas somam no mesmo caso. 🟢 `moveis.py:135,163` (nome `f'{nome}@{s0:+.2f}'`) [Revisor 2026-11-30: 🟡→🟢] (Q-04)
- **Receptora pedida por id fora do plano ou inexistente:** descartada sem aviso. 🟢 `paineis.py:135-137` [Revisor 2026-11-30: 🟡→🟢] (Q-01)

## Dependências

- `numpy` (SVD, `trapezoid`, vetores). 🟢
- `calcmetal.modelo.Modelo` (`nos`, `barras`, `carga_barra`, `carga_pontual`). 🟢 `modelo.py:155-160`
- Consumidores: `arquivo.de_dict`; `vento.aplicar_paineis` (`geometria`, `distribuir` com `funcao`); `servidor.api_paineis`; `analise` (avisos); `acoes.gerar` (grupo das cargas móveis). 🟢

## Decisões de Design Identificadas

| Decisão | Evidência no código | Confiança |
|---------|---------------------|-----------|
| Faixa de influência ponto a ponto + 1 trapézio equivalente por barra (1 direção) | `paineis.py:251-299` (ADR-009) | 🟢 |
| Barra mais próxima em grade 80 × 80 + 8 trapézios por barra (2 direções) | `paineis.py:186-220,337-357` (ADR-009) | 🟢 |
| Contorno = casco convexo (ordem dos nós livre) | `paineis.py:11-12,111` | 🟢 |
| Receptoras automáticas pela direção de maior comprimento total | `paineis.py:143-162` | 🟢 |
| Mesma rotina para cargas do usuário e vento (`funcao`, `dentro`) | `paineis.py:275-291`, `vento.py:537-561` | 🟢 |
| Posições da carga móvel como casos exclusivos (mesmo grupo) | `moveis.py:17-19,89-90` (ADR-006) | 🟢 |
| Trem entra e sai inteiro; limite de 80 posições por sentido | `moveis.py:24,60-70` | 🟢 |
| Lógica vetor/fator duplicada (inline em `distribuir` e em `_vetor_e_fator`) | `paineis.py:270-283,311-322` | 🟢 (dívida técnica) |

## Estado Interno

Sem estado de módulo. Grava no `Modelo`: `cargas_dist` (painéis), `cargas_pont` (móveis), `info_paineis`, `avisos_paineis`, `acoes_moveis`, `info_moveis`. Tudo recriado a cada leitura. 🟢

## Observabilidade

Avisos de cobertura em `m.avisos_paineis` (análise, assistente de vento, resultado). `info_paineis` e `info_moveis` para a interface (contorno, receptoras, totais, nº de casos). Sem logs. 🟢

## Riscos e Lacunas

- 🟡 1 direção: um único trapézio por barra aproxima o diagrama de momentos quando a faixa varia de forma não linear (ADR-009).
- 🟡 Receptoras escolhidas por id fora do plano somem sem aviso (Q-01).
- 🟡 Painel côncavo vira convexo; em 2 direções nem o aviso de área aparece (Q-02, Q-03).
- 🟡 Nomes de caso de carga móvel podem colidir (Q-04).
- 🔴 Ponte rolante incompleta: correção 5 decidida, não implementada (RN-34, `tasks.md` T-11).
- 🟡 A direção `dentro` e `centro` não constam do docstring do formato JSON (uso interno do vento).
