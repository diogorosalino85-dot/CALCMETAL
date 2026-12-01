# ADR-014: Recarga a quente do motor e porta alternativa

> ADR retroativo gerado pelo Reversa (Detetive) em 2026-11-29.
> Projeto sem Git: reconstruído pelo código, comentários e registros das sessões de desenvolvimento.
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

- **Status:** Aceito
- **Data / origem:** 🟢 porta em 2026-11-13; recarga em 2026-11-17

## Contexto
O usuário deixa a interface aberta o tempo todo, e a porta 8765 é usada pelo cam-web dele. Reiniciar o servidor a cada mudança no Python era um atrito constante.

## Decisão
- Portas 8765 a 8784; sem `SO_REUSEADDR` no Windows (permitia duas instâncias na mesma porta).
- URL gravada em `.servidor_url` e apagada ao sair só se ainda for desta instância.
- Antes dos endpoints de cálculo, compara o mtime dos `.py` do motor e reimporta `calcmetal*` se mudou. `servidor.py` em si não recarrega.

## Consequências
- 🟢 Mudanças no motor valem sem reiniciar a interface.
- 🟡 A recarga zera `ESTADO` e pode apagar o resultado em uso pela tela.
- 🟡 Recarga sem esperar requisições em andamento.

## Evidência
`servidor.py:60-96, 833-850`, memória `porta-servidor`
