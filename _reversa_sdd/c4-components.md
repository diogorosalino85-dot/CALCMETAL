# C4 — Nível 3: Componentes — CalcMetal

> Gerado pelo Reversa (Arquiteto) em 2026-11-29. Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## 1. Motor de cálculo (`calcmetal/`)

```mermaid
flowchart TB
    subgraph entrada["Entrada"]
        arquivo["arquivo.de_dict<br/>JSON → Modelo (pipeline fixo)"]
        modelo["modelo<br/>Modelo, No, Barra, Secao, Material, cargas"]
        materiais["materiais<br/>ACOS"]
        secoes["secoes<br/>parede fina, famílias, catálogo, por_nome"]
    end
    subgraph pre["Pré-processadores de carga"]
        moveis["moveis<br/>trem-tipo → casos por posição"]
        paineis["paineis<br/>área → cargas lineares"]
        vento["vento<br/>NBR 6123: pórtico / painéis / VLOC / memória"]
        acoes["acoes<br/>γ, ψ, combinações ELU/ELS, chave"]
    end
    subgraph nucleo["Análise"]
        elemento["elemento<br/>12 GDL, Kg, cargas equivalentes"]
        analise["analise<br/>rigidez direta, 2ª ordem, tirantes, envoltória"]
    end
    subgraph dim["Dimensionamento"]
        comum["comum<br/>Ne, Me, Cb, χ, Z, compostos"]
        fsm["fsm<br/>faixas finitas (local/distorcional)"]
        n14762["nbr14762<br/>MRD"]
        n8800["nbr8800<br/>Q, FLT/FLM/FLA"]
        verificar["verificar<br/>ELU/ELS por barra, Lb travados"]
    end
    subgraph serv["Serviços"]
        otimizar["otimizar"]
        capacidade["capacidade<br/>calculadora"]
        ligacoes["ligacoes<br/>parafuso, solda, placa"]
        detalhamento["detalhamento<br/>soldas de treliça, gusset"]
        lista["lista_material<br/>peças, marcas, corte, conjuntos"]
        dxf["dxf"]
        geradores["geradores<br/>galpão, treliça → JSON"]
    end

    arquivo --> modelo & secoes & materiais & moveis & paineis & vento & acoes
    vento --> paineis
    secoes --> modelo
    analise --> elemento & modelo
    verificar --> analise & comum & n14762 & n8800
    n14762 --> comum & fsm
    n8800 --> comum
    otimizar --> verificar & analise & secoes
    capacidade --> n14762 & n8800 & comum
    detalhamento --> ligacoes & analise
    lista --> detalhamento
    dxf --> modelo
```

| Componente | Arquivo(s) | Responsabilidade | Conf. |
|---|---|---|---|
| Leitura | `arquivo.py` | JSON → Modelo, ordem fixa dos pré-processadores | 🟢 |
| Modelo | `modelo.py`, `materiais.py` | entidades, validação, geração de combinações | 🟢 |
| Seções | `secoes.py` | propriedades geométricas, catálogo, perfis do usuário | 🟢 |
| Cargas | `paineis.py`, `moveis.py` | cargas de área e móveis | 🟢 |
| Vento | `vento.py` | NBR 6123:2023 | 🟢 |
| Ações | `acoes.py` | NBR 8681 / 8800 Tab. 1-2 | 🟢 |
| Análise | `elemento.py`, `analise.py` | 1ª e 2ª ordem | 🟢 |
| Dimensionamento | `dimensionamento/*` | NBR 14762, NBR 8800, FSM, ELS | 🟢 |
| Otimização / calculadora | `otimizar.py`, `capacidade.py` | troca de perfis; barra isolada | 🟢 |
| Ligações | `ligacoes.py`, `detalhamento.py` | calculadora e soldas automáticas | 🟢 |
| Saídas | `lista_material.py`, `dxf.py`, `calcular.py` | material, desenho, relatório texto/CSV | 🟢 |
| Geradores | `geradores.py` | modelos paramétricos | 🟢 |

## 2. Servidor HTTP (`servidor.py`)

```mermaid
flowchart LR
    req["Requisição"] --> guarda["Manipulador._recusa<br/>Host · Origin · Sec-Fetch-Site · Content-Type"]
    guarda --> rotas["do_GET / do_POST<br/>tabela de rotas if/elif"]
    rotas --> recarga["recarregar_motor<br/>mtime dos .py"]
    rotas --> fachadas["api_* (calcular, resultado, otimizar, trocar,<br/>capacidade, vento_assistente, paineis, ligacoes_auto,<br/>lista_material, dxf, combinacoes)"]
    rotas --> vivo["VIVO (versão, modelo, origem)"]
    rotas --> arq["_dentro (exemplos/) · _caminho_lsf"]
    rotas --> estat["estáticos web/ · /relatorio_temp (CSP sandbox)"]
    fachadas --> estado["ESTADO (último cálculo)"]
    fachadas --> perfis["lista_perfis (cache _LISTA)<br/>Perfis.vis + catálogo + redondos"]
```

## 3. Servidor MCP (`mcp_calcmetal.py`)

```mermaid
flowchart LR
    stdin["stdin (linha JSON)"] --> tratar["tratar: initialize · ping · tools/list · tools/call"]
    tratar --> ferr["24 ferramentas t_*"]
    ferr --> obter["obter(): vivo → memória → _claude_atual.json → vazio"]
    ferr --> publicar["publicar(): valida cópia → POST /api/vivo → grava reserva"]
    ferr --> geo["_no_em, _ref_no (TOL 1 mm), dividir, remover"]
    ferr --> exec["_executar → calcular.executar (motor local)"]
    ferr --> otm["servidor.api_otimizar"]
    tratar --> stdout["_OUT (stdout real)"]
```

## 4. Interface web (`web/`)

```mermaid
flowchart TB
    un["unidades.js<br/>UN: kN/kgf, m/cm"] --> app
    app["app.js<br/>estado M/RES, api(), vivo, abas, tabelas,<br/>cálculo, diagramas, otimizar, troca, combinações, geradores"]
    cad["cad.js<br/>linha de comando, snaps, topologia, desfazer"]
    cam["camadas.js"]
    vin["vinculos.js<br/>paleta, monkey patch de renderSelecao"]
    mv["memoria_vento.js"]
    rel["relatorio.js"]
    ven["vento.js<br/>assistente, AV_UF"]
    pai["paineis.js"]
    calc["calculadora.js"]
    fer["ferramentas.js<br/>ligações, lista, DXF, recarregar"]
    app --> cad --> cam --> vin --> mv --> rel --> ven --> pai --> calc --> fer
```
🟡 A seta representa a ordem de carga em `index.html`, que é um contrato implícito: cada script usa globais dos anteriores.
