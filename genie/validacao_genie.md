# Registro de validação do Genie

- **Espaço:** Analista PEDE · Passos Mágicos (Genie, Databricks Free Edition)
- **Data:** 27/11/2026
- **Fontes:** 7 tabelas + 1 metric view de `workspace.pede_gold`
- **Método:**
  1. Cada pergunta foi feita em linguagem natural no chat do Genie.
  2. A resposta foi comparada com o resultado da consulta SQL de referência, executada no SQL Editor
     ([`consultas_referencia.sql`](consultas_referencia.sql)).
  3. Os exemplos SQL cadastrados no espaço são **diferentes** das perguntas de validação, para o Genie não
     "colar" a resposta.

## Resultado: 8 de 8 corretas nos números

| # | Pergunta feita ao Genie | Resposta de referência (SQL) | Resposta do Genie | Números | Observação |
|---|---|---|---|---|---|
| Q1 | Qual foi o INDE médio de cada ano? | 2022 7,04 · 2023 7,34 · 2024 7,40 · 2025 7,37 | 7,04 · 7,34 · 7,40 · 7,37 (com nº de alunos) | ✅ | Usou a base analítica |
| Q2 | Qual o percentual de alunos com defasagem severa em cada etapa de ensino em 2025? | Fund. finais 11,2% · Fund. iniciais 5,8% · Alfa 1,4% · EM 0,0% | 11,2% (45/401) · 5,8% (28/483) · 1,4% (1/73) · 0,0% (0/75) | ✅ | Interpretou "severa" como 3+ anos de atraso, como definido |
| Q3 | Quantos alunos estão em cada nível de prioridade em 2025? | Crítica 191 · Alta 120 · Atenção 266 · Baixa 455 | 191 · 120 · 266 · 455 (311 = 30,1% em Crítica/Alta) | ✅ | Generalizou "~60% de chance de Quartzo" para todo o grupo Crítica (o backtest dá 39% a 63% conforme o score) → ajuste 4 |
| Q4 | Qual o IDA médio por faixa de engajamento (IEG) em 2024? | Alto 7,41 · Médio 6,25 · Baixo 4,63 | 7,41 · 6,25 · 4,63 (425 / 388 / 241 alunos) | ✅ | Chamou o IEG de "forte preditor"; é associação |
| Q5 | Dos alunos que estavam em Quartzo em 2023, onde eles estavam em 2024? | Saiu 30 (41,7%) · Quartzo 20 (27,8%) · Ágata 17 (23,6%) · Ametista 5 (6,9%) | Idêntico | ✅ | Uma frase do resumo usou o denominador errado ("dos que permaneceram, 30,5% melhoraram": 30,5% é sobre os 72) → ajuste 3 |
| Q6 | Qual indicador tem a maior correlação com o IPV em 2024? | IPP 0,750 · IEG 0,535 · IDA 0,514 · IAN 0,185 · IAA 0,148 · IPS 0,105 | Idêntico, IPP em 1º | ✅ | **Erro semântico:** chamou o IPP de "Protagonismo Pessoal" (é Psicopedagógico) → ajuste 1 |
| Q7* | Qual o INDE médio e o percentual de Topázio por tipo de instituição de ensino em 2025? | Privada 8,56 / 78,3% · Pública 7,20 / 25,2% · Concluiu EM 8,40 / 75,0% | Idêntico | ✅ | Atribuiu a diferença à escola privada (causal); os bolsistas são selecionados pelo desempenho → ajuste 2 |
| Q8* | Entre os alunos que estavam no programa em 2024 e em 2025, quantos melhoraram, pioraram ou ficaram estáveis no INDE, por gênero? | F: Estável 161 · Melhora 80 · Piora 152; M: Estável 150 · Melhora 57 · Piora 118 | Idêntico, com % e variação média por grupo | ✅ | Foi além: calculou o delta médio de cada grupo |

\* Q7 e Q8 são **exploração além do dashboard** (o painel não tem tipo de instituição nem gênero × tendência).

## Ajustes feitos após a validação (instruções 13 a 16)

1. **Glossário oficial** com o nome de cada indicador (IPP = Indicador Psicopedagógico etc.).
2. **Sem causalidade** em comparação entre grupos, com o exemplo dos bolsistas (viés de seleção).
3. **Todo percentual com o denominador** explícito.
4. **Chance de Quartzo** citada pelo score específico, com os valores do `risco_backtest`.

### Novo teste depois dos ajustes

| # | Antes | Depois |
|---|---|---|
| Q6 | "IPP (Protagonismo Pessoal)" | "alunos com melhor desempenho **psicopedagógico**… correlação indica associação" |
| Q7 | "escolas privadas… potencializam o desempenho" | "alunos de escola privada são bolsistas selecionados… O INDE mais alto **está associado a esse perfil de seleção**, não necessariamente ao efeito da escola" |

Os números continuaram idênticos aos da referência nos dois casos.

## Conclusão

O Genie acerta os números porque a camada gold já entrega métricas prontas e documentadas: `kpi_*`, a regra de
risco, comentários em todas as colunas e a metric view. As falhas encontradas foram de **interpretação**
(nomenclatura e causalidade), e as instruções corrigiram isso.

Recomendação para a ONG: manter este conjunto de perguntas como teste de regressão (aba *Benchmark* do Genie)
sempre que a base for atualizada.
