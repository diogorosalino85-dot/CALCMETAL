# ERD — CalcMetal

> Gerado pelo Reversa (Arquiteto) em 2026-11-29. Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA
> Não há banco de dados. As "entidades" são os objetos do JSON do modelo (persistido em `exemplos/*.json`) e os arquivos de dados de `calcmetal/dados/`. As chaves são `id` inteiros (nós, barras) ou nomes (seções, materiais, casos, combinações). Não há integridade referencial no disco: a validação acontece na leitura (`Modelo.validar`, `de_dict`).
> Campos completos: `data-dictionary.md`.

## 1. Modelo estrutural (JSON)

```mermaid
erDiagram
    MODELO ||--o{ NO : "nos"
    MODELO ||--o{ BARRA : "barras"
    MODELO ||--o{ MATERIAL : "materiais"
    MODELO ||--o{ SECAO_DECLARADA : "secoes"
    MODELO ||--o{ CAMADA : "camadas"
    MODELO ||--o{ CASO : "casos (implícitos)"
    MODELO ||--o{ COMBINACAO : "combinacoes"
    MODELO ||--o| VENTO : "vento"
    MODELO ||--o{ PAINEL : "paineis"
    MODELO ||--o{ CARGA_MOVEL : "cargas_moveis"
    MODELO ||--o| DETALHAMENTO : "detalhamento"
    MODELO ||--o{ COTA : "cotas"

    NO ||--o{ BARRA : "ni"
    NO ||--o{ BARRA : "nf"
    BARRA }o--|| PERFIL : "secao (nome)"
    BARRA }o--o| MATERIAL : "material (nome)"
    BARRA }o--o| CAMADA : "camada (nome)"

    CASO ||--o| ACAO : "acoes[caso]"
    CASO ||--o{ CARGA_NODAL : "caso"
    CASO ||--o{ CARGA_BARRA : "caso"
    CASO ||--o{ CARGA_PONTUAL : "caso"
    NO ||--o{ CARGA_NODAL : "no"
    BARRA }o--o{ CARGA_BARRA : "barra (int ou lista)"
    BARRA ||--o{ CARGA_PONTUAL : "barra"

    COMBINACAO }o--o{ CASO : "fator por caso"

    PAINEL }o--|{ NO : "nos (≥3, coplanares)"
    PAINEL ||--o{ CARGA_PAINEL : "cargas"
    CARGA_PAINEL }o--|| CASO : "caso"
    PAINEL }o--o{ BARRA : "receptoras (ids ou camada)"

    CARGA_MOVEL }o--|{ BARRA : "caminho (sequência)"
    CARGA_MOVEL ||--|{ RODA : "rodas {F, d}"
    CARGA_MOVEL ||--|{ CASO : "gera <nome>@<pos>"

    VENTO }o--o{ BARRA : "barras (modo pórtico)"
    VENTO }o--o{ PAINEL : "papeis (modo painéis)"
    VENTO ||--|{ CASO : "gera V90E/V+X/VLOC..."

    DETALHAMENTO }o--o{ NO : "gussets"

    MODELO {
        string descricao
        string peso_proprio "PP ou null"
        string material_padrao
        dict flambagem_padrao
        dict analise "segunda_ordem, imperfeicoes, reducao_rigidez"
        mixed gerar_combinacoes "true | ELS | false"
        list combinacoes_desativadas "chaves acoes.chave"
        string camada_atual
        list avisos_importacao
    }
    NO {
        int id PK
        float x "m"
        float y "m"
        float z "m"
        mixed apoio "livre|engaste|articulado|rolete_z|[6]"
        list molas "6 valores"
        bool travado
    }
    BARRA {
        int id PK
        int ni FK
        int nf FK
        string secao FK
        string material FK
        float beta "graus"
        mixed lib_i "nenhuma|rotula|[6]"
        mixed lib_f
        dict flambagem "Ky Kz Kt Ly Lz Lt Lb Cb a Ct_An ligacao aplicacao"
        string funcao
        float limite_flecha
        bool so_tracao
        string camada FK
    }
    PERFIL {
        string nome PK
        string tipo "família"
        string fonte "usuario|catalogo|calculado"
    }
    MATERIAL {
        string nome PK
        float E
        float G
        float gamma
        float fy
        float fu
    }
    ACAO {
        string natureza "permanente|variavel"
        string categoria
        string grupo "exclusão mútua"
        list psi
        mixed gama
        bool local "VLOC"
    }
    COMBINACAO {
        string nome PK
        string _tipo "ELU|ELS_rara|ELS_freq|ELS_qp"
        dict fatores "caso→fator"
    }
    CARGA_BARRA {
        string caso FK
        mixed barra FK
        list q "kN/m"
        list qf
        string sistema "global|local"
        float a
        float b
    }
    PAINEL {
        list nos FK
        mixed distribuicao "1|2"
        dict receptoras
        string nome
    }
    CARGA_PAINEL {
        string caso FK
        float valor "kN/m2"
        string direcao "Z|normal|dentro"
        string area "real|projetada"
    }
    CARGA_MOVEL {
        string nome PK
        list barras FK
        list rodas
        float passo
        bool dois_sentidos
        dict acao
    }
    VENTO {
        string modo "paineis | (pórtico)"
        float V0
        float S1
        string categoria
        int grupo_S3
        list cpi
        float a
        float b
        float h
    }
```

## 2. Dados persistentes fora do modelo

```mermaid
erDiagram
    CATALOGO ||--o{ PERFIL_CATALOGO : "nome normalizado"
    PERFIS_USUARIO ||--o{ PERFIL_USUARIO : "nome"
    FSM_CACHE ||--o{ TENSAO_CRITICA : "nome|E|A|Iy|v1"
    PERFIL_USUARIO }o--|| FAMILIA : "familia (FAMILIAS)"
    PERFIL_CATALOGO {
        string tipo "W HP IPE HE CS CVS VS ULAM LLM WT"
        list dims "mm"
        dict props "só W/HP: A Iy Iz Wy Wz J Cw massa"
    }
    PERFIL_USUARIO {
        string familia FK
        list dims "mm; E dos compostos pode ser 0"
        float ri
    }
    TENSAO_CRITICA {
        float local "por caso N +My -My +Mz -Mz"
        float distorcional
    }
```

| Arquivo | Escrita | Atômica | Observação |
|---|---|---|---|
| `exemplos/*.json` | servidor `/api/salvar`, MCP `salvar_modelo`, CLI | não | 🟢 restrito a `exemplos/` |
| `catalogo.json` | `importar_catalogo_mcalc.py` (sobrescrita total) | não | 🟢 866 entradas |
| `perfis_usuario.json` | `/api/perfil_salvar`, `/api/perfil_excluir` | não | 🔴 falha no meio corrompe; leitura devolve `{}` em silêncio |
| `fsm_cache.json` | motor, a cada perfil novo | não | 🟡 erros ignorados |
| `.servidor_url` | servidor | não | 🟢 lido pelo MCP |

## 3. Regras de integridade (aplicadas na leitura) 🟢
- `BARRA.ni`, `nf` → `NO.id` existentes e diferentes.
- `BARRA.secao` → perfil resolvível (`por_nome`); senão erro "Perfil ... não reconhecido".
- Carga → nó/barra existentes; caso com carga → `ACAO` obrigatória (exceto PP).
- `COMBINACAO` com caso inexistente → caso descartado com aviso.
- `PAINEL.nos` coplanares (tolerância 20 mm ou 0,5 %).
- 🔴 A interface permite editar `id` na tabela sem atualizar referências (correção 14).
