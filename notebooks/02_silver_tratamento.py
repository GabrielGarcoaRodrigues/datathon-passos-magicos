# Databricks notebook source
# MAGIC %md
# MAGIC # 02 · Silver — Tratamento e padronização
# MAGIC
# MAGIC **Objetivo:** transformar as 4 abas (formatos diferentes) em **uma única tabela aluno × ano**, com tipos corretos,
# MAGIC nomes padronizados, regras de negócio aplicadas e checagens de qualidade registradas.
# MAGIC
# MAGIC | Saída | Conteúdo |
# MAGIC |---|---|
# MAGIC | `pede_silver.aluno_ano` | 1 linha por aluno por ano (2022–2025), indicadores, trajetória e flags de qualidade |
# MAGIC | `pede_silver.cruzamento_ra_2025` | Ligação RA 2025 → RA 2024 (os RAs foram renumerados em 2025) |
# MAGIC | `pede_silver.dq_checagens` | Resultado das checagens de qualidade de dados |
# MAGIC
# MAGIC Todas as regras estão em `src/pede/transform.py` e testadas em `tests/test_transform.py`.
# MAGIC As decisões estão justificadas em `docs/decisoes_tecnicas.md`.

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
t = importar("transform")
dic = importar("dicionario")

spark.sql(f"USE CATALOG {CATALOGO}")

# COMMAND ----------

# MAGIC %md ## 1. Ler bronze e aplicar as regras

# COMMAND ----------

bronzes = {}
for ano in t.ABAS.values():
    pdf = spark.table(f"pede_bronze.pede_{ano}").drop("_ingestao_em").toPandas()
    bronzes[ano] = pdf.astype(object).where(pdf.notna(), None)

silver, cruzamento = t.montar_silver(bronzes)
dq = t.checagens_qualidade(silver, cruzamento)
print(silver.shape, "| alunos 2025 ligados a 2024:", len(cruzamento))

# COMMAND ----------

# MAGIC %md ## 2. Gravar tabelas Delta (com comentários = contexto semântico para o Genie)

# COMMAND ----------

from pyspark.sql import functions as F

sdf = spark.createDataFrame(t.preparar_para_spark(silver, t.TIPOS_SILVER), schema=t.ddl(t.TIPOS_SILVER))
sdf = sdf.withColumn("_processado_em", F.current_timestamp())
(sdf.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable("pede_silver.aluno_ano"))

def sql_str(s):
    return s.replace("'", "\\'")

spark.sql(f"COMMENT ON TABLE pede_silver.aluno_ano IS '{sql_str(dic.TABELA_SILVER)}'")
for col, desc in dic.COLUNAS_SILVER.items():
    spark.sql(f"ALTER TABLE pede_silver.aluno_ano ALTER COLUMN `{col}` COMMENT '{sql_str(desc)}'")

(spark.createDataFrame(cruzamento.astype(str)).write.mode("overwrite")
    .option("overwriteSchema", "true").saveAsTable("pede_silver.cruzamento_ra_2025"))
spark.sql("COMMENT ON TABLE pede_silver.cruzamento_ra_2025 IS "
          "'Ligação entre o RA da aba 2025 e o RA de 2024 (RAs renumerados na origem em 2025)'")

tipos_dq = {"checagem": "string", "ano": "int", "valor": "double", "esperado": "string",
            "status": "string", "observacao": "string"}
dq_sdf = spark.createDataFrame(t.preparar_para_spark(dq, tipos_dq), schema=t.ddl(tipos_dq))
(dq_sdf.withColumn("executado_em", F.current_timestamp())
    .write.mode("overwrite").option("overwriteSchema", "true").saveAsTable("pede_silver.dq_checagens"))

# COMMAND ----------

# MAGIC %md ## 3. Evidências de qualidade

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT status, checagem, ano, valor, esperado, observacao
# MAGIC FROM pede_silver.dq_checagens
# MAGIC ORDER BY status DESC, checagem, ano

# COMMAND ----------

# MAGIC %sql
# MAGIC -- Visão geral: alunos, INDE médio e cobertura dos indicadores por ano
# MAGIC SELECT ano,
# MAGIC        COUNT(*)                                   AS alunos,
# MAGIC        ROUND(AVG(inde), 2)                        AS inde_medio,
# MAGIC        ROUND(AVG(CAST(flag_indicadores_completos AS INT)) * 100, 1) AS pct_indicadores_completos,
# MAGIC        SUM(CAST(flag_casa_magica AS INT))         AS casa_magica,
# MAGIC        SUM(CAST(flag_universitario_ou_formado AS INT)) AS univ_formados
# MAGIC FROM pede_silver.aluno_ano
# MAGIC GROUP BY ano ORDER BY ano

# COMMAND ----------

# MAGIC %sql
# MAGIC -- Validação da ligação 2024 -> 2025: a fase deve avançar ou se manter (nunca voltar muito)
# MAGIC SELECT a.fase_num AS fase_2024, b.fase_num AS fase_2025, COUNT(*) AS alunos
# MAGIC FROM pede_silver.aluno_ano a
# MAGIC JOIN pede_silver.aluno_ano b ON a.id_aluno = b.id_aluno AND a.ano = 2024 AND b.ano = 2025
# MAGIC GROUP BY ALL ORDER BY 1, 2

# COMMAND ----------

assert spark.table("pede_silver.aluno_ano").count() == sum(len(b) for b in bronzes.values()), "linhas perdidas"
assert spark.sql("SELECT COUNT(*) c FROM (SELECT id_aluno, ano FROM pede_silver.aluno_ano GROUP BY ALL HAVING COUNT(*) > 1)").first().c == 0
print("Silver OK.")
