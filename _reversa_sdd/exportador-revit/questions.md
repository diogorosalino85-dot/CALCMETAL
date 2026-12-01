# Exportador Revit, Questões em Aberto

> Unit `exportador-revit` · Reversa (Redator) · 2026-11-30
> Escala: 🟢 CONFIRMADO · 🟡 INFERIDO · 🔴 LACUNA

Lacunas que dependem de decisão do usuário. Nenhuma altera código até ser decidida.

## Q-01 🔴 Perfil: parâmetro ausente quebra a exportação; nome não validado

**Fato (🟢):** `_par` devolve `None` quando o tipo não tem o parâmetro (`revit_extrair.py:30-32`). Para U, Ue e TR o `None` entra em `dims` e `_g(None)` faz `'%.2f' % None` → `TypeError` (`revit_calcmetal.py:60-75`). Além disso, o nome gerado nunca passa por `secoes.por_nome`: um perfil fora do catálogo só falha depois, no CalcMetal.

**Risco:** uma família com parâmetro renomeado interrompe a exportação inteira sem dizer qual peça. Um nome inválido só aparece no cálculo.

**Sugestão do Redator:** cair para o nome do tipo quando faltar dimensão, e validar com `secoes.por_nome` (dentro de `try`), gerando aviso com o id Revit. Atenção: `secoes` exige CPython 3 (f-strings); no IronPython a validação teria de ser opcional.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-02 🟡 Direção livre do apoio deslizante

**Fato (🟢):** o apoio deslizante libera X ou Y global pela componente horizontal dominante da **primeira** barra que chega ao nó (`revit_calcmetal.py:241-249`). Num nó com banzo e diagonal, a escolha depende da ordem das peças. Treliça girada na planta (ex.: 45°) fica com a liberação no eixo global errado. O 1º apoio articulado também depende da ordem dos pilares no documento.

**Risco:** reação horizontal falsa ou mecanismo, conforme o caso.

**Sugestão do Redator:** usar a barra mais horizontal que toca o nó (ou a direção do vão entre os apoios) e avisar quando a direção não for alinhada a X ou Y.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-03 🟡 Travamento: ponta da barra e quais peças contam

**Fato (🟢):** a trava marca a ponta da barra mais próxima do cruzamento, não o ponto de cruzamento (`revit_calcmetal.py:225-232`). Se a terça cruza o meio de um trecho sem nó, o travamento é atribuído a um nó a até meio trecho de distância. Contam como trava **todas** as peças de quadro estrutural não selecionadas e não de concreto (`revit_extrair.py:127-135`), inclusive outras treliças e vigas que só tocam o nó.

**Risco:** `Lt`/`Lz` menores que os reais (contra a segurança) quando a terça não está sobre um nó.

**Sugestão do Redator:** travar só quando o cruzamento estiver a até `tol` de um nó; senão, aviso "terça fora de nó (peça X)". Opcional: filtrar travas por direção (quase perpendicular à barra).

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.

## Q-04 🟡 Par de cantoneiras com dimensões diferentes

**Fato (🟢):** `_par_cantoneiras` junta duas peças `L` pelas pontas, sem comparar `dims`; o nome usa as dimensões da primeira (`revit_calcmetal.py:131-159`). Uma terceira cantoneira na mesma linha fica isolada, sobreposta ao par.

**Sugestão do Redator:** parear só com `dims` iguais e avisar sobre peças sobrepostas que sobrarem.

**Status:** ✅ decidido em 2026-11-30 (Revisor): aceita a sugestão do Redator.
