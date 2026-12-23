"""Testes da carga e das consultas de sql/analises.sql em um SQLite em memória."""

import pandas as pd
import pytest

from src.analises import ler_consultas
from src.load import carregar_tabelas, conectar

# Município A (Baixada) e B (fora da Baixada), 14 meses: jan/2024 a fev/2025.
MESES = pd.date_range("2024-01-01", "2025-02-01", freq="MS")
LETALIDADE_A = [60, 66, 50, 50, 50, 50, 50, 50, 50, 50, 50, 50, 48, 50]
LETALIDADE_B = [40, 44, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 32, 30]
ROUBOS_A = [100] * 12 + [450, 450]  # 1.200 em 2024 e 900 em 2025
ROUBOS_B = [40] * 12 + [30, 30]  # 480 em 2024: fica fora do filtro de 1.000 roubos


def tabelas_fixture() -> dict[str, pd.DataFrame]:
    """Monta as quatro tabelas do modelo estrela com números pequenos e conhecidos."""
    dim_municipio = pd.DataFrame(
        {
            "id_municipio": [1, 2],
            "nome": ["Cidade A", "Cidade B"],
            "regiao_isp": ["Baixada Fluminense", "Interior"],
            "baixada_fluminense": [True, False],
            "populacao": [100000, 50000],
        }
    )
    dim_tempo = pd.DataFrame(
        {
            "id_tempo": MESES.year * 100 + MESES.month,
            "data": MESES.strftime("%Y-%m-%d"),
            "ano": MESES.year,
            "mes": MESES.month,
            "trimestre": MESES.quarter,
            "nome_mes": "x",
        }
    )
    dim_indicador = pd.DataFrame(
        {
            "id_indicador": [1, 2],
            "codigo": ["letalidade_violenta", "total_roubos"],
            "nome": ["Letalidade violenta", "Total de roubos"],
            "grupo": ["Crimes contra a vida", "Roubos"],
            "unidade": ["vítima", "caso"],
        }
    )
    linhas = []
    series = {(1, 1): LETALIDADE_A, (2, 1): LETALIDADE_B, (1, 2): ROUBOS_A, (2, 2): ROUBOS_B}
    for (id_municipio, id_indicador), valores in series.items():
        for id_tempo, quantidade in zip(dim_tempo["id_tempo"], valores):
            linhas.append((id_municipio, id_tempo, id_indicador, quantidade))
    fato = pd.DataFrame(linhas, columns=["id_municipio", "id_tempo", "id_indicador", "quantidade"])
    return {
        "dim_municipio": dim_municipio,
        "dim_tempo": dim_tempo,
        "dim_indicador": dim_indicador,
        "fato_ocorrencias": fato,
    }


@pytest.fixture
def conexao():
    """Banco em memória já carregado com a fixture."""
    banco = conectar(":memory:")
    carregar_tabelas(banco, tabelas_fixture())
    yield banco
    banco.close()


@pytest.fixture(scope="module")
def consultas() -> dict[str, str]:
    return ler_consultas()


def test_arquivo_tem_as_10_consultas(consultas):
    assert len(consultas) == 10
    assert all(nome.startswith("q") for nome in consultas)


def test_letalidade_mensal_calcula_variacao_mes_e_ano(conexao, consultas):
    resultado = pd.read_sql_query(consultas["q04_letalidade_mensal_estado"], conexao)
    por_data = resultado.set_index("data")

    # Estado = A + B: jan/2024 = 100, fev/2024 = 110, jan/2025 = 80.
    assert por_data.loc["2024-01-01", "letalidade_violenta"] == 100
    assert pd.isna(por_data.loc["2024-01-01", "variacao_mes_pct"])
    assert por_data.loc["2024-02-01", "variacao_mes_pct"] == pytest.approx(10.0)
    assert por_data.loc["2025-01-01", "mesmo_mes_ano_anterior"] == 100
    assert por_data.loc["2025-01-01", "variacao_ano_pct"] == pytest.approx(-20.0)
    assert pd.isna(por_data.loc["2024-12-01", "variacao_ano_pct"])


def test_variacao_roubos_por_municipio_entre_anos(conexao, consultas):
    resultado = pd.read_sql_query(consultas["q08_variacao_roubos_municipios_2024_2025"], conexao)

    assert resultado["nome"].tolist() == ["Cidade A"]  # B tem menos de 1.000 roubos em 2024
    linha = resultado.iloc[0]
    assert (linha["roubos_2024"], linha["roubos_2025"], linha["diferenca"]) == (1200, 900, -300)
    assert linha["variacao_pct"] == pytest.approx(-25.0)


def test_baixada_vs_resto_nao_multiplica_populacao(conexao, consultas):
    sql_2025 = consultas["q06_baixada_vs_resto_2025"]
    resultado = pd.read_sql_query(sql_2025, conexao).set_index("recorte")

    assert resultado.loc["Baixada Fluminense", "populacao"] == 100000
    assert resultado.loc["Estado do RJ", "populacao"] == 150000
    # Baixada em 2025: 48 + 50 vítimas para 100 mil habitantes.
    assert resultado.loc["Baixada Fluminense", "taxa_letalidade_100mil"] == pytest.approx(98.0)


def test_carga_repetida_nao_duplica_linhas(conexao):
    carregar_tabelas(conexao, tabelas_fixture())

    total = conexao.execute("SELECT COUNT(*) FROM fato_ocorrencias").fetchone()[0]
    assert total == 4 * len(MESES)
