# ADRs retroativos — CalcMetal

> ADR retroativo gerado pelo Reversa (Detetive) em 2026-11-29.
> Projeto sem Git: reconstruído pelo código, comentários e registros das sessões de desenvolvimento.
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

| # | Decisão | Status |
|---|---|---|
| [001](001-motor-python-local-sem-framework.md) | Motor Python local, interface web sem framework | Aceito |
| [002](002-json-unico-unidades-internas.md) | JSON único para arquivo, interface e MCP, em kN·m·rad | Aceito |
| [003](003-sem-termo-torcao-na-rigidez-geometrica.md) | Rigidez geométrica sem o termo de torção | Aceito |
| [004](004-norma-pelo-tipo-de-secao.md) | Norma de dimensionamento escolhida pelo tipo de seção | Aceito |
| [005](005-fsm-proprio-para-local-e-distorcional.md) | Método das Faixas Finitas próprio, com cache em disco | Aceito |
| [006](006-grupos-exclusivos-e-chave-da-combinacao.md) | Grupos mutuamente exclusivos e combinação identificada pela chave | Aceito |
| [007](007-edicoes-de-referencia-6123-2023-e-8800-2024.md) | Edições de referência: NBR 6123:2023 e NBR 8800:2024 | Aceito |
| [008](008-vento-em-dois-modos-e-casos-locais.md) | Vento em modo pórtico e modo painéis, com casos locais VLOC | Aceito |
| [009](009-paineis-por-faixa-de-influencia.md) | Cargas de área por faixa de influência e trapézio equivalente | Aceito |
| [010](010-segunda-ordem-forcas-nocionais-e-reducao-automatica.md) | 2ª ordem com forças nocionais e redução de rigidez automática | Aceito |
| [011](011-tirantes-por-conjunto-ativo.md) | Tirantes só à tração por iteração de conjunto ativo | Aceito |
| [012](012-modelo-vivo-compartilhado-ui-mcp.md) | Modelo vivo compartilhado entre a interface e o MCP | Aceito (com correções decididas) |
| [013](013-mcp-proprio-sem-sdk.md) | Servidor MCP próprio, sem SDK | Aceito |
| [014](014-recarga-a-quente-e-porta-alternativa.md) | Recarga a quente do motor e porta alternativa | Aceito |
| [015](015-carga-desestabilizante.md) | Carga desestabilizante na mesa superior | Substituição decidida (correções 3 e 4), não implementada |
| [016](016-trelicas-soldadas-gusset-opcional.md) | Ligações de treliça soldadas, gusset só por escolha do usuário | Aceito |
| [017](017-otimizacao-monotonica-nunca-piora.md) | Otimização monotônica, por família, que nunca piora | Aceito |
| [018](018-esbeltez-limite-reprova.md) | Esbeltez 200 reprova na compressão; 300 na tração só informa | Aceito |
| [019](019-travamento-lateral-por-no.md) | Travamento lateral por nó, seguindo barras alinhadas | Aceito |
| [020](020-importacao-mcalclsf-e-revit.md) | Importação do mCalcLSF por engenharia reversa e do Revit pela API | Aceito |
