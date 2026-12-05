-- =============================================================
-- Proyecto : Sistema de Análisis de Opiniones de Clientes
-- Script   : 04_verificar_facts.sql
-- Autor    : Jhostin Raposo Chala (20241523)
-- Uso      : Ejecutar en "opiniones_dw" después de src/cargar_facts.py
-- =============================================================

-- 1. Opiniones cargadas por canal y plataforma
SELECT f.canal, f.plataforma, COUNT(*) AS opiniones
FROM fact_opinion h
JOIN dim_fuente f ON f.sk_fuente = h.sk_fuente
GROUP BY f.canal, f.plataforma
ORDER BY f.canal, f.plataforma;

-- 2. Integridad: claves sin su fila en la dimensión (todo debe dar 0)
SELECT 'sin producto' AS verificacion, COUNT(*) AS cantidad
FROM fact_opinion h LEFT JOIN dim_producto p ON p.sk_producto = h.sk_producto WHERE p.sk_producto IS NULL
UNION ALL
SELECT 'sin cliente', COUNT(*)
FROM fact_opinion h LEFT JOIN dim_cliente c ON c.sk_cliente = h.sk_cliente WHERE c.sk_cliente IS NULL
UNION ALL
SELECT 'sin fecha', COUNT(*)
FROM fact_opinion h LEFT JOIN dim_fecha d ON d.sk_fecha = h.sk_fecha WHERE d.sk_fecha IS NULL
UNION ALL
SELECT 'duplicados', COUNT(*) FROM (
    SELECT sk_fuente, id_opinion_origen FROM fact_opinion
    GROUP BY sk_fuente, id_opinion_origen HAVING COUNT(*) > 1) x;

-- 3. Distribución de sentimiento (cantidad y porcentaje)
SELECT s.clasificacion,
       SUM(h.cantidad) AS opiniones,
       ROUND(100.0 * SUM(h.cantidad) / SUM(SUM(h.cantidad)) OVER (), 2) AS porcentaje
FROM fact_opinion h
JOIN dim_sentimiento s ON s.sk_sentimiento = h.sk_sentimiento
GROUP BY s.clasificacion
ORDER BY opiniones DESC;

-- 4. Consulta analítica de ejemplo: top 5 productos con más opiniones
SELECT p.nombre, p.categoria,
       SUM(h.cantidad)               AS opiniones,
       ROUND(AVG(h.puntaje), 2)      AS puntaje_promedio,
       SUM(h.es_satisfecho)          AS satisfechos
FROM fact_opinion h
JOIN dim_producto p ON p.sk_producto = h.sk_producto
GROUP BY p.nombre, p.categoria
ORDER BY opiniones DESC
LIMIT 5;

-- 5. Primeras filas de la tabla de hechos
SELECT * FROM fact_opinion ORDER BY sk_opinion LIMIT 10;
