"""
Proyecto : Sistema de Análisis de Opiniones de Clientes
Script   : cargar_facts.py
Autor    : Jhostin Raposo Chala (20241523)
Materia  : Electiva 1 - Prof. Francis Ramírez

Carga la tabla de hechos fact_opinion del Data Warehouse "opiniones_dw".
Fuentes (carpeta data/):
  - surveys_part1.csv    -> encuestas internas
  - web_reviews.csv      -> reseñas web
  - social_comments.csv  -> comentarios de redes sociales

Antes de cargar se garantiza que SOLO entre lo necesario:
  1. Solo se toman las columnas que usa la tabla de hechos.
  2. Se descartan filas con datos inválidos (fecha, puntaje, plataforma...).
  3. Se descartan filas cuyo cliente o producto no existe en las dimensiones.
  4. Se descartan duplicados dentro del mismo archivo.
  5. Carga incremental: no se vuelve a cargar lo que ya está en fact_opinion.
Las filas descartadas se guardan con su motivo en rechazados/rechazados_facts.csv.

Requisito: haber ejecutado antes cargar_dimensiones.py.
"""

# --- Importaciones ---
import csv                              # módulo: leer y escribir CSV
import os                               # módulo: variables de entorno
import sys                              # módulo: salir del programa
import unicodedata                      # módulo: quitar tildes al comparar textos
from collections import Counter         # clase: cuenta motivos de rechazo
from datetime import datetime           # clase: validar fechas
from getpass import getpass             # función: pedir contraseña sin mostrarla
from pathlib import Path                # clase: rutas de archivos

import psycopg2                         # librería externa: conector Python -> PostgreSQL
from psycopg2.extras import execute_values   # función: INSERT masivo

# --- Constantes ---
RAIZ = Path(__file__).resolve().parent.parent
CARPETA_DATOS = RAIZ / "data"
CARPETA_RECHAZOS = RAIZ / "rechazados"

DB_CONFIG = {
    "host": os.getenv("DW_HOST", "localhost"),
    "port": os.getenv("DW_PORT", "5432"),
    "dbname": os.getenv("DW_DB", "opiniones_dw"),
    "user": os.getenv("DW_USER", "postgres"),
    "password": os.getenv("DW_PASSWORD"),
}

# Claves de dim_sentimiento (cargadas por cargar_dimensiones.py)
SENTIMIENTO = {"Positiva": 1, "Neutra": 2, "Negativa": 3}   # diccionario: texto -> sk_sentimiento

# Palabras clave para clasificar comentarios de redes sociales (no traen puntaje)
PALABRAS_POSITIVAS = ["excelente", "bueno", "buena", "encanta", "encanto", "perfecto",
                      "recomiendo", "genial", "feliz", "satisfecho", "rapido", "calidad excelente",
                      "me gusta", "increible", "super"]
PALABRAS_NEGATIVAS = ["malo", "mala", "pesimo", "terrible", "no lo recomiendo", "no recomiendo",
                      "defectuoso", "roto", "tarde", "decepcion", "horrible", "nunca", "no funciona",
                      "devolver", "queja", "peor"]


class FilaInvalida(Exception):
    """Clase de excepción: se lanza cuando una fila no se debe cargar."""


# ===================== EXTRACCIÓN =====================

def leer_csv(nombre_archivo):
    """Función: devuelve una lista de diccionarios, uno por fila."""
    ruta = CARPETA_DATOS / nombre_archivo
    if not ruta.exists():
        sys.exit(f"[ERROR] No se encontró {ruta}. Copia el archivo en la carpeta data/.")
    with open(ruta, encoding="utf-8-sig", newline="") as archivo:
        return list(csv.DictReader(archivo))


