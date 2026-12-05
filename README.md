# Carga de dimensiones y facts – Data Warehouse de Opiniones de Clientes

Proceso en **Python** que carga las 6 dimensiones y la tabla de hechos `fact_opinion` del Data Warehouse `opiniones_dw` (PostgreSQL, modelo estrella).

**Estudiante:** Jhostin Raposo Chala – 20241523
**Asignatura:** Electiva 1 – Prof. Francis Ramírez

## Dimensiones cargadas
| Dimensión | Origen |
|---|---|
| `dim_fecha` | Generada en Python (calendario 2024–2026) |
| `dim_sentimiento` | Valores fijos: Positiva, Neutra, Negativa |
| `dim_fuente` | Valores fijos: Encuesta, Reseña Web, Facebook, Instagram, Twitter |
| `dim_evento` | Miembro por defecto "Sin evento" |
| `dim_producto` | `data/products.csv` |
| `dim_cliente` | `data/clients.csv` + fila 0 "Anónimo" |

## Carga de la tabla de hechos (`fact_opinion`)
Grano: una fila por opinión. Fuentes: `surveys_part1.csv`, `web_reviews.csv` y `social_comments.csv`.

**Solo se carga lo necesario.** Antes de insertar, `src/cargar_facts.py`:
1. Toma solo las columnas que usa la tabla de hechos.
2. Descarta filas con datos inválidos (fecha, puntaje fuera de 1–5, plataforma desconocida).
3. Descarta filas cuyo cliente o producto no existe en las dimensiones (integridad referencial).
4. Descarta duplicados dentro del mismo archivo.
5. Carga incremental: no vuelve a cargar opiniones que ya están en `fact_opinion`.

Las filas descartadas se guardan con su motivo en `rechazados/rechazados_facts.csv`.

| Medida / clave | Regla |
|---|---|
| `sk_sentimiento` | Encuestas: su clasificación. Reseñas: 4–5 positiva, 3 neutra, 1–2 negativa. Redes: palabras clave del comentario. |
| `sk_cliente` | Comentarios sociales sin cliente → fila 0 "Anónimo". |
| `sk_evento` | 0 "Sin evento". |
| `puntaje` | Puntaje de la encuesta o rating de la reseña; NULL en redes sociales. |
| `es_satisfecho` | 1 si el puntaje es 4 o 5. |
| `cantidad` | 1 por opinión (para sumar). |

## Proceso de dimensiones (ETL)
1. **Extracción:** lectura de los CSV con el módulo `csv`.
2. **Transformación:** conversión de IDs a entero, limpieza de espacios, emails en minúscula, eliminación de duplicados y generación del calendario.
3. **Carga:** `INSERT ... ON CONFLICT` (upsert) con `psycopg2`. Se puede ejecutar varias veces sin duplicar filas.

## Estructura
```
sql/01_crear_base_datos.sql       Crea la base opiniones_dw
sql/02_crear_tablas_dw.sql        Crea las tablas del modelo estrella
sql/03_verificar_dimensiones.sql  Consultas para verificar las dimensiones
sql/04_verificar_facts.sql        Consultas para verificar la tabla de hechos
src/cargar_dimensiones.py         Carga de dimensiones
src/cargar_facts.py               Carga de la tabla de hechos
data/                             CSV de origen
evidencias/                       Capturas de la ejecución
```

## Cómo ejecutar
```bash
pip install -r requirements.txt
python src/cargar_dimensiones.py
python src/cargar_facts.py
```
El script pide la contraseña de PostgreSQL al iniciar.
