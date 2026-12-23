"""Roda o pipeline completo: extração, transformação, carga, análises SQL e gráficos.

Uso:
    python -m src.pipeline                 # baixa os dados de novo e refaz tudo
    python -m src.pipeline --sem-download  # usa os arquivos que já estão em data/raw
"""

import argparse
import logging

from src import analises, extract, graficos, load, transform
from src.config import configurar_log

logger = logging.getLogger(__name__)


def main() -> None:
    """Executa as etapas em ordem; cada etapa também pode ser rodada sozinha."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--sem-download",
        action="store_true",
        help="não baixa os dados; usa o que já está em data/raw",
    )
    argumentos = parser.parse_args()

    configurar_log()
    if argumentos.sem_download:
        logger.info("Etapa extract pulada (--sem-download)")
    else:
        extract.main()
    transform.main()
    load.main()
    analises.main()
    graficos.main()
    logger.info("Pipeline concluído")


if __name__ == "__main__":
    main()
