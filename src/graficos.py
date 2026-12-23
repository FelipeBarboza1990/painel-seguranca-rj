"""Gráficos do painel: lê os resultados das análises em reports/ e salva PNGs em docs/."""

import logging
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # gera arquivos sem abrir janela

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import FuncFormatter

from src.config import DIR_DOCS, DIR_REPORTS, configurar_log
from src.transform import NOMES_MESES

logger = logging.getLogger(__name__)

FONTE = "Fonte: ISP-RJ (ispdados.rj.gov.br), base mensal por município; população: IBGE 2025."
COR_PRINCIPAL = "#1f4e79"
COR_DESTAQUE = "#c0392b"
COR_QUEDA = "#2e7d32"
COR_NEUTRA = "#9e9e9e"


def formatar_numero(valor: float, casas: int = 0) -> str:
    """Formata no padrão brasileiro: 62.132 ou 923,1."""
    texto = f"{valor:,.{casas}f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def mes_ano(data: pd.Timestamp) -> str:
    """Formata a data como 'nov/2026'."""
    return f"{NOMES_MESES[data.month - 1]}/{data.year}"


def ler_report(nome: str) -> pd.DataFrame:
    """Lê um CSV de reports/, avisando qual script rodar se ele não existir."""
    caminho = DIR_REPORTS / f"{nome}.csv"
    if not caminho.exists():
        raise FileNotFoundError(f"{caminho} não existe. Rode antes: python -m src.analises")
    return pd.read_csv(caminho)


def salvar(figura: plt.Figure, nome: str) -> Path:
    """Adiciona a fonte no rodapé, salva o PNG em docs/ e fecha a figura."""
    figura.text(0.01, 0.01, FONTE, fontsize=8, color="#555555")
    DIR_DOCS.mkdir(parents=True, exist_ok=True)
    caminho = DIR_DOCS / f"{nome}.png"
    figura.savefig(caminho, dpi=150, bbox_inches="tight")
    plt.close(figura)
    logger.info("Gráfico salvo: %s", caminho.name)
    return caminho


def grafico_tendencia_letalidade(mensal: pd.DataFrame) -> Path:
    """Linha mensal da letalidade violenta no estado com a média móvel de 12 meses."""
    datas = pd.to_datetime(mensal["data"])
    figura, eixo = plt.subplots(figsize=(11, 5.5))
    eixo.plot(datas, mensal["letalidade_violenta"], color=COR_NEUTRA, linewidth=1, label="Mensal")
    eixo.plot(datas, mensal["media_movel_12m"], color=COR_DESTAQUE, linewidth=2.5,
              label="Média móvel de 12 meses")
    eixo.set_title(
        f"Letalidade violenta no estado do RJ, {mes_ano(datas.min())} a {mes_ano(datas.max())}",
        fontsize=14, loc="left",
    )
    eixo.set_ylabel("Vítimas por mês")
    eixo.set_xlabel("Ano")
    eixo.xaxis.set_major_locator(mdates.YearLocator())
    eixo.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    eixo.yaxis.set_major_formatter(FuncFormatter(lambda valor, _: formatar_numero(valor)))
    eixo.set_ylim(bottom=0)
    eixo.grid(axis="y", alpha=0.3)
    eixo.legend(frameon=False)
    eixo.spines[["top", "right"]].set_visible(False)
    return salvar(figura, "01_tendencia_letalidade_estado")


def grafico_top_municipios(top: pd.DataFrame) -> Path:
    """Barras horizontais com os 10 municípios com mais roubos e a fatia de cada um no estado."""
    top = top.sort_values("total_roubos")
    cores = [COR_DESTAQUE if regiao == "Baixada Fluminense" else COR_PRINCIPAL
             for regiao in top["regiao_isp"]]
    figura, eixo = plt.subplots(figsize=(11, 6))
    barras = eixo.barh(top["nome"], top["total_roubos"], color=cores)
    rotulos = [f"{formatar_numero(total)} ({formatar_numero(pct, 1)}%)"
               for total, pct in zip(top["total_roubos"], top["pct_do_estado"])]
    eixo.bar_label(barras, labels=rotulos, padding=4, fontsize=9)
    eixo.set_title("Os 10 municípios com mais roubos no RJ em 2025 (vermelho = Baixada Fluminense)",
                   fontsize=13, loc="left")
    eixo.set_xlabel("Total de roubos registrados em 2025")
    eixo.xaxis.set_major_formatter(FuncFormatter(lambda valor, _: formatar_numero(valor)))
    eixo.set_xlim(right=top["total_roubos"].max() * 1.2)
    eixo.spines[["top", "right"]].set_visible(False)
    return salvar(figura, "02_top10_municipios_roubos_2025")


