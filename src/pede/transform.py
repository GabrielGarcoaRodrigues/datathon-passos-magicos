"""
Regras de tratamento da base PEDE (Passos Mágicos) - 2022 a 2025.

Este módulo é a ÚNICA fonte das regras de limpeza. Ele é importado:
  - pelos notebooks do Databricks (notebooks/01_bronze_ingestao.py e 02_silver_tratamento.py)
  - pelos testes locais (tests/test_transform.py)
Assim o mesmo código roda localmente e no Databricks (reprodutibilidade).

Só depende de pandas/numpy (sem pyspark), para poder ser testado fora do Databricks.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime

import numpy as np
import pandas as pd

ABAS = {"PEDE2022": 2022, "PEDE2023": 2023, "PEDE2024": 2024, "PEDE2025": 2025}

INDICADORES = ["ian", "ida", "ieg", "iaa", "ips", "ipp", "ipv", "itp", "oe"]

# Pesos oficiais do INDE (documento "PEDE: Pontos importantes - 2025")
PESOS_INDE_FASES_0_10 = {"ian": .1, "ida": .2, "ieg": .2, "iaa": .1, "ips": .1, "ipp": .1, "ipv": .2}
PESOS_INDE_FASE_11 = {"ida": .5, "ieg": .1, "iaa": .1, "ips": .1, "itp": .1, "oe": .1}

ORDEM_PEDRAS = ["Quartzo", "Ágata", "Ametista", "Topázio"]


# ---------------------------------------------------------------------------
# BRONZE: só padroniza nomes de colunas e guarda tudo como texto
# ---------------------------------------------------------------------------
def nome_coluna(c: str) -> str:
    """'Instituição de ensino' -> 'instituicao_de_ensino'; 'Nº Av' -> 'n_av'."""
    c = str(c).replace("º", "").replace("°", "")
    c = unicodedata.normalize("NFKD", c).encode("ascii", "ignore").decode()
    c = re.sub(r"[^0-9a-zA-Z]+", "_", c).strip("_").lower()
    return c or "coluna_sem_nome"


def _texto(v):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return None
    if isinstance(v, (pd.Timestamp, datetime)):
        return v.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    s = str(v).strip()
    return s if s != "" else None


def para_bronze(df: pd.DataFrame, aba: str, arquivo: str) -> pd.DataFrame:
    """Converte uma aba do Excel para o formato bronze (colunas snake_case, valores texto)."""
    out = df.copy()
    novos, vistos = [], {}
    for c in out.columns:
        n = nome_coluna(c)
        if n in vistos:  # colunas duplicadas na origem ('Ativo/ Inativo' e 'Ativo/ Inativo.1')
            vistos[n] += 1
            n = f"{n}_{vistos[n]}"
        else:
            vistos[n] = 0
        novos.append(n)
    out.columns = novos
    for c in out.columns:
        out[c] = out[c].map(_texto).astype(object)
    out["_aba_origem"] = aba
    out["_arquivo_origem"] = arquivo
    out["_linha_origem"] = np.arange(2, len(out) + 2)  # linha no Excel (1 = cabeçalho)
    return out


# ---------------------------------------------------------------------------
# Funções auxiliares de limpeza
# ---------------------------------------------------------------------------
def _num(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s.astype(str).str.replace(",", ".", regex=False), errors="coerce")


def _col(df, *nomes):
    for n in nomes:
        if n in df.columns:
            return df[n]
    return pd.Series([None] * len(df), index=df.index, dtype=object)


def fase_num(v) -> float:
    """'ALFA'->0, 'FASE 3'->3, '3B'->3, '10A'->10, '7'->7."""
    if v is None:
        return np.nan
    s = str(v).upper()
    if "ALFA" in s:
        return 0
    m = re.match(r"\s*(?:FASE\s*)?(\d+)", s)
    return float(m.group(1)) if m else np.nan


def turma_de_fase(v) -> str | None:
    """Em 2024/2025 a coluna Fase traz fase+turma ('3B'). Extrai a letra da turma."""
    if v is None:
        return None
    m = re.match(r"^\d+([A-Z]+)$", str(v).strip().upper())
    return m.group(1) if m else None


def idade(v) -> float:
    """Em 2023 algumas idades vieram como data do Excel ('1900-01-11') -> 11."""
    if v is None:
        return np.nan
    s = str(v)
    m = re.match(r"^1900-01-(\d{2})", s)
    if m:
        return float(int(m.group(1)))
    try:
        return float(s)
    except ValueError:
        return np.nan


def data_nascimento(v, ano: int):
    """
    2023: strings 'm/d/aaaa' e datas que o Excel interpretou com dia e mês trocados
    (só acontece quando dia <= 12). Validado contra a aba 2024 do mesmo RA.
    """
    if v is None:
        return pd.NaT
    s = str(v)
    m = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})$", s)
    if m:
        return pd.Timestamp(int(m.group(3)), int(m.group(1)), int(m.group(2)))
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        a, x, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if ano == 2023:  # mês e dia invertidos na origem
            x, y = y, x
        return pd.Timestamp(a, x, y)
    return pd.NaT


def genero(v):
    if v is None:
        return None
    s = str(v).lower()
    if s.startswith(("menina", "fem")):
        return "Feminino"
    if s.startswith(("menino", "masc")):
        return "Masculino"
    return None


def pedra(v):
    if v is None:
        return None
    s = unicodedata.normalize("NFKD", str(v)).encode("ascii", "ignore").decode().lower().strip()
    return {"quartzo": "Quartzo", "agata": "Ágata", "ametista": "Ametista", "topazio": "Topázio"}.get(s)


def tipo_instituicao(v):
    if v is None:
        return None
    s = str(v).lower()
    if "públic" in s or "public" in s:
        return "Pública"
    if "privada" in s or "decisão" in s or "jp ii" in s:
        return "Privada (bolsa/parceria)"
    if "concluiu" in s or "formado" in s or "universit" in s:
        return "Concluiu EM / Universitário"
    return "Outros"


def nivel_defasagem(d):
    """Tabela 41 - Critérios do IAN: D>=0 em fase; 0>D>=-2 moderada; D<-2 severa."""
    if pd.isna(d):
        return None
    if d >= 0:
        return "Em fase"
    if d >= -2:
        return "Moderada"
    return "Severa"


def etapa_ensino(fase, ano: int):
    """
    Agrupamento COMPARÁVEL entre anos, necessário porque a numeração das fases mudou em 2025.
    Estrutura 2022-2024: 0=Alfa, 1=3º-4º ano, 2=5º-6º, 3=7º-8º, 4=9º, 5-7=EM, 8=Universitário, 9=Formado
    Estrutura 2025:      0=Alfa, 1-3=3º-5º, 4-7=6º-9º, 8-10=EM, 11=Casa Mágica (EM técnico), 12=Univ., 13=Formado
    Obs.: a antiga Fase 2 mistura 5º e 6º ano; foi alocada em 'Fund. anos iniciais' (limitação documentada).
    """
    if pd.isna(fase):
        return None
    f = int(fase)
    if ano <= 2024:
        mapa = {0: "0. Alfa", 1: "1. Fund. anos iniciais", 2: "1. Fund. anos iniciais",
                3: "2. Fund. anos finais", 4: "2. Fund. anos finais",
                5: "3. Ensino Médio", 6: "3. Ensino Médio", 7: "3. Ensino Médio",
                8: "4. Universitário", 9: "5. Formado"}
    else:
        mapa = {0: "0. Alfa", 1: "1. Fund. anos iniciais", 2: "1. Fund. anos iniciais", 3: "1. Fund. anos iniciais",
                4: "2. Fund. anos finais", 5: "2. Fund. anos finais", 6: "2. Fund. anos finais", 7: "2. Fund. anos finais",
                8: "3. Ensino Médio", 9: "3. Ensino Médio", 10: "3. Ensino Médio", 11: "3. Ensino Médio",
                12: "4. Universitário", 13: "5. Formado"}
    return mapa.get(f)


def _sim_nao(v):
    if v is None:
        return None
    s = str(v).strip().lower()
    return True if s == "sim" else False if s in ("não", "nao") else None


# ---------------------------------------------------------------------------
# SILVER: uma linha por aluno x ano, colunas padronizadas
# ---------------------------------------------------------------------------
def para_silver_ano(b: pd.DataFrame, ano: int) -> pd.DataFrame:
    """Recebe o bronze de UM ano e devolve o silver daquele ano (sem id_aluno unificado ainda)."""
    yy = str(ano)[2:]
    s = pd.DataFrame(index=b.index)
    s["ano"] = ano
    s["ra_original"] = b["ra"]
    s["fase_original"] = b["fase"]
    s["fase_num"] = b["fase"].map(fase_num)
    turma_fase = b["fase"].map(turma_de_fase)
    s["turma"] = turma_fase.where(turma_fase.notna(), _col(b, "turma"))
    s["estrutura_fases"] = "2025 (nova)" if ano >= 2025 else "2022-2024 (antiga)"
    s["etapa_ensino"] = s["fase_num"].map(lambda f: etapa_ensino(f, ano))
    s["flag_casa_magica"] = (ano >= 2025) & (s["fase_num"] == 11) | ((ano == 2024) & (b["fase"] == "7E"))
    s["fase_ideal_texto"] = _col(b, "fase_ideal")
    s["fase_ideal_num"] = s["fase_ideal_texto"].map(fase_num)
    s["defasagem"] = _num(_col(b, "defasagem", "defas"))
    s["nivel_defasagem"] = s["defasagem"].map(nivel_defasagem)

    s["genero"] = _col(b, "genero").map(genero)
    s["idade"] = _col(b, f"idade_{yy}", "idade").map(idade)
    s["data_nascimento"] = _col(b, "data_de_nasc").map(lambda v: data_nascimento(v, ano))
    ano_nasc = _num(_col(b, "ano_nasc"))
    s["ano_nascimento"] = s["data_nascimento"].dt.year.where(s["data_nascimento"].notna(), ano_nasc)
    s["ano_ingresso"] = _num(_col(b, "ano_ingresso"))
    s["anos_no_programa"] = ano - s["ano_ingresso"]
    s["instituicao_ensino"] = _col(b, "instituicao_de_ensino")
    s["tipo_instituicao"] = s["instituicao_ensino"].map(tipo_instituicao)
    s["escola"] = _col(b, "escola")

    s["inde"] = _num(_col(b, f"inde_{ano}", f"inde_{yy}"))
    s["pedra"] = _col(b, f"pedra_{ano}", f"pedra_{yy}").map(pedra)
    for c in ["ian", "ida", "ieg", "iaa", "ips", "ipp", "ipv"]:
        s[c] = _num(_col(b, c))
    s["itp"] = np.nan
    s["oe"] = np.nan
    s["nota_mat"] = _num(_col(b, "mat", "matem"))
    s["nota_por"] = _num(_col(b, "por", "portug"))
    s["nota_ing"] = _num(_col(b, "ing", "ingles"))
    s["n_avaliadores"] = _num(_col(b, "n_av"))
    s["atingiu_pv"] = _col(b, "atingiu_pv").map(_sim_nao)
    s["indicado_pv"] = _col(b, "indicado").map(_sim_nao)
    s["rec_psicologia"] = _col(b, "rec_psicologia")
    s["rec_avaliador_1"] = _col(b, "rec_av1")

    # Casa Mágica 2025: na planilha, a coluna IPP contém o ITP e a coluna IPV contém o OE.
    # Comprovado: INDE = IDA*0,5 + (IEG+IAA+IPS+IPP+IPV)*0,1 bate 100% para os 30 alunos da fase 11.
    cm = s["flag_casa_magica"] & (ano >= 2025)
    s.loc[cm, "itp"] = s.loc[cm, "ipp"]
    s.loc[cm, "oe"] = s.loc[cm, "ipv"]
    s.loc[cm, ["ipp", "ipv"]] = np.nan

    # Valores fora da escala 0-10 (ex.: IAA 10.002, IPV 10.01) -> limitados a 10
    for c in INDICADORES + ["inde"]:
        s[c] = s[c].clip(upper=10)

    s["inde_recalculado"] = s.apply(recalcula_inde, axis=1)
    s["dif_inde_recalculado"] = (s["inde"] - s["inde_recalculado"]).abs().round(4)
    s["flag_inde_divergente"] = s["dif_inde_recalculado"] > 0.05
    s["flag_universitario_ou_formado"] = s["etapa_ensino"].isin(["4. Universitário", "5. Formado"])
    s["flag_indicadores_completos"] = s[["ida", "ieg", "iaa", "ips", "ipv"]].notna().all(axis=1) | \
        (s["flag_casa_magica"] & s[["ida", "ieg", "iaa", "ips", "itp", "oe"]].notna().all(axis=1))
    s["_linha_origem"] = b["_linha_origem"].values
    return s


def recalcula_inde(r):
    """Recalcula o INDE pelos pesos oficiais. 2022 não tem IPP -> não recalculável (None)."""
    if r["ano"] >= 2025 and r["flag_casa_magica"]:
        pesos = PESOS_INDE_FASE_11
    else:
        pesos = PESOS_INDE_FASES_0_10
    vals = [r[k] for k in pesos]
    if any(pd.isna(v) for v in vals):
        return np.nan
    return round(sum(r[k] * w for k, w in pesos.items()), 4)


# ---------------------------------------------------------------------------
# Ligação de alunos 2024 -> 2025 (RAs foram renumerados em 2025)
# ---------------------------------------------------------------------------
def cruzamento_ra_2025(s24: pd.DataFrame, s25: pd.DataFrame, inde24_na_aba_2025: pd.Series) -> pd.DataFrame:
    """
    Os RAs da aba 2025 NÃO correspondem aos RAs de 2022-2024 (ex.: RA-1 é Fase 7 em 2022 e ALFA em 2025).
    Estratégia de ligação (documentada em docs/decisoes_tecnicas.md):
      Passo 1: chave data_nascimento + gênero, única nos dois anos; confirmada se o
               histórico 'INDE 24' da aba 2025 bate com o INDE 2024 (|dif| < 0,01)
               ou, quando INDE ausente, se o ano de ingresso é igual.
      Passo 2: alunos ainda sem par -> chave INDE 24 (4 casas) + gênero + ano ingresso, única.
    Retorna: ra_2025, ra_2024, metodo_ligacao
    """
    a = s24[["ra_original", "data_nascimento", "genero", "ano_ingresso", "inde"]].copy()
    b = s25[["ra_original", "data_nascimento", "genero", "ano_ingresso"]].copy()
    b["inde24"] = _num(inde24_na_aba_2025).values

    def chave_dn(d):
        return d["data_nascimento"].dt.strftime("%Y-%m-%d") + "|" + d["genero"].fillna("")

    a["k"], b["k"] = chave_dn(a), chave_dn(b)
    ua = a[a["k"].notna()].drop_duplicates("k", keep=False)
    ub = b[b["k"].notna()].drop_duplicates("k", keep=False)
    m = ub.merge(ua, on="k", suffixes=("_25", "_24"))
    inde_ok = (m["inde24"] - m["inde"]).abs() < 0.01
    sem_inde = m["inde24"].isna() & m["inde"].isna() & (m["ano_ingresso_25"] == m["ano_ingresso_24"])
    p1 = m[inde_ok | sem_inde][["ra_original_25", "ra_original_24"]].assign(metodo_ligacao="data_nasc+genero")

    restantes_b = b[~b["ra_original"].isin(p1["ra_original_25"]) & b["inde24"].notna()].copy()
    restantes_a = a[~a["ra_original"].isin(p1["ra_original_24"]) & a["inde"].notna()].copy()
    for d, col in ((restantes_b, "inde24"), (restantes_a, "inde")):
        d["k2"] = d[col].round(4).astype(str) + "|" + d["genero"].fillna("") + "|" + d["ano_ingresso"].astype(str)
    m2 = restantes_b.drop_duplicates("k2", keep=False).merge(
        restantes_a.drop_duplicates("k2", keep=False), on="k2", suffixes=("_25", "_24"))
    p2 = m2[["ra_original_25", "ra_original_24"]].assign(metodo_ligacao="inde24+genero+ingresso")

    x = pd.concat([p1, p2], ignore_index=True)
    return x.rename(columns={"ra_original_25": "ra_2025", "ra_original_24": "ra_2024"})


def montar_silver(bronzes: dict[int, pd.DataFrame]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    bronzes: {ano: dataframe bronze}. Retorna (silver_aluno_ano, cruzamento_ra_2025).
    id_aluno = RA de 2022-2024 (consistente entre esses anos); em 2025 usa o RA de 2024 ligado,
    ou 'RA25-n' para alunos novos/sem par.
    """
    silvers = {ano: para_silver_ano(b, ano) for ano, b in bronzes.items()}
    xw = pd.DataFrame(columns=["ra_2025", "ra_2024", "metodo_ligacao"])
    if 2024 in silvers and 2025 in silvers:
        xw = cruzamento_ra_2025(silvers[2024], silvers[2025], _col(bronzes[2025], "inde_24"))
    for ano, s in silvers.items():
        if ano == 2025:
            mapa = dict(zip(xw["ra_2025"], xw["ra_2024"]))
            s["id_aluno"] = s["ra_original"].map(
                lambda r: mapa.get(r, "RA25-" + str(r).replace("RA-", "")))
            s["metodo_ligacao"] = s["ra_original"].map(
                dict(zip(xw["ra_2025"], xw["metodo_ligacao"]))).fillna("sem_par_2024")
        else:
            s["id_aluno"] = s["ra_original"]
            s["metodo_ligacao"] = "ra_original"
    silver = pd.concat(silvers.values(), ignore_index=True)
    silver = adicionar_trajetoria(silver)
    cols = ["id_aluno", "ano"] + [c for c in silver.columns if c not in ("id_aluno", "ano")]
    return silver[cols], xw


