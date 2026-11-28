"""
Gera a definição do AI/BI Dashboard (formato Lakeview) a partir de código, para que o painel seja
versionado e reproduzível. Saída: dashboards/painel_pede.json
Uso:  python dashboards/gerar_painel.py [catalogo]
O notebook 04_dashboard publica esse JSON no workspace.
"""
import json
import os
import sys

CAT = sys.argv[1] if len(sys.argv) > 1 else "workspace"
G = f"{CAT}.pede_gold"

# ---------------------------------------------------------------------------
# Datasets
# ---------------------------------------------------------------------------
PEDRA_ROT = """CASE {c} WHEN 'Quartzo' THEN '1. Quartzo' WHEN 'Ágata' THEN '2. Ágata'
    WHEN 'Ametista' THEN '3. Ametista' WHEN 'Topázio' THEN '4. Topázio' ELSE {c} END"""

FATO_SQL = f"""
SELECT *,
  {PEDRA_ROT.format(c="pedra")}                                AS pedra_rot,
  CASE faixa_ieg WHEN 'Baixo' THEN '1. Baixo (< 7)' WHEN 'Médio' THEN '2. Médio (7 a 9)'
                 WHEN 'Alto' THEN '3. Alto (>= 9)' END        AS faixa_ieg_rot,
  coalesce(tendencia_inde, 'Sem ano anterior')                AS tendencia_rot,
  CASE WHEN pedra = 'Topázio' THEN 1 ELSE 0 END               AS pct_topazio,
  CASE WHEN pedra = 'Quartzo' THEN 1 ELSE 0 END               AS pct_quartzo,
  CASE WHEN nivel_defasagem = 'Severa' THEN 1 ELSE 0 END      AS pct_def_severa,
  CASE WHEN nivel_defasagem = 'Em fase' THEN 1 ELSE 0 END     AS pct_em_fase,
  CASE WHEN score_risco >= 2 THEN 1 ELSE 0 END                AS pct_prioridade,
  CASE WHEN score_risco >= 3 THEN 1 ELSE 0 END                AS eh_critico,
  CASE WHEN score_risco = 2 THEN 1 ELSE 0 END                 AS eh_alto
FROM {G}.fato_aluno_ano
WHERE flag_base_analitica"""

DATASETS = {
    "fato": ("Alunos (base analítica)", FATO_SQL),
    # P6 só faz sentido onde existe IPP (não há IPP em 2022)
    "fato_ipp": ("Alunos com IPP", f"SELECT * FROM ({FATO_SQL}) WHERE sinal_ipp_ian <> 'Sem IPP'"),
    "corr": ("Correlação dos indicadores", f"SELECT * FROM {G}.correlacao_indicadores"),
    "corr_ipv": ("Correlação com o IPV", f"SELECT * FROM {G}.correlacao_indicadores WHERE indicador <> 'IPV'"),
    "backtest": ("Backtest da regra de risco",
                 f"SELECT *, pct_quartzo_no_ano_seguinte / 100 AS frac_quartzo FROM {G}.risco_backtest "
                 "WHERE ano = '2022-2024'"),
    "transicao": ("Transição de pedras", f"""
SELECT *, {PEDRA_ROT.format(c="pedra_origem")} AS origem_rot, {PEDRA_ROT.format(c="pedra_destino")} AS destino_rot
FROM {G}.transicao_pedra"""),
    "prior": ("Alunos prioritários", f"SELECT * FROM {G}.vw_alunos_prioritarios ORDER BY score_risco DESC, inde"),
}

# cores com significado (as mesmas em todas as páginas)
VERMELHO, AMBAR, AMARELO, VERDE, AZUL, ROXO, CINZA, CINZA_CLARO = (
    "#E5484D", "#F5A524", "#E2C400", "#30A46C", "#0090FF", "#8E4EC6", "#8B8D98", "#C2C4CB")