def leer_dimensiones(cursor):
    """Función: trae de la base las claves sustitutas para buscar rápido (lookups)."""
    cursor.execute("SELECT id_producto_origen, sk_producto FROM dim_producto")
    productos = dict(cursor.fetchall())                    # {id_origen: sk_producto}

    cursor.execute("SELECT id_cliente_origen, sk_cliente FROM dim_cliente "
                   "WHERE id_cliente_origen IS NOT NULL")
    clientes = dict(cursor.fetchall())                     # {id_origen: sk_cliente}

    cursor.execute("SELECT canal, plataforma, sk_fuente FROM dim_fuente")
    fuentes = {(c, p): sk for c, p, sk in cursor.fetchall()}   # {(canal, plataforma): sk}

    cursor.execute("SELECT sk_fecha FROM dim_fecha")
    fechas = {fila[0] for fila in cursor.fetchall()}       # conjunto de claves AAAAMMDD

    cursor.execute("SELECT sk_fuente, id_opinion_origen FROM fact_opinion")
    ya_cargadas = set(cursor.fetchall())                   # conjunto de (sk_fuente, id_origen)

    if not productos or not clientes or not fuentes or not fechas:
        sys.exit("[ERROR] Las dimensiones están vacías. Ejecuta primero cargar_dimensiones.py.")
    return productos, clientes, fuentes, fechas, ya_cargadas


# ===================== TRANSFORMACIÓN =====================

def texto(fila, columna, obligatorio=True):
    """Función: limpia espacios; si es obligatorio y viene vacío, rechaza la fila."""
    valor = (fila.get(columna) or "").strip()
    if obligatorio and not valor:
        raise FilaInvalida(f"{columna} vacío")
    return valor or None


def a_id(valor, prefijo, columna):
    """Función: convierte 'C007', 'P012' o '7' en el entero 7."""
    valor = valor.upper()
    if valor.startswith(prefijo):
        valor = valor[len(prefijo):]                 # quita la letra del inicio (slicing)
    if not valor.isdigit():
        raise FilaInvalida(f"{columna} con formato inválido")
    return int(valor)


def a_sk_fecha(valor, dims):
    """Función: '2025-07-15' -> 20250715, y verifica que exista en dim_fecha."""
    try:
        fecha = datetime.strptime(valor[:10], "%Y-%m-%d")    # [:10] ignora la hora si viene
    except ValueError:
        raise FilaInvalida("Fecha con formato inválido")
    sk = int(fecha.strftime("%Y%m%d"))
    if sk not in dims["fechas"]:
        raise FilaInvalida("Fecha fuera del rango de dim_fecha")
    return sk


def buscar(diccionario, clave, nombre):
    """Función: busca la clave sustituta; si no existe, la fila se rechaza."""
    if clave not in diccionario:
        raise FilaInvalida(f"{nombre} no existe en la dimensión")
    return diccionario[clave]


def puntaje_valido(valor, columna):
    """Función: verifica que el puntaje sea un entero de 1 a 5."""
    if not valor.isdigit() or not 1 <= int(valor) <= 5:
        raise FilaInvalida(f"{columna} fuera de 1-5")
    return int(valor)


def sentimiento_por_puntaje(puntaje):
    """Función: 4-5 positiva, 3 neutra, 1-2 negativa."""
    if puntaje >= 4:
        return SENTIMIENTO["Positiva"]
    if puntaje == 3:
        return SENTIMIENTO["Neutra"]
    return SENTIMIENTO["Negativa"]


def sin_tildes(valor):
    """Función: 'Pésimo' -> 'pesimo' para comparar palabras."""
    normal = unicodedata.normalize("NFD", valor.lower())
    return "".join(c for c in normal if unicodedata.category(c) != "Mn")


def sentimiento_por_texto(comentario):
    """Función: clasificación básica por palabras clave (comentarios sociales)."""
    limpio = sin_tildes(comentario)
    positivas = sum(1 for p in PALABRAS_POSITIVAS if p in limpio)
    negativas = sum(1 for p in PALABRAS_NEGATIVAS if p in limpio)
    if negativas > positivas:
        return SENTIMIENTO["Negativa"]
    if positivas > negativas:
        return SENTIMIENTO["Positiva"]
    return SENTIMIENTO["Neutra"]


