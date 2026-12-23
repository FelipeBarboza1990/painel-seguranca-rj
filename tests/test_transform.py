"""Testes da transformação: leitura do CSV, datas, nomes de município e formato longo."""

import numpy as np
import pandas as pd
import pytest

from src.transform import (
    chave_nome,
    converter_mes_ano,
    ler_base_isp,
    limpar_base,
    limpar_nome,
    marcar_baixada,
    montar_dim_indicador,
    montar_dim_municipio,
    montar_fato,
    para_formato_longo,
)


def base_pequena() -> pd.DataFrame:
    """Recorte no formato da base do ISP: 2 municípios x 2 meses, com um indicador vazio."""
    return pd.DataFrame(
        {
            "fmun_cod": [3303500, 3303500, 3304557, 3304557],
            "fmun": ["Nova Iguaçu", "Nova Iguaçu", " Rio de  Janeiro", "Rio de Janeiro "],
            "mes_ano": ["2024m09", "2024m10", "2024m09", "2024m10"],
            "regiao": ["Baixada Fluminense", "Baixada Fluminense", "Capital", "Capital"],
            "total_roubos": [600, 580, 5500, 5300],
            "feminicidio": [np.nan, 1.0, np.nan, 2.0],
        }
    )


def test_ler_base_isp_le_latin1_com_ponto_e_virgula(tmp_path):
    caminho = tmp_path / "base.csv"
    conteudo = '"fmun_cod";"fmun";"mes_ano"\n3303500;"Nova Iguaçu";"2024m10"\n'
    caminho.write_bytes(conteudo.encode("latin-1"))

    base = ler_base_isp(caminho)

    assert base.columns.tolist() == ["fmun_cod", "fmun", "mes_ano"]
    assert base.loc[0, "fmun"] == "Nova Iguaçu"
    assert base.loc[0, "fmun_cod"] == 3303500


def test_converter_mes_ano_gera_primeiro_dia_do_mes():
    datas = converter_mes_ano(pd.Series(["2014m01", "2026m11"]))

    assert datas.tolist() == [pd.Timestamp("2014-01-01"), pd.Timestamp("2026-11-01")]


def test_converter_mes_ano_rejeita_formato_inesperado():
    with pytest.raises(ValueError):
        converter_mes_ano(pd.Series(["2014-01"]))


def test_limpar_nome_remove_espacos_extras():
    assert limpar_nome("  São João  de Meriti ") == "São João de Meriti"


def test_chave_nome_ignora_acento_maiuscula_e_espaco():
    assert chave_nome(" NOVA  IGUACU") == chave_nome("Nova Iguaçu") == "nova iguacu"


def test_marcar_baixada_reconhece_nome_sem_acento():
    nomes = pd.Series(["Nova Iguacu", "SAO JOAO DE MERITI", "Niterói"])

    assert marcar_baixada(nomes).tolist() == [True, True, False]


def test_limpar_base_padroniza_nome_e_cria_data():
    limpa = limpar_base(base_pequena())

    assert limpa["fmun"].nunique() == 2
    assert pd.api.types.is_datetime64_any_dtype(limpa["data"])
    assert limpa.loc[1, "data"] == pd.Timestamp("2024-10-01")


def test_limpar_base_falha_com_municipio_mes_duplicado():
    base = pd.concat([base_pequena(), base_pequena().head(1)], ignore_index=True)

    with pytest.raises(ValueError, match="duplicadas"):
        limpar_base(base)


def test_formato_longo_descarta_vazio_em_vez_de_virar_zero():
    longo = para_formato_longo(limpar_base(base_pequena()), ["total_roubos", "feminicidio"])

    feminicidio = longo[longo["indicador"] == "feminicidio"]
    assert len(longo) == 4 + 2  # 4 meses de roubos + só os 2 meses com feminicídio medido
    assert feminicidio["data"].min() == pd.Timestamp("2024-10-01")
    assert longo["quantidade"].dtype == "int64"


def test_montar_fato_usa_chave_aaaamm_e_id_do_indicador():
    indicadores = {"total_roubos": ("Total de roubos", "Roubos", "caso")}
    dim_indicador = montar_dim_indicador(indicadores)

    fato = montar_fato(limpar_base(base_pequena()), dim_indicador)

    assert sorted(fato["id_tempo"].unique()) == [202409, 202410]
    assert set(fato["id_indicador"]) == {1}
    linha = fato[(fato["id_municipio"] == 3303500) & (fato["id_tempo"] == 202410)]
    assert linha["quantidade"].item() == 580


def test_montar_dim_municipio_exige_populacao_de_todos():
    populacao = pd.DataFrame({"id_municipio": [3303500], "populacao": [843220]})

    with pytest.raises(ValueError, match="Rio de Janeiro"):
        montar_dim_municipio(limpar_base(base_pequena()), populacao)


def test_montar_dim_municipio_marca_baixada_e_junta_populacao():
    populacao = pd.DataFrame({"id_municipio": [3303500, 3304557], "populacao": [843220, 6730729]})

    dim = montar_dim_municipio(limpar_base(base_pequena()), populacao)

    assert len(dim) == 2
    nova_iguacu = dim[dim["nome"] == "Nova Iguaçu"].iloc[0]
    assert bool(nova_iguacu["baixada_fluminense"]) is True
    assert nova_iguacu["populacao"] == 843220
