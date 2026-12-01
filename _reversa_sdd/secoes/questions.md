# Seções e Catálogo de Perfis, Questões em Aberto

> Unit `secoes` · Reversa (Redator) · 2026-11-29
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Q-01 🔴 Gravação de `perfis_usuario.json`

**Fato (🟢):** `salvar_perfil_usuario` e `excluir_perfil_usuario` gravam com `open(..., 'w')` direto (`secoes.py:642-644,651-653`). `perfis_usuario()` devolve `{}` quando a leitura falha (`except (OSError, ValueError)`, `secoes.py:607-612`).

**Risco:** uma falha no meio da gravação (queda de energia, disco cheio, duas gravações ao mesmo tempo vindas da interface e do MCP) deixa o JSON truncado. Na próxima leitura, todos os "Meus perfis" somem sem aviso. Modelos que usam esses nomes caem na interpretação pelo nome ou dão erro de perfil não reconhecido.

**Pergunta:** adotar gravação atômica (arquivo temporário + `os.replace`) e avisar quando o arquivo existir mas não puder ser lido, em vez de devolver `{}` em silêncio?

**Sugestão do Redator:** sim nas duas partes. Manter uma cópia `.bak` da versão anterior a cada gravação.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.
