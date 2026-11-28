# Databricks notebook source
# MAGIC %md
# MAGIC # 04 · Publicar o AI/BI Dashboard
# MAGIC
# MAGIC Cria (ou atualiza) o dashboard **"Passos Mágicos · PEDE 2022-2025"** a partir de `dashboards/painel_pede.json`,
# MAGIC que é gerado por código em `dashboards/gerar_painel.py`. Assim o painel é versionado no GitHub e reproduzível.
# MAGIC
# MAGIC Usa o Databricks SDK, que no serverless já vem autenticado com o usuário do notebook.

# COMMAND ----------

dbutils.widgets.text("nome", "Passos Mágicos · PEDE 2022-2025", "Nome do dashboard")
dbutils.widgets.text("json", "", "JSON alternativo (ex.: /Volumes/...); vazio = do repositório")
NOME = dbutils.widgets.get("nome")
JSON_ALTERNATIVO = dbutils.widgets.get("json").strip()

import json, os, time
from databricks.sdk import WorkspaceClient

w = WorkspaceClient()

def ler(caminho, tentativas=3):
    # A leitura de arquivos do Git folder pelo sistema de arquivos pode falhar (OSError Errno 5).
    # Nesse caso, baixa o mesmo arquivo pela API do workspace.
    for i in range(tentativas):
        try:
            with open(caminho, encoding="utf-8") as f:
                return f.read()
        except OSError as e:
            print(f"tentativa {i + 1}: {e}")
            time.sleep(3)
    if caminho.startswith("/Workspace/"):
        with w.workspace.download(caminho[len("/Workspace"):]) as f:
            print("lido pela API do workspace")
            return f.read().decode("utf-8")
    raise RuntimeError(f"Não foi possível ler {caminho}")

definicao = ler(JSON_ALTERNATIVO or os.path.abspath("../dashboards/painel_pede.json"))
json.loads(definicao)  # valida o JSON

warehouse = next(iter(w.warehouses.list()))
pasta = f"/Users/{w.current_user.me().user_name}"
print("warehouse:", warehouse.name, "| pasta:", pasta)

# COMMAND ----------

from databricks.sdk.service.dashboards import Dashboard

existente = next((d for d in w.lakeview.list() if d.display_name == NOME), None)
painel = Dashboard(display_name=NOME, warehouse_id=warehouse.id, serialized_dashboard=definicao, parent_path=pasta)

if existente:
    d = w.lakeview.update(existente.dashboard_id, dashboard=painel)
    print("Atualizado:", d.dashboard_id)
else:
    d = w.lakeview.create(dashboard=painel)
    print("Criado:", d.dashboard_id)

w.lakeview.publish(d.dashboard_id, warehouse_id=warehouse.id, embed_credentials=True)
url = f"{w.config.host}/dashboardsv3/{d.dashboard_id}/published"
displayHTML(f'Dashboard publicado: <a href="{url}" target="_blank">{url}</a>')
