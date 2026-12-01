# Otimização de Perfis e Calculadora de Capacidade, Questões em Aberto

> Unit `otimizacao` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Q-01 🟡 Grupo listado em `sem_solucao` mesmo passando no fim

**Fato (🟢):** quando nenhum candidato passa numa rodada, o grupo entra em `sem` e recebe o perfil mais pesado (`otimizar.py:146-148`). Nas rodadas seguintes, um grupo com taxa ≤ limite é pulado (`otimizar.py:133-134`), e só sai de `sem` quando uma escolha acontece (`otimizar.py:150`). No fim, `sem_solucao` = `sem` + grupos com taxa final > limite (`otimizar.py:168-172`).

**Cenário:** rodada 1, com os esforços originais, nenhum perfil da família passa; o grupo recebe o mais pesado. A análise refeita (outros grupos mudaram de rigidez) mostra que esse perfil passa. O grupo fica aprovado e mesmo assim aparece em "sem solução".

**Risco:** só de informação: o usuário acha que precisa intervir num grupo que já passa (e talvez pudesse ter um perfil mais leve).

**Pergunta:** montar `sem_solucao` só a partir da taxa final (grupos com taxa > limite)?

**Sugestão do Redator:** sim. E, opcionalmente, marcar o grupo como "aprovado com o perfil mais pesado da família" para o usuário saber que vale tentar outra família.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-02 🟡 Cache de seções sem invalidação

**Fato (🟢):** `_SEC` guarda `S.por_nome(nome)` pela vida do processo (`otimizar.py:41-47`). `aplicar` grava `m.secoes[nome] = _sec(nome)` quando o perfil escolhido não está no modelo (`otimizar.py:108-109`). O servidor recarrega o motor a quente (ADR-014), mas um perfil do usuário editado na mesma sessão continua com as propriedades antigas nesse cache.

**Risco:** a otimização escolhe com as propriedades antigas de um perfil do usuário editado; o cálculo seguinte usa as novas.

**Pergunta:** limpar `_SEC` a cada chamada de `otimizar` (custo pequeno) ou invalidar quando `perfis_usuario.json` mudar?

**Sugestão do Redator:** limpar no início de cada `otimizar`.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-03 🟡 `lim_flecha` ausente no servidor desliga o ELS

**Fato (🟢):** `capacidade(..., lim_flecha=250)` tem padrão 250, mas `api_capacidade` usa `float(c.get('lim_flecha') or 0)` (`servidor.py:553`): sem o campo, a calculadora não verifica flecha.

**Risco:** baixo se a interface sempre envia o campo; chamadas pelo MCP ou por script sem o campo devolvem só o ELU, que pode ser maior que o limite de flecha.

**Pergunta:** usar 250 quando o campo estiver ausente e 0 só quando vier 0 explícito?

**Sugestão do Redator:** sim.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-04 🟡 Calculadora sem testes automatizados

**Fato (🟢):** nenhum teste em `tests/` chama `capacidade` ou `curva` (busca por "capacidade" em `tests/*.py`).

**Risco:** a correção 3 (ajuste de Cb) vai mudar resultados da calculadora sem uma base de comparação.

**Pergunta:** criar os testes TT-06 e TT-07 antes da correção 3, para registrar os resultados atuais?

**Sugestão do Redator:** sim; usar os mesmos 2 ou 3 casos manuais que o usuário pediu para validar a correção 20 (Anexo E).

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.
