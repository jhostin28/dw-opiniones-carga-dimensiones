"""
Proyecto : Sistema de Análisis de Opiniones de Clientes
Script   : cargar_dimensiones.py
Autor    : Jhostin Raposo Chala (20241523)
Materia  : Electiva 1 - Prof. Francis Ramírez

Carga las 6 dimensiones del Data Warehouse "opiniones_dw" (PostgreSQL):
  - dim_fecha        -> se genera en Python (calendario 2024-2026)
  - dim_sentimiento  -> valores fijos (Positiva, Neutra, Negativa)
  - dim_fuente       -> valores fijos (canales y plataformas)
  - dim_evento       -> miembro por defecto "Sin evento"
  - dim_producto     -> se lee de data/products.csv
  - dim_cliente      -> se lee de data/clients.csv (+ fila 0 "Anónimo")

La carga es repetible: si se ejecuta dos veces no duplica filas,
porque usa INSERT ... ON CONFLICT (upsert).
"""

# --- Importaciones (módulos de la biblioteca estándar y librería externa) ---
import csv                       # módulo: lee archivos CSV
import os                        # módulo: variables de entorno y rutas
import sys                       # módulo: salir del programa con un código
from datetime import date, timedelta   # clases para manejar fechas
from getpass import getpass      # función: pide la contraseña sin mostrarla
from pathlib import Path         # clase: manejo de rutas de archivos

import psycopg2                  # librería externa: conector Python -> PostgreSQL
from psycopg2.extras import execute_values   # función: inserta muchas filas en un solo INSERT

# --- Constantes (variables que no cambian durante la ejecución) ---
CARPETA_DATOS = Path(__file__).resolve().parent.parent / "data"   # ruta a la carpeta data/

DB_CONFIG = {                    # diccionario con los datos de conexión
    "host": os.getenv("DW_HOST", "localhost"),
    "port": os.getenv("DW_PORT", "5432"),
    "dbname": os.getenv("DW_DB", "opiniones_dw"),
    "user": os.getenv("DW_USER", "postgres"),
    "password": os.getenv("DW_PASSWORD"),   # si no existe, se pide por teclado
}

MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio",
         "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]   # lista
DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]


# ===================== EXTRACCIÓN =====================

def leer_csv(nombre_archivo):
    """Función: devuelve una lista de diccionarios, uno por fila del CSV."""
    ruta = CARPETA_DATOS / nombre_archivo
    if not ruta.exists():
        sys.exit(f"[ERROR] No se encontró {ruta}. Copia tus CSV en la carpeta data/.")
    # encoding="utf-8-sig" quita el BOM que a veces agrega Excel al inicio del archivo
    with open(ruta, encoding="utf-8-sig", newline="") as archivo:
        return list(csv.DictReader(archivo))


# ===================== TRANSFORMACIÓN =====================

def generar_fechas(inicio, fin):
    """Función: crea una tupla por cada día entre inicio y fin (dim_fecha)."""
    filas = []
    dia = inicio
    while dia <= fin:
        filas.append((
            int(dia.strftime("%Y%m%d")),      # sk_fecha (clave AAAAMMDD)
            dia,                              # fecha
            dia.day,                          # dia
            dia.month,                        # mes
            MESES[dia.month - 1],             # nombre_mes (índice de la lista: 0 a 11)
            (dia.month - 1) // 3 + 1,         # trimestre (1 a 4)
            dia.year,                         # anio
            dia.strftime("%Y-%m"),            # anio_mes
            dia.isoweekday(),                 # dia_semana (1 = lunes)
            DIAS[dia.isoweekday() - 1],       # nombre_dia
            dia.isoweekday() in (6, 7),       # es_fin_semana (booleano)
        ))
        dia += timedelta(days=1)
    return filas


def limpiar_texto(valor):
    """Función: quita espacios sobrantes; devuelve None si viene vacío."""
    valor = (valor or "").strip()
    return valor if valor else None


def transformar_productos(filas_csv):
    """Función: convierte products.csv en tuplas para dim_producto."""
    productos = {}                                   # diccionario: evita duplicados por ID
    for fila in filas_csv:
        id_origen = int(fila["IdProducto"])          # el ID viene como texto; se pasa a entero
        productos[id_origen] = (
            id_origen,
            limpiar_texto(fila["Nombre"]),
            limpiar_texto(fila["Categoría"]) or "Sin categoría",
        )
    return list(productos.values())


