# Databricks notebook source
# MAGIC %md
# MAGIC # 03 · Gold — Camada analítica
# MAGIC
# MAGIC **Objetivo:** transformar a silver em tabelas prontas para o **AI/BI Dashboard** e para o **Genie**,
# MAGIC com as métricas e classificações que respondem às perguntas de negócio do Datathon.
# MAGIC
# MAGIC | Tabela / visão | Responde | Grão |
# MAGIC |---|---|---|
# MAGIC | `fato_aluno_ano` | Todas (tabela principal do Genie) | aluno × ano |
# MAGIC | `kpi_anual` | KPIs do dashboard, evolução (P1, P2, P10) | ano |
# MAGIC | `kpi_ano_etapa` | Comparação por etapa/fase (P1, P2, P10) | ano × etapa |
# MAGIC | `correlacao_indicadores` | Associação com INDE e IPV (P3, P7, P8) | ano × indicador |
# MAGIC | `transicao_pedra` | Trajetórias entre anos (P2, P7, P10) | ano × pedra origem × destino |
# MAGIC | `risco_backtest` | Validação da regra de priorização (P9) | ano × score |
# MAGIC | `vw_alunos_prioritarios` | Lista de acompanhamento do ano mais recente (P9) | aluno |
# MAGIC | `mv_indicadores` | Metric view: métricas oficiais com nome e fórmula únicos | — |
# MAGIC
# MAGIC Regra de risco (P9): 5 sinais, 1 ponto cada — **IEG < 7, IDA < 5, IPV < 7, defasagem ≤ -2, pedra Quartzo**.
# MAGIC Os limiares vêm do 1º quartil de cada indicador na base; a validação está em `risco_backtest`.

# COMMAND ----------

dbutils.widgets.text("catalogo", "workspace", "Catálogo")
CATALOGO = dbutils.widgets.get("catalogo")

import os, sys
sys.path.append(os.path.abspath("../src"))

def importar(modulo, tentativas=6):
    """Importa src/pede/<modulo>.py. Logo após clonar/atualizar o Git folder, a leitura de arquivos .py do
    workspace pode falhar de forma intermitente (OSError Errno 5); por isso tentamos algumas vezes."""
    import importlib, time
    for i in range(tentativas):
        try:
            return importlib.import_module(f"pede.{modulo}")
        except OSError as e:
            print(f"tentativa {i + 1}: {e}")
            time.sleep(5)
    raise RuntimeError(f"Não foi possível ler src/pede/{modulo}.py. Abra o arquivo no editor e rode de novo.")
dic = importar("dicionario")

spark.sql(f"USE CATALOG {CATALOGO}")
spark.sql("USE SCHEMA pede_gold")

def sql_str(s):
    return s.replace("'", "\\'")

def comentar(tabela, desc_tabela, colunas=None):
    spark.sql(f"COMMENT ON TABLE {tabela} IS '{sql_str(desc_tabela)}'")
    existentes = set(spark.table(tabela).columns)
    for c, d in (colunas or {}).items():
        if c in existentes:
            spark.sql(f"ALTER TABLE {tabela} ALTER COLUMN `{c}` COMMENT '{sql_str(d)}'")

# COMMAND ----------

# MAGIC %md ## 1. Fato aluno × ano (tabela principal)

# COMMAND ----------

colunas_silver = [c for c in spark.table("pede_silver.aluno_ano").columns
                  if c not in dic.COLUNAS_SILVER_FORA_DA_FATO]

