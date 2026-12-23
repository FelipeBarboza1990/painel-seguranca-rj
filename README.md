# Painel de Segurança Pública do RJ

Pipeline de dados que baixa as estatísticas criminais mensais do ISP-RJ (Instituto de Segurança Pública), limpa e organiza os dados em um modelo estrela em SQL e responde 10 perguntas de negócio, com um recorte para Nova Iguaçu e a Baixada Fluminense.

**Problema.** O ISP publica a série mensal por município desde 2014 em um único CSV largo (62 colunas, latin-1, separado por `;`), sem taxas por habitante. Do jeito que vem, não dá para comparar municípios de tamanhos diferentes nem acompanhar a variação mês a mês e ano contra ano. Este projeto transforma esse arquivo em um banco consultável e em respostas com números.

![Letalidade violenta no estado do RJ, mensal e média móvel de 12 meses](docs/01_tendencia_letalidade_estado.png)

## Stack

- Python 3.12: pandas (limpeza e formato longo), requests (download), matplotlib (gráficos)
- SQLite como banco local; o `sql/schema.sql` e o `sql/analises.sql` usam SQL padrão e rodam também no PostgreSQL
- SQL: JOIN, GROUP BY, CTE, window functions (`LAG`, `RANK`, `ROW_NUMBER`, soma acumulada, média móvel)
- pytest para os testes; Jupyter para a exploração inicial

## Fonte dos dados

