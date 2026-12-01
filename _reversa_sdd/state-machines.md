# Máquinas de Estado — CalcMetal

> Gerado pelo Reversa (Detetive) em 2026-11-29. Nível: completo.
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA
> O CalcMetal não tem entidades persistidas com campo `status`. Os estados abaixo são de **processo** (ciclo do modelo, sincronia, iterações numéricas) e de **resultado** (situação de barra, ligação, deslocabilidade).

---

## 1. Ciclo do modelo na interface 🟢

Fonte: `web/app.js` (`carregarModelo`, `alterado`, `calcular`), `servidor.py` (`ESTADO`, `recarregar_motor`).

```mermaid
stateDiagram-v2
    [*] --> Vazio
    Vazio --> Carregado: abrir / novo / importar / gerar / modelo vivo
    Carregado --> Editado: alterado()
    Calculado --> Desatualizado: alterado() com RES
    Editado --> Calculando: calcular() / F5
    Desatualizado --> Calculando: calcular() / F5
    Carregado --> Calculando: calcular()
    Calculando --> Calculado: ok
    Calculando --> ErroCalculo: ok=false (erro + texto)
    ErroCalculo --> Editado: alterado()
    Calculado --> Carregado: carregarModelo() zera RES, DIAG, SEL
    Calculado --> SemResultadoNoServidor: recarga do motor zera ESTADO
    SemResultadoNoServidor --> Calculando: calcular()
```

| Estado | Variáveis | Observação |
|---|---|---|
| Carregado | `M`, `ARQ`; `RES = null` | `CAD.aoCarregar` zera desfazer e refazer |
| Editado / Desatualizado | `DESATUALIZADO = true` (só se havia `RES`) | publica no vivo (400 ms) e reagenda prévias |
| Calculando | botão desativado | 🟡 F5 e `calcular: true` do vivo podem disparar outro cálculo; sem número sequencial (correção 17) |
| Calculado | `RES`, `DIAG` | modo de vista passa a `aproveitamento` |
| SemResultadoNoServidor | `ESTADO.res = None` no servidor; a tela ainda mostra `RES` | 🟡 `/api/trocar_perfil`, `/api/ligacoes_auto` respondem "Calcule o modelo primeiro" |

---

## 2. Sincronia do modelo vivo (interface × MCP) 🟢

Fonte: `servidor.py` (`VIVO`), `web/app.js:84-109`, `mcp_calcmetal.py:52-123`.

`VIVO = {versao, modelo, origem, arq, calcular}`. Cada POST incrementa `versao`.

```mermaid
stateDiagram-v2
    [*] --> SemModelo: servidor sobe (versao 0)
    SemModelo --> VersaoN_UI: POST origem=ui
    SemModelo --> VersaoN_Claude: POST origem=claude
    VersaoN_UI --> VersaoN_UI: edição na tela (debounce 400 ms)
    VersaoN_UI --> VersaoN_Claude: MCP publicar()
    VersaoN_Claude --> Aplicando: consultarVivo (1,2 s) vê origem≠ui e modelo diferente
    Aplicando --> VersaoN_UI: carregarModelo + publicarVivo (VIVO_APLICANDO bloqueia eco)
    VersaoN_Claude --> Recalculando: calcular=true
    Recalculando --> VersaoN_UI
```

Regras:
- 🟢 Versão igual ou menor, ou resposta sem `origem`: nada.
- 🟢 `origem 'ui'`: a tela só atualiza a versão.
- 🟢 Modelo de outra origem: `salvarEstado()` e depois `carregarModelo()`. 🔴 `CAD.aoCarregar` zera a pilha, e o Ctrl+Z não desfaz a mudança do Claude (correção 13).
- 🟡 Último a gravar vence. Sem detecção de conflito (correção 10: versão otimista, 409).

### Prioridade de leitura do MCP (`obter`) 🟢
```mermaid
stateDiagram-v2
    [*] --> Interface: GET /api/vivo?desde=-1 com modelo
    [*] --> Memoria: interface fora ou sem modelo
    Memoria --> Reserva: ESTADO.modelo vazio
    Reserva --> Vazio: sem exemplos/_claude_atual.json
```

---

## 3. Instância do servidor 🟢

Fonte: `servidor.py:833-874`, `janela.py`.

```mermaid
stateDiagram-v2
    [*] --> ProcurandoPorta
    ProcurandoPorta --> ProcurandoPorta: porta ocupada (8765..8784)
    ProcurandoPorta --> Falha: nenhuma livre (SystemExit)
    ProcurandoPorta --> Publicado: bind 127.0.0.1 + grava .servidor_url
    Publicado --> Servindo: serve_forever
    Servindo --> Encerrado: Ctrl+C / fechar janela
    Encerrado --> [*]: liberar_url (só se o arquivo ainda for desta instância)
```
- 🟡 Duas instâncias: o `.servidor_url` aponta para a última que subiu. Ao fechar a última, o arquivo some e o MCP passa a trabalhar sem interface, mesmo com a primeira aberta.

### Motor carregado 🟢
```mermaid
stateDiagram-v2
    [*] --> SemRegistro
    SemRegistro --> Atual: 1ª chamada só registra o mtime
    Atual --> Obsoleto: .py do motor editado
    Obsoleto --> Atual: endpoint de cálculo ou /api/recarregar (zera caches e ESTADO)
```
- 🔴 No processo MCP não há essa transição: o motor fica obsoleto até reiniciar o MCP (correção 9).

---