spark.sql(f"""
CREATE OR REPLACE TABLE pede_gold.fato_aluno_ano AS
WITH base AS (
  SELECT
    {", ".join(f"`{c}`" for c in colunas_silver)},
    CASE WHEN fase_num = 0 THEN 'ALFA' ELSE concat('Fase ', fase_num) END                 AS fase_label,
    CASE pedra WHEN 'Quartzo' THEN 1 WHEN 'Ágata' THEN 2 WHEN 'Ametista' THEN 3 WHEN 'Topázio' THEN 4 END AS pedra_ordem,
    (NOT flag_universitario_ou_formado AND NOT (flag_casa_magica AND ano >= 2025) AND inde IS NOT NULL)
                                                                                           AS flag_base_analitica,
    CASE WHEN ieg >= 9 THEN 'Alto' WHEN ieg >= 7 THEN 'Médio' WHEN ieg IS NOT NULL THEN 'Baixo' END AS faixa_ieg,
    CASE WHEN ida >= 8 THEN 'Alto' WHEN ida >= 5 THEN 'Médio' WHEN ida IS NOT NULL THEN 'Baixo' END AS faixa_ida,
    ROUND(iaa - (ida + ieg) / 2, 2)                                                        AS gap_autoavaliacao,
    CASE WHEN iaa IS NULL OR ida IS NULL OR ieg IS NULL THEN NULL
         WHEN iaa - (ida + ieg) / 2 >=  2 THEN 'Superestima'
         WHEN iaa - (ida + ieg) / 2 <= -2 THEN 'Subestima'
         ELSE 'Coerente' END                                                               AS perfil_autoavaliacao,
    CASE WHEN ipp IS NULL THEN 'Sem IPP'
         WHEN ian < 10 AND ipp < 7 THEN 'Reforça defasagem'
         WHEN ian = 10 AND ipp < 7 THEN 'IPP baixo sem defasagem'
         WHEN ian = 2.5 AND ipp >= 8 THEN 'IPP alto com defasagem severa'
         ELSE 'Coerente' END                                                               AS sinal_ipp_ian,
    CASE WHEN delta_inde >= 0.5 THEN 'Melhora' WHEN delta_inde <= -0.5 THEN 'Piora'
         WHEN delta_inde IS NOT NULL THEN 'Estável' END                                    AS tendencia_inde,
    CAST(coalesce(ieg < 7, false) AS INT)                                                  AS sinal_ieg_baixo,
    CAST(coalesce(ida < 5, false) AS INT)                                                  AS sinal_ida_baixo,
    CAST(coalesce(ipv < 7, false) AS INT)                                                  AS sinal_ipv_baixo,
    CAST(coalesce(defasagem <= -2, false) AS INT)                                          AS sinal_defasagem_severa,
    CAST(coalesce(pedra = 'Quartzo', false) AS INT)                                        AS sinal_quartzo,
    LEAD(pedra) OVER w                                                                     AS _pedra_lead,
    LEAD(ano)   OVER w                                                                     AS _ano_lead
  FROM pede_silver.aluno_ano
  WINDOW w AS (PARTITION BY id_aluno ORDER BY ano)
),
risco AS (
  SELECT *,
    CASE WHEN flag_base_analitica THEN
      sinal_ieg_baixo + sinal_ida_baixo + sinal_ipv_baixo + sinal_defasagem_severa + sinal_quartzo END AS score_risco
  FROM base
)
SELECT * EXCEPT (_pedra_lead, _ano_lead),
  CASE WHEN score_risco >= 3 THEN '1 - Crítica' WHEN score_risco = 2 THEN '2 - Alta'
       WHEN score_risco = 1 THEN '3 - Atenção' WHEN score_risco = 0 THEN '4 - Baixa' END  AS prioridade,
  CASE WHEN score_risco > 0 THEN concat_ws(', ',
       IF(sinal_ieg_baixo = 1, 'IEG baixo', NULL), IF(sinal_ida_baixo = 1, 'IDA baixo', NULL),
       IF(sinal_ipv_baixo = 1, 'IPV baixo', NULL), IF(sinal_defasagem_severa = 1, 'Defasagem severa', NULL),
       IF(sinal_quartzo = 1, 'Pedra Quartzo', NULL)) END                                   AS motivos_risco,
  CASE WHEN _ano_lead = ano + 1 THEN _pedra_lead END                                       AS pedra_ano_seguinte,
  CASE WHEN _ano_lead = ano + 1 AND _pedra_lead IS NOT NULL THEN _pedra_lead = 'Quartzo' END AS quartzo_ano_seguinte
FROM risco
""")