CORES = {
    "pedra": {"1. Quartzo": VERMELHO, "2. Ágata": AMBAR, "3. Ametista": ROXO, "4. Topázio": AZUL,
              "Saiu da base": CINZA, "Sem pedra": CINZA_CLARO},
    "defasagem": {"Em fase": VERDE, "Moderada": AMBAR, "Severa": VERMELHO},
    "prioridade": {"1 - Crítica": VERMELHO, "2 - Alta": AMBAR, "3 - Atenção": AMARELO, "4 - Baixa": VERDE},
    "perfil": {"Coerente": AZUL, "Subestima": AMBAR, "Superestima": ROXO},
    "tendencia": {"Melhora": VERDE, "Estável": AZUL, "Piora": VERMELHO, "Sem ano anterior": CINZA_CLARO},
}
PCT = {"type": "number-percent", "decimalPlaces": {"type": "max", "places": 1}}
DEC = {"type": "number-plain", "decimalPlaces": {"type": "max", "places": 2}}

_n = [0]


def _nome(prefixo):
    _n[0] += 1
    return f"{prefixo}_{_n[0]:02d}"


def campo(expr, nome=None):
    return {"name": nome or expr, "expression": expr}


def _query(ds, fields, disagg=False, name="main_query"):
    return {"name": name, "query": {"datasetName": ds, "fields": fields, "disaggregated": disagg}}


def _frame(titulo, descricao=None):
    f = {"showTitle": True, "title": titulo}
    if descricao:
        f["showDescription"] = True
        f["description"] = descricao
    return f


def texto(md):
    # cada linha precisa terminar em \n; linha em branco separa parágrafos no markdown
    return {"name": _nome("txt"), "multilineTextboxSpec": {"lines": [l + "\n" for l in md.strip().split("\n")]}}


def contador(ds, expr, titulo, descricao=None, formato=None):
    f = campo(expr, "valor")
    val = {"fieldName": "valor", "displayName": titulo}
    if formato:
        val["format"] = formato
    return {"name": _nome("kpi"), "queries": [_query(ds, [f])],
            "spec": {"version": 2, "widgetType": "counter",
                     "encodings": {"value": val},
                     "frame": _frame(titulo, descricao)}}


def grafico(tipo, ds, x, y, titulo, cor=None, descricao=None, x_tipo="categorical", y_nome=None,
            x_nome=None, cor_nome=None, empilhado=True, cores=None, y_formato=None):
    """tipo: bar | line. x, y, cor = (expressão, nome_do_campo)."""
    fields = [campo(*x), campo(*y)] + ([campo(*cor)] if cor else [])
    enc = {"x": {"fieldName": x[1], "scale": {"type": x_tipo}, "displayName": x_nome or x[1]},
           "y": {"fieldName": y[1], "scale": {"type": "quantitative"}, "displayName": y_nome or y[1]}}
    if y_formato:
        enc["y"]["format"] = y_formato
    if cor:
        escala = {"type": "categorical"}
        if cores:
            escala["mappings"] = [{"value": v, "color": c} for v, c in CORES[cores].items()]
        enc["color"] = {"fieldName": cor[1], "scale": escala, "displayName": cor_nome or cor[1]}
    spec = {"version": 3, "widgetType": tipo, "encodings": enc, "frame": _frame(titulo, descricao)}
    if tipo == "bar" and cor and not empilhado:
        spec["mark"] = {"layout": "group"}
    return {"name": _nome(tipo), "queries": [_query(ds, fields)], "spec": spec}


def dispersao(ds, x, y, cor, titulo, descricao=None, nomes=("x", "y", "cor"), cores=None):
    fields = [campo(f"`{x}`", x), campo(f"`{y}`", y), campo(f"`{cor}`", cor)]
    enc = {"x": {"fieldName": x, "scale": {"type": "quantitative"}, "displayName": nomes[0]},
           "y": {"fieldName": y, "scale": {"type": "quantitative"}, "displayName": nomes[1]},
           "color": {"fieldName": cor, "scale": {"type": "categorical"}, "displayName": nomes[2]}}
    if cores:
        enc["color"]["scale"]["mappings"] = [{"value": v, "color": c} for v, c in CORES[cores].items()]
    return {"name": _nome("scatter"), "queries": [_query(ds, fields, disagg=True)],
            "spec": {"version": 3, "widgetType": "scatter", "encodings": enc, "frame": _frame(titulo, descricao)}}


