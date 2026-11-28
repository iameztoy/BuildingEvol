# El calendario térmico

Un anillo por año, un sector por mes. Enero está arriba y el año transcurre en sentido horario. El anillo interior representa el primer año seleccionado. El borde exterior representa el último. Los anillos tienen el mismo grosor y los sectores el mismo ángulo. El dato se lee por el color. La cifra central y la curva inferior muestran la anomalía **anual**.

## Fuente, escala y referencia

- El geocodificador de CartoCiudad devuelve el punto de referencia del municipio español. Ese punto se envía a la API mensual de NASA POWER y queda registrado en la ficha. [Servicios del IGN](https://www.idee.es/resources/documentos/Cartociudad/CartoCiudad_ServiciosWeb.pdf)
- POWER entrega la temperatura del aire a 2 m en °C (`T2M`) procedente del reanálisis MERRA-2 de NASA GMAO. La celda nativa mide 0,5° de latitud × 0,625° de longitud. El valor resume un área de decenas de kilómetros. La costa y el relieve pueden influir en su representatividad urbana. [API mensual](https://power.larc.nasa.gov/docs/services/api/temporal/monthly/) · [Resolución](https://power.larc.nasa.gov/docs/tutorials/service-data-request/api/) · [Método de MERRA-2](https://power.larc.nasa.gov/docs/methodology/data/sources_meteorology/)
- Para cada mes del calendario se promedian sus 30 valores de 1991–2020. A cada temperatura mensual se le resta esa media. Comparar enero con enero y julio con julio elimina el ciclo estacional medio. El periodo elegido para el vídeo no altera la referencia. 1991–2020 es un periodo normal climatológico estándar de la OMM. [Normales climatológicas de la OMM](https://community.wmo.int/site/knowledge-hub/programmes-and-initiatives/climate-services/wmo-climatological-normals)
- La temperatura media anual pondera los doce meses por sus días naturales, incluido el 29 de febrero cuando corresponde. La anomalía anual resta la media de las 30 medias anuales de referencia. La curva representa cada año sin suavizado.
- Los colores se interpolan entre −3 y +3 °C con un punto neutro en cero. Los valores más extremos usan los colores de los extremos de la leyenda y conservan su valor íntegro en la ficha. El eje anual es simétrico alrededor de cero y permanece fijo durante el vídeo.
- Se exigen los 360 meses válidos de la referencia y los doce meses de cada año mostrado. La descarga automática termina en el último año completo disponible hasta el año natural anterior. Las lagunas interiores detienen la edición. El producto, las unidades y el valor centinela se comprueban antes del cálculo.

## Cómo interpretar el ejemplo

En la celda consultada para Sevilla, la temperatura media de **2016–2025** superó en **0,95 °C** la de **1981–1990**. En **2025** la anomalía anual respecto de **1991–2020** fue de **+1,06 °C**. Son dos comparaciones con referencias distintas. La primera resume dos décadas. La segunda sitúa un año respecto de una climatología. Por sí sola, esta serie regional no cuantifica las causas del cambio ni la isla de calor urbana.

La ficha conserva los valores mensuales, normales, anomalías, coordenadas, URL de consulta, fecha y SHA-256 del original. Las pruebas recalculan las 540 anomalías mensuales y las 45 anuales desde la respuesta de NASA incluida con la edición. [Respuesta original](../../ejemplo/clima/sevilla/fuente.json) · [Ficha del ejemplo](../../ejemplo/clima/sevilla/datos.json)
