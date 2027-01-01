# CalcMetal

Análise e dimensionamento de estruturas de perfis de aço formados a frio
(treliças, pórticos e galpões), com interface web local.

Normas de referência: ABNT NBR 14762, NBR 8800, NBR 6123, NBR 6120.
O programa **não reproduz o texto das normas**; apenas implementa
procedimentos de cálculo. Consulte sempre as normas originais.

## Instalação

```
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Uso

- Interface: `abrir_interface.bat` (janela) ou `abrir_no_navegador.bat`.
- Linha de comando: `calcular.bat` / `python calcular.py <modelo.json>`.
- Testes: `.venv\Scripts\python.exe -m pytest -q`.
- Exemplos em `exemplos/` (os relatórios gerados ao calcular ficam ao lado do modelo e fora do Git).

## Aviso de responsabilidade

Este software é uma ferramenta de apoio ao cálculo. Ele **não substitui**
o julgamento de um engenheiro habilitado. Todo resultado deve ser
conferido de forma independente antes de uso em projeto.

A responsabilidade técnica (ART/RRT) pelo projeto é sempre do profissional
que o assina, nunca dos autores do software. As limitações conhecidas
estão documentadas em `_reversa_sdd/`.

O software é fornecido "como está", **sem garantia de qualquer tipo**,
expressa ou implícita, conforme a licença.

## Licença

GNU GPL v3 (ver `LICENSE`). Versões modificadas distribuídas devem
manter o código-fonte aberto sob a mesma licença.
