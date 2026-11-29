# Edificios por año de construcción

Introduce un municipio en el estudio, por ejemplo «Bilbao», «Donostia», «San Sebastián», «Getaria» o «Maderuelo». Para Nueva York puedes elegir la ciudad o uno de sus cinco distritos. También puedes ejecutar `python timelapse.py "Donostia" --fps 24` con el entorno del proyecto activado. El estudio consulta la edición vigente y conserva en caché el archivo original y las huellas procesadas por municipio y hash.

## Elegir una zona en el estudio

Introduce el municipio y pulsa **Elegir zona en el mapa**. El plano inicial muestra las huellas fechadas. Haz doble clic o usa la rueda para acercarte a un punto. También puedes usar los botones **+** y **−**, arrastrar con el dedo o el ratón y desplazarte con las flechas del teclado. **Ver todo** recupera la extensión inicial. El ancho mínimo del detalle es de 50 metros.

**Callejero** permite localizar calles y barrios sobre el mismo encuadre usando el Mapa Base del Instituto Geográfico Nacional en España y The National Map del USGS en Nueva York. La elaboración del vídeo utiliza las huellas de la edición municipal cargada al abrir el selector. El recuento previo incluye todas las huellas fechadas de la zona. El ámbito y el año final elegidos determinan el total del vídeo. [Callejero del Sistema Cartográfico Nacional · CC BY 4.0](https://www.ign.es/wms-inspire/ign-base?SERVICE=WMS&REQUEST=GetCapabilities)

Pulsa **Usar este encuadre** y después **Generar vídeo**. El centro geográfico, el ancho en kilómetros y los límites proyectados quedan en `datos.json` para reproducir el recorte.

## Leer la curva acumulada

**Diseño de los gráficos** permite elegir **Superpuestos al mapa** (predeterminado) o **Lámina clásica**. En el primero, el mapa ocupa todo el fotograma. El contador, las barras, la curva opcional y la leyenda se leen sobre un degradado continuo que deja ver las huellas por debajo. En apaisado, los gráficos se agrupan en la esquina inferior izquierda. Cuando eliges estadísticas del encuadre, las huellas que quedan fuera del recorte aparecen atenuadas como referencia. Ambos diseños cuentan los mismos edificios para la misma selección y el mismo periodo. En la terminal usa `--diseno superpuesto` o `--diseno clasico`. La ficha registra el diseño en `diseno` y el ámbito del recuento en `ambito_recuento`. Los límites del mapa figuran en `bbox_m` y los del ámbito estadístico en `bbox_recuento_m`.

En **Ámbito de las estadísticas** se usa **Municipio completo** por defecto. Para calcular el contador y los gráficos sólo en la zona del mapa, elige **Área del encuadre**. Activa **Incluir curva acumulada** para ver las barras y la línea en el mismo vídeo. También puedes añadir `--acumulativo` en la terminal. Las barras cuentan los edificios fechados en cada año o intervalo. La línea da el total de huellas actuales del ámbito elegido fechadas hasta cada año inclusive. El primer punto incorpora los edificios anteriores al inicio. Un año sin incorporaciones deja un tramo horizontal.

Ambos gráficos comparten los años y tienen escalas verticales independientes, fijas durante la animación. Los extremos del eje de la línea se ajustan al intervalo elegido para que se distingan los cambios recientes. Si la edición del inventario es anterior al 31 de diciembre del último año representado, ese año aparece como parcial. La ficha `datos.json` conserva la serie completa en `acumulado_por_anio` y la base anterior al primer año en `recuento_anterior_al_periodo`.

En Bilbao, el inventario de noviembre de 2026 contiene 643 edificios con fecha de fin de construcción entre 2006 y 2015 y 309 entre 2016 y 2025. La curva sube más despacio en la segunda década. [Vídeo del municipio completo](../../ejemplo/edificios/bilbao-acumulado/timelapse.mp4) · [Serie anual y procedencia](../../ejemplo/edificios/bilbao-acumulado/datos.json)

Cada edificio cuenta una vez, incluidos los de uso no residencial. Un bloque puede contener decenas de viviendas y los edificios demolidos antes de la edición quedan fuera del inventario. Para el análisis de vivienda, el Observatorio Vasco de la Vivienda publica series específicas de viviendas iniciadas y terminadas. [Indicadores del mercado de la vivienda en Euskadi](https://observatoriovivienda.euskadi.eus/contenidos/informacion/ovv_sv_cm25/es_ovv_sevi/adjuntos/pdfIndicadores4t-2025-ES.pdf)

## Qué representa la animación

Cada huella aparece en el año que registra su fuente. Se conserva el contorno de la edición actual, con sus partes y patios. Una ampliación puede aparecer antes de su construcción real y los edificios demolidos antes de esa edición quedan fuera. Algunas fechas están redondeadas. El inicio automático toma el percentil 1 de los años válidos y lo redondea hacia abajo a la década. El primer fotograma del recorrido incluye las huellas anteriores.

| Fuente | Unidad, campo temporal y tratamiento |
| --- | --- |
| Dirección General del Catastro | Una entidad `Building`. Se toma `dateOfConstruction/DateOfEvent/beginning`, el año de la unidad constructiva más antigua. [Especificación](https://www.catastro.hacienda.gob.es/webinspire/documentos/Conjuntos%20de%20datos.pdf) · [Licencia](https://www.catastro.hacienda.gob.es/webinspire/documentos/Licencia.pdf) |
| ©Bizkaiko Foru Aldundia | Una entidad `Building` del ZIP municipal. Se toma `dateOfConstruction/DateOfEvent/end`, el año de fin de construcción. Las coordenadas del GML siguen el orden latitud, longitud de EPSG:4258. Se transforman a ETRS89 / UTM 30N para dibujar el mapa en metros. [Catálogo y atribución](https://apli.bizkaia.eus/apps/Danok/INSPIRE/buildings.xml) |
| Diputación Foral de Gipuzkoa | Una huella por `B5MCODE` del GeoPackage B5M, ya proyectado en ETRS89 / UTM 30N. Se filtra por el municipio asignado por B5M (`CODMUNI`), identificado por su nombre en euskera o castellano. Se toma el año de `DATE_CONSTRUCTION`. Si varios portales de la misma huella tienen años distintos, esa huella se cuenta entre las de fecha desconocida. Los registros sin municipio asignado quedan fuera del recuento municipal. [Capa y diccionario de campos](https://b5m.gipuzkoa.eus/web5000/es/conjuntos-datos/edificios) · [Licencia CC BY 4.0](https://b5m.gipuzkoa.eus/web5000/es/informacion-legal) |

En Donostia, los 13.386 registros asignados al municipio corresponden a 12.433 huellas distintas en la edición B5M del 23 de noviembre de 2026. De ellas, 11.759 tienen un año utilizable. En Bilbao, 13.730 de las 13.739 huellas de la edición del 1 de noviembre tienen fecha. La ficha JSON de cada vídeo conserva la fuente, el campo utilizado, la fecha de edición, el hash de la descarga, los recuentos y la proyección.

El encuadre de Barcelona contiene 25.145 huellas fechadas y 77 sin año utilizable. La edición municipal completa incluye 69.911 entidades. El recuento de un detalle incluye las huellas con superficie dentro del recuadro, también las que sólo entran en parte. En la muestra, 4.313 entidades comparten el año registrado de 1900. Ese salto refleja cómo están fechados los registros y requiere cautela al interpretar la intensidad real de las obras.

El mapa usa una proyección métrica. La escala, la orientación y el encuadre permanecen fijos durante el recorrido. Los cinco periodos tienen los mismos límites en todas las ciudades. Las etiquetas, el año y el contador permiten seguir la secuencia además del color. Las barras tenues del gráfico representan registros que quedan por aparecer. Las huellas sin fecha utilizable se excluyen del mapa y del contador y se cuantifican en la ficha.

## Nueva York en el estudio

Escribe **Nueva York**, **New York City** o **NYC** para los cinco distritos juntos, o escribe el nombre de un distrito. El estudio solicita sus huellas por páginas a NYC OTI. Comprueba los identificadores de cada página y la edición antes de guardar el ZIP. Los dos módulos comparten el ZIP y un índice SQLite en `.atlas-cache/nyc/`. El ámbito predeterminado de los gráficos coincide con el nombre elegido, incluso si la cámara empieza en un barrio. Para el segundo alejamiento, la cámara utiliza el límite oficial del distrito o de la ciudad. [Límites de NYC Planning](https://data.cityofnewyork.us/City-Government/Borough-Boundaries/gthc-hcne)

Se incluyen las huellas de edificios terminados, edificios en voladizo y garajes (códigos 2100, 1006 y 5110). Se identifica cada huella por `DOITT_ID` y el distrito por el primer dígito del BIN. El año proviene de `CONSTRUCTION_YEAR`. La altura de cubierta sobre el suelo (`HEIGHT_ROOF`) se convierte de pies a metros. Las huellas fechadas sin altura se dibujan a ras de suelo y conservan el color de su época. Se proyecta en WGS 84 / UTM 18N. El inventario de noviembre de 2026 refleja las huellas que seguían registradas en esa edición. Muchas fechas anteriores a 2002 son aproximadas, por lo que las décadas se interpretan mejor que los picos de un solo año. [Diccionario de NYC OTI](https://github.com/CityOfNewYork/nyc-geo-metadata/blob/main/Metadata/Metadata_BuildingFootprints.md)

### Espacio en disco

MB decimales. En Brooklyn se midieron ambos archivos. Las demás filas extrapolan sus bytes por huella a los recuentos oficiales del 29 de noviembre de 2026. La complejidad de los contornos varía por distrito. La ciudad tiene su propia caché si se prepara además de un distrito. [Servicio de edificios](https://services6.arcgis.com/yG5s3afENB5iO9fj/arcgis/rest/services/BUILDING_view/FeatureServer/0)

| Ámbito | Huellas | ZIP local | Índice local | Total compartido 2D y 3D |
| --- | ---: | ---: | ---: | ---: |
| Manhattan | 45.019 | ≈ 4,2 MB | ≈ 10,4 MB | ≈ 14,6 MB |
| Bronx | 104.070 | ≈ 9,7 MB | ≈ 24,1 MB | ≈ 33,9 MB |
| **Brooklyn** | **329.852** | **30,9 MB** | **76,4 MB** | **107,3 MB** |
| Queens | 460.680 | ≈ 43,2 MB | ≈ 106,7 MB | ≈ 149,9 MB |
| Staten Island | 142.351 | ≈ 13,3 MB | ≈ 33,0 MB | ≈ 46,3 MB |
| Nueva York completa | 1.081.972 | ≈ 101,4 MB | ≈ 250,6 MB | ≈ 352,0 MB |

La transferencia HTTP se hace por páginas y puede diferir del tamaño del ZIP que se guarda en disco. Las teselas de agua o relieve, los archivos temporales de renderizado y cada exportación requieren espacio adicional. En la edición vertical de Brooklyn (20 s, 1080 × 1920, 24 fps), el MP4 en castellano ocupa **16,4 MB en 2D** y **25,9 MB en 3D**. El visor 3D autónomo ocupa **59,6 MB**. El estudio muestra el tamaño de los archivos de cada edición.

La curva de Brooklyn en 2025 termina en **326.713** huellas. Las otras 3.139 se reparten entre 3.001 sin año utilizable y 138 fechadas en 2026. De las incluidas, 326.591 tienen altura publicada. El primer fotograma de 1850 ya incluye 965 huellas. [Vídeo](../../ejemplo/edificios3d/brooklyn/timelapse.mp4) · [Serie, alturas y encuadre](../../ejemplo/edificios3d/brooklyn/datos.json)

## Ciudades fuera de España

Disponibilidad revisada el 29 de noviembre de 2026 mediante catálogos, esquemas y consultas de recuento. Nueva York está integrada en ambos módulos. París, Milán, Ámsterdam y Helsinki son posibles ampliaciones.

| Ciudad y ámbito de la fuente | Cronología de las huellas | Alturas y acceso para el 3D |
| --- | --- | --- |
| **Nueva York · Estados Unidos**. Los cinco distritos, incluido Brooklyn. | La capa poligonal municipal incluye el año de terminación (`CONSTRUCTION_YEAR`). Para edificios anteriores a 2002 predominan las fechas fiscales aproximadas, muchas terminadas en 0 o en 5. Para ese tramo, las décadas son más fiables. | `HEIGHT_ROOF` mide la altura de cubierta sobre el suelo en pies. El cero y los nulos indican altura desconocida. El servicio permite consultar una zona concreta y distingue los polígonos provisionales. Rigen las condiciones de NYC Open Data. [Capa municipal](https://services6.arcgis.com/yG5s3afENB5iO9fj/arcgis/rest/services/BUILDING_view/FeatureServer/0) · [Diccionario y condiciones de uso](https://github.com/CityOfNewYork/nyc-geo-metadata/blob/main/Metadata/Metadata_BuildingFootprints.md) |
| **París · Francia**. París intramuros dispone de una capa propia. | Apur publica el año (`an_const`) y el periodo (`c_perconst`) por huella. Una huella puede agrupar varios edificios. El año de rehabilitación se guarda aparte. | La misma capa incluye la altura mediana en metros (`h_med`). Se puede consultar por zona. Licencia ODbL. [Capa y campos](https://carto2.apur.org/apur/rest/services/OPENDATA/EMPRISE_BATIE_PARIS/MapServer/0) · [Método y licencia de Apur](https://www.apur.org/fr/open-data-cartes/open-data/emprises-baties-paris-metropole-une-lecture-tissu-urbain) |
| **Milán · Italia**. Geometría municipal y certificados de Lombardía. | CENED+2 publica la dirección y `anno_costruzione`. En Milán el campo mezcla años individuales y periodos como 1961–1976. Un certificado puede corresponder a una vivienda dentro de un edificio. | El DBT 2020 incluye polígonos de edificios y unidades volumétricas. Para un piloto habría que asociar direcciones a huellas, agrupar certificados repetidos y medir qué parte de la ciudad resulta fechada. DBT con atribución, CENED+2 bajo CC0. [DBT municipal](https://dati.comune.milano.it/dataset/ds2889_database-topografico-dbt-2020-shp) · [Unidades volumétricas](https://gisportal.comune.milano.it/federated/rest/services/DBGT/Milano_2020_DBGT/MapServer/30) · [Certificados CENED+2](https://www.dati.lombardia.it/Energia/Database-CENED-2-Certificazione-ENergetica-degli-E/bbky-sde5) |
| **Ámsterdam · Países Bajos**. 3DBAG tiene cobertura nacional. | Cada edificio tiene un identificador del registro BAG y el campo de año de construcción original (`oorspronkelijkbouwjaar`). El mismo método se podría aplicar a Róterdam o Utrecht. | 3DBAG combina las huellas con datos de elevación y ofrece modelos de cubierta por teselas. Se pueden solicitar solo las que intersectan la ciudad. Licencia CC BY 4.0. [Diccionario de 3DBAG](https://docs.3dbag.nl/en/schema/attributes/#oorspronkelijkbouwjaar) · [Teselas, formatos y licencia](https://3dbag.nl/en/download) |
| **Helsinki · Finlandia**. Término municipal. | La capa poligonal del registro municipal (`Rakennukset_alue_rekisteritiedot`) ofrece la fecha de terminación (`c_valmpvm`). | El ayuntamiento también publica edificios CityGML con identificadores, cubiertas planas o modeladas y descarga por hojas de 4 km². Licencia del modelo CC BY 4.0. [Registro de edificios y servicio WFS](https://hri.fi/data/en_GB/dataset/helsingin-rakennukset) · [Modelo 3D municipal](https://www.hel.fi/en/decision-making/information-on-helsinki/maps-and-geospatial-data/helsinki-3d) |

**Qué cambia en la curva de París.** De las 128.206 huellas de la capa consultada, 81.150 (63,3 %) tenían un año entre 1 y 2026, y 120.412 (93,9 %) tenían un periodo conocido. Son dos recuentos sobre las mismas huellas. Una edición anual podría mostrar las huellas con año registrado e indicar esa cobertura. Una edición por épocas podría incorporar también las fechadas solo por intervalo y hacer avanzar la curva al cierre de cada periodo. [Total de huellas](https://carto2.apur.org/apur/rest/services/OPENDATA/EMPRISE_BATIE_PARIS/MapServer/0/query?where=1%3D1&returnCountOnly=true&f=json) · [Con año registrado](https://carto2.apur.org/apur/rest/services/OPENDATA/EMPRISE_BATIE_PARIS/MapServer/0/query?where=an_const%3E0%20AND%20an_const%3C%3D2026&returnCountOnly=true&f=json) · [Con periodo conocido](https://carto2.apur.org/apur/rest/services/OPENDATA/EMPRISE_BATIE_PARIS/MapServer/0/query?where=c_perconst%20IN%20%281%2C2%2C3%2C5%2C6%2C7%2C8%2C9%2C10%2C11%2C12%29&returnCountOnly=true&f=json)

## Fuentes y referencias

- Las descargas de la DGC se publican por delegación y municipio. [Portal INSPIRE del Catastro](https://www.catastro.hacienda.gob.es/webinspire/index.html) · [Índice ATOM de edificios](https://www.catastro.hacienda.gob.es/INSPIRE/buildings/ES.SDGC.BU.atom.xml)
- El punto de partida conceptual fue la animación de polígonos fechados de shapefile2gif. El nuevo flujo lee las descargas oficiales y genera ediciones verticales o apaisadas. [Proyecto de referencia](https://github.com/iameztoy/shapefile2gif)
- Los tipos Instrument Serif, Barlow y Barlow Condensed se incluyen con sus licencias OFL en `assets/fonts/`. [Google Fonts](https://github.com/google/fonts)

