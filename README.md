# Atlas urbano

Estudio local para generar visualizaciones verticales a partir del nombre de un municipio español. Incluye tres aplicaciones.

| Aplicación | Qué muestra | Ejemplo |
| --- | --- | --- |
| Edificios | La aparición de las huellas actuales según el año registrado por la fuente oficial del municipio. | [Barcelona, 1850–2026](ejemplo/barcelona/timelapse.mp4) · [Bilbao con curva acumulada, 2006–2025](ejemplo/edificios/bilbao-acumulado/timelapse.mp4) |
| Edificios 3D | Altura, época de construcción y movimiento de cámara. | [Eixample, 1870–2025](ejemplo/edificios3d/eixample/timelapse.mp4) · [Centro de Donostia, 1850–2025](ejemplo/edificios3d/donostia/timelapse.mp4) · [Ejemplo en inglés](ejemplo/edificios3d/donostia-en/timelapse.mp4) |
| Clima | Dos lecturas de la temperatura de Sevilla, de enero de 1981 a octubre de 2026. | [Calendario radial](ejemplo/clima/sevilla/timelapse.mp4) · [Pulso estacional](ejemplo/clima/sevilla-pulso/timelapse.mp4) |

## Recorrido en 3D

Elige **Edificios 3D**, escribe el municipio y selecciona el barrio con **Elegir zona en el mapa**. En **Cámara del vídeo** puedes combinar acercamiento, alejamiento o zoom fijo con un desplazamiento suave hacia el este, hacia el oeste o sin desplazamiento. **Generar vídeo** crea un MP4 vertical y una escena que puedes girar, ampliar o reproducir año a año desde **Explorar en 3D**. El archivo `escena.html` también se puede abrir directamente en un navegador moderno con WebGL 2. El visor y el vídeo utilizan la misma escena Three.js con materiales, sombras proyectadas y cámara en perspectiva. El exportador usa Chrome o Chromium local. Si no lo encuentra, la primera exportación descarga Chromium mediante Playwright.