## 4. Desfazer e refazer 🟢

Fonte: `web/cad.js:173-180`.

| Evento | Pilha desfazer | Pilha refazer |
|---|---|---|
| `salvarEstado()` (comandos CAD, vinculação, otimização, troca, painel, apagar combinações) | empilha (máx. 150) | zera |
| Ctrl+Z | desempilha → refazer | empilha |
| Ctrl+Y | empilha | desempilha |
| `carregarModelo` (qualquer origem) | **zera** | **zera** |
| Tabelas, editor de combinações, editor JSON | 🟡 não empilha (correção 15) | — |

---

## 5. Situação de uma barra no dimensionamento 🟢

Fonte: `verificar.py`, `relatorio.js` (`LIM_ALERTA = 0.85`), `calcular.py`.

```mermaid
stateDiagram-v2
    [*] --> Verificando
    Verificando --> Erro: ValueError / ZeroDivisionError (ex.: alma esbelta 8800, Ct ausente)
    Verificando --> Reprovada: razao_total > 1 ou KL/r > 200 na compressão
    Verificando --> Alerta: 0,85 < razao_total ≤ 1
    Verificando --> OK: razao_total ≤ 0,85
```
- `razao_total` = máx(ELU, ELS).
- 🟢 Erro: sem taxa; no MCP vai para o topo com taxa 99.
- 🟢 "Alerta" só existe no relatório da interface. O relatório em texto e o MCP só têm OK / NÃO PASSA.

---

## 6. Tirantes (`so_tracao`) — conjunto ativo 🟢

Fonte: `analise._combinacao_so_tracao`.

```mermaid
stateDiagram-v2
    [*] --> Ativo
    Ativo --> Inativo: alongamento < -1e-12 (rigidez axial × 1e-6)
    Inativo --> Ativo: alongamento ≥ 0 na iteração seguinte
    Ativo --> Estavel: conjunto não muda
    Inativo --> Estavel: conjunto não muda
    Estavel --> [*]
```
- Até 40 iterações; sem estabilizar → aviso.
- Na 2ª ordem: tirante comprimido tem N = 0 e rigidez axial desligada.

---

## 7. Classe de deslocabilidade (2ª ordem) 🟢

Fonte: `analise.preparar_segunda_ordem`.

| B2máx | Classe | Redução `auto` | Efeito |
|---|---|---|---|
| ≤ 1,1 | pequena | 1,0 | — |
| ≤ 1,4 | média | 0,8 | — |
| > 1,4 | grande | 0,8 | aviso "exige análise rigorosa" |

Saídas de erro da iteração: `INSTABILIDADE` (fatoração falha), `2a ordem nao convergiu` (80 iterações), matriz tangente não positiva definida (Cholesky até 3000 GDL).

---

## 8. Otimização de perfis 🟢

Fonte: `otimizar.otimizar`.

```mermaid
stateDiagram-v2
    [*] --> Rodada1: esforços atuais
    Rodada1 --> Reanalise: escolhe o mais leve que passa por grupo
    Reanalise --> RodadaN: análise refeita
    RodadaN --> Reanalise: algum grupo reprovado sobe de perfil
    RodadaN --> Convergiu: nada muda
    RodadaN --> LimiteIter: 5 rodadas
    Convergiu --> VerificacaoFinal
    LimiteIter --> VerificacaoFinal
    VerificacaoFinal --> Otimizado
    VerificacaoFinal --> MantidoOriginal: original passava e o resultado é pior
```
- Grupo sem candidato que passe: `sem_solucao` + perfil mais pesado da família.

---

## 9. Ligação soldada de treliça 🟢

Fonte: `detalhamento.py:443-578`.

```mermaid
stateDiagram-v2
    [*] --> SemDados: sem geometria da seção
    [*] --> Dimensionando
    Dimensionando --> NaoAtende: nenhum l ≤ 3000 mm atende
    Dimensionando --> Ok
    Ok --> Verificar: momento fora do plano > 0,05 kN·m em barra não rotulada
    Ok --> NaoCabe: l > h0/sen θ (após padronização)
```
- Status: `sem dados`, `ok`, `nao atende`, `verificar`, `nao cabe`. Avisos paralelos: θ < 30°, sobreposição (g < 0), emenda, sem banzo, apoio.

---

## 10. Combinação 🟢

Fonte: `arquivo.de_dict`, `acoes.gerar`, `app.js` (`renderCombos`).

| `gerar_combinacoes` | Automáticas | Manuais |
|---|---|---|
| `true` | todas, menos as desativadas por chave | substituídas |
| `'ELS'` | só ELS | ELU mantidas |
| `false` | nenhuma | só as do usuário |

```mermaid
stateDiagram-v2
    [*] --> Automatica
    Automatica --> Desativada: usuário desmarca (chave em combinacoes_desativadas)
    Desativada --> Automatica: usuário marca
    Automatica --> Removida: caso some do modelo (chave muda)
    [*] --> Manual
    Manual --> Manual: caso inexistente descartado com aviso
    Manual --> Removida: fica vazia
```
- 🟢 Tipo da manual: `_tipo` explícito, senão `ELS_rara` se o nome começa com "ELS", senão `ELU`.

---

## 11. Importação `.lsf` 🟢

`Leitura TEXT4 → Árvore de blocos → Modelo CalcMetal (não salvo) → Revisão do usuário → Salvo em exemplos/importados/`.
- O modelo importado abre como `importados/<nome>.json (não salvo)` e mostra `avisos_importacao` na aba Seleção.
