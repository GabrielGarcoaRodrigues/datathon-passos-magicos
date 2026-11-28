# Guia passo a passo no Databricks Free Edition

## 1. Publicar o código no GitHub (uma vez)

1. Crie um repositório **público** no GitHub (ex.: `datathon-passos-magicos`), sem README.
2. Na pasta do projeto, rode:
   ```
   git add .
   git commit -m "Ingestão bronze e tratamento silver"
   git remote add origin https://github.com/<seu-usuario>/datathon-passos-magicos.git
   git push -u origin main
   ```
   A planilha e os PDFs **não** sobem (estão no `.gitignore`).

## 2. Trazer o repositório para o Databricks

1. Menu lateral **Workspace** → sua pasta de usuário → botão **Create** → **Git folder**.
2. Cole a URL do repositório e confirme. A pasta `datathon-passos-magicos` aparece com `notebooks/`, `src/` etc.
3. Para depois enviar alterações feitas no Databricks, configure o token do GitHub em
   **Settings → Linked accounts → Git integration**.

## 3. Rodar a ingestão (bronze)

1. Abra `notebooks/01_bronze_ingestao`.
2. No seletor de computação (canto superior direito), escolha **Serverless**.
3. Rode as células até **"Setup: schemas e volume"** (inclusive). Isso cria os schemas `pede_bronze`,
   `pede_silver`, `pede_gold` e o volume `raw`.
4. Menu **Catalog** → `workspace` → `pede_bronze` → **Volumes** → `raw` → **Upload to this volume** →
   envie `BASE DE DADOS PEDE - DATATHON.xlsx`.
5. Volte ao notebook e clique em **Run all**. A última célula deve mostrar "Bronze OK".

## 4. Rodar o tratamento (silver)

1. Abra `notebooks/02_silver_tratamento` (Serverless) → **Run all**.
2. Confira:
   - a tabela de checagens de qualidade (o único ALERTA esperado é "% nulos ipp 2022", porque o IPP não existe em 2022);
   - a tabela de transição de fases 2024→2025 (os números devem andar "para frente");
   - a mensagem final "Silver OK".
3. Em **Catalog** → `pede_silver` → `aluno_ano`, verifique que as colunas têm descrições (aba *Overview*).
   Essas descrições são o contexto que o Genie vai ler.

## 5. Rodar a camada gold

1. Abra `notebooks/03_gold_camada_analitica` (Serverless) → **Run all** (≈ 2 minutos; a maior parte é a gravação
   dos comentários das colunas).
2. A última célula deve mostrar "Gold OK". A célula 7 informa a versão da metric view criada.

## 6. Publicar o dashboard

1. Abra `notebooks/04_dashboard` (Serverless) → **Run all**. O notebook cria (ou atualiza, se já existir com o
   mesmo nome) o dashboard **"Passos Mágicos · PEDE 2022-2025"** a partir de `dashboards/painel_pede.json` e
   o publica. O link aparece no fim da última célula; o painel também fica em **Dashboards** no menu lateral.
2. Para mudar o painel, edite `dashboards/gerar_painel.py`, rode `python dashboards/gerar_painel.py` e publique de
   novo. Atalho sem precisar de pull: envie o novo `painel_pede.json` para o volume `raw` (marcando *Overwrite*) e
   preencha o parâmetro **json** do notebook com `/Volumes/workspace/pede_bronze/raw/painel_pede.json`.
3. Páginas: 1. Visão geral · 2. Desempenho e engajamento · 3. Autoavaliação e psicossocial ·
   4. Risco e prioridade (com a lista de alunos) · 5. Trajetória e efetividade.

## 7. Configurar o Genie

1. Menu **Genie Agents** → **New** → **Select tables manually** → busque `pede_gold` e marque as 7 tabelas e a
   metric view `mv_indicadores` → **Create manually**.
2. **Configure → Instructions:** cole o bloco de instruções de [`genie/instrucoes_genie.md`](../genie/instrucoes_genie.md) → Save.
3. **Configure → Examples → Add → Example query:** cadastre os 4 exemplos SQL do mesmo arquivo.
4. **Configure → About:** nome, descrição e *Common questions* (as 6 perguntas sugeridas).
5. Valide com as perguntas de [`genie/consultas_referencia.sql`](../genie/consultas_referencia.sql), comparando com o SQL
   rodado no SQL Editor. Registre em `genie/validacao_genie.md`.

## 8. Atualizar o código vindo do GitHub

No Git folder, clique no nome do branch (`main`) → **Pull**. Se aparecer *"This folder could not be read as a
Git repository"*, crie um novo Git folder com a mesma URL (outro nome) e mande o antigo para a lixeira.

## 9. Evidências para a entrega

Tire prints de:
- Catalog mostrando os 3 schemas e as tabelas;
- resultado da tabela `pede_silver.dq_checagens`;
- aba *Overview* de `aluno_ano` com os comentários das colunas;
- cada página do dashboard publicado;
- as respostas do Genie às perguntas de validação (com o "Show code" aberto) e a aba Instructions.

## Problemas comuns

| Erro | Solução |
|---|---|
| `OSError: [Errno 5] Input/output error: .../src/pede/*.py` | Falha intermitente de leitura de arquivos do Git folder logo após clonar/atualizar. Os notebooks já tentam de novo automaticamente; se persistir, abra o arquivo no editor do Databricks e rode a célula de novo. |
| *Invalid widget definition* em um gráfico do dashboard | A especificação do widget no JSON não foi aceita. Corrija a função correspondente em `gerar_painel.py` e publique de novo. |
| `ModuleNotFoundError: pede` | O notebook precisa estar dentro do Git folder (o código busca `../src`). Não importe o notebook avulso. |
| `Arquivo não encontrado em /Volumes/...` | Confira o nome exato do arquivo no volume ou ajuste o widget **Arquivo no volume** no topo do notebook. |
| `CATALOG workspace not found` | Em **Catalog**, veja o nome do seu catálogo e mude o widget **Catálogo**. |
| Erro no `%pip install` | Verifique se o notebook está em **Serverless** e rode de novo. |
