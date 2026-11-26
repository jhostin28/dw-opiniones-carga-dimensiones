-- =============================================================
-- Proyecto : Sistema de Análisis de Opiniones de Clientes
-- Script   : 02_crear_tablas_dw.sql  (Modelo estrella, solo estructura)
-- Autor    : Jhostin Raposo Chala (20241523)
-- Uso      : Ejecutar conectado a la base "opiniones_dw".
--            Las dimensiones se llenan con src/cargar_dimensiones.py
-- =============================================================
DROP TABLE IF EXISTS fact_opinion    CASCADE;
DROP TABLE IF EXISTS dim_fecha       CASCADE;
DROP TABLE IF EXISTS dim_producto    CASCADE;
DROP TABLE IF EXISTS dim_cliente     CASCADE;
DROP TABLE IF EXISTS dim_fuente      CASCADE;
DROP TABLE IF EXISTS dim_sentimiento CASCADE;
DROP TABLE IF EXISTS dim_evento      CASCADE;

CREATE TABLE dim_fecha (
    sk_fecha        INTEGER      PRIMARY KEY,           -- Ej.: 20250715
    fecha           DATE         NOT NULL UNIQUE,
    dia             SMALLINT     NOT NULL,
    mes             SMALLINT     NOT NULL,
    nombre_mes      VARCHAR(12)  NOT NULL,
    trimestre       SMALLINT     NOT NULL,
    anio            SMALLINT     NOT NULL,
    anio_mes        CHAR(7)      NOT NULL,
    dia_semana      SMALLINT     NOT NULL,              -- 1 = lunes ... 7 = domingo
    nombre_dia      VARCHAR(12)  NOT NULL,
    es_fin_semana   BOOLEAN      NOT NULL,
    CONSTRAINT chk_fecha_mes       CHECK (mes BETWEEN 1 AND 12),
    CONSTRAINT chk_fecha_trimestre CHECK (trimestre BETWEEN 1 AND 4)
);

CREATE TABLE dim_producto (
    sk_producto        SERIAL       PRIMARY KEY,
    id_producto_origen INTEGER      NOT NULL UNIQUE,
    nombre             VARCHAR(100) NOT NULL,
    categoria          VARCHAR(50)  NOT NULL
);

CREATE TABLE dim_cliente (
    sk_cliente        SERIAL       PRIMARY KEY,
    id_cliente_origen INTEGER      UNIQUE,              -- NULL solo para "Anónimo"
    nombre            VARCHAR(100) NOT NULL,
    email             VARCHAR(150),
    pais              VARCHAR(60)  NOT NULL DEFAULT 'Desconocido',
    rango_edad        VARCHAR(20)  NOT NULL DEFAULT 'Desconocido',
    tipo_cliente      VARCHAR(30)  NOT NULL DEFAULT 'Desconocido'
);

CREATE TABLE dim_fuente (
    sk_fuente    SERIAL       PRIMARY KEY,
    canal        VARCHAR(30)  NOT NULL,
    plataforma   VARCHAR(30)  NOT NULL,
    tipo_origen  VARCHAR(20)  NOT NULL,
    CONSTRAINT uq_fuente UNIQUE (canal, plataforma),
    CONSTRAINT chk_fuente_canal CHECK (canal IN ('Encuesta', 'Reseña Web', 'Red Social'))
);

CREATE TABLE dim_sentimiento (
    sk_sentimiento  SMALLINT     PRIMARY KEY,
    clasificacion   VARCHAR(10)  NOT NULL UNIQUE,
    valor           SMALLINT     NOT NULL,
    CONSTRAINT chk_sentimiento CHECK (clasificacion IN ('Positiva', 'Neutra', 'Negativa')),
    CONSTRAINT chk_sentimiento_valor CHECK (valor IN (-1, 0, 1))
);

CREATE TABLE dim_evento (
    sk_evento     SERIAL       PRIMARY KEY,
    nombre        VARCHAR(100) NOT NULL UNIQUE,
    tipo_evento   VARCHAR(30)  NOT NULL,
    fecha_inicio  DATE,
    fecha_fin     DATE,
    CONSTRAINT chk_evento_tipo CHECK (tipo_evento IN ('Sin evento', 'Lanzamiento', 'Campaña', 'Promoción')),
    CONSTRAINT chk_evento_fechas CHECK (fecha_fin IS NULL OR fecha_inicio IS NULL OR fecha_fin >= fecha_inicio)
);

CREATE TABLE fact_opinion (
    sk_opinion        BIGSERIAL   PRIMARY KEY,
    sk_fecha          INTEGER     NOT NULL REFERENCES dim_fecha (sk_fecha),
    sk_producto       INTEGER     NOT NULL REFERENCES dim_producto (sk_producto),
    sk_cliente        INTEGER     NOT NULL REFERENCES dim_cliente (sk_cliente),
    sk_fuente         INTEGER     NOT NULL REFERENCES dim_fuente (sk_fuente),
    sk_sentimiento    SMALLINT    NOT NULL REFERENCES dim_sentimiento (sk_sentimiento),
    sk_evento         INTEGER     NOT NULL DEFAULT 0 REFERENCES dim_evento (sk_evento),
    id_opinion_origen VARCHAR(20) NOT NULL,
    comentario        TEXT,
    puntaje           SMALLINT CHECK (puntaje IS NULL OR puntaje BETWEEN 1 AND 5),
    es_satisfecho     SMALLINT NOT NULL DEFAULT 0 CHECK (es_satisfecho IN (0, 1)),
    cantidad          SMALLINT NOT NULL DEFAULT 1,
    fecha_carga       TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_fact_origen UNIQUE (sk_fuente, id_opinion_origen)
);
