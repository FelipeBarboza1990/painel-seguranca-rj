"""Configurações do projeto: caminhos, fontes de dados e indicadores analisados."""

import logging
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DIR_RAW = RAIZ / "data" / "raw"
DIR_PROCESSED = RAIZ / "data" / "processed"
DIR_SQL = RAIZ / "sql"
DIR_REPORTS = RAIZ / "reports"
DIR_DOCS = RAIZ / "docs"
CAMINHO_BANCO = RAIZ / "data" / "seguranca_rj.db"

# Fonte 1: ISP-RJ, estatísticas mensais por município (desde 2014).
# Página: https://www.ispdados.rj.gov.br/estatistica.html
URL_ISP_MUNICIPIOS = "https://www.ispdados.rj.gov.br/Arquivos/BaseMunicipioMensal.csv"
ARQ_ISP_MUNICIPIOS = DIR_RAW / "BaseMunicipioMensal.csv"

# Fonte 2: IBGE/SIDRA, tabela 6579 (população residente estimada), municípios do RJ.
ANO_POPULACAO = 2025
URL_IBGE_POPULACAO = (
    "https://apisidra.ibge.gov.br/values/t/6579/n6/in%20n3%2033/v/9324/p/"
    f"{ANO_POPULACAO}"
)
ARQ_POPULACAO = DIR_RAW / f"populacao_ibge_{ANO_POPULACAO}.json"

# Indicadores escolhidos: coluna na base do ISP -> (nome, grupo, unidade).
# Nomes e unidades seguem o dicionário de variáveis do ISP.
INDICADORES = {
    "letalidade_violenta": ("Letalidade violenta", "Crimes contra a vida", "vítima"),
    "hom_doloso": ("Homicídio doloso", "Crimes contra a vida", "vítima"),
    "latrocinio": ("Latrocínio", "Crimes contra a vida", "vítima"),
    "hom_por_interv_policial": (
        "Morte por intervenção de agente do Estado",
        "Crimes contra a vida",
        "vítima",
    ),
    "estupro": ("Estupro", "Violência sexual", "vítima"),
    "roubo_rua": ("Roubo de rua", "Roubos", "caso"),
    "roubo_celular": ("Roubo de celular", "Roubos", "caso"),
    "roubo_veiculo": ("Roubo de veículo", "Roubos", "caso"),
    "roubo_carga": ("Roubo de carga", "Roubos", "caso"),
    "total_roubos": ("Total de roubos", "Roubos", "caso"),
    "total_furtos": ("Total de furtos", "Furtos", "caso"),
    "estelionato": ("Estelionato", "Outros crimes patrimoniais", "caso"),
}

# Municípios da Baixada Fluminense segundo a divisão regional do próprio ISP-RJ:
# coluna "regiao" da base (valor "Baixada Fluminense"), descrita no dicionário de
# variáveis https://www.ispdados.rj.gov.br/Arquivos/BaseMunic%C3%ADpioMensalDicionarioDeVariaveis.xlsx
# Outras definições (ex.: a da Região Metropolitana) incluem ou excluem municípios
# de borda; o transform confere esta lista contra a base a cada execução.
BAIXADA_FLUMINENSE = [
    "Belford Roxo",
    "Duque de Caxias",
    "Guapimirim",
    "Itaguaí",
    "Japeri",
    "Magé",
    "Mesquita",
    "Nilópolis",
    "Nova Iguaçu",
    "Paracambi",
    "Queimados",
    "São João de Meriti",
    "Seropédica",
]


def configurar_log() -> None:
    """Configura o logging do pipeline (data, nível e mensagem)."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
