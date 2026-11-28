"""
Números da apresentação gerencial + investigação de viabilidade de modelo preditivo (pergunta 9).

Reproduz em pandas as mesmas regras da camada gold (notebook 03), a partir da planilha original, para que cada número
da apresentação seja rastreável. Os principais valores foram conferidos contra o Databricks (SQL de referência do Genie).

Uso (na raiz do projeto):  python analises/analise_apresentacao.py
Saída: imprime as tabelas e grava analises/resultados_apresentacao.json
"""
import json
import os
import sys

import numpy as np
import pandas as pd

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "src"))
from pede import transform as t  # noqa: E402

ARQ = os.path.join(RAIZ, "BASE DE DADOS PEDE - DATATHON.xlsx")
R = {}


def guarda(chave, df):
    """Guarda o resultado (para o JSON) e imprime."""
    print(f"\n=== {chave} ===")
    print(df.to_string() if isinstance(df, (pd.DataFrame, pd.Series)) else df)
    R[chave] = json.loads(df.to_json(orient="split", force_ascii=False)) if isinstance(df, (pd.DataFrame, pd.Series)) else df


# ---------------------------------------------------------------------------------------------------------------
# Fato aluno x ano com as mesmas regras do notebook 03
# ---------------------------------------------------------------------------------------------------------------
abas = pd.read_excel(ARQ, sheet_name=None)
bronzes = {t.ABAS[a]: t.para_bronze(df, a, os.path.basename(ARQ)) for a, df in abas.items()}
s, _ = t.montar_silver(bronzes)
s = s.sort_values(["id_aluno", "ano"]).reset_index(drop=True)

s["base"] = (~s["flag_universitario_ou_formado"].astype(bool)
             & ~(s["flag_casa_magica"].astype(bool) & (s["ano"] >= 2025)) & s["inde"].notna())
ORDEM = {"Quartzo": 1, "Ágata": 2, "Ametista": 3, "Topázio": 4}
s["pedra_ordem"] = s["pedra"].map(ORDEM)
s["faixa_ieg"] = np.select([s.ieg >= 9, s.ieg >= 7, s.ieg.notna()], ["Alto", "Médio", "Baixo"], None)
s["faixa_ida"] = np.select([s.ida >= 8, s.ida >= 5, s.ida.notna()], ["Alto", "Médio", "Baixo"], None)
gap = s.iaa - (s.ida + s.ieg) / 2
s["perfil"] = np.select([gap.isna(), gap >= 2, gap <= -2], [None, "Superestima", "Subestima"], "Coerente")
s["sinal_ipp_ian"] = np.select(
    [s.ipp.isna(), (s.ian < 10) & (s.ipp < 7), (s.ian == 10) & (s.ipp < 7), (s.ian == 2.5) & (s.ipp >= 8)],
    ["Sem IPP", "Reforça defasagem", "IPP baixo sem defasagem", "IPP alto com defasagem severa"], "Coerente")
s["tendencia"] = np.select([s.delta_inde >= 0.5, s.delta_inde <= -0.5, s.delta_inde.notna()],
                           ["Melhora", "Piora", "Estável"], None)
sinais = {"ieg": s.ieg < 7, "ida": s.ida < 5, "ipv": s.ipv < 7, "def": s.defasagem <= -2, "qz": s.pedra == "Quartzo"}
s["score"] = sum(v.fillna(False).astype(int) for v in sinais.values()).where(s["base"])
g = s.groupby("id_aluno")
prox_ano, prox_pedra = g["ano"].shift(-1), g["pedra"].shift(-1)
s["pedra_seg"] = prox_pedra.where(prox_ano == s.ano + 1)
s["qz_seg"] = (s["pedra_seg"] == "Quartzo").where(s["pedra_seg"].notna())

b = s[s["base"]].copy()
pct = lambda x: round(100 * x.mean(), 1)  # noqa: E731

