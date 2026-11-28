# Apresentação gerencial

Deck de 21 slides, com notas do apresentador em cada slide (roteiro para o vídeo).

| Bloco | Slides |
|---|---|
| Contexto, dados e solução no Databricks | 1 a 4 |
| Diagnóstico por indicador (P1 a P8) | 5 a 12 |
| Regra de risco, modelo preditivo e efetividade (P9, P10) | 13 a 15 |
| Genie: configuração, validação e fluxo dashboard → Genie → recomendação | 16 e 17 |
| Outros insights (P11), recomendações priorizadas, limitações e próximos passos | 18 a 21 |

- `apresentacao_pede.pdf` / `apresentacao_pede.pptx`: versão exportada para entrega.
- `slides_fonte/`: fonte HTML/CSS de cada slide (`deck.json` define a ordem).
- Todos os números vêm de [`analises/analise_apresentacao.py`](../analises/analise_apresentacao.py), que reproduz as
  regras da camada gold a partir da planilha original e grava
  [`analises/resultados_apresentacao.json`](../analises/resultados_apresentacao.json). Os números principais batem com
  as consultas de referência do Genie.

## P9: viabilidade de um modelo preditivo

Alvo: aluno em Quartzo no ano seguinte. Validação temporal: treino nas transições 2022→2023 e 2023→2024 (1.248),
teste em 2024→2025 (748 alunos, 13,4% em Quartzo). Comparação com a mesma quantidade de alunos sinalizados que a regra
(score ≥ 2, 18% do teste):

| Método | AUC | Acerto nos sinalizados | Casos encontrados |
|---|---|---|---|
| Regra dos 5 sinais | 0,853 | 40,1% | 55,0% |
| INDE atual | 0,871 | 42,3% | 58,0% |
| Regressão logística | 0,865 | 45,3% | 62,0% |
| Gradient boosting | 0,846 | 43,1% | 59,0% |

Conclusão: o modelo é viável, mas com só duas transições de treino o ganho sobre a regra é pequeno (+5 p.p.). A
recomendação é manter a regra, que é explicável, e treinar o modelo de novo quando houver a PEDE 2026.
