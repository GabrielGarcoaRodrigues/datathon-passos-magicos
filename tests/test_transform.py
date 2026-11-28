"""
Testes das regras de tratamento contra a planilha original.
Rodar na raiz do projeto:   python tests/test_transform.py      (ou: pytest tests/)
Requer o arquivo 'BASE DE DADOS PEDE - DATATHON.xlsx' na raiz (ou em data/raw/).
"""
import os
import sys

import pandas as pd

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "src"))
from pede import transform as t  # noqa: E402

NOME = "BASE DE DADOS PEDE - DATATHON.xlsx"
ARQ = next(p for p in [os.path.join(RAIZ, NOME), os.path.join(RAIZ, "data", "raw", NOME)] if os.path.exists(p))

_cache = {}


def silver():
    if not _cache:
        abas = pd.read_excel(ARQ, sheet_name=None)
        bronzes = {t.ABAS[a]: t.para_bronze(df, a, NOME) for a, df in abas.items()}
        s, xw = t.montar_silver(bronzes)
        _cache.update(abas=abas, bronzes=bronzes, silver=s, xw=xw)
    return _cache


def test_contagem_linhas_preservada():
    c = silver()
    for aba, df in c["abas"].items():
        assert (c["silver"]["ano"] == t.ABAS[aba]).sum() == len(df), aba


def test_chave_unica():
    assert not silver()["silver"].duplicated(["id_aluno", "ano"]).any()


def test_fase_sempre_identificada():
    assert silver()["silver"]["fase_num"].notna().all()


def test_ian_segue_tabela_41():
    s = silver()["silver"]
    esperado = s["defasagem"].map(lambda x: 10 if x >= 0 else 5 if x >= -2 else 2.5)
    assert (esperado == s["ian"]).all()


def test_inde_recalculado_2025_bate():
    s = silver()["silver"]
    d = s[(s["ano"] == 2025)]
    assert (d["dif_inde_recalculado"] < 0.01).mean() > 0.95


def test_casa_magica_itp_oe():
    s = silver()["silver"]
    cm = s[(s["ano"] == 2025) & s["flag_casa_magica"]]
    assert len(cm) == 30
    assert cm["itp"].notna().all() and cm["oe"].notna().all() and cm["ipp"].isna().all()
    assert (cm["dif_inde_recalculado"] < 0.001).all()


def test_datas_2023_corrigidas():
    s = silver()["silver"]
    a = s[s["ano"] == 2023].set_index("id_aluno")["data_nascimento"]
    b = s[s["ano"] == 2024].set_index("id_aluno")["data_nascimento"]
    j = pd.concat([a.rename("a"), b.rename("b")], axis=1, join="inner").dropna()
    assert (j["a"] == j["b"]).mean() > 0.98, (j["a"] == j["b"]).mean()


def test_idade_2023_sem_datas():
    s = silver()["silver"]
    assert s.loc[s["ano"] == 2023, "idade"].between(5, 30).all()


def test_ligacao_2024_2025_coerente():
    s = silver()["silver"]
    xw = silver()["xw"]
    assert xw["ra_2025"].is_unique and xw["ra_2024"].is_unique
    assert len(xw) > 550
    # quem foi ligado deve, em geral, avançar de etapa ou permanecer (nunca regredir muito de idade)
    a = s[s["ano"] == 2024].set_index("id_aluno")["idade"]
    b = s[s["ano"] == 2025].set_index("id_aluno")["idade"]
    j = pd.concat([a.rename("a"), b.rename("b")], axis=1, join="inner").dropna()
    assert ((j["b"] - j["a"]).between(0, 2)).mean() > 0.97


def test_pedras_normalizadas():
    s = silver()["silver"]
    assert set(s["pedra"].dropna()) <= set(t.ORDEM_PEDRAS)


def test_preparar_para_spark():
    s = silver()["silver"]
    recs = t.preparar_para_spark(s.head(50), t.TIPOS_SILVER)
    assert len(recs) == 50 and set(recs[0]) == set(t.TIPOS_SILVER)


if __name__ == "__main__":
    falhas = 0
    for nome, fn in list(globals().items()):
        if nome.startswith("test_") and callable(fn):
            try:
                fn()
                print("OK   ", nome)
            except AssertionError as e:
                falhas += 1
                print("FALHA", nome, e)
    c = silver()
    print("\nResumo silver:", c["silver"].shape, "| ligados 2024->2025:", len(c["xw"]),
          c["xw"]["metodo_ligacao"].value_counts().to_dict())
    print(t.checagens_qualidade(c["silver"], c["xw"]).query("status=='ALERTA'").to_string())
    sys.exit(1 if falhas else 0)
