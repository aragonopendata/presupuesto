#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Genera el fichero no_xbrl de las comarcas de Aragón a partir de los XML de
Hacienda de un año.
"""

import argparse
import os

import pandas as pd

from utils.xml_hacienda import generar_csv, leer_directorio


def entidades_comarcas(df_entidades, reference_file):
    """
    Se queda con las comarcas (código de Hacienda con RR000) y les asigna el
    código de comarca de entidades.csv según reference_data/ReferenciaComarcas.csv.
    """
    try:
        df_referencia = pd.read_csv(reference_file, sep=';', encoding='utf-8-sig', dtype=str)
    except Exception as e:
        raise SystemExit(f"Error al cargar la tabla de referencia: {e}")
    codigos = dict(zip(df_referencia['codigoXML'], df_referencia['codigoCom']))

    df = df_entidades[df_entidades['codigo'].fillna('').str.contains('RR000')].copy()
    df['CodigoEntidad'] = df['codigo'].map(codigos).fillna(df['codigo'])

    sin_codigo = df.loc[~df['codigo'].isin(codigos), ['codigo', 'nomcorp']].drop_duplicates()
    for codigo, nombre in sin_codigo.itertuples(index=False):
        print(f"Aviso: la comarca {nombre} ({codigo}) no está en {reference_file}; "
              "sale con el código de Hacienda y no se podrá cargar.")
    return df


def procesar_comarcas(year, input_dir=None, output_dir=None, reference_file=None):
    input_dir = input_dir or os.path.join("data", "processed", year, "comarcas")
    output_dir = output_dir or os.path.join("output", year)
    reference_file = reference_file or os.path.join("reference_data", "ReferenciaComarcas.csv")

    print(f"Procesando datos de comarcas del año {year}")
    print(f"Directorio de entrada: {input_dir}")
    print(f"Directorio de salida: {output_dir}")
    print(f"Archivo de referencia: {reference_file}")
    if not os.path.exists(input_dir):
        raise SystemExit(f"Error: El directorio de entrada {input_dir} no existe.")

    df_presupuestos, df_ejecucion, df_entidades = leer_directorio(input_dir)
    if df_entidades.empty:
        raise SystemExit("Error: No se encontraron datos de entidades.")

    generar_csv(df_presupuestos, df_ejecucion, entidades_comarcas(df_entidades, reference_file),
                year, output_dir, "comarcas", "no_xbrl_com.csv")


def main():
    parser = argparse.ArgumentParser(description='Genera el fichero no_xbrl de las comarcas de Aragón.')
    parser.add_argument('--year', required=True, help='Año de los datos')
    parser.add_argument('--input', default=None, help='Directorio de los XML (por defecto, data/processed/<año>/comarcas)')
    parser.add_argument('--output', default=None, help='Directorio de salida (por defecto, output/<año>)')
    parser.add_argument('--reference', default=None,
                        help='Tabla de códigos de comarca (por defecto, reference_data/ReferenciaComarcas.csv)')
    args = parser.parse_args()

    procesar_comarcas(args.year, args.input, args.output, args.reference)


if __name__ == "__main__":
    main()