def tabela(ds, colunas, titulo, descricao=None):
    """colunas: lista de (campo, título, tipo), tipo em string | integer | float."""
    fields = [campo(f"`{c}`", c) for c, _, _ in colunas]
    cols = []
    for i, (c, t, tipo) in enumerate(colunas):
        col = {"fieldName": c, "booleanValues": ["false", "true"], "imageUrlTemplate": "{{ @ }}",
               "imageTitleTemplate": "{{ @ }}", "imageWidth": "", "imageHeight": "",
               "linkUrlTemplate": "{{ @ }}", "linkTextTemplate": "{{ @ }}", "linkTitleTemplate": "{{ @ }}",
               "linkOpenInNewTab": True, "type": tipo, "displayAs": "string" if tipo == "string" else "number",
               "visible": True, "order": 100000 + i, "title": t, "allowSearch": tipo == "string",
               "alignContent": "left" if tipo == "string" else "right", "allowHTML": False,
               "highlightLinks": False, "useMonospaceFont": False, "preserveWhitespace": False,
               "displayName": t}
        if tipo == "float":
            col["numberFormat"] = "0.00"
        cols.append(col)
    return {"name": _nome("tbl"), "queries": [_query(ds, fields, disagg=True)],
            "spec": {"version": 1, "widgetType": "table", "encodings": {"columns": cols},
                     "invisibleColumns": [], "allowHTMLByDefault": False, "itemsPerPage": 25,
                     "paginationSize": "default", "condensed": True, "withRowNumber": False,
                     "frame": _frame(titulo, descricao)}}


def filtro(coluna, titulo, datasets, tipo="filter-multi-select"):
    queries, fields = [], []
    for ds in datasets:
        qn = f"f_{coluna}_{ds}"
        queries.append(_query(ds, [campo(f"`{coluna}`", coluna)], name=qn))
        fields.append({"fieldName": coluna, "displayName": titulo, "queryName": qn})
    return {"name": _nome("flt"), "queries": queries,
            "spec": {"version": 2, "widgetType": tipo, "encodings": {"fields": fields},
                     "frame": _frame(titulo)}}


def pos(x, y, w, h):
    return {"x": x, "y": y, "width": w, "height": h}


# expressões reutilizadas
ANO = ("`ano`", "ano")
ETAPA = ("`etapa_ensino`", "etapa_ensino")
CONT = ("COUNT(`id_aluno`)", "alunos")


def media(col, nome=None):
    return (f"AVG(`{col}`)", nome or f"media_{col}")


# ---------------------------------------------------------------------------
# Páginas
# ---------------------------------------------------------------------------
def FILTROS_FATO(y, datasets=("fato",)):
    ds = list(datasets)
    return [
        (filtro("ano", "Ano", ds), pos(0, y, 2, 1)),
        (filtro("etapa_ensino", "Etapa de ensino", ds), pos(2, y, 2, 1)),
        (filtro("genero", "Gênero", ds), pos(4, y, 1, 1)),
        (filtro("tipo_instituicao", "Tipo de escola", ds), pos(5, y, 1, 1)),
    ]


PEDRA = ("`pedra_rot`", "pedra_rot")
FAIXA_IEG = ("`faixa_ieg_rot`", "faixa_ieg_rot")
TENDENCIA = ("`tendencia_rot`", "tendencia_rot")