| Cobertura | Altura utilizada |
| --- | --- |
| Gipuzkoa | Altura media publicada en metros, agrupada por la huella B5M. [Atributos de B5M](https://b5m.gipuzkoa.eus/web5000/es/conjuntos-datos/edificios) |
| Bizkaia | Número de plantas sobre rasante del edificio multiplicado por 3 m. [Catálogo foral INSPIRE BU](https://apli.bizkaia.eus/apps/Danok/INSPIRE/buildings.xml) |
| Catastro estatal | Se conserva el polígono de cada parte catastral con sus patios y retranqueos. Su número de plantas sobre rasante se multiplica por 3 m. [Especificación de la DGC](https://www.catastro.hacienda.gob.es/webinspire/documentos/Conjuntos%20de%20datos.pdf) |

El histograma agrupa los edificios del encuadre por año o por intervalos de varios años según la duración de la serie. Una línea señala el año del fotograma. Las manzanas circundantes en gris oscuro aportan contexto y quedan fuera del recuento. La textura de las fachadas y la posición del sol son decisiones gráficas.

La cronología muestra las edificaciones que sobreviven en el inventario. Sus volúmenes tienen cubierta plana y arrancan de un plano horizontal. Las huellas fechadas sin altura aparecen en gris sobre el suelo. Las que carecen de año quedan fuera del recorrido. La ficha JSON registra ambos recuentos, la procedencia, la edición y los parámetros de la cámara.

## Idioma de la edición

El selector **Idioma** de la cabecera permite elegir **Castellano** o **English**. La elección se aplica al estudio, al MP4, a la portada, a las leyendas y al texto de publicación. Cambiarla conserva el municipio, el periodo, los fps y el encuadre actuales. El navegador recuerda la última edición de cada visualización, estilo e idioma. Las claves JSON y los nombres oficiales de lugares y fuentes se conservan para facilitar la reutilización de los datos.

**English:** Open the studio and select **English** in the header. Choose **Buildings**, **3D buildings** or **Climate**, enter a municipality and select **Generate video**. [Open the studio in English](http://127.0.0.1:8765/?idioma=en)

Ejemplos en inglés · [Barcelona](ejemplo/barcelona-en/timelapse.mp4) · [Bilbao con curva acumulada](ejemplo/edificios/bilbao-acumulado-en/timelapse.mp4) · [Calendario radial de Sevilla](ejemplo/clima/sevilla-en/timelapse.mp4) · [Pulso estacional de Sevilla](ejemplo/clima/sevilla-pulso-en/timelapse.mp4)

## Abrir y generar

Descarga o clona el repositorio. En macOS haz doble clic en **Abrir Atlas.command**. El lanzador prepara las dependencias la primera vez, abre el navegador y reutiliza el estudio si ya está funcionando. Para iniciarlo desde la terminal ejecuta `python3 iniciar.py` dentro del proyecto. Requiere Python 3.11 o superior. En Windows se puede usar `py -3.11 iniciar.py`.

1. Abre [el estudio](http://127.0.0.1:8765), elige **Edificios**, **Edificios 3D** o **Clima** y escribe la ciudad. Elige los **fotogramas por segundo** (cualquier entero de 1 a 120, inicialmente 30). La elección se conserva al cambiar de visualización. El periodo se calcula automáticamente y puede cambiarse en **Ajustar el periodo**.
2. En **Edificios** y **Edificios 3D**, puedes pulsar **Elegir zona en el mapa**. Haz doble clic sobre el barrio o usa **+** y arrastra el mapa. **Callejero** muestra nombres de calles para orientarte. Pulsa **Usar este encuadre** para guardar la selección. **Quitar zoom** recupera el municipio completo.
3. Para comparar el ritmo de construcción, marca **Incluir curva acumulada** en Edificios. Puedes acotar los años desde **Ajustar el periodo**.
4. En **Clima**, elige **Calendario radial** o **Pulso estacional** en **Estilo del vídeo**. Puedes reproducir el ejemplo de cada estilo antes de generar tu edición. Pulsa **Generar vídeo**. El estudio localiza el municipio, obtiene la fuente, valida los datos y muestra el progreso. Puedes recargar la pestaña durante el proceso.
5. Reproduce el resultado y descarga el MP4, la portada JPG, el texto de publicación o la ficha JSON. Clima incluye también la respuesta original de NASA. Los archivos quedan en la carpeta de cada aplicación dentro de `salidas/`. Cada ejecución crea su propia carpeta. El estudio permite volver a la última edición de cada aplicación desde el mismo navegador.

La consulta a los proveedores requiere Internet. El vídeo predeterminado dura 18 segundos y se exporta a 1080 × 1920, 30 fps, H.264. Cambiar los fps mantiene la duración y el intervalo de años. El estudio comprueba el número de fotogramas antes de publicar la edición. Para cerrarlo pulsa Ctrl+C en su terminal.

## Qué representa cada pieza

**Edificios** ordena las huellas actuales por el año registrado en el inventario oficial de cada municipio. La búsqueda acepta «Donostia», «San Sebastian», «Bilbao», nombres de pueblos y códigos de cinco cifras (INE en Bizkaia y Gipuzkoa, catastral en la DGC). Las demoliciones anteriores a la edición quedan fuera. [Método y fuentes de Edificios](visualizaciones/edificios/README.md)

**Clima** usa CartoCiudad para ubicar el municipio y NASA POWER para obtener la temperatura regional del aire a 2 m. Cada mes se compara con su media de 1991–2020 en la misma celda de MERRA-2. Deja **Año final** en **Automático** para llegar al último mes con datos publicados. Si ese mes sigue en curso, aparece indicado en la edición. El anillo del año en curso crece mes a mes y la curva anual incorpora el año al completar los doce meses. El localizador admite nombres oficiales, «municipio, provincia» y códigos INE, también de los territorios forales. [Método y fuentes de Clima](visualizaciones/clima/README.md)

## Pueblos y territorios forales

La búsqueda trabaja por municipio, sin umbral de población. En Maderuelo (Segovia) se comprobó una exportación de Edificios con 287 huellas fechadas. Para una aldea, pedanía o barrio que pertenece a otro ayuntamiento, selecciona el municipio y acota la vista de Edificios desde el selector del estudio o con `--centro` y `--ancho-km` en la terminal. El encuadre es rectangular. En Clima, la resolución del reanálisis se mantiene aunque el pueblo sea muy pequeño.

En **Edificios**, escribe el municipio y pulsa **Generar vídeo**. Puedes añadir la provincia, por ejemplo «Getaria, Gipuzkoa» o «Ea, Bizkaia». La primera consulta a Gipuzkoa descarga un GeoPackage provincial de unos 81 MB. El estudio reutiliza el archivo para todos sus municipios mientras esté vigente.

| Territorio | Fuente y cobertura de Edificios |
| --- | --- |
| Bizkaia | Descarga municipal de la Diputación. En la edición de noviembre de 2026 se comprobaron 13.730 huellas fechadas en Bilbao y 557 en Ea. [Catálogo INSPIRE de Bizkaia](https://apli.bizkaia.eus/apps/Danok/INSPIRE/buildings.xml) |
| Gipuzkoa | Inventario B5M de la Diputación. En la edición de noviembre de 2026 se comprobaron 11.759 huellas fechadas en Donostia / San Sebastián, 471 en Getaria y 941 en Lasarte-Oria. [Edificios de B5M](https://b5m.gipuzkoa.eus/web5000/es/conjuntos-datos/edificios) |
| Ámbito de la DGC | Descarga municipal de la Dirección General del Catastro. [Catálogo estatal](https://www.catastro.hacienda.gob.es/webinspire/index.html) |
| Álava y Navarra | Pendientes de integración en Edificios. Ambos territorios publican servicios propios. [GeoAraba](https://geo.araba.eus/atom/BU/Buildings.atom) · [Geoportal de Navarra](https://geoportal.navarra.es/es/inspire) |

**Clima** cubre también los territorios forales mediante CartoCiudad y NASA POWER.

## Organización y ampliación

| Ruta | Responsabilidad |
| --- | --- |
| `visualizaciones/edificios/` | Catálogos estatales y forales, lectura de huellas, encuadre, lámina y generador de edificios. |
| `visualizaciones/edificios3d/` | Alturas, geometría tridimensional, cámara, vídeo y visor interactivo. |
| `visualizaciones/clima/` | Localización, descarga de temperaturas, climatología, lámina radial y generador climático. |
| `visualizaciones/registro.py` | Catálogo de aplicaciones. Cada ficha declara la etiqueta, la metodología, el ejemplo, los archivos y la función de generación. |
| `atlas/` | Localización municipal compartida, cliente HTTP, tipografía, codificación y publicación atómica de ediciones. Los antiguos módulos de edificios redirigen a su implementación actual. |
| `estudio/` y `estudio.py` | Interfaz única, tareas en segundo plano y servicio local de descargas. |
| `ejemplo/`, `salidas/` y `.atlas-cache/` | Ejemplos incluidos, resultados personales y descargas de trabajo, respectivamente. |

Para añadir una visualización por ciudad, crea su carpeta bajo `visualizaciones/` y regístrala en `APLICACIONES`. La función registrada recibe ciudad, años opcionales, una función para informar del progreso, el entero `fps` y el argumento de palabra clave `idioma` (`es` o `en`). Usa el catálogo de traducciones de `atlas/` en las láminas y registra el idioma en la ficha. Coloca el ejemplo inglés junto al castellano, en una carpeta con el sufijo `-en`. Pásalo a `atlas.exportacion.secuencia(..., fps=fps)` y guárdalo en la ficha del vídeo. Usa un nombre de carpeta con letras minúsculas ASCII, dígitos, guiones o guiones bajos. Devuelve la ruta de una edición terminada con `timelapse.mp4`, `portada.jpg`, `publicacion.txt` y `datos.json`. La ficha de datos debe incluir `nombre`, `desde`, `hasta`, `segundos` y `fps`. La nueva ficha alimenta el selector, la vista previa y las descargas de la interfaz.

## Terminal y pruebas

```sh
.venv/bin/python timelapse.py Donostia --3d --centro -1.979 43.3215 --ancho-km 1.35 --desde 1850 --hasta 2025 --fps 24 --segundos 12 --zoom-camara acercar --barrido oeste-este
.venv/bin/python timelapse.py Valencia --fps 24 --idioma en
.venv/bin/python timelapse.py "San Sebastián" --fps 30
.venv/bin/python timelapse.py Bilbao --desde 2006 --hasta 2025 --acumulativo
.venv/bin/python timelapse.py Barcelona --desde 1850 --centro 2.165 41.3898 --ancho-km 4.9
.venv/bin/python -m visualizaciones.clima "Sevilla" --fps 60
.venv/bin/python -m visualizaciones.clima "Sevilla" --estilo pulso --fps 30 --language en
.venv/bin/python -m visualizaciones.clima "Mieres, Asturias" --desde 2000 --hasta 2020
.venv/bin/python -m unittest discover -s tests -v
```

La CLI original de edificios conserva sus rutas de salida y permite elegir encuadres de detalle. La web utiliza las carpetas por aplicación. La [referencia visual del proyecto](REFERENCIAS_VISUALES.md) recoge las observaciones de mapped.earth que orientan el diseño.
