# Decisões técnicas e achados de qualidade dos dados

Registro das decisões tomadas no tratamento da base PEDE 2022–2025, com a evidência que justifica cada uma.
Toda regra citada aqui está implementada em [`src/pede/transform.py`](../src/pede/transform.py) e coberta por
[`tests/test_transform.py`](../tests/test_transform.py).

## Arquitetura

```
Excel (4 abas) ──► Volume UC (raw) ──► pede_bronze.pede_AAAA ──► pede_silver.aluno_ano ──► pede_gold.* ──► Dashboard AI/BI + Genie
                                        (texto, fiel à origem)    (1 linha aluno×ano)        (métricas)
```

- **Bronze**: uma tabela por aba, tudo como texto, só os nomes de colunas são padronizados. Permite auditar a origem.
- **Silver**: uma tabela longa (`id_aluno`, `ano`), tipada, com regras de negócio, trajetória e flags de qualidade.
- **Gold**: tabelas/visões agregadas para o dashboard e o Genie.
- O código de regras é Python/pandas puro (sem Spark), para ser testável localmente. A base é pequena (~4 mil linhas),
  então pandas no driver é suficiente e mais simples.

## Achados e decisões

| # | Achado na origem | Evidência | Decisão |
|---|---|---|---|
| 1 | **RAs renumerados em 2025.** O RA-1 é Fase 7 em 2022 e ALFA em 2025. | Mesmo RA em 2024 e 2025 tem a mesma data de nascimento em só 0,2% dos casos (em 2023→2024: 100% de gênero igual e datas coerentes). | Ligação 2025→2024 por **data de nascimento + gênero** (chave única), confirmada pelo histórico `INDE 24` da aba 2025 = INDE 2024. Segundo passo: `INDE 24` + gênero + ano de ingresso. Resultado: 748 de 1.062 alunos ligados; 19 veteranos ficaram sem par. Tabela `pede_silver.cruzamento_ra_2025` guarda a ligação. |
| 2 | **Coluna Fase em 4 formatos**: `7` (2022), `FASE 3`/`ALFA` (2023), `3B` = fase+turma (2024/25). | Valores distintos por aba. | `fase_num` extraído por regra única (ALFA = 0); letra da turma separada em `turma`. |
| 3 | **Reestruturação das fases em 2025** (documento PEDE 2025): a antiga Fase 5 virou Fases 6 e 7 etc. | Cruzamento de fases 2024×2025 após a ligação confirma o deslocamento. | Criada `etapa_ensino` (Alfa / Fund. iniciais / Fund. finais / EM / Universitário / Formado), comparável entre anos. Limitação: a antiga Fase 2 mistura 5º e 6º ano. |
| 4 | **Casa Mágica 2025 (Fase 11)**: o documento cita ITP e OE, mas a planilha não tem essas colunas. | `INDE = IDA×0,5 + (IEG+IAA+IPS+IPP+IPV)×0,1` reproduz 100% dos 30 alunos da Fase 11. | Nessas linhas a coluna **IPP contém o ITP** e a coluna **IPV contém o OE**: movidos para `itp`/`oe`, e `ipp`/`ipv` ficam nulos para não misturar conceitos. |
| 5 | **Datas de nascimento 2023**: mistura de texto `m/d/aaaa` e datas em que o Excel trocou dia e mês. | Comparando com 2024 (mesmo RA), só 58% batiam; após a correção, >98%. | Texto lido como mês/dia; datas de 2023 têm dia e mês invertidos. |
| 6 | **Idade 2023** com valores como `1900-01-11`. | 34 valores distintos, vários em formato de data. | Converte `1900-01-DD` → DD (serial do Excel). |
| 7 | **Pedra** com grafias diferentes (`Agata`/`Ágata`) e valor `INCLUIR`. | 38 alunos em 2024 (Fase 9 = formados) com INDE/Pedra `INCLUIR`. | Normalizado; `INCLUIR` → nulo. |
| 8 | **Gênero** `Menina/Menino` (2022) × `Feminino/Masculino`. | — | Padronizado para Feminino/Masculino. |
| 9 | **IPP inexistente em 2022.** | Coluna ausente. | Mantido nulo; INDE 2022 não é recalculável (usa-se o informado). Comparações que envolvem IPP começam em 2023. |
| 10 | **INDE informado × recalculado** com os pesos oficiais. | 2023–2025: nenhuma diferença acima de 0,05 (só arredondamentos). 2022: não recalculável (sem IPP). | Mantido o INDE oficial; coluna `flag_inde_divergente` fica como controle contínuo para cargas futuras. |
| 11 | Valores levemente acima de 10 (IAA 10,002; IPV 10,01). | Máximos por coluna. | Limitados a 10. |
| 12 | **Nomes reais de avaliadores na aba 2025.** | Colunas `Avaliador1..6`. | Não levados para a silver; base original fora do GitHub (`.gitignore`). |
| 13 | Universitários/formados sem indicadores. | 2023/2024. | `flag_universitario_ou_formado` para filtrar em análises de desempenho. |

