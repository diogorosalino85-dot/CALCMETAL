# ADR-001: Motor Python local, interface web sem framework

> ADR retroativo gerado pelo Reversa (Detetive) em 2026-11-29.
> Projeto sem Git: reconstruído pelo código, comentários e registros das sessões de desenvolvimento.
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

- **Status:** Aceito
- **Data / origem:** 🟢 desde a origem (antes de 2026-11-13)

## Contexto
Um engenheiro sozinho precisa de uma ferramenta de cálculo que rode na própria máquina, sem instalação pesada nem servidor externo, e que ele mesmo (com o Claude) possa evoluir rápido.

## Decisão
- Núcleo de cálculo em Python (numpy + scipy), pacote `calcmetal/`.
- Interface em HTML/CSS/JS puro, sem bundler nem dependências, servida por `http.server.ThreadingHTTPServer` da biblioteca padrão.
- Janela própria por pywebview (`janela.py`), com o navegador como reserva (`abrir_no_navegador.bat`).
- Persistência só em arquivos JSON; nenhum banco de dados.

## Consequências
- 🟢 Instalação simples (`.venv` + `.bat`) e nenhum passo de build.
- 🟢 Toda a lógica de engenharia fica no servidor; a interface manda o modelo inteiro em cada chamada.
- 🟡 Estado global em variáveis JS e ordem de carga dos scripts como contrato implícito (`index.html:215-225`).
- 🟡 Sem testes automatizados de JS nem do servidor.

## Evidência
`inventory.md`, `servidor.py`, `janela.py`, `web/index.html`