def adicionar_trajetoria(s: pd.DataFrame) -> pd.DataFrame:
    """Para cada aluno: 1º ano na base, nº de anos na base e variações vs. ano anterior."""
    s = s.sort_values(["id_aluno", "ano"]).copy()
    g = s.groupby("id_aluno")
    s["primeiro_ano_base"] = g["ano"].transform("min")
    s["qtd_anos_base"] = g["ano"].transform("count")
    s["ano_anterior"] = g["ano"].shift(1)
    consecutivo = s["ano_anterior"] == s["ano"] - 1
    for c in ["inde", "ida", "ieg", "ian", "ipv", "ips", "iaa", "ipp"]:
        s[f"delta_{c}"] = (s[c] - g[c].shift(1)).where(consecutivo)
    s["pedra_anterior"] = g["pedra"].shift(1).where(consecutivo)
    rank = {p: i for i, p in enumerate(ORDEM_PEDRAS)}
    s["mudanca_pedra"] = (s["pedra"].map(rank) - s["pedra_anterior"].map(rank))
    s["presente_ano_seguinte"] = (g["ano"].shift(-1) == s["ano"] + 1).astype(object)
    s.loc[s["ano"] == s["ano"].max(), "presente_ano_seguinte"] = None  # último ano: desconhecido
    return s.reset_index(drop=True)


