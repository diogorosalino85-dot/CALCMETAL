# ADR-020: Importação do mCalcLSF por engenharia reversa e do Revit pela API

> ADR retroativo gerado pelo Reversa (Detetive) em 2026-11-29.
> Projeto sem Git: reconstruído pelo código, comentários e registros das sessões de desenvolvimento.
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

- **Status:** Aceito
- **Data / origem:** 🟢 `.lsf` antes de 2026-11-14; Revit em 2026-11-27

## Contexto
O acervo do usuário está em `.lsf` (mCalcLSF) e os projetos novos nascem no Revit. O IFC do Revit perde eixo, perfil e conectividade.

## Decisão
- `.lsf`: leitor do formato TEXT4 obtido por engenharia reversa (`../lsf_reader.py`, fora do projeto), importação com avisos de tudo que não é convertido.
- Catálogo de laminados gerado a partir da instalação local do mCalcLSF (sobrescrita total).
- Revit: exportação direta pela API (pyRevit), não por IFC.

## Consequências
- 🟢 Reaproveita o acervo e o catálogo.
- 🟡 `lsf_reader.py` fora da pasta quebra a importação se o projeto for movido.
- 🟡 Molas e carga trapezoidal sem conversão; códigos 7/8 não confirmados.
- 🟡 Exportador Revit não mapeado pelo Scout.

## Evidência
`ferramentas/importar_lsf.py`, `ferramentas/revit_calcmetal.py`, memória `revit-exportador`
