# Fluxograma — `servidor-http`

## Inicialização 🟢

```mermaid
flowchart TD
    A{lançador} -- abrir_interface.bat --> J[janela.py]
    A -- abrir_no_navegador.bat --> S[servidor.main]
    S --> R0[recarregar_motor: registra mtime]
    R0 --> C[criar_servidor]
    J --> C
    C --> P{"porta 8765..8784 livre em 127.0.0.1?"}
    P -- não --> X[SystemExit]
    P -- sim --> U["grava .servidor_url (MCP)"]
    U --> S2{origem}
    S2 -- servidor.py --> B["abre navegador (sem --sem-navegador)"] --> F[serve_forever]
    S2 -- janela.py --> T[thread serve_forever] --> W{pywebview abre?}
    W -- sim --> W1[janela maximizada, downloads, links externos no navegador]
    W -- não --> W2["janela_erro.log + MessageBox (use abrir_no_navegador.bat)"]
    W1 & W2 --> Z[shutdown + liberar_url]
    F --> Z
```

## Requisição POST 🟢

```mermaid
flowchart TD
    A[POST] --> B["lê Content-Length, json.loads"]
    B --> C{rota de cálculo?}
    C -- sim --> D{".py do motor mudou?"}
    D -- sim --> E["recarrega calcmetal*, calcular, perfil; zera caches e ESTADO"]
    D -- não --> F
    E --> F[despacha a rota]
    C -- não --> F
    F --> G{rota existe?}
    G -- não --> H[404]
    G -- sim --> I[api_*]
    I -- exceção --> K["200 {ok:false, erro, detalhe}"]
    I --> L["_num: numpy → JSON, NaN → null"]
    L --> M["200 {ok:true, ...}"]
```

## `api_trocar` (prévia de troca de perfil) 🟢

```mermaid
flowchart TD
    A[barra] --> B{último cálculo existe?}
    B -- não --> E[erro: calcule primeiro]
    B -- sim --> C[esforços ELU da barra em 21 pontos]
    C --> D["candidatos: mesmo grupo (ou Meus perfis), mesmo tipo, h ≤ h_max, b ≤ b_max"]
    D --> F["pré-filtro: N/(A·fyd) + My/(k·Wy·fyd) + Mz/(k·Wz·fyd) ≤ 1 (k 1,0 / 1,7)"]
    F --> G[ordena por kg/m]
    G --> H{"8 aprovados ou 20 s?"}
    H -- não --> I["verificar_barra(sec=candidato), sem reanálise"] --> H
    H -- sim --> J["resultado + confiavel = barra rotulada (treliça)"]
```
