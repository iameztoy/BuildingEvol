# Atlas urbano

Estudio local para generar vídeos verticales (1080 × 1920) o apaisados (1920 × 1080) a partir de un nombre de lugar. Las dos aplicaciones de edificios cubren municipios españoles y Nueva York. La de clima cubre municipios españoles.

| Aplicación | Qué muestra | Ejemplo |
| --- | --- | --- |
| Edificios | La aparición de las huellas actuales según el año registrado por la fuente oficial del municipio. | [Bilbao con gráficos sobre el mapa, 1860–2025](ejemplo/edificios/bilbao-superpuesto/timelapse.mp4) · [Barcelona, 1850–2026](ejemplo/barcelona/timelapse.mp4) · [Bilbao con curva acumulada, 2006–2025](ejemplo/edificios/bilbao-acumulado/timelapse.mp4) |
| Edificios 3D | Altura, época de construcción y movimiento de cámara. | [Brooklyn, 1850–2025](ejemplo/edificios3d/brooklyn/timelapse.mp4) · [Donostia desde La Concha, 1850–2025](ejemplo/edificios3d/donostia/timelapse.mp4) · [Vuelo sobre Bilbao en 2025](ejemplo/edificios3d/bilbao/vuelo.mp4) · [Bilbao con curva municipal, 1870–2025](ejemplo/edificios3d/bilbao/timelapse.mp4) · [Eixample, 1870–2025](ejemplo/edificios3d/eixample/timelapse.mp4) · [Bilbao en inglés](ejemplo/edificios3d/bilbao-en/vuelo.mp4) |
| Clima | Dos lecturas de la temperatura de Sevilla, de enero de 1981 a octubre de 2026. | [Calendario radial](ejemplo/clima/sevilla/timelapse.mp4) · [Pulso estacional](ejemplo/clima/sevilla-pulso/timelapse.mp4) |

## Mapas base urbanos

En **Edificios** y **Edificios 3D**, el selector **Mapa base** ofrece **Oscuro · agua negra** por defecto, **Mineral · agua azul** sobre tierra gris verdosa y **Oscuro clásico · sin agua**. Abre **Vista previa del mapa y la paleta** para compararlos sobre la ría de Bilbao. **Elegir zona en el mapa** muestra el fondo en tu municipio. La selección se aplica al vídeo, la portada y el visor 3D descargable. En la terminal, añade `--mapa-base oscuro|mineral|clasico` (también `--basemap`).

