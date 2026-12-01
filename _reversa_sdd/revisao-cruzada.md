# Revisão cruzada: módulos de cálculo

> Revisor (Reversa), 2026-11-30. Engine externa: nenhuma (Codex indisponível).
> Escopo (modo economia): dimensionamento, ligacoes, acoes, vento, cargas.

## Método
Cada 🟡 com linha citada foi conferido no código atual. Interfaces entre módulos conferidas pelos campos que trafegam entre eles (`natureza`, `categoria`, `grupo`).

## Reclassificações (12 🟡→🟢, 1 removida, 2 linhas atualizadas)
| Unit | Item | Antes | Depois | Evidência |
|---|---|---|---|---|
| dimensionamento | RN-48 `limite_flecha = 0` não desliga ELS | 🟡 | 🟢 | `verificar.py:304` (linha mudou de 297) |
| dimensionamento | RN-31 tração NBR 8800 ignora `ligacao`/`An0_Ag` | 🟡 | 🟢 | `nbr8800.py:213`; divergência normativa segue em Q-02 |
| dimensionamento | design: cache FSM em memória sem dimensões | 🟡 | 🟢 | `fsm.py:165` chave `(sec.nome, round(E))` |
| dimensionamento | design: `cbs = [1.0] * n` duplicado | 🟡 | removido | não existe mais (`verificar.py:259-262`) |
| ligacoes | RN-58 e design: `avisos` globais sempre vazio | 🟡 | 🟢 | `detalhamento.py:368,595` (nunca preenchida) |
| acoes | RN-14 secundárias sem subconjuntos | 🟡 | 🟢 | `acoes.py:94-96` |
| acoes | RN-15 favorável disparada pela categoria `vento` | 🟡 | 🟢 | `acoes.py:108` |
| acoes | design: `gama`/`psi` malformados dão TypeError/IndexError | 🟡 | 🟢 | `acoes.py:58-59,63-65` |
| vento | design: categoria/classe/grupo fora das tabelas dão KeyError | 🟡 | 🟢 | `vento.py:157-158,168` |
| vento | design: `cpi` repetido soma cargas | 🟡 | 🟢 | `vento.py:261-271,474-477` |
| cargas | design: nomes de caso de carga móvel colidem | 🟡 | 🟢 | `moveis.py:135,163` |
| cargas | design: receptora por id fora do plano descartada | 🟡 | 🟢 | `paineis.py:135-137` |
| acoes, cargas | referências `moveis.py:89-90,108-110` | desatualizadas | `moveis.py:145-146,163` | |

## Mantidos 🟡 (dependem de critério normativo ou de intenção, não de código)
- dimensionamento RN-29 (L laminada e T, "CONFERIR"); motivo de gravar números como texto; intenção do cache em disco; compostos no FSM.
- ligacoes RN-22/RN-24 (fórmulas da placa de base marcadas "confira"), RN-36, RN-54, flexão fora do plano, excentricidade pelos eixos.
- acoes `truncada` ψ, RN-13 (sem permanente parcialmente favorável), crescimento combinatório.
- vento RN-11 (h/b < 2), RN-16 (z sem descontar base), RN-21, RN-32, RN-36.
- cargas RN-06 (casco convexo), RN-22, trapézio único em 1 direção, `dentro`/`centro` fora do docstring.

## Contradições entre units
Nenhuma encontrada. 🟢
- Vento gera casos `{"natureza": "variavel", "categoria": "vento", "grupo": "vento"}` (`vento.py:271,477`), o que acoes RN-05/RN-15 espera.
- Cargas móveis usam `categoria: viga_rolamento` e `grupo` = nome da carga (`moveis.py:145-146`), o que acoes RN-04/RN-05 espera.
- A tração NBR 8800 (dimensionamento) não usa os dados de ligação; ligacoes calcula a ligação à parte. As duas specs dizem o mesmo (Q-02).

## Observação
Várias referências de linha das specs mudaram depois da correção 23 e de outras edições. Linhas não reconferidas aqui podem ter um deslocamento de poucas linhas.
