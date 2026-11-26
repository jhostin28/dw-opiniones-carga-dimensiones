# Carga de dimensiones – Data Warehouse de Opiniones de Clientes

Proceso en **Python** que carga las 6 dimensiones del Data Warehouse `opiniones_dw` (PostgreSQL, modelo estrella).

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

## Proceso (ETL)
1. **Extracción:** lectura de los CSV con el módulo `csv`.
2. **Transformación:** conversión de IDs a entero, limpieza de espacios, emails en minúscula, eliminación de duplicados y generación del calendario.
3. **Carga:** `INSERT ... ON CONFLICT` (upsert) con `psycopg2`. Se puede ejecutar varias veces sin duplicar filas.

## Estructura
```
sql/01_crear_base_datos.sql       Crea la base opiniones_dw
sql/02_crear_tablas_dw.sql        Crea las tablas del modelo estrella
sql/03_verificar_dimensiones.sql  Consultas para verificar la carga
src/cargar_dimensiones.py         Script de carga
data/                             CSV de origen
evidencias/                       Capturas de la ejecución
```

## Cómo ejecutar
```bash
pip install -r requirements.txt
python src/cargar_dimensiones.py
```
El script pide la contraseña de PostgreSQL al iniciar.
