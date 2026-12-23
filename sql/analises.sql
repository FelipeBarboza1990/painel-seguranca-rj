-- 10 perguntas de negócio sobre a segurança pública no RJ.
-- SQL padrão (SQLite e PostgreSQL). Cada consulta começa com uma linha
-- "-- @nome_da_consulta", usada por src/analises.py para salvar reports/<nome>.csv.
-- Taxas são por 100 mil habitantes, com a população estimada pelo IBGE para 2025;
-- por isso as taxas só são calculadas para o ano de 2025.


-- @q01_evolucao_anual_estado
-- Pergunta 1: Como evoluíram letalidade violenta, roubos e roubo de carga no estado,
-- considerando apenas anos completos (12 meses)?
WITH anos_completos AS (
    SELECT ano
    FROM dim_tempo
    GROUP BY ano
    HAVING COUNT(*) = 12
)
SELECT
    t.ano,
    SUM(CASE WHEN i.codigo = 'letalidade_violenta' THEN f.quantidade ELSE 0 END) AS letalidade_violenta,
    SUM(CASE WHEN i.codigo = 'total_roubos' THEN f.quantidade ELSE 0 END) AS total_roubos,
    SUM(CASE WHEN i.codigo = 'roubo_carga' THEN f.quantidade ELSE 0 END) AS roubo_carga
FROM fato_ocorrencias f
JOIN dim_tempo t ON t.id_tempo = f.id_tempo
JOIN dim_indicador i ON i.id_indicador = f.id_indicador
WHERE t.ano IN (SELECT ano FROM anos_completos)
GROUP BY t.ano
ORDER BY t.ano;


-- @q02_top10_municipios_roubos_2025
-- Pergunta 2: Quais os 10 municípios com mais roubos em 2025 e quanto cada um
-- representa do total do estado?
WITH roubos_2025 AS (
    SELECT m.nome, m.regiao_isp, m.populacao, SUM(f.quantidade) AS total_roubos
    FROM fato_ocorrencias f
    JOIN dim_municipio m ON m.id_municipio = f.id_municipio
    JOIN dim_tempo t ON t.id_tempo = f.id_tempo
    JOIN dim_indicador i ON i.id_indicador = f.id_indicador
    WHERE i.codigo = 'total_roubos' AND t.ano = 2025
    GROUP BY m.id_municipio, m.nome, m.regiao_isp, m.populacao
),
ranking AS (
    SELECT
        RANK() OVER (ORDER BY total_roubos DESC) AS posicao,
        nome,
        regiao_isp,
        total_roubos,
        ROUND(CAST(100.0 * total_roubos / SUM(total_roubos) OVER () AS NUMERIC), 1) AS pct_do_estado,
        ROUND(CAST(100000.0 * total_roubos / populacao AS NUMERIC), 1) AS taxa_100mil
    FROM roubos_2025
)
SELECT *
FROM ranking
WHERE posicao <= 10
ORDER BY posicao;


-- @q03_ranking_letalidade_taxa_2025
-- Pergunta 3: Entre os municípios com 100 mil habitantes ou mais, quais têm a maior
-- taxa de letalidade violenta por 100 mil habitantes em 2025?
WITH letalidade_2025 AS (
    SELECT
        m.nome,
        m.regiao_isp,
        m.populacao,
        SUM(f.quantidade) AS letalidade_violenta,
        100000.0 * SUM(f.quantidade) / m.populacao AS taxa
    FROM fato_ocorrencias f
    JOIN dim_municipio m ON m.id_municipio = f.id_municipio
    JOIN dim_tempo t ON t.id_tempo = f.id_tempo
    JOIN dim_indicador i ON i.id_indicador = f.id_indicador
    WHERE i.codigo = 'letalidade_violenta' AND t.ano = 2025 AND m.populacao >= 100000
    GROUP BY m.id_municipio, m.nome, m.regiao_isp, m.populacao
)
SELECT
    RANK() OVER (ORDER BY taxa DESC) AS posicao,
    nome,
    regiao_isp,
    populacao,
    letalidade_violenta,
    ROUND(CAST(taxa AS NUMERIC), 1) AS taxa_100mil
FROM letalidade_2025
ORDER BY posicao;


