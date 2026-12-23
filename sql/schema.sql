-- Modelo estrela do painel de segurança pública do RJ.
-- SQL padrão: roda no SQLite (usado no projeto) e no PostgreSQL sem alterações.
-- A carga é completa a cada execução, por isso as tabelas são recriadas.

DROP TABLE IF EXISTS fato_ocorrencias;
DROP TABLE IF EXISTS dim_municipio;
DROP TABLE IF EXISTS dim_tempo;
DROP TABLE IF EXISTS dim_indicador;

-- Um município do estado do RJ (92 no total).
CREATE TABLE dim_municipio (
    id_municipio       INTEGER      PRIMARY KEY,  -- código IBGE de 7 dígitos
    nome               VARCHAR(60)  NOT NULL,
    regiao_isp         VARCHAR(30)  NOT NULL,     -- Capital, Baixada Fluminense, Grande Niterói, Interior
    baixada_fluminense BOOLEAN      NOT NULL,
    populacao          INTEGER      NOT NULL      -- estimativa IBGE 2025
);

-- Um mês da série.
CREATE TABLE dim_tempo (
    id_tempo  INTEGER     PRIMARY KEY,  -- AAAAMM, ex.: 202511
    data      DATE        NOT NULL,     -- 1º dia do mês
    ano       INTEGER     NOT NULL,
    mes       INTEGER     NOT NULL,
    trimestre INTEGER     NOT NULL,
    nome_mes  VARCHAR(3)  NOT NULL
);

-- Um indicador criminal do ISP (letalidade violenta, roubo de rua...).
CREATE TABLE dim_indicador (
    id_indicador INTEGER      PRIMARY KEY,
    codigo       VARCHAR(40)  NOT NULL UNIQUE,  -- nome da coluna na base do ISP
    nome         VARCHAR(80)  NOT NULL,
    grupo        VARCHAR(40)  NOT NULL,
    unidade      VARCHAR(10)  NOT NULL          -- vítima ou caso
);

-- Grão: quantidade de um indicador, em um município, em um mês.
CREATE TABLE fato_ocorrencias (
    id_municipio INTEGER NOT NULL REFERENCES dim_municipio (id_municipio),
    id_tempo     INTEGER NOT NULL REFERENCES dim_tempo (id_tempo),
    id_indicador INTEGER NOT NULL REFERENCES dim_indicador (id_indicador),
    quantidade   INTEGER NOT NULL CHECK (quantidade >= 0),
    PRIMARY KEY (id_municipio, id_tempo, id_indicador)
);

CREATE INDEX idx_fato_tempo ON fato_ocorrencias (id_tempo);
CREATE INDEX idx_fato_indicador ON fato_ocorrencias (id_indicador);