# ---------------------------------------------------------------------------------------------------------------
# Perguntas 1 a 8, 10
# ---------------------------------------------------------------------------------------------------------------
guarda("alunos_por_ano", b.groupby("ano").size())
guarda("P1_defasagem_nivel_ano", pd.crosstab(b.ano, b.nivel_defasagem))
guarda("P1_defasagem_pct_ano", (pd.crosstab(b.ano, b.nivel_defasagem, normalize="index") * 100).round(1))
guarda("P1_severa_etapa_ano", b.pivot_table(index="etapa_ensino", columns="ano",
                                            values="nivel_defasagem", aggfunc=lambda x: pct(x == "Severa")))
guarda("P2_ida_ano", b.groupby("ano")["ida"].mean().round(2))
guarda("P2_ida_etapa_ano", b.pivot_table(index="etapa_ensino", columns="ano", values="ida", aggfunc="mean").round(2))
guarda("P2_tendencia_ano", (pd.crosstab(b.ano, b.tendencia, normalize="index") * 100).round(1))
# consistência: alunos com 2 variações seguidas
d = b[["id_aluno", "ano", "delta_inde"]].dropna()
d["delta_ant"] = d.groupby("id_aluno")["delta_inde"].shift(1)
d2 = d.dropna()
cons = pd.Series({
    "alunos_com_2_variacoes": len(d2),
    "duas_altas_>=0,5": int(((d2.delta_inde >= .5) & (d2.delta_ant >= .5)).sum()),
    "duas_quedas_<=-0,5": int(((d2.delta_inde <= -.5) & (d2.delta_ant <= -.5)).sum()),
    "inverteu_sinal": int((np.sign(d2.delta_inde) * np.sign(d2.delta_ant) < 0).sum()),
    "corr_delta_seguido": round(d2.delta_inde.corr(d2.delta_ant), 3),
})
guarda("P2_consistencia", cons)
guarda("P3_por_faixa_ieg", b.groupby("faixa_ieg").agg(alunos=("id_aluno", "size"), ida=("ida", "mean"), ipv=("ipv", "mean"),
                                                      pct_topazio=("pedra", lambda x: pct(x == "Topázio")),
                                                      pct_quartzo=("pedra", lambda x: pct(x == "Quartzo"))).round(2))
guarda("P4_perfil_ano", (pd.crosstab(b.ano, b.perfil, normalize="index") * 100).round(1))
guarda("P4_perfil_resultado", b.groupby("perfil").agg(alunos=("id_aluno", "size"), iaa=("iaa", "mean"), ida=("ida", "mean"),
                                                      ieg=("ieg", "mean"), inde=("inde", "mean"),
                                                      pct_quartzo=("pedra", lambda x: pct(x == "Quartzo"))).round(2))
guarda("P5_ips_por_tendencia", b.groupby("tendencia").agg(alunos=("id_aluno", "size"), ips=("ips", "mean"),
                                                          delta_ieg=("delta_ieg", "mean")).round(2))
guarda("P5_corr_delta_ips", pd.Series({c: round(b["delta_ips"].corr(b[c]), 3) for c in ["delta_inde", "delta_ida", "delta_ieg"]}))
b["ips_baixo"] = b.ips < b.ips.quantile(.25)
guarda("P5_ips_baixo_vs_resto", b.groupby("ips_baixo").agg(alunos=("id_aluno", "size"), ida=("ida", "mean"), ieg=("ieg", "mean"),
                                                           delta_inde=("delta_inde", "mean"),
                                                           qz_seg=("qz_seg", "mean")).round(3))
guarda("P6_ipp_ian", pd.crosstab(b[b.ano >= 2023].sinal_ipp_ian, b[b.ano >= 2023].ano))
guarda("P6_ipp_por_nivel_ian", b[b.ano >= 2023].groupby("nivel_defasagem")["ipp"].describe()[["count", "mean", "25%", "75%"]].round(2))
ind = ["ian", "ida", "ieg", "iaa", "ips", "ipp", "ipv"]
guarda("P7_P8_corr_2024", pd.DataFrame({"com_inde": [b[b.ano == 2024][c].corr(b[b.ano == 2024].inde) for c in ind],
                                        "com_ipv": [b[b.ano == 2024][c].corr(b[b.ano == 2024].ipv) for c in ind]},
                                       index=ind).round(3))
