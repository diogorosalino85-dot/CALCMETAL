# ADR-002: JSON único para arquivo, interface e MCP, em kN·m·rad

> ADR retroativo gerado pelo Reversa (Detetive) em 2026-11-29.
> Projeto sem Git: reconstruído pelo código, comentários e registros das sessões de desenvolvimento.
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

- **Status:** Aceito
- **Data / origem:** 🟢 desde a origem

## Contexto
Três canais (interface, CLI, MCP) editam e calculam o mesmo modelo. Formatos diferentes exigiriam conversões e gerariam divergência.

## Decisão
- O mesmo JSON é o arquivo em disco, o objeto `M` da interface e o modelo do MCP.
- Unidades internas fixas: kN, m, rad. kgf e cm só na exibição (`unidades.js`) e na memória da calculadora.
- Pré-processadores (cargas móveis, painéis, vento, combinações) rodam na leitura (`arquivo.de_dict`), em ordem fixa. O JSON guarda a intenção (painel, vento), não as cargas derivadas.

## Consequências
- 🟢 O modelo é portátil entre os canais sem conversão.
- 🟢 Mudar uma tabela da norma muda o resultado de todos os modelos antigos na próxima leitura (ex.: S3 de 2023).
- 🟡 Campos dinâmicos fora do dataclass (`avisos_perfis`, `acoes_moveis`) exigem `getattr` com padrão.

## Evidência
`modelo.py:1-15`, `arquivo.py:24-120`
