-- Verificación de la carga de dimensiones (ejecutar en opiniones_dw)
SELECT 'dim_fecha' AS tabla, COUNT(*) AS filas FROM dim_fecha
UNION ALL SELECT 'dim_producto',    COUNT(*) FROM dim_producto
UNION ALL SELECT 'dim_cliente',     COUNT(*) FROM dim_cliente
UNION ALL SELECT 'dim_fuente',      COUNT(*) FROM dim_fuente
UNION ALL SELECT 'dim_sentimiento', COUNT(*) FROM dim_sentimiento
UNION ALL SELECT 'dim_evento',      COUNT(*) FROM dim_evento;

SELECT * FROM dim_producto    ORDER BY sk_producto LIMIT 10;
SELECT * FROM dim_cliente     ORDER BY sk_cliente  LIMIT 10;
SELECT * FROM dim_fuente      ORDER BY sk_fuente;
SELECT * FROM dim_sentimiento ORDER BY sk_sentimiento;
SELECT * FROM dim_evento      ORDER BY sk_evento;
SELECT * FROM dim_fecha       ORDER BY sk_fecha    LIMIT 10;
