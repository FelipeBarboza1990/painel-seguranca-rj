"""Transformação: limpa a base do ISP e monta as tabelas do modelo estrela."""

import json
import logging
import unicodedata
from pathlib import Path

import pandas as pd

from src.config import (
    ARQ_ISP_MUNICIPIOS,
    ARQ_POPULACAO,
    BAIXADA_FLUMINENSE,
    DIR_PROCESSED,
    INDICADORES,
    configurar_log,
)

logger = logging.getLogger(__name__)

NOMES_MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def ler_base_isp(caminho: Path) -> pd.DataFrame:
    """Lê o CSV do ISP, que usa separador ';' e codificação latin-1."""
    return pd.read_csv(caminho, sep=";", encoding="latin-1")


def converter_mes_ano(valores: pd.Series) -> pd.Series:
    """Converte textos no formato do ISP ('2014m01') em datas no 1º dia do mês."""
    return pd.to_datetime(valores, format="%Ym%m")


def limpar_nome(nome: str) -> str:
    """Remove espaços no início, no fim e repetidos no meio do nome."""
    return " ".join(str(nome).split())


def chave_nome(nome: str) -> str:
    """Gera uma chave de comparação do nome: sem acentos, minúscula e sem espaços extras."""
    decomposto = unicodedata.normalize("NFKD", limpar_nome(nome))
    sem_acento = decomposto.encode("ascii", "ignore").decode("ascii")
    return sem_acento.lower()


def marcar_baixada(nomes: pd.Series, baixada: list[str] = BAIXADA_FLUMINENSE) -> pd.Series:
    """Retorna True para os municípios que estão na lista da Baixada Fluminense."""
    chaves_baixada = {chave_nome(nome) for nome in baixada}
    return nomes.map(chave_nome).isin(chaves_baixada)


def conferir_baixada(base: pd.DataFrame) -> None:
    """Avisa no log se a lista da Baixada do projeto diverge da coluna 'regiao' do ISP."""
    pelo_isp = set(base.loc[base["regiao"] == "Baixada Fluminense", "fmun"].map(chave_nome))
    pela_lista = {chave_nome(nome) for nome in BAIXADA_FLUMINENSE}
    if pelo_isp != pela_lista:
        logger.warning("Lista da Baixada diverge do ISP: %s", sorted(pelo_isp ^ pela_lista))
    else:
        logger.info("Lista da Baixada confere com o ISP (%d municípios)", len(pela_lista))


def limpar_base(base: pd.DataFrame) -> pd.DataFrame:
    """Padroniza nomes, cria a coluna de data e garante uma linha por município-mês."""
    limpa = base.copy()
    limpa["fmun"] = limpa["fmun"].map(limpar_nome)
    limpa["data"] = converter_mes_ano(limpa["mes_ano"])
    duplicadas = limpa.duplicated(["fmun_cod", "data"])
    if duplicadas.any():
        raise ValueError(f"{duplicadas.sum()} linhas de município-mês duplicadas na base do ISP")
    return limpa


def para_formato_longo(base: pd.DataFrame, indicadores: list[str]) -> pd.DataFrame:
    """Transforma as colunas de indicadores em linhas (município, data, indicador, quantidade).

    Vazios são descartados em vez de virar zero: no ISP, vazio quer dizer que o
    indicador ainda não era medido naquele mês (ex.: feminicídio antes de 10/2024).
    """
    longo = base.melt(
        id_vars=["fmun_cod", "data"],
        value_vars=indicadores,
        var_name="indicador",
        value_name="quantidade",
    )
    longo = longo.dropna(subset=["quantidade"])
    longo["quantidade"] = longo["quantidade"].astype("int64")
    return longo.reset_index(drop=True)


def ler_populacao_ibge(caminho: Path) -> pd.DataFrame:
    """Lê o JSON do SIDRA/IBGE. O primeiro item do JSON é o cabeçalho e é descartado."""
    registros = json.loads(caminho.read_text(encoding="utf-8"))[1:]
    return pd.DataFrame(
        {
            "id_municipio": [int(registro["D1C"]) for registro in registros],
            "populacao": [int(registro["V"]) for registro in registros],
        }
    )