comentar("pede_gold.fato_aluno_ano", dic.TABELA_FATO, {**dic.COLUNAS_SILVER, **dic.COLUNAS_GOLD})
display(spark.sql("SELECT ano, COUNT(*) alunos, COUNT_IF(flag_base_analitica) base_analitica FROM pede_gold.fato_aluno_ano GROUP BY ano ORDER BY ano"))

# COMMAND ----------

# MAGIC %md ## 2. KPIs por ano e por etapa

# COMMAND ----------

METRICAS_KPI = """
    COUNT(*)                                                         AS alunos,
    ROUND(AVG(inde), 2)                                              AS inde_medio,
    ROUND(AVG(ian), 2) AS ian_medio, ROUND(AVG(ida), 2) AS ida_medio, ROUND(AVG(ieg), 2) AS ieg_medio,
    ROUND(AVG(iaa), 2) AS iaa_medio, ROUND(AVG(ips), 2) AS ips_medio, ROUND(AVG(ipp), 2) AS ipp_medio,
    ROUND(AVG(ipv), 2) AS ipv_medio,
    ROUND(100 * AVG(CASE WHEN pedra = 'Quartzo'  THEN 1 ELSE 0 END), 1) AS pct_quartzo,
    ROUND(100 * AVG(CASE WHEN pedra = 'Ágata'    THEN 1 ELSE 0 END), 1) AS pct_agata,
    ROUND(100 * AVG(CASE WHEN pedra = 'Ametista' THEN 1 ELSE 0 END), 1) AS pct_ametista,
    ROUND(100 * AVG(CASE WHEN pedra = 'Topázio'  THEN 1 ELSE 0 END), 1) AS pct_topazio,
    ROUND(100 * AVG(CASE WHEN nivel_defasagem = 'Em fase'  THEN 1 ELSE 0 END), 1) AS pct_em_fase,
    ROUND(100 * AVG(CASE WHEN nivel_defasagem = 'Moderada' THEN 1 ELSE 0 END), 1) AS pct_defasagem_moderada,
    ROUND(100 * AVG(CASE WHEN nivel_defasagem = 'Severa'   THEN 1 ELSE 0 END), 1) AS pct_defasagem_severa,
    ROUND(100 * AVG(CASE WHEN faixa_ieg = 'Baixo' THEN 1 ELSE 0 END), 1) AS pct_ieg_baixo,
    ROUND(100 * AVG(CASE WHEN score_risco >= 2 THEN 1 ELSE 0 END), 1)   AS pct_prioridade_alta_ou_critica,
    ROUND(100 * AVG(CAST(presente_ano_seguinte AS INT)), 1)             AS pct_permanencia_ano_seguinte,
    ROUND(AVG(delta_inde), 2)                                            AS delta_inde_medio
"""

spark.sql(f"""
CREATE OR REPLACE TABLE pede_gold.kpi_anual AS
SELECT ano, {METRICAS_KPI}
FROM pede_gold.fato_aluno_ano WHERE flag_base_analitica
GROUP BY ano
""")
comentar("pede_gold.kpi_anual",
    "KPIs por ano da base analítica (programa regular, exclui universitários/formados e Casa Mágica 2025). "
    "Percentuais de 0 a 100. delta_inde_medio = variação média do INDE dos alunos que estavam no ano anterior. "
    "pct_permanencia_ano_seguinte é nulo em 2025.")

spark.sql(f"""
CREATE OR REPLACE TABLE pede_gold.kpi_ano_etapa AS
SELECT ano, etapa_ensino, {METRICAS_KPI}
FROM pede_gold.fato_aluno_ano WHERE flag_base_analitica
GROUP BY ano, etapa_ensino
""")
comentar("pede_gold.kpi_ano_etapa",
    "KPIs por ano e etapa de ensino (comparável entre anos, apesar da reestruturação de fases em 2025).")
display(spark.table("pede_gold.kpi_anual").orderBy("ano"))

# COMMAND ----------

# MAGIC %md ## 3. Correlação dos indicadores com INDE e IPV

# COMMAND ----------

