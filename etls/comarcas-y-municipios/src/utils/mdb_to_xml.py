#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Convierte los ficheros .mdb (Microsoft Access) de Hacienda en los XML que leen
municipios.py y comarcas.py. Necesita mdbtools.

Por cada .mdb escribe en data/processed/<año>/<tipo>/ un XML con la tabla
Economica (presupuestos_* o liquidaciones_*, según el nombre del .mdb) y otro
con la tabla Entidades. Los XML se nombran a partir del .mdb, así que al
volver a convertir un fichero se sobrescriben.
"""

import argparse
import csv
import glob
import io
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

TIPOS = ("municipios", "comarcas")


def ejecutar_mdbtools(args):
    try:
        return subprocess.run(args, capture_output=True, text=True, check=True).stdout
    except FileNotFoundError:
        sys.exit("Error: mdb-tools no está instalado. Instala con: sudo apt-get install mdbtools")
    except subprocess.CalledProcessError as e:
        sys.exit(f"Error al ejecutar {' '.join(args)}: {e.stderr.strip()}")


def exportar_tabla(mdb_path, tabla):
    """
    Exporta una tabla con mdb-export. Los importes se redondean a dos decimales y
    los demás campos numéricos enteros se escriben sin decimales.
    """
    filas = []
    for row in csv.DictReader(io.StringIO(ejecutar_mdbtools(['mdb-export', mdb_path, tabla]))):
        fila = {}
        for key, value in row.items():
            if value:
                try:
                    numero = float(value)
                    if 'importe' not in key.lower() and numero == int(numero):
                        value = str(int(numero))
                    else:
                        value = str(round(numero, 2))
                except (ValueError, OverflowError):
                    pass
            fila[key] = value
        filas.append(fila)
    return filas


def leer_mdb(mdb_path):
    """Devuelve las filas de las tablas Economica y Entidades del fichero."""
    tablas = ejecutar_mdbtools(['mdb-tables', '-1', mdb_path]).splitlines()
    faltan = [t for t in ('Economica', 'Entidades') if t not in tablas]
    if faltan:
        sys.exit(f"Error: {mdb_path} no tiene la tabla {', '.join(faltan)}.")
    return exportar_tabla(mdb_path, 'Economica'), exportar_tabla(mdb_path, 'Entidades')


def escribir_xml(filas, ruta, raiz, contenedor, etiqueta):
    root = ET.Element(raiz)
    grupo = ET.SubElement(root, contenedor)
    for fila in filas:
        item = ET.SubElement(grupo, etiqueta)
        for campo, valor in fila.items():
            if valor is not None:
                ET.SubElement(item, campo).text = str(valor)
    ET.indent(root)
    ET.ElementTree(root).write(ruta, encoding='utf-8', xml_declaration=True)
    print(f"  Archivo XML creado: {ruta} ({len(filas)} registros)")


def convertir(mdb_path, output_dir, year):
    """Convierte un .mdb en un XML de presupuestos o de liquidaciones y otro de entidades."""
    print(f"Procesando {mdb_path}")
    economica, entidades = leer_mdb(mdb_path)

    nombre = os.path.splitext(os.path.basename(mdb_path))[0]
    sufijo = re.sub(r'^(PRESUPUESTOS|LIQUIDACIONES)_\d{4}_', '', nombre, flags=re.IGNORECASE)
    if 'PRESUPUESTO' in nombre.upper():
        tipo, raiz = 'presupuestos', 'Presupuestos'
    else:
        tipo, raiz = 'liquidaciones', 'Liquidaciones'

    os.makedirs(output_dir, exist_ok=True)
    escribir_xml(economica, os.path.join(output_dir, f"{tipo}_{year}_{sufijo}.xml"), raiz, 'Economica', 'Economica')
    escribir_xml(entidades, os.path.join(output_dir, f"entidades_{year}_{sufijo}.xml"), 'Entidades', 'Entidades', 'Entidad')


def main():
    parser = argparse.ArgumentParser(
        description='Convierte los ficheros .mdb de Hacienda en XML. Con --year convierte todos los de '
                    'data/raw/<año>/{municipios,comarcas}/; con --mdb y --tipo, solo uno.')
    parser.add_argument('--year', help='Año de los datos')
    parser.add_argument('--mdb', help='Convierte solo este fichero .mdb')
    parser.add_argument('--tipo', choices=TIPOS, help='Tipo de entidad (obligatorio con --mdb)')
    parser.add_argument('--output', help='Directorio de salida, solo con --mdb (por defecto, data/processed/<año>/<tipo>)')
    args = parser.parse_args()

    if args.mdb:
        if not args.tipo:
            parser.error('--mdb necesita --tipo')
        if not os.path.exists(args.mdb):
            sys.exit(f"Error: El archivo {args.mdb} no existe.")
        year = args.year
        if not year:
            encontrado = re.search(r'_(\d{4})_', os.path.basename(args.mdb))
            if not encontrado:
                parser.error('no se puede sacar el año del nombre del fichero; indícalo con --year')
            year = encontrado.group(1)
        convertir(args.mdb, args.output or os.path.join("data", "processed", year, args.tipo), year)
        return

    if not args.year:
        parser.error('indica --year, o --mdb y --tipo')
    if args.output:
        parser.error('--output solo se puede usar con --mdb')

    print(f"Procesando todos los archivos .mdb del año {args.year}...")
    for tipo in ([args.tipo] if args.tipo else TIPOS):
        raw_dir = os.path.join("data", "raw", args.year, tipo)
        ficheros = sorted(f for f in glob.glob(os.path.join(raw_dir, "*")) if f.lower().endswith('.mdb'))
        if not ficheros:
            print(f"No hay archivos .mdb en {raw_dir}")
            continue
        for mdb_path in ficheros:
            convertir(mdb_path, os.path.join("data", "processed", args.year, tipo), args.year)


if __name__ == "__main__":
    main()
