"""Executa as consultas de sql/analises.sql e salva cada resultado em reports/<nome>.csv."""

import logging
import sqlite3
from pathlib import Path

import pandas as pd

from src.config import CAMINHO_BANCO, DIR_REPORTS, DIR_SQL, configurar_log
from src.load import conectar

logger = logging.getLogger(__name__)

MARCADOR = "-- @"


def ler_consultas(caminho: Path = DIR_SQL / "analises.sql") -> dict[str, str]:
    """Separa o arquivo SQL em consultas nomeadas, usando as linhas '-- @nome'."""
    consultas: dict[str, list[str]] = {}
    nome_atual = None
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        if linha.startswith(MARCADOR):
            nome_atual = linha.removeprefix(MARCADOR).strip()
            consultas[nome_atual] = []
        elif nome_atual is not None:
            consultas[nome_atual].append(linha)
    return {nome: "\n".join(linhas).strip() for nome, linhas in consultas.items()}


def executar_consultas(conexao: sqlite3.Connection, consultas: dict[str, str], destino: Path) -> None:
    """Roda cada consulta e grava o resultado como CSV em `destino`."""
    destino.mkdir(parents=True, exist_ok=True)
    for nome, sql in consultas.items():
        resultado = pd.read_sql_query(sql, conexao)
        resultado.to_csv(destino / f"{nome}.csv", index=False, encoding="utf-8")
        logger.info("%s: %d linhas", nome, len(resultado))


def main() -> None:
    """Executa as 10 análises sobre data/seguranca_rj.db."""
    configurar_log()
    if not CAMINHO_BANCO.exists():
        raise FileNotFoundError(f"{CAMINHO_BANCO} não existe. Rode antes: python -m src.load")
    conexao = conectar(CAMINHO_BANCO)
    try:
        executar_consultas(conexao, ler_consultas(), DIR_REPORTS)
    finally:
        conexao.close()


if __name__ == "__main__":
    main()