spark.sql("""
CREATE OR REPLACE TABLE pede_gold.correlacao_indicadores AS
SELECT ano, indicador,
       ROUND(corr(valor, inde_alvo), 3) AS correlacao_com_inde,
       ROUND(corr(valor, ipv_alvo), 3)  AS correlacao_com_ipv,
       COUNT(*)                         AS alunos
FROM (
  SELECT ano, inde AS inde_alvo, ipv AS ipv_alvo, ian, ida, ieg, iaa, ips, ipp, ipv
  FROM pede_gold.fato_aluno_ano WHERE flag_base_analitica
)
UNPIVOT (valor FOR indicador IN (ian AS IAN, ida AS IDA, ieg AS IEG, iaa AS IAA, ips AS IPS, ipp AS IPP, ipv AS IPV))
GROUP BY ano, indicador
""")
comentar("pede_gold.correlacao_indicadores",
    "Correlação de Pearson (-1 a 1) de cada indicador com o INDE e com o IPV, por ano, na base analítica. "
    "Correlação indica associação, não causa. Atenção: o INDE é calculado a partir dos próprios indicadores, "
    "então parte da correlação com o INDE é mecânica (peso na fórmula).")

# COMMAND ----------

# MAGIC %md ## 4. Transição de pedras entre anos

# COMMAND ----------

spark.sql("""
CREATE OR REPLACE TABLE pede_gold.transicao_pedra AS
SELECT ano AS ano_origem, ano + 1 AS ano_destino,
       pedra AS pedra_origem,
       CASE WHEN presente_ano_seguinte THEN coalesce(pedra_ano_seguinte, 'Sem pedra')
            ELSE 'Saiu da base' END AS pedra_destino,
       COUNT(*) AS alunos
FROM pede_gold.fato_aluno_ano
WHERE flag_base_analitica AND ano < (SELECT MAX(ano) FROM pede_gold.fato_aluno_ano)
GROUP BY ALL
""")
comentar("pede_gold.transicao_pedra",
    "Para onde foram os alunos de cada pedra no ano seguinte. 'Saiu da base' mistura evasão, formatura e "
    "outras saídas (a base não informa o motivo).")

# COMMAND ----------

# MAGIC %md ## 5. Backtest da regra de risco

# COMMAND ----------

spark.sql("""
CREATE OR REPLACE TABLE pede_gold.risco_backtest AS
SELECT coalesce(CAST(ano AS STRING), '2022-2024') AS ano, score_risco, prioridade,
       COUNT(*) AS alunos,
       COUNT_IF(quartzo_ano_seguinte) AS em_quartzo_no_ano_seguinte,
       ROUND(100 * AVG(CAST(quartzo_ano_seguinte AS INT)), 1) AS pct_quartzo_no_ano_seguinte
FROM pede_gold.fato_aluno_ano
WHERE flag_base_analitica AND quartzo_ano_seguinte IS NOT NULL
GROUP BY GROUPING SETS ((ano, score_risco, prioridade), (score_risco, prioridade))
""")
comentar("pede_gold.risco_backtest",
    "Validação da regra de priorização: para alunos com ano seguinte na base, % que estava em Quartzo no ano "
    "seguinte, por score de risco do ano atual. ano = '2022-2024' é o consolidado.")
display(spark.sql("SELECT * FROM pede_gold.risco_backtest WHERE ano = '2022-2024' ORDER BY score_risco"))

# COMMAND ----------

# MAGIC %md ## 6. Lista de alunos prioritários (ano mais recente)

# COMMAND ----------

spark.sql("""
CREATE OR REPLACE VIEW pede_gold.vw_alunos_prioritarios
COMMENT 'Alunos do ano mais recente com prioridade Crítica ou Alta (score de risco >= 2), com os motivos.'
AS
SELECT id_aluno, ano, etapa_ensino, fase_label, turma, genero, idade, inde, pedra,
       score_risco, prioridade, motivos_risco, ieg, ida, ipv, ips, defasagem, tendencia_inde
FROM pede_gold.fato_aluno_ano
WHERE ano = (SELECT MAX(ano) FROM pede_gold.fato_aluno_ano) AND score_risco >= 2
""")
display(spark.sql("SELECT prioridade, COUNT(*) alunos FROM pede_gold.vw_alunos_prioritarios GROUP BY ALL ORDER BY 1"))

