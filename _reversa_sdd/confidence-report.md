# Relatório de Confiança: CalcMetal

> Gerado pelo Revisor em 2026-11-30 · `doc_level = completo` · modo economia
> Contagem automática dos marcadores 🟢/🟡/🔴 nos arquivos de cada spec, sem as linhas de legenda ("Escala: ...").

---

## Resumo Geral (16 units SDD)

| Nível | Quantidade | Percentual |
|-------|-----------|------------|
| 🟢 CONFIRMADO | 1523 | 87,3% |
| 🟡 INFERIDO   | 168 | 9,6% |
| 🔴 LACUNA     | 53 | 3,0% |
| **Total**     | 1744 | 100% |

**Confiança geral das units:** 92,1% (🟢 + metade dos 🟡)

**Com os artefatos transversais** (domain, architecture, state-machines, permissions, erd, data-dictionary, code-analysis): 1974 🟢 · 308 🟡 · 81 🔴 = 2363 marcadores, **confiança 90,1%**.

Leitura dos 🔴: a maior parte não é desconhecimento do código. São comportamentos já decididos que ainda não foram implementados (marcados "a implementar (correção N)"), por exemplo `ligacoes` RF-14/RF-15. As lacunas reais, que dependem de norma ou de arquivo do usuário, são 6 e estão em `gaps.md`.

---

## Por Spec (units)

| Spec | 🟢 | 🟡 | 🔴 | Confiança |
|------|----|----|-----|-----------|
| `servidor-http/` | 84 | 3 | 1 | 97% |
| `saidas/` | 100 | 7 | 0 | 97% |
| `mcp/` | 132 | 6 | 2 | 96% |
| `geradores/` | 90 | 8 | 0 | 96% |
| `modelo-e-arquivo/` | 88 | 6 | 2 | 95% |
| `analise/` | 87 | 6 | 2 | 95% |
| `secoes/` | 75 | 3 | 3 | 94% |
| `interface-web/` | 125 | 10 | 3 | 94% |
| `dimensionamento/` | 138 | 12 | 6 | 92% |
| `vento/` | 114 | 17 | 4 | 91% |
| `importacao/` | 60 | 11 | 2 | 90% |
| `acoes/` | 64 | 11 | 3 | 89% |
| `cargas/` | 91 | 17 | 5 | 88% |
| `otimizacao/` | 85 | 15 | 6 | 87% |
| `exportador-revit/` | 57 | 15 | 2 | 87% |
| `ligacoes/` | 133 | 21 | 12 | 86% |

## Artefatos transversais

| Artefato | 🟢 | 🟡 | 🔴 | Confiança |
|------|----|----|-----|-----------|
| `domain.md` | 157 | 14 | 6 | 93% |
| `data-dictionary.md` | 24 | 8 | 1 | 85% |
| `state-machines.md` | 19 | 5 | 2 | 83% |
| `code-analysis.md` | 223 | 104 | 12 | 81% |
| `architecture.md` | 22 | 4 | 5 | 77% |
| `permissions.md` | 2 | 4 | 0 | 67% |
| `erd-complete.md` | 4 | 1 | 2 | 64% |

`permissions.md` e `erd-complete.md` têm poucos marcadores (aplicação local sem autenticação nem banco), então o percentual pesa pouco.

---

## Lacunas Pendentes 🔴

Seis lacunas dependem da leitura da norma ou de arquivo de teste. Detalhes em `gaps.md`; cada uma tem tarefa na seção 3 de `.reversa/roteiro.md`.

### dimensionamento
- **Q-04: L laminada e T na flexão** (usar `Ly` no eixo fraco na NBR 8800; referência de validação). Depende de NBR 14762 / AISC 360 e 2 exemplos.

### importacao
- **Q-01: códigos de direção 7 e 8 das cargas distribuídas** (comprimento real × projeção). Depende de `.lsf` de teste do mCalcLSF.
- **Q-03: combinações e cargas concentradas sem teste.** Depende de `.lsf` real.

### interface-web
- **Q-01: isopletas de V0 por estado, NBR 6123:1988 ou 2023.** Depende do mapa da NBR 6123:2023.

### ligacoes
- **Q-04: placa de base, σc,Rd e atrito.** Depende do texto da NBR 8800:2024.

### vento
- **Q-03: larguras das faixas VLOC (RN-VEN-08).** Depende das figuras das Tabelas 6, 7 e 8 da NBR 6123:2023.

As outras 56 questões de `questions.md` foram decididas (54) ou ficaram só como registro (2). As decisões valem como especificação; o código muda pelo roteiro.

---

## Recomendações

- [ ] `ligacoes` tem a menor confiança das units (86%) e 12 🔴, quase todos correções decididas (ligação longa, edição da NBR 8800). Implementar as correções 1 e 2 sobe o módulo.
- [ ] `otimizacao`, `cargas` e `acoes` concentram 🟡 de critério normativo (casco convexo, ψ truncado, permanente parcialmente favorável). Validar com a norma ao executar a seção 3 do roteiro.
- [ ] `exportador-revit` tem 15 🟡 por regras de modelagem no Revit (trava na ponta da barra, par de cantoneiras). Validar com um modelo real.
- [ ] Referências de linha mudaram após a correção 23. Ao corrigir um módulo, reconferir as linhas citadas na spec dele.
- [ ] Depois de cada correção implementada, use `/reversa-sync` (ou atualize a spec) para trocar o 🔴 "a implementar" por 🟢.

---

## Revisão Cruzada

- Engine externa consultada: nenhuma (Codex indisponível); revisão interna só nos módulos de cálculo (dimensionamento, ligacoes, acoes, vento, cargas), conforme modo economia
- Apontamentos: 15 (12 🟡→🟢, 1 removido, 2 referências de linha atualizadas)
- Contradições entre units: nenhuma
- Detalhes: `revisao-cruzada.md`

---

## Histórico de Reclassificações

| De | Para | Afirmação | Evidência |
|----|------|-----------|-----------|
| 🟡 | 🟢 | dimensionamento RN-48 `limite_flecha = 0` não desliga ELS | `verificar.py:304` |
| 🟡 | 🟢 | dimensionamento RN-31 tração NBR 8800 ignora `ligacao`/`An0_Ag` | `nbr8800.py:213` |
| 🟡 | 🟢 | dimensionamento: cache FSM sem dimensões na chave | `fsm.py:165` |
| 🟡 | removido | dimensionamento: `cbs = [1.0] * n` duplicado | não existe mais (`verificar.py:259-262`) |
| 🟡 | 🟢 | ligacoes RN-58 e design (2 itens): `avisos` globais sempre vazio | `detalhamento.py:368,595` |
| 🟡 | 🟢 | acoes RN-14 secundárias sem subconjuntos | `acoes.py:94-96` |
| 🟡 | 🟢 | acoes RN-15 favorável disparada pela categoria `vento` | `acoes.py:108` |
| 🟡 | 🟢 | acoes: `gama`/`psi` malformados dão TypeError/IndexError | `acoes.py:58-59,63-65` |
| 🟡 | 🟢 | vento: categoria/classe/grupo fora das tabelas dão KeyError | `vento.py:157-158,168` |
| 🟡 | 🟢 | vento: `cpi` repetido soma cargas | `vento.py:261-271,474-477` |
| 🟡 | 🟢 | cargas: nomes de caso de carga móvel colidem | `moveis.py:135,163` |
| 🟡 | 🟢 | cargas: receptora por id fora do plano descartada | `paineis.py:135-137` |
| — | — | referências `moveis.py:89-90,108-110` atualizadas | `moveis.py:145-146,163` |
