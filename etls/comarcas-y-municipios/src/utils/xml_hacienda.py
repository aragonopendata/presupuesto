# -*- coding: utf-8 -*-
"""
Lectura de los XML de Hacienda y generación de los ficheros no_xbrl que carga
el comando load_budget_data. Lo usan municipios.py y comarcas.py.
"""

import glob
import hashlib
import os
import xml.etree.ElementTree as ET
from datetime import datetime

import pandas as pd

ROMANOS = {1: "I", 2: "II", 3: "III", 4: "IV", 5: "V", 6: "VI", 7: "VII", 8: "VIII", 9: "IX"}

COLUMNAS_IMPORTES = [
    prefijo + romano
    for prefijo in ("", "G", "L", "LG")
    for romano in ROMANOS.values()
]

COLUMNAS = ["PRESU_ID", "iDente", "ANO"] + COLUMNAS_IMPORTES + ["nomcorp", "CodigoEntidad"]


def buscar_ficheros(input_dir):
    """
    Devuelve los XML de presupuestos, de ejecución y de entidades del directorio.

    Los ficheros con el mismo contenido que otro ya encontrado se descartan,
    porque sus importes se sumarían dos veces.
    """
    vistos = {}
    unicos = []
    for ruta in sorted(glob.glob(os.path.join(input_dir, "*.xml"))):
        with open(ruta, "rb") as f:
            md5 = hashlib.md5(f.read()).hexdigest()
        if md5 in vistos:
            print(f"Aviso: {ruta} tiene el mismo contenido que {vistos[md5]}; se descarta.")
            continue
        vistos[md5] = ruta
        unicos.append(ruta)

    def empiezan_por(*prefijos):
        return [r for r in unicos if os.path.basename(r).startswith(prefijos)]

    presupuestos = empiezan_por("presupuestos")
    ejecucion = empiezan_por("trimestrales", "liquidaciones")
    entidades = presupuestos + empiezan_por("entidades") + ejecucion
    return presupuestos, ejecucion, entidades


def leer_presupuestos(root, path):
    """Extrae los importes del elemento Economica de un XML de presupuestos."""
    datos = []
    root_economica = root.find('Economica')
    if root_economica is None:
        print(f"Advertencia: No se encontró el elemento 'Economica' en {path}")
        return datos

    for economica in root_economica:
        try:
            datos.append({
                'iDente': economica.findtext('iDente'),
                'capitulo': int(economica.findtext('capitulo')),
                'importe': float(economica.findtext('importe')),
                'tipReig': economica.findtext('tipReig')
            })
        except (TypeError, ValueError) as e:
            print(f"Error al procesar fila en {path}: {e}")
    return datos


def leer_ejecucion(root, path):
    """
    Extrae la ejecución (importe3) del elemento Economica de un XML trimestral o de liquidación.

    Devuelve todas las filas con su trimestre; leer_directorio se queda después
    con el último trimestre de cada entidad.
    """
    datos = []
    root_economica = root.find('Economica')
    if root_economica is None:
        print(f"Advertencia: No se encontró el elemento 'Economica' en {path}")
        return datos

    for economica in root_economica:
        try:
            trimestre = int(economica.findtext('trimestre'))
        except (TypeError, ValueError):
            continue
        try:
            datos.append({
                'iDente': economica.findtext('iDente'),
                'trimestre': trimestre,
                'capitulo': int(economica.findtext('capitulo')),
                'importe': float(economica.findtext('importe3')),
                'tipReig': economica.findtext('tipReig')
            })
        except (TypeError, ValueError) as e:
            print(f"Error al procesar fila en {path}: {e}")

    if not datos:
        print(f"Advertencia: No se encontraron trimestres en {path}")
    else:
        trimestres = sorted({d['trimestre'] for d in datos})
        print(f"  Trimestres en el fichero: {trimestres}")
    return datos


def leer_entidades(root, path):
    """
    Extrae las entidades del elemento Entidades de un XML. Solo avisa si falta en
    un fichero entidades*: los XML convertidos de .mdb traen las entidades aparte.
    """
    datos = []
    root_entidades = root.find('Entidades')
    if root_entidades is None:
        if os.path.basename(path).startswith("entidades"):
            print(f"Advertencia: No se encontró el elemento 'Entidades' en {path}")
        return datos

    for entidad in root_entidades:
        datos.append({
            'iDente': entidad.findtext('iDente'),
            'codigo': entidad.findtext('codigo'),
            'nomcorp': entidad.findtext('nomcorp')
        })
    return datos