guarda("P8_combinacao_ieg_ida", b.pivot_table(index="faixa_ieg", columns="faixa_ida", values="inde", aggfunc="mean").round(2))
guarda("P8_combinacao_ieg_ida_n", pd.crosstab(b.faixa_ieg, b.faixa_ida))
guarda("P8_combinacao_pct_topazio", b.pivot_table(index="faixa_ieg", columns="faixa_ida", values="pedra",
                                                  aggfunc=lambda x: pct(x == "Topázio")))
guarda("P8_combinacao_pct_quartzo", b.pivot_table(index="faixa_ieg", columns="faixa_ida", values="pedra",
                                                  aggfunc=lambda x: pct(x == "Quartzo")))
guarda("P7_ipv_alto_vs_baixo", b.assign(ipv_7=np.where(b.ipv >= 7, "IPV >= 7", "IPV < 7")).groupby("ipv_7")[ind + ["inde"]].mean().round(2))

# P10: transição entre pedras (quem ficou na base no ano seguinte)
tr = b[b.ano < 2025].copy()
tr["destino"] = np.where(tr.pedra_seg.notna(), tr.pedra_seg.map(ORDEM).sub(tr.pedra_ordem).pipe(np.sign).map(
    {1: "Subiu", 0: "Manteve", -1: "Desceu"}), np.where(g["ano"].shift(-1).loc[tr.index] == tr.ano + 1, "Sem pedra", "Saiu"))
guarda("P10_transicao_geral", (pd.crosstab(tr.pedra, tr.destino, normalize="index") * 100).round(1))
guarda("P10_transicao_n", pd.crosstab(tr.pedra, tr.destino, margins=True))
ficaram = tr[tr.destino.isin(["Subiu", "Manteve", "Desceu"])]
guarda("P10_ficaram_resumo", (ficaram.destino.value_counts(normalize=True) * 100).round(1))
guarda("P10_saida_por_pedra", tr.groupby("pedra").apply(lambda x: pct(x.destino == "Saiu"), include_groups=False))
coorte = b[b.id_aluno.isin(b[b.ano == 2022].id_aluno)]
guarda("P10_coorte_2022", coorte.groupby("ano").agg(alunos=("id_aluno", "size"), inde=("inde", "mean"),
                                                    pct_topazio=("pedra", lambda x: pct(x == "Topázio")),
                                                    pct_quartzo=("pedra", lambda x: pct(x == "Quartzo"))).round(2))
guarda("P10_anos_programa", b.groupby("anos_no_programa").agg(alunos=("id_aluno", "size"), inde=("inde", "mean"),
                                                              pct_topazio=("pedra", lambda x: pct(x == "Topázio"))).round(2))

# P11: outras descobertas
guarda("P11_tipo_instituicao_2025", b[b.ano == 2025].groupby("tipo_instituicao").agg(
    alunos=("id_aluno", "size"), inde=("inde", "mean"), pct_topazio=("pedra", lambda x: pct(x == "Topázio"))).round(2))
guarda("P11_genero", b.groupby(["ano", "genero"])["inde"].mean().unstack().round(2))
guarda("P11_saida_por_score", tr.groupby("score").apply(lambda x: pct(x.destino == "Saiu"), include_groups=False))
guarda("P11_saida_por_ano", tr.groupby("ano").apply(lambda x: pct(x.destino == "Saiu"), include_groups=False))

# ---------------------------------------------------------------------------------------------------------------
# P9: regra de priorização x modelo preditivo (validação temporal)
# ---------------------------------------------------------------------------------------------------------------
from sklearn.ensemble import HistGradientBoostingClassifier  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import average_precision_score, roc_auc_score  # noqa: E402
from sklearn.pipeline import make_pipeline  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402

