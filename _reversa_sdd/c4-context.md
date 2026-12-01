# C4 — Nível 1: Contexto — CalcMetal

> Gerado pelo Reversa (Arquiteto) em 2026-11-29. Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

```mermaid
flowchart TB
    eng["👤 Engenheiro estrutural<br/>(usuário único)<br/>modela, calcula, detalha, assina a ART"]
    claude["🤖 Claude (Claude Code / Desktop)<br/>operador delegado via MCP"]

    calc[["CalcMetal<br/>análise 3D e dimensionamento de aço<br/>NBR 14762 · NBR 8800 · NBR 6123 · NBR 8681<br/>(programa local, Windows)"]]

    mcalc[("mCalcLSF (Stabile)<br/>projetos .lsf, Perfis.vis / Perfis.geo, Lsf.mru")]
    revit[("Autodesk Revit + pyRevit<br/>modelo BIM da estrutura")]
    cad[("AutoCAD / leitor DXF")]
    nav[("Navegador padrão / impressora<br/>relatório, PDF")]
    excel[("Planilha (Excel)<br/>CSV ; com vírgula decimal")]
    normas[/"Normas ABNT (texto)<br/>acervo de normas do usuário"/]
    ext["⚠️ Página de outro site aberta no navegador<br/>(ameaça; bloqueada desde 2026-11-29)"]

    eng -- "interface gráfica (janela pywebview ou navegador)<br/>CLI .bat" --> calc
    claude -- "MCP stdio JSON-RPC 2.0<br/>24 ferramentas" --> calc
    eng -- "conversa" --> claude
    calc -- "lê .lsf (TEXT4) e catálogo de perfis" --> mcalc
    revit -- "exporta JSON CalcMetal (botão pyRevit)" --> calc
    calc -- "DXF R12" --> cad
    calc -- "HTML do relatório e da memória do vento" --> nav
    calc -- "CSV de dimensionamento, envoltória, lista de material, plano de corte" --> excel
    normas -. "conferência manual das tabelas transcritas" .-> calc
    ext -. "POST para 127.0.0.1 (recusado: Host/Origin)" .-> calc
```

## Atores e sistemas

| Elemento | Tipo | Relação | Confiança |
|---|---|---|---|
| Engenheiro | pessoa | dono do modelo, responsável técnico | 🟢 |
| Claude | agente | edita e calcula o mesmo modelo aberto na tela, pelo MCP | 🟢 |
| mCalcLSF | sistema externo local | fonte do acervo `.lsf` e do catálogo de laminados (só leitura) | 🟢 |
| Revit/pyRevit | sistema externo local | fonte da geometria de projetos novos (`ferramentas/revit_extrair.py`) | 🟢 |
| AutoCAD / leitor DXF | consumidor | desenho com perfis e taxas | 🟢 |
| Navegador / impressora | consumidor | relatório e memória de cálculo em HTML/PDF | 🟢 |
| Planilha | consumidor | CSVs com `;` e vírgula decimal | 🟢 |
| Normas ABNT | referência | tabelas transcritas no código e conferidas à mão | 🟡 |
| Página externa | ameaça | antes podia disparar POST; agora recusada (correção 23) | 🟢 |

Não há nuvem, banco de dados, autenticação nem integração de rede com terceiros. 🟢