def transformar_clientes(filas_csv):
    """Función: convierte clients.csv en tuplas para dim_cliente."""
    clientes = {}
    for fila in filas_csv:
        id_origen = int(fila["IdCliente"])
        email = limpiar_texto(fila["Email"])
        clientes[id_origen] = (
            id_origen,
            limpiar_texto(fila["Nombre"]),
            email.lower() if email else None,        # emails en minúscula
        )
    return list(clientes.values())


# ===================== CARGA =====================

def cargar(cursor, sql, filas, nombre_tabla):
    """Función: ejecuta el INSERT masivo y muestra cuántas filas se procesaron."""
    execute_values(cursor, sql, filas)
    print(f"  {nombre_tabla:<16} -> {len(filas):>5} filas procesadas")


def main():
    """Función principal: conecta, transforma y carga las dimensiones."""
    if not DB_CONFIG["password"]:
        DB_CONFIG["password"] = getpass("Contraseña de PostgreSQL: ")

    print("1) Extrayendo datos de los CSV...")
    productos = transformar_productos(leer_csv("products.csv"))
    clientes = transformar_clientes(leer_csv("clients.csv"))
    fechas = generar_fechas(date(2024, 1, 1), date(2026, 12, 31))

    print(f"2) Conectando a {DB_CONFIG['dbname']} en {DB_CONFIG['host']}...")
    conexion = psycopg2.connect(**DB_CONFIG)        # ** desempaqueta el diccionario como parámetros
    try:
        with conexion:                              # si todo sale bien hace COMMIT; si falla, ROLLBACK
            with conexion.cursor() as cursor:
                print("3) Cargando dimensiones:")

                cargar(cursor, """
                    INSERT INTO dim_fecha VALUES %s
                    ON CONFLICT (sk_fecha) DO NOTHING""", fechas, "dim_fecha")

                cargar(cursor, """
                    INSERT INTO dim_sentimiento (sk_sentimiento, clasificacion, valor) VALUES %s
                    ON CONFLICT (sk_sentimiento) DO NOTHING""",
                    [(1, "Positiva", 1), (2, "Neutra", 0), (3, "Negativa", -1)], "dim_sentimiento")

                cargar(cursor, """
                    INSERT INTO dim_fuente (canal, plataforma, tipo_origen) VALUES %s
                    ON CONFLICT (canal, plataforma) DO NOTHING""",
                    [("Encuesta", "Interna", "CSV"),
                     ("Reseña Web", "Sitio Web", "Base de datos"),
                     ("Red Social", "Facebook", "API REST"),
                     ("Red Social", "Instagram", "API REST"),
                     ("Red Social", "Twitter", "API REST")], "dim_fuente")

                cargar(cursor, """
                    INSERT INTO dim_evento (sk_evento, nombre, tipo_evento) VALUES %s
                    ON CONFLICT (sk_evento) DO NOTHING""",
                    [(0, "Sin evento", "Sin evento")], "dim_evento")

                # Fila 0 = cliente anónimo (comentarios de redes sin cliente)
                cursor.execute("""
                    INSERT INTO dim_cliente (sk_cliente, id_cliente_origen, nombre)
                    VALUES (0, NULL, 'Anónimo') ON CONFLICT (sk_cliente) DO NOTHING""")

                # Upsert: si el producto/cliente ya existe, se actualizan sus datos (SCD tipo 1)
                cargar(cursor, """
                    INSERT INTO dim_producto (id_producto_origen, nombre, categoria) VALUES %s
                    ON CONFLICT (id_producto_origen) DO UPDATE
                    SET nombre = EXCLUDED.nombre, categoria = EXCLUDED.categoria""",
                    productos, "dim_producto")

                cargar(cursor, """
                    INSERT INTO dim_cliente (id_cliente_origen, nombre, email) VALUES %s
                    ON CONFLICT (id_cliente_origen) DO UPDATE
                    SET nombre = EXCLUDED.nombre, email = EXCLUDED.email""",
                    clientes, "dim_cliente")

                print("4) Verificación (filas en cada dimensión):")
                for tabla in ["dim_fecha", "dim_producto", "dim_cliente",
                              "dim_fuente", "dim_sentimiento", "dim_evento"]:
                    cursor.execute(f"SELECT COUNT(*) FROM {tabla}")
                    print(f"  {tabla:<16} = {cursor.fetchone()[0]}")
        print("Carga de dimensiones completada correctamente.")
    finally:
        conexion.close()


if __name__ == "__main__":      # solo se ejecuta si se corre este archivo directamente
    main()
