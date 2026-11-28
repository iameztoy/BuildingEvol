# La edad de los edificios

Introduce un municipio en el estudio, por ejemplo «Bilbao», «Donostia», «San Sebastián», «Getaria» o «Maderuelo». También puedes ejecutar `python timelapse.py "Donostia" --fps 24` con el entorno del proyecto activado. El estudio consulta la edición vigente y conserva en caché el archivo original y las huellas procesadas por municipio y hash.

## Elegir una zona en el estudio

Introduce el municipio y pulsa **Elegir zona en el mapa**. El plano inicial muestra las huellas fechadas. Haz doble clic o usa la rueda para acercarte a un punto. También puedes usar los botones **+** y **−**, arrastrar con el dedo o el ratón y desplazarte con las flechas del teclado. **Ver todo** recupera la extensión inicial. El ancho mínimo del detalle es de 50 metros.

**Callejero** permite localizar calles y barrios sobre el mismo encuadre usando el Mapa Base del Instituto Geográfico Nacional. La elaboración del vídeo utiliza las huellas de la edición municipal cargada al abrir el selector. El recuento previo incluye todas las huellas fechadas de la zona. Un año final anterior puede reducir el total que aparece en el vídeo. [Callejero del Sistema Cartográfico Nacional · CC BY 4.0](https://www.ign.es/wms-inspire/ign-base?SERVICE=WMS&REQUEST=GetCapabilities)

Pulsa **Usar este encuadre** y después **Generar vídeo**. El centro geográfico, el ancho en kilómetros y los límites proyectados quedan en `datos.json` para reproducir el recorte.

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

## Fuentes y referencias

- Las descargas de la DGC se publican por delegación y municipio. [Portal INSPIRE del Catastro](https://www.catastro.hacienda.gob.es/webinspire/index.html) · [Índice ATOM de edificios](https://www.catastro.hacienda.gob.es/INSPIRE/buildings/ES.SDGC.BU.atom.xml)
- El punto de partida conceptual fue la animación de polígonos fechados de shapefile2gif. El nuevo flujo lee las descargas oficiales y genera una edición vertical. [Proyecto de referencia](https://github.com/iameztoy/shapefile2gif)
- Los tipos Instrument Serif, Barlow y Barlow Condensed se incluyen con sus licencias OFL en `assets/fonts/`. [Google Fonts](https://github.com/google/fonts)

