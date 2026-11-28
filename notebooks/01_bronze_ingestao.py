# Databricks notebook source
# MAGIC %md
# MAGIC # 01 · Bronze — Ingestão da base PEDE
# MAGIC
# MAGIC **Objetivo:** carregar a planilha original da Passos Mágicos *sem alterar o conteúdo*, uma tabela por ano.
# MAGIC
# MAGIC | Entrada | Saída |
# MAGIC |---|---|
# MAGIC | `/Volumes/<catalogo>/pede_bronze/raw/BASE DE DADOS PEDE - DATATHON.xlsx` | `pede_bronze.pede_2022`, `pede_2023`, `pede_2024`, `pede_2025` |
# MAGIC
# MAGIC **Regras da camada bronze**
# MAGIC - Todos os valores gravados como texto (fidelidade à origem; tipagem acontece na silver).
# MAGIC - Nomes de colunas padronizados para `snake_case` sem acento (exigência do Delta).
# MAGIC - Colunas de rastreabilidade: `_aba_origem`, `_arquivo_origem`, `_linha_origem`, `_ingestao_em`.
# MAGIC
# MAGIC **Antes de rodar:** execute a célula de setup abaixo uma vez, depois envie o arquivo `.xlsx` para o Volume
# MAGIC `raw` (Catalog → workspace → pede_bronze → raw → *Upload to this volume*).

# COMMAND ----------

# MAGIC %pip install openpyxl==3.1.5 --quiet

# COMMAND ----------

dbutils.library.restartPython()

# COMMAND ----------

dbutils.widgets.text("catalogo", "workspace", "Catálogo")
dbutils.widgets.text("arquivo", "BASE DE DADOS PEDE - DATATHON.xlsx", "Arquivo no volume")

CATALOGO = dbutils.widgets.get("catalogo")
ARQUIVO = dbutils.widgets.get("arquivo")
SCHEMA_BRONZE = "pede_bronze"
CAMINHO = f"/Volumes/{CATALOGO}/{SCHEMA_BRONZE}/raw/{ARQUIVO}"

# COMMAND ----------

# MAGIC %md ## Setup: schemas e volume

# COMMAND ----------

spark.sql(f"USE CATALOG {CATALOGO}")
for schema, desc in [
    ("pede_bronze", "Dados brutos da PEDE, fiéis à planilha original"),
    ("pede_silver", "Dados tratados e padronizados: uma linha por aluno x ano"),
    ("pede_gold", "Camada analítica para dashboard e Genie"),
]:
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS {CATALOGO}.{schema} COMMENT '{desc}'")
spark.sql(f"CREATE VOLUME IF NOT EXISTS {CATALOGO}.{SCHEMA_BRONZE}.raw COMMENT 'Arquivos originais recebidos da Passos Mágicos'")
print("Envie o arquivo para:", f"/Volumes/{CATALOGO}/{SCHEMA_BRONZE}/raw/")

# COMMAND ----------

# MAGIC %md ## Leitura e gravação

# COMMAND ----------

import os, sys
import pandas as pd

# o código de tratamento fica em src/pede (mesmo código usado nos testes locais)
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

assert os.path.exists(CAMINHO), f"Arquivo não encontrado em {CAMINHO}. Faça o upload para o volume 'raw'."
abas = pd.read_excel(CAMINHO, sheet_name=None)
print({aba: df.shape for aba, df in abas.items()})

# COMMAND ----------

from pyspark.sql import functions as F

resumo = []
for aba, df in abas.items():
    ano = t.ABAS[aba]
    b = t.para_bronze(df, aba, ARQUIVO)
    schema = ", ".join(f"`{c}` string" for c in b.columns if c != "_linha_origem") + ", `_linha_origem` int"
    registros = [
        {c: (int(v) if c == "_linha_origem" else v) for c, v in r.items()}
        for r in b.astype(object).where(b.notna(), None).to_dict("records")
    ]
    sdf = spark.createDataFrame(registros, schema=schema).withColumn("_ingestao_em", F.current_timestamp())
    tabela = f"{CATALOGO}.{SCHEMA_BRONZE}.pede_{ano}"
    (sdf.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(tabela))
    spark.sql(f"COMMENT ON TABLE {tabela} IS 'PEDE {ano} - cópia fiel da aba {aba} (valores em texto)'")
    resumo.append((tabela, len(df), spark.table(tabela).count()))

display(spark.createDataFrame(resumo, "tabela string, linhas_excel long, linhas_delta long"))

# COMMAND ----------

# MAGIC %md ## Verificação: nenhuma linha perdida

# COMMAND ----------

for tabela, n_excel, n_delta in resumo:
    assert n_excel == n_delta, f"{tabela}: {n_excel} linhas no Excel x {n_delta} no Delta"
print("Bronze OK - contagens conferem com o Excel.")
