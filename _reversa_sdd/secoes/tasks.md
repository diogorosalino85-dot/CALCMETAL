# Seções e Catálogo de Perfis, Tarefas de Implementação

> Unit `secoes` · Reversa (Redator) · 2026-11-29
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

## Pré-requisitos

- [ ] `Secao` da unit `modelo-e-arquivo`.
- [ ] `numpy`.
- [ ] Cópia de `calcmetal/dados/catalogo.json` (ou o importador `ferramentas/importar_catalogo_mcalc.py` e a base do mCalc).
- [ ] Tabelas de referência da NBR 6355 para conferência.

## Tarefas

- [ ] T-01, Implementar `arredondar` e `Cadeia`
  - Origem no legado: `calcmetal/secoes.py:33-83`
  - Critério de pronto: canto de 90° vira arco de 8 segmentos; raio reduzido quando a tangente passa da metade do segmento
  - Confiança: 🟢

- [ ] T-02, Implementar `_int2` e `parede_fina` (A, centroide, inércias, J aberto e Bredt, setorial)
  - Origem no legado: `calcmetal/secoes.py:85-139`
  - Critério de pronto: U enrijecido confere com a NBR 6355; tubo retangular confere com Bredt
  - Confiança: 🟢

- [ ] T-03, Implementar `_finalizar` e `retangulos`
  - Origem no legado: `calcmetal/secoes.py:141-186`
  - Critério de pronto: cantoneira tem alpha = 45° nas abas iguais e y' forte; J de retângulo pela fórmula de RN-09
  - Confiança: 🟢

- [ ] T-04, Implementar `_secao`, `_mm`, `_rm` e os construtores simples (U, Ue, Cr, Ze, Z, L, TR, TUBO)
  - Origem no legado: `calcmetal/secoes.py:188-292`
  - Critério de pronto: `geometria` desenhável; `tubo_circular` exato
  - Confiança: 🟢

- [ ] T-05, Implementar os compostos (CA, IE, 2L, 2U, 2LF, 2RED, CU) com `_composto`, `_espelhar_par`, `_centro_cisalhamento`
  - Origem no legado: `calcmetal/secoes.py:294-431`
  - Critério de pronto: atributos `r_comp`, `componente`, `secao_componente`, `espacado` presentes; fórmulas de Cw e J iguais ao legado
  - Confiança: 🟢

- [ ] T-06, Implementar laminados e maciços (I, ULAM, LLM, T, RET, RED)
  - Origem no legado: `calcmetal/secoes.py:433-496`
  - Critério de pronto: I soldado com J e Cw das fórmulas de `code-analysis.md`; U laminado com espessuras diferentes por segmento
  - Confiança: 🟢

- [ ] T-07, Implementar `catalogo`, `_chave`, `_do_catalogo`
  - Origem no legado: `calcmetal/secoes.py:498-544`
  - Critério de pronto: `W 150 24` e `W 150 x 24` resolvem a mesma chave; `props` prevalecem; `fonte` começa com "catalogo"
  - Confiança: 🟢

- [ ] T-08, Implementar `FAMILIAS`, `_livre` e `construir`
  - Origem no legado: `calcmetal/secoes.py:549-630`
  - Critério de pronto: 21 famílias; E = 0 aceito só no campo de largura total; mensagens de erro iguais
  - Confiança: 🟢

- [ ] T-09, Implementar perfis do usuário (`perfis_usuario`, `salvar_perfil_usuario`, `excluir_perfil_usuario`, `_do_usuario`)
  - Origem no legado: `calcmetal/secoes.py:607-663`
  - Critério de pronto: valida antes de gravar; normaliza espaços; gravação atômica se a decisão de `questions.md` for adotada
  - Confiança: 🟢 (comportamento) / 🔴 (atomicidade)

- [ ] T-10, Implementar `nome_suspeito` e `por_nome`
  - Origem no legado: `calcmetal/secoes.py:666-765`
  - Critério de pronto: todos os exemplos da docstring de `por_nome` resolvem; tabela de despacho igual (RN-16)
  - Confiança: 🟢

- [ ] T-11, Implementar a CLI `perfil.py` (tabela + SVG + `--lista`)
  - Origem no legado: `perfil.py`
  - Critério de pronto: gera `perfis.html` com as linhas e unidades de `LINHAS`
  - Confiança: 🟢

## Tarefas de Teste

- [ ] TT-01, Propriedades de Ue, U, L, Z, TR contra a NBR 6355 (hoje em `tests/test_secoes.py`, 18 testes)
- [ ] TT-02, Todos os exemplos de nome da docstring de `por_nome`
- [ ] TT-03, Precedência: perfil do usuário > catálogo > paramétrico
- [ ] TT-04, Erros: tipo desconhecido, número de dimensões errado, E menor que o ocupado, dimensão nula
- [ ] TT-05, `nome_suspeito` com nome renomeado e com nome limpo
- [ ] TT-06, Arquivo de perfis do usuário corrompido (comportamento decidido em `questions.md`)

## Ordem Sugerida

1. T-01 a T-03 (motor): base de tudo.
2. T-04 a T-06 (famílias).
3. T-07, T-08.
4. T-09 depois da decisão de `questions.md`.
5. T-10, T-11.

## Lacunas Pendentes (🔴)

- Atomicidade e aviso na gravação/leitura de `perfis_usuario.json`. Ver `questions.md`.
