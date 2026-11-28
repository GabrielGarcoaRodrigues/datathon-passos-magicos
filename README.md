# Datathon Passos Mágicos — PEDE 2022–2025 no Databricks

Projeto final (Fase 5) da PosTech FIAP: análise do desenvolvimento educacional dos alunos da
[Associação Passos Mágicos](https://passosmagicos.org.br/quem-somos/) com Databricks (camada analítica,
AI/BI Dashboard e Genie como analista conversacional).

## Estrutura

```
notebooks/
  01_bronze_ingestao.py     Excel -> Volume -> tabelas bronze (uma por ano)
  02_silver_tratamento.py   bronze -> pede_silver.aluno_ano + checagens de qualidade
  03_gold_camada_analitica.py silver -> tabelas gold, regra de risco e metric view
  04_dashboard.py           publica o AI/BI Dashboard a partir do JSON versionado
dashboards/
  gerar_painel.py           gera a definição do dashboard (5 páginas) por código
  painel_pede.json          definição gerada (formato Lakeview)
src/pede/
  transform.py              todas as regras de tratamento (pandas puro, testável)
  dicionario.py             dicionário de dados (vira COMMENT nas colunas = contexto do Genie)
tests/
  test_transform.py         testes das regras contra a planilha original
genie/
  instrucoes_genie.md       configuração do espaço Genie (instruções, perguntas sugeridas, exemplos SQL)
  consultas_referencia.sql  SQL de referência das perguntas de validação
  validacao_genie.md        registro da validação (8/8 corretas) e ajustes feitos
docs/
  decisoes_tecnicas.md      achados nos dados, decisões e limitações
  guia_databricks.md        passo a passo para reproduzir no Databricks Free Edition
analises/
  analise_apresentacao.py   números da apresentação (P1 a P11) e teste do modelo preditivo (P9)
apresentacao/
  README.md                 roteiro do deck e resultado da viabilidade do modelo preditivo
  slides_fonte/             fonte dos 21 slides (com notas do apresentador)
```

## Como reproduzir

1. **Local (opcional):** coloque `BASE DE DADOS PEDE - DATATHON.xlsx` na raiz e rode
   `pip install -r requirements.txt` e depois `python tests/test_transform.py`.
2. **Databricks:** siga [docs/guia_databricks.md](docs/guia_databricks.md).

## Camadas

| Schema | Tabela | Descrição |
|---|---|---|
| `pede_bronze` | `pede_2022` … `pede_2025` | Cópia fiel de cada aba (texto) + rastreabilidade |
| `pede_silver` | `aluno_ano` | 1 linha por aluno × ano, tipada e documentada |
| `pede_silver` | `cruzamento_ra_2025` | Ligação dos RAs renumerados de 2025 aos de 2024 |
| `pede_silver` | `dq_checagens` | Resultado das checagens de qualidade |
| `pede_gold` | `fato_aluno_ano` | Tabela principal do Genie: aluno × ano + classificações e score de risco |
| `pede_gold` | `kpi_anual`, `kpi_ano_etapa` | KPIs por ano e por etapa de ensino |
| `pede_gold` | `correlacao_indicadores` | Correlação de cada indicador com INDE e IPV, por ano |
| `pede_gold` | `transicao_pedra` | Pedra no ano seguinte (ou saída da base) |
| `pede_gold` | `risco_backtest` | Validação histórica da regra de priorização |
| `pede_gold` | `vw_alunos_prioritarios` | Alunos de prioridade Crítica/Alta no ano mais recente |
| `pede_gold` | `mv_indicadores` | Metric view com as métricas oficiais (uma definição para dashboard e Genie) |

## Dashboard

**Passos Mágicos · PEDE 2022-2025** (AI/BI Dashboard), 5 páginas ligadas às perguntas de negócio:

| Página | Perguntas | Conteúdo |
|---|---|---|
| 1. Visão geral | P1 | KPIs, INDE por etapa, pedras, níveis de defasagem |
| 2. Desempenho e engajamento | P2, P3, P7, P8 | IDA por etapa, tendência individual do INDE, IEG × IDA/IPV, correlações |
| 3. Autoavaliação e psicossocial | P4, P5, P6 | Perfil de autoavaliação, IAA × IDA, IPP × IAN, IPS |
| 4. Risco e prioridade | P9 | Regra de risco, validação histórica, lista de acompanhamento |
| 5. Trajetória e efetividade | P10 | Transição entre pedras, INDE por tempo no programa |

O painel é gerado por código (`dashboards/gerar_painel.py`) e publicado pelo notebook 04, então fica versionado.

## Genie

Espaço **Analista PEDE · Passos Mágicos** sobre as tabelas gold. Tem instruções de negócio (base analítica,
comparação por etapa, regra de risco, glossário dos indicadores, sem causalidade), 6 perguntas sugeridas e 4 exemplos
SQL. Validado com 8 perguntas contra SQL de referência, 2 delas além do dashboard. Os 8 números bateram, e os erros
de interpretação encontrados foram corrigidos nas instruções. Ver [genie/validacao_genie.md](genie/validacao_genie.md).

## Apresentação

Deck gerencial de 21 slides em [apresentacao/](apresentacao/), com storytelling das perguntas P1 a P11,
recomendações priorizadas e limitações. Os números vêm de `analises/analise_apresentacao.py`
(`python analises/analise_apresentacao.py`). P9: um modelo preditivo é viável (AUC 0,87 no teste 2024→2025), mas
ganha pouco sobre a regra de 5 sinais; recomendação de manter a regra e retreinar com a PEDE 2026.

## Principais achados de qualidade

Veja [docs/decisoes_tecnicas.md](docs/decisoes_tecnicas.md). Os mais importantes:
- RAs renumerados em 2025 → alunos religados por data de nascimento + gênero (748 de 1.062).
- Fases reestruturadas em 2025 → criada `etapa_ensino` comparável entre anos.
- Casa Mágica 2025: colunas IPP/IPV contêm, na verdade, ITP/OE (comprovado pela fórmula do INDE).
