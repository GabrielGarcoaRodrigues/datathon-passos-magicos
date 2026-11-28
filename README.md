# Datathon Passos Mágicos — PEDE 2022–2025 no Databricks

Projeto final (Fase 5) da PosTech FIAP: análise do desenvolvimento educacional dos alunos da
[Associação Passos Mágicos](https://passosmagicos.org.br/quem-somos/) com Databricks (camada analítica,
AI/BI Dashboard e Genie como analista conversacional).

## Estrutura

```
notebooks/
  01_bronze_ingestao.py     Excel -> Volume -> tabelas bronze (uma por ano)
  02_silver_tratamento.py   bronze -> pede_silver.aluno_ano + checagens de qualidade
src/pede/
  transform.py              todas as regras de tratamento (pandas puro, testável)
  dicionario.py             dicionário de dados (vira COMMENT nas colunas = contexto do Genie)
tests/
  test_transform.py         testes das regras contra a planilha original
docs/
  decisoes_tecnicas.md      achados nos dados, decisões e limitações
  guia_databricks.md        passo a passo para reproduzir no Databricks Free Edition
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
| `pede_gold` | *(próxima etapa)* | Métricas para dashboard e Genie |

## Principais achados de qualidade

Veja [docs/decisoes_tecnicas.md](docs/decisoes_tecnicas.md). Os mais importantes:
- RAs renumerados em 2025 → alunos religados por data de nascimento + gênero (748 de 1.062).
- Fases reestruturadas em 2025 → criada `etapa_ensino` comparável entre anos.
- Casa Mágica 2025: colunas IPP/IPV contêm, na verdade, ITP/OE (comprovado pela fórmula do INDE).