def grafico_baixada_vs_resto(recortes: pd.DataFrame) -> Path:
    """Duas barras por recorte: taxa de letalidade e taxa de roubos por 100 mil habitantes."""
    ordem = ["Nova Iguaçu", "Baixada Fluminense", "Estado do RJ", "Resto do estado"]
    recortes = recortes.set_index("recorte").loc[ordem]
    cores = [COR_DESTAQUE, COR_DESTAQUE, COR_PRINCIPAL, COR_NEUTRA]
    figura, eixos = plt.subplots(1, 2, figsize=(12, 5))
    colunas = [
        ("taxa_letalidade_100mil", "Letalidade violenta por 100 mil hab."),
        ("taxa_roubos_100mil", "Roubos por 100 mil hab."),
    ]
    for eixo, (coluna, titulo) in zip(eixos, colunas):
        barras = eixo.bar(recortes.index, recortes[coluna], color=cores)
        eixo.bar_label(barras, labels=[formatar_numero(valor, 1) for valor in recortes[coluna]],
                       padding=3, fontsize=10)
        eixo.set_title(titulo, fontsize=12)
        eixo.set_ylabel("Taxa por 100 mil habitantes")
        eixo.set_ylim(top=recortes[coluna].max() * 1.15)
        eixo.yaxis.set_major_formatter(FuncFormatter(lambda valor, _: formatar_numero(valor)))
        eixo.tick_params(axis="x", labelsize=9)
        eixo.spines[["top", "right"]].set_visible(False)
    figura.suptitle("Baixada Fluminense e Nova Iguaçu x resto do estado, 2025",
                    fontsize=14, x=0.01, ha="left")
    figura.tight_layout(rect=(0, 0.04, 1, 1))
    return salvar(figura, "03_baixada_vs_resto_2025")


def grafico_variacao_ano(variacao: pd.DataFrame) -> Path:
    """Variação % do acumulado do ano contra o mesmo período do ano anterior, por indicador."""
    variacao = variacao.sort_values("variacao_pct")
    ano = int(variacao["ano_atual"].iloc[0])
    ate_mes = NOMES_MESES[int(variacao["ate_mes"].iloc[0]) - 1]
    cores = [COR_DESTAQUE if valor > 0 else COR_QUEDA for valor in variacao["variacao_pct"]]
    figura, eixo = plt.subplots(figsize=(11, 6))
    barras = eixo.barh(variacao["indicador"], variacao["variacao_pct"], color=cores)
    eixo.bar_label(barras, labels=[f"{formatar_numero(valor, 1)}%" for valor in variacao["variacao_pct"]],
                   padding=4, fontsize=9)
    eixo.axvline(0, color="#333333", linewidth=0.8)
    eixo.set_title(f"Variação do acumulado jan-{ate_mes}/{ano} contra jan-{ate_mes}/{ano - 1}, estado do RJ",
                   fontsize=13, loc="left")
    eixo.set_xlabel("Variação (%)  —  vermelho = aumento, verde = queda")
    eixo.xaxis.set_major_formatter(FuncFormatter(lambda valor, _: f"{formatar_numero(valor)}%"))
    limite = variacao["variacao_pct"].abs().max() * 1.25
    eixo.set_xlim(-limite, limite)
    eixo.spines[["top", "right"]].set_visible(False)
    return salvar(figura, "04_variacao_acumulado_ano")


def main() -> None:
    """Gera os quatro gráficos a partir dos CSVs das análises."""
    configurar_log()
    grafico_tendencia_letalidade(ler_report("q04_letalidade_mensal_estado"))
    grafico_top_municipios(ler_report("q02_top10_municipios_roubos_2025"))
    grafico_baixada_vs_resto(ler_report("q06_baixada_vs_resto_2025"))
    grafico_variacao_ano(ler_report("q05_variacao_acumulado_ano"))


if __name__ == "__main__":
    main()
