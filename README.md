# Atlas urbano

Estudio local para generar visualizaciones verticales a partir del nombre de un municipio español. Incluye dos aplicaciones.

| Aplicación | Qué muestra | Ejemplo |
| --- | --- | --- |
| Edificios | La aparición de las huellas actuales según el año de construcción recogido en el Catastro. | [Barcelona, 1850–2026](ejemplo/barcelona/timelapse.mp4) |
| Clima | Un calendario circular de anomalías mensuales de temperatura, con una curva de anomalías anuales. | [Sevilla, 1981–2025](ejemplo/clima/sevilla/timelapse.mp4) |

## Abrir y generar

Descarga o clona el repositorio. En macOS haz doble clic en **Abrir Atlas.command**. El lanzador prepara las dependencias la primera vez, abre el navegador y reutiliza el estudio si ya está funcionando. Para iniciarlo desde la terminal ejecuta `python3 iniciar.py` dentro del proyecto. Requiere Python 3.11 o superior. En Windows se puede usar `py -3.11 iniciar.py`.

1. Abre [el estudio](http://127.0.0.1:8765), elige **Edificios** o **Clima** y escribe la ciudad. Elige los **fotogramas por segundo** (cualquier entero de 1 a 120, inicialmente 30). La elección se conserva al cambiar de visualización. El periodo se calcula automáticamente y puede cambiarse en **Ajustar el periodo**.
2. Pulsa **Generar vídeo**. El estudio localiza el municipio, obtiene la fuente, valida los datos y muestra el progreso. Puedes recargar la pestaña durante el proceso.
3. Reproduce el resultado y descarga el MP4, la portada JPG, el texto de publicación o la ficha JSON. Clima incluye también la respuesta original de NASA. Los archivos quedan en `salidas/edificios/` o `salidas/clima/`. Cada ejecución crea su propia carpeta. El estudio permite volver a la última edición de cada aplicación desde el mismo navegador.

La consulta a los proveedores requiere Internet. El vídeo predeterminado dura 18 segundos y se exporta a 1080 × 1920, 30 fps, H.264. Cambiar los fps mantiene la duración y el intervalo de años. El estudio comprueba el número de fotogramas antes de publicar la edición. Para cerrarlo pulsa Ctrl+C en su terminal.

## Qué representa cada pieza

**Edificios** muestra el inventario actual de la Dirección General del Catastro, con el año de la unidad constructiva más antigua de cada entidad. Las demoliciones anteriores a la edición quedan fuera. La cobertura de esta fuente excluye País Vasco y Navarra. Si el nombre es ambiguo se puede introducir el código catastral indicado por el estudio. [Método y fuentes de Edificios](visualizaciones/edificios/README.md)

**Clima** usa CartoCiudad para ubicar el municipio y NASA POWER para obtener la temperatura regional del aire a 2 m. Cada mes se compara con su media de 1991–2020 en la misma celda. Se usa el mismo producto MERRA-2 en toda la serie y únicamente años naturales completos desde 1981. El localizador admite nombres oficiales, «municipio, provincia» y códigos INE, también de los territorios forales. [Método y fuentes de Clima](visualizaciones/clima/README.md)

## Pueblos y territorios forales

La búsqueda trabaja por municipio, sin umbral de población. En Maderuelo (Segovia) se comprobó una exportación de Edificios con 287 huellas fechadas. Para una aldea, pedanía o barrio que pertenece a otro ayuntamiento, selecciona el municipio y acota la vista de Edificios con `--centro` y `--ancho-km`. El encuadre es rectangular. En Clima, la resolución del reanálisis se mantiene aunque el pueblo sea muy pequeño.

**Clima** ya funciona en el País Vasco. Se verificó una exportación para Getaria. **Edificios** utiliza actualmente el catálogo estatal de la DGC. Se comprobó la viabilidad de incorporar otras fuentes con datos reales:

| Territorio | Qué se comprobó para Edificios |
| --- | --- |
| Bizkaia | El [ATOM foral](https://apli.bizkaia.eus/apps/Danok/INSPIRE/buildings.xml) ofrece un ZIP por municipio. En el de Bilbao se contaron 13.739 entidades con polígono y 13.730 con año en `dateOfConstruction/end`. Los polígonos están en EPSG:4258. |
| Gipuzkoa | La [Diputación](https://b5m.gipuzkoa.eus/web5000/es/conjuntos-datos/edificios-inspire) publica geometría y fecha de fin de construcción. En el GML provincial se identificaron 472 registros con polígono y año asociados al código catastral de Getaria. La [capa B5M de edificios](https://b5m.gipuzkoa.eus/web5000/es/conjuntos-datos/edificios) también documenta código de municipio, geometría y fecha. |
| Álava | El [ATOM de GeoAraba](https://geo.araba.eus/atom/BU/Buildings.atom) ofrece un ZIP en EPSG:25830 con varios GML. La muestra contenía geometría y una fecha en `dateOfConstruction/anyPoint`. |
| Navarra | El [servicio INSPIRE](https://geoportal.navarra.es/es/inspire) tiene descargas propias. Se comprobó una muestra GML con una huella y fechas en `dateOfConstruction/beginning` y `end`. |

Las comprobaciones se realizaron el 28 de noviembre de 2026. Para automatizar las fuentes forales de edificios hay que seleccionar el municipio, normalizar la geometría y los ejes, y conservar el significado del campo temporal y la atribución de cada proveedor. Los valores de cobertura dependen de la edición descargada.

## Organización y ampliación

| Ruta | Responsabilidad |
| --- | --- |
| `visualizaciones/edificios/` | Catálogo ATOM, lectura de huellas, encuadre, lámina y generador de edificios. |
| `visualizaciones/clima/` | Localización, descarga de temperaturas, climatología, lámina radial y generador climático. |
| `visualizaciones/registro.py` | Catálogo de aplicaciones. Cada ficha declara la etiqueta, la metodología, el ejemplo, los archivos y la función de generación. |
| `atlas/` | Cliente HTTP, tipografía, codificación y publicación atómica de ediciones. Los antiguos módulos de edificios redirigen a su implementación actual. |
| `estudio/` y `estudio.py` | Interfaz única, tareas en segundo plano y servicio local de descargas. |
| `ejemplo/`, `salidas/` y `.atlas-cache/` | Ejemplos incluidos, resultados personales y descargas de trabajo, respectivamente. |

Para añadir una visualización por ciudad, crea su carpeta bajo `visualizaciones/` y regístrala en `APLICACIONES`. La función registrada recibe ciudad, años opcionales y una función para informar del progreso, seguidos del argumento entero `fps`. Pásalo a `atlas.exportacion.secuencia(..., fps=fps)` y guárdalo en la ficha del vídeo. Usa un nombre de carpeta con letras minúsculas ASCII, dígitos, guiones o guiones bajos. Devuelve la ruta de una edición terminada con `timelapse.mp4`, `portada.jpg`, `publicacion.txt` y `datos.json`. La ficha de datos debe incluir `nombre`, `desde`, `hasta`, `segundos` y `fps`. La nueva ficha alimenta el selector, la vista previa y las descargas de la interfaz.

## Terminal y pruebas

```sh
.venv/bin/python timelapse.py Valencia --fps 24
.venv/bin/python timelapse.py Barcelona --desde 1850 --centro 2.165 41.3898 --ancho-km 4.9
.venv/bin/python -m visualizaciones.clima "Sevilla" --fps 60
.venv/bin/python -m visualizaciones.clima "Mieres, Asturias" --desde 2000 --hasta 2020
.venv/bin/python -m unittest discover -s tests -v
```

La CLI original de edificios conserva sus rutas de salida y permite elegir encuadres de detalle. La web utiliza las carpetas por aplicación. La [referencia visual del proyecto](REFERENCIAS_VISUALES.md) recoge las observaciones de mapped.earth que orientan el diseño.