# ---------------------------------------------------------------------------
# Qualidade de dados
# ---------------------------------------------------------------------------
def checagens_qualidade(silver: pd.DataFrame, xw: pd.DataFrame) -> pd.DataFrame:
    linhas = []

    def add(chk, ano, valor, esperado, ok, obs=""):
        linhas.append({"checagem": chk, "ano": ano, "valor": float(valor), "esperado": esperado,
                       "status": "OK" if ok else "ALERTA", "observacao": obs})

    dup = silver.duplicated(["id_aluno", "ano"]).sum()
    add("chave id_aluno+ano única", None, dup, "0 duplicados", dup == 0)
    for ano, d in silver.groupby("ano"):
        add("linhas", ano, len(d), "> 0", len(d) > 0)
        for c in ["inde", "ian", "ida", "ieg", "iaa", "ips", "ipp", "ipv"]:
            pct = d[c].isna().mean() * 100
            add(f"% nulos {c}", ano, round(pct, 2), "<= 15%", pct <= 15,
                "IPP não existe em 2022; fase 11 usa ITP/OE; universitários/formados sem indicadores" if pct > 15 else "")
            fora = ((d[c] < 0) | (d[c] > 10)).sum()
            add(f"{c} fora de 0-10", ano, fora, "0", fora == 0)
        regra_ian = d.dropna(subset=["defasagem", "ian"])
        esperado = regra_ian["defasagem"].map(lambda x: 10 if x >= 0 else 5 if x >= -2 else 2.5)
        diverg = (esperado != regra_ian["ian"]).sum()
        add("IAN coerente com defasagem (Tabela 41)", ano, diverg, "0", diverg == 0)
        rec = d["dif_inde_recalculado"].dropna()
        if len(rec):
            pct = (rec > 0.05).mean() * 100
            add("% INDE divergente do recalculado (>0,05)", ano, round(pct, 2), "<= 15%", pct <= 15)
        else:
            add("% INDE divergente do recalculado (>0,05)", ano, -1, "n/a", True,
                "Não recalculável: 2022 não possui IPP")
        sem_fase = d["fase_num"].isna().sum()
        add("fase não identificada", ano, sem_fase, "0", sem_fase == 0)
    if len(xw):
        n25 = (silver["ano"] == 2025).sum()
        lig = len(xw)
        antigos = silver[(silver["ano"] == 2025) & (silver["ano_ingresso"] <= 2024)]
        nao_lig = (antigos["metodo_ligacao"] == "sem_par_2024").sum()
        add("alunos 2025 ligados a 2024", 2025, lig, "informativo", True, f"{lig} de {n25}")
        add("alunos 2025 veteranos (ingresso<=2024) sem par em 2024", 2025, nao_lig, "<= 10% dos veteranos",
            nao_lig <= 0.1 * max(len(antigos), 1))
    return pd.DataFrame(linhas)