-- @q04_letalidade_mensal_estado
-- Pergunta 4: Mês a mês, como variou a letalidade violenta no estado? Traz a variação
-- contra o mês anterior (LAG 1), contra o mesmo mês do ano anterior (LAG 12), a
-- média móvel de 12 meses e, ao lado, as mortes por intervenção de agente do Estado
-- (que fazem parte da letalidade), para explicar picos isolados.
-- A série não tem meses faltando, então LAG 12 = 1 ano atrás.
WITH mensal AS (
    SELECT
        t.id_tempo,
        t.data,
        SUM(CASE WHEN i.codigo = 'letalidade_violenta' THEN f.quantidade ELSE 0 END) AS letalidade_violenta,
        SUM(CASE WHEN i.codigo = 'hom_por_interv_policial' THEN f.quantidade ELSE 0 END) AS mortes_intervencao
    FROM fato_ocorrencias f
    JOIN dim_tempo t ON t.id_tempo = f.id_tempo
    JOIN dim_indicador i ON i.id_indicador = f.id_indicador
    WHERE i.codigo IN ('letalidade_violenta', 'hom_por_interv_policial')
    GROUP BY t.id_tempo, t.data
)
SELECT
    data,
    letalidade_violenta,
    mortes_intervencao,
    LAG(letalidade_violenta, 1) OVER w AS mes_anterior,
    ROUND(CAST(100.0 * (letalidade_violenta - LAG(letalidade_violenta, 1) OVER w)
        / NULLIF(LAG(letalidade_violenta, 1) OVER w, 0) AS NUMERIC), 1) AS variacao_mes_pct,
    LAG(letalidade_violenta, 12) OVER w AS mesmo_mes_ano_anterior,
    ROUND(CAST(100.0 * (letalidade_violenta - LAG(letalidade_violenta, 12) OVER w)
        / NULLIF(LAG(letalidade_violenta, 12) OVER w, 0) AS NUMERIC), 1) AS variacao_ano_pct,
    ROUND(CAST(AVG(letalidade_violenta) OVER (ORDER BY id_tempo ROWS BETWEEN 11 PRECEDING AND CURRENT ROW)
        AS NUMERIC), 1) AS media_movel_12m
FROM mensal
WINDOW w AS (ORDER BY id_tempo)
ORDER BY id_tempo;


-- @q05_variacao_acumulado_ano
-- Pergunta 5: No acumulado do ano até o último mês disponível, cada indicador subiu ou
-- caiu em relação ao mesmo período do ano anterior?
WITH ultimo_mes AS (
    SELECT ano, mes
    FROM dim_tempo
    WHERE id_tempo = (SELECT MAX(id_tempo) FROM fato_ocorrencias)
),
acumulado AS (
    SELECT i.nome AS indicador, t.ano, u.mes AS ate_mes, SUM(f.quantidade) AS total
    FROM fato_ocorrencias f
    JOIN dim_tempo t ON t.id_tempo = f.id_tempo
    JOIN dim_indicador i ON i.id_indicador = f.id_indicador
    CROSS JOIN ultimo_mes u
    WHERE t.mes <= u.mes AND t.ano IN (u.ano - 1, u.ano)
    GROUP BY i.nome, t.ano, u.mes
),
comparacao AS (
    SELECT
        indicador,
        ano,
        ate_mes,
        total,
        LAG(total) OVER (PARTITION BY indicador ORDER BY ano) AS total_ano_anterior
    FROM acumulado
)
SELECT
    indicador,
    ano AS ano_atual,
    ate_mes,
    total_ano_anterior,
    total AS total_ano_atual,
    ROUND(CAST(100.0 * (total - total_ano_anterior) / NULLIF(total_ano_anterior, 0) AS NUMERIC), 1) AS variacao_pct
FROM comparacao
WHERE total_ano_anterior IS NOT NULL
ORDER BY variacao_pct;


