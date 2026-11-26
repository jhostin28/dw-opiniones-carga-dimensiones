-- =============================================================
-- Proyecto : Sistema de Análisis de Opiniones de Clientes
-- Script   : 01_crear_base_datos.sql  (Data Warehouse)
-- Motor    : PostgreSQL
-- Autor    : Jhostin Raposo Chala (20241523)
-- Uso      : Ejecutar conectado a la base "postgres".
-- =============================================================
DROP DATABASE IF EXISTS opiniones_dw;

CREATE DATABASE opiniones_dw
    WITH ENCODING = 'UTF8'
         TEMPLATE = template0;
