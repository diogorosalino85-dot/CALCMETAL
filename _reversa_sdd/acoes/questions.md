# Ações e Combinações, Questões em Aberto

> Unit `acoes` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Q-01 🔴 `gerar_combinacoes: true` apaga as combinações manuais

**Fato (🟢):** `arquivo.de_dict` lê primeiro as combinações manuais de `combinacoes` (`arquivo.py:94-106`). Depois, com `gerar_combinacoes: true`, chama `Modelo.gerar_combinacoes(None)`, que faz `self.combinacoes.clear()` (`modelo.py:176-177`). Só com `gerar_combinacoes: "ELS"` as manuais ficam.

**Risco:** um JSON editado à mão (ou pelo MCP) com `gerar_combinacoes: true` e uma combinação manual extra (por exemplo, uma ELU com permanente parcialmente favorável, que o gerador não faz, ver RN-13) perde essa combinação sem aviso. O usuário pensa que ela foi verificada.

**Pergunta:** manter as manuais junto com as automáticas quando `gerar_combinacoes: true`, ou ao menos avisar em `avisos_combinacoes` que foram descartadas?

**Sugestão do Redator:** manter as manuais e somar às automáticas (manual com o mesmo nome de uma automática prevalece). Se preferir o comportamento atual, gerar o aviso.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-02 🟡 Validação de `gama` e `psi`

**Fato (🟢):** `_info` usa `g[0]`, `g[1]` em `gama` de permanente e `tuple(psi)` sem conferir o tamanho (`acoes.py:58-59,63-65`). Um `gama` escalar em permanente gera `TypeError`; um `psi` com 2 valores gera `IndexError` depois, na geração.

**Risco:** baixo. Mensagem de erro sem o nome do caso, difícil de achar num modelo grande.

**Pergunta:** validar `gama` (lista de 2 números na permanente, número na variável) e `psi` (3 números entre 0 e 1) com `ErroAcoes` citando o caso?

**Sugestão do Redator:** sim.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.
