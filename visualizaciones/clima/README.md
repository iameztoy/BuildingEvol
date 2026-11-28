# El calendario térmico

El selector **Estilo del vídeo** ofrece dos formas de leer la misma serie. Al cambiar de estilo puedes reproducir el ejemplo de Sevilla o recuperar tu última edición de ese estilo.

Los dos estilos se exportan en vertical (9:16) o en apaisado (16:9) desde **Formato del vídeo**. En apaisado la figura principal ocupa la izquierda y los gráficos secundarios, las escalas y el crédito aparecen a la derecha.

## Calendario radial

Un anillo por año, un sector por mes. Enero está arriba y el año transcurre en sentido horario. El anillo interior representa el primer año seleccionado. El borde exterior representa el último. El color de cada sector indica la anomalía mensual. Cuando el último año está abierto, sus sectores aparecen uno a uno y la cifra central muestra la anomalía del mes indicado. Al cerrar diciembre con datos de todo el año, la cifra central pasa a la anomalía anual y se añade un punto a la curva inferior.

## Pulso estacional

La curva oscura dibuja la temperatura media de enero a diciembre del año mostrado. La línea discontinua sirve de referencia para cada mes, con las medias de 1991–2020. La banda entre ambas usa el tono cálido de la paleta cuando el mes supera su media y el tono frío cuando queda por debajo. Las líneas finas corresponden a los años anteriores del periodo seleccionado. La escala en °C permanece fija durante el vídeo.

La matriz inferior permite seguir un mismo mes a lo largo de los años. Cada columna es un año y cada fila un mes, desde enero arriba hasta diciembre abajo. La animación incorpora las observaciones en orden cronológico y deja vacíos los meses aún sin datos. [Ver Pulso estacional de Sevilla](../../ejemplo/clima/sevilla-pulso/timelapse.mp4)

## Fuente, escala y referencia

- El geocodificador de CartoCiudad devuelve el punto de referencia del municipio español. Ese punto se envía a la API mensual de NASA POWER y queda registrado en la ficha. [Servicios del IGN](https://www.idee.es/resources/documentos/Cartociudad/CartoCiudad_ServiciosWeb.pdf)
- POWER entrega la temperatura del aire a 2 m en °C (`T2M`) procedente del reanálisis MERRA-2 de NASA GMAO. La celda nativa mide 0,5° de latitud × 0,625° de longitud. El valor resume un área de decenas de kilómetros. La costa y el relieve pueden influir en su representatividad urbana. [API mensual](https://power.larc.nasa.gov/docs/services/api/temporal/monthly/) · [Resolución](https://power.larc.nasa.gov/docs/tutorials/service-data-request/api/) · [Método de MERRA-2](https://power.larc.nasa.gov/docs/methodology/data/sources_meteorology/)
- Para cada mes del calendario se promedian sus 30 valores de 1991–2020. A cada temperatura mensual se le resta esa media. Comparar enero con enero y julio con julio elimina el ciclo estacional medio. El periodo elegido para el vídeo no altera la referencia. 1991–2020 es un periodo normal climatológico estándar de la OMM. [Normales climatológicas de la OMM](https://community.wmo.int/site/knowledge-hub/programmes-and-initiatives/climate-services/wmo-climatological-normals)
- La temperatura media anual pondera los doce meses por sus días naturales, incluido el 29 de febrero cuando corresponde. La anomalía anual resta la media de las 30 medias anuales de referencia. La curva representa cada año sin suavizado.
- Los colores se interpolan entre −3 y +3 °C con un punto neutro en cero. Los valores más extremos usan los colores de los extremos de la leyenda y conservan su valor íntegro en la ficha. El eje anual es simétrico alrededor de cero y permanece fijo durante el vídeo.
- Al generar con el año final automático, el estudio consulta la serie mensual hasta el año actual. Selecciona el último mes con un valor válido e ignora tanto el agregado anual de POWER como sus marcas de dato ausente. Si POWER ya ofrece un valor mensual antes del cierre del mes, la edición indica «mes en curso». Los meses pendientes quedan vacíos en el anillo. Se exigen los 360 meses válidos de la referencia y todos los meses del intervalo visible. Una laguna interior detiene la edición e identifica el mes afectado. Las medias anuales y la comparación entre décadas requieren años completos.

## Cómo interpretar el ejemplo

En la celda consultada para Sevilla, **octubre de 2026** tuvo una temperatura media de **20,96 °C**, **2,34 °C** por encima de la media de los octubres de 1991–2020. El anillo de 2026 abarca diez meses. La curva anual termina en 2025 y la media de **2016–2025** superó en **0,95 °C** la de **1981–1990**. [Respuesta original](../../ejemplo/clima/sevilla/fuente.json) · [Ficha del ejemplo](../../ejemplo/clima/sevilla/datos.json)

La ficha conserva los valores mensuales, normales, anomalías, coordenadas, URL de consulta, fecha y SHA-256 del original. El campo `hasta_mes` indica el último mes incluido, de 1 a 12, y `mes_en_curso` indica si ese mes seguía abierto en la fecha de consulta. Las dos magnitudes anuales quedan en `null` si el último año está incompleto. Las pruebas recalculan las anomalías mensuales y anuales desde la respuesta de NASA incluida con la edición.
