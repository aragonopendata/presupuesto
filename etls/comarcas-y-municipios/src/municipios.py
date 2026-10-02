#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Genera el fichero no_xbrl de los municipios de Aragón a partir de los XML de
Hacienda de un año.
"""

import argparse
import os

from utils.xml_hacienda import generar_csv, leer_directorio


def entidades_municipios(df_entidades):
    """
    Se queda con los ayuntamientos (código de Hacienda terminado en AA000) y les
    asigna el código de municipio de entidades.csv: provincia y municipio,
    p. ej. 02-50-297-AA000 → 50297.
    """
    partes = df_entidades['codigo'].str.split('-', n=3, expand=True).reindex(columns=range(4))
    df = df_entidades[partes[3] == 'AA000'].copy()
    df['CodigoEntidad'] = partes[1] + partes[2]
    return df


def procesar_municipios(year, input_dir=None, output_dir=None):
    input_dir = input_dir or os.path.join("data", "processed", year, "municipios")
    output_dir = output_dir or os.path.join("output", year)

    print(f"Procesando datos de municipios del año {year}")
    print(f"Directorio de entrada: {input_dir}")
    print(f"Directorio de salida: {output_dir}")
    if not os.path.exists(input_dir):
        raise SystemExit(f"Error: El directorio de entrada {input_dir} no existe.")

    df_presupuestos, df_ejecucion, df_entidades = leer_directorio(input_dir)
    if df_entidades.empty:
        raise SystemExit("Error: No se encontraron datos de entidades.")

    generar_csv(df_presupuestos, df_ejecucion, entidades_municipios(df_entidades),
                year, output_dir, "municipios", "no_xbrl_mun.csv")


def main():
    parser = argparse.ArgumentParser(description='Genera el fichero no_xbrl de los municipios de Aragón.')
    parser.add_argument('--year', required=True, help='Año de los datos')
    parser.add_argument('--input', default=None, help='Directorio de los XML (por defecto, data/processed/<año>/municipios)')
    parser.add_argument('--output', default=None, help='Directorio de salida (por defecto, output/<año>)')
    args = parser.parse_args()

    procesar_municipios(args.year, args.input, args.output)


if __name__ == "__main__":
    main()
