# ADR-009: Cargas de área por faixa de influência e trapézio equivalente

> ADR retroativo gerado pelo Reversa (Detetive) em 2026-11-29.
> Projeto sem Git: reconstruído pelo código, comentários e registros das sessões de desenvolvimento.
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

- **Status:** Aceito
- **Data / origem:** 🟢 2026-11-14 (1 direção); 2026-11-17 (2 direções)

## Contexto
Lançar à mão a carga de telha em cada terça é demorado e sujeito a erro, e o vento 3D precisa distribuir pressões variáveis.

## Decisão
- Painel = polígono plano de nós (casco convexo).
- 1 direção: receptoras paralelas predominantes; largura de influência ponto a ponto; cada barra recebe um trapézio com a mesma resultante e o mesmo centro.
- 2 direções (laje): ponto da grade vai para a barra mais próxima (charneiras); 8 trapézios por barra.
- Conferência de área com aviso acima de 2 %.

## Consequências
- 🟢 A mesma rotina serve às cargas do usuário e ao vento.
- 🟡 Em 1 direção, um trapézio por barra aproxima o diagrama de momentos quando a faixa varia de forma não linear.
- 🟡 Painel côncavo vira convexo.

## Evidência
`paineis.py`