El estudio descarga los polígonos de agua y los ejes fluviales del encuadre, los reproyecta al sistema de los edificios y guarda las teselas para reutilizarlas. Costas, ríos, lagos y embalses representan la edición de la cartografía indicada en `datos.json` durante todo el recorrido. Los cauces que sólo tienen eje se trazan con un ancho simbólico. El detalle depende de la cobertura y de la escala. La escena 3D incorpora la hidrografía de los alrededores para los movimientos de cámara y se puede abrir sin conexión. El modo clásico funciona sin descargar hidrografía. Cartografía de © OpenStreetMap y © OpenMapTiles, distribuida por OpenFreeMap. [Fuente](https://openfreemap.org/) · [Capas de agua](https://openmaptiles.org/docs/schema/#water) · [Créditos y licencia](https://www.openstreetmap.org/copyright)

## Paletas de colores

En **Clima**, tanto el calendario radial como el pulso estacional ofrecen tres paletas de temperatura. **Térmica original** pasa del azul al coral y está seleccionada por defecto. **Azul y rojo** resalta los extremos con azul intenso y rojo carmín. **Hielo y fuego** pasa del azul glaciar al naranja. Abre **Vista previa de la paleta** para comparar los mismos meses de Sevilla. El tono claro central indica que la temperatura coincide con la media de ese mes en 1991–2020. La escala se mantiene fija entre −3 y +3 °C y los valores fuera de ese intervalo usan el color del extremo correspondiente.

En **Edificios 2D y 3D** los colores identifican cinco épocas de construcción. Puedes elegir **Atlas**, **Terracota**, **Cyberpunk**, **Pastel** o **Atlántico** y comparar el mismo encuadre de Bilbao. El estudio recuerda por separado tus elecciones de Clima y de Edificios.

En la terminal, usa `--paleta` o `--palette` con `atlas`, `azul-rojo` o `hielo-fuego` para Clima y con `atlas`, `terracota`, `cyberpunk`, `pastel` o `atlantico` para Edificios. La ficha JSON de cada exportación guarda la paleta y sus colores.

## Área de recuento y cámara en 2D y 3D

En **Edificios → Diseño de los gráficos**, **Superpuestos al mapa** dibuja el año, el contador y los gráficos directamente sobre las huellas. Un degradado oscurece el mapa hacia el pie, como en el cierre cenital de Bilbao. En apaisado, el degradado se concentra en la esquina inferior izquierda. Es el diseño inicial tanto en vertical como en apaisado. Puedes elegir **Lámina clásica** para usar el diseño sobre papel. Los dos diseños usan la misma selección y la misma serie de edificios. [Ejemplo de Bilbao en castellano](ejemplo/edificios/bilbao-superpuesto/timelapse.mp4) · [Ejemplo en inglés](ejemplo/edificios/bilbao-superpuesto-en/timelapse.mp4)

En **Ámbito de las estadísticas**, la opción inicial **Municipio completo** cuenta todos los edificios fechados del inventario municipal, también cuando la cámara recorre un barrio. El contador, el histograma y la curva acumulada mantienen ese ámbito durante todo el vídeo. Con **Área del encuadre** se usa la zona elegida en el mapa. Si el recorrido termina en un plano cenital 3D, se usa el último encuadre guardado. El segundo alejamiento automático al municipio completo abarca todo el inventario. Una huella que ocupa superficie dentro del recorte cuenta una sola vez. La nota de la esquina indica el ámbito en castellano o en inglés. En la terminal puedes usar `--ambito municipio` o `--ambito encuadre`.

En **Edificios** y **Edificios 3D**, al activar el primer alejamiento aparece **Segundo alejamiento al municipio completo (+4 s)**. Al llegar al último año, la cámara se aleja al plano de la zona durante 4 segundos, lo mantiene durante 0,5 segundos y dedica 3,5 segundos a abrir el plano hasta abarcar todo el municipio. El contador, el histograma y la curva usan los edificios fechados del inventario municipal desde el primer fotograma. Si no eliges un barrio, la aplicación prepara un primer plano central.

El plano municipal automático incluye el término municipal de CartoCiudad y todas las huellas del inventario, con margen para los extremos. Si falta el polígono oficial, se encuadra la extensión de todas las huellas municipales. La ficha de datos indica qué fuente se utilizó. En la terminal, `--cierre-municipal` o `--municipality-ending` activan ambos alejamientos. [Ejemplo de Bilbao con los dos alejamientos](ejemplo/edificios3d/bilbao-cierre-municipal.mp4)

En **Edificios 2D** la cámara empieza fija. Si quieres movimiento, elige un recorrido en **Cámara del vídeo**, pulsa **Elegir vista inicial en 2D**, ajusta el zoom y señala en el mapa dónde debe empezar. Puedes ensayar el recorrido antes de guardarlo. Activa **Terminar con una vista general (+4 s)** para volver suavemente al encuadre completo del área elegida mientras se mantiene el último año. En la terminal puedes reproducir un recorrido así:

```bash
python timelapse.py Bilbao --centro -2.9332 43.2649 --ancho-km 1.8 --inicio-plano 0.45 0.5 1.7 --trayectoria recorrido --barrido este-oeste --cierre-general --paleta atlantico
```

### Recorrido en 3D

1. Elige **Edificios 3D**, escribe el municipio y, si quieres trabajar con un barrio, pulsa **Elegir zona en el mapa**. Con el cierre cenital activado, el selector indica la anchura del mapa final y cuántos edificios fechados del inventario entran en él.
2. Elige el formato del vídeo. En **Cámara del vídeo** puedes usar el recorrido suave con barrido hacia el este u oeste, orbitar hacia la derecha o la izquierda, o dejar la cámara fija. El recorrido y las órbitas admiten acercamiento, alejamiento o zoom constante.
3. Pulsa **Elegir vista inicial en 3D**. Antes de confirmar con **Preparar vista 3D**, verás el tamaño del inventario pendiente y una orientación sobre el tiempo de preparación. Arrastra para girar e inclinar, usa **Mover el centro** para apuntar a otra manzana y ajusta el zoom con **+** y **−**. También puedes usar las flechas con el mapa enfocado. La vista previa muestra el inventario al final del periodo para que puedas reconocer los edificios. Pulsa **Probar movimiento** y después **Usar esta vista inicial** para guardar el punto de partida.
4. Activa **Incluir curva acumulada** si quieres seguir el total año a año. **Generar vídeo** crea el MP4 y la escena que puedes girar, ampliar o reproducir desde **Explorar en 3D**.

La vista inicial y el encuadre final consultan el catálogo antes de descargar los edificios. Si la edición ya está en caché, el inventario requiere 0 MB adicionales. Las teselas de agua y relieve se reutilizan cuando están disponibles y su descarga depende del encuadre. La primera previsión de tiempo es orientativa. Al repetir una configuración, el estudio muestra la duración de la última preparación en ese equipo. La barra mide la fase que está en curso: MB durante la descarga o la lectura local, y edificios durante la construcción de cubiertas y fachadas. El tiempo transcurrido también se muestra al esperar otra vista o al abrir la escena en el navegador.

Al mover el encuadre final o cambiar su zoom, una barra de actividad y un cronómetro acompañan el recuento de edificios. Puedes seguir encuadrando mientras se calcula. Si guardas durante el cálculo, el estudio espera el resultado del último encuadre elegido.

Para componer el último fotograma, activa un cierre y pulsa **Elegir encuadre final**. Arrastra para recorrer el municipio. La rueda acerca o aleja alrededor del puntero. **Zoom final** y los botones **−** y **+** ajustan la escala alrededor del centro entre 0,25× y 32×. En una pantalla táctil, separa o junta dos dedos para ajustar el zoom. Las flechas desplazan el mapa un 1 % del fotograma. **Usar este encuadre final** guarda la composición para esa zona, orientación y tipo de cierre. **Restablecer cierre automático** recupera el centrado original.

Con uno o dos cierres, el editor muestra el número de edificios del municipio que entran en el plano elegido. Si eliges **Área del encuadre**, ese rectángulo determina las tres estadísticas. Con **Municipio completo**, el editor también muestra el total municipal. En dos pasos, el primer alejamiento y la pausa de 0,5 s conservan su recorrido. En la terminal, `--encuadre-final 0.64 0.55 --zoom-final 2` sitúa el centro de referencia al 64 % del ancho y al 55 % de la altura y duplica la escala del cierre automático. [Bilbao con zoom final a 2×](ejemplo/edificios3d/bilbao-zoom-final-2x.mp4) · [Bilbao con el encuadre desplazado a la derecha](ejemplo/edificios3d/bilbao-encuadre-final.mp4)

En **Explorar en 3D**, el mapa llena la ventana. El **Panel flotante** reúne el año, los gráficos, la leyenda y las fuentes sobre un fondo translúcido en la esquina inferior izquierda. **Panel separado** reserva espacio junto al mapa, o debajo en una pantalla estrecha. **Solo mapa** oculta la ficha y conserva los controles de reproducción. Pulsa **Pantalla completa** arriba a la derecha para ampliar el explorador. Puedes descargar el HTML de Bilbao y abrirlo en un navegador con WebGL 2. [Explorador de Bilbao, 1870–2025](ejemplo/edificios3d/bilbao-cierre-municipal.html)

En **Cámara del vídeo**, marca **Terminar en vista cenital (+4 s)** para añadir un plano general. En un barrio, la cámara amplía el recuadro por un factor de 1,6 y extiende uno de los ejes para llenar el fotograma vertical o apaisado. El encuadre automático se centra en el barrio. Con el municipio completo abarca su inventario. Con **Área del encuadre**, el contador y los gráficos usan esa extensión desde el primer año. Puedes comprobar el resultado con **Elegir vista inicial en 3D → Ver plano final** y volver al inicio para colocar la cámara. Al llegar al último año, la cámara se aleja, se eleva y se orienta suavemente hacia el norte. El mapa llega a los cuatro bordes tanto en el primer alejamiento como en el municipal. El título y los gráficos quedan superpuestos, por lo que pueden cubrir algunos edificios. La edición habitual de 18 segundos pasa a durar 22. En la terminal se activa con `--3d --cierre-cenital`. [Ver los últimos seis segundos en Bilbao](ejemplo/edificios3d/bilbao-cierre-cenital.mp4)

El archivo `escena.html` se abre directamente en un navegador con WebGL 2. El visor y el vídeo utilizan la misma escena Three.js con materiales, sombras y cámara en perspectiva. La exportación usa Chrome o Chromium local. Si hace falta, la primera exportación descarga Chromium mediante Playwright.

En **Edificios 3D → Atmósfera e iluminación** puedes combinar **Luz rasante de tarde**, **Bruma suave a distancia** y **Reflejo tenue en el agua**. Los tres ajustes están desactivados de inicio. La luz permanece fija durante la cronología. La bruma suaviza el fondo en los planos oblicuos y se desvanece al mirar desde arriba. El reflejo sigue la máscara de agua del mapa base y el ángulo de la cámara. Son efectos ilustrativos y funcionan también con terreno plano. En la terminal se activan con `--3d --luz-rasante --bruma --reflejo-agua` (en inglés, `--low-sun --haze --water-glint`).

El ejemplo **Bilbao** combina luz rasante, bruma y reflejo en la ría. El timelapse recorre 1870–2025 con la curva acumulada de todo el municipio. **Ver el vuelo en 2025** muestra la curva completa mientras la cámara sigue el mismo doble alejamiento hasta el encuadre cenital a 2×. Regenera ambas versiones de la galería en castellano e inglés con `python -m ejemplo.edificios3d.atmosferas.comparar --galeria`. [Vuelo en 2025](ejemplo/edificios3d/bilbao/vuelo.mp4) · [Timelapse municipal](ejemplo/edificios3d/bilbao/timelapse.mp4)

En **Donostia / San Sebastián**, la cámara parte del paseo de La Concha mirando hacia la isla de Santa Clara, con luz rasante, bruma y reflejo en la bahía. El doble alejamiento termina en una vista cenital del casco urbano. La curva cuenta las huellas fechadas de todo el municipio entre 1850 y 2025 e incluye en el valor inicial los edificios anteriores a 1850. Puedes regenerar el ejemplo en ambos idiomas con `python -m ejemplo.edificios3d.atmosferas.comparar --galeria donostia`. [Timelapse](ejemplo/edificios3d/donostia/timelapse.mp4) · [Vuelo en 2025](ejemplo/edificios3d/donostia/vuelo.mp4)

La **comparativa de paneles de Donostia** reproduce el vídeo de 16 s arriba y la versión de 22 s abajo, ambos a velocidad real. El panel móvil reúne la cifra municipal, el año y la curva acumulada. Los seis segundos adicionales se dedican a la cronología. El vídeo superior mantiene su último plano al terminar. Para regenerar la prueba desde las escenas de la galería, ejecuta `python -m ejemplo.edificios3d.panel_movil.comparar`. [Comparativa](ejemplo/edificios3d/panel_movil/comparativa.mp4) · [Versión de 22 s](ejemplo/edificios3d/panel_movil/donostia-22s.mp4) · [Comparativa en inglés](ejemplo/edificios3d/panel_movil/comparativa-en.mp4)

La comparativa de atmósferas conserva las estadísticas del encuadre para comparar cada efecto con el original de 2025. Para reproducirla, usa `python -m ejemplo.edificios3d.atmosferas.comparar`. [Comparativa sincronizada](ejemplo/edificios3d/atmosferas/comparativa.mp4) · [Reflejo en la ría](ejemplo/edificios3d/atmosferas/reflejo.mp4)

En **Edificios 3D → Cámara del vídeo**, activa **Relieve del terreno** para apoyar los edificios en la topografía local e incluir las laderas que rodean la ciudad. En **Tono del terreno** puedes elegir **Grafito oscuro** (predeterminado) o **Mineral claro**. El tono cambia la tierra. El mapa base controla el color del agua. La cámara ajusta su altura a la pendiente entre el observador y el punto al que mira. El cierre cenital conserva el área de los gráficos. Usa **Elegir vista inicial en 3D** y **Probar movimiento** para verlo antes de exportar. En la terminal puedes usar `--3d --tono-terreno grafito` o `--3d --tono-terreno mineral` (`--terrain-tone` en inglés). [Bilbao en grafito oscuro](ejemplo/edificios3d/bilbao-cierre-municipal.mp4) · [El mismo recorrido en mineral claro](ejemplo/edificios3d/bilbao-relieve.mp4)

El relieve se obtiene de Mapzen Terrain Tiles, el mismo servicio Terrarium que utiliza GeoLibre. Se leen hasta nueve teselas de elevación, se guardan en caché y se incorpora al visor una malla de 257 × 257 cotas en la proyección métrica de la ciudad. La reproducción funciona sin conexión. La escala vertical es 1:1 y la topografía es fija a lo largo de la cronología. El detalle de origen varía por país. La cobertura de teselas llega aproximadamente a 85° de latitud en ambos hemisferios. Si hay cotas negativas se consulta la máscara oceánica de OpenFreeMap para dibujar el mar a nivel cero y conservar las depresiones terrestres. [Catálogo de elevación](https://registry.opendata.aws/terrain-tiles/) · [Fuentes y atribución](https://github.com/tilezen/joerd/blob/master/docs/attribution.md) · [Fuentes de GeoLibre](https://geolibre.app/network-endpoints/)

El módulo `atlas.terreno` recibe límites y un CRS proyectado en metros. Se puede reutilizar con futuros inventarios de edificios de otros países. La ficha `datos.json` guarda el paso de malla, las teselas, su tamaño y los créditos.

| Cobertura | Altura utilizada |
| --- | --- |
| Gipuzkoa | Altura media publicada en metros, agrupada por la huella B5M. [Atributos de B5M](https://b5m.gipuzkoa.eus/web5000/es/conjuntos-datos/edificios) |
| Bizkaia | Número de plantas sobre rasante del edificio multiplicado por 3 m. [Catálogo foral INSPIRE BU](https://apli.bizkaia.eus/apps/Danok/INSPIRE/buildings.xml) |
| Catastro estatal | Se conserva el polígono de cada parte catastral con sus patios y retranqueos. Su número de plantas sobre rasante se multiplica por 3 m. [Especificación de la DGC](https://www.catastro.hacienda.gob.es/webinspire/documentos/Conjuntos%20de%20datos.pdf) |

El histograma agrupa los edificios del ámbito elegido por año o por intervalos de varios años según la duración de la serie. Una línea señala el año del fotograma. La curva opcional incluye las huellas anteriores al primer año. Las cinco épocas de la leyenda son las mismas que en Edificios 2D. Cada cubierta, fachada, arista y huella plana toma su color del mismo año que controla su aparición. La iluminación da relieve mediante cambios de luminosidad. Las manzanas circundantes siguen la misma leyenda. La textura de las fachadas y la posición del sol son decisiones gráficas.

La cronología muestra las edificaciones que sobreviven en el inventario. Las cubiertas son planas. Con el relieve activado, los cimientos siguen la ladera y la cubierta mantiene su cota horizontal. Las huellas y partes fechadas sin altura conservan el color de su época y aparecen a ras de suelo. Las que carecen de año quedan fuera del recorrido. La ficha JSON recoge los recuentos, las fuentes, la orientación y la cámara. El acumulado cuenta edificios del inventario actual, con independencia del número de viviendas que contengan.

En una edición personal anterior, **Generar una copia actualizada** vuelve a exportar el vídeo con el municipio, recuadro, periodo, cámara, duración, fps e idioma guardados. La nueva ficha identifica la edición del inventario utilizada.

## Idioma de la edición

El selector **Idioma** de la cabecera permite elegir **Castellano** o **English**. La elección se aplica al estudio, al MP4, a la portada, a las leyendas y al texto de publicación. Cambiarla conserva el municipio, el periodo, los fps y el encuadre actuales. El navegador recuerda la última edición de cada visualización, estilo e idioma. Las claves JSON y los nombres oficiales de lugares y fuentes se conservan para facilitar la reutilización de los datos.

**English:** Open the studio and select **English** in the header. Choose **Buildings**, **3D buildings** or **Climate**, enter a municipality and select **Generate video**. [Open the studio in English](http://127.0.0.1:8765/?idioma=en)

Ejemplos en inglés · [Barcelona](ejemplo/barcelona-en/timelapse.mp4) · [Bilbao con curva acumulada](ejemplo/edificios/bilbao-acumulado-en/timelapse.mp4) · [Calendario radial de Sevilla](ejemplo/clima/sevilla-en/timelapse.mp4) · [Pulso estacional de Sevilla](ejemplo/clima/sevilla-pulso-en/timelapse.mp4)

## Abrir y generar

Descarga o clona el repositorio. En macOS haz doble clic en **Abrir Atlas.command**. El lanzador prepara las dependencias la primera vez, abre el navegador y reutiliza el estudio si ya está funcionando. Para iniciarlo desde la terminal ejecuta `python3 iniciar.py` dentro del proyecto. Requiere Python 3.11 o superior. En Windows se puede usar `py -3.11 iniciar.py`.

1. Abre [el estudio](http://127.0.0.1:8765), elige **Edificios**, **Edificios 3D** o **Clima** y escribe la ciudad. Elige los **fotogramas por segundo** (cualquier entero de 1 a 120, inicialmente 30). En **Formato del vídeo** elige **Vertical · 9:16** (predeterminado) o **Apaisado · 16:9**. Ambos ajustes se conservan al cambiar de visualización. El periodo se calcula automáticamente y puede cambiarse en **Ajustar el periodo**.
2. En **Edificios** y **Edificios 3D**, puedes pulsar **Elegir zona en el mapa**. Haz doble clic sobre el barrio o usa **+** y arrastra el mapa. **Callejero** muestra nombres de calles para orientarte. Pulsa **Usar este encuadre** para guardar la selección. **Quitar zoom** recupera el municipio completo.
3. Para comparar el ritmo de construcción, marca **Incluir curva acumulada** en **Edificios** o **Edificios 3D**. Puedes acotar los años desde **Ajustar el periodo**.
4. En **Clima**, elige **Calendario radial** o **Pulso estacional** en **Estilo del vídeo**. Puedes reproducir el ejemplo de cada estilo antes de generar tu edición. Pulsa **Generar vídeo** en cualquiera de los módulos. Durante la preparación verás la operación en curso y el tiempo transcurrido. Durante el renderizado se muestran el porcentaje y los fotogramas enviados al codificador. El tiempo de renderizado restante se estima a partir de los fotogramas ya procesados. Al terminar se comprueba el MP4 y se guardan los archivos. Puedes recargar la pestaña y recuperar el seguimiento de la misma exportación.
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

## Ciudades fuera de España

En **Edificios** y **Edificios 3D**, escribe **Nueva York** para la ciudad completa o elige **Brooklyn**, **Manhattan**, **Bronx**, **Queens** o **Staten Island**. Al elegir un distrito se obtiene solo su inventario y la curva predeterminada cuenta ese distrito. Brooklyn ocupa **107,3 MB** de datos reutilizables entre 2D y 3D. La ciudad completa se estima en **352 MB**. [Espacio por distrito y método](visualizaciones/edificios/README.md#nueva-york-en-el-estudio)

El ejemplo de Brooklyn parte de Downtown, llega a 2025 con 326.713 huellas y cierra con dos alejamientos hasta ver el distrito en cenital. Dura 20 segundos a 24 fps. [Vídeo en español](ejemplo/edificios3d/brooklyn/timelapse.mp4) · [English video](ejemplo/edificios3d/brooklyn-en/timelapse.mp4) · [Serie y encuadres](ejemplo/edificios3d/brooklyn/datos.json)

Ámsterdam y Helsinki también publican huellas fechadas y datos para futuras ampliaciones. En París, una cronología por épocas permite incluir más huellas que una anual. En Milán hay geometría y volúmenes, pero queda por validar cómo asociar las fechas a cada edificio. [Comparativa de las cinco ciudades, fuentes y cobertura](visualizaciones/edificios/README.md#ciudades-fuera-de-españa)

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

Para añadir una visualización por ciudad, crea su carpeta bajo `visualizaciones/` y regístrala en `APLICACIONES`. La función registrada recibe ciudad, años opcionales, una función para informar del progreso, el entero `fps` y los argumentos de palabra clave `idioma` (`es` o `en`) y `orientacion` (`vertical` por defecto u `horizontal`). Usa el catálogo de traducciones de `atlas/` en las láminas y registra el idioma en la ficha. Coloca el ejemplo inglés junto al castellano, en una carpeta con el sufijo `-en`. Usa `atlas.formato.dimensiones(orientacion)` para el tamaño de la portada y de cada fotograma, acepta el observador opcional `al_avanzar` y pásalo junto a los fps a `atlas.exportacion.secuencia(..., fps=fps, al_avanzar=al_avanzar)` y registra la orientación y las dimensiones en la ficha del vídeo. Usa un nombre de carpeta con letras minúsculas ASCII, dígitos, guiones o guiones bajos. Devuelve la ruta de una edición terminada con `timelapse.mp4`, `portada.jpg`, `publicacion.txt` y `datos.json`. La ficha de datos debe incluir `nombre`, `desde`, `hasta`, `segundos` y `fps`. La nueva ficha alimenta el selector, la vista previa y las descargas de la interfaz.

## Terminal y pruebas

```sh
.venv/bin/python timelapse.py Brooklyn --3d --centro -73.9885 40.6958 --ancho-km 2.6 --desde 1850 --hasta 2025 --acumulativo --cierre-municipal --inicio-camara -0.04 0.03 18 34 1.08 --luz-rasante --bruma --reflejo-agua --paleta terracota --fps 24 --segundos 12
.venv/bin/python timelapse.py Donostia --3d --centro -1.979 43.3215 --ancho-km 1.35 --desde 1850 --hasta 2025 --fps 24 --segundos 12 --trayectoria orbita-derecha --inicio-camara -0.05 0.04 19 34 1.05
.venv/bin/python timelapse.py Valencia --fps 24 --idioma en
.venv/bin/python timelapse.py "San Sebastián" --fps 30
.venv/bin/python timelapse.py Bilbao --orientacion horizontal --desde 2006 --hasta 2025 --acumulativo
.venv/bin/python timelapse.py Barcelona --desde 1850 --centro 2.165 41.3898 --ancho-km 4.9
.venv/bin/python -m visualizaciones.clima "Sevilla" --fps 60
.venv/bin/python -m visualizaciones.clima "Sevilla" --estilo pulso --fps 30 --language en --orientacion horizontal
.venv/bin/python -m visualizaciones.clima "Mieres, Asturias" --desde 2000 --hasta 2020
.venv/bin/python -m unittest discover -s tests -v
```

La CLI original de edificios conserva sus rutas de salida y permite elegir encuadres de detalle. La web utiliza las carpetas por aplicación. La [referencia visual del proyecto](REFERENCIAS_VISUALES.md) recoge las observaciones de mapped.earth que orientan el diseño.
