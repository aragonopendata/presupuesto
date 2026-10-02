### Instalación con Docker

La aplicación se despliega con Docker Compose y consta de tres servicios: `nginx`, `djangopresu` (Django con gunicorn) y `postgres`. La versión que se despliega es la de la rama `develop`.

Requisitos: Docker con el plugin `docker compose` (v2 o posterior) y Git.

* Descargar el repositorio y cambiar a la rama `develop`:

        $ git clone https://github.com/aragonopendata/presupuesto.git
        $ cd presupuesto
        $ git checkout develop

* Crear el fichero `.env` a partir de `.env.template` y ajustar los valores del entorno. Si un valor contiene `$`, se escribe como `$$`:

        $ cp .env.template .env

* Construir las imágenes y arrancar los servicios:

        $ docker compose build
        $ docker compose up -d

    Al arrancar, `djangopresu` crea las tablas (`syncdb`) y copia los ficheros estáticos (`collectstatic`), así que no hay que hacerlo a mano. La aplicación queda publicada en el puerto `NGINX_PORT` del host.

* Preparar el directorio `data/`, que el contenedor ve en `/app/theme-aragon/data`. En una migración se copia el `data/` del entorno anterior. En un despliegue nuevo se copian los ficheros de referencia del código:

        $ cp -rn src/theme-aragon/data/. data/

* Cargar los datos. Los comandos se ejecutan dentro del contenedor:

        $ docker compose exec djangopresu python manage.py <comando> <argumentos>

El [manual de despliegue y mantenimiento](https://github.com/aragonopendata/infraestructura/tree/master/docs/apps/Presupuesto/documentacion), en el repositorio `aragonopendata/infraestructura`, describe el resto de tareas: variables de `.env`, preparación de `data/`, publicación en el proxy del portal, actualización de versión, logs, caché, copias de seguridad y restauración de la base de datos.


### Instalando en local

Requisitos: Python 2.7 con `pip` y `virtualenv`, y PostgreSQL 13, que son las versiones que usa la instalación con Docker.

Para instalar la aplicación en local es necesario seguir los siguientes pasos. Todos los comandos se ejecutan en el directorio `src/` del repositorio y en la misma sesión de terminal, porque la configuración se pasa en variables de entorno:

* Crear un entorno virtual con Python 2.7 e instalar los componentes utilizados por la aplicación. Actualmente, la aplicación requiere coffin 0.3.7, así como django 1.4.3:

        $ cd src
        $ virtualenv -p python2.7 venv
        $ . venv/bin/activate
        $ pip install -r requirements.txt

    * Incompatibilidad con otras versiones de coffin y django:
        * En coffin > 0.4.0 desaparece `coffin.common.env`.
        * En django > 1.6 desaparece el argumento [deprecado][4] `mimetype`.
        * En django > = 1.5 desaparece `django.views.generic.simple`.
        * En django < 1.4.2 no se ha incorporado aún la [compatibilidad][5] con `django.utils.six`.

* Borrar la base de datos, si ya existe de una instalación anterior:

        $ dropdb -h localhost --if-exists presupuesto

* Crear la base de datos:

        $ createdb -h localhost presupuesto

* Indicar las credenciales de la base de datos en las variables de entorno que lee `settings.py`. `DATABASE_HOST` es obligatoria en local, porque su valor por defecto es `postgres`, el nombre del servicio en Docker:

        $ export DATABASE_NAME=presupuesto
        $ export DATABASE_USER=<usuario>
        $ export DATABASE_PASSWORD=<contraseña>
        $ export DATABASE_HOST=localhost

    Si en la raíz del repositorio hay un fichero `.env`, `settings.py` también lo lee. Las variables exportadas tienen prioridad, pero el resto de sus valores se aplican. Por ejemplo, `CACHE=filebased` hace que la caché se guarde en `/var/cache/django`.

* Crear el directorio de logs. La aplicación escribe en `src/logs/django.log`, y los comandos de `manage.py` fallan si el directorio no existe:

        $ mkdir -p logs

* Crear el esquema de la base de datos y cargar los datos básicos:

        $ python manage.py syncdb

        $ python manage.py load_glossary
        $ python manage.py load_entities
        $ python manage.py load_stats
        $ python manage.py load_budget 2014

* Opcionalmente, cargar los datos de al menos un par de comarcas. El repositorio no incluye estos datos. Antes hay que dejar los ficheros del periodo en `src/theme-aragon/data/comarca/<periodo>`. El fichero `no_xbrl.csv` se genera con la ETL de comarcas y municipios (`etls/comarcas-y-municipios/`, ver su `README.md`). El formato de los ficheros se describe en el [manual de administración](https://github.com/aragonopendata/infraestructura/tree/master/docs/apps/Presupuesto/documentacion):

        $ python manage.py load_budget_data comarca <periodo>

* Arrancar el servidor en modo de desarrollo. Con `DEBUG` activo, `runserver` sirve también los ficheros estáticos. No se debe usar este valor en PRE ni en PRO:

        $ export DEBUG=True
        $ python manage.py runserver

[4]: https://docs.djangoproject.com/en/1.7/internals/deprecation/#deprecation-removed-in-1-7
[5]: https://docs.djangoproject.com/en/1.5/topics/python3/#philosophy


### Configurando el buscador

Por defecto, la aplicación usa la configuración de búsqueda de texto `pg_catalog.english` de Postgres. Se puede usar una configuración adaptada a un idioma concreto, de forma que, por ejemplo, Postgres ignore los acentos al buscar. Para que la búsqueda funcione en español sin distinguir acentos, primero se crea una configuración de búsqueda nueva en la base de datos, como explica la [documentación de Postgres](https://www.postgresql.org/docs/13/textsearch-configuration.html):

    $ docker compose exec postgres sh -c 'psql -U "$POSTGRES_USER" "$POSTGRES_DB"'

    > CREATE EXTENSION unaccent;

    > CREATE TEXT SEARCH CONFIGURATION unaccent_spa ( COPY = pg_catalog.spanish );

    > ALTER TEXT SEARCH CONFIGURATION unaccent_spa
        ALTER MAPPING FOR hword, hword_part, word
        WITH unaccent, spanish_stem;

Mientras se hacen pruebas en `psql`, se puede cambiar la configuración por defecto de la sesión:

    > SET default_text_search_config = 'unaccent_spa';

Después se indica a la aplicación la configuración que debe usar con la variable `SEARCH_CONFIG`. Con Docker, hay que añadirla a la sección `environment` del servicio `djangopresu` en `docker-compose.yaml`:

    - SEARCH_CONFIG=unaccent_spa

En una instalación local, se exporta antes de arrancar el servidor:

    $ export SEARCH_CONFIG=unaccent_spa


### Adaptando el aspecto visual

La aplicación admite 'themes' que modifican el aspecto visual de la web. Un theme puede cambiar tanto los recursos estáticos (imágenes, hojas de estilo...) como las plantillas que generan el contenido. El repositorio [`presupuesto-dvmi`](https://github.com/civio/presupuesto-dvmi) de Civio es un buen ejemplo de cómo organizar el contenido de un theme. Es una adaptación del software de Aragón Open Data a los Presupuestos Generales del Estado.

El theme se configura con la variable `THEME`, que por defecto vale `theme-aragon`. `settings.py` la usa en varios puntos para colocar los directorios del theme (plantillas y recursos estáticos) justo antes de los de la aplicación principal.

Para más información, consulta la [documentación técnica del proyecto](docs/Documentación%20Técnica.pdf).