def leer_directorio(input_dir):
    """
    Lee todos los XML del directorio y devuelve tres DataFrames: presupuestos,
    ejecución (solo el último trimestre de cada entidad) y entidades.
    """
    presupuestos_xml, ejecucion_xml, entidades_xml = buscar_ficheros(input_dir)
    print(f"Archivos de presupuestos encontrados: {len(presupuestos_xml)}")
    print(f"Archivos de ejecución encontrados: {len(ejecucion_xml)}")

    presupuestos, ejecucion, entidades = [], [], []
    for path in entidades_xml:
        root = ET.parse(path).getroot()
        if path in presupuestos_xml:
            print(f"Procesando archivo de presupuestos: {path}")
            presupuestos.extend(leer_presupuestos(root, path))
        elif path in ejecucion_xml:
            print(f"Procesando archivo de ejecución: {path}")
            ejecucion.extend(leer_ejecucion(root, path))
        entidades.extend(leer_entidades(root, path))

    df_ejecucion = pd.DataFrame(ejecucion)
    if not df_ejecucion.empty:
        ultimo = df_ejecucion.groupby('iDente')['trimestre'].transform('max')
        df_ejecucion = df_ejecucion[df_ejecucion['trimestre'] == ultimo]

    return pd.DataFrame(presupuestos), df_ejecucion, pd.DataFrame(entidades)


def generar_csv(df_presupuestos, df_ejecucion, df_entidades, year, output_dir, prefijo, nombre_fijo):
    """
    Genera el fichero no_xbrl: una línea por entidad con el presupuesto y la
    ejecución de ingresos y gastos por capítulo (41 columnas, separador ';',
    coma decimal y sin cabecera).

    df_entidades tiene que traer las columnas iDente, nomcorp y CodigoEntidad,
    y solo las entidades que se cargan.
    """
    if df_presupuestos.empty and df_ejecucion.empty:
        raise SystemExit("Error: No hay datos de presupuestos ni de ejecución para procesar.")
    if df_presupuestos.empty:
        print(f"Aviso: no hay datos de presupuestos. Al cargar el fichero, las entidades se quedarán sin presupuesto de {year}.")
    if df_ejecucion.empty:
        print(f"Aviso: no hay datos de ejecución. Al cargar el fichero, las entidades se quedarán sin ejecución de {year}.")

    # Prefijo de columna: I = presupuesto de ingresos, G = de gastos, L y LG = ejecución
    partes = []
    if not df_presupuestos.empty:
        partes.append(df_presupuestos.assign(prefijo=df_presupuestos['tipReig'].map({"I": "", "G": "G"})))
    if not df_ejecucion.empty:
        partes.append(df_ejecucion.assign(prefijo=df_ejecucion['tipReig'].map({"I": "L", "G": "LG"})))
    df_importes = pd.concat(partes, axis=0)
    df_importes['Combinada'] = df_importes['prefijo'] + df_importes['capitulo'].map(ROMANOS)

    df_entidades = df_entidades.drop_duplicates(subset=['iDente'], keep='first')
    df_combinado = pd.merge(df_importes, df_entidades[['iDente', 'nomcorp', 'CodigoEntidad']], on='iDente', how='inner')

    if 'trimestre' in df_combinado:
        avisar_trimestres(df_combinado)

    df_pivotado = df_combinado.pivot_table(
        index=['iDente', 'nomcorp', 'CodigoEntidad'], columns='Combinada', values='importe', aggfunc='sum'
    ).reset_index()
    df_pivotado['PRESU_ID'] = "0"
    df_pivotado['ANO'] = year
    df_pivotado = df_pivotado.reindex(columns=COLUMNAS)
    df_pivotado[COLUMNAS_IMPORTES] = df_pivotado[COLUMNAS_IMPORTES].round(2)

    os.makedirs(output_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    for nombre in (f"{prefijo}_{year}_{timestamp}.csv", nombre_fijo):
        output_file = os.path.join(output_dir, nombre)
        df_pivotado.to_csv(output_file, sep=";", decimal=",", index=False, header=False)
        print(f"Archivo CSV generado: {output_file}")
    print(f"Entidades en el fichero: {len(df_pivotado)}")


def avisar_trimestres(df_combinado):
    """Avisa de las entidades cuya ejecución llega a un trimestre anterior al más alto del año."""
    trimestres = df_combinado.dropna(subset=['trimestre']).groupby(['iDente', 'nomcorp'])['trimestre'].max()
    if trimestres.empty:
        return
    maximo = int(trimestres.max())
    retrasadas = trimestres[trimestres < maximo]
    print(f"Trimestre de ejecución más alto: {maximo} (100 = liquidación anual)")
    if not retrasadas.empty:
        lista = ", ".join(f"{nombre} ({int(t)})" for (_, nombre), t in retrasadas.sort_values().items())
        print(f"Aviso: {len(retrasadas)} entidades llegan a un trimestre anterior; se usa el último que han enviado: {lista}")