# COMMAND ----------

# MAGIC %md ## 7. Metric view (métricas oficiais para Dashboard e Genie)
# MAGIC Garante que "INDE médio", "% defasagem severa" etc. tenham **uma única definição** em todo lugar.

# COMMAND ----------

YAML = f"""
version: {{versao}}
source: {CATALOGO}.pede_gold.fato_aluno_ano
filter: flag_base_analitica
dimensions:
  - name: ano
    expr: ano
  - name: etapa_ensino
    expr: etapa_ensino
  - name: fase
    expr: fase_label
  - name: pedra
    expr: pedra
  - name: genero
    expr: genero
  - name: nivel_defasagem
    expr: nivel_defasagem
  - name: prioridade
    expr: prioridade
  - name: tipo_instituicao
    expr: tipo_instituicao
  - name: faixa_ieg
    expr: faixa_ieg
measures:
  - name: alunos
    expr: COUNT(1)
  - name: inde_medio
    expr: AVG(inde)
  - name: ida_medio
    expr: AVG(ida)
  - name: ieg_medio
    expr: AVG(ieg)
  - name: iaa_medio
    expr: AVG(iaa)
  - name: ips_medio
    expr: AVG(ips)
  - name: ipp_medio
    expr: AVG(ipp)
  - name: ipv_medio
    expr: AVG(ipv)
  - name: ian_medio
    expr: AVG(ian)
  - name: pct_defasagem_severa
    expr: 100.0 * AVG(CASE WHEN nivel_defasagem = 'Severa' THEN 1 ELSE 0 END)
  - name: pct_em_fase
    expr: 100.0 * AVG(CASE WHEN nivel_defasagem = 'Em fase' THEN 1 ELSE 0 END)
  - name: pct_quartzo
    expr: 100.0 * AVG(CASE WHEN pedra = 'Quartzo' THEN 1 ELSE 0 END)
  - name: pct_topazio
    expr: 100.0 * AVG(CASE WHEN pedra = 'Topázio' THEN 1 ELSE 0 END)
  - name: pct_prioridade_alta_ou_critica
    expr: 100.0 * AVG(CASE WHEN score_risco >= 2 THEN 1 ELSE 0 END)
"""

criada = False
for versao in ["1.1", "0.1"]:
    try:
        spark.sql(f"""CREATE OR REPLACE VIEW pede_gold.mv_indicadores
                      WITH METRICS LANGUAGE YAML AS $$ {YAML.format(versao=versao)} $$""")
        criada = True
        print("Metric view criada com version", versao)
        break
    except Exception as e:
        print(f"version {versao} falhou: {str(e)[:300]}")
if criada:
    display(spark.sql("SELECT ano, MEASURE(inde_medio) inde_medio, MEASURE(alunos) alunos "
                      "FROM pede_gold.mv_indicadores GROUP BY ano ORDER BY ano"))

# COMMAND ----------

# MAGIC %md ## 8. Checagens de consistência da gold

# COMMAND ----------

n_silver = spark.table("pede_silver.aluno_ano").count()
n_fato = spark.table("pede_gold.fato_aluno_ano").count()
assert n_silver == n_fato, f"fato ({n_fato}) diferente da silver ({n_silver})"

dif = spark.sql("""
SELECT COUNT(*) c FROM pede_gold.kpi_anual k
JOIN (SELECT ano, COUNT(*) n FROM pede_gold.fato_aluno_ano WHERE flag_base_analitica GROUP BY ano) f USING (ano)
WHERE k.alunos <> f.n""").first().c
assert dif == 0, "kpi_anual inconsistente com a fato"

sem_prioridade = spark.sql("SELECT COUNT(*) c FROM pede_gold.fato_aluno_ano WHERE flag_base_analitica AND prioridade IS NULL").first().c
assert sem_prioridade == 0, "aluno da base analítica sem prioridade"
print("Gold OK.")