## Camada gold

- **Base analítica** (`flag_base_analitica`): programa regular com INDE, excluindo universitários/formados e a
  Casa Mágica 2025 (INDE com fórmula própria). Todas as médias e KPIs usam esse filtro. Em 2022–2025: 860 / 931 / 1.054 / 1.032 alunos.
- **Comparação entre anos** por `etapa_ensino`, nunca por número de fase (reestruturação de 2025).
- **Metric view** `mv_indicadores`: cada métrica (INDE médio, % defasagem severa, % Quartzo...) tem uma única
  definição, usada pelo dashboard e pelo Genie. Isso evita respostas diferentes para a mesma pergunta.
- **Classificações derivadas** para responder às perguntas de negócio: faixa de IEG/IDA (P3), perfil de
  autoavaliação = IAA − média(IDA, IEG) (P4), IPP × IAN (P6) e tendência do INDE vs. ano anterior (P2).

### Regra de priorização (pergunta 9)

Cinco sinais, 1 ponto cada: **IEG < 7, IDA < 5, IPV < 7, defasagem ≤ −2, pedra Quartzo**. Os limiares ficam
próximos do 1º quartil de cada indicador na base analítica (IEG 7,6; IPV 6,8; IDA 5,0).

| Score | Prioridade | Alunos (2022–2024) | % em Quartzo no ano seguinte |
|---|---|---|---|
| 0 | 4 - Baixa | 1.219 | 3,9% |
| 1 | 3 - Atenção | 440 | 11,6% |
| 2 | 2 - Alta | 183 | 30,6% |
| 3 | 1 - Crítica | 79 | 39,2% |
| 4 | 1 - Crítica | 59 | 52,5% |
| 5 | 1 - Crítica | 16 | 62,5% |

O risco cresce de forma monotônica e o padrão se repete em cada ano isoladamente. Base de referência: 11,4% dos
alunos estão em Quartzo no ano seguinte. Score ≥ 2 sinaliza 22% dos alunos e captura ~52% dos que vão para Quartzo.
Outras variáveis testadas e descartadas: IPS e IAA (a relação com o resultado seguinte é fraca e de sinal invertido)
e queda do INDE no ano anterior (não melhorou a regra).
Em 2025, 311 alunos (30%) estão em prioridade Alta ou Crítica (`vw_alunos_prioritarios`).

## Dashboard

- Gerado por código (`dashboards/gerar_painel.py` → `painel_pede.json`) e publicado via Databricks SDK
  (`notebooks/04_dashboard.py`): o painel é versionado no GitHub e pode ser recriado em outro workspace.
- Todos os gráficos de alunos usam a base analítica (`flag_base_analitica`); percentuais são médias de
  indicadores 0/1, então respeitam qualquer filtro.
- Cores fixas com significado: Quartzo/Crítica/Severa/Piora em vermelho, Topázio em azul, Em fase/Melhora/Baixa
  em verde. As pedras aparecem na ordem do INDE (1. Quartzo … 4. Topázio).
- P6 (IPP × IAN) começa em 2023, porque não há IPP em 2022; P7 não mostra a correlação do IPV com ele mesmo.

## Validações automatizadas

Executadas em `notebooks/02_silver_tratamento.py` e gravadas em `pede_silver.dq_checagens`:
- contagem de linhas igual à origem em todos os anos;
- chave `id_aluno + ano` única;
- indicadores dentro de 0–10;
- IAN coerente com a defasagem (Tabela 41) — 100% em todos os anos;
- % de INDE divergente do recalculado;
- % de nulos por indicador e ano;
- qualidade da ligação 2024→2025;
- gold: mesma contagem de linhas da silver, KPIs consistentes com a fato e todo aluno da base analítica com prioridade.

Os números da gold foram conferidos contra um cálculo independente em pandas: KPIs anuais, backtest e lista de
prioritários batem exatamente.

## Limitações de interpretação (para o Genie e para a apresentação)

- Comparações de **fase** entre 2024 e 2025 não são diretas; use `etapa_ensino`.
- A base não tem grupo de controle: evolução dos indicadores **não pode ser atribuída exclusivamente** ao programa.
- Saída da base (`presente_ano_seguinte = false`) mistura evasão, formatura e transferência para a Casa Mágica.
- IPV, IPS e IPP são avaliações de avaliadores (subjetivas), não medidas objetivas.
