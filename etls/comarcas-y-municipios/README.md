# ETL de comarcas y municipios

Convierte los ficheros de presupuestos y de ejecución que publica el Ministerio de Hacienda para las entidades locales de Aragón en los ficheros `no_xbrl.csv` que carga Presupuestos de Aragón con `load_budget_data`. Hay un fichero por nivel y año: `no_xbrl_mun.csv` para los municipios y `no_xbrl_com.csv` para las comarcas.

Son scripts de Python que se ejecutan a mano en un equipo de trabajo, no en los servidores. La preparación de la carga y la carga en sí están en el manual de administración (apartado 1.3).

## Requisitos

- Python 3.9 o posterior.
- `pandas` (`requirements.txt`).
- `mdbtools`, solo para convertir ficheros `.mdb` (`sudo apt-get install mdbtools`).

## Instalación

```bash
cd etls/comarcas-y-municipios
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Los scripts se lanzan **desde este directorio**, porque las rutas por defecto son relativas a él.

## Estructura

```
etls/comarcas-y-municipios/
├── src/
│   ├── municipios.py                genera output/<año>/no_xbrl_mun.csv
│   ├── comarcas.py                  genera output/<año>/no_xbrl_com.csv
│   └── utils/
│       ├── xml_hacienda.py          lectura de los XML y generación del CSV (común)
│       └── mdb_to_xml.py            convierte los .mdb en XML
├── reference_data/
│   └── ReferenciaComarcas.csv       código de Hacienda de cada comarca → código de entidades.csv
├── data/                            (no se sube al repositorio)
│   ├── raw/<año>/{municipios,comarcas}/         ficheros .mdb descargados
│   └── processed/<año>/{municipios,comarcas}/   ficheros XML descargados o convertidos
└── output/<año>/                    (no se sube al repositorio) ficheros generados
```

`data/` y `output/` están en `.gitignore`. Se crean en el equipo de trabajo con los ficheros de cada carga.

## Ficheros de entrada

Los XML de un año y un nivel se dejan en `data/processed/<año>/<municipios|comarcas>/`. El nombre tiene que empezar por el tipo de fichero:

| Prefijo | Contenido | Importe que se usa |
|---|---|---|
| `presupuestos*` | Presupuesto del año | `importe` |
| `trimestrales*` | Ejecución trimestral | `importe3` |
| `liquidaciones*` | Liquidación del año (trimestre `100`) | `importe3` |
| `entidades*` | Solo entidades (los genera `mdb_to_xml.py`) | — |

Las entidades se leen de todos los ficheros. Si Hacienda entrega el año en `.mdb`, se dejan en `data/raw/<año>/<municipios|comarcas>/` y se convierten antes con `mdb_to_xml.py`. El tipo (presupuesto o liquidación) se saca del nombre del `.mdb`: si contiene `PRESUPUESTO`, es presupuesto.

## Uso

```bash
python src/utils/mdb_to_xml.py --year <año>      # solo si hay ficheros .mdb
python src/municipios.py --year <año>
python src/comarcas.py --year <año>
```

Opciones:

| Script | Opción | Por defecto |
|---|---|---|
| `municipios.py`, `comarcas.py` | `--year <año>` (obligatoria) | — |
| | `--input <directorio>` | `data/processed/<año>/<nivel>` |
| | `--output <directorio>` | `output/<año>` |
| `comarcas.py` | `--reference <fichero>` | `reference_data/ReferenciaComarcas.csv` |
| `mdb_to_xml.py` | `--year <año>`: convierte todos los `.mdb` de `data/raw/<año>/` | — |
| | `--tipo <municipios\|comarcas>`: limita la conversión a un nivel | los dos |
| | `--mdb <fichero> --tipo <nivel>`: convierte un solo fichero | — |
| | `--output <directorio>`, solo con `--mdb` | `data/processed/<año>/<tipo>` |

Con `--mdb`, el año se toma de `--year` o, si no se indica, del nombre del fichero (`…_<año>_…`).

Cada `.mdb` se convierte en dos XML que llevan el nombre del fichero de origen: `<presupuestos|liquidaciones>_<año>_<origen>.xml` y `entidades_<año>_<origen>.xml`, donde `<origen>` es el nombre del `.mdb` sin el tipo, el año ni la extensión. Si se vuelve a convertir, los XML se sobrescriben.

## Cómo se calcula

- **Municipios:** solo los ayuntamientos (código de Hacienda terminado en `AA000`). El código de `entidades.csv` es la provincia más el municipio del código de Hacienda: `02-<provincia>-<municipio>-AA000` → `<provincia><municipio>`.
- **Comarcas:** solo las entidades con `RR000` en el código. El código de `entidades.csv` sale de `ReferenciaComarcas.csv`.
- **Ejecución:** de cada entidad se toma el **último trimestre que ha enviado**, aunque otras entidades del mismo año lleguen a uno posterior. La liquidación anual (`100`) va por delante de los trimestres. El script avisa de las entidades que van retrasadas.
- Los importes de todos los ficheros se **suman** por entidad y capítulo, y se redondean a dos decimales.
- Los ficheros con el mismo contenido que otro del directorio se descartan, con un aviso.
- La columna del año es la de `--year`, sea cual sea el año de los XML.

## Precauciones

- Un mismo dato descargado dos veces en ficheros distintos (por ejemplo, el presupuesto de una provincia bajado en dos fechas) se suma dos veces. Antes de cada carga se retiran los ficheros de descargas anteriores.
- Un fichero sin ejecución o sin presupuesto **borra la parte que falta** al cargarlo. El script lo avisa: el fichero se genera siempre con todos los XML del año.
- Una comarca que no está en `ReferenciaComarcas.csv` sale con el código de Hacienda y la carga falla. El script lo avisa: se añade la comarca a la tabla y se vuelve a generar.

## Salida

En `output/<año>/` se escriben dos copias iguales: `<nivel>_<año>_<fecha>.csv` y `no_xbrl_mun.csv` o `no_xbrl_com.csv`, que es el que se copia al servidor como `no_xbrl.csv`.

Formato: separador `;`, coma decimal, sin cabecera, una línea por entidad y 41 columnas. Una celda vacía es «sin dato».

| Columnas | Contenido |
|---|---|
| 1 | `0` (identificador de presupuesto, no se usa) |
| 2 | Identificador de la entidad en Hacienda (`iDente`) |
| 3 | Año |
| 4–12 | Presupuesto de ingresos, capítulos 1 a 9 |
| 13–21 | Presupuesto de gastos, capítulos 1 a 9 |
| 22–30 | Ejecución de ingresos, capítulos 1 a 9 |
| 31–39 | Ejecución de gastos, capítulos 1 a 9 |
| 40 | Nombre de la entidad |
| 41 | Código de la entidad en `entidades.csv` |