p1 = [
    (texto("""
## Passos Mágicos · PEDE 2022–2025

Visão executiva do desenvolvimento educacional dos alunos do programa regular (Alfa a Fase 10).

**Como ler:** indicadores de 0 a 10 (maior = melhor). Comparações entre anos usam *etapa de ensino*, porque as fases foram renumeradas em 2025.
"""), pos(0, 0, 6, 2)),
    *FILTROS_FATO(2),
    (contador("fato", "COUNT(`id_aluno`)", "Alunos"), pos(0, 3, 1, 2)),
    (contador("fato", "AVG(`inde`)", "INDE médio", "Índice de Desenvolvimento Educacional (0-10)", DEC), pos(1, 3, 1, 2)),
    (contador("fato", "AVG(`pct_topazio`)", "% Topázio", "Pedra mais alta (INDE >= 8,5)", PCT), pos(2, 3, 1, 2)),
    (contador("fato", "AVG(`pct_quartzo`)", "% Quartzo", "Pedra mais baixa (INDE < 6,2)", PCT), pos(3, 3, 1, 2)),
    (contador("fato", "AVG(`pct_def_severa`)", "% defasagem severa", "3+ anos atrás da fase ideal (defasagem < -2)", PCT), pos(4, 3, 1, 2)),
    (contador("fato", "AVG(`pct_prioridade`)", "% prioridade alta/crítica",
              "Score de risco >= 2 (ver página Risco)", PCT), pos(5, 3, 1, 2)),
    (grafico("line", "fato", ANO, media("inde", "inde_medio"), "INDE médio por etapa de ensino",
             cor=ETAPA, x_nome="Ano", y_nome="INDE médio", cor_nome="Etapa"), pos(0, 5, 3, 5)),
    (grafico("bar", "fato", ANO, CONT, "Distribuição das pedras por ano", cor=PEDRA, cores="pedra",
             x_nome="Ano", y_nome="Alunos", cor_nome="Pedra"), pos(3, 5, 3, 5)),
    (grafico("bar", "fato", ANO, CONT, "P1 · Nível de defasagem (IAN) por ano",
             cor=("`nivel_defasagem`", "nivel_defasagem"), cores="defasagem",
             x_nome="Ano", y_nome="Alunos", cor_nome="Defasagem",
             descricao="Em fase: defasagem >= 0 · Moderada: -1 ou -2 · Severa: 3+ anos de atraso"), pos(0, 10, 3, 5)),
    (grafico("bar", "fato", ETAPA, media("pct_def_severa", "pct_severa"), "P1 · % com defasagem severa por etapa",
             cor=ANO, x_nome="Etapa", y_nome="% defasagem severa", cor_nome="Ano", empilhado=False, y_formato=PCT,
             descricao="Grupos que demandam atenção prioritária"), pos(3, 10, 3, 5)),
]

p2 = [
    *FILTROS_FATO(0),
    (grafico("line", "fato", ANO, media("ida", "ida_medio"), "P2 · IDA médio por etapa",
             cor=ETAPA, x_nome="Ano", y_nome="IDA médio", cor_nome="Etapa",
             descricao="Desempenho acadêmico: média de Matemática, Português e Inglês"), pos(0, 1, 3, 5)),
    (grafico("bar", "fato", TENDENCIA, CONT, "P2 · Tendência individual do INDE vs. ano anterior",
             cor=ANO, x_nome="Tendência", y_nome="Alunos", cor_nome="Ano", empilhado=False,
             descricao="Melhora/Piora = variação >= 0,5 ponto. Separa tendência consistente de oscilação."), pos(3, 1, 3, 5)),
    (grafico("bar", "fato", FAIXA_IEG, media("ida", "ida_medio"), "P3 · IDA médio por faixa de engajamento",
             x_nome="Faixa de IEG", y_nome="IDA médio",
             descricao="Quanto maior o engajamento, melhor o desempenho?"), pos(0, 6, 2, 5)),
    (grafico("bar", "fato", FAIXA_IEG, media("ipv", "ipv_medio"), "P3 · IPV médio por faixa de engajamento",
             x_nome="Faixa de IEG", y_nome="IPV médio"), pos(2, 6, 2, 5)),
    (grafico("bar", "fato", FAIXA_IEG, media("pct_topazio", "pct_topazio"), "P3 · % Topázio por faixa de engajamento",
             x_nome="Faixa de IEG", y_nome="% Topázio", y_formato=PCT), pos(4, 6, 2, 5)),
    (grafico("bar", "corr", ("`indicador`", "indicador"), ("AVG(`correlacao_com_inde`)", "corr_inde"),
             "P8 · Correlação de cada indicador com o INDE", cor=ANO, empilhado=False,
             x_nome="Indicador", y_nome="Correlação (Pearson)", cor_nome="Ano",
             descricao="Associação, não causa. Parte é mecânica: o INDE é calculado a partir desses indicadores."), pos(0, 11, 3, 5)),
    (grafico("bar", "corr_ipv", ("`indicador`", "indicador"), ("AVG(`correlacao_com_ipv`)", "corr_ipv"),
             "P7 · Correlação de cada indicador com o IPV (ponto de virada)", cor=ANO, empilhado=False,
             x_nome="Indicador", y_nome="Correlação (Pearson)", cor_nome="Ano",
             descricao="Quais dimensões mais acompanham o ponto de virada"), pos(3, 11, 3, 5)),
]