-- @q06_baixada_vs_resto_2025
-- Pergunta 6: Em 2025, a Baixada Fluminense (e Nova Iguaçu) tem mais letalidade e roubos
-- por habitante que o resto do estado? A população é somada a partir da dimensão, para
-- não ser multiplicada pelas linhas da fato.
WITH recortes AS (
    SELECT
        id_municipio,
        CASE WHEN baixada_fluminense = TRUE THEN 'Baixada Fluminense' ELSE 'Resto do estado' END AS recorte,
        populacao
    FROM dim_municipio
    UNION ALL
    SELECT id_municipio, 'Nova Iguaçu' AS recorte, populacao
    FROM dim_municipio
    WHERE nome = 'Nova Iguaçu'
    UNION ALL
    SELECT id_municipio, 'Estado do RJ' AS recorte, populacao
    FROM dim_municipio
),
populacao_recorte AS (
    SELECT recorte, SUM(populacao) AS populacao
    FROM recortes
    GROUP BY recorte
),
ocorrencias_recorte AS (
    SELECT
        r.recorte,
        SUM(CASE WHEN i.codigo = 'letalidade_violenta' THEN f.quantidade ELSE 0 END) AS letalidade_violenta,
        SUM(CASE WHEN i.codigo = 'total_roubos' THEN f.quantidade ELSE 0 END) AS total_roubos
    FROM fato_ocorrencias f
    JOIN recortes r ON r.id_municipio = f.id_municipio
    JOIN dim_tempo t ON t.id_tempo = f.id_tempo
    JOIN dim_indicador i ON i.id_indicador = f.id_indicador
    WHERE t.ano = 2025 AND i.codigo IN ('letalidade_violenta', 'total_roubos')
    GROUP BY r.recorte
)
SELECT
    p.recorte,
    p.populacao,
    ROUND(CAST(100.0 * p.populacao / (SELECT SUM(populacao) FROM dim_municipio) AS NUMERIC), 1) AS pct_populacao_estado,
    o.letalidade_violenta,
    ROUND(CAST(100000.0 * o.letalidade_violenta / p.populacao AS NUMERIC), 1) AS taxa_letalidade_100mil,
    o.total_roubos,
    ROUND(CAST(100000.0 * o.total_roubos / p.populacao AS NUMERIC), 1) AS taxa_roubos_100mil
FROM populacao_recorte p
JOIN ocorrencias_recorte o ON o.recorte = p.recorte
ORDER BY taxa_letalidade_100mil DESC;


-- @q07_ranking_baixada_2025
-- Pergunta 7: Dentro da Baixada Fluminense, em que posição Nova Iguaçu fica em letalidade
-- violenta e em roubos por 100 mil habitantes (2025)?
WITH baixada_2025 AS (
    SELECT
        m.nome,
        m.populacao,
        SUM(CASE WHEN i.codigo = 'letalidade_violenta' THEN f.quantidade ELSE 0 END) AS letalidade_violenta,
        SUM(CASE WHEN i.codigo = 'total_roubos' THEN f.quantidade ELSE 0 END) AS total_roubos
    FROM fato_ocorrencias f
    JOIN dim_municipio m ON m.id_municipio = f.id_municipio
    JOIN dim_tempo t ON t.id_tempo = f.id_tempo
    JOIN dim_indicador i ON i.id_indicador = f.id_indicador
    WHERE m.baixada_fluminense = TRUE AND t.ano = 2025
        AND i.codigo IN ('letalidade_violenta', 'total_roubos')
    GROUP BY m.id_municipio, m.nome, m.populacao
),
taxas AS (
    SELECT
        nome,
        populacao,
        letalidade_violenta,
        100000.0 * letalidade_violenta / populacao AS taxa_letalidade,
        total_roubos,
        100000.0 * total_roubos / populacao AS taxa_roubos
    FROM baixada_2025
)
SELECT
    nome,
    populacao,
    letalidade_violenta,
    ROUND(CAST(taxa_letalidade AS NUMERIC), 1) AS taxa_letalidade_100mil,
    RANK() OVER (ORDER BY taxa_letalidade DESC) AS posicao_letalidade,
    total_roubos,
    ROUND(CAST(taxa_roubos AS NUMERIC), 1) AS taxa_roubos_100mil,
    RANK() OVER (ORDER BY taxa_roubos DESC) AS posicao_roubos
FROM taxas
ORDER BY posicao_letalidade;


