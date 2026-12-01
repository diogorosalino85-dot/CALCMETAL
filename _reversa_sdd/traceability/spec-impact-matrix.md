# Spec Impact Matrix — CalcMetal

> Gerado pelo Reversa (Arquiteto) em 2026-11-29. Escala: 🟢 CONFIRMADO · 🟡 INFERIDO
> Linha = componente alterado. Coluna = componente afetado. **D** = dependência direta (import/chamada), **I** = indireta (dados, resultado ou formato), vazio = sem impacto conhecido.
> Uso: antes de mudar uma spec ou um módulo, conferir a linha para saber o que reverificar.

## 1. Matriz entre módulos

| Altera ↓ / Afeta → | modelo-arq | analise | secoes | dim | acoes | vento | cargas | otim | lig | saidas | ger | http | mcp | web | import |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **modelo-e-arquivo** | — | D | | D | D | D | D | D | D | D | I | D | D | I | I |
| **analise** | | — | | D | | | | D | D | D | | D | D | I | |
| **secoes** | D | I | — | D | | | | D | D | D | | D | D | I | D |
| **dimensionamento** | | | | — | | | | D | I | D | | D | D | I | |
| **acoes** | D | I | | I | — | D | D | I | | D | | D | I | I | I |
| **vento** | D | I | | I | I | — | | | | D | I | D | | I | |
| **cargas** (paineis, moveis) | D | I | | | I | D | — | | | D | | D | D | I | |
| **otimizacao** | | | | | | | | — | | | | D | D | I | |
| **ligacoes** (+ detalhamento) | | | | | | | | | — | D | | D | D | I | |
| **saidas** | | | | | | | | | | — | | D | D | I | |
| **geradores** | | | | | | | | | | | — | D | D | I | |
| **servidor-http** | | | | | | | | | | | | — | D | D | |
| **mcp** | | | | | | | | | | | | I | — | I | |
| **interface-web** | | | | | | | | | | | | I | | — | |
| **importacao** | I | | I | | | | | | | | | D | | I | — |
| **revit (ferramentas)** | I | | I | | | | | | | | | | | | — |

Leitura rápida:
- 🟢 `modelo-e-arquivo` e `secoes` são a base: mudam quase tudo.
- 🟢 O formato JSON é o contrato entre motor, interface, MCP, geradores, importadores e exportador Revit. Mudar um campo exige atualizar todos.
- 🟢 `servidor-http` impacta o MCP diretamente (o MCP importa `servidor.api_otimizar` e `lista_perfis`, e depende de `/api/vivo`).

## 2. Impacto das correções decididas (1 a 24)

| Correção | Componente alterado | Reverificar | Testes existentes |
|---|---|---|---|
| 1 ligação longa 83,3 % | ligacoes | calculadora web, MCP `ligacao` | — (criar) |
| 2 edição da NBR 8800 | ligacoes | web (campo novo), MCP, relatório | — (criar) |
| 3, 4 Cb/1,4 (Helwig) | dim/verificar, capacidade | otimização, troca de perfil, relatório, memória da calculadora, regressão | `test_dimensionamento`, `test_regressao` |
| 5 ponte rolante | cargas/moveis, acoes | nº de casos e combinações, MCP `adicionar_cargas`, web | `test_cargas_moveis` |
| 6 título ELS | saidas/calcular | relatório web | — |
| 7 banzo inferior | geradores | web (gerador), MCP `gerar_trelica`, verificar (Lb) | `test_geradores` |
| 8 SC em projeção | geradores | idem; reação esperada em `test_galpao_gera_e_calcula` muda | `test_geradores` |
| 9 recarga no MCP | mcp | consistência com servidor | `test_mcp` |
| 10 versão otimista | servidor-http, mcp, web | sincronia, edição em campo | — (criar) |
| 11 `dividir_barra` | mcp | — | `test_mcp` |
| 12 `remover` em `editar_barras` | mcp | — | `test_mcp` |
| 13 Ctrl+Z vivo | web (app, cad) | sincronia | autoteste `#autoteste` |
| 14 tabelas/referências | web | painéis, cargas | — |
| 15 `salvarEstado` | web | — | — |
| 16 TOL 1 mm | web/cad | snaps, divisão de barras | autoteste |
| 17 cálculo sequencial | web | — | — |
| 18/22 V0 e isopletas | web/vento.js, vento (memória), relatório | — | `test_acoes_vento` |
| 19 `plano_automatico` | analise | — | `test_analise` |
| 20 Anexo E U/Ue eixo fraco | dim (comum, nbr14762, verificar), capacidade | **todas as terças**; otimização; regressão; exemplos | `test_dimensionamento`, `test_regressao`, `test_exercicios_livro` |
| 21 códigos 7/8 `.lsf` | importacao | modelos importados | — |
| 23 segurança HTTP ✅ | servidor-http | web, MCP | `test_servidor_seguranca` |
| 24 spec Revit | (documentação) | — | `test_revit_calcmetal` |