def hecho(sk_fecha, sk_producto, sk_cliente, sk_fuente, sk_sent, id_origen, comentario, puntaje):
    """Función: arma la tupla con el orden de columnas de fact_opinion."""
    es_satisfecho = 1 if puntaje is not None and puntaje >= 4 else 0
    return (sk_fecha, sk_producto, sk_cliente, sk_fuente, sk_sent, 0,   # 0 = "Sin evento"
            id_origen, comentario, puntaje, es_satisfecho, 1)          # cantidad = 1


def t_encuesta(fila, dims):
    """Función: transforma una fila de surveys_part1.csv."""
    id_origen = str(a_id(texto(fila, "IdOpinion"), "", "IdOpinion"))
    sk_fuente = dims["fuentes"][("Encuesta", "Interna")]
    sk_cliente = buscar(dims["clientes"], a_id(texto(fila, "IdCliente"), "C", "IdCliente"), "Cliente")
    sk_producto = buscar(dims["productos"], a_id(texto(fila, "IdProducto"), "P", "IdProducto"), "Producto")
    sk_fecha = a_sk_fecha(texto(fila, "Fecha"), dims)
    puntaje = puntaje_valido(texto(fila, "PuntajeSatisfacción"), "PuntajeSatisfacción")
    clasificacion = texto(fila, "Clasificación").capitalize()
    if clasificacion not in SENTIMIENTO:
        raise FilaInvalida("Clasificación no válida")
    return sk_fuente, id_origen, hecho(sk_fecha, sk_producto, sk_cliente, sk_fuente,
                                       SENTIMIENTO[clasificacion], id_origen,
                                       texto(fila, "Comentario", False), puntaje)


def t_resena(fila, dims):
    """Función: transforma una fila de web_reviews.csv (sentimiento según el rating)."""
    id_origen = texto(fila, "IdReview").upper()
    sk_fuente = dims["fuentes"][("Reseña Web", "Sitio Web")]
    sk_cliente = buscar(dims["clientes"], a_id(texto(fila, "IdCliente"), "C", "IdCliente"), "Cliente")
    sk_producto = buscar(dims["productos"], a_id(texto(fila, "IdProducto"), "P", "IdProducto"), "Producto")
    sk_fecha = a_sk_fecha(texto(fila, "Fecha"), dims)
    rating = puntaje_valido(texto(fila, "Rating"), "Rating")
    return sk_fuente, id_origen, hecho(sk_fecha, sk_producto, sk_cliente, sk_fuente,
                                       sentimiento_por_puntaje(rating), id_origen,
                                       texto(fila, "Comentario"), rating)


def t_social(fila, dims):
    """Función: transforma una fila de social_comments.csv (cliente opcional, sin puntaje)."""
    id_origen = texto(fila, "IdComment").upper()
    plataforma = texto(fila, "Fuente").title()                 # 'facebook' -> 'Facebook'
    sk_fuente = buscar(dims["fuentes"], ("Red Social", plataforma), "Plataforma")
    cliente_txt = texto(fila, "IdCliente", obligatorio=False)
    sk_cliente = (buscar(dims["clientes"], a_id(cliente_txt, "C", "IdCliente"), "Cliente")
                  if cliente_txt else 0)                        # 0 = "Anónimo"
    sk_producto = buscar(dims["productos"], a_id(texto(fila, "IdProducto"), "P", "IdProducto"), "Producto")
    sk_fecha = a_sk_fecha(texto(fila, "Fecha"), dims)
    comentario = texto(fila, "Comentario")
    return sk_fuente, id_origen, hecho(sk_fecha, sk_producto, sk_cliente, sk_fuente,
                                       sentimiento_por_texto(comentario), id_origen,
                                       comentario, None)        # redes: puntaje NULL


def procesar(nombre_archivo, transformar, dims, rechazos):
    """Función: aplica los filtros a un archivo y devuelve solo las filas a cargar."""
    filas = leer_csv(nombre_archivo)
    nuevas, vistas = [], set()
    resumen = {"leidas": len(filas), "ya_cargadas": 0, "rechazadas": 0}
    for numero, fila in enumerate(filas, start=2):              # línea 1 = encabezado
        try:
            sk_fuente, id_origen, tupla = transformar(fila, dims)
            clave = (sk_fuente, id_origen)                       # tupla: clave única del hecho
            if clave in vistas:
                raise FilaInvalida("Duplicado dentro del archivo")
            vistas.add(clave)
            if clave in dims["ya_cargadas"]:
                resumen["ya_cargadas"] += 1                      # incremental: se salta
                continue
            nuevas.append(tupla)
        except FilaInvalida as error:
            resumen["rechazadas"] += 1
            rechazos.append((nombre_archivo, numero, str(error)))
    resumen["a_cargar"] = len(nuevas)
    return nuevas, resumen


