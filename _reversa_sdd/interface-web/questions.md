# Interface web do CalcMetal, Questões Abertas

> Unit `interface-web` · Reversa (Redator) · 2026-11-30
> Itens que dependem de validação humana. As correções já decididas (RF-IW-C1 a C6) estão em `requirements.md` e não se repetem aqui.

## Q-01 🔴 Isopletas de V0 por estado: NBR 6123:1988 ou 2023?

A tabela `AV_UF` (`vento.js`) cita as isopletas da NBR 6123:1988. O resto do projeto usa a NBR 6123:2023 (memória do vento, S3). Conferir se o mapa de isopletas mudou na edição 2023 e atualizar a referência e os valores.

**Status:** 🔴 lacuna mantida em 2026-11-30 (Revisor): depende da norma ou de arquivo do usuário; listada em `_reversa_sdd/gaps.md`.

## Q-02 🟡 Localizar: faixa truncada sem aviso

`b1-10000` busca só b1 a b5000 e não avisa (`app.js:883`). Avisar o truncamento, ou manter?

**Status:** ✅ decidido em 2026-11-30 (Revisor): avisar quando a busca for truncada em 5000.

## Q-03 🟡 `confirm()` e `alert()` nativos no pywebview

Otimizar perfis, apagar e substituir combinações usam diálogos nativos, que bloqueiam a janela do pywebview. Trocar pelo `modal()` próprio?

**Status:** ✅ decidido em 2026-11-30 (Revisor): trocar `confirm()`/`alert()` nativos por modal próprio.

## Q-04 🟡 Erros do modelo ao vivo engolidos

`consultarVivo` descarta todo erro em silêncio. Se o servidor cair, a interface não avisa e as edições do Claude deixam de chegar. Mostrar um indicador de conexão?

**Status:** ✅ decidido em 2026-11-30 (Revisor): mostrar os erros do modelo ao vivo na barra de status.

## Q-05 🟡 `/api/relatorio_salvar` sem uso

A rota existe no servidor (`servidor.py:816`) e a interface não a chama. Ligar a um botão "salvar relatório na pasta do modelo" ou remover? Ver também `servidor-http/Q-02`.

**Status:** ✅ decidido em 2026-11-30 (Revisor): manter a rota `/api/relatorio_salvar` e documentá-la.

## Q-06 🟡 Sem testes de JavaScript

Só existe o autoteste embutido (`#autoteste`). As correções C1 a C5 mexem em topologia e desfazer. Criar testes automatizados (por exemplo, rodar `#autoteste` no pywebview ou num navegador sem tela) antes de aplicar?

**Status:** ✅ decidido em 2026-11-30 (Revisor): sem testes de JavaScript por ora; limitação conhecida.