-- @q08_variacao_roubos_municipios_2024_2025
-- Pergunta 8: Entre os municípios com pelo menos 1.000 roubos em 2024, onde os roubos
-- mais cresceram e mais caíram em 2025?
WITH roubos_ano AS (
    SELECT m.id_municipio, m.nome, t.ano, SUM(f.quantidade) AS total_roubos
    FROM fato_ocorrencias f
    JOIN dim_municipio m ON m.id_municipio = f.id_municipio
    JOIN dim_tempo t ON t.id_tempo = f.id_tempo
    JOIN dim_indicador i ON i.id_indicador = f.id_indicador
    WHERE i.codigo = 'total_roubos' AND t.ano IN (2024, 2025)
    GROUP BY m.id_municipio, m.nome, t.ano
),
com_ano_anterior AS (
    SELECT
        nome,
        ano,
        total_roubos,
        LAG(total_roubos) OVER (PARTITION BY id_municipio ORDER BY ano) AS roubos_ano_anterior
    FROM roubos_ano
)
SELECT
    nome,
    roubos_ano_anterior AS roubos_2024,
    total_roubos AS roubos_2025,
    total_roubos - roubos_ano_anterior AS diferenca,
    ROUND(CAST(100.0 * (total_roubos - roubos_ano_anterior) / roubos_ano_anterior AS NUMERIC), 1) AS variacao_pct
FROM com_ano_anterior
WHERE ano = 2025 AND roubos_ano_anterior >= 1000
ORDER BY variacao_pct DESC;


-- @q09_concentracao_roubo_carga_2025
-- Pergunta 9: Quantos municípios concentram 80% dos roubos de carga de 2025?
-- Soma acumulada (window function) do maior para o menor; a lista para no município
-- que faz o acumulado passar de 80%.
WITH carga_2025 AS (
    SELECT m.nome, SUM(f.quantidade) AS roubo_carga
    FROM fato_ocorrencias f
    JOIN dim_municipio m ON m.id_municipio = f.id_municipio
    JOIN dim_tempo t ON t.id_tempo = f.id_tempo
    JOIN dim_indicador i ON i.id_indicador = f.id_indicador
    WHERE i.codigo = 'roubo_carga' AND t.ano = 2025
    GROUP BY m.id_municipio, m.nome
),
acumulado AS (
    SELECT
        ROW_NUMBER() OVER (ORDER BY roubo_carga DESC, nome) AS posicao,
        nome,
        roubo_carga,
        SUM(roubo_carga) OVER (ORDER BY roubo_carga DESC, nome ROWS UNBOUNDED PRECEDING) AS soma_acumulada,
        SUM(roubo_carga) OVER () AS total_estado
    FROM carga_2025
)
SELECT
    posicao,
    nome,
    roubo_carga,
    ROUND(CAST(100.0 * roubo_carga / total_estado AS NUMERIC), 1) AS pct_do_estado,
    ROUND(CAST(100.0 * soma_acumulada / total_estado AS NUMERIC), 1) AS pct_acumulado
FROM acumulado
WHERE soma_acumulada - roubo_carga < 0.8 * total_estado
ORDER BY posicao;


-- @q10_participacao_intervencao_policial
-- Pergunta 10: Que parcela da letalidade violenta, ano a ano, foi de mortes por
-- intervenção de agente do Estado, e como essas mortes variaram contra o ano anterior?
WITH anual AS (
    SELECT
        t.ano,
        SUM(CASE WHEN i.codigo = 'letalidade_violenta' THEN f.quantidade ELSE 0 END) AS letalidade_violenta,
        SUM(CASE WHEN i.codigo = 'hom_por_interv_policial' THEN f.quantidade ELSE 0 END) AS mortes_intervencao
    FROM fato_ocorrencias f
    JOIN dim_tempo t ON t.id_tempo = f.id_tempo
    JOIN dim_indicador i ON i.id_indicador = f.id_indicador
    WHERE i.codigo IN ('letalidade_violenta', 'hom_por_interv_policial')
        AND t.ano IN (SELECT ano FROM dim_tempo GROUP BY ano HAVING COUNT(*) = 12)
    GROUP BY t.ano
)
SELECT
    ano,
    letalidade_violenta,
    mortes_intervencao,
    ROUND(CAST(100.0 * mortes_intervencao / letalidade_violenta AS NUMERIC), 1) AS pct_da_letalidade,
    ROUND(CAST(100.0 * (mortes_intervencao - LAG(mortes_intervencao) OVER (ORDER BY ano))
        / LAG(mortes_intervencao) OVER (ORDER BY ano) AS NUMERIC), 1) AS variacao_ano_pct
FROM anual
ORDER BY ano;