p3 = [
    *FILTROS_FATO(0, ("fato", "fato_ipp")),
    (grafico("bar", "fato", ANO, CONT, "P4 · Autoavaliação vs. resultado observado",
             cor=("`perfil_autoavaliacao`", "perfil_autoavaliacao"), cores="perfil",
             x_nome="Ano", y_nome="Alunos", cor_nome="Perfil",
             descricao="Superestima: IAA 2+ pontos acima da média de IDA e IEG"), pos(0, 1, 3, 5)),
    (dispersao("fato", "ida", "iaa", "perfil_autoavaliacao", "P4 · IAA (autoavaliação) x IDA (desempenho)",
               nomes=("IDA", "IAA", "Perfil"), cores="perfil"), pos(3, 1, 3, 5)),
    (grafico("bar", "fato_ipp", ("`sinal_ipp_ian`", "sinal_ipp_ian"), CONT,
             "P6 · Avaliação psicopedagógica (IPP) x defasagem (IAN)",
             cor=ANO, x_nome="Situação", y_nome="Alunos", cor_nome="Ano", empilhado=False,
             descricao="2023 em diante (não há IPP em 2022). 'IPP baixo sem defasagem' e 'IPP alto com defasagem severa' merecem análise individual"),
     pos(0, 6, 3, 5)),
    (grafico("bar", "fato", TENDENCIA, media("ips", "ips_medio"), "P5 · IPS médio por tendência do INDE",
             x_nome="Tendência do INDE", y_nome="IPS médio",
             descricao="Avaliação psicossocial das psicólogas"), pos(3, 6, 3, 5)),
    (grafico("line", "fato", ANO, media("ips", "ips_medio"), "P5 · IPS médio por etapa", cor=ETAPA,
             x_nome="Ano", y_nome="IPS médio", cor_nome="Etapa"), pos(0, 11, 3, 5)),
    (grafico("line", "fato", ANO, media("iaa", "iaa_medio"), "P4 · IAA médio por etapa", cor=ETAPA,
             x_nome="Ano", y_nome="IAA médio", cor_nome="Etapa"), pos(3, 11, 3, 5)),
]

