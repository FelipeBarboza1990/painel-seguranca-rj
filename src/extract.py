"""Extração: baixa a base mensal por município do ISP-RJ e a população do IBGE."""

import logging
import time
from pathlib import Path

import requests

from src.config import (
    ARQ_ISP_MUNICIPIOS,
    ARQ_POPULACAO,
    URL_IBGE_POPULACAO,
    URL_ISP_MUNICIPIOS,
    configurar_log,
)

logger = logging.getLogger(__name__)

# Identifica o cliente com um User-Agent de navegador, como faria quem baixa
# o arquivo pela página do ISP. A checagem de resposta vazia fica em baixar_arquivo.
CABECALHOS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    )
}


def baixar_arquivo(url: str, destino: Path, tentativas: int = 3) -> Path:
    """Baixa `url` para `destino`, tentando de novo se a resposta vier vazia ou falhar."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    for tentativa in range(1, tentativas + 1):
        try:
            resposta = requests.get(url, headers=CABECALHOS, timeout=60)
            resposta.raise_for_status()
            if not resposta.content:
                raise ValueError("resposta vazia (0 bytes)")
            destino.write_bytes(resposta.content)
            logger.info("Baixado %s (%d KB)", destino.name, len(resposta.content) // 1024)
            return destino
        except (requests.RequestException, ValueError) as erro:
            logger.warning("Tentativa %d/%d falhou para %s: %s", tentativa, tentativas, url, erro)
            if tentativa < tentativas:
                time.sleep(2 * tentativa)
    raise RuntimeError(f"Não foi possível baixar {url} após {tentativas} tentativas")


def main() -> None:
    """Baixa as duas fontes para data/raw."""
    configurar_log()
    baixar_arquivo(URL_ISP_MUNICIPIOS, ARQ_ISP_MUNICIPIOS)
    baixar_arquivo(URL_IBGE_POPULACAO, ARQ_POPULACAO)


if __name__ == "__main__":
    main()
