-- Consultas SQL de referência para validar o Genie (e cadastrar como "SQL queries" de exemplo no espaço).
-- Catálogo/schema: workspace.pede_gold. Cada bloco: pergunta em linguagem natural + SQL que dá a resposta correta.

-- Q1 (P1/P2) Qual foi o INDE médio de cada ano?
SELECT ano, inde_medio FROM workspace.pede_gold.kpi_anual ORDER BY ano;

-- Q2 (P1) Qual o percentual de alunos com defasagem severa em cada etapa de ensino em 2025?
SELECT etapa_ensino, ROUND(100 * AVG(CASE WHEN nivel_defasagem = 'Severa' THEN 1 ELSE 0 END), 1) AS pct_defasagem_severa, COUNT(*) AS alunos FROM workspace.pede_gold.fato_aluno_ano WHERE flag_base_analitica AND ano = 2025 GROUP BY etapa_ensino ORDER BY etapa_ensino;

-- Q3 (P9) Quantos alunos estão em prioridade crítica e alta em 2025?
SELECT prioridade, COUNT(*) AS alunos FROM workspace.pede_gold.fato_aluno_ano WHERE flag_base_analitica AND ano = 2025 GROUP BY prioridade ORDER BY prioridade;

-- Q4 (P3) Qual o IDA médio por faixa de engajamento (IEG) em 2024?
SELECT faixa_ieg, ROUND(AVG(ida), 2) AS ida_medio, COUNT(*) AS alunos FROM workspace.pede_gold.fato_aluno_ano WHERE flag_base_analitica AND ano = 2024 GROUP BY faixa_ieg ORDER BY ida_medio;

-- Q5 (P10) Dos alunos que estavam em Quartzo em 2023, onde estavam em 2024?
SELECT pedra_destino, alunos, ROUND(100 * alunos / SUM(alunos) OVER (), 1) AS pct FROM workspace.pede_gold.transicao_pedra WHERE ano_origem = 2023 AND pedra_origem = 'Quartzo' ORDER BY alunos DESC;

-- Q6 (P7) Qual indicador tem a maior correlação com o IPV em 2024 (sem contar o próprio IPV)?
SELECT indicador, correlacao_com_ipv FROM workspace.pede_gold.correlacao_indicadores WHERE ano = 2024 AND indicador <> 'IPV' ORDER BY correlacao_com_ipv DESC;

-- Q7 (além do dashboard) Qual o INDE médio e o % de Topázio por tipo de instituição em 2025?
SELECT tipo_instituicao, COUNT(*) AS alunos, ROUND(AVG(inde), 2) AS inde_medio, ROUND(100 * AVG(CASE WHEN pedra = 'Topázio' THEN 1 ELSE 0 END), 1) AS pct_topazio FROM workspace.pede_gold.fato_aluno_ano WHERE flag_base_analitica AND ano = 2025 GROUP BY tipo_instituicao ORDER BY inde_medio DESC;

-- Q8 (além do dashboard) Entre os alunos que estavam no programa em 2024 e 2025, quantos melhoraram, pioraram ou ficaram estáveis no INDE, por gênero?
SELECT genero, tendencia_inde, COUNT(*) AS alunos FROM workspace.pede_gold.fato_aluno_ano WHERE flag_base_analitica AND ano = 2025 AND tendencia_inde IS NOT NULL GROUP BY genero, tendencia_inde ORDER BY genero, tendencia_inde;