p4 = [
    (texto("""
### Regra de priorização (P9)

1 ponto para cada sinal: **IEG < 7 · IDA < 5 · IPV < 7 · defasagem ≤ -2 · pedra Quartzo**.

Prioridade **Crítica** = 3+ sinais · **Alta** = 2 · **Atenção** = 1 · **Baixa** = 0.

O gráfico ao lado mostra a validação histórica: quanto maior o score, maior a chance de o aluno estar em Quartzo no ano seguinte.
"""), pos(0, 0, 3, 3)),
    (grafico("bar", "backtest", ("`score_risco`", "score_risco"), ("AVG(`frac_quartzo`)", "pct"),
             "Validação: % em Quartzo no ano seguinte, por score (2022-2024)",
             x_nome="Score de risco", y_nome="% em Quartzo no ano seguinte", y_formato=PCT), pos(3, 0, 3, 5)),
    (filtro("ano", "Ano", ["fato"]), pos(0, 3, 1, 1)),
    (filtro("etapa_ensino", "Etapa de ensino", ["fato", "prior"]), pos(1, 3, 2, 1)),
    (contador("fato", "SUM(`eh_critico`)", "Alunos em prioridade crítica"), pos(0, 4, 1, 2)),
    (contador("fato", "SUM(`eh_alto`)", "Alunos em prioridade alta"), pos(1, 4, 1, 2)),
    (contador("fato", "AVG(`pct_prioridade`)", "% alta ou crítica", formato=PCT), pos(2, 4, 1, 2)),
    (grafico("bar", "fato", ETAPA, CONT, "Prioridade por etapa de ensino", cor=("`prioridade`", "prioridade"),
             cores="prioridade", x_nome="Etapa", y_nome="Alunos", cor_nome="Prioridade"), pos(0, 6, 6, 5)),
    (tabela("prior", [("id_aluno", "Aluno", "string"), ("etapa_ensino", "Etapa", "string"),
                      ("fase_label", "Fase", "string"), ("turma", "Turma", "string"),
                      ("prioridade", "Prioridade", "string"), ("motivos_risco", "Motivos", "string"),
                      ("inde", "INDE", "float"), ("pedra", "Pedra", "string"), ("ieg", "IEG", "float"),
                      ("ida", "IDA", "float"), ("ipv", "IPV", "float"), ("defasagem", "Defasagem", "integer"),
                      ("tendencia_inde", "Tendência", "string")],
            "Lista de acompanhamento · ano mais recente (prioridade crítica e alta)"), pos(0, 11, 6, 8)),
]

p5 = [
    (filtro("ano_origem", "Ano de origem", ["transicao"]), pos(0, 0, 2, 1)),
    (grafico("bar", "transicao", ("`origem_rot`", "origem_rot"), ("SUM(`alunos`)", "alunos"),
             "P10 · Para onde vão os alunos de cada pedra no ano seguinte", cor=("`destino_rot`", "destino_rot"),
             cores="pedra", x_nome="Pedra no ano", y_nome="Alunos", cor_nome="Pedra no ano seguinte",
             descricao="'Saiu da base' mistura evasão, formatura e outras saídas"), pos(0, 1, 6, 6)),
    (filtro("etapa_ensino", "Etapa de ensino", ["fato"]), pos(0, 7, 2, 1)),
    (grafico("line", "fato", ("`anos_no_programa`", "anos_no_programa"), media("inde", "inde_medio"),
             "P10 · INDE médio por tempo no programa", x_tipo="quantitative",
             x_nome="Anos no programa", y_nome="INDE médio",
             descricao="Associação, não causa: alunos que permanecem podem ser diferentes dos que saem"), pos(0, 8, 3, 5)),
    (grafico("line", "fato", ("`anos_no_programa`", "anos_no_programa"), media("pct_topazio", "pct_topazio"),
             "P10 · % Topázio por tempo no programa", x_tipo="quantitative",
             x_nome="Anos no programa", y_nome="% Topázio", y_formato=PCT), pos(3, 8, 3, 5)),
]

PAGINAS = [
    ("visao_geral", "1. Visão geral", p1),
    ("desempenho", "2. Desempenho e engajamento", p2),
    ("psicossocial", "3. Autoavaliação e psicossocial", p3),
    ("risco", "4. Risco e prioridade", p4),
    ("trajetoria", "5. Trajetória e efetividade", p5),
]


def montar():
    return {
        "datasets": [{"name": k, "displayName": d, "queryLines": [q.strip()]} for k, (d, q) in DATASETS.items()],
        "pages": [{"name": n, "displayName": d, "pageType": "PAGE_TYPE_CANVAS",
                   "layout": [{"widget": w, "position": p} for w, p in itens]}
                  for n, d, itens in PAGINAS],
    }


if __name__ == "__main__":
    destino = os.path.join(os.path.dirname(os.path.abspath(__file__)), "painel_pede.json")
    with open(destino, "w", encoding="utf-8") as f:
        json.dump(montar(), f, ensure_ascii=False, indent=1)
    print("gerado:", destino)