# ---------------------------------------------------------------------------
# Esquema da tabela silver (para gravar no Delta com tipos corretos)
# ---------------------------------------------------------------------------
TIPOS_SILVER = {
    "id_aluno": "string", "ano": "int", "ra_original": "string", "fase_original": "string",
    "fase_num": "int", "turma": "string", "estrutura_fases": "string", "etapa_ensino": "string",
    "flag_casa_magica": "boolean", "fase_ideal_texto": "string", "fase_ideal_num": "int",
    "defasagem": "int", "nivel_defasagem": "string", "genero": "string", "idade": "int",
    "data_nascimento": "date", "ano_nascimento": "int", "ano_ingresso": "int", "anos_no_programa": "int",
    "instituicao_ensino": "string", "tipo_instituicao": "string", "escola": "string",
    "inde": "double", "pedra": "string", "ian": "double", "ida": "double", "ieg": "double", "iaa": "double",
    "ips": "double", "ipp": "double", "ipv": "double", "itp": "double", "oe": "double",
    "nota_mat": "double", "nota_por": "double", "nota_ing": "double", "n_avaliadores": "int",
    "atingiu_pv": "boolean", "indicado_pv": "boolean", "rec_psicologia": "string", "rec_avaliador_1": "string",
    "inde_recalculado": "double", "dif_inde_recalculado": "double", "flag_inde_divergente": "boolean",
    "flag_universitario_ou_formado": "boolean", "flag_indicadores_completos": "boolean",
    "_linha_origem": "int", "metodo_ligacao": "string", "primeiro_ano_base": "int", "qtd_anos_base": "int",
    "ano_anterior": "int", "delta_inde": "double", "delta_ida": "double", "delta_ieg": "double",
    "delta_ian": "double", "delta_ipv": "double", "delta_ips": "double", "delta_iaa": "double",
    "delta_ipp": "double", "pedra_anterior": "string", "mudanca_pedra": "int", "presente_ano_seguinte": "boolean",
}


def preparar_para_spark(df: pd.DataFrame, tipos: dict[str, str]) -> list[dict]:
    """Converte para lista de dicts com tipos Python nativos (evita erros do Arrow com NaN/Int)."""
    registros = []
    for r in df[list(tipos)].to_dict("records"):
        out = {}
        for c, t in tipos.items():
            v = r[c]
            if v is None or (not isinstance(v, str) and pd.isna(v)):
                out[c] = None
            elif t == "int":
                out[c] = int(v)
            elif t == "double":
                out[c] = float(v)
            elif t == "boolean":
                out[c] = bool(v)
            elif t == "date":
                out[c] = pd.Timestamp(v).date()
            else:
                out[c] = str(v)
        registros.append(out)
    return registros


def ddl(tipos: dict[str, str]) -> str:
    return ", ".join(f"`{c}` {t}" for c, t in tipos.items())