m = b[b.qz_seg.notna()].copy()
m["y"] = m.qz_seg.astype(int)
feats = ["inde", "ian", "ida", "ieg", "iaa", "ips", "ipv", "defasagem", "pedra_ordem", "fase_num", "idade",
         "anos_no_programa"]
m["delta_inde_f"] = m.delta_inde.fillna(0)
m["tem_hist"] = m.delta_inde.notna().astype(int)
m["fem"] = (m.genero == "Feminino").astype(int)
m["publica"] = (m.tipo_instituicao == "Pública").astype(int)
X_cols = feats + ["delta_inde_f", "tem_hist", "fem", "publica"]
treino, teste = m[m.ano <= 2023], m[m.ano == 2024]  # treina 2022->23 e 2023->24; testa 2024->25
Xtr = treino[X_cols].fillna(treino[X_cols].median())
Xte = teste[X_cols].fillna(treino[X_cols].median())


def topk(score, y, frac):
    k = int(round(frac * len(y)))
    idx = np.argsort(-np.asarray(score, dtype=float), kind="stable")[:k]
    return round(np.asarray(y)[idx].mean() * 100, 1), round(np.asarray(y)[idx].sum() / np.asarray(y).sum() * 100, 1)


frac = (teste.score >= 2).mean()
linhas = {}
for nome, sc in {
    "Pedra atual = Quartzo": (teste.pedra == "Quartzo").astype(int) + teste.inde.rank(pct=True).rsub(1) * 0.01,
    "INDE atual (menor = maior risco)": -teste.inde,
    "Regra de priorização (score 0-5)": teste.score + teste.inde.rank(pct=True).rsub(1) * 0.01,
}.items():
    p, r = topk(sc, teste.y, frac)
    linhas[nome] = [round(roc_auc_score(teste.y, sc), 3), round(average_precision_score(teste.y, sc), 3), p, r]
for nome, mod in {"Regressão logística": make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)),
                  "Gradient boosting": HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200,
                                                                      random_state=42)}.items():
    mod.fit(Xtr, treino.y)
    sc = mod.predict_proba(Xte)[:, 1]
    p, r = topk(sc, teste.y, frac)
    linhas[nome] = [round(roc_auc_score(teste.y, sc), 3), round(average_precision_score(teste.y, sc), 3), p, r]
res = pd.DataFrame(linhas, index=["AUC", "precisao_media", f"precisao_top_{frac:.0%}", f"recall_top_{frac:.0%}"]).T
guarda("P9_modelos_teste_2024_para_2025", res)
guarda("P9_base_modelo", pd.Series({"treino_linhas": len(treino), "treino_taxa_quartzo": round(treino.y.mean() * 100, 1),
                                    "teste_linhas": len(teste), "teste_taxa_quartzo": round(teste.y.mean() * 100, 1),
                                    "fracao_sinalizada": round(frac * 100, 1)}))
coef = pd.Series(make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)).fit(Xtr, treino.y)[-1].coef_[0],
                 index=X_cols).sort_values()
guarda("P9_coef_logistica_padronizado", coef.round(2))

with open(os.path.join(RAIZ, "analises", "resultados_apresentacao.json"), "w", encoding="utf-8") as f:
    json.dump(R, f, ensure_ascii=False, indent=1)

# Backtest da regra: chance de estar em Quartzo no ano seguinte, por score (todas as transições)
guarda("P9_backtest_por_score", b[b.qz_seg.notna()].groupby("score").agg(
    alunos=("id_aluno", "size"), pct_quartzo_ano_seguinte=("qz_seg", lambda x: pct(x.astype(float)))))
guarda("P9_prioridade_2025", b[b.ano == 2025].score.value_counts().sort_index())
with open(os.path.join(RAIZ, "analises", "resultados_apresentacao.json"), "w", encoding="utf-8") as f:
    json.dump(R, f, ensure_ascii=False, indent=1)