def montar_dim_municipio(base: pd.DataFrame, populacao: pd.DataFrame) -> pd.DataFrame:
    """Uma linha por município: código IBGE, nome, região do ISP, flag Baixada e população."""
    municipios = (
        base[["fmun_cod", "fmun", "regiao"]]
        .drop_duplicates()
        .rename(columns={"fmun_cod": "id_municipio", "fmun": "nome", "regiao": "regiao_isp"})
    )
    municipios["baixada_fluminense"] = marcar_baixada(municipios["nome"])
    municipios = municipios.merge(populacao, on="id_municipio", how="left", validate="one_to_one")
    sem_populacao = municipios.loc[municipios["populacao"].isna(), "nome"].tolist()
    if sem_populacao:
        raise ValueError(f"Municípios sem população no IBGE: {sem_populacao}")
    municipios["populacao"] = municipios["populacao"].astype("int64")
    return municipios.sort_values("nome").reset_index(drop=True)


def montar_dim_tempo(datas: pd.Series) -> pd.DataFrame:
    """Uma linha por mês presente na base, com chave AAAAMM, ano, mês, trimestre e nome."""
    meses = pd.DatetimeIndex(datas.unique()).sort_values()
    return pd.DataFrame(
        {
            "id_tempo": meses.year * 100 + meses.month,
            "data": meses.strftime("%Y-%m-%d"),
            "ano": meses.year,
            "mes": meses.month,
            "trimestre": meses.quarter,
            "nome_mes": [NOMES_MESES[mes - 1] for mes in meses.month],
        }
    )


def montar_dim_indicador(indicadores: dict[str, tuple[str, str, str]]) -> pd.DataFrame:
    """Uma linha por indicador escolhido, com nome, grupo e unidade de contagem."""
    linhas = [
        {"id_indicador": posicao, "codigo": codigo, "nome": nome, "grupo": grupo, "unidade": unidade}
        for posicao, (codigo, (nome, grupo, unidade)) in enumerate(indicadores.items(), start=1)
    ]
    return pd.DataFrame(linhas)


def montar_fato(base: pd.DataFrame, dim_indicador: pd.DataFrame) -> pd.DataFrame:
    """Tabela fato: quantidade de ocorrências por município, mês e indicador."""
    longo = para_formato_longo(base, dim_indicador["codigo"].tolist())
    id_por_codigo = dict(zip(dim_indicador["codigo"], dim_indicador["id_indicador"]))
    return pd.DataFrame(
        {
            "id_municipio": longo["fmun_cod"],
            "id_tempo": longo["data"].dt.year * 100 + longo["data"].dt.month,
            "id_indicador": longo["indicador"].map(id_por_codigo),
            "quantidade": longo["quantidade"],
        }
    )


def main() -> None:
    """Lê os arquivos brutos e grava as quatro tabelas em data/processed/."""
    configurar_log()
    base = limpar_base(ler_base_isp(ARQ_ISP_MUNICIPIOS))
    logger.info(
        "Base ISP: %d linhas, %d municípios, %s a %s",
        len(base),
        base["fmun_cod"].nunique(),
        base["data"].min().strftime("%m/%Y"),
        base["data"].max().strftime("%m/%Y"),
    )
    conferir_baixada(base)

    dim_indicador = montar_dim_indicador(INDICADORES)
    tabelas = {
        "dim_municipio": montar_dim_municipio(base, ler_populacao_ibge(ARQ_POPULACAO)),
        "dim_tempo": montar_dim_tempo(base["data"]),
        "dim_indicador": dim_indicador,
        "fato_ocorrencias": montar_fato(base, dim_indicador),
    }

    DIR_PROCESSED.mkdir(parents=True, exist_ok=True)
    for nome, tabela in tabelas.items():
        tabela.to_csv(DIR_PROCESSED / f"{nome}.csv", index=False, encoding="utf-8")
        logger.info("Gravado %s.csv (%d linhas)", nome, len(tabela))


if __name__ == "__main__":
    main()