def guardar_rechazos(rechazos):
    """Función: escribe las filas descartadas con su motivo."""
    CARPETA_RECHAZOS.mkdir(exist_ok=True)
    with open(CARPETA_RECHAZOS / "rechazados_facts.csv", "w", encoding="utf-8", newline="") as f:
        escritor = csv.writer(f)
        escritor.writerow(["archivo", "linea", "motivo"])
        escritor.writerows(rechazos)


# ===================== CARGA =====================

def main():
    """Función principal: extrae, filtra, transforma y carga fact_opinion."""
    if not DB_CONFIG["password"]:
        DB_CONFIG["password"] = getpass("Contraseña de PostgreSQL: ")

    print(f"1) Conectando a {DB_CONFIG['dbname']} en {DB_CONFIG['host']}...")
    conexion = psycopg2.connect(**DB_CONFIG)
    try:
        with conexion:                                      # COMMIT si todo sale bien; ROLLBACK si falla
            with conexion.cursor() as cursor:
                print("2) Leyendo claves de las dimensiones...")
                productos, clientes, fuentes, fechas, ya_cargadas = leer_dimensiones(cursor)
                dims = {"productos": productos, "clientes": clientes, "fuentes": fuentes,
                        "fechas": fechas, "ya_cargadas": ya_cargadas}

                print("3) Extrayendo y filtrando las fuentes:")
                rechazos, total = [], []
                for archivo, funcion in [("surveys_part1.csv", t_encuesta),
                                         ("web_reviews.csv", t_resena),
                                         ("social_comments.csv", t_social)]:
                    nuevas, r = procesar(archivo, funcion, dims, rechazos)
                    total.extend(nuevas)
                    print(f"  {archivo:<20} leídas {r['leidas']:>4} | ya cargadas {r['ya_cargadas']:>4}"
                          f" | rechazadas {r['rechazadas']:>4} | a cargar {r['a_cargar']:>4}")

                print("4) Cargando fact_opinion...")
                cursor.execute("SELECT COUNT(*) FROM fact_opinion")
                antes = cursor.fetchone()[0]
                execute_values(cursor, """
                    INSERT INTO fact_opinion (sk_fecha, sk_producto, sk_cliente, sk_fuente,
                        sk_sentimiento, sk_evento, id_opinion_origen, comentario, puntaje,
                        es_satisfecho, cantidad)
                    VALUES %s
                    ON CONFLICT (sk_fuente, id_opinion_origen) DO NOTHING""", total) if total else None
                cursor.execute("SELECT COUNT(*) FROM fact_opinion")
                despues = cursor.fetchone()[0]
                print(f"  Filas insertadas: {despues - antes} (total en fact_opinion: {despues})")

                guardar_rechazos(rechazos)
                print("5) Motivos de rechazo:")
                for motivo, cantidad in Counter(m for _, _, m in rechazos).most_common():
                    print(f"  {cantidad:>4}  {motivo}")

                print("6) Verificación (opiniones por canal en fact_opinion):")
                cursor.execute("""
                    SELECT f.canal, f.plataforma, COUNT(*)
                    FROM fact_opinion h JOIN dim_fuente f ON f.sk_fuente = h.sk_fuente
                    GROUP BY f.canal, f.plataforma ORDER BY f.canal, f.plataforma""")
                for canal, plataforma, cantidad in cursor.fetchall():
                    print(f"  {canal:<11} {plataforma:<10} = {cantidad}")
        print("Carga de facts completada correctamente.")
    finally:
        conexion.close()


if __name__ == "__main__":
    main()