| Dado | Origem | Link exato |
|---|---|---|
| Ocorrências mensais por município, jan/2014 a nov/2026 | ISP-RJ, dados abertos ([página](https://www.ispdados.rj.gov.br/estatistica.html)) | https://www.ispdados.rj.gov.br/Arquivos/BaseMunicipioMensal.csv |
| Dicionário de variáveis | ISP-RJ | https://www.ispdados.rj.gov.br/Arquivos/BaseMunic%C3%ADpioMensalDicionarioDeVariaveis.xlsx |
| População estimada 2025 dos 92 municípios | IBGE/SIDRA, tabela 6579 | https://apisidra.ibge.gov.br/values/t/6579/n6/in%20n3%2033/v/9324/p/2025 |

Data da coleta: 23/12/2026. O servidor do ISP devolve resposta vazia (HTTP 200, 0 bytes) para alguns clientes; o `src/extract.py` envia um User-Agent de navegador e tenta de novo se o arquivo vier vazio. Os meses de out e nov/2026 ainda estão na fase 2 do ISP (sem retificação) e podem mudar em publicações futuras.

**Baixada Fluminense:** 13 municípios, pela divisão regional do próprio ISP (coluna `regiao` da base, descrita no dicionário de variáveis): Belford Roxo, Duque de Caxias, Guapimirim, Itaguaí, Japeri, Magé, Mesquita, Nilópolis, Nova Iguaçu, Paracambi, Queimados, São João de Meriti e Seropédica. A lista fica em `src/config.py` e o transform confere se ela bate com a base a cada execução.

## Arquitetura

```mermaid
flowchart LR
    A[ISP-RJ<br>BaseMunicipioMensal.csv] --> E[extract.py]
    B[IBGE/SIDRA<br>população 2025] --> E
    E --> R[(data/raw)]
    R --> T[transform.py<br>tipos, datas, nomes,<br>formato longo]
    T --> P[(data/processed<br>CSVs das tabelas)]
    P --> L[load.py<br>schema.sql]
    L --> D[(SQLite<br>seguranca_rj.db)]
    D --> Q[analises.py<br>analises.sql]
    Q --> C[reports/q01..q10.csv]
    C --> G[graficos.py]
    G --> I[docs/*.png]
```

Modelo estrela (`sql/schema.sql`):

- `fato_ocorrencias`: uma linha por município, mês e indicador (`id_municipio`, `id_tempo`, `id_indicador`, `quantidade`), 171.120 linhas
- `dim_municipio`: 92 municípios, com código IBGE, região do ISP, marcação da Baixada e população 2025
- `dim_tempo`: 155 meses, com chave `AAAAMM`, data, ano, mês e trimestre
- `dim_indicador`: os 12 indicadores analisados (letalidade violenta, homicídio doloso, latrocínio, morte por intervenção de agente do Estado, estupro, roubo de rua, roubo de celular, roubo de veículo, roubo de carga, total de roubos, total de furtos, estelionato)

## Estrutura

```
painel-seguranca-rj/
├── data/
│   └── raw/                  # arquivos baixados (ISP e IBGE)
├── docs/                     # gráficos PNG gerados por src/graficos.py
├── notebooks/
│   └── 01_exploracao.ipynb   # exploração que motivou a limpeza
├── reports/                  # resultado de cada consulta (q01..q10)
├── sql/
│   ├── schema.sql            # modelo estrela
│   └── analises.sql          # 10 perguntas de negócio
├── src/
│   ├── config.py             # caminhos, URLs, indicadores, lista da Baixada
│   ├── extract.py            # download
│   ├── transform.py          # limpeza e tabelas do modelo estrela
│   ├── load.py               # carga no SQLite
│   ├── analises.py           # executa analises.sql e salva reports/
│   ├── graficos.py           # gera os PNG de docs/
│   └── pipeline.py           # roda tudo em ordem
└── tests/                    # pytest, sem rede
```

`data/processed/` e `data/seguranca_rj.db` são gerados pelo pipeline e ficam fora do Git.

## Como rodar

Pré-requisito: Python 3.12.

```bash
git clone https://github.com/FelipeBarboza1990/painel-seguranca-rj.git
cd painel-seguranca-rj
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

# pipeline completo: baixa, transforma, carrega, analisa e gera os gráficos
python -m src.pipeline

# ou etapa por etapa
python -m src.extract
python -m src.transform
python -m src.load
python -m src.analises
python -m src.graficos

# testes
pytest
```

Para refazer tudo sem baixar de novo: `python -m src.pipeline --sem-download`. Quem usa [uv](https://docs.astral.sh/uv/) pode trocar `python` por `uv run python` (o `pyproject.toml` tem as mesmas versões do `requirements.txt`).

Para usar PostgreSQL em vez de SQLite, basta rodar `sql/schema.sql` no banco e carregar os CSVs de `data/processed/`; as consultas de `sql/analises.sql` não precisam de mudança.

## Perguntas de negócio

Cada consulta está em `sql/analises.sql` e o resultado completo em `reports/`. Taxas são por 100 mil habitantes com a população de 2025, por isso só são calculadas para 2025.

**1. Como evoluíram letalidade violenta, roubos e roubo de carga no estado (anos completos)?**
`q01_evolucao_anual_estado.csv` (CTE com anos de 12 meses + `SUM(CASE ...)`).
A letalidade violenta caiu de 6.749 vítimas em 2017 (pico) para 3.892 em 2025 (-42,3%). Os roubos caíram de 231.606 em 2018 para 98.459 em 2025 (-57,5%). O roubo de carga foi de 10.599 (2017) para 3.113 (2025). Em 2025 a letalidade subiu um pouco em relação a 2024 (3.809).

**2. Quais os 10 municípios com mais roubos em 2025 e quanto cada um pesa no estado?**
`q02_top10_municipios_roubos_2025.csv` (`RANK()` e `SUM() OVER ()` para o percentual).
Rio de Janeiro (62.132, 63,1%), Duque de Caxias (9.194, 9,3%), Nova Iguaçu (6.186, 6,3%), São Gonçalo (4.312), São João de Meriti (4.098). Seis dos dez são da Baixada. Duque de Caxias tem taxa maior que a capital: 1.061,4 contra 923,1 roubos por 100 mil.

**3. Entre os municípios com 100 mil habitantes ou mais, quais têm a maior taxa de letalidade violenta em 2025?**
`q03_ranking_letalidade_taxa_2025.csv` (`RANK()` sobre a taxa).
Itaperuna (47,5), Barra Mansa (37,4) e Japeri (35,2). Seis municípios da Baixada estão no top 10; Nova Iguaçu fica em 9º (29,6). A capital, com 22,8, está em 13º, e Niterói (11,6) entre as menores.

**4. Mês a mês, como variou a letalidade violenta no estado?**
`q04_letalidade_mensal_estado.csv` (`LAG(1)`, `LAG(12)`, média móvel com `ROWS BETWEEN 11 PRECEDING`).
O maior valor desde março de 2023 (477) foi outubro de 2025: 431 vítimas, +28,7% contra setembro e +39,0% contra outubro de 2024. A coluna de mortes por intervenção de agente do Estado explica o pico: 176 em outubro, contra 50 em setembro e 50 em novembro. É o mês da operação policial nos complexos do Alemão e da Penha, em 28/10/2025 ([Governo do Estado do RJ](https://www.rj.gov.br/noticias/governo-do-estado-realiza-maior-operacao-policial-da-historia-e-apreende-quase-100-fuzis-em-um-unico-dia-nos-complexos-do-alemao-e-da-penha4219); [Agência Brasil](https://agenciabrasil.ebc.com.br/geral/noticia/2025-10/operacao-no-rio-contra-faccoes-criminosas-registra-64-mortes)). No último mês disponível, nov/2026, foram 317 vítimas (+14,9% contra nov/2025), com média móvel de 12 meses de 298,2.

**5. No acumulado de jan a nov de 2026, cada indicador subiu ou caiu contra o mesmo período de 2025?**
`q05_variacao_acumulado_ano.csv` (CTE + `LAG() OVER (PARTITION BY indicador)`).
Quase tudo caiu: mortes por intervenção de agente do Estado -21,8% (746 para 583), roubo de celular -19,9%, roubo de rua -18,6%, total de roubos -11,5%, letalidade violenta -8,8% (3.551 para 3.237). Subiram estelionato (+14,8%, de 136.712 para 156.947) e estupro (+5,4%, de 5.395 para 5.684).

**6. A Baixada Fluminense e Nova Iguaçu têm mais violência por habitante que o resto do estado (2025)?**
`q06_baixada_vs_resto_2025.csv` (`UNION ALL` para os recortes; população somada a partir da dimensão para não multiplicar pelas linhas da fato).
Sim. A Baixada tem 22,2% da população e 27,1% da letalidade violenta do estado (1.055 de 3.892). Taxa de letalidade: Nova Iguaçu 29,6, Baixada 27,5, estado 22,6, resto do estado 21,2. Roubos: Nova Iguaçu 733,6, Baixada 693,5, resto 536,8 por 100 mil.

**7. Dentro da Baixada, em que posição Nova Iguaçu fica (2025)?**
`q07_ranking_baixada_2025.csv` (dois `RANK()` na mesma consulta).
Nova Iguaçu é a 6ª de 13 em letalidade por habitante (29,6) e a 3ª em roubos por habitante (733,6). Japeri lidera em letalidade (35,2) e Duque de Caxias em roubos (1.061,4). Mesquita tem a menor letalidade (14,5), mas é a 5ª em roubos.

**8. Entre os municípios com pelo menos 1.000 roubos em 2024, onde os roubos mais cresceram e mais caíram em 2025?**
`q08_variacao_roubos_municipios_2024_2025.csv` (`LAG() OVER (PARTITION BY id_municipio)`).
Cresceram só São João de Meriti (+3,6%) e São Gonçalo (+2,0%). As maiores quedas foram Belford Roxo (-39,0%, de 5.060 para 3.085), Nova Iguaçu (-21,0%, de 7.834 para 6.186) e Mesquita (-19,7%). A capital caiu 5,1%.

**9. Quantos municípios concentram 80% dos roubos de carga de 2025?**
`q09_concentracao_roubo_carga_2025.csv` (`ROW_NUMBER()` + soma acumulada).
Três, de 92: Rio de Janeiro (48,1%), Duque de Caxias (25,2%) e São Gonçalo (7,2%), que somam 80,5% dos 3.113 casos.

**10. Que parcela da letalidade violenta foi de mortes por intervenção de agente do Estado, ano a ano?**
`q10_participacao_intervencao_policial.csv` (CTE + `LAG()`).
Subiu de 10,2% em 2014 para 30,3% em 2019 (1.814 mortes, o pico da série), caiu para 18,5% em 2024 (703) e voltou a 20,6% em 2025 (800 mortes, +13,8%). Só outubro de 2025 respondeu por 176 dessas 800.

## Principais insights

1. **A violência no RJ caiu muito desde o pico de 2017–2018.** Letalidade violenta: -42,3% entre 2017 (6.749) e 2025 (3.892). Roubos: -57,5% entre 2018 (231.606) e 2025 (98.459). Em 2026 a queda continua: -8,8% na letalidade e -11,5% nos roubos de jan a nov.
2. **A Baixada pesa mais do que o tamanho dela.** Com 22,2% da população, concentra 27,1% da letalidade e 27,0% dos roubos do estado em 2025; a taxa de letalidade (27,5) é 30% maior que a do resto do estado (21,2).
3. **Nova Iguaçu é o 3º município em roubos do estado (6.186 em 2025), mas está melhorando:** -21,0% contra 2024. Na letalidade por habitante, está no meio da Baixada (6º de 13).
4. **Um único evento muda a série mensal.** Outubro de 2025 teve 431 vítimas de letalidade violenta, 176 delas em intervenções de agentes do Estado (contra cerca de 50 nos meses vizinhos), no mês da operação nos complexos do Alemão e da Penha. Sem a coluna de intervenção, o pico pareceria uma alta geral de homicídios.
5. **Nem tudo cai.** Enquanto roubos e mortes recuam, o estelionato cresceu 14,8% em 2026 (156.947 registros até novembro, mais que o total de roubos) e o estupro, 5,4%. O roubo de carga é muito concentrado: 3 municípios têm 80,5% dos casos.

## Gráficos

| | |
|---|---|
| ![Top 10 municípios em roubos](docs/02_top10_municipios_roubos_2025.png) | ![Baixada x resto do estado](docs/03_baixada_vs_resto_2025.png) |
| ![Variação do acumulado do ano](docs/04_variacao_acumulado_ano.png) | |

## Testes

`pytest` roda 17 testes, sem acesso à rede:

- `tests/test_transform.py`: leitura em latin-1 com `;`, conversão de `2014m01` para data, rejeição de formato inesperado, normalização de nomes (espaço, acento), reconhecimento da Baixada sem acento, erro com município-mês duplicado, vazio que não vira zero no formato longo, junção com a população.
- `tests/test_sql.py`: banco SQLite em memória com 2 municípios e 14 meses de números conhecidos; confere a variação mês a mês e ano contra ano da pergunta 4, a variação entre anos da pergunta 8, que a pergunta 6 não multiplica a população e que carregar duas vezes não duplica linhas.

## Limitações e próximos passos

- **Painel no Power BI:** o próximo passo é um `.pbix` ligado ao banco (ou aos CSVs de `data/processed/`), com filtros por município, região e período. Hoje os gráficos são PNG estáticos gerados com matplotlib.
- **Taxas para todos os anos:** usar a população estimada de cada ano (IBGE) em vez só da de 2025, para comparar taxas ao longo do tempo.
- **Nível CISP/AISP:** o ISP publica a série por delegacia (CISP); com ela daria para olhar bairros da capital e de Nova Iguaçu.
- **Carga incremental:** hoje o banco é recriado a cada execução, o que é rápido com 171 mil linhas; com mais dados, valeria carregar só os meses novos e os retificados.
- **Agendamento:** rodar o pipeline todo mês (cron ou GitHub Actions), já que o ISP atualiza a base mensalmente.

## Autor

Felipe Barboza · [linkedin.com/in/felipe-barboza](https://linkedin.com/in/felipe-barboza) · felipebarboza01@gmail.com

Licença MIT.
