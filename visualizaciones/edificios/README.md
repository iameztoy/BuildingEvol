# La edad de los edificios

El generador resuelve el municipio en el índice ATOM, descarga el ZIP de la delegación y procesa sólo la capa Building. La caché local guarda el ZIP por edición y las geometrías por hash. El inicio automático toma el percentil 1 de los años válidos, redondeado hacia abajo a la década.

## Qué representa la animación

Cada entidad `Building` cuenta una vez, aunque tenga varias partes o patios. Se lee `dateOfConstruction / DateOfEvent / beginning`, el año de **la unidad constructiva más antigua** de esa entidad. El plano usa su contorno en la edición descargada. Por tanto, los derribos anteriores a esa edición quedan fuera de la historia y una ampliación posterior puede verse ya en el primer año asignado al edificio. Las fechas catastrales pueden estar redondeadas.

El encuadre de Barcelona contiene 25.145 huellas fechadas y 77 sin año utilizable. La edición municipal completa incluye 69.911 entidades. El recuento de un detalle incluye las huellas con superficie dentro del recuadro, también las que sólo entran en parte. En la muestra, 4.313 entidades comparten el año registrado de 1900. Ese salto refleja cómo están fechados los registros y requiere cautela al interpretar la intensidad real de las obras.

El mapa usa la proyección métrica del GML. La escala, la orientación y el encuadre permanecen fijos durante el recorrido. Los cinco periodos tienen los mismos límites en todas las ciudades. Las etiquetas, el año y el contador permiten seguir la secuencia además del color. Las barras tenues del gráfico representan registros que quedan por aparecer. Las huellas sin fecha utilizable se excluyen del mapa y del contador y se cuantifican en la ficha.

## Fuentes y referencias

- Las descargas oficiales por municipio se publican en ATOM. La cobertura de esta versión corresponde al ámbito de la DGC. Los territorios forales del País Vasco y Navarra tienen servicios propios. [Portal INSPIRE del Catastro](https://www.catastro.hacienda.gob.es/webinspire/index.html) · [Catálogo público estatal](https://datos.gob.es/es/catalogo/e05250001-servicio-de-edificios-inspire) · [Índice ATOM de edificios](https://www.catastro.hacienda.gob.es/INSPIRE/buildings/ES.SDGC.BU.atom.xml)
- La documentación oficial describe la agrupación por edificio, los campos de fecha y las geometrías. El MP4, la portada y el texto acreditan a la Dirección General del Catastro. Los ficheros originales se conservan en la caché de trabajo. [Especificación de los datos](https://www.catastro.hacienda.gob.es/webinspire/documentos/Conjuntos%20de%20datos.pdf) · [Condiciones de uso](https://www.catastro.hacienda.gob.es/webinspire/documentos/Licencia.pdf)
- El punto de partida conceptual fue la animación de polígonos fechados de shapefile2gif. El nuevo flujo lee directamente las descargas INSPIRE y genera una edición vertical. [Proyecto de referencia](https://github.com/iameztoy/shapefile2gif)
- Los tipos Instrument Serif, Barlow y Barlow Condensed se incluyen con sus licencias OFL en `assets/fonts/`. [Google Fonts](https://github.com/google/fonts)

